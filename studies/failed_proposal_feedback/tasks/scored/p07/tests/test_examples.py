import unittest
from math import isclose
from finproj import stub_interest

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = stub_interest(**{'face': 10000, 'annual_rate': 0.06, 'frequency': 2, 'issue_date': '2028-04-01', 'coupon_date': '2028-07-01', 'previous_regular_date': '2028-01-01'})
        self.assertTrue(isclose(value.coupon_amount, 150.0, rel_tol=1e-8, abs_tol=1e-8), 'coupon_amount must equal 150.0')
        self.assertTrue(isclose(value.stub_fraction, 0.5, rel_tol=1e-8, abs_tol=1e-8), 'stub_fraction must equal 0.5')
        self.assertTrue(isclose(value.regular_coupon, 300.0, rel_tol=1e-8, abs_tol=1e-8), 'regular_coupon must equal 300.0')
    def test_public_2(self):
        value = stub_interest(**{'face': 24000, 'annual_rate': 0.045, 'frequency': 4, 'issue_date': '2027-02-15', 'coupon_date': '2027-04-01', 'previous_regular_date': '2027-01-01'})
        self.assertTrue(isclose(value.coupon_amount, 135.0, rel_tol=1e-8, abs_tol=1e-8), 'coupon_amount must equal 135.0')
        self.assertTrue(isclose(value.stub_fraction, 0.5, rel_tol=1e-8, abs_tol=1e-8), 'stub_fraction must equal 0.5')
        self.assertTrue(isclose(value.regular_coupon, 270.0, rel_tol=1e-8, abs_tol=1e-8), 'regular_coupon must equal 270.0')

if __name__ == "__main__":
    unittest.main()
