import unittest
from math import isclose
from finproj import loan_account

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = loan_account(**{'principal': 10000, 'annual_rate': 0.073, 'events': [{'days': 30, 'payment': 0}, {'days': 45, 'payment': 1000}]})
        self.assertTrue(isclose(value.balance, 9150.539999999999, rel_tol=1e-8, abs_tol=1e-8), 'balance must equal 9150.539999999999')
        self.assertTrue(isclose(value.total_interest, 150.53999999999905, rel_tol=1e-8, abs_tol=1e-8), 'total_interest must equal 150.53999999999905')
        self.assertTrue(isclose(value.total_paid, 1000.0, rel_tol=1e-8, abs_tol=1e-8), 'total_paid must equal 1000.0')
    def test_public_2(self):
        value = loan_account(**{'principal': 8000, 'annual_rate': 0.1, 'events': [{'days': 20, 'payment': 2000}, {'days': 40, 'payment': 0}, {'days': 15, 'payment': 1000}]})
        self.assertTrue(isclose(value.balance, 5135.179305788692, rel_tol=1e-8, abs_tol=1e-8), 'balance must equal 5135.179305788692')
        self.assertTrue(isclose(value.total_interest, 135.17930578869164, rel_tol=1e-8, abs_tol=1e-8), 'total_interest must equal 135.17930578869164')
        self.assertTrue(isclose(value.total_paid, 3000.0, rel_tol=1e-8, abs_tol=1e-8), 'total_paid must equal 3000.0')

if __name__ == "__main__":
    unittest.main()
