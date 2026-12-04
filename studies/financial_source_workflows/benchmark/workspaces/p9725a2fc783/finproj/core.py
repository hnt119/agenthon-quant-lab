from .models import Settlement
from .conventions import basis_points

def settle(cash, quantity, trade_quantity, side, price, fee_rate_bps, slippage_bps):
    execution_price = price * (1 + side * basis_points(slippage_bps))
    notional = trade_quantity * execution_price
    fee = notional * basis_points(fee_rate_bps)
    closing_cash = cash - side * (notional + fee)
    return Settlement(closing_cash, quantity + side * trade_quantity, notional, fee, execution_price)
