from math import ceil
from .models import TailRisk
from .conventions import tail_integral

def expected_shortfall(losses, confidence):
    ordered = sorted(losses)
    n = len(ordered)
    var = ordered[ceil(n * confidence) - 1]
    mass = n * (1 - confidence)
    es = sum(x for x in ordered if x > var) / max(1, sum(x > var for x in ordered))
    return TailRisk(var, es, mass)
