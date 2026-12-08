"""Fixed post-pilot spot transfer; existing fill primitives, no live services."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from statistics import mean, stdev
import numpy as np

from agenthon_quant.trading import opening_fill, period_metrics
from agenthon_financial.study import rebalance, read_rows
from studies.transfer_bitstamp_pre2017.admission import canonical

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'studies/transfer_bitstamp_2026'


def configuration():
    p=json.loads((HERE/'protocol.json').read_text())
    a=json.loads((HERE/'worked-cost-addendum.json').read_text())
    return p,a


def momentum_targets(rows):
    return [None if i<20 else int(r['close']>rows[i-20]['close']) for i,r in enumerate(rows)]


def fit_weight(rows):
    targets=momentum_targets(rows)
    values=[x for r,x in zip(rows,targets,strict=True) if r['date']<='2025-12-31' and x is not None]
    if not values: raise ValueError('No eligible calibration signals')
    return {'through':'2025-12-31','valid':len(values),'positive':sum(values),'weight':sum(values)/len(values)}


def paths(rows,weight,delay,fee_bps,slip_bps,omit_sales=False):
    targets=momentum_targets(rows)
    selected=[i for i,r in enumerate(rows) if '2026-10-01'<=r['date']<='2026-11-28']
    if len(selected)!=59: raise ValueError('Exactly59 evaluation sessions required')
    output={}
    for arm in ['momentum20','passive_mix']:
        cash,units,previous=10000.,0.,10000.
        path=[]
        for j,i in enumerate(selected):
            r=rows[i]; q=r[f'price_{delay}']; target=targets[i-1]
            if target is None: raise ValueError('Previous completed20-close signal unavailable')
            before_cash,before_units=cash,units
            rate=fee_bps/10000
            if arm=='momentum20':
                if omit_sales and target==0:rate=0.
                cash,units,quantity,fill,charge,drag=opening_fill(cash,units,target,q,rate,slip_bps/10000)
            elif j==0:
                target=weight
                cash,units,quantity,fill,charge,drag=rebalance(cash,units,weight,q,rate,slip_bps/10000)
            else:
                target=None;quantity,fill,charge,drag=0.,None,0.,0.
            equity=cash+units*r['close']
            path.append(dict(date=r['date'],signal_session=rows[i-1]['date'],quote=q,close=r['close'],
                             execution_proxy_minute=r[f'minute_{delay}'],target_for_open=target,
                             cash_before=before_cash,shares_before=before_units,cash=cash,shares=units,
                             trade_quantity=quantity,fill_price=fill,fee=charge,slippage_cost=drag,
                             equity=equity,daily_return=equity/previous-1,exposure=units*r['close']/equity,
                             quoted_notional=abs(quantity)*q,turnover=abs(quantity)*q/(before_cash+before_units*q)))
            previous=equity
        output[arm]=path
    return output


def metrics(path):
    m=period_metrics(path,10000.)
    daily=[r['daily_return'] for r in path]; sd=stdev(daily)
    m.update(sharpe=mean(daily)*math.sqrt(365)/sd if sd else None)
    return m


def rank(value,epsilon):
    if value is None or not math.isfinite(value):return 'undefined'
    return 'momentum' if value>epsilon else 'passive' if value<-epsilon else 'tie'


def comparison(books):
    m={arm:metrics(path) for arm,path in books.items()}
    a,b=m['momentum20'],m['passive_mix']
    sharpe=None if a['sharpe'] is None or b['sharpe'] is None else a['sharpe']-b['sharpe']
    wealth=a['ending_equity']-b['ending_equity']
    return {'portfolios':m,'delta_sharpe':sharpe,'delta_wealth_usd':wealth,
            'sharpe_rank':rank(sharpe,1e-10),'wealth_rank':rank(wealth,1e-6)}


def intervals(books):
    x=np.array([[a['daily_return'],b['daily_return']] for a,b in zip(books['momentum20'],books['passive_mix'],strict=True)])
    n=len(x);draws=4000;block=20;rng=np.random.default_rng(20261121)
    starts=rng.integers(0,n,size=(draws,(n+block-1)//block))
    ids=((starts[:,:,None]+np.arange(block))%n).reshape(draws,-1)[:,:n]
    sample=x[ids]
    with np.errstate(divide='ignore',invalid='ignore'):
        s=sample.mean(axis=1)/sample.std(axis=1,ddof=1)*math.sqrt(365)
        delta=s[:,0]-s[:,1]
        ret=np.prod(1+sample,axis=1)-1
        dr=ret[:,0]-ret[:,1]
    return {name:{'interval95':np.quantile(v,[.025,.975]).tolist() if np.isfinite(v).all() else None,
                  'undefined_draws':int((~np.isfinite(v)).sum()),'draws':draws,'block_sessions':block,
                  'seed':20261121,'sessions':n}
            for name,v in [('sharpe_delta',delta),('total_return_delta',dr)]}


def run(data_dir,out):
    if out.exists(): raise FileExistsError('Use a fresh output directory')
    p,addendum=configuration()
    admission=json.loads((data_dir/'admission.json').read_text())
    raw=(data_dir/'sessions.csv').read_bytes()
    if admission['status']!='ADMITTED' or hashlib.sha256(raw).hexdigest()!=admission['sessions_sha256']:
        raise ValueError('Admitted sessions identity required')
    rows=read_rows(raw);weight=fit_weight(rows)
    config=dict(p['analysis']['scenarios']);config['worked_cost']=[5,20,4]
    allpaths={};result={};verified={}
    from .independent import verify
    for name,(delay,fee,slip) in config.items():
        book=paths(rows,weight['weight'],delay,fee,slip)
        allpaths[name]=book;result[name]=comparison(book)
        verified[name]=verify(rows,delay,fee,slip,False,book,result[name])
    delay,fee,slip=config['worked_cost']
    faulty=paths(rows,weight['weight'],delay,fee,slip,True)
    allpaths['worked_cost_sale_fee_omitted']=faulty
    result['worked_cost_sale_fee_omitted']=comparison(faulty)
    verified['worked_cost_sale_fee_omitted']=verify(rows,delay,fee,slip,True,faulty,result['worked_cost_sale_fee_omitted'])
    correct=result['worked_cost'];wrong=result['worked_cost_sale_fee_omitted']
    secondary={}
    for criterion in ['sharpe','wealth']:
        a,b=correct[criterion+'_rank'],wrong[criterion+'_rank']
        secondary[criterion]={'clean_rank':a,'faulty_rank':b,'strict_reversal':{a,b}=={'momentum','passive'}}
    cleanpath=allpaths['worked_cost']['momentum20'];badpath=faulty['momentum20']
    first=next(({'date':a['date'],'clean':a,'faulty':b} for a,b in zip(cleanpath,badpath,strict=True)
                if not math.isclose(a['equity'],b['equity'],rel_tol=3e-10,abs_tol=2e-8)),None)
    count=sum(e['trade_quantity']<0 for e in cleanpath)
    ratio=(1-.002)**(-count)
    actual=badpath[-1]['equity']/cleanpath[-1]['equity']
    if not math.isclose(actual,ratio,rel_tol=3e-10,abs_tol=2e-8):raise ValueError('Sale-count identity failed')
    summary={'study':p['study'],'evaluation':p['candidate']['evaluation'],'observations':59,
             'weight2026':weight,'scenarios':result,'conditional_uncertainty':intervals(allpaths['base']),
             'secondary_fault':{'ranks':secondary,'first_changed_sale':first,'sales':count,
                                'wealth_overstatement_usd':badpath[-1]['equity']-cleanpath[-1]['equity'],
                                'terminal_ratio':actual,'identity_ratio':ratio}}
    receipt={'admission_sha256':hashlib.sha256((data_dir/'admission.json').read_bytes()).hexdigest(),
             'sessions_sha256':hashlib.sha256(raw).hexdigest(),'independent':verified,
             'code_sha256':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                            for f in [Path(__file__),HERE/'independent.py',HERE/'protocol.json',HERE/'worked-cost-addendum.json',
                                      ROOT/'src/agenthon_quant/trading.py',ROOT/'src/agenthon_financial/study.py']}}
    out.mkdir(parents=True)
    for name,value in [('summary.json',summary),('ledger.json',allpaths),('verification.json',receipt)]:
        (out/name).write_bytes(canonical(value))
    table=io.StringIO();w=csv.writer(table,lineterminator='\n')
    w.writerow(['scenario','momentum_sharpe','passive_sharpe','delta_sharpe','momentum_wealth_usd','passive_wealth_usd','delta_wealth_usd','sharpe_rank','wealth_rank'])
    for name,r in result.items():
        a,b=r['portfolios']['momentum20'],r['portfolios']['passive_mix']
        w.writerow([name,a['sharpe'],b['sharpe'],r['delta_sharpe'],a['ending_equity'],b['ending_equity'],r['delta_wealth_usd'],r['sharpe_rank'],r['wealth_rank']])
    (out/'table.csv').write_text(table.getvalue())
    return summary


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('admitted',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();r=run(a.admitted,a.out)
    print(json.dumps({'study':r['study'],'base_delta_sharpe':r['scenarios']['base']['delta_sharpe'],'uncertainty':r['conditional_uncertainty'],'secondary':r['secondary_fault']['ranks']},indent=2))
