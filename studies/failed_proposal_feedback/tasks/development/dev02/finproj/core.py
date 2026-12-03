from .models import TaxLots
from .conventions import copy_lots

def realized_gain(lots, sales):
    remaining = copy_lots(lots)
    cost = cash = 0.0
    for sale in sales:
        needed = sale['quantity']
        cash += needed * sale['price'] - sale['fee']
        while needed > 1e-12:
            index = -1
            lot = remaining[index]
            used = min(needed, lot['quantity'])
            cost += used * lot['unit_cost']
            needed -= used
            lot['quantity'] -= used
            if lot['quantity'] <= 1e-12:
                del remaining[index]
    quantity = sum(l['quantity'] for l in remaining)
    basis = sum(l['quantity'] * l['unit_cost'] for l in remaining)
    return TaxLots(quantity, basis, cost, cash - cost, cash)
