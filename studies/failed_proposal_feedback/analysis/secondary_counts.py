"""Additive descriptive projection only; registered summarize stays unchanged."""
from collections import Counter
MODELS=('gpt-6-luna','gpt-6.2-sol')

def counts(pairs,generation_count):
    output={}
    for scope in ('development','scored'):
        output[scope]={}
        for model in (*MODELS,'pooled'):
            selected=[p for p in pairs if p['scope']==scope and (model=='pooled' or p['model']==model)]
            grades=[p['phases']['initial'].get('grade') or {} for p in selected]
            output[scope][model]={
                'initial_generation_requests':sum(p['phases']['initial'].get('generation_dispatched') is True for p in selected),
                'initial_interface_rejections':None if generation_count==0 else sum(g.get('status')=='source_interface_rejected' for g in grades),
                'initial_invalid_actions':None if generation_count==0 else sum(g.get('status') in ('invalid_action','inapplicable_edit') for g in grades),
                'initial_nonnumeric_public_failures':None if generation_count==0 else sum(any(r['group']=='public' and not r['valid'] for r in g.get('rows',[])) for g in grades),
                'initial_hidden_only_failures':None if generation_count==0 else sum(g.get('protected_passed') is True and any(r['group']=='hidden' and not r['passed'] for r in g.get('rows',[])) and all(r['passed'] for r in g.get('rows',[]) if r['group']=='public') for g in grades)}
    return output
