"""Offline transport and persistent-slot tests using public dummy inputs only."""
import base64
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("feedback_pilot_launcher", ROOT / "scripts/run_feedback_pilot.py")
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)
p = launch.pilot


def public_case():
    return dict(id="public-dummy-only", family="bps_fee", classification="defective",
                inputs=dict(cash="1000", notional="200", fee_bps="25"),
                program=dict(operation="bps_fee", rule="percent"))


def envelope(input_tokens=600, status="completed", malformed=False):
    result = dict(operation="bps_fee", rule="bps", classification="defective", abstain=False)
    if malformed:
        result["unexpected"] = "extra"
    return p.canonical({"model": p.MODEL, "id": "resp_public_mock", "status": status, "service_tier":"default", "output": [
        {"type": "message", "role": "assistant", "status": "completed",
         "content": [{"type": "output_text", "text": p.canonical(result).decode()}]}],
        "usage": {"input_tokens": input_tokens, "output_tokens": 40, "total_tokens": input_tokens+40,
                  "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}})


class MockTransport:
    def __init__(self, raw=None, fault=None):
        self.raw = raw or envelope()
        self.fault = fault
        self.calls = []

    def __call__(self, operation, body, timeout, cancelled):
        self.calls.append((operation, deepcopy(body), timeout))
        if operation == "generate" and self.fault:
            raise self.fault
        raw = p.canonical({"object": "response.input_tokens", "input_tokens": 600}) if operation == "count" else self.raw
        return dict(status=200, request_id="req_mock", raw=base64.b64encode(raw).decode(),
                    fault=None, latency_seconds=0.1)


class FeedbackLaunchTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case = public_case()
        self.slot = launch.expected_slots([self.case])[0]
        self.request = p.request(self.case, self.slot["condition"])
        self.ledger = p.BudgetLedger(self.root / "ledger.sqlite", 1_000_000)
        self.addCleanup(self.ledger.close)

    def run_slot(self, transport, cancelled=lambda: False):
        return launch.run_slot(self.slot, self.request, "bps_fee", self.root,
                               self.ledger, transport, lambda: 10, cancelled)

    def test_count_complete_schema_then_durable_reservation_before_generation(self):
        mock = MockTransport()
        original = mock.__call__
        def checked(op, body, timeout, cancelled):
            if op == "generate":
                self.assertEqual(self.ledger.totals()["requests_reserved"], 1)
                self.assertTrue((self.folder / "dispatch-intent.json").is_file())
            return original(op, body, timeout, cancelled)
        self.folder = self.root / ("000-" + self.slot["request_id"])
        row = self.run_slot(checked)
        self.assertEqual(row["status"], "complete")
        self.assertEqual(row["mode"],"scripted_mock")
        self.assertEqual(row["model_calls"],0)
        self.assertEqual(row["actual_paid_usd"],0)
        self.assertEqual(row["simulated_model_calls"],1)
        self.assertEqual(row["settled_nanousd"], 80000)
        self.assertEqual([x[0] for x in mock.calls], ["count", "generate"])
        self.assertEqual(set(mock.calls[0][1]), set(launch.COUNT_KEYS))
        self.assertEqual(mock.calls[0][1]["text"], self.request["text"])
        packet = json.loads(mock.calls[1][1]["input"][0]["content"][0]["text"])
        self.assertFalse({"id", "family", "classification", "expected", "reference"} & packet.keys())
        self.assertEqual(self.ledger.totals()["held_nanousd"], 0)
        self.assertEqual(self.run_slot(lambda *args: self.fail("a final slot was retried")), row)

    def test_timeout_reservation_survives_restart_without_retry(self):
        self.assertEqual(self.run_slot(MockTransport(fault=TimeoutError()))["status"], "unknown")
        held = self.ledger.totals()["held_nanousd"]
        self.assertGreater(held, 0)
        self.assertEqual(self.run_slot(lambda *args: self.fail("uncertain request retried"))["status"], "unknown")
        self.assertEqual(self.ledger.totals()["held_nanousd"], held)

    def test_malformed_and_incomplete_response_settle_before_failure(self):
        for raw in (envelope(malformed=True), envelope(status="incomplete")):
            with self.subTest(raw=raw[:20]), TemporaryDirectory() as td:
                db = p.BudgetLedger(Path(td) / "ledger.sqlite", 1_000_000)
                try:
                    row = launch.run_slot(self.slot, self.request, "bps_fee", Path(td), db,
                                          MockTransport(raw), lambda: 10, lambda: False)
                    self.assertEqual(row["status"], "invalid_response")
                    self.assertEqual(row["mode"],"scripted_mock")
                    self.assertEqual(row["model_calls"],0)
                    self.assertEqual(row["actual_paid_usd"],0)
                    self.assertEqual(db.totals()["held_nanousd"], 0)
                    self.assertEqual(db.totals()["settled_nanousd"], 80000)
                finally:
                    db.close()

    def test_missing_usage_or_exact_count_mismatch_holds_reservation(self):
        no_usage = json.loads(envelope())
        no_usage.pop("usage")
        for raw in (p.canonical(no_usage), envelope(input_tokens=601)):
            with self.subTest(raw=raw[:20]), TemporaryDirectory() as td:
                db = p.BudgetLedger(Path(td) / "ledger.sqlite", 1_000_000)
                try:
                    row = launch.run_slot(self.slot, self.request, "bps_fee", Path(td), db,
                                          MockTransport(raw), lambda: 10, lambda: False)
                    self.assertEqual(row["status"], "unknown")
                    self.assertGreater(db.totals()["held_nanousd"], 0)
                    self.assertEqual(db.totals()["settled_nanousd"], 0)
                finally:
                    db.close()

    def test_recorded_response_recovers_after_settlement_before_final_write(self):
        folder = self.root / ("000-" + self.slot["request_id"])
        folder.mkdir()
        self.ledger.reserve(self.slot["request_id"], 600)
        raw = envelope()
        p.reconcile_response(raw, "bps_fee", self.ledger, self.slot["request_id"])
        meta = dict(status=200, request_id="req_mock", raw=base64.b64encode(raw).decode(),
                    fault=None, latency_seconds=0.1)
        launch.atomic(folder / "response.bin", raw)
        launch.atomic(folder / "transport.json", meta)
        row = self.run_slot(lambda *args: self.fail("known response retried"))
        self.assertEqual(row["status"], "complete")
        self.assertEqual(self.ledger.totals()["settled_nanousd"], 80000)

    def test_cancel_before_dispatch_or_exhausted_budget(self):
        with self.assertRaises(ValueError):
            self.run_slot(MockTransport(), lambda: True)
        self.assertEqual(self.ledger.totals()["requests_reserved"], 0)
        mock = MockTransport()
        with TemporaryDirectory() as td:
            db = p.BudgetLedger(Path(td) / "ledger.sqlite", 1)
            try:
                with self.assertRaises(ValueError):
                    launch.run_slot(self.slot, self.request, "bps_fee", Path(td), db,
                                    mock, lambda: 10, lambda: False)
                self.assertEqual([c[0] for c in mock.calls], ["count"])
                self.assertEqual(db.totals()["requests_reserved"], 0)
            finally:
                db.close()

    def test_opaque_exact_slot_ids_and_matched_order(self):
        rows = launch.expected_slots([self.case, {**self.case, "id": "another-public-dummy"}])
        self.assertEqual(len(rows), 12)
        self.assertEqual([r["condition"] for r in rows[:4]], ["masked", "verifier", "verifier", "masked"])
        self.assertEqual(len({r["request_id"] for r in rows}), 12)
        self.assertEqual([r["index"] for r in rows], list(range(12)))

    def test_reservations_and_missing_slots_retained_in_snapshot(self):
        slots = launch.expected_slots([self.case])
        launch.atomic(self.root / "campaign.json", {"mode":"scripted_mock","manifest_sha256": "a"*64, "slots": slots})
        self.run_slot(MockTransport(fault=OSError()))
        result = launch.snapshot(self.root, self.ledger)
        self.assertEqual(len(result["records"]), 6)
        self.assertEqual(result["records"][0]["status"], "unknown")
        self.assertTrue(all(r["status"] == "not_run" for r in result["records"][1:]))
        self.assertGreater(result["ledger"]["held_nanousd"], 0)

    def test_no_authorization_or_expired_price_can_dispatch(self):
        self.assertEqual(launch.allocation("0.02"), 20_000_000)
        for text in ("0", "5.1", "-1", "nan", "1e0", "0.0000000001"):
            with self.assertRaises(ValueError):
                launch.allocation(text)
        args = type("Args", (), {"live": False})()
        with self.assertRaisesRegex(ValueError, "opt_in"):
            launch.launch(args, transport_factory=lambda *args: self.fail("transport initialized"))

class LaunchDeadlineTests(unittest.TestCase):
    def test_per_request_whole_deadline_and_backward_clock_fail_closed(self):
        opening = datetime(2026, 12, 2, tzinfo=timezone.utc)
        wall, ticks = [opening], [1.0]
        timeout = launch.bounded_timeout(opening+timedelta(seconds=50), opening,
                                         lambda: wall[0], lambda: ticks[0])
        self.assertEqual(timeout(), 30)
        ticks[0] = 46
        self.assertEqual(timeout(), 5)
        ticks[0] = 52
        with self.assertRaisesRegex(ValueError, "deadline"):
            timeout()
        with self.assertRaisesRegex(ValueError, "deadline"):
            launch.bounded_timeout(opening, opening, lambda: opening, lambda: 0)
        timeout = launch.bounded_timeout(opening+timedelta(seconds=50), opening,
                                         lambda: wall[0], lambda: ticks[0])
        wall[0] = opening-timedelta(seconds=1)
        with self.assertRaisesRegex(ValueError, "clock"):
            timeout()

    def test_transport_count_limit_and_cancel_reject_before_dispatch(self):
        transport = MockTransport()
        with self.assertRaises(ValueError):
            launch.invoke(transport, "count", {}, 30, lambda: True)
        with self.assertRaises(ValueError):
            launch.invoke(transport, "count", {}, 0, lambda: False)
        self.assertEqual(transport.calls, [])
        too_large = dict(status=200, request_id="req_mock",
                         raw=base64.b64encode(b"x"*8194).decode(), fault=None, latency_seconds=0.1)
        with self.assertRaisesRegex(ValueError, "bound"):
            launch.invoke(lambda *args: too_large, "count", {}, 30, lambda: False)

class LaunchGateTests(unittest.TestCase):
    def test_exact_manifest_private_receipts_and_expired_price(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            m = p.manifest_valid()
            manifest_hash = p.digest((launch.HERE / "manifest.json").read_bytes())
            at = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)
            paths = {k: d / (k + ".json") for k in ("qualification", "reference", "price", "auth")}
            qualified = {"manifest_sha256":manifest_hash, "authorized_usd":0,
                         "request_preparation":{"requests":120},
                         "mock_campaign":{"requests":120,"live_calls":0}}
            reference = {"manifest_sha256":manifest_hash,"status":"passed","cases":20,"families":10,
                         "reference_arithmetic":"independent exact Fraction arithmetic",
                         **m["private_commitments"]}
            price = {"manifest_sha256":manifest_hash,"model":p.MODEL,"prices":m["prices"],
                     "standard_global":True,"unknown_premiums":[],"input_count_price_usd":"0",
                     "input_count_pricing_source":
                     "https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens",
                     "verified_utc":at.isoformat(),"valid_until_utc":(at+timedelta(hours=2)).isoformat()}
            for key,value in (("qualification",qualified),("reference",reference),("price",price)):
                launch.atomic(paths[key],value)
            auth = {"schema_version":1,"authorized_by":"hnt119","manifest_sha256":manifest_hash,
                    "project_id":"proj_public_dummy","accept_model_alias_limitation":True,
                    "launcher_sha256":p.digest(Path(launch.__file__).read_bytes()),"maximum_usd":"0.02",
                    "issued_utc":at.isoformat(),"expires_utc":(at+timedelta(hours=1)).isoformat(),
                    "qualification_sha256":p.digest(paths["qualification"].read_bytes()),
                    "reference_sha256":p.digest(paths["reference"].read_bytes()),
                    "price_sha256":p.digest(paths["price"].read_bytes())}
            launch.atomic(paths["auth"],auth)
            def check(when=at,mhash=manifest_hash):
                return launch.gate(mhash,paths["auth"],paths["qualification"],paths["reference"],
                                   paths["price"],"0.02","proj_public_dummy",when)
            self.assertEqual(check()[2],20_000_000)
            with self.assertRaisesRegex(ValueError,"exact_manifest"):
                check(mhash="0"*64)
            with self.assertRaisesRegex(ValueError,"authorization_date"):
                check(at+timedelta(hours=3))
            paths["auth"].chmod(0o644)
            with self.assertRaisesRegex(ValueError,"private"):
                check()

    def test_fixed_origin_transport_retains_http_identity_and_empty_reply(self):
        class Writer:
            def send_bytes(self,data): self.data=data
            def close(self): pass
        class Reply:
            status=429
            def getheader(self,name,default=""): return "req_public_mock"
            def read(self,count): return b""
        class Socket:
            def settimeout(self,n): self.timeout=n
        class Connection:
            def __init__(self,*args,**kwargs):
                self.args=args
                self.sock=Socket()
            def connect(self): pass
            def request(self,*args,**kwargs): self.requested=(args,kwargs)
            def getresponse(self): return Reply()
            def close(self): pass
        writer=Writer()
        with patch.object(launch,"trust_context",return_value=object()), \
             patch.object(launch.http.client,"HTTPSConnection",Connection):
            launch.network_child(writer,"count",{"model":p.MODEL},"synthetic-key","proj_dummy",30)
        row=json.loads(writer.data)
        self.assertEqual(row["status"],429)
        self.assertEqual(row["request_id"],"req_public_mock")
        self.assertEqual(row["fault"],"empty_response")
        self.assertNotIn("synthetic-key",writer.data.decode())

class ProcessCancellationTests(unittest.TestCase):
    def test_cancellation_terminates_child_without_executing_worker(self):
        class Channel:
            def close(self): pass
        class Process:
            alive = False
            terminated = False
            def start(self): self.alive = True
            def is_alive(self): return self.alive
            def terminate(self): self.alive = False; self.terminated = True
            def join(self,timeout): pass
        child = Process()
        class Context:
            def Pipe(self,duplex): return Channel(),Channel()
            def Process(self,**kwargs): return child
        project = launch.ProjectTransport.__new__(launch.ProjectTransport)
        project.key, project.project = "synthetic-key","proj_dummy"
        with patch.object(launch.multiprocessing,"get_context",return_value=Context()):
            with self.assertRaises(InterruptedError):
                project("generate",{},30,lambda:True)
        self.assertTrue(child.terminated)

class PricingIdentityAdversarialTests(unittest.TestCase):
    def run_raw(self, raw, root):
        case=public_case()
        slot=launch.expected_slots([case])[0]
        ledger=p.BudgetLedger(root/"ledger.sqlite",1_000_000)
        record=launch.run_slot(slot,p.request(case,slot["condition"]),"bps_fee",root,
                               ledger,MockTransport(raw),lambda:10,lambda:False)
        totals=ledger.totals()
        ledger.close()
        return record,totals

    def test_nonobject_200_envelopes_hold_and_return_unknown(self):
        for value in ([],None,3,"text"):
            with self.subTest(value=value), TemporaryDirectory() as td:
                row,total=self.run_raw(p.canonical(value),Path(td))
                self.assertEqual(row["status"],"unknown")
                self.assertGreater(total["held_nanousd"],0)
                self.assertEqual(total["settled_nanousd"],0)

    def test_malformed_assistant_content_keeps_confirmed_settlement(self):
        body=json.loads(envelope())
        body["output"][0]["content"]=[None]
        with TemporaryDirectory() as td:
            row,total=self.run_raw(p.canonical(body),Path(td))
            self.assertEqual(row["status"],"invalid_response")
            self.assertEqual(row["settled_nanousd"],80000)
            self.assertEqual(total["held_nanousd"],0)

    def test_unpriced_tier_tools_or_writes_hold_but_zero_write_details_settle(self):
        variants=[]
        for tier in (None,"priority","flex","auto"):
            value=json.loads(envelope())
            if tier is None: value.pop("service_tier")
            else: value["service_tier"]=tier
            variants.append(value)
        for tool in ({"web_search":{"requests":1}},{"unknown":{"requests":0}}):
            value=json.loads(envelope());value["tool_usage"]=tool;variants.append(value)
        for details in ({"cache_write_tokens":1},{"cache_write_tokens_details":{"ttl_30m_tokens":1}},
                        {"cache_write_tokens_details":{"unknown":0}}):
            value=json.loads(envelope())
            value["usage"]["input_tokens_details"].update(details)
            variants.append(value)
        for value in variants:
            with self.subTest(value=value),TemporaryDirectory() as td:
                row,total=self.run_raw(p.canonical(value),Path(td))
                self.assertEqual(row["status"],"unknown")
                self.assertGreater(total["held_nanousd"],0)
        value=json.loads(envelope())
        value["usage"]["input_tokens_details"].update(
            cache_write_tokens=0,cache_write_tokens_details={"ttl_30m_tokens":0,"ttl_12h_tokens":0})
        with TemporaryDirectory() as td:
            row,total=self.run_raw(p.canonical(value),Path(td))
            self.assertEqual(row["status"],"complete")
            self.assertEqual(total["settled_nanousd"],80000)

    def test_duplicate_response_and_transport_id_are_persistent(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            ledger=p.BudgetLedger(root/"ledger.sqlite",2_000_000)
            try:
                ledger.reserve("slot-one",600)
                launch.recover(envelope(),"bps_fee",ledger,"slot-one",200,"req_first")
                ledger.close()
                ledger=p.BudgetLedger(root/"ledger.sqlite",2_000_000)
                self.assertEqual(launch.recover(envelope(),"bps_fee",ledger,"slot-one",200,"req_first")["status"],"complete")
                ledger.reserve("slot-two",600)
                with self.assertRaisesRegex(ValueError,"duplicate_provider"):
                    launch.recover(envelope(),"bps_fee",ledger,"slot-two",200,"req_second")
                changed=json.loads(envelope());changed["id"]="resp_different"
                with self.assertRaisesRegex(ValueError,"duplicate_provider"):
                    launch.recover(p.canonical(changed),"bps_fee",ledger,"slot-two",200,"req_first")
                self.assertEqual(ledger.totals()["settled_nanousd"],80000)
                self.assertGreater(ledger.totals()["held_nanousd"],0)
            finally: ledger.close()
        # The registry is a durable table in the same ledger, not an in-memory set.

class FullMockLaunchTests(unittest.TestCase):
    def test_all120_private_dummy_slots_and_restart_use_no_real_transport(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            at=datetime(2026,12,2,12,tzinfo=timezone.utc)
            cases=[{**public_case(),"id":f"public-integration-dummy-{i}"} for i in range(20)]
            m=p.manifest_valid()
            mh=p.digest((launch.HERE/"manifest.json").read_bytes())
            auth={"expires_utc":(at+timedelta(hours=1)).isoformat()}
            fields={}
            for name in ("authorization","qualification","references","prices"):
                path=root/(name+".json")
                value=auth if name=="authorization" else {"valid_until_utc":(at+timedelta(hours=2)).isoformat()}
                launch.atomic(path,value)
                fields[name]=path
            args=type("Args",(),dict(live=True,manifest_sha256=mh,bundle=root/"unused",
                 out=root/"campaign",authorize_usd="0.02",project_id="proj_public_integration",
                 key_env="DUMMY_ENV",cancel_file=None,**fields))()
            def prepare(bundle,out):
                out.mkdir(mode=0o700)
                slots=launch.expected_slots(cases)
                for slot in slots:
                    case=next(c for c in cases if c["id"]==slot["case_id"])
                    launch.atomic(out/slot["filename"],p.request(case,slot["condition"]))
                launch.atomic(out/"requests.json",{"requests":[{k:v for k,v in slot.items() if k!="index"} for slot in slots]})
            class FullTransport:
                def __init__(self): self.calls=[];self.generated=0
                def __call__(self,operation,body,timeout,cancelled):
                    self.calls.append(operation)
                    if operation=="access":
                        raw=p.canonical(dict(id=p.MODEL,object="model",created=1,owned_by="openai"))
                    elif operation=="count":
                        raw=p.canonical(dict(object="response.input_tokens",input_tokens=600))
                    else:
                        self.generated+=1
                        value=json.loads(envelope());value["id"]=f"resp_integration_{self.generated}"
                        raw=p.canonical(value)
                    return dict(status=200,request_id=f"req_integration_{len(self.calls)}",
                                raw=base64.b64encode(raw).decode(),fault=None,latency_seconds=0.01)
            first=FullTransport()
            with patch.object(launch,"gate",return_value=(m,auth,20_000_000)), \
                 patch.object(p,"load_cases",return_value=cases),patch.object(p,"prepare",side_effect=prepare):
                result=launch.launch(args,transport_factory=lambda *unused:first,clock=lambda:at)
                self.assertEqual(len(result["records"]),120)
                self.assertEqual(result["mode"],"scripted_mock")
                self.assertEqual(result["ledger_kind"],"simulated")
                self.assertEqual(result["actual_model_calls"],0)
                self.assertEqual(result["actual_paid_usd"],0)
                self.assertEqual(result["simulated_model_calls"],120)
                self.assertTrue(all(row["model_calls"] == row["actual_paid_usd"] == 0
                                    and row["simulated_model_calls"] == 1 for row in result["records"]))
                self.assertTrue(all(row["status"]=="complete" for row in result["records"]))
                self.assertEqual(first.calls.count("access"),1)
                self.assertEqual(first.calls.count("count"),120)
                self.assertEqual(first.calls.count("generate"),120)
                self.assertEqual(result["ledger"]["held_nanousd"],0)
                self.assertEqual(result["ledger"]["settled_nanousd"],120*80000)
                second=FullTransport()
                resumed=launch.launch(args,transport_factory=lambda *unused:second,clock=lambda:at)
                self.assertEqual(resumed["records"],result["records"])
                self.assertEqual(second.calls,[])
                with self.assertRaisesRegex(ValueError,"evidence_mode"):
                    launch.launch(args,transport_factory=launch.ProjectTransport,clock=lambda:at)
