"""Temporary synthetic exports test report wording and public arithmetic gates."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_matched_score import packet,campaign,manifest
from workflow_lab import matched_score as score

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("matched_report_test",ROOT/"scripts/render_matched_repair.py")
reporter=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reporter)


def live_shape_fixture():
    cases=packet();records=campaign(cases)
    # This temporary fixture checks the report's live-shaped input schema only.
    # It does not dispatch or create scientific evidence of model outcomes.
    for record in records:
        record["mode"]="live"
        for turn in record["turns"]:
            resource=turn["response"]["_dispatch"]
            resource.update(mode="live",model_calls=1,simulated_model_calls=0)
    result=score.score_records(cases,records,manifest(),mode="live")
    result["test_fixture"]="synthetic live-shaped report data; zero actual provider calls"
    return result


class MatchedReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example=live_shape_fixture()

    def test_report_shows_primary_secondary_denominators_and_source_limits(self):
        markdown,receipt=reporter.render(self.example,"a"*40)
        self.assertEqual(receipt["status"],"passed")
        self.assertIn("100.00 percentage points",markdown)
        self.assertIn("Correct repairs / 32",markdown)
        self.assertIn("Clean programs preserved / 16",markdown)
        self.assertIn("four authored economic templates",markdown)
        self.assertIn("32 defective assignments and 16 clean-control assignments",markdown)
        self.assertIn("source and contract may themselves reveal the repair",markdown)
        self.assertIn("No model",self.example["model_root_cause_scope"])
        self.assertIn("Known request latency",markdown)
        self.assertIn("Inspection added to provisional execution",markdown)
        self.assertIn("Provisional execution added to direct revision",markdown)
        self.assertIn("Provisional execution added to inspection",markdown)
        self.assertIn("/blob/"+"a"*40+"/experiments/",markdown)
        self.assertIn("verify-public reports/matched-financial-repair-v1/public.json",markdown)

    def test_mocked_export_cannot_be_rendered_as_model_results(self):
        cases=packet();record=campaign(cases)
        mocked=score.score_records(cases,record,manifest(),mode="scripted_mock")
        with self.assertRaisesRegex(ValueError,"live_results_required"):
            reporter.render(mocked)

    def test_corrupt_family_counts_or_interval_fail_before_report(self):
        for mutate in (lambda r:r["arms"]["inspection"].update(repairs=31),
                       lambda r:r["analysis"]["primary_clusters"]["primary_inspection_vs_direct"].update(difference_pp=99)):
            bad=deepcopy(self.example);mutate(bad)
            with self.assertRaises(ValueError):reporter.render(bad)
        with self.assertRaisesRegex(ValueError,"source_revision"):
            reporter.render(self.example,"main")

    def test_additional_repair_cost_requires_positive_gain_known_cost_and_positive_premium(self):
        result=deepcopy(self.example)
        inspection=result["arms"]["inspection"]["resources"]
        direct=result["arms"]["direct"]["resources"]
        inspection["settled_nanousd"]=direct["settled_nanousd"]+32_000_000
        text=reporter.cost_per_additional_repair(result,"inspection","direct")
        self.assertIn("US$0.00100000 per additional repair",text)
        inspection["held_nanousd"]=1
        self.assertIn("Unresolved",reporter.cost_per_additional_repair(result,"inspection","direct"))
        inspection["held_nanousd"]=0;inspection["settled_nanousd"]=direct["settled_nanousd"]
        self.assertIn("no positive",reporter.cost_per_additional_repair(result,"inspection","direct"))
        result["arms"]["inspection"]["repairs"]=0
        self.assertIn("no additional",reporter.cost_per_additional_repair(result,"inspection","direct"))

    def test_cli_retains_exact_projection_and_never_overwrites_existing_outputs(self):
        with TemporaryDirectory() as directory:
            source=Path(directory)/"synthetic-public.json"
            source.write_bytes(score.canonical(self.example))
            destination=Path(directory)/"new-report"
            command=[sys.executable,str(ROOT/"scripts/render_matched_repair.py"),"--public",str(source),"--out",str(destination)]
            completed=subprocess.run(command,capture_output=True,text=True,check=True)
            self.assertIn('"model_calls": 0',completed.stdout)
            self.assertEqual((destination/"public.json").read_bytes(),source.read_bytes())
            self.assertEqual(json.loads((destination/"public-check.json").read_bytes())["status"],"passed")
            self.assertIn("Correct repairs / 32",(destination/"README.md").read_text())
            old=(destination/"README.md").read_bytes()
            rejected=subprocess.run(command,capture_output=True,text=True)
            self.assertNotEqual(rejected.returncode,0)
            self.assertEqual((destination/"README.md").read_bytes(),old)
