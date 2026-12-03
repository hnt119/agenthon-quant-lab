"""Synthetic records test read-only reconciliation of a cache-write stop."""
import base64
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from scripts import check_matched_stopped_receipt as check


class StoppedReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.campaign = self.folder/"synthetic-campaign"
        self.campaign.mkdir()
        here = check.ROOT/"experiments"/check.STUDY
        self.manifest = check.read(here/"manifest.json")
        self.manifest_hash = check.digest((here/"manifest.json").read_bytes())
        self.prices = check.read(here/"prices.json")
        self.reserve = 500*250+256*500
        self.public = self.folder/"public.json"
        self.write(self.public, dict(report_kind="stopped_campaign",study_id=check.STUDY,
            manifest_sha256=self.manifest_hash,mode="live",primary_benefit_supported=False,
            arms={a:dict(completed=0,assigned=48,repairs=0) for a in check.ARMS},
            exposure=dict(settled_nanousd=0,held_nanousd=self.reserve)))
        sessions = self.campaign/"sessions"
        sessions.mkdir()
        self.dispatch = self.campaign/"provider-dispatch"
        self.op = self.dispatch/"operations"/"synthetic"
        self.op.mkdir(parents=True)
        req = dict(model="gpt-6-luna",max_output_tokens=256,service_tier="default",tools=[],
            text=dict(format=dict(schema=dict(properties=dict(stage=dict(enum=["NOOP"]))))))
        self.write(self.op/"request.json",req)
        self.request_hash=check.digest((self.op/"request.json").read_bytes())
        self.response=dict(id="resp_synthetic",model="gpt-6-luna",status="completed",service_tier="default",
            output=[dict(type="message",role="assistant",status="completed",content=[dict(type="output_text",text='{"stage":"NOOP"}')])],
            usage=dict(input_tokens=500,output_tokens=20,total_tokens=520,
                input_tokens_details=dict(cached_tokens=0,cache_write_tokens=450,
                    cache_write_tokens_details=dict(ttl_30m_tokens=450,ttl_12h_tokens=0)),
                output_tokens_details=dict(reasoning_tokens=10)))
        self.raw=check.canonical(self.response)
        (self.op/"response.bin").write_bytes(self.raw)
        self.write(self.op/"transport.json",dict(status=200,fault=None,request_id="req_synthetic",
            raw=base64.b64encode(self.raw).decode(),latency_seconds=.2))
        self.write(self.op/"intent.json",dict(request_sha256=self.request_hash))
        self.write(self.op/"unknown.json",dict(status="unknown",raw_response_sha256=check.digest(self.raw),
            request_sha256=self.request_hash,usage=None,reserved_nanousd=self.reserve,settled_nanousd=None))
        self.write(self.op/"count.json",dict(object="response.input_tokens",input_tokens=500))
        self.write(self.op/"count-transport.json",dict(status=200,fault=None,latency_seconds=.1,
            raw=base64.b64encode((self.op/"count.json").read_bytes()).decode()))
        self.write(self.campaign/"launch.json",dict(manifest_sha256=self.manifest_hash,mode="live"))
        self.write(self.campaign/"model-access.json",dict(matched_manifest_sha256=self.manifest_hash,status="passed",
            method="GET",request_attempts=1,model_calls=0,http_status=200,model="gpt-6-luna"))
        self.write(sessions/"000.json",dict(arm="direct",status="unknown",stop_dispatch=True,
            final_action=None,final_edit=None,elapsed_seconds=.5,
            stage_delivery=dict(status="not_reached"),execution_delivery=dict(status="not_reached"),
            turns=[dict(status="unknown",request=req,request_sha256=self.request_hash,operation_id="synthetic-op"),
                   dict(status="not_run",request=None),dict(status="not_run",request=None)]))
        public=check.read(self.public)
        public["records_sha256"]=check.digest(check.canonical([check.read(sessions/"000.json")]))
        self.write(self.public,public)
        db=sqlite3.connect(self.dispatch/"reservations.sqlite")
        db.execute("CREATE TABLE calls (id,model,reserved,counted_input,settled,status)")
        db.execute("CREATE TABLE operations (id,sequence,request_sha,state)")
        db.execute("INSERT INTO calls VALUES (?,?,?,?,?,?)",("synthetic-op","gpt-6-luna",self.reserve,500,None,"reserved"))
        db.execute("INSERT INTO operations VALUES (?,?,?,?)",("synthetic-op",0,self.request_hash,"unknown"))
        db.commit();db.close()

    @staticmethod
    def write(path,value):
        path.write_bytes(check.canonical(value))

    def capture(self):
        return check.capture(self.campaign,self.public)

    def test_capture_prices_disjoint_usage_and_preserves_every_input_byte(self):
        before={str(p):p.read_bytes() for p in self.folder.rglob('*') if p.is_file()}
        report=self.capture()
        self.assertEqual(report['cost']['independently_priced_recorded_usage_nanousd'],71250)
        self.assertEqual(report['cost']['original_held_nanousd'],253000)
        self.assertIsNone(report['cost']['invoice_usd'])
        self.assertEqual(report['counts']['scored_final_answers'],0)
        self.assertEqual(before,{str(p):p.read_bytes() for p in self.folder.rglob('*') if p.is_file()})
        self.assertEqual(check.verify_public(report,self.public)['status'],'passed')
        self.assertNotIn('req_synthetic',json.dumps(report))

    def test_public_verifier_rejects_changes_to_cost_invoice_and_usage(self):
        original=self.capture()
        for key,value in [('original_held_nanousd',0),('independently_priced_recorded_usage_nanousd',1),('invoice_usd',0)]:
            report=deepcopy(original);report['cost'][key]=value
            with self.assertRaises(ValueError):check.verify_public(report,self.public)
        report=deepcopy(original);report['usage']['ordinary_input_tokens']=500
        with self.assertRaises(ValueError):check.verify_public(report,self.public)

    def test_public_binding_rejects_changed_report_bytes(self):
        report=self.capture()
        with self.public.open('ab') as f:f.write(b' ')
        with self.assertRaisesRegex(ValueError,'supplement_identity'):check.verify_public(report,self.public)

    def test_overlapping_and_unknown_token_buckets_rejected(self):
        usage=deepcopy(self.response['usage'])
        usage['input_tokens_details']['cached_tokens']=100
        with self.assertRaisesRegex(ValueError,'disjoint_tokens'):check.price_usage(usage,self.prices)
        usage=deepcopy(self.response['usage']);usage['input_tokens_details']['unexpected']=1
        with self.assertRaisesRegex(ValueError,'usage_components'):check.price_usage(usage,self.prices)

    def test_unknown_usage_and_latency_fields_rejected(self):
        for section in (None, 'output_tokens_details'):
            usage=deepcopy(self.response['usage'])
            target=usage if section is None else usage[section]
            target['unknown_paid_component']=1
            with self.assertRaisesRegex(ValueError,'usage'):check.price_usage(usage,self.prices)
        report=self.capture();report['observed_latency_seconds']['extra']=0
        with self.assertRaisesRegex(ValueError,'latency'):check.verify_public(report,self.public)

    def test_long_and_short_write_tokens_use_separate_frozen_rates(self):
        usage=deepcopy(self.response['usage'])
        usage['input_tokens_details']['cache_write_tokens_details']=dict(ttl_30m_tokens=400,ttl_12h_tokens=50)
        _,amount=check.price_usage(usage,self.prices)
        self.assertEqual(amount,77500)

    def test_raw_transport_mutation_rejected(self):
        with (self.op/'response.bin').open('ab') as f:f.write(b' ')
        with self.assertRaisesRegex(ValueError,'response_transport'):self.capture()

    def test_second_attempt_and_fake_final_answer_rejected(self):
        (self.op.parent/'second').mkdir()
        with self.assertRaisesRegex(ValueError,'single_attempt'):self.capture()
        (self.op.parent/'second').rmdir()
        p=self.campaign/'sessions/000.json';session=check.read(p);session['final_action']='KEEP';self.write(p,session)
        with self.assertRaisesRegex(ValueError,'public_session_commitment'):self.capture()

    def test_paid_tool_extra_rejected(self):
        self.response['tools']=[dict(type='web_search')]
        raw=check.canonical(self.response);(self.op/'response.bin').write_bytes(raw)
        transport=check.read(self.op/'transport.json');transport['raw']=base64.b64encode(raw).decode()
        self.write(self.op/'transport.json',transport)
        with self.assertRaisesRegex(ValueError,'stop_cause'):self.capture()


if __name__ == '__main__':
    unittest.main()
