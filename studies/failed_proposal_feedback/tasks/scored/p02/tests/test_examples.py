import unittest
from math import isclose
from finproj import refund_orders

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = refund_orders(**{'cash': 1000, 'orders': [{'order_id': 'A', 'units': 10, 'total_paid': 206, 'nonrefundable_fee': 6}], 'refunds': [{'order_id': 'A', 'units': 2}, {'order_id': 'A', 'units': 3}]})
        self.assertTrue(isclose(value.closing_cash, 900.0, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 900.0')
        self.assertTrue(isclose(value.refund_total, 100.0, rel_tol=1e-8, abs_tol=1e-8), 'refund_total must equal 100.0')
        self.assertTrue(isclose(value.fee_not_refunded, 3.0, rel_tol=1e-8, abs_tol=1e-8), 'fee_not_refunded must equal 3.0')
        self.assertTrue(isclose(value.units_refunded, 5.0, rel_tol=1e-8, abs_tol=1e-8), 'units_refunded must equal 5.0')
    def test_public_2(self):
        value = refund_orders(**{'cash': 800, 'orders': [{'order_id': 'X', 'units': 4, 'total_paid': 125, 'nonrefundable_fee': 5}, {'order_id': 'Y', 'units': 3, 'total_paid': 96, 'nonrefundable_fee': 6}], 'refunds': [{'order_id': 'X', 'units': 1.5}, {'order_id': 'Y', 'units': 1}]})
        self.assertTrue(isclose(value.closing_cash, 725.0, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 725.0')
        self.assertTrue(isclose(value.refund_total, 75.0, rel_tol=1e-8, abs_tol=1e-8), 'refund_total must equal 75.0')
        self.assertTrue(isclose(value.fee_not_refunded, 3.875, rel_tol=1e-8, abs_tol=1e-8), 'fee_not_refunded must equal 3.875')
        self.assertTrue(isclose(value.units_refunded, 2.5, rel_tol=1e-8, abs_tol=1e-8), 'units_refunded must equal 2.5')

if __name__ == "__main__":
    unittest.main()
