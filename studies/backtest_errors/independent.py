"""Decimal oracle from admitted session CSV; no engine/verifier imports.

The reference is rebuilt from market data, never from reported positions.
Audit order is date, momentum then passive, then the frozen FIELDS order.
"""
import csv
import json
import math
from datetime import date, timedelta
from decimal import Decimal, localcontext
from pathlib import Path

D = Decimal
ARMS = ('momentum20', 'passive_mix')
CASES = ('clean', 'future_close', 'sale_fee_omitted', 'cash_restart')
FIELDS = ('signal_session', 'feature_cutoff', 'decision_time',
          'target_for_open', 'carried_cash', 'carried_shares', 'before_cash', 'before_shares', 'execution_proxy_time',
          'execution_time', 'quote', 'close', 'trade_quantity', 'fill_price', 'fee',
          'slippage_cost', 'cash', 'shares', 'equity', 'pnl', 'daily_return',
          'drawdown', 'turnover', 'quoted_notional', 'exposure')


def _plain(value):
    if isinstance(value, D):
        return float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def _metrics(path, start):
    n = len(path)
    returns = [r['daily_return'] for r in path]
    avg = sum(returns) / n
    sd = (sum((r-avg)**2 for r in returns) / (n-1)).sqrt() if n > 1 else D(0)
    end = path[-1]['equity']
    growth = end / start
    peak, worst = start, D(0)
    for r in path:
        peak = max(peak, r['equity'])
        worst = max(worst, 1-r['equity']/peak)
    fees = sum(r['fee'] for r in path)
    slip = sum(r['slippage_cost'] for r in path)
    return dict(starting_equity=start, ending_equity=end, pnl=end-start,
                total_return=growth-1, annual_return=growth**(D(365)/n)-1,
                annual_vol=sd*D(365).sqrt(), sharpe=avg*D(365).sqrt()/sd if sd else None,
                max_drawdown=worst, trade_events=sum(r['trade_quantity'] != 0 for r in path),
                fees=fees, slippage_cost=slip, transaction_cost=fees+slip,
                turnover=sum(r['turnover'] for r in path),
                quoted_traded_notional=sum(r['quoted_notional'] for r in path),
                mean_close_exposure=sum(r['exposure'] for r in path)/n,
                sessions_in_market_fraction=D(sum(r['shares'] > 0 for r in path))/n,
                ending_cash=path[-1]['cash'], ending_shares=path[-1]['shares'], observations=n)


def reconstruct(csv_path, case='clean', protocol=None):
    """Compute both books and every pooled/year metric using Decimal(40)."""
    if case not in CASES:
        raise ValueError('Unknown authored mechanism')
    if protocol is None:
        protocol = json.loads(Path(__file__).with_name('protocol.json').read_text())
    with localcontext() as context:
        context.prec = 40
        return _plain(_reconstruct(csv_path, case, protocol))


def _reconstruct(csv_path, case, protocol):
    with Path(csv_path).open(newline='') as source:
        rows = list(csv.DictReader(source))
    if not rows or len({r['date'] for r in rows}) != len(rows):
        raise ValueError('Missing/duplicate sessions')
    for a, b in zip(rows, rows[1:]):
        if date.fromisoformat(b['date'])-date.fromisoformat(a['date']) != timedelta(days=1):
            raise ValueError('Sessions must be in contiguous UTC order')
    closes = [D(r['close']) for r in rows]
    signals = [None if i < 20 else int(closes[i] > closes[i-20]) for i in range(len(rows))]
    start_day, end_day = protocol['evaluation']
    indices = [i for i, r in enumerate(rows) if start_day <= r['date'] <= end_day]
    if not indices or indices[0] < 21:
        raise ValueError('Missing signal warmup/evaluation')
    if rows[indices[0]]['date'] != start_day or rows[indices[-1]]['date'] != end_day:
        raise ValueError('Incomplete evaluation')
    years = sorted({rows[i]['date'][:4] for i in indices})
    weights = {}
    for year in years:
        prior = [s for s, r in zip(signals, rows) if r['date'] < year+'-01-01' and s is not None]
        if not prior:
            raise ValueError('No eligible passive training signals')
        weights[int(year)] = dict(through=str(int(year)-1)+'-12-31', valid=len(prior),
                                  positive=sum(prior), weight=D(sum(prior))/len(prior))
    initial = D(str(protocol['accounts']['initial_usd']))
    fee = D(str(protocol['cost']['fee_bps']))/10000
    slip = D(str(protocol['cost']['adverse_slippage_bps']))/10000
    entries, portfolios = [], {}
    for arm in ARMS:
        cash, units, previous, peak = initial, D(0), initial, initial
        path = []
        for i in indices:
            bar = rows[i]
            day, year = bar['date'], bar['date'][:4]
            quote, close = D(bar['price_5']), closes[i]
            old_cash, old_units = cash, units
            if case == 'cash_restart' and arm == 'momentum20' and day.endswith('-01-01') and day != start_day:
                cash, units = previous, D(0)
            si = i if case == 'future_close' and arm == 'momentum20' else i-1
            target = (D(signals[si]) if arm == 'momentum20' else
                      weights[int(year)]['weight'] if day.endswith('-01-01') else None)
            before_cash, before_units = cash, units
            pretrade = cash+units*quote
            q, fill, charge, drag = D(0), None, D(0), D(0)
            if target is not None:
                gap = target*pretrade-units*quote
                if gap:
                    side = D(1) if gap > 0 else D(-1)
                    rate = D(0) if case == 'sale_fee_omitted' and arm == 'momentum20' and side < 0 else fee
                    fill = quote*(1+side*slip)
                    # Cash paid per quoted dollar, buy or sell, and the target equation.
                    factor = (fill/quote)*(1+side*rate)
                    q = gap/(quote*(1+target*(factor-1)))
                    charge = abs(q)*fill*rate
                    drag = abs(q)*quote*slip
                    cash -= q*fill+charge
                    units += q
                    if target == 0:
                        units = D(0)
                    if target == 1:
                        cash = D(0)
            equity = cash+units*close
            peak = max(peak, equity)
            proxy = day+f"T{int(bar['minute_5'])//60:02d}:{int(bar['minute_5'])%60:02d}:00Z"
            availability = str(date.fromisoformat(rows[si]['date'])+timedelta(days=1))+'T00:00:00Z'
            row = dict(date=day, arm=arm, scenario='cost_path', signal_session=rows[si]['date'],
                       signal_available_time=availability, feature_cutoff=availability,
                       decision_time=day+'T00:00:00Z', execution_proxy_time=proxy,
                       execution_time=proxy if q else None, target_for_open=target,
                       carried_cash=old_cash, carried_shares=old_units,
                       before_cash=before_cash, before_shares=before_units, quote=quote, close=close,
                       trade_quantity=q, fill_price=fill, fee=charge, slippage_cost=drag,
                       cash=cash, shares=units, equity=equity, pnl=equity-previous,
                       daily_return=equity/previous-1, drawdown=1-equity/peak,
                       turnover=abs(q)*quote/pretrade, quoted_notional=abs(q)*quote,
                       exposure=units*close/equity)
            path.append(row)
            previous = equity
        entries.extend(path)
        metrics = {'pooled': _metrics(path, initial)}
        period_start = initial
        for year in years:
            section = [r for r in path if r['date'].startswith(year)]
            metrics[year] = _metrics(section, period_start)
            period_start = section[-1]['equity']
        portfolios[arm] = metrics
    return dict(entries=entries, portfolios=portfolios, weights=weights)


def _equal(candidate, reference):
    if type(reference) is int:
        return type(candidate) is int and candidate == reference
    if type(reference) is float:
        return (type(candidate) in (int, float) and math.isfinite(candidate)
                and math.isclose(candidate, reference, rel_tol=3e-10, abs_tol=2e-8))
    return type(candidate) is type(reference) and candidate == reference


def audit(entries, reference):
    """First daily contract violation; both input row order and coverage are checked."""
    expected = reference['entries'] if isinstance(reference, dict) else reference
    paths = {arm: [r for r in entries if r.get('arm') == arm] for arm in ARMS}
    refs = {arm: [r for r in expected if r['arm'] == arm] for arm in ARMS}
    if len(entries) != len(expected) or any(len(paths[a]) != len(refs[a]) for a in ARMS):
        return dict(status='failed', date=None, arm=None, field='coverage', reason='daily book coverage',
                    reference=len(expected), expected=len(expected), candidate=len(entries),
                    actual=len(entries), independent_count=0)
    for ix in range(len(refs[ARMS[0]])):
        for arm in ARMS:
            actual, wanted = paths[arm][ix], refs[arm][ix]
            for field in ('date',)+FIELDS:
                if field not in actual or not _equal(actual[field], wanted[field]):
                    return dict(status='failed', date=wanted['date'], arm=arm, field=field,
                                reason='clean contract mismatch: '+field, reference=wanted[field], expected=wanted[field],
                                actual=actual.get(field), candidate=actual.get(field), reference_book=wanted,
                                candidate_book=actual, independent_count=ix*len(ARMS)+ARMS.index(arm))
    return dict(status='passed', portfolio_sessions=len(expected), independent_count=len(expected))


def validate(csv_path, case, entries, portfolios, protocol=None):
    """Independently validate the *declared* mechanism, including the passive book."""
    reference = reconstruct(csv_path, case, protocol)
    result = audit(entries, reference)
    if result['status'] != 'passed':
        result['reason'] = 'declared mechanism mismatch: '+result['field']
        return result
    return check_metrics(portfolios, reference)


def check_metrics(portfolios, reference):
    """Validate material metrics against an already reconstructed reference."""
    if set(portfolios) != set(ARMS):
        return dict(status='failed', field='portfolio coverage', date=None, arm=None,
                    independent_count=0, expected=list(ARMS), actual=list(portfolios))
    checked = 0
    for arm in ARMS:
        expected = reference['portfolios'][arm]
        if set(portfolios[arm]) != set(expected):
            return dict(status='failed', arm=arm, field='period coverage', date=None,
                        independent_count=checked, expected=list(expected), actual=list(portfolios[arm]))
        for period, metrics in expected.items():
            for field, value in metrics.items():
                actual = portfolios[arm][period].get(field)
                if field not in portfolios[arm][period] or not _equal(actual, value):
                    return dict(status='failed', arm=arm, period=period, field=field,
                                reason='independent material metric mismatch', reference=value, expected=value, candidate=actual,
                                actual=actual, date=None, independent_count=checked)
            checked += 1
    return dict(status='passed', portfolio_sessions=len(reference['entries']), period_summaries=checked, independent_count=checked)
