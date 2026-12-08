"""Offline transaction replay of the frozen 41-setting sell-fee sensitivity."""
import copy
import csv
import hashlib
import json
import math
from pathlib import Path

from studies.backtest_errors import books, independent
from studies.backtest_errors.run import require_pass
from studies.backtest_errors.summary import case_row, first_economic_change
from agenthon_financial.reproduce import compare

ROOT = books.ROOT
PROTOCOL = ROOT / 'studies/sale_fee_sensitivity/protocol.json'
FREEZE = '2f188b1'
PROTOCOL_SHA = '098e3473b8ebcf3d98c1dfe08fd38af89c360b6f06000886e4f00754df8e9039'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + '\n')


def measure():
    if sha(PROTOCOL) != PROTOCOL_SHA:
        raise ValueError('Frozen sensitivity protocol changed')
    spec = json.loads(PROTOCOL.read_text())
    for name, checksum in spec['inputs_sha256'].items():
        if sha(ROOT / name) != checksum:
            raise ValueError('Frozen sensitivity input changed: ' + name)
    inputs = books.load_inputs()
    published = json.loads((ROOT / 'reports/btc-cost-break-even-v1/grid.json').read_text())
    if [row['lambda'] for row in published] != [i / 20 for i in range(41)]:
        raise ValueError('Original 41-setting grid differs')
    grid, checks, first_sale = [], [], None
    for saved in published:
        lam = saved['lambda']
        config = {**inputs, 'protocol': copy.deepcopy(inputs['protocol']), 'frozen_grid_row': saved}
        config['protocol']['cost'] = dict(**{'lambda': lam}, fee_bps=50*lam, adverse_slippage_bps=10*lam)
        clean = books.evaluate(config, 'clean')
        faulty = books.evaluate(config, 'sale_fee_omitted')
        require_pass(clean['existing_verification'], f'clean {lam} source replay')
        require_pass(clean['existing_decision_check'], f'clean {lam} decisions')
        require_pass(faulty['existing_decision_check'], f'faulty {lam} decisions')
        check = {'lambda': lam, 'clean_published_all_periods': clean['frozen_comparison'],
                 'clean_cost_replay': clean['existing_verification'],
                 'faulty_cost_replay': faulty['existing_verification']}
        for label, case, trial in [('clean','clean', clean), ('faulty','sale_fee_omitted',faulty)]:
            reference = independent.reconstruct(ROOT / 'experiments/btc-financial-v1/sessions.csv', case, config['protocol'])
            daily = independent.audit(trial['entries'], reference)
            metrics = independent.check_metrics(trial['portfolios'], reference)
            require_pass(daily, f'{label} {lam} Decimal daily')
            require_pass(metrics, f'{label} {lam} Decimal metrics')
            check[label+'_decimal_daily'] = daily
            check[label+'_decimal_metrics'] = metrics
        cp = [r for r in clean['entries'] if r['arm'] == 'passive_mix']
        fp = [r for r in faulty['entries'] if r['arm'] == 'passive_mix']
        if cp != fp:
            raise ValueError('Passive comparator changed')
        check['passive_exact_identity'] = True
        if lam == 0:
            if clean['entries'] != faulty['entries'] or clean['portfolios'] != faulty['portfolios']:
                raise ValueError('Zero-cost identity failed')
            require_pass(faulty['existing_verification'], 'zero-cost faulty replay')
            check['zero_cost_exact_identity'] = True
        elif faulty['existing_verification']['status'] != 'failed':
            raise ValueError('Positive-cost omission unexpectedly accepted')
        cr = case_row('clean', clean['portfolios'], config['protocol']['rules'], None)
        fr = case_row('sale_fee_omitted', faulty['portfolios'], config['protocol']['rules'], (cr['sharpe_rank'],cr['wealth_rank']))
        grid.append(dict(**{'lambda':lam}, fee_bps=50*lam, adverse_slippage_bps=10*lam,
                         clean=cr, faulty=fr, clean_portfolios=clean['portfolios'], faulty_portfolios=faulty['portfolios']))
        checks.append(check)
        if lam == .4:
            daily_clean = [r for r in clean['entries'] if r['arm']=='momentum20']
            daily_fault = [r for r in faulty['entries'] if r['arm']=='momentum20']
            first_sale = first_economic_change(daily_clean, daily_fault, config['protocol']['rules']['financial_checks'])
            with (ROOT/'reports/backtest-error-conclusions-v1/cases.csv').open() as stream:
                old = {r['case_id']:r for r in csv.DictReader(stream)}
            for row in (cr, fr):
                for key, value in row.items():
                    if key == 'sharpe_rank_change' or key == 'wealth_rank_change':
                        continue
                    expected = old[row['case_id']][key]
                    if isinstance(value, float):
                        if not math.isclose(value,float(expected),rel_tol=2e-12,abs_tol=1e-10):
                            raise ValueError('PR23 anchor differs: '+key)
                    elif str(value) != expected:
                        raise ValueError('PR23 anchor differs: '+key)
            original = json.loads((ROOT/'reports/backtest-error-conclusions-v1/first-events.json').read_text())
            if not compare(first_sale, original['sale_fee_omitted']['first_economic_change']):
                raise ValueError('PR23 first sale differs')
    return grid, checks, first_sale


def compact(row):
    result = {k: row[k] for k in ('lambda','fee_bps','adverse_slippage_bps')}
    for label in ('clean','faulty'):
        for name in ('delta_sharpe','sharpe_rank','delta_wealth_usd','wealth_rank','momentum_sharpe','passive_sharpe','momentum_ending_equity','passive_ending_equity'):
            result[label+'_'+name] = row[label][name]
    for criterion in ('sharpe','wealth'):
        result[criterion+'_rank_change'] = row['faulty'][criterion+'_rank_change']
    return result


def boundaries(grid):
    result = {}
    for label in ('clean','faulty'):
        for criterion in ('sharpe','wealth'):
            key = criterion+'_rank'
            result[label+'_'+criterion] = [[a['lambda'],b['lambda']] for a,b in zip(grid,grid[1:]) if a[label][key]!=b[label][key]]
    return result


def figure(grid):
    # Vector figure; the complete accessible values are in the adjacent CSV.
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="660" viewBox="0 0 900 660" role="img" aria-labelledby="title desc">',
           '<title id="title">Omitting momentum sale fees shifts two rankings</title>',
           '<desc id="desc">Clean and faulty momentum minus unchanged passive BTC/cash, at all 41 original cost settings. Positive favors momentum. Full values in grid.csv.</desc>',
           '<rect width="900" height="660" fill="white"/>',
           '<g font-family="sans-serif" font-size="14" fill="#222">',
           '<text x="65" y="25">Momentum minus executable passive BTC/cash — 2020–2024 retrospective history</text>',
           '<text x="65" y="50" fill="#22577a">Solid blue: clean</text><text x="260" y="50" fill="#9a4c00">Dashed orange: momentum sell fee omitted</text>']
    for panel, (field,title) in enumerate([('delta_sharpe','Net Sharpe difference'),('delta_wealth_usd','Ending wealth difference (USD)')]):
        top = 85 + panel*285
        values = [r[label][field] for r in grid for label in ('clean','faulty')]
        low, high = min(0,min(values)), max(0,max(values))
        pad = (high-low)*.08
        low,high = low-pad,high+pad
        y = lambda v: top+210-(v-low)/(high-low)*210
        out.append(f'<text x="65" y="{top-12}">{title}</text>')
        for j in range(5):
            value=low+(high-low)*j/4
            yy=y(value)
            tick = f'{value:,.0f}' if field == 'delta_wealth_usd' else f'{value:.3f}'
            out.append(f'<path d="M 90 {yy} H 850" stroke="#ddd"/><text x="80" y="{yy+5}" text-anchor="end">{tick}</text>')
        out.append(f'<path d="M 90 {y(0)} H 850" stroke="#333"/>')
        for label,color,dash in [('clean','#22577a',''),('faulty','#9a4c00',' stroke-dasharray="7 4"')]:
            points=' '.join(f"{90+380*r['lambda']:.3f},{y(r[label][field]):.3f}" for r in grid)
            out.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"{dash}/>')
        for multiplier in (0,.5,1,1.5,2):
            out.append(f'<text x="{90+380*multiplier}" y="{top+232}" text-anchor="middle">{multiplier:g}</text>')
        out.append(f'<text x="450" y="{top+257}" text-anchor="middle">Cost multiplier λ (fee 50λ bp; adverse slippage 10λ bp per fill)</text>')
    out.append('</g></svg>')
    return '\n'.join(out)+'\n'


def summarize_ranks(grid):
    summary = dict(boundaries=boundaries(grid))
    for criterion in ('sharpe', 'wealth'):
        rank = criterion + '_rank'
        summary[criterion + '_reversals'] = [
            row['lambda'] for row in grid if row['faulty'][rank + '_change'] == 'reversal'
        ]
        summary[criterion + '_ties_or_undefined'] = [
            row['lambda'] for row in grid
            if any(row[book][rank] in ('tie', 'undefined') for book in ('clean', 'faulty'))
        ]
    return summary


def run(out, check=None):
    out = Path(out)
    if out.exists():
        raise FileExistsError('Choose a new output directory: '+str(out))
    grid, checks, event = measure()
    out.mkdir(parents=True)
    write_json(out/'grid.json',grid)
    table=[compact(r) for r in grid]
    with (out/'grid.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(table[0]),lineterminator='\n')
        writer.writeheader(); writer.writerows(table)
    (out/'comparison.svg').write_text(figure(grid))
    write_json(out/'first-sale.json',event)
    summary = summarize_ranks(grid)
    write_json(out/'summary.json',summary)
    sources = sorted({* (ROOT/'studies/backtest_errors').glob('*.py'), * (ROOT/'studies/sale_fee_sensitivity').glob('*.py'), * (ROOT/'src/agenthon_financial').glob('*.py'), * (ROOT/'src/agenthon_quant').glob('*.py'), ROOT/'scripts/sale_fee_sensitivity.py'})
    outputs = ['grid.json','grid.csv','comparison.svg','first-sale.json','summary.json']
    write_json(out/'verification.json',dict(study='sale-fee-sensitivity-v1',protocol_commit=FREEZE,protocol_sha256=PROTOCOL_SHA,
        inputs_sha256=json.loads(PROTOCOL.read_text())['inputs_sha256'],study_code_sha256={str(p.relative_to(ROOT)):sha(p) for p in sources},
        checks=checks,outputs_sha256={name:sha(out/name) for name in outputs}))
    if check:
        for name in outputs:
            if (out/name).read_bytes() != (Path(check)/name).read_bytes():
                raise ValueError('Archived output differs: '+name)
    print(json.dumps(summary,indent=2))
