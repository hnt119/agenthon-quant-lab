import unittest
from finproj import closing_cash

class FinancialExamples(unittest.TestCase):
    def test_purchase_fee_reduces_cash(self):
        self.assertEqual(closing_cash(1000, 200, 1), 799)

    def test_zero_fee(self):
        self.assertEqual(closing_cash(1000, 200, 0), 800)
