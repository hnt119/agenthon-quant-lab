"""Extract public-safe final-rule facts from a closed capture; no code execution."""
import argparse,gzip,hashlib,json
from pathlib import Path

def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def load(p):
    p=Path(p)
    if p.suffix=='.gz':
        with gzip.open(p,'rt') as stream:return json.load(stream)
    return json.loads(p.read_text())

def extract(capture,records):
    facts=[];by_key={(r['model'],r['method'],r['case']):r for r in capture['assignments']}
    for p in sorted((Path(records)/'scored').glob('*/state.json')):
        state=load(p);identity=state['assignment'];key=identity['model'],identity['method'],identity['project_id'];row=by_key[key];folder=p.parent;record=load(folder/'method_record.json');events=load(folder/'workspace_tool_events.json') if (folder/'workspace_tool_events.json').exists() else [];budgets=load(folder/'task.json')['budgets'];ledger=load(folder/'gateway_accounting.json')['records']
        fact=dict(model=key[0],method=key[1],case=key[2],original_status=state['status'],original_eligible=row['final_eligible'],source_sha256=row['final_source_sha256'],recorded_call_limit=budgets['max_calls'],answered_requests=state['responses'],gateway_attempts=state['requests'],settled_generation_calls=sum(r.get('generation_dispatched') is True and r.get('state')=='complete' and r.get('settled_nanousd') is not None for r in ledger),returned_changed_edits=sum(e.get('kind')=='edit' and e.get('changed') is True and e.get('outcome')=='returned' for e in events),source_differs_from_initial=digest(load(folder/'initial_files.json'))!=digest(load(folder/'final_files.json')) if (folder/'final_files.json').exists() else None)
        if key[1]=='swe_agent_official':fact['native_exit_status']=record.get('info',{}).get('exit_status');fact['action_outcomes']=None
        else:
            fact['native_exit_status']=None
            fact['action_outcomes']=[a['outcome'].split(':',1)[0] for a in record['attempts']]
        facts.append(fact)
    if len(facts)!=96 or {(f['model'],f['method'],f['case']) for f in facts}!=set(by_key):raise ValueError('Closed evidence must cover each of the96 registered assignments exactly once')
    return dict(schema='financial-source-v3-written-final-rule-evidence-v1',source_capture_sha256=digest(capture),source_commit='e4cf72c92f0df82b02788c86d8816b0e5a752682',rule='Non-native accepted proposal/keep/finish qualifies. Native explicit submitted qualifies; normal call-cap exit with every permitted generation answered/settled plus retained successful changed edit qualifies. Error/uncertain auto-submission does not qualify. Eligibility is independent of correctness.',assignments=facts,privacy='Only final-rule facts; no prompts, provider IDs, reasoning, keys or private billing identities.')

def main():
 p=argparse.ArgumentParser();p.add_argument('--capture',required=True);p.add_argument('--records',required=True);p.add_argument('--output',required=True);a=p.parse_args();r=extract(load(Path(a.capture)),a.records);Path(a.output).write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(assignments=len(r['assignments']),output=a.output)))
if __name__=='__main__':main()
