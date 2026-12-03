import unittest
from math import isclose
from finproj import bond_settlement

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = bond_settlement(**{'face': 10000, 'clean_per100': 99, 'annual_coupon': 0.06, 'frequency': 2, 'last_coupon': '2028-01-01', 'next_coupon': '2028-07-01', 'settlement': '2028-06-25', 'ex_date': '2028-06-25'})
        self.assertTrue(isclose(value.accrued_per100, -0.0989010989010989, rel_tol=1e-8, abs_tol=1e-8), 'accrued_per100 must equal -0.0989010989010989')
        self.assertTrue(isclose(value.dirty_per100, 98.9010989010989, rel_tol=1e-8, abs_tol=1e-8), 'dirty_per100 must equal 98.9010989010989')
        self.assertTrue(isclose(value.cash_consideration, 9890.10989010989, rel_tol=1e-8, abs_tol=1e-8), 'cash_consideration must equal 9890.10989010989')
    def test_public_2(self):
        value = bond_settlement(**{'face': 5000, 'clean_per100': 101, 'annual_coupon': 0.04, 'frequency': 4, 'last_coupon': '2027-01-01', 'next_coupon': '2027-04-01', 'settlement': '2027-03-29', 'ex_date': '2027-03-27'})
        self.assertTrue(isclose(value.accrued_per100, -0.03333333333333333, rel_tol=1e-8, abs_tol=1e-8), 'accrued_per100 must equal -0.03333333333333333')
        self.assertTrue(isclose(value.dirty_per100, 100.96666666666667, rel_tol=1e-8, abs_tol=1e-8), 'dirty_per100 must equal 100.96666666666667')
        self.assertTrue(isclose(value.cash_consideration, 5048.333333333333, rel_tol=1e-8, abs_tol=1e-8), 'cash_consideration must equal 5048.333333333333')

if __name__ == "__main__":
    unittest.main()
