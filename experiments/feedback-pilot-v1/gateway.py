"""Finite public financial contracts and model input projection. No file/network access."""
from decimal import Decimal, localcontext
import json
import re

RULES = {
    'bps_fee': ('bps','percent'), 'sale_sign': ('credit','debit'),
    'buy_slip': ('adverse','favorable'), 'sell_slip': ('adverse','favorable'),
    'minimum_fee': ('maximum','minimum'), 'tier_fee': ('marginal','all_upper'),
    'split_basis': ('new_per_old','old_per_new'), 'dividend_preex': ('before','after'),
    'reserved_cash': ('exclude_reserve','spend_reserve'), 'fx_quote': ('multiply','divide'),
}
CONTRACTS = {
    'bps_fee': 'Buy notional USD of an asset. The fee is fee_bps basis points of notional, with 10000 basis points per unit rate. Starting cash is cash USD. Return fee USD and closing cash USD after paying notional and the fee.',
    'sale_sign': 'Sell positive qty units from held units at quote USD per unit. Credit sale proceeds and debit the flat fee USD once. Return closing cash USD and remaining holdings units. No short sale, borrowing or other flow occurs.',
    'buy_slip': 'Buy positive qty units. quote is USD per unit and slip is an absolute adverse USD amount per unit. Increase the buy price by slip and pay the flat fee USD once. Return fill USD per unit and closing cash USD.',
    'sell_slip': 'Sell positive qty units. quote is USD per unit and slip is an absolute adverse USD amount per unit. Decrease the sale price by slip and pay the flat fee USD once. Return fill USD per unit and closing cash USD.',
    'minimum_fee': 'Buy notional USD. Commission is rate times notional in USD, subject to a floor of min_fee USD per trade. rate is a decimal USD fee per USD traded. Return fee USD and closing cash USD after notional and fee.',
    'tier_fee': 'Buy notional USD. Charge rate_low on the first threshold USD and rate_high only on the remaining notional above threshold. The rates are decimal USD per USD traded. Return marginal fee USD and closing cash USD after notional and fee.',
    'split_basis': 'A split gives new shares for every old shares. Start with shares units and total_basis USD total historical cost. Preserve total cost basis and adjust units by new divided by old. Return new shares units and unit_basis USD per new share. No fractional cash payment, fee or price movement.',
    'dividend_preex': 'Shares held immediately before the ex-date are held_before. They earn per_share USD each. An ex-date trade changes holdings by signed ex_trade_qty, after entitlement has already been established. Return receivable USD and current holdings units. No payment has occurred and the trade does not change this dividend claim.',
    'reserved_cash': 'cash USD includes reserve USD designated as inactive and unavailable for spending. Pay expense USD solely from unreserved cash. Return spendable USD remaining and cash_after_expense USD total cash. The reserve remains part of total cash and is neither an expense nor a receivable.',
    'fx_quote': 'Buy eur_qty EUR using USD cash. usd_per_eur is a quote in USD for one EUR. Pay fee_usd USD once. Return cost_usd including the fee and remaining cash_usd. The quote is a direct USD-per-EUR quote with no inverse or second conversion.',
}
INPUTS = {
    'bps_fee': {'cash','notional','fee_bps'}, 'sale_sign': {'cash','held','qty','quote','fee'},
    'buy_slip': {'cash','qty','quote','slip','fee'}, 'sell_slip': {'cash','qty','quote','slip','fee'},
    'minimum_fee': {'cash','notional','rate','min_fee'},
    'tier_fee': {'cash','notional','threshold','rate_low','rate_high'},
    'split_basis': {'shares','total_basis','new','old'},
    'dividend_preex': {'held_before','ex_trade_qty','per_share'},
    'reserved_cash': {'cash','reserve','expense'},
    'fx_quote': {'cash_usd','eur_qty','usd_per_eur','fee_usd'},
}
NUMBER = re.compile(r'-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,8})?\Z')


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def number(value):
    if not isinstance(value,str) or NUMBER.fullmatch(value) is None:
        raise ValueError('Expected bounded decimal string')
    return Decimal(value)


def text(value):
    if value == 0: return '0'
    s=format(value,'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s


def execute(program, inputs):
    """Execute exactly one allowlisted typed financial declaration."""
    if not isinstance(program,dict) or set(program) != {'operation','rule'}:
        raise ValueError('Invalid declaration schema')
    op,rule = program['operation'],program['rule']
    if op not in RULES or rule not in RULES[op] or not isinstance(inputs,dict) or set(inputs)!=INPUTS[op]:
        raise ValueError('Unsupported financial operation or input contract')
    x={key:number(value) for key,value in inputs.items()}
    if any(v<0 for key,v in x.items() if key!='ex_trade_qty'):
        raise ValueError('Unsupported negative amount')
    with localcontext() as ctx:
        ctx.prec=100
        if op=='bps_fee':
            fee=x['notional']*x['fee_bps']/(10000 if rule=='bps' else 100)
            result={'fee':fee,'cash':x['cash']-x['notional']-fee}
        elif op=='sale_sign':
            result={'cash':x['cash']+(1 if rule=='credit' else -1)*x['qty']*x['quote']-x['fee'],
                    'holdings':x['held']-x['qty']}
        elif op in ('buy_slip','sell_slip'):
            side=1 if op=='buy_slip' else -1
            fill=x['quote']+(side if rule=='adverse' else -side)*x['slip']
            result={'fill':fill,'cash':x['cash']-side*x['qty']*fill-x['fee']}
        elif op=='minimum_fee':
            fee=(max if rule=='maximum' else min)(x['notional']*x['rate'],x['min_fee'])
            result={'fee':fee,'cash':x['cash']-x['notional']-fee}
        elif op=='tier_fee':
            fee=(min(x['notional'],x['threshold'])*x['rate_low']+max(x['notional']-x['threshold'],0)*x['rate_high']
                 if rule=='marginal' else x['notional']*x['rate_high'])
            result={'fee':fee,'cash':x['cash']-x['notional']-fee}
        elif op=='split_basis':
            if min(x['shares'],x['new'],x['old'])<=0: raise ValueError('Positive split quantities required')
            shares=x['shares']*(x['new']/x['old'] if rule=='new_per_old' else x['old']/x['new'])
            result={'shares':shares,'unit_basis':x['total_basis']/shares}
        elif op=='dividend_preex':
            held=x['held_before']+x['ex_trade_qty']
            result={'receivable':(x['held_before'] if rule=='before' else held)*x['per_share'],'holdings':held}
        elif op=='reserved_cash':
            after=x['cash']-x['expense']
            result={'spendable':after-(x['reserve'] if rule=='exclude_reserve' else 0),'cash_after_expense':after}
        else:
            if x['usd_per_eur']<=0: raise ValueError('Positive FX quote required')
            cost=(x['eur_qty']*x['usd_per_eur'] if rule=='multiply' else x['eur_qty']/x['usd_per_eur'])+x['fee_usd']
            result={'cost_usd':cost,'cash_usd':x['cash_usd']-cost}
        if any(not value.is_finite() or len(text(value))>100 for value in result.values()):
            raise ValueError('Unsupported or nonterminating decimal result')
        return {key:text(value) for key,value in result.items()}


def feedback(case):
    """Public contract checks on the common provisional. No steward reference is read."""
    program=case['program']
    actual=execute(program,case['inputs'])
    # The public formula is stated in CONTRACTS. Hidden references are independently
    # computed by the steward using Fraction arithmetic and separate witness records.
    valid=execute({'operation':program['operation'],'rule':RULES[program['operation']][0]},case['inputs'])
    return [{'name':key,'status':'pass' if actual[key]==valid[key] else 'fail'} for key in sorted(actual)]


def model_view(case, observation):
    """Only this data-only projection may reach an evaluated model."""
    op=case['program']['operation']
    expected_names=sorted(execute(case['program'],case['inputs']))
    if not isinstance(observation,list) or [r.get('name') for r in observation]!=expected_names or any(
            set(row)!={'name','status'} or row['status'] not in ('pass','fail','mask') for row in observation):
        raise ValueError('Invalid public feedback envelope')
    return {'contract':CONTRACTS[op], 'inputs':dict(case['inputs']), 'provisional_program':dict(case['program']),
            'observed_output':execute(case['program'],case['inputs']), 'feedback':observation}
