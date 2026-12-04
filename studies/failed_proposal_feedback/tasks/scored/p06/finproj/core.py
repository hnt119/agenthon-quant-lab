from .models import BarrierCash
from .conventions import coupon_cash

def barrier_note(notional, coupon_rate, barrier, initial_level, observations):
    coupons = 0.0
    principal = notional
    knocked = 0.0
    for observation in observations:
        if observation['coupon_due']:
            coupons += coupon_cash(notional, coupon_rate)
        if observation['level'] <= barrier:
            principal = notional * observation['level'] / initial_level
            knocked = 1.0
            break
    return BarrierCash(coupons, principal, coupons + principal, knocked)
