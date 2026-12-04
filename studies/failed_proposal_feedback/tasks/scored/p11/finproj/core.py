from .models import LoanAccount
from .conventions import interval_interest

def loan_account(principal, annual_rate, events):
    balance = principal
    interest = paid = 0.0
    for event in events:
        accrued = interval_interest(principal, annual_rate, event['days'])
        balance += accrued
        interest += accrued
        applied = min(event['payment'], balance)
        paid += applied
        balance -= applied
    return LoanAccount(balance, interest, paid)
