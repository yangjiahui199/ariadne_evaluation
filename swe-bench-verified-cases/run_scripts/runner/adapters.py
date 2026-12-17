"""Native Ariadne and TraeX adapters without added workflows or extensions."""

import json
import os
from pathlib import Path
import shutil
import tomllib

from run_scripts.common import ROOT, BenchmarkError, identifier, read_json, utc
from run_scripts.environment import environment_variables
from run_scripts.runner.isolate import command as isolated

EXECUTION_PROFILE = 'native_original_task_instruction/v3'


def model_defaults():
    existing = Path(os.environ.get('TRAE_HOME') or Path.home() / '.trae') / 'traecli.toml'
    current = tomllib.loads(existing.read_text()) if existing.is_file() else {}
    return {'model': current.get('model', 'DeepSeek-V4.1-Flash'),
            'model_provider': current.get('model_provider', 'trae'),
            'model_reasoning_effort': current.get('model_reasoning_effort', 'high')}


def model_home(runtime, prefix, model=None, auth_home=None, settings=None):
    runtime.mkdir(parents=True, exist_ok=True)
    shared = runtime / 'trae'
    cli = shared / 'cli'
    cli.mkdir(parents=True, mode=0o700, exist_ok=True)
    source = Path(auth_home) if auth_home else Path(os.environ.get('TRAECLI_HOME') or Path.home() / '.trae/cli')
    auth = source / 'auth.json'
    if not auth.is_file():
        raise BenchmarkError(f'No logged-in credential source at {auth}; set trae_homes[].home in experiment.json')
    shutil.copyfile(auth, cli / 'auth.json')
    (cli / 'auth.json').chmod(0o600)
    current = settings or model_defaults()
    selected = model or current.get('model', 'DeepSeek-V4.1-Flash')
    provider = current.get('model_provider', 'trae')
    reasoning = current.get('model_reasoning_effort', 'high')
    # Copy settings by value, without inheriting hooks, plugins, old memory, or fallback state.
    (shared / 'traecli.toml').write_text(
        f'model = {json.dumps(selected)}\nmodel_provider = {json.dumps(provider)}\n'
        f'model_reasoning_effort = {json.dumps(reasoning)}\napproval_policy = "never"\n'
        'resource_dirs = []\n[memories]\ngenerate_memories = false\nuse_memories = false\n'
        '[model_fallback]\nenabled = false\n'
        '[features]\nplugins = false\nhooks = false\n'
        'skill_mcp_dependency_install = false\ntrae_ecosystem = false\n'
        '[skills.bundled]\nenabled = false\n', encoding='utf-8')
    env = environment_variables(prefix, runtime / 'tmp')
    for key in list(env):
        if key.startswith('TRAECLI_BYTECLOUD_'):
            env.pop(key, None)
    env.update(TRAE_HOME=str(shared), TRAECLI_HOME=str(cli), ARIADNE_HOME=str(runtime / 'ariadne'))
    env.update(TMPDIR='/tmp', TMP='/tmp', TEMP='/tmp')
    return env, {'model': selected, 'provider': provider, 'reasoning': reasoning}


def json_events(path):
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            yield value


def persisted_session(home, session_id):
    matches = []
    for path in (home / 'sessions').rglob(f'*{session_id}*.jsonl'):
        for event in json_events(path):
            if event.get('type') == 'session_meta' and event.get('payload', {}).get('id') == session_id:
                matches.append(path)
                break
    if len(matches) != 1:
        raise BenchmarkError(f'Expected one persisted TraeX session for {session_id}, found {len(matches)}')
    return matches[0]


def execute(mode, task, workspace, runtime, call, *, session_id=None, command=None):
    final = runtime / 'final.md'
    if mode == 'native_traex':
        args = [*(command or ['traex']), 'exec', '--json', '--dangerously-bypass-approvals-and-sandbox',
                '--skip-git-repo-check', '-C', str(workspace), '-o', str(final)]
        args += ['resume', session_id, '-'] if session_id else ['-']
        record = call(isolated(args, workspace, [workspace, runtime]), 'turn-01', task)
        sid, terminal, usage = None, None, {}
        for event in json_events(ROOT / record['stdout']):
            if event.get('type') == 'thread.started':
                sid = identifier(event.get('thread_id'))
            elif event.get('type') in {'turn.completed', 'turn.failed'}:
                terminal = event['type']
                usage = event.get('usage', {})
        if not sid or not terminal or (session_id and session_id != sid):
            raise BenchmarkError('Native TraeX did not return a matching session and terminal turn')
        persisted_session(runtime / 'trae/cli', sid)
        return {'session_id': sid, 'terminal_event': terminal, 'exit_code': record['exit_code'],
                'status': 'success' if terminal == 'turn.completed' and record['exit_code'] == 0 else 'failed',
                'ended_at': record['ended_at'], 'model_usage': usage}
    if mode != 'ariadne_traex':
        raise BenchmarkError(f'Unsupported mode: {mode}')
    base = command or ['ariadne']
    common = ['--project-root', str(workspace), '--ariadne-home', str(runtime / 'ariadne'), '--json']
    if not session_id:
        start = call(isolated([*base, 'start', *common], workspace, [workspace, runtime]), 'ariadne-start')
        data = read_json(ROOT / start['stdout'])
        if start['exit_code'] != 0:
            raise BenchmarkError('Ariadne start failed')
        session_id = identifier(data.get('session_id'))
        saved = read_json(runtime / 'ariadne/sessions' / session_id / 'session.json')
        if saved.get('session_id') != session_id:
            raise BenchmarkError('Ariadne start session does not match its persisted state')
    record = call(isolated([*base, 'submit', *common, '--session-id', session_id, '--', task],
                           workspace, [workspace, runtime]), 'turn-01')
    data = read_json(ROOT / record['stdout']).get('result', {})
    turn = data.get('turn', {})
    if data.get('session_id') != session_id or turn.get('session_id') != session_id or not turn.get('turn_id'):
        raise BenchmarkError('Ariadne did not return a matching terminal turn identity')
    if data.get('status') not in {'success', 'failed', 'canceled'} or data.get('latest_session_status') not in {'success', 'failed', 'canceled'}:
        raise BenchmarkError(f'Ariadne has not reached a terminal state: {data.get("status")}')
    return {'session_id': session_id, 'turn_id': turn['turn_id'], 'status': data['status'],
            'exit_code': record['exit_code'], 'ended_at': record['ended_at'], 'model_usage': {}}


def archive(runtime, evidence, *, cancel_check=None):
    def copy(source, destination):
        if cancel_check is not None:
            cancel_check()
        result = shutil.copy2(source, destination)
        if cancel_check is not None:
            cancel_check()
        return result

    def ignore(directory, names):
        if cancel_check is not None:
            cancel_check()
        return [name for name in names if name == 'auth.json']

    for source, destination in [(runtime / 'trae/cli/sessions', evidence / 'trae/sessions'),
                                (runtime / 'ariadne/sessions', evidence / 'ariadne/sessions')]:
        if cancel_check is not None:
            cancel_check()
        if source.is_dir():
            shutil.copytree(source, destination, dirs_exist_ok=True, copy_function=copy, ignore=ignore)
