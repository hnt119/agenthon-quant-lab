"""Rehearse the real wire → original receipt → independent ledger/scoring boundary."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studies.dated_discrepancy import campaign, finance, provider, registry
from studies.dated_discrepancy.rehearsal import demonstration
from tests.test_dated_provider import AT, Transport, tariff, qualification, risk


class JoinedStudyTest(unittest.TestCase):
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
