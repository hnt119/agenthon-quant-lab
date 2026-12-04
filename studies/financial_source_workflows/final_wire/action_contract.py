"""Final additive typed wire contract for existing non-native actions.

Only response framing changes. No source execution, provider dispatch, retries,
repair menu, case-specific behavior or edits to the original methods occur here.
Callers retain original raw provider text in private receipts before decoding.
"""
from __future__ import annotations
import copy
import json

METHODS=('direct','react','self_debugging')
EDITABLE=('finproj/__init__.py','finproj/core.py','finproj/conventions.py','finproj/models.py')
INVALID_TEXT='{"action":"invalid_wire_response"}'
MAX_TEXT_CHARS=24000

class ContractError(ValueError):
    pass


def _actions(method):
    if method not in METHODS:
        raise ContractError('Unsupported non-native method')
    return ('keep','patch','replace','inspect','test','finish') if method=='react' else ('keep','patch','replace')


def _object(properties):
    return {'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}


def response_format(method):
    """Responses text.format value; native SWE-agent is intentionally excluded."""
    allowed=_actions(method)
    path={'type':'string','enum':list(EDITABLE)}
    branches=[]
    for action in allowed:
        fields={'action':{'type':'string','enum':[action]}}
        if action=='patch':
            fields['edits']={'type':'array','minItems':1,'items':_object({
                'path':copy.deepcopy(path),'old':{'type':'string','minLength':1},'new':{'type':'string'}})}
        elif action=='replace':
            fields['files']={'type':'array','minItems':1,'maxItems':4,'items':_object({
                'path':copy.deepcopy(path),'source':{'type':'string'}})}
        elif action=='inspect':
            fields['path']=copy.deepcopy(path)
        branches.append(_object(fields))
    schema=_object({'step':{'anyOf':branches}})
    return {'type':'json_schema','name':'financial_single_action_v1_'+method,'strict':True,'schema':schema}


def _keys(value, keys):
    if not isinstance(value,dict) or set(value)!=set(keys):
        raise ContractError('Missing or extra action fields')


def _path(value):
    if not isinstance(value,str) or value not in EDITABLE:
        raise ContractError('Only the four named source paths are allowed')


def _validate_step(step,method):
    if not isinstance(step,dict) or not isinstance(step.get('action'),str):
        raise ContractError('Expected a typed action object')
    action=step['action']
    if action not in _actions(method):
        raise ContractError('Action is not available in this method')
    if action in {'keep','test','finish'}:
        _keys(step,{'action'})
    elif action=='inspect':
        _keys(step,{'action','path'}); _path(step['path'])
    elif action=='patch':
        _keys(step,{'action','edits'})
        if not isinstance(step['edits'],list) or not step['edits']:
            raise ContractError('Patch requires a nonempty edits array')
        for edit in step['edits']:
            _keys(edit,{'path','old','new'}); _path(edit['path'])
            if not isinstance(edit['old'],str) or not edit['old'] or not isinstance(edit['new'],str):
                raise ContractError('Patch requires nonempty old text and string replacement')
        # Ordered edits may address the same file more than once, as in v1.
    else:
        _keys(step,{'action','files'})
        if not isinstance(step['files'],list) or not 1<=len(step['files'])<=4:
            raise ContractError('Replace requires one to four file objects')
        seen=set()
        for item in step['files']:
            _keys(item,{'path','source'}); _path(item['path'])
            if item['path'] in seen or not isinstance(item['source'],str):
                raise ContractError('Duplicate replacement path or non-string source')
            seen.add(item['path'])


def encode_action(old_action, method):
    """Encode an existing action into a typed mock wire object; no JSON strings."""
    _actions(method)
    if not isinstance(old_action,dict):
        raise ContractError('Expected an existing action object')
    action=copy.deepcopy(old_action)
    if action.get('action')=='replace':
        _keys(action,{'action','files'})
        mapping=action['files']
        if not isinstance(mapping,dict) or not mapping:
            raise ContractError('Existing replace requires nonempty file mapping')
        action['files']=[{'path':path,'source':source} for path,source in mapping.items()]
    _validate_step(action,method)
    return {'step':action}


def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ContractError('Duplicate JSON key')
        result[key]=value
    return result


def _nonfinite(_value):
    raise ContractError('Nonfinite JSON constant')


def decode_text(raw,method):
    """Return canonical old-action text or INVALID_TEXT, never salvage/retry.

    The input string is never modified. Raw provider receipts remain the caller's
    responsibility; this function has no filesystem access or dispatch capability.
    Existing method validation records the explicit sentinel as an invalid action.
    """
    _actions(method)  # Unknown method is configuration failure, not model syntax.
    if not isinstance(raw,str) or len(raw)>MAX_TEXT_CHARS:
        return INVALID_TEXT
    try:
        root=json.loads(raw,object_pairs_hook=_unique,parse_constant=_nonfinite)
        _keys(root,{'step'})
        step=root['step']
        _validate_step(step,method)
        if step['action']=='replace':
            step={'action':'replace','files':{item['path']:item['source'] for item in step['files']}}
        return json.dumps(step,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
    except (ValueError,TypeError,RecursionError,OverflowError):
        return INVALID_TEXT


def is_invalid(text):
    return text==INVALID_TEXT


def _legacy_prefix(method):
    _actions(method)
    policy=('Allowed actions: replace, patch, keep.' if method!='react' else
            'Allowed actions: replace, patch, keep, inspect, test, finish.')
    return (
        'Return exactly one JSON object, without markdown. '+policy+'\n'
        'replace: {"action":"replace","files":{"existing.py":"entire source"}}. '
        'patch: {"action":"patch","edits":[{"path":"existing.py","old":"unique exact text","new":"replacement"}]}. '
        'keep: {"action":"keep"} preserves every current file. '
        'inspect: {"action":"inspect","path":"existing.py"}. '
        'test: {"action":"test"} runs only the fixed financial test bundle. '
        'finish: {"action":"finish"}. No commands, shell, network, arbitrary test code, '
        'new paths or other tools. Originally correct programs should be kept. '
        'Edits may span multiple named files. No predefined edit menu.\n')


def prompt_for_wire(prompt,method):
    """Replace exactly the known v1 I/O prefix; preserve task/source/feedback raw.

    The original prefix is recognized literally rather than searching inside task
    text or reconstructing source/feedback. Unexpected callers fail closed.
    """
    allowed=_actions(method)
    old=_legacy_prefix(method)
    marker='\nTask:\n'
    if not isinstance(prompt,str) or not prompt.startswith(old+marker):
        raise ContractError('Unexpected frozen prompt prefix')
    framing=(
        'Return exactly one typed JSON object matching the supplied strict schema, without markdown. '
        'The root has exactly one property, step, containing one action object. '
        'Allowed actions: '+', '.join(allowed)+'.\n'
        'keep: {"step":{"action":"keep"}} preserves every current file. '
        'patch: {"step":{"action":"patch","edits":[{"path":"finproj/core.py","old":"unique exact text","new":"replacement"}]}}. '
        'replace: {"step":{"action":"replace","files":[{"path":"finproj/core.py","source":"entire source"}]}}. '
        'Files and edits are typed arrays of objects, never JSON encoded inside strings. '
        'Exact editable paths: '+', '.join(EDITABLE)+'. '
        'Replacement paths must be distinct. Patch edits are applied in their given order, and old text must occur exactly once at that step. ')
    if method=='react':
        framing+=('inspect: {"step":{"action":"inspect","path":"finproj/core.py"}}. '
                  'test: {"step":{"action":"test"}} runs only the fixed financial test bundle. '
                  'finish: {"step":{"action":"finish"}}. ')
    framing+=('No commands, shell, network, arbitrary test code, new paths or other tools. '
              'Originally correct programs should be kept. Edits may span multiple named files. No predefined edit menu.\n')
    return framing+prompt[len(old):]
