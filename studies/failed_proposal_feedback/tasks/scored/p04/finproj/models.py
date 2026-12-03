from dataclasses import dataclass

@dataclass(frozen=True)
class FundUnits:
    nav: float
    units: float
    unit_price: float
    time_weighted_return: float
