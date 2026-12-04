"""Frozen authored-failure registry, model rates and maximum cumulative risk."""
import hashlib

STUDY_ID = 'authored-failure-feedback-v1'
MODEL = 'gpt-6-luna'
MODELS = (MODEL,)
PHASES = ('notice', 'execution')
CASES = {
    'development': ('dev-a', 'dev-b'),
    'scored': tuple(f'{wave}{i:02d}' for wave in ('a', 'b') for i in range(1, 19)),
}
MAX_INPUT = 6656
MAX_OUTPUT = 2304
MAX_COUNTS = MAX_GENERATIONS = MAX_GENERATIONS_PER_MODEL = 76
MAX_DURATION_SECONDS = 14400
CUMULATIVE_CAP_NANOUSD = 20_000_000_000
PRIOR_EXPOSURE_NANOUSD = 1_822_582_450
PRIOR_HISTORICAL_HOLD_NANOUSD = 20_669_950
AVAILABLE_NANOUSD = CUMULATIVE_CAP_NANOUSD - PRIOR_EXPOSURE_NANOUSD
MAX_RESOURCE_RESERVATION_NANOUSD = 214_016_000
FROZEN_TRANSPORT_SHA256 = '387b805acf508b57318900200417c91694791305dd3170b76b84fd449dd7d8d0'
CONTRACT_SHA256 = 'db11d54dedc57160d41cb7da9c777e7749001d6ed94e14ef24a88b164d0599bc'
PRICE_KEYS = (
    'ordinary_input_nanousd_per_token', 'cached_input_nanousd_per_token',
    'short_cache_write_nanousd_per_token', 'long_cache_write_nanousd_per_token',
    'output_nanousd_per_token', 'input_count_nanousd_per_request',
)
EXPECTED_RATES = dict(zip(PRICE_KEYS, (100, 10, 125, 250, 500, 0)))
PRICING_URL = 'https://developers.openai.com/api/docs/pricing'
MODEL_URL = 'https://developers.openai.com/api/docs/models/gpt-6-luna'


def slot_id(scope, case_id, model, phase):
    if scope not in CASES or case_id not in CASES[scope] or model != MODEL or phase not in PHASES:
        raise ValueError('unregistered_slot_components')
    return hashlib.sha256('|'.join((STUDY_ID, scope, case_id, model, phase)).encode()).hexdigest()[:20]


SLOTS = {(MODEL, slot_id(scope, case, MODEL, phase)): (scope, case, phase)
         for scope, cases in CASES.items() for case in cases for phase in PHASES}
assert len(SLOTS) == 76
assert MAX_RESOURCE_RESERVATION_NANOUSD == 76 * (6656 * 250 + 2304 * 500)
