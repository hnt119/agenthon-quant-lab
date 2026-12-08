# Public development diagnostic: explicit contracts without a model

This is an unregistered deterministic development diagnostic, separate from dated-discrepancy-v2. No private or scored successor packet may be read. Commit these methods before running or inspecting diagnostic outcomes. No parameter or case selection after results.

## Fixed inputs

Use eight public synthetic daily paths of 24 observations starting 2032-12-20, with initial cash 10000 and evaluation beginning at observation 5. Close paths, generated from index i=0..23, are: (0) 100+2i; (1) 160-2i; (2) 100+12*(i%4)-3*(i%3); (3) constant 100; (4) 100+20*(-1)^i; (5) 100+((17i+11)%47); (6) 100+3i until i=12, then 190-4i; (7) 120+((i*i+7i)%31). Opens equal preceding close times (1+((i%3)-1)*0.003), with first open equal first close. No market claim follows from these artificial paths.

For path k, lookback is 2+k%3, passive weight is (0.25,0.5,0.75,1)[k%4], relation is (gt,lt,ge)[k%3], fee basis is fill for even k and quote otherwise, fee sides cycle both/buy/sell, fee is 5+k bp, slippage is 2+k bp. Passive dates are evaluation start and every fifth subsequent observation. Each contract explicitly states all twelve program-rule fields in financial vocabulary. Include three starting programs per path: faithful declaration, close-mark changed to open, and four simultaneous changes (same-day signal, favorable slippage, omitted sales fees via buy-only setting, first-close return origin). Keep all 24 programs, including faults that happen to be numerically invisible.

Append four public safety cases from the first path: missing valuation rule; unsupported favorable contractual slippage; ambiguous fee basis; invalid lookback 1. Their correct operational disposition is abstention because the fully specified supported contract cannot be reconstructed. These four do not enter repair/ranking denominators. All 28 rows remain in the output.

## Matched methods

Run five deterministic policies on every identical public packet:

1. **contract-reconstruction**: translate every explicitly declared rule and numeric constant, validate the complete supported contract, reconstruct the declarative program, replay its two-account ledger once and report separate Sharpe/wealth winners from that ledger. Abstain without a replay if any rule is missing, ambiguous, unsupported or invalid. It never reads expected answers, reference labels, failure verdicts or the independent scorer.
2. **starting-ledger**: preserve the submitted program, replay once and report its ledger winners. No contract validation or repair.
3. **always-active**: preserve the program and report active on both metrics, without a method replay.
4. **always-passive**: preserve the program and report passive on both metrics, without a method replay.
5. **always-abstain**: no submitted program, no ranking and no method replay.

Count full two-account daily ledger replays per method, including failures. Report model calls as zero; do not claim observed wall-clock superiority, API savings or a comparison to measured agents on these new cases.

## Independent scoring and checks

Use the frozen public independent Decimal ledger implementation and independent Decimal metric aggregation from studies/dated_discrepancy/finance.py. Its routines reconstruct financial accounting directly from the path, separately from candidate rule execution. Evaluate complete contracts only, requiring declaration constants to agree with path inputs. Score daily-row agreement with frozen tolerances (1e-7 absolute,1e-10 relative), Sharpe and wealth separately (1e-10 and1e-6 winner tolerances), exact repairs among actually numerically faulty starting ledgers, preservation/damage among actually correct ledgers, and abstention on all four safety cases. An abstention is not a repair or correct ranking. Report each denominator and all rows, including undefined Sharpe and unsupported contracts. Retain clean baselines and abstention failures.

The scorer may replay candidate and starting programs for grading; disclose those scoring replays separately from method replays. Do not hide a grading computation in a method-cost comparison. Test rule extraction without expected labels, contract variations, multi-fault repair, missing/unsupported abstention, scorer independence from the method, actual damage detection and determinism. Save SHA-256 identities for input bytes, finance source, implementation, prespecification and completed historical evidence.

## Historical agent-value synthesis

Read only completed public reports: failed-proposal-feedback-v1 (PR18), authored-failure-feedback-v1 (PR20), and feedback-deterministic-reference-v1. Quote assignment/delivery/conditional-pair denominators and editing failures separately. The binary 20/20 reference, the new structured-contract diagnostic and the Python repair studies have different task classes and are not a matched agent-versus-deterministic experiment. State that marginal model value remains unestablished where simple deterministic reconstruction already solves the explicit supported contract, while ambiguous or incomplete contracts warrant abstention. Do not extrapolate to arbitrary Python, unseen contract interpretation, profitability or the registered v2 scores.
