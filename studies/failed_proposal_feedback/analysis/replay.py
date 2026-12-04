"""Independent public replay/export of failed-proposal feedback. No dispatch.

capture reads original private answers in SQLite mode=ro; publishes only parsed
financial actions/source and input-output traces. replay needs no private records.
"""
from __future__ import annotations
import argparse
import base64
import copy
import hashlib
import importlib
import json
import math
from pathlib import Path
import sqlite3
import sys
import tempfile
sys.dont_write_bytecode=True
try:from .summaries import MODELS,ARMS,regressions,summarize
except ImportError:from summaries import MODELS,ARMS,regressions,summarize
try:from .secondary_counts import counts as secondary_counts
except ImportError:from secondary_counts import counts as secondary_counts

ANALYTIC_CORE_SHA256='8935fc38d7c0e29e58df622e383ab9676d36ad3a41c06fe017905d7ddd38f6e8'
ID='failed-proposal-feedback-v1'
PHASES=('initial','masked','feedback')
EDITABLE={'finproj/__init__.py','finproj/core.py','finproj/conventions.py','finproj/models.py'}
PUBLIC_FILES=EDITABLE|{'README.md','case_spec.json','finproj/__main__.py','tests/test_examples.py'}
IMAGE='python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016'

class ReplayError(ValueError):pass

def require(ok,code):
    if not ok:raise ReplayError(code)

def compact(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def identity(v):return hashlib.sha256(compact(v).encode()).hexdigest()
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def unique(pairs):
    out={}
    for k,v in pairs:
        require(k not in out,'duplicate_json_key');out[k]=v
    return out

def parse(text):return json.loads(text,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ReplayError('nonfinite_json')))

def slot(scope,case,model,phase):return hashlib.sha256('|'.join((ID,scope,case,model,phase)).encode()).hexdigest()[:20]


def apply_action(action,before):
    require(isinstance(action,dict),'invalid_action')
    files=dict(before);kind=action.get('action')
    if kind=='keep':require(set(action)=={'action'},'invalid_action')
    elif kind=='patch':
        require(set(action)=={'action','edits'} and isinstance(action['edits'],list) and action['edits'],'invalid_action')
        for edit in action['edits']:
            require(isinstance(edit,dict) and set(edit)=={'path','old','new'},'invalid_action')
            path,old,new=(edit[k] for k in ('path','old','new'))
            require(isinstance(path,str) and path in EDITABLE and isinstance(old,str) and old and isinstance(new,str),'invalid_action')
            require(files[path].count(old)==1,'inapplicable_edit');files[path]=files[path].replace(old,new,1)
    elif kind=='replace':
        require(set(action)=={'action','files'} and isinstance(action['files'],dict) and action['files'],'invalid_action')
        require(set(action['files'])<=EDITABLE and all(isinstance(v,str) for v in action['files'].values()),'invalid_action')
        files.update(action['files'])
    else:raise ReplayError('invalid_action')
    require(set(files)==EDITABLE and sum(len(v) for v in files.values())<=40000,'inapplicable_edit')
    return files


def decode_answer(raw):
    require(isinstance(raw,str) and len(raw)<=24000,'invalid_action')
    try:
        outer=parse(raw);require(isinstance(outer,dict) and set(outer)=={'step'},'invalid_action')
        action=outer['step'];require(isinstance(action,dict),'invalid_action')
        if action.get('action')=='replace':
            require(set(action)=={'action','files'} and isinstance(action['files'],list) and 1<=len(action['files'])<=4,'invalid_action')
            mapping={}
            for item in action['files']:
                require(isinstance(item,dict) and set(item)=={'path','source'} and isinstance(item['path'],str) and item['path'] not in mapping,'invalid_action')
                mapping[item['path']]=item['source']
            action={'action':'replace','files':mapping}
        # Shape and source validation are independently repeated when applying.
        return action
    except (ValueError,TypeError,KeyError,RecursionError):raise ReplayError('invalid_action') from None


def finite(x):
    try:return type(x) in (float,int) and math.isfinite(x)
    except OverflowError:return False


def packet(grade):
    return [dict(probe=r['id'],inputs=r['inputs'],field=f,observed=r['observed'][f],expected=r['expected'][f])
        for r in grade.get('rows',[]) if r['group']=='public' for f in r['errors']][:2]


class Runtime:
    def __init__(self,study):
        self.study=Path(study).resolve();self.repo=self.study.parents[1]
        self.original=self.repo/'studies/financial_source_workflows'
        sys.path[:0]=[str(self.repo),str(self.original)]
        self.comp=importlib.import_module('studies.failed_proposal_feedback.comparison')
        require(Path(self.comp.__file__).resolve()==self.study/'comparison.py','runtime_identity')
        self.workspace=self.comp.Workspace;self.validate=self.comp.validate;self.rejected=self.comp.SourceRejected
        require(self.comp.Workspace.__module__=='isolated_workspace','workspace_identity')
        self.contract=self.comp.action_contract
        self.grade_module=importlib.import_module('studies.failed_proposal_feedback.tasks.task_grade')
        self.roster=read(self.study/'tasks/roster.json')['cases']
        require(len(self.roster)==14 and sum(c['scope']=='scored' for c in self.roster)==12,'registered_roster')
        self.roster=sorted(self.roster,key=lambda c:(c['scope']!='development',c['case_id']))
        self.cases=[]
        for case in self.roster:
            require(case['scope'] in ('development','scored') and Path(case['path']).parts==(case['scope'],case['case_id']),'task_path')
            project=self.study/'tasks'/case['path']
            files={name:(project/name).read_text() for name in sorted(PUBLIC_FILES)}
            refs=[]
            for group in ('public','hidden'):
                for probe in self.grade_module.probes(case['case_id'],group=group):
                    want=self.grade_module.expected(case['case_id'],probe['kwargs'])
                    require(want and all(finite(x) for x in want.values()),'trusted_reference')
                    refs.append({'group':group,'id':probe['id'],'inputs':probe['kwargs'],'expected':want})
            self.cases.append(dict(case,project_files=files,reference_rows=refs))
    def fingerprint(self):
        files={}
        for name in ('comparison.py','protocol.json','tasks/task_grade.py','tasks/probe-data.json','tasks/roster.json','provider/policy.py','provider/gateway.py'):
            files['study/'+name]=digest(self.study/name)
        for name in ('isolated_workspace.py','docker_worker.py','methods/adapters.py','final_wire/action_contract.py'):
            files['original/'+name]=digest(self.original/name)
        return files
    def assess(self,case,files):
        try:self.validate(files)
        except self.rejected:return {'status':'source_interface_rejected','eligible':False,'whole_correct':None}
        with tempfile.TemporaryDirectory(prefix='paired-public-evaluation-') as temp:
            directory=Path(temp)
            for name,text in case['project_files'].items():
                path=directory/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
            workspace=self.workspace(directory,IMAGE)
            bundle={**workspace.protected,**files}
            suite=workspace.isolated({'files':bundle},job='test')['passed'];rows=[]
            for group in ('public','hidden'):
                refs=[r for r in case['reference_rows'] if r['group']==group]
                require(2<=len(refs)<=16,'reference_roster')
                observed=workspace.isolated({'files':bundle,'inputs':[r['inputs'] for r in refs]},job='grade')['observations']
                require(len(observed)==len(refs),'observation_roster')
                for ref,result in zip(refs,observed,strict=True):
                    actual=result.get('output');want=ref['expected']
                    valid=isinstance(actual,dict) and set(actual)==set(want) and all(finite(x) for x in actual.values())
                    errors=[k for k in sorted(want) if not math.isclose(actual[k],want[k],abs_tol=1e-8,rel_tol=1e-8)] if valid else []
                    rows.append(dict(ref,observed=actual if valid else None,valid=valid,errors=errors,passed=valid and not errors))
            public=[r for r in rows if r['group']=='public'];evaluable=all(r['valid'] for r in rows)
            return {'status':'graded' if evaluable else 'execution_or_shape_failure','protected_passed':suite,
                'eligible':all(r['valid'] for r in public) and any(r['errors'] for r in public),'rows':rows,
                'whole_correct':bool(suite and all(r['passed'] for r in rows)) if evaluable else None}
    def request(self,case,before,phase,evidence=None):
        prompt=self.comp.prompt(self.study/'tasks'/case['path'],before,phase,evidence)
        return dict(model=None,instructions='Follow the supplied financial code repair workflow.',
            input=[{'role':'user','content':prompt}],text={'format':self.contract.response_format('direct')},
            reasoning={'effort':'low'},max_output_tokens=2304,store=False,stream=False,tools=[],
            parallel_tool_calls=False,service_tier='default')



PUBLIC_RUNTIME_PATHS=('isolated_workspace.py','docker_worker.py','methods/adapters.py')


def pending_status(study):
    """Small pre-run declaration; never opens oracle/probe pack or a private vault."""
    study=Path(study);roster=read(study/'tasks/roster.json')['cases']
    reg=study/'registration.json'
    return {'schema':'failed-proposal-status/v1','study_id':ID,'data_kind':'not_run',
        'empirical_status':'NOT_RUN','basis':'No capture supplied; pre-run declaration, not a live-state inspection.',
        'model_generation_requests':0,'measurement_claim':False,'outcome_counts':None,'paired_outcomes':None,
        'scheduled_initials':{scope:2*sum(c['scope']==scope for c in roster) for scope in ('development','scored')},
        'registered_primary':{'status':'NOT_RUN','point':None,'bounds':None},
        'registration_sha256':digest(reg) if reg.exists() else None,'analytic_core_sha256':ANALYTIC_CORE_SHA256,
        'privacy':'No task inputs, candidate sources, probe keys, expected values, oracle code or provider data.'}


def publicize(runtime,result):
    """Release only closed evaluated reference rows, never unused task fixtures."""
    result['public_runtime_sha256']={n:digest(runtime.original/n) for n in PUBLIC_RUNTIME_PATHS}
    result['analytic_core_sha256']=ANALYTIC_CORE_SHA256
    reg=runtime.study/'registration.json'
    result['registration_manifest']={'files':read(reg)['files']} if reg.exists() and result['registration_verified'] else None
    result['custodial_capture_attestation']={
        'trusted_oracle_checked':True,'oracle_sha256':digest(runtime.study/'tasks/task_grade.py'),
        'fixture_sha256':digest(runtime.study/'tasks/probe-data.json'),
        'request_and_feedback_checks_passed':not result['audit_issues']}
    for case in result['cases']:
        members=[p for p in result['pairs'] if p['case_id']==case['case_id']]
        phases=[phase for p in members for phase in p['phases'].values()]
        has_source=any(p.get('files') is not None for p in phases)
        has_numeric=any((p.get('grade') or {}).get('rows') for p in phases)
        case['task_file_sha256']={name:hashlib.sha256(text.encode()).hexdigest() for name,text in case['project_files'].items()}
        case['reference_rows_sha256']=identity(case['reference_rows']) if has_numeric else None
        case['reference_disclosure']='evaluated_closed_observations' if has_numeric else 'NOT_EVALUATED'
        if not has_numeric:case['reference_rows']=None
        if not has_source:case['project_files']=None
    return result


class PublicRuntime:
    """Public replay runtime: no comparison/oracle/hidden fixture imports."""
    def __init__(self,study):
        self.study=Path(study).resolve();self.repo=self.study.parents[1]
        self.original=self.repo/'studies/financial_source_workflows'
        sys.path.insert(0,str(self.original))
        module=importlib.import_module('isolated_workspace')
        require(Path(module.__file__).resolve()==self.original/'isolated_workspace.py' and module.IMAGE==IMAGE,'public_workspace_identity')
        self.workspace=module.Workspace;self.validate=module.validate;self.rejected=module.SourceRejected
    def public_fingerprint(self):return {n:digest(self.original/n) for n in PUBLIC_RUNTIME_PATHS}
    def assess(self,case,files):return Runtime.assess(self,case,files)


def public_base(runtime):
    pairs=[]
    for case in runtime.cases:
        for model in MODELS:
            pairs.append({'scope':case['scope'],'case_id':case['case_id'],'family':case['family'],'model':model,
                'phases':{p:{'status':'not_run','answer_available':False,'generation_dispatched':False,'action':None,'files':None,'grade':None,'input_source_sha256':None} for p in PHASES}})
    return {'schema':'failed-proposal-public-replay/v1','study_id':ID,'data_kind':'not_run','measurement_claim':False,
            'source_fingerprint':runtime.fingerprint(),'image':IMAGE,'cases':copy.deepcopy(runtime.cases),'pairs':pairs,
            'generation_count':0,'closed_complete':False,'registration_verified':False,'audit_issues':[],
            'privacy':'No provider identifiers, SQL slot identities, raw replies, raw requests, prompts, credentials or reasoning transcripts. Actions/source and numeric observations are sanitized public evidence.'}


def answer(record):
    raw=base64.b64decode(record['raw_response_base64'],validate=True)
    require(hashlib.sha256(raw).hexdigest()==record['raw_response_sha256'],'raw_response_hash')
    body=parse(raw)
    require(body.get('status')=='completed' and body.get('model')==record['model'],'provider_completion')
    messages=[x for x in body['output'] if x.get('type')=='message']
    require(len(messages)==1 and messages[0].get('role')=='assistant' and messages[0].get('status')=='completed','provider_message')
    content=messages[0]['content']
    require(isinstance(content,list) and len(content)==1 and content[0].get('type')=='output_text' and isinstance(content[0].get('text'),str) and content[0]['text'],'provider_text')
    return content[0]['text']


def saved_grade(grade):
    # Runtime references use `inputs`; comparison.py's saved rows have that same
    # shape except public reference helper metadata is not otherwise introduced.
    return grade


def capture(runtime,vault,*,allow_mock=False):
    root=Path(vault);closure=read(root/'closure.json')
    require(closure['status'] in ('complete','stopped'),'campaign_not_closed')
    db=sqlite3.connect((root/'gateway/gateway.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
    try:
        db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
        header=parse(db.execute('SELECT identity FROM header WHERE singleton=1').fetchone()[0])
        sql=db.execute('SELECT rowid,model,assignment,turn,state,request,record FROM calls ORDER BY rowid').fetchall()
        authorizations={(m,s,c):parse(e) for m,s,c,e in db.execute('SELECT model,scope,case_id,evidence FROM eligibility')}
    finally:db.close()
    require(header.get('schema')=='failed-proposal-provider/v1','ledger_schema')
    fixture=header.get('mode')=='offline_mock'
    require(not fixture or allow_mock,'mock_override_required')
    result=public_base(runtime);result['data_kind']='offline_mock_fixture' if fixture else 'saved_measurements'
    reg=runtime.study/'registration.json'
    verified=reg.exists() and digest(reg)==closure['registration']==header.get('registration_sha256')
    require(verified or (fixture and allow_mock),'registration_binding')
    if verified:
        for name,pin in read(reg)['files'].items():require(digest(runtime.repo/name)==pin,'registered_source_changed')
    result['registration_verified']=verified;result['registration_sha256']=closure['registration']
    result['closed_complete']=closure['status']=='complete';result['closure_status']=closure['status']
    result['measurement_claim']=not fixture and any(parse(r[6]).get('generation_dispatched') for r in sql)
    registry={(m,slot(c['scope'],c['case_id'],m,p)):(c['scope'],c['case_id'],m,p) for c in runtime.cases for m in MODELS for p in PHASES}
    indexed={};issues=[]
    def issue(code,pair=None,phase=None):
        issues.append(dict(code=code,**({'scope':pair['scope'],'case_id':pair['case_id'],'model':pair['model']} if pair else {}),**({'phase':phase} if phase else {})))
    for order,m,s,t,state,request,blob in sql:
        require((m,s) in registry and t==1,'unregistered_or_repeated_slot')
        coordinate=registry[m,s];require(coordinate not in indexed,'duplicate_slot')
        record=parse(blob);require((record.get('model'),record.get('assignment'),record.get('turn'),record.get('state'))==(m,s,t,state),'ledger_record_identity')
        indexed[coordinate]=(order,request,record)
    result['generation_count']=sum(bool(parse(r[6]).get('generation_dispatched')) for r in sql)
    ledger_records=[parse(r[6]) for r in sql]
    if closure['ledger']['calls_reserved']!=len(sql):issue('closure_call_inventory')
    if closure['ledger']['settled_nanousd']!=sum(r.get('settled_nanousd') or 0 for r in ledger_records):issue('closure_settlement_inventory')
    if closure['ledger']['held_nanousd']!=sum(r['reserved_nanousd'] for r in ledger_records if r.get('settled_nanousd') is None):issue('closure_hold_inventory')
    for pair in result['pairs']:
        case=next(c for c in result['cases'] if c['case_id']==pair['case_id']);initial={k:v for k,v in case['project_files'].items() if k in EDITABLE}
        saved_path=root/pair['scope']/pair['case_id']/(pair['model']+'.json')
        saved=read(saved_path) if saved_path.exists() else None
        before_initial=None;feedback=None
        for phase in PHASES:
            coordinate=(pair['scope'],pair['case_id'],pair['model'],phase)
            entry=indexed.get(coordinate);out=pair['phases'][phase]
            eligible=(pair['phases']['initial'].get('grade') or {}).get('eligible') is True
            if phase!='initial' and not eligible:
                out['status']='not_requested_initial_not_eligible' if pair['phases']['initial']['answer_available'] else 'not_run_initial_unknown'
            elif phase!='initial':out['status']='missing_invited_revision'
            before=initial if phase=='initial' else before_initial
            if entry is None:continue
            order,request_blob,record=entry
            out.update(status=record['state'],generation_dispatched=record.get('generation_dispatched') is True)
            if phase!='initial' and not eligible:issue('revision_without_eligible_initial',pair,phase)
            if before is None:issue('missing_revision_seed',pair,phase);continue
            out['input_source_sha256']=identity(before)
            request=parse(request_blob);wanted=runtime.request(case,before,phase,feedback if phase=='feedback' else None);wanted['model']=pair['model']
            if request!=wanted:issue('raw_request_or_prompt_mismatch',pair,phase)
            if hashlib.sha256(bytes(request_blob) if not isinstance(request_blob,str) else request_blob.encode()).hexdigest()!=record.get('request_sha256'):issue('request_digest_mismatch',pair,phase)
            if phase!='initial':
                gate=authorizations.get((pair['model'],pair['scope'],pair['case_id']))
                if gate is None or gate.get('evidence_sha256')!=identity(feedback) or gate.get('initial_source_sha256')!=identity(before):issue('authorization_seed_or_feedback_mismatch',pair,phase)
                initial_entry=indexed[(pair['scope'],pair['case_id'],pair['model'],'initial')][2]
                if gate and gate.get('initial_response_sha256')!=initial_entry.get('raw_response_sha256'):issue('authorization_initial_response_mismatch',pair,phase)
            if record['state']!='complete':
                out['status']='provider_uncertain' if record.get('settled_nanousd') is None and out['generation_dispatched'] else record['state'];continue
            raw=answer(record);out['answer_available']=True
            if record.get('answer')!=raw:issue('normalized_answer_vs_original_response',pair,phase)
            action=None;after=None
            try:
                action=decode_answer(raw);after=apply_action(action,before);status=action['action']
            except ReplayError as exc:
                status=str(exc)
                if status=='invalid_action':action=None
            out.update(status=status,action=action,files=after,grade=runtime.assess(case,after) if after is not None else {'status':status,'eligible':False,'whole_correct':None})
            if saved:
                matches=[a for a in saved['attempts'] if a['phase']==phase]
                if len(matches)!=1:issue('saved_attempt_missing_or_duplicate',pair,phase)
                else:
                    stored=matches[0]
                    if stored['raw']!=raw or stored['files']!=after or stored['grade']!=out['grade']:issue('saved_answer_source_or_grade_mismatch',pair,phase)
                    if stored['input_source_sha256']!=identity(before) or stored['prompt_sha256']!=identity(wanted['input'][0]['content']):issue('saved_prompt_or_seed_mismatch',pair,phase)
            if phase=='initial':
                before_initial=after
                if out['grade'].get('eligible'):
                    feedback=packet(out['grade']);pair['public_evidence']=feedback
                    if saved and saved.get('gate')!={'public_evidence':feedback,'input_source_sha256':identity(after)}:issue('saved_gate_mismatch',pair)
            else:
                out['newly_failed_checks']=regressions(pair['phases']['initial'],out)
                if saved and matches and matches[0].get('newly_failed_checks')!=out['newly_failed_checks']:issue('saved_regression_mismatch',pair,phase)
        if before_initial is not None:
            expected=['masked','feedback']
            if (int(pair['case_id'][-2:])+MODELS.index(pair['model']))%2:expected.reverse()
            actual=sorted((p for p in ARMS if (pair['scope'],pair['case_id'],pair['model'],p) in indexed),key=lambda p:indexed[(pair['scope'],pair['case_id'],pair['model'],p)][0])
            if actual!=expected[:len(actual)]:issue('counterbalanced_order_mismatch',pair)
            pair['revision_order']=actual
    result['audit_issues']=issues
    result['summary']=summarize(result['pairs'],generation_count=result['generation_count'],closed_complete=result['closed_complete'],audit_passed=not issues)
    result['secondary_counts']=secondary_counts(result['pairs'],result['generation_count'])
    return publicize(runtime,result)


def replay(runtime,projection):
    require(projection['schema']=='failed-proposal-public-replay/v1' and projection['image']==IMAGE,'public_schema')
    require(digest(Path(sys.modules[summarize.__module__].__file__))==projection['analytic_core_sha256']==ANALYTIC_CORE_SHA256,'frozen_analytic_core_changed')
    require(projection['generation_count']==sum(p.get('generation_dispatched') is True for row in projection['pairs'] for p in row['phases'].values()),'public_generation_inventory')
    require(projection['public_runtime_sha256']==runtime.public_fingerprint(),'public_runtime_changed')
    cases=projection['cases']
    require(len(cases)==14 and {(c['scope'],c['case_id']) for c in cases}=={('development','dev01'),('development','dev02')}|{('scored','p%02d'%i) for i in range(1,13)},'public_case_roster')
    require(projection['custodial_capture_attestation']['trusted_oracle_checked'] is True,'oracle_capture_attestation')
    registered=(projection.get('registration_manifest') or {}).get('files',{})
    if projection['registration_verified']:
        require(projection['custodial_capture_attestation']['oracle_sha256']==registered['studies/failed_proposal_feedback/tasks/task_grade.py'],'registered_oracle_commitment')
        require(projection['custodial_capture_attestation']['fixture_sha256']==registered['studies/failed_proposal_feedback/tasks/probe-data.json'],'registered_fixture_commitment')
    for case in cases:
        if case['project_files'] is not None:
            require(set(case['project_files'])==PUBLIC_FILES,'public_project_shape')
            require({n:hashlib.sha256(t.encode()).hexdigest() for n,t in case['project_files'].items()}==case['task_file_sha256'],'public_task_hash')
            if projection['registration_verified']:
                require(all(registered['studies/failed_proposal_feedback/tasks/'+case['path']+'/'+n]==value for n,value in case['task_file_sha256'].items()),'registered_task_commitment')
        if case['reference_rows'] is not None:
            require(identity(case['reference_rows'])==case['reference_rows_sha256'],'public_reference_commitment')
            require(all(set(r)=={'group','id','inputs','expected'} and r['group'] in ('public','hidden') and isinstance(r['inputs'],dict) and isinstance(r['expected'],dict) and r['expected'] and all(finite(v) for v in r['expected'].values()) for r in case['reference_rows']),'public_reference_shape')
    expected={(c['scope'],c['case_id'],m) for c in cases for m in MODELS}
    require(len(projection['pairs'])==len(expected) and {(r['scope'],r['case_id'],r['model']) for r in projection['pairs']}==expected,'public_roster')
    mismatches=[];evaluated=0
    for pair in projection['pairs']:
        case=next(c for c in cases if c['case_id']==pair['case_id']);initial={k:v for k,v in (case['project_files'] or {}).items() if k in EDITABLE}
        seed=None
        for phase in PHASES:
            out=pair['phases'][phase];before=initial if phase=='initial' else seed
            if not out['answer_available']:continue
            if out['action'] is None:
                require(out['files'] is None and out['grade']['whole_correct'] is None,'invalid_answer_misrepresented');continue
            try:after=apply_action(out['action'],before);grade=runtime.assess(case,after);evaluated+=1
            except ReplayError as exc:after=None;grade={'status':str(exc),'eligible':False,'whole_correct':None}
            if after!=out['files'] or grade!=out['grade']:mismatches.append({'scope':pair['scope'],'case_id':pair['case_id'],'model':pair['model'],'phase':phase,'code':'source_or_grade_mismatch'})
            if phase=='initial':
                seed=after
                if grade.get('eligible') and packet(grade)!=pair.get('public_evidence'):mismatches.append({'code':'evidence_packet_mismatch'})
            elif regressions(pair['phases']['initial'],dict(out,grade=grade))!=out.get('newly_failed_checks'):mismatches.append({'code':'regression_mismatch'})
    summary=summarize(projection['pairs'],generation_count=projection['generation_count'],closed_complete=projection['closed_complete'],audit_passed=not projection['audit_issues'])
    require(summary==projection['summary'],'public_summary_mismatch')
    require(secondary_counts(projection['pairs'],projection['generation_count'])==projection['secondary_counts'],'secondary_count_mismatch')
    return {'schema':'failed-proposal-independent-public-replay/v1','passed':not mismatches and not projection['audit_issues'],
        'data_kind':projection['data_kind'],'candidate_evaluations':evaluated,'model_generation_requests':projection['generation_count'],
        'provider_access':'NOT_USED','private_ledger_access':'NOT_USED','mismatches':mismatches,
        'summary':summary,'secondary_counts':projection['secondary_counts'],'limit':'Private prompt/raw-syntax checks and frozen oracle derivation are attested by custodial capture against registered hashes. Public replay reruns sanitized source against disclosed closed reference rows; it does not independently derive embargoed oracle formulas.'}


def markdown(projection):
    summary=projection['summary'];out=['# Failed-proposal feedback replay','',
        '**OFFLINE MOCK FIXTURE — NOT MODEL MEASUREMENTS**' if projection['data_kind']=='offline_mock_fixture' else ('**NOT_RUN — no generated model results**' if projection['generation_count']==0 else 'Saved model measurements; numerical replay is separate from original provider capture.'),'',
        '| Scope | Model | Initial answers / scheduled | Eligible failed initials | Masked correct | Feedback correct |','|---|---|---:|---:|---:|---:|']
    for scope,data in summary['scopes'].items():
        for model,row in data['models'].items():
            show=lambda x:'NOT_RUN' if x is None else str(x)
            out.append('| '+' | '.join([scope,model,f"{row['observed_initial_answers']}/{row['scheduled_initials']}",show(row['eligible_failed_initials']),show(row['arms']['masked']['whole_correct']),show(row['arms']['feedback']['whole_correct'])])+' |')
    primary=summary['registered_primary'];out+=['',f"Registered pooled scored contrast: {primary['status']}. Bounds describe eligible pairs only; an incomplete initial roster has no completed-experiment estimate.",'','## Worked example']
    eligible=[p for p in projection['pairs'] if p['scope']=='scored' and (p['phases']['initial'].get('grade') or {}).get('eligible') is True]
    if not eligible:out+=['','No eligible scored pair was observed; no example is invented.']
    else:
        first=sorted(eligible,key=lambda r:(r['case_id'],MODELS.index(r['model'])))[0]
        out+=['',f"First eligible scored pair in frozen order: {first['case_id']}, {first['model']}.",'','| Public field | Observed | Expected |','|---|---:|---:|']
        for e in first['public_evidence']:out.append(f"| {e['field']} | {e['observed']} | {e['expected']} |")
        for arm in ARMS:
            phase=first['phases'][arm];action=phase['action'] or {};paths=list(action.get('files',{})) if action.get('action')=='replace' else [e['path'] for e in action.get('edits',[])]
            out+=['',f"{arm}: action {action.get('action','missing')}; changed paths {', '.join(sorted(set(paths))) or 'none'}. Whole-correct: {(phase.get('grade') or {}).get('whole_correct')}. Newly failed checks: {phase.get('newly_failed_checks')}."]
    out+=['','Raw replies, reasoning, provider identifiers and private prompts are excluded. All candidate execution occurs in the frozen isolated worker. Passing finite fixtures does not establish general correctness.']
    return '\n'.join(out)+'\n'


def save(path,value):
    Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n')

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--study-root',type=Path,default=Path(__file__).resolve().parents[1])
    sub=p.add_subparsers(dest='command',required=True)
    for name in ('capture','not-run','replay'):
        c=sub.add_parser(name);c.add_argument('--output',type=Path,required=True)
        if name=='capture':c.add_argument('--vault',type=Path,required=True);c.add_argument('--allow-offline-fixture',action='store_true')
        if name=='replay':c.add_argument('--projection',type=Path,required=True)
    a=p.parse_args(argv)
    try:
        if a.command=='not-run':
            result=pending_status(a.study_root)
        elif a.command=='capture':
            runtime=Runtime(a.study_root);projection=capture(runtime,a.vault,allow_mock=a.allow_offline_fixture)
            if projection['data_kind']=='offline_mock_fixture':
                # Never ship new-task answer keys in a full mock artifact.
                result=replay(PublicRuntime(a.study_root),projection)
                result['qualification_only']=True
            elif projection['generation_count']==0:
                result=pending_status(a.study_root);result['basis']='Closed capture independently contains zero dispatched generations.'
            else:result=projection
        else:
            projection=read(a.projection)
            if projection.get('schema')=='failed-proposal-status/v1':
                require(projection['data_kind']=='not_run' and projection['model_generation_requests']==0 and projection['outcome_counts'] is None and projection['paired_outcomes'] is None,'pending_status')
                result=dict(projection,passed=True)
            else:result=replay(PublicRuntime(a.study_root),projection)
        save(a.output,result)
        if 'pairs' in result:a.output.with_suffix('.md').write_text(markdown(result))
        print(json.dumps({'passed':result.get('passed',not result.get('audit_issues')),'data_kind':result['data_kind'],
                         'generation_requests':result.get('generation_count',result.get('model_generation_requests'))},sort_keys=True))
        return 0 if result.get('passed',not result.get('audit_issues')) else 1
    except Exception:print('{"passed":false,"reason":"replay_failed_or_runtime_unavailable"}');return 2

if __name__=='__main__':raise SystemExit(main())
