# Reproduce the Agent Workflow Lab artifact

Artifact version 1.0.0 contains the first offline financial workflow demonstration. The three case studies compare execution with financial correctness, scripted revision with public verifier feedback, and final-output diagnosis with intermediate-state diagnosis. The recorded outputs describe the frozen deterministic policies. Their success rates do not measure a language model.

Use Python 3.12 or later. The artifact runs with the standard library. It does not require pip, a provider account, a container, a source checkout or credentials. The typed interpreter accepts the fixed data-only program declaration recorded in the protocol. It provides no Python or shell execution surface.

## Build from committed source

First commit the complete implementation, protocol, reports and research documentation. Use that full commit identity when creating the ZIP. The builder reads Git objects at that revision, including the recorded observations and timing file. Changes in the working directory and untracked files do not enter the ZIP.

~~~sh
python3 -m workflow_lab.build_artifact \
  --revision <full-source-and-results-commit> \
  --out /absolute/path/agenthon-workflow-lab-1.0.0.zip
~~~

The output path must be new, have existing nonsymlink parent directories and sit outside Git metadata. The builder reports the ZIP SHA-256, revision, size and member count. A repeated build from the same commit has identical ZIP bytes. The manifest inside the archive lists every source member and its digest.

The ZIP includes these committed public files:

- The workflow_lab Python modules and frozen experiments/workflow-lab-v1 protocol and cases.
- The reports/workflow-lab-v1 observations, timings, capture receipt, scores, summary, public visualization records, matrix figure, technical report and invocation record.
- The workflow-specific tests, research audit, programme, manuscript outline, overview and this artifact guide.
- The MIT software license and three existing standard-library record/resource modules used by the workstream.

The builder admits only regular files from its explicit path rules. It limits individual files to 4 MiB, total source content to 32 MiB and source members to 256. Sorted ZIP members use a fixed 1980 timestamp, normalized regular-file permissions and stored bytes. Frozen BTC inputs and results, competition material, private evaluation packets, provider ledgers, installed environments and unrelated files are outside the rules.

## Exercise the extracted artifact

Extract the new ZIP into a fresh directory and enter its agenthon-workflow-lab-1.0.0 folder. Choose separate writable output locations for every invocation.

~~~sh
python3 -m unittest discover -s tests -p 'test_workflow_*.py' -v
python3 -m workflow_lab replay \
  --from reports/workflow-lab-v1 --out ../workflow-replay
python3 -m workflow_lab run --out ../workflow-fresh
python3 -m workflow_lab.check ../workflow-fresh
~~~

The replay copies the recorded declarations, feedback and measured timings, independently grades the programs and regenerates the published figure, table and public exports. It verifies that each regenerated principal artifact has the recorded bytes. Its new invocation receipt identifies the replay's current environment and clock.

The fresh run applies the frozen scripted policies again and measures fresh local timings. It provides an additional execution check of the same declared controller and tasks. Its timing records and derived timing display can differ from the archived ones. Its invocation has a new clock and environment. A directory extracted from this ZIP has no Git checkout identity; the capture receipt and artifact manifest retain the recorded source revision and hashes. Neither replay nor a new scripted run creates a fresh model experiment.

Open reports/workflow-lab-v1/README.md for the archived interpretation and artifact-manifest.json for the public source inventory. The new replay and run folders each hold their own reports and invocation record. Preserve those records as generated.

## Rights and research scope

Agenthon Quant Lab's MIT license covers its authored software and the new authored synthetic fixtures, records and explanatory material in this artifact. Keep LICENSE when redistributing them. The research audit summarizes and links primary papers and official repositories. Paper texts and third-party implementation source are excluded from this ZIP. Any linked external artifact retains its own terms.

The financial cases are authored synthetic spot-accounting tasks. They use a declared flat per-fill fee and absolute adverse slippage per unit, fractional holdings and a later valuation mark. These small contracts provide an independently checkable controller demonstration. They do not estimate market profitability or establish the effectiveness of CRITIC, LDB or any other complete paper architecture.

The artifact is prepared for review. Creating its ZIP does not publish a GitHub release, register a DOI or submit a paper. A separate owner authorization governs any public artifact release.

The ZIP contains the standalone lab. Links to broader historical material can be followed in the full Git checkout at the manifest revision. The packaging unit tests construct a disposable Git repository and require Git. The study runner, independent checker and replay work from an extracted archive without Git.
