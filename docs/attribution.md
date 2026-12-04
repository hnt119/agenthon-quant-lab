# Attribution and material boundaries

## Team work and individual contributions

Four Sigma (Team 166) built and submitted the Agenthon 2026 Track 1 coding agent. In the participant repository, commits `2cafee25dd70cbf0382363e297ad9960dac3b123` and `508611eb4a4a2a72a5f120428953de138210268d` credit Yixuan Huang with the Docker agent baseline, tested repair and output isolation, and response diagnostics and evaluation cohorts. The competition submission and its scores belong to the team. [Competition format](https://github.com/Agenthon-2026/track1-coding-public) · [Archived team evaluations](../experiments/experiments.json)

The participant archive records a development score of **0.2674** for submission 983167 (R29). The team describes its development score as a top-ten score level. The preserved score receipt does not establish a final development rank. A separate local evaluation of R29 passed **22 of 86** whole tasks across the public roster. Four Sigma scored **0.0357** in the Track 1 final, the fifth distinct score among 61 teams. The organizer ranked equal scores by upload time and placed the team **47th of 61**. The public experiment record preserves the available score provenance and the unknown per-task outcomes of the official submission. [R29 evidence](../research/process/agenthon-comparisons.md#direct-generation-and-repair) · [Organizer’s final leaderboard](https://www.agenthon.net/#lb-t1-p2)

After the competition, Huang developed the installable research toolkit, the independent cash-and-holdings checks, and the controlled experiments on repairing financial Python programs. The Python package, portfolio and public research archive document this subsequent work. [Financial workbench and verifier](financial-workbench.md) · [Source-repair experiments](../studies/) · [Reporting and independent reproduction](../reports/authored-failure-feedback-v1/README.md#evidence-and-offline-reproduction)

## Software, data and research materials

The original participant repository `agenthon-track1-agent/LICENSE` (owner-held historical source) contains the MIT license with copyright “2026 Agenthon Team 166 contributors.” Numerical/API patterns were inspected there; any adapted participant code retains that notice in [this repository's license](../LICENSE). This observation is of the local license file, not an independent authorship audit of every historical artifact.

The official `track1-coding-public` kit, revision `81e3e072f8d93ecbddc5915e38710a6cce61313c`, has a root `LICENSE` headed “Attribution-NonCommercial 4.0 International.” Its AGENTS instructions also establish the public/private benchmark firewall. Organizer tasks, data, checkers, answers and canaries are not bundled or relicensed here. Existing source dependencies were inspected to choose ordinary numerical tooling; the benchmark's full sandbox requirements are not copied into the new runtime.

The v0.1 and v0.2 hand-checkable fixtures are independently authored synthetic data. The separate Q2 2025 historical sample adapts the API-collected portion of Bitstamp BTC/USD minute data, github.com/ff137/bitstamp-btcusd-minute-data, under CC BY 4.0. The fixture notice records the exact source, extraction, changes and required credit. [Bitstamp data notice](../examples/data/bitstamp/README.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The frozen 2017–2024 BTC study uses Zielak’s *Bitcoin Historical Data*, Kaggle version 706, normalized by ff137. Its daily extract, derived portfolio tables, paths and data-derived reports carry CC BY-SA 4.0. Public projections retain credit, transformation details and the license. [Study source and changes](../experiments/btc-financial-v1/README.md#attribution-and-redistribution) · [Distribution notices](../DATA-NOTICES.md)

User-supplied data remains subject to its own source terms; supplying a file does not establish redistribution rights.

NumPy, SciPy and PyArrow remain separately licensed dependencies installed through the package manager. No third-party library source is vendored. Research papers and historical notes are linked, not republished. Agenthon is used to describe project provenance; the new repository does not claim organizer endorsement or official competition status.

Excluded from the new repository: credentials, team claim/proof material, submission ZIPs, raw private captures, evaluator/grader/reference material, canary mappings, generated competition answers and bulk archived outputs. Historical receipts remain in the original repository. The extraction does not rewrite those receipts, change the qualified release, or authorize a submission.
