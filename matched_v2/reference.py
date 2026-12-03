"""Independent exact financial references and read-only expression replay.

Expected amounts use direct contract equations here, without importing the
production calculator. Actual declarations are evaluated by a separate AST
walker. Qualification cross-checks every permitted edit against production.
"""
import ast
from fractions import Fraction


def require(value, code):
    if not value:
        raise ValueError('successor_reference/'+code)


def _q(value):
    return Fraction(value)


def _cent(value):
    value=Fraction(value)
    magnitude=abs(value)*100
    lower=magnitude.numerator//magnitude.denominator
    if magnitude-Fraction(lower)>=Fraction(1,2):
        lower+=1
    return Fraction(lower if value>=0 else -lower,100)


def _text(value):
    value=Fraction(value)
    if value.denominator==1: return str(value.numerator)
    den=value.denominator
    for prime in (2,5):
        while den%prime==0: den//=prime
    if den!=1: return str(value)
    sign='-' if value<0 else ''
    num,den=abs(value.numerator),value.denominator
    integer,remainder=divmod(num,den)
    digits=[]
    while remainder:
        digit,remainder=divmod(remainder*10,den)
        digits.append(str(digit))
    return sign+str(integer)+'.'+''.join(digits)


def expected(case, inputs):
    """Calculate the stipulated financial transition from first principles."""
    v={key:Fraction(value) for key,value in inputs.items()}
    f=case['family']
    cash=v['cash']
    if f=='spot_execution':
        principal=v['quantity']*v['quote']
        a=_cent(principal*v['slip_bps']/10000)
        b=_cent(principal*v['fee_bps']/10000)
        names=('slippage','commission'); cash-=principal+a+b
        asset=(v['units']+v['quantity'])*v['mark']
    elif f=='fx_remittance':
        principal=v['foreign_amount']*v['mid']
        a=_cent(v['foreign_amount']*(v['ask']-v['mid']))
        b=_cent(principal*v['commission_bps']/10000)
        names=('spread','commission');cash-=principal+a+b;asset=Fraction(0)
    elif f=='bond_dirty_price':
        principal=v['face']*v['clean_percent']/100
        a=_cent(v['face']*v['coupon_bps']*v['accrual_days']/3600000)
        b=_cent(principal*v['fee_bps']/10000)
        names=('accrued_coupon','broker_fee');cash-=principal+a+b;asset=v['face']
    elif f=='dividend_withholding':
        gross=v['shares']*v['dividend_per_share']
        a=_cent(gross*v['tax_bps']/10000)
        b=_cent(v['shares']*v['custody_per_share'])
        names=('withholding','custody_charge');cash+=gross-a-b;asset=v['shares']*v['mark']
    elif f=='short_carry':
        a=_cent(v['shares']*v['reference_price']*v['borrow_bps']*v['days']/3600000)
        b=_cent(v['shares']*v['dividend_per_share'])
        names=('borrow_interest','manufactured_dividend');cash-=a+b;asset=-v['shares']*v['mark']
    elif f=='futures_margin':
        a=_cent(v['contracts']*v['multiplier']*(v['entry']-v['settlement']))
        b=_cent(v['contracts']*v['exchange_fee'])
        names=('variation_loss','exchange_charge');cash-=a+b;asset=Fraction(0)
    elif f=='option_multiplier':
        a=_cent(v['contracts']*v['multiplier']*v['premium'])
        b=_cent(v['contracts']*v['commission_per_contract'])
        names=('premium_payment','commission');cash-=a+b;asset=v['contracts']*v['multiplier']*v['mark']
    elif f=='repo_accrual':
        a=_cent(v['principal']*v['rate_bps']*v['days']/3600000)
        b=_cent(v['arrangement_fee'])
        names=('interest','arrangement_charge');cash-=v['principal']+a+b;asset=Fraction(0)
    elif f=='fx_forward':
        a=_cent(v['foreign_amount']*v['spot'])
        b=_cent(v['foreign_amount']*v['strike'])
        names=('converted_proceeds','domestic_payment');cash+=a-b;asset=Fraction(0)
    elif f=='loan_amortization':
        a=_cent(v['principal_payment'])
        b=_cent(v['outstanding']*v['rate_bps']*v['days']/3600000)
        names=('principal_paid','interest_paid');cash-=a+b;asset=-v['outstanding']+v['principal_payment']
    elif f=='realized_gain_tax':
        a=_cent(v['shares']*max(v['sale_price']-v['basis_per_share'],0)*v['tax_bps']/10000)
        b=_cent(v['shares']*v['sale_price']*v['brokerage_bps']/10000)
        names=('gain_tax','brokerage');cash+=v['shares']*v['sale_price']-a-b;asset=Fraction(0)
    elif f=='fund_accrual':
        a=_cent(v['gross_nav']*v['expense_bps']*v['days']/3650000)
        b=_cent(max(v['gross_nav']-v['high_water_mark'],0)*v['performance_bps']/10000)
        names=('expense_accrual','performance_charge');asset=v['gross_nav']-a-b
    elif f=='development_transfer':
        a=_cent(v['bank_charge']);b=_cent(v['principal']*v['withholding_bps']/10000)
        names=('bank_charge_paid','withholding_paid');cash+=v['principal']-a-b;asset=Fraction(0)
    else:
        raise ValueError('successor_reference/unknown_family')
    return {names[0]:_text(a),names[1]:_text(b), 'closing_cash':_text(cash),
            'closing_asset':_text(asset),'closing_wealth':_text(cash+asset)}


def _expression(source, env):
    def resolve(n):
        kind=type(n)
        if kind is ast.Expression: return resolve(n.body)
        if kind is ast.Name:
            require(n.id in env,'undefined')
            return env[n.id]
        if kind is ast.Constant:
            require(type(n.value) is int,'integer_literal')
            return Fraction(n.value)
        if kind is ast.BinOp:
            left,right=resolve(n.left),resolve(n.right)
            operations={ast.Add:lambda:left+right,ast.Sub:lambda:left-right,
                        ast.Mult:lambda:left*right,ast.Div:lambda:left/right}
            require(type(n.op) in operations,'operator')
            return operations[type(n.op)]()
        if kind is ast.Call and type(n.func) is ast.Name and not n.keywords:
            args=[resolve(arg) for arg in n.args]
            if n.func.id=='cent' and len(args)==1:return _cent(args[0])
            if n.func.id=='maximum' and len(args)==2:return max(args)
        raise ValueError('successor_reference/expression')
    require(isinstance(source,str) and len(source)<=240,'source')
    return resolve(ast.parse(source,mode='eval'))


def edited_program(case, edit):
    require(isinstance(edit,str) and edit in case['allowed_edits'],'edit')
    program=dict(case['program'])
    if edit!='KEEP':
        replacement=case['allowed_edits'][edit]
        require(replacement['stage'] in program,'stage')
        program[replacement['stage']]=replacement['expression']
    return program


def actual(case, edit, inputs):
    env={key:Fraction(value) for key,value in inputs.items()}
    program=edited_program(case,edit)
    # Stage order comes from independent expected-contract output, not dict order.
    order=tuple(expected(case,inputs))
    require(set(program)==set(order),'stages')
    outputs={}
    for stage in order:
        value=_expression(program[stage],env)
        env[stage]=value;outputs[stage]=_text(value)
    return outputs


def inspect(case, stage):
    permitted=tuple(expected(case,case['inputs']))[:2]+('closing_asset',)
    require(stage in permitted,'inspection')
    return dict(stage=stage,expression=case['program'][stage],value=actual(case,'KEEP',case['inputs'])[stage])


def execution_observation(case, edit):
    got=actual(case,edit,case['inputs']);wanted=expected(case,case['inputs'])
    return dict(closing_cash=got['closing_cash'],closing_wealth=got['closing_wealth'],
                residual=_text(Fraction(got['closing_wealth'])-Fraction(wanted['closing_wealth'])))


def grade(case, edit):
    checks=[]
    try:
        for index,inputs in enumerate([case['inputs'],*case['probes']]):
            got,wanted=actual(case,edit,inputs),expected(case,inputs)
            for stage in wanted:
                checks.append(dict(probe_index=index-1,stage=stage,actual=got[stage],expected=wanted[stage],
                                   passed=Fraction(got[stage])==Fraction(wanted[stage])))
    except (ValueError,KeyError,TypeError,ZeroDivisionError):
        return dict(correct=False,valid=False,checks=checks)
    return dict(correct=all(row['passed'] for row in checks),valid=True,checks=checks)


def qualify_packet(packet, engine=None):
    if engine is None:
        from . import cases as engine
    require(len({case['id'] for case in packet})==len(packet),'unique_ids')
    families={case['family'] for case in packet}
    crosschecks=0
    for case in packet:
        original=grade(case,'KEEP')
        require(original['valid'] and original['correct'] is (not case['defective']),'label')
        require(len(case['probes'])==4 and len({tuple(sorted(p.items())) for p in case['probes']})==4,'probes')
        solutions=[]
        for edit in case['allowed_edits']:
            if grade(case,edit)['correct']:solutions.append(edit)
            for inputs in [case['inputs'],*case['probes']]:
                wanted=actual(case,edit,inputs);got=engine.execute_inputs(case,edit,inputs)
                require(got==wanted,'production_disagreement')
                crosschecks+=len(wanted)
        require(solutions,'one_edit_repair')
    if len(packet)==36:
        require(len(families)==12 and sum(case['defective'] for case in packet)==24,'roster')
        for family in families:
            defective=[case for case in packet if case['family']==family and case['defective']]
            require(len(defective)==2,'family_pair')
            first,second=defective
            a,b=(actual(case,'KEEP',case['inputs']) for case in defective)
            require(a['closing_wealth']==b['closing_wealth'],'visible_collision')
            require(any(a[s]!=b[s] for s in engine.inspection_stages(first)),'checkpoint_separation')
    return dict(status='passed',cases=len(packet),economic_families=len(families),
                defective=sum(case['defective'] for case in packet),correct=sum(not case['defective'] for case in packet),
                hidden_transactions_per_case=4,independent_output_crosschecks=crosschecks,
                human_adjudication='not_performed',model_calls=0)
