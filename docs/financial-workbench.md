# Financial research workbench

A dated input snapshot and a protocol freeze precede a historical run. An independent replay checks the saved decisions and ledgers before the existing offline dashboard can render them. The original BTC audit and the controlled-model study keep their own identities. [BTC research report](../reports/btc-financial-v1/README.md) · [Reproduction and source rights](../experiments/btc-financial-v1/README.md)

## How a financial claim is checked

A financial specification fixes the signal cutoff, execution price, fees, position rule, comparator and measurement period. A program can then produce an inspectable ledger. In the agent studies, the candidate may come from a model; in the market studies it comes from the deterministic strategy implementation. The checker consumes the contract and **data rows**. Checking a supplied ledger never runs the program that wrote it.

| Step | Input and output | Evidence for the distinction |
| --- | --- | --- |
| Implement the contract | A candidate turns dated inputs into trades, cash, holdings and close valuations. A simple deterministic alternative can reconstruct rules when the specification fits its supported vocabulary. | On eight public synthetic paths with three declarations each, deterministic reconstruction repaired 15 faulty books and preserved nine correct ones. It abstained on four additional unsupported contracts. [Method and scope](../reports/deterministic-repair-reference-v1/README.md) |
| Check the book | The [supplied-ledger checker](../studies/ledger_review/README.md) compares a candidate with a separate [40-digit Decimal account](../studies/dated_discrepancy/finance.py). It checks coverage, execution chronology, fees and positions as well as final metrics. | A $1,000 interim valuation error left trade dates, terminal wealth and both rankings intact. The checker located the first wrong date and abstained. [Inputs and receipts](../reports/ledger-review-v1/README.md) |
| Derive and check the claim | After reconciliation, compare net Sharpe and ending wealth separately. An agent's written claim is graded against the independently reconstructed public path. | In one development pair the public active account had higher Sharpe and passive had more wealth. Both repaired programs passed, yet one claim incorrectly named passive for both. [Scoring and baselines](../reports/dated-discrepancy-v2-development/README.md) |
| Interpret the strategy | Compare the verified result with a costed alternative and inspect exposure, sample length and uncertainty. This step asks whether a finding generalizes. | In a falling 59-session sample, daily momentum held less BTC and lost less than passive. In 457 of 4,000 paired resamples a Sharpe contrast was undefined. [Transfer protocol, results and limits](../reports/transfer-bitstamp-octnov2026-v1/README.md) |

For your own ledger, the supported domain is one fractional spot asset, an all-in/cash active rule and a scheduled passive target with zero cash interest. Each market study has its own protocol and native inputs. The verifier below for the multi-year BTC study also handles its FFT decisions and delayed minute proxies. Broader market accounting and further agent comparisons are future research. The [prospective paper register](../observations/README.md) has its own fixed observation schedule.

## Historical BTC study components

| Responsibility | Implementation |
|---|---|
| Qualify source data | [Extractor](../scripts/extract_btc_research.py) checks the pinned compressed archive and builds one UTC session per date with two delayed opening prices. [Source manifest](../experiments/btc-financial-v1/source.json) records the upstream terms and observed quality. |
| Freeze experiment inputs | [Protocol](../experiments/btc-financial-v1/protocol.json) binds the snapshot, source manifest, evaluation dates, scenarios, uncertainty and decision rule. |
| Make causal decisions and account for trades | [Study](../src/agenthon_financial/study.py) reuses [pilot signals](../src/agenthon_btc/pilot.py), the shared [spectral diagnostic](../src/agenthon_quant/spectral.py), opening fills and the [spot ledger](../src/agenthon_quant/trading.py). Its new fractional rebalance solves for the desired BTC weight after both fee and slippage. |
| Measure predictive and economic outcomes | [Analysis](../src/agenthon_financial/analysis.py) adds paired label construction and within-year block resampling to existing period accounting. |
| Independently check the financial record | [Verifier](../src/agenthon_financial/verify.py) uses direct DFTs, dated source quotes, explicit signed cash flows and post-trade weight identities. The runner also regenerates the uncertainty estimates from saved daily paths. |
| Preserve and inspect results | [Run handler](../src/agenthon_financial/run.py) records hashes, time, environment and failures. [Dashboard renderer](../src/agenthon_financial/view.py) reuses the pilot chart and Edge Lab panel format. Rendering consumes hash-checked, replayed results. [Manual logger](../src/agenthon_financial/observe.py) writes one dated signal under the frozen rules. |

## What carried over from Agenthon

The competition work established the value of a bounded action, a recorded observation and an independent numerical check. The workbench retains exact source identities, preserves failed attempts and records paid resources. Each simulated order has a dated decision, quote, balance transition and checkable resulting equity. A price series and a trade ledger can answer different questions about the same signal.

| Research mechanism | Status in this release |
|---|---|
| Interleaved observations and actions | ReAct-inspired inspection was implemented in the separate agent evaluation. BTC analysis records deterministic decisions and observations. No model selected signals or filled gaps. [Yao et al., ReAct](https://arxiv.org/abs/2210.03629) |
| External critique and bounded repair | The engineering comparison adapts tool feedback and one constrained revision. Here an independent financial verifier checks a completed run. The historical eight-case model pilot produced three exact repairs across six defects. In the later development smoke a verifier-guided revision restored a defective lot count. [Gou et al., CRITIC](https://arxiv.org/abs/2305.11738) |
| Reflection across attempts | Reflexion is documented as inspiration. The financial run uses no learned memory or iterative strategy repair. Basic-block debugging remains proposed in the research archive. [Paper-to-implementation registry](../research/papers.json) |
| Frequency-domain reasoning | FITS studies complex-frequency interpolation and FAN learns a normalization for forecasting. The implemented BTC feature summarizes the concentration of power across the trailing 64 returns. Neither forecasting architecture was reproduced. The negative gated return is recorded in both financial studies. [Xu et al., FITS](https://arxiv.org/abs/2307.03756) · [Ye et al., FAN](https://proceedings.neurips.cc/paper_files/paper/2024/hash/37c6d0bc4d2917dcbea693b18504bd87-Abstract-Conference.html) |

The separate 72-case, 24-family controlled comparison is **paused pending independent human reviews**. Its cases, packets, acceptance conditions and historical billing records remain in their original workstream.

## Applying the same checks to transaction costs

The [cost study](../experiments/btc-cost-break-even-v1/README.md) holds signals, FFT decisions and annual passive weights fixed. Its [verifier](../src/agenthon_financial/cost_verify.py) reconstructs trades and cash flows. A separate [saved-result check](../scripts/check_cost_study.py) derives each plotted difference from the two underlying books and replays the numerical brackets. This extends the financial verification method above. The experiment adds no learned strategy, fitted threshold or model evaluation.

## Weekly allocation verification

The [allocation books](../src/agenthon_financial/allocation_books.py) reuse the original Sunday signal, Monday fill and post-cost allocation solver. The [independent replay](../src/agenthon_financial/allocation_verify.py) reconstructs all five accounts from dated quotes and checks the inactive reserve at each close. Two independent implementations of the paired bootstrap preserve that reserve through every sampled path. The [exhibit audit](../scripts/check_allocation_exhibit.py) traces the public chart and comparators back to observed books. This extends Agenthon’s separation of execution and independent financial checks. No paper forecasting model or LLM repair was used in this allocation study. [Report](../reports/btc-weekly-allocation-v1/README.md)

## A possible MES replication

First qualify licensed, timestamped trades and executable quote proxies by individual contract. Document exchange sessions, holiday schedules, overnight breaks, time zones, daylight-saving transitions and the point at which each settlement was observable. Prespecify a contract selection and roll rule, identify roll trades by contract, and keep any adjusted signal series separate from actual fill and settlement prices.

Implement contract multiplier and tick rounding, integer lots, daily variation margin, collateral interest, margin requirements, commissions and two-sided roll costs. Use a capital-matched, continuously rolled passive benchmark. Independently reconcile synthetic long, expiry, roll and margin cases before authorizing any historical experiment. Venue terms, data rights, source coverage, a futures ledger and a new protocol are outstanding. This release evaluates BTC spot only.
