"""Stage gates, offline joined CLI, and no-call reporting comparators."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from studies.dated_discrepancy_v2 import campaign, registry
from studies.dated_discrepancy_v2.rehearsal import AT, rehearse


class CampaignTests(TestCase):
    def test_complete_mock_cli_and_two_separate_no_call_baselines(self):
        with TemporaryDirectory() as tmp:
            result = rehearse(Path(tmp) / "offline")
        self.assertEqual(result["model_calls"], 0)
        self.assertEqual(result["paid_nanousd"], 0)
        self.assertEqual(result["mocked_generation_requests"], 60)
        self.assertEqual(result["development"]["complete_replies"], 12)
        self.assertEqual(result["scored"]["complete_replies"], 48)
        self.assertTrue(result["redelivery_blocked"])
        self.assertEqual(set(result["no_call_baselines"]), {"always_passive", "repeat_starting_book"})
        for baseline in result["no_call_baselines"].values():
            self.assertEqual(baseline["aggregate"]["verified_repairs"], 0)
            self.assertGreater(baseline["aggregate"]["right_claims_faulty_ledger"] +
                               baseline["aggregate"]["wrong_conclusions_delivered"], 0)

    def test_development_stops_before_second_slot_on_nondelivery(self):
        for fault in ("abstain", "invalid", "incomplete", "uncertain"):
            with self.subTest(fault=fault), TemporaryDirectory() as tmp:
                result = rehearse(Path(tmp) / "offline", development_fault=fault)
                self.assertEqual(result["mocked_generation_requests"], 1)
                self.assertIsNone(result["scored"])
                states = list(result["development"]["delivery_states"].values())
                self.assertEqual(states.count("unrun"), 11)
                self.assertIn("no_call_baselines", result["development"])
                if fault == "incomplete":
                    self.assertIn("incomplete", states)
                if fault == "invalid":
                    self.assertIn("invalid", states)
                if fault == "uncertain":
                    self.assertGreater(result["development"]["held_nanousd"], 0)

    def test_scored_score_cli_blocked_before_private_read_until_close(self):
        with TemporaryDirectory() as tmp, patch.object(campaign, "VAULT", Path(tmp)), \
             patch.object(registry, "verified") as reader:
            with self.assertRaisesRegex(ValueError, "has not closed"):
                campaign.main(["score", "--stage", "scored", "--registration-sha256", "a" * 64,
                               "--out", str(Path(tmp) / "out.json")])
            reader.assert_not_called()

    def test_cutoff_exact_boundary(self):
        for at in (campaign.CUTOFF, campaign.CUTOFF + timedelta(seconds=1)):
            with patch.object(campaign.provider, "utc", return_value=at):
                with self.assertRaisesRegex(ValueError, "deadline"):
                    campaign.before_cutoff()
        with patch.object(campaign.provider, "utc", return_value=campaign.CUTOFF - timedelta(microseconds=1)):
            campaign.before_cutoff()

    def test_no_grant_no_private_read(self):
        for amount in ("0.196608", "0", "0.0491520"):
            with patch.object(registry, "verified") as reader:
                with self.assertRaisesRegex(ValueError, "allocation"):
                    campaign.main(["run", "--stage", "development", "--authorize-usd", amount,
                                   "--registration-sha256", "a" * 64])
                reader.assert_not_called()

    def test_scored_private_inputs_sealed_without_separate_confirmation(self):
        with TemporaryDirectory() as tmp, patch.object(campaign, "VAULT", Path(tmp)), \
             patch.object(campaign.provider, "utc", return_value=AT), \
             patch.object(registry, "verified", return_value=({"assignments": []}, [])) as reader:
            with self.assertRaisesRegex(ValueError, "Separate owner confirmation"):
                campaign.main(["run", "--stage", "scored", "--authorize-usd", "0.196608",
                               "--registration-sha256", "a" * 64])
            self.assertEqual([x.kwargs["scope"] for x in reader.call_args_list], ["development"])

    def test_dev_qualification_failure_never_opens_scored(self):
        with TemporaryDirectory() as tmp, patch.object(campaign, "VAULT", Path(tmp)), \
             patch.object(campaign.provider, "utc", return_value=AT), \
             patch.object(registry, "verified", return_value=({"assignments": []}, [])) as reader, \
             patch.object(campaign, "check_dev", side_effect=ValueError("unreconciled dev")):
            with self.assertRaisesRegex(ValueError, "unreconciled"):
                campaign.main(["run", "--stage", "scored", "--authorize-usd", "0.196608",
                               "--registration-sha256", "a" * 64, "--confirm-qualified-development", "a" * 64])
            self.assertEqual([x.kwargs["scope"] for x in reader.call_args_list], ["development"])

    def test_all_nondeliveries_uncertainty_ceiling_stop_development(self):
        normal = dict(model_dispatches=12, complete_replies=12, held_nanousd=0, settled_nanousd=50,
            results=dict(development_operational_stop=False, development_primary_ceiling=False,
                         arms={"verdict": {"abstentions": 0}, "dated": {"abstentions": 0}}))
        closure = dict(status="complete", registration_sha256="a" * 64,
                       costs=dict(settled_nanousd=50, held_nanousd=0))
        variants = [dict(normal, complete_replies=11), dict(normal, model_dispatches=11), dict(normal, held_nanousd=1)]
        for field in ("development_operational_stop", "development_primary_ceiling"):
            variants.append(dict(normal, results=dict(normal["results"], **{field: True})))
        variants.append(dict(normal, results=dict(normal["results"], arms={"verdict": {"abstentions": 1}})))
        for value in variants:
            with patch.object(campaign, "load", return_value=closure), patch.object(campaign, "score_stage", return_value=value):
                with self.assertRaises(ValueError):
                    campaign.check_dev("a" * 64, [], [])
        with patch.object(campaign, "load", return_value=closure), patch.object(campaign, "score_stage", return_value=normal):
            self.assertEqual(campaign.check_dev("a" * 64, [], []), normal)

class SpendingTests(TestCase):
    def test_public_projection_inventory_and_cumulative_hold_binding(self):
        from hashlib import sha256
        from studies.authored_failure_feedback import risk
        project = "proj_offline"
        inv = {"dated-discrepancy-v1/live/development/gateway/calls.sqlite3": "f" * 64}
        prior = dict(passed=True, unaccounted_local_live_ledgers=0, project_id=project,
                     inventory=inv, inventory_sha256=risk.inventory_digest(inv),
                     total_exposure_nanousd=10_000, prior_held_nanousd=9_000)
        public = {k: prior[k] for k in ("inventory_sha256", "total_exposure_nanousd", "prior_held_nanousd")}
        public.update(project_sha256=sha256(project.encode()).hexdigest(), baseline_receipt_sha256="d" * 64)
        protocol = dict(prior_exposure_sha256="e" * 64,
                        prior_baseline_receipt_path="reports/dated-discrepancy-v1/development.json")
        def file_hash(path):
            return "d" * 64 if path.name == "development.json" else "e" * 64
        with patch.object(campaign, "load", side_effect=lambda p: protocol if p.name == "protocol.json" else prior if p.name == "prior-risk.json" else public), \
             patch.object(registry, "file_hash", side_effect=file_hash), \
             patch.object(risk, "inventory", return_value=dict(inv)):
            result = campaign.spending("development", project)
            self.assertEqual(result["total_exposure_nanousd"], 10_000)
            self.assertEqual(result["historical_held_nanousd"], 9_000)
            with self.assertRaisesRegex(ValueError, "project"):
                campaign.spending("development", "proj_other")
            with patch.object(risk, "inventory", return_value=dict(inv, unknown="a" * 64)):
                with self.assertRaisesRegex(ValueError, "inventory"):
                    campaign.spending("development", project)
            with patch.object(registry, "file_hash", return_value="e" * 64):
                with self.assertRaisesRegex(ValueError, "baseline receipt"):
                    campaign.spending("development", project)
            prior["total_exposure_nanousd"] = public["total_exposure_nanousd"] = campaign.HISTORICAL_CAP - 1
            with self.assertRaisesRegex(ValueError, "ceiling"):
                campaign.spending("development", project)


if __name__ == "__main__":
    main()
