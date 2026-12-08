# Research archive

[Follow an idea from its original paper to a checked result and reproducible artifact](process/README.md).

The Agent Workflow Lab connects each of the twelve primary papers to an implementation, measured evidence or a specific open requirement. Its first executable studies cover financial correctness, bounded repair and intermediate diagnosis. [Paper audit](workflow-lab/paper-audit.md) · [Study report](../reports/workflow-lab-v1/README.md) · [Original programme and proposals](workflow-lab/programme.md) · [Completed financial source-repair comparison](../reports/financial-source-workflows-v3/README.md) · [Isolated execution-feedback study](../reports/authored-failure-feedback-v1/README.md)

[Start with the five-year BTC research example](../examples/btc-study/README.md).

Quant Lab’s first independent research study follows three authored backtest errors from the first wrong entry to the resulting portfolio ranking. [When do backtest errors change an investment conclusion?](../reports/backtest-error-conclusions-v1/README.md)


[`papers.json`](papers.json) is the canonical selected reading list: twelve primary-source records with original short summaries, relevance, limitations and decisions. Titles, authors and dates were checked against linked arXiv or proceedings metadata on 14 November 2026. Summaries use the primary abstracts; this is not a new systematic literature review or a reproduction of the papers.

| Topic | Records |
|---|---|
| Constrained workflows and repair | Agentless, AlphaCodium, CRITIC |
| Diagnostics, tool use and memory | LDB, ReAct, Reflexion |
| Relevant repository context | RepoCoder, RepoGraph, Repoformer |
| Candidate selection | CodeT |
| Spectral hypotheses | FITS, FAN |

The `year` follows the linked source's first arXiv publication or conference publication, as identified by `year_basis`; verified venue years are separate. `adaptation_status` describes the current Quant Lab relationship. An `implemented` status records only the stated local mechanism adaptation; it does not mean a paper reproduction. The public projection retains `implementation_scope`, its review date and the explicit paper-reproduction flag. Primary metadata dates remain separate. ReAct observation/revision, CRITIC-style public feedback and LDB-inspired checkpoints now have bounded implementations in the scripted settlement demonstration. Historical on/off debugging and later model evidence are reconciled in [what Team 166 actually compared](process/agenthon-comparisons.md). The [completed two-model binary-rule comparison](../reports/feedback-comparison-v2/README.md) measured Luna at 28/30 versus 30/30 defective assignments and Sol at 30/30 in both conditions; every arm preserved all 30 clean assignments. Its 240 generations settled at $0.1321047 in registered list prices, with invoice cost unavailable. The binary choice and deterministic 10/10 repair baseline limit the interpretation. The [completed matched comparison](../reports/matched-financial-repair-v2/README.md) tested inspection and diagnostic ambiguity. The [source-repair comparison](../reports/financial-source-workflows-v3/README.md) then required the models to write Python on twelve starting projects.

Use `experiment_ids` to follow a mechanism into the experiment registry. FITS studies interpolation in the frequency domain. FAN learns to normalize and forecast changing frequency components. The original Agenthon spectral-triage proposal remains **NOT_RUN**. The completed BTC experiment used the entropy of 64 trailing returns to decide whether to act on positive momentum. Both paper models remain untested in Quant Lab. [FITS paper](https://arxiv.org/abs/2307.03756) · [FAN paper](https://proceedings.neurips.cc/paper_files/paper/2024/hash/37c6d0bc4d2917dcbea693b18504bd87-Abstract-Conference.html) · [Experiment registry](../experiments/experiments.json)

[Dated discrepancies in backtests](../reports/dated-discrepancy-v1/README.md) connects a missed BTC sale fee to a registered paired agent study on fresh synthetic programs. The public rehearsal uses scripted answers.

The [independent research synthesis](../reports/independent-research-v1/README.md) follows a development repair from the submitted ledger to its written investment claims. It includes a deterministic repair reference, a reusable financial checker and a separate retrospective transfer to 59 later BTC sessions.

## Repository-level repair

Team 166 used its own bounded tools. Quant Lab’s later source-repair comparison ran the upstream SWE-agent 1.1.0 control loop, history, editor and submission within a restricted financial workspace. It compared that system with direct repair and local ReAct and Self-Debugging adaptations. Luna’s native workflow repaired all six defects. The original analysis counted two missing finals. Applying the written rule recognized one retained correct program, leaving one absent final. The separate standard-library diagnostic leaves those scores unchanged. SWE-bench is a separate issue-resolution benchmark. Quant Lab’s twelve financial projects are independently authored. [Study and replay](../reports/financial-source-workflows-v3/README.md) · [Pinned integration](../studies/financial_source_workflows/upstream/INTEGRATION.md) · [SWE-agent paper](https://arxiv.org/abs/2405.15793) · [SWE-bench paper](https://arxiv.org/abs/2310.06770)

## Follow a historical decision into the current workflow

| Archive record | Observation or proposal | How to inspect its relevance today |
|---|---|---|
| `typeerror-trial2-20260928`, linked to `critic-2023` and `ldb-2024` | All five files were produced, yet 13 of 35 trade-accounting checks failed. | Historical runs check cash, shares, execution timing and fees against the observations. Read the actual check results in `run.json`. |
| `publication-ownership-20260921`, linked to `alphacodium-2024` | One of two synthetic publication controls failed after the output was computed. | Examine the completed run record, validated results and input hashes before packaging a run. |
| `r72-full86-stop-20261027`, linked to `critic-2023` | Two attempts failed, 84 units were unrun, and a full-roster score was unavailable. | The report records unavailable source/calendar checks alongside executed checks. A saved failure can be inspected using `explain`. |
| `proposed-spectral-triage`, linked to `fits-2023` and `fan-2024` | The staged spectral comparison remains unrun. | The price example evaluates predefined daily portfolio rules. Spectral forecasting and feature selection remain separate research proposals. |
| `btc-financial-research-v1`, linked to the same papers | The entropy gate reduced BTC exposure and after-cost return in the five annual evaluation folds taken together. | Inspect the [frozen gate and fit](../experiments/btc-financial-v1/protocol.json) and the [measured outcomes](../reports/btc-financial-v1/README.md#costs-delay-and-the-negative-fft-result). |

Use an ID as a local search term, for example `archive experiments typeerror-trial2-20260928 --json` or `archive papers critic-2023 --json`. These links trace design decisions. The original diagnostic cases have different data, providers and evaluation criteria from the Bitstamp portfolio example. [Experiment records](../experiments/experiments.json) · [Historical workflow](../docs/historical-workflow.md)

The three historical notes are represented by source paths and hashes in `source_notes`. They remain in the original local repository. PDFs, full paper text, competition solutions, grader material and raw captures are not copied. The shortlist is intentionally selective; omission does not imply that an unreviewed proposal was false or tested.
