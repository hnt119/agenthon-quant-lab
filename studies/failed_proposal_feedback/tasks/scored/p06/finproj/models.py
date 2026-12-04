from dataclasses import dataclass

@dataclass(frozen=True)
class BarrierCash:
    coupons: float
    principal_redemption: float
    total_cash: float
    knocked_out: float
