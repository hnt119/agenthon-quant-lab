from dataclasses import dataclass

@dataclass(frozen=True)
class OptionPrices:
    call: float
    put: float
