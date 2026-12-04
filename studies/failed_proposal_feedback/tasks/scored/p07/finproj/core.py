from .models import StubCoupon
from .conventions import stub_fraction

def stub_interest(face, annual_rate, frequency, issue_date, coupon_date, previous_regular_date):
    fraction = stub_fraction(issue_date, coupon_date, previous_regular_date)
    regular = face * annual_rate / frequency
    return StubCoupon(regular * fraction, fraction, regular)
