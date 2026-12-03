from math import exp

def discount_factor(rate, years):
    return exp(-rate * years)
