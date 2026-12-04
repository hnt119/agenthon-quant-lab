"""Developer fixture qualification ONLY, never a sandbox for model submissions.

This helper executes the known-authored, pre-experiment corpus in subprocesses.
Do not pass model-edited files to it. Production candidate execution must use a
separately qualified filesystem/process/network sandbox and JSON-only grading.
"""
import hashlib,json,os,subprocess,sys
from pathlib import Path
from hidden_cases import cases
from grade_observations import grade_observations

ROOT=Path(__file__).resolve().parent.parent/'benchmark'
OUTPUT=Path(__file__).parent/'authored_qualification.json'

def main():
    rows=[]
    for entry in json.loads((ROOT/'private_manifest.json').read_text())['projects']:
        workspace=ROOT/entry['workspace']; observations=[]
        source_hashes={str(p.relative_to(workspace)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(workspace.rglob('*.py'))}
        for probe in cases(entry['family']):
            try:
                proc=subprocess.run([sys.executable,'-m','finproj'],cwd=workspace,input=json.dumps(probe['kwargs']),text=True,capture_output=True,timeout=3,env={'PATH':os.environ['PATH'],'PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0'})
                if proc.returncode: observation=dict(id=probe['id'],error='runner failed: '+proc.stderr[-300:])
                else: observation=dict(id=probe['id'],output=json.loads(proc.stdout))
            except (subprocess.TimeoutExpired,json.JSONDecodeError) as exc:
                observation=dict(id=probe['id'],error=type(exc).__name__)
            observations.append(observation)
        report=grade_observations(entry['family'],observations,is_clean_control=entry['starting_status']=='correct')
        rows.append(dict(project_id=entry['project_id'],family=entry['family'],starting_status=entry['starting_status'],source_sha256=source_hashes,grade=report))
    summary=dict(scope='Known-authored fixture qualification; not model or real economic performance evidence',projects=len(rows),clean_controls_passed=sum(r['starting_status']=='correct' and r['grade']['all_pass'] for r in rows),seeded_defects_caught=sum(r['starting_status']=='defective' and not r['grade']['all_pass'] for r in rows),execution_failures=sum(not r['grade']['execution_pass'] for r in rows))
    OUTPUT.write_text(json.dumps(dict(summary=summary,results=rows),indent=2)+'\n')
    print(json.dumps(summary,indent=2))
    for r in rows:print(r['project_id'],r['family'],r['starting_status'],r['grade']['passed'],'/',r['grade']['total'])
    if summary['clean_controls_passed']!=6 or summary['seeded_defects_caught']!=6 or summary['execution_failures']:sys.exit(1)
if __name__=='__main__':main()
