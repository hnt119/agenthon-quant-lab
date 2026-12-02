# Agent Workflow Lab 1.0.0 research artifact qualification

The candidate ZIP contains the frozen public settlement tasks, controller, scoring, cases, plots, timing and independent checker. The ordinary Quant Lab Python distribution remains at 0.5.0. The ZIP is prepared for review. [Machine-readable receipt](workflow-lab-1.0.0.json) · [Study findings](../../reports/workflow-lab-v1/README.md)

| Identity | Value |
|---|---|
| Protocol and task roster | f3f33acbfcab57ac1ef7fa2e85e0a2c56e360605 |
| Implementation used for capture | cdc485214978ffb07c2dbbd2f8d12b1e7dac9c5e |
| Committed research archive inputs | b9f56bce181592c26cd3ba478213b80044540652 |
| ZIP SHA-256 | f9db6495acebaa6db237ad8c73921f20c24873c3a29612782ee64265ec594faa |
| ZIP size and contents | 813,964 bytes, 38 committed files and one generated manifest |

## Reproduce from a clean Git checkout

~~~sh
git clone https://github.com/hnt119/agenthon-quant-lab.git
cd agenthon-quant-lab
git switch --detach b9f56bce181592c26cd3ba478213b80044540652
python3 -m workflow_lab run --out runs/workflow-fresh
python3 -m workflow_lab.check runs/workflow-fresh
python3 -m workflow_lab replay --from reports/workflow-lab-v1 --out runs/workflow-replay
python3 -m workflow_lab.build_artifact --revision b9f56bce181592c26cd3ba478213b80044540652 --out ../agenthon-workflow-lab-1.0.0.zip
~~~

Use Python 3.12 or later and fresh output paths. Build in a directory with regular, writable parent directories. Check the ZIP's SHA-256 before extraction. [Archive inventory and extracted execution](../../research/workflow-lab/artifact.md)

## What was exercised

- Two builds from committed Git objects produced identical ZIP bytes. Each extracted file matched its manifest hash and source file.
- On macOS arm64, a fresh Python 3.12 virtual environment created without pip ran all 36 focused tests from the ZIP. Fresh scripted runs also passed on CPython 3.12.7 and 3.13. Each produced the same six deterministic artifacts as the saved evaluation: observations, scores, summary, public records, SVG and report. Check the machine-readable receipt for exact versions and hashes.
- The separate replay reproduced all nine saved artifact hashes, including original timings and the capture receipt. Fresh invocations record their own timing, environment and invocation receipt. The study ran from a directory with no Git checkout, using an empty executable search path and no provider credentials. Only packaging tests needed Git for their temporary fixtures.
- Independent arithmetic replay checked all 36 final method records, action precedence, five intermediate states, transfer grades, family counts, public exports and 36 timing records. A changed WF05 cash balance and an existing output directory were rejected. The full source suite ran 231 tests. 230 passed and the existing hosted-only manual observation-clock test skipped locally.
- A preliminary packaging test exposed the system temporary-directory symlink on macOS. The fixture now discovers the physical temporary directory on each platform. The archive's symlink check remains in force. This surfaced during synthetic tests before the study ran.

The roster contains two designed transaction families and no sampled model completions. Its $0 spend reflects the absence of inference. It has no provider invoice, performance-per-dollar estimate or population confidence interval. The next experiment remains a proposal. [Design and resource requirements](../../research/workflow-lab/programme.md)

## Integration and publication checklist

Use the existing toolkit and website review branches. The standalone archive has its own namespace and keeps the original twelve-settlement inputs at b9f56bce181592c26cd3ba478213b80044540652. The later twenty-program reference and any future model results have separate source records.

After the owner authorizes publication:

1. Recheck the toolkit PR head, effective diff and required checks against the current main. Integrate the reviewed tree and record the resulting commit.
2. Confirm the research tag `workflow-lab-v1.0.0` and its release are unused. Create the annotated tag at the verified integrated commit, preserving the archive's qualified input revision in the tag description and release notes. Stop on any collision.
3. Attach the exact qualified `agenthon-workflow-lab-1.0.0.zip` to a separate GitHub research release. Keep the ordinary toolkit release as the latest package release. Use the [prepared release notes](workflow-lab-1.0.0-release-notes.md), which link directly to immutable public evidence.
4. Download the public asset anonymously. Confirm its byte count and SHA-256 against the table above, extract to a fresh directory and check its content manifest. Give Website Engineer the verified asset URL and evidence links.
5. Website Engineer can replace the candidate sentence with a link to the original twelve-settlement archive, check the actual download, then integrate the reviewed article and verify the deployed route under the applicable website authorization.

The CI artifact has short retention. If its copy expires, use the retained qualified bytes or rebuild from the pinned inputs and require the same digest before attaching anything.
