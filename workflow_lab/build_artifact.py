"""Build a deterministic public research ZIP from one committed Git revision."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile

VERSION = "1.0.0"
PREFIX = "agenthon-workflow-lab-" + VERSION
MAX_FILES = 256
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
REPORT_FILES = frozenset({
    "observations.json", "timings.json", "capture-receipt.json", "scores.json",
    "summary.json", "public.json", "timing-public.json", "run.json",
    "README.md", "matrix.svg",
})
CORE = frozenset({
    "workflow_lab/__init__.py", "workflow_lab/__main__.py",
    "workflow_lab/build_artifact.py", "workflow_lab/capture.py",
    "workflow_lab/controller.py", "workflow_lab/grading.py", "workflow_lab/render.py",
    "experiments/workflow-lab-v1/protocol.json",
    "experiments/workflow-lab-v1/cases.json",
    "src/agenthon_quant/__init__.py", "src/agenthon_quant/records.py",
    "src/agenthon_quant/resources.py", "LICENSE",
    "research/workflow-lab/artifact.md",
})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def allowed(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or "\0" in name:
        return False
    parts = path.parts
    if name in CORE or name in ("README.md", "docs/workflow-lab.md"):
        return True
    if len(parts) == 2 and parts[0] == "workflow_lab" and path.suffix == ".py":
        return True
    if len(parts) == 2 and parts[0] == "tests":
        return bool(re.fullmatch(r"test_workflow_[a-z0-9_]+\.py", parts[1]))
    if len(parts) == 3 and parts[:2] == ("reports", "workflow-lab-v1"):
        return parts[2] in REPORT_FILES
    if len(parts) == 3 and parts[:2] == ("research", "workflow-lab"):
        return path.suffix in (".md", ".json")
    return False


def git(root, *args):
    result = subprocess.run(
        ["git", "-C", str(root), *args], check=True, timeout=30,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
    )
    return result.stdout


def committed_files(root, revision):
    require(re.fullmatch(r"[a-f0-9]{40}", revision), "Use a full lowercase Git commit SHA")
    resolved = git(root, "rev-parse", revision + "^{commit}").decode("ascii").strip()
    require(resolved == revision, "Revision does not identify that exact commit")
    listing = git(root, "ls-tree", "-r", "-z", revision)
    require(len(listing) <= 4 * 1024 * 1024, "Git tree listing exceeds bound")
    members = {}
    total = 0
    for record in filter(None, listing.split(b"\0")):
        metadata, raw_name = record.split(b"\t", 1)
        name = raw_name.decode("utf-8")
        if not allowed(name):
            continue
        mode, kind, object_id = metadata.decode("ascii").split()
        require(mode in ("100644", "100755") and kind == "blob",
                "Nonregular allowlisted file: " + name)
        require(name not in members and len(members) < MAX_FILES, "Duplicate or excessive members")
        size = int(git(root, "cat-file", "-s", object_id))
        require(0 <= size <= MAX_FILE_BYTES and total + size <= MAX_TOTAL_BYTES,
                "Committed payload exceeds bound: " + name)
        payload = git(root, "cat-file", "blob", object_id)
        require(len(payload) == size, "Object size changed")
        members[name] = payload
        total += size
    required = CORE | {"reports/workflow-lab-v1/" + name for name in REPORT_FILES}
    require(required <= members.keys(), "Incomplete research artifact: " + ", ".join(sorted(required - members.keys())))
    require(any(n.startswith("tests/test_workflow_") for n in members), "Missing offline tests")
    require(any(n.startswith("research/workflow-lab/") and n.endswith(".md")
                and n != "research/workflow-lab/artifact.md" for n in members),
            "Missing research overview and audit")
    return members


def manifest(revision, members):
    return {
        "artifact": "Agenthon Workflow Lab offline research artifact",
        "artifact_version": VERSION,
        "source_revision": revision,
        "mode": "scripted_offline",
        "model_calls": 0,
        "requirements": "Python 3.12 or later, standard library; no installation or provider",
        "archive_format": "ZIP_STORED; sorted names; 1980-01-01 UTC timestamp; regular 0644 members",
        "rights": {
            "software": "MIT, see LICENSE",
            "synthetic_fixtures_and_records": "Authored for this offline research demonstration; see the research artifact guide",
            "papers": "Original summaries and canonical links; paper texts and third-party code excluded",
        },
        "files": {name: {"bytes": len(payload), "sha256": sha256(payload).hexdigest()}
                  for name, payload in sorted(members.items())},
        "reproduce": [
            "python3 -m workflow_lab replay --from reports/workflow-lab-v1 --out ../workflow-replay",
            "python3 -m workflow_lab run --out ../workflow-fresh",
            "python3 -m unittest discover -s tests -p 'test_workflow_*.py' -v",
        ],
        "timing": "Replay preserves recorded timings; a fresh scripted run measures its own environment and timing.",
    }


def _safe_output(out):
    out = Path(out)
    require(out.suffix == ".zip" and out.name not in (".zip", "..zip"), "Choose a new .zip file")
    # Inspect the lexical path before resolution, so parent symlinks are rejected.
    absolute = Path(os.path.abspath(out))
    for parent in (absolute.parent, *absolute.parent.parents):
        require(parent.is_dir() and not parent.is_symlink(), "Output parent must be an existing regular directory")
    require(not absolute.exists() and not absolute.is_symlink(), "Output already exists")
    require(".git" not in absolute.parts, "Output cannot be inside Git metadata")
    return absolute


def write_archive(out, revision, members):
    out = _safe_output(out)
    document = json.dumps(manifest(revision, members), sort_keys=True, indent=2).encode() + b"\n"
    all_members = {**members, "artifact-manifest.json": document}
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".workflow-artifact-", suffix=".tmp",
                                         dir=out.parent, delete=False) as temporary:
            temp_name = Path(temporary.name)
            with zipfile.ZipFile(temporary, mode="w", compression=zipfile.ZIP_STORED,
                                 allowZip64=False) as archive:
                for name, payload in sorted(all_members.items()):
                    entry = zipfile.ZipInfo(PREFIX + "/" + name, date_time=(1980, 1, 1, 0, 0, 0))
                    entry.create_system = 3
                    entry.external_attr = (0o100644 << 16)
                    entry.compress_type = zipfile.ZIP_STORED
                    archive.writestr(entry, payload)
            temporary.flush()
            os.fsync(temporary.fileno())
        # Hard-link publication is atomic and refuses any competing existing path.
        os.link(temp_name, out)
    finally:
        if temp_name is not None:
            temp_name.unlink(missing_ok=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Full committed source and results SHA")
    parser.add_argument("--out", required=True, type=Path, help="Fresh ZIP path with existing nonsymlink parents")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        files = committed_files(root, args.revision)
        out = write_archive(args.out, args.revision, files)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, "Stopped: " + str(error) + "\n")
    print(json.dumps({"artifact": str(out), "version": VERSION,
                      "source_revision": args.revision, "files": len(files),
                      "bytes": out.stat().st_size, "sha256": sha256(out.read_bytes()).hexdigest()}, sort_keys=True))


if __name__ == "__main__":
    main()
