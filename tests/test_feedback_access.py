"""No-network tests for the owner-terminal metadata access check."""
import base64
import importlib.util
import json
import multiprocessing
from pathlib import Path
import pickle
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_feedback_access", ROOT / "scripts/check_feedback_access.py")
access = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(access)

ENV = {"OPENAI_PROJECT_ID": "proj_dummy", "OPENAI_API_KEY": "sk_NEVER_WRITE_ME"}


def response(body=None, status=200, fault=None):
    if body is None:
        body = {"id": access.launch.pilot.MODEL, "object": "model", "created": 1, "owned_by": "openai"}
    raw = json.dumps(body).encode()
    return {"status": status, "request_id": "req_dummy", "raw": base64.b64encode(raw).decode(), "fault": fault, "latency_seconds": .01}


class AccessTests(unittest.TestCase):
    def test_spawned_process_can_import_the_transport_without_contacting_provider(self):
        # Passing the function as data exercises the same spawn serialization
        # as a real metadata lookup without ever invoking a network operation.
        process = multiprocessing.get_context("spawn").Process(
            target=getattr, args=(access.launch.network_child, "__name__"))
        process.start()
        try:
            process.join(timeout=10)
            self.assertEqual(process.exitcode, 0)
        finally:
            if process.is_alive():
                process.terminate()
                process.join(timeout=2)
            process.close()

    def test_worker_startup_failure_leaves_a_sanitized_result(self):
        def factory(*args):
            def cannot_start(*args):
                raise pickle.PicklingError("private details must stay out of receipts")
            return cannot_start
        receipt = access.check_access(environ=ENV, transport_factory=factory)
        self.assertEqual((receipt["status"], receipt["reason"]), ("blocked", "access_check_failed"))
        self.assertNotIn("private details", json.dumps(receipt))

    def invoke(self, reply):
        calls = []
        def factory(project, key_env):
            self.assertEqual(project, ENV["OPENAI_PROJECT_ID"])
            self.assertEqual(key_env, "OPENAI_API_KEY")
            def transport(operation, body, timeout, cancelled):
                calls.append((operation, body, timeout))
                self.assertFalse(cancelled())
                return reply
            return transport
        receipt = access.check_access(environ=ENV, transport_factory=factory)
        self.assertEqual(calls, [("access", None, 15)])
        self.assertNotIn(ENV["OPENAI_API_KEY"], json.dumps(receipt))
        self.assertNotIn(ENV["OPENAI_PROJECT_ID"], json.dumps(receipt))
        self.assertEqual(receipt["model_calls"], 0)
        self.assertEqual(receipt["paid_usd"], 0)
        self.assertFalse(receipt["inference_qualified"])
        return receipt

    def test_missing_credentials_block_before_transport(self):
        for env in ({}, {"OPENAI_PROJECT_ID": "proj_dummy"}, {"OPENAI_API_KEY": "sk_dummy"}):
            with self.subTest(env=tuple(env)):
                result = access.check_access(environ=env, transport_factory=lambda *a: self.fail("network"))
                self.assertEqual(result["reason"], "missing_environment_credentials")
                self.assertEqual(result["request_attempts"], 0)

    def test_invalid_credentials_block_without_echo(self):
        for project, key in (("not-project", "sk_dummy"), ("proj_dummy", "sk bad")):
            result = access.check_access(environ={"OPENAI_PROJECT_ID": project, "OPENAI_API_KEY": key}, transport_factory=lambda *a: self.fail("network"))
            self.assertEqual(result["reason"], "invalid_environment_credentials")

    def test_success_uses_only_read_only_model_route(self):
        result = self.invoke(response())
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["method"], "GET")
        self.assertEqual(result["route"], "/v1/models/" + access.launch.pilot.MODEL)
        self.assertEqual(result["request_attempts"], 1)
        self.assertEqual(result["provider_request_id"], "req_dummy")

    def test_http_rejection_sanitizes_provider_error(self):
        result = self.invoke(response({"error": {"message": ENV["OPENAI_API_KEY"]}}, 403, "http_non_success"))
        self.assertEqual(result["reason"], "http_rejected")
        self.assertEqual(result["http_status"], 403)

    def test_wrong_or_invalid_model_is_rejected(self):
        for model in ({"id": "other"}, [], {"id": access.launch.pilot.MODEL, "object": "model", "created": True, "owned_by": "openai"}):
            self.assertEqual(self.invoke(response(model))["reason"], "model_identity_rejected")

    def test_timeout_sanitizes_exception_and_never_retries(self):
        calls = []
        def factory(*args):
            def transport(*args):
                calls.append(args[0])
                raise TimeoutError(ENV["OPENAI_API_KEY"])
            return transport
        result = access.check_access(environ=ENV, transport_factory=factory)
        self.assertEqual(calls, ["access"])
        self.assertEqual(result["status"], "blocked")
        self.assertNotIn(ENV["OPENAI_API_KEY"], json.dumps(result))

    def test_existing_receipt_stops_before_check(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "receipt.json"
            path.write_text("preserve")
            with patch.object(access, "check_access", side_effect=AssertionError("network")), self.assertRaises(SystemExit):
                access.main(["--out", str(path)])
            self.assertEqual(path.read_text(), "preserve")

    def test_missing_environment_writes_private_sanitized_receipt(self):
        with TemporaryDirectory() as folder, patch.dict(access.os.environ, {}, clear=True):
            path = Path(folder) / "receipt.json"
            self.assertEqual(access.main(["--out", str(path)]), 2)
            result = json.loads(path.read_text())
            self.assertEqual(result["request_attempts"], 0)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_real_transport_mapping_cannot_dispatch_count_or_generate(self):
        calls = []
        raw = json.dumps({"id": access.launch.pilot.MODEL}).encode()
        class Socket:
            def settimeout(self, seconds):
                pass
        class Response:
            status = 200
            def __init__(self):
                self.remaining = raw
            def getheader(self, name, default=""):
                return "req_safe"
            def read(self, length):
                chunk, self.remaining = self.remaining[:length], self.remaining[length:]
                return chunk
        class Connection:
            def __init__(self, origin, **kwargs):
                calls.append(("origin", origin))
                self.sock = Socket()
            def connect(self):
                pass
            def request(self, method, route, body=None, headers=None):
                calls.append((method, route, body))
            def getresponse(self):
                return Response()
            def close(self):
                pass
        class Writer:
            def send_bytes(self, payload):
                self.result = json.loads(payload)
            def close(self):
                pass
        writer = Writer()
        with patch.object(access.launch.http.client, "HTTPSConnection", Connection), patch.object(access.launch, "trust_context", return_value=object()):
            access.launch.network_child(writer, "access", None, "dummy", "proj_dummy", 15)
        self.assertEqual(calls, [("origin", "api.openai.com"), ("GET", "/v1/models/" + access.launch.pilot.MODEL, None)])
        self.assertIsNone(writer.result["fault"])

    def test_invalid_timeout_rejected_before_transport(self):
        for timeout in (0, -1, 31, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                access.check_access(timeout, environ=ENV, transport_factory=lambda *a: self.fail("network"))


if __name__ == "__main__":
    unittest.main()
