"""Private probes. These inputs are sent only to the isolated observation harness."""
from copy import deepcopy

def cases(family):
    out=[]
    def add(name, kwargs, category='numerical'):
        out.append(dict(id=f'{family}:{name}',category=category,kwargs=deepcopy(kwargs)))
    if family=='trade':
        b=dict(cash=10000,quantity=15,trade_quantity=4,side=1,price=123.45,fee_rate_bps=17,slippage_bps=9)
        for name,mods,tag in [('buy',{},'numerical'),('sell',dict(side=-1),'numerical'),('zero-fee',dict(fee_rate_bps=0),'regression'),('zero-slippage',dict(slippage_bps=0),'regression'),('minimum-size',dict(trade_quantity=1e-8),'regression'),('fractional',dict(trade_quantity=.125,price=731.17),'numerical'),('liquidate',dict(side=-1,trade_quantity=15),'regression'),('tiny',dict(price=.0031,trade_quantity=.0002),'numerical'),('large',dict(cash=1e7,price=97341.25,trade_quantity=500),'numerical')]: add(name,b|mods,tag)
    elif family=='portfolio':
        b=dict(cash={'USD':500,'EUR':-200},positions=[dict(asset='A',currency='EUR',quantity=3),dict(asset='B',currency='JPY',quantity=-7)],prices={'A':40,'B':200},fx_rates={'USD':1,'EUR':1.13,'JPY':.0167},units=80)
        add('mixed',b)
        add('empty',dict(cash={},positions=[],prices={},fx_rates={},units=1),'regression')
        add('debt-only',b|dict(cash={'EUR':-300},positions=[]),'numerical')
        add('cash-only',b|dict(cash={'EUR':150},positions=[]),'regression')
        add('fractional',b|dict(units=3.7),'numerical')
        add('negative-nav',b|dict(cash={'USD':-10000}),'numerical')
        add('zero-components',b|dict(cash={'USD':0},positions=[dict(asset='A',currency='EUR',quantity=0)]),'regression')
        scaled=deepcopy(b);scaled['cash']={k:v*10 for k,v in b['cash'].items()};scaled['positions']=[x|dict(quantity=x['quantity']*10) for x in b['positions']];scaled['units']*=10;add('scale',scaled,'regression')
    elif family=='option':
        b=dict(spot=103,strike=100,years=.73,rate=.037,dividend_yield=.061,volatility=.28)
        for name,mods,tag in [('dividend',{},'numerical'),('zero-dividend',dict(dividend_yield=0),'regression'),('negative-rate',dict(rate=-.02),'numerical'),('short-itm',dict(years=.01),'regression'),('short-otm',dict(years=.01,spot=80),'regression'),('low-vol',dict(volatility=.02),'regression'),('low-vol-put',dict(volatility=.02,spot=80),'regression'),('small-time',dict(years=.01,volatility=1.5),'numerical'),('deep-put',dict(spot=20,strike=200,years=4),'numerical'),('long',dict(years=12,dividend_yield=.09),'numerical')]: add(name,b|mods,tag)
    elif family=='bond':
        b=dict(clean_price=97.3,annual_coupon_rate=.06,frequency=2,previous_coupon='2024-01-31',next_coupon='2024-07-31',settlement='2024-04-03',face=250000)
        for name,mods,tag in [('leap-period',{},'numerical'),('coupon-date',dict(settlement='2024-01-31'),'regression'),('last-day',dict(settlement='2024-07-30'),'numerical'),('zero-coupon',dict(annual_coupon_rate=0),'regression'),('quarter',dict(frequency=4,previous_coupon='2023-11-30',next_coupon='2024-02-29',settlement='2024-01-01'),'numerical'),('uneven',dict(previous_coupon='2025-02-28',next_coupon='2025-08-31',settlement='2025-05-17'),'numerical'),('face100',dict(face=100),'regression'),('premium',dict(clean_price=112.67,face=13750),'numerical')]: add(name,b|mods,tag)
    elif family=='risk':
        for name,losses,alpha,tag in [('fractional',[1,2,3,10],.625,'numerical'),('integral',[1,2,3,10],.5,'regression'),('ties',[2,2,2,9,9],.7,'numerical'),('all-gains',[-10,-5,-3,-1],.625,'numerical'),('two-equal',[7,7],.99,'regression'),('unsorted',[7,-2,100,0,3],.7,'numerical'),('half-tail',[2,-1,8],.5,'regression'),('tiny-tail',[1,8,4],.995,'numerical'),('constant',[-3,-3,-3],.9,'regression')]: add(name,dict(losses=losses,confidence=alpha),tag)
    elif family=='fx':
        b=dict(foreign_notional=250000,contract_rate=1.12,spot=1.09,domestic_rate=.04,foreign_rate=.015,years=1.7)
        for name,mods,tag in [('receivable',{},'numerical'),('payable',dict(foreign_notional=-250000),'numerical'),('equal-rates',dict(foreign_rate=.04),'regression'),('short-term',dict(years=.01),'regression'),('zero-notional',dict(foreign_notional=0),'regression'),('negative-rates',dict(domestic_rate=-.03,foreign_rate=-.01),'numerical'),('long',dict(years=15),'numerical'),('zero-rates',dict(domestic_rate=0,foreign_rate=0),'regression')]: add(name,b|mods,tag)
    else: raise ValueError('Unknown family')
    return out
