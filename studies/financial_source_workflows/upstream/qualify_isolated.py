"""Development-only scripted qualification of real upstream loop/editor/tests.
No model/provider object or scored benchmark assignment is used.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--workspace-root', type=Path, required=True,
                    help='Directory containing common isolated_workspace.py and docker_worker.py')
parser.add_argument('--output', type=Path, default=HERE/'isolated-receipt.json')
args=parser.parse_args()
sys.path.insert(0,str(args.workspace_root.resolve()))
from isolated_workspace import Workspace, IMAGE, FLAGS
from official_bridge import run, workspace_backend, UPSTREAM

workspace=Workspace(HERE/'development_project')
inputs={'opening_cash':1000,'purchase_notional':200,'fee':1}
def consequence():
    return workspace.isolated({'files':{**workspace.protected,**workspace.snapshot()},'inputs':[inputs]},job='grade')['observations'][0]
before=consequence()
prior=workspace.test(workspace.snapshot())
sequence=[('str_replace_editor',{'command':'view','path':'/workspace/finproj/core.py'}),
          ('run_tests',{}),
          ('str_replace_editor',{'command':'str_replace','path':'/workspace/finproj/core.py',
                                 'old_str':'opening_cash - purchase_notional + fee',
                                 'new_str':'opening_cash - purchase_notional - fee'}),
          ('run_tests',{}),('submit',{})]
queries=[]
def callback(messages,schemas):
    index=len(queries)
    queries.append({'messages':messages,'tool_schemas':schemas})
    name,arguments=sequence[index]
    return {'message':'Scripted development integration check; no model inference.',
            'tool_calls':[{'id':'scripted_'+str(index+1),'type':'function',
                           'function':{'name':name,'arguments':json.dumps(arguments)}}]}
record=run(callback,workspace_backend(workspace),workspace.snapshot,
           'Repair purchase fee accounting: the USD 1 fee must reduce cash. Inspect core.py, run public tests before and after the minimal repair, then submit.',
           args.output.parent/'isolated-native-trajectory',max_calls=6)
after=consequence()
final=workspace.test(workspace.snapshot())
assert before=={'output':{'closing_cash':801}}
assert after=={'output':{'closing_cash':799}}
assert prior.passed is False and final.passed is True
assert len(queries)==5 and record['info']['exit_status']=='submitted'
assert len(record['trajectory'])==5
assert 'FAIL' in record['trajectory'][1]['observation']
assert 'OK' in record['trajectory'][3]['observation']
assert all(row['argv'][0] in {'str_replace_editor','run_tests','submit'} for row in record['backend_events'])
assert 'return opening_cash - purchase_notional - fee' in workspace.snapshot()['finproj/core.py']
receipt={'evidence_class':'scripted actual official loop + exact official editor + isolated financial unit-test execution; no model-quality observations',
         'upstream_commit':UPSTREAM,'image':IMAGE,'container_flags':list(FLAGS),
         'provider_requests':0,'model_observations':0,'spend_usd':0,
         'development_project':'standalone fee-sign qualification; excluded from scored assignments',
         'input_usd':inputs,'expected_closing_cash_usd':799,
         'before':before,'after':after,'cash_error_before_usd':2,'cash_error_after_usd':0,
         'prior_public_test':{'passed':prior.passed,'text':prior.text},
         'final_public_test':{'passed':final.passed,'text':final.text},
         'generated_scripted_responses':len(queries),'source_final':workspace.snapshot(),
         'native':record,'queries':queries,
         'file_hashes':{name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                        for name in ['official_bridge.py','editor_worker.py','qualify_isolated.py']}}
args.output.write_text(json.dumps(receipt,indent=2)+'\n')
print('PASS: official native view/test/edit/test/submit; two public tests FAIL→PASS; USD 801→799 (expected 799); zero inference')
