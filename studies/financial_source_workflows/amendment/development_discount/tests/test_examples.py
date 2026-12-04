import unittest
from math import exp
from finproj import quote_invoice

class Examples(unittest.TestCase):
    def test_zero_rate(self):
        result = quote_invoice(10000, .02, 0, '2028-02-01', '2028-02-11', '2028-03-02')
        self.assertAlmostEqual(result.early_payment, 9800)
        self.assertAlmostEqual(result.npv_savings, 200)

    def test_dated_opportunity_cost(self):
        result = quote_invoice(10000, .02, .10, '2028-02-01', '2028-02-11', '2028-03-02')
        self.assertAlmostEqual(result.present_cost_waiting, 10000 * exp(-.10*30/365))
        self.assertAlmostEqual(result.present_cost_early, 9800 * exp(-.10*10/365))
        self.assertAlmostEqual(result.npv_savings, 10000 * exp(-.10*30/365) - 9800 * exp(-.10*10/365))

    def test_payment_today(self):
        result = quote_invoice(5000, .01, .06, '2026-12-03', '2026-12-03', '2027-01-02')
        self.assertAlmostEqual(result.present_cost_early, 4950)

if __name__ == '__main__':
    unittest.main()
