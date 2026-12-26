"""Check one fictional branch correction or restoration against current consent."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

SIMULATION = dict(fictional=True, authority="none", external_actions=0)
ACTION_COST = 3


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("DUPLICATE")
    return obj


def read(path):
    with Path(path).open("rb") as stream:
        data = stream.read(65537)
    if len(data) > 65536:
        raise ValueError("SIZE")
    return json.loads(data, object_pairs_hook=unique)


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def require(condition, code):
    if not condition:
        raise ValueError(code)


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), "FIELDS")


def identifiers(*values):
    require(all(type(v) is str and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,47}", v)
                for v in values), "IDENTIFIER")


def stamp(value):
    require(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                                               value), "CLOCK")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def validate(packet):
    fields(packet, "schema request approval current")
    require(packet["schema"] == "fictional-consent/1", "SCHEMA")
    req, grant, now = packet["request"], packet["approval"], packet["current"]
    fields(req, "task_key owner action actor scope arguments evidence_revision policy_revision cost")
    fields(grant, "request reviewer issued expiry cost_limit approved")
    fields(now, "now actor scope owner required_reviewer policy_revision cost_limit revoked evidence")
    args = req["arguments"]
    fields(args, "deal before after")
    identifiers(req["task_key"], req["evidence_revision"], *args.values(), grant["reviewer"],
                now["required_reviewer"])
    require(req["action"] in ("correct", "restore") and args["before"] != args["after"], "ACTION")
    require(grant["approved"] is True and now["revoked"] is False, "NO_CONSENT")
    require(digest(req) == digest(grant["request"]), "CHANGED_REQUEST")
    for key in ("actor", "scope", "owner", "policy_revision"):
        identifiers(req[key])
        require(req[key] == now[key], "CHANGED_" + key.upper())
    require(req["policy_revision"] == "desk-1", "POLICY")
    require(grant["reviewer"] == now["required_reviewer"] != req["actor"], "REVIEWER")
    require(stamp(grant["issued"]) <= stamp(now["now"]) < stamp(grant["expiry"]), "EXPIRED")
    require(type(req["cost"]) is int and req["cost"] == ACTION_COST
            and all(type(limit) is int and ACTION_COST <= limit <= 1000
                    for limit in (grant["cost_limit"], now["cost_limit"])), "COST")
    evidence = now["evidence"]
    require(evidence is not None, "MISSING_EVIDENCE")
    fields(evidence, "scope deal revision branch")
    require(evidence == dict(scope=req["scope"], deal=args["deal"], revision=req["evidence_revision"],
                             branch=args["before"]), "STALE_EVIDENCE")


def decide(packet):
    result = dict(schema="simulation-policy/1", state="HOLD", next_owner="branch-controller", **SIMULATION)
    try:
        validate(packet)
    except (TypeError, ValueError, OverflowError) as exc:
        code = str(exc)
        result["reason"] = code if re.fullmatch("[A-Z_]+", code) else "INVALID"
        return result
    req, grant = packet["request"], packet["approval"]
    return dict(result, state="SIMULATE", reason="MATCH", next_owner=None, task_key=req["task_key"],
                owner=req["owner"], reviewer=grant["reviewer"], expiry=grant["expiry"],
                request_sha256=digest(req), approval_sha256=digest(grant),
                context_sha256=digest(packet["current"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    try:
        decision = decide(read(parser.parse_args().packet))
    except (OSError, ValueError, RecursionError):
        decision = dict(state="INVALID", **SIMULATION)
    print(json.dumps(decision, indent=2))
    raise SystemExit({"SIMULATE": 0, "HOLD": 3, "INVALID": 2}[decision["state"]])
