"""Independent Decimal transaction/metric reconstruction; no engine/verifier imports."""
from decimal import Decimal, localcontext
import math


def replay(rows,delay,fee_bps,slip_bps,omit_sales):
    with localcontext() as ctx:
        ctx.prec=40
        D=lambda x:Decimal(str(x))
        close=[D(r['close']) for r in rows]
        signals=[None if i<20 else int(c>close[i-20]) for i,c in enumerate(close)]
        eligible=[s for r,s in zip(rows,signals,strict=True) if r['date']<='2025-12-31' and s is not None]
        # Synthetic tests may supply only a warmup; their neutral weight is explicit in test data.
        if not eligible:raise ValueError('Independent annual training unavailable')
        weight=D(sum(eligible))/D(len(eligible))
        fee,slip=D(fee_bps)/10000,D(slip_bps)/10000
        selected=[i for i,r in enumerate(rows) if '2026-10-01'<=r['date']<='2026-11-28']
        output={}
        for arm in ['momentum20','passive_mix']:
            cash,units,previous=D(10000),D(0),D(10000);path=[]
            for j,i in enumerate(selected):
                r=rows[i];quote=D(r[f'price_{delay}']);mark=D(r['close'])
                beforecash,beforeunits=cash,units
                target=signals[i-1] if arm=='momentum20' else weight if j==0 else None
                quantity,fill,charge,drag=D(0),None,D(0),D(0)
                if arm=='passive_mix' and j==0:
                    fill=quote*(1+slip)
                    # Direct post-fee quote-value equation from all-cash opening.
                    quantity=weight*cash/((1-weight)*quote+weight*fill*(1+fee))
                    charge=quantity*fill*fee
                    cash-=quantity*fill+charge;units+=quantity
                elif arm=='momentum20' and target==1 and units==0:
                    fill=quote*(1+slip);quantity=cash/(fill*(1+fee))
                    charge=quantity*fill*fee;cash=D(0);units=quantity
                elif arm=='momentum20' and target==0 and units>0:
                    fill=quote*(1-slip);quantity=-units
                    charge=(-quantity)*fill*(D(0) if omit_sales else fee)
                    cash+=(-quantity)*fill-charge;units=D(0)
                if fill is not None:drag=abs(quantity)*abs(fill-quote)
                equity=cash+units*mark
                path.append({'date':r['date'],'signal_session':rows[i-1]['date'],'target_for_open':target,
                             'cash_before':beforecash,'shares_before':beforeunits,'cash':cash,'shares':units,
                             'trade_quantity':quantity,'fill_price':fill,'fee':charge,'slippage_cost':drag,
                             'equity':equity,'daily_return':equity/previous-1,'exposure':units*mark/equity,
                             'quoted_notional':abs(quantity)*quote,'turnover':abs(quantity)*quote/(beforecash+beforeunits*quote)})
                previous=equity
            output[arm]=path
        return output


def statistics(path):
    with localcontext() as ctx:
        ctx.prec=40
        D=Decimal;n=D(len(path));daily=[r['daily_return'] for r in path]
        mean=sum(daily)/n
        sd=(sum((x-mean)**2 for x in daily)/(n-1)).sqrt()
        peak=D(10000);drawdown=D(0)
        for r in path:
            peak=max(peak,r['equity']);drawdown=max(drawdown,1-r['equity']/peak)
        sums={k:sum(r[k] for r in path) for k in ['fee','slippage_cost','quoted_notional','turnover']}
        return {'ending_equity':path[-1]['equity'],'ending_cash':path[-1]['cash'],'ending_shares':path[-1]['shares'],
                'total_return':path[-1]['equity']/10000-1,'pnl':path[-1]['equity']-10000,'starting_equity':D(10000),
                'observations':len(path),'trade_events':sum(r['trade_quantity']!=0 for r in path),
                'fees':sums['fee'],'slippage_cost':sums['slippage_cost'],'transaction_cost':sums['fee']+sums['slippage_cost'],
                'quoted_traded_notional':sums['quoted_notional'],'turnover':sums['turnover'],
                'max_drawdown':drawdown,'mean_close_exposure':sum(r['exposure'] for r in path)/n,
                'sessions_in_market_fraction':D(sum(r['shares']>0 for r in path))/n,
                'sharpe':mean/sd*D(365).sqrt() if sd else None}


def near(expected,actual,label):
    if expected is None or actual is None:
        if expected is not None or actual is not None:raise ValueError(label)
    elif not math.isclose(float(expected),float(actual),rel_tol=3e-10,abs_tol=2e-8):
        raise ValueError(f'{label}: expected{expected}, observed{actual}')


def verify(rows,delay,fee,slip,omit,books,result):
    rebuilt=replay(rows,delay,fee,slip,omit)
    checked=0
    for arm,path in rebuilt.items():
        if len(path)!=len(books[arm]):raise ValueError('Ledger cardinality')
        for expected,actual in zip(path,books[arm],strict=True):
            for key,value in expected.items():
                if key in ('date','signal_session'):
                    if value!=actual[key]:raise ValueError('Information timing')
                else:near(value,actual[key],f'{arm}:{expected["date"]}:{key}')
                checked+=1
        m=statistics(path)
        for key,value in m.items():near(value,result['portfolios'][arm][key],f'{arm}:metric:{key}');checked+=1
    a,b=[statistics(rebuilt[k]) for k in ('momentum20','passive_mix')]
    ds=None if a['sharpe'] is None or b['sharpe'] is None else a['sharpe']-b['sharpe']
    near(ds,result['delta_sharpe'],'Sharpe contrast')
    near(a['ending_equity']-b['ending_equity'],result['delta_wealth_usd'],'Wealth contrast')
    return {'status':'PASS','portfolio_sessions':sum(len(v) for v in rebuilt.values()),'checked_fields':checked+2,
            'decimal_precision':40,'engine_imported':False}
