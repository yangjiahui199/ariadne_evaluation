"""Index archived TRAE command facts without assigning stages or scores."""

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import shlex


VERSION = 'benchmark.tool-events.v1'
PROMPTS = Path(__file__).with_name('prompts')
MODE_PROMPTS = {
    'ariadne_traex': 'ariadne_traex', 'code_traex': 'code_traex',
    'native_traex': 'native_traex', 'traex_skill': 'traex_skill',
    'ariadne_full': 'ariadne_traex', 'ariadne_no_objective_completion': 'ariadne_traex',
    'ariadne_summary_only_context': 'ariadne_traex', 'ariadne_skill_only': 'ariadne_traex',
}


def guidance(mode):
    return '\n\n'.join((PROMPTS/name).read_text(encoding='utf-8')
                        for name in ('common.md', MODE_PROMPTS[mode] + '.md'))


def logic_signature(mode):
    paths = [Path(__file__), Path(__file__).with_name('collect.py'), Path(__file__).with_name('facts.py'),
             Path(__file__).with_name('run_support.py'),
             PROMPTS/'common.md', PROMPTS/(MODE_PROMPTS[mode] + '.md')]
    if MODE_PROMPTS[mode] == 'ariadne_traex':
        paths.append(Path(__file__).with_name('ariadne_execution.py'))
    if mode == 'traex_skill':
        paths.append(Path(__file__).with_name('skill_execution.py'))
    digest = hashlib.sha256(VERSION.encode())
    for path in paths:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _instant(value):
    if value is None:
        return None
    match = re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z', value)
    if not match:
        raise ValueError(f'invalid UTC time: {value!r}')
    date = datetime.fromisoformat(match[1]).replace(tzinfo=timezone.utc)
    delta = date - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return Decimal(delta.days * 86400 + delta.seconds) + Decimal('0.' + (match[2] or '0'))


def _milliseconds(value):
    if type(value) is not int or value < 0:
        return None
    try:
        return datetime.fromtimestamp(value // 1000, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S') + f'.{value % 1000:03d}Z'
    except (OverflowError, OSError, ValueError):
        return None


def _turn(payload):
    return payload.get('turn_id') or payload.get('internal_chat_message_metadata_passthrough', {}).get('turn_id')


def _command(item):
    command = item.get('command', item.get('cmd', ''))
    if isinstance(command, list):
        if len(command) >= 3 and command[-2] in {'-c', '-lc'}:
            return command[-1]
        return shlex.join(command)
    return command if isinstance(command, str) else ''


def command_scope(command):
    """Conservative navigation hints; these never prove business success."""
    stages = set()
    stage_commands = 0
    complex_shell = bool(re.search(r'<<|\b(?:eval|while|for|function)\b', command))
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|\n')
        lexer.whitespace = ' \t\r'
        segments, current = [], []
        tokens = list(lexer)
        for position, token in enumerate(tokens):
            # shlex separates the ampersand in 2>&1 and &>file. Neither
            # redirects a command into the background.
            redirection = token == '&' and (
                bool(current and current[-1].endswith(('>', '<')))
                or position + 1 < len(tokens) and tokens[position + 1].startswith(('>', '<')))
            if redirection:
                current.append(token)
                continue
            if token and all(c in ';&|\n' for c in token):
                if current:
                    segments.append(current)
                current = []
                if token == '&':
                    complex_shell = True
            else:
                current.append(token)
        if current:
            segments.append(current)
        for tokens in segments:
            while tokens and (re.match(r'^[A-Za-z_][A-Za-z_0-9]*=', tokens[0]) or tokens[0] == 'env'):
                tokens = tokens[1:]
            if not tokens:
                continue
            exe = Path(tokens[0]).name
            detected = None
            if exe == 'go' and len(tokens) > 1:
                if tokens[1] == 'test':
                    detected = 'ci.unit_test'
                elif tokens[1] == 'build':
                    detected = 'ci.compile'
            elif exe in {'pytest', 'py.test', 'tox', 'nosetests'}:
                detected = 'ci.unit_test'
            elif re.fullmatch(r'python(?:\d+(?:\.\d+)*)?', exe) and '-m' in tokens:
                pos = tokens.index('-m') + 1
                if pos < len(tokens):
                    if tokens[pos] in {'pytest', 'unittest'}:
                        detected = 'ci.unit_test'
                    elif tokens[pos] == 'compileall':
                        detected = 'ci.compile'
            elif exe == 'make':
                if 'test' in tokens[1:]:
                    stages.add('ci.unit_test')
                    stage_commands += 1
                if 'build' in tokens[1:]:
                    stages.add('ci.compile')
                    stage_commands += 1
            elif exe == 'git' and len(tokens) > 1 and tokens[1] in {'diff', 'status'}:
                detected = 'ci.rule_check'
            if detected:
                stages.add(detected)
                stage_commands += 1
    except ValueError:
        complex_shell = True
    scope = 'stage_command' if stage_commands == 1 and not complex_shell else 'command_container'
    return scope, sorted(stages)


def _archives(manifest, root, limitations):
    archive = root/'evidences/trae/sessions'
    paths = set()
    for row in manifest.get('sessions', []):
        path = root/row.get('path', '')
        if path.suffix == '.jsonl' and path.resolve().is_relative_to(archive.resolve()):
            paths.add(path)
    index = root/'evidences/trae/session-index.json'
    if index.is_file():
        try:
            for row in json.loads(index.read_text()).get('sessions', []):
                path = root/'evidences'/row['path']
                if path.suffix == '.jsonl' and path.resolve().is_relative_to(archive.resolve()):
                    paths.add(path)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            limitations.append(f'{index.relative_to(root)}: {exc}')
    if not paths and archive.is_dir():
        paths.update(archive.rglob('rollout-*.jsonl'))
    return sorted(paths)


def build_tool_event_index(manifest, run_dir):
    root = Path(run_dir).resolve()
    records, limitations = {}, []
    for path in _archives(manifest, root, limitations):
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            limitations.append(f'missing or non-regular archive: {path.relative_to(root)}')
            continue
        relative = str(path.relative_to(root))
        sid, local, pending = None, {}, []
        try:
            with path.open(encoding='utf-8') as stream:
                for line, text in enumerate(stream, 1):
                    try:
                        event = json.loads(text)
                        payload = event.get('payload', {})
                        if event.get('type') == 'session_meta':
                            sid = payload.get('id')
                        if not sid or not isinstance(payload, dict):
                            continue
                        typ = payload.get('type')
                        item = payload.get('item', {})
                        cid = payload.get('call_id') or item.get('id')
                        if not cid:
                            continue
                        if typ == 'function_call':
                            key = (sid, _turn(payload), cid)
                            record = local.setdefault(key, {
                                'session_id': sid, 'turn_id': key[1], 'call_id': cid,
                                'name': payload.get('name'), 'command': '', 'submitted_at': None,
                                'started_at': None, 'finished_at': None, 'result_observed_at': None,
                                'status': None, 'exit_code': None, 'scope_hint': 'command_container',
                                'stage_hints': [], 'evidence': {}, 'conflicts': [], 'observations': [],
                            })
                            _assign(record, 'submitted_at', event.get('timestamp'), relative, line)
                            try:
                                args = json.loads(payload.get('arguments') or '{}')
                                command = _command(args) if isinstance(args, dict) else ''
                                if record['command'] and command and record['command'] != command:
                                    record['conflicts'].append('conflicting function command')
                                record['command'] = command or record['command']
                            except ValueError:
                                if payload.get('name') in {'Bash', 'exec_command'}:
                                    record['conflicts'].append('invalid command arguments')
                        elif typ == 'function_call_output' or (
                                typ in {'item_started', 'item_completed'} and item.get('type') == 'CommandExecution'):
                            pending.append((sid, _turn(payload), cid, event, relative, line))
                    except (ValueError, TypeError, AttributeError) as exc:
                        limitations.append(f'{relative}:{line}: {exc}')
        except (OSError, UnicodeError) as exc:
            limitations.append(f'{relative}: {exc}')
        for psid, turn, cid, event, relative, line in pending:
            key = (psid, turn, cid)
            record = local.get(key)
            if record is None and turn is None:
                candidates = [r for k, r in local.items() if k[0] == psid and k[2] == cid]
                record = candidates[0] if len(candidates) == 1 else None
            if record is None:
                limitations.append(f'{relative}:{line}: unmatched tool event {cid}')
                continue
            payload = event['payload']
            if payload['type'] == 'function_call_output':
                record['observations'].append({'timestamp': event.get('timestamp'), 'path': relative, 'line': line})
                continue
            item = payload['item']
            record['command'] = _command(item) or record['command']
            start = _milliseconds(payload.get('started_at_ms'))
            if payload.get('started_at_ms') is not None and start is None:
                record['conflicts'].append(f'invalid started_at_ms at {relative}:{line}')
            _assign(record, 'started_at', start, relative, line)
            terminal = item.get('status') in {'completed', 'failed', 'canceled', 'cancelled'} and type(item.get('exit_code')) is int
            if terminal:
                finish = _milliseconds(payload.get('completed_at_ms'))
                if payload.get('completed_at_ms') is not None and finish is None:
                    record['conflicts'].append(f'invalid completed_at_ms at {relative}:{line}')
                _assign(record, 'finished_at', finish, relative, line)
                for field in ('status', 'exit_code'):
                    _assign(record, field, item.get(field), relative, line)
        for key, record in local.items():
            observations = record['observations']
            try:
                finish = _instant(record['finished_at'])
                usable = [o for o in observations if o['timestamp'] is not None and (
                    finish is None or _instant(o['timestamp']) >= finish)]
                if usable:
                    observed = min(usable, key=lambda o: _instant(o['timestamp']))
                    _assign(record, 'result_observed_at', observed['timestamp'], observed['path'], observed['line'])
                times = [_instant(record[f]) for f in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')
                         if record[f] is not None]
                if times != sorted(times):
                    record['conflicts'].append('tool times are out of order')
            except (ValueError, TypeError) as exc:
                record['conflicts'].append(str(exc))
            record['scope_hint'], record['stage_hints'] = command_scope(record['command'])
            if key in records:
                existing = records[key]
                for field in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at', 'status', 'exit_code'):
                    for source in record['evidence'].get(field, []):
                        _assign(existing, field, record[field], source['path'], source['line'])
                existing['conflicts'].extend(record['conflicts'])
            else:
                records[key] = record
    return {'version': VERSION, 'records': list(records.values()), 'limitations': limitations}


def _assign(record, field, value, path, line):
    if value is None:
        return
    old = record.get(field)
    if old is not None and old != value:
        record['conflicts'].append(f'conflicting {field}: {old!r} / {value!r} at {path}:{line}')
    else:
        record[field] = value
    source = {'path': path, 'line': line}
    refs = record['evidence'].setdefault(field, [])
    if source not in refs:
        refs.append(source)


def _associated(attempt, records):
    ids = set(re.findall(r'call_[A-Za-z0-9_]+', attempt['attempt_id']))
    refs = []
    for evidence in attempt.get('evidence', []):
        if evidence.get('origin') != 'run':
            continue
        locator = evidence.get('locator') or ''
        ids.update(re.findall(r'call_[A-Za-z0-9_]+', locator + ' ' + (evidence.get('note') or '')))
        lines = set(int(n) for n in re.findall(r'\bL(\d+)', locator))
        for match in re.finditer(r'lines?\s+([0-9,; /-]+)', locator):
            lines.update(int(n) for n in re.findall(r'\d+', match[1]))
        refs.append((evidence['path'], lines))
    explicit = attempt.get('parameters', {}).get('tool_event_ref')
    if explicit is not None:
        if not isinstance(explicit, dict) or not all(explicit.get(k) for k in ('session_id', 'turn_id', 'call_id')):
            raise ValueError(f"{attempt['attempt_id']}: invalid parameters.tool_event_ref")
        found = [r for r in records if all(r[k] == explicit[k] for k in ('session_id', 'turn_id', 'call_id'))]
        if len(found) != 1:
            raise ValueError(f"{attempt['attempt_id']}: tool_event_ref does not resolve uniquely")
        sources = [s for values in found[0]['evidence'].values() for s in values]
        if not any(p == s['path'] and (s['line'] in ns or found[0]['call_id'] in ids)
                   for p, ns in refs for s in sources):
            raise ValueError(f"{attempt['attempt_id']}: tool_event_ref needs original event evidence")
        return found, explicit.get('scope')
    found, exact_lines = [], []
    for record in records:
        stage = attempt['stage']
        if stage not in record['stage_hints']:
            continue
        sources = [s for values in record['evidence'].values() for s in values]
        matching_file = any(p == s['path'] for p, _ in refs for s in sources)
        matching_line = any(p == s['path'] and s['line'] in ns for p, ns in refs for s in sources)
        if matching_line:
            exact_lines.append(record)
        elif matching_file and record['call_id'] in ids:
            found.append(record)
    return exact_lines or found, None


def validate_attempt_timing(report, event_index):
    """Reject omitted direct-command facts; never fill fields or award scores."""
    records = event_index['records']
    cutoff = _instant(report['run']['ended_at'])
    opened = _instant(report['run']['started_at'])
    for attempt in report['stage_attempts']:
        if attempt.get('task_id') is not None:
            continue
        matches, scope = _associated(attempt, records)
        if scope not in {None, 'stage_command', 'command_container', 'action_sequence'}:
            raise ValueError(f"{attempt['attempt_id']}: invalid tool_event_ref scope")
        if scope == 'action_sequence':
            if attempt['stage'] not in {'requirement_analysis', 'implementation', 'ci.rule_check'}:
                raise ValueError(f"{attempt['attempt_id']}: command stage cannot evade timing with action_sequence")
            continue
        if len(matches) != 1:
            continue
        record = matches[0]
        if scope == 'command_container':
            if record['scope_hint'] == 'stage_command':
                raise ValueError(f"{attempt['attempt_id']}: direct stage command is not a mixed command_container")
            continue
        if scope is None and record['scope_hint'] != 'stage_command':
            continue
        if scope == 'stage_command' and record['scope_hint'] != 'stage_command':
            raise ValueError(f"{attempt['attempt_id']}: mixed/complex command cannot supply exact stage timing")
        standard_stages = {'ci.unit_test', 'ci.compile', 'ci.functional_test', 'ci.rule_check'}
        if scope == 'stage_command' and attempt['stage'] in standard_stages and attempt['stage'] not in record['stage_hints'] and not (
                attempt['stage'] == 'ci.functional_test' and 'ci.unit_test' in record['stage_hints']):
            raise ValueError(f"{attempt['attempt_id']}: referenced command does not match stage {attempt['stage']}")
        if record['conflicts']:
            if any(attempt.get(f) is not None for f in ('started_at', 'finished_at')):
                raise ValueError(f"{attempt['attempt_id']}: conflicting original command timing: {record['conflicts']}")
            continue
        for field in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
            expected = record[field]
            if expected is None:
                continue
            time = _instant(expected)
            actual = attempt.get(field)
            if opened is None or cutoff is None or not opened <= time <= cutoff:
                if actual is not None and _instant(actual) != time:
                    raise ValueError(f"{attempt['attempt_id']}: {field} contradicts an original event outside run bounds")
                if cutoff is not None and time > cutoff and field in {'finished_at', 'result_observed_at'} and attempt['status'] == 'passed':
                    raise ValueError(f"{attempt['attempt_id']}: command completed/was observed after run cutoff")
                continue
            evidence = record['evidence'][field][0]
            if actual is None or _instant(actual) != time:
                raise ValueError(
                    f"{attempt['attempt_id']}: {field} {actual!r} does not match original command "
                    f"{expected}; {evidence['path']}:{evidence['line']} (call_id={record['call_id']}). "
                    'Use the archived event after checking stage/candidate association; do not change business status.')
