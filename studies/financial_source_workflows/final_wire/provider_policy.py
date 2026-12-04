"""Final registered syntax-only policy; historical versions stay independently readable."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from amendment.native_contract import response_format as native_response_format
from final_wire.action_contract import response_format as action_response_format

HISTORICAL_SOURCE_COMMIT = '83facca59e8ea47926867e4aed8ac6e11c07db8b'
FINAL_SCHEMA = 'engineering-final-action-schema/v1'
CLOSED_V2_NANOUSD = 46_437_125
FINAL_PRIOR_NANOUSD = 1_141_977_900
FINAL_NEW_CAP_NANOUSD = 18_402_879_725
CLOSURE_SHA256 = '8527c7572bf1dbe7ee5f896d558fa018d0ea7f006cfca530194b3c79b2271117'
TARIFF_SHA256 = 'c92d54416be4a2a7a3ab7396ca4a93c7445ee0dd10c4001d205f21920a5ef31b'
TARIFF_KEYS = ('ordinary_input_nanousd_per_token', 'cached_input_nanousd_per_token',
    'short_cache_write_nanousd_per_token', 'long_cache_write_nanousd_per_token',
    'output_nanousd_per_token', 'input_count_nanousd_per_request')
EXPECTED_TARIFFS = {'gpt-6-luna': dict(zip(TARIFF_KEYS,(100,10,125,250,500,0))),
                   'gpt-6.2-sol': dict(zip(TARIFF_KEYS,(2000,100,2500,5000,10000,0)))}
# Exact registered 96 scored +8 new development slots. No prompt/caller-method inference.
REGISTERED_SLOTS = (
    ('gpt-6-luna', '05127e1dd7c02d53bc35', 'direct'),
    ('gpt-6-luna', '0599eaf0ab828c598719', 'self_debugging'),
    ('gpt-6-luna', '05d420eb06a600299696', 'swe_agent_official'),
    ('gpt-6-luna', '07b1d45ab9bc2a8c4881', 'react'),
    ('gpt-6-luna', '08a648cc01481fd2818d', 'swe_agent_official'),
    ('gpt-6-luna', '13870ebab84c015c4f1c', 'direct'),
    ('gpt-6-luna', '14c0eaadcc3631ee8cb7', 'swe_agent_official'),
    ('gpt-6-luna', '159114e81d5f1306b3b8', 'swe_agent_official'),
    ('gpt-6-luna', '19d464b718c84e15dfb2', 'self_debugging'),
    ('gpt-6-luna', '1a581d7caae9d0ee6b33', 'swe_agent_official'),
    ('gpt-6-luna', '1ccdcd806a4ad046dc31', 'swe_agent_official'),
    ('gpt-6-luna', '230bb77b070a740d741f', 'self_debugging'),
    ('gpt-6-luna', '263325f57d886e073fcd', 'direct'),
    ('gpt-6-luna', '2c27ad7254eac209ab6c', 'direct'),
    ('gpt-6-luna', '41af3244af43fc417df3', 'direct'),
    ('gpt-6-luna', '5082dccb4dc6c72f0562', 'direct'),
    ('gpt-6-luna', '53e91be145a3a15dcee8', 'direct'),
    ('gpt-6-luna', '557d5fcf840ab9940ea8', 'self_debugging'),
    ('gpt-6-luna', '56bac95992b8cec40981', 'react'),
    ('gpt-6-luna', '574cbeebf7ae021c2919', 'self_debugging'),
    ('gpt-6-luna', '67e0dbe24f72b03468ca', 'self_debugging'),
    ('gpt-6-luna', '703df9a60bc7f060eb27', 'direct'),
    ('gpt-6-luna', '7280f3102bdca7777e9e', 'swe_agent_official'),
    ('gpt-6-luna', '72f23d253aaf744d2896', 'swe_agent_official'),
    ('gpt-6-luna', '744bd3962b0840144acb', 'react'),
    ('gpt-6-luna', '778342173d08c30fdf84', 'direct'),
    ('gpt-6-luna', '83f5c5f52175c02d3fff', 'react'),
    ('gpt-6-luna', '871e3ebd05ff77eee9d1', 'self_debugging'),
    ('gpt-6-luna', '8fccf62bb47a8dfd3352', 'react'),
    ('gpt-6-luna', '905dfda240174a2eeb6a', 'direct'),
    ('gpt-6-luna', '9149c49cedd195ac9e8f', 'swe_agent_official'),
    ('gpt-6-luna', '957e813ce398bb31e221', 'self_debugging'),
    ('gpt-6-luna', '991eda3d8b9791410c8d', 'self_debugging'),
    ('gpt-6-luna', '9ad83b7b0a32d5aaf73f', 'react'),
    ('gpt-6-luna', '9b5fb0a2475f9bfe0af3', 'direct'),
    ('gpt-6-luna', '9d843980d5bc32e417ca', 'react'),
    ('gpt-6-luna', '9daffe737e86e88d5649', 'swe_agent_official'),
    ('gpt-6-luna', 'af65796e7fec3347e82d', 'react'),
    ('gpt-6-luna', 'afd0395922c538785ee5', 'react'),
    ('gpt-6-luna', 'b0cf67fb5762f998da8e', 'react'),
    ('gpt-6-luna', 'b4d770d80611f054670c', 'react'),
    ('gpt-6-luna', 'bd8939476f839293e651', 'react'),
    ('gpt-6-luna', 'bef89a15a032fa53c7f7', 'self_debugging'),
    ('gpt-6-luna', 'c0095a37b8323b2788d3', 'self_debugging'),
    ('gpt-6-luna', 'cf81840e80961b2a30dc', 'react'),
    ('gpt-6-luna', 'd139cfe6896afc9f6986', 'direct'),
    ('gpt-6-luna', 'd3925049c4b6223c819c', 'self_debugging'),
    ('gpt-6-luna', 'd80bb0b00ee6a5314bee', 'swe_agent_official'),
    ('gpt-6-luna', 'df015aee2f3a8a88fd1d', 'swe_agent_official'),
    ('gpt-6-luna', 'e7d74828442d5af4c3a6', 'swe_agent_official'),
    ('gpt-6-luna', 'fa7020734c1c9dabd2bc', 'self_debugging'),
    ('gpt-6-luna', 'fdc056be486f1ac060fc', 'direct'),
    ('gpt-6.2-sol', '02d7f8a5e23a25024aa8', 'react'),
    ('gpt-6.2-sol', '0a5dca961061d4dce508', 'react'),
    ('gpt-6.2-sol', '0d2122d86d30bae3774c', 'self_debugging'),
    ('gpt-6.2-sol', '0ff9ed1da771db06b687', 'swe_agent_official'),
    ('gpt-6.2-sol', '12670c7b926667379af4', 'react'),
    ('gpt-6.2-sol', '1ede3d44048809d9bedb', 'direct'),
    ('gpt-6.2-sol', '2400a5a0588c224576ba', 'direct'),
    ('gpt-6.2-sol', '25cb0ff4263cb345a8da', 'swe_agent_official'),
    ('gpt-6.2-sol', '363443993b6b2076e93b', 'direct'),
    ('gpt-6.2-sol', '3ceee386318525b046e8', 'react'),
    ('gpt-6.2-sol', '3fb5108a816a22071490', 'direct'),
    ('gpt-6.2-sol', '46d76bc243b41e274695', 'direct'),
    ('gpt-6.2-sol', '482bb3411ef69612abf0', 'swe_agent_official'),
    ('gpt-6.2-sol', '4ffa16c3388b5d007a0b', 'react'),
    ('gpt-6.2-sol', '5093fbf861f8f5178078', 'swe_agent_official'),
    ('gpt-6.2-sol', '5637c4341519cad8d242', 'direct'),
    ('gpt-6.2-sol', '5908b62ca5c5ba854b48', 'react'),
    ('gpt-6.2-sol', '5f3854392300e7e819ae', 'react'),
    ('gpt-6.2-sol', '61150a4a57ee18055b89', 'self_debugging'),
    ('gpt-6.2-sol', '6496753d43734066ebf6', 'swe_agent_official'),
    ('gpt-6.2-sol', '6821ade5354cb3e2d98d', 'self_debugging'),
    ('gpt-6.2-sol', '6b1871b63ff6a40223c1', 'react'),
    ('gpt-6.2-sol', '702992b5aee726ef66c6', 'self_debugging'),
    ('gpt-6.2-sol', '76af0988d7fa71ce6a48', 'direct'),
    ('gpt-6.2-sol', '77107bed03b6729c1a9d', 'react'),
    ('gpt-6.2-sol', '7e7ec4bb4853a9d7c057', 'self_debugging'),
    ('gpt-6.2-sol', '7ff4082e1bb4e96b9219', 'react'),
    ('gpt-6.2-sol', '8042dd8dfcd463a4c441', 'self_debugging'),
    ('gpt-6.2-sol', '87ecc3a8fda83794c7c3', 'swe_agent_official'),
    ('gpt-6.2-sol', '8a77d7d3caefc4f73683', 'direct'),
    ('gpt-6.2-sol', '8dd3370f1dea185b84e0', 'direct'),
    ('gpt-6.2-sol', '91eea1d289ca9c79b052', 'self_debugging'),
    ('gpt-6.2-sol', '92efc2d2516339a17cc6', 'swe_agent_official'),
    ('gpt-6.2-sol', '9f117d0c39734403c67b', 'direct'),
    ('gpt-6.2-sol', 'a5f31e55b91f8c6da7bc', 'self_debugging'),
    ('gpt-6.2-sol', 'a86c615ce0c6a17151d9', 'swe_agent_official'),
    ('gpt-6.2-sol', 'a8894ae41d5e356fe9df', 'react'),
    ('gpt-6.2-sol', 'abba4124f6e5e301b1b0', 'direct'),
    ('gpt-6.2-sol', 'ac17cc8a6d710a0824b2', 'direct'),
    ('gpt-6.2-sol', 'afe5b175a642f38dcff4', 'react'),
    ('gpt-6.2-sol', 'b236ef8e031efe416aa5', 'swe_agent_official'),
    ('gpt-6.2-sol', 'b39f416a20b45050ad57', 'self_debugging'),
    ('gpt-6.2-sol', 'b3e17f2762762b37d838', 'swe_agent_official'),
    ('gpt-6.2-sol', 'c39275873c67233d9854', 'swe_agent_official'),
    ('gpt-6.2-sol', 'c608b1ee4b29be432223', 'swe_agent_official'),
    ('gpt-6.2-sol', 'cb27db159cb2e9fea4a0', 'react'),
    ('gpt-6.2-sol', 'cf4623f94613ad2a5436', 'self_debugging'),
    ('gpt-6.2-sol', 'd483f1fdc03ea893f460', 'self_debugging'),
    ('gpt-6.2-sol', 'd69f604fc6ab817e57a8', 'swe_agent_official'),
    ('gpt-6.2-sol', 'dd30722eaa1869aa116d', 'direct'),
    ('gpt-6.2-sol', 'ed78bd9d7eb93e93ac22', 'self_debugging'),
    ('gpt-6.2-sol', 'f0c5b33d789ddbed1541', 'self_debugging'),
)
METHOD_BY_SLOT = {(model,assignment):method for model,assignment,method in REGISTERED_SLOTS}


def response_format(model, assignment):
    method = METHOD_BY_SLOT.get((model,assignment))
    if method is None:
        raise ValueError('unregistered_final_slot')
    return deepcopy(native_response_format() if method=='swe_agent_official'
                    else action_response_format(method))


def identity():
    canonical=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode()
    return dict(historical_source_commit=HISTORICAL_SOURCE_COMMIT,
        policy_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        native_contract_sha256=hashlib.sha256(Path(native_response_format.__code__.co_filename).read_bytes()).hexdigest(),
        action_contract_sha256=hashlib.sha256(Path(action_response_format.__code__.co_filename).read_bytes()).hexdigest(),
        registered_slots_sha256=hashlib.sha256(canonical(REGISTERED_SLOTS)).hexdigest(),
        closure_sha256=CLOSURE_SHA256,tariff_sha256=TARIFF_SHA256,
        closed_v2_nanousd=CLOSED_V2_NANOUSD)


def verify_closure(root, *, mode='live', receipt=None):
    parts=Path(root).expanduser().resolve().parts
    if any(p in parts for p in ('financial-source-workflows-v1','financial-source-workflows-v2')):
        raise ValueError('old_vault_forbidden')
    if mode=='live' and 'financial-source-workflows-v3' not in parts:
        raise ValueError('separate_financial_source_workflows_v3_ledger_required')
    path=Path(receipt) if receipt else Path(__file__).resolve().parents[1]/'operations'/'invoice-smoke'/'billing.json'
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CLOSURE_SHA256:
        raise ValueError('v2_closure_digest')
    audit=json.loads(raw)
    totals=audit['totals']
    if not (audit.get('passed') is True and audit.get('read_only') is True
        and totals['calls_reserved']==18 and totals['generation_dispatched']==18
        and totals['raw_usage_recomputed']==18 and totals['settled_nanousd']==CLOSED_V2_NANOUSD
        and totals['held_nanousd']==0 and totals['prior_nanousd']==1_095_540_775
        and totals['total_exposure_nanousd']==FINAL_PRIOR_NANOUSD):
        raise ValueError('v2_closure_accounting')


def verify_current_tariffs(at, config_map, *, receipt=None):
    path=Path(receipt) if receipt else Path(__file__).resolve().parents[3]/'experiments'/'matched-financial-repair-v2'/'tariff.json'
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=TARIFF_SHA256:
        raise ValueError('published_tariff_digest')
    tariff=json.loads(raw)
    expires=datetime.fromisoformat(tariff['expires_utc'].replace('Z','+00:00'))
    if at.utcoffset() is None or at.utcoffset().total_seconds()!=0:
        raise ValueError('utc_tariff_check_required')
    if not (tariff['verified_on'] <= at.date().isoformat() and at<expires
            and tariff['currency']=='USD' and tariff['model_tariffs']==EXPECTED_TARIFFS):
        raise ValueError('published_tariff_date_or_price')
    if set(config_map)!=set(EXPECTED_TARIFFS) or any(
        config_map[m]['prices']!=EXPECTED_TARIFFS[m] for m in EXPECTED_TARIFFS):
        raise ValueError('config_tariff_mismatch')
