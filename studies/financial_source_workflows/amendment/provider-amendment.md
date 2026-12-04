# Provider syntax amendment

Historical source is preserved at Git `7d7a20d`; original gateway SHA-256 is `08d44b33a0c5898e8b2acc707c90406313540fbd3b177159c3cce91a75eaf22f`. The old ledger remains closed and read-only. Its independent closure audit found three generation calls, $0.001115150 settled, no hold, and unchanged database bytes. The audit uses only original saved usage and official frozen tariffs; it does not claim an invoice charge.

The added `amended=False` constructor option preserves the original policy for offline/V1 qualification. The V2 launcher must explicitly pass `amended=True` through `make_live_gateway` or `Gateway`.

The public closure receipt belongs at `operations/development-stop/billing.json`; its exact digest is bound in the amendment. Live amended ledgers require `financial-source-workflows-v2` in the private vault path and reject the original V1 path. Existing schema/source/header identities prevent the two policies from sharing a ledger.

The four-argument call API stays unchanged. `amended=True` selects the upstream single-action schema only for the 26 precomputed registered native model/assignment pairs: 24 unchanged scored assignments and two fresh development slots. Other arms retain the original free-text format. The schema constrains the outer syntax to one allowlisted financial action plus JSON-encoded arguments; the local native decoder still checks actual operations, argument keys and paths. Scientific cases, truth labels, tests, resource ceilings, tool permissions and no-retry policy are unchanged.

Per-instance carried prior becomes $1.095540775. The remaining new allocation becomes $18.449316850, so the original $18.450432 campaign envelope still includes the closed smoke. Both default and amended accounting retain the separate $20 cumulative gate. The independent audit patch recognizes explicit historical and amended schemas/caps and recomputes both separately.

From the study directory, the following checks exercise both provider policies, retained costs and the independent audit. They require no account credentials.

~~~sh
ENGINEERING_FROZEN_ROOT="$(git rev-parse --show-toplevel)" python3 -m unittest provider.test_gateway provider.test_audit amendment.test_provider_changes -v
~~~
