"""Rehearse the real wire → original receipt → independent ledger/scoring boundary."""
from contextlib import redirect_stdout
from functools import partial
from io import StringIO
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studies.dated_discrepancy import campaign, finance, provider, registry
from studies.dated_discrepancy.rehearsal import demonstration
from tests.test_dated_provider import AT, Transport, tariff, qualification, risk


class JoinedStudyTest(unittest.TestCase):
    def test_registered_development_run_from_cli_with_mock_transport(self):
        fixtures = demonstration()
        cases = [dict(fixtures[i % len(fixtures)], id=f"cli{i}", scope="development")
                 for i in range(6)]
        assignments = registry.make_assignments(cases)
        wire = Transport()
        rates = tariff()
        mock_gateway = partial(provider.Gateway, transport=wire, clock=lambda: AT)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            corpus_path = root / "corpus.json"
            registry.write_new(corpus_path, {"cases": cases})
            registration = root / "registration.json"
            registry.write_new(registration, dict(
                study=registry.STUDY, implementation=registry.implementation(),
                private_bundle_sha256=registry.file_hash(corpus_path), assignments=assignments))
            key = registry.file_hash(registration)
            argv = ["campaign", "run", "--stage", "development", "--authorize-usd", "0.03072",
                    "--registration-sha256", key]
            stage_dir = root / "live" / "development"

            def score_mock(stage, digest, verified_cases, registered_assignments):
                return campaign.grade_records(stage_dir / "gateway/calls.sqlite3", "offline_mock",
                                              stage, digest, verified_cases, registered_assignments)

            with (
                patch.object(registry, "REGISTER", registration),
                patch.object(registry, "CUSTODY", root),
                patch.object(campaign, "VAULT", root),
                patch.object(campaign, "spending", return_value=risk()),
                patch.object(provider, "refresh", return_value=(rates, None)),
                patch.object(provider, "check_access", return_value=qualification(rates)),
                patch.object(provider, "Gateway", mock_gateway),
                patch.object(campaign, "score_stage", side_effect=score_mock),
                patch.object(os, "umask"), patch.object(sys, "argv", argv),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(campaign.main(), 0)
                self.assertEqual(registry.load(stage_dir / "closure.json")["status"], "complete")
                grades = registry.load(stage_dir / "grades.json")
                self.assertEqual(grades["registration_sha256"], key)
                self.assertEqual(grades["model_dispatches"], 12)
                self.assertEqual(grades["held_nanousd"], 0)
                with self.assertRaisesRegex(ValueError, "Stage already claimed"):
                    campaign.main()
            self.assertEqual(wire.calls, ["count", "generate"] * 12)

    def test_two_matched_requests_end_to_end(self):
        case = demonstration()[1]
        case["scope"] = "development"
        case["category"] = "preserving_defect"
        assignments = registry.make_assignments([case])
        slots = [a["slot"] for a in assignments]
        key = "e"*64
        cap = provider.maximum_exposure(2)
        grant = dict(manifest_sha256=key, stage="development", owner_message_id="offline-only",
                     authorized_new_nanousd=cap, authorized_cumulative_nanousd=100000000)
        fake = Transport()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            rates = tariff()
            gateway = provider.Gateway(path, manifest_sha256=key, slots=slots, stage="development",
                       allocation_nanousd=cap, authorization=grant, risk_receipt=risk(), tariff=rates,
                       qualification=qualification(rates), clock=lambda:AT, transport=fake)
            claims = finance.independent_winners(finance.independent(case["public_path"]))
            try:
                for a in assignments:
                    answer = dict(action="unchanged",program=None,conclusions=claims)
                    if a["arm"] == "dated":
                        answer.update(action="replace",program=finance.clean_program(case["public_path"]))
                    fake.output = provider.canonical(answer).decode()
                    gateway.call(a["slot"], registry.packets(case)[a["arm"]])
            finally:
                gateway.close()
            ledger = path/"calls.sqlite3"
            result = campaign.grade_records(ledger, "offline_mock", "development",key,[case],assignments)
            self.assertEqual(result["results"]["arms"]["dated"]["verified_repairs"], 1)
            self.assertEqual(result["results"]["arms"]["verdict"]["right_claims_faulty_ledger"], 1)
            self.assertEqual(result["held_nanousd"], 0)
            self.assertEqual(result["model_dispatches"],2)  # Mock transport only.
            with self.assertRaises(ValueError):
                campaign.grade_records(ledger,"live","development",key,[case],assignments)

    def test_failed_development_cannot_unlock_scored(self):
        closure = dict(status="complete",registration_sha256="key")
        for field in ("development_operational_stop", "development_primary_ceiling"):
            results = {"development_operational_stop":False,"development_primary_ceiling":False,field:True}
            with patch.object(campaign,"load",return_value=closure), patch.object(campaign,"score_stage",return_value={
                "model_dispatches":12,"held_nanousd":0,"results":results}):
                with self.assertRaises(ValueError):
                    campaign.check_dev("key",[],[])


if __name__ == "__main__":
    unittest.main()
