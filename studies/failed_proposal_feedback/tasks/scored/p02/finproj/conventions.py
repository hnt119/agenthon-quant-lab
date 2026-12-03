def refund_parts(order, units):
    fraction = units / order['units']
    fee = order['nonrefundable_fee']
    return order['total_paid'] * fraction, fee
