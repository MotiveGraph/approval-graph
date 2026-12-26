"""Exercise the fictional renewal review from original sources, including drift."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--reply-dir", required=True, type=Path)
parser.add_argument("--desk-dir", required=True, type=Path)
args = parser.parse_args()
sys.path.insert(0, str(ROOT))
from renewal_review import replay
sys.path.insert(0, str(args.reply_dir.resolve()))
import renewal_evidence as e
sys.path.insert(0, str(args.desk_dir.resolve()))
import renewal_options as desk

source_path = args.reply_dir / "example/renewal.json"
plan_path = args.desk_dir / "examples/renewal.json"
transfer_path = ROOT / "examples/renewal.json"
source, policy, transfer = map(e.read, (source_path, plan_path, transfer_path))
result = replay(e, desk, source, policy, transfer)
assert result["state"] == "HOLD" and result["reviewer"] == "desk-b"
first, revised, recheck, handoff = result["events"]
assert first["event"] == "first_notice" and revised["event"] == "amendment"
assert revised["reopened"] == ["pricing", "terms"]
assert revised["reasons"] == {"pricing": ["quote"], "terms": ["pricing"]}
assert recheck["reopened"] == ["availability", "terms"] and recheck["facts"]["too_late"] == ["late"]
assert handoff["reopened"] == [] and handoff["facts"] == recheck["facts"]
assert handoff["reviewer"] != recheck["reviewer"] and handoff["event"] == "transfer"
for event in result["events"]:
    assert event["case_id"] == "R-17" and event["task_key"] == result["task_key"]
    assert event["owner"] == "seller-a" and event["facts"]["marketing_status"] == "opt-out"
    assert event["authority"] == "none" and event["human_gate"] and event["external_actions"] == 0
    assert event["requests"] == result["evidence_request"]["outstanding"]
request, = result["evidence_request"]["outstanding"]
assert request["citation"]["document"] == "notice-17" and request["citation"]["line"] == 6
assert request["channel"] == "email" and request["need"] == "SIGNED_EXCEPTION_DISPOSITION"


def amend(new_line):
    data = deepcopy(source)
    doc = data["cases"][0]["documents"][1]
    doc["text"] = "Effective 2027-02-21.\n" + new_line
    rules = dict(policy, source_sha256=e.digest(data))
    return replay(e, desk, data, rules, dict(transfer, plan_sha256=e.digest(rules)))


assert amend("Give 59 days notice.")["events"][1]["reopened"] == ["notice", "terms"]
assert amend("Quote 12000 USD cents per seat.")["events"][1]["reopened"] == []
confirmed = amend("Exception allowing notice by email.")
assert confirmed["events"][1]["reopened"] == ["channel", "terms"]
assert confirmed["evidence_request"]["outstanding"] == [] and confirmed["human_gate"]
for update in (dict(case_id="R-09"), dict(owner="other"), dict(scope="other"),
               dict(plan_sha256="f" * 64), dict(latest_document="notice-17"),
               dict(transfer_on="2027-02-22"), dict(to_reviewer="desk-a")):
    try:
        replay(e, desk, source, policy, dict(transfer, **update))
    except ValueError:
        continue
    raise AssertionError(update)


def cli(code, *paths):
    command = [sys.executable, "-I", "-B", "-S", ROOT / "renewal_review.py",
               "--reply-dir", args.reply_dir, "--desk-dir", args.desk_dir, *paths]
    run = subprocess.run(command, capture_output=True)
    assert run.returncode == code and not run.stderr, run.stderr
    payload = json.loads(run.stdout)
    assert payload["authority"] == "none" and payload["human_gate"]
    if code == 4:
        assert payload["state"] == "UNVERIFIED" and "events" not in payload
    return payload


assert cli(3, source_path, plan_path, transfer_path) == result
assert cli(3, source_path, plan_path, transfer_path, "--request-only")["outstanding"] == [request]
with TemporaryDirectory() as tmp:
    path = Path(tmp) / "changed.json"
    path.write_text('{"schema":1,"schema":2}', encoding="utf-8")
    cli(4, path, plan_path, transfer_path)
    altered = deepcopy(source)
    altered["cases"][0]["marketing"] = "unknown"
    path.write_text(json.dumps(altered), encoding="utf-8")
    cli(4, path, plan_path, transfer_path)
    rebound = Path(tmp) / "rebound.json"
    rebound.write_text(json.dumps(dict(policy, source_sha256=e.digest(altered))), encoding="utf-8")
    cli(4, path, rebound, transfer_path)
    altered["cases"][0]["documents"][1]["signed"] = False
    path.write_text(json.dumps(altered), encoding="utf-8")
    changed = dict(policy, source_sha256=e.digest(altered))
    rebound.write_text(json.dumps(changed), encoding="utf-8")
    register = Path(tmp) / "register.json"
    register.write_text(json.dumps(dict(transfer, plan_sha256=e.digest(changed))), encoding="utf-8")
    cli(4, path, rebound, register)
print("PASS replay, affected terms, stable opt-out, transfer, minimal request and source/plan drift")
