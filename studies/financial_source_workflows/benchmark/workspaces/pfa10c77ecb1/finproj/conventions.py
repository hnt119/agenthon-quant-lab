def split_balances(balances):
    return sum(max(x, 0) for x in balances), sum(max(-x, 0) for x in balances)
