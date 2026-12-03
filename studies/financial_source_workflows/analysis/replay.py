"""Export/replay frozen code-repair captures. No model/provider access.

All candidate execution occurs through the common bounded Docker Workspace.
The public artifact contains source, grades and whitelisted normalized usage,
never prompts, responses, private ledger identifiers or credentials.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
import tempfile

try:
    from .aggregate import aggregate,markdown,MODELS,METHODS
except ImportError:
    from aggregate import aggregate,markdown,MODELS,METHODS

SCHEMA='financial-repair-public-replay-v1'
TARIFFS={'gpt-6-luna':dict(ordinary_input_tokens=100,cached_input_tokens=10,short_cache_write_tokens=125,long_cache_write_tokens=250,output_tokens=500), 'gpt-6.2-sol':dict(ordinary_input_tokens=2000,cached_input_tokens=100,short_cache_write_tokens=2500,long_cache_write_tokens=5000,output_tokens=10000)}
USAGE_KEYS={'input_tokens','ordinary_input_tokens','cached_input_tokens','short_cache_write_tokens','long_cache_write_tokens','output_tokens','reasoning_tokens','total_tokens'}
CASE_PATHS={'README.md','case_spec.json','tests/test_examples.py','finproj/__main__.py','finproj/__init__.py','finproj/models.py','finproj/conventions.py','finproj/core.py'}
EDITABLE={'finproj/__init__.py','finproj/models.py','finproj/conventions.py','finproj/core.py'}
LEDGER_KEYS={'turn','state','settled_nanousd','reserved_nanousd','usage_known','generation_dispatched','generation_latency_seconds','counted_input','usage','response_status'}
GRADE_KEYS={'schema','family','execution_pass','numerical_pass','regression_pass','clean_preservation_pass','all_pass','total','passed','malformed_rows','duplicate_ids','unexpected_ids','details','visible_pass'}
RUNTIME_PATHS=('isolated_workspace.py','docker_worker.py','grading/economic_reference.py','grading/hidden_cases.py','grading/grade_observations.py','analysis/aggregate.py','analysis/replay.py')
DETAIL_KEYS={'id','category','execution_pass','numerical_pass','mismatched_fields'}
DENOMINATORS={
 'scheduled':'12 fixed cases per model/method: six baseline-correct controls, six defective projects, paired within six financial families.',
 'correct':'Submitted final code must pass independent hidden economic grading AND protected public tests/common external public statement checks.',
 'repairs':'Whole-program correct finals among six originally defective cases; probe repairs alone are not whole-program repairs.',
 'preservation':'Whole-program correct finals among six originally correct controls; missing final is not preservation.',
 'new_errors':'Graded failed final whole programs among originally correct controls; excludes missing/ungraded finals.',
 'regression_failures':'Final failed regression-tag probe suite, may include probes already failing at baseline.',
 'newly_broken_baseline_passing_probes':'Probe IDs that passed numerically at baseline and fail numerically in graded final, across clean and defective cases; separate from regression-tag failures.',
 'missing_incomplete_invalid':'Missing assignments and absent finals stay missing/ungraded. Incomplete or unknown operational state suspends matched contrast; terminal invalid submitted code is graded failure.',
 'latency':'Sum of measured generation seconds only if every dispatched generation has known timing; does not include editing/grading or infer per-call means.',
 'cost':'Known normalized usage priced at frozen published list prices in nanoUSD, not invoice or confirmed charge. Reasoning is included in output and charged once; invoice amount unknown. Holds remain separate.',
 'warmup':'Development amortizing-loan smoke assignments excluded from every scientific denominator; any captured warmup cost is separately retained.',
}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(value):return hashlib.sha256(canonical(value)).hexdigest()
def load(path):return json.loads(Path(path).read_text())
def integer(value,name):
    if type(value) is not int or value<0:raise ValueError('Invalid nonnegative integer '+name)
    return value

def clean_grade(grade):
    if grade is None:return None
    if not isinstance(grade,dict):raise ValueError('Grade must be object')
    result={k:deepcopy(v) for k,v in grade.items() if k in GRADE_KEYS}
    if 'details' in result:result['details']=[{k:deepcopy(v) for k,v in row.items() if k in DETAIL_KEYS} for row in result['details']]
    return result


def price_normalized(model,usage,counted_input=None):
    """Independent dot product of disjoint usage buckets, not provider helper."""
    if model not in TARIFFS or not isinstance(usage,dict) or set(usage)!=USAGE_KEYS:raise ValueError('Normalized usage schema')
    for k,v in usage.items():integer(v,k)
    if not 0<usage['input_tokens']<=6656 or usage['output_tokens']>2304:raise ValueError('Usage token ceiling')
    if sum(usage[k] for k in ('ordinary_input_tokens','cached_input_tokens','short_cache_write_tokens','long_cache_write_tokens'))!=usage['input_tokens']:raise ValueError('Input buckets must partition input')
    if usage['total_tokens']!=usage['input_tokens']+usage['output_tokens'] or usage['reasoning_tokens']>usage['output_tokens']:raise ValueError('Output/reasoning accounting')
    if counted_input is not None and (type(counted_input) is not int or counted_input!=usage['input_tokens']):raise ValueError('Counted-input mismatch')
    return sum(usage[k]*rate for k,rate in TARIFFS[model].items())


def account(model,records,expected_attempts):
    clean=[];mismatches=[];known=0;held=0;hold_known=True;unknown=0;timed=[];dispatched=0
    seen=set()
    for raw in records:
        row={k:deepcopy(v) for k,v in raw.items() if k in LEDGER_KEYS}
        turn=row.get('turn');integer(turn,'turn')
        if not 1<=turn<=6 or turn in seen:raise ValueError('Duplicate or invalid model turn')
        seen.add(turn)
        amount=None
        if row.get('usage_known') is True:
            amount=price_normalized(model,row.get('usage'),row.get('counted_input'))
            known+=amount
        else:
            unknown+=1
            reserved=row.get('reserved_nanousd')
            if reserved is None:hold_known=False
            else:held+=integer(reserved,'reserved_nanousd')
        if amount!=row.get('settled_nanousd'):mismatches.append(dict(turn=turn,field='settled_nanousd',saved=row.get('settled_nanousd'),recomputed=amount))
        if row.get('generation_dispatched') is True:
            dispatched+=1;t=row.get('generation_latency_seconds')
            if type(t) in (int,float):
                try:finite=math.isfinite(t)
                except OverflowError:finite=False
                if not finite or t<0:raise ValueError('Invalid generation latency')
                timed.append(t)
        # Whitelist reconstructed values rather than copying arbitrary ledger data.
        row['settled_nanousd']=amount
        if not row.get('usage_known'):row['usage']=None
        clean.append(row)
    if seen and sorted(seen)!=list(range(1,len(seen)+1)):raise ValueError('Nonsequential turns')
    coverage=len(records)==expected_attempts
    if not coverage:mismatches.append(dict(field='ledger_coverage',saved_attempts=expected_attempts,records=len(records)))
    return dict(records=clean,known_list_cost_nanousd=known if records else None,complete_list_cost_nanousd=known if records and not unknown and coverage else None,held_nanousd=held if records and hold_known and coverage else None,unknown_usage_calls=unknown,generation_requests=dispatched if records else None,timed_generation_requests=len(timed),latency_seconds=math.fsum(timed) if dispatched and len(timed)==dispatched else None,mismatches=mismatches)


def runtime_fingerprint(runtime_root):
    root=Path(runtime_root)
    return {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in RUNTIME_PATHS}


def workspace_class(runtime_root):
    path=str(Path(runtime_root).resolve())
    if path not in sys.path:sys.path.insert(0,path)
    module=importlib.import_module('isolated_workspace')
    if Path(module.__file__).resolve().parent!=Path(runtime_root).resolve():raise ValueError('Unexpected common runtime module')
    return module.Workspace,module.IMAGE


def write_case(directory,files):
    if set(files)!=CASE_PATHS or any(not isinstance(v,str) for v in files.values()):raise ValueError('Exact public project files required')
    for name,source in files.items():
        p=directory/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(source)


def recompute(cases,assignments,*,workspace_factory,image):
    """Factory injection is for offline tests; production factory is Docker Workspace."""
    output=[];comparisons=[];baselines={}
    with tempfile.TemporaryDirectory(prefix='financial-public-replay-') as temp:
        for case in cases:
            case_id=case['case']
            if not isinstance(case_id,str) or not case_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in case_id):raise ValueError('Unsafe case identity')
            directory=Path(temp)/case_id;directory.mkdir()
            write_case(directory,case['project_files'])
            w=workspace_factory(directory,image)
            baseline=clean_grade(w.grade(case['family'],dict(w.files),clean=case['starting_correct']))
            visible=w.test(dict(w.files));baseline['visible_pass']=visible.passed is True
            baseline['all_pass']=baseline['all_pass'] and baseline['visible_pass']
            if case['starting_correct']:baseline['clean_preservation_pass']=baseline['all_pass']
            if baseline['all_pass']!=case['starting_correct']:raise ValueError('Frozen baseline qualification disagrees with manifest')
            baselines[case_id]=(w,baseline,case)
        for item in assignments:
            case_id=item['case'];w,baseline,case=baselines[case_id]
            if item['family']!=case['family'] or item['starting_correct']!=case['starting_correct']:raise ValueError('Assignment case metadata mismatch')
            saved_baseline=clean_grade(item.get('baseline_grade'))
            if saved_baseline is not None and {k:baseline.get(k) for k in saved_baseline}!=saved_baseline:comparisons.append(dict(model=item['model'],method=item['method'],case=case_id,field='baseline_grade'))
            final=None;final_sources=item.get('final_sources')
            if final_sources is not None:
                if not isinstance(final_sources,dict) or set(final_sources)!=EDITABLE or any(not isinstance(v,str) for v in final_sources.values()):raise ValueError('Exact editable source set required')
                hidden=clean_grade(w.grade(case['family'],final_sources,clean=case['starting_correct']))
                public=w.test(final_sources);final=dict(hidden,visible_pass=public.passed is True)
                final['all_pass']=hidden['all_pass'] and final['visible_pass']
                if case['starting_correct']:final['clean_preservation_pass']=final['all_pass']
            # A retained snapshot is not a submitted final. Publication makes both
            # code presence and answer eligibility explicit.
            if item.get('final_eligible') is True and final_sources is None:raise ValueError('Eligible final has no captured sources')
            if item.get('final_eligible') is not True:final=None
            saved_final=clean_grade(item.get('final_grade'))
            if final!=saved_final:comparisons.append(dict(model=item['model'],method=item['method'],case=case_id,field='final_grade'))
            accounting=account(item['model'],item.get('ledger_records',[]),item['gateway_call_attempts'])
            for mismatch in accounting['mismatches']:comparisons.append(dict(model=item['model'],method=item['method'],case=case_id,field='accounting',detail=mismatch))
            row={k:item[k] for k in ('model','method','case','family','starting_correct','stop_reason','tool_calls')}
            row.update(baseline_grade=baseline,final_grade=final,model_calls=accounting['generation_requests'],latency_seconds=accounting['latency_seconds'],cost_nanousd=accounting['complete_list_cost_nanousd'],held_nanousd=accounting['held_nanousd'])
            for field in ('model_calls','latency_seconds','cost_nanousd','held_nanousd'):
                if field in item and item[field]!=row[field]:comparisons.append(dict(model=item['model'],method=item['method'],case=case_id,field=field,saved=item[field],recomputed=row[field]))
            output.append(dict(**row,final_eligible=item.get('final_eligible') is True,gateway_call_attempts=item['gateway_call_attempts'],final_sources=deepcopy(final_sources),final_source_sha256=sha(final_sources) if final_sources is not None else None,baseline_source_sha256=sha({k:v for k,v in case['project_files'].items() if k in EDITABLE}),ledger_records=accounting['records'],accounting=accounting))
    return output,comparisons


def capture(manifest_path,benchmark,records_root,*,workspace_factory,image):
    manifest=load(manifest_path);benchmark=Path(benchmark);records_root=Path(records_root)
    cases=[]
    for row in manifest['projects']:
        directory=benchmark/row['workspace']
        cases.append(dict(case=row['project_id'],family=row['family'],starting_correct=row['starting_status']=='correct',project_files={p:(directory/p).read_text() for p in sorted(CASE_PATHS)}))
    case_map={c['case']:c for c in cases};items=[];warmup=[]
    for state_path in sorted((records_root/'scored').glob('*/state.json')):
        directory=state_path.parent;state=load(state_path);identity=state['assignment']
        if identity['scope']!='scored' or identity['project_id'] not in case_map:raise ValueError('Unregistered scored capture')
        case=case_map[identity['project_id']]
        recorded=load(directory/'analysis_record.json')
        if any(recorded[k]!=v for k,v in dict(model=identity['model'],method=identity['method'],case=case['case'],family=case['family'],starting_correct=case['starting_correct']).items()):raise ValueError('Saved assignment identity mismatch')
        accounting=load(directory/'gateway_accounting.json')
        source_path=directory/'final_files.json'
        if not source_path.exists():source_path=directory/'last_observed_files.json'
        sources=load(source_path) if source_path.exists() else None
        row={k:recorded[k] for k in ('model','method','case','family','starting_correct','stop_reason','baseline_grade','final_grade','tool_calls','model_calls','latency_seconds','cost_nanousd','held_nanousd')}
        row.update(final_sources=sources,final_eligible=state.get('final_available') is True and state.get('status')=='completed',gateway_call_attempts=recorded.get('gateway_call_attempts',state['requests']),ledger_records=accounting['records'])
        items.append(row)
    for state_path in sorted((records_root/'development').glob('*/state.json')):
        directory=state_path.parent;state=load(state_path);identity=state['assignment']
        if identity['scope']!='development':raise ValueError('Development scope mismatch')
        ledger=load(directory/'gateway_accounting.json')
        priced=account(identity['model'],ledger['records'],state['requests'])
        warmup.append(dict(model=identity['model'],method=identity['method'],gateway_call_attempts=state['requests'],scope='development',operational_status=state['status'],accounting=priced))
    recomputed,mismatches=recompute(cases,items,workspace_factory=workspace_factory,image=image)
    report=aggregate(recomputed,[{k:c[k] for k in ('case','family','starting_correct')} for c in cases],data_kind='saved_measurements')
    return dict(schema=SCHEMA,data_kind='saved_measurements',frozen_manifest_sha256=sha(manifest),captured_scored_assignments=len(items),capture_status='saved_assignments_present' if items else 'empty_no_model_observations',case_manifest=cases,assignments=recomputed,development_accounting=warmup,tariffs_nanousd_per_token=TARIFFS,denominators=DENOMINATORS,saved_record_comparison=dict(matches=not mismatches,mismatches=mismatches),aggregate=report,privacy='Only whitelisted project source, grades, operational classifications and normalized usage; no billing identities, provider IDs, prompts, responses, reasoning or keys.',runtime_image=image)


def replay(projection,*,workspace_factory,image):
    if projection.get('schema')!=SCHEMA or projection.get('tariffs_nanousd_per_token')!=TARIFFS or projection.get('runtime_image')!=image:raise ValueError('Projection/schema/tariff/runtime identity mismatch')
    rows,mismatches=recompute(projection['case_manifest'],projection['assignments'],workspace_factory=workspace_factory,image=image)
    report=aggregate(rows,[{k:c[k] for k in ('case','family','starting_correct')} for c in projection['case_manifest']],data_kind=projection['data_kind'])
    if report!=projection['aggregate']:mismatches.append(dict(field='aggregate'))
    for row,saved in zip(rows,projection['assignments'],strict=True):
        if row.get('final_source_sha256')!=saved.get('final_source_sha256') or row.get('baseline_source_sha256')!=saved.get('baseline_source_sha256'):mismatches.append(dict(field='source_sha256',case=row['case'],model=row['model'],method=row['method']))
    for warmup in projection.get('development_accounting',[]):
        saved=warmup['accounting'];actual=account(warmup['model'],saved['records'],warmup['gateway_call_attempts'])
        if actual!=saved:mismatches.append(dict(field='development_accounting',model=warmup['model'],method=warmup['method']))
    return dict(schema='financial-repair-replay-receipt-v1',matches=not mismatches,mismatches=mismatches,aggregate=report,model_access='NOT_USED',source_execution='Common isolated Docker Workspace only')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime-root',default=str(Path(__file__).resolve().parent.parent));s=p.add_subparsers(dest='command',required=True)
    c=s.add_parser('capture');c.add_argument('--manifest',required=True);c.add_argument('--benchmark',required=True);c.add_argument('--records',required=True);c.add_argument('--output',required=True)
    r=s.add_parser('replay');r.add_argument('projection');r.add_argument('--output',required=True)
    args=p.parse_args();fingerprint_before=runtime_fingerprint(args.runtime_root)
    factory,image=workspace_class(args.runtime_root)
    if args.command=='capture':
        result=capture(args.manifest,args.benchmark,args.records,workspace_factory=factory,image=image)
        result['runtime_source_sha256']=fingerprint_before
    else:
        projection=load(args.projection)
        if projection.get('runtime_source_sha256')!=fingerprint_before:raise ValueError('Frozen replay/grading/runtime source identity mismatch')
        result=replay(projection,workspace_factory=factory,image=image)
    if runtime_fingerprint(args.runtime_root)!=fingerprint_before:raise ValueError('Runtime/grading/replay sources changed during execution')
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    if 'aggregate' in result:Path(args.output+'.md').write_text(markdown(result['aggregate']))
    print(json.dumps(dict(output=args.output,matches=result.get('matches',result.get('saved_record_comparison',{}).get('matches')),model_access='NOT_USED')))
    if not result.get('matches',result.get('saved_record_comparison',{}).get('matches')):raise SystemExit(1)
if __name__=='__main__':main()
