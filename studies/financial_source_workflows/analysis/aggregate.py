"""Saved-data analysis only. No source execution, provider calls or network."""
from __future__ import annotations
import argparse
from collections import Counter
from itertools import product
import json
import math
from pathlib import Path

MODELS=('gpt-6-luna','gpt-6.2-sol')
METHODS=('direct','react','self_debugging','swe_agent_official')
PRIMARY=dict(model='gpt-6-luna',method='swe_agent_official',comparator='direct',outcome='whole_program_correctness',direction='official minus direct')
STOP_STATUS={**dict.fromkeys(('completed','submitted','finished','stop','success','final'),'completed'),**dict.fromkeys(('invalid_output','invalid_final','parse_error'),'invalid'),**dict.fromkeys(('timeout','budget_exhausted','model_budget','tool_budget','billing_stop','interrupted','provider_error','execution_error','unanswered','failed','incomplete'),'incomplete'),**dict.fromkeys(('operational_unknown','unknown'),'unknown')}


def _grade(value):
    if value is None:return None
    if not isinstance(value,dict):raise ValueError('Grade must be object or null')
    for key in ('execution_pass','numerical_pass','regression_pass','all_pass'):
        if type(value.get(key)) is not bool:raise ValueError('Grade requires boolean '+key)
    if value['all_pass'] and not all(value[x] for x in ('execution_pass','numerical_pass','regression_pass')):raise ValueError('Inconsistent passing grade')
    return value


def _resource(rows,field):
    values=[r[field] for r in rows if r.get(field) is not None]
    return dict(known_total=math.fsum(values) if field=='latency_seconds' else sum(values),known_assignments=len(values),unknown_assignments=12-len(values),complete_total=(math.fsum(values) if field=='latency_seconds' else sum(values)) if len(values)==12 else None)


def exact_family_enumeration(differences,denominator):
    """Conditional descriptive sign-flip enumeration, six family blocks.

    Swapping the two method labels within a family negates its combined
    (clean + defective) correctness contrast. Zeros remain in all 64 states.
    This is not a confidence interval or an independence claim for 12 cases.
    """
    observed=sum(differences)
    null=[sum(s*d for s,d in zip(signs,differences)) for signs in product((-1,1),repeat=len(differences))]
    return dict(family_differences=differences,observed_difference_cases=observed,observed_difference_percentage_points=100*observed/denominator,enumerated_assignments=len(null),one_sided_tail_fraction=sum(x>=observed for x in null)/len(null),two_sided_tail_fraction=sum(abs(x)>=abs(observed) for x in null)/len(null),interpretation='Conditional label-swap reference requiring exchangeability of method labels within family; descriptive on this fixed authored corpus, not a population p-value or interval.')


def aggregate(assignments,case_manifest,*,models=MODELS,methods=METHODS,primary=None,stop_status=None,data_kind='saved_measurements'):
    primary=PRIMARY.copy() if primary is None else dict(primary)
    if primary!=PRIMARY:raise ValueError('Primary contrast differs from registered Luna official-minus-direct whole-program contrast')
    if data_kind not in ('saved_measurements','synthetic_fixture'):raise ValueError('Explicit data_kind required')
    stops=STOP_STATUS|dict(stop_status or {})
    if any(x not in ('completed','invalid','incomplete','unknown') for x in stops.values()):raise ValueError('Invalid stop classification')
    case_map={x['case']:x for x in case_manifest}
    if len(case_map)!=12 or len(case_manifest)!=12:raise ValueError('Exactly 12 unique registered cases required')
    families={x['family'] for x in case_manifest}
    if len(families)!=6:raise ValueError('Exactly six families required')
    for family in families:
        members=[x for x in case_manifest if x['family']==family]
        if len(members)!=2 or sorted(x['starting_correct'] for x in members)!=[False,True] or any(type(x['starting_correct']) is not bool for x in members):raise ValueError('Each family requires one clean and one defective case')
    if len(set(models))!=len(models) or len(set(methods))!=len(methods):raise ValueError('Duplicate arms')
    indexed={}
    for raw in assignments:
        r=dict(raw); key=(r['model'],r['method'],r['case'])
        if key in indexed:raise ValueError('Duplicate assignment '+str(key))
        if r['model'] not in models or r['method'] not in methods or r['case'] not in case_map:raise ValueError('Unregistered assignment')
        case=case_map[r['case']]
        if r['family']!=case['family'] or type(r['starting_correct']) is not bool or r['starting_correct']!=case['starting_correct']:raise ValueError('Case metadata mismatch')
        baseline=_grade(r['baseline_grade']); final=_grade(r['final_grade'])
        if baseline is None or baseline['all_pass']!=r['starting_correct']:raise ValueError('Baseline qualification mismatch')
        if not isinstance(r.get('stop_reason'),str):raise ValueError('stop_reason must be recorded')
        r['operational_status']=stops.get(r['stop_reason'],'unknown')
        for field in ('model_calls','tool_calls','latency_seconds','cost_nanousd','held_nanousd'):
            value=r.get(field)
            if value is not None and (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0 or (field!='latency_seconds' and (type(value) is not int))):raise ValueError('Invalid resource '+field)
        indexed[key]=r
    rows=[]
    for model in models:
        for method in methods:
            present=[indexed[(model,method,c)] for c in case_map if (model,method,c) in indexed]
            missing=[c for c in case_map if (model,method,c) not in indexed]
            finals=[r for r in present if r['final_grade'] is not None]
            completed=[r for r in present if r['operational_status']=='completed']
            correct=[r for r in finals if r['final_grade']['all_pass']]
            defective=[r for r in present if not r['starting_correct']];clean=[r for r in present if r['starting_correct']]
            def count(pool,pred):return sum(r['final_grade'] is not None and pred(r['final_grade']) for r in pool)
            newly_broken=[]
            for record in finals:
                baseline={p['id']:p for p in record['baseline_grade'].get('details',[])}
                for probe in record['final_grade'].get('details',[]):
                    if baseline.get(probe['id'],{}).get('numerical_pass') is True and probe.get('numerical_pass') is False:
                        newly_broken.append(dict(case=record['case'],probe=probe['id']))
            rows.append(dict(model=model,method=method,newly_broken_baseline_passing_probe_count=len(newly_broken),newly_broken_baseline_passing_probes=newly_broken,scheduled=12,attempted_assignments=len(present),delivered_final_assignments=len(finals),delivered_verified_correct=len(correct),reliability_denominator=12,present=len(present),missing=len(missing),missing_cases=missing,operational_counts={status:sum(r['operational_status']==status for r in present) for status in ('completed','invalid','incomplete','unknown')},stop_reasons=dict(Counter(r['stop_reason'] for r in present)),completed=len(completed),ungraded=len(present)-len(finals),graded=len(finals),invalid_outputs=sum(r['operational_status']=='invalid' or (r['final_grade'] is not None and not r['final_grade']['execution_pass']) for r in present),correct=len(correct),correct_denominator_scheduled=12,correct_denominator_graded=len(finals),repairs=count(defective,lambda g:g['all_pass']),repair_denominator_scheduled=6,repair_denominator_graded=sum(r['final_grade'] is not None for r in defective),preserved=count(clean,lambda g:g['all_pass']),preservation_denominator_scheduled=6,preservation_denominator_graded=sum(r['final_grade'] is not None for r in clean),new_errors=count(clean,lambda g:not g['all_pass']),numerical_failures=count(finals,lambda g:g['execution_pass'] and not g['numerical_pass']),regression_failures=count(finals,lambda g:not g['regression_pass']),resources={field:_resource(present,field) for field in ('model_calls','tool_calls','latency_seconds','cost_nanousd','held_nanousd')}))
    comparisons=[]
    for model in models:
        for method in methods:
            if method=='direct':continue
            pairs=[];unresolved=[];lower=upper=0
            for case in case_map:
                a=indexed.get((model,method,case));b=indexed.get((model,'direct',case))
                ag=a.get('final_grade') if a is not None else None;bg=b.get('final_grade') if b is not None else None
                amin=amax=int(ag['all_pass']) if ag is not None else 0
                bmin=bmax=int(bg['all_pass']) if bg is not None else 0
                if ag is None:amax=1
                if bg is None:bmax=1
                lower+=amin-bmax;upper+=amax-bmin
                if a is None or b is None or a['final_grade'] is None or b['final_grade'] is None or a['operational_status'] not in ('completed','invalid') or b['operational_status'] not in ('completed','invalid'):
                    unresolved.append(case);continue
                pairs.append(dict(case=case,family=case_map[case]['family'],starting_correct=case_map[case]['starting_correct'],difference=int(a['final_grade']['all_pass'])-int(b['final_grade']['all_pass'])))
            comparison=dict(sharp_observed_correctness_bounds=dict(lower_cases=lower,upper_cases=upper,lower_percentage_points=100*lower/12,upper_percentage_points=100*upper/12,denominator=12,interpretation='Sharp finite-corpus bounds: each absent/ungraded final may be economically correct or incorrect independently; no missing answer is imputed as an economic failure.'),model=model,method=method,comparator='direct',paired_graded_cases=len(pairs),unresolved_cases=unresolved,status='complete' if not unresolved else 'suspended_incomplete_or_operational_unknown',difference_percentage_points=100*sum(x['difference'] for x in pairs)/12 if not unresolved else None,case_pairs=pairs)
            is_primary=model==primary['model'] and method==primary['method'] and primary['comparator']=='direct'
            comparison['registered_primary']=is_primary
            if is_primary and not unresolved:
                diffs=[sum(x['difference'] for x in pairs if x['family']==family) for family in sorted(families)]
                comparison['family_order']=sorted(families);comparison['conditional_enumeration']=exact_family_enumeration(diffs,12)
            comparisons.append(comparison)
    if not any(x['registered_primary'] for x in comparisons):raise ValueError('Primary contrast not in registered arms')
    return dict(schema='financial-repair-analysis-v1',data_kind=data_kind,measurement_claim=data_kind=='saved_measurements' and bool(assignments),registered_design=dict(cases=12,families=6,clean=6,defective=6,models=list(models),methods=list(methods),scheduled_assignments=12*len(models)*len(methods),primary=primary),rows=rows,comparisons=comparisons,limitations=['Fixed small authored corpus, no population generalization or profitability claim.','Missing/ungraded assignments remain missing; operational unknown or incomplete pairs suspend contrasts.','Numerical failure and regression failure may overlap and must not be added.','Resources are saved per-assignment totals; unknown values remain unknown. Cost is usage priced at published list prices, not an invoice or confirmed billed charge. Held amounts remain separate; invoice amount is unknown. Both are nanodollar ledgers; 1 USD = 1,000,000,000 nanodollars.','Conditional enumeration assumes family-level method-label exchangeability; no independence assumption across the two cases in a family.'])


def markdown(report):
    label='SYNTHETIC FIXTURE — NOT MEASUREMENTS' if report['data_kind']=='synthetic_fixture' else 'Saved-assignment replay'
    out=[f'# {label}','', 'Primary contrast: gpt-6-luna, official SWE-agent minus direct, whole-program correctness on 12 fixed cases.','', '| Model | Method | Attempts /12 | Delivered /12 | Verified correct /12 | Repairs /6 | Preserved /6 | New errors | Invalid | Ungraded | Missing |','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in report['rows']:out.append('| '+ ' | '.join(str(r[k]) for k in ('model','method','attempted_assignments','delivered_final_assignments','delivered_verified_correct','repairs','preserved','new_errors','invalid_outputs','ungraded','missing'))+' |')
    out+=['','Correct, repairs and preservation above are observed successful counts against scheduled denominators; missing or ungraded cases are not classified as economic failures. Consult graded denominators and operational statuses in the JSON.','']
    for c in report['comparisons']:
        if c['registered_primary']:
            out.append('Primary status: '+c['status']+'.')
            bounds=c['sharp_observed_correctness_bounds'];out.append(f"Sharp observed bounds with ungraded finals: [{bounds['lower_percentage_points']:+.3f}, {bounds['upper_percentage_points']:+.3f}] percentage points; absent finals can have either economic outcome.")
            if c['difference_percentage_points'] is not None:out.append(f"Observed difference: {c['difference_percentage_points']:+.3f} percentage points. Conditional family-label enumeration: {json.dumps(c['conditional_enumeration'],sort_keys=True)}")
    out+=['','Resources (known totals; ? means incomplete total):','', '| Model | Method | Model calls | Tool calls | Seconds | List-price nanoUSD | Held nanoUSD |','|---|---|---:|---:|---:|---:|---:|']
    for r in report['rows']:
        values=[]
        for key in ('model_calls','tool_calls','latency_seconds','cost_nanousd','held_nanousd'):
            x=r['resources'][key];values.append(str(x['known_total'])+(' ?' if x['complete_total'] is None else '')+f" ({x['known_assignments']}/12 scheduled recorded)")
        out.append('| '+' | '.join([r['model'],r['method']]+values)+' |')
    out+=['']+['- '+x for x in report['limitations']]
    return '\n'.join(out)+'\n'


def main():
    p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('--output-prefix',required=True);args=p.parse_args()
    doc=json.loads(Path(args.input).read_text());report=aggregate(doc['assignments'],doc['case_manifest'],models=doc.get('models',MODELS),methods=doc.get('methods',METHODS),primary=doc.get('primary'),stop_status=doc.get('stop_status'),data_kind=doc.get('data_kind','saved_measurements'))
    Path(args.output_prefix+'.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');Path(args.output_prefix+'.md').write_text(markdown(report));print(json.dumps(dict(schema=report['schema'],data_kind=report['data_kind'],rows=len(report['rows']),primary_status=next(x['status'] for x in report['comparisons'] if x['registered_primary']))))
if __name__=='__main__':main()
