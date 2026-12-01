"""Clean Git/archive reproduction: python3 -m workflow_lab --help."""
import argparse
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

from src.agenthon_quant.records import bounded_read, digest, strict_json, write_json

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "experiments/workflow-lab-v1"
PROTOCOL_COMMIT = "f3f33acbfcab57ac1ef7fa2e85e0a2c56e360605"
PROTOCOL_SHA = "26798f94606016d9f6a9095858488e588becad6dca5fdab8218cd95c28c2db33"
SEALED = ("observations.json", "timings.json")
GENERATED = ("scores.json", "summary.json", "public.json", "matrix.svg", "README.md", "timing-public.json")


def load(path):
    return strict_json(bounded_read(path, 16 * 1024 * 1024))


def sha(path):
    return digest(path.read_bytes())


def sources():
    paths = sorted((ROOT / "workflow_lab").glob("*.py"))
    paths += [ROOT / "src/agenthon_quant" / name for name in ("__init__.py", "resources.py", "records.py")]
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}


def version():
    if (ROOT / ".git").exists():
        return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                      text=True, timeout=5).strip()
    return None


def inputs():
    if sha(FIXTURES / "protocol.json") != PROTOCOL_SHA:
        raise ValueError("Frozen protocol differs")
    protocol = load(FIXTURES / "protocol.json")
    cases = load(FIXTURES / "cases.json")
    if sha(FIXTURES / "cases.json") != protocol["roster_sha256"] or [c["id"] for c in cases] != protocol["roster"]:
        raise ValueError("Frozen roster differs")
    return protocol, cases


def identity(files, revision):
    return dict(protocol_commit=PROTOCOL_COMMIT, protocol_sha256=sha(FIXTURES / "protocol.json"),
                roster_sha256=sha(FIXTURES / "cases.json"), implementation_commit=revision,
                source_sha256=digest(json.dumps(files, sort_keys=True).encode()))


def score(observations):
    # This is the first point at which the scorer and transfer fixtures are loaded.
    from .controller import execute
    from .grading import grade, reference

    rows = []
    for obs in observations:
        grades = {}
        for method, condition in obs["conditions"].items():
            program = condition.get("program") if condition["status"] == "complete" else None
            grades[method] = grade(program, obs["inputs"], execute)
        rows.append(dict(id=obs["id"], reference=reference(obs["inputs"]), grades=grades))
    return rows


def seal(out, runtime, id_record, files):
    write_json(out / "capture-receipt.json", dict(mode="scripted_offline", identity=id_record,
               files_sha256=files, producer_environment=runtime, sealed={n:sha(out/n) for n in SEALED}))


def read_seal(base, cases, files):
    receipt = load(base / "capture-receipt.json")
    ident = receipt["identity"]
    if (receipt["mode"] != "scripted_offline" or ident != identity(files, ident["implementation_commit"])
            or files != receipt["files_sha256"] or receipt["sealed"] != {n:sha(base/n) for n in SEALED}):
        raise ValueError("Capture, frozen inputs or implementation differ")
    observations, timings = [load(base / name) for name in SEALED]
    if len(observations) != len(cases) or any(
            {k:row[k] for k in case} != case for row,case in zip(observations,cases,strict=True)):
        raise ValueError("Recorded task assignment differs")
    return receipt, observations, timings


def produce(mode, out, saved=None):
    if sys.version_info < (3,12):
        raise ValueError("Use Python 3.12 or later")
    _, cases = inputs()
    files = sources()
    runtime = dict(python=platform.python_version(), implementation=platform.python_implementation(),
                   system=platform.system(), machine=platform.machine(), os_release=platform.release(),
                   dependencies="Python standard library", checkout_commit=version())
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    start = datetime.now(timezone.utc).isoformat()
    began = perf_counter_ns()
    if mode == "run":
        from .capture import capture
        observations, times = capture(cases)
        for name, value in zip(SEALED, (observations,times), strict=True):
            write_json(out/name,value)
        seal(out,runtime,identity(files,runtime["checkout_commit"]),files)
    else:
        saved_run = load(saved / "run.json")
        expected_hashes = {name: sha(saved / name) for name in (*SEALED, "capture-receipt.json", *GENERATED)}
        if saved_run["status"] != "complete" or saved_run["artifacts_sha256"] != expected_hashes:
            raise ValueError("Saved run receipt differs from its artifacts")
        original_receipt, _, _ = read_seal(saved, cases, files)
        if saved_run["identity"] != original_receipt["identity"]:
            raise ValueError("Saved run identity differs from sealed capture")
        for name in (*SEALED,"capture-receipt.json"):
            (out/name).write_bytes((saved/name).read_bytes())

    receipt, observations, times = read_seal(out,cases,files)
    grades = score(observations)
    write_json(out/"scores.json",grades)
    from .render import render
    render(out,observations,grades,times,receipt["identity"])
    if mode == "replay":
        for name in GENERATED:
            if sha(saved/name) != sha(out/name):
                raise ValueError(f"Replayed artifact differs: {name}")
    write_json(out/"run.json",dict(mode=mode,status="complete",started_utc=start,
               ended_utc=datetime.now(timezone.utc).isoformat(), elapsed_ns=perf_counter_ns()-began,
               environment=runtime, identity=receipt["identity"],
               model_calls=0,input_tokens=0,output_tokens=0,provider_invoice=None,paid_usd=0,
               artifacts_sha256={name:sha(out/name) for name in (*SEALED,"capture-receipt.json",*GENERATED)}))
    print(f"{mode} complete: {out}")


def main():
    parser = argparse.ArgumentParser(description="Run the scripted financial workflow lab or replay its saved declarations.")
    subs = parser.add_subparsers(dest="mode", required=True)
    for name in ("run","replay"):
        sub = subs.add_parser(name)
        if name == "replay":
            sub.add_argument("--from",dest="saved",type=Path,required=True)
        sub.add_argument("--out",type=Path,required=True,help="New writable directory")
    args = parser.parse_args()
    try:
        produce(args.mode,args.out,getattr(args,"saved",None))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1,f"Stopped: {exc}\n")


if __name__ == "__main__":
    main()
