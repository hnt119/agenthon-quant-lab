"""Offline qualification only. Full mock oracle data stays in deleted temp files."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
sys.dont_write_bytecode=True
from replay import Runtime,capture,save,read,pending_status

p=argparse.ArgumentParser();p.add_argument('--study-root',type=Path,required=True)
p.add_argument('--mock-vault',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
runtime=Runtime(a.study_root)
projection=capture(runtime,a.mock_vault,allow_mock=True)
assert not projection['audit_issues'] and projection['data_kind']=='offline_mock_fixture'
assert projection['generation_count']==3
with tempfile.TemporaryDirectory(prefix='custodial-replay-qualification-') as temp:
    root=Path(temp);public_repo=root/'public';public_study=public_repo/'studies/failed_proposal_feedback'
    public_study.mkdir(parents=True)
    original=public_repo/'studies/financial_source_workflows';original.mkdir()
    for name in ('isolated_workspace.py','docker_worker.py','methods/__init__.py','methods/adapters.py'):
        dest=original/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(runtime.original/name,dest)
    save(root/'projection.json',projection)
    command=[sys.executable,'-B',str(Path(__file__).with_name('replay.py')),'--study-root',str(public_study),
             'replay','--projection',str(root/'projection.json'),'--output',str(root/'receipt.json')]
    process=subprocess.run(command,capture_output=True,text=True,timeout=180)
    assert process.returncode==0,'public isolated replay qualification failed'
    receipt=read(root/'receipt.json')
    assert receipt['passed'] and receipt['candidate_evaluations']==3
    assert not list(public_study.rglob('task_grade.py')) and not list(public_study.rglob('probe-data.json'))
    pending=pending_status(a.study_root)
    assert 'cases' not in pending and pending['outcome_counts'] is None and pending['registered_primary']['bounds'] is None
    result={'schema':'failed-proposal-offline-replay-qualification/v1','evidence_kind':'OFFLINE MOCK FIXTURE ONLY',
        'passed':True,'new_model_generations':0,'mocked_envelopes_in_saved_fixture':3,
        'original_sql_answer_reconstruction_passed':True,'exact_prompt_seed_feedback_order_audit_passed':True,
        'mock_sources_independently_evaluated_in_capture':3,
        'public_replay_candidate_evaluations':receipt['candidate_evaluations'],
        'public_replay_without_private_oracle_or_fixture_files_passed':True,
        'pending_status_contains_no_task_or_probe_inputs':True,
        'private_provider_access':'NOT_USED','historical_records_modified':False,
        'limits':['No full mock projection is shipped; temporary test projection and references were deleted.',
                  'This proves offline data flow and numerical replay, not any live model result.',
                  'Public replay checks disclosed closed reference commitments; custodial capture verifies their frozen oracle derivation.']}
save(a.output,result)
print(json.dumps({'passed':True,'offline_mock_only':True,'public_replay_without_oracle':True}))
