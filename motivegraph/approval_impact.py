"""Trace the downstream approvals whose stated dependencies changed after a local correction."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from .contract import Invalid, decode, fields, identifier, mapping, names, require, sequence


from datetime import datetime


def clock(value):
    require(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value),
            "CLOCK")
    return datetime.fromisoformat(value)


def downstream(rules, direct, dependencies):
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
    return joined


def impact(packet, result, register, assignment=None):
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
    require(result["external_actions"] == packet["external_actions"] == 0 and receipt["authority"] == "none"
            and row["due"] == receipt["due"] and clock(packet["as_of"]) <= clock(receipt["at"])
            and receipt["at"] == effect["recorded_at"], "RECEIPT_CLOCK")
    clock(row["due"])
    if assignment is not None:
        require(assignment["schema"] == "review-transfer/1" and assignment["authority"] == "none"
                and assignment["external_actions"] == 0 and assignment["state"] == "HOLD"
                and assignment["snapshot"] == packet["snapshot"] and assignment["reference"] == ref
                and assignment["owner"] == packet["operator"] and assignment["prior_owner"] != assignment["owner"]
                and assignment["revision"] == packet["grant_revision"] and assignment["view"] == row["view"]
                and assignment["due"] == row["due"] and assignment["assignment"] == "REVIEW"
                and clock(packet["as_of"]) <= clock(assignment["at"]) <= clock(receipt["at"]), "CHECK_TRANSFER")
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

    joined = downstream(rules, direct, dependencies)
    changed = [joined[k] for k in sorted(joined) if joined[k]["recheck"]]
    report = dict(schema="approval-impact/1", snapshot=packet["snapshot"], reference=ref,
                before=effect["before"], after=effect["after"], event=receipt["event"],
                state="HOLD" if changed else "REVIEW", recheck=changed,
                unchanged_on_declared_facts=sorted(set(joined) - {v["id"] for v in changed}),
                authority="none", external_actions=0)
    if assignment:
        report["assignment"] = dict(owner=receipt["owner"], due=receipt["due"], event=receipt["event"],
                                    review_at=assignment["at"], overdue=receipt["at"] > receipt["due"])
    return report


def read(path):
    require(path.stat().st_size <= 16_777_216, "SIZE")
    return decode(path.read_text("utf-8-sig"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("queue", "readback", "register"):
        p.add_argument(key, type=Path)
    p.add_argument("--memo", action="store_true")
    p.add_argument("--assignment", type=Path, help="Verify the Deal Triage transfer for this correction")
    args = p.parse_args()
    try:
        report = impact(read(args.queue), read(args.readback), read(args.register),
                        read(args.assignment) if args.assignment else None)
        if args.memo:
            print(report["state"], report["reference"], report["before"], "->", report["after"])
            if "assignment" in report:
                a = report["assignment"]
                print("Reviewer", a["owner"], "original deadline", a["due"], "late" if a["overdue"] else "on time")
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
