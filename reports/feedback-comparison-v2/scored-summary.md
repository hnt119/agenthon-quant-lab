# Can numerical feedback improve financial repairs?

This exploratory comparison uses twenty fixed financial programs from ten families, with one correct and one defective program per family. Each condition has three responses per program. The thirty defective assignments and thirty controls per condition are repeated responses to ten underlying cases of each type.

| Model | Condition | Repairs / 30 | Correct preserved / 30 | New errors / 30 | Invalid | Missing | List cost USD | Known latency s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| gpt-6-luna | masked | 28 | 30 | 0 | 0 | 0 | 0.00561010 | 106.759 |
| gpt-6-luna | verifier | 30 | 30 | 0 | 0 | 0 | 0.00552060 | 104.352 |
| gpt-6.2-sol | masked | 30 | 30 | 0 | 0 | 0 | 0.06072200 | 111.986 |
| gpt-6.2-sol | verifier | 30 | 30 | 0 | 0 | 0 | 0.06025200 | 110.980 |

Each starting program has two permitted rules. A separate deterministic reference followed the verdict, repaired ten of ten defects and preserved ten of ten correct originals. These counts come from one pass through the twenty programs. The model comparison measures use of highly informative feedback.

For gpt-6-luna, feedback changed the repair rate by 6.67 percentage points, with a conditional family bootstrap interval of 0.00 to 20.00 points. The ten designed families limit inference.
For gpt-6.2-sol, feedback changed the repair rate by 0.00 percentage points, with a conditional family bootstrap interval of 0.00 to 0.00 points. The ten designed families limit inference.

Settled list-price cost was US$0.13210470; unresolved exposure was US$0.00000000; unused authorization was US$19.86789530. Invoice reconciliation is separate.

The primary comparisons are within each model. The difference between model feedback effects is exploratory. Equal reasoning-setting names do not imply equal internal computation. The financial tasks offer a binary repair choice; conclusions about broader debugging require tasks with competing causes and several plausible repairs.

The complete public JSON contains per-family effects, paired conditional intervals, failure counts and resource summaries. Input commitments and scoring identities permit a steward with the private packet and original capture to regenerate the analysis. Private values and model replies are excluded from this projection.
