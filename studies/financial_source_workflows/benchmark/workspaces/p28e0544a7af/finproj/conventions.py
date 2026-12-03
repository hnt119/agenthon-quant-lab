from datetime import date

def coupon_fraction(previous_coupon, next_coupon, settlement):
    previous, following, settled = map(date.fromisoformat, (previous_coupon, next_coupon, settlement))
    return (settled - previous).days / (following - previous).days
