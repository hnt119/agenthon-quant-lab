from dataclasses import dataclass

@dataclass(frozen=True)
class TailRisk:
    var: float
    expected_shortfall: float
    tail_mass: float
