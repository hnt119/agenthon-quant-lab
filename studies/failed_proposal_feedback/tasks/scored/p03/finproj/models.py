from dataclasses import dataclass

@dataclass(frozen=True)
class MarkedNAV:
    cash_base: float
    positions_base: float
    external_flows_base: float
    nav: float
