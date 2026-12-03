import unittest
from finproj import amortize

class Examples(unittest.TestCase):
    def test_interest_free(self):
        result = amortize(1200, 0, 12, 3)
        self.assertAlmostEqual(result.monthly_payment, 100)
        self.assertAlmostEqual(result.remaining_balance, 900)
        self.assertAlmostEqual(result.interest_paid, 0)

    def test_first_month_end(self):
        result = amortize(1200, 0.12, 12, 1)
        self.assertAlmostEqual(result.monthly_payment, 106.61854641400993)
        self.assertAlmostEqual(result.remaining_balance, 1105.38145358599)
        self.assertAlmostEqual(result.interest_paid, 12)

    def test_before_first_payment(self):
        result = amortize(24000, 0.06, 60, 0)
        self.assertEqual(result.remaining_balance, 24000)
        self.assertEqual(result.interest_paid, 0)

if __name__ == '__main__':
    unittest.main()
