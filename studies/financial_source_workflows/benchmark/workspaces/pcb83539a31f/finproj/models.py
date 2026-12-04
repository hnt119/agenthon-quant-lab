from dataclasses import dataclass

@dataclass(frozen=True)
class Valuation:
    gross_assets: float
    liabilities: float
    nav: float
    unit_price: float
