"""Compare the private-ledger audit's safe aggregates with the public case records."""
from collections import Counter
import gzip
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/matched-financial-repair-v2"


class ReleasedCostTests(unittest.TestCase):
    def test_each_phase_and_model_matches_the_separate_ledger_audit(self):
        audit = json.loads((REPORT / "billing-audit.json").read_bytes())
        closure = json.loads((REPORT / "closure.json").read_bytes())["totals"]
        manifest = json.loads((REPORT / "manifest.json").read_bytes())
        self.assertEqual(audit["status"], "passed")
        counted = {(item["phase"], item["model"]): item for item in audit["phase_models"]}
        self.assertEqual(set(counted), {(p, m) for p in ("smoke", "evaluation") for m in manifest["models"]})
        for phase in ("smoke", "evaluation"):
            with gzip.open(REPORT / (phase + ".json.gz"), "rt") as stream:
                data = json.load(stream)
            for model in manifest["models"]:
                with self.subTest(phase=phase, model=model):
                    group = counted[phase, model]
                    summed = Counter()
                    for method in data["methods"]:
                        if method["model"] == model:
                            summed.update(method["resources"])
                    for field, value in group["usage"].items():
                        if field == "total_tokens":
                            self.assertEqual(value, summed["input_tokens"] + summed["output_tokens"])
                        else:
                            self.assertEqual(value, summed[field])
                    for field in ("count_response_bodies", "generation_response_bodies", "priced_generation_bodies"):
                        self.assertEqual(group[field], summed["model_calls"])
                    self.assertEqual(group["settled_nanousd"], summed["settled_nanousd"])
                    self.assertEqual(group["held_nanousd"], summed["held_nanousd"])
        prior = json.loads((ROOT / "experiments/matched-financial-repair-v2/prior-exposure.json").read_bytes())
        totals = audit["totals"]
        for field in ("held", "settled"):
            self.assertEqual(totals["carried_" + field + "_nanousd"], sum(r[field] for r in prior["records"]))
            self.assertEqual(totals["current_" + field + "_nanousd"], closure[field + "_nanousd"])
        self.assertEqual(totals["total_exposure_nanousd"], closure["total_exposure_nanousd"])
        self.assertIsNone(totals["invoice_usd"])
