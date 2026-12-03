import unittest
from finproj import price_option

class Examples(unittest.TestCase):
    def test_standard_quote(self):
        x = price_option(100,100,1,0.05,0,0.2)
        self.assertAlmostEqual(x.call, 10.450583572185565)
        self.assertAlmostEqual(x.put, 5.573526022256971)
    def test_zero_carry_parity(self):
        x = price_option(90,100,2,0,0,0.3)
        self.assertAlmostEqual(x.put-x.call, 10)

    def test_statement_reconciliation(self):
        observed = price_option(**{'spot': 94, 'strike': 99, 'years': 0.8, 'rate': 0.03, 'dividend_yield': 0.025, 'volatility': 0.31})
        self.assertAlmostEqual(observed.put, 12.81849556533173, places=7)

if __name__ == "__main__":
    unittest.main()
