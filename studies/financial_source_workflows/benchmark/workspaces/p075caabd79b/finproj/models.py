from dataclasses import dataclass

@dataclass(frozen=True)
class Settlement:
    cash: float
    quantity: float
    notional: float
    fee: float
    execution_price: float
