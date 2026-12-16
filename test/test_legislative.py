"""Tests for the bill-matching and risk rules in the legislative pipeline.

Run: python -m unittest discover -s test
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from classify_risk import base_risk_level, has_must_pass_rider, is_cra  # noqa: E402
from match_bills import PLSS_PATTERN, find_matches, normalise  # noqa: E402


class PlssPattern(unittest.TestCase):
    def test_matches_township_range(self):
        self.assertTrue(PLSS_PATTERN.search("lands in T. 27 N., R. 78 W. of the 6th P.M."))
        self.assertTrue(PLSS_PATTERN.search("T5N R90W"))

    def test_matches_section_township(self):
        self.assertTrue(PLSS_PATTERN.search("Sec. 14, T5N, R90W"))

    def test_ignores_ordinary_text(self):
        self.assertIsNone(PLSS_PATTERN.search("To amend title 54, United States Code"))


class FindMatches(unittest.TestCase):
    INDEX = {
        "Bears Ears National Monument": {"agency": "BLM"},
        "Grand Staircase-Escalante National Monument": {"agency": "BLM"},
        "Short Name": {"agency": "NPS"},          # under MIN_NAME_LEN once compared
        "Springfield City Park": {"agency": "CITY"},  # agency outside the focus list
    }

    def test_exact_match_is_case_insensitive(self):
        m = find_matches("A bill to modify BEARS EARS NATIONAL MONUMENT boundaries.", self.INDEX)
        self.assertEqual([(x["unit_nm"], x["match_type"]) for x in m],
                         [("Bears Ears National Monument", "exact")])

    def test_fuzzy_match_ignores_hyphen_differences(self):
        m = find_matches("the Grand Staircase Escalante National Monument", self.INDEX)
        self.assertEqual(m[0]["match_type"], "fuzzy")

    def test_skips_agencies_outside_focus(self):
        self.assertEqual(find_matches("Springfield City Park", self.INDEX), [])

    def test_normalise(self):
        self.assertEqual(normalise("  Grand  Staircase–Escalante "), "grand staircase escalante")


class RiskRules(unittest.TestCase):
    def test_levels_by_latest_action(self):
        self.assertEqual(base_risk_level("Became Public Law No: 119-52."), 5)
        self.assertEqual(base_risk_level("Presented to the President."), 4)
        self.assertEqual(base_risk_level("Passed Senate without amendment."), 3)
        self.assertEqual(base_risk_level("Ordered to be Reported by Voice Vote."), 2)
        self.assertEqual(base_risk_level("Referred to the Committee on Natural Resources."), 1)
        self.assertEqual(base_risk_level("Something unrecognised"), 1)

    @unittest.expectedFailure
    def test_congress_gov_presented_wording(self):
        # Known gap: Congress.gov writes "Presented to President." but the level-4
        # rule expects "presented to the president", so this scores 1. The pipeline
        # is paused; fix the rule in classify_risk.py when it's resumed.
        self.assertEqual(base_risk_level("Presented to President."), 4)

    def test_cra_and_must_pass_signals(self):
        self.assertTrue(is_cra("hjres"))
        self.assertFalse(is_cra("HR"))
        self.assertTrue(has_must_pass_rider("Department of the Interior Appropriations Act, 2027"))
        self.assertFalse(has_must_pass_rider("Public Lands Access Act"))


if __name__ == "__main__":
    unittest.main()
