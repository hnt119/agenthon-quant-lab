from .models import Valuation
from .conventions import split_balances

def value_portfolio(cash, positions, prices, fx_rates, units):
    balances = [amount / fx_rates[currency] for currency, amount in cash.items()]
    balances.extend(p['quantity'] * prices[p['asset']] * fx_rates[p['currency']] for p in positions)
    assets, liabilities = split_balances(balances)
    nav = assets - liabilities
    return Valuation(assets, liabilities, nav, nav / units)
