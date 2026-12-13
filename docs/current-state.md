# Current state

**Maintenance · 13 December 2026.** The independent retrospective programme is complete. The registered BTC paper observation is the only active operation. Read [operating limits](../AGENTS.md) first. Use the [research synthesis](../reports/independent-research-v1/README.md) for findings and [operator instructions](#operator-checklist) for the next check.

## What should a researcher trust?

Four Sigma's Agenthon solver once delivered all five files yet passed only 22 of 35 checks. A separate Black–Scholes result passed 39/39 local checks on four preserved files. [History and engineering decisions](agenthon-architecture.md) · [Individual contributions and official score definitions](attribution.md)

Track three questions separately. Did the program run? Do cash, units and costs reconcile? Do the conclusions follow? The [CLI and common engine](../src/agenthon_quant/) expose the [BTC accounting and verification modules](../src/agenthon_financial/). [Study code](../studies/) implements frozen comparisons. Independent reconstruction checks each balance before releasing a ranking. This catches errors that a fill-date check misses.

| Completed evidence | Practical limit |
| --- | --- |
| [Historical BTC](../reports/btc-financial-v1/README.md) · [costs](../reports/btc-cost-break-even-v1/README.md) · [cadence](../reports/btc-weekly-cadence-v1/README.md) · [allocation](../reports/btc-weekly-allocation-v1/README.md) | On previously examined 2020–24 Bitstamp data, base-cost daily momentum trailed passive BTC/cash. The FFT gate did not improve the tested rule. Weekly decisions reduced fills and improved the observed daily result, yet passive led and both weekly Sharpe intervals included zero. Restoring a half-weight Monday target reduced drawdown and terminal wealth versus a half-funded sleeve. Minute opens proxy fills. [Why wealth and Sharpe can disagree](../research/process/reading-the-results.md#one-cost-setting-two-rankings) |
| [Omitted sale fee](../reports/sale-fee-sensitivity-v1/README.md) · [later 59 sessions](../reports/transfer-bitstamp-octnov2026-v1/README.md) | At 20 bp fee and 4 bp slippage, repeated omissions overstated wealth by $16,057.83 and reversed the five-year Sharpe ranking. The later $19.99 error preserved both winners. Same venue, short follow-up. |
| [Workflow comparison and corrections](../research/process/reading-the-results.md) · [authored failures](../reports/authored-failure-feedback-v1/README.md) | Direct, ReAct, Self-Debugging and constrained SWE-agent tested complete workflows. Adding execution results separately produced 36/36 versus 35/36 deliveries. Both passed all 35 mutually gradable pairs. One unapplied edit did not establish a meaningful advantage. |
| Stopped [v1](../reports/dated-discrepancy-v1/README.md) and [v2](../reports/dated-discrepancy-v2-development/README.md) | An incomplete reply ended v1 after two pairs. A connection reset ended v2 after one pair. Both v2 programs reconciled, yet the dated arm named the wrong Sharpe winner. No general effect can be estimated. Neither scored set may be opened or retried. |

For a limited public rule set, deterministic reconstruction fixed 15 faulty books and preserved nine clean ones. That does not establish general code repair. The [candidate-ledger checker](../studies/ledger_review/README.md) reads JSON data without executing submissions. It accepts a daily single-asset spot contract with one signal-driven account and one passive target-weight account. Independent Decimal arithmetic checks price timing, cash, holdings, costs and equity. Exit 0 releases the two comparisons, 1 identifies a discrepancy and withholds both, 2 signals invalid input or output failure.

## Offline replay

Use Python 3.12 in a fresh environment and choose unused output paths. Installation needs index access or a cached wheelhouse. The [published v0.5.0 guide](user-guide.md) and [qualification](releases/v0.5.0.md) cover these studies.

```sh
python -m pip install agenthon-quant-lab==0.5.0
quant-lab doctor
quant-lab btc-study --out runs/momentum
quant-lab btc-cost-break-even --out runs/costs
quant-lab btc-weekly-cadence --out runs/weekly
quant-lab btc-weekly-allocation --out runs/allocation
```

**Source only.** From this repository root or the [pinned source ZIP](https://github.com/hnt119/agenthon-quant-lab/archive/8a620a8d588c36afe79ca033e6b78863938a66c9.zip), use that environment for the 21-file replay. The other examples use only the standard library. Compare the [10 checker files](../reports/ledger-review-v1/README.md) and [11 independently authored fixture outputs](../reports/ledger-review-usability-v1/README.md). The final example should abstain at a $1,000 equity error on 9 January.

```sh
python -B scripts/reproduce_independent_research.py --out runs/research
python -B scripts/reproduce_ledger_review.py --output runs/books
python -B reports/ledger-review-usability-v1/reproduce.py --output runs/fixture
python -B scripts/check_candidate_ledger.py --contract reports/ledger-review-v1/examples/contract.json --ledger reports/ledger-review-v1/examples/material_valuation_same_ranking.ledger.json --output review.json
```

Keep [data terms](../DATA-NOTICES.md) and published tolerances. Replaying saved answers cannot regenerate provider behavior. The [portfolio](https://hnt119.github.io/projects/quant-finance-agents/#check-your-ledger) presents checked exports and reads the public status. The optional [skill](../skills/quant-research/) calls the CLI. Neither is required for reproduction.

## Operator checklist

The **repository owner** monitors the [public register](https://github.com/hnt119/agenthon-quant-lab/tree/observations/weekly-allocation-v1). Read the [registration](https://github.com/hnt119/agenthon-quant-lab/blob/9fa801720f9abee1c10dd6bc746e95dcf7e4d7d7/registration.json), [protocol](../observations/protocol.json) and [read-only verification procedure](../observations/scheduler.md). Use the registered implementation revision and full record history. The two paper accounts use Coin Metrics reference fixings, unlike the historical single-venue fills.

1. **Next check, 14 December 2026 after the Monday jobs.** Compare clock creation and recorder times with the event chain. At 13 December 02:05 Singapore time, 12 daily marks included 10 recoveries, zero missing. Both weekly cycles were missed. [30 November](https://github.com/hnt119/agenthon-quant-lab/actions/runs/46377912875) and [7 December](https://github.com/hnt119/agenthon-quant-lab/actions/runs/47775432440) recorder jobs started at 07:59 and 07:52 UTC, long after the exclusive 00:35 decision deadline. A successful job can correctly record no trade.
2. Check weekly and inspect Actions enablement monthly. [GitHub schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) can be delayed, dropped or disabled after 60 days of public repository inactivity. The 00:41 fill job needs a remote decision witness before 00:45 UTC. These delays make reliable fills doubtful. Preserve misses and account carry. Manual runs, retries and schedule edits cannot restore eligibility. A different scheduler needs a separately approved registration.
3. Escalate integrity, source, license, visibility or free-runner loss immediately to the owner for suspension under the protocol. Record interruptions without rewriting events. Never substitute data. A daily mark received after six hours is recovered through 48 hours. A missing required mark withholds the primary drawdown difference.
4. Final week ends 28 November 2027 UTC. At **1 December 2027, 11:00 Singapore (03:00 UTC)** the analysis window closes. Verify the first scheduled reconciliation at or after cutoff, all 52 weekly outcomes, 364 daily marks and closing projection on the remote. Confirm the terminal job then disables clock and recorder in order. If closure fails, preserve the evidence and escalate. No extension or manual reconstruction.

## Closed, paused and proposed work

The [billing receipt](../reports/dated-discrepancy-v2-development/receipt.json) records $1.827259525 settled and $0.020669950 held, $1.847929475 total exposure at local list prices. Holds remain unresolved. Provider invoices are unknown. No spending authority carries forward.

The separate 72-case study remains paused for independent human adjudication. Keep cases and answers sealed. Broader market replication needs qualified data and accounting. Further repair work needs fresh development evidence of room for improvement. Both are proposals requiring new owner authorization, a frozen design and a separate budget. See the [catalogue](../research/programme.json) and [workbench](financial-workbench.md).

## Earlier releases

Use the original [v0.1 manifest](../release-manifest.json), [v0.2 report](releases/v0.2.0.md), [v0.3.0 source qualification](releases/v0.3.0-review.md) and [v0.3.1 distribution record](releases/v0.3.1-pypi.md) for earlier claims.
