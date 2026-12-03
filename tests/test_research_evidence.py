"""Check public evidence paths without making network requests."""
import unittest
from unittest.mock import patch
from scripts import export_research_evidence as exporter


class EvidenceIndexTests(unittest.TestCase):
    def test_completed_studies_have_eight_inspectable_stages(self):
        output = exporter.build()
        self.assertEqual(len(output["papers"]), 12)
        self.assertEqual(len(output["chapters"]), 6)
        for row in output["studies"]:
            with self.subTest(study=row["id"]):
                self.assertEqual(tuple(s["id"] for s in row["stages"]), exporter.STAGES)
                self.assertTrue(row["question"] and row["finding"])
                for stage in row["stages"]:
                    if stage["status"] == "completed":
                        self.assertTrue(stage["evidence"])
                    for link in stage["evidence"]:
                        self.assertRegex(link["url"], r"/blob/[a-f0-9]{40}/")
        proposed = next(r for r in output["studies"] if r["id"] == "feedback-pilot")
        self.assertEqual(next(s["status"] for s in proposed["stages"] if s["id"] == "evaluation"), "unrun")

    def test_stopped_matched_campaign_does_not_claim_a_completed_comparison(self):
        output = exporter.build()
        study = next(row for row in output["studies"] if row["id"] == "future-workflows")
        chapter = next(row for row in output["chapters"] if row["id"] == "improving-workflows")
        self.assertEqual(study["state"], "stopped")
        self.assertIn(study["id"], chapter["study_ids"])
        stages = {row["id"]: row for row in study["stages"]}
        for stage in ("evaluation", "verification", "findings"):
            self.assertEqual(stages[stage]["status"], "partial")
            self.assertTrue(stages[stage]["evidence"])
        self.assertEqual(stages["reproduction"]["status"], "restricted")
        self.assertIn("Zero final answers", study["finding"])

    def test_completed_successor_has_its_own_cases_and_regrading_links(self):
        output = exporter.build()
        chapter = next(r for r in output["chapters"] if r["id"] == "improving-workflows")
        study = next(r for r in output["studies"] if r["id"] == "matched-financial-repair-v2")
        self.assertEqual(study["state"], "completed")
        self.assertIn(study["id"], chapter["study_ids"])
        self.assertTrue(all(stage["status"] == "completed" for stage in study["stages"]))
        reproduction = next(s for s in study["stages"] if s["id"] == "reproduction")
        self.assertTrue(any(link["url"].endswith("/evaluation.json.gz") for link in reproduction["evidence"]))

    def test_completeness_failure_for_an_unlinked_completed_stage(self):
        source = exporter.read(exporter.RECORD)
        source["studies"][0]["stages"]["findings"] = {"status":"completed", "evidence":[]}
        real_read = exporter.read
        with patch.object(exporter, "read", side_effect=lambda p: source if p == exporter.RECORD else real_read(p)):
            with self.assertRaisesRegex(ValueError, "Invalid stage evidence"):
                exporter.build()
