from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from aggregate import aggregate
from make_fixture import fixture
from replay import account,capture,price_normalized,recompute,replay,CASE_PATHS,EDITABLE,SCHEMA,TARIFFS,DENOMINATORS


def usage():return dict(input_tokens=10,ordinary_input_tokens=4,cached_input_tokens=2,short_cache_write_tokens=1,long_cache_write_tokens=3,output_tokens=7,reasoning_tokens=5,total_tokens=17)

class FakeWorkspace:
    """Tests only: deliberately no candidate execution or model observations."""
    def __init__(self,path,image):self.files={p:(path/p).read_text() for p in EDITABLE}
    def grade(self,family,files,clean):
        good=files['finproj/core.py']=='PASS'
        return dict(execution_pass=True,numerical_pass=good,regression_pass=good,all_pass=good)
    def test(self,files):return SimpleNamespace(passed=files['finproj/core.py']=='PASS')


def projection_fixture():
    original=fixture();cases=[];assignments=[]
    for case in original['case_manifest']:
        files={p:'' for p in CASE_PATHS};files['finproj/core.py']='PASS' if case['starting_correct'] else 'FAIL'
        cases.append(dict(**case,project_files=files))
    for row in original['assignments']:
        good=row['final_grade']['all_pass'];sources={p:'' for p in EDITABLE};sources['finproj/core.py']='PASS' if good else 'FAIL'
        u=usage();price=price_normalized(row['model'],u)
        ledger=[dict(turn=1,state='complete',settled_nanousd=price,reserved_nanousd=1000000,usage_known=True,generation_dispatched=True,generation_latency_seconds=1.25,counted_input=10,usage=u,response_status='completed')]
        assignments.append(dict(**{k:v for k,v in row.items() if k not in ('model_calls','tool_calls','latency_seconds','cost_nanousd','held_nanousd')},model_calls=1,tool_calls=0,latency_seconds=1.25,cost_nanousd=price,held_nanousd=0,final_sources=sources,final_eligible=True,gateway_call_attempts=1,ledger_records=ledger))
    rows,_=recompute(cases,assignments,workspace_factory=FakeWorkspace,image='test-only')
    report=aggregate(rows,original['case_manifest'],data_kind='synthetic_fixture')
    return dict(schema=SCHEMA,data_kind='synthetic_fixture',case_manifest=cases,assignments=rows,development_accounting=[],runtime_image='test-only',tariffs_nanousd_per_token=TARIFFS,denominators=DENOMINATORS,aggregate=report)

class ReplayTests(unittest.TestCase):
    def test_independent_bucket_price_reasoning_once(self):
        self.assertEqual(price_normalized('gpt-6-luna',usage(),10),4*100+2*10+125+3*250+7*500)
        self.assertEqual(price_normalized('gpt-6.2-sol',usage()),4*2000+2*100+2500+3*5000+7*10000)
    def test_invalid_bucket_bounds_and_counted_input(self):
        for change in (dict(input_tokens=11),dict(reasoning_tokens=8),dict(output_tokens=True),dict(total_tokens=18),dict(output_tokens=10**1000)):
            with self.assertRaises(ValueError):price_normalized('gpt-6-luna',usage()|change)
        with self.assertRaises(ValueError):price_normalized('gpt-6-luna',usage(),11)
    def test_unknown_usage_preserves_hold_and_privacy(self):
        r=account('gpt-6-luna',[dict(turn=1,usage_known=False,usage={'private':'DO_NOT_PUBLISH'},settled_nanousd=None,reserved_nanousd=5000,generation_dispatched=True,generation_latency_seconds=None,request_id='req_PRIVATE')],1)
        self.assertIsNone(r['complete_list_cost_nanousd']);self.assertEqual(r['held_nanousd'],5000);self.assertIsNone(r['latency_seconds']);self.assertNotIn('PRIVATE',json.dumps(r));self.assertNotIn('DO_NOT_PUBLISH',json.dumps(r))
    def test_missing_ledger_is_unknown_not_zero(self):
        r=account('gpt-6-luna',[],1);self.assertIsNone(r['held_nanousd']);self.assertIsNone(r['generation_requests']);self.assertTrue(r['mismatches'])
    def test_saved_cost_mismatch_detected(self):
        r=account('gpt-6-luna',[dict(turn=1,usage_known=True,usage=usage(),settled_nanousd=1,generation_dispatched=False)],1)
        self.assertEqual(r['mismatches'][0]['field'],'settled_nanousd')
    def test_full_fixture_replays_without_provider(self):
        p=projection_fixture();r=replay(p,workspace_factory=FakeWorkspace,image='test-only');self.assertTrue(r['matches'],r['mismatches']);self.assertEqual(r['model_access'],'NOT_USED');self.assertFalse(r['aggregate']['measurement_claim'])
    def test_source_or_grade_tamper_detected(self):
        p=projection_fixture();p['assignments'][0]['final_sources']['finproj/core.py']='FAIL';r=replay(p,workspace_factory=FakeWorkspace,image='test-only');self.assertFalse(r['matches']);self.assertTrue(any(x['field']=='final_grade' for x in r['mismatches']));self.assertTrue(any(x['field']=='source_sha256' for x in r['mismatches']))
    def test_tariff_or_runtime_change_rejected(self):
        p=projection_fixture()
        with self.assertRaises(ValueError):replay(p,workspace_factory=FakeWorkspace,image='other')
        p=deepcopy(p);p['tariffs_nanousd_per_token']['gpt-6-luna']['output_tokens']=1
        with self.assertRaises(ValueError):replay(p,workspace_factory=FakeWorkspace,image='test-only')
    def test_retained_files_without_final_not_counted(self):
        p=projection_fixture();r=p['assignments'][0];r.update(final_eligible=False,final_grade=None,stop_reason='incomplete')
        rows,_=recompute(p['case_manifest'],p['assignments'],workspace_factory=FakeWorkspace,image='test-only');self.assertIsNone(rows[0]['final_grade']);self.assertIsNotNone(rows[0]['final_sources'])
    def test_capture_whitelists_private_record_fields(self):
        projection=projection_fixture();row=projection['assignments'][0]
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);benchmark=root/'benchmark';records=root/'capture';manifest={'projects':[]}
            for case in projection['case_manifest']:
                folder=benchmark/'workspaces'/case['case']
                for name,source in case['project_files'].items():
                    p=folder/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(source)
                manifest['projects'].append(dict(project_id=case['case'],family=case['family'],starting_status='correct' if case['starting_correct'] else 'defective',workspace='workspaces/'+case['case']))
            benchmark.mkdir(exist_ok=True);(benchmark/'private_manifest.json').write_text(json.dumps(manifest))
            folder=records/'scored'/'opaque-id';folder.mkdir(parents=True)
            state=dict(assignment=dict(model=row['model'],method=row['method'],project_id=row['case'],scope='scored',private='BILLING_PRIVATE'),status='completed',final_available=True,requests=1)
            for name,value in {'state.json':state,'analysis_record.json':row,'final_files.json':row['final_sources'],'gateway_accounting.json':{'records':[dict(row['ledger_records'][0],request_id='BILLING_PRIVATE',raw_response='REASONING_PRIVATE')]}}.items():
                (folder/name).write_text(json.dumps(value))
            result=capture(benchmark/'private_manifest.json',benchmark,records,workspace_factory=FakeWorkspace,image='test-only')
            self.assertTrue(result['saved_record_comparison']['matches'],result['saved_record_comparison'])
            self.assertNotIn('BILLING_PRIVATE',json.dumps(result));self.assertNotIn('REASONING_PRIVATE',json.dumps(result))
            self.assertEqual(result['captured_scored_assignments'],1)
    def test_case_file_path_whitelist(self):
        p=projection_fixture();p['case_manifest'][0]['project_files']['../../escape']='bad'
        with self.assertRaises(ValueError):replay(p,workspace_factory=FakeWorkspace,image='test-only')
if __name__=='__main__':unittest.main()
