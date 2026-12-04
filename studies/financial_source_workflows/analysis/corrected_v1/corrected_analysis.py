"""Versioned v3 written-final-rule correction. Offline JSON checker by default.

Candidate code is never imported on the host. The optional regrade command uses
only the original pinned offline Docker Workspace on public source strings.
"""
from __future__ import annotations
import argparse
import gzip
from copy import deepcopy
import hashlib
import importlib
from itertools import product
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

DEFAULT_BUNDLE=Path(__file__).resolve().parents[4]/'reports/financial-source-workflows-v3/corrected-v1'
VERSION='financial-source-workflows-v3-corrected-v1'
COMMIT='e4cf72c92f0df82b02788c86d8816b0e5a752682'
MODELS=('gpt-6-luna','gpt-6.2-sol')
METHODS=('direct','react','self_debugging','swe_agent_official')
RATES={'gpt-6-luna':dict(ordinary_input_tokens=100,cached_input_tokens=10,short_cache_write_tokens=125,long_cache_write_tokens=250,output_tokens=500),'gpt-6.2-sol':dict(ordinary_input_tokens=2000,cached_input_tokens=100,short_cache_write_tokens=2500,long_cache_write_tokens=5000,output_tokens=10000)}
USAGE_KEYS=set(next(iter(RATES.values())))|{'input_tokens','reasoning_tokens','total_tokens'}
EDITABLE={'finproj/__init__.py','finproj/models.py','finproj/core.py','finproj/conventions.py'}
CASE_PATHS=EDITABLE|{'README.md','case_spec.json','tests/test_examples.py','finproj/__main__.py'}
RUNTIME_PATHS=('isolated_workspace.py','docker_worker.py','grading/economic_reference.py','grading/hidden_cases.py','grading/grade_observations.py','analysis/aggregate.py','analysis/replay.py')

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def file_digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):
    p=Path(p)
    if p.suffix=='.gz':
        with gzip.open(p,'rt') as stream:return json.load(stream)
    return json.loads(p.read_text())
def require(ok,message):
    if not ok:raise ValueError(message)
def key(row):return row['model'],row['method'],row['case']
def nonnegative_int(x,name):
    require(type(x) is int and x>=0,'Invalid integer '+name);return x


def eligible_from_rule(fact):
    """Apply one method rule to all cases, independent of grade/case identity."""
    method=fact['method'];require(method in METHODS,'Unregistered method')
    if method!='swe_agent_official':
        good=any(x in {'proposal_accepted','kept_current_files','finished'} for x in fact['action_outcomes'])
        return good,'non_native_accepted_action' if good else 'no_accepted_non_native_action'
    status=fact['native_exit_status']
    if status=='submitted':return True,'native_explicit_submission'
    normal=status in {'exit_cost','submitted (exit_cost)'}
    cap=fact['recorded_call_limit']
    all_answered=cap==6 and fact['gateway_attempts']==cap and fact['answered_requests']==cap and fact['settled_generation_calls']==cap
    retained=fact['returned_changed_edits']>0 and fact['source_differs_from_initial'] is True
    if normal and all_answered and retained:return True,'native_normal_call_cap_retained_edit'
    return False,'native_error_or_no_qualifying_final'


def validate_grade(g):
    require(isinstance(g,dict),'Graded final must be object')
    for name in ('execution_pass','numerical_pass','regression_pass','all_pass','visible_pass'):require(type(g.get(name)) is bool,'Nonboolean grade '+name)
    require(type(g.get('total')) is int and type(g.get('passed')) is int and 0<=g['passed']<=g['total'],'Invalid probe counts')
    detail=g['details'];require(isinstance(detail,list) and len({x['id'] for x in detail})==len(detail),'Duplicate probe IDs')
    require(g['total']==len(detail) and g['passed']==sum(x['numerical_pass'] is True for x in detail),'Probe counts inconsistent')
    for probe in detail:
        require(type(probe['numerical_pass']) is bool and type(probe['execution_pass']) is bool,'Invalid probe flag')
        require(not probe['numerical_pass'] or probe['execution_pass'],'Passing unexecuted probe')
    require(g['execution_pass']==all(x['execution_pass'] for x in detail),'Execution flags inconsistent')
    require(g['numerical_pass']==all(x['numerical_pass'] for x in detail),'Numeric flags inconsistent')
    require(g['regression_pass']==all(x['numerical_pass'] for x in detail if x['category']=='regression'),'Regression flags inconsistent')
    expected=g['numerical_pass'] and g['visible_pass'] and g.get('malformed_rows',0)==0 and not g.get('duplicate_ids',[]) and not g.get('unexpected_ids',[])
    require(g['all_pass']==expected,'Whole-program grade inconsistent')
    if g.get('clean_preservation_pass') is not None:require(g['clean_preservation_pass']==g['all_pass'],'Clean preservation inconsistency')
    return g


def price_usage(model,usage):
    require(model in RATES and isinstance(usage,dict) and set(usage)==USAGE_KEYS,'Usage schema mismatch')
    for name,value in usage.items():nonnegative_int(value,name)
    require(0<usage['input_tokens']<=6656 and usage['output_tokens']<=2304,'Usage ceiling exceeded')
    require(sum(usage[b] for b in RATES[model] if b!='output_tokens')==usage['input_tokens'],'Input buckets not disjoint/complete')
    require(usage['total_tokens']==usage['input_tokens']+usage['output_tokens'] and usage['reasoning_tokens']<=usage['output_tokens'],'Output/reasoning mismatch')
    return sum(usage[b]*rate for b,rate in RATES[model].items())


def reconcile_resource(row):
    ledger=row['ledger_records'];require(len(ledger)==row['gateway_call_attempts'],'Ledger coverage mismatch')
    require([x['turn'] for x in ledger]==list(range(1,len(ledger)+1)) and len(ledger)<=6,'Call-turn mismatch')
    known=held=0;unknown=False;times=[];generated=0
    for record in ledger:
        reserved=record.get('reserved_nanousd');nonnegative_int(reserved,'reserved_nanousd')
        if record['usage_known'] is True:
            amount=price_usage(row['model'],record['usage']);require(record['counted_input']==record['usage']['input_tokens'],'Counted input mismatch');require(amount==record['settled_nanousd'] and amount<=reserved,'Saved settlement mismatch');known+=amount
        else:
            require(record['settled_nanousd'] is None,'Unknown usage cannot be zero cost');held+=reserved;unknown=True
        if record['generation_dispatched'] is True:
            generated+=1;t=record['generation_latency_seconds']
            if t is not None:require(type(t) in (int,float) and math.isfinite(t) and 0<=t<=120,'Invalid timing');times.append(t)
    latency=math.fsum(times) if generated and len(times)==generated else None
    result=dict(model_calls=generated if ledger else None,tool_calls=row['tool_calls'],latency_seconds=latency,cost_nanousd=known if ledger and not unknown else None,known_list_cost_nanousd=known if ledger else None,held_nanousd=held if ledger else None)
    for field in ('model_calls','tool_calls','cost_nanousd','held_nanousd'):require(row[field]==result[field],'Saved resource mismatch '+field)
    require(row['latency_seconds']==latency,'Saved latency mismatch')
    return result


def summarize(assignments):
    rows=[]
    for model in MODELS:
        for method in METHODS:
            group=[x for x in assignments if x['model']==model and x['method']==method];require(len(group)==12,'Every arm requires12 registered assignments')
            graded=[x for x in group if x['corrected_eligible']];correct=[x for x in graded if x['corrected_final_grade']['all_pass']]
            newly_broken=[]
            for x in graded:
                baseline={p['id']:p for p in x['baseline_grade']['details']}
                newly_broken.extend(dict(case=x['case'],probe=p['id']) for p in x['corrected_final_grade']['details'] if baseline[p['id']]['numerical_pass'] and not p['numerical_pass'])
            resources={}
            for field in ('model_calls','tool_calls','latency_seconds','cost_nanousd','held_nanousd'):
                values=[x['resources'][field] for x in group if x['resources'][field] is not None];known=math.fsum(values) if field=='latency_seconds' else sum(values)
                resources[field]=dict(known_total=known,known_assignments=len(values),unknown_assignments=12-len(values),complete_total=known if len(values)==12 else None)
            rows.append(dict(model=model,method=method,scheduled=12,attempted=12,eligible=len(graded),verified_correct=len(correct),repairs=sum(not x['starting_correct'] for x in correct),repair_denominator=6,preserved=sum(x['starting_correct'] for x in correct),preservation_denominator=6,new_errors=sum(x['starting_correct'] and not x['corrected_final_grade']['all_pass'] for x in graded),missing_finals=12-len(graded),invalid_programs=sum(not x['corrected_final_grade']['execution_pass'] for x in graded),numerical_failures=sum(x['corrected_final_grade']['execution_pass'] and not x['corrected_final_grade']['numerical_pass'] for x in graded),regression_suite_failures=sum(not x['corrected_final_grade']['regression_pass'] for x in graded),newly_broken_baseline_passing_probes=newly_broken,resources=resources))
    return rows


def contrast(assignments,model,method):
    indexed={key(x):x for x in assignments};cases=sorted({x['case'] for x in assignments});lower=upper=0;pairs=[]
    for case in cases:
        a=indexed[model,method,case];b=indexed[model,'direct',case];ag=a['corrected_final_grade'];bg=b['corrected_final_grade']
        av=int(ag['all_pass']) if ag is not None else None;bv=int(bg['all_pass']) if bg is not None else None
        lower+=(av if av is not None else 0)-(bv if bv is not None else 1);upper+=(av if av is not None else 1)-(bv if bv is not None else 0)
        pairs.append(dict(case=case,family=a['family'],difference=av-bv if av is not None and bv is not None else None))
    complete=all(x['difference'] is not None for x in pairs);primary=model=='gpt-6-luna' and method=='swe_agent_official';enumeration=None
    if primary and complete:
        differences=[sum(p['difference'] for p in pairs if p['family']==f) for f in sorted({p['family'] for p in pairs})];null=[sum(s*d for s,d in zip(signs,differences)) for signs in product((-1,1),repeat=6)];observed=sum(differences)
        enumeration=dict(family_differences=differences,states=64,directional_tail_fraction=sum(n>=observed for n in null)/64,two_sided_tail_fraction=sum(abs(n)>=abs(observed) for n in null)/64,interpretation='Conditional family-label exchangeability reference on this authored corpus, not population inference.')
    return dict(model=model,method=method,comparator='direct',registered_primary=primary,status='complete' if complete else 'not_estimated_missing_final',resolved_pairs=sum(p['difference'] is not None for p in pairs),denominator=12,sharp_bounds_cases=[lower,upper],sharp_bounds_percentage_points=[100*lower/12,100*upper/12],point_effect_percentage_points=100*lower/12 if complete else None,family_reference=enumeration,paired_cases=pairs)


def correct_capture(capture,evidence,regrades,original_replay):
    """Pure independent checker; consumes public JSON and never runs source."""
    require(capture['schema']=='financial-repair-public-replay-v1','Wrong original capture schema')
    require(original_replay['matches'] is True and original_replay['aggregate']==capture['aggregate'],'Original independent numerical replay not reconciled')
    require(evidence['source_capture_sha256']==digest(capture) and evidence['source_commit']==COMMIT,'Evidence capture/revision mismatch')
    require(capture['tariffs_nanousd_per_token']==RATES,'Frozen tariff mismatch')
    manifest=capture['case_manifest'];case_map={x['case']:x for x in manifest};require(len(case_map)==12 and len(manifest)==12,'Case manifest mismatch')
    families={x['family'] for x in manifest};require(len(families)==6,'Family count mismatch')
    for family in families:require(sorted(x['starting_correct'] for x in manifest if x['family']==family)==[False,True],'Family clean/defect pairing mismatch')
    expected={(model,method,case) for model in MODELS for method in METHODS for case in case_map};facts={key(x):x for x in evidence['assignments']};originals={key(x):x for x in capture['assignments']};proofs={key(x):x for x in regrades['regrades']}
    require(len(originals)==96 and len(capture['assignments'])==96 and set(originals)==expected,'Expected full unchanged96 assignment grid')
    require(len(facts)==96 and len(evidence['assignments'])==96 and set(facts)==expected,'Rule evidence must cover all96')
    require(regrades['source_capture_sha256']==digest(capture) and regrades['source_commit']==COMMIT,'Regrade/capture mismatch')
    require(len(proofs)==len(regrades['regrades']),'Duplicate regrade membership')
    output=[];changes=[];proofs_used=set()
    for identity in sorted(expected):
        row=originals[identity];fact=facts[identity];case=case_map[row['case']]
        require(row['family']==case['family'] and row['starting_correct']==case['starting_correct'],'Case metadata disagreement')
        require(row['baseline_source_sha256']==digest({p:s for p,s in case['project_files'].items() if p in EDITABLE}),'Baseline source hash mismatch')
        require(row['final_source_sha256']==digest(row['final_sources']),'Final source hash mismatch')
        require(fact['source_sha256']==row['final_source_sha256'] and fact['original_eligible']==row['final_eligible'],'Rule evidence source/classification mismatch')
        validate_grade(row['baseline_grade']);require(row['baseline_grade']['all_pass']==row['starting_correct'],'Baseline truth mismatch')
        original_grade=row['final_grade'];require((original_grade is not None)==row['final_eligible'],'Original eligibility/grade mismatch')
        if original_grade is not None:validate_grade(original_grade)
        eligible,reason=eligible_from_rule(fact);grade=deepcopy(original_grade);origin='original_independent_two_pass_grade'
        if eligible and original_grade is None:
            require(identity in proofs,'Newly eligible final needs independent retained-source Docker regrade');proof=proofs[identity];proofs_used.add(identity)
            require(proof['source_sha256']==row['final_source_sha256'] and proof['runtime_source_sha256']==capture['runtime_source_sha256'],'Regrade source/runtime mismatch')
            require(proof['saved_hidden_matches'] is True and proof['saved_public_matches'] is True,'Prior independent regrade evidence disagrees')
            grade=deepcopy(proof['grade']);validate_grade(grade);origin='independent_retained_public_source_docker_regrade'
        if not eligible:grade=None
        if eligible!=row['final_eligible']:changes.append(dict(model=row['model'],method=row['method'],case=row['case'],original_eligible=row['final_eligible'],corrected_eligible=eligible,reason=reason))
        resources=reconcile_resource(row)
        output.append(dict(model=row['model'],method=row['method'],case=row['case'],family=row['family'],starting_correct=row['starting_correct'],source_sha256=row['final_source_sha256'],original_eligible=row['final_eligible'],corrected_eligible=eligible,rule_reason=reason,original_final_grade=original_grade,corrected_final_grade=grade,grade_origin=origin,baseline_grade=row['baseline_grade'],resources=resources))
    require(proofs_used==set(proofs),'Unused or duplicate-selection regrade evidence')
    rows=summarize(output)
    original_assignments=[dict(x,corrected_eligible=x['original_eligible'],corrected_final_grade=x['original_final_grade']) for x in output]
    original_rows=summarize(original_assignments)
    for old in original_rows:
        saved=next(x for x in capture['aggregate']['rows'] if x['model']==old['model'] and x['method']==old['method'])
        for ours,theirs in (('eligible','graded'),('verified_correct','correct'),('repairs','repairs'),('preserved','preserved'),('new_errors','new_errors'),('missing_finals','ungraded'),('invalid_programs','invalid_outputs')):require(old[ours]==saved[theirs],'Original aggregate count reconciliation mismatch')
        require(old['resources']==saved['resources'],'Original aggregate resource reconciliation mismatch')
    comparisons=[contrast(output,model,method) for model in MODELS for method in METHODS if method!='direct']
    totals=dict(scheduled=96,attempted=96,eligible=sum(r['eligible'] for r in rows),verified_correct=sum(r['verified_correct'] for r in rows),invalid_programs=sum(r['invalid_programs'] for r in rows),missing_finals=sum(r['missing_finals'] for r in rows),repairs=sum(r['repairs'] for r in rows),preserved=sum(r['preserved'] for r in rows))
    original_totals=dict(eligible=sum(x['final_grade'] is not None for x in capture['assignments']),verified_correct=sum(x['final_grade'] is not None and x['final_grade']['all_pass'] for x in capture['assignments']),invalid_programs=sum(x['final_grade'] is not None and not x['final_grade']['execution_pass'] for x in capture['assignments']),missing_finals=sum(x['final_grade'] is None for x in capture['assignments']))
    scored_costs=[x['resources']['cost_nanousd'] for x in output];scored=sum(scored_costs) if all(x is not None for x in scored_costs) else None
    scored_call_values=[x['resources']['model_calls'] for x in output];scored_calls=sum(scored_call_values) if all(x is not None for x in scored_call_values) else None
    held_values=[x['resources']['held_nanousd'] for x in output];held=sum(held_values) if all(x is not None for x in held_values) else None
    warmup_cost=warmup_calls=0
    for warmup in capture['development_accounting']:
        for record in warmup['accounting']['records']:
            amount=price_usage(warmup['model'],record['usage']);require(amount==record['settled_nanousd'],'Warmup usage settlement mismatch');warmup_cost+=amount;warmup_calls+=record['generation_dispatched'] is True
    return dict(schema='financial-source-corrected-result-v1',analysis_version=VERSION,source_commit=COMMIT,correction_scope='Versioned application of the written final rule to all96; original capture, code, responses, grades and costs preserved. Eligibility is independent of success.',input_object_sha256=dict(original_capture=digest(capture),final_rule_evidence=digest(evidence),retained_regrades=digest(regrades),original_replay=digest(original_replay)),original_totals=original_totals,corrected_totals=totals,classification_changes=changes,original_rows=original_rows,rows=rows,comparisons=comparisons,assignments=output,resource_totals=dict(scored_list_cost_nanousd=scored,development_list_cost_nanousd=warmup_cost,total_list_cost_nanousd=scored+warmup_cost if scored is not None else None,scored_generation_calls=scored_calls,development_generation_calls=warmup_calls,held_nanousd=held,invoice_amount=None),reconciliation=dict(original_independent_replay_matches=True,all96_source_hashes_verified=True,all96_final_rules_applied=True,all_saved_normalized_usage_repriced=True,resource_changes_due_to_correction=False,code_changes_due_to_correction=False),denominators=dict(per_arm_scheduled=12,per_arm_repairs=6,per_arm_preservation=6,development_fixture='term-deposit-withholding-v3',development_slots=8,development_excluded_from_scores=True,missing='Absent final has unknown economic correctness, never imputed as an economic failure.',invalid='Graded interface-invalid program; not evidence of an executed financial miscalculation.',bounds='Sharp fixed-corpus missing-final bounds, not a confidence interval.',cost='Normalized usage at frozen list prices; output includes reasoning once, held separate, invoice unknown.'),limitations=['Fixed small authored corpus and constrained source/tool interfaces.','No population, unrestricted-agent, deployment-readiness or profitability claim.','Registered primary point effect and family reference withheld while any final is missing.'],model_access='NOT_USED')


def regrade_retained(capture,evidence,runtime_root,prior_review):
    root=Path(runtime_root).resolve()  # Exact frozen file hashes below permit additive later checkouts.
    before={name:file_digest(root/name) for name in RUNTIME_PATHS};require(before==capture['runtime_source_sha256'],'Frozen runtime hash mismatch')
    sys.path.insert(0,str(root));module=importlib.import_module('isolated_workspace');require(Path(module.__file__).resolve().parent==root,'Unexpected Workspace module')
    proofs=[];facts={key(x):x for x in evidence['assignments']};cases={x['case']:x for x in capture['case_manifest']}
    with tempfile.TemporaryDirectory(prefix='corrected-retained-regrade-') as temp:
        for row in capture['assignments']:
            eligible,_=eligible_from_rule(facts[key(row)])
            if not eligible or row['final_eligible']:continue
            case=cases[row['case']];directory=Path(temp)/row['case'];directory.mkdir();require(set(case['project_files'])==CASE_PATHS,'Public case paths changed')
            for name,source in case['project_files'].items():
                path=directory/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(source)
            w=module.Workspace(directory,module.IMAGE);hidden=w.grade(row['family'],row['final_sources'],clean=row['starting_correct']);visible=w.test(row['final_sources']);grade=dict(hidden,visible_pass=visible.passed is True);grade['all_pass']=hidden['all_pass'] and grade['visible_pass']
            if row['starting_correct']:grade['clean_preservation_pass']=grade['all_pass']
            require(prior_review['final_source_sha256']==row['final_source_sha256'],'Prior reviewed source mismatch')
            require(prior_review['model']==row['model'] and prior_review['method']==row['method'] and prior_review['case']==row['case'],'Prior review membership mismatch')
            proofs.append(dict(model=row['model'],method=row['method'],case=row['case'],source_sha256=row['final_source_sha256'],runtime_source_sha256=before,grade=grade,saved_hidden_matches=hidden==prior_review['independent_hidden_grade'],saved_public_matches=grade['visible_pass']==prior_review['independent_public_pass'],execution='Pinned offline Docker Workspace only'))
    require(before=={name:file_digest(root/name) for name in RUNTIME_PATHS},'Runtime source drift')
    return dict(schema='financial-source-corrected-retained-regrades-v1',source_capture_sha256=digest(capture),source_commit=COMMIT,regrades=proofs,provider_access='NOT_USED')


def check_public_bundle(bundle):
    """Reproduce and compare a public corrected receipt using JSON only."""
    bundle=Path(bundle)
    files=load(bundle/'input-manifest.json')['files']
    require(set(files)=={'capture','evidence','regrades','original_replay'},'Input manifest fields mismatch')
    inputs={name:load(bundle/path) for name,path in files.items()}
    actual=correct_capture(inputs['capture'],inputs['evidence'],inputs['regrades'],inputs['original_replay']);expected=load(bundle/'corrected-result.json')
    return dict(schema='financial-source-corrected-checker-receipt-v1',passed=actual==expected,analysis_version=VERSION,corrected_totals=actual['corrected_totals'],original_totals=actual['original_totals'],classification_changes=actual['classification_changes'],registered_primary=next(x for x in actual['comparisons'] if x['registered_primary']),resource_totals=actual['resource_totals'],input_file_sha256={path:file_digest(bundle/path) for path in files.values()},expected_result_sha256=file_digest(bundle/'corrected-result.json'),checker_sha256=file_digest(Path(__file__)),model_access='NOT_USED',candidate_source_execution='NOT_USED: JSON-only replay; optional Docker regrade is separately recorded')

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for command in ('check','regrade'):
        parser=sub.add_parser(command);parser.add_argument('--capture',required=True);parser.add_argument('--evidence',required=True);parser.add_argument('--output',required=True)
        if command=='check':parser.add_argument('--regrades',required=True);parser.add_argument('--original-replay',required=True)
        else:parser.add_argument('--runtime-root',required=True);parser.add_argument('--prior-review',required=True)
    verify=sub.add_parser('verify');verify.add_argument('--bundle',default=str(DEFAULT_BUNDLE));verify.add_argument('--output',required=True)
    args=p.parse_args()
    if args.command=='verify':
        result=check_public_bundle(args.bundle);Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(dict(passed=result['passed'],totals=result['corrected_totals'])))
        if not result['passed']:raise SystemExit(1)
        return
    capture=load(args.capture);evidence=load(args.evidence)
    if args.command=='regrade':result=regrade_retained(capture,evidence,args.runtime_root,load(args.prior_review))
    else:result=correct_capture(capture,evidence,load(args.regrades),load(args.original_replay))
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(dict(output=args.output,schema=result['schema'],totals=result.get('corrected_totals'))))
if __name__=='__main__':main()
