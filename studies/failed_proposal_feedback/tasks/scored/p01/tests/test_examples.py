import unittest
from math import isclose
from finproj import settle_fills

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = settle_fills(**{'cash': 1000, 'fills': [{'parent': 'A', 'side': 1, 'quantity': 2, 'price': 20}, {'parent': 'A', 'side': 1, 'quantity': 3, 'price': 21}], 'fee_bps': 10, 'min_fee': 2})
        self.assertTrue(isclose(value.closing_cash, 895, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 895')
        self.assertTrue(isclose(value.fees_paid, 2, rel_tol=1e-8, abs_tol=1e-8), 'fees_paid must equal 2')
        self.assertTrue(isclose(value.bought_quantity, 5.0, rel_tol=1e-8, abs_tol=1e-8), 'bought_quantity must equal 5.0')
        self.assertTrue(isclose(value.sold_quantity, 0.0, rel_tol=1e-8, abs_tol=1e-8), 'sold_quantity must equal 0.0')
    def test_public_2(self):
        value = settle_fills(**{'cash': 800, 'fills': [{'parent': 'S', 'side': -1, 'quantity': 1.5, 'price': 50}, {'parent': 'S', 'side': -1, 'quantity': 2.5, 'price': 51}, {'parent': 'B', 'side': 1, 'quantity': 1, 'price': 30}], 'fee_bps': 12, 'min_fee': 1.5})
        self.assertTrue(isclose(value.closing_cash, 969.5, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 969.5')
        self.assertTrue(isclose(value.fees_paid, 3.0, rel_tol=1e-8, abs_tol=1e-8), 'fees_paid must equal 3.0')
        self.assertTrue(isclose(value.bought_quantity, 1.0, rel_tol=1e-8, abs_tol=1e-8), 'bought_quantity must equal 1.0')
        self.assertTrue(isclose(value.sold_quantity, 4.0, rel_tol=1e-8, abs_tol=1e-8), 'sold_quantity must equal 4.0')

if __name__ == "__main__":
    unittest.main()
