"""Incomplete captures retain their missing answers, held funds and private tasks."""
import base64
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from matched_v2 import audit, cases, runner, stopped, transport


def config(sol=False):
    return dict(max_input_tokens=3584,max_output_tokens=2048,reasoning={"effort":"low"},prices=dict(
        ordinary_input_nanousd_per_token=2000 if sol else 100,cached_input_nanousd_per_token=100 if sol else 10,
        short_cache_write_nanousd_per_token=2500 if sol else 125,long_cache_write_nanousd_per_token=5000 if sol else 250,
        output_nanousd_per_token=10000 if sol else 500,input_count_nanousd_per_request=0))


class Provider:
    def __init__(self,fault=False):self.sequence=0;self.fault=fault
    def __call__(self,kind,body,seconds,cancelled):
        self.sequence+=1
        if kind=="count":value=dict(object="response.input_tokens",input_tokens=1107)
        else:
            if self.fault:raise TimeoutError("public-fixture-timeout")
            key,spec=next(iter(body["text"]["format"]["schema"]["properties"].items()))
            value=dict(id="resp_stopped"+str(self.sequence),model=body["model"],service_tier="default",status="completed",
                output=[dict(type="message",role="assistant",status="completed",content=[dict(type="output_text",text=json.dumps({key:spec["enum"][0]}))])],
                usage=dict(input_tokens=1107,output_tokens=145,total_tokens=1252,
                    input_tokens_details=dict(cached_tokens=0,cache_write_tokens=1104,
                        cache_write_tokens_details=dict(ttl_30m_tokens=1104,ttl_12h_tokens=0)),
                    output_tokens_details=dict(reasoning_tokens=126)))
        raw=transport.canonical(value)
        return dict(status=200,request_id="req_stopped"+str(self.sequence),fault=None,
                    raw=base64.b64encode(raw).decode(),latency_seconds=.01)


class SuccessorStoppedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.packets=dict(smoke=cases.smoke_packet(),evaluation=cases.make_packet(b'public-readback-fixture'.ljust(32,b'.')))
        self.models={"gpt-6-luna":config(),"gpt-6.2-sol":config(True)}
        self.manifest=dict(study_id="matched-financial-repair-v2",models=self.models,arms=list(runner.ARMS),
            repetitions=1,limits=dict(calls_per_arm=3,seconds_per_arm=120,request_seconds=30),
            phase_limits={"smoke":{m:24 for m in self.models},"evaluation":{m:432 for m in self.models}},
            prior_exposure_nanousd=404750,allocation_nanousd=20_000_000_000,
            packet_sha256={p:audit.digest(v) for p,v in self.packets.items()})
        at=datetime(2026,12,3,tzinfo=timezone.utc)
        (self.root/'launch.json').write_bytes(audit.canonical(dict(manifest_sha256=audit.digest(self.manifest),mode='scripted_mock',deadline_utc=(at+timedelta(hours=1)).isoformat(),project_sha256=sha256(b'proj_public_fixture').hexdigest())))
        self.kw=dict(project_id='proj_public_fixture',allocation_nanousd=20_000_000_000,prior_exposure_nanousd=404750,
            deadline_utc=(at+timedelta(hours=1)).isoformat(),manifest_sha256=audit.digest(self.manifest),
            price_receipt_sha256='b'*64,models=self.models,phase_limits=self.manifest['phase_limits'],clock=lambda:at)

    def capture(self,*,fault=False,store_row=True):
        p=Provider(fault);service=transport.make_mock_dispatch(self.root,p,**self.kw)
        self.addCleanup(service.close)
        phase='smoke';case,model,arm,rep=runner.assignment_order(self.packets[phase],self.manifest,phase)[0]
        sessions=self.root/phase/'sessions';sessions.mkdir(parents=True)
        marker=dict(case_id=case['id'],model=model,arm=arm,repetition=rep,phase=phase,
            session_id=runner.fingerprint([self.manifest['study_id'],phase,model,case['id'],arm,rep])[:32],manifest_sha256=audit.digest(self.manifest))
        (sessions/'000.opened.json').write_bytes(audit.canonical(marker))
        row=runner.run_arm(case,arm,rep,self.manifest,service,model=model,phase=phase,clock=lambda:0)
        if store_row:(sessions/'000.json').write_bytes(audit.canonical(row))
        return service,p,row

    def snapshot(self):
        return {str(p.relative_to(self.root)):sha256(p.read_bytes()).hexdigest() for p in self.root.rglob('*') if p.is_file()}

    def test_completed_prefix_authenticates_without_claiming_completed_study(self):
        service,p,row=self.capture();before=self.snapshot()
        report=stopped.inspect_stopped(self.root,self.packets,self.manifest)
        self.assertEqual(report['phases']['smoke']['authenticated_completed_answers'],1)
        self.assertEqual(report['phases']['smoke']['stored_terminal_sessions'],1)
        self.assertEqual(report['phases']['smoke']['missing_terminal_sessions'],15)
        self.assertEqual(report['phases']['evaluation']['authenticated_completed_answers'],0)
        self.assertEqual(report['phases']['evaluation']['financial_evidence_status'],'not_started')
        self.assertEqual(report['exposure']['settled_nanousd'],3*210800)
        self.assertEqual(report['exposure']['total_exposure_nanousd'],404750+3*210800)
        self.assertEqual(report['method_comparison'],'not_established_by_this_operational_inspection')
        self.assertEqual(before,self.snapshot());self.assertEqual(len(p.calls) if hasattr(p,'calls') else p.sequence,6)
        encoded=audit.canonical(report).decode()
        self.assertNotIn('program',encoded);self.assertNotIn('inputs',encoded)
        self.assertNotIn(str(self.root),encoded);self.assertNotIn('req_stopped',encoded)

    def test_orphan_operations_remain_unscored_with_priced_usage_separate(self):
        self.capture(store_row=False);before=self.snapshot()
        report=stopped.inspect_stopped(self.root,self.packets,self.manifest)
        smoke=report['phases']['smoke'];exposure=report['exposure']
        self.assertEqual(smoke['stored_terminal_sessions'],0)
        self.assertEqual(smoke['orphan_operations'],3)
        self.assertIsNone(smoke['authenticated_completed_answers'])
        self.assertEqual(smoke['financial_evidence_status'],'not_authenticated')
        self.assertEqual(exposure['phase_totals']['smoke']['priced_generation_records'],3)
        self.assertEqual(exposure['phase_totals']['smoke']['independently_priced_generation_nanousd'],3*210800)
        self.assertEqual(exposure['settled_nanousd'],3*210800)
        self.assertEqual(before,self.snapshot())

    def test_unknown_generation_holds_and_restart_readback_is_stable(self):
        self.capture(fault=True);before=self.snapshot()
        report=stopped.inspect_stopped(self.root,self.packets,self.manifest)
        self.assertEqual(report['phases']['smoke']['authenticated_completed_answers'],0)
        self.assertEqual(report['phases']['smoke']['stored_status_counts'],{'unknown':1})
        self.assertEqual(report['exposure']['settled_nanousd'],0)
        self.assertGreater(report['exposure']['held_nanousd'],0)
        self.assertEqual(report['exposure']['phase_totals']['smoke']['unknown_or_absent_generation_usage'],1)
        self.assertEqual(report,stopped.inspect_stopped(self.root,self.packets,self.manifest))
        self.assertEqual(before,self.snapshot())

    def test_malformed_or_tampered_record_never_publishes_financial_outcome(self):
        self.capture();path=self.root/'smoke/sessions/000.json'
        value=audit.read(path);value['final_edit']='invented';path.write_bytes(audit.canonical(value))
        report=stopped.inspect_stopped(self.root,self.packets,self.manifest)
        self.assertEqual(report['phases']['smoke']['financial_evidence_status'],'not_authenticated')
        self.assertIsNone(report['phases']['smoke']['repairs'])
        path.write_bytes(b'not-json')
        report=stopped.inspect_stopped(self.root,self.packets,self.manifest)
        self.assertEqual(report['phases']['smoke']['inventory_status'],'invalid_or_unreadable')

    def test_ledger_reserve_corruption_is_blocked_and_commitment_is_required(self):
        service,_,_=self.capture()
        service.db.execute('UPDATE operations SET reserved=reserved+1')
        report=stopped.inspect_stopped(self.root,self.packets,self.manifest)
        self.assertEqual(report['exposure']['status'],'invalid_or_unreadable')
        self.assertIsNone(report['exposure']['held_nanousd'])
        self.assertIsNone(report['phases']['smoke']['authenticated_completed_answers'])
        altered=deepcopy(self.packets);altered['evaluation'][0]['id']='changed-private-roster'
        with self.assertRaisesRegex(ValueError,'packet_commitment'):
            stopped.inspect_stopped(self.root,altered,self.manifest)


if __name__=='__main__':unittest.main()
