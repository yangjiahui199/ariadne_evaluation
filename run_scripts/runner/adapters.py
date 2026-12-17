"""Headless adapters with explicit terminal-result checks and per-run session IDs."""

from datetime import datetime
import json
from pathlib import Path
import sys

from run import RunError, append_json, find_trae_rollouts, identifier, require, utc


TERMINAL_ARIADNE = {'success', 'failed', 'canceled'}


def json_result(path, label):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (UnicodeError, ValueError) as error:
        raise RunError(f'{label}: invalid JSON output, see {path}') from error
    require(isinstance(data, dict), f'{label}: expected one JSON object')
    return data


def events(path):
    with path.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                yield event


def turn_result(session_id, received, status, response='', **extra):
    end = utc()
    return dict(session_id=session_id, received_at=received, responded_at=end if response else None,
                turn_ended_at=end, status=status, response=response, **extra)


class Adapter:
    def __init__(self, mode, workspace, evidence, runtime, call, trae_home=None):
        self.mode = mode
        self.workspace = workspace
        self.evidence = evidence
        self.runtime = runtime
        self.call = call
        self.trae_home = Path(trae_home) if trae_home is not None else runtime/'trae-cli'
        self.session = None

    async def start(self):
        return None


class Ariadne(Adapter):
    def args(self, command):
        return [*self.mode.get('command', ['ariadne']), command, '--project-root', str(self.workspace),
                '--ariadne-home', str(self.runtime/'ariadne'), '--json']

    def record_invocation(self, command, argv, code, output):
        append_json(self.evidence/'cli-invocations.jsonl', {
            'schema_version': 'ariadne.cli-invocation.v1', 'observed_at': utc(),
            'mode': self.mode['id'], 'command': command, 'argv': argv,
            'session_id': self.session, 'exit_code': code, 'accepted': True,
            'response_verified': True,
            'stdout_path': str(output.relative_to(self.evidence.parent)),
        })

    async def start(self):
        code, output = await self.call(self.args('start'), 'ariadne-start')
        require(code == 0, f'Ariadne start failed ({code}): {output}')
        data = json_result(output, 'Ariadne start')
        sid = identifier(data.get('session_id'), 'Ariadne start session ID')
        path = self.runtime/'ariadne/sessions'/sid/'session.json'
        require(path.is_file() and json_result(path, 'Ariadne session').get('session_id') == sid,
                f'Ariadne start ID does not match the persisted session: {path}')
        self.session = sid
        self.record_invocation('start', self.args('start'), code, output)

    async def send(self, number, text, *, task_file=None, allow_waiting=False):
        # Some Ariadne versions treat piped stdin.isTTY=undefined as unreadable.
        # One argv element preserves the original text, including newlines;
        # -- prevents leading dashes in the message from becoming CLI options.
        argv = [*self.args('submit'), '--session-id', self.session, '--', text]
        received = utc()
        code, output = await self.call(argv, f'turn-{number:02d}')
        if code != 0 and not output.read_bytes().strip():
            stderr = output.with_suffix('.stderr')
            lines = stderr.read_text(encoding='utf-8', errors='replace').splitlines() if stderr.is_file() else []
            detail = lines[0] if lines else 'no JSON output'
            raise RunError(f'Ariadne submit exited {code}: {detail}; see {stderr}')
        raw = json_result(output, 'Ariadne submit')
        require(raw.get('command', 'submit') == 'submit',
                f'Ariadne response command does not match submit; see {output}')
        data = raw.get('result')
        require(isinstance(data, dict) and data.get('session_id') == self.session,
                f'Ariadne submit changed or omitted the session ID; see {output}')
        status = data.get('status')
        turn = data.get('turn')
        response = ''
        if isinstance(turn, dict) and turn.get('session_id') == self.session and turn.get('turn_id'):
            terminal = turn.get('terminal_output')
            response = terminal.get('message') if isinstance(terminal, dict) else ''
            if not response:
                outputs = [row for row in data.get('outputs', []) if isinstance(row, dict)
                           and row.get('session_id') == self.session and row.get('turn_id') == turn['turn_id']
                           and row.get('kind') in {'final', 'error', 'ask'} and isinstance(row.get('message'), str)]
                response = '\n\n'.join(row['message'] for row in outputs if row['message'])
        waiting = (allow_waiting and status == 'waiting'
                   and data.get('latest_session_status') == 'waiting')
        terminal = (status in TERMINAL_ARIADNE
                    and data.get('latest_session_status') in TERMINAL_ARIADNE)
        if code < 0 or not (waiting or terminal):
            return dict(session_id=self.session, received_at=(turn.get('created_at') if isinstance(turn, dict) else None) or received,
                        responded_at=utc() if response else None, response=response or '', status=status, turn_ended_at=None,
                        reason=f'Ariadne has no terminal turn ({status}, code {code}); see {output}')
        require(isinstance(turn, dict) and turn.get('session_id') == self.session
                and isinstance(turn.get('turn_id'), str) and bool(turn['turn_id']),
                f'Ariadne terminal turn did not identify this session; see {output}')
        self.record_invocation('submit', argv, code, output)
        record = turn_result(self.session, turn.get('created_at') or received,
                             status if code == 0 or status != 'success' else 'failed', response or '',
                             session_id_source='ariadne.start.session_id',
                             turn_id=turn['turn_id'], exit_code=code)
        record['cli_returned_at'] = record['turn_ended_at']
        if waiting:
            record['turn_ended_at'] = None
        return record


class Trae(Adapter):
    async def send(self, number, text, *, task_file=None):
        final = self.evidence/f'turn-{number:02d}-response.md'
        # Match Ariadne's TRAE handler: common exec flags precede resume.
        common = [*self.mode.get('trae_command', self.mode.get('command', ['traex'])), 'exec',
                  '--json', '--sandbox', 'workspace-write', '--dangerously-bypass-approvals-and-sandbox',
                  '--skip-git-repo-check', '-C', str(self.workspace), '-o', str(final),
                  *self.mode.get('trae_args', [])]
        argv = [*common, '-'] if self.session is None else [*common, 'resume', self.session, '-']
        received = utc()
        code, output = await self.call(argv,f'turn-{number:02d}',prompt=text)
        sid = None
        terminal = None
        for event in events(output):
            typ = event.get('type')
            if typ == 'thread.started':
                require(sid is None and terminal is None, f'unexpected TRAE thread.started; see {output}')
                sid = identifier(event.get('thread_id'), 'TRAE thread.started.thread_id')
                require(self.session is None or sid == self.session,
                        f'TRAE resumed a different session: expected {self.session}, got {sid}; see {output}')
            elif typ in {'turn.completed','turn.failed'}:
                require(terminal is None, f'multiple TRAE terminal events; see {output}')
                terminal = typ
        if code < 0 or terminal is None or sid is None:
            return dict(session_id=sid, received_at=received, turn_ended_at=None,
                        reason=f'TRAE exited {code} without a verified terminal turn and session ID; see {output}')
        sessions = self.trae_home/'sessions'
        rollouts = find_trae_rollouts(self.trae_home,sid)
        require(len(rollouts) == 1, f'expected exactly one persisted TRAE rollout for {sid} in {sessions}; got {len(rollouts)}')
        self.session = sid
        response = final.read_text(encoding='utf-8') if final.is_file() else ''
        return turn_result(sid, received, 'success' if terminal == 'turn.completed' and code == 0 else 'failed',
                           response, session_id_source='trae.thread.started.thread_id', terminal_event=terminal,
                           session_evidence=str(Path('trae/sessions')/rollouts[0].relative_to(sessions)), exit_code=code)


class CodeFlow(Adapter):
    async def send(self, number, text, *, task_file=None):
        command = self.mode.get('command', [sys.executable, str(self.workspace/'.code_flow/run.py')])
        argv = [*command, '--workspace', str(self.workspace), '--task-file', str(task_file) if task_file else '-']
        received = utc()
        code, output = await self.call(argv, f'turn-{number:02d}', prompt=None if task_file else text)
        lines = output.read_text(encoding='utf-8',errors='replace').splitlines()
        traces = [Path(line.removeprefix('Logs: ')) for line in lines if line.startswith('Logs: ')]
        if not traces:
            return dict(session_id=None, received_at=received, turn_ended_at=None,
                        reason=f'CodeFlow exited {code} before executing a turn; see {output}')
        trace = (self.workspace/traces[-1]).resolve()
        require(trace.is_relative_to(self.workspace.resolve()), 'CodeFlow trace path outside workspace')
        marker = trace/'turn-result.json'
        if not marker.is_file() or marker.is_symlink() or code < 0:
            return dict(session_id=None, received_at=received, turn_ended_at=None,
                        reason=f'CodeFlow exited {code} without a terminal result; see {output} and {marker}')
        terminal = json_result(marker, 'CodeFlow terminal result')
        status = terminal.get('status')
        require(terminal.get('schema_version') == 'code_flow.turn.v1' and status in {'success', 'failed'}
                and (status == 'success') == (code == 0), f'CodeFlow terminal result is inconsistent with exit {code}: {marker}')
        try:
            ended = datetime.fromisoformat(terminal['ended_at'])
            require(ended.tzinfo is not None, f'CodeFlow terminal time has no timezone: {marker}')
        except (KeyError, TypeError, ValueError) as error:
            raise RunError(f'CodeFlow terminal time is invalid: {marker}') from error
        reports = sorted(trace.glob('*/final.md'),key=lambda f:f.stat().st_mtime_ns)
        response = reports[-1].read_text(encoding='utf-8') if reports else ''
        return turn_result(None, received, status, response, exit_code=code, trace=str(trace))


def make_adapter(mode, workspace, evidence, runtime, call, trae_home=None):
    cls = Ariadne if mode['id']=='ariadne_traex' else CodeFlow if mode['id']=='code_traex' else Trae
    return cls(mode,workspace,evidence,runtime,call,trae_home=trae_home)
