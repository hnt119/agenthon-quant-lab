import unittest
from finproj import quote_bond

class Examples(unittest.TestCase):
    def test_annual_coupon(self):
        x = quote_bond(99,0.06,1,'2024-01-01','2025-01-01','2024-07-02',1000)
        self.assertAlmostEqual(x.accrued_interest,3)
        self.assertAlmostEqual(x.dirty_price,102)
        self.assertAlmostEqual(x.cash_consideration,1020)
    def test_coupon_start(self):
        x = quote_bond(101,0.04,2,'2024-01-01','2024-07-01','2024-01-01',5000)
        self.assertEqual(x.accrued_interest,0)
        self.assertEqual(x.cash_consideration,5050)

    def test_statement_reconciliation(self):
        observed = quote_bond(**{'clean_price': 101.2, 'annual_coupon_rate': 0.048, 'frequency': 2, 'previous_coupon': '2025-03-15', 'next_coupon': '2025-09-15', 'settlement': '2025-06-01', 'face': 18000})
        self.assertAlmostEqual(observed.cash_consideration, 18399.130434782608, places=7)

if __name__ == "__main__":
    unittest.main()
