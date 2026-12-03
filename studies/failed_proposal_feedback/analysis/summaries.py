"""Pure saved-outcome summaries; no source execution, provider or filesystem I/O."""
from collections import Counter
from fractions import Fraction
MODELS=('gpt-6-luna','gpt-6.2-sol')
ARMS=('masked','feedback')

def value(phase):
    got=(phase.get('grade') or {}).get('whole_correct')
    return got if type(got) is bool else None

def regressions(first,last):
    if value(last) is None:return None
    old=first.get('grade') or {};new=last.get('grade') or {}
    indexed={r['id']:r for r in new.get('rows',[])}
    result=[r['id'] for r in old.get('rows',[]) if r['passed'] and not indexed[r['id']]['passed']]
    if old.get('protected_passed') and not new.get('protected_passed'):result.append('protected_suite')
    return result

def ratio(n,d):
    if not d:return None
    x=Fraction(100*n,d)
    return {'numerator':x.numerator,'denominator':x.denominator,'percentage_points':float(x)}

def paired(rows,left,right):
    low=high=0;resolved=0;directions=Counter()
    for row in rows:
        a=value(row['phases'][left]);b=value(row['phases'][right])
        low+=(0 if a is None else int(a))-(1 if b is None else int(b))
        high+=(1 if a is None else int(a))-(0 if b is None else int(b))
        if a is not None and b is not None:
            resolved+=1;directions[f'{int(a)}-{int(b)}']+=1
    n=len(rows)
    return {'left':left,'right':right,'eligible_pairs':n,'resolved_pairs':resolved,'missing_or_unevaluable_pairs':n-resolved,
        'bounds_cases':[low,high] if n else None,'bounds_percentage_points':[ratio(low,n),ratio(high,n)] if n else None,
        'discordant_left_only':directions['1-0'] if n else None,'discordant_right_only':directions['0-1'] if n else None}

def group_summary(rows,*,not_run,closed_complete,audit_passed):
    eligible=[r for r in rows if (r['phases']['initial'].get('grade') or {}).get('eligible') is True]
    initial_known=sum(r['phases']['initial'].get('answer_available') is True for r in rows)
    output={'scheduled_initials':len(rows),'observed_initial_answers':initial_known,'initial_roster_complete':initial_known==len(rows),
            'initial_statuses':dict(Counter(r['phases']['initial']['status'] for r in rows)),
            'eligible_failed_initials':None if not_run else len(eligible),'arms':{},'comparisons':[]}
    initial=[value(r['phases']['initial']) for r in rows]
    output['initial_whole_correct']=None if not_run else sum(v is True for v in initial)
    output['initial_whole_unevaluable']=None if not_run else sum(v is None for v in initial)
    output['initial_correctness_bounds']=None if not_run else [sum(v is True for v in initial),sum(v is not False for v in initial)]
    for arm in ARMS:
        values=[value(r['phases'][arm]) for r in eligible]
        regress=[regressions(r['phases']['initial'],r['phases'][arm]) for r in eligible]
        output['arms'][arm]={'eligible_denominator':None if not_run else len(eligible),
            'answers_received':None if not_run else sum(r['phases'][arm].get('answer_available') is True for r in eligible),
            'evaluable_finals':None if not_run else sum(v is not None for v in values),
            'whole_correct':None if not_run else sum(v is True for v in values),
            'success_bounds_cases':None if not_run or not eligible else [sum(v is True for v in values),sum(v is not False for v in values)],
            'regression_evaluable':None if not_run else sum(x is not None for x in regress),
            'programs_with_new_failed_checks':None if not_run else sum(bool(x) for x in regress if x is not None),
            'new_failed_checks':None if not_run else sum(len(x) for x in regress if x is not None),
            'repaired_without_new_failed_checks':None if not_run else sum(v is True and x==[] for v,x in zip(values,regress)),
            'statuses':dict(Counter(r['phases'][arm]['status'] for r in eligible))}
    for left,right in [('feedback','masked'),('feedback','initial'),('masked','initial')]:
        comparison=paired(eligible,left,right)
        if not_run:status='NOT_RUN'
        elif not output['initial_roster_complete']:status='PARTIAL_INITIAL_ROSTER'
        elif not eligible:status='NO_ELIGIBLE_FAILURES'
        elif comparison['resolved_pairs']!=len(eligible):status='INCOMPLETE_PAIRED_OUTCOMES'
        elif not closed_complete or not audit_passed:status='INCOMPLETE_OR_AUDIT_DISCREPANCY'
        else:status='COMPLETE'
        comparison['status']=status
        comparison['point_difference_cases']=comparison['bounds_cases'][0] if status=='COMPLETE' else None
        comparison['point_percentage_points']=ratio(comparison['point_difference_cases'],len(eligible)) if status=='COMPLETE' else None
        comparison['interpretation']='Equal weight per observed eligible case-model pair. Partial-initial bounds describe only known eligible pairs, not a completed experiment. No population inference.'
        output['comparisons'].append(comparison)
    return output

def summarize(pairs,*,generation_count,closed_complete,audit_passed):
    not_run=generation_count==0
    result={'capture_status':'NOT_RUN' if not_run else 'SAVED_CAPTURE','model_generation_requests':generation_count,
            'measurement_claim':not not_run,'scopes':{}}
    for scope in ('development','scored'):
        pool=[r for r in pairs if r['scope']==scope]
        result['scopes'][scope]={'models':{m:group_summary([r for r in pool if r['model']==m],not_run=not_run,closed_complete=closed_complete,audit_passed=audit_passed) for m in MODELS},
                                  'pooled':group_summary(pool,not_run=not_run,closed_complete=closed_complete,audit_passed=audit_passed)}
    result['registered_primary']=result['scopes']['scored']['pooled']['comparisons'][0]
    result['limits']=['Whole-correct counts require evaluable protected, public and held-out outcomes.',
        'Scored scheduled initial coverage is 12 per model; development is separate. Revisions have a strict observed-eligible denominator.',
        'Missing/unevaluable paired outcomes receive binary-completion bounds; a partial initial roster cannot yield a completed-experiment point.',
        'No eligible pairs is undefined, distinct from NOT_RUN. No population significance test or interval is manufactured.']
    return result
