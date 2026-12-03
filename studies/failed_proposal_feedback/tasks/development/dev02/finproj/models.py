from dataclasses import dataclass

@dataclass(frozen=True)
class TaxLots:
    remaining_quantity: float
    remaining_cost: float
    cost_sold: float
    realized_gain: float
    cash_proceeds: float
