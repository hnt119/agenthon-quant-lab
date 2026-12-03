def ordered_pairs(losses, probabilities):
    weights = [1 / len(losses)] * len(losses)
    return sorted(zip(losses, weights))
