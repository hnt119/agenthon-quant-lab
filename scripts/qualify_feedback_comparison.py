"""Exercise the complete two-model comparison with synthetic provider replies only.

Private requests remain in a new steward-only directory. The public receipt contains
aggregate counts and content hashes, without task inputs, replies or references.
"""
import argparse
import base64
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_feedback_comparison as runtime
from scripts import score_feedback_comparison as scorer

DEFAULT_MANIFEST = ROOT / "experiments/feedback-comparison-v2/manifest.json"


def require(ok, code):
    if not ok:
        raise ValueError("comparison_qualification/" + code)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def mock_transport_factory(counter):
    """Return data-only mocks; this factory never initializes provider transport."""
    def factory(model, project, key_env):
        require(project == "proj_offline_qualification" and key_env == "UNSET_OFFLINE_KEY", "mock_identity")
        def transport(operation, body, timeout, cancelled):
            require(0 < timeout <= 30 and not cancelled(), "bounded_mock_request")
            counter[(model, operation)] += 1
            number = sum(counter.values())
            if operation == "access":
                value = dict(id=model, object="model", created=1, owned_by="offline_mock")
            elif operation == "count":
                require(body["model"] == model, "count_model")
                value = dict(object="response.input_tokens", input_tokens=600)
            elif operation == "generate":
                require(body["model"] == model, "generation_model")
                view = json.loads(body["input"][0]["content"][0]["text"])
                original = view["provisional_program"]
                decision = dict(operation=original["operation"], rule=original["rule"],
                                classification="unresolved", abstain=False)
                value = dict(model=model, id="resp_mock_" + str(number), service_tier="default",
                    status="completed", output=[dict(type="message", role="assistant", status="completed",
                    content=[dict(type="output_text", text=runtime.p.canonical(decision).decode())])],
                    usage=dict(input_tokens=600, output_tokens=40, total_tokens=640,
                        input_tokens_details=dict(cached_tokens=0),
                        output_tokens_details=dict(reasoning_tokens=0)))
            else:
                raise ValueError("comparison_qualification/unknown_operation")
            return dict(status=200, request_id="req_mock_" + str(number),
                        raw=base64.b64encode(runtime.p.canonical(value)).decode(),
                        fault=None, latency_seconds=.01)
        return transport
    return factory


def qualify(bundle, out, manifest_path=DEFAULT_MANIFEST):
    manifest_path, out = Path(manifest_path).resolve(), Path(out)
    require(not out.exists() and not out.is_symlink(), "output_must_be_new")
    require(not out.resolve().is_relative_to(ROOT), "private_output_outside_source")
    out.mkdir(mode=0o700, parents=False)
    manifest = runtime.protocol.load_manifest(manifest_path)
    manifest_hash = digest(manifest_path)
    prepared = runtime.protocol.prepare(bundle, out / "rendered", manifest_path)
    reference = scorer.audit.audit_files(Path(bundle), scorer.V1 / "manifest.json", scorer.V1 / "gateway.py")
    require(reference["status"] == "passed", "independent_references")
    gates = out / "qualification-gates"
    gates.mkdir(mode=0o700)
    now = datetime.now(timezone.utc)
    expiry = min(now + timedelta(hours=2), datetime(2026,12,9,23,59,59,tzinfo=timezone.utc))
    require(now < expiry, "price_expired")
    qualification = dict(manifest_sha256=manifest_hash, status="passed", generation_slots=240, model_calls=0,
                         implementation_sha256=runtime.implementation_identity()["sha256"],
                         fixture_scope="Self-contained offline admission fixture. No live authorization.")
    prices = dict(manifest_sha256=manifest_hash, models=manifest["models"], standard_global=True,
                  unknown_premiums=[], input_count_price_usd="0", verified_utc=now.isoformat(),
                  valid_until_utc=expiry.isoformat())
    overlap = dict(status="passed", generation_dispatches=0, settled_nanousd=0, held_nanousd=0,
                   previous_manifest_sha256=manifest["previous_manifest_sha256"],
                   roots=[dict(path=str((out/"absent-prior-campaign").resolve()), campaign_sha256=None)])
    runtime.previous.atomic(gates / "overlap.json", overlap)
    runtime.previous.atomic(gates / "qualification.json", qualification)
    runtime.previous.atomic(gates / "references.json", reference)
    runtime.previous.atomic(gates / "prices.json", prices)
    authorization = dict(schema_version=1, authorized_by="hnt119", project_id="proj_offline_qualification",
        accept_model_alias_limitation=True, manifest_sha256=manifest_hash,
        launcher_sha256=digest(ROOT / "scripts/run_feedback_comparison.py"), maximum_usd="20",
        implementation_sha256=runtime.implementation_identity()["sha256"],
        campaign_path_sha256=sha256(str((out/"campaign").resolve()).encode()).hexdigest(),
        issued_utc=now.isoformat(), expires_utc=expiry.isoformat(),
        qualification_sha256=digest(gates / "qualification.json"),
        reference_sha256=digest(gates / "references.json"), price_sha256=digest(gates / "prices.json"),
        overlap_sha256=digest(gates / "overlap.json"))
    runtime.previous.atomic(gates / "authorization.json", authorization)
    args = SimpleNamespace(manifest=manifest_path, manifest_sha256=manifest_hash, bundle=Path(bundle),
        out=out/"campaign", authorization=gates/"authorization.json", qualification=gates/"qualification.json",
        references=gates/"references.json", prices=gates/"prices.json", overlap=gates/"overlap.json", authorize_usd="20",
        project_id="proj_offline_qualification", key_env="UNSET_OFFLINE_KEY", cancel_file=out/"cancel", live=False)
    calls = Counter()
    transport = mock_transport_factory(calls)
    first = runtime.launch(args, transport_factory=transport)
    require(first["mode"] == "scripted_mock" and len(first["records"]) == 240
            and all(row["status"] == "complete" for row in first["records"]), "complete_mock_inventory")
    require(calls == Counter({(model,op): count for model in runtime.MODELS
                             for op,count in (("access",1),("count",120),("generate",120))}), "exact_operation_inventory")
    before = calls.copy()
    second = runtime.launch(args, transport_factory=transport)
    require(calls == before and first["ledger"] == second["ledger"], "restart_dispatched_again")
    (out/"cancel").touch()
    runtime.launch(args, transport_factory=transport)
    require(calls == before, "cancellation_dispatched")
    checked = scorer.score_files(Path(bundle), args.out, manifest_path)
    require(checked["mode"] == "scripted_mock" and checked["actual_model_calls"] == 0
            and checked["actual_paid_usd"] == 0, "scoring_mock_provenance")
    require(len(checked["comparison_table"]) == 4 and all(row["successful_repairs"] == 0
            and row["correct_controls_preserved"] == 30 and row["new_errors"] == 0
            and row["invalid_outcomes"] == row["missing_outcomes"] == 0
            for row in checked["comparison_table"]), "independent_known_outcomes")
    require(first["ledger"]["requests_reserved"] == 240 and first["ledger"]["held_nanousd"] == 0,
            "complete_mock_accounting")
    runtime.previous.atomic(out / "independent-score.json", checked)
    receipt = dict(schema_version=1, study_id=manifest["study_id"], status="passed", mode="scripted_mock",
        manifest_sha256=manifest_hash, generation_slots=240, model_calls=0, paid_usd=0,
        implementation_sha256=runtime.implementation_identity()["sha256"],
        request_preparation=prepared, independent_references=reference["status"],
        synthetic_operation_inventory={model:{op:calls[(model,op)] for op in ("access","count","generate")}
                                       for model in runtime.MODELS},
        synthetic_ledger=first["ledger"], independent_mock_scoring="passed",
        independent_score_sha256=digest(out / "independent-score.json"),
        restart_without_new_dispatch=True, cancellation_without_new_dispatch=True,
        results_scope="Mocks preserve every original program. These checks establish plumbing only.",
        private_material_emitted=False, private_inputs_and_requests_retained=True,
        launcher_sha256=digest(ROOT / "scripts/run_feedback_comparison.py"),
        preparation_sha256=digest(ROOT / "scripts/prepare_feedback_comparison.py"),
        scorer_sha256=digest(ROOT / "scripts/score_feedback_comparison.py"),
        qualifier_sha256=digest(Path(__file__)))
    runtime.previous.atomic(out / "public-qualification.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, type=Path)
    parser.add_argument("--public-receipt", type=Path)
    args = parser.parse_args()
    try:
        receipt = qualify(args.bundle, args.out, args.manifest)
        if args.public_receipt:
            with args.public_receipt.open("xb") as stream:
                stream.write(runtime.p.canonical(receipt))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError):
        parser.exit(1, "Offline comparison qualification failed; no private details emitted\n")
    print(json.dumps(receipt,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
