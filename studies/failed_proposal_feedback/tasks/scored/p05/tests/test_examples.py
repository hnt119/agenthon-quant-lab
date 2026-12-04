import unittest
from math import isclose
from finproj import margin_account

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = margin_account(**{'initial_cash': 1000, 'initial_position': 2, 'multiplier': 10, 'initial_settlement': 100, 'days': [{'settlement': 105, 'new_position': 1, 'trade_fee': 2}, {'settlement': 101, 'new_position': -1, 'trade_fee': 3}]})
        self.assertTrue(isclose(value.closing_cash, 1055, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 1055')
        self.assertTrue(isclose(value.total_variation_margin, 60, rel_tol=1e-8, abs_tol=1e-8), 'total_variation_margin must equal 60')
        self.assertTrue(isclose(value.fees_paid, 5, rel_tol=1e-8, abs_tol=1e-8), 'fees_paid must equal 5')
        self.assertTrue(isclose(value.final_position, -1, rel_tol=1e-8, abs_tol=1e-8), 'final_position must equal -1')
    def test_public_2(self):
        value = margin_account(**{'initial_cash': 3000, 'initial_position': -3, 'multiplier': 5, 'initial_settlement': 80, 'days': [{'settlement': 76, 'new_position': 0, 'trade_fee': 1}, {'settlement': 79, 'new_position': 2, 'trade_fee': 2}]})
        self.assertTrue(isclose(value.closing_cash, 3057, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 3057')
        self.assertTrue(isclose(value.total_variation_margin, 60, rel_tol=1e-8, abs_tol=1e-8), 'total_variation_margin must equal 60')
        self.assertTrue(isclose(value.fees_paid, 3, rel_tol=1e-8, abs_tol=1e-8), 'fees_paid must equal 3')
        self.assertTrue(isclose(value.final_position, 2, rel_tol=1e-8, abs_tol=1e-8), 'final_position must equal 2')

if __name__ == "__main__":
    unittest.main()
