from math import ceil
from .models import TailRisk
from .conventions import tail_integral

def expected_shortfall(losses, confidence):
    ordered = sorted(losses)
    n = len(ordered)
    var = ordered[ceil(n * confidence) - 1]
    mass = n * (1 - confidence)
    es = tail_integral(ordered, mass) / mass
    return TailRisk(var, es, mass)
