"""Check the labelled retained-program sensitivity using public artifacts only.

Install beside analysis/replay.py. From repository root run:
  python3 studies/financial_source_workflows/analysis/check_retained.py \
    --report reports/financial-source-workflows-v3
Candidate code executes only in the frozen no-network Docker Workspace. No
provider modules, private ledger, prompts or transcripts are opened.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

IMAGE='python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016'
RUNTIME=('isolated_workspace.py','docker_worker.py','grading/economic_reference.py',
         'grading/hidden_cases.py','grading/grade_observations.py','analysis/aggregate.py','analysis/replay.py')
EDITABLE={'finproj/__init__.py','finproj/models.py','finproj/conventions.py','finproj/core.py'}
CASE_PATHS=EDITABLE|{'README.md','case_spec.json','tests/test_examples.py','finproj/__main__.py'}

class CheckError(ValueError): pass

def require(ok,code):
    if not ok:raise CheckError(code)

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(value):return hashlib.sha256(canonical(value)).hexdigest()
def load(path):return json.loads(path.read_text())
def key(row):return row['model'],row['method'],row['case']


def bounds(assignments,cases,override=None):
    indexed={key(r):r for r in assignments}; lower=upper=0; missing=[]
    for case in cases:
        values=[]
        for method in ('swe_agent_official','direct'):
            row=indexed[('gpt-6-luna',method,case)]
            grade=row.get('final_grade') if row.get('final_eligible') is True else None
            if override is not None and key(row)==override[0]:grade=override[1]
            values.append(int(grade['all_pass']) if grade is not None else None)
        a,b=values
        lower+=(0 if a is None else a)-(1 if b is None else b)
        upper+=(1 if a is None else a)-(0 if b is None else b)
        if a is None or b is None:missing.append(case)
    return [lower,upper],sorted(missing)


def check(report,runtime):
    paths=[report/n for n in ('capture.json.gz','eligibility-audit.json','retained-program-regrade.json')]
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    with gzip.open(paths[0],'rt') as stream:capture=json.load(stream)
    audit,regrade=load(paths[1]),load(paths[2]);unchanged=sha(capture)
    require(capture['schema']=='financial-repair-public-replay-v1','capture_schema')
    require(capture['runtime_image']==IMAGE,'pinned_image')
    require(set(capture['runtime_source_sha256'])==set(RUNTIME),'runtime_manifest')
    for name in RUNTIME:
        require(hashlib.sha256((runtime/name).read_bytes()).hexdigest()==capture['runtime_source_sha256'][name],'runtime_hash')
    rows=capture['assignments'];cases=capture['case_manifest']
    require(len(rows)==96 and len({key(r) for r in rows})==96 and len(cases)==12,'public_membership')
    discrepancies=audit['eligibility_discrepancies']
    require(len(discrepancies)==1,'discrepancy_count')
    witness=discrepancies[0]
    require(key(witness)==key(regrade) and witness['assignment_id']==regrade['assignment_id'],'witness_membership')
    require(witness['scope']=='scored' and witness['recorded_eligible'] is False and witness['written_rule_eligible'] is True,'witness_eligibility')
    selected=next(r for r in rows if key(r)==key(witness))
    case=next(c for c in cases if c['case']==selected['case'])
    require(selected['model']=='gpt-6-luna' and selected['method']=='swe_agent_official','registered_contrast')
    require(selected['starting_correct'] is True and case['starting_correct'] is True,'starting_control')
    require(selected['final_eligible'] is False and selected['final_grade'] is None,'recorded_eligibility_unchanged')
    require(regrade['original_status']=='unanswered' and regrade['original_eligible'] is False and regrade['original_final_grade'] is None,'saved_recorded_status')
    require(witness['native_status']=='submitted (exit_cost)' and witness['recorded_status']=='unanswered','normal_cap_status')
    conditions=regrade['written_rule_conditions']
    require(set(conditions)=={'registered_native','decorated_normal_cap','six_answered','six_settled','retained_successful_edit'} and all(v is True for v in conditions.values()),'saved_written_conditions')
    ledger=selected['ledger_records']
    require(selected['gateway_call_attempts']==6 and selected['model_calls']==6 and len(ledger)==6,'six_generations')
    require(sorted(x['turn'] for x in ledger)==list(range(1,7)) and all(x['state']=='complete' and x['generation_dispatched'] is True and x['usage_known'] is True and x['settled_nanousd'] is not None for x in ledger),'settled_generations')
    require(selected['held_nanousd']==0 and witness['six_answered_requests'] is True and witness['six_settled_requests'] is True,'no_uncertain_call')
    require(witness['retained_changed_edit'] is True and witness['initial_final_sources_differ'] is True and regrade['source_changed'] is True,'retained_edit')
    require(type(regrade['returned_changed_edits']) is int and 0<regrade['returned_changed_edits']<=witness['tool_counts']['edit'] and sum(witness['tool_counts'].values())==selected['tool_calls'],'tool_evidence')
    sources=selected['final_sources'];original={p:t for p,t in case['project_files'].items() if p in EDITABLE}
    require(isinstance(sources,dict) and set(sources)==EDITABLE and all(isinstance(v,str) for v in sources.values()),'retained_source_shape')
    require(sources!=original and sha(original)==selected['baseline_source_sha256'],'source_changed')
    require(sha(sources)==selected['final_source_sha256']==regrade['final_source_sha256'],'retained_source_hash')
    written_eligible=(witness['native_status']=='submitted (exit_cost)' and len(ledger)==6 and witness['retained_changed_edit'] and sources!=original)
    require(written_eligible and regrade['written_rule_eligible'] is True,'written_rule_eligibility')
    native_missing=[r for r in rows if r['model']=='gpt-6-luna' and r['method']=='swe_agent_official' and not r['final_eligible']]
    require(len(native_missing)==2,'recorded_missing_count')
    other=next(r for r in native_missing if key(r)!=key(selected))
    other_audit=next(r for r in audit['all_native_nonstandard_statuses'] if key(r)==key(other))
    require(other_audit['native_status']=='exit_error' and other_audit['written_rule_eligible'] is False and other_audit['retained_changed_edit'] is False,'other_missing_not_promoted')
    require(other['final_grade'] is None and other['final_eligible'] is False,'other_original_missing')
    case_ids=[c['case'] for c in cases]
    recorded,recorded_missing=bounds(rows,case_ids)
    primary=next(x for x in capture['aggregate']['comparisons'] if x['registered_primary'])
    require(recorded==[primary['sharp_observed_correctness_bounds']['lower_cases'],primary['sharp_observed_correctness_bounds']['upper_cases']]==audit['recorded_primary']['sharp_bounds_cases'],'recorded_bounds')
    require(primary['difference_percentage_points'] is None and sorted(primary['unresolved_cases'])==recorded_missing and len(recorded_missing)==2,'recorded_primary_suspended')
    # Only trusted installed runtime is imported; no public project is importable.
    sys.path.insert(0,str(runtime))
    module=importlib.import_module('isolated_workspace')
    require(Path(module.__file__).resolve()==(runtime/'isolated_workspace.py').resolve() and module.IMAGE==IMAGE,'runtime_identity')
    require(set(case['project_files'])==CASE_PATHS and all(isinstance(v,str) for v in case['project_files'].values()),'public_case_shape')
    with tempfile.TemporaryDirectory(prefix='retained-public-check-') as temp:
        directory=Path(temp)
        for name,text in case['project_files'].items():
            path=directory/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
        workspace=module.Workspace(directory,IMAGE)
        hidden=workspace.grade(case['family'],sources,clean=case['starting_correct'])
        public=workspace.test(sources)
    require(hidden==regrade['independent_hidden_grade'],'hidden_regrade')
    require(public.passed is regrade['independent_public_pass'],'public_regrade')
    require(regrade['saved_hidden_grade_matches'] is True and regrade['saved_public_pass_matches'] is True,'saved_regrade_consistency')
    require(hidden['all_pass'] is True and public.passed is True and regrade['sensitivity_whole_program_correct'] is True and witness['retained_all_pass'] is True,'retained_whole_program_pass')
    grade=dict(hidden,visible_pass=public.passed);grade['all_pass']=hidden['all_pass'] and public.passed
    alternate,missing=bounds(rows,case_ids,(key(selected),grade))
    expected=audit['written_rule_secondary_sensitivity']
    require(alternate==expected['sharp_bounds_cases'] and missing==sorted(expected['unresolved_cases'])==[other['case']],'alternate_bounds')
    require(expected['point_cases'] is None and expected['point_percentage_points'] is None,'alternate_remains_suspended')
    require(sha(capture)==unchanged and all(hashlib.sha256(p.read_bytes()).hexdigest()==before[p.name] for p in paths),'public_inputs_unchanged')
    return {'passed':True,'regraded_retained_programs':1,'written_rule_eligible':True,
            'public_pass':True,'hidden_passed':hidden['passed'],'hidden_total':hidden['total'],
            'recorded_primary_bounds_cases':recorded,'secondary_bounds_cases':alternate,
            'secondary_bounds_percentage_points':[100*x/12 for x in alternate],
            'remaining_missing_finals':len(missing),'primary_unchanged':True,'provider_access':'NOT_USED'}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--runtime-root',type=Path,default=Path(__file__).resolve().parents[1],help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    try:
        result=check(args.report.resolve(),args.runtime_root.resolve());status=0
    except CheckError as exc:
        result={'passed':False,'reason':str(exc)};status=1
    except (OSError,RuntimeError,subprocess.SubprocessError):
        result={'passed':False,'reason':'report_or_frozen_runtime_unavailable'};status=2
    except (ValueError,KeyError,TypeError,StopIteration):
        result={'passed':False,'reason':'invalid_public_report'};status=1
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return status

if __name__=='__main__':raise SystemExit(main())
