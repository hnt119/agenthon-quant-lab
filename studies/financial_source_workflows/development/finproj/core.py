from .models import LoanPosition
from .conventions import monthly_rate, level_payment

def amortize(principal, annual_rate, term_months, payments_made):
    rate = monthly_rate(annual_rate)
    payment = level_payment(principal, rate, term_months)
    balance = principal
    interest_paid = 0.0
    for _ in range(payments_made):
        interest_paid += balance * rate
        balance = (balance - payment) * (1 + rate)
    return LoanPosition(payment, balance, interest_paid)
