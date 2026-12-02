"""Freeze and render the two-model comparison without contacting a provider."""
import argparse
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "experiments/feedback-comparison-v2"
DEFAULT = HERE / "manifest.json"
V1 = ROOT / "experiments/feedback-pilot-v1"
SPEC = importlib.util.spec_from_file_location("unchanged_feedback_preparation", V1 / "pilot.py")
original = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(original)
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
LIMITS = dict(max_requests=240, per_model_requests=120, max_input_tokens=10000,
              max_output_tokens=512, max_request_bytes=16000, max_response_bytes=131072,
              whole_campaign_deadline_seconds=3600, per_request_timeout_seconds=30,
              retries=0, max_count_requests=240, max_metadata_requests=2)
VERIFIED_RATES = {
    "gpt-6-luna": (100, 10, 500, 250),
    "gpt-6.2-sol": (2000, 100, 10000, 5000),
}
VERIFIED_WRITES = {"gpt-6-luna": (125, None), "gpt-6.2-sol": (2500, 5000)}
PRICE_FIELDS = ("ordinary_input_nanousd_per_token", "cached_input_nanousd_per_token",
                "output_nanousd_per_token", "reservation_input_nanousd_per_token")


def require(ok, code):
    if not ok:
        raise ValueError("comparison/" + code)


def canonical(value):
    return original.canonical(value)


def digest(raw):
    return sha256(raw).hexdigest()


def load_manifest(path=DEFAULT):
    m = original.read(path)
    old = original.manifest_valid()
    require(m["schema_version"] == 2 and m["study_id"] == "financial-feedback-comparison-v2",
            "study_identity")
    require(m["previous_manifest_sha256"] == digest((V1 / "manifest.json").read_bytes()),
            "previous_manifest_changed")
    for key in ("private_commitments", "prompt_sha256", "contracts_sha256", "source_sha256",
                "parameters", "analysis", "conditions", "repetitions", "families",
                "initial_controls", "initial_defects", "private_case_count"):
        require(m[key] == old[key], "frozen_" + key)
    require(m["scorer_sha256"] == digest((ROOT / "scripts/score_feedback_pilot.py").read_bytes()),
            "original_scoring_changed")
    require(all(type(m.get(key)) is int and m[key] == value for key, value in LIMITS.items()),
            "resource_limits")
    require(m["aggregate_authorization_nanousd"] == 20_000_000_000
            and m["authorization_expiry_utc"] == "2026-12-09T23:59:59Z", "authorization_limits")
    require(isinstance(m["models"], list) and [r["id"] for r in m["models"]] == list(MODELS),
            "model_inventory")
    total = 0
    for model in m["models"]:
        prices = model["prices"]
        require(all(type(prices.get(k)) is int and prices[k] > 0 for k in PRICE_FIELDS), "unknown_tariff")
        require(tuple(prices[k] for k in PRICE_FIELDS) == VERIFIED_RATES[model["id"]],
                "unqualified_tariff")
        require((prices.get("published_cache_write_nanousd_per_token"),
                 prices.get("published_long_cache_write_nanousd_per_token")) == VERIFIED_WRITES[model["id"]],
                "unqualified_cache_tariff")
        require(prices["reservation_input_nanousd_per_token"] >= max(
            prices["ordinary_input_nanousd_per_token"], prices["cached_input_nanousd_per_token"]),
            "input_reservation")
        require(prices["service"] == "Standard global, no regional premium"
                and prices["input_count_nanousd"] == 0, "service_tariff")
        maximum = 120 * (10000 * prices["reservation_input_nanousd_per_token"]
                         + 512 * prices["output_nanousd_per_token"])
        require(model["maximum_reservation_nanousd"] == maximum, "model_reservation")
        total += maximum
    require(m["maximum_reservation_nanousd"] == total <= m["aggregate_authorization_nanousd"],
            "aggregate_reservation")
    require(m["assignment_order"] == "v1 case/repetition/condition order, alternating model priority",
            "assignment_order")
    return m


def request(case, condition, model):
    require(model in MODELS, "unsupported_model")
    result = original.request(case, condition)
    result["model"] = model
    return result


def expected_slots(cases, manifest):
    require(len(cases) == 20 and len({c["id"] for c in cases}) == 20, "twenty_unique_cases")
    rows, model_counts = [], Counter()
    for rep in range(3):
        for i, case in enumerate(cases):
            conditions = ("masked", "verifier") if (rep + i) % 2 == 0 else ("verifier", "masked")
            for ci, condition in enumerate(conditions):
                models = MODELS if (rep + i + ci) % 2 == 0 else MODELS[::-1]
                for model in models:
                    raw = canonical(request(case, condition, model))
                    require(len(raw) <= manifest["max_request_bytes"], "request_bytes")
                    identity = digest(canonical([model, case["id"], rep, condition]))[:24]
                    rows.append(dict(index=len(rows), model_index=model_counts[model], model=model,
                                     request_id=identity, case_id=case["id"], repetition=rep,
                                     condition=condition, filename=identity + ".json",
                                     request_sha256=digest(raw), request_bytes=len(raw)))
                    model_counts[model] += 1
    require(len(rows) == 240 and len({r["request_id"] for r in rows}) == 240
            and model_counts == dict.fromkeys(MODELS, 120), "slot_inventory")
    return rows


def write_private(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())


def prepare(bundle, out, manifest_path=DEFAULT):
    manifest = load_manifest(manifest_path)
    cases = original.load_cases(bundle, manifest)
    out = Path(out)
    require(not out.is_symlink(), "private_output_symlink")
    out = out.resolve()
    require(not out.is_relative_to(ROOT) and not out.exists(), "private_output_must_be_new")
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    slots = expected_slots(cases, manifest)
    by_id = {case["id"]: case for case in cases}
    for slot in slots:
        rendered = request(by_id[slot["case_id"]], slot["condition"], slot["model"])
        write_private(out / slot["filename"], rendered)
    write_private(out / "requests.json", dict(mode="offline_render_only",
                  manifest_sha256=digest(Path(manifest_path).read_bytes()), requests=slots))
    return dict(schema_version=2, study_id=manifest["study_id"], mode="offline_render_only",
                manifest_sha256=digest(Path(manifest_path).read_bytes()), requests=240,
                requests_per_model=dict.fromkeys(MODELS, 120), cases=20, repetitions=3,
                defective_assignments_per_condition_per_model=30,
                control_assignments_per_condition_per_model=30,
                max_request_bytes=max(row["request_bytes"] for row in slots),
                maximum_reservation_nanousd=manifest["maximum_reservation_nanousd"],
                inventory_sha256=digest(canonical(slots)), model_calls=0, paid_usd=0,
                private_requests_retained=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=DEFAULT)
    parser.add_argument("--public-receipt", type=Path)
    args = parser.parse_args()
    try:
        result = prepare(args.bundle, args.out, args.manifest)
        if args.public_receipt:
            with args.public_receipt.open("xb") as stream:
                stream.write(canonical(result))
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(1, "Comparison preparation failed; no private details emitted\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
