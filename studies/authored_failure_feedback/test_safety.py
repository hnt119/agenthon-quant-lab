"""Owner setup flow with real qualified modules and a mocked provider boundary."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.authored_failure_feedback import safety
from studies.authored_failure_feedback.gateway import GatewayStop
from studies.authored_failure_feedback.policy import STUDY_ID, SLOTS
from studies.authored_failure_feedback import test_gateway as fixtures


@unittest.skipUnless(fixtures.REPO,'set AQ_CONTRAST_REPO to actual qualified repo')
class SafetyTests(unittest.TestCase):
    def exercise(self,status):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);repo=root/'repo';vault=root/STUDY_ID
            reg=repo/'studies/authored_failure_feedback/registration.json'
            reg.parent.mkdir(parents=True);reg.write_text(json.dumps({'files':{}}))
            digest=hashlib.sha256(reg.read_bytes()).hexdigest()
            mock=fixtures.MockTransport(vault/'gateway',status=status)
            with patch.object(safety,'dependencies',return_value=(fixtures.frozen,fixtures.contract)), \
                 patch.object(safety,'scan_machine_risk',return_value=(fixtures.base(),{})), \
                 patch.object(safety,'snapshot_guard'), \
                 patch.object(safety,'refresh',side_effect=AssertionError('No network refresh in injected mock')), \
                 patch.dict(os.environ,{'OPENAI_PROJECT_ID':'proj_mock'},clear=True):
                if status!=200:
                    with self.assertRaisesRegex(GatewayStop,'http_401'):
                        safety.build_gateway(vault,digest,repo=repo,transport=mock,
                            fresh_tariff_receipt=fixtures.tariff(),clock=lambda:fixtures.AT)
                    self.assertFalse((vault/'gateway').exists())
                    self.assertEqual(mock.operations,['access'])
                else:
                    g=safety.build_gateway(vault,digest,repo=repo,transport=mock,
                        fresh_tariff_receipt=fixtures.tariff(),clock=lambda:fixtures.AT)
                    try:
                        self.assertEqual(mock.operations,['access'])
                        g.call('gpt-6-luna',next(iter(SLOTS))[1],1,'mock')
                        self.assertEqual(mock.operations,['access','count','generate'])
                        self.assertEqual(g.totals()['settled_nanousd'],20_000)
                    finally:g.close()
    def test_build_setup_mock_metadata_then_explicit_only_generation(self):
        self.exercise(200)
    def test_build401_leaves_only_fresh_preflight(self):
        self.exercise(401)
    def test_no_key_status_never_uses_metadata_or_fetch(self):
        with patch.object(safety,'dependencies'), \
             patch.object(safety,'scan_machine_risk',return_value=(fixtures.base(),{})), \
             patch.object(safety,'check_access',side_effect=AssertionError('metadata prohibited')), \
             patch.object(safety,'refresh',side_effect=AssertionError('fetch prohibited')):
            r=safety.preflight(repo=fixtures.REPO,no_key=True)
        self.assertFalse(r['credentials_present'])
        self.assertFalse(r['provider_metadata_checked'])
        self.assertFalse(r['paid_ledger_created'])
        self.assertFalse(r['launch_ready'])
