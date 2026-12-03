"""Independent successor audit: mixed cache writes, treatment joins and regrading."""
import base64
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from matched_v2 import audit, analysis, cases, reference, runner, transport


def config(sol=False):
    return dict(max_input_tokens=3584,max_output_tokens=2048,reasoning={"effort":"low"},prices=dict(
        ordinary_input_nanousd_per_token=2000 if sol else 100,cached_input_nanousd_per_token=100 if sol else 10,
        short_cache_write_nanousd_per_token=2500 if sol else 125,long_cache_write_nanousd_per_token=5000 if sol else 250,
        output_nanousd_per_token=10000 if sol else 500,input_count_nanousd_per_request=0))


def usage():
    return dict(input_tokens=1107,output_tokens=145,total_tokens=1252,
        input_tokens_details=dict(cached_tokens=100,cache_write_tokens=900,
            cache_write_tokens_details=dict(ttl_30m_tokens=500,ttl_12h_tokens=400)),
        output_tokens_details=dict(reasoning_tokens=126))


def envelope(model,answer,serial):
    import json
    return dict(id="resp_audit"+str(serial),model=model,status="completed",service_tier="default",tools=[],
        output=[dict(type="message",role="assistant",status="completed",content=[dict(type="output_text",text=json.dumps(answer))])],usage=usage())


class Provider:
    def __init__(self,incomplete=False,unknown=False):self.serial=0;self.incomplete=incomplete;self.unknown=unknown
    def __call__(self,kind,body,seconds,cancelled):
        self.serial+=1
        if kind=="count":value=dict(object="response.input_tokens",input_tokens=1107)
        else:
            key,rule=next(iter(body["text"]["format"]["schema"]["properties"].items()))
            value=envelope(body["model"],{key:rule["enum"][0]},self.serial)
            if self.incomplete:value["status"]="incomplete"
            if self.unknown:value["usage"]["input_tokens_details"]["new_charge"]=3
        raw=transport.canonical(value)
        return dict(status=200,request_id="req_audit"+str(self.serial),fault=None,
                    raw=base64.b64encode(raw).decode(),latency_seconds=.01)


class SuccessorAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.packet=cases.smoke_packet()
        self.manifest=dict(study_id="matched-financial-repair-v2",models={"gpt-6-luna":config(),"gpt-6.2-sol":config(True)},
            arms=list(audit.ARMS),repetitions=1,limits=dict(calls_per_arm=3,seconds_per_arm=120,request_seconds=30),
            analysis=dict(primary_model="gpt-6-luna",draws=100,seed=61427))
        self.now=datetime(2026,12,3,tzinfo=timezone.utc)
    def capture(self,provider=None,all_arms=False):
        service=transport.make_mock_dispatch(self.root,provider or Provider(),project_id="proj_public_development",
            allocation_nanousd=20_000_000_000,prior_exposure_nanousd=404750,
            deadline_utc=(self.now+timedelta(hours=1)).isoformat(),manifest_sha256=audit.digest(self.manifest),
            price_receipt_sha256="b"*64,models=self.manifest["models"],
            phase_limits={"smoke":{m:24 for m in self.manifest["models"]},"evaluation":{m:432 for m in self.manifest["models"]}},
            clock=lambda:self.now)
        self.addCleanup(service.close)
        self.service=service
        schedule=runner.assignment_order(self.packet,self.manifest,"smoke")
        rows=[]
        for case,model,arm,rep in schedule if all_arms else schedule[:1]:
            rows.append(runner.run_arm(case,arm,rep,self.manifest,service,model=model,phase="smoke",clock=lambda:0))
            if rows[-1]["stop_dispatch"]:break
        return rows
    def test_recorded_failure_shape_and_mixed_buckets_independent_price(self):
        body=envelope("gpt-6-luna",{"stage":"NOOP"},1)
        _,u,cost=audit.billed(audit.canonical(body),200,"gpt-6-luna",config(),1107)
        self.assertEqual(cost,107*100+100*10+500*125+400*250+145*500)
        self.assertEqual(u["reasoning_tokens"],126)
        body["usage"]["input_tokens_details"]=dict(cached_tokens=0,cache_write_tokens=1104,
            cache_write_tokens_details=dict(ttl_30m_tokens=1104,ttl_12h_tokens=0))
        self.assertEqual(audit.billed(audit.canonical(body),200,"gpt-6-luna",config(),1107)[2],210800)
    def test_full_smoke_authenticates_and_public_regrades_every_answer(self):
        rows=self.capture(all_arms=True)
        result=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        self.assertTrue(result["authenticated_records"])
        self.assertEqual(result["shared_operations"],48)
        self.assertEqual(result["held_nanousd"],0)
        public=analysis.score(self.packet,rows,self.manifest,audit_result=result,phase="smoke")
        self.assertEqual(len(public["methods"]),8)
        self.assertEqual(len(public["assignments"]),16)
        self.assertEqual(analysis.verify_public(public)["status"],"passed")
        import json
        self.assertEqual(analysis.verify_public(json.loads(audit.canonical(public)))["status"],"passed")
        encoded=audit.canonical(public).decode()
        self.assertNotIn("req_audit",encoded)
        self.assertNotIn(str(self.root),encoded)
    def test_treatment_mutation_and_response_replacement_are_detected(self):
        rows=self.capture(all_arms=True)
        target=next(r for r in rows if r["arm"]=="inspection")
        target["turns"][1]["request"]["input"][-1]["content"]="invented observation"
        with self.assertRaisesRegex(ValueError,"request_reconstruction"):
            audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
    def test_priced_incomplete_is_invalid_without_an_unresolved_charge(self):
        rows=self.capture(Provider(incomplete=True))
        report=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        self.assertEqual(report["held_nanousd"],0)
        public=analysis.score(self.packet,rows,self.manifest,audit_result=report,phase="smoke")
        self.assertEqual(sum(r["invalid"] for r in public["methods"]),1)
    def test_unknown_usage_retains_hold_and_no_completed_answer(self):
        rows=self.capture(Provider(unknown=True))
        result=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        self.assertGreater(result["held_nanousd"],0)
        self.assertEqual(result["settled_nanousd"],0)
    def test_ledger_cost_change_and_extra_raw_file_are_detected(self):
        rows=self.capture()
        db=sqlite3.connect(self.root/"provider-dispatch/reservations.sqlite")
        db.execute("UPDATE operations SET settled=settled+1");db.commit();db.close()
        with self.assertRaisesRegex(ValueError,"settled_arithmetic"):
            audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
    def test_public_outcome_and_cost_tampering_are_rejected(self):
        rows=self.capture(all_arms=True)
        result=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        public=analysis.score(self.packet,rows,self.manifest,audit_result=result,phase="smoke")
        public["methods"][0]["repair"]+=1
        with self.assertRaisesRegex(ValueError,"public_regrading_difference"):
            analysis.verify_public(public)
    def test_smoke_receipt_is_stable_after_evaluation_appends(self):
        rows=self.capture(all_arms=True)
        first=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        public=analysis.score(self.packet,rows,self.manifest,audit_result=first,phase="smoke")
        for case,model,arm,rep in runner.assignment_order(self.packet,self.manifest,"evaluation"):
            runner.run_arm(case,arm,rep,self.manifest,self.service,model=model,phase="evaluation",clock=lambda:0)
        second=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        self.assertEqual(first,second)
        self.assertEqual(public,analysis.score(self.packet,rows,self.manifest,audit_result=second,phase="smoke"))
        self.assertFalse(public["decision"]["benefit_supported"])

    def test_full_provider_envelope_and_malformed_text_do_not_leave_private_capture(self):
        rows=self.capture(all_arms=True)
        result=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        for row in rows:
            for turn in row["turns"]:
                turn["response"].update(metadata={"project":"PRIVATE_META"},user="PRIVATE_USER",prompt_cache_key="PRIVATE_KEY")
                turn["response"]["output"][0]["id"]="msg_PRIVATE"
                turn["response"]["output"].append(dict(type="reasoning",id="rs_PRIVATE",summary=[{"text":"PRIVATE_REASONING"}]))
        result["records_sha256"]=audit.digest(rows)
        public=analysis.score(self.packet,rows,self.manifest,audit_result=result,phase="smoke")
        encoded=audit.canonical(public).decode()
        for secret in ("PRIVATE_META","PRIVATE_USER","PRIVATE_KEY","msg_PRIVATE","rs_PRIVATE","PRIVATE_REASONING"):
            self.assertNotIn(secret,encoded)

    def test_priced_malformed_message_is_scored_invalid_and_projected_safely(self):
        class Malformed(Provider):
            def __call__(self,kind,body,seconds,cancelled):
                result=super().__call__(kind,body,seconds,cancelled)
                if kind=="generate":
                    import json
                    value=json.loads(base64.b64decode(result["raw"]))
                    value["output"][0]["content"]=[None]
                    result["raw"]=base64.b64encode(transport.canonical(value)).decode()
                return result
        rows=self.capture(Malformed())
        result=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        public=analysis.score(self.packet,rows,self.manifest,audit_result=result,phase="smoke")
        self.assertEqual(sum(r["invalid"] for r in public["methods"]),1)
        self.assertEqual(result["held_nanousd"],0)
        self.assertEqual(analysis.verify_public(public)["status"],"passed")

    def test_pre_generation_count_limit_keeps_its_reservation_visible(self):
        class Overcount(Provider):
            def __call__(self,kind,body,seconds,cancelled):
                result=super().__call__(kind,body,seconds,cancelled)
                if kind=="count":
                    result["raw"]=base64.b64encode(transport.canonical(dict(object="response.input_tokens",input_tokens=4000))).decode()
                return result
        rows=self.capture(Overcount())
        result=audit.audit(self.root,rows,self.manifest,cases=self.packet,phase="smoke")
        self.assertGreater(result["held_nanousd"],0)
        self.assertEqual(result["phase_models"][0]["generations"],0)
        public=analysis.score(self.packet,rows,self.manifest,audit_result=result,phase="smoke")
        self.assertEqual(sum(r["complete"] for r in public["methods"]),0)

    def test_packet_and_registered_order_are_bound_independently(self):
        order=audit.assignment_order(self.packet,self.manifest,"smoke")
        self.manifest["packet_sha256"]={"smoke":audit.digest(self.packet)}
        self.manifest["order_sha256"]={"smoke":audit.digest([[c["id"],m,a,r] for c,m,a,r in order])}
        rows=self.capture(all_arms=True)
        changed=deepcopy(self.packet);changed[0]["inputs"]["cash"]="9"
        with self.assertRaisesRegex(ValueError,"registered_packet"):
            audit.audit(self.root,rows,self.manifest,cases=changed,phase="smoke")
        with self.assertRaisesRegex(ValueError,"record_order"):
            audit.audit(self.root,list(reversed(rows)),self.manifest,cases=self.packet,phase="smoke")

    def test_unknown_cache_category_or_overlapping_buckets_are_rejected(self):
        for change in (lambda b:b["usage"]["input_tokens_details"].update(new=4),
                       lambda b:b["usage"]["input_tokens_details"].update(cached_tokens=400),
                       lambda b:b["usage"]["output_tokens_details"].update(new=3)):
            body=envelope("gpt-6-luna",{"stage":"NOOP"},1);change(body)
            with self.assertRaises(ValueError):audit.billed(audit.canonical(body),200,"gpt-6-luna",config(),1107)

if __name__=="__main__":unittest.main()
