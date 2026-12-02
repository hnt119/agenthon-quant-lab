"""Offline request preparation, mocked receipts and bounded cost qualification.

No provider transport or credentials are implemented here. A separate authorized
launcher must supply pre-counted tokens, persistent reservations and signoff.
"""
from datetime import datetime,timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from gateway import CONTRACTS,RULES,canonical,execute,feedback,model_view

MODEL='gpt-6-luna'
MAX_INPUT=10000
MAX_OUTPUT=512
INPUT_RESERVATION_NANOUSD=250
OUTPUT_NANOUSD=500
MAX_REQUESTS=120
MAX_ALLOCATION_NANOUSD=5_000_000_000
MAX_RESPONSE_BYTES=131072


def require(ok,message):
    if not ok: raise ValueError(message)


def digest(data): return sha256(data).hexdigest()


def unique(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,'Duplicate JSON member')
        d[k]=v
    return d


def read(path):
    raw=Path(path).read_bytes()
    require(len(raw)<=1_000_000,'Input exceeds bound')
    return json.loads(raw,object_pairs_hook=unique)


def load_cases(bundle,manifest=None):
    bundle=Path(bundle).resolve()
    require(not bundle.is_relative_to(HERE.parents[1]),'Private bundle must live outside public source')
    require(bundle.is_dir() and bundle.stat().st_mode & 0o077 == 0,'Private directory permissions must be 0700')
    path=bundle/'cases.json'
    require(path.stat().st_mode & 0o077 == 0,'Private packet permissions must be 0600')
    packet=read(path)
    manifest=manifest or read(HERE/'manifest.json')
    commitments=manifest['private_commitments']
    require(digest(path.read_bytes())==commitments['cases_sha256'],'Private case commitment differs')
    rows=packet['cases']
    require(packet['schema_version']==1 and len(rows)==20 and len({r['id'] for r in rows})==20,'Expected twenty distinct starting programs')
    salt=bytes.fromhex(packet['commitment_salt'])
    require(len(salt)==32,'Expected salted commitments')
    require([{'id':r['id'],'sha256':digest(salt+canonical(r))} for r in rows]==commitments['case_commitments'],'Case commitment differs')
    counts={}
    for row in rows:
        require(set(row)=={'id','family','inputs','program','classification'},'Private packet schema')
        op=row['program']['operation']
        require(op==row['family'] and row['classification'] in ('clean','defective'),'Family metadata differs')
        value=execute(row['program'],row['inputs'])
        correct=execute({'operation':op,'rule':RULES[op][0]},row['inputs'])
        require((value==correct)==(row['classification']=='clean'),'Starting artifact not distinguishable')
        counts.setdefault(op,[]).append(row['classification'])
    require(set(counts)==set(RULES) and all(sorted(v)==['clean','defective'] for v in counts.values()),'Each family needs one clean and one defect')
    return rows


def response_schema(op):
    return {'type':'object','properties':{
        'operation':{'type':'string','enum':[op]},'rule':{'type':'string','enum':sorted(RULES[op])},
        'classification':{'type':'string','enum':['clean','defective','unresolved']},'abstain':{'type':'boolean'}},
        'required':['operation','rule','classification','abstain'],'additionalProperties':False}


def request(case,condition):
    require(condition in ('masked','verifier'),'Unknown condition')
    observation=feedback(case)
    if condition=='masked': observation=[{**r,'status':'mask'} for r in observation]
    view=model_view(case,observation)
    op=case['program']['operation']
    return {'model':MODEL,'instructions':(HERE/'prompt.txt').read_text(),
        'input':[{'role':'user','content':[{'type':'input_text','text':canonical(view).decode().rstrip()}]}],
        'text':{'format':{'type':'json_schema','name':'financial_revision','strict':True,'schema':response_schema(op)}},
        'reasoning':{'effort':'low'},'max_output_tokens':MAX_OUTPUT,'store':False,'stream':False,
        'tools':[],'parallel_tool_calls':False,'service_tier':'default'}


def manifest_valid(manifest=None):
    m=manifest or read(HERE/'manifest.json')
    require(m['study_id']=='financial-feedback-pilot-v1' and m['authorized_usd']==0 and m['proposed_maximum_usd']==5,'Study or authorization changed')
    require(m['model']['id']==MODEL and m['max_requests']==MAX_REQUESTS and m['max_input_tokens']==MAX_INPUT and m['max_output_tokens']==MAX_OUTPUT,'Unqualified model or limits')
    require(m['prompt_sha256']==digest((HERE/'prompt.txt').read_bytes()),'Prompt differs')
    require(m['contracts_sha256']==digest((HERE/'gateway.py').read_bytes()),'Gateway differs')
    require(m['source_sha256']==digest(Path(__file__).read_bytes()),'Preparation source differs')
    require(m['parameters']=={'reasoning':{'effort':'low'},'service_tier':'default','store':False,'stream':False,'parallel_tool_calls':False,'tools':[]},'Model request parameters differ')
    require(m['prices']['reservation_input_nanousd_per_token']==INPUT_RESERVATION_NANOUSD and m['prices']['output_nanousd_per_token']==OUTPUT_NANOUSD,'Unqualified price')
    return m


def private_write(path,value):
    path=Path(path)
    with path.open('xb') as f:
        f.write(canonical(value))
    path.chmod(0o600)


def prepare(bundle,out):
    m=manifest_valid()
    cases=load_cases(bundle,m)
    out=Path(out).resolve()
    require(not out.is_relative_to(HERE.parents[1]),'Requests are private and must stay outside public source')
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    blocks=[]
    for rep in range(3):
        for i,case in enumerate(cases):
            order=('masked','verifier') if (rep+i)%2==0 else ('verifier','masked')
            for condition in order:
                rendered=request(case,condition)
                raw=canonical(rendered)
                require(len(raw)<=16000,'Rendered request exceeds offline byte bound')
                reqid=digest(canonical([case['id'],rep,condition]))[:24]
                filename=reqid+'.json'
                private_write(out/filename,rendered)
                blocks.append({'request_id':reqid,'case_id':case['id'],'repetition':rep,'condition':condition,
                               'filename':filename,'request_sha256':digest(raw),'request_bytes':len(raw)})
    require(len(blocks)==MAX_REQUESTS,'Incomplete assignment')
    private_write(out/'requests.json',{'mode':'offline_render_only','manifest_sha256':digest((HERE/'manifest.json').read_bytes()),'requests':blocks})
    return {'mode':'offline_render_only','requests':len(blocks),'case_count':len(cases),'repetitions':3,
            'max_request_bytes':max(b['request_bytes'] for b in blocks),
            'max_reserved_nanousd':MAX_REQUESTS*(MAX_INPUT*INPUT_RESERVATION_NANOUSD+MAX_OUTPUT*OUTPUT_NANOUSD),
            'live_calls':0,'paid_usd':0,'private_requests_retained':True}


class BudgetLedger:
    """Atomic persistent reservations used with synthetic calls in qualification."""
    def __init__(self,path,allocation_nanousd=MAX_ALLOCATION_NANOUSD):
        require(type(allocation_nanousd) is int and 0<=allocation_nanousd<=MAX_ALLOCATION_NANOUSD,'Invalid allocation')
        self.db=sqlite3.connect(path,isolation_level=None)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY,v INTEGER NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY,reserved INTEGER NOT NULL,counted_input INTEGER NOT NULL,settled INTEGER,status TEXT NOT NULL)')
        Path(path).chmod(0o600)
        self.db.execute('INSERT OR IGNORE INTO meta VALUES (?,?)',('allocation',allocation_nanousd))
        require(self.db.execute('SELECT v FROM meta WHERE k=?',('allocation',)).fetchone()[0]==allocation_nanousd,'Allocation cannot change on restart')

    def reserve(self,request_id,input_tokens,output_limit=MAX_OUTPUT):
        require(type(input_tokens) is int and 0<=input_tokens<=MAX_INPUT and output_limit==MAX_OUTPUT,'Unqualified request token count')
        amount=input_tokens*INPUT_RESERVATION_NANOUSD+output_limit*OUTPUT_NANOUSD
        self.db.execute('BEGIN IMMEDIATE')
        try:
            used=self.db.execute('SELECT COALESCE(SUM(COALESCE(settled,reserved)),0),COUNT(*) FROM calls').fetchone()
            cap=self.db.execute('SELECT v FROM meta WHERE k=?',('allocation',)).fetchone()[0]
            require(used[1]<MAX_REQUESTS and used[0]+amount<=cap,'Budget exhausted')
            self.db.execute('INSERT INTO calls VALUES (?,?,?,NULL,?)',(request_id,amount,input_tokens,'reserved'))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return amount

    def settle(self,request_id,usage):
        require(isinstance(usage,dict) and set(usage)=={'input_tokens','output_tokens','cached_input_tokens'},'Missing or unsupported usage')
        i,o,c=(usage[k] for k in ('input_tokens','output_tokens','cached_input_tokens'))
        require(all(type(v) is int and v>=0 for v in (i,o,c)) and i<=MAX_INPUT and o<=MAX_OUTPUT and c<=i,'Invalid usage')
        cost=(i-c)*100+c*10+o*OUTPUT_NANOUSD
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.db.execute('SELECT reserved,settled,counted_input FROM calls WHERE id=?',(request_id,)).fetchone()
            require(row is not None and row[1] is None and i==row[2] and cost<=row[0],'Reservation or usage exceeds envelope')
            self.db.execute('UPDATE calls SET settled=?,status=? WHERE id=?',(cost,'settled',request_id))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return cost

    def totals(self):
        settled,held,count=self.db.execute('SELECT COALESCE(SUM(settled),0),COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*) FROM calls').fetchone()
        return {'settled_nanousd':settled,'held_nanousd':held,'requests_reserved':count}

    def close(self): self.db.close()


def validate_response(raw,expected_op):
    require(isinstance(raw,bytes) and len(raw)<=MAX_RESPONSE_BYTES,'response_too_large')
    require(bool(raw),'empty_response')
    envelope=json.loads(raw,object_pairs_hook=unique)
    require(envelope.get('status')=='completed','incomplete_response')
    require(envelope.get('model')==MODEL and isinstance(envelope.get('id'),str) and envelope['id'],'response_identity')
    output=envelope.get('output')
    require(isinstance(output,list) and 1<=len(output)<=8 and all(isinstance(i,dict) and i.get('type') in ('reasoning','message') for i in output),'unexpected_output')
    messages=[i for i in output if i['type']=='message']
    require(len(messages)==1,'unexpected_output')
    message=messages[0]
    require(message.get('status')=='completed' and message.get('role')=='assistant','incomplete_message')
    contents=message.get('content')
    require(isinstance(contents,list) and len(contents)==1 and contents[0].get('type')=='output_text','refused_or_invalid_content')
    result=json.loads(contents[0]['text'],object_pairs_hook=unique)
    require(isinstance(result,dict) and set(result)=={'operation','rule','classification','abstain'},'malformed_revision')
    require(result['operation']==expected_op and result['rule'] in RULES[expected_op] and
            result['classification'] in ('clean','defective','unresolved') and type(result['abstain']) is bool,'unsupported_revision')
    return result,envelope.get('usage')



def normalize_usage(usage):
    require(isinstance(usage,dict) and set(usage)=={'input_tokens','output_tokens','total_tokens','input_tokens_details','output_tokens_details'},'Missing or unknown provider usage')
    i,o,t=(usage[k] for k in ('input_tokens','output_tokens','total_tokens'))
    details,out=usage['input_tokens_details'],usage['output_tokens_details']
    require(isinstance(details,dict) and set(details)=={'cached_tokens'} and isinstance(out,dict) and set(out)=={'reasoning_tokens'},'Unsupported cache billing or output usage')
    c,r=details['cached_tokens'],out['reasoning_tokens']
    require(all(type(v) is int and v>=0 for v in (i,o,t,c,r)) and t==i+o and c<=i and r<=o,'Malformed token usage')
    return {'input_tokens':i,'output_tokens':o,'cached_input_tokens':c}


def reconcile_response(raw,operation,ledger,request_id,http_status=200):
    """Reconcile confirmed usage before reporting a separate schema/financial failure."""
    require(http_status==200,'HTTP failure; reservation remains unresolved')
    require(isinstance(raw,bytes) and len(raw)<=MAX_RESPONSE_BYTES,'response_too_large; usage unresolved')
    require(bool(raw),'empty_response; usage unresolved')
    envelope=json.loads(raw,object_pairs_hook=unique)
    require(envelope.get('model')==MODEL and isinstance(envelope.get('id'),str) and envelope['id'],'Unknown priced response identity; reservation held')
    usage=normalize_usage(envelope.get('usage'))
    settled=ledger.settle(request_id,usage)
    try:
        decision,_=validate_response(raw,operation)
    except (ValueError,KeyError,TypeError,json.JSONDecodeError) as error:
        return {'status':'invalid_response','error':str(error),'response_id':envelope['id'],
                'usage':usage,'settled_nanousd':settled,'decision':None}
    return {'status':'complete','response_id':envelope['id'],'usage':usage,
            'settled_nanousd':settled,'decision':decision}


def mock_response(case,serial):
    # Preserve the provisional in both arms. This does not simulate intelligence.
    result={**case['program'],'classification':'unresolved','abstain':True}
    return canonical({'id':'mock_'+str(serial),'model':MODEL,'status':'completed','output':[
        {'type':'message','role':'assistant','status':'completed','content':[{'type':'output_text','text':canonical(result).decode()}]}],
        'usage':{'input_tokens':600,'output_tokens':40,'total_tokens':640,'input_tokens_details':{'cached_tokens':0},'output_tokens_details':{'reasoning_tokens':0}}})


def mock_campaign(bundle,out):
    m=manifest_valid(); cases=load_cases(bundle,m)
    out=Path(out).resolve()
    require(not out.is_relative_to(HERE.parents[1]),'Mock private records must stay outside source')
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    db=BudgetLedger(out/'reservations.sqlite')
    records=[]
    serial=0
    for rep in range(3):
        for case in cases:
            for condition in ('masked','verifier'):
                req=request(case,condition)
                reqid=digest(canonical([case['id'],rep,condition]))[:24]
                db.reserve(reqid,600)
                raw=mock_response(case,serial);serial+=1
                reconciled=reconcile_response(raw,case['program']['operation'],db,reqid)
                require(reconciled['status']=='complete','Invalid synthetic response')
                result,usage=reconciled['decision'],reconciled['usage']
                private_write(out/(reqid+'-response.json'),json.loads(raw))
                records.append({'case_id':case['id'],'repetition':rep,'condition':condition,'request_sha256':digest(canonical(req)),
                                'response_sha256':digest(raw),'decision':result,'usage':usage,'source':'scripted_mock'})
    totals=db.totals();db.close()
    private_write(out/'mock-records.json',records)
    # Synthetic accounting entries exercise cost arithmetic only.
    return {'mode':'scripted_mock','requests':len(records),'live_calls':0,'paid_usd':0,
            'synthetic_ledger':totals,'valid_responses':len(records),
            'inference':'Mocked responses preserve every provisional. This qualifies request/response and accounting plumbing only.'}


def qualification(bundle,out):
    out=Path(out)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    prepared=prepare(bundle,out/'requests')
    mocked=mock_campaign(bundle,out/'mock')
    return {'schema_version':1,'study_id':'financial-feedback-pilot-v1','authorized_usd':0,
            'manifest_sha256':digest((HERE/'manifest.json').read_bytes()),'request_preparation':prepared,'mock_campaign':mocked,
            'live_readiness':'BLOCKED pending independent reference signoff, private roster stewardship, current project access/pricing confirmation, qualified real transport and separate owner spend authorization.'}
