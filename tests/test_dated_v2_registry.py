"""Public fixtures only; never open a private v1 or v2 scored collection."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.dated_discrepancy import finance
from studies.dated_discrepancy_v2 import corpus, registry, baselines


def public_case(scope="development"):
    path = corpus.make_path("public-v2-test-only-seed", "public", 27, .415, evaluation_days=12)
    program = finance.clean_program(path)
    return dict(id="Dpublicfixture", scope=scope, family="public-test", category="clean",
                public_path=path, withheld_paths=[deepcopy(path) for _ in range(3)],
                starting_program=program, first_discrepancy=None,
                correct_public_conclusion=finance.independent_winners(finance.independent(path)))


class RegistryTests(unittest.TestCase):
    def test_projection_contains_hashes_not_scored_labels(self):
        case = public_case("scored")
        projected = corpus.projection(dict(cases=[case], attempts=[{"private": "sentinel"}]))
        text = corpus.canonical(projected).decode()
        self.assertNotIn("sentinel", text)
        self.assertNotIn("correct_public_conclusion", text)
        self.assertNotIn("bars", text)
        self.assertNotIn("category", projected["cases"][0])
        self.assertEqual(projected["cases"][0]["case_sha256"], corpus.identity(case))

    def test_allocation_is_private_seed_dependent_and_projection_order_is_opaque(self):
        for scope, count in (("development", 6), ("scored", 24)):
            a = corpus.allocation("public-v2-allocation-seed-a", scope)
            b = corpus.allocation("public-v2-allocation-seed-b", scope)
            self.assertEqual(len(a), count)
            self.assertNotEqual(a, b)
            self.assertEqual(len({p["lookback"] for p in a}), count)
            self.assertEqual(sum(p["desired"] == "active" for p in a), count//2)
        a, b = public_case(), public_case()
        a["id"], b["id"] = "Dz", "Da"
        projected = corpus.projection(dict(cases=[a, b], attempts=[]))
        self.assertEqual([c["id"] for c in projected["cases"]], ["Da", "Dz"])

    def test_fresh_path_and_semantic_parameters(self):
        path = corpus.make_path("public-v2-test-only-seed", "public", 27, .415, evaluation_days=12)
        self.assertTrue(path["evaluation_start"].startswith("2022"))
        self.assertEqual(path, public_case()["public_path"])
        self.assertEqual(finance.clean_program(path)["lookback"], 27)
        self.assertIsNone(finance.discrepancy(finance.simulate(finance.clean_program(path), path), finance.independent(path)))

    def test_baselines_grade_every_paired_deliverable_and_each_claim(self):
        case = public_case()
        results = baselines.evaluate([case])
        for method in baselines.METHODS:
            self.assertEqual(len(results[method]["rows"]), 2)
            self.assertEqual(results[method]["aggregate"]["assigned"], 2)
            for row in results[method]["rows"]:
                self.assertIn("sharpe_correct", row["claims"])
                self.assertIn("wealth_correct", row["claims"])
                self.assertTrue(row["program_correct"])
        self.assertEqual(results["repeat_starting_book"]["aggregate"]["correct_joint_claims"], 2)
        with self.assertRaisesRegex(ValueError, "sealed"):
            baselines.evaluate([public_case("scored")])

    def test_development_verified_never_opens_scored_path(self):
        case = public_case()
        reg = dict(study=registry.STUDY, implementation={"public": "hash"},
                   private_scope_sha256={"development": "hash"},
                   assignments=registry.make_assignments([case]),
                   corpus=corpus.projection(dict(cases=[case], attempts=[])))
        reads = []
        def load(path):
            reads.append(str(path))
            if str(path).endswith("registration.json"):
                return reg
            return {"cases": [case]}
        with patch.object(registry, "load", side_effect=load), patch.object(registry, "file_hash", return_value="hash"), patch.object(registry, "implementation", return_value={"public": "hash"}):
            self.assertEqual(registry.verified(Path("/public-fixture"), "hash")[1], [case])
        self.assertFalse(any("scored" in path for path in reads))

    def test_duplicate_and_previously_published_program_commitments_are_rejected(self):
        case = public_case()
        with self.assertRaisesRegex(ValueError, "Duplicate or previously"):
            corpus.validate_collection([case, deepcopy(case)])
        old = registry.load(corpus.OLD_REGISTER)["corpus"]["cases"][0]
        original = corpus.identity
        def identity(value):
            return old["starting_program_sha256"] if value is case["starting_program"] else original(value)
        with patch.object(corpus, "identity", side_effect=identity):
            with self.assertRaisesRegex(ValueError, "Duplicate or previously"):
                corpus.validate_collection([case])

    def test_private_creation_guards_and_exclusive_write(self):
        with self.assertRaises(ValueError):
            corpus.build(Path(corpus.__file__).resolve().parents[2]/"forbidden-private")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                corpus.build(tmp)
            path = Path(tmp)/"fresh.json"
            corpus._write(path, {"test": True})
            with self.assertRaises(FileExistsError):
                corpus._write(path, {"test": False})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
