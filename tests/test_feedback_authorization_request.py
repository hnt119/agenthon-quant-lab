"""The review request binds to the frozen inputs and cannot authorize itself."""
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import run_feedback_pilot as launcher


class AuthorizationRequestTests(unittest.TestCase):
    def test_exact_cap_receipts_and_unsigned_gate(self):
        root = Path(__file__).resolve().parents[1]
        pilot = root / "experiments/feedback-pilot-v1"
        receipts = root / "reports/feedback-pilot-preflight"
        request_path = pilot / "authorization-request.json"
        request = json.loads(request_path.read_bytes())
        manifest = json.loads((pilot / "manifest.json").read_bytes())
        price_path = receipts / "pricing-2026-12-02.json"
        price = json.loads(price_path.read_bytes())
        rates = manifest["prices"]
        reservation = (manifest["max_input_tokens"] * rates["reservation_input_nanousd_per_token"]
                       + manifest["max_output_tokens"] * rates["output_nanousd_per_token"])
        self.assertEqual(Decimal(request["maximum_usd"]) * 10**9, manifest["max_requests"] * reservation)
        self.assertEqual(price["prices"], rates)
        self.assertEqual(manifest["authorized_usd"], 0)
        self.assertIsNone(request["authorized_by"])
        self.assertFalse(request["accept_model_alias_limitation"])
        self.assertEqual(price["manifest_sha256"], request["manifest_sha256"])
        at = datetime.fromisoformat(price["verified_utc"]).astimezone(timezone.utc)
        project = "proj_offline_fixture"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "private.json"
            path.write_bytes(request_path.read_bytes())
            path.chmod(0o600)
            args = (request["manifest_sha256"], path, receipts / "mock.json", receipts / "references.json",
                    price_path, request["maximum_usd"], project, at)
            with self.assertRaisesRegex(ValueError, "separate_owner_authorization"):
                launcher.gate(*args)
            # Exercise only the local admission calculation with a mock owner and project.
            # This fixture never enters a transport and is removed with the temp directory.
            request.update(authorized_by="hnt119", project_id=project, accept_model_alias_limitation=True,
                           issued_utc=price["verified_utc"], expires_utc=price["valid_until_utc"])
            path.write_text(json.dumps(request))
            self.assertEqual(launcher.gate(*args)[2], 330_720_000)
