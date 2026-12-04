import unittest
from finproj import mark_forward

class Examples(unittest.TestCase):
    def test_flat_equal_curves(self):
        from math import exp
        x = mark_forward(1000,1.1,1.2,0.05,0.05,1)
        self.assertAlmostEqual(x.forward_rate,1.2)
        self.assertAlmostEqual(x.domestic_present_value,100*exp(-0.05))
    def test_at_market(self):
        x = mark_forward(1000,1.2,1.2,0.03,0.03,2)
        self.assertEqual(x.domestic_present_value,0)

    def test_statement_reconciliation(self):
        observed = mark_forward(**{'foreign_notional': 18000, 'contract_rate': 1.24, 'spot': 1.19, 'domestic_rate': 0.035, 'foreign_rate': 0.018, 'years': 0.86})
        self.assertAlmostEqual(observed.domestic_present_value, -567.206732832986, places=7)

if __name__ == "__main__":
    unittest.main()
