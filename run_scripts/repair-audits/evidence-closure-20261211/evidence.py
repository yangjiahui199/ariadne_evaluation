"""Derive conservative waiting bounds and reconcile existing model-use ledgers."""
from collections import Counter, defaultdict
from copy import deepcopy
import ast
import json
from pathlib import Path
import re
import shlex
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from run_scripts.evaluator.check_score import instant, in_window
from run_scripts.collector.facts import locator_lines


def safe_json_parser(piece):
    if '-c' not in piece or piece.index('-c') + 1 >= len(piece):
        return False
    try:
        tree = ast.parse(piece[piece.index('-c') + 1])
    except SyntaxError:
        return False
    imports = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in {'json', 'sys'}:
                    return False
                imports[alias.asname or alias.name] = alias.name
        elif isinstance(node, (ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda,
                               ast.For, ast.While, ast.Await, ast.With)):
            return False
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        function = node.func
        if isinstance(function, ast.Name) and function.id in {'print', 'str', 'int', 'float', 'len', 'bool', 'sorted', 'open'}:
            continue
        if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name):
            module = imports.get(function.value.id)
            if module == 'json' and function.attr in {'load', 'loads', 'dump', 'dumps'}:
                continue
            if function.attr == 'get' and module is None:
                continue
        return False
    return True


def commands(text):
    # Heredoc bodies are data, not executed shell commands.
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\2(?=\n|$)", '', text, flags=re.S)
    normalized, quote, escaped = [], None, False
    for character in text:
        if escaped:
            normalized.append(character)
            escaped = False
            continue
        if character == '\\':
            escaped = True
        elif character in {'"', "'"}:
            quote = None if quote == character else character if quote is None else quote
        normalized.append(';' if character == '\n' and quote is None else character)
    text = ''.join(normalized)
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=';&|()')
        lexer.whitespace_split, lexer.commenters = True, ''
        tokens = list(lexer)
    except ValueError:
        return [], True, True
    pieces, current = [], []
    separators = {';', '&&', '||', '|', '&', '(', ')'}
    for token in tokens:
        if token in separators:
            if current:
                pieces.append(current)
            current = []
        else:
            current.append(token)
    if current:
        pieces.append(current)
    opaque = any(p[0] in {'if', 'while', 'for', 'until', 'case', 'do', 'eval'} for p in pieces)
    background = bool(re.search(r'(?<![&>])&(?![&>])', text))
    for piece in pieces:
        executable = Path(piece[0]).name
        if executable in {'bash', 'sh', 'perl', 'node'} or (
                executable.startswith('python') and not safe_json_parser(piece)):
            opaque = True
    if '||' in tokens:
        opaque = True
    return pieces, opaque, background


def sleeps(text):
    pieces, opaque, background = commands(text)
    values = []
    for piece in pieces:
        if Path(piece[0]).name != 'sleep':
            continue
        match = re.fullmatch(r'(\d+(?:\.\d+)?)([smhd]?)', piece[1]) if len(piece) == 2 else None
        if match is None:
            opaque = True
        else:
            values.append(float(match[1]) * {'': 1, 's': 1, 'm': 60, 'h': 3600, 'd': 86400}[match[2]])
    if not values and any(re.search(r'\bsleep\b', ' '.join(piece)) for piece in pieces):
        opaque = True
    return values, opaque, background


def upper_bound(record, requested):
    """A foreground command's real lifecycle bounds each contained sleep."""
    conflicts = record.get('conflicts') or []
    if record.get('status') not in {'completed', 'failed', 'canceled', 'cancelled'} or type(record.get('exit_code')) is not int:
        return None  # An asynchronous progress receipt is not process completion.
    pairs = [('started_at', 'finished_at'), ('submitted_at', 'result_observed_at')]
    for left, right in pairs:
        if conflicts:
            if left == 'started_at' or not all(isinstance(c, str) and c.startswith(
                    ('conflicting started_at:', 'conflicting finished_at:')) for c in conflicts):
                continue
        start, end = instant(record.get(left)), instant(record.get(right))
        if None in (start, end) or end < start:
            continue
        value = float(end - start)
        # A completed literal sleep cannot fit inside an interval shorter than
        # its requested minimum. Conflicting clocks must remain unknown.
        if record.get('status') == 'completed' and record.get('exit_code') == 0 and value < requested:
            continue
        return value
    return None


def record_evidence(record):
    result = []
    for field in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at', 'status', 'exit_code'):
        for source in record.get('evidence', {}).get(field, []):
            value = dict(origin='run', path=source['path'], locator=f'L{source["line"]}; call_id={record["call_id"]}',
                         note='原始工具实际生命周期；整条前台命令仅作为所含 sleep 的上界。')
            if value not in result:
                result.append(value)
    return result


def wait_matches(wait, record):
    key = record['call_id']
    return key in wait['wait_id'] or any(key in e.get('locator', '') for e in wait['evidence'])


def close_waits(report, index, external, proof_path, backgrounds=(), baseline_traces=None):
    old = deepcopy(report['ab_cd_wait_traces'])
    traces = {r['task_id']: r for r in report['ab_cd_wait_traces']}
    tasks = {a['task_id']: a for a in report['stage_attempts'] if a['task_id'] and a['stage'] in {'ab', 'cd'}}
    evidence = dict(origin='collector', path=str(proof_path), locator='$.tasks; $.source_coverage',
                    note='全部原始工具调用、相关任务及失败重试的补证核对；请求值和轮询间隔不作为实际时长。')
    records = index['records']
    source_complete = (not index['limitations'] and bool(records) and all(r.get('observations') for r in records)
                       and (external is None or external.get('business_actions_complete') is True))
    deliveries = {d['delivery_id']: d for d in report['deliveries']}
    details = {tid: dict(task_id=tid, record_ids=[], gaps=[], bounds_updated=0, waits_added=0)
               for tid in tasks}
    baseline = {(t['task_id'], w['wait_id']): w for t in (baseline_traces or []) for w in t['waits']}
    restored = 0
    for record in records:
        text = record.get('command') or ''
        values, opaque, background = sleeps(text) if text else ([], 'sleep' in record['name'].lower(), False)
        if not values and not opaque:
            continue
        submitted = instant(record.get('submitted_at'))
        active = [a for a in tasks.values() if submitted is not None and in_window(
            submitted, instant(a['submitted_at']), instant(a['result_observed_at'] or report['run']['ended_at']))]
        explicit = [a for a in (tasks.values() if values else active) if a['task_id'] in text and submitted is not None and
                    in_window(submitted, instant(a['submitted_at']), instant(report['run']['ended_at']))]
        relevant = explicit or active
        if not relevant:
            continue
        if len(relevant) != 1:
            for task in relevant:
                details[task['task_id']]['gaps'].append(dict(call_id=record['call_id'], reason='ambiguous_task'))
            continue
        task = relevant[0]
        detail = details[task['task_id']]
        detail['record_ids'].append([record['session_id'], record['call_id']])
        if opaque or background or (record['session_id'], record['call_id']) in backgrounds:
            detail['gaps'].append(dict(call_id=record['call_id'], reason='opaque_or_background_wait'))
            continue
        trace = traces.get(task['task_id'])
        if trace is None:
            trace = dict(task_id=task['task_id'], attempt_id=task['attempt_id'], stage=task['stage'],
                         coverage='partial', reason='按原始前台工具生命周期补证，不使用预估结束时间。', waits=[], evidence=[])
            traces[task['task_id']] = trace
        related = [w for w in trace['waits'] if wait_matches(w, record)]
        if len(related) > len(values):
            detail['gaps'].append(dict(call_id=record['call_id'], reason='wait_occurrence_mapping_unknown'))
            continue
        for number, requested in enumerate(values):
            if number < len(related):
                wait = related[number]
            else:
                # Add only definitely completed, simple foreground executions.
                # Existing interrupted waits are retained and can still be bounded.
                if record['status'] != 'completed' or record.get('exit_code') != 0 or '||' in text or ';' in text or '\n' in text:
                    detail['gaps'].append(dict(call_id=record['call_id'], reason='sleep_execution_not_proven'))
                    continue
                wait = dict(wait_id=f'{record["session_id"]}-{record["call_id"]}-closure-{number}',
                            started_at=None, finished_at=None, requested_seconds=requested,
                            execution_status='completed', lower_bound_seconds=None, upper_bound_seconds=None, evidence=[])
                trace['waits'].append(wait)
                detail['waits_added'] += 1
            bound = upper_bound(record, requested)
            terminal = record.get('status') in {'completed', 'failed', 'canceled', 'cancelled'} and type(record.get('exit_code')) is int
            if not terminal and any('原始工具实际生命周期' in e.get('note', '') for e in wait['evidence']):
                original = baseline.get((task['task_id'], wait['wait_id']))
                if original is not None:
                    wait.clear()
                    wait.update(deepcopy(original))
                else:
                    wait['upper_bound_seconds'] = None
                restored += 1
            lower = wait['lower_bound_seconds']
            if bound is not None and (lower is None or lower <= bound):
                prior = wait['upper_bound_seconds']
                if prior is None or bound < prior:
                    wait['upper_bound_seconds'] = bound
                    wait['evidence'].extend(e for e in record_evidence(record) if e not in wait['evidence'])
                    detail['bounds_updated'] += 1
            if wait['upper_bound_seconds'] is None:
                detail['gaps'].append(dict(call_id=record['call_id'], reason='actual_wait_upper_bound_unknown'))
    for tid, task in tasks.items():
        detail = details[tid]
        delivery = deliveries.get(task['delivery_id'])
        base = (source_complete and delivery is not None and delivery['activity_coverage'] == 'complete'
                and task['submitted_at'] is not None and report['run']['ended_at'] is not None)
        trace = traces.get(tid)
        if trace is not None:
            accounted_ids = {tuple(key) for key in detail['record_ids']}
            accounted = [r for r in records if (r['session_id'], r['call_id']) in accounted_ids]
            unresolved = [w['wait_id'] for w in trace['waits'] if not any(wait_matches(w, r) for r in accounted)]
            if unresolved:
                detail['gaps'].append(dict(reason='existing_wait_not_linked_to_raw_call', wait_ids=unresolved))
        if base and not detail['gaps']:
            if trace is None:
                trace = dict(task_id=tid, attempt_id=task['attempt_id'], stage=task['stage'], waits=[], evidence=[],
                             reason='完整原始工具轨迹已逐项核对，未出现相关实际 sleep。')
                traces[tid] = trace
            trace['coverage'] = 'complete'
            if evidence not in trace['evidence']:
                trace['evidence'].append(deepcopy(evidence))
        elif trace is not None and trace['coverage'] != 'complete':
            # Preserve earlier independently verified complete traces; a generic
            # parser's inability to map them is not evidence disproving them.
            trace['coverage'] = 'partial'
        elif trace is not None and baseline_traces is not None and detail['gaps']:
            previous = next((t for t in baseline_traces if t['task_id'] == tid), None)
            if previous is None or previous['coverage'] != 'complete':
                # New opaque waits disprove only our newly inferred coverage,
                # not the independent complete evidence archived earlier.
                trace['coverage'] = 'partial'
    report['ab_cd_wait_traces'] = list(traces.values())
    return dict(source_coverage='complete' if source_complete else 'partial', tasks=list(details.values()),
                bounds_updated=sum(d['bounds_updated'] for d in details.values()),
                asynchronous_bounds_restored=restored,
                waits_added=sum(d['waits_added'] for d in details.values()), changed=old != report['ab_cd_wait_traces'])


def reconcile_cost(root, report):
    """Cross-check known costs without treating missing billing as zero."""
    known = Counter()
    for row in report['model_usage']:
        if row['input_tokens'] is not None and row['output_tokens'] is not None:
            known[row['session_id']] += row['input_tokens'] + row['output_tokens']
    totals, backgrounds, malformed, raw_usage = {}, set(), [], {}
    start, end = instant(report['run']['started_at']), instant(report['run']['ended_at'])
    for path in sorted((root/'evidences/trae/sessions').rglob('rollout-*.jsonl')):
        sid = None
        with path.open() as stream:
            for number, text in enumerate(stream, 1):
                if not any(word in text for word in ('session_meta', 'token_count', 'token_usage_record', 'run_in_background')):
                    continue
                try:
                    event = json.loads(text)
                except ValueError:
                    malformed.append(dict(path=str(path.relative_to(root)), line=number))
                    continue
                payload = event.get('payload', {})
                kind = payload.get('type', event.get('type'))
                if event.get('type') == 'session_meta':
                    sid = payload.get('id')
                if not sid:
                    continue
                if kind == 'function_call' and 'run_in_background' in text:
                    try:
                        arguments = json.loads(payload.get('arguments', '{}'))
                    except ValueError:
                        arguments = {}
                    if arguments.get('run_in_background'):
                        backgrounds.add((sid, payload.get('call_id')))
                candidates = []
                if kind == 'token_usage_record':
                    candidates.append(payload.get('usage'))
                elif kind == 'token_count':
                    info = payload.get('info') or {}
                    candidates.extend([info.get('last_token_usage'), info.get('total_token_usage')])
                if candidates:
                    raw_usage[str(path.relative_to(root)), number] = [c for c in candidates if isinstance(c, dict)]
                if kind not in {'token_count', 'token_usage_record'}:
                    continue
                try:
                    timestamp = instant(event.get('timestamp'))
                except ValueError:
                    malformed.append(dict(path=str(path.relative_to(root)), line=number, reason='invalid_usage_timestamp'))
                    continue
                if not in_window(timestamp, start, end):
                    continue
                value = payload.get('thread_token_usage') if kind == 'token_usage_record' else (payload.get('info') or {}).get('total_token_usage')
                if isinstance(value, dict) and all(type(value.get(k)) is int for k in ('input_tokens', 'output_tokens')):
                    totals[sid] = dict(tokens=value['input_tokens'] + value['output_tokens'],
                                       path=str(path.relative_to(root)), line=number)
    comparisons = [dict(session_id=sid, known_tokens=tokens, raw_final_tokens=totals.get(sid, {}).get('tokens'),
                        matched=sid in totals and totals[sid]['tokens'] == tokens,
                        evidence=totals.get(sid)) for sid, tokens in known.items()]
    # This is a reconciliation of archived records. It does not establish the
    # cost of failed calls/background models for which no usage was archived.
    raw_matched = 0
    for row in report['model_usage']:
        candidates = [value for ref in row.get('evidence', []) for line in locator_lines(ref['locator'])
                      for value in raw_usage.get((ref['path'], line), [])]
        raw_matched += any(all(value.get(k) == row[k] for k in ('input_tokens', 'output_tokens')) for value in candidates)
    return dict(known_tokens=sum(known.values()), ledger_rows=len(report['model_usage']), raw_ledger_rows_matched=raw_matched,
                known_session_count=len(known), matched_sessions=sum(c['matched'] for c in comparisons),
                comparisons=comparisons, missing_raw_totals=[c['session_id'] for c in comparisons if c['raw_final_tokens'] is None],
                token_usage_complete=report['summary']['token_usage_complete'], malformed=malformed,
                scope='Known archived calls; unrecorded failed/background calls are not estimated.'), backgrounds
