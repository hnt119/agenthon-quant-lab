"""Neutral, offline syntax-contract checks; no provider or candidate execution."""
import copy
import json
import unittest
from jsonschema import Draft202012Validator, ValidationError
from final_wire.action_contract import (ContractError,EDITABLE,INVALID_TEXT,METHODS,MAX_TEXT_CHARS,
    decode_text,encode_action,is_invalid,prompt_for_wire,response_format)


def variants(method):
    out=[{'action':'keep'},
         {'action':'patch','edits':[{'path':EDITABLE[1],'old':'value = 10','new':'value = 11'}]},
         {'action':'patch','edits':[{'path':EDITABLE[1],'old':'value = 10','new':'value = 11'},
                                  {'path':EDITABLE[2],'old':'flag = 0','new':'flag = 1'}]},
         {'action':'replace','files':{EDITABLE[1]:'value = 11\n'}},
         {'action':'replace','files':{EDITABLE[1]:'value = 11\n',EDITABLE[2]:'flag = 1\n'}},
         {'action':'replace','files':{path:'' for path in EDITABLE}},
         {'action':'patch','edits':[{'path':EDITABLE[1],'old':'value','new':''}]}]
    if method=='react':
        out += [{'action':'inspect','path':path} for path in EDITABLE]
        out += [{'action':'test'},{'action':'finish'}]
    return out


class TypedContractTests(unittest.TestCase):
    def test_every_existing_action_round_trips_in_its_method(self):
        for method in METHODS:
            schema=response_format(method)['schema']
            Draft202012Validator.check_schema(schema)
            for action in variants(method):
                original=copy.deepcopy(action)
                with self.subTest(method=method,action=action):
                    wire=encode_action(action,method)
                    Draft202012Validator(schema).validate(wire)
                    restored=decode_text(json.dumps(wire),method)
                    self.assertFalse(is_invalid(restored))
                    self.assertEqual(json.loads(restored),action)
                    self.assertEqual(action,original)
                    self.assertEqual(restored,json.dumps(action,sort_keys=True,separators=(',',':')))

    def test_replace_uses_typed_array_not_json_string_and_paths_are_exact(self):
        wire=encode_action({'action':'replace','files':{EDITABLE[0]:'',EDITABLE[1]:'value = 11'}},'direct')
        self.assertIsInstance(wire['step']['files'],list)
        self.assertTrue(all(set(row)=={'path','source'} for row in wire['step']['files']))
        self.assertEqual(json.loads(decode_text(json.dumps(wire),'direct'))['files'],{EDITABLE[0]:'',EDITABLE[1]:'value = 11'})
        for action in [{'action':'replace','files':{'other.py':'x'}},
                       {'action':'patch','edits':[{'path':'finproj','old':'x','new':'y'}]},
                       {'action':'inspect','path':'/workspace/'+EDITABLE[1]}]:
            with self.subTest(action=action),self.assertRaises(ContractError):
                encode_action(action,'react')

    def test_schema_all_objects_are_closed_and_all_properties_required(self):
        def inspect(node):
            if isinstance(node,dict):
                if node.get('type')=='object':
                    self.assertFalse(node['additionalProperties'])
                    self.assertEqual(set(node['required']),set(node['properties']))
                for item in node.values(): inspect(item)
            elif isinstance(node,list):
                for item in node: inspect(item)
        for method in METHODS:
            fmt=response_format(method)
            self.assertEqual((fmt['type'],fmt['strict']),('json_schema',True))
            self.assertEqual(set(fmt['schema']['properties']),{'step'})
            branches=fmt['schema']['properties']['step']['anyOf']
            expected=['keep','patch','replace']+(['inspect','test','finish'] if method=='react' else [])
            self.assertEqual([x['properties']['action']['enum'][0] for x in branches],expected)
            self.assertTrue(all('index' not in x['properties'] for x in branches))
            inspect(fmt['schema'])
            fmt['schema']['properties']['step']['anyOf'].clear()
            self.assertTrue(response_format(method)['schema']['properties']['step']['anyOf'])

    def test_method_permissions_reject_react_only_actions_elsewhere(self):
        for method in ['direct','self_debugging']:
            schema=response_format(method)['schema']
            for step in [{'action':'inspect','path':EDITABLE[1]},{'action':'test'},{'action':'finish'}]:
                wire={'step':step}
                with self.subTest(method=method,step=step):
                    self.assertEqual(decode_text(json.dumps(wire),method),INVALID_TEXT)
                    with self.assertRaises(ValidationError): Draft202012Validator(schema).validate(wire)
        for method in ['swe_agent_official','unknown']:
            with self.assertRaises(ContractError): response_format(method)
            with self.assertRaises(ContractError): decode_text('{}',method)

    def test_no_salvage_for_extra_brace_missing_or_wrong_types(self):
        invalid=['{"step":{"action":"keep"}}}', '{}','null','[]',
                 '{"action":"keep"}','{"step":null}',
                 '{"step":{"action":"keep","extra":1}}',
                 '{"step":{"action":"patch","edits":[]}}',
                 '{"step":{"action":"replace","files":{}}}',
                 '{"step":{"action":"replace","files":"[]"}}',
                 '{"step":{"action":"patch","edits":[{"path":"finproj/core.py","old":"","new":""}]}}',
                 '{"step":{"action":"patch","edits":[{"path":"finproj/core.py","old":"x","new":null}]}}',
                 '{"step":{"action":"other"}}',
                 'prose {"step":{"action":"keep"}}',
                 '```json\n{"step":{"action":"keep"}}\n```',
                 '{"step":{"action":"keep"},"extra":1}']
        for raw in invalid:
            with self.subTest(raw=raw):
                original=raw
                self.assertEqual(decode_text(raw,'react'),INVALID_TEXT)
                self.assertEqual(raw,original)  # untouched raw remains receipt-ready
        self.assertEqual(decode_text(' '*24001,'direct'),INVALID_TEXT)
        self.assertEqual(decode_text(None,'direct'),INVALID_TEXT)

    def test_duplicate_json_keys_and_replacement_paths_rejected(self):
        duplicate_keys=['{"step":{"action":"keep"},"step":{"action":"keep"}}',
                        '{"step":{"action":"keep","action":"patch"}}',
                        '{"step":{"action":"patch","edits":[{"path":"finproj/core.py","old":"x","old":"y","new":"z"}]}}']
        duplicate_replace={'step':{'action':'replace','files':[
            {'path':EDITABLE[1],'source':'value = 10'}, {'path':EDITABLE[1],'source':'value = 11'}]}}
        for raw in duplicate_keys+[json.dumps(duplicate_replace)]:
            self.assertEqual(decode_text(raw,'direct'),INVALID_TEXT)
        # Preserve v1 sequential multi-edit semantics on one file.
        action={'action':'patch','edits':[{'path':EDITABLE[1],'old':'value = 10','new':'value = 11'},
                                        {'path':EDITABLE[1],'old':'value = 11','new':'value = 12'}]}
        self.assertEqual(json.loads(decode_text(json.dumps(encode_action(action,'direct')),'direct')),action)

    def test_existing_method_consumes_valid_and_invalid_signal_without_retry(self):
        from methods import run_method, Budgets, ToolResult
        files={p:'' for p in EDITABLE}; files[EDITABLE[1]]='value = 10\n'
        class NoExecution:
            def test(self,_files): return ToolResult('neutral mock only',True)
        calls=[]
        def dispatch(_request):
            calls.append(1)
            # Extra brace must never be trimmed to recover a correct-looking edit.
            return decode_text(json.dumps(encode_action({'action':'patch','edits':[
                {'path':EDITABLE[1],'old':'value = 10','new':'value = 11'}]},'direct'))+'}','direct')
        record=run_method('direct',files,dispatch,NoExecution(),Budgets(max_calls=1))
        self.assertEqual(calls,[1])
        self.assertEqual(record.files,files)
        self.assertTrue(record.attempts[0].outcome.startswith('rejected:'))
        self.assertEqual(record.attempts[0].action,'invalid_wire_response')

    def test_valid_typed_actions_preserve_existing_method_behavior(self):
        from methods import run_method, Budgets, ToolResult
        files={p:'' for p in EDITABLE}
        files[EDITABLE[1]]='value = 10\n'; files[EDITABLE[2]]='flag = 0\n'
        class NoExecution:
            def inspect(self,path,current): return current[path]
            def test(self,_files): return ToolResult('neutral mock only',True)
        for method in METHODS:
            for action in variants(method):
                old=run_method(method,files,lambda _r:json.dumps(action),NoExecution(),Budgets(max_calls=1))
                new=run_method(method,files,lambda _r:decode_text(json.dumps(encode_action(action,method)),method),NoExecution(),Budgets(max_calls=1))
                with self.subTest(method=method,action=action):
                    self.assertEqual(old.files,new.files)
                    self.assertEqual(old.stop_reason,new.stop_reason)
                    self.assertEqual([a.outcome for a in old.attempts],[a.outcome for a in new.attempts])

    def test_unicode_replacement_keeps_original_frozen_method_output_budget(self):
        from methods import run_method, Budgets, ToolResult
        files={p:'' for p in EDITABLE}; files[EDITABLE[1]]='value = 10\n'
        # Approximately 4100 Unicode characters: valid source comment and neutral code.
        source='# '+'界'*4100+'\nvalue = 11\n'
        action={'action':'replace','files':{EDITABLE[1]:source}}
        class NoExecution:
            def test(self,_files): return ToolResult('neutral mock only',True)
        for method in METHODS:
            raw=json.dumps(encode_action(action,method),ensure_ascii=False)
            self.assertLess(len(raw),MAX_TEXT_CHARS)
            # This was the defect: ASCII escaping inflated a valid decoded action.
            self.assertGreater(len(json.dumps(action,ensure_ascii=True)),Budgets().max_output_chars)
            original=raw
            decoded=decode_text(raw,method)
            self.assertLess(len(decoded),Budgets().max_output_chars)
            self.assertIn('界',decoded)
            calls=[]
            def dispatch(_request):
                calls.append(1)
                return decoded
            record=run_method(method,files,dispatch,NoExecution(),Budgets(max_calls=1))
            with self.subTest(method=method):
                self.assertEqual(calls,[1])
                self.assertEqual(record.attempts[0].outcome,'proposal_accepted')
                self.assertEqual(record.attempts[0].raw_length,len(decoded))
                self.assertEqual(record.files[EDITABLE[1]],source)
                self.assertEqual(raw,original)

    def test_unicode_fix_retains_raw_character_limit_without_trimming(self):
        from methods import run_method, Budgets
        action={'action':'replace','files':{EDITABLE[1]:'# '+'界'*4100+'\n'}}
        raw=json.dumps(encode_action(action,'direct'),ensure_ascii=False)
        at_limit=raw+' '*(MAX_TEXT_CHARS-len(raw))
        over_limit=at_limit+' '
        self.assertEqual(len(at_limit),MAX_TEXT_CHARS)
        self.assertEqual(json.loads(decode_text(at_limit,'direct')),action)
        self.assertEqual(decode_text(over_limit,'direct'),INVALID_TEXT)
        self.assertEqual(over_limit,at_limit+' ')
        files={p:'' for p in EDITABLE}; files[EDITABLE[1]]='value = 10\n'
        calls=[]
        def dispatch(_request):
            calls.append(1)
            return decode_text(over_limit,'direct')
        record=run_method('direct',files,dispatch,object(),Budgets(max_calls=1))
        self.assertEqual(calls,[1])
        self.assertEqual(record.files,files)
        self.assertEqual(record.attempts[0].action,'invalid_wire_response')
        self.assertTrue(record.attempts[0].outcome.startswith('rejected:'))

    def test_prompt_changes_only_frozen_io_prefix_and_preserves_suffix_verbatim(self):
        from methods import run_method, Budgets, ToolResult
        task='Neutral task text — preserve this.\nTask:\nInner marker with {braces}.'
        files={p:'' for p in EDITABLE}; files[EDITABLE[1]]='value = "{raw}"\n'
        class NoExecution:
            def test(self,_files): return ToolResult('neutral mock only',True)
        for method in METHODS:
            captured=[]
            def dispatch(request):
                captured.append(request.prompt)
                return '{"action":"keep"}'
            run_method(method,files,dispatch,NoExecution(),Budgets(max_calls=1),task=task)
            original=captured[0]+'Neutral previous feedback: {unparsed}\nTask:\nverbatim feedback marker — end'
            marker='\nTask:\n'
            suffix=original[original.index(marker):]
            wire=prompt_for_wire(original,method)
            self.assertTrue(wire.endswith(suffix))
            self.assertEqual(wire[wire.index(marker):],suffix)
            self.assertIn(task,wire)
            self.assertNotIn('"files":{"existing.py"',wire[:wire.index(marker)])
            self.assertNotIn('"action":"patch","edits"',wire[:wire.index(marker)].replace('"step":{"action":"patch","edits"',''))
        with self.assertRaises(ContractError): prompt_for_wire('arbitrary prefix\nTask:\nneutral','direct')

if __name__=='__main__':
    unittest.main()
