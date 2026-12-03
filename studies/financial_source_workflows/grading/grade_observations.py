"""Trusted JSON-only grader. No candidate code is imported or executed here.

requests FAMILY -> JSONL requests (id, kwargs).
grade FAMILY OBSERVATIONS.jsonl -> report (observations: id, output, error optional).
A dispatcher may read requests, but must not expose this directory or expected outputs
inside the candidate's execution sandbox. Known-author fixtures use a separate helper.
"""
import argparse
import json
import math
from pathlib import Path
from economic_reference import reference,FAMILIES
from hidden_cases import cases


def grade_observations(family, observations, *, is_clean_control=False):
    expected_cases=cases(family); indexed={}; duplicate=set(); malformed=0
    for row in observations:
        if not isinstance(row,dict) or not isinstance(row.get('id'),str):
            malformed+=1; continue
        if row['id'] in indexed: duplicate.add(row['id'])
        indexed[row['id']]=row
    details=[]
    for probe in expected_cases:
        identity=probe['id'];row=indexed.get(identity)
        expected=reference(family,probe['kwargs'])
        execution=bool(row is not None and not row.get('error') and identity not in duplicate)
        actual=row.get('output') if execution else None
        execution=execution and isinstance(actual,dict) and set(actual)==set(expected)
        mismatches=[]
        if execution:
            for key,want in expected.items():
                got=actual.get(key)
                try:
                    matches=not isinstance(got,bool) and isinstance(got,(float,int)) and math.isfinite(got) and abs(got-want) <= 1e-8 + 1e-8*abs(want)
                except (OverflowError,TypeError,ValueError):
                    matches=False
                if not matches:
                    mismatches.append(key)
        else:
            mismatches=list(expected)
        details.append(dict(id=identity,category=probe['category'],execution_pass=execution,numerical_pass=execution and not mismatches,mismatched_fields=mismatches))
    unexpected=sorted(set(indexed)-{x['id'] for x in expected_cases})
    all_pass=all(x['numerical_pass'] for x in details) and not malformed and not duplicate and not unexpected
    regression=[x for x in details if x['category']=='regression']
    return dict(schema='economic-grading-v1',family=family,execution_pass=all(x['execution_pass'] for x in details),numerical_pass=all(x['numerical_pass'] for x in details),regression_pass=all(x['numerical_pass'] for x in regression),clean_preservation_pass=all_pass if is_clean_control else None,all_pass=all_pass,total=len(details),passed=sum(x['numerical_pass'] for x in details),malformed_rows=malformed,duplicate_ids=sorted(duplicate),unexpected_ids=unexpected,details=details)


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['requests','grade']);p.add_argument('family',choices=FAMILIES);p.add_argument('observations',nargs='?');p.add_argument('--clean-control',action='store_true');args=p.parse_args()
    if args.action=='requests':
        for probe in cases(args.family): print(json.dumps(dict(id=probe['id'],kwargs=probe['kwargs']),allow_nan=False))
    else:
        if not args.observations:p.error('grade requires observations JSONL')
        rows=[json.loads(line) for line in Path(args.observations).read_text().splitlines() if line.strip()]
        print(json.dumps(grade_observations(args.family,rows,is_clean_control=args.clean_control),allow_nan=False,indent=2))

if __name__=='__main__': main()
