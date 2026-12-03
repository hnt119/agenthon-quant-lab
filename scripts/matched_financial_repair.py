"""Register, qualify, run once, or independently replay the matched financial study."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import check_feedback_access
from scripts.run_feedback_pilot import atomic
from matched_lab import matched_cases as cases, matched_runner as runner, matched_score as score
from matched_lab import matched_audit, matched_transport as transport

STUDY = "matched-financial-repair-v1"
HERE = ROOT / "experiments" / STUDY
PRIVATE = Path.home() / ".local" / "share" / "agenthon-quant-lab" / STUDY
MANIFEST = HERE / "manifest.json"
CAP = 505_728_000
FILES = (
    "matched_lab/__init__.py",
    "matched_lab/matched_cases.py", "matched_lab/matched_score.py", "matched_lab/matched_audit.py",
    "matched_lab/matched_runner.py", "matched_lab/matched_transport.py", "matched_lab/matched_recovery.py", "scripts/matched_financial_repair.py",
    "scripts/check_feedback_access.py", "scripts/run_feedback_comparison.py", "scripts/run_feedback_pilot.py",
    "scripts/prepare_feedback_comparison.py", "scripts/score_feedback_pilot.py",
    "experiments/feedback-pilot-v1/pilot.py", "experiments/feedback-pilot-v1/gateway.py",
    "experiments/feedback-pilot-v1/manifest.json",
)


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=runner.unique)


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def assignment_order(packet, manifest):
    arms = manifest["arms"]
    return [(case, arms[(index + rep - 1 + offset) % len(arms)], rep)
            for rep in (1, 2) for index, case in enumerate(packet) for offset in range(len(arms))]


def manifest_for(packet):
    manifest = dict(study_id=STUDY, schema_version=1, model="gpt-6-luna", model_revision="undated alias",
        arms=list(runner.ARMS), families=8, economic_templates=4, repetitions=2,
        limits=dict(calls_per_arm=3, input_tokens_per_call=3000, output_tokens_per_call=256,
                    seconds_per_arm=90, arm_assignments=192, generation_slots=576),
        max_count_operations=576, campaign_seconds=10800, maximum_reservation_nanousd=CAP,
        protocol_sha256=file_hash(HERE/"protocol.md"), price_sha256=file_hash(HERE/"prices.json"),
        instructions_sha256=sha256(runner.INSTRUCTIONS.encode()).hexdigest(),
        implementation_sha256={path:file_hash(ROOT/path) for path in FILES},
        private_packet_sha256=score.digest(packet), analysis=dict(primary="inspection_minus_direct",
            minimum_gain_pp=10, maximum_damage_percent=5, minimum_preservation_percent=95,
            cluster="economic_template", sensitivity_cluster="family", draws=10000, seed=61427))
    schedule = [(case["id"], arm, rep) for case, arm, rep in assignment_order(packet, manifest)]
    manifest["assignment_order_sha256"] = score.digest(schedule)
    require(len(set(schedule)) == 192, "assignment inventory differs")
    return manifest


def packet_at(store):
    path = store/"cases.json"
    require(not store.is_symlink() and not path.is_symlink() and store.stat().st_mode & 0o077 == 0
            and path.stat().st_mode & 0o077 == 0, "private storage permissions")
    return read(path)


def register():
    require(not MANIFEST.exists(), "a public registration already exists")
    if not PRIVATE.exists():
        PRIVATE.mkdir(mode=0o700, parents=True)
        atomic(PRIVATE/"cases.json", score.canonical(cases.make_packet(secrets.token_bytes(32))))
    require(not (PRIVATE/"live").exists(), "private campaign already opened")
    packet = packet_at(PRIVATE)
    manifest = manifest_for(packet)
    receipt = score.qualify_private(packet, manifest)
    atomic(HERE/"case-qualification.json", score.canonical(receipt))
    atomic(MANIFEST, score.canonical(manifest))
    return dict(status="registered", manifest_sha256=file_hash(MANIFEST), private_cases=len(packet))


class FixtureProvider:
    """A schema-following fixture for transport validation; no network implementation."""
    def __init__(self):
        self.calls = 0

    def __call__(self, operation, body, timeout, cancelled):
        self.calls += 1
        if operation == "count":
            answer = dict(object="response.input_tokens", input_tokens=1400)
        else:
            require(operation == "generate", "unknown mock operation")
            properties = body["text"]["format"]["schema"]["properties"]
            key, rule = next(iter(properties.items()))
            choice = "KEEP" if key == "edit" else rule["enum"][0]
            answer = dict(id="resp_qualification_"+str(self.calls), model="gpt-6-luna", status="completed",
                service_tier="default", output=[dict(type="message", role="assistant", status="completed",
                content=[dict(type="output_text", text=json.dumps({key:choice}))])],
                usage=dict(input_tokens=1400, output_tokens=18, total_tokens=1418,
                           input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0)))
        raw = transport.canonical(answer)
        return dict(status=200, request_id="req_qualification_"+str(self.calls), fault=None,
                    raw=base64.b64encode(raw).decode(), latency_seconds=0.01)


def run_sessions(folder, packet, manifest, dispatch, *, progress=False):
    output = folder/"sessions"
    output.mkdir(mode=0o700)
    rows = []
    for index, (case, arm, rep) in enumerate(assignment_order(packet, manifest)):
        # An existing attempt is never repeated. Transport records precede the final session.
        session_id = runner.fingerprint([manifest["study_id"], manifest["model"], case["id"], arm, rep])[:32]
        atomic(output/f"{index:03}.opened.json", dict(case_id=case["id"], arm=arm, repetition=rep,
              session_id=session_id, manifest_sha256=score.digest(manifest)))
        row = runner.run_arm(case, arm, rep, manifest, dispatch)
        atomic(output/f"{index:03}.json", score.canonical(row))
        rows.append(row)
        if progress and (len(rows) % 16 == 0 or row["stop_dispatch"]):
            totals = dispatch.totals()
            print(f'{len(rows)}/192 sessions recorded; '
                  f'{totals["generations_reserved"]} generation reservations; '
                  f'{totals["settled_nanousd"] / 1e9:.8f} USD settled at list price; '
                  f'{totals["held_nanousd"] / 1e9:.8f} USD held', file=sys.stderr, flush=True)
        if row["stop_dispatch"]:
            break
    return rows


def open_campaign(folder, manifest, mode, project):
    folder.mkdir(mode=0o700, exist_ok=False)
    now = datetime.now(timezone.utc)
    expires = transport.instant(read(HERE/"prices.json")["valid_until_utc"])
    deadline = now + timedelta(seconds=manifest["campaign_seconds"])
    if mode == "live":
        require(now < expires, "price qualification has expired")
        deadline = min(deadline, expires)
    header = dict(manifest_sha256=score.digest(manifest), mode=mode, opened_utc=now.isoformat(),
                  deadline_utc=deadline.isoformat(), project_sha256=sha256(project.encode()).hexdigest())
    atomic(folder/"launch.json", header)
    return dict(project_id=project, allocation_nanousd=CAP, deadline_utc=deadline.isoformat(),
                manifest_sha256=header["manifest_sha256"], price_receipt_sha256=manifest["price_sha256"])


def verify_public_registration():
    """Check the frozen source and public commitments without entering the private store."""
    manifest = read(MANIFEST)
    standin = manifest_for(cases.make_packet(b"offline-public-registration-check".ljust(32, b".")))
    for key in ("private_packet_sha256", "assignment_order_sha256"):
        value = manifest[key]
        require(isinstance(value, str) and len(value) == 64 and bytes.fromhex(value) != bytes(32),
                "invalid registration commitment")
        standin[key] = value
    require(standin == manifest and file_hash(MANIFEST) == score.digest(manifest), "public registration mismatch")
    admission = read(HERE/"case-qualification.json")
    require(admission["status"] == "passed" and admission["private_cases"] == 24
            and admission["packet_sha256"] == manifest["private_packet_sha256"]
            and admission["manifest_sha256"] == score.digest(manifest), "admission identity")
    receipt = read(HERE/"qualification.json")
    require(receipt == qualification_receipt(score.digest(manifest)), "offline qualification identity")
    return dict(status="verified", manifest_sha256=score.digest(manifest), scope="code and public commitments",
                private_regrading="requires registering machine")


def verify_registration():
    packet = packet_at(PRIVATE)
    manifest = read(MANIFEST)
    require(manifest_for(packet) == manifest and score.digest(manifest) == file_hash(MANIFEST),
            "registered code, price, input or protocol changed")
    require(score.qualify_private(packet, manifest) == read(HERE/"case-qualification.json"),
            "private reference qualification changed")
    return packet, manifest


def score_folder(folder, packet, manifest, rows):
    mode = read(folder/"launch.json")["mode"]
    audit = matched_audit.audit(folder, rows, manifest, score.digest(manifest), cases=packet)
    result = score.score_records(packet, rows, manifest, mode=mode, dispatch_audit=audit)
    score.verify_public(result)
    return result


def qualify():
    _, registered = verify_registration()
    # Exercise the same code and entire request schedule on unrelated non-scored numbers.
    packet = cases.make_packet(b"public-rehearsal-only-separate-packet-v1")
    manifest = manifest_for(packet)
    with TemporaryDirectory(prefix="matched-public-rehearsal-") as directory:
        folder = Path(directory)/"mock"
        opts = open_campaign(folder, manifest, "scripted_mock", "proj_qualification")
        fake = FixtureProvider()
        dispatch = transport.make_mock_dispatch(folder, fake, **opts)
        try:
            rows = run_sessions(folder, packet, manifest, dispatch)
            accounting = dispatch.totals()
        finally:
            dispatch.close()
        require(len(rows) == 192 and all(row["status"] == "complete" for row in rows)
                and fake.calls == 1152 and accounting["simulated_model_calls"] == 576,
                "full fixture schedule did not complete")
        score_folder(folder, packet, manifest, rows)
    return qualification_receipt(score.digest(registered))


def qualification_receipt(binding):
    return dict(schema_version=1, status="passed", evidence="offline synthetic qualification",
                manifest_sha256=binding, model_calls=0, paid_usd=0,
                separate_fixture=True, simulated_sessions=192, simulated_generations=576,
                simulated_counts=576, private_replay="passed", public_aggregate_check="passed")


def check_live_gate(manifest, expected, cap_text, qualification):
    require(expected == score.digest(manifest) and cap_text == "0.505728", "manifest or stricter cap mismatch")
    require(qualification == qualification_receipt(expected), "offline qualification required")
    require(datetime.now(timezone.utc) < transport.instant(read(HERE/"prices.json")["valid_until_utc"]),
            "price qualification expired")
    require(not (PRIVATE/"live").exists(), "campaign already opened; use score, never redispatch")


def live(args):
    packet, manifest = verify_registration()
    check_live_gate(manifest, args.manifest_sha256, args.authorize_usd, read(HERE/"qualification.json"))
    # Check project/model metadata before opening a campaign or dispatching any private input.
    access = check_feedback_access.check_access()
    require(access["status"] == "passed" and access["model"] == manifest["model"],
            "project/model access blocked: "+str(access["reason"]))
    project = os.environ["OPENAI_PROJECT_ID"]
    folder = PRIVATE/"live"
    opts = open_campaign(folder, manifest, "live", project)
    atomic(folder/"model-access.json", dict(access, matched_manifest_sha256=score.digest(manifest)))
    dispatch = transport.make_live_dispatch(folder, **opts)
    try:
        rows = run_sessions(folder, packet, manifest, dispatch, progress=True)
        accounting = dispatch.totals()
    finally:
        dispatch.close()
    return dict(status="complete" if len(rows)==192 and not rows[-1]["stop_dispatch"] else "stopped",
                recorded_sessions=len(rows), assigned_sessions=192, accounting=accounting,
                private_campaign=str(folder), next="score")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("register")
    commands.add_parser("check-private")
    commands.add_parser("check-public-registration")
    q = commands.add_parser("qualify")
    q.add_argument("--out", type=Path, required=True)
    run = commands.add_parser("run")
    run.add_argument("--authorize-usd", required=True)
    run.add_argument("--manifest-sha256", required=True)
    replay = commands.add_parser("score")
    replay.add_argument("--out", required=True, type=Path)
    public = commands.add_parser("verify-public")
    public.add_argument("exhibit", type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    if args.action == "register":
        result = register()
    elif args.action == "check-public-registration":
        result = verify_public_registration()
    elif args.action == "check-private":
        packet, manifest = verify_registration()
        result = dict(status="passed", cases=len(packet), manifest_sha256=score.digest(manifest))
    elif args.action == "qualify":
        require(not args.out.exists(), "output exists")
        result = qualify()
        atomic(args.out, score.canonical(result))
    elif args.action == "run":
        result = live(args)
    elif args.action == "score":
        packet, manifest = verify_registration()
        folder = PRIVATE/"live"
        paths = sorted((folder/"sessions").glob("[0-9][0-9][0-9].json"))
        rows = [read(p) for p in paths]
        require([p.name for p in paths] == [f"{i:03}.json" for i in range(len(rows))], "record sequence")
        if len(rows) < manifest["limits"]["arm_assignments"]:
            from matched_lab import matched_recovery
            result = matched_recovery.recover(folder, packet, manifest)
        else:
            result = score_folder(folder, packet, manifest, rows)
        atomic(args.out, score.canonical(result))
        result = dict(status="verified", output=str(args.out), sha256=file_hash(args.out))
    else:
        exhibit = read(args.exhibit)
        if exhibit.get("report_kind") == "stopped_campaign":
            from matched_lab import matched_recovery
            matched_recovery.verify_public_recovery(exhibit)
        else:
            score.verify_public(exhibit)
        result = dict(status="verified", scope="released aggregate statistics", model_calls=0)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError) as exc:
        raise SystemExit("Stopped: "+str(exc)) from None
