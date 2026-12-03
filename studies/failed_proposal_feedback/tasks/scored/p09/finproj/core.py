from .models import WeightedTail
from .conventions import ordered_pairs

def weighted_tail(losses, probabilities, confidence):
    pairs = ordered_pairs(losses, probabilities)
    cumulative = 0.0
    var = pairs[-1][0]
    for loss, probability in pairs:
        cumulative += probability
        if cumulative + 1e-12 >= confidence:
            var = loss
            break
    tail = remaining = 1 - confidence
    total = 0.0
    for loss, probability in reversed(pairs):
        taken = min(probability, remaining)
        total += loss * taken
        remaining -= taken
        if remaining <= 1e-14:
            break
    return WeightedTail(var, total / tail, tail)
