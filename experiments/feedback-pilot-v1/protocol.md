# Does valid financial feedback improve one final revision?

This is a proposed, unrun real-model pilot. Its current authorization is $0. The offline preparation renders requests, validates mocked responses and exercises persistent spending records without a provider transport.

Twenty newly authored typed programs cover ten financial transaction and convention families. Each family has one clean and one defective case, with distinct numerical inputs. Each original program is shared unchanged across the masked and informative conditions. Three repetitions produce 60 paired final revisions, or at most 120 model requests. There are no model-generated provisional programs, chosen weekdays, strategy searches or tests of investment returns. These are new instances of already known financial mechanisms. Their privacy does not establish unseen defect families.

## Financial contracts and boundary

The allowlisted gateway covers basis-point commission units, sale cash signs, adverse purchase and sale slippage, minimum commission, marginal fee tiers, split shares and unit basis, pre-ex dividend entitlement, inactive cash reserves, and the direction of an FX quote. Each written contract specifies currencies, timing, quantities and exactly two output fields. The public `gateway.py` enumerates the operations and two allowed rule choices for each. Inputs and outputs use canonical finite decimal strings. Source code, shell statements, paths, interpreter requests and extra operation fields are rejected.

The public contract check evaluates the original output against the stated financial formula and returns a pass/fail status for each of its two fields. Both conditions run the same check. The masked request replaces the two statuses with `mask`. The model receives the same written contract, original program, inputs, original output, schema and revision opportunity. It may preserve or replace the one rule and classify the original as clean, defective or unresolved. Abstention preserves the original. There are no agent tools or retrieval calls.

The numeric references, intended defect labels, family memberships and generation salt are in separate owner-held records. `model_view(case,feedback)` accepts no reference argument and projects only participant-visible fields. Post-response scoring compares the resulting financial outputs against independently adjudicated references. Exact program syntax, original-defect classification, root-cause labels and numerical correctness should be reported separately. The current two-value schema does not ask the model for a verbal root-cause narrative, so a correct rule is only a narrow mechanism decision.

The independent reference audit derives all outputs with Fraction arithmetic. It checks 10 clean and 10 defective cases, their distinguishability and their commitments. This mathematical audit supports the specified finite contracts. It supplies no human adjudication of the earlier 72-case programme. That study and its reviews remain paused under their original gate.

## Frozen comparison and interpretation

**This is a restricted binary-rule experiment.** On deliberately discriminating inputs, a pass/fail financial verdict almost supplies a keep-or-switch instruction. A measured benefit would describe a model using near-decisive numerical feedback within two choices. It would leave general program repair, open-ended diagnosis and root-cause reasoning unresolved. The model sees neither steward case IDs nor labels, sibling cases, prior responses or references. Rule options are alphabetically sorted independently of the key.

The primary endpoint is informative minus masked exact numerical restoration on the ten initially defective cases, averaged over the three repetitions within each case before aggregation. Report both directional discordances and all assigned denominators. Secondary outcomes are preservation and damage on the ten clean controls, whole-task correctness across all 20, false alarms, abstentions, changed yet incorrect declarations and exact rule preservation. A wrong classification can coexist with a financially correct final output. Keep them distinct.

The repetition unit captures variation across separate model responses. It does not create 60 independent financial families. Paired uncertainty should resample whole financial families, keeping each clean/defect pair and all three repetitions together. A future report may give a clearly labelled descriptive family bootstrap interval using 10,000 draws and seed 602001, alongside all ten family results. Ten designed families give limited precision and no sampled population guarantee. Incomplete runs retain assigned cases, with complete-pair counts and worst/best bounds for missing final outcomes. There is no automatic parameter change or follow-up run.

Case order is frozen in the private packet. Within each repetition, the first branch alternates by case and repetition. Both requests are fresh conversations. Counterbalancing limits simple order effects, but it does not couple the two random model draws. The only intended input treatment is the informative versus masked check statuses. Actual input token counts can differ and must be recorded.

## Model, usage and spending proposal

`manifest.json` pins `gpt-6-luna`, Responses, low reasoning, Standard global processing, a strict JSON output schema, no tools, no parallel tools, no storage, no streaming and 512 maximum output tokens. The official model page currently exposes that alias without a dated weights snapshot. Project access and acceptance of the alias limitation remain a pre-launch gate. All counted output includes reasoning tokens.

The 2 December 2026 public rate card gives $0.10 per million ordinary input tokens, $0.01 cached input, $0.125 cache writes and $0.50 output. For conservative admission, reserve every allowed input at $0.25 per million and the full output ceiling at $0.50 per million. With at most 10,000 counted input tokens and 512 output tokens per request, 120 requests reserve at most **$0.33072**. This is a ceiling calculation, not measured spend or an estimate of model performance. The proposed allocation is capped at **$5**, with **$0 currently authorized**. The current price card expires after 9 December 2026 and must be rechecked before launch. Unknown models, tariffs, regional/fast premiums or cache accounting stop admission. [Official model and pricing](https://developers.openai.com/api/docs/models/gpt-6-luna)

A future launcher must obtain the provider's exact input count before dispatch and verify it against the allowance. It must atomically reserve the worst case in a persistent ledger before sending, allow at most 120 dispatches, and enforce a 30-second request deadline and a 3,600-second whole-campaign deadline. Retrying an uncertain request is forbidden. Missing usage, an unexpected billed count or unknown billing detail retains its reservation. Confirmed usage is reconciled even when the semantic response is malformed or incomplete. An invalid reply remains a failed outcome. A parser error cannot erase its billing exposure. [Token counting](https://developers.openai.com/api/docs/guides/token-counting) · [Structured output and incomplete-response handling](https://developers.openai.com/api/docs/guides/structured-outputs)

## Reproduction and launch readiness

Public development examples are in `development.json`. To render all proposed requests and qualify the mocked campaign using the separate private bundle, choose a new directory outside the checkout and run:

```sh
python3 scripts/check_feedback_pilot.py --bundle /path/to/private-bundle --out /path/to/new-private-qualification
```

The command creates private request files and mocked response records, then reports only sanitized counts, byte bounds and accounting outcomes. Mock records are labelled `scripted_mock`. Their synthetic ledger charges exercise arithmetic while real spend remains zero. They preserve every starting program and measure no model effectiveness.

A live launch remains blocked until the independent reference receipt is accepted, the packet has a steward, current project access and pricing are confirmed, actual transport/counting/cancellation are qualified, and the owner separately authorizes the specific manifest and allocation. The offline preparation module has no provider transport. Any separate opt-in launcher must pass those gates before dispatch, with its actual qualification and command recorded in `launch.md`.
