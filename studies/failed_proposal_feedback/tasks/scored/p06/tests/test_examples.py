import unittest
from math import isclose
from finproj import barrier_note

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = barrier_note(**{'notional': 1000, 'coupon_rate': 0.03, 'barrier': 70, 'initial_level': 100, 'observations': [{'level': 90, 'coupon_due': True}, {'level': 70, 'coupon_due': True}, {'level': 100, 'coupon_due': True}]})
        self.assertTrue(isclose(value.coupons, 30.0, rel_tol=1e-8, abs_tol=1e-8), 'coupons must equal 30.0')
        self.assertTrue(isclose(value.principal_redemption, 700.0, rel_tol=1e-8, abs_tol=1e-8), 'principal_redemption must equal 700.0')
        self.assertTrue(isclose(value.total_cash, 730.0, rel_tol=1e-8, abs_tol=1e-8), 'total_cash must equal 730.0')
        self.assertTrue(isclose(value.knocked_out, 1.0, rel_tol=1e-8, abs_tol=1e-8), 'knocked_out must equal 1.0')
    def test_public_2(self):
        value = barrier_note(**{'notional': 2500, 'coupon_rate': 0.02, 'barrier': 80, 'initial_level': 120, 'observations': [{'level': 115, 'coupon_due': False}, {'level': 75, 'coupon_due': True}]})
        self.assertTrue(isclose(value.coupons, 0, rel_tol=1e-8, abs_tol=1e-8), 'coupons must equal 0')
        self.assertTrue(isclose(value.principal_redemption, 1562.5, rel_tol=1e-8, abs_tol=1e-8), 'principal_redemption must equal 1562.5')
        self.assertTrue(isclose(value.total_cash, 1562.5, rel_tol=1e-8, abs_tol=1e-8), 'total_cash must equal 1562.5')
        self.assertTrue(isclose(value.knocked_out, 1.0, rel_tol=1e-8, abs_tol=1e-8), 'knocked_out must equal 1.0')

if __name__ == "__main__":
    unittest.main()
