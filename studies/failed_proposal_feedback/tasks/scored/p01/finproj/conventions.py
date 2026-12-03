def parent_fee(notional, fee_bps, minimum):
    return max(minimum, notional * fee_bps / 10000)
