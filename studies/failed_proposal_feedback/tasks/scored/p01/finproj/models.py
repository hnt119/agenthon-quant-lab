from dataclasses import dataclass

@dataclass(frozen=True)
class FillAccount:
    closing_cash: float
    fees_paid: float
    bought_quantity: float
    sold_quantity: float
