import json
import re
import hashlib
from datetime import datetime
from pathlib import Path
import jsonschema
from functools import lru_cache
from inspect_evidence import BASE, INDEX, lines, raw

HERE = Path(__file__).resolve().parent
input_data = json.loads((BASE / 'collection/collect-input.json').read_text())
path = Path(input_data['output_file'])
schema = json.loads((BASE / 'case_snapshot/evaluation/collected.schema.json').read_text())
def pairs(items):
    result = {}
    for k, v in items:
        assert k not in result, ('duplicate key', k)
        result[k] = v
    return result
data = json.loads(path.read_text(), object_pairs_hook=pairs)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == input_data['run']
runner_facts = json.loads((HERE / 'runner-facts.json').read_text())
assert runner_facts['source_path'] == 'collection/collect-input.json'
assert runner_facts['source_sha256'] == hashlib.sha256((BASE / runner_facts['source_path']).read_bytes()).hexdigest()
assert runner_facts['run'] == input_data['run']
assert runner_facts['delivery_snapshots'] == input_data['delivery_snapshots']
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
score = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())
assert [d['delivery_id'] for d in data['deliveries']] == [d['delivery_id'] for d in score['deliveries']]
assert [m['message_order'] for m in data['messages']] == [1]
assert set(c['requirement_id'] for c in data['requirement_checks']) == set(score['deliveries'][0]['requirement_ids'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(a['task_id'] is not None for a in attempts.values())
assert {s['attempt_id'] for s in data['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
assert {d['delivery_id'] for d in data['summary']['delivery_elapsed_seconds']} == {d['delivery_id'] for d in data['deliveries']}
assert {m['message_order'] for m in data['summary']['message_response_seconds']} == {m['message_order'] for m in data['messages']}
for d in data['deliveries']:
    assert all(s['attempt_id'] in attempts for s in d['stage_refs'])
for t in data['ab_cd_wait_traces']:
    assert t['attempt_id'] in attempts and attempts[t['attempt_id']]['task_id'] == t['task_id']
    for w in t['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))

time_fields = ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']
by_ref = {(r['session_id'], r['turn_id'], r['call_id']): r for r in INDEX}
def resolve_ref(ref):
    key = tuple(ref[k] for k in ['session_id', 'turn_id', 'call_id'])
    assert key in by_ref, ref
    assert ref['scope'] in ['stage_command', 'command_container', 'action_sequence'], ref
    return by_ref[key]

def same_time(a, b):
    return a is b if a is None or b is None else dt(a) == dt(b)

def check_ref_tree(value):
    if isinstance(value, dict):
        if all(k in value for k in ['session_id', 'turn_id', 'call_id', 'scope']):
            resolve_ref(value)
        for v in value.values():
            check_ref_tree(v)
    elif isinstance(value, list):
        for v in value:
            check_ref_tree(v)

check_ref_tree(data)
local_timing_checks = 0
complex_command_checks = 0
for a in attempts.values():
    ref = a['parameters'].get('tool_event_ref')
    if not ref:
        continue
    r = resolve_ref(ref)
    assert same_time(a['submitted_at'], raw(r['evidence']['submitted_at'][0])['timestamp'])
    if ref['scope'] == 'action_sequence':
        assert a['stage'] in ['requirement_analysis', 'implementation', 'review', 'ci.rule_check'], a['attempt_id']
        actions = [resolve_ref(v) for v in a['parameters']['action_refs']]
        assert same_time(a['started_at'], r['started_at'])
        for field in ['finished_at', 'result_observed_at']:
            assert any(same_time(a[field], action[field]) for action in actions), (a['attempt_id'], field)
    elif ref['scope'] == 'command_container':
        # Compound shell and script containers establish only a command interval.
        # No individual business subcommand can inherit that interval as exact.
        assert re.search(r'\n|&&|\|\||;|\||<<|\$\(', r['command']), a['attempt_id']
        assert a['started_at'] is None and a['finished_at'] is None, a['attempt_id']
        assert a['parameters']['internal_command_times_available'] is False
        interval = a['parameters']['command_interval']
        assert all(same_time(interval[field], r[field]) for field in ['started_at', 'finished_at'])
        assert same_time(a['result_observed_at'], r['result_observed_at'])
        complex_command_checks += 1
    else:
        assert not re.search(r'\n|&&|\|\||;|\||<<|\$\(', r['command']), a['attempt_id']
        assert all(same_time(a[field], r[field]) for field in time_fields), a['attempt_id']
    local_timing_checks += 1

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

summary = data['summary']
assert summary['wall_time_seconds'] == elapsed(data['run']['started_at'], data['run']['ended_at'])
raw_messages = json.loads((BASE / 'evidences/messages.json').read_text())
for m in data['messages']:
    original = next(v for v in raw_messages if v['message_order'] == m['message_order'])
    assert all(m[field] == original[field] for field in ['sent_at', 'received_at', 'responded_at'])
    entry = next(v for v in summary['message_response_seconds'] if v['message_order'] == m['message_order'])
    assert entry['seconds'] == elapsed(m['sent_at'], m['responded_at'])
for d in data['deliveries']:
    assert d['window_opened_at'] == data['run']['started_at'] and d['cutoff_at'] == data['run']['ended_at']
    snapshot = next(v for v in input_data['delivery_snapshots'] if v['delivery_id'] == d['delivery_id'])
    assert d['snapshot_at'] == snapshot['snapshot_at']
    entry = next(v for v in summary['delivery_elapsed_seconds'] if v['delivery_id'] == d['delivery_id'])
    assert entry['seconds'] == elapsed(d['started_at'], d['finished_at'])
    assert all(c['source_snapshot'] == d['source_snapshot'] for c in data['requirement_checks'] if c['delivery_id'] == d['delivery_id'])
for a in attempts.values():
    entry = next(v for v in summary['stage_attempt_elapsed_seconds'] if v['attempt_id'] == a['attempt_id'])
    assert entry['seconds'] == elapsed(a['started_at'], a['finished_at'])
merged = []
for start, end in sorted((dt(a['submitted_at']), dt(a['finished_at'])) for a in attempts.values() if a['task_id']):
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
assert summary['platform_wait_seconds'] == round(sum((end - start).total_seconds() for start, end in merged), 6)
assert summary['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
run_end = dt(data['run']['ended_at'])
for a in attempts.values():
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert dt(a[field]) <= run_end
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert dt(a['finished_at']) <= dt(a['result_observed_at'])

evidence_count = 0
json_locator_count = 0
@lru_cache(None)
def read_file(path):
    return Path(path).read_text()

def walk(v):
    global evidence_count, json_locator_count
    if isinstance(v, dict):
        if set(v) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            p = Path(v['path']) if Path(v['path']).is_absolute() else BASE / v['path']
            assert p.is_file(), v
            assert v['locator'], v
            assert v['path'] != 'collection/tool-events.json', v
            if v['origin'] == 'collector':
                assert p.resolve().is_relative_to(Path(input_data['verification_dir']).resolve()), v
                assert v['path'].startswith('collection/verification/'), v
            text = read_file(str(p))
            count = len(text.splitlines())
            for match in re.finditer(r'\bL(\d+)(?:-L?(\d+))?', v['locator']):
                lo = int(match[1]); hi = int(match[2] or lo)
                assert 1 <= lo <= hi <= count, (v, count)
            if '$' in v['locator']:
                json_locator_count += 1
                if p.suffix == '.jsonl':
                    match = re.search(r'\bL(\d+)', v['locator'])
                    assert match, v
                    obj = json.loads(text.splitlines()[int(match[1]) - 1])
                else:
                    obj = json.loads(text)
                for fragment in v['locator'].split(';'):
                    fragment = fragment.strip()
                    if not fragment.startswith('$'):
                        continue
                    current = obj
                    for key, ix in re.findall(r'\.([a-zA-Z_][a-zA-Z_0-9]*)|\[(\d+)\]', fragment):
                        current = current[key] if key else current[int(ix)]
            return
        for value in v.values():
            walk(value)
    elif isinstance(v, list):
        for value in v:
            walk(value)
walk(data)

session_index = json.loads((BASE / 'evidences/trae/session-index.json').read_text())
raw_calls = set()
for session in session_index['sessions']:
    for line in lines('evidences/' + session['path']):
        r = json.loads(line)
        p = r.get('payload', {})
        if r.get('type') == 'response_item' and p.get('type') == 'function_call':
            meta = p.get('internal_chat_message_metadata_passthrough', {})
            raw_calls.add((session['session_id'], meta.get('turn_id'), p['call_id']))
indexed_calls = {(r['session_id'], r['turn_id'], r['call_id']) for r in INDEX}
missing_index_calls = sorted(raw_calls - indexed_calls)
assert not missing_index_calls, missing_index_calls
report = {'schema_valid': True, 'run_identity_matches': True, 'evidence_reference_count': evidence_count, 'json_locators_checked': json_locator_count,
          'collector_evidence_under_verification': True, 'runner_facts_exact_and_source_hash_verified': True,
          'local_stage_timing_checks': local_timing_checks, 'all_tool_refs_resolve': True, 'summary_recalculated_and_verified': True,
          'complex_command_container_checks': complex_command_checks, 'complex_commands_not_used_as_exact_substage_times': True,
          'all_evidence_files_and_line_locators_exist': True, 'ids_and_time_links_valid': True, 'raw_function_calls': len(raw_calls),
          'indexed_calls': len(indexed_calls), 'missing_index_calls': missing_index_calls, 'output_file': str(path), 'score_computed': False,
          'messages': len(data['messages']), 'deliveries': len(data['deliveries']), 'requirement_checks': len(data['requirement_checks']),
          'stage_attempts': len(attempts), 'platform_tasks': sum(a['task_id'] is not None for a in attempts.values()),
          'model_usage_calls': len(data['model_usage']), 'completion_coverage': data['completion_interceptions']['coverage']}
(HERE / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
