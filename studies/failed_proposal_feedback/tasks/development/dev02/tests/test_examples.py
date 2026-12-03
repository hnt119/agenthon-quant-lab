import unittest
from math import isclose
from finproj import realized_gain

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = realized_gain(**{'lots': [{'quantity': 5, 'unit_cost': 10}, {'quantity': 5, 'unit_cost': 16}], 'sales': [{'quantity': 7, 'price': 20, 'fee': 2}]})
        self.assertTrue(isclose(value.remaining_quantity, 3.0, rel_tol=1e-8, abs_tol=1e-8), 'remaining_quantity must equal 3.0')
        self.assertTrue(isclose(value.remaining_cost, 48.0, rel_tol=1e-8, abs_tol=1e-8), 'remaining_cost must equal 48.0')
        self.assertTrue(isclose(value.cost_sold, 82.0, rel_tol=1e-8, abs_tol=1e-8), 'cost_sold must equal 82.0')
        self.assertTrue(isclose(value.realized_gain, 56.0, rel_tol=1e-8, abs_tol=1e-8), 'realized_gain must equal 56.0')
        self.assertTrue(isclose(value.cash_proceeds, 138, rel_tol=1e-8, abs_tol=1e-8), 'cash_proceeds must equal 138')
    def test_public_2(self):
        value = realized_gain(**{'lots': [{'quantity': 3, 'unit_cost': 30}, {'quantity': 4, 'unit_cost': 24}, {'quantity': 2, 'unit_cost': 40}], 'sales': [{'quantity': 2, 'price': 35, 'fee': 1}, {'quantity': 3, 'price': 38, 'fee': 2}]})
        self.assertTrue(isclose(value.remaining_quantity, 4.0, rel_tol=1e-8, abs_tol=1e-8), 'remaining_quantity must equal 4.0')
        self.assertTrue(isclose(value.remaining_cost, 128.0, rel_tol=1e-8, abs_tol=1e-8), 'remaining_cost must equal 128.0')
        self.assertTrue(isclose(value.cost_sold, 138.0, rel_tol=1e-8, abs_tol=1e-8), 'cost_sold must equal 138.0')
        self.assertTrue(isclose(value.realized_gain, 43.0, rel_tol=1e-8, abs_tol=1e-8), 'realized_gain must equal 43.0')
        self.assertTrue(isclose(value.cash_proceeds, 181, rel_tol=1e-8, abs_tol=1e-8), 'cash_proceeds must equal 181')

if __name__ == "__main__":
    unittest.main()
