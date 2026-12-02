# Can a model use a financial check to repair the same starting program?

**Proposed exploratory pilot. Live observations: zero.** Two independent requests receive the same authored financial program, contract, inputs and observed balances. One sees the public numerical check's verdict; the other sees masked status fields. Both may preserve the program or change its rule once. The primary comparison is exact financial correction on initially defective programs. Preservation of valid starting programs is measured separately.

Using authored starting programs resolves the earlier design's uncertain denominators. Ten financial families each contain one independently verified clean control and one defect. There are three paired repetitions per task, two final requests per pair and no model-generated starting programs. This gives **120 generation requests** and 30 initially defective assignments per method. The earlier 180-request proposal is retained in the previous milestone's record. This study uses a restricted two-rule choice. On deliberately discriminating inputs, the unmasked verdict can nearly answer whether to keep or switch. A resulting effect would describe how the model uses that strong signal on these tasks.

- [Hypotheses, matching, analysis and stopping rules](protocol.md)
- [Exact model parameters, costing and private roster commitments](manifest.json)
- [Model-visible prompt](prompt.txt) and [financial gateway](gateway.py)
- [Independent exact financial qualification](../../reports/feedback-pilot-preflight/references.json)
- [Mocked request and response qualification](../../reports/feedback-pilot-preflight/mock.json)

The public development example and mock tests run locally with Python 3.12+.

~~~sh
python3 -m unittest discover -s tests -p 'test_feedback_*.py' -v
~~~

The full packet and references are held privately by the owner. A steward can re-audit all 20 cases with the [independent checker](../../scripts/verify_feedback_references.py) and a local private directory. The live experiment requires separate authorization bound to the manifest and a verified eligible provider configuration. The $5 proposal is a ceiling, and $0 is authorized here. The model card lists an alias without a date-specific weights revision. The archived 72-case benchmark retains its own outstanding independent human-review requirement.

The [opt-in launch procedure](launch.md) qualifies request limits, the private spending ledger, an immutable request order, cancellation and restart under mocked transport. The [post-run analysis](scoring.md) reconstructs balances separately with exact rational arithmetic. It checks stored requests, responses, reservations and confirmed usage before computing paired outcomes. A score from injected transport or recorded mocks remains a test result. The live endpoint and project permissions have not been exercised for this pilot.
