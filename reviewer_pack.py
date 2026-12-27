"""Collect fictional decision and recovery evidence for independent review."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(ROOT))
import consent
from motivegraph.approval_impact import read
from motivegraph.temporal import query


def finding(case, owner, request, expected, observed, **evidence):
    return dict(case=case, owner=owner, evidence_request=request, expected=expected,
                observed=observed, evidence=evidence,
                finding="verified" if expected == observed else "failed")


def graph_cases():
    facts = read(EXAMPLES / "context/facts.json")
    book = read(EXAMPLES / "context/register.json")
    valid = book["baseline"]["valid_at"]
    result = query(facts, book, "impact", valid, "2027-01-09T00:00:00Z")
    requests = {
        "forecast": "Retain the original forecast cut and the later correction receipt.",
        "outreach": "Show the opt-out source and evidence of suppression after transfer.",
        "ownership": "Reconcile the owner revision with the assignment register.",
        "pricing": "Obtain the revised signed seat count and unit price.",
        "terms": "Trace ownership and pricing to terms and request a new terms review.",
    }
    for task in result["tasks"]:
        yield finding("reopen-" + task["approval"], "desk-b", requests[task["approval"]],
                      ["desk-b", True], [task["reviewer"], task["human_gate"]],
                      task=task, impact_sha256=result["sha256"])
    yield finding("late-correction", "register-controller",
                  "Compare the dated register and both fact editions against the declared paths.",
                  dict(state="HOLD", affected=sorted(requests), tasks=sorted(requests),
                       preserved=["security", "staffing"], seats=[12, 9]),
                  dict(state=result["state"], affected=result["affected"],
                       tasks=[t["approval"] for t in result["tasks"]], preserved=result["unaffected"],
                       seats=[result[k]["facts"]["seats"]["value"] for k in ("before", "after")]),
                  register_sha256=result["register_sha256"], impact_sha256=result["sha256"])


def policy_cases(packet):
    for case, key, change, reason, request in (
        ("missing", "evidence", None, "MISSING_EVIDENCE", "Obtain the current branch and map revision."),
        ("stale", "evidence", dict(packet["current"]["evidence"], revision="map-8"),
         "STALE_EVIDENCE", "Reconcile map-8 with the approved map-7 and obtain a fresh decision."),
        ("expired", "now", packet["approval"]["expiry"], "EXPIRED", "Request a new dated approval."),
        ("reassigned", "required_reviewer", "desk-b", "REVIEWER", "Obtain the new reviewer's grant."),
        ("scope", "scope", "other", "CHANGED_SCOPE", "Match the source scope to the signed request."),
    ):
        edited = deepcopy(packet)
        edited["current"][key] = change
        result = consent.decide(edited)
        yield finding(case, "branch-controller", request, ["HOLD", reason, "branch-controller"],
                      [result[k] for k in ("state", "reason", "next_owner")],
                      context_sha256=consent.digest(edited["current"]))
    edited = deepcopy(packet)
    edited["request"]["arguments"]["after"] = "east"
    result = consent.decide(edited)
    yield finding("override", "branch-controller", "Require a new signed request for the east branch.",
                  ["HOLD", "CHANGED_REQUEST", "branch-controller"],
                  [result[k] for k in ("state", "reason", "next_owner")],
                  request_sha256=consent.digest(edited["request"]))


def summary(step):
    return [step["state"], step["reason"], step["next_owner"]]


def restart(simulator, folder, tool):
    run = subprocess.run(
        [sys.executable, "-I", "-B", "-S", simulator.__file__, "--approval-dir", ROOT,
         "--packet", EXAMPLES / "consent.json", "--folder", folder, "--tool", tool],
        capture_output=True, timeout=30)
    return [run.returncode, *summary(json.loads(run.stdout))]


def withdrawal(simulator, packet, interrupted):
    """Re-submit the original unrevoked snapshot from fresh interpreter processes."""
    revoked = deepcopy(packet)
    revoked["current"]["revoked"] = True
    denied = ["hold", "NO_CONSENT", "branch-controller"]
    with TemporaryDirectory() as folder:
        prepared = simulator.step(folder, consent, packet, "prepare")
        tool = "readback" if interrupted else "dispatch"
        if interrupted:
            attempt = simulator.step(folder, consent, packet, "dispatch", "after-effect")
            consent.require(attempt["reason"] == "INTERRUPTED", "INTERRUPTION")
        stop = simulator.step(folder, consent, revoked, tool)
        immediate = simulator.step(folder, consent, packet, tool)
        restarted = {t: restart(simulator, folder, t) for t in ("prepare", "dispatch", "readback")}
        row, = simulator.inspect(folder)
        counts = [row["provider"][k] for k in ("attempts", "effects", "polls")]
    expected = dict(prepared="prepared", revoked=denied, stale=denied,
                    restarted={t: [3, *denied] for t in ("prepare", "dispatch", "readback")},
                    counts=[1, 1, 0] if interrupted else [0, 0, 0],
                    state="attempted" if interrupted else "prepared", receipt=None)
    actual = dict(prepared=prepared["state"], revoked=summary(stop), stale=summary(immediate),
                  restarted=restarted, counts=counts, state=row["state"], receipt=row["receipt"])
    return finding("withdraw-after-effect" if interrupted else "withdraw-before-dispatch",
                   "integration-owner" if interrupted else "branch-controller",
                   ("Keep the attempt open. Obtain authorized readback and match the original key."
                    if interrupted else "Retain the withdrawal and ledger. Verify zero provider visits."),
                   expected, actual, operation_key=row["operation_key"], trail=row["trail"],
                   approval_sha256=consent.digest(packet["approval"]),
                   revoked_context_sha256=consent.digest(revoked["current"]))


def rollback(simulator, packet):
    restore = consent.read(EXAMPLES / "compensation.json")
    with TemporaryDirectory() as folder:
        simulator.step(folder, consent, packet, "prepare")
        simulator.step(folder, consent, packet, "dispatch", "after-effect")
        disputed = simulator.step(folder, consent, packet, "readback", "conflict")
        retry = simulator.step(folder, consent, packet, "dispatch")
        early = simulator.step(folder, consent, restore, "prepare")
        yield finding("disputed-readback", "integration-owner",
                      "Resolve the disputed receipt against the attempt before considering restoration.",
                      [["uncertain", "CHECK_PROVIDER", "integration-owner"],
                       ["hold", "READBACK_REQUIRED", "integration-owner"],
                       ["hold", "UNCONFIRMED_ORIGINAL", "integration-owner"]],
                      [summary(step) for step in (disputed, retry, early)])
        original = simulator.step(folder, consent, packet, "readback")
        for tool in ("prepare", "dispatch", "readback"):
            reversal = simulator.step(folder, consent, restore, tool)
        rows = simulator.inspect(folder)
    yield finding("separate-restoration", "branch-controller",
                  "Match both receipts, the inverse branches, independent grant and new map revision.",
                  dict(readbacks=["confirmed", "confirmed"], states=["compensated", "confirmed"],
                       linked=True, attempts=[1, 1], effects=[1, 1], receipts=True),
                  dict(readbacks=[original["state"], reversal["state"]], states=[r["state"] for r in rows],
                       linked=rows[1]["reverses"] == rows[0]["operation_key"],
                       attempts=[r["provider"]["attempts"] for r in rows],
                       effects=[r["provider"]["effects"] for r in rows],
                       receipts=all(r["receipt"] and r["receipt"] == r["provider"]["ref"] for r in rows)),
                  ledger=rows, restoration_sha256=consent.digest(restore["approval"]))


def run(simulator):
    packet = consent.read(EXAMPLES / "consent.json")
    rows = [*graph_cases(), *policy_cases(packet), withdrawal(simulator, packet, False),
            withdrawal(simulator, packet, True), *rollback(simulator, packet)]
    matched = len(rows) == 16 and all(r["finding"] == "verified" for r in rows)
    return dict(schema="reviewer-pack/1", **consent.SIMULATION, model=None, human_review=None,
                state="REVIEW" if matched else "HOLD",
                cases=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delivery-dir", required=True, type=Path, help="Trusted Delivery Recovery source")
    args = parser.parse_args()
    try:
        sys.path.insert(0, str(args.delivery_dir.resolve()))
        import simulator
        report = run(simulator)
    except (OSError, ImportError, LookupError, ValueError, TypeError, sqlite3.Error,
            RecursionError, subprocess.SubprocessError):
        report = dict(schema="reviewer-pack/1", **consent.SIMULATION, state="INVALID",
                      owner="integration-owner", evidence_request="Check both source editions and fixtures.")
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit({"REVIEW": 0, "HOLD": 3, "INVALID": 2}[report["state"]])
