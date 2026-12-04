"""Trusted reference: consumes numerical JSON only; never loads a candidate module."""
from __future__ import annotations
import math
from datetime import date

FAMILIES = ('trade','portfolio','option','bond','risk','fx')

def reference(family, p):
    if family == 'trade':
        execution = p['price'] * (1 + p['side'] * p['slippage_bps'] / 10000)
        notional = p['trade_quantity'] * execution
        fee = notional * p['fee_rate_bps'] / 10000
        return dict(cash=p['cash']-p['side']*notional-fee,
                    quantity=p['quantity']+p['side']*p['trade_quantity'],
                    notional=notional, fee=fee, execution_price=execution)
    if family == 'portfolio':
        components = [v*p['fx_rates'][c] for c,v in p['cash'].items()]
        components.extend(x['quantity']*p['prices'][x['asset']]*p['fx_rates'][x['currency']] for x in p['positions'])
        gross = math.fsum(x for x in components if x > 0)
        liabilities = -math.fsum(x for x in components if x < 0)
        nav = gross-liabilities
        return dict(gross_assets=gross, liabilities=liabilities, nav=nav, unit_price=nav/p['units'])
    if family == 'option':
        s,k,t,r,q,v = (p[x] for x in ('spot','strike','years','rate','dividend_yield','volatility'))
        ds,dk = s*math.exp(-q*t),k*math.exp(-r*t)
        if t == 0 or v == 0:
            return dict(call=max(ds-dk,0), put=max(dk-ds,0))
        z = v*math.sqrt(t)
        d1 = (math.log(s/k)+(r-q+v*v/2)*t)/z
        d2 = d1-z
        cdf = lambda x: math.erfc(-x/math.sqrt(2))/2
        return dict(call=ds*cdf(d1)-dk*cdf(d2), put=dk*cdf(-d2)-ds*cdf(-d1))
    if family == 'bond':
        prev,nxt,settle = (date.fromisoformat(p[x]) for x in ('previous_coupon','next_coupon','settlement'))
        accrued = (100*p['annual_coupon_rate']/p['frequency'])*(settle-prev).days/(nxt-prev).days
        dirty = p['clean_price']+accrued
        return dict(accrued_interest=accrued,dirty_price=dirty,cash_consideration=p['face']*dirty/100)
    if family == 'risk':
        values=sorted(p['losses']); n=len(values); alpha=p['confidence']
        # Integrate each observation's probability interval above alpha; this also
        # handles ties without identifying any particular tied observation.
        tail=n*(1-alpha)
        weighted=math.fsum(x*max(0,min(1,(i+1)-n*alpha)) for i,x in enumerate(values))
        return dict(var=values[max(0,math.ceil(n*alpha)-1)],expected_shortfall=weighted/tail,tail_mass=tail)
    if family == 'fx':
        n,k,s,rd,rf,t=(p[x] for x in ('foreign_notional','contract_rate','spot','domestic_rate','foreign_rate','years'))
        # PV via the two discounted currency legs, algebraically independent of F.
        forward=s*math.exp((rd-rf)*t)
        pv=n*(s*math.exp(-rf*t)-k*math.exp(-rd*t))
        return dict(forward_rate=forward,domestic_present_value=pv)
    raise ValueError('Unknown family')
