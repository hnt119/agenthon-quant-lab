"""Disposable full-CLI replay. Public fixtures, mocked transport, no provider access."""
import argparse
import base64
from contextlib import redirect_stdout
from functools import partial
from io import StringIO
import json
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone

from studies.dated_discrepancy import finance
from studies.dated_discrepancy.rehearsal import demonstration
from studies.authored_failure_feedback.pricing import receipt_from_saved
from studies.authored_failure_feedback.test_pricing import html_fixture, JS_FIXTURE
from . import baselines, campaign, corpus, provider, registry

AT = datetime(2026, 12, 9, tzinfo=timezone.utc)


class OfflineTransport:
    """Wire-compatible fake. Every response is scripted and explicitly nonempirical."""
    def __init__(self, answers, *, fault=None):
        self.answers = answers
        self.calls = []
        self.fault = fault

    def __call__(self, op, body, timeout, cancelled):
        self.calls.append(op)
        n = len(self.calls)
        if op == "count":
            value = {"object": "response.input_tokens", "input_tokens": 100}
        elif op == "access":
            value = {"id": provider.MODEL, "object": "model"}
        else:
            text = body["input"][0]["content"]
            value = dict(id="resp_offline" + str(n), model=provider.MODEL,
                status="incomplete" if self.fault == "incomplete" else "completed",
                service_tier="default", tools=[], output=[dict(type="message", role="assistant", status="completed",
                    content=[dict(type="output_text", text=provider.canonical(self.answers[text]).decode())])],
                usage=dict(input_tokens=100, output_tokens=20, total_tokens=120,
                           input_tokens_details={"cached_tokens": 0}, output_tokens_details={"reasoning_tokens": 5}))
        raw = provider.canonical(value)
        return dict(status=200, request_id="req_offline" + str(n), raw=base64.b64encode(raw).decode(),
                    fault="offline_timeout" if op == "generate" and self.fault == "uncertain" else None, latency_seconds=.01)


def fixture_stage(scope, count):
    shown = demonstration()  # Published examples only; never a private study roster.
    return [dict(shown[i % len(shown)], id=f"offline-{scope}-{i}", scope=scope, category="clean" if i % len(shown) == 0 else "defective") for i in range(count)]


def rehearse(directory, *, development_fault=None):
    """Run both staged CLI commands through actual Gateway and independent checker.

    Writes only beneath a NEW disposable output directory. Registry commitments
    bind public fixture bytes; live access, prior reconciliation and tariff reads
    are replaced with explicit offline values. No production gate is weakened.
    """
    root = Path(directory)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    dev, scored = fixture_stage("development", 6), fixture_stage("scored", 24)
    cases = dev + scored
    assignments = registry.make_assignments(cases)
    for scope, selected in (("development", dev), ("scored", scored)):
        (root / scope).mkdir()
        registry.write_new(root / scope / "corpus.json", {"cases": selected})
    registration = root / "registration.json"
    # Fixture registration intentionally cannot be mistaken for the live register.
    impl = {"offline_fixture": "public demonstration; not eligible for live dispatch"}
    registry.write_new(registration, dict(study=registry.STUDY, scheme=2, implementation=impl,
        assignments=assignments, private_scope_sha256={s: registry.file_hash(root / s / "corpus.json") for s in registry.SCOPES},
        corpus=corpus.projection({"cases": cases, "attempts": []})))
    key = registry.file_hash(registration)
    answers = {}
    for case in cases:
        claims = finance.independent_winners(finance.independent(case["public_path"]))
        for arm, text in registry.packets(case).items():
            answer = dict(action="unchanged", program=None, conclusions=claims)
            if arm == "dated" and case["first_discrepancy"] is not None:
                answer.update(action="replace", program=finance.clean_program(case["public_path"]))
            answers[text] = answer
    if development_fault in ("abstain", "invalid"):
        for text, answer in answers.items():
            if development_fault == "abstain":
                answer.update(action="abstain", program=None)
            else:
                answer["conclusions"] = {"sharpe": "bogus", "wealth": "bogus"}
    wire = OfflineTransport(answers, fault=development_fault)
    tariff = receipt_from_saved(html_fixture(), JS_FIXTURE, verified_at=AT)
    access = dict(project_id="proj_offline", model=provider.MODEL, available=True, access_http_status=200,
        evidence_kind="offline_mock", verified_at=AT.isoformat(), expires_at=tariff["expires_at"],
        tariff_sha256=provider.digest(provider.canonical(tariff)))
    budget = dict(passed=True, unaccounted_local_live_ledgers=0, total_exposure_nanousd=100,
                  inventory_sha256="b" * 64)
    gateway_type = provider.Gateway
    def score(stage, digest, selected, slots):
        return campaign.grade_records(root / "live" / stage / "gateway/calls.sqlite3", "offline_mock", stage, digest, selected, slots)
    with (patch.object(registry, "REGISTER", registration), patch.object(registry, "CUSTODY", root),
          patch.object(registry, "implementation", return_value=impl), patch.object(campaign, "VAULT", root),
          patch.object(campaign, "spending", return_value=budget), patch.object(campaign, "score_stage", side_effect=score),
          patch.object(provider, "utc", return_value=AT), patch.object(provider, "refresh", return_value=(tariff, None)),
          patch.object(provider, "check_access", return_value=access),
          patch.object(provider, "Gateway", partial(gateway_type, transport=wire, clock=lambda: AT)),
          redirect_stdout(StringIO())):
        for stage in (("development",) if development_fault else registry.SCOPES):
            argv = ["run", "--stage", stage, "--authorize-usd", campaign.USD[stage], "--registration-sha256", key]
            if stage == "scored":
                argv += ["--confirm-qualified-development", key]
            registry.check(campaign.main(argv) == (2 if development_fault else 0), "Offline CLI returned unexpected status")
            try:
                campaign.main(argv)
            except ValueError as error:
                registry.check("already claimed" in str(error), "Unexpected replay failure")
            else:
                raise ValueError("Offline redispatch was allowed")
        dev_grade = score("development", key, dev, assignments)
        scored_grade = None if development_fault else score("scored", key, scored, assignments)
    no_calls = baselines.evaluate(cases, scored_closed=True)
    for method, value in no_calls.items():
        registry.check(value["aggregate"]["verified_repairs"] == 0, "Baseline incorrectly received repair credit")
        registry.check(value["aggregate"]["wrong_conclusions_delivered"] > 0 or
                       value["aggregate"]["right_claims_faulty_ledger"] > 0, "Uncaught reporting baseline")
    result = dict(evidence_kind="offline mocked full CLI; public fixtures; not study observations",
                  model_calls=0, paid_nanousd=0, mocked_generation_requests=wire.calls.count("generate"),
                  registration_sha256=key, development=dev_grade, scored=scored_grade,
                  no_call_baselines=no_calls, redelivery_blocked=True)
    registry.write_new(root / "rehearsal.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    rehearse(args.out)
