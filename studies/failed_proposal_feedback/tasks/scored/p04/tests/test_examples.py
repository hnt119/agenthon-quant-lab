import unittest
from math import isclose
from finproj import unitize

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = unitize(**{'initial_nav': 1000, 'initial_units': 100, 'events': [{'pre_flow_return': 0.1, 'flow': 220}, {'pre_flow_return': -0.05, 'flow': -125.4}]})
        self.assertTrue(isclose(value.nav, 1128.6, rel_tol=1e-8, abs_tol=1e-8), 'nav must equal 1128.6')
        self.assertTrue(isclose(value.units, 108.0, rel_tol=1e-8, abs_tol=1e-8), 'units must equal 108.0')
        self.assertTrue(isclose(value.unit_price, 10.45, rel_tol=1e-8, abs_tol=1e-8), 'unit_price must equal 10.45')
        self.assertTrue(isclose(value.time_weighted_return, 0.04499999999999993, rel_tol=1e-8, abs_tol=1e-8), 'time_weighted_return must equal 0.04499999999999993')
    def test_public_2(self):
        value = unitize(**{'initial_nav': 2400, 'initial_units': 80, 'events': [{'pre_flow_return': -0.2, 'flow': 480}, {'pre_flow_return': 0.25, 'flow': 150}]})
        self.assertTrue(isclose(value.nav, 3150.0, rel_tol=1e-8, abs_tol=1e-8), 'nav must equal 3150.0')
        self.assertTrue(isclose(value.units, 105.0, rel_tol=1e-8, abs_tol=1e-8), 'units must equal 105.0')
        self.assertTrue(isclose(value.unit_price, 30.0, rel_tol=1e-8, abs_tol=1e-8), 'unit_price must equal 30.0')
        self.assertTrue(isclose(value.time_weighted_return, 0.0, rel_tol=1e-8, abs_tol=1e-8), 'time_weighted_return must equal 0.0')

if __name__ == "__main__":
    unittest.main()
