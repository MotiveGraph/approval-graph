"""Check consent after a fictional Juniper ownership change."""
from copy import deepcopy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import consent


def check(packet, reason):
    result = consent.decide(packet)
    assert (result["authority"], result["external_actions"]) == ("none", 0)
    assert result["reason"] == reason, result
    if reason == "MATCH":
        assert result["state"] == "SIMULATE" and result["owner"] == packet["current"]["owner"]
    else:
        assert result["state"] == "HOLD" and result["next_owner"] == "branch-controller"


def main():
    packet = consent.read(ROOT / "examples/consent.json")
    request, current = packet["request"], packet["current"]
    request["arguments"]["deal"] = current["evidence"]["deal"] = "Juniper"
    request["owner"] = current["owner"] = "west-review"
    packet["approval"]["request"] = deepcopy(request)
    check(packet, "MATCH")

    current["owner"] = "east-review"
    check(packet, "CHANGED_OWNER")
    request["owner"] = current["owner"]
    check(packet, "CHANGED_REQUEST")

    # A new approval binds the receiving owner to the same deal and evidence.
    packet["approval"].update(request=deepcopy(request), issued=current["now"])
    check(packet, "MATCH")
    stale = deepcopy(packet)
    stale["current"]["evidence"]["revision"] = "map-8"
    check(stale, "STALE_EVIDENCE")
    duplicate = deepcopy(packet)
    duplicate["current"]["evidence"]["deal"] = "Juniper-copy"
    check(duplicate, "STALE_EVIDENCE")
    current["revoked"] = True
    check(packet, "NO_CONSENT")
    print("PASS Juniper: fresh approvals simulate, old owner, changed request, stale evidence and revocation hold")


if __name__ == "__main__":
    main()
