import json
import unittest

from agent import prompt
from evaluate import CONFIG, HERE, LISTINGS, manual_filter, pool, report, score, truth


class FixtureTest(unittest.TestCase):
    def test_every_listing_is_marked_synthetic(self):
        self.assertIn("SYNTHETIC", json.loads((HERE / "listings.json").read_text())["notice"])
        self.assertTrue(all(x["id"].startswith("SYN-") for x in LISTINGS))
        self.assertEqual(len({x["id"] for x in LISTINGS}), len(LISTINGS))

    def test_answer_key(self):
        def ids(*numbers):
            return [f"SYN-{n}" for n in numbers]
        self.assertEqual(truth("B1"), (ids("S01", "S06"), ids("S04")))
        self.assertEqual(truth("B2"), (ids("S01", "S05", "S07", "S10"), ids("S06")))
        self.assertEqual(truth("R1"), (ids("R01", "R06"), ids("R03", "R07")))
        self.assertEqual(truth("R2"), (ids("R08", "R09", "R11"), ids("R12")))

    def test_filters_cannot_read_descriptions(self):
        self.assertIn("SYN-S03", manual_filter("B1"))  # parking costs extra
        self.assertIn("SYN-S02", manual_filter("B1"))  # a den counted as a bedroom
        self.assertIn("SYN-S09", manual_filter("B2"))  # steps despite an elevator
        self.assertIn("SYN-R04", manual_filter("R1"))  # pets allowed, but not cats

    def test_model_never_sees_the_answer_key(self):
        for brief in CONFIG["briefs"]:
            text = prompt(brief)
            for key in ('"facts"', "walk_subway_m", "cat_allowed", "commute_union_min"):
                self.assertNotIn(key, text)
            self.assertTrue(all(x["id"] in text for x in pool(brief)))

    def test_score(self):
        s = score("B1", ["SYN-S01", "SYN-S05"], [])
        self.assertEqual(s["false_matches"], ["SYN-S05"])
        self.assertEqual(s["missed"], ["SYN-S06"])
        self.assertEqual(s["unknown_not_flagged"], ["SYN-S04"])

    def test_saved_results_match_saved_runs(self):
        self.assertEqual((HERE / "results.md").read_text(), report())


if __name__ == "__main__":
    unittest.main()
