import unittest
from math import isclose
from finproj import send_batches

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = send_batches(**{'initial_cash': 2000, 'transfers': [100, 250], 'fx_rate': 1.5, 'fixed_fee': 1, 'min_fee': 0, 'fee_bps': 100})
        self.assertTrue(isclose(value.foreign_sent, 350, rel_tol=1e-8, abs_tol=1e-8), 'foreign_sent must equal 350')
        self.assertTrue(isclose(value.base_purchase, 525.0, rel_tol=1e-8, abs_tol=1e-8), 'base_purchase must equal 525.0')
        self.assertTrue(isclose(value.fees_paid, 7.25, rel_tol=1e-8, abs_tol=1e-8), 'fees_paid must equal 7.25')
        self.assertTrue(isclose(value.closing_cash, 1467.75, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 1467.75')
    def test_public_2(self):
        value = send_batches(**{'initial_cash': 3000, 'transfers': [80, 400], 'fx_rate': 0.7, 'fixed_fee': 2, 'min_fee': 2.5, 'fee_bps': 200})
        self.assertTrue(isclose(value.foreign_sent, 480, rel_tol=1e-8, abs_tol=1e-8), 'foreign_sent must equal 480')
        self.assertTrue(isclose(value.base_purchase, 336.0, rel_tol=1e-8, abs_tol=1e-8), 'base_purchase must equal 336.0')
        self.assertTrue(isclose(value.fees_paid, 10.719999999999999, rel_tol=1e-8, abs_tol=1e-8), 'fees_paid must equal 10.719999999999999')
        self.assertTrue(isclose(value.closing_cash, 2653.28, rel_tol=1e-8, abs_tol=1e-8), 'closing_cash must equal 2653.28')

if __name__ == "__main__":
    unittest.main()
