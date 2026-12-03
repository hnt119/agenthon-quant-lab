"""Registration and manual launch gates, with no credentials or generation."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import matched_financial_repair as study


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.packet = study.cases.make_packet(bytes(range(32)))
        self.manifest = study.manifest_for(self.packet)

    def test_schedule_balanced_and_every_assignment_bound(self):
        slots = study.assignment_order(self.packet, self.manifest)
        self.assertEqual(len(set((case["id"], arm, rep) for case,arm,rep in slots)), 192)
        for rep in (1, 2):
            first = [arm for _,arm,r in slots[::4] if r == rep]
            self.assertTrue(all(first.count(arm)==6 for arm in study.runner.ARMS))
        changed = deepcopy(self.packet)
        changed[0]["hidden_inputs"][0]["mark"] = "111"
        self.assertNotEqual(study.manifest_for(changed)["private_packet_sha256"],
                            self.manifest["private_packet_sha256"])

    def test_exact_cap_manifest_qualification_and_unique_directory(self):
        golden = study.score.digest(self.manifest)
        qualified = dict(schema_version=1,status="passed",evidence="offline synthetic qualification",
                         manifest_sha256=golden,model_calls=0,paid_usd=0,separate_fixture=True,
                         simulated_sessions=192,simulated_generations=576,simulated_counts=576,
                         private_replay="passed",public_aggregate_check="passed")
        with tempfile.TemporaryDirectory() as directory, patch.object(study, "PRIVATE", Path(directory)), \
                patch.object(study, "datetime", wraps=study.datetime) as clock:
            clock.now.return_value = study.transport.instant("2026-12-03T00:00:00Z")
            study.check_live_gate(self.manifest, golden, "0.505728", qualified)
            for pin,cap,receipt in [(golden,"20",qualified),("0"*64,"0.505728",qualified),
                                    (golden,"0.505728",dict(qualified,simulated_sessions=0))]:
                with self.assertRaises(ValueError):
                    study.check_live_gate(self.manifest, pin, cap, receipt)
            (Path(directory)/"live").mkdir()
            with self.assertRaisesRegex(ValueError, "already opened"):
                study.check_live_gate(self.manifest, golden, "0.505728", qualified)
            clock.now.return_value = study.transport.instant("2026-12-10T00:00:00Z")
            with self.assertRaisesRegex(ValueError, "expired"):
                study.check_live_gate(self.manifest, golden, "0.505728", qualified)
