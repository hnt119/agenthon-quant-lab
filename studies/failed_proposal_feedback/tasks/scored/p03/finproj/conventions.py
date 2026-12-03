def to_base(amount, quote):
    if quote['convention'] == 'base_per_local':
        return amount * quote['rate']
    return amount / quote['rate']
