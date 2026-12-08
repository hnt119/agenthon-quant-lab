"""Public synthetic generation tests; these seeds are never evaluation seeds."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.dated_discrepancy import corpus


class CorpusTests(unittest.TestCase):
    def test_public_seed_qualification_has_fresh_programs_and_all_three_kinds(self):
        bundle = corpus.collect("public-generator-qualification-seed-v1")
        cases = bundle["cases"]
        self.assertEqual(len(cases), 30)
        self.assertEqual(len({corpus.identity(c["starting_program"]) for c in cases}), 30)
        scored = [c for c in cases if c["scope"] == "scored"]
        development = [c for c in cases if c["scope"] == "development"]
        self.assertEqual(Counter(c["category"] for c in scored),
                         {"clean": 6, "reversing_defect": 12, "preserving_defect": 6})
        self.assertEqual(Counter(c["category"] for c in development),
                         {"clean": 1, "reversing_defect": 2, "preserving_defect": 3})
        self.assertEqual(set(Counter(c["family"] for c in scored).values()), {4})
        for scope in (scored, development):
            for measure in ("sharpe", "wealth"):
                self.assertEqual({c["correct_public_conclusion"][measure] for c in scope},
                                 {"active", "passive"})
        for case in cases:
            self.assertEqual(len(case["withheld_paths"]), 3)
            self.assertEqual(any(case["withheld_baseline_failures"]), case["category"] != "clean")
            for path in [case["public_path"]] + case["withheld_paths"]:
                self.assertEqual(corpus._contract(path), case["contract"])
        self.assertEqual(sum(a["accepted"] for a in bundle["attempts"]), 30)
        self.assertLessEqual(len(bundle["attempts"]), 30*corpus.MAX_ATTEMPTS_PER_SLOT)

    def test_public_path_is_reproducible_and_contains_no_selection_labels(self):
        a = corpus.make_path("public-test-seed-only", "unpublished-attempt-99", 4, .45)
        b = corpus.make_path("public-test-seed-only", "unpublished-attempt-99", 4, .45)
        self.assertEqual(a, b)
        self.assertNotIn("id", a)
        self.assertNotIn("unpublished", corpus.canonical(a).decode())
        self.assertTrue(a["synthetic"])
        self.assertTrue(all(r["open"] > 0 and r["close"] > 0 for r in a["bars"]))
        self.assertNotEqual(a["bars"], corpus.make_path("public-test-seed-only", "other", 4, .45)["bars"])

    def test_projection_excludes_private_inputs_and_labels(self):
        case = {"id": "E01", "scope": "scored", "family": "test", "category": "clean",
                "starting_program": {"lookback": 3}, "public_path": {"bars": [1, 2]},
                "withheld_paths": [{"hidden": "sentinel-private-bar"}],
                "correct_public_conclusion": {"sharpe": "active", "wealth": "passive"}}
        projected = corpus.projection({"cases": [case], "attempts": [{"secret": "private-attempt"}]})
        text = corpus.canonical(projected).decode()
        self.assertNotIn("sentinel-private-bar", text)
        self.assertNotIn("private-attempt", text)
        self.assertNotIn("correct_public_conclusion", text)
        self.assertNotIn("category", projected["cases"][0])
        self.assertEqual(projected["cases"][0]["case_sha256"], corpus.identity(case))
        self.assertEqual(projected["counts"]["scored"], {"clean": 1})

    def test_seed_length_and_private_directory_guards(self):
        with self.assertRaises(ValueError):
            corpus.collect("short")
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileExistsError):
                corpus.build(temp)
        repo = Path(corpus.__file__).resolve().parents[2]
        with self.assertRaises(ValueError):
            corpus.build(repo / "must-never-create-private-cases")
        self.assertFalse((repo / "must-never-create-private-cases").exists())

    def test_failed_collection_preserves_attempts_and_does_not_reuse_directory(self):
        def failure(seed, attempts):
            attempts.append({"case_id": "development-test", "accepted": False})
            raise ValueError("bounded test exhaustion")
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "fresh"
            with patch.object(corpus, "collect", side_effect=failure):
                with self.assertRaisesRegex(ValueError, "bounded test exhaustion"):
                    corpus.build(dest, "public-failure-test-seed")
            self.assertTrue((dest / "attempts.json").is_file())
            self.assertTrue((dest / "failed.json").is_file())
            self.assertEqual(dest.stat().st_mode & 0o777, 0o700)
            self.assertEqual((dest / "attempts.json").stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                corpus.build(dest, "public-failure-test-seed")


if __name__ == "__main__":
    unittest.main()
