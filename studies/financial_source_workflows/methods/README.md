# Bounded financial repair workflow adaptations

These stdlib adapters implement research adaptations, not reproductions of the original published systems and not SWE-agent. They never dispatch a live request themselves, run Python candidates, import candidate modules, execute a shell, or access a filesystem/network tool. The caller owns the bounded transport and isolated workspace implementation.

```python
from methods import Budgets, ModelRequest, ToolResult, run_method

# dispatch(ModelRequest) -> str
# workspace.inspect(path, files) -> str
# workspace.test(files) -> ToolResult(text, passed=True/False/None)
record = run_method('self_debugging', initial_files, dispatch, workspace,
                    Budgets(), task='The public task specification')
```

`initial_files` maps canonical relative `.py` paths to full source strings. The adapter allows edits to those files only. Both workspace methods receive read-only snapshots of the current proposed file set. `test` is the prepackaged financial-test capability; there is no model-controlled test name, test source, command, or execution argument. The caller must implement filesystem containment and isolation and must not execute candidate code in the controller process. `inspect` must inspect only the named current source, never a host path.

## Action protocol

Every model response is exactly one JSON object. No fenced code or surrounding prose is accepted.

- `{"action":"replace","files":{"main.py":"complete replacement source"}}`: atomically replace one or more named existing files; unlisted files retain their current contents.
- `{"action":"patch","edits":[{"path":"main.py","old":"exact unique old text","new":"replacement"}]}`: apply sequential exact-text replacements atomically. Every nonempty old target must occur exactly once at that step. Arbitrary generated source is supported; no predefined repair/edit menu exists.
- `{"action":"keep"}`: keep all current files, including originally correct programs.
- ReAct only: `{"action":"inspect","path":"main.py"}`, `{"action":"test"}`, `{"action":"finish"}`.

Unexpected fields, duplicate JSON keys, unsupported actions, unsafe/unknown paths and oversized sources are rejected. Rejected/missing/failed attempts remain in the record. Patch rejection leaves the entire previous proposal intact. A changed proposal invalidates any previously observed test-pass flag.

## Workflow policy and budgets

- **Direct**: one proposal or KEEP. No workspace inspection/test or result feedback. The single-turn policy intentionally leaves unused shared capacity unused.
- **ReAct adaptation**: bounded action/observation loop with named-source inspection and fixed-test capability. The model may finish before using its ceiling. KEEP is a neutral action and does not implicitly test or terminate the loop.
- **Self-Debugging adaptation**: after each accepted proposal or KEEP, run the fixed financial tests through the supplied isolated capability. Feed the bounded observation into the next model turn. Stop on explicit `passed=True`, or a resource ceiling. Unsupported actions and invalid responses receive protocol feedback but do not trigger tests.

All methods receive identical `Budgets`: maximum model calls, total actions, cumulative model input characters, per-response and cumulative output characters, aggregate source characters and per-observation characters. Each returned model response (even malformed) consumes one action. An automatic Self-Debugging test consumes one additional action; ReAct inspection/test consumes the action already charged for that response. Dispatch failures/missing nontext responses consume calls, are retained, and terminate every method immediately without another request. Malformed JSON responses are observed model outputs and may consume subsequent allowed method turns. Budget values are positive integers. Character budgets are deterministic application bounds, not token or billing estimates.

`ModelRequest` includes method, one-based turn, full prompt and remaining permitted output characters. The transport must enforce its own generation/token limit, timeout and credentials/network policy. This synchronous adapter cannot preempt a callback or prevent a remote provider from overgenerating; an oversized returned response is rejected immediately. Its record retains the bounded prefix, complete character length and SHA-256; full unbounded content is not retained. `output_chars` reports actual returned characters, so a violating callback can yield usage above the ceiling without acceptance. Inputs are checked before dispatch.

`RunRecord` includes final files, attempt records with proposal snapshots, stop reason, actual counters and the shared budget configuration. Each attempt stores raw response or bounded prefix, hash/length, selected action, acceptance/rejection, observation and test-pass metadata. A test passing is limited evidence from the supplied fixed bundle, not proof of correctness. No model observations or empirical performance claims are supplied by this module.

## Offline verification

From the parent directory:

```sh
python3 -m unittest methods.test_adapters -v
```

The tests use string-comparison mocks only. They cover multi-file replacements, KEEP on an originally correct candidate, self-debug feedback/revision, ReAct inspection/testing, invalidated test state, forbidden actions/paths, atomic failed patches, malformed/missing/failed response retention, shared ceilings and output/input budgets. No generated source is executed and no live call occurs.
