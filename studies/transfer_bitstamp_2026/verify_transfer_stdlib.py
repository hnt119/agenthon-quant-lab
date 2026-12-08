"""Read-only stdlib reconstruction from admitted daily sessions.

No producer, engine, Decimal checker or research package imports. NumPy is used
outside this verifier solely to materialize the exact frozen RNG index starts.
"""
if not __debug__:
    raise RuntimeError("Verification requires assertions; optimized Python is refused")

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, stdev
from datetime import date,timedelta

ROOT = RESULT = OUT = STARTS = None
checks=0


def load(path):return json.loads(path.read_bytes())
def hashed(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def evidence_name(path):
    # Result identity stays stable whether the result folder is inside or outside checkout.
    if path.is_relative_to(RESULT):
        return 'result/'+path.relative_to(RESULT).as_posix()
    return path.relative_to(ROOT).as_posix()
def close(actual,expected,label):
    global checks
    checks+=1
    if actual is None or expected is None:
        assert actual is expected,(label,actual,expected)
    elif type(actual) in (int,float) and type(expected) in (int,float):
        assert math.isfinite(actual) and math.isclose(actual,expected,rel_tol=3e-10,abs_tol=2e-8),(label,actual,expected)
    else:assert actual==expected,(label,actual,expected)


def ranks(value,epsilon):
    return 'undefined' if value is None or not math.isfinite(value) else 'momentum' if value>epsilon else 'passive' if value<-epsilon else 'tie'


def stats(ledger):
    r=[x['daily_return'] for x in ledger]
    deviation=stdev(r)
    high=10000.;drawdown=0.
    for row in ledger:
        high=max(high,row['equity']);drawdown=max(drawdown,1-row['equity']/high)
    end=ledger[-1]
    return dict(sharpe=mean(r)/deviation*math.sqrt(365) if deviation else None,
                ending_equity=end['equity'],ending_cash=end['cash'],ending_shares=end['shares'],
                total_return=end['equity']/10000-1,pnl=end['equity']-10000,max_drawdown=drawdown,
                trade_events=sum(x['trade_quantity']!=0 for x in ledger),fees=sum(x['fee'] for x in ledger),
                slippage_cost=sum(x['slippage_cost'] for x in ledger),mean_close_exposure=mean(x['exposure'] for x in ledger))


def account(rows,indices,weight,delay,fee_bps,slip_bps,arm,omit=False):
    cash,coin,previous=10000.,0.,10000.
    ledger=[];rate=fee_bps/10000;slip=slip_bps/10000
    for step,ix in enumerate(indices):
        source=rows[ix];quote=float(source['price_'+str(delay)]);mark=float(source['close'])
        before_cash,before_coin=cash,coin
        # Session yesterday compares with exactly 20 completed sessions earlier.
        signal=int(float(rows[ix-1]['close'])>float(rows[ix-21]['close']))
        quantity,fill,fee,drag=0.,None,0.,0.
        target=signal if arm=='momentum20' else weight if step==0 else None
        if arm=='passive_mix' and step==0:
            fill=quote*(1+slip)
            # Solve coin*quote / (cash_after+coin*quote)=weight.
            coin=weight*cash/(quote+weight*(fill*(1+rate)-quote))
            quantity=coin
            fee=coin*fill*rate
            cash-=coin*fill+fee
            drag=coin*(fill-quote)
        elif arm=='momentum20' and signal==1 and coin==0:
            fill=quote*(1+slip)
            quantity=cash/(fill*(1+rate));coin=quantity
            fee=quantity*fill*rate
            drag=quantity*(fill-quote)
            cash=0.
        elif arm=='momentum20' and signal==0 and coin>0:
            fill=quote*(1-slip)
            quantity=-coin
            fee=0. if omit else coin*fill*rate
            drag=coin*(quote-fill)
            cash+=coin*fill-fee;coin=0.
        wealth=cash+coin*mark
        ledger.append(dict(date=source['date'],signal_session=rows[ix-1]['date'],target_for_open=target,
                           quote=quote,close=mark,cash_before=before_cash,shares_before=before_coin,
                           cash=cash,shares=coin,trade_quantity=quantity,fill_price=fill,fee=fee,
                           slippage_cost=drag,equity=wealth,daily_return=wealth/previous-1,
                           exposure=coin*mark/wealth,execution_proxy_minute=int(source['minute_'+str(delay)]),
                           quoted_notional=abs(quantity)*quote,turnover=abs(quantity)*quote/(before_cash+before_coin*quote)))
        previous=wealth
    return ledger


def percentile(values,q):
    values=sorted(values);point=(len(values)-1)*q
    lo=math.floor(point);hi=math.ceil(point)
    return values[lo]+(values[hi]-values[lo])*(point-lo)


def frozen_bootstrap(base):
    supplied=load(STARTS)
    assert supplied['seed']==20261121 and supplied['draws']==4000
    starts=supplied['starts'];assert len(starts)==4000 and all(len(s)==3 and all(type(i)is int and 0<=i<59 for i in s) for s in starts)
    sharpes=[];returns=[];undefined=0
    source=[[r['daily_return'] for r in base[arm]] for arm in ('momentum20','passive_mix')]
    degenerate=[]
    for number,blocks in enumerate(starts):
        ids=[(start+j)%59 for start in blocks for j in range(20)][:59]
        samples=[[r[i] for i in ids] for r in source]
        deviations=[stdev(r) for r in samples]
        if any(sd==0 for sd in deviations):
            undefined+=1;degenerate.append(number)
        else:sharpes.append((mean(samples[0])/deviations[0]-mean(samples[1])/deviations[1])*math.sqrt(365))
        returns.append(math.prod(1+r for r in samples[0])-math.prod(1+r for r in samples[1]))
    return dict(sharpe_undefined=undefined,sharpe_interval95=None if undefined else [percentile(sharpes,q) for q in (.025,.975)],
                return_undefined=sum(not math.isfinite(x) for x in returns),return_interval95=[percentile(returns,q) for q in (.025,.975)],
                degenerate_draw_numbers=degenerate,randomness='Exact frozen NumPy2.5.4 PCG64 starts only; independent stdlib accounting and statistics.',
                starts_sha256=hashed(STARTS))


def main():
    session_path=ROOT/'experiments/transfer-bitstamp-octnov2026-v1/sessions.csv'
    with session_path.open() as file:rows=list(csv.DictReader(file))
    dates=[r['date'] for r in rows]
    assert dates==[(date(2017,1,1)+timedelta(days=i)).isoformat() for i in range(3619)]
    assert max(dates)=='2026-11-28'
    admission=load(session_path.with_name('admission.json'))
    assert hashed(session_path)==admission['sessions_sha256']
    original=ROOT/'experiments/btc-financial-v1/sessions.csv'
    assert session_path.read_bytes().startswith(original.read_bytes())
    eligible=[int(float(rows[i]['close'])>float(rows[i-20]['close'])) for i in range(20,len(rows)) if dates[i]<='2025-12-31']
    weight=sum(eligible)/len(eligible)
    assert (sum(eligible),len(eligible))==(1809,3267)
    indices=[i for i,d in enumerate(dates) if '2026-10-01'<=d<='2026-11-28'];assert len(indices)==59
    summary=load(RESULT/'summary.json');reported=load(RESULT/'ledger.json')
    close(weight,summary['weight2026']['weight'],'2026 target')
    protocol=load(ROOT/'studies/transfer_bitstamp_2026/protocol.json')
    scenarios=dict(protocol['analysis']['scenarios'])
    scenarios.update(worked_cost=[5,20,4],worked_cost_sale_fee_omitted=[5,20,4])
    comparisons={};all_books={};first_passive=None
    for name,(delay,fee,slip) in scenarios.items():
        books={arm:account(rows,indices,weight,delay,fee,slip,arm,omit=(name.endswith('_omitted') and arm=='momentum20')) for arm in ('momentum20','passive_mix')}
        all_books[name]=books
        computed={}
        for arm,ledger in books.items():
            for ix,(actual,expected) in enumerate(zip(ledger,reported[name][arm],strict=True)):
                for field,value in actual.items():close(value,expected[field],f'{name}/{arm}/{ix}/{field}')
                close(actual['equity'],actual['cash']+actual['shares']*actual['close'],'cash+units')
            computed[arm]=stats(ledger)
            for field,value in computed[arm].items():close(value,summary['scenarios'][name]['portfolios'][arm][field],f'{name}/{arm}/{field}')
        a,b=computed['momentum20'],computed['passive_mix']
        ds=a['sharpe']-b['sharpe'] if a['sharpe']is not None and b['sharpe']is not None else None
        dw=a['ending_equity']-b['ending_equity']
        comparisons[name]=dict(portfolios=computed,delta_sharpe=ds,delta_wealth_usd=dw,sharpe_rank=ranks(ds,1e-10),wealth_rank=ranks(dw,1e-6))
        for field in ('delta_sharpe','delta_wealth_usd','sharpe_rank','wealth_rank'):close(comparisons[name][field],summary['scenarios'][name][field],name+'/'+field)
    first_passive=all_books['base']['passive_mix'][0]
    open_weight=first_passive['shares']*first_passive['quote']/(first_passive['cash']+first_passive['shares']*first_passive['quote'])
    close(open_weight,weight,'passive first quote post-cost weight')
    bootstrap=frozen_bootstrap(all_books['base'])
    close(bootstrap['sharpe_undefined'],summary['conditional_uncertainty']['sharpe_delta']['undefined_draws'],'undefined bootstrap count')
    close(bootstrap['sharpe_interval95'],summary['conditional_uncertainty']['sharpe_delta']['interval95'],'suppressed Sharpe interval')
    for i,value in enumerate(bootstrap['return_interval95']):close(value,summary['conditional_uncertainty']['total_return_delta']['interval95'][i],'return interval')
    clean=all_books['worked_cost']['momentum20'];bad=all_books['worked_cost_sale_fee_omitted']['momentum20']
    sales=[x for x in clean if x['trade_quantity']<0]
    assert len(sales)==1
    sale=sales[0];fault_sale=next(x for x in bad if x['date']==sale['date'])
    gross=-sale['trade_quantity']*sale['quote']*(1-.0004)
    close(sale['cash'],gross*(1-.002),'20/4 clean sale identity')
    close(fault_sale['cash'],gross,'20/4 omitted-fee gross identity')
    close(bad[-1]['equity']/clean[-1]['equity'],(1-.002)**(-len(sales)),'20/4 compounded identity')
    fault=dict(date=sale['date'],units_before=sale['shares_before'],raw_quote=sale['quote'],sale_fill=sale['fill_price'],
               sale_gross=gross,omitted_fee=gross*.002,clean_sale_cash=sale['cash'],faulty_sale_cash=fault_sale['cash'],
               terminal_overstatement=bad[-1]['equity']-clean[-1]['equity'],ratio=bad[-1]['equity']/clean[-1]['equity'])
    # Data-only rejected-candidate check; no 2015 portfolio computation.
    trial_dir=ROOT/'reports/transfer-bitstamp-pre2017-v1'
    with (trial_dir/'daily-quality.csv').open() as f:quality=list(csv.DictReader(f))
    failed=[r for r in quality if r['eligible']=='False']
    assert [r['date'] for r in failed]==['2015-01-06','2015-01-07','2015-01-08']
    assert all(int(r['labels'])==1440 and int(r['positive_minutes'])==0 and all(int(r[k])==1 for k in ('no_positive_close','no_proxy_5','no_proxy_30')) for r in failed)
    trial=load(trial_dir/'admission.json');assert trial['status']=='BLOCKED' and trial['performance_computed']is False
    pilot=load(ROOT/'experiments/btc-momentum-pilot/protocol.json')
    prospective=load(ROOT/'observations/protocol.json')
    assert pilot['partitions']['evaluation'][1]=='2026-09-30'
    assert prospective['start']=='2026-11-30'
    assert not any(d<=pilot['partitions']['evaluation'][1] or d>=prospective['start'] for d in [dates[i] for i in indices])
    earlier=[]
    for stem in ('btc-financial-v1','btc-cost-break-even-v1','btc-weekly-cadence-v1','btc-weekly-allocation-v1'):
        p=ROOT/'experiments'/stem/'protocol.json'
        old=load(p)
        end=old['evaluation'][1] if 'evaluation' in old else str(max(old['evaluation_years']))+'-12-31'
        assert end=='2024-12-31'
        earlier.append(dict(path=str(p.relative_to(ROOT)),sha256=hashed(p),evaluation_end=end,overlap_sessions=0))
    evidence=[session_path,session_path.with_name('admission.json'),original,ROOT/'studies/transfer_bitstamp_2026/protocol.json',ROOT/'studies/transfer_bitstamp_2026/worked-cost-addendum.json',trial_dir/'daily-quality.csv',trial_dir/'admission.json',ROOT/'experiments/btc-momentum-pilot/protocol.json',ROOT/'observations/protocol.json']+[RESULT/n for n in ('summary.json','ledger.json','verification.json','table.csv')]
    receipt=dict(passed=True,stdlib_only_verifier=True,imported_producer_or_decimal_checker=False,checked_scalar_bindings=checks,
                 source_hashes={evidence_name(p):hashed(p) for p in evidence},verifier_sha256=hashed(Path(__file__)),
                 original_private_verifier_sha256='4d48c782837424f52a4ae66bdc137b621c6fc496c4badfdc9c41cd19df9fd6d8',
                 original_private_receipt_sha256='89f352d727759f9f672b4396baf5d94eda569d97e0bf8f83e238cee027de949a',
                 annual_target=dict(positive=sum(eligible),eligible=len(eligible),weight=weight,first_quote_post_cost_weight=open_weight,first_passive=first_passive),
                 scenarios=comparisons,secondary_sale_identity=fault,bootstrap=bootstrap,
                 date_boundaries=dict(source_first=dates[0],source_last=dates[-1],evaluation_first=dates[indices[0]],evaluation_last=dates[indices[-1]],evaluation_sessions=59,
                                      pilot_last=pilot['partitions']['evaluation'][1],prospective_start=prospective['start'],prior_pilot_evaluation_overlap=0,prospective_evaluation_overlap=0,original_sessions_byte_prefix_equal=True,
                                      earlier_financial_protocols=earlier),
                 rejected_trial=dict(status='BLOCKED',failure_dates=[r['date'] for r in failed],all_three_have_1440_labels_zero_positive_minutes=True,performance_computed=False),
                 limitations=['Daily admitted sessions independently replayed; minute-source authenticity and feed arrival not authenticated by this ledger audit.',
                              'Rejected-trial check reads retained daily quality; direct raw-minute check is separately reported if available.',
                              'Exact prescribed resampling indices use NumPy PCG64; return accounting and bootstrap statistics are independent stdlib calculations.',
                              'Prior protocol bounds and original dataset prefix checked; no claim that market history was unknown to all observers.'])
    receipt["data_attribution"]={'derived_data_license': 'CC BY-SA 4.0', 'historical_attribution': 'Zielak (mczielinski), Bitcoin Historical Data, Kaggle v706; normalized by ff137/bitstamp-btcusd-minute-data.', 'api_updates_attribution': 'Bitstamp BTC/USD minute data, github.com/ff137/bitstamp-btcusd-minute-data; API-only portion CC BY 4.0.', 'terms_url': 'https://github.com/ff137/bitstamp-btcusd-minute-data/blob/caba5c3966a578d42ccd2fb71a0d65af830b118a/DATA_LICENSE', 'transformations': 'Daily positive-volume UTC close and delayed opening proxies, combined source portions, fixed transfer accounting and independent verification; preserve original credits and change notices.'}
    (OUT/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps(dict(passed=True,checked=checks,weight=weight,first_passive=first_passive,base=comparisons['base'],fault=fault,bootstrap={k:v for k,v in bootstrap.items() if k!='degenerate_draw_numbers'}),indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True,help='Repository checkout')
    parser.add_argument('--result',type=Path,required=True,help='Frozen transfer result directory')
    parser.add_argument('--out',type=Path,required=True,help='Fresh independent evidence directory')
    parser.add_argument('--bootstrap-starts',type=Path,required=True,help='Exact frozen PCG64 starts artifact')
    args=parser.parse_args()
    ROOT=args.root.resolve(strict=True)
    RESULT=args.result.resolve(strict=True)
    STARTS=args.bootstrap_starts.resolve(strict=True)
    OUT=args.out.resolve()
    OUT.mkdir(parents=True,exist_ok=False)
    main()
