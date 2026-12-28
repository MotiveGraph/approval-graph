"""Compare full and selective replay of the pinned fictional deal-replay/v1 export."""

import argparse
from collections import Counter
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns


EXPORT_SHA256 = "d99925d01860103f44151b449a5ed728380b5eab43bbbf5033aec4e3d5892e50"
OFFICES = ("East", "Harbor")
RULES = ("pricing", "sso", "forecast", "task", "outreach")
# Ordered closure, including decisions that consume the two review results.
IMPACT = {
    "seats": ("pricing", "forecast", "task"),
    "rate": ("pricing", "forecast", "task"),
    "pricing": ("pricing", "forecast", "task"),
    "sso": ("sso", "forecast", "task"),
    "security": ("sso", "forecast", "task"),
    "stage": ("forecast",),
    "task": ("task",),
    "identity": ("outreach",),
    "permission": ("outreach",),
}


@dataclass(frozen=True)
class Case:
    name: str
    valid_at: str
    known_at: str
    events: tuple
    base: str | None = None


@dataclass
class Result:
    evidence: dict
    answers: dict
    evaluated: list


def load(path):
    # The byte pin covers schema, lineage, fixed-width UTC clocks and labels.
    if not path.is_file():
        raise ValueError("expected a regular file")
    with path.open("rb") as stream:
        raw = stream.read(1_048_577)
    if sha256(raw).hexdigest() != EXPORT_SHA256:
        raise ValueError("expected the exact deal-replay/v1 export (SHA-256 mismatch)")
    cases, labels = [], {}
    for family in json.loads(raw)["families"]:
        base = family["id"]
        cut = family["valid_at"], family["known_at"]
        events = tuple(family["events"])
        cases.append(Case(base, *cut, events))
        labels[base] = family["expected"], [], []
        for edit in family["variants"]:
            cases.append(Case(edit["id"], *cut, events + (edit["event"],), base))
            labels[edit["id"]] = edit["expected"], edit["required"], edit["forbidden"]
    return cases, labels


def same_event(left, right):
    # JSON types matter even when Python compares True equal to 1.
    return left is right or json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def unique(events):
    rows = {}
    for row in events:
        key = row["id"]
        if key in rows:
            if not same_event(rows[key], row):
                raise ValueError("conflicting retry")
        else:
            rows[key] = row
    return rows


def project(case, rows, prior=None):
    facts = prior.copy() if prior is not None else {}
    changed = set()
    for row in rows:
        if (row["recorded_at"] > case.known_at or row["valid_from"] > case.valid_at
                or (row["valid_to"] is not None and row["valid_to"] <= case.valid_at)):
            continue
        fields = [row["field"]]
        if row["field"] == "permission" and row["value"] == "REVOKED":
            fields.append("withdrawal")
        for field in fields:
            key = row["office"], field
            if key not in facts or row["revision"] > facts[key]["revision"]:
                facts[key] = row
                if prior is not None:
                    changed.add((row["office"], row["field"]))
    return facts, changed


def evaluate(result, office, rule):
    """One call computes exactly one answer. Downstream rules read cached reviews."""
    result.evaluated.append(f"{office}.{rule}")

    def value(field):
        return result.evidence[office, field]["value"]

    if rule in ("pricing", "sso"):
        refs = value("pricing" if rule == "pricing" else "security")
        intact = all(result.evidence[office, key]["revision"] == rev for key, rev in refs.items())
        return "KEEP" if intact else "REOPEN"
    if rule == "outreach":
        permitted = (value("identity") == "VERIFIED" and value("permission") == "GRANTED"
                     and (office, "withdrawal") not in result.evidence)
        return "REVIEW" if permitted else "HOLD"
    price_ok = result.answers[f"{office}.pricing"] == "KEEP"
    sso_ok = result.answers[f"{office}.sso"] == "KEEP"
    if rule == "forecast":
        if value("stage") == "LOST":
            return "OMIT"
        return "COMMIT" if value("stage") == "COMMIT" and price_ok and sso_ok else "PIPELINE"
    if rule == "task":
        if not price_ok:
            return "REPRICE"
        return value("task") if sso_ok else "SECURE"
    raise ValueError("unknown decision")


def replay(cases, selective):
    results, bases = {}, {}
    for case in cases:
        rows = unique(case.events)
        if selective and case.base is None:
            bases[case.name] = case, rows
        if selective and case.base is not None:
            if case.base not in bases:
                raise ValueError("missing base history")
            source, original = bases[case.base]
            if (case.valid_at, case.known_at) != (source.valid_at, source.known_at):
                raise ValueError("cannot reuse decisions across different cutoffs")
            if len(rows) != len(original) + 1 or any(
                    not same_event(row, rows.get(key)) for key, row in original.items()):
                raise ValueError("expected the unchanged base plus one event")
            base = results[case.base]
            # Each alternative extends its own immutable starting history by one row.
            extra, = rows.keys() - original.keys()
            facts, changed = project(case, [rows[extra]], base.evidence)
            result = Result(facts, base.answers.copy(), [])
            for office, field in changed:
                for rule in IMPACT[field]:
                    result.answers[f"{office}.{rule}"] = evaluate(result, office, rule)
        else:
            facts, _ = project(case, rows.values())
            result = Result(facts, {}, [])
            for office in OFFICES:
                for rule in RULES:
                    result.answers[f"{office}.{rule}"] = evaluate(result, office, rule)
        results[case.name] = result
    return results


def audit_evidence(case, result):
    """Check the actual selected rows independently, including prior withdrawals."""
    visible = {}
    for row in sorted(case.events, key=lambda r: r["revision"]):
        if row["valid_to"] is not None and case.valid_at >= row["valid_to"]:
            continue
        if row["valid_from"] <= case.valid_at and row["recorded_at"] <= case.known_at:
            office = row["office"]
            visible[office, row["field"]] = row
            if row["field"] == "permission" and row["value"] == "REVOKED":
                visible[office, "withdrawal"] = row
    errors = {}
    for key in result.evidence.keys() | visible.keys():
        row = result.evidence.get(key)
        if row != visible.get(key):
            errors[".".join(key)] = (row or {}).get("id")
    stale = []
    for office in OFFICES:
        for decision, review in (("pricing", "pricing"), ("sso", "security")):
            key = f"{office}.{decision}"
            bound = visible[office, review]["value"]
            current = {field: visible[office, field]["revision"] for field in bound}
            if result.answers.get(key) == "KEEP" and bound != current:
                stale.append(key)
    return errors, stale


def score(cases, labels, results):
    counts = Counter(base_evaluations=0, variant_evaluations=0, misses=0,
                     unnecessary_changes=0, wrong_decisions=0, stale_approvals=0,
                     future_evidence=0, evidence_mismatches=0)
    failures = []
    for case in cases:
        result = results[case.name]
        expected, required, forbidden = labels[case.name]
        actual = result.answers
        wrong = {k: [expected.get(k), actual.get(k)] for k in expected.keys() | actual.keys()
                 if k not in expected or k not in actual or expected[k] != actual[k]}
        changed = set()
        if case.base is not None:
            before = results[case.base].answers
            changed = {k for k in before if actual.get(k) != before[k]}
        missed = sorted(set(required) - changed)
        unnecessary = sorted(changed.intersection(forbidden))
        errors, stale = audit_evidence(case, result)
        future = {row["id"] for row in result.evidence.values()
                  if row["recorded_at"] > case.known_at or row["valid_from"] > case.valid_at}
        counts["variant_evaluations" if case.base else "base_evaluations"] += len(result.evaluated)
        counts.update(misses=len(missed), unnecessary_changes=len(unnecessary),
                      wrong_decisions=len(wrong), stale_approvals=len(stale),
                      future_evidence=len(future), evidence_mismatches=len(errors))
        if wrong or missed or unnecessary or errors or stale or future:
            failures.append(dict(id=case.name, wrong=wrong, missed=missed, unnecessary=unnecessary,
                                 evidence=errors, stale=stale, future=sorted(future)))
    counts["evaluations"] = counts["base_evaluations"] + counts["variant_evaluations"]
    return dict(counts), failures


def trace(case, results):
    result = results[case.name]
    return dict(id=case.name, base=case.base, valid_at=case.valid_at, known_at=case.known_at,
                answers=result.answers, evaluated=result.evaluated,
                evidence={".".join(key): row["id"] for key, row in result.evidence.items()})


def compare(cases, labels, records=False):
    methods = ("full", "selective")
    # One warm-up per method also supplies the reference for repeatability checks.
    runs = {m: replay(cases, m == "selective") for m in methods}
    retries = [replace(c, events=tuple(reversed(c.events)) + c.events) for c in cases]
    failures, scores = [], {}
    for method, results in runs.items():
        scores[method], errors = score(cases, labels, results)
        failures.extend(dict(method=method, **error) for error in errors)
        repeated = replay(retries, method == "selective")
        for name, result in results.items():
            if repeated[name] != result:
                failures.append(dict(method=method, id=name, error="reordered retries"))
    for name, full in runs["full"].items():
        other = runs["selective"][name]
        if (full.answers, full.evidence) != (other.answers, other.evidence):
            failures.append(dict(id=name, error="methods disagree"))

    samples = {m: [] for m in methods}
    for i in range(10):
        for method in (methods if i % 2 == 0 else methods[::-1]):
            start = perf_counter_ns()
            measured = replay(cases, method == "selective")
            samples[method].append(perf_counter_ns() - start)
            if measured != runs[method]:
                failures.append(dict(method=method, sample=i, error="unstable replay"))
            del measured
    for method, times in samples.items():
        scores[method].update(samples_ns=times, median_ns=median(times))

    bases = sum(c.base is None for c in cases)
    report = dict(state="FAIL" if failures else "PASS", export_sha256=EXPORT_SHA256,
                  python=platform.python_version(), system=platform.system(), bases=bases,
                  variants=len(cases) - bases, inputs=len(cases), methods=scores,
                  required=sum(len(required) for _, required, _ in labels.values()),
                  forbidden=sum(len(forbidden) for _, _, forbidden in labels.values()),
                  failures=failures)
    example = runs["selective"]
    before, after = example["seat-correction"], example["seat-correction-a"]
    report["seat_correction"] = dict(
        seats=[r.evidence.get(("East", "seats"), {}).get("value") for r in (before, after)],
        withdrawal=after.evidence.get(("East", "withdrawal"), {}).get("id"),
        before=before.answers, after=after.answers, evaluated=after.evaluated)
    if records:
        report["records"] = {m: [trace(c, results) for c in cases] for m, results in runs.items()}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("export", type=Path, help="canonical CRM Diff JSON file")
    parser.add_argument("--records", action="store_true", help="include per-input decisions and evidence IDs")
    args = parser.parse_args()
    try:
        cases, labels = load(args.export)
        report = compare(cases, labels, args.records)
    except (OSError, ValueError) as exc:
        reason = "cannot read export" if isinstance(exc, OSError) else str(exc)
        print(json.dumps(dict(state="INVALID", reason=reason)), file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return 1 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
