from math import erf, sqrt

def normal_cdf(value):
    return (1 + erf(value / sqrt(2))) / 2
