from math import exp
from .models import ForwardValue
from .conventions import discount_factor

def mark_forward(foreign_notional, contract_rate, spot, domestic_rate, foreign_rate, years):
    forward = spot * exp((domestic_rate - foreign_rate) * years)
    pv = foreign_notional * (forward - contract_rate) * discount_factor(domestic_rate, years)
    return ForwardValue(forward, pv)
