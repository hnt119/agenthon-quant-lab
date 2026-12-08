"""Independent synthetic spot bookkeeping from the public contract prose only.

Uses Python's Decimal, not Quant Lab calculations. Outputs go beside this file
or into a supplied new directory. All prices and assumptions are synthetic.
"""
import argparse
import copy
from datetime import date, timedelta
from decimal import Decimal, getcontext
import json
from pathlib import Path

getcontext().prec = 40
D = Decimal

def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')

def make(out):
    out.mkdir(parents=True, exist_ok=True)
    bars = []
    for i in range(12):
        bars.append({'date': str(date(2026, 2, 1) + timedelta(days=i)),
                     'open': 80 + 3*i, 'close': 82 + 3*i})
    contract = dict(id='independent-synthetic-quote-sell-fee', synthetic=True,
                    initial_cash=12500, fee_bps=18, slippage_bps=7,
                    lookback=3, comparison='ge', passive_weight=0.35,
                    fee_basis='quote', fee_sides='sell',
                    evaluation_start=bars[4]['date'],
                    rebalance_dates=[bars[i]['date'] for i in (4,7,10)], bars=bars)
    rows = []
    fee_rate, slip = D('0.0018'), D('0.0007')
    for arm in ('active', 'passive'):
        cash, units, previous, peak = D(12500), D(0), D(12500), D(12500)
        for i in range(4, len(bars)):
            bar = bars[i]
            quote, close = D(bar['open']), D(bar['close'])
            before_cash, before_units = cash, units
            target = D(1) if arm == 'active' else (
                D('0.35') if bar['date'] in contract['rebalance_dates'] else None)
            quantity, fee, fill = D(0), D(0), None
            if target is not None:
                # Quote-marked equity loses adverse spread and sell fees.
                # (units+q)*quote = target*(equity - abs(q)*cost_per_unit)
                gap = target * (cash + units*quote) - units*quote
                if gap:
                    sign = D(1) if gap > 0 else D(-1)
                    unit_fee = fee_rate * quote if sign < 0 else D(0)
                    cost = quote*slip + unit_fee
                    quantity = gap / (quote + sign*target*cost)
                    fill = quote * (1 + sign*slip)
                    fee = abs(quantity) * unit_fee
                    cash -= quantity*fill + fee
                    units += quantity
            equity = cash + units*close
            peak = max(peak, equity)
            timestamp = bar['date'] + 'T00:05:00+00:00'
            row = dict(date=bar['date'], arm=arm,
                       signal_date=bars[i-1]['date'] if arm == 'active' else None,
                       information_time=bar['date']+'T00:00:00+00:00' if arm == 'active' else None,
                       decision_time=timestamp if target is not None else None,
                       execution_time=timestamp if quantity else None,
                       cash_before=before_cash, cash=cash, fee=fee, equity=equity,
                       units_before=before_units, units=units, quantity=quantity,
                       target=target, exposure=units*close/equity, quote=quote,
                       fill=fill, daily_return=equity/previous-1, drawdown=equity/peak-1)
            rows.append({k: float(v) if isinstance(v, D) else v for k,v in row.items()})
            previous = equity
    write(out/'contract.json', contract)
    write(out/'candidate.initial.json', rows)
    # Metadata-only corrections learned from retained checker receipts. Neither
    # the contract nor any independently calculated financial number changes.
    normalized = copy.deepcopy(rows)
    for row in normalized:
        for key in ('information_time', 'decision_time', 'execution_time'):
            if isinstance(row[key], str):
                row[key] = row[key].replace('+00:00', 'Z')
    write(out/'candidate.utc-z.json', normalized)
    active_decision = copy.deepcopy(normalized)
    for row in active_decision:
        if row['arm'] == 'active':
            row['decision_time'] = row['date'] + 'T00:00:00Z'
    write(out/'candidate.decision.json', active_decision)
    final = copy.deepcopy(active_decision)
    for row in final:
        row['decision_time'] = row['date'] + 'T00:00:00Z'
    write(out/'candidate.json', final)
    fault = copy.deepcopy(final)
    next(r for r in fault if r['date']=='2026-02-08' and r['arm']=='active')['cash'] += 2.5
    write(out/'transcription-fault.json', fault)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path(__file__).parent)
    make(parser.parse_args().output)
