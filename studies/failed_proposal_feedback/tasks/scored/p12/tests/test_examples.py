import unittest
from math import isclose
from finproj import repayment_charges

class PublicFinancialExamples(unittest.TestCase):
    def test_public_1(self):
        value = repayment_charges(**{'initial_principal': 10000, 'free_fraction': 0.1, 'charge_rate': 0.03, 'repayments': [{'date': '2027-12-20', 'amount': 800}, {'date': '2028-01-05', 'amount': 900}]})
        self.assertTrue(isclose(value.balance, 8300, rel_tol=1e-8, abs_tol=1e-8), 'balance must equal 8300')
        self.assertTrue(isclose(value.charges, 0.0, rel_tol=1e-8, abs_tol=1e-8), 'charges must equal 0.0')
        self.assertTrue(isclose(value.total_cash_paid, 1700.0, rel_tol=1e-8, abs_tol=1e-8), 'total_cash_paid must equal 1700.0')
        self.assertTrue(isclose(value.chargeable_principal, 0.0, rel_tol=1e-8, abs_tol=1e-8), 'chargeable_principal must equal 0.0')
    def test_public_2(self):
        value = repayment_charges(**{'initial_principal': 20000, 'free_fraction': 0.1, 'charge_rate': 0.02, 'repayments': [{'date': '2027-06-01', 'amount': 2500}, {'date': '2027-12-01', 'amount': 500}, {'date': '2028-02-01', 'amount': 2300}]})
        self.assertTrue(isclose(value.balance, 14700, rel_tol=1e-8, abs_tol=1e-8), 'balance must equal 14700')
        self.assertTrue(isclose(value.charges, 26.0, rel_tol=1e-8, abs_tol=1e-8), 'charges must equal 26.0')
        self.assertTrue(isclose(value.total_cash_paid, 5326.0, rel_tol=1e-8, abs_tol=1e-8), 'total_cash_paid must equal 5326.0')
        self.assertTrue(isclose(value.chargeable_principal, 1300.0, rel_tol=1e-8, abs_tol=1e-8), 'chargeable_principal must equal 1300.0')

if __name__ == "__main__":
    unittest.main()
