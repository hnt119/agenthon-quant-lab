"""Offline real-Gateway integration; never opens a provider connection."""
import base64
import os
import json
from pathlib import Path
import tempfile
import unittest

from runner.campaign import build_plan, run_assignment
from runner.test_campaign import FakeWorkspace, FakeNative
from provider.gateway import Gateway, canonical
from provider.test_gateway import MockTransport, qualification, AT, FROZEN_SHA

FROZEN_ROOT = os.environ.get('ENGINEERING_FROZEN_ROOT')


class WorkflowTransport(MockTransport):
    response = '{"action":"keep"}'
    def __call__(self, operation, body, timeout, cancelled):
        metadata = super().__call__(operation, body, timeout, cancelled)
        if operation == 'generate':
            raw = json.loads(base64.b64decode(metadata['raw']))
            raw['output'][0]['content'][0]['text'] = self.response
            metadata['raw'] = base64.b64encode(canonical(raw)).decode()
        return metadata


@unittest.skipUnless(FROZEN_ROOT, 'Set ENGINEERING_FROZEN_ROOT to the qualified frozen source')
class GatewayIntegration(unittest.TestCase):
    def setUp(self):
        from provider.test_gateway import frozen
        self.temporary=tempfile.TemporaryDirectory()
        self.root=Path(self.temporary.name)
        self.transport=WorkflowTransport(self.root/'ledger')
        self.gateway=Gateway(self.root/'ledger',frozen=frozen,frozen_sha256=FROZEN_SHA,
            transport=self.transport,qualification=qualification(),clock=lambda:AT)
        self.assignment=build_plan()['scored_assignments'][0] | {'method':'direct'}
    def tearDown(self):
        self.gateway.close()
        self.temporary.cleanup()
    def test_real_gateway_direct_dispatch_settlement(self):
        state=run_assignment(self.assignment,self.root/'records',self.gateway,FakeWorkspace,'offline')
        self.assertEqual(state['status'],'completed')
        row=self.gateway.records()[0]
        self.assertEqual(row['assignment'],self.assignment['assignment_id'])
        self.assertEqual(row['state'],'complete')
        self.assertEqual(self.transport.operations,['count','generate'])
        output=self.root/'records'/'scored'/self.assignment['assignment_id']
        record=json.loads((output/'analysis_record.json').read_text())
        self.assertGreater(record['cost_nanousd'],0)
        self.assertEqual(record['held_nanousd'],0)
        self.assertEqual(record['latency_seconds'],.01)
        self.assertLess(len(self.transport.requests[-1]['input'][0]['content'].encode()),56000)
    def test_confirmed_unsent_resource_cap_is_not_model_call(self):
        from provider.gateway import MAX_INPUT
        self.transport.count=MAX_INPUT+1
        state=run_assignment(self.assignment,self.root/'records',self.gateway,FakeWorkspace,'offline')
        self.assertEqual(state['status'],'unanswered')
        self.assertEqual(state['dispatch_outcome'],'confirmed_unsent')
        output=self.root/'records'/'scored'/self.assignment['assignment_id']
        record=json.loads((output/'analysis_record.json').read_text())
        self.assertEqual(record['model_calls'],0)
        self.assertEqual(record['gateway_call_attempts'],1)
        self.assertEqual(record['cost_nanousd'],0)
        self.assertEqual(record['held_nanousd'],0)
        self.assertEqual(self.transport.operations,['count'])
        self.assertEqual(record['failure_kind'],'resource_cap')

    def test_real_gateway_native_serialization(self):
        self.transport.response=json.dumps({'message':'complete','tool_calls':[{'id':'call_1',
            'type':'function','function':{'name':'submit','arguments':'{}'}}]})
        assignment=self.assignment | {'method':'swe_agent_official'}
        state=run_assignment(assignment,self.root/'records',self.gateway,FakeWorkspace,'offline',native_bridge=FakeNative)
        self.assertEqual(state['status'],'completed')
        actual=self.transport.requests[-1]
        self.assertEqual(actual['tools'],[])
        self.assertEqual(actual['text'],{'format':{'type':'text'}})
        envelope=json.loads(actual['input'][0]['content'])
        self.assertEqual(envelope['mode'],'official_swe_agent_native_messages')
        self.assertLess(len(actual['input'][0]['content'].encode()),56000)

if __name__=='__main__':
    unittest.main()
