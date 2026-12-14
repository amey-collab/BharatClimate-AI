"""Regression tests for the climate risk scoring helpers.

Run from the backend directory with:
    python -m unittest discover -s tests -v
"""
import unittest

from app.services.data_service import _risk_category, _risk_score


class RiskScoreTests(unittest.TestCase):
    def test_score_is_bounded(self):
        for values in (
            (-20, 0, 0, 1013),
            (25, 5, 12, 1013),
            (55, 200, 100, 950),
        ):
            with self.subTest(values=values):
                score = _risk_score(*values)
                self.assertGreaterEqual(score, 0)
                self.assertLessEqual(score, 100)

    def test_score_increases_with_extreme_heat(self):
        mild = _risk_score(20, 0, 0, 1013)
        hot = _risk_score(42, 0, 0, 1013)
        self.assertGreater(hot, mild)

    def test_score_increases_with_heavy_rain(self):
        dry = _risk_score(25, 0, 0, 1013)
        rainy = _risk_score(25, 80, 0, 1013)
        self.assertGreater(rainy, dry)

    def test_risk_category_boundaries(self):
        self.assertEqual(_risk_category(19.99), "Low")
        self.assertEqual(_risk_category(20), "Medium")
        self.assertEqual(_risk_category(44.99), "Medium")
        self.assertEqual(_risk_category(45), "High")

    def test_risk_score_is_rounded_to_two_decimals(self):
        score = _risk_score(28.123, 12.345, 14.567, 1008.9)
        self.assertEqual(score, round(score, 2))


if __name__ == "__main__":
    unittest.main()
