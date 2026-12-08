import math
import unittest

from studies.backtest_errors.summary import gap, ranking, rank_change, changed


class RankingTests(unittest.TestCase):
    def test_ties_and_undefined_are_not_reversals(self):
        for epsilon in (1e-10, 1e-6):
            for value in (-epsilon, 0, epsilon):
                self.assertEqual(ranking(value, epsilon), "tie")
            self.assertEqual(ranking(math.nextafter(epsilon, math.inf), epsilon), "momentum")
            self.assertEqual(ranking(math.nextafter(-epsilon, -math.inf), epsilon), "passive")
        self.assertIsNone(gap(None, 1))
        self.assertEqual(ranking(float("nan"), 1e-10), "undefined")
        self.assertEqual(rank_change("momentum", "passive"), "reversal")
        self.assertEqual(rank_change("tie", "passive"), "to_or_from_tie")
        self.assertEqual(rank_change("undefined", "passive"), "undefined")

    def test_no_fill_and_a_numerical_zero_are_distinct(self):
        self.assertTrue(changed(None, 0, "fill_price", {"relative": 0, "absolute": 0}))
