"""Bounded declarative financial programs and an independent Decimal ledger.

Programs select explicit accounting rules. They cannot run Python, access files,
import modules or contact a network. Inputs are synthetic UTC daily observations.
"""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal, localcontext
import math
from statistics import mean, stdev

PROGRAM_OPTIONS = {
    'signal_lag': [0, 1], 'comparison': ['gt', 'lt', 'ge'],
    'fee_basis': ['fill', 'quote', 'equity'], 'fee_sides': ['both', 'buy', 'sell'],
    'slippage': ['adverse', 'favorable', 'none'],
    'return_origin': ['initial', 'first_close'], 'mark': ['close', 'open', 'fill'],
    'passive_schedule': ['declared', 'daily', 'initial_only'],
    'carry': ['continuous', 'cash_at_year'],
}
ABS_TOL = 1e-7
REL_TOL = 1e-10
ARMS = ('active', 'passive')


def clean_program(path=None):
    path = path or {}
    return dict(lookback=path.get('lookback', 2), passive_weight=path.get('passive_weight', .5),
                signal_lag=1, comparison=path.get('comparison', 'gt'),
                fee_basis=path.get('fee_basis', 'fill'), fee_sides=path.get('fee_sides', 'both'),
                slippage='adverse', return_origin='initial', mark='close',
                passive_schedule='declared', carry='continuous')


def program_schema():
    fields = {key: {'type': 'integer' if type(values[0]) is int else 'string',
                    'enum': list(values)} for key, values in PROGRAM_OPTIONS.items()}
    fields.update(lookback={'type': 'integer', 'minimum': 2, 'maximum': 60},
                  passive_weight={'type': 'number', 'minimum': 0, 'maximum': 1})
    return dict(type='object', additionalProperties=False, required=list(fields), properties=fields)


def validate_program(program):
    if not isinstance(program, dict) or set(program) != set(clean_program()):
        raise ValueError('Program requires exactly the declared rule fields')
    for key, options in PROGRAM_OPTIONS.items():
        if type(program[key]) is not type(options[0]) or program[key] not in options:
            raise ValueError('Unsupported program rule '+key)
    if type(program['lookback']) is not int or not 2 <= program['lookback'] <= 60:
        raise ValueError('Invalid lookback')
    weight = program['passive_weight']
    if type(weight) not in (int, float) or not math.isfinite(weight) or not 0 <= weight <= 1:
        raise ValueError('Invalid passive weight')
    return deepcopy(program)


def _path(path):
    bars = path.get('bars')
    if not isinstance(bars, list) or not 4 <= len(bars) <= 512:
        raise ValueError('Expected 4 to 512 daily bars')
    previous = None
    for bar in bars:
        day = date.fromisoformat(bar['date'])
        if day.isoformat() != bar['date'] or previous and day-previous != timedelta(days=1):
            raise ValueError('Bars require contiguous, ordered UTC dates')
        previous = day
        for field in ('open', 'close'):
            value = bar[field]
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError('Prices must be positive and finite')
    validate_program(clean_program(path))
    if path.get('fee_basis', 'fill') not in ('fill', 'quote'):
        raise ValueError('Contract fee basis must be fill or quote notional')
    start = next((i for i, bar in enumerate(bars) if bar['date'] == path['evaluation_start']), None)
    if start is None or start < path['lookback']+1 or len(bars)-start < 2:
        raise ValueError('Insufficient completed-close warmup or evaluation')
    for field in ('initial_cash', 'fee_bps', 'slippage_bps'):
        v = path[field]
        if type(v) not in (int, float) or not math.isfinite(v) or v < 0:
            raise ValueError('Invalid '+field)
    if path['initial_cash'] <= 0 or path['fee_bps'] >= 1000 or path['slippage_bps'] >= 1000:
        raise ValueError('Input outside accounting bounds')
    scheduled = path['rebalance_dates']
    eligible = {bar['date'] for bar in bars[start:]}
    if (not isinstance(scheduled, list) or scheduled != sorted(set(scheduled)) or
            not set(scheduled) <= eligible or bars[start]['date'] not in scheduled):
        raise ValueError('Passive calendar requires its first evaluation date and valid unique dates')
    return bars, start


def contract_text(path):
    _path(path)
    comparison = {'gt': 'strictly above', 'lt': 'strictly below', 'ge': 'at least'}[path.get('comparison', 'gt')]
    return (
        f"Synthetic spot accounts start with ${path['initial_cash']} each, in cash, at {path['evaluation_start']}. "
        f"The active account targets all BTC when the previous completed UTC close is {comparison} its close "
        f"{path['lookback']} sessions earlier, and zero BTC otherwise. The passive account targets "
        f"{path['passive_weight']} BTC weight on rebalance_dates and drifts between them. "
        "Every date's supplied open is the first eligible quote at 00:05 UTC. A previous daily close is available "
        "at 00:00 UTC on the next date. Execute only after availability. Solve fractional quantity for the "
        "target weight at the raw quote using post-cost equity. No leverage, shorts, cash interest or terminal liquidation. "
        f"The fee is {path['fee_bps']} bp of {path.get('fee_basis','fill')} notional on "
        f"{path.get('fee_sides','both')} sides. Adverse slippage is {path['slippage_bps']} bp per trade. "
        "Carry cash and units continuously across all dates and years. Mark every day at its close. "
        "Measure day-one return relative to initial capital, then relative to the preceding closing wealth. "
        "Net Sharpe is arithmetic daily mean divided by sample standard deviation times sqrt(365), zero interest. "
        "Ending wealth is marked cash plus BTC. Ties use 1e-10 Sharpe and $1e-6 wealth; zero variance Sharpe is undefined. "
        "Program semantics: lookback and passive_weight supply those constants; signal_lag counts completed rows backward "
        "from execution date (0 includes that date's close, 1 uses the preceding close); comparison gt/lt/ge compares "
        "the selected close to its lookback close. fee_basis fill/quote/equity charges the percentage on fill notional, "
        "raw-quote notional, or the whole pretrade equity per order. fee_sides chooses both/buy/sell. slippage "
        "adverse raises buy prices and lowers sale prices; favorable does the opposite; none uses the quote. "
        "return_origin initial includes day-one change from initial capital; first_close assigns zero day-one return. "
        "mark close/open/fill values active units at that close, open, or most recent fill respectively. "
        "passive_schedule declared/daily/initial_only follows rebalance_dates, every date, or the initial date only. "
        "carry continuous retains inventory; cash_at_year converts active inventory at the previous close without "
        "a liquidation order each later January 1. Fee/slippage/valuation/return/carry rule variations apply to "
        "the active account; passive fees, slippage, close valuation, and return/carry accounting follow this contract."
    )


def _fill(cash, units, target, quote, program, fee, slip):
    if target is None:
        return cash, units, 0., None, 0.
    # Preserve the established spot engine for its supported all-in/flat contract.
    if (target in (0, 1) and program['fee_basis'] == 'fill' and
            program['fee_sides'] == 'both' and program['slippage'] == 'adverse'):
        from agenthon_quant.trading import opening_fill
        balance, holding, quantity, fill, charge, _ = opening_fill(cash, units, target, quote, fee, slip)
        return balance, holding, quantity, fill, charge
    equity = cash+units*quote
    gap = target*equity-units*quote
    if abs(gap) <= 1e-12*max(1., equity):
        return cash, units, 0., None, 0.
    side = 1 if gap > 0 else -1
    rate = fee if program['fee_sides'] == 'both' or program['fee_sides'] == ('buy' if side > 0 else 'sell') else 0.
    direction = {'adverse': 1, 'favorable': -1, 'none': 0}[program['slippage']]
    fill = quote*(1+side*slip*direction)
    if program['fee_basis'] == 'equity':
        charge = rate*equity
        quantity = (target*(equity-charge)-units*quote)/(quote+target*(fill-quote))
    else:
        basis = fill if program['fee_basis'] == 'fill' else quote
        quantity = gap/(quote+target*(fill-quote+side*rate*basis))
        charge = abs(quantity)*basis*rate
    cash -= quantity*fill+charge
    units += quantity
    if target == 0:
        units = 0.
    if target == 1:
        cash = 0.
    return cash, units, quantity, fill, charge


def simulate(program, path):
    program = validate_program(program)
    bars, start = _path(path)
    if start < program['lookback']+1:
        raise ValueError('Program lookback exceeds available warmup')
    output = []
    for arm in ARMS:
        cash, units, previous, peak = float(path['initial_cash']), 0., float(path['initial_cash']), float(path['initial_cash'])
        last_fill = None
        for i in range(start, len(bars)):
            bar = bars[i]
            day, quote = bar['date'], float(bar['open'])
            before_cash, before_units = cash, units
            if program['carry'] == 'cash_at_year' and arm == 'active' and day.endswith('-01-01') and i > start:
                cash, units = previous, 0.
            signal_index = i-program['signal_lag']
            comparison = program['comparison']
            left = bars[signal_index]['close']
            right = bars[signal_index-program['lookback']]['close']
            positive = left > right if comparison == 'gt' else left < right if comparison == 'lt' else left >= right
            if arm == 'active':
                target = float(positive)
            else:
                scheduled = (day in path['rebalance_dates'] if program['passive_schedule'] == 'declared' else
                             True if program['passive_schedule'] == 'daily' else i == start)
                target = program['passive_weight'] if scheduled else None
            rules = program if arm == 'active' else clean_program(path)
            cash, units, quantity, fill, fee = _fill(cash, units, target, quote, rules,
                path['fee_bps']/10000, path['slippage_bps']/10000)
            if fill is not None:
                last_fill = fill
            mark = (bar['close'] if arm == 'passive' or program['mark'] == 'close' else
                    bar['open'] if program['mark'] == 'open' else last_fill or bar['open'])
            equity = cash+units*mark
            denominator = equity if arm == 'active' and i == start and program['return_origin'] == 'first_close' else previous
            peak = max(peak, equity)
            output.append(dict(date=day, arm=arm, signal_date=bars[signal_index]['date'] if arm == 'active' else None,
                information_time=(str(date.fromisoformat(bars[signal_index]['date'])+timedelta(days=1))+'T00:00:00Z') if arm == 'active' else None,
                decision_time=day+'T00:00:00Z', execution_time=day+'T00:05:00Z' if quantity else None,
                cash_before=before_cash, units_before=before_units, target=target, quote=quote,
                quantity=quantity, fill=fill, fee=fee, cash=cash, units=units, equity=equity,
                daily_return=equity/denominator-1, drawdown=1-equity/peak,
                exposure=units*bar['close']/(cash+units*bar['close'])))
            previous = equity
    return output


def independent(path):
    """Reconstruct the stated contract using Decimal, without candidate rules."""
    bars, start = _path(path)
    with localcontext() as ctx:
        ctx.prec = 40
        D = lambda value: Decimal(str(value))
        records = []
        initial = D(path['initial_cash'])
        rate, drag = D(path['fee_bps'])/10000, D(path['slippage_bps'])/10000
        for portfolio in ARMS:
            dollars, coins, prior, high = initial, Decimal(0), initial, initial
            for ix in range(start, len(bars)):
                bar = bars[ix]
                current, closing = D(bar['open']), D(bar['close'])
                old_dollars, old_coins = dollars, coins
                yesterday = ix-1
                recent = D(bars[yesterday]['close'])
                earlier = D(bars[yesterday-path['lookback']]['close'])
                relation = path.get('comparison', 'gt')
                on = {'gt': recent > earlier, 'lt': recent < earlier, 'ge': recent >= earlier}[relation]
                weight = (Decimal(int(on)) if portfolio == 'active' else
                          D(path['passive_weight']) if bar['date'] in path['rebalance_dates'] else None)
                amount, price, commission = Decimal(0), None, Decimal(0)
                value = dollars+coins*current
                if weight is not None:
                    excess = weight*value-coins*current
                    if abs(excess) > Decimal('1e-12')*max(Decimal(1), value):
                        buying = excess > 0
                        price = current*(1+drag if buying else 1-drag)
                        applies = path.get('fee_sides', 'both') in ('both', 'buy' if buying else 'sell')
                        unit_charge = (price if path.get('fee_basis', 'fill') == 'fill' else current)*(rate if applies else 0)
                        # Algebraic post-cost target. Separate buy and sale equations.
                        if buying:
                            amount = excess/(current+weight*(price+unit_charge-current))
                        else:
                            amount = excess/(current+weight*(price-unit_charge-current))
                        commission = abs(amount)*unit_charge
                        dollars = dollars-amount*price-commission
                        coins = coins+amount
                        if weight == 0:
                            coins = Decimal(0)
                        if weight == 1:
                            dollars = Decimal(0)
                nav = dollars+coins*closing
                high = max(high, nav)
                day = bar['date']
                values = dict(date=day, arm=portfolio, signal_date=bars[yesterday]['date'] if portfolio == 'active' else None,
                    information_time=day+'T00:00:00Z' if portfolio == 'active' else None,
                    decision_time=day+'T00:00:00Z', execution_time=day+'T00:05:00Z' if amount else None,
                    cash_before=old_dollars, units_before=old_coins, target=weight, quote=current,
                    quantity=amount, fill=price, fee=commission, cash=dollars, units=coins, equity=nav,
                    daily_return=nav/prior-1, drawdown=1-nav/high, exposure=coins*closing/nav)
                records.append({key: float(v) if isinstance(v, Decimal) else v for key, v in values.items()})
                prior = nav
        return records


def metrics(rows):
    result = {}
    for arm in ARMS:
        observations = [r for r in rows if r['arm'] == arm]
        if len(observations) < 2:
            raise ValueError('Need two daily values for both portfolios')
        returns = [r['daily_return'] for r in observations]
        sd = stdev(returns)
        result[arm] = dict(sharpe=mean(returns)*math.sqrt(365)/sd if sd else None,
            wealth=observations[-1]['equity'], max_drawdown=max(r['drawdown'] for r in observations),
            fills=sum(r['quantity'] != 0 for r in observations), fees=sum(r['fee'] for r in observations),
            mean_exposure=mean(r['exposure'] for r in observations))
    return result


def independent_metrics(rows):
    """Separate Decimal aggregation of returns and valuation endpoints."""
    answer = {}
    with localcontext() as ctx:
        ctx.prec = 40
        for arm in ARMS:
            entries = [r for r in rows if r['arm'] == arm]
            if len(entries) < 2:
                raise ValueError('Need two daily values for both portfolios')
            returns = [Decimal(str(r['daily_return'])) for r in entries]
            avg = sum(returns)/len(returns)
            deviation = (sum((r-avg)**2 for r in returns)/(len(returns)-1)).sqrt()
            answer[arm] = dict(sharpe=float(avg*Decimal(365).sqrt()/deviation) if deviation else None,
                wealth=entries[-1]['equity'], max_drawdown=max(r['drawdown'] for r in entries),
                fills=len([r for r in entries if r['quantity']]), fees=float(sum(Decimal(str(r['fee'])) for r in entries)),
                mean_exposure=float(sum(Decimal(str(r['exposure'])) for r in entries)/len(entries)))
    return answer


def _winners(summary):
    result = {}
    for field, tolerance in (('sharpe', 1e-10), ('wealth', 1e-6)):
        active, passive = (summary[a][field] for a in ARMS)
        if active is None or passive is None or not all(math.isfinite(v) for v in (active, passive)):
            result[field] = 'undefined'
        else:
            result[field] = 'tie' if abs(active-passive) <= tolerance else 'active' if active > passive else 'passive'
    return result


def winners(rows):
    return _winners(metrics(rows))


def independent_winners(rows):
    return _winners(independent_metrics(rows))


def discrepancy(actual, expected):
    """Return the first dated mismatch in session/arm/contract-field order."""
    if not isinstance(actual, list) or len(actual) != len(expected):
        return dict(date=expected[0]['date'], field='coverage', observed=len(actual) if isinstance(actual, list) else None,
                    expected=len(expected))
    lookup = {(r['date'], r['arm']): r for r in actual if isinstance(r, dict) and 'date' in r and 'arm' in r}
    for desired in sorted(expected, key=lambda row: (row['date'], ARMS.index(row['arm']))):
        observed = lookup.get((desired['date'], desired['arm']))
        if observed is None:
            return dict(date=desired['date'], field=desired['arm']+'.coverage', observed=None, expected='one daily row')
        for key, value in desired.items():
            candidate = observed.get(key)
            if type(value) in (int, float):
                same = type(candidate) in (int, float) and math.isfinite(candidate) and math.isclose(candidate,value,rel_tol=REL_TOL,abs_tol=ABS_TOL)
            else:
                same = type(candidate) is type(value) and candidate == value
            if not same:
                return dict(date=desired['date'], field=desired['arm']+'.'+key, observed=candidate, expected=value)
    return None
