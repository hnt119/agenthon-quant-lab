from dataclasses import dataclass

@dataclass(frozen=True)
class BondQuote:
    accrued_interest: float
    dirty_price: float
    cash_consideration: float
