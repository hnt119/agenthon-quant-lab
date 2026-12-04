"""Demonstrate all seed cases and scoped author corrections with the registered scorer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
from comparison import ROOT, Workspace, apply, assess, compact, identity, read
from studies.failed_proposal_feedback.rehearse import exercise


def corpus(case, author):
    workspace=Workspace(ROOT/'tasks'/case['path'])
    source=workspace.snapshot()
    move={'step':{'action':'patch','edits':[{'path':author['bug_path'],'old':author['seeded_source'],'new':author['author_correction']}]}}
    corrected, action=apply(compact(move),source)
    if action!='patch':
        raise ValueError('author fixture does not apply: '+case['case_id'])
    baseline=assess(workspace,case['case_id'],source)
    fixed=assess(workspace,case['case_id'],corrected)
    if baseline['whole_correct'] is not False or not baseline['eligible'] or fixed['whole_correct'] is not True:
        raise ValueError('fixture qualification failed: '+case['case_id']+' '+str((baseline['status'],baseline['whole_correct'],baseline['eligible'],fixed['whole_correct'])))
    preserved=sum(r['passed'] for r in baseline['rows'] if r['group']=='hidden')
    if not preserved:
        raise ValueError('no regressible hidden control on '+case['case_id'])
    return dict(case_id=case['case_id'],scope=case['scope'],baseline_source_sha256=identity(source),
                corrected_source_sha256=identity(corrected),baseline_numerical_failure=True,
                originally_passing_hidden=preserved,qualified_fix=True,
                probes_per_candidate=len(fixed['rows']),protected_examples_passed=True)


def qualify():
    cases=read(ROOT/'tasks/roster.json')['cases']
    author={a['case_id']:a for a in read(ROOT/'tasks/author-metadata.json')}
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(lambda c:corpus(c,author[c['case_id']]),cases))
    with tempfile.TemporaryDirectory() as directory:
        mechanism=exercise(Path(directory))
    return dict(schema='paired-source-qualification-v1',passed=True,live_generations=0,
                evidence_kind='isolated authored cases and scripted provider replies',corpus=rows,mechanism=mechanism)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    result=qualify()
    with args.out.open('x') as handle:
        json.dump(result,handle,indent=2);handle.write('\n')
    print('PASS',len(result['corpus']),'seed/correction pairs and an independently priced scripted fork')
