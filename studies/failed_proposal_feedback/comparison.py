"""One paired revision experiment. Candidate Python is executed only by the isolated worker."""
import ast
import hashlib
import inspect
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
ORIGINAL = REPO / 'studies/financial_source_workflows'
sys.path[:0] = [str(REPO), str(ORIGINAL)]
from final_wire import action_contract
from isolated_workspace import ATTRIBUTES, IMPORTS, LOCAL, SourceRejected, Workspace, validate
from methods.adapters import _edit



def compact(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def identity(value):
    return hashlib.sha256(compact(value).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def interface():
    tree = ast.parse(inspect.getsource(validate))
    forbidden, = [ast.literal_eval(node.value) for node in ast.walk(tree)
                  if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'forbidden' for t in node.targets)]
    return ('The evaluator implements a restricted Python source interface. Only these standard-library imports and from-import names are accepted: '
            + compact({module: sorted(names) for module, names in IMPORTS.items()})
            + '. Single-level relative imports allow public names from ' + compact(sorted(LOCAL))
            + '. Attribute reads allow only ' + compact(sorted(ATTRIBUTES))
            + '. Attribute writes are forbidden. No double-underscore names except __name__ and __all__. Forbidden names: '
            + compact(sorted(forbidden)) + '. Ordinary arithmetic, loops, local functions, dict/list subscripting and item assignment are available. '
            'Use dict keys for new named fields. Paths are fixed, the combined four sources are limited to 40000 UTF-8 bytes. '
            'The protected entry point and tests cannot be edited. No filesystem, network, commands or arbitrary tools.')


def prompt(case_dir, files, phase, evidence=None):
    framing = action_contract.prompt_for_wire(action_contract._legacy_prefix('direct') + '\nTask:\n', 'direct')
    spec = read(case_dir/'case_spec.json')
    public_contract = {k:spec[k] for k in ('contract','valid_inputs','api','outputs','numeric_tolerance','public_examples')}
    message = (framing + interface()
               + '\nFinancial contract and public examples:\n' + compact(public_contract)
               + '\nProtected JSON entry point:\n' + (case_dir/'finproj/__main__.py').read_text()
               + '\nCurrent editable sources:\n' + compact(files)
               + '\nProtected executable example:\n' + (case_dir/'tests/test_examples.py').read_text())
    if phase == 'initial':
        return message + '\nReturn one source proposal implementing the financial contract.'
    message += ('\nA public financial execution of the supplied candidate found at least one numerical discrepancy. '
                'Return one final revision. Other inputs should continue to work.')
    if phase == 'feedback':
        return message + '\nPublic execution evidence:\n' + compact(evidence)
    if phase == 'masked':
        return message
    raise ValueError('unregistered phase')


def apply(raw, before):
    decoded = action_contract.decode_text(raw, 'direct')
    if action_contract.is_invalid(decoded):
        return None, 'invalid_action'
    action = json.loads(decoded)
    try:
        files = dict(before) if action['action'] == 'keep' else _edit(action, before, 40000)
    except ValueError:
        return None, 'inapplicable_edit'
    return files, action['action']


def finite(value):
    try:
        return type(value) in (float, int) and math.isfinite(value)
    except OverflowError:
        return False


def assess(workspace, case_id, files):
    from studies.failed_proposal_feedback.tasks.task_grade import expected, probes
    try:
        validate(files)
    except SourceRejected:
        return {'status':'source_interface_rejected', 'eligible':False, 'whole_correct':None}
    bundle = {**workspace.protected, **files}
    suite = workspace.isolated({'files':bundle}, job='test')['passed']
    rows = []
    for group in ('public', 'hidden'):
        cases = probes(case_id, group=group)
        if not 2 <= len(cases) <= 16:
            raise ValueError('invalid probe roster')
        observed = workspace.isolated({'files':bundle,'inputs':[c['kwargs'] for c in cases]},job='grade')['observations']
        for case, result in zip(cases, observed, strict=True):
            reference = expected(case_id, case['kwargs'])
            if not reference or not all(finite(x) for x in reference.values()):
                raise ValueError('invalid trusted reference')
            output = result.get('output')
            valid = (isinstance(output, dict) and set(output) == set(reference)
                     and all(finite(x) for x in output.values()))
            errors = ([f for f in sorted(reference)
                       if not math.isclose(output[f], reference[f], abs_tol=1e-8, rel_tol=1e-8)] if valid else [])
            rows.append(dict(group=group, id=case['id'], inputs=case['kwargs'], expected=reference,
                             observed=output if valid else None, valid=valid, errors=errors, passed=valid and not errors))
    public = [row for row in rows if row['group'] == 'public']
    eligible = all(x['valid'] for x in public) and any(x['errors'] for x in public)
    evaluable = all(row['valid'] for row in rows)
    return dict(status='graded' if evaluable else 'execution_or_shape_failure', protected_passed=suite,
                eligible=eligible, rows=rows, whole_correct=(suite and all(r['passed'] for r in rows)) if evaluable else None)


def details(grade):
    return [dict(probe=r['id'], inputs=r['inputs'], field=f, observed=r['observed'][f], expected=r['expected'][f])
            for r in grade['rows'] if r['group']=='public' for f in r['errors']][:2]


def compare_checks(initial, final):
    if final.get('whole_correct') is None:
        return None
    checks = {r['id']:r for r in final['rows']}
    old_passed = [r['id'] for r in initial['rows'] if r['passed']]
    regression = [i for i in old_passed if not checks[i]['passed']]
    if initial['protected_passed'] and not final['protected_passed']:
        regression.append('protected_suite')
    return regression


def run_case(case, model, gateway, sink):
    from studies.failed_proposal_feedback.provider.policy import slot_id, MODELS
    from studies.failed_proposal_feedback.provider.gateway import GatewayStop
    scope, name = case['scope'], case['case_id']
    project = ROOT/'tasks'/case['path']
    workspace = Workspace(project)
    source = workspace.snapshot()

    def attempt(phase, before, feedback=None):
        request = prompt(project, before, phase, feedback)
        slot = slot_id(scope,name,model,phase)
        try:
            raw = gateway.call(model, slot, 1, request)
            after, action = apply(raw, before)
        except GatewayStop as exc:
            # If a complete usage record was settled but no usable answer arrived,
            # preserve a missing answer. Any uncertain or unsent operation stops.
            if (exc.record or {}).get('state') != 'invalid_response':
                raise
            raw, after, action = None, None, 'invalid_provider_answer'
        grade = assess(workspace,name,after) if after is not None else dict(status=action,eligible=False,whole_correct=None)
        return dict(phase=phase,slot=slot,input_source_sha256=identity(before),prompt_sha256=identity(request),
                    raw=raw,action=action,files=after,grade=grade)

    state = dict(case_id=name,scope=scope,family=case['family'],model=model,attempts=[])
    first = attempt('initial',source)
    state['attempts'].append(first)
    sink(state)
    if first['grade']['eligible']:
        packet = details(first['grade'])
        gate = dict(public_evidence=packet, input_source_sha256=identity(first['files']))
        gateway.authorize_revisions(model,scope,name,evidence_sha256=identity(packet),
                                    initial_source_sha256=gate['input_source_sha256'])
        state['gate'] = gate
        sink(state)
        # Counterbalance within each case across models, alternate within each model.
        arms = ['masked','feedback']
        if (int(name[-2:]) + MODELS.index(model)) % 2:
            arms.reverse()
        for phase in arms:
            revision = attempt(phase,dict(first['files']),packet if phase=='feedback' else None)
            revision['newly_failed_checks'] = compare_checks(first['grade'],revision['grade'])
            state['attempts'].append(revision)
            sink(state)
    return state
