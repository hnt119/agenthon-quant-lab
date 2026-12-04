from datetime import date
from math import exp

def days_between(start, end):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days

def discount_factor(rate, years):
    return exp(-rate * years)
