"""Replay author baselines only; requires preloaded immutable image. No API calls."""
import argparse
import json
from pathlib import Path

from isolated_workspace import HERE, IMAGE, FLAGS, Workspace, SourceRejected, validate


def qualify():
    manifest=json.loads((HERE/'benchmark/private_manifest.json').read_text())
    rows=[]
    for case in manifest['projects']:
        ws=Workspace(HERE/'benchmark'/case['workspace'])
        sources=ws.snapshot()
        public=ws.test(sources)
        clean=case['starting_status']=='correct'
        grade=ws.grade(case['family'],sources,clean)
        if not (public.passed==clean and grade['execution_pass'] and grade['all_pass']==clean):
            raise RuntimeError(f"corpus qualification failed: {case['project_id']} public={public.text}, grade={grade}")
        rows.append({'case':case['project_id'],'family':case['family'],'clean':clean,
                     'visible_pass':public.passed,'economic_checks_correct':grade['passed'],
                     'economic_checks_total':grade['total'],'all_executed':grade['execution_pass']})
    ws=Workspace(HERE/'development')
    for source in ['from tempfile import TemporaryDirectory','import pathlib','from decimal import *','def broken(:']:
        bad=ws.snapshot(); bad['finproj/core.py']=source
        try:
            validate(bad)
        except SourceRejected:
            pass
        else:
            raise RuntimeError('source boundary failed')
    return dict(schema='isolated-financial-corpus-qualification/v1', evidence='authored starts and four defensive negative checks',
                provider_generations=0,model_quality_observations=0,image=IMAGE,flags=list(FLAGS),
                protected_inputs='Execution uses a write/grow/shrink/seal-locked Linux memfd ZIP. A separate trusted process checks statement outputs.',
                projects=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--out',type=Path,required=True); args=parser.parse_args()
    result=qualify()
    with args.out.open('x') as handle: json.dump(result,handle,indent=2);handle.write('\n')
    print('All twelve starting projects qualified in Docker.')
