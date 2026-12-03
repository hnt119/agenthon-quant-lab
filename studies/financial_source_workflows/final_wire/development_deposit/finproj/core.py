from .models import DepositQuote
from .conventions import actual_days

def quote_deposit(principal, annual_rate, tax_rate, deposit_date, maturity_date):
    elapsed = actual_days(deposit_date, maturity_date)
    gross_interest = principal * annual_rate * elapsed / 365
    withholding = (principal + gross_interest) * tax_rate
    net_interest = gross_interest - withholding
    maturity_cash = principal + net_interest
    return DepositQuote(gross_interest, withholding, net_interest, maturity_cash)
