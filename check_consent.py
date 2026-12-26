"""Exercise exact consent and evidence boundaries with fictional records."""
from copy import deepcopy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import consent


def run():
    original = consent.read(ROOT / "examples/consent.json")
    for fixture in ("consent", "compensation"):
        result = consent.decide(consent.read(ROOT / f"examples/{fixture}.json"))
        assert result["state"] == "SIMULATE" and result["external_actions"] == 0
    changes = {
        "request.task_key": "replacement", "request.action": "restore", "request.actor": "other",
        "request.scope": "all", "request.owner": "other", "request.arguments.after": "south",
        "request.arguments.before": "east", "request.arguments.deal": "R-18",
        "request.arguments.cc": "any", "request.cost": 3.0, "request.policy_revision": "desk-2",
        "approval.approved": 1, "approval.reviewer": "other", "approval.cost_limit": 2,
        "approval.request.cost": 3.0, "current.now": original["approval"]["expiry"],
        "current.scope": "all", "current.actor": "other", "current.owner": "other",
        "current.required_reviewer": "new", "current.policy_revision": "desk-2",
        "current.cost_limit": True, "current.revoked": True, "current.evidence": None,
        "current.evidence.revision": "map-8", "current.evidence.branch": "east",
        "current.evidence.scope": "other", "current.evidence.deal": "R-18",
    }
    for path, replacement in changes.items():
        packet = deepcopy(original)
        node = packet
        *keys, field = path.split(".")
        for key in keys:
            node = node[key]
        required = field in node
        node[field] = replacement
        decision = consent.decide(packet)
        assert decision["state"] == "HOLD" and decision["next_owner"], path
        if required:
            del node[field]
            assert consent.decide(packet)["state"] == "HOLD", path
    original["current"]["now"] = original["approval"]["issued"]
    assert consent.decide(original)["state"] == "SIMULATE"
    original["current"]["now"] = "2027-03-22T07:59:59Z"
    assert consent.decide(original)["state"] == "HOLD"
    print(f"Passed {len(changes)} edits and omissions, consent window and both fictional actions.")


if __name__ == "__main__":
    run()
