"""Static pricing parser and no-request refresh tests using authored wire fixtures."""
from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
import tempfile
import ssl
from unittest.mock import patch
import unittest

from studies.authored_failure_feedback.pricing import parse_official,receipt_from_saved,validate_receipt,refresh,trust_context
from studies.authored_failure_feedback.policy import EXPECTED_RATES

JS_FIXTURE=b'let i=A(n[0]),a=y?w[i]??{}:{input:n[1],cachedInput:n[2],cacheWrite:n[3],output:n[4]},o=typeof a.cacheWrite==`number`&&typeof a.input==`number`?a.input*2.5:`-`,s=[n[0],a.input,a.output,a.cachedInput,a.cacheWrite,o];'


def html_fixture(rows=None):
    rows=rows or [['gpt-6-luna',.1,.01,.125,.5]]
    props={'tier':[0,'standard'],'collapsedLatestRowCount':[0,4],'latestSectionLabel':[0,None],
        'rows':[1,[[1,[[0,x] for x in r]] for r in rows]]}
    return ('Prices per 1M tokens. 30m write 12h write <astro-island component-url="/_astro/pricing.test.js" props="'+escape(json.dumps(props),quote=True)+'"></astro-island>').encode()


class PricingTests(unittest.TestCase):
    def test_exact_standard_short_and12h_rule(self):
        self.assertEqual(parse_official(html_fixture(),JS_FIXTURE)['rates'],EXPECTED_RATES)
    def test_changed_rate_rule_duplicate_or_units_fail_closed(self):
        for html,js in [(html_fixture([['gpt-6-luna',.2,.01,.125,.5]]),JS_FIXTURE),
            (html_fixture([['gpt-6-luna',.1,.01,.125,.5]]*2),JS_FIXTURE),
            (html_fixture(),JS_FIXTURE.replace(b'*2.5',b'*3')),
            (html_fixture().replace(b'1M tokens',b'1K tokens'),JS_FIXTURE)]:
            with self.assertRaises(ValueError):parse_official(html,js)
    def test_fresh_quote_stale_quote_and_no_fixed_day(self):
        at=datetime(2026,12,4,23,59,tzinfo=timezone.utc)
        r=receipt_from_saved(html_fixture(),JS_FIXTURE,verified_at=at)
        validate_receipt(r,at=at+timedelta(minutes=2))
        with self.assertRaisesRegex(ValueError,'stale_tariff'):validate_receipt(r,at=at+timedelta(hours=4))
    def test_refresh_is_explicit_fetch_injected_and_retains_raw_sources(self):
        requested=[]
        def fake(url):
            requested.append(url)
            return html_fixture() if len(requested)==1 else JS_FIXTURE
        with tempfile.TemporaryDirectory() as d:
            r,p=refresh(d,clock=lambda:datetime(2026,12,4,tzinfo=timezone.utc),fetcher=fake)
            self.assertEqual(len(requested),2);self.assertEqual((p.parent/'pricing.html').read_bytes(),html_fixture())
            self.assertEqual((p.parent/'pricing.js').read_bytes(),JS_FIXTURE)
            self.assertEqual(json.loads(p.read_bytes()),r)


class TrustContextTests(unittest.TestCase):
    class Context:
        def __init__(self, count=0, hostname=True):
            self.count=count
            self.check_hostname=hostname
            self.verify_mode=ssl.CERT_REQUIRED
            self.loaded=[]
        def cert_store_stats(self):
            return {'x509_ca':self.count}
        def load_verify_locations(self, *, cafile):
            self.loaded.append(cafile)
            self.count=1

    def test_empty_default_store_uses_verified_system_file(self):
        context=self.Context()
        with patch('ssl.create_default_context',return_value=context), patch.dict('os.environ',{},clear=True):
            self.assertIs(trust_context(),context)
        self.assertEqual(context.loaded,['/etc/ssl/cert.pem'])
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)

    def test_explicit_empty_ca_config_never_falls_back(self):
        for key in ('SSL_CERT_FILE','SSL_CERT_DIR'):
            context=self.Context()
            with patch('ssl.create_default_context',return_value=context), patch.dict('os.environ',{key:'/configured/trust'},clear=True):
                with self.assertRaisesRegex(ValueError,'configured_ca_unavailable'):
                    trust_context()
            self.assertEqual(context.loaded,[])

    def test_populated_store_preserved_but_hostname_required(self):
        context=self.Context(count=2)
        with patch('ssl.create_default_context',return_value=context):
            self.assertIs(trust_context(),context)
        self.assertEqual(context.loaded,[])
        with patch('ssl.create_default_context',return_value=self.Context(count=2,hostname=False)):
            with self.assertRaisesRegex(ValueError,'verified_ca_required'):
                trust_context()
