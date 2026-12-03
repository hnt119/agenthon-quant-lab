"""Real pinned native loop + real Gateway, with offline transport and fake workspace."""
import os
import sys
import json
import unittest
from runner.test_gateway_integration import GatewayIntegration
from runner.campaign import run_assignment
from runner.test_campaign import FakeWorkspace

@unittest.skipUnless(os.environ.get('ENGINEERING_UPSTREAM_ROOT') and os.environ.get('ENGINEERING_FROZEN_ROOT'),
                     'Requires qualified upstream interpreter and explicit offline fixture paths')
class OfficialRunnerIntegration(GatewayIntegration):
    def test_actual_pinned_native_loop_through_common_gateway(self):
        sys.path.insert(0,os.environ['ENGINEERING_UPSTREAM_ROOT'])
        import official_bridge
        self.transport.response=json.dumps({'message':'Task complete. Keeping the supplied files.',
            'tool_calls':[{'id':'call_submit','type':'function',
                           'function':{'name':'submit','arguments':'{}'}}]})
        assignment=self.assignment | {'method':'swe_agent_official'}
        state=run_assignment(assignment,self.root/'records',self.gateway,FakeWorkspace,'offline',native_bridge=official_bridge)
        self.assertEqual(state['status'],'completed',state)
        output=self.root/'records'/'scored'/assignment['assignment_id']
        record=json.loads((output/'method_record.json').read_text())
        self.assertEqual(record['info']['exit_status'],'submitted')
        self.assertTrue(record['trajectory'])
        self.assertEqual(self.gateway.records()[0]['assignment'],assignment['assignment_id'])

if __name__=='__main__':
    unittest.main()
