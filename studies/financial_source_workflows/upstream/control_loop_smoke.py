"""Scripted in-memory transport smoke: NOT native editor/test/model evidence."""
import json
from pathlib import Path
from official_bridge import run
files={'cash.py':'def cash(balance, fee):\n    return balance + fee\n'}
sequence=[('str_replace_editor',{'command':'view','path':'/workspace/cash.py'}),
          ('str_replace_editor',{'command':'str_replace','path':'/workspace/cash.py','old_str':'balance + fee','new_str':'balance - fee'}),
          ('run_tests',{}),('submit',{})]
queries=[]
def callback(history, schemas):
    queries.append({'history':history,'schemas':schemas})
    name,args=sequence[len(queries)-1]
    return {'message':'Scripted transport check only','tool_calls':[{'id':'call_'+str(len(queries)),'type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}
def backend(argv):
    if argv[0]=='run_tests':
        return 'TRANSPORT_ONLY: no candidate Python executed; native test callback reached'
    if argv[1]=='view':
        return files['cash.py']
    files['cash.py']=files['cash.py'].replace(argv[argv.index('--old_str')+1],argv[argv.index('--new_str')+1])
    return 'TRANSPORT_ONLY: in-memory replacement, not native editor'
r=run(callback,backend,lambda:dict(files),'Fix fee subtraction in cash.py.',Path(__file__).parent/'smoke-output',max_calls=6)
assert r['info']['exit_status']=='submitted'
assert len(r['trajectory'])==4 and len(r['backend_events'])==4 and len(queries)==4
assert 'return balance - fee' in files['cash.py']
assert [s['function']['name'] for s in queries[0]['schemas']]==['str_replace_editor','submit','run_tests']
assert queries[1]['history'][-1]['role']=='tool'
r['evidence_class']='scripted native loop/parser/history transport smoke only; native editor and evaluated tests NOT_RUN'
(Path(__file__).parent/'control-loop-receipt.json').write_text(json.dumps(r,indent=2))
print('PASS: native DefaultAgent four-step loop/parser/history/submission transport smoke')
