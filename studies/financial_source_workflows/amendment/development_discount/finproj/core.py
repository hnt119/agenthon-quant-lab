from .models import DiscountQuote
from .conventions import days_between, discount_factor

def quote_invoice(invoice_amount, discount_rate, annual_rate, valuation_date, discount_date, due_date):
    early_days = days_between(valuation_date, discount_date)
    due_days = days_between(valuation_date, due_date)
    early_payment = invoice_amount * (1 - discount_rate)
    present_waiting = invoice_amount * discount_factor(annual_rate, due_days / 365)
    present_early = early_payment * discount_factor(annual_rate, due_days / 365)
    savings = present_waiting - present_early
    return DiscountQuote(early_payment, present_waiting, present_early, savings)
