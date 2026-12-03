"""Offline regression for cache-aware settlement and the shared allocation."""
import base64
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from matched_v2 import transport


def config(sol=False, count_price=0):
    return dict(prices=dict(ordinary_input_nanousd_per_token=2000 if sol else 100,
        cached_input_nanousd_per_token=100 if sol else 10,
        short_cache_write_nanousd_per_token=2500 if sol else 125,
        long_cache_write_nanousd_per_token=5000 if sol else 250,
        output_nanousd_per_token=10000 if sol else 500,
        input_count_nanousd_per_request=count_price), max_input_tokens=3584,
        max_output_tokens=2048, reasoning={"effort":"low"})


def request(model="gpt-6-luna"):
    return dict(model=model, instructions="Synthetic development fixture", input=[dict(role="user",
        content=[dict(type="input_text",text="Choose the typed action")])], text=dict(format=dict(
        type="json_schema",name="choice",strict=True,schema=dict(type="object",
        properties={"edit":dict(type="string",enum=["KEEP","FIX"])},required=["edit"],additionalProperties=False))),
        reasoning={"effort":"low"},max_output_tokens=2048,store=False,stream=False,
        tools=[],parallel_tool_calls=False,service_tier="default")


def usage(i=1107,o=145,cached=0,short=1104,long=0,reasoning=126):
    return dict(input_tokens=i,output_tokens=o,total_tokens=i+o,input_tokens_details=dict(
        cached_tokens=cached,cache_write_tokens=short+long,cache_write_tokens_details=dict(
            ttl_30m_tokens=short,ttl_12h_tokens=long)),output_tokens_details=dict(reasoning_tokens=reasoning))


def response(model="gpt-6-luna", serial=1, **changes):
    value=dict(id="resp_successor_"+str(serial),model=model,status="completed",service_tier="default",
        output=[dict(type="message",role="assistant",status="completed",content=[dict(type="output_text",text='{"edit":"KEEP"}')])],
        usage=usage())
    return value|changes


class Provider:
    def __init__(self, body=None, counted=1107, fault=None, status=200):
        self.calls=[]; self.body=body; self.counted=counted; self.fault=fault; self.status=status

    def __call__(self, operation, body, timeout, cancelled):
        self.calls.append((operation,deepcopy(body)))
        if operation=="generate" and self.fault:
            raise self.fault
        value=dict(object="response.input_tokens",input_tokens=self.counted) if operation=="count" else response(body["model"],len(self.calls))
        raw=transport.canonical(value) if operation=="count" or self.body is None else self.body
        return dict(status=self.status,request_id="req_successor_"+str(len(self.calls)),fault=None,
            raw=base64.b64encode(raw).decode(),latency_seconds=.02)


class SuccessorPricingTests(unittest.TestCase):
    def test_recorded_failing_usage_shape_and_reasoning_charged_once(self):
        normalized, amount=transport.usage_price(usage(),config(),1107)
        self.assertEqual(amount,210800)
        self.assertEqual(normalized["ordinary_input_tokens"],3)
        self.assertEqual(normalized["short_cache_write_tokens"],1104)
        self.assertEqual(normalized["reasoning_tokens"],126)
        _, without_reasoning=transport.usage_price(usage(reasoning=0),config(),1107)
        self.assertEqual(amount,without_reasoning)

    def test_mixed_input_buckets_for_both_models(self):
        example=usage(i=1000,o=100,cached=200,short=300,long=400,reasoning=90)
        for sol in (False,True):
            normalized,amount=transport.usage_price(example,config(sol),1000)
            p=config(sol)["prices"]
            independent=(100*p["ordinary_input_nanousd_per_token"]+200*p["cached_input_nanousd_per_token"]+
                300*p["short_cache_write_nanousd_per_token"]+400*p["long_cache_write_nanousd_per_token"]+
                100*p["output_nanousd_per_token"])
            self.assertEqual(amount,independent)
            self.assertEqual(normalized["input_tokens"],1000)

    def test_unknown_malformed_and_overlapping_categories_rejected(self):
        variants=[]
        for modify in (
            lambda u:u.update(other_usage=1),
            lambda u:u["input_tokens_details"].update(unknown_cache=1),
            lambda u:u["output_tokens_details"].update(audio_tokens=1),
            lambda u:u["input_tokens_details"]["cache_write_tokens_details"].update(ttl_unknown=1),
            lambda u:u["input_tokens_details"].update(cache_write_tokens=1103),
            lambda u:u["input_tokens_details"].update(cached_tokens=4),
            lambda u:u.update(input_tokens=True),
            lambda u:u.update(total_tokens=1253),
            lambda u:u["output_tokens_details"].update(reasoning_tokens=146),
        ):
            u=usage();modify(u);variants.append(u)
        for u in variants:
            with self.subTest(u=u),self.assertRaises(ValueError):transport.usage_price(u,config())
        with self.assertRaisesRegex(ValueError,"counted_input_mismatch"):
            transport.usage_price(usage(),config(),1108)

    def test_unknown_model_tier_tools_and_body_bounds_fail_closed(self):
        variants=[response(model="unpriced-model"),response(service_tier="priority"),response(tools=[{"type":"web_search"}]),
            response(tool_usage={"web_search":{"num_requests":1}}),response(output=[dict(type="function_call")])]
        for body in variants:
            with self.subTest(body=body),self.assertRaises(ValueError):
                transport.priced_response(transport.canonical(body),200,"gpt-6-luna",config())
        raw=transport.canonical(response())
        for size in (transport.MAX_RESPONSE_BYTES-1,transport.MAX_RESPONSE_BYTES):
            transport.priced_response(raw+b" "*(size-len(raw)),200,"gpt-6-luna",config())
        with self.assertRaises(ValueError):
            transport.priced_response(raw+b" "*(transport.MAX_RESPONSE_BYTES+1-len(raw)),200,"gpt-6-luna",config())


class SuccessorDispatchTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.at=datetime(2026,12,3,tzinfo=timezone.utc)
        self.models={"gpt-6-luna":config(),"gpt-6.2-sol":config(True)}
        self.kw=dict(project_id="proj_synthetic",allocation_nanousd=20_000_000_000,
            prior_exposure_nanousd=1_000_000,deadline_utc=(self.at+timedelta(hours=3)).isoformat(),
            manifest_sha256="a"*64,price_receipt_sha256="b"*64,models=self.models,
            phase_limits={"smoke":{m:24 for m in self.models},"evaluation":{m:432 for m in self.models}},clock=lambda:self.at)

    def dispatch(self,provider=None,**changes):
        service=transport.make_mock_dispatch(self.root,provider or Provider(),**(self.kw|changes))
        self.addCleanup(service.close);return service

    def call(self,service,identity="case-1",phase="smoke",model="gpt-6-luna"):
        return service(request(model),dict(operation_id=identity,remaining_seconds=120,phase=phase))

    def test_cache_write_settles_and_known_restart_never_redispatches(self):
        p=Provider();service=self.dispatch(p)
        result=self.call(service)
        record=result["_dispatch"]
        self.assertEqual(record["status"],"complete")
        self.assertEqual(record["settled_nanousd"],210800)
        self.assertEqual(record["reserved_nanousd"],1107*250+2048*500)
        self.assertEqual(record["simulated_model_calls"],1)
        self.assertEqual(record["model_calls"],0)
        self.assertEqual(self.call(service),result)
        resumed=self.dispatch(lambda *a:self.fail("attempted replay sent a request"))
        self.assertEqual(self.call(resumed),result)
        self.assertEqual(len(p.calls),2)
        self.assertEqual(resumed.totals()["held_nanousd"],0)
        self.assertEqual(resumed.totals()["total_exposure_nanousd"],1_000_000+210800)

    def test_incomplete_and_invalid_actions_settle_without_stopping_later_session(self):
        bad=response();bad["output"][0]["content"][0]["text"]='{"edit":"UNKNOWN"}'
        for body in (response(status="incomplete"),bad,response(output=[])):
            with self.subTest(status=body["status"]),TemporaryDirectory() as td:
                p=Provider(transport.canonical(body));service=transport.make_mock_dispatch(Path(td),p,**self.kw)
                try:
                    first=self.call(service)
                    self.assertEqual(first["_dispatch"]["status"],"invalid_response")
                    self.assertEqual(first["_dispatch"]["settled_nanousd"],210800)
                    p.body=None
                    self.assertEqual(self.call(service,"case-2")["_dispatch"]["status"],"complete")
                finally:service.close()

    def test_unknown_usage_timeout_and_http_error_remain_held_across_restart(self):
        for provider in (Provider(transport.canonical(response(usage=None))),Provider(fault=TimeoutError()),Provider(status=500)):
            with self.subTest(provider=provider),TemporaryDirectory() as td:
                root=Path(td);service=transport.make_mock_dispatch(root,provider,**self.kw)
                try:
                    with self.assertRaises(transport.DispatchStop):self.call(service)
                    self.assertGreater(service.totals()["held_nanousd"],0)
                    attempts=len(provider.calls)
                    with self.assertRaises(transport.DispatchStop):self.call(service)
                    with self.assertRaisesRegex(ValueError,"unresolved_operation"):self.call(service,"next")
                    self.assertEqual(len(provider.calls),attempts)
                finally:service.close()
                resumed=transport.make_mock_dispatch(root,provider,**self.kw)
                try:
                    with self.assertRaises(transport.DispatchStop):self.call(resumed)
                    self.assertEqual(len(provider.calls),attempts)
                finally:resumed.close()

    def test_shared_models_phase_inventory_and_prior_exposure_once(self):
        limits={"smoke":{m:1 for m in self.models},"evaluation":{m:1 for m in self.models}}
        service=self.dispatch(phase_limits=limits)
        self.call(service,"luna-smoke")
        with self.assertRaisesRegex(ValueError,"phase_inventory_exhausted"):
            self.call(service,"luna-over")
        self.call(service,"sol-smoke",model="gpt-6.2-sol")
        self.call(service,"luna-eval",phase="evaluation")
        total=service.totals()
        self.assertEqual(total["count_operations"],3)
        self.assertEqual(total["prior_exposure_nanousd"],1_000_000)
        self.assertEqual(total["total_exposure_nanousd"],1_000_000+total["settled_nanousd"])
        self.assertEqual(total["generations_reserved"],3)

    def test_worst_case_reservation_and_count_price_precede_any_request(self):
        p=Provider();models=deepcopy(self.models);models["gpt-6-luna"]["prices"]["input_count_nanousd_per_request"]=7
        amount=3584*250+2048*500+7
        service=self.dispatch(p,models=models,allocation_nanousd=1_000_000+amount-1)
        with self.assertRaisesRegex(ValueError,"budget_exhausted"):self.call(service)
        self.assertEqual(p.calls,[])
        self.assertEqual(service.totals()["count_operations"],0)
        with TemporaryDirectory() as td:
            service=transport.make_mock_dispatch(Path(td),p,**(self.kw|{"models":models}))
            try:self.assertEqual(self.call(service)["_dispatch"]["settled_nanousd"],210807)
            finally:service.close()

    def test_cancellation_deadline_changed_identity_and_tampering(self):
        p=Provider();service=self.dispatch(p,cancelled=lambda:True)
        with self.assertRaisesRegex(ValueError,"cancelled"):self.call(service)
        self.assertEqual(p.calls,[])
        with self.assertRaisesRegex(ValueError,"campaign_identity_changed"):
            self.dispatch(prior_exposure_nanousd=0)
        with TemporaryDirectory() as td:
            service=transport.make_mock_dispatch(Path(td),Provider(),**self.kw)
            try:
                result=self.call(service)
                changed=request();changed["instructions"]="changed"
                with self.assertRaisesRegex(ValueError,"operation_identity_changed"):
                    service(changed,dict(operation_id="case-1",remaining_seconds=120,phase="smoke"))
                Path(result["_dispatch"]["receipt_path"]).write_bytes(b"{}")
                with self.assertRaises(ValueError):self.call(service)
                with self.assertRaisesRegex(ValueError,"unresolved_operation"):self.call(service,"next")
            finally:service.close()

    def test_duplicate_provider_identity_is_uncertain_and_new_operations_block(self):
        p=Provider();service=self.dispatch(p);self.call(service)
        p.body=transport.canonical(response(serial=2))
        with self.assertRaises(transport.DispatchStop):self.call(service,"duplicate")
        self.assertGreater(service.totals()["held_nanousd"],0)
        with self.assertRaisesRegex(ValueError,"unresolved_operation"):self.call(service,"next")

    def test_concurrent_connection_cannot_admit_while_request_in_flight(self):
        other=self.dispatch(lambda *a:self.fail("concurrent duplicate dispatched"))
        outer=self
        class Concurrent(Provider):
            def __call__(self,operation,body,timeout,cancelled):
                if operation=="count":
                    with outer.assertRaisesRegex(ValueError,"unresolved_operation"):
                        outer.call(other,"concurrent")
                return super().__call__(operation,body,timeout,cancelled)
        service=self.dispatch(Concurrent());self.call(service)
        self.assertEqual(other.totals()["generations_reserved"],1)

    def test_mock_cannot_resume_as_live_or_bypass_response_parameters(self):
        service=self.dispatch()
        for change in ({"model":"unknown"},{"max_output_tokens":256},{"tools":[{"type":"web_search"}]}):
            with self.assertRaises(ValueError):
                service(request()|change,dict(operation_id="x",remaining_seconds=120,phase="smoke"))
        real=transport.LiveTransport.__new__(transport.LiveTransport)
        with self.assertRaisesRegex(ValueError,"live_transport_cannot_be_mock"):
            transport.make_mock_dispatch(self.root,real,**self.kw)
        with self.assertRaisesRegex(ValueError,"campaign_identity_changed"):
            transport.Dispatch(self.root,real,**self.kw)


if __name__=="__main__":unittest.main()
