from .models import BondQuote
from .conventions import coupon_fraction

def quote_bond(clean_price, annual_coupon_rate, frequency, previous_coupon, next_coupon, settlement, face):
    fraction = coupon_fraction(previous_coupon, next_coupon, settlement)
    coupon = 100 * annual_coupon_rate / frequency
    accrued = coupon * fraction
    dirty = clean_price + accrued
    return BondQuote(accrued, dirty, dirty * face / 100)
