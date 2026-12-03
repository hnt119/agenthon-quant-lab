import unittest
from finproj import quote_deposit

class Examples(unittest.TestCase):
    def test_contractual_interest_and_withholding(self):
        result = quote_deposit(15000, .073, .17, '2028-01-01', '2028-03-31')
        self.assertAlmostEqual(result.gross_interest, 270)
        self.assertAlmostEqual(result.withholding_tax, 45.9)
        self.assertAlmostEqual(result.net_interest, 224.1)
        self.assertAlmostEqual(result.maturity_cash, 15224.1)

    def test_zero_interest_preserves_principal(self):
        result = quote_deposit(4200, 0, .20, '2026-12-03', '2027-12-03')
        self.assertEqual(result.withholding_tax, 0)
        self.assertEqual(result.maturity_cash, 4200)

    def test_no_withholding(self):
        result = quote_deposit(1000, .10, 0, '2027-01-01', '2028-01-01')
        self.assertAlmostEqual(result.gross_interest, 100)
        self.assertAlmostEqual(result.maturity_cash, 1100)

if __name__ == '__main__':
    unittest.main()
