import datetime
import json
import pathlib
import re
import sys

OUT = pathlib.Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(OUT / 'schema-deps'))
import jsonschema

def no_duplicates(pairs):
    d = {}
    for key, value in pairs:
        if key in d:
            raise ValueError('duplicate JSON key: ' + key)
        d[key] = value
    return d

def time(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def delta(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None

raw = (OUT / 'candidate.json').read_text(encoding='utf-8')
data = json.loads(raw, object_pairs_hook=no_duplicates, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((ROOT / 'case_snapshot/evaluation/collected.schema.json').read_text())
collection_input = json.loads((ROOT / 'collection/collect-input.json').read_text())
runtime_roots = [(ROOT / source['path']).resolve() for source in collection_input['sources']]
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = [f'{list(error.path)}: {error.message}' for error in validator.iter_errors(data)]

def check(condition, message):
    if not condition:
        errors.append(message)

attempts = {a['attempt_id']: a for a in data['stage_attempts']}
deliveries = {d['delivery_id']: d for d in data['deliveries']}
check(len(attempts) == len(data['stage_attempts']), 'duplicate attempt ID')
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
check(len(task_ids) == len(set(task_ids)) == 6, 'task deduplication/count')
orders = {m['message_order'] for m in data['messages']}
check(orders == {1}, 'planned message coverage')
start, end = time(data['run']['started_at']), time(data['run']['ended_at'])
for a in attempts.values():
    check(a['delivery_id'] in deliveries, 'attempt delivery reference ' + a['attempt_id'])
    check(a['message_order'] in orders, 'attempt message reference ' + a['attempt_id'])
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        value = time(a[field])
        check(value is None or start <= value <= end, 'attempt outside run: ' + a['attempt_id'] + ' ' + field)
    if a['submitted_at'] and a['started_at']:
        check(time(a['submitted_at']) <= time(a['started_at']), 'start before submit: ' + a['attempt_id'])
    if a['started_at'] and a['finished_at']:
        check(time(a['started_at']) <= time(a['finished_at']), 'finish before start: ' + a['attempt_id'])
    if a['result_observed_at'] and a['finished_at']:
        check(time(a['finished_at']) <= time(a['result_observed_at']), 'observed before finish: ' + a['attempt_id'])
for d in deliveries.values():
    check(time(d['window_opened_at']) == start and time(d['cutoff_at']) == end, 'delivery gate boundaries')
    check(time(d['snapshot_at']) <= time(d['cutoff_at']), 'snapshot after cutoff')
    for ref in d['stage_refs']:
        check(ref['attempt_id'] in attempts, 'missing stage ref')
        check(ref['use'] == 'current' and ref['reused_at'] is None, 'incorrect reuse')
    check({ref['attempt_id'] for ref in d['stage_refs']} == set(attempts), 'attempt reference coverage')
requirements = json.loads((ROOT / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids']
check({c['requirement_id'] for c in data['requirement_checks']} == set(requirements), 'requirement coverage')
check(len(data['requirement_checks']) == len(requirements), 'duplicate requirement checks')
for c in data['requirement_checks']:
    check(c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot'], 'check snapshot mismatch')

idx = json.loads((OUT / 'tool_index.json').read_text())
calls = {c['call_id']: c for c in idx['calls']}
wait_ids = set()
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    check((trace['task_id'], trace['stage']) == (a['task_id'], a['stage']), 'wait attempt identity')
    for w in trace['waits']:
        check(w['wait_id'] not in wait_ids, 'duplicate wait')
        wait_ids.add(w['wait_id'])
        c = calls[w['wait_id'].removeprefix('wait-')]
        check(time(a['submitted_at']) <= time(c['called_at']) <= time(c['output_at']) <= time(a['result_observed_at']), 'wait outside task monitoring range')
        check(w['lower_bound_seconds'] <= w['upper_bound_seconds'], 'wait reversed bounds')
        check(w['upper_bound_seconds'] == delta(c['called_at'], c['output_at']), 'wait upper bound mismatch')
        check(w['started_at'] is None and w['finished_at'] is None, 'unsupported exact sleep timestamp')
    expected = {c['call_id'] for c in calls.values() if re.search(r'\bsleep\s+\d+', c['args'].get('command', '')) and time(a['submitted_at']) <= time(c['called_at']) <= time(a['result_observed_at'])}
    actual = {w['wait_id'].removeprefix('wait-') for w in trace['waits']}
    check(actual == expected, 'wait coverage mismatch for ' + trace['stage'])

usage_keys = [(m['session_id'], m['call_id']) for m in data['model_usage']]
check(len(usage_keys) == len(set(usage_keys)) == 258, 'usage deduplication')
check(data['summary']['total_tokens'] == sum(m['input_tokens'] + m['output_tokens'] for m in data['model_usage']), 'token total mismatch')
check(data['summary']['wall_time_seconds'] == delta(data['run']['started_at'], data['run']['ended_at']), 'wall time mismatch')
for entry in data['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[entry['attempt_id']]
    check(entry['seconds'] == delta(a['started_at'], a['finished_at']), 'stage elapsed mismatch')

file_lines = {}
evidence_count = 0
def inspect(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            p = pathlib.Path(value['path'])
            check(not p.is_absolute(), 'evidence should be run-relative')
            p = ROOT / p
            check(p.exists(), 'missing evidence file ' + str(p))
            resolved = p.resolve()
            if value['origin'] == 'run':
                check(any(resolved.is_relative_to(root) for root in runtime_roots), 'non-runtime evidence marked as runtime: ' + str(resolved))
            elif value['origin'] == 'collector':
                check(resolved.is_relative_to(OUT.resolve()), 'collector evidence outside verification directory: ' + str(resolved))
            if p.is_file() and p.suffix in ['.jsonl', '.go']:
                if p not in file_lines:
                    file_lines[p] = len(p.read_text().splitlines())
                for first, last in re.findall(r'lines? (\d+)(?:-(\d+))?', value['locator'] or ''):
                    check(1 <= int(first) <= file_lines[p], 'invalid evidence first line')
                    check(not last or int(last) <= file_lines[p], 'invalid evidence final line')
        for v in value.values():
            inspect(v)
    elif isinstance(value, list):
        for v in value:
            inspect(v)
inspect(data)

report = {'schema': 'case_snapshot/evaluation/collected.schema.json', 'output': 'collection/verification/candidate.json', 'schema_and_integrity_errors': errors, 'stage_attempts': len(attempts), 'platform_tasks': len(task_ids), 'requirement_checks': len(data['requirement_checks']), 'wait_events': len(wait_ids), 'model_usage_records': len(usage_keys), 'evidence_references_checked': evidence_count, 'origin': 'collector', 'note': '仅校验收集 JSON、引用、时间和计算一致性；不计算评分，不创建完成标志。'}
(OUT / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
raise SystemExit(1 if errors else 0)
