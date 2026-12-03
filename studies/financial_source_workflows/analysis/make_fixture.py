"""Generate deliberately synthetic replay fixture; never a measurement source."""
import json
from pathlib import Path
from aggregate import MODELS,METHODS


def fixture():
    families=('trade','portfolio','option','bond','risk','fx')
    manifest=[dict(case=f'{f}-{s}',family=f,starting_correct=s=='clean') for f in families for s in ('clean','defect')]
    assignments=[]
    def grade(passed,invalid=False):return dict(execution_pass=not invalid,numerical_pass=passed,regression_pass=passed,all_pass=passed)
    for model in MODELS:
        for method in METHODS:
            for index,case in enumerate(manifest):
                family_index=index//2;clean=case['starting_correct']
                # Scripted outcomes solely exercise accounting and pairing paths.
                if method=='direct':passed=clean or family_index<2
                elif method=='swe_agent_official':passed=(clean and family_index!=4) or (not clean and family_index<4)
                elif method=='react':passed=clean or family_index<3
                else:passed=clean or family_index<4
                assignments.append(dict(model=model,method=method,**case,baseline_grade=grade(clean),final_grade=grade(passed),stop_reason='completed',model_calls=1 if method=='direct' else 3,tool_calls=0 if method=='direct' else 2,latency_seconds=1.25,cost_nanousd=None if index==11 else 1000000,held_nanousd=0))
    return dict(data_kind='synthetic_fixture',warning='ALL VALUES ARE SCRIPTED TEST FIXTURES, NOT MODEL MEASUREMENTS.',case_manifest=manifest,assignments=assignments)
if __name__=='__main__':
    Path(__file__).with_name('synthetic_fixture.json').write_text(json.dumps(fixture(),indent=2)+'\n')
