"""Fail-closed official Standard short-context price readback; no request on import."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import tempfile
from urllib.parse import urljoin, urlsplit

from .policy import EXPECTED_RATES, MAX_DURATION_SECONDS, MODEL, PRICING_URL


def require(ok, code):
    if not ok:
        raise ValueError('official_pricing/' + code)


def now():
    return datetime.now(timezone.utc)


class PricingHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.standard = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        component = values.get('component-url', '')
        if tag != 'astro-island' or not re.fullmatch(r'/_astro/pricing\.[A-Za-z0-9_-]+\.js(?:\?[^#]*)?', component):
            return
        props = json.loads(values['props'], parse_float=Decimal)
        if props.get('tier') == [0, 'standard']:
            self.standard.append((component, props))


def component_url(html):
    parser = PricingHTML()
    parser.feed(html.decode('utf-8'))
    require(len(parser.standard) == 1, 'ambiguous_standard_table')
    return urljoin(PRICING_URL, parser.standard[0][0])


def parse_official(html, javascript):
    """Read data, never execute HTML/JS. Minifier/rule changes fail closed."""
    require(isinstance(html, bytes) and 0 < len(html) <= 2_000_000, 'html_size')
    require(isinstance(javascript, bytes) and 0 < len(javascript) <= 300_000, 'javascript_size')
    text = html.decode('utf-8')
    require('Prices per 1M tokens.' in text and '12h write' in text and '30m write' in text, 'pricing_units_columns')
    parser = PricingHTML()
    parser.feed(text)
    require(len(parser.standard) == 1, 'ambiguous_standard_table')
    component, props = parser.standard[0]
    require(set(props) == {'tier', 'collapsedLatestRowCount', 'latestSectionLabel', 'rows'}, 'unexpected_context_or_table')
    encoded = props['rows']
    require(isinstance(encoded, list) and len(encoded) == 2 and encoded[0] == 1, 'table_encoding')
    rows = []
    for row in encoded[1]:
        require(isinstance(row, list) and len(row) == 2 and row[0] == 1, 'row_encoding')
        fields = row[1]
        if fields and fields[0] == [0, MODEL]:
            require(len(fields) == 5 and all(isinstance(x, list) and len(x) == 2 and x[0] == 0 for x in fields), 'model_row_shape')
            rows.append([x[1] for x in fields])
    require(len(rows) == 1, 'missing_or_duplicate_model')
    _, ordinary, cached, short_write, output = rows[0]
    numeric = [ordinary, cached, short_write, output]
    require(all(type(x) in (int, Decimal) and x >= 0 for x in numeric), 'model_prices_not_numbers')
    # Exact static short-context row extraction and rendered-column rule from the
    # page's own pricing component. No JS evaluation or inferred TTL multiplier.
    js = javascript.decode('utf-8')
    rule = (r'(?P<a>[A-Za-z_$][\w$]*)=(?P<condition>[A-Za-z_$][\w$]*)\?[^;]{0,80}:\{input:(?P<row>[A-Za-z_$][\w$]*)\[1\],cachedInput:(?P=row)\[2\],cacheWrite:(?P=row)\[3\],output:(?P=row)\[4\]\},'
            r'(?P<long>[A-Za-z_$][\w$]*)=typeof (?P=a)\.cacheWrite==`number`&&typeof (?P=a)\.input==`number`\?(?P=a)\.input\*2\.5:`-`,'
            r'[A-Za-z_$][\w$]*=\[(?P=row)\[0\],(?P=a)\.input,(?P=a)\.output,(?P=a)\.cachedInput,(?P=a)\.cacheWrite,(?P=long)\]')
    require(len(list(re.finditer(rule, js))) == 1, 'unverified_or_ambiguous_12h_rule')
    # Published dollars per million tokens -> integer nanodollars per token.
    values = [Decimal(str(ordinary)), Decimal(str(cached)), Decimal(str(short_write)),
              Decimal(str(ordinary)) * Decimal('2.5'), Decimal(str(output))]
    values = [v * 1000 for v in values]
    require(all(v == v.to_integral_value() for v in values), 'fractional_nanodollar')
    keys = tuple(EXPECTED_RATES)[:-1]
    rates = dict(zip(keys, map(int, values)), input_count_nanousd_per_request=0)
    require(rates == EXPECTED_RATES, 'published_price_schedule_changed')
    return dict(rates=rates, component_url=urljoin(PRICING_URL, component), tier='standard', context='short',
                count_price_basis='Frozen free input-count endpoint; not a generation-token tariff.')


def receipt_from_saved(html, javascript, *, verified_at=None):
    at = verified_at or now()
    require(at.utcoffset() is not None and at.utcoffset().total_seconds() == 0, 'utc_verification')
    parsed = parse_official(html, javascript)
    return dict(schema='authored-feedback-fresh-tariff/v1', model=MODEL, currency='USD', service_tier='default',
                verified_at=at.isoformat(), expires_at=(at + timedelta(seconds=MAX_DURATION_SECONDS)).isoformat(),
                source_url=PRICING_URL, source_sha256=sha256(html).hexdigest(),
                sources=[dict(url=PRICING_URL, sha256=sha256(html).hexdigest()),
                         dict(url=parsed['component_url'], sha256=sha256(javascript).hexdigest())],
                independently_verified=True, unknown_premiums=[], **parsed)


def validate_receipt(receipt, *, at=None):
    at = at or now()
    verified = datetime.fromisoformat(receipt['verified_at'])
    expires = datetime.fromisoformat(receipt['expires_at'])
    require(all(x.utcoffset() is not None and x.utcoffset().total_seconds() == 0 for x in (at, verified, expires)), 'utc_receipt')
    require(verified <= at < expires <= verified + timedelta(seconds=MAX_DURATION_SECONDS), 'stale_tariff')
    require(receipt.get('schema') == 'authored-feedback-fresh-tariff/v1' and receipt.get('model') == MODEL
            and receipt.get('currency') == 'USD' and receipt.get('service_tier') == 'default'
            and receipt.get('tier') == 'standard' and receipt.get('context') == 'short'
            and receipt.get('source_url') == PRICING_URL and receipt.get('rates') == EXPECTED_RATES
            and receipt.get('independently_verified') is True and receipt.get('unknown_premiums') == [], 'tariff_fields')
    sources = receipt.get('sources')
    require(isinstance(sources, list) and len(sources) == 2 and sources[0]['url'] == PRICING_URL
            and sources[0]['sha256'] == receipt.get('source_sha256'), 'source_binding')
    for source in sources:
        u = urlsplit(source['url'])
        require(u.scheme == 'https' and u.netloc == 'developers.openai.com'
                and re.fullmatch(r'[a-f0-9]{64}', source['sha256']), 'source_origin_digest')
    require(sources[1]['url'] == receipt.get('component_url')
            and re.fullmatch(r'/_astro/pricing\.[A-Za-z0-9_-]+\.js', urlsplit(sources[1]['url']).path), 'component_binding')
    return receipt



def trust_context():
    """Match the established provider's strict CA fallback; never disable TLS."""
    context = ssl.create_default_context()
    if not context.cert_store_stats()['x509_ca']:
        # An explicit but unusable caller trust configuration must fail closed.
        require(not os.getenv('SSL_CERT_FILE') and not os.getenv('SSL_CERT_DIR'),
                'configured_ca_unavailable')
        context.load_verify_locations(cafile='/etc/ssl/cert.pem')
    require(context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
            and context.cert_store_stats()['x509_ca'] > 0, 'verified_ca_required')
    return context

def fetch(url):
    """Owner-run public HTTPS read; no credentials, redirects, JS or retries."""
    u = urlsplit(url)
    require(u.scheme == 'https' and u.netloc == 'developers.openai.com' and not u.fragment, 'fetch_origin')
    require(u.path == '/api/docs/pricing' or re.fullmatch(r'/_astro/pricing\.[A-Za-z0-9_-]+\.js', u.path), 'fetch_path')
    context = trust_context()
    conn = http.client.HTTPSConnection(u.hostname, timeout=20, context=context)
    try:
        conn.request('GET', u.path + ('?' + u.query if u.query else ''), headers={'Accept': '*/*'})
        response = conn.getresponse()
        require(response.status == 200, 'http_status_no_redirect_or_retry')
        raw = response.read(2_000_001)
        require(0 < len(raw) <= 2_000_000, 'download_bound')
        return raw
    finally:
        conn.close()


def refresh(directory, *, clock=now, fetcher=fetch):
    """Explicit owner action; keep fresh source bytes outside registration."""
    html = fetcher(PRICING_URL)
    javascript = fetcher(component_url(html))
    receipt = receipt_from_saved(html, javascript, verified_at=clock())
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(prefix='prices-', dir=directory))
    folder.chmod(0o700)
    for name, raw in [('pricing.html', html), ('pricing.js', javascript)]:
        (folder / name).write_bytes(raw)
        (folder / name).chmod(0o600)
    path = folder / 'receipt.json'
    path.write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
    path.chmod(0o600)
    return receipt, path
