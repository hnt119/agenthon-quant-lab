"""Offline checks of the shared two-model limit, transport and restart behavior."""
import base64
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import json
import multiprocessing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import run_feedback_comparison as launch


def public_case():
    return dict(id="public-only", family="bps_fee", classification="defective",
        inputs=dict(cash="1000", notional="200", fee_bps="25"),
        program=dict(operation="bps_fee", rule="percent"))


def public_roster():
    return [dict(public_case(), id="public-only-" + str(i)) for i in range(20)]


def envelope(model, serial=0, malformed=False, incomplete=False):
    result = dict(operation="bps_fee", rule="bps", classification="defective", abstain=False)
    if malformed:
        result["extra"] = True
    return launch.p.canonical(dict(model=model, id="resp_" + str(serial), service_tier="default",
        status="incomplete" if incomplete else "completed", output=[dict(type="message", role="assistant",
        status="completed", content=[dict(type="output_text", text=json.dumps(result))])],
        usage=dict(input_tokens=600, output_tokens=40, total_tokens=640,
            input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))


def reply(raw, request_id="req_public", status=200, fault=None):
    return dict(status=status, request_id=request_id, raw=base64.b64encode(raw).decode(),
        fault=fault, latency_seconds=.01)


class ComparisonLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = launch.protocol.load_manifest()
        self.ledger = launch.AggregateLedger(self.root / "ledger.sqlite", 20_000_000_000, self.manifest)
        self.addCleanup(self.ledger.close)
        (self.root / "slots").mkdir()

    def test_exact_whole_campaign_ceiling_and_per_model_prices(self):
        self.assertEqual(launch.maximum_exposure(self.manifest), 6_945_120_000)
        self.ledger.reserve("luna", "gpt-6-luna", 10000)
        self.ledger.reserve("sol", "gpt-6.2-sol", 10000)
        self.assertEqual(self.ledger.totals()["held_nanousd"], 57_876_000)
        usage = dict(input_tokens=10000, output_tokens=512, cached_input_tokens=0)
        self.assertEqual(self.ledger.settle("luna", usage), 1_256_000)
        self.assertEqual(self.ledger.settle("sol", usage), 25_120_000)
        self.assertEqual(self.ledger.totals()["held_nanousd"], 0)

    def test_joint_cap_and_per_model_inventory_survive_restart(self):
        path = self.root / "small.sqlite"
        db = launch.AggregateLedger(path, 2_756_000, self.manifest)
        db.reserve("a", "gpt-6-luna", 10000)
        with self.assertRaisesRegex(ValueError, "aggregate_budget"):
            db.reserve("b", "gpt-6.2-sol", 0)
        db.close()
        db = launch.AggregateLedger(path, 2_756_000, self.manifest)
        try:
            self.assertEqual(db.totals()["held_nanousd"], 2_756_000)
            with self.assertRaisesRegex(ValueError, "aggregate_budget"):
                db.reserve("b", "gpt-6-luna", 0)
            with self.assertRaisesRegex(ValueError, "ledger_identity"):
                launch.AggregateLedger(path, 20_000_000_000, self.manifest)
        finally:
            db.close()
        for i in range(120):
            self.ledger.reserve("l" + str(i), "gpt-6-luna", 0)
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.ledger.reserve("l121", "gpt-6-luna", 0)
        self.ledger.reserve("s1", "gpt-6.2-sol", 0)

    def slot(self, model):
        return next(row for row in launch.protocol.expected_slots(public_roster(), self.manifest) if row["model"] == model)

    def run_slot(self, model, raw=None, fault=None):
        slot = self.slot(model)
        def transport(op, body, timeout, cancelled):
            if op == "count":
                return reply(launch.p.canonical(dict(object="response.input_tokens", input_tokens=600)))
            self.assertEqual(self.ledger.totals()["requests_reserved"], 1)
            if fault:
                raise fault
            return reply(raw or envelope(model), "req_" + model.replace(".", "").replace("-", ""))
        return launch.run_slot(slot, launch.protocol.request(public_case(), slot["condition"], model), "bps_fee",
            self.root, self.ledger, transport, lambda: 10, lambda: False, "scripted_mock")

    def test_invalid_semantics_and_incomplete_settle_known_usage(self):
        for malformed, incomplete in ((True, False), (False, True)):
            with self.subTest(malformed=malformed, incomplete=incomplete), TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "slots").mkdir()
                db = launch.AggregateLedger(root / "ledger.sqlite", 20_000_000_000, self.manifest)
                slot = self.slot("gpt-6.2-sol")
                def transport(op, *args):
                    raw = (launch.p.canonical(dict(object="response.input_tokens", input_tokens=600)) if op == "count"
                           else envelope("gpt-6.2-sol", malformed=malformed, incomplete=incomplete))
                    return reply(raw)
                try:
                    r = launch.run_slot(slot, launch.protocol.request(public_case(), slot["condition"], slot["model"]),
                        "bps_fee", root, db, transport, lambda: 10, lambda: False, "scripted_mock")
                    self.assertEqual(r["status"], "invalid_response")
                    self.assertEqual(db.totals()["held_nanousd"], 0)
                    self.assertEqual(db.totals()["settled_nanousd"], 1_600_000)
                finally:
                    db.close()

    def test_unknown_usage_wrong_model_or_tier_hold_and_never_retry(self):
        raw = json.loads(envelope("gpt-6.2-sol"))
        raw["service_tier"] = "priority"
        r = self.run_slot("gpt-6.2-sol", launch.p.canonical(raw))
        self.assertEqual(r["status"], "unknown")
        held = self.ledger.totals()["held_nanousd"]
        self.assertGreater(held, 0)
        slot = self.slot("gpt-6.2-sol")
        again = launch.run_slot(slot, {}, "bps_fee", self.root, self.ledger,
            lambda *a: self.fail("uncertain request retried"), lambda: 10, lambda: False, "scripted_mock")
        self.assertEqual(again, r)
        self.assertEqual(self.ledger.totals()["held_nanousd"], held)
        for change in (dict(model="wrong"), dict(usage=None)):
            body = {**json.loads(envelope("gpt-6-luna")), **change}
            with self.assertRaises(ValueError):
                launch.priced_response(launch.p.canonical(body), 200, "gpt-6-luna")

    def test_unknown_timeout_keeps_durable_reservation(self):
        r = self.run_slot("gpt-6-luna", fault=TimeoutError())
        self.assertEqual(r["status"], "unknown")
        slot = self.slot("gpt-6-luna")
        self.assertEqual(launch.run_slot(slot, {}, "bps_fee", self.root, self.ledger,
            lambda *a: self.fail("retry"), lambda: 10, lambda: False, "scripted_mock")["status"], "unknown")

    def test_duplicate_provider_response_cannot_settle_second_slot(self):
        for rid, model in (("a", "gpt-6-luna"), ("b", "gpt-6.2-sol")):
            self.ledger.reserve(rid, model, 600)
        launch.recover(envelope("gpt-6-luna"), "bps_fee", self.ledger, "a", 200, "gpt-6-luna", "req_a")
        with self.assertRaisesRegex(ValueError, "duplicate_provider"):
            launch.recover(envelope("gpt-6.2-sol"), "bps_fee", self.ledger, "b", 200, "gpt-6.2-sol", "req_b")
        self.assertGreater(self.ledger.totals()["held_nanousd"], 0)

    def test_compact_response_and_byte_boundaries(self):
        for model in launch.MODELS:
            raw = envelope(model)
            for size in (131071, 131072):
                self.assertEqual(launch.priced_response(raw + b" "*(size-len(raw)), 200, model)[0]["model"], model)
            for bad in (b"", raw + b" "*(131073-len(raw)), raw[:-3]):
                with self.assertRaises(ValueError):
                    launch.priced_response(bad, 200, model)


class ComparisonCampaignTests(unittest.TestCase):
    def test_both_metadata_before_generation_and_no_duplicate_restart(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = launch.protocol.load_manifest()
            now = datetime(2026, 12, 2, tzinfo=timezone.utc)
            auth = dict(expires_utc=(now + timedelta(days=1)).isoformat())
            for name in ("manifest", "authorization", "qualification", "references", "prices", "overlap"):
                path = root / (name + ".json")
                path.write_text(json.dumps(dict(valid_until_utc=auth["expires_utc"])))
            args = SimpleNamespace(live=False, manifest=root/"manifest.json", manifest_sha256="a"*64,
                bundle=root, out=root/"campaign", authorization=root/"authorization.json",
                qualification=root/"qualification.json", references=root/"references.json", prices=root/"prices.json",
                overlap=root/"overlap.json", authorize_usd="20", project_id="proj_dummy", key_env="UNSET_DUMMY", cancel_file=root/"stop")
            calls = []
            serial = [0]
            def factory(model, project, keyenv):
                def transport(op, body, timeout, cancelled):
                    calls.append((model, op))
                    if op == "access":
                        raw = launch.p.canonical(dict(id=model, object="model", created=1, owned_by="openai"))
                    elif op == "count":
                        raw = launch.p.canonical(dict(object="response.input_tokens", input_tokens=600))
                    else:
                        self.assertEqual({m for m, kind in calls if kind == "access"}, set(launch.MODELS))
                        serial[0] += 1
                        raw = envelope(model, serial[0])
                    return reply(raw, "req_" + str(len(calls)))
                return transport
            patches = (patch.object(launch, "gate", return_value=(manifest, auth, 20_000_000_000)),
                       patch.object(launch.p, "load_cases", return_value=public_roster()))
            with patches[0], patches[1]:
                first = launch.launch(args, factory, clock=lambda: now)
                self.assertEqual(len(first["records"]), 240)
                self.assertTrue(all(r["status"] == "complete" for r in first["records"]))
                self.assertEqual(first["mode"], "scripted_mock")
                go = json.loads((args.out / "go.json").read_bytes())
                self.assertEqual(set(go["access_sha256"]), set(launch.MODELS))
                self.assertEqual(go["implementation"], launch.implementation_identity())
                self.assertEqual(first["actual_model_calls"], 0)
                self.assertEqual(first["actual_paid_usd"], 0)
                self.assertTrue(all(r["model_calls"] == 0 for r in first["records"]))
                before = len(calls)
                second = launch.launch(args, factory, clock=lambda: now)
                self.assertEqual(len(calls), before)
                self.assertEqual(first["ledger"], second["ledger"])
                (root/"stop").touch()
                launch.launch(args, factory, clock=lambda: now)
                self.assertEqual(len(calls), before)
                # Original deadline survives a restart after it has elapsed.
                launch.launch(args, factory, clock=lambda: now+timedelta(hours=2))
                self.assertEqual(len(calls), before)

    def test_second_metadata_http_error_stops_before_counts_and_survives_restart(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = launch.protocol.load_manifest()
            now = datetime(2026, 12, 2, tzinfo=timezone.utc)
            expiry = (now + timedelta(days=1)).isoformat()
            for name in ("manifest", "authorization", "qualification", "references", "prices", "overlap"):
                (root / (name + ".json")).write_text(json.dumps(dict(valid_until_utc=expiry)))
            args = SimpleNamespace(live=False, manifest=root/"manifest.json", manifest_sha256="a"*64,
                bundle=root, out=root/"campaign", authorization=root/"authorization.json",
                qualification=root/"qualification.json", references=root/"references.json", prices=root/"prices.json",
                overlap=root/"overlap.json", authorize_usd="20", project_id="proj_dummy", key_env="UNSET_DUMMY", cancel_file=root/"stop")
            calls = []
            def factory(model, *args):
                def transport(op, *args):
                    calls.append((model, op))
                    self.assertEqual(op, "access")
                    if model == launch.MODELS[1]:
                        return reply(b'{"private_provider_detail":"must not appear"}', status=403, fault="http_non_success")
                    return reply(launch.p.canonical(dict(id=model, object="model", created=1, owned_by="openai")))
                return transport
            with patch.object(launch, "gate", return_value=(manifest, dict(expires_utc=expiry), 20_000_000_000)), \
                 patch.object(launch.p, "load_cases", return_value=public_roster()):
                result = launch.launch(args, factory, clock=lambda: now)
                self.assertEqual(result["stop"], dict(stage="access", reason="project_access", http_status=403))
                self.assertEqual(result["ledger"]["requests_reserved"], 0)
                self.assertNotIn("private_provider_detail", json.dumps(result))
                self.assertEqual(len(calls), 2)
                result = launch.launch(args, factory, clock=lambda: now)
                self.assertEqual(result["stop"]["reason"], "uncertain_access_not_retried")
                self.assertEqual(len(calls), 2)

    def test_overlap_recheck_rejects_a_new_prior_dispatch(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            prior = root / "prior"
            observation = root / "overlap.json"
            packet = dict(status="passed", generation_dispatches=0, settled_nanousd=0,
                held_nanousd=0, previous_manifest_sha256=launch.protocol.load_manifest()["previous_manifest_sha256"],
                roots=[dict(path=str(prior), campaign_sha256=None)])
            observation.write_text(json.dumps(packet))
            observation.chmod(0o600)
            launch.verify_overlap(observation, launch.protocol.load_manifest())
            prior.mkdir()
            (prior / "campaign.json").write_text(json.dumps(dict(mode="live")))
            with self.assertRaisesRegex(ValueError, "overlapping_campaign_appeared"):
                launch.verify_overlap(observation, launch.protocol.load_manifest())
            packet["roots"][0]["campaign_sha256"] = launch.p.digest((prior / "campaign.json").read_bytes())
            observation.write_text(json.dumps(packet))
            with self.assertRaisesRegex(ValueError, "overlapping_live_campaign"):
                launch.verify_overlap(observation, launch.protocol.load_manifest())
            (prior / "campaign.json").write_text(json.dumps(dict(mode="scripted_mock")))
            packet["roots"][0]["campaign_sha256"] = launch.p.digest((prior / "campaign.json").read_bytes())
            observation.write_text(json.dumps(packet))
            self.assertEqual(launch.verify_overlap(observation, launch.protocol.load_manifest())["generation_dispatches"], 0)

    def test_shared_transport_routes_each_metadata_lookup_to_its_model(self):
        calls = []
        class Socket:
            def settimeout(self, value):
                pass
        class Response:
            status = 200
            def getheader(self, name, default=""):
                return "req_mock"
            def read(self, count):
                value, self.remaining = self.remaining[:count], self.remaining[count:]
                return value
        class Connection:
            def __init__(self, origin, **kwargs):
                self.sock = Socket()
                self.origin = origin
            def connect(self):
                pass
            def request(self, method, route, body=None, headers=None):
                calls.append((self.origin, method, route, body))
            def getresponse(self):
                result = Response()
                result.remaining = b"{}"
                return result
            def close(self):
                pass
        class Writer:
            def send_bytes(self, value):
                self.value = json.loads(value)
            def close(self):
                pass
        for model in launch.MODELS:
            writer = Writer()
            # Calling the worker inline for this test requires restoring the
            # local module variable that normally lives only in a child process.
            with patch.object(launch.previous.pilot, "MODEL", launch.p.MODEL), \
                 patch.object(launch.previous.http.client, "HTTPSConnection", Connection), \
                 patch.object(launch.previous, "trust_context", return_value=object()):
                launch.network_child(writer, model, "access", None, "fake", "proj_fake", 10)
            self.assertEqual(calls[-1], ("api.openai.com", "GET", "/v1/models/" + model, None))
            self.assertIsNone(writer.value["fault"])

    def test_worker_is_spawn_importable_without_network(self):
        process = multiprocessing.get_context("spawn").Process(target=getattr, args=(launch.network_child, "__name__"))
        process.start()
        try:
            process.join(timeout=10)
            self.assertEqual(process.exitcode, 0)
        finally:
            if process.is_alive():
                process.terminate()
                process.join(timeout=2)
            process.close()


if __name__ == "__main__":
    unittest.main()
