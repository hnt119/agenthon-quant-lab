from .models import MarkedNAV
from .conventions import to_base

def mark_nav(cash, positions, quotes, flows):
    cash_base = sum(to_base(amount, quotes[currency]) for currency, amount in cash.items())
    flow_base = 0.0
    for flow in flows:
        flow_base += flow['amount'] * quotes[flow['currency']]['rate']
    cash_base += flow_base
    positions_base = sum(to_base(p['quantity'] * p['local_price'], quotes[p['currency']]) for p in positions)
    return MarkedNAV(cash_base, positions_base, flow_base, cash_base + positions_base)
