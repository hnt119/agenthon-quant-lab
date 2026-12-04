from dataclasses import dataclass

@dataclass(frozen=True)
class Remittance:
    foreign_sent: float
    base_purchase: float
    fees_paid: float
    closing_cash: float
