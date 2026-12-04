"""Offline mechanism demonstration with authored responses and isolated financial execution."""
import argparse
import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from comparison import ROOT, Workspace, action_contract, compact, identity, prompt, read, run_case
from studies.failed_proposal_feedback.provider.gateway import Gateway, configs
from studies.failed_proposal_feedback.provider.policy import MODELS,TARIFF_SHA256,TARIFF_VERIFIED_ON
from studies.failed_proposal_feedback.provider.audit import audit_gateway
from matched_v2 import transport


class ScriptedTransport:
    def __init__(self, correct):
        self.correct=correct
        self.requests=[]

    def __call__(self,op,body,timeout,cancelled):
        self.requests.append((op,body))
        n=len(self.requests)
        if op=='count':
            data={'object':'response.input_tokens','input_tokens':100}
        elif op=='generate':
            has_detail='\nPublic execution evidence:\n' in body['input'][0]['content']
            edit=self.correct if has_detail else {'action':'keep'}
            text=compact(action_contract.encode_action(edit,'direct'))
            data=dict(id='resp_mock_'+str(n),model=body['model'],status='completed',service_tier='default',tools=[],
                      output=[dict(type='message',role='assistant',status='completed',content=[dict(type='output_text',text=text)])],
                      usage=dict(input_tokens=100,output_tokens=20,total_tokens=120,input_tokens_details={'cached_tokens':0},
                                 output_tokens_details={'reasoning_tokens':5}))
        else:
            raise ValueError('unexpected rehearsal operation')
        return dict(status=200,request_id='req_mock_'+str(n),raw=base64.b64encode(compact(data).encode()).decode(),
                    fault=None,latency_seconds=.001)


def exercise(destination):
    from studies.failed_proposal_feedback.provider.policy import slot_id
    case=next(x for x in read(ROOT/'tasks/roster.json')['cases'] if x['case_id']=='dev01')
    correction=next(x for x in read(ROOT/'tasks/author-metadata.json') if x['case_id']==case['case_id'])
    edit={'action':'patch','edits':[{'path':correction['bug_path'],'old':correction['seeded_source'],'new':correction['author_correction']}]}
    clock=datetime(2026,12,3,10,tzinfo=timezone.utc)
    q=dict(project_id='proj_offline',standard_global=True,unknown_premiums=[],verified_utc=clock.isoformat(),
           valid_until_utc='2026-12-03T14:00:00+00:00',evidence_kind='offline_mock',
           tariff_sha256=TARIFF_SHA256,tariff_verified_on=TARIFF_VERIFIED_ON,
           models={m:dict(available=True,metadata={'id':m},access_http_status=200,prices=configs()[m]['prices']) for m in MODELS})
    script=ScriptedTransport(edit)
    gateway=Gateway(destination/'gateway',frozen=transport,contract=action_contract,transport=script,
                    qualification=q,registration_sha256='a'*64,clock=lambda:clock)
    try:
        def persist(state):
            directory=destination/state['scope']/state['case_id']
            directory.mkdir(parents=True,exist_ok=True)
            (directory/(state['model']+'.json')).write_text(json.dumps(state,indent=2)+'\n')
        state=run_case(case,MODELS[0],gateway,persist)
        gateway.finalize('stopped')  # One development pair only; a full roster cannot be claimed.
        totals=gateway.totals()
    finally:
        gateway.close()
    (destination/'closure.json').write_text(json.dumps(dict(status='stopped',registration='a'*64,
        ledger=totals,reason="scripted single-pair rehearsal",terminal_initials=1))+'\n')
    bill=audit_gateway(destination/'gateway/gateway.sqlite3',totals)
    attempts={a['phase']:a for a in state['attempts']}
    if not bill['passed'] or attempts['initial']['grade']['whole_correct'] is not False or attempts['masked']['grade']['whole_correct'] is not False or attempts['feedback']['grade']['whole_correct'] is not True:
        raise ValueError('scripted mechanism or accounting failed')
    first=attempts['initial']
    source=identity(first['files'])
    if not all(attempts[a]['input_source_sha256']==source for a in ('masked','feedback')):
        raise ValueError('paired starting source mismatch')
    requests={b['input'][0]['content'] for op,b in script.requests if op=='generate'}
    project=ROOT/'tasks'/case['path']
    masked=prompt(project,first['files'],'masked')
    detailed=prompt(project,first['files'],'feedback',state['gate']['public_evidence'])
    if not {masked,detailed}<=requests or detailed!=masked+'\nPublic execution evidence:\n'+compact(state['gate']['public_evidence']):
        raise ValueError('masked/detailed treatment changed')
    if any(':hidden:' in item for item in requests):
        raise ValueError('hidden cases in prompt')
    return dict(passed=True,evidence_kind='authored rehearsal',live_generations=0,
                initial_failed=True,paired_start_identical=True,feedback_delivered=True,masked_correct=False,feedback_correct=True,
                new_failed_checks=attempts['feedback']['newly_failed_checks'],raw_usage_replay=bill['passed'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save-fixture',type=Path)
    a=p.parse_args()
    if a.save_fixture:
        a.save_fixture.mkdir(exist_ok=False)
        print(json.dumps(exercise(a.save_fixture),indent=2))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(exercise(Path(tmp)),indent=2))
