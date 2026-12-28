"""Regression checks for the offline deal replay. Pass the pinned JSON file."""

import argparse
from dataclasses import asdict, replace
from io import BytesIO
import json
from pathlib import Path
from random import Random
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deal_impact as graph


class DealImpact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.labels = graph.load(EXPORT)
        cls.index = {case.name: case for case in cls.cases}

    def test_entire_corpus_and_actual_calls(self):
        self.assertEqual(len(self.index), 160)
        self.assertEqual(sum(bool(keys) for _, keys, _ in self.labels.values()), 85)
        for selective, total in ((False, 1600), (True, 587)):
            with patch.object(graph, "evaluate", wraps=graph.evaluate) as calls:
                results = graph.replay(self.cases, selective)
            self.assertEqual(calls.call_count, total)
            observed = {}
            for call in calls.call_args_list:
                result, office, rule = call.args
                observed.setdefault(id(result), []).append(f"{office}.{rule}")
            for name, result in results.items():
                self.assertEqual(observed.get(id(result), []), result.evaluated, name)
                self.assertEqual(result.answers, self.labels[name][0], name)
                self.assertEqual(len(result.evaluated), len(set(result.evaluated)))
            counts, failures = graph.score(self.cases, self.labels, results)
            self.assertEqual(failures, [])
            self.assertEqual(counts["base_evaluations"], 400)
            self.assertEqual(counts["evaluations"], total)
            self.assertEqual(counts["variant_evaluations"], total - 400)

    def test_labels_are_reserved_for_scoring(self):
        cases, labels = graph.load(EXPORT)
        for case in cases:
            projection = json.dumps(asdict(case))
            for key in ("expected", "required", "forbidden"):
                self.assertNotIn(f'"{key}"', projection)
        labels["seat-correction-a"][0]["East.pricing"] = "KEEP"
        report = graph.compare(cases, labels)
        self.assertEqual(report["state"], "FAIL")
        self.assertEqual(report["seat_correction"]["after"]["East.pricing"], "REOPEN")
        self.assertEqual([f["method"] for f in report["failures"]], ["full", "selective"])

    def test_shuffled_retries(self):
        rng = Random(42)
        shuffled = []
        for case in self.cases:
            events = list(case.events) * 2
            rng.shuffle(events)
            shuffled.append(replace(case, events=tuple(events)))
        for selective in (False, True):
            original = graph.replay(self.cases, selective)
            self.assertEqual(original, graph.replay(shuffled, selective))
            base = self.index["seat-correction"]
            for conflict in (dict(value=9), dict(revision=True)):
                retry = base.events[0] | conflict
                with self.assertRaisesRegex(ValueError, "conflicting retry"):
                    graph.replay([replace(base, events=base.events + (retry,))], selective)
            # Conflicts must fail even if neither copy currently qualifies.
            future = self.index["missing-signature-a"]
            retry = future.events[-1] | dict(actor="other")
            with self.assertRaisesRegex(ValueError, "conflicting retry"):
                graph.replay([self.index[future.base], replace(future, events=(retry,) + future.events)],
                             selective)

    def test_reuse_requires_the_same_history_and_cutoffs(self):
        base, edit = self.cases[:2]
        for field in ("valid_at", "known_at"):
            with self.assertRaisesRegex(ValueError, "cutoffs"):
                graph.replay([base, replace(edit, **{field: "2027-01-08T00:00:01Z"})], True)
        for events in (edit.events[1:], (dict(edit.events[0], value=13),) + edit.events[1:],
                       (dict(edit.events[0], revision=True),) + edit.events[1:]):
            with self.assertRaisesRegex(ValueError, "unchanged base"):
                graph.replay([base, replace(edit, events=events)], True)
        with self.assertRaisesRegex(ValueError, "missing base"):
            graph.replay([edit], True)

    def test_recording_boundary_and_scope(self):
        base, edit = self.cases[:2]
        for selective in (False, True):
            earlier = [replace(c, known_at="2027-01-07T23:59:59Z") for c in (base, edit)]
            prior = graph.replay(earlier, selective)
            self.assertEqual(prior[base.name].answers, prior[edit.name].answers)
            self.assertEqual(prior[edit.name].evidence["East", "seats"]["value"], 12)
            current = graph.replay(self.cases[:4], selective)
            before, after = current[base.name], current[edit.name]
            self.assertEqual(after.evidence["East", "seats"]["value"], 9)
            self.assertEqual(after.answers["East.pricing"], "REOPEN")
            self.assertEqual(after.answers["East.sso"], "KEEP")
            self.assertEqual(after.answers["East.outreach"], "HOLD")
            for key in before.answers:
                if key.startswith("Harbor."):
                    self.assertEqual(before.answers[key], after.answers[key])
            # The other two alternatives start from twelve seats too.
            for name in ("seat-correction-b", "seat-correction-c"):
                self.assertEqual(current[name].evidence["East", "seats"]["value"], 12)
            if selective:
                self.assertEqual(after.evaluated, ["East.pricing", "East.forecast", "East.task"])
                self.assertEqual(prior[edit.name].evaluated, [])

    def test_revision_identity_permission_and_intervals(self):
        results = graph.replay(self.cases, True)
        # Identical rates, distinct revisions. A value comparison would retain a stale approval.
        old, new = results["fresh-approval"], results["fresh-approval-a"]
        self.assertEqual(old.evidence["East", "rate"]["value"], new.evidence["East", "rate"]["value"])
        self.assertEqual(new.answers["East.pricing"], "REOPEN")
        late = results["old-notice-a"]
        self.assertEqual(late.evidence["East", "permission"]["value"], "GRANTED")
        self.assertEqual(late.evidence["East", "withdrawal"]["value"], "REVOKED")
        self.assertEqual(late.answers["East.outreach"], "HOLD")
        for name in ("group-address", "duplicate-contact"):
            self.assertEqual(results[name].answers["East.outreach"], "HOLD")
        for name in ("discount-window-a", "contract-start-a", "missing-signature-a"):
            self.assertEqual(results[name].evaluated, [])
            self.assertEqual(results[name].evidence, results[self.index[name].base].evidence)
        self.assertEqual(results["discount-window-b"].answers["Harbor.pricing"], "REOPEN")

    def test_scorer_rejects_bad_dependency_and_evidence(self):
        with patch.dict(graph.IMPACT, seats=("task",)):
            results = graph.replay(self.cases, True)
        results["seat-correction-a"].answers["Harbor.pricing"] = "REOPEN"
        future = self.index["delayed-opt-out-b"]
        results[future.name].evidence["East", "permission"] = future.events[-1]
        counts, failures = graph.score(self.cases, self.labels, results)
        by_id = {failure["id"]: failure for failure in failures}
        self.assertEqual(by_id["seat-correction-a"]["stale"], ["East.pricing"])
        self.assertEqual(by_id["seat-correction-a"]["unnecessary"], ["Harbor.pricing"])
        self.assertEqual(by_id["seat-correction-a"]["missed"],
                         ["East.forecast", "East.pricing", "East.task"])
        self.assertEqual(by_id[future.name]["future"], [future.name])
        self.assertEqual(counts["future_evidence"], 1)
        self.assertEqual(counts["unnecessary_changes"], 1)
        self.assertGreater(counts["misses"], 0)
        self.assertGreater(counts["stale_approvals"], 0)

    def test_wrong_destination_even_when_change_set_matches(self):
        results = graph.replay(self.cases, True)
        results["seat-correction-a"].answers["East.task"] = "SECURE"
        counts, failures = graph.score(self.cases, self.labels, results)
        self.assertEqual(counts["misses"] + counts["unnecessary_changes"], 0)
        self.assertEqual(failures[0]["wrong"], {"East.task": ["REPRICE", "SECURE"]})

    def test_cli_and_byte_pin(self):
        with patch.object(Path, "open", return_value=BytesIO(EXPORT.read_bytes() + b"\n")):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                graph.load(EXPORT)
        command = [sys.executable, "-I", "-B", "-S", graph.__file__]
        bad = subprocess.run([*command, __file__], capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stdout, b"")
        self.assertIn("SHA-256", json.loads(bad.stderr)["reason"])
        report = json.loads(subprocess.check_output([*command, EXPORT, "--records"]))
        self.assertEqual(report["state"], "PASS")
        self.assertEqual((report["required"], report["forbidden"]), (144, 1056))
        for method in ("full", "selective"):
            self.assertEqual(len(report["records"][method]), 160)
            self.assertEqual(len(report["methods"][method]["samples_ns"]), 10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    EXPORT = parser.parse_args().export
    unittest.main(argv=[sys.argv[0]])
