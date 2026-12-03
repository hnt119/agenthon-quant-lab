from .models import FillAccount
from .conventions import parent_fee

def settle_fills(cash, fills, fee_bps, min_fee):
    notionals = {}
    bought = sold = 0.0
    for index, fill in enumerate(fills):
        notional = fill['quantity'] * fill['price']
        key = index
        notionals[key] = notionals.get(key, 0) + notional
        cash -= fill['side'] * notional
        if fill['side'] == 1:
            bought += fill['quantity']
        else:
            sold += fill['quantity']
    fees = sum(parent_fee(value, fee_bps, min_fee) for value in notionals.values())
    return FillAccount(cash - fees, fees, bought, sold)
