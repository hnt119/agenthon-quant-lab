# Earlier Bitstamp transfer: blocked before performance

The predeclared candidate used 2012–2014 for initial calibration and 2015–2016 for evaluation. It failed the unchanged executable-data admission: **6, 7 and 8 January 2015 contain 1,440 minute labels each but zero positive-volume candles**. Neither a positive-volume closing mark nor a delayed execution proxy exists on those three days. A complete timestamp grid does not establish executable prices.

No signals, portfolio returns, rankings, confidence intervals or strategy performance were computed for this candidate. No days were dropped or forward-filled. This is a substantiated data-quality blocker, not evidence that momentum fails to transfer.

The source is the same pinned Bitstamp BTC/USD archive as the original study. Its 93,787,798 compressed bytes match SHA-256 `1be152060b39327b669cbed236eeb283191fadaf3862f76c1e974be54ceb1a20`. The fixed five-year candidate contains 1,827 days. All days meet the 99% minute-label requirement; there are no duplicate, unordered, off-minute or invalid OHLCV rows, or nonflat zero-volume candles. The three all-zero-volume days prevent admission. Early liquidity is separately limited: some 2012/2015 delayed proxies arrive after 20:00 UTC. These late proxy times were disclosed rather than used to select an easier subperiod.

[Protocol](../../studies/transfer_bitstamp_pre2017/protocol.json) was committed before inspecting candidate outcomes at `5d2e4ed`. [Machine-readable admission](admission.json) includes per-year counts, exact examples, source identity and executed admission-code hash. [All daily quality rows](daily-quality.csv) retain the failed dates. These artifacts contain quality observations, not strategy outcomes.

Reproduce with Python 3.12+ and the pinned external archive:

```sh
PYTHONPATH=src:. python -B -m studies.transfer_bitstamp_pre2017.admission /path/to/archive.csv.gz --out /tmp/pre2017-quality-fresh
cmp /tmp/pre2017-quality-fresh/admission.json reports/transfer-bitstamp-pre2017-v1/admission.json
cmp /tmp/pre2017-quality-fresh/daily-quality.csv reports/transfer-bitstamp-pre2017-v1/daily-quality.csv
PYTHONPATH=src:. python -B -m unittest discover -s tests -p 'test_transfer_bitstamp_admission.py'
```

The auditor verifies full compressed bytes before processing. Duplicate labels cannot repair missing coverage. Seven disposable synthetic tests cover valid delayed quotes, sparse labels, all-zero-volume grids, duplicate/misordered timestamps, invalid/nonflat candles, absent days and schema failures.

Data adapts **Zielak (mczielinski), Bitcoin Historical Data, Kaggle v706**, normalized by **ff137/bitstamp-btcusd-minute-data**, under **CC BY-SA 4.0**. Changes: select fixed dates and summarize label coverage and trade-bearing candle availability. Preserve attribution, license and this change notice. [Pinned publisher terms](https://github.com/ff137/bitstamp-btcusd-minute-data/blob/d7156d68d85714e188a1e152818281e97c89fbe5/DATA_LICENSE) · [Pinned acquisition manifest](https://github.com/ff137/bitstamp-btcusd-minute-data/blob/d7156d68d85714e188a1e152818281e97c89fbe5/data/original/source-manifest.json).

An independent data-only reader also inspected the original raw minutes for the three rejected dates. Each has exactly 1,440 labels, zero positive-volume candles and no valid trade-bearing close or delayed proxy. [Independent raw-minute receipt](independent-minutes.json). It calculated no portfolio outcomes.

```sh
python3 studies/transfer_bitstamp_pre2017/verify_rejected_minutes.py --source /path/to/archive.csv.gz --out /tmp/rejected-minutes-independent-fresh.json
```

[Export identities and data licensing](export-manifest.json) accompany the quality records.
