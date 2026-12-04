"""Restricted integration of pinned official SWE-agent; no provider or shell dispatch here.

backend receives allowed argv, never shell text. Evaluated Python must run only in
an independently qualified isolated worker, not in this controller.
"""
from __future__ import annotations
import copy
import difflib
from types import SimpleNamespace
import json
import logging
import os
from pathlib import Path
import shlex
from typing import Callable
os.environ.setdefault('LITELLM_LOCAL_MODEL_COST_MAP', 'True')
from sweagent import REPO_ROOT, get_agent_commit_hash
from sweagent.agent.agents import DefaultAgent, TemplateConfig
from sweagent.agent.models import AbstractModel, InstanceStats, LiteLLMModel
from sweagent.agent.problem_statement import TextProblemStatement
from sweagent.tools.tools import ToolConfig, ToolHandler
from sweagent.tools.parsing import FunctionCallingParser
from sweagent.exceptions import CostLimitExceededError

UPSTREAM = '3ea751c087f32b16e039a2233dd6eefecef325d5'

class CallbackModel(AbstractModel):
    """All native queries/requeries go to the same host-side budget callback.

    Callback must reserve/settle budget BEFORE provider dispatch and return
    native {'message': str, 'tool_calls': [...]} plus optional usage. This
    bridge never discovers keys, instantiates LiteLLMModel, or retries APIs.
    """
    def __init__(self, callback, schemas, max_calls=6):
        self.callback, self.schemas, self.max_calls = callback, schemas, max_calls
        self.stats = InstanceStats()
        self.config = SimpleNamespace(convert_system_to_user=False)
        self.logger = logging.getLogger('financial-bridge-model')
    def query(self, history, **kwargs):
        if self.stats.api_calls >= self.max_calls:
            raise CostLimitExceededError('Bridge call cap reached')
        result = self.callback(LiteLLMModel._history_to_messages(self, history), copy.deepcopy(self.schemas))
        self.stats.api_calls += 1
        return result

class RestrictedTools(ToolHandler):
    """Retain native schemas/parser/action/submission handling; no shell installer."""
    def install(self, env):
        return None
    def get_state(self, env):
        return {'working_dir': '/workspace'}
    def guard_multiline_input(self, action):
        return action

class InProcessDeployment:
    async def is_alive(self, **kwargs):
        return True


class RestrictedEnvironment:
    repo = None
    name = 'restricted-financial-project'
    deployment = InProcessDeployment()
    def __init__(self, backend, snapshot):
        self.backend, self.snapshot = backend, snapshot
        self.initial = snapshot()
        self.events = []
    def set_env_variables(self, values):
        # Native setup's problem text stays in the controller. No env forwarded.
        return None
    def execute_command(self, command, **kwargs):
        # Native error autosubmission is virtual patch collection, never a shell.
        if command != 'git add -A && git diff --cached > /root/model.patch':
            raise ValueError('Shell execution is unavailable')
        return self.patch()
    def patch(self):
        now = self.snapshot()
        if set(now) != set(self.initial):
            raise ValueError('Workspace file set changed')
        return ''.join(''.join(difflib.unified_diff(self.initial[p].splitlines(True), now[p].splitlines(True), fromfile='a/'+p, tofile='b/'+p)) for p in sorted(now))
    def read_file(self, path, **kwargs):
        if str(path) != '/root/model.patch':
            raise ValueError('Only virtual submission artifact can be read directly')
        return self.patch()
    def communicate(self, input, **kwargs):
        argv = shlex.split(input)
        if not argv or argv[0] not in {'str_replace_editor','run_tests','submit'}:
            return 'Action rejected: only financial editor, fixed tests and submit are allowed.'
        self.events.append({'argv': argv})
        if argv == ['submit']:
            return '<<SWE_AGENT_SUBMISSION>>'
        if argv[0] == 'submit':
            return 'Action rejected: submit accepts no arguments.'
        if argv[0] == 'run_tests' and argv != ['run_tests']:
            return 'Action rejected: test command accepts no arguments.'
        if argv[0] == 'str_replace_editor':
            if len(argv) < 3 or argv[1] not in {'view','str_replace'}:
                return 'Action rejected: only view and unique-string replacement are permitted.'
            path = argv[2]
            # Exact file membership; no directory, traversal, symlink, test or host access.
            if not path.startswith('/workspace/') or path[len('/workspace/'):] not in self.initial:
                return 'Action rejected: path outside frozen editable financial sources.'
        return str(self.backend(argv))


def make_agent(callback, backend, snapshot, *, max_calls=6):
    if get_agent_commit_hash() != UPSTREAM:
        raise RuntimeError('Unqualified official SWE-agent revision')
    config = ToolConfig(
        enable_bash_tool=False,
        parse_function=FunctionCallingParser(),
        bundles=[{'path': REPO_ROOT/'tools/edit_anthropic'},
                 {'path': REPO_ROOT/'tools/submit'},
                 {'path': Path(__file__).parent/'fixed_test'}],
        execution_timeout=10,
        total_execution_timeout=120,
    )
    tools = RestrictedTools(config)
    agent = DefaultAgent(
        templates=TemplateConfig(
            system_template='Repair only the supplied financial Python project. Use str_replace_editor to inspect and replace a unique string, run_tests for the fixed public suite, then submit. No shell or networking is available.',
            instance_template='{{problem_statement}}\nEditable project: /workspace',
        ), tools=tools, history_processors=[],
        model=CallbackModel(callback, config.tools, max_calls=max_calls),
        max_requeries=1, _catch_errors=False,
    )
    return agent, RestrictedEnvironment(backend, snapshot)


def run(callback, backend, snapshot, issue, output_dir, *, max_calls=6):
    agent, env = make_agent(callback, backend, snapshot, max_calls=max_calls)
    result = agent.run(env=env, problem_statement=TextProblemStatement(text=issue), output_dir=Path(output_dir))
    return {'info': result.info, 'trajectory': result.trajectory, 'history': agent.history, 'backend_events': env.events, 'patch': env.patch()}


def workspace_backend(workspace):
    """Adapter to coordinator Workspace; backend never dispatches shell text."""
    def execute(argv):
        if argv[0] == 'str_replace_editor':
            return workspace.native_editor(argv)
        if argv == ['run_tests']:
            value = workspace.test(workspace.snapshot())
            return value.text if hasattr(value, 'text') else str(value)
        raise ValueError('Unsupported workspace action')
    return execute


def editor_payload(files, argv):
    """Transport source from pinned upstream checkout; do not vendor silently."""
    return {'files': dict(files), 'argv': list(argv),
            'editor_code': (REPO_ROOT/'tools/edit_anthropic/bin/str_replace_editor').read_text(),
            'registry_code': (REPO_ROOT/'tools/registry/lib/registry.py').read_text()}


def call_native_editor(sandbox, files, argv):
    """Returns text and updated source for caller to validate, then apply atomically.

    sandbox.isolated(payload, job='editor') must execute editor_worker.handle
    inside its hardened no-network worker, never in the host controller.
    """
    result = sandbox.isolated(editor_payload(files, argv), job='editor')
    if 'error' in result:
        raise RuntimeError(result['error'])
    updated = result.get('files')
    if not isinstance(updated, dict) or set(updated) != set(files):
        raise ValueError('Editor returned a different file set')
    if not all(isinstance(v, str) for v in updated.values()) or sum(map(len, updated.values())) > 40000:
        raise ValueError('Invalid editor output')
    return result
