# What can the numerical verdict settle on its own?

Across the twenty private starting programs, a deterministic rule preserved all ten correct programs and repaired all ten defects. The rule kept the original choice when every numerical check passed. On any failed check it selected the only other permitted rule for that operation.

| Outcome on the frozen inputs | Count |
|---|---:|
| Exact repairs among initially defective programs | 10/10 |
| Initially correct programs preserved | 10/10 |
| Regressions among initially correct programs | 0/10 |
| Final programs matching the independent rule and numerical output | 20/20 |

Each of ten financial operations contributed one clean program and one defect. The procedure saw the starting rule, its permitted alternatives and the same numerical verdicts available to the feedback condition. Scoring used a separate implementation with exact rational arithmetic. It checked all 40 verdicts, reconstructed the final outputs and compared each selected rule with the private reference. No model was called. Each program was counted once. [Aggregate receipt](result.json) · [Correction procedure](../../scripts/evaluate_feedback_reference.py) · [Independent arithmetic](../../scripts/verify_feedback_references.py)

**Interpretation.** On these inputs, a failed check fully resolved a two-rule choice. The frozen model pilot can measure whether a model uses or disregards such informative feedback and whether it damages an already correct program. General autonomous debugging requires evidence from tasks with competing causes and plausible alternative repairs. The separate twelve-program settlement study illustrates this distinction: a missing fee and an incorrect fill price could produce the same discrepancy. [Worked transaction](../workflow-lab-supplement-v1/README.md) · [Frozen paired comparison](../../experiments/feedback-pilot-v1/protocol.md)

To test the method on public fixtures, use Python 3.12 or later from the repository root:

~~~sh
python3 -m unittest discover -s tests -p test_feedback_deterministic_reference.py -v
~~~

A steward with the original private packet can regenerate the aggregate receipt. Set QUANT_PILOT_PRIVATE to the directory holding the committed evaluation inputs and references. Use a new output path.

~~~sh
python3 scripts/evaluate_feedback_reference.py --private-dir "$QUANT_PILOT_PRIVATE" --out reference-replay.json
cmp reference-replay.json reports/feedback-deterministic-reference-v1/result.json
~~~

The public tests exercise malformed or incorrect feedback, incorrect repairs, ambiguous numerical outputs and changes to committed inputs. Repeating the exact twenty-program calculation requires the private packet.
