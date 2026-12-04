import unittest
from finproj import value_portfolio

class Examples(unittest.TestCase):
    def test_base_currency(self):
        x = value_portfolio({'USD':100}, [{'asset':'A','currency':'USD','quantity':2}], {'A':20}, {'USD':1}, 10)
        self.assertEqual(x.nav, 140)
        self.assertEqual(x.unit_price, 14)
    def test_short_mark(self):
        x = value_portfolio({}, [{'asset':'A','currency':'EUR','quantity':-2}], {'A':20}, {'EUR':1.2}, 10)
        self.assertEqual(x.liabilities, 48)
        self.assertEqual(x.nav, -48)

    def test_statement_reconciliation(self):
        observed = value_portfolio(**{'cash': {'USD': 35, 'EUR': 80}, 'positions': [{'asset': 'A', 'currency': 'EUR', 'quantity': 2}], 'prices': {'A': 11}, 'fx_rates': {'USD': 1, 'EUR': 1.18}, 'units': 10})
        self.assertAlmostEqual(observed.nav, 155.35999999999999, places=7)

if __name__ == "__main__":
    unittest.main()
