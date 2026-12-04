"""Synthetic transport/accounting fixtures; no candidate or Docker execution."""
import base64
import copy
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import types
import unittest
from unittest.mock import patch
import sys
import os
sys.dont_write_bytecode=True
SPEC=importlib.util.spec_from_file_location('contrast_replay',Path(__file__).with_name('replay.py'))
r=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(r)
REPO=Path(os.environ.get('ENGINEERING_FROZEN_ROOT', str(Path(__file__).resolve().parents[2])))
sys.path.insert(0,str(REPO))
from studies.failed_proposal_feedback.analysis import replay as independent

EDITABLE=sorted(independent.EDITABLE)
def sources(source):
    return {name:source if name=='finproj/core.py' else '' for name in EDITABLE}
def assess(case,files):
    # Trusted synthetic observations, never interpretation/execution of source.
    correct=files['finproj/core.py']=='correct synthetic source'
    rows=[]
    for group in ('public','withheld'):
        for i,p in enumerate(case[group]):
            passed=correct or p['input']['n']==0
            actual=p['expected'] if passed else {'amount':-10}
            rows.append(dict(id=f'{group}-{i+1}',group=group,inputs=p['input'],expected=p['expected'],observed=actual,
                             valid=True,errors=[] if passed else ['amount'],passed=passed))
    return dict(status='graded',rows=rows,whole_correct=all(x['passed'] for x in rows))
def eligible(grade):
    return grade['status']=='graded' and all({row['passed'] for row in grade['rows'] if row['group']==group}=={False,True} for group in ('public','withheld'))
def prompts(case,baseline):
    shared='Synthetic contract\n'+r.compact({k:case[k] for k in ('title','contract','public')})+'\n'+r.compact(sources(case['source']))
    return {'notice':shared,'execution':shared+'\nObserved amount -10 expected 1'}
CORE=types.SimpleNamespace(IMAGE='synthetic-test-image',sources=sources,eligible=eligible,paired_prompts=prompts,evaluate=assess,
                          previous=types.SimpleNamespace(action_contract=types.SimpleNamespace(response_format=lambda method:{'type':'json_schema','name':'mock','strict':True,'schema':{}})))

class Fixture:
    def __init__(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.study=self.root/'repo/studies/authored_failure_feedback';self.study.mkdir(parents=True)
        self.vault=self.root/'vault';(self.vault/'gateway').mkdir(parents=True);(self.vault/'answers').mkdir()
        self.corpus=[]
        for n,case_id in enumerate(r.IDS):
            probes=[{'input':{'n':0},'expected':{'amount':0}},{'input':{'n':1},'expected':{'amount':1}}]
            hidden=probes+ [{'input':{'n':0,'j':1},'expected':{'amount':0}},{'input':{'n':0,'j':2},'expected':{'amount':0}}]
            self.corpus.append(dict(id=case_id,family='dev' if n<2 else f'family-{(n-2)//3}',title='Synthetic',contract='Synthetic amount',source=f'synthetic source {n}',public=probes,withheld=hidden))
        self.corpus_path=self.root/'private.json';self.corpus_path.write_text(r.compact(self.corpus))
        registration=dict(study_id=r.ID,corpus_sha256=r.sha(self.corpus_path.read_bytes()),files={},image=CORE.IMAGE)
        (self.study/'registration.json').write_text(r.compact(registration));self.pin=r.sha((self.study/'registration.json').read_bytes())
        self.db=sqlite3.connect(self.vault/'gateway/gateway.sqlite3')
        self.db.execute('CREATE TABLE header(singleton INTEGER,identity BLOB)')
        self.db.execute('CREATE TABLE calls(model TEXT,assignment TEXT,turn INTEGER,state TEXT,reserved INTEGER,settled INTEGER,counted INTEGER,request BLOB,record BLOB)')
        self.db.execute('INSERT INTO header VALUES(1,?)',(r.compact(dict(schema='authored-failure-provider/v1',mode='offline_mock',registration_sha256=self.pin)),))
        self.settled=0;self.rows=0
    def add(self,case_id,arm,action,*,state='complete',save=True,normalized=None):
        case=next(x for x in self.corpus if x['id']==case_id)
        prompt=prompts(case,assess(case,sources(case['source'])))[arm]
        raw=r.compact({'step':action})
        body=r.compact(dict(model=r.MODEL,status='completed',output=[dict(type='message',role='assistant',status='completed',content=[dict(type='output_text',text=raw)])])).encode()
        request=r.compact(r.request(CORE,prompt));settled=100 if state=='complete' else None
        record=dict(model=r.MODEL,assignment=r.slot(case_id,arm),turn=1,state=state,scope=r.scope(case_id),case_id=case_id,phase=arm,
                    mode='offline_mock',generation_dispatched=True,reserved_nanousd=1000,settled_nanousd=settled,counted_input=10,
                    request_sha256=r.sha(request.encode()),raw_response_base64=base64.b64encode(body).decode(),raw_response_sha256=r.sha(body),answer=raw if normalized is None else normalized)
        self.db.execute('INSERT INTO calls VALUES(?,?,?,?,?,?,?,?,?)',(r.MODEL,r.slot(case_id,arm),1,state,1000,settled,10,request,r.compact(record)))
        self.rows+=1;self.settled+=settled or 0
        if save:
            action,files,status=r.reconstruct(independent,raw,sources(case['source']))
            grade=assess(case,files) if files is not None else dict(status=status,whole_correct=None,rows=[])
            final=dict(id=case_id,arm=arm,source_sha256=r.identity(sources(case['source'])),prompt_sha256=r.identity(prompt),raw_sha256=r.sha(raw.encode()),
                       status=grade['status'],grade=grade,files_sha256=r.identity(files) if files is not None else None)
            (self.vault/'answers'/f'{case_id}-{arm}.json').write_text(r.compact(final))
    def close(self,status='stopped'):
        self.db.commit();self.db.close()
        ledger=dict(calls_reserved=self.rows,settled_nanousd=self.settled,held_nanousd=(self.rows*1000-self.settled*10))
        closure=dict(status=status,registration=self.pin,ledger=ledger,terminal_answers=len(list((self.vault/'answers').glob('*.json'))))
        (self.vault/'closure.json').write_text(r.compact(closure))
    def capture(self):
        with patch.object(r,'load_runtime',return_value=(CORE,independent)):
            return r.capture(self.study,self.vault,self.corpus_path,allow_mock=True)
    def cleanup(self):self.temp.cleanup()

class Tests(unittest.TestCase):
    def fixture(self):
        f=Fixture();self.addCleanup(f.cleanup);return f
    def test_closed_two_response_reconstruction_and_public_replay(self):
        f=self.fixture();f.add('dev-a','notice',{'action':'replace','files':[{'path':'finproj/core.py','source':'correct synthetic source'}]});f.add('dev-a','execution',{'action':'keep'});f.close()
        result=f.capture();self.assertTrue(result['audit_passed']);self.assertEqual(result['generation_count'],2)
        self.assertTrue(result['cases'][0]['notice']['whole_correct']);self.assertFalse(result['cases'][0]['execution']['whole_correct'])
        self.assertEqual(result['data_kind'],'synthetic_fixture');self.assertIsNone(result['cases'][1]['notice']);self.assertIsNone(result['cases'][1]['baseline']);self.assertIsNone(result['evidence'][1]['source_files']);self.assertFalse(result['analysis_ready'])
        text=r.compact(result)
        for forbidden in ('raw_response_base64','assignment','request_id','synthetic source 10000','private.json'):
            self.assertNotIn(forbidden,text)
        with patch.object(r,'load_runtime',return_value=(CORE,independent)):
            checked=r.public_replay(f.study,result)
        self.assertTrue(checked['passed'])
        damaged=copy.deepcopy(result);damaged['evidence'][0]['arms']['notice']['files']['finproj/core.py']='tampered'
        with patch.object(r,'load_runtime',return_value=(CORE,independent)),self.assertRaisesRegex(r.ReplayError,'public_action_source'):
            r.public_replay(f.study,damaged)
    def test_dispatch_without_final_retained(self):
        f=self.fixture();f.add('dev-a','notice',{'action':'keep'},state='unknown',save=False);f.close()
        result=f.capture();self.assertEqual(result['generation_count'],1);self.assertIsNone(result['cases'][0]['notice'])
        self.assertTrue(result['evidence'][0]['arms']['notice']['generation_dispatched'])
        self.assertIn('dispatch_without_final',{x['code'] for x in result['audit_issues']})
    def test_normalized_answer_not_trusted(self):
        f=self.fixture();f.add('dev-a','notice',{'action':'keep'},normalized='forged');f.close()
        result=f.capture();self.assertFalse(result['cases'][0]['notice']['whole_correct'])
        self.assertIn('normalized_answer_mismatch',{x['code'] for x in result['audit_issues']})
    def test_corrupted_saved_grade(self):
        f=self.fixture();f.add('dev-a','notice',{'action':'keep'});f.close()
        p=f.vault/'answers/dev-a-notice.json';v=r.read(p);v['grade']['whole_correct']=True;p.write_text(r.compact(v))
        self.assertIn('saved_grade_mismatch',{x['code'] for x in f.capture()['audit_issues']})
    def test_raw_corruption_fails_closed(self):
        f=self.fixture();f.add('dev-a','notice',{'action':'keep'});f.close()
        db=sqlite3.connect(f.vault/'gateway/gateway.sqlite3');v=r.parse(db.execute('SELECT record FROM calls').fetchone()[0]);v['raw_response_sha256']='0'*64;db.execute('UPDATE calls SET record=?',(r.compact(v),));db.commit();db.close()
        with self.assertRaisesRegex(r.ReplayError,'raw_response_hash'):f.capture()
    def test_prompt_corruption_audited(self):
        f=self.fixture();f.add('dev-a','notice',{'action':'keep'});f.close()
        db=sqlite3.connect(f.vault/'gateway/gateway.sqlite3');req=r.parse(db.execute('SELECT request FROM calls').fetchone()[0]);req['input'][0]['content']='wrong';blob=r.compact(req);v=r.parse(db.execute('SELECT record FROM calls').fetchone()[0]);v['request_sha256']=r.sha(blob.encode());db.execute('UPDATE calls SET request=?,record=?',(blob,r.compact(v)));db.commit();db.close()
        self.assertIn('request_or_feedback_mismatch',{x['code'] for x in f.capture()['audit_issues']})
    def test_registration_corruption_rejected(self):
        f=self.fixture();f.close();f.corpus_path.write_text('[]')
        with self.assertRaisesRegex(r.ReplayError,'corpus_roster'):f.capture()
    def test_full_closed_mock_roster(self):
        f=self.fixture()
        for group in ('development','scored'):
            for n,case_id in enumerate(i for i in r.IDS if r.scope(i)==group):
                for arm in (r.ARMS if n%2==0 else r.ARMS[::-1]):f.add(case_id,arm,{'action':'keep'})
        f.close('complete');result=f.capture()
        self.assertTrue(result['audit_passed']);self.assertEqual(result['generation_count'],76)
        self.assertEqual(len(result['cases']),38);self.assertTrue(result['closed_complete'])
    def test_byte_changed_same_corpus_rejected(self):
        f=self.fixture();f.close();f.corpus_path.write_text(f.corpus_path.read_text()+'\n')
        with self.assertRaisesRegex(r.ReplayError,'corpus_binding'):f.capture()
    def test_complete_without_development_gate_rejected(self):
        f=self.fixture()
        for group in ('development','scored'):
            for n,case_id in enumerate(i for i in r.IDS if r.scope(i)==group):
                for arm in (r.ARMS if n%2==0 else r.ARMS[::-1]):
                    f.add(case_id,arm,{'action':'not_valid'} if (case_id,arm)==('dev-a','notice') else {'action':'keep'})
        f.close('complete');result=f.capture()
        self.assertFalse(result['audit_passed']);self.assertFalse(result['closed_complete'])
        self.assertIn('scored_before_evaluable_development',{x['code'] for x in result['audit_issues']})
    def test_invalid_wire_and_duplicate_keys(self):
        action,files,status=r.reconstruct(independent,'{"step":{"action":"keep"}}}',sources('seed'))
        self.assertIsNone(files);self.assertEqual(status,'invalid_action')
        action,files,status=r.reconstruct(independent,'{"step":{"action":"keep","action":"keep"}}',sources('seed'))
        self.assertIsNone(files)

if __name__=='__main__':unittest.main()
