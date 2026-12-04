"""Read-only/tamper checks on mock saved provider receipts."""
import json
import sqlite3
import unittest

from . import test_gateway as fixtures
FROZEN_ROOT=fixtures.FROZEN_ROOT
from .audit import audit_gateway


@unittest.skipUnless(FROZEN_ROOT,'set AQ_FROZEN_REPO')
class AuditTests(unittest.TestCase):
    setUp=fixtures.GatewayTests.setUp
    tearDown=fixtures.GatewayTests.tearDown
    make=fixtures.GatewayTests.make
    call=fixtures.GatewayTests.call
    # Reuse only fixture methods, without duplicating inherited workflow tests.
    def test_independent_raw_usage_and_database_unchanged(self):
        g=self.make();self.call()
        path=self.root/'gateway.sqlite3';before=path.read_bytes()
        r=audit_gateway(path,g.totals())
        self.assertTrue(r['passed'],r['discrepancies'])
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(r['totals']['prior_nanousd'],1_717_042_900)
        self.assertEqual(r['totals']['cumulative_known_hold_nanousd'],20_669_950)
        self.assertEqual(r['by_scope_model_phase'][0]['known_token_sums']['input_tokens'],100)
        self.assertNotIn('raw_response_base64',json.dumps(r))
        self.assertNotIn('proj_offline',json.dumps(r))
    def test_normalized_usage_tamper_is_detected(self):
        g=self.make();self.call()
        r=g.records()[0];r['usage']['output_tokens']=21
        g.db.execute('UPDATE calls SET record=?',(json.dumps(r).encode(),))
        audit=audit_gateway(self.root/'gateway.sqlite3')
        self.assertFalse(audit['passed'])
        self.assertIn('raw_vs_normalized_usage',[x['code'] for x in audit['discrepancies']])
    def test_settlement_tamper_is_detected(self):
        g=self.make();self.call()
        r=g.records()[0];r['settled_nanousd']+=1
        g.db.execute('UPDATE calls SET record=?,settled=?',(json.dumps(r).encode(),r['settled_nanousd']))
        audit=audit_gateway(self.root/'gateway.sqlite3')
        self.assertFalse(audit['passed'])
        self.assertIn('raw_vs_settled_cost',[x['code'] for x in audit['discrepancies']])
