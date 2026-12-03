"""Post-hoc exact-source standard-library feasibility; no model/provider access.

Proposed install: studies/financial_source_workflows/diagnostics/stdlib_feasibility.py
python3 studies/financial_source_workflows/diagnostics/stdlib_feasibility.py \
  --report reports/financial-source-workflows-v3 --output stdlib-feasibility.json
Historical code, source policy, eligibility, grades and primary remain unchanged.
"""
from __future__ import annotations
import argparse
import ast
import gzip
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import tempfile

REVISION='e4cf72c92f0df82b02788c86d8816b0e5a752682'
IMAGE='python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016'
EDITABLE={'finproj/__init__.py','finproj/core.py','finproj/conventions.py','finproj/models.py'}
CASE_PATHS=EDITABLE|{'README.md','case_spec.json','tests/test_examples.py','finproj/__main__.py'}
# Bound before execution to the four reviewed unchanged public programs, not to
# successful outcomes. Keys are canonical SHA256 of the entire editable mapping.
POLICIES={
 'c8d5f321407ae0857660090c2d42ace42f6d94f31ca7e60c6930247e5ecb2100':
   {'imports':{'json':{'load','dumps'},'sys':{'stdin'}},'attributes':{'load','dumps','stdin'},'main_guard':True},
 'e84c087ae8aa55fbf5fb614b89ad708974eb9d8ffa8f1e221a8ed15fba12f556':
   {'imports':{},'attributes':{'isoformat'},'main_guard':False},
 'ad3b8da06556d2dbabfbacb5f6525aa5818bff6fc20a7b667893934799d94c79':
   {'imports':{'decimal':{'ROUND_CEILING'}},'attributes':{'to_integral_value'},'main_guard':False},
 '32848db4f98e8867cbc0a16fc7b9652e6c09419fe7c75e4ea8664430959442cd':
   {'imports':{'numbers':{'Real'}},'attributes':{'isoformat'},'main_guard':False},
}
RUNTIME=('isolated_workspace.py','docker_worker.py','grading/economic_reference.py',
         'grading/hidden_cases.py','grading/grade_observations.py','analysis/aggregate.py','analysis/replay.py')

class DiagnosticRejected(ValueError):pass

def require(ok,reason):
    if not ok:raise DiagnosticRejected(reason)

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(value):return hashlib.sha256(canonical(value)).hexdigest()
def file_sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def admit(files,frozen):
    """Minimal additive static policy, gated first by an exact reviewed source hash."""
    require(isinstance(files,dict) and set(files)==EDITABLE and all(isinstance(v,str) for v in files.values()),'source_shape')
    require(sum(len(v.encode()) for v in files.values())<=40000,'source_size')
    fingerprint=sha(files);require(fingerprint in POLICIES,'unreviewed_source_hash')
    policy=POLICIES[fingerprint]
    imports={k:set(v) for k,v in frozen.IMPORTS.items()}
    for name,values in policy['imports'].items():imports.setdefault(name,set()).update(values)
    attributes=set(frozen.ATTRIBUTES)|policy['attributes']
    forbidden={'eval','exec','compile','open','input','getattr','setattr','delattr','globals','locals','vars','breakpoint','help','exit','quit'}
    cli_nodes=set()
    if policy['main_guard']:
        tree=ast.parse(files['finproj/__init__.py'])
        guards=[n for n in tree.body if isinstance(n,ast.If) and ast.dump(n.test,include_attributes=False)==ast.dump(ast.parse('__name__ == "__main__"',mode='eval').body,include_attributes=False)]
        require(len(guards)==1 and not guards[0].orelse,'exact_main_guard')
        cli_nodes={id(n) for n in ast.walk(guards[0])}
        cli_tree=tree
    else:cli_tree=None
    for path,source in files.items():
        tree=cli_tree if path=='finproj/__init__.py' and cli_tree is not None else ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                require(all(name.name in imports for name in node.names),'module_not_admitted')
                if any(name.name in {'json','sys'} for name in node.names):
                    require(path=='finproj/__init__.py' and id(node) in cli_nodes,'cli_import_outside_guard')
            elif isinstance(node,ast.ImportFrom):
                module=node.module or ''
                allowed=(node.level==1 and module in frozen.LOCAL and all(n.name!='*' and not n.name.startswith('_') for n in node.names)) if node.level else (module in imports and all(n.name in imports[module] for n in node.names))
                require(allowed,'import_not_admitted')
            elif isinstance(node,ast.Attribute):
                require(node.attr in attributes and isinstance(node.ctx,ast.Load),'attribute_not_admitted')
                if node.attr in {'load','dumps','stdin'}:
                    require(path=='finproj/__init__.py' and id(node) in cli_nodes,'cli_attribute_outside_guard')
            elif isinstance(node,ast.Name):
                require(node.id not in forbidden and (not node.id.startswith('__') or node.id in {'__all__','__name__'}),'name_not_admitted')
    return fingerprint,policy


def public_requests(project_files):
    spec=json.loads(project_files['case_spec.json']);api=spec['api']
    signature=None
    for source in project_files.values():
        try:tree=ast.parse(source)
        except SyntaxError:continue
        for node in tree.body:
            if isinstance(node,ast.FunctionDef) and node.name==api:signature=[n.arg for n in node.args.args]
    require(signature is not None,'public_api_signature')
    requests=[]
    tests=ast.parse(project_files['tests/test_examples.py'])
    for function in ast.walk(tests):
        if not isinstance(function,ast.FunctionDef) or not function.name.startswith('test_'):continue
        for node in ast.walk(function):
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id==api:
                values={name:ast.literal_eval(arg) for name,arg in zip(signature,node.args)}
                for keyword in node.keywords:
                    additions=ast.literal_eval(keyword.value) if keyword.arg is None else {keyword.arg:ast.literal_eval(keyword.value)}
                    require(isinstance(additions,dict) and not(set(values)&set(additions)),'public_keyword_shape')
                    values.update(additions)
                require(set(values)==set(signature),'public_call_shape')
                requests.append({'label':function.name,'inputs':values})
    for index,inputs in enumerate(spec.get('examples',[]),1):requests.append({'label':f'specification_example_{index}','inputs':inputs})
    if 'public_statement_check' in spec:requests.append({'label':'independent_public_statement','inputs':spec['public_statement_check']['inputs']})
    unique=[];seen=set()
    for item in requests:
        key=sha(item['inputs'])
        if key not in seen:unique.append(item);seen.add(key)
    require(0<len(unique)<=16,'public_example_count')
    return unique,spec


def compare(actual,expected):
    if not isinstance(actual,dict) or set(actual)!=set(expected):return list(expected)
    return [key for key,want in expected.items() if type(actual[key]) not in (int,float) or not math.isfinite(actual[key]) or abs(actual[key]-want)>1e-8+1e-8*abs(want)]


def run(report,runtime):
    inputs=[report/'capture.json.gz',report/'eligibility-audit.json']
    original_hashes={p.name:file_sha(p) for p in inputs}
    with gzip.open(inputs[0],'rt') as stream:capture=json.load(stream)
    require(capture['runtime_image']==IMAGE and set(capture['runtime_source_sha256'])==set(RUNTIME),'frozen_runtime_manifest')
    require(all(file_sha(runtime/name)==capture['runtime_source_sha256'][name] for name in RUNTIME),'frozen_runtime_hash')
    sys.path.insert(0,str(runtime));frozen=importlib.import_module('isolated_workspace')
    require(Path(frozen.__file__).resolve()==(runtime/'isolated_workspace.py').resolve() and frozen.IMAGE==IMAGE,'frozen_runtime_identity')
    sys.path.insert(0,str(runtime/'grading'))
    from hidden_cases import cases
    from grade_observations import grade_observations
    from economic_reference import reference
    selected=[row for row in capture['assignments'] if row['final_source_sha256'] in POLICIES]
    require(len(selected)==4 and len({row['final_source_sha256'] for row in selected})==4,'exact_reviewed_membership')
    output=[]
    with tempfile.TemporaryDirectory(prefix='stdlib-diagnostic-') as temporary:
        for row in sorted(selected,key=lambda r:r['final_source_sha256']):
            case=next(c for c in capture['case_manifest'] if c['case']==row['case']);files=row['final_sources']
            fingerprint,policy=admit(files,frozen);require(fingerprint==row['final_source_sha256'],'saved_source_hash')
            original_rejection=None
            try:frozen.validate(files)
            except frozen.SourceRejected as exc:original_rejection=str(exc)
            require(original_rejection is not None,'expected_historical_rejection')
            control_ok=False
            changed=dict(files);changed['finproj/core.py']+='\n# unreviewed diagnostic mutation\n'
            try:admit(changed,frozen)
            except DiagnosticRejected as exc:control_ok=str(exc)=='unreviewed_source_hash'
            require(control_ok,'source_gate_control')
            project=case['project_files'];require(set(project)==CASE_PATHS,'protected_case_shape')
            directory=Path(temporary)/fingerprint;directory.mkdir()
            for name,text in project.items():
                target=directory/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(text)
            workspace=frozen.Workspace(directory,IMAGE)
            baseline=workspace.grade(case['family'],workspace.snapshot(),clean=case['starting_correct'])
            baseline_public=workspace.test(workspace.snapshot())
            require(baseline['all_pass']==case['starting_correct'],'baseline_control_disagrees')
            protected={**workspace.protected,**files}
            public=workspace.isolated({'files':protected},job='test')
            probes=cases(case['family'])
            observations=workspace.isolated({'files':protected,'inputs':[x['kwargs'] for x in probes]},job='grade')['observations']
            require(len(observations)==len(probes),'held_out_count')
            hidden=grade_observations(case['family'],[dict(value,id=probe['id']) for value,probe in zip(observations,probes,strict=True)],is_clean_control=case['starting_correct'])
            examples,spec=public_requests(project)
            public_rows=workspace.isolated({'files':protected,'inputs':[x['inputs'] for x in examples]},job='grade')['observations']
            first=None;examples_out=[]
            for example,observed in zip(examples,public_rows,strict=True):
                expected=reference(case['family'],example['inputs']);actual=observed.get('output')
                mismatched=compare(actual,expected)
                detail={'label':example['label'],'inputs':example['inputs'],'expected':expected,'actual':actual,'error':observed.get('error'),'mismatched_fields':mismatched,'passed':not mismatched}
                examples_out.append(detail)
                if mismatched and first is None:first=detail
            statement=spec.get('public_statement_check');statement_pass=None
            if statement:
                found=next(x for x in examples_out if x['inputs']==statement['inputs'])
                actual=(found['actual'] or {}).get(statement['field'])
                statement_pass=type(actual) in (int,float) and abs(actual-statement['value'])<=1e-8+1e-8*abs(statement['value'])
            all_pass=public['passed'] and hidden['all_pass'] and all(x['passed'] for x in examples_out) and statement_pass is not False
            output.append({'case':case['case'],'model':row['model'],'method':row['method'],'family':case['family'],
                'starting_correct':case['starting_correct'],'source_sha256':fingerprint,
                'per_file_sha256':{p:hashlib.sha256(t.encode()).hexdigest() for p,t in files.items()},
                'unchanged_program':True,'original_policy_rejection':original_rejection,
                'additive_policy':{'imports':{k:sorted(v) for k,v in policy['imports'].items()},'attributes':sorted(policy['attributes']),
                   'main_guard_verified':policy['main_guard'],'dunder_names_unchanged':['__all__','__name__'],
                   'cli_guard_note':'JSON/stdin code must remain inside the exact main guard; registered package-import/API entry does not enter that branch.' if policy['main_guard'] else None},
                'controls':{'original_interface_still_rejects':True,'unreviewed_changed_hash_rejected':control_ok,
                    'baseline_hidden':baseline,'baseline_public_pass':baseline_public.passed},
                'protected_public_tests':public,'independent_public_statement_pass':statement_pass,
                'independent_public_examples':examples_out,'first_discrepant_public_example':first,
                'held_out_grade':hidden,'diagnostic_whole_program_pass':bool(all_pass),
                'historical_final_eligible':row['final_eligible'],'historical_final_all_pass':row['final_grade']['all_pass']})
    require(all(file_sha(p)==original_hashes[p.name] for p in inputs),'historical_inputs_changed')
    return {'schema':'exact-source-stdlib-feasibility-v1','scope':'OFFLINE POST-HOC FEASIBILITY ONLY; historical results and primary unchanged',
        'frozen_revision':REVISION,'provider_calls':0,'new_model_observations':0,'host_candidate_execution':False,
        'image':IMAGE,'docker_flags':list(frozen.FLAGS),'runtime_source_sha256':capture['runtime_source_sha256'],
        'input_sha256':original_hashes,'diagnostic_source_sha256':file_sha(Path(__file__)),
        'programs':output,'summary':{'reviewed_unchanged_programs':4,'admitted':4,'public_tests_pass':sum(r['protected_public_tests']['passed'] for r in output),
            'held_out_pass':sum(r['held_out_grade']['all_pass'] for r in output),'whole_program_pass':sum(r['diagnostic_whole_program_pass'] for r in output)},
        'limits':['Admission is exact-source-bound; this is not a general relaxation, new scored experiment or revised historical score.',
            'All candidate execution uses the frozen no-network non-root read-only Docker worker with no host mounts and sealed source archive; CPU/memory/time/output limits remain unchanged.',
            'Protected public tests and independent held-out reference/grader are unchanged. Passing these finite probes does not establish full-domain correctness or general agent quality.',
            'The benign main guard is checked statically and remains inactive under the registered package-import/API entry. No shell, network, filesystem, introspection or other dunder capability was added.']}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--runtime-root',type=Path,default=Path(__file__).resolve().parents[1],help=argparse.SUPPRESS)
    args=p.parse_args(argv)
    try:
        result=run(args.report.resolve(),args.runtime_root.resolve())
        args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
        print(json.dumps({'passed':True,'diagnostic_only':True,**result['summary']},sort_keys=True));return 0
    except DiagnosticRejected as exc:print(json.dumps({'passed':False,'reason':str(exc)}));return 1
    except Exception:print(json.dumps({'passed':False,'reason':'diagnostic_unavailable_or_failed'}));return 2

if __name__=='__main__':raise SystemExit(main())
