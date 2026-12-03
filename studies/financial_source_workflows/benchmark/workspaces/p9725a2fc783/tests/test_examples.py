import unittest
from finproj import settle

class Examples(unittest.TestCase):
    def test_purchase(self):
        x = settle(1000, 2, 3, 1, 10, 20, 10)
        self.assertAlmostEqual(x.cash, 969.90994)
        self.assertAlmostEqual(x.quantity, 5)
    def test_zero_cost_sale(self):
        x = settle(1000, 8, 3, -1, 10, 0, 0)
        self.assertEqual(x.cash, 1030)
        self.assertEqual(x.quantity, 5)

    def test_statement_reconciliation(self):
        observed = settle(**{'cash': 820, 'quantity': 9, 'trade_quantity': 2, 'side': -1, 'price': 37, 'fee_rate_bps': 40, 'slippage_bps': 20})
        self.assertAlmostEqual(observed.cash, 893.556592, places=7)

if __name__ == "__main__":
    unittest.main()
