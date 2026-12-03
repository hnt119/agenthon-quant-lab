from dataclasses import dataclass

@dataclass(frozen=True)
class MarginAccount:
    closing_cash: float
    total_variation_margin: float
    fees_paid: float
    final_position: float
