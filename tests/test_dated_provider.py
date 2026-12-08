"""Bounded provider replay with mocked metadata, token counts and billed envelopes."""
import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.dated_discrepancy import provider as p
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
    def __init__(self, *, output=None, usage=True, status="completed", fault=None, count=100):
        self.calls = []
        self.output = output or p.canonical(answer()).decode()
        self.usage, self.status, self.fault, self.count = usage, status, fault, count

    def __call__(self, op, body, timeout, cancelled):
        self.calls.append(op)
        n = len(self.calls)
        if op == "count":
            value = {"object":"response.input_tokens","input_tokens":self.count}
        elif op == "access":
            value = {"id":p.MODEL,"object":"model"}
        else:
            value = dict(id="resp_mock"+str(n), model=p.MODEL, status=self.status,
                         service_tier="default", tools=[],
                         output=[dict(type="message", role="assistant", status="completed",
                                      content=[dict(type="output_text",text=self.output)])],
                         usage=dict(input_tokens=self.count,output_tokens=20,total_tokens=self.count+20,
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
        self.assertEqual(p.RESERVATION, 2_560_000)
        self.assertEqual(p.maximum_exposure(12), 30_720_000)
        self.assertEqual(p.maximum_exposure(48), 122_880_000)
        self.assertEqual(p.maximum_exposure(60), 153_600_000)
        body = p.request("compact public input")
        self.assertEqual(body["model"],p.MODEL)
        self.assertEqual(body["max_output_tokens"],1024)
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


if __name__ == "__main__":
    unittest.main()
