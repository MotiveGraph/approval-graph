"""Challenge the fictional review against the local simulator and a broken restart."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reviewer_pack as pack


def check(simulator):
    report = pack.run(simulator)
    assert report["state"] == "REVIEW" and report["human_review"] is None
    assert report["authority"] == "none" and report["external_actions"] == 0
    rows = {r["case"]: r for r in report["cases"]}
    assert len(rows) == len(report["cases"]) == 16
    for row in rows.values():
        assert row["owner"] and row["evidence_request"] and row["finding"] == "verified"
    assert rows["late-correction"]["observed"]["preserved"] == ["security", "staffing"]
    assert rows["reopen-terms"]["owner"] == "desk-b"
    assert rows["override"]["observed"][1] == "CHANGED_REQUEST"
    assert rows["stale"]["observed"][1] == "STALE_EVIDENCE"
    for when, counts in (("before-dispatch", [0, 0, 0]), ("after-effect", [1, 1, 0])):
        row = rows["withdraw-" + when]["observed"]
        assert row["counts"] == counts and row["receipt"] is None
        assert row["stale"] == row["revoked"] == ["hold", "NO_CONSENT", "branch-controller"]
        for tool in ("prepare", "dispatch", "readback"):
            assert row["restarted"][tool] == [3, *row["revoked"]]
    assert rows["disputed-readback"]["observed"][0][0] == "uncertain"
    first, second = rows["separate-restoration"]["evidence"]["ledger"]
    assert first["receipt"] != second["receipt"] and first["operation_key"] == second["reverses"]
    assert first["state"] == "compensated" and second["state"] == "confirmed"
    # A lost withdrawal must fail the review even if the original process denied the action.
    with patch.object(pack, "restart", return_value=[3, "attempted", "READBACK_REQUIRED", None]):
        broken = pack.run(simulator)
    assert broken["state"] == "HOLD"
    assert [r["case"] for r in broken["cases"] if r["finding"] == "failed"] == [
        "withdraw-before-dispatch", "withdraw-after-effect"]
    print("Verified 16 fictional cases and rejected a simulated loss of withdrawal on restart.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delivery-dir", required=True, type=Path)
    sys.path.insert(0, str(parser.parse_args().delivery_dir.resolve()))
    import simulator
    check(simulator)
