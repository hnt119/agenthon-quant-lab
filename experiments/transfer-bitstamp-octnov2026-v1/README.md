# Fixed post-pilot Bitstamp transfer inputs

These saved sessions combine the original admitted 2017–2024 extract, the final historical rows through 7 January 2025 00:00 UTC, and the API update portion through 28 November 2026. The updated source is fixed at `caba5c3966a578d42ccd2fb71a0d65af830b118a`, Git blob `a949fbf4c9a148f92a4131b9ff4d7ee6f0ed094c`. The entire source chain is content-bound in [admission.json](admission.json). The original 2017–2024 session CSV is a byte-identical prefix.

The data-only audit admits all **3,619 days**: no absent/under-covered days, invalid or unordered/off-minute/duplicate candles, nonflat zero-volume candles, missing positive close, or missing positive-volume delayed proxies. Source-minute labels may include generated zero-volume fillers; admission does not establish feed uptime, raw trade authenticity or executable liquidity. [Daily coverage](daily-quality.csv) retains every day.

The fixed evaluation is **1 October–28 November 2026 inclusive, 59 sessions**. The original pilot ended 30 September 2026 (`experiments/btc-momentum-pilot/protocol.json`); the separate prospective register begins 30 November 2026 (`observations/protocol.json`). Neither earlier protocol evaluates these closes. This task did not inspect new-period portfolio outcomes before the protocol/addendum and calculation code were committed. The source is a later historical vintage. This remains same-market retrospective transfer; no blanket claim that nobody previously saw the market prices is possible.

The 2026 passive allocation uses the original expanding positive eligible signal frequency through **31 December 2025**, beginning in 2017. Both accounts start with clean $10,000 cash at the October boundary. The passive account executes its fixed 2026 target on that first day and drifts afterward. No January–September inventory or P&L is imported. This boundary convention is an explicit difference from an uninterrupted January-start account.

Rebuild from the two external source files with a fresh output directory:

```sh
PYTHONPATH=src:. python -B -m studies.transfer_bitstamp_2026.data /path/to/historical.csv.gz /path/to/updates.csv --out /tmp/transfer-inputs-fresh
```

[Fallback protocol](../../studies/transfer_bitstamp_2026/protocol.json) · [Secondary addendum](../../studies/transfer_bitstamp_2026/worked-cost-addendum.json) · [Prior rejected candidate](../../reports/transfer-bitstamp-pre2017-v1/README.md).

**Data license and changes.** Bulk history adapts Zielak (mczielinski), *Bitcoin Historical Data*, Kaggle v706, normalized by ff137. API updates credit **Bitstamp BTC/USD minute data, github.com/ff137/bitstamp-btcusd-minute-data**. Combined session data and derived results are **CC BY-SA 4.0**; the API-only portion is CC BY 4.0. Changes: combine the two pinned source portions at their exact one-minute seam, select dates, ignore zero-volume candles for marks/quotes, aggregate UTC daily closes and positive-volume delayed minute opens, and record quality diagnostics. Preserve both credits, licenses and this change notice. [Pinned terms](https://github.com/ff137/bitstamp-btcusd-minute-data/blob/caba5c3966a578d42ccd2fb71a0d65af830b118a/DATA_LICENSE).
