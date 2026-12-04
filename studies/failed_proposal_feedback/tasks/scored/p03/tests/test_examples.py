import unittest
from math import isclose
from finproj import mark_nav

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = mark_nav(**{'cash': {'USD': 100, 'JPY': 11000}, 'positions': [{'quantity': 2, 'local_price': 40, 'currency': 'EUR'}], 'quotes': {'USD': {'rate': 1, 'convention': 'base_per_local'}, 'JPY': {'rate': 110, 'convention': 'local_per_base'}, 'EUR': {'rate': 1.2, 'convention': 'base_per_local'}}, 'flows': [{'amount': 5500, 'currency': 'JPY'}, {'amount': -10, 'currency': 'USD'}]})
        self.assertTrue(isclose(value.cash_base, 240.0, rel_tol=1e-8, abs_tol=1e-8), 'cash_base must equal 240.0')
        self.assertTrue(isclose(value.positions_base, 96.0, rel_tol=1e-8, abs_tol=1e-8), 'positions_base must equal 96.0')
        self.assertTrue(isclose(value.external_flows_base, 40.0, rel_tol=1e-8, abs_tol=1e-8), 'external_flows_base must equal 40.0')
        self.assertTrue(isclose(value.nav, 336.0, rel_tol=1e-8, abs_tol=1e-8), 'nav must equal 336.0')
    def test_public_2(self):
        value = mark_nav(**{'cash': {'EUR': 70}, 'positions': [{'quantity': -2, 'local_price': 30, 'currency': 'GBP'}], 'quotes': {'EUR': {'rate': 0.8, 'convention': 'local_per_base'}, 'GBP': {'rate': 1.3, 'convention': 'base_per_local'}}, 'flows': [{'amount': -16, 'currency': 'EUR'}]})
        self.assertTrue(isclose(value.cash_base, 67.5, rel_tol=1e-8, abs_tol=1e-8), 'cash_base must equal 67.5')
        self.assertTrue(isclose(value.positions_base, -78.0, rel_tol=1e-8, abs_tol=1e-8), 'positions_base must equal -78.0')
        self.assertTrue(isclose(value.external_flows_base, -20.0, rel_tol=1e-8, abs_tol=1e-8), 'external_flows_base must equal -20.0')
        self.assertTrue(isclose(value.nav, -10.5, rel_tol=1e-8, abs_tol=1e-8), 'nav must equal -10.5')

if __name__ == "__main__":
    unittest.main()
