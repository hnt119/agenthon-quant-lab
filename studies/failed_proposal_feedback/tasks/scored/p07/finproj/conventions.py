from datetime import date

def stub_fraction(issue, coupon, previous):
    elapsed = (date.fromisoformat(coupon) - date.fromisoformat(issue)).days
    period = 365
    return elapsed / period
