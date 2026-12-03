from dataclasses import dataclass

@dataclass(frozen=True)
class WeightedTail:
    value_at_risk: float
    expected_shortfall: float
    tail_probability: float
