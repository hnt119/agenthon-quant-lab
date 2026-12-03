"""Only mocked transports and disposable ledgers; no candidate or model execution."""
import base64
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

from .gateway import Gateway,GatewayStop,check_access,configs,canonical,TARIFFS
from .policy import *
from .audit import audit_gateway

FROZEN_ROOT=os.environ.get('AQ_FROZEN_REPO')
if FROZEN_ROOT:
    sys.path.insert(0,FROZEN_ROOT)
    from matched_v2 import transport as frozen
    source=Path(FROZEN_ROOT)/'studies/financial_source_workflows/final_wire/action_contract.py'
    spec=importlib.util.spec_from_file_location('qualified_financial_action_contract',source)
    contract=importlib.util.module_from_spec(spec);spec.loader.exec_module(contract)
AT=datetime(2026,12,3,10,tzinfo=timezone.utc)


def qualification():
    return dict(project_id='proj_offline',standard_global=True,unknown_premiums=[],
        verified_utc=AT.isoformat(),valid_until_utc=(AT+timedelta(hours=4)).isoformat(),
        tariff_sha256=TARIFF_SHA256,tariff_verified_on=TARIFF_VERIFIED_ON,evidence_kind='offline_mock',
        models={m:dict(available=True,access_http_status=200,metadata={'id':m},prices=configs()[m]['prices']) for m in MODELS})


class Mock:
    def __init__(self,root,*,unknown=False,count=100,metadata_status=200,crash=False,incomplete=False):
        self.root=root;self.unknown=unknown;self.count=count;self.metadata_status=metadata_status;self.crash=crash;self.incomplete=incomplete
        self.operations=[];self.requests=[]
    def __call__(self,operation,body,timeout,cancelled):
        self.operations.append(operation);self.requests.append(body);n=len(self.operations)
        if operation=='access':
            raw=canonical(dict(id=body['model'],object='model'));status=self.metadata_status
        elif operation=='count':
            raw=canonical(dict(object='response.input_tokens',input_tokens=self.count));status=200
        else:
            with sqlite3.connect(Path(self.root)/'gateway.sqlite3') as db:
                record=json.loads(db.execute('SELECT record FROM calls ORDER BY rowid DESC LIMIT 1').fetchone()[0])
                assert record['generation_dispatched'] is True and record['state']=='dispatched'
            if self.crash:raise TimeoutError('uncertain')
            text=json.dumps(contract.encode_action({'action':'keep'},'direct'))
            usage=dict(input_tokens=self.count,output_tokens=20,total_tokens=self.count+20,
                input_tokens_details={'cached_tokens':0},output_tokens_details={'reasoning_tokens':5})
            raw=canonical(dict(id='resp_'+str(n),model=body['model'],status='incomplete' if self.incomplete else 'completed',service_tier='default',tools=[],
                output=[dict(type='message',role='assistant',status='completed',content=[dict(type='output_text',text=text)])],
                usage=None if self.unknown else usage));status=200
        return dict(status=status,request_id='req_'+str(n),raw=base64.b64encode(raw).decode(),
                    fault=None if status==200 else 'http_non_success',latency_seconds=.001)


@unittest.skipUnless(FROZEN_ROOT,'set AQ_FROZEN_REPO to qualified source checkout')
class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'gateway';self.g=None
    def tearDown(self):
        if self.g:self.g.close()
        self.tmp.cleanup()
    def make(self,**kwargs):
        self.transport=Mock(self.root,**kwargs)
        self.g=Gateway(self.root,frozen=frozen,contract=contract,transport=self.transport,
            qualification=qualification(),registration_sha256='a'*64,clock=lambda:AT)
        return self.g
    def call(self,model=MODELS[0],case='dev01',scope='development',phase='initial'):
        return self.g.call(model,slot_id(scope,case,model,phase),1,'Financial code repair task')
    def test_exact_registry_and_resource_maximum(self):
        self.assertEqual(len(SLOTS),84)
        self.assertEqual(sum(m==MODELS[0] for m,a in SLOTS),42)
        maximum=sum(MAX_INPUT*max(TARIFFS[m][:4])+MAX_OUTPUT*TARIFFS[m][4] for m,a in SLOTS)
        self.assertEqual(maximum,MAX_RESOURCE_RESERVATION_NANOUSD)
        self.assertEqual(PRIOR_EXPOSURE_NANOUSD+AVAILABLE_NANOUSD,20_000_000_000)
    def test_one_typed_call_known_cost_audit_and_no_replay(self):
        g=self.make();self.call()
        self.assertEqual(self.transport.requests[-1]['text'],{'format':contract.response_format('direct')})
        self.assertEqual(g.totals()['settled_nanousd'],100*100+20*500)
        result=audit_gateway(self.root/'gateway.sqlite3',g.totals())
        self.assertTrue(result['passed'],result['discrepancies'])
        with self.assertRaises(GatewayStop):self.call()
        self.assertEqual(self.transport.operations,['count','generate'])
    def test_two_independent_revisions_require_frozen_initial_attestation(self):
        g=self.make()
        with self.assertRaises(GatewayStop):self.call(phase='feedback')
        self.assertEqual(self.transport.operations,[])
        self.call()
        g.authorize_revisions(MODELS[0],'development','dev01',evidence_sha256='b'*64,initial_source_sha256='c'*64)
        self.call(phase='feedback');self.call(phase='masked')
        self.assertEqual(len(self.transport.operations),6)
        self.assertEqual(g.totals()['calls_reserved'],3)
        self.assertTrue(audit_gateway(self.root/'gateway.sqlite3')['passed'])
        with self.assertRaises(GatewayStop):g.authorize_revisions(MODELS[0],'development','dev01',evidence_sha256='b'*64,initial_source_sha256='c'*64)
    def test_unknown_usage_stays_held_and_blocks_every_other_slot(self):
        g=self.make(unknown=True)
        with self.assertRaises(GatewayStop):self.call()
        self.assertGreater(g.totals()['held_nanousd'],0)
        self.assertEqual(g.totals()['prior_historical_hold_nanousd'],20_669_950)
        with self.assertRaises(GatewayStop):self.call(case='dev02')
        self.assertEqual(self.transport.operations,['count','generate'])
    def test_count_cap_unsent_zero_hold_and_no_retry(self):
        g=self.make(count=MAX_INPUT+1)
        with self.assertRaises(GatewayStop) as caught:self.call()
        self.assertEqual(caught.exception.state,'unsent')
        self.assertEqual(caught.exception.failure_kind,'resource_cap')
        self.assertEqual(g.totals()['held_nanousd'],0)
        self.assertEqual(g.totals()['settled_nanousd'],0)
        self.assertEqual(self.transport.operations,['count'])
        self.assertTrue(audit_gateway(self.root/'gateway.sqlite3')['passed'])
    def test_uncertain_dispatch_persists_and_existing_campaign_never_reopens(self):
        g=self.make(crash=True)
        with self.assertRaises(GatewayStop):self.call()
        g.close();self.g=None
        with self.assertRaisesRegex(GatewayStop,'existing_campaign_no_resume'):self.make()
        self.g=None
    def test_terminal_campaign_cannot_continue(self):
        g=self.make();self.call();g.finalize('stopped')
        with self.assertRaises(GatewayStop):self.call(case='dev02')
        self.assertEqual(len(self.transport.operations),2)
    def test_deadline_and_registration_and_one_turn(self):
        g=self.make()
        with self.assertRaises(GatewayStop):g.call(MODELS[0],'unknown',1,'x')
        with self.assertRaises(GatewayStop):g.call(MODELS[0],slot_id('development','dev01',MODELS[0],'initial'),2,'x')
        g.clock=lambda:AT+timedelta(hours=4)
        with self.assertRaisesRegex(GatewayStop,'four_hour_deadline'):self.call()
        self.assertEqual(self.transport.operations,[])
    def test_full_initial_schedule_and_eligible_pair_finalize(self):
        g=self.make()
        with self.assertRaisesRegex(GatewayStop,'incomplete_registered_schedule'):g.finalize('complete')
        for scope,cases in CASES.items():
            for case in cases:
                for model in MODELS:self.call(model=model,case=case,scope=scope)
        g.authorize_revisions(MODELS[0],'development','dev01',evidence_sha256='b'*64,initial_source_sha256='c'*64)
        with self.assertRaisesRegex(GatewayStop,'incomplete_registered_schedule'):g.finalize('complete')
        self.call(phase='masked');self.call(phase='feedback')
        g.finalize('complete')
        audit=audit_gateway(self.root/'gateway.sqlite3',g.totals())
        self.assertTrue(audit['passed'],audit['discrepancies'])
        self.assertEqual(audit['lifecycle'],'complete')
        self.assertEqual(g.totals()['calls_reserved'],30)

    def test_scored_settled_invalid_response_can_close_but_development_cannot(self):
        g=self.make(incomplete=True)
        with self.assertRaises(GatewayStop) as caught:self.call(case='p01',scope='scored')
        self.assertEqual(caught.exception.state,'invalid_response')
        self.assertEqual(g.totals()['held_nanousd'],0)
        self.transport.incomplete=False
        for scope,cases in CASES.items():
            for case in cases:
                for model in MODELS:
                    if (scope,case,model)==('scored','p01',MODELS[0]):continue
                    self.call(model=model,case=case,scope=scope)
        g.finalize('complete')
        self.assertTrue(audit_gateway(self.root/'gateway.sqlite3')['passed'])

    def test_development_settled_invalid_response_blocks_complete(self):
        g=self.make(incomplete=True)
        with self.assertRaises(GatewayStop):self.call()
        self.transport.incomplete=False
        for scope,cases in CASES.items():
            for case in cases:
                for model in MODELS:
                    if (scope,case,model)==('development','dev01',MODELS[0]):continue
                    self.call(model=model,case=case,scope=scope)
        with self.assertRaisesRegex(GatewayStop,'incomplete_registered_schedule'):g.finalize('complete')

    def test_free_access_helper_no_vault_or_generation(self):
        mock=Mock(self.root)
        q=check_access(frozen=frozen,project_id='proj_offline',
            tariff_path=Path(FROZEN_ROOT)/'experiments/matched-financial-repair-v2/tariff.json',
            transport=mock,clock=lambda:AT)
        self.assertEqual(mock.operations,['access','access'])
        self.assertFalse(self.root.exists())
        self.assertEqual(q['evidence_kind'],'offline_mock')
        self.assertEqual(set(q['models']),set(MODELS))
        mock=Mock(self.root,metadata_status=401)
        with self.assertRaisesRegex(GatewayStop,'model_metadata_access_failed'):
            check_access(frozen=frozen,project_id='proj_offline',
                tariff_path=Path(FROZEN_ROOT)/'experiments/matched-financial-repair-v2/tariff.json',transport=mock,clock=lambda:AT)
        self.assertFalse(self.root.exists())
        self.assertEqual(mock.operations,['access'])


if __name__=='__main__':unittest.main()
