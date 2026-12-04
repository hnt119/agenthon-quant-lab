# Controlled source-workflow orchestration

This module plans work and runs exactly one explicit assignment through injected, separately qualified capabilities. Importing it, building a plan and running its unit tests do not invoke a provider, Docker, generated code or a study.

## Schedule

From the study directory (which must be on `PYTHONPATH`):

```
python3 -m runner.campaign plan --output /tmp/financial-source-plan.json
```

The private plan contains 96 scored slots: twelve paired starting projects × `gpt-6-luna`/`gpt-6.2-sol` × `direct`/`react`/`self_debugging`/`swe_agent_official`. An independent development loan project generates eight separate operational smoke slots. Development is excluded from scoring and model/method selection. Slot ordering is deterministic under seed 20261203; assignment IDs do not depend on order. This plan contains private starting truth and host paths. It must never be exposed to a model.

The parent launcher owns environment setup, operational smoke gating, explicit live authorization and evaluation sequencing. This scheduler neither loops over a campaign nor advances to another assignment automatically.

## Run one explicit slot

```
python3 -m runner.campaign run-one \
  --plan /tmp/financial-source-plan.json --assignment ASSIGNMENT_ID \
  --output-root /tmp/financial-source-records \
  --gateway-factory qualified_launcher:make_gateway \
  --workspace-factory isolated_workspace:Workspace --image QUALIFIED_IMAGE
```

The factory is an explicit caller-supplied no-argument function returning the common gateway. No live constructor is called by this module. The gateway receives `.call(model, assignment_id, turn, prompt)` and owns durable request reservation, identity, tariffs, no replay, settlement and uncertainty holds. Six calls is the common ceiling. The runner also enforces the same cumulative input-character and per-response/total output-character ceilings on native and research-adapter arms; a known local ceiling ends as unanswered without another dispatch. Direct repair deliberately uses one call. Framework format requeries consume the same gateway ceiling.

Python interface: `run_assignment(assignment, output_root, gateway, workspace_factory, image, budgets=None, native_bridge=None)`. Workspace construction is `Workspace(project_dir, image)`. Its editable `files`, `inspect`, `test`, `snapshot`, `native_editor` and independent `grade` are supplied by the caller. The isolated workspace—not this scheduler—executes edited Python. The official bridge is imported lazily as `official_bridge`; use the pinned upstream interpreter and import path documented in `upstream/INTEGRATION.md`.

## Records and no-repeat boundary

Outputs are separated into `scored/ID/` and `development/ID/`. The assignment directory and running state are durable before any dispatch. Every request saves the exact prompt before calling the gateway and saves returned text, length and SHA-256 afterward. A preexisting directory is never rerun, even if empty or terminal. Encountering an interrupted running state marks it unknown without dispatch. Provider uncertainty ends the assignment immediately; it is never retried or resumed. These records contain research task source/transcripts and are private unless separately projected for publication.

Completed methods save `initial_files.json`, `method_record.json`, `final_files.json`, final protected visible tests and independent economic grades. Native records include raw message/tool inputs, native trajectory/history, backend events and patch. Native default cost statistics are never billing evidence. `gateway_accounting.json` filters common gateway records to the assignment and retains known settled cost, holds, actual generation-request timing coverage and safe usage fields. Missing or incomplete costs/timing remain null; known settled partial cost is labelled separately.

`analysis_record.json` is written only for scored assignments. A submitted final project failing visible tests retains its economic grade with `all_pass:false`; a missing final is `final_grade:null`. Unknown and unanswered slots remain incomplete for matched analysis. No-final absence is never counted as an economic failure or clean preservation. Initial and final hidden numerical grading are independent of the assigned method. Operational development receives visible-test observations but no hidden economic score.

`method_turns`, gateway-call attempts, observed generation requests and workspace tool calls are distinct. Native completed method steps derive from the returned trajectory; native queries additionally include any format requeries. Gateway ledger observations remain authoritative for actual dispatched generation, monetary totals and latency.

## Offline checks

```
python3 -m unittest runner.test_campaign -v
```

These tests use fake gateway/workspace/native-bridge capabilities only. They test deterministic pairing, private-metadata exclusion, final visibility requirements, native serialization, durable uncertainty, malformed answers, accounting, development separation and no repeat. They do not establish provider access, native acceptance or scientific results.

Real-gateway offline integration (requires the immutable frozen accounting source):

```
ENGINEERING_FROZEN_ROOT=/path/to/frozen/source python3 -m unittest runner.test_campaign runner.test_gateway_integration -v
```

A separate `runner.test_official_runner` test uses the actual pinned native loop with the real gateway and a fake workspace. Run its `OfficialRunnerIntegration.test_actual_pinned_native_loop_through_common_gateway` under the upstream interpreter with `ENGINEERING_FROZEN_ROOT` and `ENGINEERING_UPSTREAM_ROOT` set. Neither integration sends a live request or invokes Docker. Initial real native tool-schema envelopes were checked across all twelve scored packages (maximum 9,575 bytes, below the gateway's 56,000-byte per-prompt cap); later history is checked on each actual admission.

## Frozen final and dispatch semantics

An explicit direct edit/keep is a final. ReAct and self-debugging retain their last accepted edit/keep at a normal workflow budget ceiling. Native explicit `submit` is a final. Native `exit_cost` is also a final only at the normal six answered-query ceiling after at least one successful source-edit invocation; the retained source snapshot is graded. A known local native input/output ceiling follows the same retained-edit rule. Merely viewing/testing does not imply a final. Parser, tool, provider or orchestration exceptions never convert framework automatic submission into a final.

`workspace_tool_events.json` counts actual model-requested calls to inspection, the editor or fixed tests. A rejected proposal that never reaches a capability, JSON keep/finish, native submit and independent baseline/final checks are excluded. This event count is `tool_calls`; edits can additionally be identified by their event kind. Native query count includes format requeries, while completed native steps come from trajectory entries.

Dispatch outcomes come from the authoritative gateway record: `confirmed_unsent` (including a count-token resource cap), `generated_invalid_response`, `uncertain_request` or `generation_complete`. Confirmed unsent slots are unanswered, with zero generation calls; a settled invalid generated answer is unanswered with its observed generation call and cost retained; uncertainty remains unknown. `failure_kind` retains resource-cap/protocol/cancellation distinctions. A hard interruption before a gateway record exists remains unknown. `model_calls` is the observed count of `generation_dispatched`; it is null if no authoritative gateway record exists, rather than substituting method attempts. Costs and holds are zero only when the ledger explicitly establishes zero.
