"""Trace one reviewed commercial amendment through the declared approval dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from handoff import save
from motivegraph.approval_impact import clock, downstream, read
from motivegraph.contract import Invalid, fields, identifier, mapping, names, require


def digest(data):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def pin(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value), "PIN")


def facts(row):
    fields(row, "deal_owner currency amount_minor")
    require(re.fullmatch(r"seller-[0-9a-f]{24}", row["deal_owner"]) and
            row["currency"] in ("USD", "CAD", "GBP", "EUR") and type(row["amount_minor"]) is int
            and 0 <= row["amount_minor"] < 10**14, "COMMERCIAL_FACT")


def validate(packet, book):
    fields(packet, "schema change review authority external_actions")
    require(packet["schema"] == "commercial-event/1" and packet["authority"] == "none"
            and type(packet["external_actions"]) is int and packet["external_actions"] == 0, "EVENT")
    change, review = packet["change"], packet["review"]
    fields(change, "scope cuts reference before after event")
    pin(change["scope"])
    require(re.fullmatch(r"deal-[a-f0-9]{24}", change["reference"]), "DEAL")
    fields(change["cuts"], "prior current")
    prior, current = change["cuts"]["prior"], change["cuts"]["current"]
    for cut in (prior, current):
        fields(cut, "revision count sha256 at")
        pin(cut["sha256"])
        require(type(cut["revision"]) is int and 0 < cut["revision"] < 2**53
                and type(cut["count"]) is int and 1 <= cut["count"] <= 10000, "CUT")
    require(prior["revision"] + 1 == current["revision"] and prior["count"] == current["count"]
            and prior["sha256"] != current["sha256"] and clock(prior["at"]) < clock(current["at"]), "CUT_ORDER")
    facts(change["before"])
    facts(change["after"])
    require(change["before"] != change["after"] and
            change["event"] == digest({k: v for k, v in change.items() if k != "event"}), "CHANGED_EVENT")
    fields(review, "schema event decision reviewed_by reviewed_at")
    require(review["schema"] == "commercial-review/1" and review["decision"] == "confirmed"
            and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", review["reviewed_by"])
            and review["event"] == change["event"] and clock(review["reviewed_at"]) >= clock(current["at"]),
            "REVIEW")
    fields(book, "schema scope reference cuts event review_sha256 complete approvals")
    require(book["schema"] == "commercial-approvals/1" and book["complete"] is True
            and all(digest(book[k]) == digest(change[k]) for k in ("scope", "reference", "cuts", "event"))
            and book["review_sha256"] == digest(review), "STALE_REGISTER")
    return change


def impact(packet, book, previous=None):
    change = validate(packet, book)
    rules = mapping(book, "approvals", "owner facts requires", 5000, 1)
    changed = {k for k, v in change["before"].items() if change["after"][k] != v}
    direct, dependencies, reasons = {}, {}, {}
    for key, rule in rules.items():
        identifier(rule["owner"])
        observed = rule["facts"]
        require(type(observed) is dict and observed.keys() <= change["before"].keys()
                and all(type(v) is type(change["before"][k]) and change["before"][k] == v
                        for k, v in observed.items()), "STALE_APPROVAL")
        require("amount_minor" not in observed or "currency" in observed, "MONEY_UNIT")
        parents = rule["requires"]
        require(type(parents) is list and (parents or observed), "EMPTY_RULE")
        dependencies[key] = names(parents, 64, rules) if parents else set()
        reasons[key] = sorted(changed.intersection(observed))
        direct[key] = bool(reasons[key])
    joined = downstream(rules, direct, dependencies)
    work, untouched = [], []
    for key in sorted(joined):
        row = joined[key]
        if row["recheck"]:
            task = digest(["commercial-recheck/1", change["event"], key])
            work.append(dict(row, facts=reasons[key], task_key=task))
        else:
            untouched.append(key)
    report = dict(schema="commercial-impact/1", state="HOLD" if work else "REVIEW",
                  event=change["event"], register_sha256=digest(book), reference=change["reference"],
                  revision=change["cuts"]["current"]["revision"], changed=sorted(changed),
                  direct=[x["id"] for x in work if x["direct"]],
                  indirect=[x["id"] for x in work if not x["direct"]], recheck=work,
                  unchanged_on_declared_facts=untouched, authority="none", external_actions=0,
                  owner="approval operations", next_action="Verify affected terms with each named owner."
                  if work else "Confirm the declared register covers the changed facts.")
    pending = [x["task_key"] for x in work]
    if previous is not None:
        require(isinstance(previous, dict) and set(previous) == set(report) | {"new_task_keys"}
                and previous["new_task_keys"] in ([], pending) and
                digest({k: previous[k] for k in report}) == digest(report), "WRONG_REPLAY")
    return dict(report, new_task_keys=pending if previous is None else [])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("event", type=Path)
    p.add_argument("register", type=Path)
    p.add_argument("--prior", type=Path, help="Exact prior impact receipt for this event and register.")
    p.add_argument("--save", type=Path)
    p.add_argument("--brief", action="store_true")
    args = p.parse_args()
    try:
        paths = [args.event, args.register] + ([args.prior] if args.prior else [])
        inputs = list(map(read, paths))
        result = impact(*inputs)
        require(digest(inputs) == digest(list(map(read, paths))), "CHANGED_SOURCE")
        if args.save:
            save(args.save, result)
        if args.brief:
            print(result["state"], "for", ", ".join(result["changed"]))
            for k in ("direct", "indirect", "unchanged_on_declared_facts"):
                print(k.replace("_", " ").capitalize(), ", ".join(result[k]) or "none")
            print("New task keys", len(result["new_task_keys"]))
            print(result["next_action"])
        else:
            print(json.dumps(result, sort_keys=True))
        return 3 if result["recheck"] else 0
    except Invalid as exc:
        print(json.dumps(dict(state="UNVERIFIED", reason=str(exc), authority="none", external_actions=0)))
        return 4
    except (ValueError, TypeError, OSError, KeyError, RecursionError, OverflowError, AttributeError):
        print(json.dumps(dict(state="INVALID", reason="CHECK_COMMERCIAL_INPUT")))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
