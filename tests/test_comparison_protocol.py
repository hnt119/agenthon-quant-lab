"""Public fixtures verify the frozen two-model assignment without provider access."""
from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("comparison_protocol", ROOT / "scripts/prepare_feedback_comparison.py")
prep = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prep)
SPEC_FIXTURES = importlib.util.spec_from_file_location("public_comparison_fixtures", ROOT / "tests/test_feedback_reference_audit.py")
fixtures = importlib.util.module_from_spec(SPEC_FIXTURES)
SPEC_FIXTURES.loader.exec_module(fixtures)


class ComparisonProtocolTests(unittest.TestCase):
    def test_manifest_binds_frozen_v1_and_complete_budget(self):
        manifest = prep.load_manifest()
        self.assertEqual(manifest["maximum_reservation_nanousd"], 6_945_120_000)
        self.assertLess(manifest["maximum_reservation_nanousd"], manifest["aggregate_authorization_nanousd"])
        self.assertEqual([r["maximum_reservation_nanousd"] for r in manifest["models"]],
                         [330_720_000, 6_614_400_000])
        self.assertEqual(manifest["previous_manifest_sha256"], prep.digest((prep.V1 / "manifest.json").read_bytes()))
        self.assertEqual(manifest["parameters"]["reasoning"], {"effort":"low"})

    def test_240_slots_preserve_per_model_order_and_pairing(self):
        cases, _ = fixtures.toy_roster()
        before = deepcopy(cases)
        manifest = prep.load_manifest()
        rows = prep.expected_slots(cases, manifest)
        self.assertEqual(cases, before)
        self.assertEqual([r["index"] for r in rows], list(range(240)))
        self.assertEqual(len({r["request_id"] for r in rows}), 240)
        for model in prep.MODELS:
            selected = [r for r in rows if r["model"] == model]
            self.assertEqual([r["model_index"] for r in selected], list(range(120)))
            counts = Counter((r["case_id"],r["condition"]) for r in selected)
            self.assertEqual(set(counts.values()), {3})
            self.assertEqual(len(counts), 40)
            conditions = Counter(r["condition"] for r in selected)
            self.assertEqual(conditions, {"masked":60,"verifier":60})
        without_model = lambda r: (r["case_id"],r["repetition"],r["condition"])
        self.assertEqual([without_model(r) for r in rows if r["model"] == prep.MODELS[0]],
                         [without_model(r) for r in rows if r["model"] == prep.MODELS[1]])
        for left, right in zip(rows[::2], rows[1::2]):
            self.assertEqual(without_model(left), without_model(right))
            self.assertNotEqual(left["model"], right["model"])
        self.assertEqual(Counter(r["model"] for r in rows[::2]), dict.fromkeys(prep.MODELS,60))

    def test_request_only_model_changes_and_hidden_metadata_stays_hidden(self):
        cases, _ = fixtures.toy_roster()
        for case in cases:
            for condition in ("masked", "verifier"):
                expected = prep.original.request(case, condition)
                original_model = expected.pop("model")
                self.assertEqual(original_model, prep.MODELS[0])
                for model in prep.MODELS:
                    rendered = prep.request(case, condition, model)
                    self.assertEqual(rendered.pop("model"), model)
                    self.assertEqual(rendered, expected)
                    modified = deepcopy(case)
                    modified.update(id="hidden-id", family="hidden-family", classification="private-label",
                                    expected_program={"secret":"not visible"}, expected_output={"secret":"not visible"})
                    self.assertEqual(prep.request(case,condition,model),prep.request(modified,condition,model))
        with self.assertRaisesRegex(ValueError,"unsupported_model"):
            prep.request(cases[0],"masked","unapproved-model")

    def test_mutated_frozen_inputs_models_tariffs_or_limits_fail_closed(self):
        original = prep.load_manifest()
        changes = [lambda m:m.update(max_requests=241),
                   lambda m:m.update(previous_manifest_sha256="0"*64),
                   lambda m:m.update(aggregate_authorization_nanousd=40_000_000_000),
                   lambda m:m.update(authorization_expiry_utc="2026-12-10T23:59:59Z"),
                   lambda m:m["private_commitments"].update(cases_sha256="0"*64),
                   lambda m:m["parameters"].update(reasoning={"effort":"high"}),
                   lambda m:m["models"][1].update(id="unapproved-model"),
                   lambda m:m["models"][1]["prices"].update(output_nanousd_per_token=1),
                   lambda m:m["models"][1]["prices"].update(published_long_cache_write_nanousd_per_token=1),
                   lambda m:m.update(maximum_reservation_nanousd=0)]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            for change in changes:
                candidate = deepcopy(original)
                change(candidate)
                path.write_text(json.dumps(candidate))
                with self.subTest(change=changes.index(change)), self.assertRaises(ValueError):
                    prep.load_manifest(path)

    def test_output_symlink_is_refused_before_writing(self):
        cases, _ = fixtures.toy_roster()
        with TemporaryDirectory() as directory:
            link = Path(directory) / "link"
            target = Path(directory) / "missing-target"
            link.symlink_to(target)
            with patch.object(prep.original,"load_cases",return_value=cases):
                with self.assertRaisesRegex(ValueError,"private_output_symlink"):
                    prep.prepare(Path(directory),link)
            self.assertFalse(target.exists())

    def test_private_render_is_exclusive_and_public_receipt_has_no_case_contents(self):
        cases, _ = fixtures.toy_roster()
        with TemporaryDirectory() as directory:
            output = Path(directory) / "requests"
            with patch.object(prep.original,"load_cases",return_value=cases):
                receipt = prep.prepare(Path(directory), output)
                self.assertEqual(receipt["requests"], 240)
                self.assertEqual((receipt["model_calls"],receipt["paid_usd"]),(0,0))
                self.assertEqual(output.stat().st_mode & 0o777,0o700)
                self.assertEqual(len(list(output.glob("*.json"))),241)
                self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in output.glob("*.json")))
                self.assertNotIn("developer-", json.dumps(receipt))
                self.assertNotIn("inputs", json.dumps(receipt))
                with self.assertRaisesRegex(ValueError,"private_output_must_be_new"):
                    prep.prepare(Path(directory), output)
