import unittest
from math import isclose
from finproj import cashflow_drawdown

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = cashflow_drawdown(**{'initial_wealth': 1000, 'periods': [{'ending_wealth': 1440, 'external_flow': 200}, {'ending_wealth': 1008, 'external_flow': -180}]})
        self.assertTrue(isclose(value.max_drawdown, 0.19999999999999996, rel_tol=1e-8, abs_tol=1e-8), 'max_drawdown must equal 0.19999999999999996')
        self.assertTrue(isclose(value.time_weighted_return, -0.040000000000000036, rel_tol=1e-8, abs_tol=1e-8), 'time_weighted_return must equal -0.040000000000000036')
        self.assertTrue(isclose(value.terminal_wealth, 1008, rel_tol=1e-8, abs_tol=1e-8), 'terminal_wealth must equal 1008')
        self.assertTrue(isclose(value.total_external_flows, 20.0, rel_tol=1e-8, abs_tol=1e-8), 'total_external_flows must equal 20.0')
    def test_public_2(self):
        value = cashflow_drawdown(**{'initial_wealth': 2000, 'periods': [{'ending_wealth': 2700, 'external_flow': 1000}, {'ending_wealth': 2915, 'external_flow': -50}]})
        self.assertTrue(isclose(value.max_drawdown, 0.09999999999999998, rel_tol=1e-8, abs_tol=1e-8), 'max_drawdown must equal 0.09999999999999998')
        self.assertTrue(isclose(value.time_weighted_return, -0.009999999999999898, rel_tol=1e-8, abs_tol=1e-8), 'time_weighted_return must equal -0.009999999999999898')
        self.assertTrue(isclose(value.terminal_wealth, 2915, rel_tol=1e-8, abs_tol=1e-8), 'terminal_wealth must equal 2915')
        self.assertTrue(isclose(value.total_external_flows, 950.0, rel_tol=1e-8, abs_tol=1e-8), 'total_external_flows must equal 950.0')

if __name__ == "__main__":
    unittest.main()
