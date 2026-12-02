"""Synthetic Git object and ZIP checks; no frozen evaluation is run."""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory, gettempdir
import unittest
import zipfile

from workflow_lab import build_artifact as builder


class ArtifactTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()

    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path(gettempdir()).resolve())
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q")
        names = builder.CORE | {"reports/workflow-lab-v1/" + n for n in builder.REPORT_FILES}
        names |= {"tests/test_workflow_example.py", "research/workflow-lab/overview.md"}
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic committed example\n")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
                 "commit", "-qm", "Synthetic packaging fixture")
        self.revision = self.git("rev-parse", "HEAD")

    def test_committed_only_and_deterministic_archive(self):
        controller = self.root / "workflow_lab/controller.py"
        original = controller.read_bytes()
        controller.write_text("uncommitted change\n")
        (self.root / "private.txt").write_text("excluded\n")
        members = builder.committed_files(self.root, self.revision)
        self.assertEqual(members["workflow_lab/controller.py"], original)
        self.assertNotIn("private.txt", members)
        first, second = [Path(self.temp.name) / name for name in ("one.zip", "two.zip")]
        builder.write_archive(first, self.revision, members)
        builder.write_archive(second, self.revision, members)
        self.assertEqual(sha256(first.read_bytes()).digest(), sha256(second.read_bytes()).digest())
        with zipfile.ZipFile(first) as archive:
            self.assertEqual(archive.namelist(), sorted(archive.namelist()))
            for info in archive.infolist():
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(info.external_attr >> 16, 0o100644)
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
        with self.assertRaises(ValueError):
            builder.write_archive(first, self.revision, members)

    def test_symlink_and_incomplete_revision_rejected(self):
        name = self.root / "research/workflow-lab/linked.md"
        name.symlink_to("overview.md")
        self.git("add", str(name))
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
                 "commit", "-qm", "Synthetic symlink")
        with self.assertRaises(ValueError):
            builder.committed_files(self.root, self.git("rev-parse", "HEAD"))
        with self.assertRaises(ValueError):
            builder.committed_files(self.root, self.revision[:12])

    def test_allowlist_excludes_sensitive_or_unrelated_paths(self):
        for path in ("../private.txt", "/tmp/private", "observations/status.json",
                     "reports/btc-financial-v1/metrics.json", ".venv/bin/python",
                     "research/workflow-lab/private/data.json", "tests/test_unrelated.py"):
            self.assertFalse(builder.allowed(path), path)
        out = Path(self.temp.name) / "link"
        out.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            builder.write_archive(out / "new.zip", self.revision, {})


if __name__ == "__main__":
    unittest.main()
