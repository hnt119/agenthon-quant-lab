from dataclasses import dataclass

@dataclass(frozen=True)
class ForwardValue:
    forward_rate: float
    domestic_present_value: float
