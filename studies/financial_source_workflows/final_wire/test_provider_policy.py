"""Offline final policy tests; no network, provider request or candidate execution."""
from datetime import datetime, timezone
import hashlib
import inspect
import json
from pathlib import Path
import tempfile
import unittest

from final_wire import provider_policy as policy
from final_wire.action_contract import response_format as action_format
from amendment.native_contract import response_format as native_format


class PolicyTests(unittest.TestCase):
    def test_all_exact_registered_ids_independent_from_source_case_ids(self):
        manifest=json.loads((Path(__file__).resolve().parents[1]/'benchmark'/'private_manifest.json').read_bytes())
        projects=[('scored',p['project_id']) for p in manifest['projects']]
        projects.append(('development','development-term-deposit-withholding-v3'))
        expected=set()
        for scope,project in projects:
            for model in ('gpt-6-luna','gpt-6.2-sol'):
                for method in ('direct','react','self_debugging','swe_agent_official'):
                    assignment=hashlib.sha256('|'.join((scope,project,model,method)).encode()).hexdigest()[:20]
                    expected.add((model,assignment,method))
        self.assertEqual(set(policy.REGISTERED_SLOTS),expected)
        self.assertEqual(len(expected),104)
        self.assertEqual(len(policy.METHOD_BY_SLOT),104)
        for model,assignment,method in expected:
            self.assertEqual(policy.response_format(model,assignment),native_format() if method=='swe_agent_official' else action_format(method))

    def test_unknown_and_wrong_model_fail_closed(self):
        model,assignment,_=policy.REGISTERED_SLOTS[0]
        for pair in ((model,'unregistered'),('other-model',assignment)):
            with self.assertRaisesRegex(ValueError,'unregistered_final_slot'):
                policy.response_format(*pair)

    def test_closed_cost_exact_carry_and_original_envelope(self):
        self.assertEqual(policy.FINAL_PRIOR_NANOUSD,1_095_540_775+46_437_125)
        self.assertEqual(policy.FINAL_PRIOR_NANOUSD+policy.FINAL_NEW_CAP_NANOUSD,19_544_857_625)
        policy.verify_closure('/tmp/financial-source-workflows-v3/mock-ledger',mode='offline_mock')
        policy.verify_closure('/tmp/financial-source-workflows-v3/gateway',mode='live')
        for old in ('v1','v2'):
            with self.assertRaisesRegex(ValueError,'old_vault_forbidden'):
                policy.verify_closure('/tmp/financial-source-workflows-'+old+'/gateway',mode='offline_mock')
        with self.assertRaisesRegex(ValueError,'separate_'):
            policy.verify_closure('/tmp/arbitrary',mode='live')

    def test_published_tariff_date_prices_and_expiry(self):
        from provider.gateway import configs
        policy.verify_current_tariffs(datetime(2026,12,3,8,tzinfo=timezone.utc),configs())
        with self.assertRaisesRegex(ValueError,'published_tariff_date_or_price'):
            policy.verify_current_tariffs(datetime(2026,12,10,tzinfo=timezone.utc),configs())
        bad=configs()
        bad['gpt-6-luna']['prices']['output_nanousd_per_token']=0
        with self.assertRaisesRegex(ValueError,'config_tariff_mismatch'):
            policy.verify_current_tariffs(datetime(2026,12,3,8,tzinfo=timezone.utc),bad)


class FinalGatewayTests(unittest.TestCase):
    def setUp(self):
        from provider.gateway import Gateway
        if 'final' not in inspect.signature(Gateway).parameters:
            self.skipTest('apply final provider patch')
        from provider.test_gateway import FROZEN_ROOT
        if not FROZEN_ROOT:
            self.skipTest('set ENGINEERING_FROZEN_ROOT')
        from provider.test_gateway import frozen,FROZEN_SHA,MockTransport,qualification,AT
        self.Gateway,self.frozen,self.sha=Gateway,frozen,FROZEN_SHA
        self.MockTransport,self.qualification,self.at=MockTransport,qualification,AT
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/'financial-source-workflows-v3'/'mock-ledger'
        self.gateway=None

    def tearDown(self):
        if getattr(self,'gateway',None): self.gateway.close()
        if hasattr(self,'tmp'): self.tmp.cleanup()

    def make(self,**kwargs):
        self.transport=self.MockTransport(self.root)
        self.gateway=self.Gateway(self.root,frozen=self.frozen,frozen_sha256=self.sha,
            transport=self.transport,qualification=self.qualification(),clock=lambda:self.at,**kwargs)
        return self.gateway

    def test_final_all_methods_format_cost_audit_and_no_replay(self):
        from provider.audit import audit_gateway
        from provider.gateway import GatewayStop
        g=self.make(final=True)
        slots={}
        for model,assignment,method in policy.REGISTERED_SLOTS:
            if model=='gpt-6-luna': slots.setdefault(method,(model,assignment))
        for method,pair in slots.items():
            g.call(*pair,1,'fixed synthetic envelope')
            expected=native_format() if method=='swe_agent_official' else action_format(method)
            self.assertEqual(self.transport.requests[-1]['text'],{'format':expected})
        self.assertEqual(g.totals()['prior_nanousd'],1_141_977_900)
        self.assertEqual(g.new_cap_nanousd,18_402_879_725)
        audit=audit_gateway(self.root/'gateway.sqlite3',g.totals())
        self.assertTrue(audit['passed'],audit['discrepancies'])
        self.assertEqual(audit['totals']['prior_nanousd'],1_141_977_900)
        header=json.loads(g.db.execute('SELECT identity FROM header').fetchone()[0])
        self.assertEqual(header['schema'],policy.FINAL_SCHEMA)
        self.assertEqual(header['final_wire'],policy.identity())
        n=len(self.transport.operations)
        with self.assertRaises(GatewayStop): g.call(*next(iter(slots.values())),1,'again')
        with self.assertRaises(GatewayStop): g.call('gpt-6-luna','unregistered',1,'not allowed')
        self.assertEqual(len(self.transport.operations),n)

    def test_original_and_v2_modes_unchanged(self):
        for amended,prior in ((False,1_094_425_625),(True,1_095_540_775)):
            if self.gateway: self.gateway.close()
            self.root=Path(self.tmp.name)/('v2-mock' if amended else 'v1-mock')
            g=self.make(amended=amended)
            model,assignment,_=policy.REGISTERED_SLOTS[0]
            self.assertEqual(g.totals()['prior_nanousd'],prior)
            self.assertFalse(g.final)
            self.assertEqual(g.amended,amended)

    def test_mutually_exclusive_modes_and_per_instance_cap(self):
        from provider.gateway import GatewayStop
        with self.assertRaises(GatewayStop): self.make(final=True,amended=True)
        g=self.make(final=True)
        model,assignment,_=policy.REGISTERED_SLOTS[0]
        g.call(model,assignment,1,'known')
        g.db.execute('UPDATE calls SET settled=?',(g.new_cap_nanousd-1,))
        with self.assertRaises(GatewayStop): g.call(model,assignment,2,'over allocation')
        self.assertEqual(len(self.transport.operations),2)


if __name__=='__main__':
    unittest.main()
