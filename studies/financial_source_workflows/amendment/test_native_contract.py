"""Offline contract tests using neutral synthetic source and paired mock encoding.
No scored/real smoke response is used to choose edits or policy; no dispatch.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

from amendment.native_contract import (ContractError, EDITABLE, VERSION, decode_native,
    native_prompt, response_format, restricted_tools)


def mock_native_schemas():
    return [{'type':'function','function':{'name':name,'description':'Original schema retained externally.',
             'parameters':{'type':'object','properties':{}}}}
            for name in ['str_replace_editor','run_tests','submit']]


def encode(name,arguments):
    return json.dumps({'name':name,'arguments':json.dumps(arguments)})


class ContractTests(unittest.TestCase):
    def test_strict_responses_format(self):
        fmt=response_format()
        self.assertEqual((fmt['type'],fmt['strict']),('json_schema',True))
        self.assertEqual(fmt['schema']['required'],['name','arguments'])
        self.assertFalse(fmt['schema']['additionalProperties'])
        self.assertEqual(fmt['schema']['properties']['name']['enum'],['str_replace_editor','run_tests','submit'])
        self.assertEqual(fmt['schema']['properties']['arguments']['type'],'string')
        changed=response_format(); changed['schema']['properties']['name']['enum'].append('other')
        self.assertNotIn('other',response_format()['schema']['properties']['name']['enum'])

    def test_presentation_copies_native_inputs_and_lists_exact_files(self):
        schemas=mock_native_schemas(); messages=[{'role':'user','content':'Neutral synthetic file-edit exercise.'}]
        originals=copy.deepcopy((schemas,messages))
        prompt=json.loads(native_prompt(messages,schemas))
        self.assertEqual(prompt['mode'],VERSION)
        self.assertEqual(prompt['messages'],messages)
        self.assertEqual((schemas,messages),originals)
        self.assertEqual(prompt['editable_files'],['/workspace/'+p for p in EDITABLE])
        editor=prompt['tools'][0]['function']
        branches=editor['parameters']['oneOf']
        self.assertEqual([b['properties']['command']['enum'] for b in branches],[['view'],['str_replace']])
        self.assertTrue(all(b['properties']['path']['enum']==prompt['editable_files'] for b in branches))
        self.assertTrue(all(not b['additionalProperties'] for b in branches))
        self.assertEqual(branches[1]['required'],['command','path','old_str','new_str'])
        self.assertEqual(prompt['response_format'],response_format())

    def test_one_action_translation_and_deterministic_id(self):
        text=encode('str_replace_editor',{'command':'str_replace','path':'/workspace/finproj/core.py',
                                         'old_str':'value = 10','new_str':'value = 11'})
        result=decode_native(text,turn=3)
        self.assertEqual(len(result['tool_calls']),1)
        self.assertEqual(result['tool_calls'][0]['id'],'call_native_contract_000003')
        self.assertEqual(result,decode_native(text,turn=3))
        self.assertNotEqual(result['tool_calls'][0]['id'],decode_native(text,turn=4)['tool_calls'][0]['id'])
        self.assertEqual(json.loads(result['tool_calls'][0]['function']['arguments'])['new_str'],'value = 11')

    def test_empty_fixed_actions_and_file_view_range(self):
        for turn,name in enumerate(['run_tests','submit'],1):
            out=decode_native(encode(name,{}),turn=turn)
            self.assertEqual(out['tool_calls'][0]['function']['name'],name)
        for end in [10,-1]:
            out=decode_native(encode('str_replace_editor',{'command':'view','path':'/workspace/finproj/models.py','view_range':[1,end]}),turn=1)
            self.assertEqual(len(out['tool_calls']),1)
        out=decode_native(encode('str_replace_editor',{'command':'str_replace','path':'/workspace/finproj/core.py','old_str':'value','new_str':''}),turn=1)
        self.assertEqual(json.loads(out['tool_calls'][0]['function']['arguments'])['new_str'],'')

    def test_outer_object_rejects_multiple_or_nonstring_encoding(self):
        invalid=[json.dumps([{'name':'submit','arguments':'{}'},{'name':'run_tests','arguments':'{}'}]),
                 json.dumps({'name':'submit','arguments':{},'tool_calls':[]}),
                 json.dumps({'name':'submit','arguments':{}}),
                 json.dumps({'name':'submit','arguments':'{}','extra':1}),
                 '{"name":"submit","name":"run_tests","arguments":"{}"}',
                 json.dumps({'name':'submit','arguments':'[]'}),
                 json.dumps({'name':'submit','arguments':'null'}),
                 json.dumps({'name':'bash','arguments':'{}'})]
        for text in invalid:
            with self.subTest(text=text),self.assertRaises(ContractError):
                decode_native(text,turn=1)

    def test_inner_keys_operation_and_path_constraints(self):
        invalid=[('submit',{'extra':1}),('run_tests',{'command':'test'}),
                 ('str_replace_editor',{'command':'create','path':'/workspace/finproj/core.py','file_text':'value = 1'}),
                 ('str_replace_editor',{'command':'view','path':'/workspace/finproj'}),
                 ('str_replace_editor',{'command':'view','path':'/workspace/finproj/core.py','old_str':'value'}),
                 ('str_replace_editor',{'command':'view','path':'/workspace/finproj/core.py','view_range':[True,2]}),
                 ('str_replace_editor',{'command':'view','path':'/workspace/finproj/core.py','view_range':[2,1]}),
                 ('str_replace_editor',{'command':'str_replace','path':'/workspace/finproj/core.py','old_str':'','new_str':'x'}),
                 ('str_replace_editor',{'command':'str_replace','path':'/workspace/finproj/core.py','old_str':'value'}),
                 ('str_replace_editor',{'command':'str_replace','path':'/workspace/finproj/core.py','old_str':'value','new_str':None})]
        for name,arguments in invalid:
            with self.subTest(arguments=arguments),self.assertRaises(ContractError):
                decode_native(encode(name,arguments),turn=1)
        with self.assertRaises(ContractError):
            decode_native('{"name":"submit","arguments":"{\\"x\\":1,\\"x\\":2}"}',turn=1)

    def test_contract_bounds_and_schema_capability_identity(self):
        for turn in [0,7,True,'1']:
            with self.subTest(turn=turn),self.assertRaises(ContractError):
                decode_native(encode('submit',{}),turn=turn)
        with self.assertRaises(ContractError):
            decode_native(' '*24001,turn=1)
        with self.assertRaises(ContractError):
            restricted_tools(mock_native_schemas()[:-1])
        with self.assertRaises(ContractError):
            restricted_tools(mock_native_schemas()+[{'type':'function','function':{'name':'other'}}])

    @unittest.skipUnless(importlib.util.find_spec('sweagent'),'Install the pinned official SWE-agent for actual parser pairing')
    def test_paired_mock_encoding_actual_official_parser(self):
        # Test only a neutral token substitution, not any financial task or result.
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'upstream'))
        from official_bridge import make_agent
        fixture={p:'' for p in EDITABLE}; fixture['finproj/core.py']='value = 10\n'
        agent,_=make_agent(lambda *_:self.fail('No provider callback allowed'),lambda *_:self.fail('No backend execution allowed'),lambda:dict(fixture))
        schemas=agent.tools.config.tools
        original=copy.deepcopy(schemas)
        presentation=restricted_tools(schemas)
        self.assertEqual(schemas,original)
        self.assertEqual(len(presentation),3)
        for name,arguments in [('str_replace_editor',{'command':'view','path':'/workspace/finproj/core.py'}),
                              ('str_replace_editor',{'command':'str_replace','path':'/workspace/finproj/core.py','old_str':'value = 10','new_str':'value = 11'}),
                              ('run_tests',{}),('submit',{})]:
            old={'message':'','tool_calls':[{'id':'mock_original','type':'function','function':{'name':name,'arguments':json.dumps(arguments)}}]}
            new=decode_native(encode(name,arguments),turn=1)
            self.assertEqual(agent.tools.parse_actions(old),agent.tools.parse_actions(new))

if __name__=='__main__':
    unittest.main()
