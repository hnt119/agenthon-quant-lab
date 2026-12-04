import unittest
from math import isclose
from finproj import weighted_tail

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = weighted_tail(**{'losses': [-10, 5, 20, 60], 'probabilities': [0.1, 0.5, 0.3, 0.1], 'confidence': 0.8})
        self.assertTrue(isclose(value.value_at_risk, 20, rel_tol=1e-8, abs_tol=1e-8), 'value_at_risk must equal 20')
        self.assertTrue(isclose(value.expected_shortfall, 39.999999999999986, rel_tol=1e-8, abs_tol=1e-8), 'expected_shortfall must equal 39.999999999999986')
        self.assertTrue(isclose(value.tail_probability, 0.19999999999999996, rel_tol=1e-8, abs_tol=1e-8), 'tail_probability must equal 0.19999999999999996')
    def test_public_2(self):
        value = weighted_tail(**{'losses': [40, -20, 10], 'probabilities': [0.05, 0.15, 0.8], 'confidence': 0.9})
        self.assertTrue(isclose(value.value_at_risk, 10, rel_tol=1e-8, abs_tol=1e-8), 'value_at_risk must equal 10')
        self.assertTrue(isclose(value.expected_shortfall, 24.999999999999982, rel_tol=1e-8, abs_tol=1e-8), 'expected_shortfall must equal 24.999999999999982')
        self.assertTrue(isclose(value.tail_probability, 0.09999999999999998, rel_tol=1e-8, abs_tol=1e-8), 'tail_probability must equal 0.09999999999999998')

if __name__ == "__main__":
    unittest.main()
