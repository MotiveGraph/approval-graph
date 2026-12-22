"""Trace the downstream approvals whose stated dependencies changed after a local correction."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from .contract import Invalid, decode, fields, identifier, mapping, names, require, sequence


def impact(packet, result, register):
    require(packet["schema"] == "branch-queue/1" and result["schema"] == "decision-readback/1"
            and result["authority"] == packet["authority"] == "none"
            and packet["admission"] == "READY_FOR_REVIEW", "SOURCE")
    receipt = result["receipt"]
    fields(register, "schema snapshot complete approvals")
    require(register["schema"] == "approval-register/1" and register["complete"] is True, "REGISTER")
    require(re.fullmatch(r"[0-9a-f]{64}", packet["snapshot"]) and
            packet["snapshot"] == receipt["snapshot"] == register["snapshot"], "SNAPSHOT")
    ref = receipt["reference"]
    require(re.fullmatch(r"deal-[0-9a-f]{16}", ref) and receipt["decision"] in ("correct", "restore")
            and receipt["owner"] == packet["operator"], "RECEIPT")
    rows = [p for p in sequence(packet["items"], 100000, 1) if p["reference"] == ref]
    effect, = sequence(receipt["effects"], 1, 1)
    require(len(rows) == 1 and rows[0]["owner"] == receipt["owner"]
            and effect["snapshot"] == packet["snapshot"] and effect["deal"] == ref
            and effect["action"] == receipt["decision"] and effect["before"] != effect["after"]
            and all(re.fullmatch("branch-[a-f0-9]{16}", effect[k]) for k in ("before", "after")),
            "RECEIPT_SCOPE")
    row = rows[0]
    require(row["observed"] == effect["before"] and receipt["decision"] in row["actions"] and
            (effect["after"] == row["expected"] if receipt["decision"] == "correct" else
             effect["before"] == row["expected"]), "WRONG_BRANCH")
    rules = mapping(register, "approvals", "owner reference facts requires", 5000, 1)
    require(any(a["reference"] == ref for a in rules.values()), "UNMAPPED")
    records = {p["reference"]: p for p in packet["items"]}
    require(len(records) == len(packet["items"]), "DUPLICATE")
    direct, dependencies = {}, {}
    for k, a in rules.items():
        identifier(a["owner"])
        source = records.get(a["reference"])
        require(source and source["owner"] == packet["operator"], "INVISIBLE")
        facts = a["facts"]
        require(type(facts) is dict and set(facts) <= {"observed", "expected", "currency", "owner"}
                and all(v == source[f] and v is not None for f, v in facts.items()), "STALE_APPROVAL")
        deps = names(a["requires"], 64, rules) if a["requires"] else set()
        require(type(a["requires"]) is list and (facts or deps), "EMPTY_RULE")
        direct[k] = a["reference"] == ref and "observed" in facts
        dependencies[k] = deps

    # Topological traversal keeps both direct and transitive reasons without
    # enumerating all paths through a highly connected approval graph.
    children = {k: [] for k in rules}
    remaining = {k: len(v) for k, v in dependencies.items()}
    ready = sorted(k for k in rules if not remaining[k])
    for child, parents in dependencies.items():
        for parent in parents:
            children[parent].append(child)
    joined = {}
    for key in ready:
        via = sorted(p for p in dependencies[key] if joined[p]["recheck"])
        joined[key] = dict(id=key, owner=rules[key]["owner"], direct=direct[key],
                           via=via, recheck=direct[key] or bool(via))
        for child in sorted(children[key]):
            remaining[child] -= 1
            if not remaining[child]:
                ready.append(child)
    require(len(joined) == len(rules), "DEPENDENCY_CYCLE")
    changed = [joined[k] for k in sorted(joined) if joined[k]["recheck"]]
    return dict(schema="approval-impact/1", snapshot=packet["snapshot"], reference=ref,
                before=effect["before"], after=effect["after"], event=receipt["event"],
                state="HOLD" if changed else "REVIEW", recheck=changed,
                unchanged_on_declared_facts=sorted(set(joined) - {v["id"] for v in changed}),
                authority="none", external_actions=0)


def read(path):
    require(path.stat().st_size <= 16_777_216, "SIZE")
    return decode(path.read_text("utf-8-sig"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("queue", "readback", "register"):
        p.add_argument(key, type=Path)
    p.add_argument("--memo", action="store_true")
    args = p.parse_args()
    try:
        report = impact(read(args.queue), read(args.readback), read(args.register))
        if args.memo:
            print(report["state"], report["reference"], report["before"], "->", report["after"])
            for row in sorted(report["recheck"], key=lambda r: not r["direct"]):
                print(row["id"], row["owner"], "direct" if row["direct"] else "via " + ", ".join(row["via"]))
            print("Unchanged on declared facts", ", ".join(report["unchanged_on_declared_facts"]) or "none")
            print("Confirm these dependencies with their owners. No approval changed.")
        else:
            print(json.dumps(report, indent=2))
        raise SystemExit(3 if report["state"] == "HOLD" else 0)
    except (TypeError, KeyError, ValueError, OSError, RecursionError) as exc:
        print(json.dumps(dict(state="INVALID", reason=str(exc) if isinstance(exc, Invalid) else "INPUT")))
        raise SystemExit(2)
