"""Offline real transport-parser/typed-contract integration; no inference/network."""
import base64
from datetime import datetime, timezone
import importlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

from studies.authored_failure_feedback.gateway import Gateway, GatewayStop, canonical, check_access, configs
from studies.authored_failure_feedback.policy import *
from studies.authored_failure_feedback.pricing import receipt_from_saved
from studies.authored_failure_feedback.audit import audit_gateway, audit_closed
from studies.authored_failure_feedback.test_pricing import html_fixture, JS_FIXTURE

REPO=os.environ.get('AQ_CONTRAST_REPO')
if REPO:
    sys.path[:0]=[REPO,str(Path(REPO)/'studies/financial_source_workflows')]
    frozen=importlib.import_module('matched_v2.transport')
    contract=importlib.import_module('studies.financial_source_workflows.final_wire.action_contract')
AT=datetime(2026,12,4,2,tzinfo=timezone.utc)


def tariff():return receipt_from_saved(html_fixture(),JS_FIXTURE,verified_at=AT)


def qualification(t):
    return dict(project_id='proj_mock',standard_global=True,unknown_premiums=[],
        verified_utc=AT.isoformat(),valid_until_utc=t['expires_at'],
        fresh_tariff_receipt_sha256=__import__('hashlib').sha256(canonical(t)).hexdigest(),
        evidence_kind='offline_mock',models={MODEL:dict(available=True,access_http_status=200,
            metadata={'id':MODEL},prices=configs()[MODEL]['prices'])})


def base():return dict(passed=True,total_exposure_nanousd=PRIOR_EXPOSURE_NANOUSD,
    historical_hold_nanousd=PRIOR_HISTORICAL_HOLD_NANOUSD,unaccounted_local_live_ledgers=0,
    project_identity_verified=True,inventory_sha256='e'*64)


class MockTransport:
    def __init__(self,root,*,status=200,unknown=False,count=100):
        self.root=root;self.status=status;self.unknown=unknown;self.count=count
        self.operations=[];self.requests=[]
    def __call__(self,op,body,timeout,cancelled):
        self.operations.append(op);self.requests.append(body);n=len(self.operations)
        if op=='access':
            value={'id':MODEL,'object':'model'};status=self.status
        elif op=='count':
            value={'object':'response.input_tokens','input_tokens':self.count};status=200
        else:
            with sqlite3.connect(self.root/'gateway.sqlite3') as db:
                r=json.loads(db.execute('SELECT record FROM calls ORDER BY rowid DESC LIMIT 1').fetchone()[0])
                assert r['state']=='dispatched' and r['generation_dispatched']
            value=dict(id='resp_mock'+str(n),model=MODEL,status='completed',service_tier='default',tools=[],
                output=[dict(type='message',role='assistant',status='completed',content=[dict(type='output_text',text='{"step":{"action":"keep"}}')])],
                usage=None if self.unknown else dict(input_tokens=self.count,output_tokens=20,total_tokens=self.count+20,
                    input_tokens_details={'cached_tokens':0},output_tokens_details={'reasoning_tokens':5}))
            status=200
        return dict(status=status,request_id='req_mock'+str(n),raw=base64.b64encode(canonical(value)).decode(),
            fault=None if status==200 else 'http_non_success',latency_seconds=.01)


@unittest.skipUnless(REPO,'set AQ_CONTRAST_REPO to actual qualified repo')
class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.vault=Path(self.tmp.name)/STUDY_ID
        self.root=self.vault/'gateway';self.g=None
    def tearDown(self):
        if self.g:self.g.close()
        self.tmp.cleanup()
    def make(self,**kwargs):
        self.transport=MockTransport(self.root,**kwargs);self.t=tariff()
        self.g=Gateway(self.root,frozen=frozen,contract=contract,transport=self.transport,
            qualification=qualification(self.t),registration_sha256='a'*64,
            fresh_tariff_receipt=self.t,base_receipt=base(),clock=lambda:AT)
        return self.g
    def call(self,scope='scored',case='a01',phase='notice'):
        return self.g.call(MODEL,slot_id(scope,case,MODEL,phase),1,'mock financial source proposal')
    def test_registry_and_exact_worst_case(self):
        self.assertEqual(len(SLOTS),76)
        self.assertEqual(len({c for s,c,p in SLOTS.values() if s=='scored'}),36)
        self.assertEqual(MAX_RESOURCE_RESERVATION_NANOUSD,76*(6656*250+2304*500))
        self.assertEqual(PRIOR_EXPOSURE_NANOUSD+MAX_RESOURCE_RESERVATION_NANOUSD,2_036_598_450)
    def test_real_parser_contract_mock_one_slot_no_retry(self):
        g=self.make();self.call()
        self.assertEqual(self.transport.requests[-1]['text'],{'format':contract.response_format('direct')})
        self.assertEqual(g.totals()['settled_nanousd'],20_000)
        self.assertTrue(audit_gateway(self.root/'gateway.sqlite3')['passed'])
        with self.assertRaises(GatewayStop):self.call()
        with self.assertRaises(GatewayStop):g.call('gpt-6.2-sol','anything',1,'x')
        self.assertEqual(self.transport.operations,['count','generate'])
    def test_unknown_reservation_survives_no_resume(self):
        g=self.make(unknown=True)
        with self.assertRaises(GatewayStop):self.call()
        self.assertGreater(g.totals()['held_nanousd'],0)
        with self.assertRaises(GatewayStop):self.call(phase='execution')
        g.close();self.g=None
        with self.assertRaisesRegex(GatewayStop,'existing_campaign_no_resume'):self.make()
        self.g=None
    def test_free_count_cap_zero_current_hold(self):
        g=self.make(count=6657)
        with self.assertRaises(GatewayStop) as e:self.call()
        self.assertEqual(e.exception.state,'unsent');self.assertEqual(g.totals()['held_nanousd'],0)
        self.assertEqual(self.transport.operations,['count'])
    def test_all76_known_original_usage_close_and_audit(self):
        g=self.make()
        for (model,assignment),_ in SLOTS.items():g.call(model,assignment,1,'mock source')
        g.finalize('complete')
        (self.vault/'closure.json').write_text(json.dumps(dict(status='complete',registration='a'*64,ledger=g.totals())))
        (self.vault/'preflight').mkdir()
        (self.vault/'preflight/receipt.json').write_text(json.dumps(self.t))
        report=audit_closed(self.vault)
        self.assertTrue(report['passed'],report['discrepancies'])
        self.assertEqual(report['totals']['raw_usage_recomputed'],76)
        self.assertEqual(report['totals']['settled_nanousd'],1_520_000)
        self.assertEqual(report['timing']['generation_observations'],76)
        self.assertNotIn('rows',report)
    def test_metadata401_no_paid_directory_or_secret(self):
        mock=MockTransport(self.root,status=401)
        with self.assertRaisesRegex(GatewayStop,'http_401'):
            check_access(frozen=frozen,project_id='proj_mock',fresh_tariff_receipt=tariff(),transport=mock,clock=lambda:AT)
        self.assertFalse(self.root.exists());self.assertEqual(mock.operations,['access'])
    def test_other_spending_guard_stops_before_count(self):
        g=self.make()
        def changed():raise ValueError('local_spending_inventory_changed')
        g.risk_guard=changed
        with self.assertRaises(ValueError):self.call()
        self.assertEqual(self.transport.operations,[])
    def test_hard_resource_ceiling_and_old_hold_once(self):
        g=self.make();self.call()
        g.db.execute('UPDATE calls SET settled=?',(MAX_RESOURCE_RESERVATION_NANOUSD-1,))
        with self.assertRaisesRegex(GatewayStop,'aggregate_budget'):self.call(phase='execution')
        self.assertEqual(g.totals()['prior_historical_hold_nanousd'],20_669_950)
        self.assertEqual(g.totals()['prior_nanousd'],1_822_582_450)
