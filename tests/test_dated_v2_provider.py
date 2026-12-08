"""Bounded provider replay with mocked metadata, token counts and billed envelopes."""
import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.dated_discrepancy_v2 import provider as p
from studies.dated_discrepancy_v2 import receipt
from studies.dated_discrepancy.finance import clean_program
from studies.authored_failure_feedback.pricing import receipt_from_saved
from studies.authored_failure_feedback.test_pricing import html_fixture, JS_FIXTURE

AT = datetime(2026, 12, 9, 0, tzinfo=timezone.utc)
SLOTS = ["dev1:verdict", "dev1:dated"]


def tariff():
    return receipt_from_saved(html_fixture(), JS_FIXTURE, verified_at=AT)


def qualification(t):
    return dict(project_id="proj_mock", model=p.MODEL, available=True,
                access_http_status=200, evidence_kind="offline_mock",
                verified_at=AT.isoformat(), expires_at=t["expires_at"],
                tariff_sha256=p.digest(p.canonical(t)))


def authorization():
    return dict(manifest_sha256="a"*64, stage="development",
                authorized_new_nanousd=p.maximum_exposure(2),
                authorized_cumulative_nanousd=1_000_000_000,
                owner_message_id="offline-test-only")


def risk():
    return dict(passed=True, unaccounted_local_live_ledgers=0,
                total_exposure_nanousd=100, inventory_sha256="b"*64)


def answer():
    return dict(action="unchanged", program=None, conclusions={"sharpe":"active","wealth":"passive"})


class Transport:
    def __init__(self, *, output=None, usage=True, status="completed", fault=None, count=100, output_tokens=20, after_count=None):
        self.calls = []
        self.timeouts = []
        self.output_tokens, self.after_count = output_tokens, after_count
        self.output = output or p.canonical(answer()).decode()
        self.usage, self.status, self.fault, self.count = usage, status, fault, count

    def __call__(self, op, body, timeout, cancelled):
        self.calls.append(op)
        self.timeouts.append(timeout)
        n = len(self.calls)
        if op == "count":
            value = {"object":"response.input_tokens","input_tokens":self.count}
            if self.after_count:
                self.after_count()
        elif op == "access":
            value = {"id":p.MODEL,"object":"model"}
        else:
            value = dict(id="resp_mock"+str(n), model=p.MODEL, status=self.status,
                         service_tier="default", tools=[],
                         output=[dict(type="message", role="assistant", status="completed",
                                      content=[dict(type="output_text",text=self.output)])],
                         usage=dict(input_tokens=self.count,output_tokens=self.output_tokens,total_tokens=self.count+self.output_tokens,
                                    input_tokens_details={"cached_tokens":0},
                                    output_tokens_details={"reasoning_tokens":5}) if self.usage else None)
        raw = p.canonical(value)
        return dict(status=200, request_id="req_mock"+str(n),
                    raw=base64.b64encode(raw).decode(), fault=self.fault if op=="generate" else None,
                    latency_seconds=.01)


class ProviderTests(unittest.TestCase):
    def make(self, root, transport, **kwargs):
        t = tariff()
        values = dict(manifest_sha256="a"*64, slots=SLOTS, stage="development",
                      allocation_nanousd=p.maximum_exposure(2), authorization=authorization(),
                      risk_receipt=risk(), tariff=t, qualification=qualification(t),
                      transport=transport, clock=lambda:AT)
        values.update(kwargs)
        return p.Gateway(root, **values)

    def test_prompt_diff_contains_only_registered_feedback(self):
        shared = dict(starting_program=clean_program(),financial_specification="contract",
                      public_inputs=[1,2],ordinary_test_results={"ok":True},financial_verdict="failed")
        discrepancy = dict(date="2030-01-01",field="active.cash",observed=1,expected=2)
        a = p.prompt(shared, discrepancy, "verdict")
        b = p.prompt(shared, discrepancy, "dated")
        x, y = [json.loads(z.split("\n",1)[1]) for z in (a,b)]
        self.assertEqual(y.pop("first_dated_discrepancy"), discrepancy)
        self.assertEqual(x, y)
        self.assertNotIn("first_dated_discrepancy", a)
        clean = shared | {"financial_verdict": "passed"}
        self.assertEqual(p.prompt(clean, None, "verdict"), p.prompt(clean, None, "dated"))
        with self.assertRaises(ValueError):
            p.prompt(shared|{"hidden_inputs":[]}, discrepancy, "dated")

    def test_response_schema_and_separate_conclusions(self):
        self.assertTrue(p.response_format()["strict"])
        self.assertEqual(p.parse_answer(p.canonical(answer()).decode()), answer())
        edited = answer()|{"action":"replace","program":clean_program()}
        self.assertEqual(p.parse_answer(p.canonical(edited).decode()), edited)
        for bad in (answer()|{"program":clean_program()},
                    answer()|{"conclusions":{"sharpe":"active"}},
                    edited|{"program":{"shell":"rm"}}):
            with self.assertRaises((ValueError,KeyError,TypeError)):
                p.parse_answer(p.canonical(bad).decode())

    def test_exact_maximum_reservations_and_no_paid_import(self):
        self.assertEqual(p.RESERVATION, 4_096_000)
        self.assertEqual(p.maximum_exposure(12), 49_152_000)
        self.assertEqual(p.maximum_exposure(48), 196_608_000)
        self.assertEqual(p.maximum_exposure(60), 245_760_000)
        body = p.request("compact public input")
        self.assertEqual(body["model"],p.MODEL)
        self.assertEqual(body["max_output_tokens"],4096)
        self.assertEqual(body["tools"],[])
        with self.assertRaises(ValueError):
            p.request("x"*60000)

    def test_settle_valid_response_once_and_persist(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"private"
            tr=Transport()
            gateway=self.make(root,tr)
            self.assertEqual(gateway.call(SLOTS[0],"public"),answer())
            self.assertEqual(gateway.totals()["settled_nanousd"],20_000)
            with self.assertRaises(ValueError):
                gateway.call(SLOTS[0],"public")
            gateway.close()
            gateway=self.make(root,tr)
            self.assertEqual(gateway.totals()["settled_nanousd"],20_000)
            with self.assertRaises(ValueError):
                gateway.call(SLOTS[0],"public")
            self.assertEqual(tr.calls,["count","generate"])
            gateway.close()

    def test_unknown_usage_blocks_later_slots_across_restart(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"private"
            tr=Transport(usage=False)
            gateway=self.make(root,tr)
            with self.assertRaises(ValueError):
                gateway.call(SLOTS[0],"public")
            self.assertGreater(gateway.totals()["held_nanousd"],0)
            self.assertEqual(gateway.records()[0]["state"],"unknown")
            self.assertIn("transport",gateway.records()[0])
            gateway.close()
            gateway=self.make(root,tr)
            with self.assertRaises(ValueError):
                gateway.call(SLOTS[1],"public")
            self.assertEqual(tr.calls,["count","generate"])
            gateway.close()

    def test_billed_malformed_and_incomplete_keeps_usage_and_response(self):
        for tr in (Transport(output="{bad"),Transport(status="incomplete")):
            with self.subTest(kind=tr.status),tempfile.TemporaryDirectory() as temp:
                gateway=self.make(Path(temp)/"private",tr)
                with self.assertRaises(ValueError):
                    gateway.call(SLOTS[0],"public")
                rec=gateway.records()[0]
                self.assertEqual(rec["state"],"invalid_response")
                self.assertEqual(rec["settled_nanousd"],20_000)
                self.assertIn("response",rec)
                self.assertIn("usage",rec)
                self.assertEqual(gateway.totals()["held_nanousd"],0)
                gateway.close()

    def test_count_bound_cancellation_and_budget_exhaustion(self):
        with tempfile.TemporaryDirectory() as temp:
            tr=Transport(count=8193)
            gateway=self.make(Path(temp)/"private",tr)
            with self.assertRaises(ValueError):
                gateway.call(SLOTS[0],"public")
            self.assertEqual(tr.calls,["count"])
            self.assertEqual(gateway.records()[0]["state"],"confirmed_unsent")
            self.assertEqual(gateway.totals()["held_nanousd"],0)
            gateway.close()
        with tempfile.TemporaryDirectory() as temp:
            tr=Transport()
            gateway=self.make(Path(temp)/"private",tr,cancelled=lambda:True)
            with self.assertRaises(ValueError):
                gateway.call(SLOTS[0],"public")
            self.assertEqual(tr.calls,[])
            gateway.close()
        with tempfile.TemporaryDirectory() as temp:
            auth=authorization()|{"authorized_new_nanousd":1}
            gateway=self.make(Path(temp)/"private",Transport(),authorization=auth,allocation_nanousd=1)
            with self.assertRaises(ValueError):
                gateway.call(SLOTS[0],"public")
            self.assertEqual(gateway.totals()["attempts"],0)
            gateway.close()

    def test_fail_closed_authorization_prices_access_and_risk(self):
        for replacement in ({"authorization":{}},{"risk_receipt":risk()|{"passed":False}},
                            {"qualification":qualification(tariff())|{"available":False}},
                            {"tariff":tariff()|{"rates":{}}},
                            {"clock":lambda:datetime(2027,1,1,tzinfo=timezone.utc)}):
            with self.subTest(keys=list(replacement)),tempfile.TemporaryDirectory() as temp:
                with self.assertRaises((ValueError,KeyError)):
                    self.make(Path(temp)/"private",Transport(),**replacement)

    def test_readonly_access_has_no_count_or_generation(self):
        t=tariff()
        tr=Transport()
        with patch.dict("os.environ", {"OPENAI_PROJECT_ID":"proj_mock"}):
            q=p.check_access(t,transport=tr,clock=lambda:AT)
        self.assertEqual(tr.calls,["access"])
        self.assertEqual(q["evidence_kind"],"offline_mock")

    def audit(self, gateway):
        rec = gateway.records()[0]
        return receipt.check_record(rec, {"slot":rec["slot"], "request_sha256":rec["request_sha256"]},
                                    rec["reserved_nanousd"], rec["settled_nanousd"],
                                    int(rec["generation_dispatched"]), rec["state"])

    def test_output_4096_exact_worst_case_and_independent_repricing(self):
        with tempfile.TemporaryDirectory() as temp:
            tr = Transport(count=8192, output_tokens=4096)
            g = self.make(Path(temp)/"private", tr)
            self.assertEqual(g.call(SLOTS[0], "public"), answer())
            self.assertEqual(g.records()[0]["reserved_nanousd"], 4_096_000)
            self.assertEqual(self.audit(g)["settled_nanousd"], 8192*100+4096*500)
            rec = g.records()[0]
            rec["usage"]["output_tokens"] = 4095
            with self.assertRaisesRegex(ValueError, "independent_settlement"):
                receipt.check_record(rec, {"slot":rec["slot"],"request_sha256":rec["request_sha256"]},
                                     rec["reserved_nanousd"],rec["settled_nanousd"],1,rec["state"])
            g.close()

    def test_worst_cache_write_charge_hits_reservation_exactly(self):
        class WorstCase(Transport):
            def __call__(self, op, body, timeout, cancelled):
                result=super().__call__(op, body, timeout, cancelled)
                if op == "generate":
                    value=json.loads(base64.b64decode(result["raw"]))
                    value["usage"]["input_tokens_details"]={"cached_tokens":0,
                        "cache_write_tokens":8192,"cache_write_tokens_details":{"ttl_12h_tokens":8192}}
                    result["raw"]=base64.b64encode(p.canonical(value)).decode()
                return result
        with tempfile.TemporaryDirectory() as temp:
            g=self.make(Path(temp)/"private",WorstCase(count=8192,output_tokens=4096))
            g.call(SLOTS[0],"public")
            self.assertEqual(self.audit(g)["settled_nanousd"],4_096_000)
            self.assertEqual(g.totals()["held_nanousd"],0)
            g.close()

    def test_expired_rate_and_access_after_count_stop_generation(self):
        for field in ("tariff", "qualification"):
            with self.subTest(field=field),tempfile.TemporaryDirectory() as temp:
                g_holder=[]
                def expire():
                    getattr(g_holder[0],field)["expires_at"]=AT.isoformat()
                tr=Transport(after_count=expire)
                g=self.make(Path(temp)/"private",tr)
                g_holder.append(g)
                with self.assertRaises(ValueError):g.call(SLOTS[0],"public")
                self.assertEqual(tr.calls,["count"])
                self.assertFalse(g.records()[0]["generation_dispatched"])
                g.close()

    def test_4097_unknown_and_incomplete_billing_no_retry(self):
        for tr in (Transport(output_tokens=4097), Transport(usage=False), Transport(status="incomplete",output_tokens=4096)):
            with self.subTest(kind=tr.status, tokens=tr.output_tokens), tempfile.TemporaryDirectory() as temp:
                g = self.make(Path(temp)/"private", tr)
                with self.assertRaises(ValueError): g.call(SLOTS[0], "public")
                audited = self.audit(g)
                if tr.status == "incomplete":
                    self.assertEqual(audited["settled_nanousd"], 100*100+4096*500)
                    self.assertEqual(audited["held_nanousd"], 0)
                else:
                    self.assertEqual(audited["held_nanousd"],100*250+4096*500)
                    with self.assertRaises(ValueError): g.call(SLOTS[1], "public")
                with self.assertRaises(ValueError): g.call(SLOTS[0], "public")
                self.assertEqual(tr.calls,["count","generate"])
                g.close()

    def test_cutoff_and_stage_deadline_before_each_dispatch(self):
        from datetime import timedelta
        # Qualification timestamps must cover the boundary under test.
        at = p.HARD_CUTOFF-timedelta(seconds=2)
        for move, expected in ((timedelta(seconds=2), ["count"]), (timedelta(seconds=3), ["count"])):
            now = [at]
            t = receipt_from_saved(html_fixture(), JS_FIXTURE, verified_at=at)
            q = qualification(t)|{"verified_at":at.isoformat()}
            tr = Transport(after_count=lambda:now.__setitem__(0, at+move))
            with tempfile.TemporaryDirectory() as temp:
                g = self.make(Path(temp)/"private", tr, clock=lambda:now[0],tariff=t,qualification=q)
                with self.assertRaisesRegex(ValueError,"hard_cutoff"): g.call(SLOTS[0], "public")
                self.assertEqual(tr.calls,expected)
                self.assertTrue(all(0 < n <= 2 for n in tr.timeouts))
                self.assertFalse(g.records()[0]["generation_dispatched"])
                self.assertEqual(self.audit(g)["settled_nanousd"],0)
                g.close()
        for at in (p.HARD_CUTOFF,p.HARD_CUTOFF+timedelta(microseconds=1)):
            with tempfile.TemporaryDirectory() as temp:
                tr=Transport()
                with self.assertRaisesRegex(ValueError,"hard_cutoff"):
                    self.make(Path(temp)/"private",tr,clock=lambda:at)
                self.assertEqual(tr.calls,[])
        mono=[0]
        with tempfile.TemporaryDirectory() as temp:
            tr=Transport(after_count=lambda:mono.__setitem__(0,p.MAX_SECONDS))
            g=self.make(Path(temp)/"private",tr,monotonic=lambda:mono[0])
            with self.assertRaisesRegex(ValueError,"deadline"): g.call(SLOTS[0],"public")
            self.assertEqual(tr.calls,["count"])
            g.close()

    def test_gateway_rejects_grants_above_100_dollars_and_accepts_lower_grant(self):
        for amount in (100_000_000_001, 10**15, True, 100_000_000_000.0):
            with self.subTest(amount=amount),tempfile.TemporaryDirectory() as temp:
                tr=Transport()
                with self.assertRaisesRegex(ValueError,"maximum_cumulative_grant"):
                    self.make(Path(temp)/"private",tr,authorization=authorization()|{
                        "authorized_cumulative_nanousd":amount})
                self.assertEqual(tr.calls,[])
        for amount in (risk()["total_exposure_nanousd"]+p.maximum_exposure(2),100_000_000_000):
            with self.subTest(valid=amount),tempfile.TemporaryDirectory() as temp:
                g=self.make(Path(temp)/"private",Transport(),authorization=authorization()|{
                    "authorized_cumulative_nanousd":amount})
                self.assertEqual(g.call(SLOTS[0],"public"),answer())
                g.close()

    def test_preflight_timeout_is_unsent_and_transport_timeout_is_held(self):
        for phase in ("qualification", "generation"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as temp:
                tr=Transport()
                checks=[]
                def guard():
                    checks.append(True)
                    if phase == "qualification" and len(checks)==3:
                        raise TimeoutError("metadata timeout before generation")
                class Ambiguous(Transport):
                    def __call__(self, op, body, timeout, cancelled):
                        if op == "generate":
                            self.calls.append(op)
                            raise TimeoutError("generation transport entered")
                        return super().__call__(op,body,timeout,cancelled)
                if phase == "generation": tr=Ambiguous()
                g=self.make(Path(temp)/"private",tr,risk_guard=guard)
                with self.assertRaises(TimeoutError):g.call(SLOTS[0],"public")
                rec=g.records()[0]
                self.assertEqual(len(checks),3)  # init, count, generation only
                if phase == "qualification":
                    self.assertEqual(tr.calls,["count"])
                    self.assertFalse(rec["generation_dispatched"])
                    self.assertEqual(rec["state"],"confirmed_unsent")
                    self.assertEqual(self.audit(g)["settled_nanousd"],0)
                    self.assertEqual(g.totals()["held_nanousd"],0)
                else:
                    self.assertEqual(tr.calls,["count","generate"])
                    self.assertTrue(rec["generation_dispatched"])
                    self.assertEqual(rec["state"],"unknown")
                    self.assertEqual(self.audit(g)["held_nanousd"],2_073_000)
                    with self.assertRaises(ValueError):g.call(SLOTS[1],"public")
                    self.assertEqual(tr.calls,["count","generate"])
                g.close()

    def test_local_cancel_after_intent_before_transport_is_confirmed_unsent(self):
        with tempfile.TemporaryDirectory() as temp:
            tr=Transport()
            g=self.make(Path(temp)/"private",tr)
            original=g._save
            cancelled=[False]
            def save(record):
                original(record)
                if record["state"]=="dispatched":cancelled[0]=True
            g._save=save
            g.cancelled=lambda:cancelled[0]
            with self.assertRaisesRegex(ValueError,"cancelled"):g.call(SLOTS[0],"public")
            self.assertEqual(tr.calls,["count"])
            self.assertEqual(g.records()[0]["state"],"confirmed_unsent")
            self.assertEqual(self.audit(g)["settled_nanousd"],0)
            g.close()

    def test_fresh_risk_gate_before_generation_and_stage_caps(self):
        calls=[]
        def risk_guard():
            calls.append(True)
            if len(calls)==3: raise ValueError("fresh inventory blocks dispatch")
        with tempfile.TemporaryDirectory() as temp:
            tr=Transport()
            g=self.make(Path(temp)/"private",tr,risk_guard=risk_guard)
            with self.assertRaisesRegex(ValueError,"fresh inventory"):g.call(SLOTS[0],"public")
            self.assertEqual(tr.calls,["count"])
            g.close()
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError,"registered_slots"):
                self.make(Path(temp)/"private",Transport(),slots=[str(i) for i in range(13)])



if __name__ == "__main__":
    unittest.main()
