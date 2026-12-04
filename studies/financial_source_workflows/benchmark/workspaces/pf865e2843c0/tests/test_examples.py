import unittest
from finproj import expected_shortfall

class Examples(unittest.TestCase):
    def test_half_sample(self):
        x = expected_shortfall([-10,0,10,20],0.5)
        self.assertEqual(x.var,0)
        self.assertEqual(x.expected_shortfall,15)
        self.assertEqual(x.tail_mass,2)
    def test_units_scale(self):
        x = expected_shortfall([-20,0,20,40],0.5)
        self.assertEqual(x.expected_shortfall,30)

    def test_statement_reconciliation(self):
        observed = expected_shortfall(**{'losses': [-1, 0, 3, 7, 12, 20], 'confidence': 0.77})
        self.assertAlmostEqual(observed.expected_shortfall, 17.797101449275363, places=7)

if __name__ == "__main__":
    unittest.main()
