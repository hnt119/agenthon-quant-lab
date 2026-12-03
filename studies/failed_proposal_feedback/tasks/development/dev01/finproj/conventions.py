def transfer_fee(base_amount, fixed, minimum, bps):
    return max(minimum, fixed + base_amount * bps / 10000)
