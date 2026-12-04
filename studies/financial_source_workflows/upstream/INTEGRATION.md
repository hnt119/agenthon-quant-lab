# Official SWE-agent integration qualification

Source acquired read-only from https://github.com/SWE-agent/SWE-agent at
`3ea751c087f32b16e039a2233dd6eefecef325d5`; its declared version is 1.1.0 and
its LICENSE is MIT. Keep its copyright and permission notice with any redistributed
substantial portion. Official SWE-ReX inspected at
`5c995c365dfb1fd5bc56fda688be5d8538f9931f`, declared 1.4.0, also MIT.
Installed SWE-ReX is the PyPI 1.4.0 distribution (not an asserted Git identity).
`requirements-resolved.txt` captures the task-private Python 3.12 environment.
No global Python environment was changed. Both upstream checkouts remain unmodified.

## Executed evidence

`control_loop_smoke.py` ran official `DefaultAgent.run`, `setup`, four `step`s,
`FunctionCallingParser`, native tool/action/observation history, trajectory and
submission. `control-loop-receipt.json` records the result. Scripted responses
were view, replace, fixed-test callback, submit. This initial receipt uses an
in-memory backend: it proves transport and control-loop integration, not native
editor execution, financial test execution, model quality, latency or billing.
The later shared isolated-worker check now supplies those separate receipts:
`isolated-receipt.json` and `isolated-native-trajectory/1230e6.traj` record actual
native view → fixed test → official string edit → fixed test → submit. The
standalone development project is excluded from scored assignments. Both tests
executed in the shared ephemeral container; the fee-sign test initially failed,
then both tests passed. Independent isolated numerical observations returned USD
801 before and USD 799 after for USD 1,000 cash, USD 200 purchase and USD 1 fee;
the correct result is USD 799, so cash error fell from +USD 2 to USD 0. Five
scripted responses were used. There were zero provider calls, zero model-quality
observations and zero spending.

## Integration API

Import `official_bridge` with the private venv. Call
`run(callback, backend, snapshot, issue, output_dir, max_calls=6)`.

- `callback(messages, tool_schemas)` receives native OpenAI-compatible messages
  using the actual upstream `LiteLLMModel._history_to_messages` converter. It
  returns `{'message': ..., 'tool_calls': [...]}`. All native model queries and
  format requeries use this callback. The coordinator must reserve and settle the
  same common budget and enforce 6656 input/2304 output tokens, six generated calls,
  no provider retries, and no unknown-cost-as-zero inference.
- `backend(argv)` accepts only editor view/string replacement or `run_tests`.
  No command string is executed by a shell. `snapshot()` returns frozen relative
  editable-source names mapped to text. Model-selected arbitrary shell is absent.
- `workspace_backend(workspace)` maps the above to `native_editor(argv)` and
  `test(snapshot())`; a ToolResult's `.text` is extracted.
- `call_native_editor(sandbox, files, argv)` builds the pinned editor payload and
  calls `sandbox.isolated(payload, job='editor')`. The sandbox must run
  `editor_worker.handle(payload)` **inside** the isolated worker. Never call it
  in the host process.

The trusted editor helper verifies exact SHA-256 of the upstream editor and
registry, materializes allowlisted Python sources in `/workspace`, uses
`subprocess.run([python, official_editor, *argv])` without a shell, disables
filemap/linter, and returns source text. It rejects directory views, host paths,
creation/insertion/undo, altered file sets and excessive source sizes. The host
must additionally retain its original editable set and atomically apply validated
returned files. The helper requires only Python stdlib plus exact pinned official
editor and registry text, transported from the checkout; there is no implicit
package install inside the evaluated container. Retain the upstream MIT notice.

## Explicit adaptations and limits

This is the real pinned SWE-agent control loop with a constrained financial
integration, not the stock unrestricted default configuration. The upstream
ToolHandler shell installer and shell-derived state are replaced by in-process
setup/state. Native schemas, parser, control loop, history, observations, error
handling, patch detection and submission remain. `str_replace_editor` executes
the actual official script when the shared worker backend is connected. Its
supported operation set is restricted to file view and unique-string replacement.
The fixed `run_tests` tool is an added benchmark-specific tool. The native
submission shell command is mapped to virtual diff collection; no Git command is
executed against a host project. No live LiteLLM provider object is constructed.
Native cost counters are default control-loop bookkeeping, never a cost receipt.

All evaluated unit tests must use the same coordinator hardened ephemeral
container as the other methods: no network, credentials, writable host mounts,
Docker socket or privilege; source supplied over stdin and private disposable
files only; fixed public tests and separate private grading. The bridge itself
never executes candidate Python. Scripted replies are engineering evidence only.

## Two inspected runtime approaches

1. Official Docker/SWE-ReX: Docker Desktop was initially absent from its socket.
   After the coordinator started the existing app, scoped read-only inspection
   observed Docker 29.9.1 and existing images. No new service/install was initiated
   by this worker. The default SWE-ReX Docker deployment publishes port 8000 and
   controls an HTTP RemoteRuntime. Adding `--network none` alone is incompatible
   with that transport. The chosen in-process bridge avoids its shell installer
   and TCP dependency, while retaining actual SWE-agent loop/editor code.
2. Existing trusted VM: official SWE-ReX has LocalDeployment/LocalRuntime and
   RemoteDeployment. A preprovisioned offline disposable Linux VM with no host
   shares/credentials could qualify a scripted native-loop/editor/test run after
   exact version/tool/dependency checks. LocalDeployment on this macOS host is
   not isolation and was not used. No Colima profile/binary, Lima or Tart VM was
   found in the inspected standard paths; no VM was provisioned. RemoteRuntime
   alone does not establish network isolation. No offensive or escape testing,
   network probes, cloud provisioning or inference was performed.

## Reproduce outside the temporary checkout

1. Obtain the official upstream source into an external source directory and
   check out commit `3ea751c087f32b16e039a2233dd6eefecef325d5`. For example,
   clone `https://github.com/SWE-agent/SWE-agent.git`, then use
   `git -C "$SWE_AGENT_SOURCE" checkout 3ea751c087f32b16e039a2233dd6eefecef325d5`.
2. Create an isolated Python 3.12 environment. Install `requirements-runtime.txt`
   and install that upstream checkout editable with
   `python -m pip install --no-deps -e "$SWE_AGENT_SOURCE"`. This bridge resolves
   tools through the installed upstream `REPO_ROOT` and rejects any other Git head.
   The complete observed environment remains in `requirements-resolved.txt`; its
   editable Git entry records the observed source identity. The runtime list
   omits that entry so an external pinned checkout can be selected explicitly.
3. Keep this integration directory alongside the common `isolated_workspace.py`,
   `docker_worker.py` and methods package (or supply their directory via the
   explicit argument). Preload the exact official Python image recorded in the
   isolated receipt. Do not replace the shared sandbox with host execution.
4. Run `python qualify_isolated.py --workspace-root "$COMMON_WORKSPACE_ROOT"
   --output "$OUTPUT_DIR/isolated-receipt.json"`. The development package is
   resolved beside the script; the workspace implementation directory is external.
   Neither the script nor bridge hardcodes the original private temporary path.

This qualification confirms the constrained official integration works; it does
not establish equivalence to stock unrestricted SWE-agent or any comparative
financial repair performance. The real study must retain these adaptations in its
method label and use the common dispatch ledger for all costs.
