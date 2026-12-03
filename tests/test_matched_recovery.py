"""Offline interruption fixtures; no provider or private packet is used."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import unittest

import test_matched_audit as fixtures
from workflow_lab import matched_audit as audit
from workflow_lab import matched_recovery as recovery
from workflow_lab import matched_runner as runner
from workflow_lab import matched_score as score


class MatchedRecoveryTests(unittest.TestCase):
    capture = fixtures.MatchedAuditTests.capture

    # Reuse only the public fixture builder, not its inherited test collection.
    def setUp(self):
        fixtures.MatchedAuditTests.setUp(self)
        self.manifest["instructions_sha256"] = sha256(runner.INSTRUCTIONS.encode()).hexdigest()
        self.digest = score.digest(self.manifest)

    def store(self, records):
        root = self.root / "sessions"
        root.mkdir(exist_ok=True)
        for i, row in enumerate(records):
            (root/f"{i:03}.json").write_bytes(audit.canonical(row))

    def recover(self):
        return recovery.recover(self.root, self.cases, self.manifest)

    def test_ordinary_stopped_partial_retains_complete_results_and_denominators(self):
        records = self.capture(arm_count=2)
        self.store(records)
        before = {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        report = self.recover()
        self.assertEqual(report["report_kind"], "stopped_campaign")
        self.assertEqual(report["authenticated_terminal_sessions"], 2)
        self.assertEqual(sum(a["absent_or_untrusted"] for a in report["arms"].values()), 190)
        self.assertFalse(report["primary_benefit_supported"])
        self.assertEqual(report["actual_paid_usd"], 0)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        for case in self.cases:
            self.assertNotIn(case["id"], json.dumps(report))

    def test_unknown_response_stays_held_and_no_answer_is_inferred(self):
        records = self.capture(fixtures.PublicProvider(failure_turn=2), arm_count=2)
        self.store(records)
        report = self.recover()
        self.assertEqual(report["authenticated_terminal_sessions"], 1)
        self.assertEqual(sum(a["completed"] for a in report["arms"].values()), 0)
        self.assertEqual(report["exposure"]["unresolved_reservations"], 1)
        self.assertGreater(report["exposure"]["held_nanousd"], 0)

    def test_corrupted_session_discards_financial_claims_but_retains_exposure(self):
        records = self.capture(arm_count=1)
        records[0]["final_program"]["closing_cash"] = "cash"
        self.store(records)
        report = self.recover()
        self.assertEqual(report["authenticated_terminal_sessions"], 0)
        self.assertEqual(report["failure"], "evidence_authentication_failed")
        self.assertGreater(report["exposure"]["settled_nanousd"], 0)
        self.assertEqual(report["exposure"]["status"], "ledger_claims_only")

    def test_aggregate_verifier_rejects_invented_completion_and_erased_exposure(self):
        self.store(self.capture(arm_count=1))
        report = self.recover()
        changed = deepcopy(report); changed["primary_benefit_supported"] = True
        with self.assertRaisesRegex(ValueError, "stopped_scope"):
            recovery.verify_public_recovery(changed)
        changed = deepcopy(report); changed["exposure"]["total_exposure_nanousd"] = 0
        with self.assertRaisesRegex(ValueError, "exposure_arithmetic"):
            recovery.verify_public_recovery(changed)

    def test_orphan_tail_is_exposure_only_even_with_complete_provider_response(self):
        records = self.capture(arm_count=2)
        self.store(records[:1])
        if not hasattr(audit, "audit_prefix"):
            self.skipTest("prefix auditor being integrated")
        report = self.recover()
        self.assertEqual(report["authenticated_terminal_sessions"], 1)
        self.assertEqual(report["exposure"]["generation_reservations"], 6)
        self.assertEqual(sum(a["absent_or_untrusted"] for a in report["arms"].values()), 191)
        self.assertEqual(report["exposure"]["status"], "provider_reconciled")

    def test_no_terminal_session_keeps_paid_exposure_without_creating_answer(self):
        self.capture(arm_count=1)
        report = self.recover()
        self.assertEqual(report["authenticated_terminal_sessions"], 0)
        self.assertEqual(report["exposure"]["generation_reservations"], 3)
        self.assertEqual(sum(a["absent_or_untrusted"] for a in report["arms"].values()), 192)

    def test_nonprefix_terminal_files_rejected(self):
        records = self.capture(arm_count=1)
        self.store(records)
        (self.root/"sessions"/"000.json").rename(self.root/"sessions"/"002.json")
        with self.assertRaisesRegex(ValueError, "terminal_prefix"):
            self.recover()

    def test_unwritten_unknown_session_retains_reservation_but_no_outcome(self):
        self.capture(fixtures.PublicProvider(failure_turn=2), arm_count=1)
        report = self.recover()
        self.assertEqual(report["authenticated_terminal_sessions"], 0)
        self.assertEqual(report["exposure"]["unresolved_reservations"], 1)
        self.assertEqual(report["unscored_tail"]["operation_count"], 2)
        self.assertFalse(report["unscored_tail"]["arm_outcome_inferred"])

    def test_more_than_one_orphan_session_cannot_authenticate_prefix(self):
        records = self.capture(arm_count=3)
        self.store(records[:1])
        report = self.recover()
        self.assertEqual(report["authenticated_terminal_sessions"], 0)
        self.assertEqual(report["exposure"]["generation_reservations"], 9)
        self.assertEqual(report["exposure"]["status"], "ledger_claims_only")

    def test_marker_is_not_answer_and_wrong_identity_is_rejected(self):
        self.capture(arm_count=1)
        case, arm, rep = audit.assignment_order(self.cases)[0]
        marker = dict(case_id=case["id"], arm=arm, repetition=rep,
            session_id=score.digest([self.manifest["study_id"],self.manifest["model"],case["id"],arm,rep])[:32],
            manifest_sha256=self.digest)
        root = self.root/"sessions"; root.mkdir()
        path = root/"000.opened.json"; path.write_bytes(audit.canonical(marker))
        report = self.recover()
        self.assertEqual(report["stored_terminal_sessions"], 0)
        self.assertEqual(report["write_ahead_markers"], 1)
        marker["arm"] = "wrong"; path.write_bytes(audit.canonical(marker))
        with self.assertRaisesRegex(ValueError, "marker_identity"):
            self.recover()
