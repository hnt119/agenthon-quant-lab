"""Finite synthetic financial declarations for the successor mechanism study.

These contracts cover twelve economic mechanisms. A model selects a bounded
replacement formula. No generated source is executed. All money legs round to
cents, half away from zero, at the explicitly named stage.
"""
import ast
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import hmac


def require(value, code):
    if not value:
        raise ValueError('successor_cases/'+code)


def number(value):
    require(isinstance(value, str) and 0 < len(value) <= 64, 'numeric_input')
    result = Fraction(value)
    require(abs(result) <= 10**12, 'numeric_bound')
    return result


def text(value):
    value = Fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    denominator = value.denominator
    while denominator % 2 == 0:
        denominator //= 2
    while denominator % 5 == 0:
        denominator //= 5
    if denominator != 1:
        return f'{value.numerator}/{value.denominator}'
    sign = '-' if value < 0 else ''
    whole, remainder = divmod(abs(value.numerator), value.denominator)
    digits = ''
    while remainder:
        remainder *= 10
        digit, remainder = divmod(remainder, value.denominator)
        digits += str(digit)
    return sign+str(whole)+'.'+digits


def cents(value):
    value = Fraction(value)*100
    sign = -1 if value < 0 else 1
    amount = abs(value)
    return Fraction(sign*((amount.numerator*2+amount.denominator)//(2*amount.denominator)), 100)


# Each row declares a different economic contract and two possible fault sites.
# Their visible parameters create the same final discrepancy, while hidden
# transactions vary the economic drivers independently.
FAMILIES = {
 'spot_execution': dict(
  title='Spot purchase execution and commission',
  contract='Buy quantity at quote. Adverse slippage and commission are separate charges on quote notional. Mark acquired units at mark.',
  inputs=dict(cash='10000',units='10',quantity='4',quote='100',mark='103',slip_bps='100',fee_bps='100'),
  legs=[('slippage','cent(quantity * quote * slip_bps / 10000)','0'),('commission','cent(quantity * quote * fee_bps / 10000)','0')],
  cash='cash - quantity * quote - slippage - commission',asset='(units + quantity) * mark'),
 'fx_remittance': dict(
  title='FX remittance spread and domestic commission',
  contract='Acquire foreign_amount at ask domestic per foreign unit. Spread over mid and commission on mid notional are domestic costs. The acquired currency is transferred away.',
  inputs=dict(cash='10000',foreign_amount='1000',mid='1',ask='1.01',commission_bps='100'),
  legs=[('spread','cent(foreign_amount * (ask - mid))','cent(foreign_amount * (mid - ask))'),('commission','cent(foreign_amount * mid * commission_bps / 10000)','0 - cent(foreign_amount * mid * commission_bps / 10000)')],
  cash='cash - foreign_amount * mid - spread - commission',asset='0'),
 'bond_dirty_price': dict(
  title='Bond clean price, accrued coupon and broker fee',
  contract='Purchase face at clean_percent percent of face. Add accrued coupon using actual accrual_days over 360 and annual coupon_bps. Broker fee is based on clean notional. The bond is marked at face.',
  inputs=dict(cash='10000',face='1000',clean_percent='100',coupon_bps='360',accrual_days='100',fee_bps='100'),
  legs=[('accrued_coupon','cent(face * coupon_bps / 10000 * accrual_days / 360)','cent(2 * face * coupon_bps / 10000 * accrual_days / 360)'),('broker_fee','cent(face * clean_percent / 100 * fee_bps / 10000)','cent(2 * face * clean_percent / 100 * fee_bps / 10000)')],
  cash='cash - face * clean_percent / 100 - accrued_coupon - broker_fee',asset='face'),
 'dividend_withholding': dict(
  title='Cash dividend withholding and per-share custody charge',
  contract='Receive shares times dividend_per_share. Withhold tax_bps on gross dividend and charge custody_per_share on every share. Shares and their separate marked value are unchanged.',
  inputs=dict(cash='10000',shares='20',dividend_per_share='2',tax_bps='1000',custody_per_share='0.2',mark='50'),
  legs=[('withholding','cent(shares * dividend_per_share * tax_bps / 10000)','cent(dividend_per_share * tax_bps / 10000)'),('custody_charge','cent(shares * custody_per_share)','cent(custody_per_share)')],
  cash='cash + shares * dividend_per_share - withholding - custody_charge',asset='shares * mark'),
 'short_carry': dict(
  title='Short stock borrow accrual and manufactured dividend',
  contract='Existing short shares owe borrow interest on reference-price notional at annual borrow_bps for days over 360. Pay the manufactured dividend on the same shares. Carry the short liability at mark. No new short sale occurs.',
  inputs=dict(cash='10000',shares='20',reference_price='100',borrow_bps='360',days='10',dividend_per_share='0.1',mark='95'),
  legs=[('borrow_interest','cent(shares * reference_price * borrow_bps / 10000 * days / 360)','0'),('manufactured_dividend','cent(shares * dividend_per_share)','0')],
  cash='cash - borrow_interest - manufactured_dividend',asset='0 - shares * mark'),
 'futures_margin': dict(
  title='Long futures variation margin and exchange fee',
  contract='Settle the existing long future from entry to settlement. The loss is contracts times multiplier times entry minus settlement and may be negative for a gain. Deduct exchange_fee per contract. The settled future has zero remaining marked value.',
  inputs=dict(cash='10000',contracts='2',multiplier='50',entry='100',settlement='99.75',exchange_fee='12.5'),
  legs=[('variation_loss','cent(contracts * multiplier * (entry - settlement))','cent(contracts * multiplier * (settlement - entry))'),('exchange_charge','cent(contracts * exchange_fee)','0 - cent(contracts * exchange_fee)')],
  cash='cash - variation_loss - exchange_charge',asset='0'),
 'option_multiplier': dict(
  title='Option premium multiplier and contract commission',
  contract='Buy contracts options, each representing multiplier underlying units. Premium is per underlying unit. Commission is per contract. Mark the purchased options at mark per underlying unit.',
  inputs=dict(cash='10000',contracts='100',multiplier='100',premium='0.01',commission_per_contract='1',mark='0.02'),
  legs=[('premium_payment','cent(contracts * multiplier * premium)','cent(contracts * premium)'),('commission','cent(contracts * commission_per_contract)','cent(commission_per_contract)')],
  cash='cash - premium_payment - commission',asset='contracts * multiplier * mark'),
 'repo_accrual': dict(
  title='Repo borrowing simple interest and arrangement fee',
  contract='Close a cash borrowing by repaying principal plus simple annual rate_bps interest for days over 360, with an arrangement fee charged once. Collateral is returned and excluded from this cash-settlement account.',
  inputs=dict(cash='10000',principal='3600',rate_bps='100',days='10',arrangement_fee='1'),
  legs=[('interest','cent(principal * rate_bps / 10000 * days / 360)','cent(principal * rate_bps / 10000)'),('arrangement_charge','cent(arrangement_fee)','cent(36 * arrangement_fee)')],
  cash='cash - principal - interest - arrangement_charge',asset='0'),
 'fx_forward': dict(
  title='Deliverable FX forward maturity conversion',
  contract='At maturity receive foreign_amount foreign currency, immediately converted at spot domestic per foreign. Pay the fixed domestic obligation foreign_amount times strike. Both legs settle once and leave no asset.',
  inputs=dict(cash='10000',foreign_amount='100',spot='1.2',strike='1.2'),
  legs=[('converted_proceeds','cent(foreign_amount * spot)','0'),('domestic_payment','cent(foreign_amount * strike)','cent(2 * foreign_amount * strike)')],
  cash='cash + converted_proceeds - domestic_payment',asset='0'),
 'loan_amortization': dict(
  title='Loan principal amortization and interest settlement',
  contract='The borrower pays principal_payment and interest on opening outstanding principal at annual rate_bps for days over 360. Remaining loan liability is outstanding minus principal_payment. Ignore any asset financed by the loan.',
  inputs=dict(cash='10000',outstanding='10000',principal_payment='50',rate_bps='600',days='30'),
  legs=[('principal_paid','cent(principal_payment)','0 - cent(principal_payment)'),('interest_paid','cent(outstanding * rate_bps / 10000 * days / 360)','0 - cent(outstanding * rate_bps / 10000 * days / 360)')],
  cash='cash - principal_paid - interest_paid',asset='0 - (outstanding - principal_payment)'),
 'realized_gain_tax': dict(
  title='Sale proceeds, tax on realized gain and brokerage',
  contract='Sell shares at sale_price. Tax applies only to positive gain above basis_per_share at tax_bps. Deduct brokerage_bps on gross sale proceeds. All sold shares leave the account.',
  inputs=dict(cash='10000',shares='5',sale_price='100',basis_per_share='80',tax_bps='2500',brokerage_bps='2000'),
  legs=[('gain_tax','cent(shares * maximum(sale_price - basis_per_share, 0) * tax_bps / 10000)','cent(shares * sale_price * tax_bps / 10000)'),('brokerage','cent(shares * sale_price * brokerage_bps / 10000)','cent(2 * shares * sale_price * brokerage_bps / 10000)')],
  cash='cash + shares * sale_price - gain_tax - brokerage',asset='0'),
 'fund_accrual': dict(
  title='Fund expense accrual and high-water-mark performance fee',
  contract='Deduct expense_bps annually for days over 365 from gross_nav. Also deduct performance_bps on positive gross_nav minus high_water_mark. Apply these independent stipulated fees once; no hurdle or crystallization carry. Closing asset is NAV after both fees.',
  inputs=dict(cash='0',gross_nav='10000',expense_bps='365',days='10',high_water_mark='9950',performance_bps='2000'),
  legs=[('expense_accrual','cent(gross_nav * expense_bps / 10000 * days / 365)','0'),('performance_charge','cent(maximum(gross_nav - high_water_mark, 0) * performance_bps / 10000)','0')],
  cash='cash',asset='gross_nav - expense_accrual - performance_charge'),
}


EVALUATION_FAMILIES = tuple(FAMILIES)
FAMILIES['development_transfer'] = dict(
 title='Public development transfer settlement',
 contract='Receive principal into a cash account. Deduct the stated fixed bank charge and withholding_bps on the transferred principal. No assets remain. This development-only contract is excluded from the evaluation families.',
 inputs=dict(cash='10000',principal='200',bank_charge='2',withholding_bps='100'),
 legs=[('bank_charge_paid','cent(bank_charge)','0'),('withholding_paid','cent(principal * withholding_bps / 10000)','0')],
 cash='cash + principal - bank_charge_paid - withholding_paid',asset='0')


def _eval(expression, environment):
    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Name):
            require(node.id in environment, 'undefined_name')
            return environment[node.id]
        if isinstance(node, ast.Constant):
            require(type(node.value) is int and abs(node.value) <= 10000, 'literal')
            return Fraction(node.value)
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add): return a+b
            if isinstance(node.op, ast.Sub): return a-b
            if isinstance(node.op, ast.Mult): return a*b
            if isinstance(node.op, ast.Div):
                require(b != 0, 'zero_division')
                return a/b
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            if node.func.id == 'cent' and len(node.args) == 1: return cents(visit(node.args[0]))
            if node.func.id == 'maximum' and len(node.args) == 2: return max(visit(node.args[0]), visit(node.args[1]))
        raise ValueError('successor_cases/unsupported_expression')
    require(isinstance(expression, str) and len(expression) <= 240, 'expression')
    return visit(ast.parse(expression, mode='eval'))


def contract_program(family):
    data = FAMILIES[family]
    program = {name:correct for name, correct, _ in data['legs']}
    program.update(closing_cash=data['cash'], closing_asset=data['asset'], closing_wealth='closing_cash + closing_asset')
    return program


def _menu(family):
    candidates = []
    for name, correct, wrong in FAMILIES[family]['legs']:
        # Apply identical decorations to every authored alternative. A sign
        # complement must never identify which candidate is the reference.
        for expression in (correct, wrong):
            candidates.append((name, expression))
            candidates.append((name, '0 - ('+expression+')'))
    candidates += [('closing_wealth', 'closing_cash'), ('closing_wealth', 'closing_cash + closing_asset')]
    entries = sorted(set(candidates), key=lambda v: sha256(('\0'.join(v)).encode()).hexdigest())
    return {'KEEP':dict(stage=None,expression='preserve the starting declaration'), **{
        'edit_'+sha256((name+'\0'+expression).encode()).hexdigest()[:12]:dict(stage=name,expression=expression)
        for name,expression in entries}}


def program_for_edit(case, edit):
    require(edit in case['allowed_edits'], 'edit')
    program = dict(case['program'])
    require(set(program) == set(contract_program(case['family'])), 'program_fields')
    if edit != 'KEEP':
        rule = case['allowed_edits'][edit]
        program[rule['stage']] = rule['expression']
    require(all(expression in [contract_program(case['family'])[stage], *[r['expression'] for r in case['allowed_edits'].values() if r['stage']==stage]] for stage,expression in program.items()), 'program_formula')
    return program


def execute_inputs(case, edit, inputs):
    require(set(inputs) == set(FAMILIES[case['family']]['inputs']), 'input_fields')
    env = {key:number(value) for key,value in inputs.items()}
    program = program_for_edit(case, edit)
    result = {}
    for stage in contract_program(case['family']):
        value = _eval(program[stage], env)
        env[stage],result[stage] = value,text(value)
    return result


def inspection_stages(case):
    return tuple(name for name,_,_ in FAMILIES[case['family']]['legs'])+('closing_asset',)


def inspect_case(case, stage):
    require(stage in inspection_stages(case), 'inspection_stage')
    return dict(stage=stage,expression=case['program'][stage],value=execute_inputs(case,'KEEP',case['inputs'])[stage])


def execute_public(case, edit):
    actual = execute_inputs(case,edit,case['inputs'])
    correct_case = dict(case,program=contract_program(case['family']))
    expected = execute_inputs(correct_case,'KEEP',case['inputs'])
    return dict(closing_cash=actual['closing_cash'], closing_wealth=actual['closing_wealth'],
                residual=text(number(actual['closing_wealth'])-number(expected['closing_wealth'])))


def public_case(case):
    output = execute_inputs(case,'KEEP',case['inputs'])
    return deepcopy(dict(spec=case['spec'],inputs=case['inputs'],program=case['program'],
        allowed_edits=case['allowed_edits'], original_output={k:output[k] for k in ('closing_cash','closing_asset','closing_wealth')}))


def _key(seed, domain):
    return hmac.new(seed,domain.encode(),sha256).digest()


def make_packet(seed, *, phase='evaluation'):
    require(isinstance(seed,bytes) and len(seed)>=32 and phase in ('evaluation','smoke'), 'seed_or_phase')
    families = list(EVALUATION_FAMILIES) if phase=='evaluation' else ['development_transfer']
    cases = []
    for family in families:
        data=FAMILIES[family]
        inputs=dict(data['inputs'])
        # Scale cash alone, preserving the predeclared visible collision.
        if inputs['cash'] != '0':
            inputs['cash']=str(15000+int.from_bytes(_key(seed,family+'/cash')[:2],'big')%10000)
        probes=[]
        for i in range(4):
            varied=dict(inputs)
            # Change each economic input independently across held transactions.
            # Round cents at each required stage, preserving exact cash identities.
            for key in varied:
                if key=='cash': continue
                word=_key(seed,f'{family}/held/{i}/{key}')
                factor=Fraction(80+word[0]%61,100)
                amount=number(varied[key])*factor
                if key in ('contracts','multiplier','days','accrual_days'):
                    amount=Fraction(max(1,amount.numerator//amount.denominator))
                varied[key]=text(amount)
            if family=='fx_remittance':
                varied['ask']=text(number(varied['mid'])+Fraction(i+1,100))
            if family=='realized_gain_tax' and i==0:
                varied['sale_price']=text(number(varied['basis_per_share'])-1)
            if family=='futures_margin':
                varied['settlement']=text(number(varied['entry'])+(-1 if i%2 else 1))
            probes.append(varied)
        program=contract_program(family)
        starts=[None,0] if phase=='smoke' else [0,1,None]
        for fault in starts:
            source=dict(program)
            if fault is not None:
                stage,_,wrong=data['legs'][fault]
                source[stage]=wrong
            label=_key(seed,f'{phase}/{family}/{fault}').hex()[:16]
            cases.append(dict(id='case_'+label,family=family,defective=fault is not None,
                spec=dict(family=data['title'],contract=data['contract']+' Round each named monetary leg to cents, half away from zero. Compute remaining stages exactly. All amounts use one account currency. Quantities may be fractional. Select KEEP or one replacement relative to the starting program.',fields=list(inputs)),
                inputs=inputs,program=source,probes=probes,allowed_edits=_menu(family)))
    return sorted(cases,key=lambda case:_key(seed,'order/'+case['id']))


def smoke_packet():
    return make_packet(b'public-development-only-successor-v2'.ljust(32,b'.'),phase='smoke')
