from dataclasses import dataclass

@dataclass(frozen=True)
class ExCouponQuote:
    accrued_per100: float
    dirty_per100: float
    cash_consideration: float
