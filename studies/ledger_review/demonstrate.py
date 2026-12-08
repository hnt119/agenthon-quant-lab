"""Create new deterministic public inputs and independently check supplied books.

The examples use the ordinary spot engine to generate candidate books, not saved
scores. The checker reconstructs the stated contract separately using Decimal.
All files are written only to a fresh output directory.
"""
from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path

from studies.dated_discrepancy import finance
from .checker import review


def contract():
    closes = [100, 103, 98, 108, 112, 104, 95, 91, 105, 113, 119, 108, 96, 101, 118, 125, 110, 107]
    bars = [dict(date=str(date(2025, 1, 1)+timedelta(days=i)),
                 open=round((closes[i-1] if i else 99)*(1.003 if i % 2 else .997), 8), close=value)
            for i, value in enumerate(closes)]
    return dict(synthetic=True, initial_cash=10000, fee_bps=80, slippage_bps=15,
                lookback=3, passive_weight=.55, rebalance_dates=[bars[4]["date"], bars[10]["date"]],
                evaluation_start=bars[4]["date"], bars=bars)


def examples():
    inputs = contract()
    clean = finance.clean_program(inputs)
    omitted_fee = dict(clean, fee_sides="buy")
    lookahead = dict(clean, signal_lag=0)
    ledgers = dict(clean=finance.simulate(clean, inputs), omitted_sale_fee=finance.simulate(omitted_fee, inputs),
                   lookahead_signal=finance.simulate(lookahead, inputs))
    valuation = deepcopy(ledgers["clean"])
    # A $1,000 intermediate mark error changes neither information timing nor
    # the submitted return series or terminal wealth. Ranking alone misses it.
    valuation[4]["equity"] += 1000
    ledgers["material_valuation_same_ranking"] = valuation
    return inputs, ledgers


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def build(directory):
    destination = Path(directory)
    destination.mkdir(parents=True, exist_ok=False)
    inputs, ledgers = examples()
    write_new(destination/"contract.json", inputs)
    summary = {}
    for name, rows in ledgers.items():
        write_new(destination/(name+".ledger.json"), rows)
        result = review(inputs, rows)
        write_new(destination/(name+".review.json"), result)
        summary[name] = dict(verdict=result["verdict"], first_discrepancy=result["first_discrepancy"],
                             ranking_impact=result["ranking_impact"], financial_conclusion=result["financial_conclusion"])
    write_new(destination/"summary.json", summary)
    return summary


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), sort_keys=True, indent=2))
