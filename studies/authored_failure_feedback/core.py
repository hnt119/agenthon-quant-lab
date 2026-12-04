"""Paired revision inputs and financial checks. Only the isolated worker runs candidates."""
import hashlib
import json
import math
from pathlib import Path

from studies.failed_proposal_feedback import comparison as previous
from isolated_workspace import EDITABLE, IMAGE, SourceRejected, isolated, validate

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
MODEL = 'gpt-6-luna'
ARMS = ('notice', 'execution')
DEV = ('dev-a', 'dev-b')
SCORED = tuple(f'{prefix}{i:02}' for prefix in 'ab' for i in range(1, 19))
ENTRY = """import json
import sys
from .core import calculate

print(json.dumps(calculate(json.load(sys.stdin)), allow_nan=False))
"""


def load(path):
    return json.loads(Path(path).read_bytes())


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()


def write_new(path, value):
    with Path(path).open('xb') as output:
        output.write(encoded(value))


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources(source):
    files = dict.fromkeys(EDITABLE, '')
    files['finproj/core.py'] = source
    return files


def prompt(case, files, arm, packet):
    framing = previous.action_contract.prompt_for_wire(previous.action_contract._legacy_prefix('direct') + '\nTask:\n', 'direct')
    contract = case['contract']
    if case['id'] == 'b08':
        contract += (' In each sector, wp and wb are portfolio_weight and benchmark_weight; '
                     'rp and rb are portfolio_return and benchmark_return.')
    public_task = dict(title=case['title'], contract=contract, public=case['public'])
    shared = (framing + previous.interface() +
              '\nThe protected entry point calls finproj.core.calculate(x) with the input dict and emits its numeric dictionary. '
              'Inputs and required intermediate and final values are finite and within ordinary binary64 arithmetic range. Comparisons allow absolute and relative error 1e-8.\n' +
              previous.compact(public_task) +
              '\nEditable source files:\n' + previous.compact(files) +
              '\nAt least one public numerical check failed on this starting program. Return one final source action.')
    if arm == 'notice':
        return shared
    if arm != 'execution' or not packet:
        raise ValueError('Execution arm requires the registered failure packet')
    return shared + '\nExecution results:\n' + previous.compact(packet)


def eligible(grade):
    if grade['status'] != 'graded':
        return False
    return all({row['passed'] for row in grade['rows'] if row['group'] == group} == {True, False}
               for group in ('public', 'withheld'))


def evaluate(case, files):
    try:
        validate(files)
    except SourceRejected:
        return {'status':'source_interface_rejected', 'whole_correct':None, 'rows':[]}
    probes = [(group, f'{group}-{i+1}', probe)
              for group in ('public', 'withheld') for i, probe in enumerate(case[group])]
    if not 4 <= len(probes) <= 16:
        raise ValueError('Probe count outside worker bounds')
    bundle = {**files, 'finproj/__main__.py':ENTRY, 'tests/test_examples.py':''}
    observations = isolated({'files':bundle, 'inputs':[probe['input'] for _, _, probe in probes]}, job='grade')['observations']
    rows = []
    for (group, label, probe), observation in zip(probes, observations, strict=True):
        expected = probe['expected']
        actual = observation.get('output')
        valid = isinstance(actual, dict) and set(actual) == set(expected) and all(previous.finite(x) for x in actual.values())
        errors = [name for name in sorted(expected) if not math.isclose(actual[name], expected[name], rel_tol=1e-8, abs_tol=1e-8)] if valid else []
        rows.append(dict(id=label, group=group, inputs=probe['input'], expected=expected,
                         observed=actual if valid else None, valid=valid, errors=errors, passed=valid and not errors))
    valid = all(row['valid'] for row in rows)
    return dict(status='graded' if valid else 'execution_or_shape_failure', rows=rows,
                whole_correct=all(row['passed'] for row in rows) if valid else None)


def mismatches(grade):
    groups = [[dict(example=row['id'], field=key, expected=row['expected'][key], observed=row['observed'][key])
               for key in row['errors']] for row in grade['rows'] if row['group']=='public' and row['errors']]
    if not groups:
        raise ValueError('No public financial discrepancy')
    return [items[i] for i in range(max(map(len, groups))) for items in groups if i < len(items)][:2]


def paired_prompts(case, baseline):
    files = sources(case['source'])
    packet = mismatches(baseline)
    return {arm:prompt(case, files, arm, packet) for arm in ARMS}


def decode_and_grade(case, raw):
    files, action = previous.apply(raw, sources(case['source']))
    if files is None:
        return {'status':action, 'whole_correct':None, 'rows':[]}, None
    return evaluate(case, files), files
