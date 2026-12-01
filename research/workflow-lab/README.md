# Agent Workflow Lab

When a financial program finishes, what establishes that it did the right calculation? Quant Lab's four BTC studies rely on independent accounting checks. This workstream applies the same principle to the programs and repair workflows themselves.

Twelve small public spot settlements exercise purchases, sales, fees and adverse execution. All twelve provisional programs ran. Five returned the right balances on the supplied transaction, but only two passed every check across that input and five separate transfer fixtures. The difference matters when a program handles today's zero-fee example correctly and silently mishandles the next fee. [Case study and task matrix](../../reports/workflow-lab-v1/README.md)

## Follow one transaction

In WF05 the program starts with $1,000 and eight units. It buys four at $100.50 and owes a $2 fee. Cash should move from $1,000 to $598 before the fee and to $596 after it. The provisional program stopped at $598. The public wealth check spotted the $2 imbalance. Omitted slippage would have produced the same discrepancy, so the declared revision rule selected the execution-price field, which was already correct. The fee defect survived. Intermediate checks located the first mismatch at settled cash. [Recorded inputs, decisions and trace](../../reports/workflow-lab-v1/public.json) · [Independent financial scores](../../reports/workflow-lab-v1/scores.json)

Across both families, the informed and masked revision rules each had one edit opportunity on the same starting declarations. Three pairs succeeded only with informative feedback and one only under masking. Both rules preserved the two valid controls. The rules encode different responses to the information they receive. This comparison measures the consequences of those authored choices. Establishing how a model responds requires a separate experiment. [Protocol](../../experiments/workflow-lab-v1/protocol.json) · [Measured component and whole-task outcomes](../../reports/workflow-lab-v1/summary.json)

## From controller to evidence

~~~mermaid
flowchart LR
  R[Public inputs and typed program] --> C[Direct or bounded revision]
  C --> O[Sealed observations and timing]
  O --> G[Independent financial grader and transfer fixtures]
  G --> S[Task scores and public exhibit]
  O --> V[Separate arithmetic replay]
  S --> V
~~~

The [controller](../../workflow_lab/controller.py) accepts two enumerated financial operations and decimal inputs. The [capture phase](../../workflow_lab/capture.py) measures each policy on its own copy of the same provisional. It passes only final balances to final-only diagnosis. The runner writes and hashes every disclosure and final answer before importing the [trusted grader](../../workflow_lab/grading.py). A [second implementation](../../workflow_lab/check.py) reconstructs the financial transitions and audits the frozen rule, scores and exports. Its arithmetic is independent of the controller; it intentionally reuses the trusted scoring contract. These import and data boundaries are auditable for the maintained scripts. An unrestricted external agent with access to the public repository could read the transfer fixtures. Any future blind model study needs new isolated tasks and a restricted tool gateway.

## Reproduce the study

Use Python 3.12+ from the Git source of this research artifact. All study operations use the standard library. The published Quant Lab 0.5.0 package continues to supply the four financial study commands.

~~~sh
python3 -m workflow_lab run --out runs/workflow-fresh
python3 -m workflow_lab.check runs/workflow-fresh
python3 -m workflow_lab replay --from reports/workflow-lab-v1 --out runs/workflow-replay
~~~

Open the new folder's README.md. Fresh runs execute the scripted policies. Replays grade the recorded programs and rebuild the reports with their recorded timings. A new directory is required for each command that writes outputs. No live model entry point is provided in this workstream. [Versioned archive instructions](artifact.md) · [Paper-to-implementation audit](paper-audit.md) · [Prioritized research programme and resource proposal](programme.md) · [Manuscript outline](manuscript.md)

## Scope of the evidence

Each case has twelve checks on each of six inputs. The 864 checks per arm reflect twelve tasks and include related assertions. Two deliberately constructed financial families provide no defensible population uncertainty interval. Zero model calls and zero tokens make outcomes per provider dollar undefined. Elapsed times measure local execution of these small policies. The separate 72-case controlled-model study retains its independent human-adjudication requirement. [Family results, limitations and local timing](../../reports/workflow-lab-v1/README.md#resources-timing-and-reproducibility)

[Qualified archive, exact Git commands and verification receipt](../../docs/research-artifacts/workflow-lab-1.0.0.md)
