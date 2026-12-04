"""Bounded research adaptations of direct, ReAct and Self-Debugging workflows.

No model or generated program is executed here. Dispatch and isolated workspace
capabilities must be supplied by the caller. These are not upstream agents.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Callable, Mapping, Protocol


@dataclass(frozen=True)
class Budgets:
    max_calls: int = 4
    max_actions: int = 8
    max_input_chars: int = 120_000  # cumulative model input, including feedback
    max_output_chars: int = 24_000  # per model response
    max_total_output_chars: int = 72_000
    max_source_chars: int = 40_000
    max_observation_chars: int = 8_000

    def __post_init__(self):
        if any(type(v) is not int or v <= 0 for v in asdict(self).values()):
            raise ValueError('budgets must be positive integers')


@dataclass(frozen=True)
class ModelRequest:
    method: str
    turn: int
    prompt: str
    max_output_chars: int


@dataclass(frozen=True)
class ToolResult:
    text: str
    passed: bool | None = None


class Workspace(Protocol):
    def inspect(self, path: str, files: Mapping[str, str]) -> str: ...
    def test(self, files: Mapping[str, str]) -> ToolResult: ...


@dataclass
class Attempt:
    turn: int
    raw: str | None
    raw_length: int = 0
    raw_sha256: str | None = None
    action: str | None = None
    outcome: str = ''
    observation: str | None = None
    observation_passed: bool | None = None
    # Snapshot after every attempt, including rejected/missing proposals.
    files: dict[str, str] = field(default_factory=dict)


@dataclass
class RunRecord:
    method: str
    adaptation: str
    files: dict[str, str]
    attempts: list[Attempt]
    stop_reason: str
    calls: int
    actions: int
    input_chars: int
    output_chars: int
    budgets: Budgets
    test_passed: bool | None = None


_DESCRIPTIONS = {
    'direct': 'One-turn direct repair; no inspection or test feedback.',
    'react': 'Bounded ReAct-style JSON action/observation loop; no shell tools.',
    'self_debugging': 'Self-Debugging-style proposal/test/revision loop using fixed financial tests.',
}


def _validate_sources(files: Mapping[str, str], limit: int) -> dict[str, str]:
    if not files:
        raise ValueError('at least one named Python file is required')
    for path, source in files.items():
        if not isinstance(path, str) or not isinstance(source, str):
            raise ValueError('file names and sources must be strings')
        p = PurePosixPath(path)
        if (not path or '\\' in path or '\x00' in path or p.is_absolute()
                or '..' in p.parts or str(p) != path or p.suffix != '.py'):
            raise ValueError('only canonical relative Python paths are allowed')
    if sum(map(len, files.values())) > limit:
        raise ValueError('source size budget exceeded')
    return dict(files)


def _decode(raw: str) -> dict:
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError('duplicate JSON key')
            result[k] = v
        return result
    obj = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(obj, dict) or not isinstance(obj.get('action'), str):
        raise ValueError('expected JSON action object')
    return obj


def _exact_keys(obj: dict, keys: set[str]):
    if set(obj) != keys:
        raise ValueError('unexpected or missing action fields')


def _edit(obj: dict, files: dict[str, str], limit: int) -> dict[str, str]:
    candidate = dict(files)
    if obj['action'] == 'replace':
        _exact_keys(obj, {'action', 'files'})
        replacements = obj['files']
        if not isinstance(replacements, dict) or not replacements:
            raise ValueError('replace requires a nonempty file mapping')
        if not set(replacements) <= set(files):
            raise ValueError('replacement path is not a named source')
        candidate.update(replacements)
    else:
        _exact_keys(obj, {'action', 'edits'})
        if not isinstance(obj['edits'], list) or not obj['edits']:
            raise ValueError('patch requires nonempty exact-text edits')
        for edit in obj['edits']:
            if not isinstance(edit, dict):
                raise ValueError('invalid patch edit')
            _exact_keys(edit, {'path', 'old', 'new'})
            path, old, new = edit['path'], edit['old'], edit['new']
            if not all(isinstance(v, str) for v in (path, old, new)):
                raise ValueError('patch values must be strings')
            if path not in candidate or not old or candidate[path].count(old) != 1:
                raise ValueError('patch target must occur exactly once in a named source')
            candidate[path] = candidate[path].replace(old, new, 1)
    return _validate_sources(candidate, limit)


def run_method(method: str, initial_files: Mapping[str, str],
               dispatch: Callable[[ModelRequest], str], workspace: Workspace,
               budgets: Budgets = Budgets(), *, task: str = 'Repair financial code while preserving correct programs.') -> RunRecord:
    """Run a workflow with equal external ceilings and an auditable attempt log.

    ``dispatch`` must itself enforce timeout/token/network policy. This synchronous
    pure adapter cannot interrupt an untrusted callback. ``workspace`` alone may
    run generated code, and only in the caller's isolated prepackaged-test runner.
    Passing tests is observed evidence, not authorization or proof of correctness.
    """
    if method not in _DESCRIPTIONS:
        raise ValueError('unknown method')
    files = _validate_sources(initial_files, budgets.max_source_chars)
    attempts: list[Attempt] = []
    calls = actions = input_chars = output_chars = 0
    passed = None
    stop = 'call_budget'
    feedback = ''
    policy = ('Allowed actions: replace, patch, keep.' if method != 'react' else
              'Allowed actions: replace, patch, keep, inspect, test, finish.')
    instructions = (
        'Return exactly one JSON object, without markdown. ' + policy + '\n'
        'replace: {"action":"replace","files":{"existing.py":"entire source"}}. '
        'patch: {"action":"patch","edits":[{"path":"existing.py","old":"unique exact text","new":"replacement"}]}. '
        'keep: {"action":"keep"} preserves every current file. '
        'inspect: {"action":"inspect","path":"existing.py"}. '
        'test: {"action":"test"} runs only the fixed financial test bundle. '
        'finish: {"action":"finish"}. No commands, shell, network, arbitrary test code, '
        'new paths or other tools. Originally correct programs should be kept. '
        'Edits may span multiple named files. No predefined edit menu.\n'
    )
    while calls < budgets.max_calls:
        if actions >= budgets.max_actions:
            stop = 'action_budget'
            break
        prompt = instructions + '\nTask:\n' + task + '\nCurrent files:\n' + json.dumps(files, sort_keys=True) + '\nPrevious observation:\n' + feedback
        if input_chars + len(prompt) > budgets.max_input_chars:
            stop = 'input_budget'
            break
        remaining = min(budgets.max_output_chars, budgets.max_total_output_chars - output_chars)
        if remaining <= 0:
            stop = 'output_budget'
            break
        calls += 1
        input_chars += len(prompt)
        attempt = Attempt(calls, None, files=dict(files))
        attempts.append(attempt)
        try:
            raw = dispatch(ModelRequest(method, calls, prompt, remaining))
        except Exception as exc:
            attempt.outcome = 'dispatch_error:' + type(exc).__name__
            feedback = attempt.outcome
            stop = 'dispatch_error_terminal'
            break
        if not isinstance(raw, str):
            attempt.outcome = 'missing_or_nontext_response'
            feedback = attempt.outcome
            stop = 'missing_response_terminal'
            break
        attempt.raw_length = len(raw)
        attempt.raw_sha256 = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        attempt.raw = raw[:remaining]
        output_chars += len(raw)
        actions += 1  # malformed/forbidden actions still consume the ceiling
        if len(raw) > remaining:
            attempt.outcome = 'response_output_budget_exceeded'
            stop = 'output_budget'
            break
        try:
            obj = _decode(raw)
            action = obj['action']
            attempt.action = action
            if action in ('replace', 'patch'):
                files = _edit(obj, files, budgets.max_source_chars)
                passed = None
                attempt.outcome = 'proposal_accepted'
            elif action == 'keep':
                _exact_keys(obj, {'action'})
                attempt.outcome = 'kept_current_files'
            elif action == 'finish' and method == 'react':
                _exact_keys(obj, {'action'})
                attempt.outcome = 'finished'
                stop = 'finished'
                break
            elif action == 'inspect' and method == 'react':
                _exact_keys(obj, {'action', 'path'})
                if not isinstance(obj['path'], str) or obj['path'] not in files:
                    raise ValueError('inspection requires a named source path')
                result = workspace.inspect(obj['path'], MappingProxyType(dict(files)))
                if not isinstance(result, str):
                    raise ValueError('inspection must return text')
                attempt.observation = result[:budgets.max_observation_chars]
                attempt.outcome = 'inspected'
            elif action == 'test' and method == 'react':
                _exact_keys(obj, {'action'})
                result = workspace.test(MappingProxyType(dict(files)))
                if not isinstance(result, ToolResult) or not isinstance(result.text, str) or (result.passed is not None and type(result.passed) is not bool):
                    raise ValueError('invalid test result')
                attempt.observation = result.text[:budgets.max_observation_chars]
                passed = result.passed
                attempt.observation_passed = result.passed
                attempt.outcome = 'tested'
            else:
                raise ValueError('action is not permitted by method policy')
        except Exception as exc:
            attempt.outcome = 'rejected:' + type(exc).__name__ + ':' + str(exc)[:250]
        attempt.files = dict(files)
        feedback = attempt.outcome + ('\n' + attempt.observation if attempt.observation else '')
        if method == 'direct':
            stop = 'direct_attempt_complete'
            break
        if method == 'self_debugging' and attempt.outcome in ('proposal_accepted', 'kept_current_files'):
            if actions >= budgets.max_actions:
                stop = 'action_budget'
                break
            actions += 1
            try:
                result = workspace.test(MappingProxyType(dict(files)))
                if not isinstance(result, ToolResult) or not isinstance(result.text, str) or (result.passed is not None and type(result.passed) is not bool):
                    raise ValueError('invalid test result')
                passed = result.passed
                attempt.observation_passed = result.passed
                attempt.observation = result.text[:budgets.max_observation_chars]
                feedback += '\nFixed financial test observation:\n' + attempt.observation
                if passed is True:
                    stop = 'tests_passed'
                    break
            except Exception as exc:
                attempt.observation = 'test_error:' + type(exc).__name__
                feedback += '\n' + attempt.observation
    return RunRecord(method, _DESCRIPTIONS[method], dict(files), attempts, stop,
                     calls, actions, input_chars, output_chars, budgets, passed)
