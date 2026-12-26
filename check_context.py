"""Verify exact impact, historical cuts and optionally the three-command offline chain."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motivegraph.approval_impact import read
from motivegraph.contract import Invalid
from motivegraph.temporal import digest, query

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples/context"
facts, book, golden, scenario = [read(EXAMPLES / (k + ".json")) for k in ("facts", "register", "golden", "scenario")]
valid = golden["valid_at"]


def stamp(day):
    return f"2027-01-{day:02}T00:00:00Z"


def seal(packet):
    packet["sha256"] = digest({k: v for k, v in packet.items() if k != "sha256"})
    return packet


def exact(result, changes, expected):
    assert result["affected"] == expected
    assert result["unaffected"] == sorted(golden["paths"].keys() - set(expected))
    assert result["paths"].keys() == golden["paths"].keys()
    for target, rows in result["paths"].items():
        actual = []
        for row in rows:
            assert row["changed"] is (row["fact"] in changes)
            assert row["steps"][-1]["approval"] == target
            actual.append("/".join([row["fact"]] + [s["approval"] for s in row["steps"][:-1]]))
        assert actual == golden["paths"][target]
        assert any(r["changed"] for r in rows) is (target in expected)


def rejected(packet=facts, register=book, mode="impact", **kwargs):
    try:
        query(packet, register, mode, valid, stamp(9), **kwargs)
    except Invalid:
        return
    raise AssertionError("invalid evidence accepted")


def test_graph():
    for day, changed, expected in golden["cuts"]:
        result = query(facts, book, "impact", valid, stamp(day))
        exact(result, changed, expected)
        assert [t["approval"] for t in result["tasks"]] == expected
        assert len(set(result["new_task_keys"])) == len(expected)
        replay = query(facts, book, "impact", valid, stamp(day), prior=result)
        assert not replay["new_task_keys"] and replay["tasks"] == result["tasks"]
        assert query(facts, book, "impact", valid, stamp(day), prior=replay) == replay
        why = query(facts, book, "why", valid, stamp(day), target="terms")
        assert why["paths"] == {"terms": result["paths"]["terms"]} and why["tasks"] == []
        assert result["expired"] is (day >= 12)
    original = query(facts, book, "as-of", valid, valid)
    prefix = seal(dict(facts, revisions=facts["revisions"][:12]))
    assert original == query(prefix, book, "as-of", valid, valid)
    assert original["after"]["corrections"] == []
    later = query(facts, book, "as-of", valid, stamp(9))
    for view, seats, price in ((original, 12, 12500), (later, 9, 11900)):
        rows = view["after"]["facts"]
        assert rows["seats"]["value"] == seats and rows["price_minor"]["value"] == price
        assert rows["unit"]["value"] == "USD-cent"
    assert query(facts, book, "as-of", stamp(2), stamp(9))["after"]["facts"]["seats"]["value"] == 12
    # A bounded amendment overlays its earlier edition only within [from, to).
    window = deepcopy(facts)
    window["revisions"][14]["valid_to"] = valid
    assert query(seal(window), book, "as-of", valid, stamp(9))["after"]["facts"]["seats"]["value"] == 12
    result = query(facts, book, "impact", valid, stamp(9))
    revised = deepcopy(facts)
    transfer = deepcopy(revised["revisions"][12])
    transfer.update(id="reviewer-3", supersedes="reviewer-2", value="desk-c", observed_at=stamp(10))
    transfer["evidence_ref"]["record"] = 18
    revised["revisions"].append(transfer)
    reassigned = query(seal(revised), book, "impact", valid, stamp(10))
    assert reassigned["new_task_keys"] == result["new_task_keys"]
    assert all(t["reviewer"] == "desk-c" for t in reassigned["tasks"])
    assert result["before"]["facts"]["owner"] != result["after"]["facts"]["owner"]
    assert not query(facts, book, "impact", valid, stamp(6))["tasks"]
    altered = deepcopy(result)
    altered["tasks"][0]["reviewer"] = "unknown"
    rejected(prior=seal(altered))
    rejected(register=dict(book, scope="0" * 64))
    rejected(mode="what-if", scenario=dict(scenario, entity="other"))
    rejected(mode="why", target="other")
    rejected(packet=seal(dict(facts, quarantine=[{"record": 1}])))
    for update in (dict(scope="0" * 64), dict(type="seller"), dict(supersedes="owner-1"), dict(value=False)):
        altered = deepcopy(facts)
        altered["revisions"][14].update(update)
        rejected(packet=seal(altered))
    changed = deepcopy(book)
    changed["approvals"][0]["edges"].append(dict(relation="depends_on", status="confirmed", **{"from": "terms"}))
    rejected(register=changed)
    # An alternate route to terms must survive alongside the pricing route.
    changed = deepcopy(book)
    changed["approvals"][3]["edges"].append(dict(relation="depends_on", status="inferred", **{"from": "forecast"}))
    diamond = query(facts, changed, "impact", valid, stamp(9))
    assert len([p for p in diamond["paths"]["terms"] if p["fact"] == "seats" and p["changed"]]) == 2
    assert [t["approval"] for t in diamond["tasks"]].count("terms") == 1
    snap = digest([facts, book, scenario])
    simulated = query(facts, book, "what-if", valid, stamp(9), scenario=scenario)
    exact(simulated, {"options"}, ["pricing", "terms"])
    assert simulated["simulation"] and not simulated["tasks"] and not simulated["new_task_keys"]
    assert digest([facts, book, scenario]) == snap and query(facts, book, "impact", valid, stamp(9)) == result
    print("Passed golden cuts, exact paths, no hindsight, reviewer transfer, replay, cycles and simulation isolation.")


def test_challenges():
    cases = read(EXAMPLES / "held-out.json")
    selected = 0
    for changes, expected in cases:
        result = query(facts, book, "what-if", valid, valid, scenario=dict(scenario, changes=changes))
        exact(result, changes, expected)
        selected += len(result["affected"])
    full = len(cases) * len(golden["paths"])
    print(f"Fictional held-out cases: {len(cases)}. Zero missed and zero extra reviews. "
          f"Full {full}, selective {selected}, avoided {full - selected} on declared paths.")


def run(script, *args, status=0):
    result = subprocess.run([sys.executable, "-I", "-B", "-S", script, *args],
                            capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
    assert result.returncode == status, (script.name, result.returncode, result.stderr, result.stdout[:150])
    return json.loads(result.stdout)


def chain(crm, desk):
    source = read(crm / "examples/context/source.json")
    register = EXAMPLES / "register.json"
    plan = desk / "examples/context/plan.json"
    with TemporaryDirectory() as directory:
        base = Path(directory)
        for i, case in enumerate(("example", "reviewer", "expiry", "rival", "price")):
            test = deepcopy(source)
            day = 9 if case == "example" else 6
            if case != "example":
                test["records"] = test["records"][:13]
            if case == "expiry":
                day = 12
            if case in ("rival", "price"):
                row = deepcopy(test["records"][7 if case == "rival" else 2])
                row.update(id="amendment", supersedes=row["id"], observed_at=stamp(6), cut_id="edition-6")
                if case == "rival":
                    row["value"]["rival"] = dict(revision="v1", price_minor=13000, rival=True)
                else:
                    row["value"] += 1
                test["records"].append(row)
            raw, stream, report = (base / f"{i}-{name}.json" for name in ("source", "facts", "impact"))
            raw.write_text(json.dumps(test), encoding="utf-8")
            packet = run(crm / "revisions.py", raw, "--save", stream)
            code = 0 if case == "reviewer" else 3
            impact = run(ROOT / "context.py", "impact", stream, register, "--valid-at", valid,
                         "--known-at", stamp(day), "--save", report, status=code)
            result = run(desk / "plan_review.py", report, plan, status=code)
            if case == "example":
                assert packet == facts and impact == read(desk / "examples/context/impact.json")
            expected = dict(example=["owner", "price_minor", "seats"], reviewer=[], expiry=["expiry"],
                            rival=["options"], price=["price_minor"])
            assert [item["fact"] for item in result["causes"]] == expected[case]
            assert result["authority"] == "none" and result["external_actions"] == 0
    print("Passed three independent local CLIs, frozen interchange, transfer, expiry, new rival and price.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crm-dir", type=Path)
    parser.add_argument("--desk-dir", type=Path)
    args = parser.parse_args()
    if bool(args.crm_dir) != bool(args.desk_dir):
        parser.error("Supply both tool folders or neither.")
    test_graph()
    test_challenges()
    if args.crm_dir:
        chain(args.crm_dir.resolve(), args.desk_dir.resolve())
