from datetime import date
from .models import ExCouponQuote
from .conventions import elapsed_fraction, ex_adjustment

def bond_settlement(face, clean_per100, annual_coupon, frequency, last_coupon, next_coupon, settlement, ex_date):
    coupon = 100 * annual_coupon / frequency
    raw = coupon * elapsed_fraction(last_coupon, next_coupon, settlement)
    in_window = date.fromisoformat(settlement) >= date.fromisoformat(ex_date)
    accrued = ex_adjustment(raw, coupon, in_window)
    dirty = clean_per100 + accrued
    return ExCouponQuote(accrued, dirty, dirty * face / 100)
