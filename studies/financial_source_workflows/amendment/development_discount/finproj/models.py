from dataclasses import dataclass

@dataclass(frozen=True)
class DiscountQuote:
    early_payment: float
    present_cost_waiting: float
    present_cost_early: float
    npv_savings: float
