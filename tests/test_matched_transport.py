"""Offline admission tests; no private cases, credentials or provider calls."""
import base64
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from workflow_lab import matched_transport as transport


def request():
    return dict(model="gpt-6-luna",instructions="Public synthetic fixture",input=[
        dict(role="user",content=[dict(type="input_text",text="Choose KEEP")])],
        text=dict(format=dict(type="json_schema",name="public_choice",strict=True,
            schema=dict(type="object",properties={"edit":{"type":"string","enum":["KEEP","FIX"]}},
                        required=["edit"],additionalProperties=False))),
        reasoning={"effort":"low"},max_output_tokens=256,store=False,stream=False,
        tools=[],parallel_tool_calls=False,service_tier="default")


def response(serial=1, bad=False, incomplete=False):
    return dict(model="gpt-6-luna",id="resp_matched_"+str(serial),service_tier="default",
        status="incomplete" if incomplete else "completed",
        output=[dict(type="message",role="assistant",status="completed",content=[
            None if bad else dict(type="output_text",text='{"edit":"KEEP"}')])],
        usage=dict(input_tokens=500,output_tokens=20,total_tokens=520,
            input_tokens_details={"cached_tokens":0},output_tokens_details={"reasoning_tokens":0}))


class FakeProvider:
    def __init__(self, raw=None, fault=None, counted=500):
        self.calls=[]
        self.raw=raw
        self.fault=fault
        self.counted=counted

    def __call__(self, kind, body, timeout, cancelled):
        self.calls.append((kind,deepcopy(body),timeout))
        if kind=="generate" and self.fault:
            raise self.fault
        value={"object":"response.input_tokens","input_tokens":self.counted} if kind=="count" else response()
        raw=transport.canonical(value) if kind=="count" or self.raw is None else self.raw
        return dict(status=200,request_id="req_matched_"+str(len(self.calls)),
                    raw=base64.b64encode(raw).decode(),fault=None,latency_seconds=0.01)


class MatchedTransportTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.at=datetime(2026,12,3,tzinfo=timezone.utc)
        self.kwargs=dict(project_id="proj_public_fixture",allocation_nanousd=505728000,
            deadline_utc=(self.at+timedelta(hours=1)).isoformat(),
            manifest_sha256="a"*64,price_receipt_sha256="b"*64,clock=lambda:self.at)

    def adapter(self, provider=None, **changes):
        service=transport.make_mock_dispatch(self.root,provider or FakeProvider(),**(self.kwargs|changes))
        self.addCleanup(service.close)
        return service

    def call(self, service, operation="public-001", remaining=30):
        return service(request(),dict(operation_id=operation,remaining_seconds=remaining))

    def test_known_receipt_reservation_counts_and_restart_no_repeats(self):
        provider=FakeProvider()
        service=self.adapter(provider)
        result=self.call(service)
        record=result["_dispatch"]
        self.assertEqual(record["mode"],"scripted_mock")
        self.assertEqual(record["model_calls"],0)
        self.assertEqual(record["simulated_model_calls"],1)
        self.assertEqual(record["reserved_nanousd"],253000)
        self.assertEqual(record["settled_nanousd"],60000)
        self.assertEqual([c[0] for c in provider.calls],["count","generate"])
        self.assertEqual(provider.calls[0][1]["text"],request()["text"])
        self.assertEqual(len(service.audit_records()),1)
        self.assertEqual(self.call(service),result)
        second=self.adapter(lambda *args:self.fail("known operation redispatched"))
        self.assertEqual(self.call(second),result)

    def test_generation_timeout_holds_and_blocks_all_further_operations(self):
        provider=FakeProvider(fault=TimeoutError())
        service=self.adapter(provider)
        with self.assertRaises(transport.DispatchStop) as stopped:
            self.call(service)
        self.assertGreater(stopped.exception.receipt["reserved_nanousd"],0)
        self.assertGreater(service.totals()["held_nanousd"],0)
        before=len(provider.calls)
        with self.assertRaises(transport.DispatchStop):
            self.call(service)
        self.assertEqual(len(provider.calls),before)
        with self.assertRaisesRegex(ValueError,"held_reservation"):
            self.call(service,"public-002")

    def test_known_usage_survives_malformed_or_incomplete_output(self):
        for raw in (response(bad=True),response(incomplete=True)):
            with self.subTest(raw=raw["status"]),TemporaryDirectory() as td:
                service=transport.make_mock_dispatch(Path(td),FakeProvider(transport.canonical(raw)),**self.kwargs)
                try:
                    row=self.call(service)["_dispatch"]
                    self.assertEqual(row["status"],"invalid_response")
                    self.assertEqual(row["settled_nanousd"],60000)
                    self.assertEqual(service.totals()["held_nanousd"],0)
                finally:service.close()

    def test_missing_usage_nonobject_unpriced_tier_and_output_bound_stay_held(self):
        variants=[None,[],3]
        for updates in ({"usage":None},{"service_tier":"priority"}):
            variants.append(response()|updates)
        too_many=response()
        too_many["usage"].update(output_tokens=257,total_tokens=757)
        variants.append(too_many)
        for raw in variants:
            with self.subTest(raw=raw),TemporaryDirectory() as td:
                service=transport.make_mock_dispatch(Path(td),FakeProvider(transport.canonical(raw)),**self.kwargs)
                try:
                    with self.assertRaises(transport.DispatchStop):self.call(service)
                    self.assertEqual(service.totals()["settled_nanousd"],0)
                    self.assertGreater(service.totals()["held_nanousd"],0)
                finally:service.close()

    def test_counter_limit_and_failed_count_never_send_generation(self):
        provider=FakeProvider(counted=3001)
        service=self.adapter(provider)
        with self.assertRaises(transport.DispatchStop):self.call(service)
        self.assertEqual([c[0] for c in provider.calls],["count"])
        self.assertEqual(service.totals()["held_nanousd"],0)
        with self.assertRaisesRegex(ValueError,"uncertain_operation"):
            self.call(service,"public-002")
        with TemporaryDirectory() as td:
            provider=FakeProvider()
            limited=transport.make_mock_dispatch(Path(td),provider,**(self.kwargs|{"max_operations":1}))
            try:
                self.call(limited)
                with self.assertRaisesRegex(ValueError,"inventory"):
                    self.call(limited,"public-002")
                self.assertEqual(len(provider.calls),2)
            finally:limited.close()

    def test_budget_reservation_precedes_generation_and_cannot_overrun(self):
        provider=FakeProvider()
        service=self.adapter(provider,allocation_nanousd=252999)
        with self.assertRaises(transport.DispatchStop):self.call(service)
        self.assertEqual([c[0] for c in provider.calls],["count"])
        self.assertEqual(service.totals()["generations_reserved"],0)

    def test_request_identity_context_and_single_model_enforced(self):
        service=self.adapter()
        for update in ({"model":"gpt-6.2-sol"},{"max_output_tokens":257},{"tools":[{"type":"web_search"}]},
                       {"previous_response_id":"resp_secret"}):
            with self.subTest(update=update),self.assertRaises(ValueError):
                service(request()|update,{"operation_id":"public-a","remaining_seconds":30})
        self.call(service)
        changed=request();changed["instructions"]="changed"
        with self.assertRaisesRegex(ValueError,"request_changed"):
            service(changed,{"operation_id":"public-001","remaining_seconds":30})
        with self.assertRaisesRegex(ValueError,"arm_deadline"):
            self.call(service,"public-002",91)

    def test_duplicate_provider_identity_holds_second_generation(self):
        service=self.adapter()
        self.call(service)
        with self.assertRaises(transport.DispatchStop):
            self.call(service,"public-002")
        self.assertEqual(service.totals()["generations_reserved"],2)
        self.assertEqual(service.totals()["settled_nanousd"],60000)
        self.assertGreater(service.totals()["held_nanousd"],0)

    def test_deadline_and_cancellation_before_any_count(self):
        service=self.adapter(cancelled=lambda:True)
        with self.assertRaisesRegex(ValueError,"cancelled"):
            self.call(service)
        self.assertEqual(service.totals()["count_operations"],0)
        with TemporaryDirectory() as td,self.assertRaisesRegex(ValueError,"deadline"):
            transport.make_mock_dispatch(Path(td),FakeProvider(),
                **(self.kwargs|{"deadline_utc":(self.at+timedelta(hours=4)).isoformat()}))

class MatchedRecoveryModeTests(unittest.TestCase):
    def setup_adapter(self, root, provider):
        at=datetime(2026,12,3,tzinfo=timezone.utc)
        return transport.make_mock_dispatch(root,provider,project_id="proj_public_fixture",
            allocation_nanousd=505728000,deadline_utc=(at+timedelta(hours=1)).isoformat(),
            manifest_sha256="a"*64,price_receipt_sha256="b"*64,clock=lambda:at)

    def test_settled_raw_response_recovers_and_modified_saved_request_rejects(self):
        with TemporaryDirectory() as td:
            root=Path(td);provider=FakeProvider();service=self.setup_adapter(root,provider)
            try:
                context=dict(operation_id="public-recover",remaining_seconds=30)
                original=service(request(),context)
                folder=Path(original["_dispatch"]["receipt_path"]).parent
                (folder/"receipt.json").unlink()
                recovered=service(request(),context)
                self.assertEqual(recovered,original)
                self.assertEqual(len(provider.calls),2)
                (folder/"request.json").write_bytes(b"changed private fixture")
                with self.assertRaisesRegex(ValueError,"saved_request_changed"):
                    service(request(),context)
            finally:service.close()

    def test_mock_receipt_cannot_resume_as_live(self):
        with TemporaryDirectory() as td:
            root=Path(td);service=self.setup_adapter(root,FakeProvider())
            header=service.header
            service.close()
            # Constructing an uninitialized named transport makes no network request.
            real=transport.NAMED_LIVE_TRANSPORT.__new__(transport.NAMED_LIVE_TRANSPORT)
            with self.assertRaisesRegex(ValueError,"identity_changed"):
                transport._Dispatch(root,real,project_id=header["project_id"],
                    allocation_nanousd=header["allocation_nanousd"],deadline_utc=header["deadline_utc"],
                    manifest_sha256=header["manifest_sha256"],price_receipt_sha256=header["price_receipt_sha256"],
                    clock=lambda:datetime(2026,12,3,tzinfo=timezone.utc))
            with self.assertRaisesRegex(ValueError,"cannot_be_mock"):
                transport.make_mock_dispatch(root,real)
