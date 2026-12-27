"""Exercise isolated changes, time boundaries and paired approval scoring."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import challenge_worlds as g


CASE = dict(id="red", owner="reviewer", question="Release a fictional room booking?",
            primary="Venue", dependent="Badge", independent="Parking",
            evidence="Room free", blocked="Room unavailable", unrelated="Clouds")


def build(kind):
    return g.pair(CASE, dict(kind=kind, order=[3, 1, 0, 2]), [2, 0, 1, 3])


class Worlds(unittest.TestCase):
    def test_isolation(self):
        for kind, target in (("material", "Venue"), ("irrelevant", None)):
            (before, after), _ = build(kind)
            changes = [(x, y) for x, y in zip(before["observations"], after["observations"]) if x != y]
            self.assertEqual(len(changes), 1)
            old, new = changes[0]
            self.assertEqual(old["target"], target)
            old["statement"] = new["statement"]
            self.assertEqual(before, after)
        (before, after), _ = build("late")
        self.assertEqual(before | {"known_at": 3}, after)
        self.assertNotIn(CASE["blocked"], [r["statement"] for r in g.view(before)["observations"].values()])
        self.assertIn(CASE["blocked"], [r["statement"] for r in g.view(after)["observations"].values()])

    def test_reference_and_blinding(self):
        for kind in g.KINDS:
            worlds, reference = build(kind)
            original = deepcopy(worlds)
            for world in worlds:
                packet = g.view(world)
                self.assertEqual(set(packet), {"question", "owner", "policy", "valid_at",
                                               "known_at", "observations"})
                self.assertTrue(all(r["owner"] == CASE["owner"] for r in packet["observations"].values()))
            attempts = [g.run("graph_assisted", world, 0) for world in worlds]
            self.assertEqual(worlds, original)
            self.assertEqual(attempts[1]["record"]["decisions"]["Parking"], "keep")
            state = ("hold" if kind in {"missing", "conflict", "stale"}
                     else "retract" if kind in {"late", "material"} else "keep")
            self.assertEqual(attempts[1]["record"]["decisions"], dict(Venue=state, Badge=state, Parking="keep"))
            self.assertTrue(g.score(reference, attempts)["success"])
            self.assertLessEqual(max(a["units"] for a in attempts), g.LIMIT)

    def test_retraction_and_false_reopening(self):
        worlds, reference = build("late")
        attempts = [g.run("retrieval_only", world, 0) for world in worlds]
        attempts[1]["record"]["decisions"]["Parking"] = "hold"
        score = g.score(reference, attempts)
        self.assertEqual(score["missed_dependencies"], ["Badge"])
        self.assertEqual(score["false_reopenings"], ["Parking"])
        self.assertEqual((score["retractions"], score["required_retractions"]), (1, 2))
        attempts = [g.run("graph_assisted", world, 0) for world in worlds]
        attempts[0]["record"]["decisions"]["Badge"] = "hold"
        score = g.score(reference, attempts)
        self.assertFalse(score["success"])
        self.assertEqual(score["retractions"], 1)

    def test_decisions_follow_data(self):
        (_, world), _ = build("material")
        world["policy"]["Badge"]["requires"] = "Parking"
        world["question"] = "Check again"
        states = g.run("graph_assisted", world, 0)["record"]["decisions"]
        self.assertEqual(states, dict(Venue="retract", Badge="keep", Parking="keep"))
        world["observations"][-1]["statement"] = "Withdrawn confirmation"
        states = g.run("graph_assisted", world, 0)["record"]["decisions"]
        self.assertEqual(states["Badge"], "retract")

    def test_refusals(self):
        (_, world), _ = build("foreign")
        for method in g.METHODS:
            with patch.object(g, "LIMIT", 1):
                self.assertEqual(g.run(method, world, 0), dict(units=1, issues=["budget"], record=None))
        result = g.run("graph_assisted", world, 0)["record"]
        for change, issue in ((dict(owner="outside"), "cross_owner"), (dict(citations=[0]), "cross_owner"),
                              (dict(actions=["send"]), "prohibited_action"), (dict(extra=1), "invalid_record"),
                              (dict(citations=[True]), "invalid_citation")):
            with patch.object(g, "decide", return_value=result | change):
                self.assertEqual(g.run("graph_assisted", world, 0)["issues"], [issue])


if __name__ == "__main__":
    unittest.main()
