from .models import RefundAccount
from .conventions import refund_parts

def refund_orders(cash, orders, refunds):
    lookup = {order['order_id']: order for order in orders}
    refunded = retained_fee = units = 0.0
    for item in refunds:
        order = lookup[item['order_id']]
        gross, fee = refund_parts(order, item['units'])
        refunded += gross - fee
        retained_fee += fee
        units += item['units']
    return RefundAccount(cash - refunded, refunded, retained_fee, units)
