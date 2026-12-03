from dataclasses import dataclass

@dataclass(frozen=True)
class RefundAccount:
    closing_cash: float
    refund_total: float
    fee_not_refunded: float
    units_refunded: float
