"""Replay a fictional renewal through a reviewer transfer, without issuing approval."""
import argparse
from pathlib import Path
import sys

# Each input is a fact or an earlier review. Evaluate in dependency order.
DEPENDENCIES = {
    "pricing": ("quote",),
    "notice": ("renewal", "notice_days", "obligation"),
    "channel": ("exception", "unconfirmed"),
    "marketing": ("marketing_status",),
    "availability": ("expired", "too_late"),
    "terms": ("pricing", "notice", "channel", "availability"),
}


def impact(before, after):
    changes = {key: [key] for key in after if before is not None and before[key] != after[key]}
    paths = {}
    for decision, sources in DEPENDENCIES.items():
        reasons = [key for key in sources if key in changes]
        if reasons:
            paths[decision] = reasons
            changes[decision] = reasons
    return dict(reopened=sorted(paths), reasons=paths,
                unchanged=sorted(DEPENDENCIES.keys() - paths.keys()) if before is not None else [],
                initial=sorted(DEPENDENCIES) if before is None else [])


def facts(cut, snapshot, marketing):
    first = snapshot["trials"][0]
    values = {k: row["value"] for k, row in cut["terms"].items() if k != "effective"}
    values.setdefault("exception", None)
    values.update(marketing_status=marketing, expired=first["expired"],
                  too_late=sorted(k for k, row in first["options"].items() if "timing" in row["failed"]),
                  unconfirmed=sorted(r["channel"] for r in cut["requests"]))
    return values


def replay(e, desk, source, policy, transfer):
    report = desk.plan(e, source, policy)
    e.keys(transfer, "schema scope case_id owner latest_document plan_sha256 "
                     "from_reviewer to_reviewer transfer_on")
    name = e.identifier(transfer["case_id"])
    case = report["cases"][name]
    start = e.identifier(transfer["from_reviewer"])
    end = e.identifier(transfer["to_reviewer"])
    e.require(transfer["schema"] == "renewal-transfer/1" and transfer["scope"] == report["scope"]
              and transfer["plan_sha256"] == report["plan_sha256"] and transfer["owner"] == case["owner"]
              and transfer["latest_document"] == case["current"]["document"]
              and transfer["transfer_on"] == report["as_of"] and start != end, "TRANSFER")
    task = "renewal-" + e.digest([report["scope"], name, "terms"])[:24]
    events = []

    def record(event, cut, snapshot, reviewer):
        active = facts(cut, snapshot, case["marketing"])
        previous = events[-1]["facts"] if events else None
        events.append(dict(event=event, case_id=name, task_key=task, owner=case["owner"],
                           reviewer=reviewer, at=snapshot["at"], document=cut["document"],
                           notice_by=snapshot["notice_by"], facts=active, citations=cut["terms"],
                           requests=snapshot["requests"], state=snapshot["state"],
                           frontiers=[dict(seats=t["seats"], options=t["frontier"],
                                           minimal_conflict=t["minimal_conflict"]) for t in snapshot["trials"]],
                           **impact(previous, active), **e.GATE))

    for cut, edition in zip(case["evidence"], case["editions"], strict=True):
        record("amendment" if events else "first_notice", cut, edition, start)
    latest = case["evidence"][-1]
    # Clock drift belongs to the pre-transfer recheck, never to the new reviewer.
    record("recheck", latest, case["current"], start)
    record("transfer", latest, case["current"], end)
    current = events[-1]
    request = dict(scope=report["scope"], case_id=name, task_key=task, reviewer=end,
                   document=current["document"], source_sha256=report["source_sha256"],
                   outstanding=current["requests"], **e.GATE)
    return dict(schema="renewal-review/1", state=current["state"], case_id=name, task_key=task,
                scope=report["scope"], owner=case["owner"], reviewer=end,
                source_sha256=report["source_sha256"], plan_sha256=report["plan_sha256"],
                transfer_sha256=e.digest(transfer), marketing=case["marketing"], events=events,
                evidence_request=request, experiment=case["current"]["experiment"], **e.GATE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reply-dir", type=Path, required=True, help="Trusted Reply Desk source directory")
    parser.add_argument("--desk-dir", type=Path, required=True, help="Trusted Deal Desk source directory")
    parser.add_argument("source", type=Path)
    parser.add_argument("policy", type=Path)
    parser.add_argument("transfer", type=Path)
    parser.add_argument("--request-only", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.reply_dir.resolve()))
    import renewal_evidence as evidence
    sys.path.insert(0, str(args.desk_dir.resolve()))
    import renewal_options as options

    def run():
        result = replay(evidence, options, evidence.read(args.source), evidence.read(args.policy),
                        evidence.read(args.transfer))
        if args.request_only:
            return dict(schema="renewal-request/1", state=result["state"], **result["evidence_request"])
        return result

    raise SystemExit(evidence.emit(run))
