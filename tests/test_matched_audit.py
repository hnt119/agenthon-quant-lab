"""Mutation tests for the private, read-only provider/evidence join."""
import base64
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from workflow_lab import matched_audit as audit
from workflow_lab import matched_cases as engine
from workflow_lab import matched_runner as runner
from workflow_lab import matched_score as score
from workflow_lab import matched_transport as transport


class PublicProvider:
    def __init__(self, *, bad_usage=False, failure_turn=None, incomplete_turn=None):
        self.serial = 0
        self.bad_usage = bad_usage
        self.failure_turn = failure_turn
        self.incomplete_turn = incomplete_turn

    def __call__(self, kind, body, timeout, cancelled):
        if kind == "count":
            value = dict(object="response.input_tokens", input_tokens=500)
        else:
            self.serial += 1
            if self.serial == self.failure_turn:
                raise TimeoutError()
            key, field = next(iter(body["text"]["format"]["schema"]["properties"].items()))
            choice = "KEEP" if key == "edit" else field["enum"][0]
            value = dict(model="gpt-6-luna", id="resp_audit_"+str(self.serial), service_tier="default",
                status="incomplete" if self.serial == self.incomplete_turn else "completed",
                output=[dict(type="message", role="assistant", status="completed", content=[dict(type="output_text", text=json.dumps({key: choice}))])],
                usage=dict(input_tokens=500, output_tokens=20, total_tokens=520,
                    input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0)))
            if self.bad_usage:
                value["usage"] = None
        raw = transport.canonical(value)
        return dict(status=200, request_id="req_audit_"+kind+str(self.serial), raw=base64.b64encode(raw).decode(), fault=None, latency_seconds=.01)


class MatchedAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cases = engine.make_packet(sha256(b"PUBLIC AUDIT DEVELOPMENT ONLY").digest())
        self.manifest = dict(study_id="matched-financial-repair-v1", model="gpt-6-luna",
            limits=audit.LIMITS, arms=list(runner.ARMS), repetitions=2, families=8,
            private_packet_sha256=score.digest(self.cases), price_sha256="b"*64)
        self.digest = score.digest(self.manifest)
        self.at = datetime(2026, 12, 3, tzinfo=timezone.utc)
        self.expiry = (self.at+timedelta(hours=1)).isoformat()

    def capture(self, provider=None, *, arm_count=1):
        service = transport.make_mock_dispatch(self.root, provider or PublicProvider(), project_id="proj_public_fixture",
            allocation_nanousd=505728000, deadline_utc=self.expiry, manifest_sha256=self.digest,
            price_receipt_sha256="b"*64, clock=lambda: self.at)
        self.addCleanup(service.close)
        (self.root/"launch.json").write_bytes(audit.canonical(dict(manifest_sha256=self.digest,
            mode="scripted_mock", opened_utc=self.at.isoformat(), deadline_utc=self.expiry,
            project_sha256=audit.digest(b"proj_public_fixture"))))
        records = []
        for case, arm, repetition in audit.assignment_order(self.cases)[:arm_count]:
            record = runner.run_arm(case, arm, repetition, self.manifest, service, clock=lambda: 0.)
            records.append(record)
            if record["stop_dispatch"]:
                break
        return records

    def check(self, records):
        return audit.audit(self.root, records, self.manifest, self.digest, cases=self.cases)

    def test_complete_record_and_four_arms_replay_without_private_export(self):
        records = self.capture(arm_count=4)
        result = self.check(records)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["attempted_turns"], 12)
        self.assertEqual(result["records_sha256"], score.digest(records))
        self.assertEqual(result["mode"], "scripted_mock")
        self.assertTrue(result["equivalent_caps"] and result["authenticated_records"])
        for case in self.cases:
            self.assertNotIn(case["id"], json.dumps(result))

    def test_unknown_generation_keeps_held_reservation_and_exact_stop(self):
        records = self.capture(PublicProvider(failure_turn=2))
        result = self.check(records)
        self.assertEqual(result["attempted_turns"], 2)
        self.assertGreater(result["held_nanousd"], 0)
        self.assertEqual(records[0]["status"], "unknown")

    def test_unknown_usage_and_incomplete_answers_keep_their_distinct_accounting(self):
        records = self.capture(PublicProvider(incomplete_turn=1))
        result = self.check(records)
        self.assertEqual(result["held_nanousd"], 0)
        self.assertGreater(result["settled_nanousd"], 0)
        self.assertEqual(records[0]["status"], "invalid_response")

    def test_unknown_usage_is_preserved_as_unsettled_exposure(self):
        records = self.capture(PublicProvider(bad_usage=True))
        result = self.check(records)
        self.assertEqual(result["settled_nanousd"], 0)
        self.assertGreater(result["held_nanousd"], 0)

    def test_changed_provider_registry_and_added_raw_file_are_rejected(self):
        records = self.capture()
        first = records[0]["turns"][0]
        folder = self.root/"provider-dispatch"/"operations"/audit.digest(first["operation_id"].encode())
        extra = folder/"orphan-response.bin"
        extra.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "unexpected_operation_file"):
            self.check(records)
        extra.unlink()
        connection = sqlite3.connect(self.root/"provider-dispatch"/"reservations.sqlite")
        connection.execute("UPDATE provider_ids SET raw_sha='modified' WHERE kind='response'")
        connection.commit(); connection.close()
        with self.assertRaisesRegex(ValueError, "provider_registry_join"):
            self.check(records)

    def test_request_and_model_only_substitution_is_rejected(self):
        records = self.capture()
        for mutation in (lambda rows: rows[0]["turns"][0]["request"].update(model="another"),
                         lambda rows: rows[0].update(repetition=2),
                         lambda rows: rows[0]["turns"][0]["request"]["input"][0].update(content="private label")):
            changed = deepcopy(records)
            mutation(changed)
            with self.assertRaises(ValueError):
                self.check(changed)

    def test_corrupted_raw_bytes_latency_or_ledger_is_rejected(self):
        records = self.capture()
        first = records[0]["turns"][0]
        folder = self.root/"provider-dispatch"/"operations"/audit.digest(first["operation_id"].encode())
        raw_path = folder/"response.bin"
        original = raw_path.read_bytes()
        raw_path.write_bytes(original+b" ")
        with self.assertRaisesRegex(ValueError, "raw_response_hash"):
            self.check(records)
        raw_path.write_bytes(original)
        meta_path = folder/"transport.json"
        original_meta = meta_path.read_bytes()
        meta = json.loads(original_meta); meta["latency_seconds"] = 7.
        meta_path.write_bytes(audit.canonical(meta))
        with self.assertRaisesRegex(ValueError, "provider_metadata"):
            self.check(records)
        meta_path.write_bytes(original_meta)
        connection = sqlite3.connect(self.root/"provider-dispatch"/"reservations.sqlite")
        connection.execute("UPDATE calls SET settled=settled+1 WHERE id=?", (first["operation_id"],)); connection.commit(); connection.close()
        with self.assertRaisesRegex(ValueError, "ledger_receipt_join"):
            self.check(records)

    def test_orphan_after_interruption_is_rejected_explicitly(self):
        records = self.capture(arm_count=2)
        with self.assertRaisesRegex(ValueError, "orphan_or_unjoined_operation"):
            self.check(records[:1])

    def test_prefix_audit_keeps_single_interrupted_session_unscored(self):
        records = self.capture(arm_count=2)
        result = audit.audit_prefix(self.root, records[:1], self.manifest, self.digest, cases=self.cases)
        self.assertEqual(result["arm_records"], 1)
        self.assertEqual(result["unscored_tail"], dict(operation_count=3, generations_reserved=3,
            scope="exposure_only_unscored", arm_outcome_inferred=False))
        self.assertEqual(result["settled_nanousd"], 6*60000)
        with self.assertRaisesRegex(ValueError, "tail_operation_bound|tail_must_be_next_single_session"):
            audit.audit_prefix(self.root, [], self.manifest, self.digest, cases=self.cases)

    def test_prefix_audit_can_preserve_zero_finished_arms_and_a_held_tail(self):
        records = self.capture(PublicProvider(failure_turn=2))
        result = audit.audit_prefix(self.root, [], self.manifest, self.digest, cases=self.cases)
        self.assertEqual(result["arm_records"], 0)
        self.assertEqual(result["unscored_tail"]["operation_count"], 2)
        self.assertEqual(result["settled_nanousd"], 60000)
        self.assertGreater(result["held_nanousd"], 0)
        self.assertFalse(result["unscored_tail"]["arm_outcome_inferred"])
        with self.assertRaisesRegex(ValueError, "record_count"):
            audit.audit(self.root, [], self.manifest, self.digest, cases=self.cases)

    def test_mock_promotion_and_changed_private_packet_are_rejected(self):
        records = self.capture()
        changed = deepcopy(records)
        changed[0]["mode"] = "live"
        with self.assertRaisesRegex(ValueError, "record_mode"):
            self.check(changed)
        packet = deepcopy(self.cases)
        packet[0]["classification"] = "modified"
        with self.assertRaisesRegex(ValueError, "private_packet_commitment"):
            audit.audit(self.root, records, self.manifest, self.digest, cases=packet)


if __name__ == "__main__":
    unittest.main()
