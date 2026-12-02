"""One credential-safe GET of frozen model metadata; no inference or private tasks."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("feedback_access_transport", ROOT / "scripts/run_feedback_pilot.py")
launch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launch)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def check_access(timeout=15, environ=None, transport_factory=None):
    """Return only allowlisted metadata; injectable transport is for offline tests."""
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 30:
        raise ValueError("access/timeout_bound")
    env = os.environ if environ is None else environ
    project = env.get("OPENAI_PROJECT_ID", "")
    key = env.get("OPENAI_API_KEY", "")
    result = {
        "schema_version": 1, "operation": "read_model_metadata",
        "origin": "https://api.openai.com", "method": "GET",
        "route": "/v1/models/" + launch.pilot.MODEL,
        "model": launch.pilot.MODEL,
        "manifest_sha256": sha256((launch.HERE / "manifest.json").read_bytes()).hexdigest(),
        "started_utc": utc_now(), "finished_utc": None,
        "timeout_seconds": timeout, "maximum_requests": 1, "request_attempts": 0,
        "retries": 0, "http_status": None, "provider_request_id": None,
        "response_sha256": None, "response_bytes": None,
        "project_id_sha256": sha256(project.encode()).hexdigest() if project else None,
        "status": "blocked", "reason": None,
        "model_calls": 0, "paid_usd": 0, "inference_qualified": False,
    }
    try:
        if not key or not project:
            result["reason"] = "missing_environment_credentials"
            return result
        if not re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}", project) or not key.isascii() or any(c.isspace() for c in key):
            result["reason"] = "invalid_environment_credentials"
            return result
        factory = launch.ProjectTransport if transport_factory is None else transport_factory
        transport = factory(project, "OPENAI_API_KEY")
        result["request_attempts"] = 1
        meta, raw = launch.invoke(transport, "access", None, timeout, lambda: False)
        status = meta["status"]
        if type(status) is int and 100 <= status <= 599:
            result["http_status"] = status
        request_id = meta["request_id"]
        if isinstance(request_id, str) and re.fullmatch(r"req_[A-Za-z0-9_-]{1,120}", request_id):
            result["provider_request_id"] = request_id
        result["response_sha256"] = sha256(raw).hexdigest()
        result["response_bytes"] = len(raw)
        if meta["fault"] is not None:
            result["reason"] = "http_rejected" if result["http_status"] not in (None, 200) else "transport_failed"
            return result
        if status != 200:
            result["reason"] = "http_rejected"
            return result
        if not raw or len(raw) > 8192:
            result["reason"] = "response_size"
            return result
        model = json.loads(raw, object_pairs_hook=launch.pilot.unique)
        if not isinstance(model, dict) or model.get("id") != launch.pilot.MODEL or model.get("object") != "model" or type(model.get("created")) is not int or model["created"] <= 0 or not isinstance(model.get("owned_by"), str):
            result["reason"] = "model_identity_rejected"
            return result
        result["status"] = "passed"
        result["reason"] = "model_metadata_access_confirmed"
        return result
    except (ValueError, TypeError, KeyError, OSError, TimeoutError, InterruptedError):
        result["reason"] = "access_check_failed"
        return result
    finally:
        result["finished_utc"] = utc_now()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New receipt path in an existing private directory")
    parser.add_argument("--timeout-seconds", type=float, default=15)
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout_seconds) or not 0 < args.timeout_seconds <= 30:
        parser.error("timeout must be greater than zero and at most 30 seconds")
    try:
        descriptor = os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError:
        parser.error("receipt path must be new with an existing writable parent")
    with os.fdopen(descriptor, "w") as output:
        receipt = check_access(args.timeout_seconds)
        json.dump(receipt, output, sort_keys=True, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    print(json.dumps({"status": receipt["status"], "reason": receipt["reason"], "receipt": str(args.out)}))
    return 0 if receipt["status"] == "passed" else 2


if __name__ == "__main__":
    sys.exit(main())
