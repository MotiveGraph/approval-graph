"""Offline regression checks for the fictional dispatch decision."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from execution import decide, example, fingerprint, scenarios


def fact(packet, subject):
    return next(f for f in packet["readback"]["facts"] if f["subject"] == subject)


class Dispatch(unittest.TestCase):
    def check(self, packet, *reasons):
        before = deepcopy(packet)
        result = decide(packet)
        self.assertEqual(packet, before)
        self.assertEqual(result["authority"], "none")
        self.assertEqual(result["external_actions"], 0)
        self.assertEqual(result["state"], "HOLD" if reasons else "PROCEED")
        self.assertEqual(result["reasons"], list(reasons))
        return {row["subject"]: row for row in result["trace"]}

    def test_example_and_independent_site(self):
        accepted, other, altered, late, withdrawn = [p for _, p in scenarios()]
        original = self.check(accepted)
        self.check(other, "CHANGED_PROMISE", "CHANGED_SELLER")
        self.check(altered, "CHANGED_TERMS")
        rows = self.check(late, "crew-7:CHANGED")
        self.assertEqual(rows["crew-7"]["state"], "REOPEN")
        self.assertEqual(rows["crew-7"]["evidence"][0]["id"], "roster-correction")
        for target, cause in (("schedule", "crew-7"), ("release", "schedule")):
            self.assertEqual(rows[target]["state"], "WAIT")
            self.assertEqual(rows[target]["blocked_by"], [cause])
        self.assertEqual(rows["site"], original["site"])
        self.assertEqual(rows["site"]["state"], "KEEP")
        self.check(withdrawn, "G-17:WITHDRAWN")

    def test_scope_and_grant_binding(self):
        for key in example()["request"]:
            with self.subTest(field=key):
                packet = example()
                packet["request"][key] = "other"
                self.check(packet, "CHANGED_" + key.upper())
        packet = example()
        packet["request"]["terms"] = packet["grant"]["scope"]["terms"] = "east-v4"
        self.check(packet, "G-17:CHANGED")
        prior = fact(packet, "G-17")
        packet["readback"]["facts"].append(dict(prior, id="reuse", valid_from=packet["now"],
                                                value=fingerprint(packet["grant"])))
        prior["valid_to"] = packet["now"]
        self.check(packet, "G-17:CONFLICT")

    def test_second_grant_still_needs_the_actual_reservation(self):
        packet = example()
        grant = packet["grant"]
        grant["scope"].update(seller="seller-b", grant_id="G-18", promise="West-18")
        packet["request"] = grant["scope"].copy()
        grant["dependencies"]["crew-7"]["value"] = "West-18"
        fact(packet, "G-17").update(subject="G-18", value=fingerprint(grant))
        self.check(packet, "crew-7:CHANGED")

    def test_window_and_freshness(self):
        packet = example()
        for row in packet["readback"]["facts"]:
            row.update(recorded_at="2027-04-05T08:00:00Z", valid_from="2027-04-05T08:00:00Z",
                       valid_to="2027-04-05T13:00:00Z")
        for now, reasons in (("2027-04-05T08:59:59Z", ["OUTSIDE_WINDOW"]),
                             (packet["grant"]["issued"], []),
                             ("2027-04-05T11:59:59Z", []),
                             (packet["grant"]["expiry"], ["OUTSIDE_WINDOW"])):
            packet["now"] = packet["readback"]["complete_through"] = now
            self.check(packet, *reasons)
        packet["readback"]["complete_through"] = "2027-04-05T11:59:59Z"
        self.check(packet, "STALE_READBACK")

    def test_late_contradiction_and_order(self):
        packet = example()
        original = self.check(packet)
        rival = dict(fact(packet, "crew-7"), id="rival", value="West-18",
                     recorded_at="2027-04-05T10:00:01Z")
        packet["readback"]["facts"].append(rival)
        self.assertEqual(self.check(packet), original)
        rival["recorded_at"] = packet["now"]
        rows = self.check(packet, "crew-7:CONFLICT")
        self.assertEqual([f["id"] for f in rows["crew-7"]["evidence"]], ["crew-7-initial", "rival"])
        before = decide(packet)
        packet["readback"]["facts"].reverse()
        nodes = packet["grant"]["dependencies"]
        packet["grant"]["dependencies"] = dict(reversed(nodes.items()))
        self.assertEqual(decide(packet), before)
        rival["valid_from"] = "2027-04-05T10:00:01Z"
        self.assertEqual(self.check(packet), original)

    def test_permission_withdrawal_persists(self):
        packet = example()
        permission = fact(packet, "G-17")
        packet["readback"]["facts"].append(dict(permission, id="withdrawal", value="withdrawn",
                                                valid_to=packet["now"], recorded_at=packet["now"]))
        self.check(packet, "G-17:WITHDRAWN")

    def test_each_subject_requires_a_current_authoritative_match(self):
        for subject in ("G-17", "release", "schedule", "site", "crew-7"):
            for field, value, reason in (("source", "sales", "MISSING"),
                                         ("revision", "new", "CHANGED"),
                                         ("valid_to", example()["now"], "MISSING"),
                                         ("value", "other", "CHANGED")):
                with self.subTest(subject=subject, field=field):
                    packet = example()
                    fact(packet, subject)[field] = value
                    self.check(packet, subject + ":" + reason)

    def test_incomplete_or_ambiguous_register(self):
        for needs, reason in ((["release"], "CYCLE"), (["unknown"], "EDGES"),
                              (["site", "site"], "EDGES"), ([], "ROOT")):
            packet = example()
            packet["grant"]["dependencies"]["schedule"]["needs"] = needs
            self.check(packet, reason)
        packet = example()
        packet["grant"]["dependencies"]["schedule"]["needs"].append("site")
        self.check(packet, "G-17:CHANGED")
        fact(packet, "G-17")["value"] = fingerprint(packet["grant"])
        self.check(packet)  # shared prerequisite, no cycle

    def test_malformed_inputs(self):
        self.check(None, "FIELDS")
        for key, value, reason in (("now", "2027-02-29T09:00:00Z", "CLOCK"),
                                   ("grant", None, "FIELDS"), ("extra", True, "FIELDS")):
            self.check(dict(example(), **{key: value}), reason)
        packet = example()
        packet["request"]["terms"] = True
        self.check(packet, "IDENTIFIER")
        packet = example()
        packet["readback"]["facts"].append(fact(packet, "crew-7").copy())
        self.check(packet, "DUPLICATE_FACT")
        packet = example()
        del fact(packet, "site")["valid_to"]
        self.check(packet, "FIELDS")


if __name__ == "__main__":
    unittest.main()
