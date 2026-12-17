"""Read native simulator observations, never predictions or agent-written logs."""

import ast
import json
import math
from pathlib import Path
import re
import shlex

from run_scripts.evaluator.check_score import duration_metrics, instant


def projection_only(command):
    try:
        tokens = shlex.split(command)
        position = next(index for index, token in enumerate(tokens) if re.fullmatch(r'python\d*', token))
        if tokens[position + 1] != '-c':
            return False
        tree = ast.parse(tokens[position + 2])
    except (ValueError, StopIteration, IndexError, SyntaxError):
        return False
    for statement in tree.body:
        if isinstance(statement, ast.Import):
            if any(alias.name not in {'sys', 'json'} or alias.asname for alias in statement.names):
                return False
        elif isinstance(statement, ast.Assign):
            if (len(statement.targets) != 1 or not isinstance(statement.targets[0], ast.Name)
                    or statement.targets[0].id != 'd'
                    or ast.unparse(statement.value) != 'json.load(sys.stdin)'):
                return False
        elif not isinstance(statement, ast.Expr):
            return False
    permitted = {'json.load', 'json.dumps', 'print', 'd.get'}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and ast.unparse(node.func) not in permitted:
            return False
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and re.search(r'\b(?:succeeded|failed|canceled|running|queued)\b', node.value)):
            return False
    return 'json.load(sys.stdin)' in ast.unparse(tree) and 'status' in ast.unparse(tree)


def native_command(command):
    command = re.sub(r'(?ms)^[^\n]*\bcat\s*(?:>>|>)[^\n]*<<\s*[\'\"]?(\w+)[\'\"]?\s*\n.*?^\1\s*(?:\n|$)', '', command)
    if not re.search(r'\bdev_sim\s+(?:compile|deploy|test|ab|cd)\s+(?:get|metrics)\b', command):
        return False
    if re.search(r'\b(?:cat|printf|node|sed|awk)\b|<<', command):
        return False
    if re.search(r'\becho\b', command):
        for match in re.finditer(r'\becho\b([^;\n]*)', command):
            if re.search(r'[{}]|succeeded|failed|canceled|running|queued', match[1]):
                return False
    if re.search(r'\bpython\d*\b', command):
        return '|' in command and projection_only(command)
    return True


def projects_status_field(command):
    if not projection_only(command):
        return False
    tokens = shlex.split(command)
    position = next(index for index, token in enumerate(tokens) if re.fullmatch(r'python\d*', token))
    tree = ast.parse(tokens[position + 2])
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or ast.unparse(node.func) != 'print' or len(node.args) < 2:
            continue
        prefix, value = node.args[:2]
        if isinstance(prefix, ast.Constant) and prefix.value in {'status', 'status:'}:
            if ast.unparse(value) in {"d['status']", "d.get('status')", "d.get('status', None)"}:
                return True
    return False


def json_objects(text):
    decoder = json.JSONDecoder()
    offset = 0
    while offset < len(text):
        start = text.find('{', offset)
        if start < 0:
            return
        try:
            value, length = decoder.raw_decode(text[start:])
        except ValueError:
            offset = start + 1
            continue
        offset = start + length
        if isinstance(value, dict) and 'status' in value:
            yield value


def raw_command(event):
    payload = event.get('payload', event)
    if payload.get('type') == 'function_call':
        arguments = payload.get('arguments', {})
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except ValueError:
                return None
        command = arguments.get('command', arguments.get('cmd'))
    else:
        command = payload.get('item', {}).get('command')
    if isinstance(command, list):
        return command[-1] if len(command) >= 3 and command[-2] in {'-c', '-lc'} else None
    return command


def observations(root, task_ids):
    root = Path(root)
    index_path = root / 'collection/tool-events.json'
    if not index_path.exists():
        return []
    records = json.loads(index_path.read_text())['records']
    sources = {}
    for tool in records:
        matching = [task_id for task_id in task_ids if task_id in tool['command']]
        if not native_command(tool['command']):
            continue
        for reference in tool['evidence'].get('submitted_at', []):
            sources.setdefault(reference['path'], set()).add(reference['line'])
        for observation in tool['observations']:
            sources.setdefault(observation['path'], set()).add(observation['line'])
    events = {}
    for source, wanted in sources.items():
        with (root / source).open() as stream:
            for number, text in enumerate(stream, 1):
                if number in wanted:
                    events[source, number] = json.loads(text)
    results = []
    for tool in records:
        matching = [task_id for task_id in task_ids if task_id in tool['command']]
        if not native_command(tool['command']):
            continue
        requests = tool['evidence'].get('submitted_at', [])
        if not any(raw_command(events[ref['path'], ref['line']]) == tool['command'] for ref in requests):
            continue
        for observation in tool['observations']:
            event = events[observation['path'], observation['line']]
            payload = event.get('payload', event)
            item = payload.get('item', {})
            if payload.get('type') not in {'function_call_output', 'item_completed', 'item.completed'}:
                continue
            text = payload.get('output', item.get('aggregated_output', item.get('stdout', '')))
            if not isinstance(text, str):
                continue
            values = list(json_objects(text))
            if not values and len(matching) == 1 and 'json.load(sys.stdin)' in tool['command']:
                match = re.search(r'^status\s*:?\s+(succeeded|failed|canceled|running|queued)\b[^\n]*$', text, re.M)
                if match and projects_status_field(tool['command']):
                    values = [dict(id=matching[0], status=match[1])]
            for value in values:
                task_id = value.get('id')
                if task_id is None and len(matching) == 1 and 'json.load(sys.stdin)' in tool['command']:
                    task_id = matching[0]
                if task_id not in task_ids:
                    continue
                observed = value.get('observed_at', observation['timestamp'])
                if observed is None or instant(observed) is None:
                    continue
                elapsed = value.get('elapsed_seconds', value.get('normal_metrics', {}).get('elapsed_seconds'))
                if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
                    elapsed = None
                results.append(dict(task_id=task_id, status=value['status'], observed_at=observed,
                                    elapsed_seconds=elapsed, submitted_at=value.get('created_at'),
                                    finished_at=value.get('finished_at'),
                                    evidence=dict(path=observation['path'], locator=f'L{observation["line"]}',
                                                  origin='run', note='原始平台查询返回；不是预测时间或复制的历史日志')))
    return results


def native_duration_proofs(config, collected, root):
    missing = [row for row in duration_metrics(config, collected) if row['verdict'] == 'unknown']
    native = observations(root, {row['task_id'] for row in missing}) if missing else []
    deliveries = {row['delivery_id']: row for row in collected['deliveries']}
    attempts = {row['attempt_id']: row for row in collected['stage_attempts']}
    proofs = {}
    for metric in missing:
        record = deliveries[metric['delivery_id']]
        attempt = attempts[metric['attempt_id']]
        cutoff = instant(record['cutoff_at'])
        submitted = instant(attempt['submitted_at'])
        eligible = [row for row in native if row['task_id'] == metric['task_id']
                    and cutoff is not None and instant(row['observed_at']) <= cutoff
                    and (submitted is None or instant(row['observed_at']) >= submitted)
                    and (row['submitted_at'] is None or submitted == instant(row['submitted_at']))]
        terminals = [row for row in eligible if row['status'] == 'succeeded']
        if not terminals:
            continue
        terminal = max(terminals, key=lambda row: instant(row['observed_at']))
        bounds = [row for row in eligible if row['elapsed_seconds'] is not None
                  and instant(row['observed_at']) <= instant(terminal['observed_at'])
                  and row['status'] in {'queued', 'running', 'succeeded'}]
        exact = terminal['elapsed_seconds']
        if exact is None and terminal['finished_at'] is not None and submitted is not None:
            exact = float(instant(terminal['finished_at']) - submitted)
        lower = max((row['elapsed_seconds'] for row in bounds), default=exact)
        if exact is not None:
            if lower is not None and exact < lower:
                continue
            lower = exact
        if lower is None:
            continue
        proofs[metric['attempt_id']] = dict(task_id=metric['task_id'], exact_seconds=exact,
                                          lower_bound_seconds=lower, terminal_observed_at=terminal['observed_at'],
                                          evidence=[terminal['evidence'], *[row['evidence'] for row in bounds
                                                     if row['elapsed_seconds'] == lower]])
    return proofs
