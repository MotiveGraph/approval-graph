"""Exercise declared dependencies, stale pins, a currency amendment and exact replay."""
from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commercial import Invalid, digest, impact

ROOT = Path(__file__).resolve().parent / "examples/commercial"
packet = json.loads((ROOT / "event.json").read_bytes())
book = json.loads((ROOT / "register.json").read_bytes())
report = impact(packet, book)
assert report["direct"] == ["coverage"] and report["indirect"] == ["release", "terms"]
assert report["unchanged_on_declared_facts"] == ["credit"] and len(set(report["new_task_keys"])) == 3
assert not impact(packet, book, report)["new_task_keys"]


def reject(event, approvals, prior=None):
    try:
        impact(event, approvals, prior)
    except Invalid:
        return
    raise AssertionError("unverified input accepted")


bad = deepcopy(packet)
bad["change"]["after"]["amount_minor"] += 1
reject(bad, book)
bad = deepcopy(book)
bad["approvals"][0]["requires"] = ["release"]
reject(packet, bad)
bad = deepcopy(book)
bad["cuts"]["current"]["revision"] += 1
reject(packet, bad)
bad = deepcopy(book)
bad["approvals"][0]["owner"] = "new-reviewer"
reject(packet, bad, report)
assert impact(packet, bad)["new_task_keys"] == report["new_task_keys"]
bad = deepcopy(book)
bad["approvals"][2]["facts"].pop("currency")
reject(packet, bad)
bad = deepcopy(packet)
bad["review"]["reviewed_by"] = "other"
reject(bad, book)

fx, register = deepcopy(packet), deepcopy(book)
change = fx["change"]
change["after"] = dict(change["before"], currency="EUR")
change["cuts"]["current"]["sha256"] = register["cuts"]["current"]["sha256"] = "8" * 64
event = digest({k: v for k, v in change.items() if k != "event"})
change["event"] = register["event"] = fx["review"]["event"] = event
register["review_sha256"] = digest(fx["review"])
other = impact(fx, register)
assert other["direct"] == ["credit"] and other["indirect"] == ["release"]
assert other["unchanged_on_declared_facts"] == ["coverage", "terms"]
print("Passed commercial fact scope, replay, currency, reviewer changes, stale and cyclic evidence.")
