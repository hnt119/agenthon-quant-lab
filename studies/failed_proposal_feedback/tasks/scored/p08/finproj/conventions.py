from datetime import date

def elapsed_fraction(previous, following, settled):
    p,n,s=map(date.fromisoformat,(previous,following,settled))
    return (s-p).days/(n-p).days

def ex_adjustment(accrued, coupon, in_window):
    return accrued
