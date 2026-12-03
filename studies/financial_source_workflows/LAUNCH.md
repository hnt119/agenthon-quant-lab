# Run or inspect the registered comparison

The owner authorized one programme on the original Quant Lab project. The original development ledger on that machine is required for paid execution. Readers can run the [offline qualification](README.md#verification-and-reproduction) without that ledger or credentials.

With the [pinned upstream environment](upstream/INTEGRATION.md) activated and the matching Docker image installed, run these commands from the repository root:

~~~sh
python -B studies/financial_source_workflows/study.py check --registration-sha256 ef46a572d0fae898c16076b21d8bbad891f6bf6a476f61801cd90de0634a7a2c
python -B studies/financial_source_workflows/study.py status
~~~

The following command identifies the closed registration. Its existing ledger prevents a second launch. The scored evaluation was never reached. [Saved development outcome](operations/invoice-smoke/README.md)

~~~sh
python -B studies/financial_source_workflows/study.py run --cumulative-usd 20 --registration-sha256 ef46a572d0fae898c16076b21d8bbad891f6bf6a476f61801cd90de0634a7a2c
~~~

The command checks the original smoke's read-only ledger, obtains both model access receipts using the project variables in the terminal and writes to one new private directory. A second invocation cannot repeat an existing assignment. Keep both directories if the programme stops. The status command reads local records without requesting inference.

After closure the reviewer can compare saved provider bodies and final source files with the independent references. From the study directory:

~~~sh
capture="$HOME/.local/share/agenthon-quant-lab/financial-source-workflows-v2"
python -B -m provider.audit "$capture/gateway/gateway.sqlite3"
python -B analysis/replay.py capture --manifest benchmark/private_manifest.json --benchmark benchmark --records "$capture" --output /tmp/financial-source-results.json
python -B analysis/replay.py replay /tmp/financial-source-results.json --output /tmp/financial-source-replay.json
~~~

Use fresh output files. The last two commands regrade Python only inside the qualified Docker image. Review the public projection before publication. It carries submitted financial source, grading outcomes, operational statuses and numerical usage. The private capture stays outside Git.
