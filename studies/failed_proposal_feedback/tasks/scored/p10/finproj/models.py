from dataclasses import dataclass

@dataclass(frozen=True)
class FlowRisk:
    max_drawdown: float
    time_weighted_return: float
    terminal_wealth: float
    total_external_flows: float
