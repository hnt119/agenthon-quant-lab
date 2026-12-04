"""Additive native transport-contract amendment, version 1.

It changes response encoding and advertised capability descriptions only. Actual
SWE-agent parsing, history, editor and isolated test execution remain upstream.
No provider connection, project source read, or model/case-specific policy here.
"""
from __future__ import annotations
import copy
import json
from pathlib import PurePosixPath

VERSION='official_swe_agent_single_action_v1'
EDITABLE=('finproj/__init__.py','finproj/core.py','finproj/conventions.py','finproj/models.py')
NAMES=('str_replace_editor','run_tests','submit')
MAX_BYTES=24000


class ContractError(ValueError):
    pass


def _paths(editable_paths):
    paths=tuple(editable_paths)
    if len(paths)!=4 or not all(isinstance(p,str) for p in paths) or len(set(paths))!=4:
        raise ContractError('Exactly four distinct editable source paths are required')
    for path in paths:
        if not isinstance(path,str):
            raise ContractError('Editable paths must be strings')
        pure=PurePosixPath(path)
        if (pure.is_absolute() or str(pure)!=path or '..' in pure.parts
            or '\\' in path or any(c in path for c in '\x00\r\n') or pure.suffix!='.py'):
            raise ContractError('Editable paths must be canonical relative Python files')
    return ['/workspace/'+p for p in paths]


def response_format():
    """Return the Responses `text.format` value; not a whole request envelope."""
    return {'type':'json_schema','name':'native_single_action_v1','strict':True,
            'schema':{'type':'object','properties':{
                'name':{'type':'string','enum':list(NAMES)},
                'arguments':{'type':'string','description':'JSON-encoded arguments object for exactly one action; no arrays of calls.'}},
                'required':['name','arguments'],'additionalProperties':False}}


def restricted_tools(native_tools, editable_paths=EDITABLE):
    """Derive accurate presentation schemas without modifying native input.

    This schema is presented in the prompt. Provider-side strict output encoding
    is the separate, two-field schema returned by response_format().
    """
    paths=_paths(editable_paths)
    if not isinstance(native_tools,list):
        raise ContractError('Native tools must be a list')
    original={}
    for tool in native_tools:
        if not isinstance(tool,dict) or tool.get('type')!='function' or not isinstance(tool.get('function'),dict):
            raise ContractError('Expected native function schemas')
        name=tool['function'].get('name')
        if name in original or name not in NAMES:
            raise ContractError('Unexpected or duplicate native capability')
        original[name]=tool
    if set(original)!=set(NAMES):
        raise ContractError('Missing required native capability')
    path_schema={'type':'string','enum':paths,'description':'One exact editable FILE path. Directory paths are unavailable.'}
    view={'type':'object','properties':{
        'command':{'type':'string','enum':['view']},'path':copy.deepcopy(path_schema),
        'view_range':{'type':'array','items':{'type':'integer'},'minItems':2,'maxItems':2,
                      'description':'Optional [first_line,last_line], one-based. last_line=-1 means end of file.'}},
        'required':['command','path'],'additionalProperties':False}
    replace={'type':'object','properties':{
        'command':{'type':'string','enum':['str_replace']},'path':copy.deepcopy(path_schema),
        'old_str':{'type':'string','minLength':1,'description':'Nonempty exact text occurring once in this file.'},
        'new_str':{'type':'string','description':'Replacement text; empty string deletes old_str.'}},
        'required':['command','path','old_str','new_str'],'additionalProperties':False}
    descriptions={
        'str_replace_editor':'View one listed editable file or replace one unique exact string in that file. Only view and str_replace are supported. No directory listing, creation, insertion, undo, shell, network or arbitrary tests. Submit exactly ONE action in this response.',
        'run_tests':'Run the fixed public financial unit tests. Arguments must be the empty JSON object {}. This is one action: do not combine it with an edit.',
        'submit':'Submit the current source files and stop. Arguments must be the empty JSON object {}. This is one action.'}
    output=[]
    for name in NAMES:
        result=copy.deepcopy(original[name])
        result['function']={'name':name,'description':descriptions[name],
            'parameters':{'oneOf':[view,replace]} if name=='str_replace_editor' else
                         {'type':'object','properties':{},'required':[],'additionalProperties':False}}
        output.append(result)
    return output


def native_prompt(messages, native_tools, editable_paths=EDITABLE):
    if not isinstance(messages,list):
        raise ContractError('Native messages must be a list')
    value={'mode':VERSION,
           'instruction':'Return exactly ONE action using the strict response format: {"name": "str_replace_editor" | "run_tests" | "submit", "arguments": "a JSON-encoded object"}. arguments is a STRING containing JSON, never an object or a list. Do not emit tool_calls, multiple actions, prose or markdown. Use only the restricted capabilities and exact file paths listed below. A test requires a separate later response from an edit.',
           'response_format':response_format(),
           'editable_files':_paths(editable_paths),
           'messages':copy.deepcopy(messages),
           'tools':restricted_tools(native_tools,editable_paths)}
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False)


def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ContractError('Duplicate JSON key')
        result[key]=value
    return result


def _json(text):
    try:
        return json.loads(text,object_pairs_hook=_unique,
                          parse_constant=lambda value: (_ for _ in ()).throw(ContractError('Nonfinite JSON constant')))
    except (json.JSONDecodeError,TypeError,RecursionError) as exc:
        raise ContractError('Invalid JSON action encoding') from exc


def decode_native(text, *, turn, editable_paths=EDITABLE):
    """Validate a single strict action, then translate to official parser input.

    Decoding never executes an action and never retries. Model-selected call IDs
    are unavailable; one deterministic local ID is derived from this turn.
    """
    if type(turn) is not int or not 1<=turn<=6:
        raise ContractError('Turn must be an integer from one to six')
    if not isinstance(text,str) or len(text.encode())>MAX_BYTES:
        raise ContractError('Action text exceeds contract bound')
    outer=_json(text)
    if not isinstance(outer,dict) or set(outer)!={'name','arguments'}:
        raise ContractError('Expected exactly name and arguments for one action')
    name,encoded=outer['name'],outer['arguments']
    if not isinstance(name,str) or name not in NAMES or not isinstance(encoded,str):
        raise ContractError('Invalid action name or non-string arguments')
    arguments=_json(encoded)
    if not isinstance(arguments,dict):
        raise ContractError('Arguments must encode one JSON object')
    if name in {'run_tests','submit'}:
        if arguments:
            raise ContractError('This action accepts only empty arguments')
    else:
        operation=arguments.get('command')
        if operation=='view':
            if set(arguments) not in ({'command','path'},{'command','path','view_range'}):
                raise ContractError('Invalid view argument keys')
            if 'view_range' in arguments:
                window=arguments['view_range']
                if (not isinstance(window,list) or len(window)!=2 or any(type(n) is not int for n in window)
                    or window[0]<1 or (window[1]!=-1 and window[1]<window[0])):
                    raise ContractError('Invalid one-based view range')
        elif operation=='str_replace':
            if set(arguments)!={'command','path','old_str','new_str'}:
                raise ContractError('Invalid replacement argument keys')
            if (not isinstance(arguments['old_str'],str) or not arguments['old_str']
                or not isinstance(arguments['new_str'],str)):
                raise ContractError('Replacement requires nonempty old_str and string new_str')
        else:
            raise ContractError('Only file view and exact-string replacement are supported')
        if arguments.get('path') not in _paths(editable_paths):
            raise ContractError('Path must match one listed editable file exactly')
    return {'message':'','tool_calls':[{'id':f'call_native_contract_{turn:06d}',
        'type':'function','function':{'name':name,'arguments':json.dumps(arguments,ensure_ascii=False,allow_nan=False)}}]}
