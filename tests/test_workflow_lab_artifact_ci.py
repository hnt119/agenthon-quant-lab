"""Failure checks for hosted qualification without executing an evaluation roster."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_workflow_lab_artifact.py"
spec = importlib.util.spec_from_file_location("workflow_artifact_ci", SCRIPT)
qualifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualifier)


class HostedArtifactTests(unittest.TestCase):
    def test_rejects_archive_before_extraction_when_original_bytes_differ(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            bad = root / "changed.zip"
            bad.write_bytes(b"changed archive")
            out = root / "extracted"
            with self.assertRaisesRegex(ValueError, "qualified original"):
                qualifier.safe_extract(bad, out, root)
            self.assertFalse(out.exists())

    def test_independent_hash_comparison_rejects_changed_result(self):
        with TemporaryDirectory() as td:
            old, new = [Path(td) / n for n in ("old", "new")]
            old.mkdir()
            new.mkdir()
            (old / "output.json").write_bytes(b"original")
            (new / "output.json").write_bytes(b"original")
            self.assertEqual(len(qualifier.compare_files(old, new, ("output.json",))), 1)
            (new / "output.json").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "digest differs"):
                qualifier.compare_files(old, new, ("output.json",))

    def test_refuses_output_within_checkout_or_existing_directory(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                qualifier.qualify(root, root / "inside")
            self.assertFalse((root / "inside").exists())
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                qualifier.qualify(root / "checkout", root)
