from .models import FlowRisk
from .conventions import gross_return

def cashflow_drawdown(initial_wealth, periods):
    previous = initial_wealth
    index = peak = 1.0
    worst = flows = 0.0
    for period in periods:
        index *= gross_return(previous, period['external_flow'], period['ending_wealth'])
        peak = max(peak, index)
        worst = max(worst, 1 - index / peak)
        flows += period['external_flow']
        previous = period['ending_wealth']
    return FlowRisk(worst, index - 1, previous, flows)
