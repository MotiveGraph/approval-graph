"""One scoped timeline and a bounded, acyclic approval dependency index."""
from collections import defaultdict
import hashlib
import json
import re

from .approval_impact import clock, downstream
from .contract import fields, mapping, require, sequence

TYPES = dict(owner="seller", reviewer="role", price_minor="minor", seats="quantity",
             quote="revision", policy="revision", unit="unit", options="options",
             schedule="schedule", expiry="instant", sso="boolean", marketing="boolean")
MAX_PATHS = 4096


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def token(key):
    require(type(key) is str and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", key), "TOKEN")
    return key


def check_value(name, value):
    kind = TYPES[name]
    if kind == "seller":
        require(type(value) is str and re.fullmatch("seller-[0-9a-f]{24}", value), "OWNER")
    elif kind in ("role", "revision"):
        token(value)
    elif kind == "instant":
        clock(value)
    elif kind == "unit":
        require(value in ("USD-cent", "EUR-cent", "CAD-cent", "GBP-penny"), "UNIT")
    elif kind == "boolean":
        require(type(value) is bool, "BOOLEAN")
    elif kind == "minor":
        require(type(value) is int and 0 <= value < 10**14, "PRICE")
    elif kind == "quantity":
        require(type(value) is int and 0 < value < 10**6, "QUANTITY")
    else:
        require(type(value) is dict and 1 <= len(value) <= 32, "SET")
        for key, row in value.items():
            token(key)
            if kind == "schedule":
                fields(row, "start end")
                require(clock(row["start"]) < clock(row["end"]), "SLOT")
            else:
                fields(row, "revision price_minor rival")
                token(row["revision"])
                check_value("price_minor", row["price_minor"])
                require(type(row["rival"]) is bool, "RIVAL")


def same_case(data, reference):
    require(all(data[k] == reference[k] for k in ("entity", "scope")), "SCOPE")


def index(packet):
    fields(packet, "schema scope entity revisions quarantine state authority external_actions sha256")
    require(packet["schema"] == "fact-revisions/1" and packet["state"] == "REVIEW"
            and packet["authority"] == "none" and type(packet["external_actions"]) is int
            and packet["external_actions"] == 0 and packet["quarantine"] == [], "FACT_SOURCE")
    require(packet["sha256"] == digest({k: v for k, v in packet.items() if k != "sha256"}), "FACT_DIGEST")
    require(re.fullmatch("[0-9a-f]{64}", packet["scope"])
            and re.fullmatch("deal-[0-9a-f]{24}", packet["entity"]), "IDENTITY")
    by_fact, ids = defaultdict(list), set()
    for i, row in enumerate(sequence(packet["revisions"], 1000, 1), 1):
        fields(row, "id scope entity predicate type value valid_from valid_to observed_at supersedes evidence_ref")
        same_case(row, packet)
        name = token(row["predicate"])
        require(name in TYPES and row["type"] == TYPES[name], "FACT_TYPE")
        check_value(name, row["value"])
        require(token(row["id"]) not in ids, "DUPLICATE")
        ids.add(row["id"])
        pointer = row["evidence_ref"]
        fields(pointer, "record cut_id sha256")
        token(pointer["cut_id"])
        require(type(pointer["record"]) is int and pointer["record"] == i
                and re.fullmatch("[0-9a-f]{64}", pointer["sha256"]), "EVIDENCE")
        start = clock(row["valid_from"])
        require(row["valid_to"] is None or start < clock(row["valid_to"]), "INTERVAL")
        clock(row["observed_at"])
        by_fact[name].append(row)
    for chain in by_fact.values():
        chain.sort(key=lambda r: r["observed_at"])
        previous = None
        for row in chain:
            require(row["supersedes"] == (previous["id"] if previous else None)
                    and (not previous or row["observed_at"] > previous["observed_at"]), "LINEAGE")
            previous = row
    return by_fact


def snapshot(history, valid_at, known_at):
    clock(valid_at)
    clock(known_at)
    facts, corrections = {}, []
    for name, chain in sorted(history.items()):
        for row in chain:
            if row["observed_at"] > known_at:
                break
            if row["supersedes"]:
                corrections.append(dict(relation="corrects", status="asserted", revision=row["id"],
                                        prior=row["supersedes"], evidence_ref=row["evidence_ref"]))
            if row["valid_from"] <= valid_at and (not row["valid_to"] or valid_at < row["valid_to"]):
                facts[name] = row
    return dict(valid_at=valid_at, known_at=known_at, facts=facts, corrections=corrections)


def paths_for(book, history):
    """Index every declared path, including alternate paths to the same node."""
    rules = mapping(book, "approvals", "edges", 128, 1)
    require(not rules.keys() & TYPES.keys(), "NAME_COLLISION")
    parents = {key: set() for key in rules}
    for key, rule in rules.items():
        seen = set()
        for edge in sequence(rule["edges"], 64, 1):
            fields(edge, "from relation status")
            source, relation = token(edge["from"]), edge["relation"]
            require(source not in seen and edge["status"] in ("asserted", "confirmed", "inferred"), "EDGE")
            seen.add(source)
            if relation == "depends_on":
                require(source in rules, "UNKNOWN_APPROVAL")
                parents[key].add(source)
            else:
                require(source in history and source != "reviewer" and
                        (relation == "owns" if source == "owner" else
                         relation in ("supports", "restricts", "contradicts")), "FACT_EDGE")
    # Reuse the existing traversal for ordering and cycle detection.
    ordered = downstream({k: {"owner": None} for k in rules}, dict.fromkeys(rules, False), parents)
    paths, count = defaultdict(list), 0
    for key in ordered:
        for edge in sorted(rules[key]["edges"], key=lambda e: e["from"]):
            source = edge["from"]
            prefixes = paths[source] if source in rules else [dict(fact=source, steps=[])]
            for prefix in prefixes:
                count += 1
                require(count <= MAX_PATHS and len(prefix["steps"]) < 24, "PATH_LIMIT")
                step = dict(approval=key, relation=edge["relation"], status=edge["status"])
                paths[key].append(dict(fact=prefix["fact"], steps=prefix["steps"] + [step]))
    return paths


def expired(view):
    expiry = view["facts"].get("expiry")
    return bool(expiry and max(view["valid_at"], view["known_at"]) >= expiry["value"])


def overlay(after, scenario, book):
    fields(scenario, "schema scope entity changes")
    same_case(scenario, book)
    changes = scenario["changes"]
    require(scenario["schema"] == "context-scenario/1" and type(changes) is dict and changes
            and changes.keys() <= after["facts"].keys(), "SCENARIO")
    simulated = after["facts"].copy()
    for name, value in changes.items():
        check_value(name, value)
        # Never attribute a hypothetical value to the actual source record.
        simulated[name] = dict(predicate=name, type=TYPES[name], value=value,
                               scenario_sha256=digest(scenario), replaces=simulated[name]["id"])
    return dict(after, facts=simulated)


def query(packet, book, mode, valid_at, known_at, *, target=None, scenario=None, prior=None):
    require(mode in ("as-of", "impact", "why", "what-if") and (target is not None) == (mode == "why")
            and (scenario is not None) == (mode == "what-if")
            and (prior is None or mode == "impact"), "QUERY")
    history = index(packet)
    fields(book, "schema scope entity complete baseline approvals")
    same_case(book, packet)
    require(book["schema"] == "context-register/1" and book["complete"] is True, "REGISTER")
    baseline = book["baseline"]
    fields(baseline, "valid_at known_at facts_sha256")
    paths = paths_for(book, history)
    after = snapshot(history, valid_at, known_at)
    result = dict(schema="decision-context/1", query=mode, scope=packet["scope"], entity=packet["entity"],
                  authority="none", external_actions=0, simulation=mode == "what-if", state="REVIEW")
    if mode == "as-of":
        return dict(result, after=after)
    require(known_at >= baseline["known_at"], "BEFORE_REVIEW")
    before = snapshot(history, baseline["valid_at"], baseline["known_at"])
    require(digest(before["facts"]) == baseline["facts_sha256"] and not expired(before), "STALE_BASELINE")
    required = {p["fact"] for group in paths.values() for p in group} | {"reviewer"}
    require(required <= before["facts"].keys(), "INCOMPLETE_BASELINE")
    if scenario is not None:
        # Compare a hypothetical with the same clocks' actual observation.
        before, after = after, overlay(after, scenario, book)
    require("reviewer" in after["facts"], "NO_REVIEWER")
    changed = {name for name in required - {"reviewer"}
               if name not in after["facts"] or name not in before["facts"]
               or before["facts"][name]["value"] != after["facts"][name]["value"]}
    if expired(after) != expired(before):
        changed.add("expiry")
    if target is not None:
        require(target in paths, "UNKNOWN_TARGET")
        paths = {target: paths[target]}
    affected, unaffected, tasks, explanations = [], [], [], {}
    reviewer = after["facts"]["reviewer"]["value"]
    for key in sorted(paths):
        explanations[key] = [dict(p, changed=p["fact"] in changed) for p in paths[key]]
        causes = sorted({p["fact"] for p in explanations[key] if p["changed"]})
        if not causes:
            unaffected.append(key)
            continue
        affected.append(key)
        if mode == "impact":
            identity = ["context-task/1", book["scope"], book["entity"], key]
            tasks.append(dict(approval=key, task_key=digest(identity), reviewer=reviewer,
                              causes=causes, human_gate=True))
    result.update(before=before, after=after, register_sha256=digest(book), affected=affected,
                  unaffected=unaffected, paths=explanations, tasks=tasks, expired=expired(after),
                  state="HOLD" if affected else "REVIEW")
    keys = [t["task_key"] for t in tasks]
    if prior is not None:
        require(type(prior) is dict and prior.get("new_task_keys") in ([], keys)
                and digest({k: v for k, v in prior.items() if k not in ("new_task_keys", "sha256")}) == digest(result)
                and prior.get("sha256") == digest({k: v for k, v in prior.items() if k != "sha256"}), "REPLAY")
    result.update(new_task_keys=[] if prior is not None else keys)
    return dict(result, sha256=digest(result))
