"""Qualify the exact original Workflow Lab ZIP outside its development checkout."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import sys
import venv
import zipfile

REVISION = "b9f56bce181592c26cd3ba478213b80044540652"
ZIP_SHA256 = "f9db6495acebaa6db237ad8c73921f20c24873c3a29612782ee64265ec594faa"
ZIP_BYTES = 813964
PREFIX = "agenthon-workflow-lab-1.0.0"
MAX_SOURCE_BYTES = 32 * 1024 * 1024
MAX_MEMBER_BYTES = 4 * 1024 * 1024
DETERMINISTIC = ("observations.json", "scores.json", "summary.json", "public.json", "matrix.svg", "README.md")
REPLAYED = ("observations.json", "timings.json", "capture-receipt.json", "scores.json",
            "summary.json", "public.json", "matrix.svg", "README.md", "timing-public.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def read(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=_unique)


def command(args, cwd, env, log, timeout=120):
    completed = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=timeout, check=False)
    log.write_bytes(completed.stdout)
    require(completed.returncode == 0, f"Command failed; inspect {log}")
    return completed.stdout


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=30,
                                   env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"})


def safe_extract(archive_path, out, source):
    """Validate complete inventory and source bytes before writing regular files."""
    require(archive_path.stat().st_size == ZIP_BYTES and digest(archive_path) == ZIP_SHA256,
            "Research archive differs from the qualified original")
    with zipfile.ZipFile(archive_path) as archive:
        members = archive.infolist()
        names = [member.filename for member in members]
        require(names == sorted(set(names)) and len(names) == 39, "Archive inventory differs")
        manifest_name = PREFIX + "/artifact-manifest.json"
        require(manifest_name in names, "Archive manifest absent")
        manifest = json.loads(archive.read(manifest_name), object_pairs_hook=_unique)
        require(manifest["source_revision"] == REVISION and manifest["artifact_version"] == "1.0.0",
                "Archive source identity differs")
        source_files = manifest["files"]
        require(len(source_files) == 38 and set(names) ==
                {PREFIX + "/" + name for name in source_files} | {manifest_name},
                "Manifest inventory differs")
        total = 0
        payloads = {}
        for member in members:
            path = PurePosixPath(member.filename)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in member.filename
                    and path.parts[0] == PREFIX and len(path.parts) > 1
                    and stat.S_IFMT(member.external_attr >> 16) == stat.S_IFREG
                    and member.date_time == (1980, 1, 1, 0, 0, 0)
                    and member.compress_type == zipfile.ZIP_STORED
                    and member.file_size <= MAX_MEMBER_BYTES, "Unsafe or noncanonical archive member")
            total += member.file_size
            require(total <= MAX_SOURCE_BYTES, "Archive size limit reached")
            payload = archive.read(member)
            require(len(payload) == member.file_size, "Archive member length differs")
            if member.filename != manifest_name:
                relative = path.relative_to(PREFIX).as_posix()
                item = source_files[relative]
                require(item == {"bytes": len(payload), "sha256": sha256(payload).hexdigest()},
                        "Manifest member digest differs")
                require(payload == git(source, "show", REVISION + ":" + relative),
                        "Archive member differs from committed source")
            payloads[member.filename] = payload
    require(not out.exists(), "Extraction destination already exists")
    out.mkdir()
    for name, payload in payloads.items():
        target = out.joinpath(*PurePosixPath(name).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as file:
            file.write(payload)
    root = out / PREFIX
    require(not (root / ".git").exists(), "Extracted artifact unexpectedly contains Git metadata")
    return root, source_files


def compare_files(reference, observed, names):
    comparisons = {}
    for name in names:
        old, new = digest(reference / name), digest(observed / name)
        require(old == new, "Reproduction digest differs: " + name)
        comparisons[name] = new
    return comparisons


def qualify(root, out):
    require(sys.version_info >= (3, 12), "Use Python 3.12 or later")
    root, out = root.resolve(), out.resolve()
    require(not out.is_relative_to(root) and not out.exists(),
            "Choose a fresh qualification directory outside the checkout")
    require(out.parent.is_dir(), "Qualification output parent must exist")
    out.mkdir()
    logs = out / "logs"
    logs.mkdir()
    archive = out / (PREFIX + ".zip")
    build_env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    build_env.pop("PYTHONPATH", None)
    command([sys.executable, "-s", "-B", "-m", "workflow_lab.build_artifact",
             "--revision", REVISION, "--out", str(archive)], root, build_env, logs / "build.txt")
    extracted, inventory = safe_extract(archive, out / "extracted", root)
    environment = out / "stdlib-environment"
    venv.EnvBuilder(with_pip=False, clear=False).create(environment)
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    empty_path = out / "empty-path"
    empty_path.mkdir()
    clean = {"PATH": str(empty_path), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}
    if os.name == "nt":
        clean["SystemRoot"] = os.environ["SystemRoot"]
    probe = command([str(python), "-s", "-B", "-c",
                     "import importlib.util,json,sys; "
                     "assert importlib.util.find_spec('pip') is None; "
                     "print(json.dumps({'python':sys.version,'prefix':sys.prefix,'sys_path':sys.path}))"],
                    extracted, clean, logs / "stdlib-probe.json")
    probe_data = json.loads(probe)
    require(all(not str(path).startswith(str(root)) for path in probe_data["sys_path"]),
            "Development checkout leaked onto Python import path")
    saved = extracted / "reports/workflow-lab-v1"
    checks = {}
    for label, args in (
        ("saved", ["-m", "workflow_lab.check", str(saved)]),
        ("fresh", ["-m", "workflow_lab", "run", "--out", str(out / "fresh")]),
        ("replay", ["-m", "workflow_lab", "replay", "--from", str(saved), "--out", str(out / "replay")]),
        ("fresh-check", ["-m", "workflow_lab.check", str(out / "fresh")]),
        ("replay-check", ["-m", "workflow_lab.check", str(out / "replay")]),
    ):
        output = command([str(python), "-s", "-B", *args], extracted, clean, logs / (label + ".txt"))
        if label.endswith("check") or label == "saved":
            checks[label] = json.loads(output)
            require(checks[label]["status"] == "passed", "Independent checker failed")
    fresh_hashes = compare_files(saved, out / "fresh", DETERMINISTIC)
    replay_hashes = compare_files(saved, out / "replay", REPLAYED)
    for label in ("fresh", "replay"):
        receipt = read(out / label / "run.json")
        require(receipt["environment"]["checkout_commit"] is None
                and receipt["environment"]["dependencies"] == "Python standard library"
                and receipt["model_calls"] == receipt["input_tokens"] == receipt["output_tokens"]
                == receipt["paid_usd"] == 0 and receipt["provider_invoice"] is None,
                "Clean invocation identity or resource accounting differs")
    # Only synthetic packaging tests need Git; execution already passed with empty PATH.
    test_env = dict(clean)
    git_executable = shutil.which("git")
    require(git_executable is not None, "Synthetic Git packaging fixtures require Git")
    test_env["PATH"] = str(Path(git_executable).parent)
    test_output = command([str(python), "-s", "-B", "-m", "unittest", "discover",
                           "-s", "tests", "-p", "test_workflow_*.py", "-v"],
                          extracted, test_env, logs / "focused-tests.txt", timeout=180)
    require(re.search(r"Ran 36 tests\b", test_output.decode()) and test_output.decode().rstrip().endswith("OK"),
            "Focused test count or result differs")
    record = {
        "status": "passed", "artifact_version": "1.0.0", "archive_revision": REVISION,
        "archive_sha256": digest(archive), "archive_bytes": archive.stat().st_size,
        "archive_files": len(inventory), "all_manifest_and_git_source_members_verified": True,
        "qualification_code_revision": git(root, "rev-parse", "HEAD").decode().strip(),
        "qualifier_sha256": digest(Path(__file__)),
        "qualified_utc": datetime.now(timezone.utc).isoformat(),
        "host": {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version()},
        "stdlib_environment": probe_data, "checkout_on_execution_path": False,
        "provider_credentials_present": False, "pip_installed": False, "focused_tests_passed": 36,
        "fresh_deterministic_sha256": fresh_hashes, "replay_byte_identical_sha256": replay_hashes,
        "independent_checks": {name: {"status": check["status"], "totals": check["totals"]}
                               for name, check in checks.items()},
        "invocations": {label: {"sha256": digest(out / label / "run.json"),
                                "environment": read(out / label / "run.json")["environment"]}
                        for label in ("fresh", "replay")},
        "interpretation": "Scripted offline reproduction and independent arithmetic verification; zero model calls.",
    }
    path = out / "qualification.json"
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "passed", "receipt": str(path), "receipt_sha256": digest(path),
                      "archive_sha256": digest(archive), "focused_tests": 36}, sort_keys=True))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        qualify(Path(__file__).resolve().parents[1], args.out)
    except (ValueError, OSError, subprocess.SubprocessError, KeyError) as error:
        parser.exit(1, "Stopped: " + str(error) + "\n")
