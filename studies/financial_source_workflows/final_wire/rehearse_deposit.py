"""Eight fresh term-deposit development-only offline mechanism rehearsals. Never sends model calls.

Run with ENGINEERING_FROZEN_ROOT pointing to the qualified historical transport
checkout and with pinned official SWE-agent installed from its external checkout.
Uses the shared Docker Workspace; no candidate code runs in this host process.
"""
from __future__ import annotations
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

FINAL_WIRE=Path(__file__).resolve().parent
HERE=FINAL_WIRE.parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(FINAL_WIRE))
sys.path.insert(0,str(HERE/'upstream'))
FROZEN_SHA='387b805acf508b57318900200417c91694791305dd3170b76b84fd449dd7d8d0'
AT=datetime(2026,12,3,8,tzinfo=timezone.utc)
OLD='withholding = (principal + gross_interest) * tax_rate'
GOOD='withholding = gross_interest * tax_rate'
PROVISIONAL=GOOD+' + 1.0'
PATH='finproj/core.py'
INPUTS={'principal':15000,'annual_rate':.073,'tax_rate':.17,'deposit_date':'2028-01-01','maturity_date':'2028-03-31'}


def policies(method):
    def patch(old,new):
        return {'action':'patch','edits':[{'path':PATH,'old':old,'new':new}]}
    def native(name,args):
        return {'name':name,'arguments':json.dumps(args)}
    scripts={
        'direct':[patch(OLD,GOOD)],
        'react':[{'action':'inspect','path':PATH},patch(OLD,GOOD),
                 {'action':'test'},{'action':'finish'}],
        'self_debugging':[patch(OLD,PROVISIONAL),patch(PROVISIONAL,GOOD)],
        'swe_agent_official':[native('run_tests',{}),
            native('str_replace_editor',{'command':'view','path':'/workspace/'+PATH}),
            native('str_replace_editor',{'command':'str_replace','path':'/workspace/'+PATH,
                                        'old_str':OLD,'new_str':GOOD}),native('submit',{})],
    }
    if method=='swe_agent_official':
        return scripts[method]
    from final_wire.action_contract import encode_action
    return [encode_action(action,method) for action in scripts[method]]


class ScriptedTransport:
    """HTTP-shaped deterministic envelopes over real Gateway; no I/O transport."""
    def __init__(self, ledger, canonical):
        self.ledger,self.canonical=ledger,canonical
        self.operations=[]
        self.replies=[]
        self.index=0
    def use(self, method):
        assert self.index==len(self.replies)
        self.replies=policies(method)
        self.method=method
        self.index=0
    def __call__(self,operation,body,timeout,cancelled):
        assert operation in {'count','generate'} and not cancelled()
        self.operations.append(operation)
        n=len(self.operations)
        if operation=='count':
            value={'object':'response.input_tokens','input_tokens':100}
        else:
            # Independent durable-intent read before the mocked generation.
            with sqlite3.connect(self.ledger/'gateway.sqlite3') as db:
                row=json.loads(db.execute('SELECT record FROM calls ORDER BY rowid DESC LIMIT 1').fetchone()[0])
            assert row['generation_dispatched'] and row['state']=='dispatched'
            from amendment.native_contract import response_format as native_format
            from final_wire.action_contract import response_format
            expected_format=native_format() if self.method=='swe_agent_official' else response_format(self.method)
            assert body['tools']==[] and body['text']=={'format':expected_format}
            assert body['max_output_tokens']==2304 and body['reasoning']=={'effort':'low'}
            reply=self.replies[self.index]
            self.index+=1
            value={'id':'resp_rehearsal_'+str(n),'model':body['model'],'status':'completed',
                   'service_tier':'default','tools':[],
                   'output':[{'type':'message','role':'assistant','status':'completed',
                              'content':[{'type':'output_text','text':json.dumps(reply)}]}],
                   'usage':{'input_tokens':100,'output_tokens':20,'total_tokens':120,
                            'input_tokens_details':{'cached_tokens':0},
                            'output_tokens_details':{'reasoning_tokens':5}}}
        return {'status':200,'request_id':'req_rehearsal_'+str(n),
                'raw':base64.b64encode(self.canonical(value)).decode(),
                'fault':None,'latency_seconds':0.01}


def read(path):
    return json.loads(path.read_text())


def economic(workspace,files):
    result=workspace.isolated({'files':{**workspace.protected,**files},'inputs':[INPUTS]},job='grade')
    return result['observations'][0]['output']


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=FINAL_WIRE/'deposit-mechanism-rehearsal.json')
    args=parser.parse_args(argv)
    frozen_root=os.environ.get('ENGINEERING_FROZEN_ROOT')
    if not frozen_root:
        parser.error('Set ENGINEERING_FROZEN_ROOT to the qualified frozen transport checkout')
    sys.path.insert(0,str(Path(frozen_root).resolve()))
    frozen=importlib.import_module('matched_v2.transport')
    from provider.gateway import Gateway, canonical, configs
    from runner import build_plan, run_assignment
    from isolated_workspace import Workspace, IMAGE, FLAGS
    import official_bridge
    qualification={'project_id':'proj_offline_rehearsal','standard_global':True,'unknown_premiums':[],
        'verified_utc':'2026-12-03T07:00:00+00:00','valid_until_utc':'2026-12-03T09:00:00+00:00',
        'evidence_kind':'offline_mock','models':{m:{'available':True,'access_http_status':200,
            'metadata':{'id':m,'object':'model'},'prices':c['prices']} for m,c in configs().items()}}
    plan=build_plan(final=True)
    rows=sorted(plan['development_assignments'],key=lambda row:(row['model'],row['method']))
    assert len(rows)==8 and {(r['model'],r['method']) for r in rows}=={(m,k) for m in configs() for k in ('direct','react','self_debugging','swe_agent_official')}
    # Independent contractual arithmetic: 90 actual days in leap-year quarter;
    # .073 / 365 == .0002 per day, so gross interest=15000*.0002*90=270.
    expected={'gross_interest':270.,'withholding_tax':45.9,'net_interest':224.1,'maturity_cash':15224.1}
    expected_cash=15224.1
    results=[]
    with tempfile.TemporaryDirectory(prefix='aq-offline-rehearsal-') as temporary:
        root=Path(temporary)
        ledger=root/'financial-source-workflows-v3'/'mock-ledger'
        transport=ScriptedTransport(ledger,canonical)
        gateway=Gateway(ledger,frozen=frozen,frozen_sha256=FROZEN_SHA,transport=transport,
                        qualification=qualification,clock=lambda:AT,mode='offline_mock',final=True)
        try:
            for assignment in rows:
                assert assignment['scope']=='development' and assignment['family']=='term_deposit_withholding'
                workspace=Workspace(assignment['project_dir'],IMAGE)
                baseline=workspace.snapshot()
                before=economic(workspace,baseline)
                prior_test=workspace.test(baseline)
                assert prior_test.passed is False
                assert not math.isclose(before['maturity_cash'],expected_cash,abs_tol=1e-8,rel_tol=1e-8)
                transport.use(assignment['method'])
                state=run_assignment(assignment,root/'records',gateway,Workspace,IMAGE,native_bridge=official_bridge,final=True)
                directory=root/'records'/'development'/assignment['assignment_id']
                assert state['status']=='completed' and state['final_available'] is True, state
                final_files=read(directory/'final_files.json')
                record=read(directory/'method_record.json')
                grade=read(directory/'grade.json')
                visible=read(directory/'final_visible_tests.json')
                events=read(directory/'workspace_tool_events.json') if (directory/'workspace_tool_events.json').exists() else []
                accounting=read(directory/'gateway_accounting.json')
                after=economic(workspace,final_files)
                assert visible['passed'] is True and grade['operational_only'] and grade['final_grade'] is None
                assert all(math.isclose(after[k],v,rel_tol=1e-8,abs_tol=1e-8) for k,v in expected.items()),after
                assert final_files[PATH]==baseline[PATH].replace(OLD,GOOD,1)
                assert all(final_files[p]==baseline[p] for p in baseline if p!=PATH)
                assert transport.index==len(transport.replies)==state['requests']==state['responses']
                assert accounting['all_costs_settled'] and accounting['held_nanousd']==0
                assert all(r['state']=='complete' for r in accounting['records'])
                method=assignment['method']
                if method=='direct':
                    path=[a['action'] for a in record['attempts']]
                    assert path==['patch'] and events==[]
                elif method=='react':
                    path=[a['action'] for a in record['attempts']]
                    assert path==['inspect','patch','test','finish']
                    assert record['attempts'][2]['observation_passed'] is True
                    assert [e['kind'] for e in events]==['inspect','test']
                elif method=='self_debugging':
                    path=[a['action'] for a in record['attempts']]
                    assert path==['patch','patch']
                    assert [a['observation_passed'] for a in record['attempts']]==[False,True]
                    assert record['attempts'][0]['files'][PATH]==baseline[PATH].replace(OLD,PROVISIONAL,1)
                    assert [e['kind'] for e in events]==['test','test']
                else:
                    path=[e['argv'][0] for e in record['backend_events']]
                    assert path==['run_tests','str_replace_editor','str_replace_editor','submit']
                    assert [e['kind'] for e in events]==['test','inspect','edit']
                    assert any(e['kind']=='edit' and e['changed'] for e in events)
                    assert 'FAIL' in record['trajectory'][0]['observation']
                    assert record['info']['exit_status']=='submitted'
                results.append({'model_label':assignment['model'],'method':method,
                    'scope':'offline_development_only','assignment_id':assignment['assignment_id'],
                    'scripted_policy_path':path,'scripted_response_count':transport.index,
                    'before_output':before,'expected_output':expected,'final_output':after,
                    'maturity_cash_error_before':before['maturity_cash']-expected_cash,
                    'maturity_cash_error_final':after['maturity_cash']-expected_cash,
                    'prior_test':{'passed':prior_test.passed,'text_sha256':hashlib.sha256(prior_test.text.encode()).hexdigest()},
                    'final_test':{'passed':visible['passed'],'text_sha256':hashlib.sha256(visible['text'].encode()).hexdigest()},
                    'self_debug_test_passes':[a['observation_passed'] for a in record['attempts']] if method=='self_debugging' else None,'state':{k:v for k,v in state.items() if k not in {'started_at','ended_at'}},
                    'tool_events':[{k:v for k,v in e.items() if k not in {'started_at','ended_at'}} for e in events],
                    'method_stop_reason':state.get('stop_reason'),
                    'provisional_output':economic(workspace,record['attempts'][0]['files']) if method=='self_debugging' else None,
                    'final_source_sha256':{name:hashlib.sha256(source.encode()).hexdigest() for name,source in final_files.items()},
                    'accounting_summary':{key:accounting[key] for key in ('all_costs_settled','held_nanousd','generation_requests','timed_generation_requests')}})
            assert len(transport.operations)==44 and transport.operations==['count','generate']*22
            totals=gateway.totals()
            assert totals['actual_paid_usd']==0 and totals['held_nanousd']==0
            assert totals['calls_reserved']==22
            receipt={'schema_version':1,'evidence_kind':'offline_scripted_mechanism_rehearsal',
                'warning':'Model names are labels only. All envelopes, token counts and latencies are deterministic mocks; no model-quality, provider-access, empirical cost or latency evidence.',
                'live_model_calls':0,'model_observations':0,'actual_paid_usd':0,
                'scored_assignments':0,'development_assignments':8,'mock_generation_envelopes':22,
                'mock_count_envelopes':22,'financial_units':'deposit currency at maturity; simple interest ACT/365F; withholding on interest only',
                'statement_inputs':INPUTS,'independent_expected':expected,
                'source_frozen_transport_sha256':FROZEN_SHA,'official_swe_agent_commit':official_bridge.UPSTREAM,
                'image':IMAGE,'container_flags':list(FLAGS),'mock_gateway_totals':totals,
                'rows':results,'source_hashes':{str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [Path(__file__),HERE/'isolated_workspace.py',HERE/'docker_worker.py',HERE/'runner/campaign.py',HERE/'provider/gateway.py',HERE/'upstream/official_bridge.py',HERE/'upstream/editor_worker.py',HERE/'amendment/native_contract.py',FINAL_WIRE/'action_contract.py']}}
            args.output.parent.mkdir(parents=True,exist_ok=True)
            args.output.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
        finally:
            gateway.close()
    print('PASS: 8 offline development arms; 22 mocked generations; all deposit statements repaired; zero live calls/spend')

if __name__=='__main__':
    main()
