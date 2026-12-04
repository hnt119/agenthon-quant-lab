from .models import RepaymentAccount
from .conventions import calendar_year

def repayment_charges(initial_principal, free_fraction, charge_rate, repayments):
    remaining = {}
    total = chargeable = 0.0
    for item in repayments:
        year = 0
        free = remaining.get(year, initial_principal * free_fraction)
        used = min(free, item['amount'])
        chargeable += item['amount'] - used
        remaining[year] = free - used
        total += item['amount']
    charges = chargeable * charge_rate
    return RepaymentAccount(initial_principal - total, charges, total + charges, chargeable)
