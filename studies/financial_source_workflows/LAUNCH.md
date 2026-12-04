# Inspect the closed comparison

The final campaign completed all 104 assignments. Use the [public reproduction commands](../../reports/financial-source-workflows-v3/README.md#reproduce-the-public-grades) to verify the observed results with no model access. The two earlier development runs are closed. This terminal launcher selects only the final registration. It verifies the prior private ledgers, project identity, both model permissions, current tariff and local inputs before spending. A new directory records the term-deposit smoke and, if all eight assignments deliver an eligible final, the registered 96-assignment evaluation. Any uncertain dispatch stops the campaign. An existing directory prevents a second launch. [Offline qualification](final_wire/README.md) · [Earlier outcomes](operations/invoice-smoke/README.md)

With the [pinned upstream environment](upstream/INTEGRATION.md) activated and the matching Docker image installed, run these commands from the repository root. The first two commands read local state.

~~~sh
python -B studies/financial_source_workflows/study.py check --registration-sha256 640967d0289a2afaa2903d6b33599277af1c22afc2853fd12c75c28f5eaab7f6
python -B studies/financial_source_workflows/study.py status
~~~

The command below is the historical launch record. Its ledger already exists and prevents a repeat. The $20 ceiling includes the previous exposure. Each model generation requires a pre-dispatch count and cost reservation. The tariff expires on December 9, 2026 at 23:59:59 UTC.

~~~sh
python -B studies/financial_source_workflows/study.py run --cumulative-usd 20 --registration-sha256 640967d0289a2afaa2903d6b33599277af1c22afc2853fd12c75c28f5eaab7f6
~~~

After closure the reviewer can compare saved provider bodies and final source files with the independent references. From the study directory:

~~~sh
capture="$HOME/.local/share/agenthon-quant-lab/financial-source-workflows-v3"
python -B -m provider.audit "$capture/gateway/gateway.sqlite3"
python -B analysis/replay.py capture --manifest benchmark/private_manifest.json --benchmark benchmark --records "$capture" --output /tmp/financial-source-results.json
python -B analysis/replay.py replay /tmp/financial-source-results.json --output /tmp/financial-source-replay.json
~~~

Use fresh output files. The last two commands regrade Python only inside the qualified Docker image. Review the public projection before publication. It carries submitted financial source, grading outcomes, operational statuses and numerical usage. The private capture stays outside Git.
