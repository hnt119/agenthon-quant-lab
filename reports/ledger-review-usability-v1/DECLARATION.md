# Pre-check declaration

Independent agent reviewer (not a human). Source checkout:
0800d693350c74cad524302d86ad589accda78d5. Only the public README and
studies/ledger_review/README.md contract/schema informed the candidate accounting.
No production/reference calculator or existing demo/expected book was read or imported.

One synthetic contract, fixed before checker execution: $12,500 starting cash,
lookback 3, comparison ge, 35% passive allocation, 18 bp sell-side fees on quote
value, 7 bp adverse slippage, twelve rising synthetic daily bars with four warmup
and eight evaluated dates. Passive restores its target on evaluation dates 1, 4,
and 7. Active targets 100% throughout this deliberately monotone history. No
interest, final liquidation, leverage or shorting.

Expected invariant: each fill preserves units continuity and cash changes by
minus signed quantity times adverse fill minus applicable fee. Closing equity
is cash plus units times the close. Restoring targets uses post-cost equity
valued at the opening quote; no-trade passive target is null.

Interpretation before checking: the previous close becomes available at midnight
on evaluation day; both decision and execution are at 00:05 UTC; no-decision
passive timestamps are null. Signal date is the previous calendar day. These
clock conventions and quote-valued target calculation are interpretations of
brief documentation and may be rejected. Such a rejection will be preserved.

One declared transcription fault: add $2.50 only to the active closing cash field
on 2026-02-08 (fourth evaluated date), leaving every other field, including equity
and returns, unchanged. Expected wrong-book result: earliest mismatch at that
date/account/cash, with financial conclusion abstained and no leaders. We will
not tune prices, costs, strategy settings or inputs in response to the checker.
