"""Call Ariadne's headless CLI directly, with flags on every start/submit."""

import json
from run_scripts.ablation.run import MODE_SETTINGS, RunError, append_json, identifier, require, utc


TERMINAL_ARIADNE = {'success', 'failed', 'canceled'}


def json_result(path, label):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (UnicodeError, ValueError) as error:
        raise RunError(f'{label}: invalid JSON output, see {path}') from error
    require(isinstance(data, dict), f'{label}: expected one JSON object')
    return data


class Ariadne:
    def __init__(self, mode, workspace, evidence, runtime, call, trae_home=None):
        self.mode = mode
        self.workspace = workspace
        self.evidence = evidence
        self.runtime = runtime
        self.call = call
        self.session = None

    def args(self, command):
        settings = MODE_SETTINGS[self.mode['id']]
        argv = [*self.mode.get('command', ['ariadne']), command,
                '--project-root', str(self.workspace), '--ariadne-home', str(self.runtime/'ariadne'), '--json']
        if not settings['objective_runtime_enabled']:
            argv.append('--no-objective-runtime')
        if settings['context_exposure'] == 'summary_only':
            argv.append('--summary-only-context')
        return argv

    def record_invocation(self, command, argv, code, session_id, output):
        # Called only after parsing a response and matching its session. An
        # error while disposing Runtime can change the process exit code after
        # the CLI has already emitted that valid response.
        arguments = argv[len(self.mode.get('command', ['ariadne'])):]
        options = arguments[:arguments.index('--')] if '--' in arguments else arguments
        append_json(self.evidence/'cli-invocations.jsonl', {
            'schema_version': 'ariadne.ablation.cli-invocation.v1', 'observed_at': utc(),
            'mode': self.mode['id'], 'command': command, 'argv': argv, 'cli_options': options,
            'session_id': session_id, 'exit_code': code, 'accepted': True,
            'response_verified': True, 'expected_exit': code in {0, 1},
            'requested_objective_runtime_enabled': '--no-objective-runtime' not in options,
            'requested_context_exposure': 'summary_only' if '--summary-only-context' in options else 'full',
            'stdout_path': str(output.relative_to(self.evidence.parent)),
        })

    async def start(self):
        argv = self.args('start')
        code, output = await self.call(argv, 'ariadne-start')
        require(code == 0, f'Ariadne start failed ({code}): {output}')
        data = json_result(output, 'Ariadne start')
        sid = identifier(data.get('session_id'), 'Ariadne start session ID')
        path = self.runtime/'ariadne/sessions'/sid/'session.json'
        require(path.is_file() and json_result(path, 'Ariadne session').get('session_id') == sid,
                f'Ariadne start ID does not match the persisted session: {path}')
        self.record_invocation('start', argv, code, sid, output)
        self.session = sid

    async def send(self, number, text, *, task_file=None, allow_waiting=False):
        # The whole message is one argv element, including its literal newlines.
        argv = [*self.args('submit'), '--session-id', self.session, '--', text]
        received = utc()
        code, output = await self.call(argv, f'turn-{number:02d}')
        if code != 0 and not output.read_bytes().strip():
            stderr = output.with_suffix('.stderr')
            lines = stderr.read_text(encoding='utf-8', errors='replace').splitlines() if stderr.is_file() else []
            detail = lines[0] if lines else 'no JSON output'
            raise RunError(f'Ariadne submit exited {code}: {detail}; see {stderr}')
        data = json_result(output, 'Ariadne submit').get('result')
        require(isinstance(data, dict) and data.get('session_id') == self.session,
                f'Ariadne submit changed or omitted the session ID; see {output}')
        self.record_invocation('submit', argv, code, self.session, output)
        status = data.get('status')
        waiting = (allow_waiting and status == 'waiting'
                   and data.get('latest_session_status') == 'waiting')
        terminal_response = (status in TERMINAL_ARIADNE
                             and data.get('latest_session_status') in TERMINAL_ARIADNE)
        if code < 0 or not (waiting or terminal_response):
            return dict(session_id=self.session, received_at=received, status=status, turn_ended_at=None,
                        reason=f'Ariadne has no terminal turn ({status}, code {code}); see {output}')
        turn = data.get('turn')
        require(isinstance(turn, dict) and turn.get('session_id') == self.session and turn.get('turn_id'),
                f'Ariadne terminal turn did not identify this session; see {output}')
        terminal = turn.get('terminal_output')
        response = terminal.get('message') if isinstance(terminal, dict) else ''
        response_at = terminal.get('created_at') if isinstance(terminal, dict) else None
        # Modern CLI responses carry replies in outputs, while older responses
        # may embed terminal_output in the input turn. Match this invocation.
        items = data.get('outputs')
        reply_kinds = {'ask', 'final', 'error'}
        for item in reversed(items if isinstance(items, list) else []):
            if (isinstance(item, dict) and item.get('session_id') == self.session
                    and item.get('turn_id') == turn['turn_id'] and item.get('kind') in reply_kinds
                    and isinstance(item.get('message'), str)):
                response = item['message']
                response_at = item.get('created_at')
                break
        end = utc()
        return dict(session_id=self.session, received_at=turn.get('created_at') or received,
                    responded_at=(response_at or (None if waiting else end)) if response else None,
                    turn_ended_at=None if waiting else end, cli_returned_at=end,
                    status=status if code == 0 or status != 'success' else 'failed', response=response or '',
                    session_id_source='ariadne.start.session_id', turn_id=turn['turn_id'], exit_code=code)


def make_adapter(mode, workspace, evidence, runtime, call, trae_home=None):
    require(mode['id'] in MODE_SETTINGS, 'unsupported Ariadne ablation mode')
    return Ariadne(mode, workspace, evidence, runtime, call, trae_home=trae_home)
