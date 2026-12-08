# Research documentation: independent first-reader exercise

This was an **agent-simulated usability review**, not human testing. The reviewer started from the README at `0800d693350c74cad524302d86ad589accda78d5` in a separate clone, then revisited the three tasks at documentation revision `db5fe9f4e8d6dbab34b68a1ee2f1e6f841be6710`. Only public source and evidence were inspected. No model requests or private cases were used. [Machine-readable observations](receipt.json).

## Researcher: reproduce performance and uncertainty

README → investment report → offline reproduction led to `scripts/btc_financial.py verify` and `quant-lab btc-study`. Both exited 0. The verifier checked 36,540 portfolio-date records and 120 summaries. The generated report and metrics showed $39,414 momentum versus $70,715 passive ending wealth from $10,000; the predictive interval was −9.6 to +49.5 bp and the net-Sharpe-difference interval was −0.980 to +0.265. Both include zero. Eight financial artifacts matched the frozen bytes. The final documentation revisit reran the installed source CLI successfully.

## Financial engineer: diagnose a supplied book

Initially the reusable checker required following the research synthesis. The revised README links it directly and provides a complete runnable command. That exact command, using `python3.12` and no package-specific interpreter, exited 1: January 9 active equity was $9,682.681693961888 versus required $8,682.681693961888. The receipt abstained and returned no financial leaders despite unchanged diagnostic rankings. The clean example exited 0 and reconciled 28 account-date rows, with passive leading both metrics.

The revised guide matched all 28 example rows, including seven trades and 21 no-trade rows. Decisions were at midnight on every evaluation date; active information time and preceding signal date matched the stated clock. No-trade rows retained a raw quote and zero fee/quantity, with null fill/execution time; passive drift targets were null. Changing a timestamp from literal `Z` to an equivalent offset, or replacing a no-trade null fill with zero, each caused exit 1 and abstention. A fresh output filename succeeded; overwrite and missing-parent requests each exited 2. The guide correctly allows ties or undefined metrics; a reconciled book does not necessarily have a strict winner.

## Developer: reproduce agent evidence and a no-call alternative

The corrected workflow checker exited 0: 96 assignments, 95 eligible finals, 91 accepted, four interface rejections and one absent final. Its principal exhibit matched exactly. The independent synthesis command regenerated all 21 artifacts byte-for-byte, including public model-scoring arithmetic and the deterministic reference. The final revisit repeated that command successfully.

The inspected reporting evidence distinguishes two repaired submissions from one incorrect written Sharpe claim. Mechanical readback gets both claims right on those same two submissions; this is not a tested intervention. The separate bounded public reference repaired 15 faulty books, preserved nine correct ones, reported both metric outcomes correctly on 24 supported examples and abstained on four unsupported contracts. Its zero model calls do not establish superiority on unrestricted code repair. Public score reproduction does not independently authenticate provider responses or rerun private paths.

## Initial friction and remaining limits

The first setup attempt failed on restricted package-index connectivity. Retrying the unchanged documented `python3.12 scripts/setup.py` with permitted public-index access succeeded in a fresh checkout-local environment: Python 3.12.7, NumPy 2.5.4, SciPy 1.18.1 and PyArrow 26.0.1. Doctor passed required checks, the actual source-installed CLI ran, and both the eight-artifact BTC and 21-artifact synthesis replays matched. The initial checks had used an already configured numerical environment; these are distinct observations.

The initial README's earlier agent checkout pin was easy to confuse with the newer workflows. The final docs explicitly separate PyPI v0.5.0's four BTC studies, archived agent comparisons at `61f4c31c78a3cfeed8b74025239fa33c74d75102`, and the newer checker/21-artifact source replay at `0800d693350c74cad524302d86ad589accda78d5`. The synthesis also names the output files to open first. No remaining task-blocking navigation issue was observed on the final revision.

The clone transport was local. Anonymous source-download availability, published-wheel installation, other platforms, browser presentation and future investment performance were not assessed. This exercise demonstrates successful execution by one reviewing agent, not measured human usefulness.
