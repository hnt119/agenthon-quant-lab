"""No-live amendment tests; gateway integration runs only on applied patch."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from amendment import provider_changes as change
from amendment.native_contract import response_format as native_format


class AmendmentContractTests(unittest.TestCase):
    def test_exact_registered_native_ids_and_default_text(self):
        from runner.campaign import build_plan
        plan = build_plan(amended=True)
        rows = plan['scored_assignments']+plan['development_assignments']
        expected = {(r['model'],r['assignment_id']) for r in rows if r['method']=='swe_agent_official'}
        self.assertEqual(set(change.NATIVE_ASSIGNMENTS), expected)
        self.assertEqual(len(expected),26)
        for row in rows:
            actual=change.response_format(row['model'],row['assignment_id'])
            self.assertEqual(actual, native_format() if row['method']=='swe_agent_official' else {'type':'text'})
        self.assertEqual(change.response_format('gpt-6-luna','invented-slot'),{'type':'text'})

    def test_native_schema_is_exact_single_action_not_array_or_edit_menu(self):
        actual=change.response_format(*change.NATIVE_ASSIGNMENTS[0])
        self.assertEqual(actual,native_format())
        schema=actual['schema']
        self.assertEqual(schema['type'],'object')
        self.assertEqual(schema['properties']['arguments']['type'],'string')
        self.assertFalse(schema['additionalProperties'])
        self.assertEqual(schema['properties']['name']['enum'],['str_replace_editor','run_tests','submit'])
        actual['schema']['properties']['name']['enum'].append('shell')
        self.assertEqual(change.response_format(*change.NATIVE_ASSIGNMENTS[0]),native_format())

    def test_exact_closed_cost_carry_keeps_original_envelope(self):
        self.assertEqual(change.CARRIED_PRIOR_NANOUSD,1_094_425_625+1_115_150)
        self.assertEqual(change.REMAINING_NEW_CAP_NANOUSD+change.CLOSED_SMOKE_NANOUSD,18_450_432_000)
        self.assertLessEqual(change.CARRIED_PRIOR_NANOUSD+change.REMAINING_NEW_CAP_NANOUSD,20_000_000_000)

    def test_no_original_vault_and_offline_path_compatibility(self):
        with self.assertRaisesRegex(ValueError,'separate_'):
            change.verify_closure('/tmp/financial-source-workflows-v1/gateway',mode='offline_mock')
        with self.assertRaisesRegex(ValueError,'separate_'):
            change.verify_closure('/tmp/arbitrary/gateway',mode='live')
        change.verify_closure('/tmp/arbitrary-test/gateway',mode='offline_mock')
        change.verify_closure('/tmp/financial-source-workflows-v2/gateway',mode='live')

    def test_actual_closure_binding(self):
        default=Path(change.__file__).resolve().parents[1]/'operations'/'development-stop'/'billing.json'
        raw=default.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),change.CLOSURE_AUDIT_SHA256)
        audit=json.loads(raw)
        self.assertTrue(audit['passed'])
        self.assertTrue(audit['database_bytes_unchanged'])
        self.assertEqual(audit['totals']['settled_nanousd'],1_115_150)
        self.assertEqual(audit['totals']['held_nanousd'],0)


class PatchedGatewayTests(unittest.TestCase):
    def setUp(self):
        import inspect
        from provider.gateway import Gateway
        if 'amended' not in inspect.signature(Gateway).parameters:
            self.skipTest('apply reviewed provider-gateway.patch in amended checkout')
        from provider.test_gateway import FROZEN_ROOT
        if not FROZEN_ROOT:
            self.skipTest('set ENGINEERING_FROZEN_ROOT')
        from provider.test_gateway import frozen, FROZEN_SHA, MockTransport, qualification, AT
        self.Gateway, self.frozen, self.source_hash = Gateway, frozen, FROZEN_SHA
        self.MockTransport, self.qualification, self.at = MockTransport, qualification, AT
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/'private-ledger'
        self.gateway=None

    def tearDown(self):
        if getattr(self,'gateway',None):
            self.gateway.close()
        if hasattr(self,'tmp'):
            self.tmp.cleanup()

    def make(self,amended):
        self.transport=self.MockTransport(self.root)
        self.gateway=self.Gateway(self.root,frozen=self.frozen,frozen_sha256=self.source_hash,
            transport=self.transport,qualification=self.qualification(),clock=lambda:self.at,amended=amended)
        return self.gateway

    def test_original_default_native_named_slot_stays_text_and_old_prior(self):
        from provider.audit import audit_gateway
        g=self.make(False)
        model,assignment=change.NATIVE_ASSIGNMENTS[0]
        g.call(model,assignment,1,'original policy')
        self.assertEqual(self.transport.requests[-1]['text'],{'format':{'type':'text'}})
        self.assertEqual(g.totals()['prior_nanousd'],1_094_425_625)
        audit=audit_gateway(self.root/'gateway.sqlite3',g.totals())
        self.assertTrue(audit['passed'],audit['discrepancies'])
        self.assertEqual(audit['totals']['prior_nanousd'],1_094_425_625)

    def test_amended_native_and_other_requests_common_cost_limits(self):
        from provider.audit import audit_gateway
        g=self.make(True)
        model,assignment=change.NATIVE_ASSIGNMENTS[0]
        g.call(model,assignment,1,'native envelope')
        self.assertEqual(self.transport.requests[-1]['text'],{'format':native_format()})
        g.call(model,'non-native-slot',1,'other arm')
        self.assertEqual(self.transport.requests[-1]['text'],{'format':{'type':'text'}})
        self.assertEqual(g.totals()['prior_nanousd'],1_095_540_775)
        self.assertEqual(g.new_cap_nanousd,18_449_316_850)
        audit=audit_gateway(self.root/'gateway.sqlite3',g.totals())
        self.assertTrue(audit['passed'],audit['discrepancies'])
        self.assertEqual(audit['totals']['prior_nanousd'],1_095_540_775)
        header=json.loads(g.db.execute('SELECT identity FROM header').fetchone()[0])
        self.assertEqual(header['schema'],change.AMENDED_SCHEMA)
        self.assertEqual(header['amendment'],change.identity())

    def test_original_and_amended_cannot_share_ledger(self):
        from provider.gateway import GatewayStop
        g=self.make(False)
        g.close()
        self.gateway=None
        with self.assertRaises(GatewayStop):
            self.make(True)


if __name__=='__main__':
    unittest.main()
