"""Recheck one fictional promise at dispatch. No clock, network or writes."""

import argparse
from copy import deepcopy
from datetime import datetime
from graphlib import CycleError, TopologicalSorter
from hashlib import sha256
import json
import re


def fingerprint(grant):
    data = json.dumps(grant, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode()).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def fields(record, names):
    require(type(record) is dict and set(record) == set(names.split()), "FIELDS")


def identifiers(*values):
    require(all(type(v) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", v)
                for v in values), "IDENTIFIER")


def clock(value):
    require(type(value) is str and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value), "CLOCK")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("CLOCK") from None
    return value


def validate(packet):
    fields(packet, "now request grant readback")
    now = clock(packet["now"])
    grant, readback = packet["grant"], packet["readback"]
    fields(readback, "complete_through facts")
    require(clock(readback["complete_through"]) == now, "STALE_READBACK")
    fields(grant, "scope issued expiry root dependencies")
    require(clock(grant["issued"]) < clock(grant["expiry"]), "WINDOW")
    for scope in (grant["scope"], packet["request"]):
        fields(scope, "grant_id promise seller action audience purpose terms slot")
        identifiers(*scope.values())
    scope = grant["scope"]
    require(scope["action"] == "dispatch", "ACTION")

    nodes = grant["dependencies"]
    require(type(nodes) is dict and 0 < len(nodes) <= 128, "REGISTER")
    identifiers(grant["root"], *nodes)
    require(scope["grant_id"] not in nodes, "AMBIGUOUS_SUBJECT")
    for node in nodes.values():
        fields(node, "source revision value needs")
        identifiers(node["source"], node["revision"], node["value"])
        needs = node["needs"]
        require(type(needs) is list, "EDGES")
        identifiers(*needs)
        require(len(set(needs)) == len(needs) and set(needs) <= nodes.keys(), "EDGES")
    # One closed graph per grant. A disconnected approval cannot mask a cycle.
    edges = {key: sorted(nodes[key]["needs"]) for key in sorted(nodes)}
    try:
        order = list(TopologicalSorter(edges).static_order())
    except CycleError:
        raise ValueError("CYCLE") from None
    require(nodes.keys() - set().union(*edges.values()) == {grant["root"]}, "ROOT")
    slot = nodes.get(scope["slot"])
    require(slot and slot["source"] == "roster" and slot["value"] == scope["promise"], "SLOT")

    facts = readback["facts"]
    require(type(facts) is list and len(facts) <= 1024, "FACTS")
    seen = set()
    for fact in facts:
        fields(fact, "id subject source revision value recorded_at valid_from valid_to")
        identifiers(*(fact[k] for k in ("id", "subject", "source", "revision", "value")))
        require(fact["id"] not in seen, "DUPLICATE_FACT")
        seen.add(fact["id"])
        clock(fact["recorded_at"])
        require(clock(fact["valid_from"]) < clock(fact["valid_to"]), "WINDOW")
    return order


def inspect(facts, now, subject, source, revision, value, *, permission=False):
    """Use all applicable assertions. Arrival order cannot resolve a conflict."""
    visible = [f for f in facts if f["subject"] == subject and f["source"] == source
               and f["recorded_at"] <= now and f["valid_from"] <= now]
    # A grant ID cannot be recycled. Retain even expired evidence of a stop
    # or another binding, but never use an expired match to authorize work.
    current = [f for f in visible if now < f["valid_to"]
               or (permission and (f["revision"], f["value"]) != (revision, value))]
    assertions = {(f["revision"], f["value"]) for f in current}
    if permission and any(f["value"] == "withdrawn" for f in current):
        reason = "WITHDRAWN"
    elif not assertions:
        reason = "MISSING"
    elif len(assertions) > 1:
        reason = "CONFLICT"
    elif assertions != {(revision, value)}:
        reason = "CHANGED"
    else:
        reason = "MATCH"
    return dict(subject=subject, source=source, expected_revision=revision, expected_value=value,
                evidence=sorted(current, key=lambda f: f["id"]), reason=reason)


def decide(packet):
    """Return a local verdict and prerequisite-first trace without mutating the packet."""
    result = dict(state="HOLD", authority="none", external_actions=0, fictional=True, trace=[])
    try:
        order = validate(packet)
    except ValueError as exc:
        return dict(result, reasons=[str(exc)])

    now, grant = packet["now"], packet["grant"]
    scope, facts = grant["scope"], packet["readback"]["facts"]
    changes = {k: dict(approved=scope[k], requested=packet["request"][k])
               for k in sorted(scope) if scope[k] != packet["request"][k]}
    reasons = ["CHANGED_" + k.upper() for k in changes]
    if not grant["issued"] <= now < grant["expiry"]:
        reasons.append("OUTSIDE_WINDOW")

    trace = result["trace"]
    blocked = set()
    for key in order:
        node = grant["dependencies"][key]
        row = inspect(facts, now, key, node["source"], node["revision"], node["value"])
        row["needs"] = sorted(node["needs"])
        row["blocked_by"] = sorted(blocked.intersection(node["needs"]))
        row["state"] = "WAIT" if row["blocked_by"] else "KEEP"
        if row["reason"] != "MATCH":
            row["state"] = "REOPEN"
        if row["state"] != "KEEP":
            blocked.add(key)
        trace.append(row)
    # The permissions register binds this ID to the entire reviewed grant.
    trace.append(inspect(facts, now, scope["grant_id"], "permissions", "issued",
                         fingerprint(grant), permission=True))
    reasons.extend(f"{row['subject']}:{row['reason']}" for row in trace if row["reason"] != "MATCH")
    result.update(now=now, issued=grant["issued"], expiry=grant["expiry"], changes=changes,
                  reasons=reasons, state="HOLD" if reasons else "PROCEED")
    return deepcopy(result)


def example():
    """Two sellers saw crew-7. The roster recorded only East's acceptance."""
    scope = dict(grant_id="G-17", promise="East-17", seller="seller-a", action="dispatch",
                 audience="east-site", purpose="installation", terms="east-v3", slot="crew-7")
    issued, expiry = "2027-04-05T09:00:00Z", "2027-04-05T12:00:00Z"
    grant = dict(scope=scope, issued=issued, expiry=expiry, root="release", dependencies={
        "release": dict(source="desk", revision="r4", value="ready", needs=["schedule", "site"]),
        "schedule": dict(source="planning", revision="s2", value="ready", needs=["crew-7"]),
        "crew-7": dict(source="roster", revision="c8", value="East-17", needs=[]),
        "site": dict(source="access", revision="a1", value="open", needs=[]),
    })

    def fact(subject, source, revision, value):
        return dict(id=subject + "-initial", subject=subject, source=source, revision=revision,
                    value=value, recorded_at=issued, valid_from=issued, valid_to=expiry)

    facts = [fact("crew-7", "roster", "c8", "East-17"),
             fact("schedule", "planning", "s2", "ready"),
             fact("site", "access", "a1", "open"),
             fact("release", "desk", "r4", "ready"),
             fact("G-17", "permissions", "issued", fingerprint(grant))]
    now = "2027-04-05T10:00:00Z"
    return dict(now=now, request=scope.copy(), grant=grant,
                readback=dict(complete_through=now, facts=facts))


def scenarios():
    yield "Accepted reservation", example()
    other = example()
    other["request"].update(seller="seller-b", promise="West-18")
    yield "Other seller tries East's grant", other
    altered = example()
    altered["request"]["terms"] = "east-v4"
    yield "Revised terms on the old grant", altered
    late = example()
    facts = late["readback"]["facts"]
    crew = next(f for f in facts if f["subject"] == "crew-7")
    crew["valid_to"] = "2027-04-05T09:15:00Z"
    facts.append(dict(crew, id="roster-correction", revision="c9", value="unavailable",
                      valid_from=crew["valid_to"], valid_to=late["grant"]["expiry"],
                      recorded_at="2027-04-05T09:59:00Z"))
    yield "Late roster correction", late
    withdrawn = example()
    facts = withdrawn["readback"]["facts"]
    permission = next(f for f in facts if f["subject"] == "G-17")
    facts.append(dict(permission, id="stop", value="withdrawn", revision="w1",
                      recorded_at="2027-04-05T09:45:00Z", valid_from="2027-04-05T09:45:00Z"))
    facts.append(dict(permission, id="new-inquiry", source="sales", value="interested",
                      recorded_at="2027-04-05T09:55:00Z", valid_from="2027-04-05T09:55:00Z"))
    yield "New inquiry after withdrawal", withdrawn


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", action="store_true", help="include the evidence for every check")
    args = parser.parse_args()
    results = {name: decide(packet) for name, packet in scenarios()}
    if args.records:
        print(json.dumps(results, indent=2, sort_keys=True))
    else:
        print("Fictional dispatch review | no live authority or external actions")
        for name, result in results.items():
            print(f"{result['state']:7}  {name}  {', '.join(result['reasons'])}".rstrip())
            nodes = [r for r in result["trace"] if "state" in r]
            if any(r["state"] != "KEEP" for r in nodes):
                print("         " + " | ".join(f"{r['subject']} {r['state']}" for r in nodes))
