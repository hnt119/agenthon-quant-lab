"""Immutable slot identities and allocation for the paired failed-proposal study."""
import hashlib

STUDY_ID='failed-proposal-feedback-v1'
MODELS=('gpt-6-luna','gpt-6.2-sol')
PHASES=('initial','masked','feedback')
CASES={'development':('dev01','dev02'),'scored':tuple('p%02d'%i for i in range(1,13))}
MAX_INPUT=6656
MAX_OUTPUT=2304
MAX_COUNTS=MAX_GENERATIONS=84
MAX_GENERATIONS_PER_MODEL=42
MAX_DURATION_SECONDS=4*60*60
CUMULATIVE_CAP_NANOUSD=20_000_000_000
PRIOR_EXPOSURE_NANOUSD=1_717_042_900
PRIOR_HISTORICAL_HOLD_NANOUSD=20_669_950
AVAILABLE_NANOUSD=CUMULATIVE_CAP_NANOUSD-PRIOR_EXPOSURE_NANOUSD
MAX_RESOURCE_RESERVATION_NANOUSD=2_483_712_000
FROZEN_TRANSPORT_SHA256='387b805acf508b57318900200417c91694791305dd3170b76b84fd449dd7d8d0'
CONTRACT_SHA256='db11d54dedc57160d41cb7da9c777e7749001d6ed94e14ef24a88b164d0599bc'
PRIOR_BILLING_SHA256='f3c10a0c7e48d434f9da50d628a7e4c7bcad3653a29e1f54c2ccc3a7ce6b74f9'
PRIOR_CLOSURE_SHA256='a8ee5e663330da738b8e2b150de420755067bc8ccec3da8b1d51950e014f3d9c'


def slot_id(scope,case_id,model,phase):
    if scope not in CASES or case_id not in CASES[scope] or model not in MODELS or phase not in PHASES:
        raise ValueError('unregistered_slot_components')
    return hashlib.sha256('|'.join((STUDY_ID,scope,case_id,model,phase)).encode()).hexdigest()[:20]


SLOTS={(model,slot_id(scope,case_id,model,phase)):(scope,case_id,phase)
       for scope,cases in CASES.items() for case_id in cases for model in MODELS for phase in PHASES}
assert len(SLOTS)==84
TARIFF_SHA256='c92d54416be4a2a7a3ab7396ca4a93c7445ee0dd10c4001d205f21920a5ef31b'
TARIFF_VERIFIED_ON='2026-12-03'
TARIFF_EXPIRES_UTC='2026-12-09T23:59:59+00:00'
