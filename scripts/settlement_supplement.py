"""Regenerate the post-hoc analytical readback of the frozen settlement records."""
from argparse import ArgumentParser
from decimal import Decimal, localcontext
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))

STAGES = ("fill","gross_cash","cash","holdings","equity")
CORRECT = {"execution":"adverse","charge":"once"}
CASH_STAGES = ("starting_cash","after_execution_before_fee","after_fee")


def require(condition,message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 16_000_000,
            "Invalid supplemental input")
    def pairs(items):
        value={}
        for key,item in items:
            require(key not in value,"Duplicate input field")
            value[key]=item
        return value
    return json.loads(path.read_text(),object_pairs_hook=pairs)


def _text(value):
    if value == 0:
        return "0"
    value=format(value,"f")
    return value.rstrip("0").rstrip(".") if "." in value else value


def analyse(observations,scores,summary):
    require(len(observations)==len(scores)==12 and len({row['id'] for row in observations})==12,
            "Expected the twelve fixed public cases")
    indexed={row['id']:row for row in scores}
    require(set(indexed)=={row['id'] for row in observations},"Scoring identities differ")
    groups={name:dict(ids=[],final_exact=0,intermediate_exact=0,whole_correct=0,transfer_failures=[])
            for name in ('faulty_trace','clean_trace')}
    reach=[]
    for row in observations:
        score=indexed[row['id']]
        require([item['stage'] for item in row['initial']['trace']]==list(STAGES) and
                [item['stage'] for item in score['reference']['trace']]==list(STAGES),"Trace stages differ")
        first=next((a['stage'] for a,b in zip(row['initial']['trace'],score['reference']['trace'],strict=True)
                    if a != b),'clean')
        group=groups['clean_trace' if first=='clean' else 'faulty_trace']
        group['ids'].append(row['id'])
        group['final_exact']+=int(row['diagnostics']['final']['diagnosis']==first)
        group['intermediate_exact']+=int(row['diagnostics']['intermediate']['diagnosis']==first)
        group['whole_correct']+=int(score['grades']['direct']['whole'])
        if first=='clean' and not score['grades']['direct']['transfer_correct']:
            group['transfer_failures'].append(row['id'])
        require(set(row['provisional'])==set(CORRECT),'Unexpected program field')
        wrong=[field for field in CORRECT if row['provisional'][field]!=CORRECT[field]]
        # This counts required changes without selecting a new operation or
        # executing a candidate. The necessity argument is recorded below.
        reach.append(dict(id=row['id'],wrong_fields=wrong,minimum_changed_fields=len(wrong),
                          reachable_with_one_changed_field=len(wrong)<=1))
    for group in groups.values():
        group['assigned']=len(group['ids'])
    require(sum(g['final_exact'] for g in groups.values())==summary['diagnostics']['final']['exact'] and
            sum(g['intermediate_exact'] for g in groups.values())==summary['diagnostics']['intermediate']['exact'],
            'Diagnostic totals differ from frozen summary')
    require(sum(g['whole_correct'] for g in groups.values())==summary['conditions']['direct']['whole'],
            'Whole-task control count differs from frozen summary')
    case=next(row for row in observations if row['id']=='WF05')
    ref=indexed['WF05']['reference']
    actual={item['stage']:item['value'] for item in case['initial']['trace']}
    expected={item['stage']:item['value'] for item in ref['trace']}
    with localcontext() as ctx:
        ctx.prec=120
        x={key:Decimal(value) for key,value in case['inputs'].items()}
        require(x['qty']>0 and Decimal(expected['fill'])==x['quote']+x['slip'], 'WF05 fill differs')
        gross=x['cash']-x['qty']*(x['quote']+x['slip'])
        require(Decimal(actual['gross_cash'])==Decimal(expected['gross_cash'])==gross,'WF05 gross cash differs')
        require(Decimal(expected['cash'])==gross-x['fee'] and Decimal(actual['cash'])==gross,'WF05 fee discrepancy differs')
        cash_error=Decimal(actual['cash'])-Decimal(expected['cash'])
    trajectory=dict(id='WF05',units='USD cash balance',stages=[
        dict(id=CASH_STAGES[0],label='Starting cash'),
        dict(id=CASH_STAGES[1],label='After execution, before fee'),
        dict(id=CASH_STAGES[2],label='After fee')],
        series=[dict(id='observed',label='Recorded provisional program',values=[case['inputs']['cash'],actual['gross_cash'],actual['cash']]),
                dict(id='reference',label='Independent financial contract',values=[case['inputs']['cash'],expected['gross_cash'],expected['cash']])],
        fee_usd=case['inputs']['fee'],cash_error_usd=_text(cash_error),
        excluded_from_axis=['fill_price_USD_per_unit','quantity','marked_total_wealth_USD'],
        final_recorded_cash_by_method={method:condition['final']['output']['cash'] for method,condition in case['conditions'].items()},
        interpretation='The observed cash balance omits the flat fee. A typed execution-price no-op leaves the fee defect unresolved.')
    bound=sum(row['reachable_with_one_changed_field'] for row in reach)
    return dict(diagnostics=groups,one_edit_limit=dict(assigned=12,maximum_whole_correct=bound,
                correct_declaration=CORRECT,per_case=reach,unreachable_ids=[row['id'] for row in reach if not row['reachable_with_one_changed_field']],
                interpretation='An analytical upper bound with perfect knowledge of the defective field. It is not an observed controller outcome.'),
                trajectory=trajectory)


def produce(root=ROOT):
    from workflow_lab.check import check
    from workflow_lab.grading import _TRANSFER_FIXTURES
    original=root/'reports/workflow-lab-v1'
    folder=root/'reports/workflow-lab-supplement-v1'
    spec=load(folder/'spec.json')
    require(spec['id']=='workflow-lab-supplement-v1' and spec['mode']=='post_hoc_analytical_readback', 'Supplement scope differs')
    require(all(digest(original/name)==value for name,value in spec['inputs_sha256'].items()), 'Original evidence differs')
    checked=check(original,source_root=root)
    observations,scores,summary=[load(original/name) for name in ('observations.json','scores.json','summary.json')]
    findings=analyse(observations,scores,summary)
    # Positive-slip/fee probes force both declaration fields independently.
    # Mid-price execution changes the fill trace whenever slip > 0. Omit/twice
    # changes cash by +/- fee whenever fee > 0, irrespective of the first field.
    witnesses={name:inputs for name,inputs in _TRANSFER_FIXTURES
               if Decimal(inputs['slip'])>0 and Decimal(inputs['fee'])>0}
    require(bool(witnesses), 'No independent nonzero-cost transfer witnesses')
    proof=dict(steps=[
        'A trusted transfer fixture has positive adverse slippage. A mid declaration therefore gives the wrong fill checkpoint regardless of the charge field.',
        'A trusted transfer fixture has a positive flat fee. An omit or twice charge therefore gives the wrong cash checkpoint when execution is adverse.',
        'Thus adverse/once is necessary; the recorded trusted reference shows that it is sufficient in this two-field declaration family.',
        'Each permitted edit changes at most one field. A declaration differing in two fields cannot reach adverse/once in that one revision.',
        'The roster has two already correct declarations, eight requiring one changed field, and two requiring two changed fields. At most ten of twelve can pass every check after one field change.'
    ],transfer_witnesses=witnesses,scope='Exact declaration family and trace-plus-transfer whole-task criterion only.')
    payload=dict(schema_version=1,study_id=spec['id'],mode=spec['mode'],spec_sha256=digest(folder/'spec.json'),
                 original_identity=summary['identity'],inputs_sha256=spec['inputs_sha256'],**findings,proof=proof,
                 model_calls=0,input_tokens=0,output_tokens=0,paid_usd=0,
                 limitation='Designed cases and analytical reachability on previously evaluated data; no new controller, model outcome or population inference.')
    return payload,checked


def write(root=ROOT,check_only=False):
    payload,checked=produce(root)
    folder=root/'reports/workflow-lab-supplement-v1'
    raw=(json.dumps(payload,indent=2,sort_keys=True)+'\n').encode()
    report=report_text(payload).encode()
    if check_only:
        require((folder/'public.json').read_bytes()==raw and (folder/'README.md').read_bytes()==report,
                'Generated supplement differs')
    else:
        (folder/'public.json').write_bytes(raw)
        (folder/'README.md').write_bytes(report)
    return dict(status='passed',scope='post-hoc analytical readback; no new policy run',
                original_checker=checked['status'],spec_sha256=payload['spec_sha256'],
                public_sha256=sha256(raw).hexdigest(),report_sha256=sha256(report).hexdigest(),
                faulty_trace_count=payload['diagnostics']['faulty_trace']['assigned'],
                clean_trace_count=payload['diagnostics']['clean_trace']['assigned'],
                maximum_whole_correct=payload['one_edit_limit']['maximum_whole_correct'])


def report_text(data):
    faulty=data['diagnostics']['faulty_trace']; clean=data['diagnostics']['clean_trace']
    bound=data['one_edit_limit']; t=data['trajectory']
    rows='\n'.join(f"| {row['id']} | {', '.join(row['wrong_fields']) or 'None'} | {row['minimum_changed_fields']} | {'Yes' if row['reachable_with_one_changed_field'] else 'No'} |" for row in bound['per_case'])
    return f'''# What intermediate state reveals, and what one edit can reach

This supplement reads the completed offline settlement demonstration. It recounts its saved observations and proves a limit of the existing one-field action space. The observations, controls, grading rules and original results retain their recorded bytes. [Original study](../workflow-lab-v1/README.md) · [Supplement scope](spec.json) · [Machine-readable readback](public.json)

## Diagnose the error cases separately

Of the twelve original traces, **{faulty['assigned']} contain a visible stage error**. Final-output diagnostics identified the first wrong stage on **{faulty['final_exact']}/{faulty['assigned']}** of these. Intermediate-state diagnostics identified it on **{faulty['intermediate_exact']}/{faulty['assigned']}**. On the **{clean['assigned']} visible-clean traces**, both diagnosed clean on **{clean['final_exact']}/{clean['assigned']}**. These are exact-stage results on authored cases.

The clean visible group includes WF09 and WF10. Both fail the trusted transfer fixtures: WF09 uses a mid price when this particular visible input has zero slippage; WF10 omits a fee when this particular visible input has zero fee. WF01 and WF04 are the two whole-task correct controls. Thus the reported 12/12 intermediate diagnostic result establishes exact visible-stage diagnosis. It does not mean that all twelve declarations generalize to the separate transfer inputs. [Trusted scores](../workflow-lab-v1/scores.json)

## A limit imposed by one changed field

**At most {bound['maximum_whole_correct']}/{bound['assigned']} whole tasks can be correct after a single field change**, even if a repair method knows the required change. This is an analytical bound derived after the original evaluation. It is not the result of a new controller.

The positive-slippage transfer probes force execution to be adverse because the fill checkpoint otherwise differs. Their positive fee forces the charge to be once because cash otherwise differs. The unique passing declaration is therefore adverse/once. An edit can change only one of these two fields. Eight original declarations are one change away; two are already correct. **WF11 and WF12 each require two field changes**. The general one-edit upper bound follows without selecting or running another repair policy.

| Case | Fields differing from adverse/once | Minimum changed fields | Reachable in one edit |
|---|---|---:|---|
{rows}

A policy can still fall below this bound through feedback ambiguity, a wrong edit or a no-op. The original masked and verifier-informed outcomes remain 5/12 and 7/12. This supplemental bound supplies context for those measurements; it supplies no estimate of model performance.

## Follow WF05 cash without mixing units

WF05 starts with $1,000 cash and purchases four units at an adverse price of $100.50 each. Cash before the fee is $598. The required $2 flat fee leaves **$596**. The recorded provisional program omits that fee and reports **$598**. The cash-only curve therefore has these coordinates:

| Cash checkpoint | Recorded cash, USD | Required cash, USD |
|---|---:|---:|
| Starting cash | 1000 | 1000 |
| After execution, before fee | 598 | 598 |
| After fee | 598 | 596 |

All three recorded conditions leave final cash at $598 for this case. The masked rule chooses the execution field. The verifier-informed rule sees a $2 wealth residual equal to both the flat fee and the omitted-slippage amount; its frozen precedence also chooses the already-adverse execution field. The no-op leaves the charge defect unresolved. A later mark values the twelve units separately; marked total wealth is outside this cash chart. [Recorded WF05 trajectory](../workflow-lab-v1/public.json) · [Cash-only chart records](public.json)

## Reproduce this readback

From the reviewed repository with Python 3.12 or later:

```sh
python3 scripts/settlement_supplement.py --check
```

Without --check the same command regenerates this report and public.json. It reads the frozen input hashes, reruns the independent checker on the saved artifacts, and computes the diagnostic subsets and field-distance bound. It executes no new repair controller and makes zero model calls. The original study's computation and all manuscript conclusions retain their existing scope.
'''


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Compare generated data/report with saved supplement')
    args=parser.parse_args()
    try:
        print(json.dumps(write(check_only=args.check),indent=2))
    except (ValueError,KeyError,OSError) as error:
        parser.exit(1,f'Stopped: {error}\n')
