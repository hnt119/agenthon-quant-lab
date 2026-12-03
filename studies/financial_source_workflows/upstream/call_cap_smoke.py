import json
from pathlib import Path
from official_bridge import run
count=0
files={'cash.py':'def cash(balance, fee):\n    return balance + fee\n'}
def callback(messages, tools):
    global count
    count+=1
    return {'message':'Scripted cap check only','tool_calls':[{'id':'cap1','type':'function','function':{'name':'str_replace_editor','arguments':json.dumps({'command':'view','path':'/workspace/cash.py'})}}]}
def backend(argv):
    return files['cash.py']
r=run(callback,backend,lambda:dict(files),'Inspect this financial file.',Path(__file__).parent/'cap-output',max_calls=1)
assert count==1 and r['info']['exit_status']=='exit_cost'
assert r['patch']==''
r['evidence_class']='scripted native call-cap/virtual autosubmission smoke, zero provider calls'
(Path(__file__).parent/'call-cap-receipt.json').write_text(json.dumps(r,indent=2))
print('PASS: one callback only, native exit_cost, no shell dispatch')
