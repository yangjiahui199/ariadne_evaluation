from datetime import datetime
import json
from pathlib import Path
import re
import sys

V = Path(__file__).resolve().parent
R = V.parent.parent
sys.path.insert(0, str(V / 'validation-deps'))
import jsonschema

inp = json.loads((R / 'collection/collect-input.json').read_text())
schema = json.loads((Path(inp['case_root']) / 'evaluation/collected.schema.json').read_text())
criteria = json.loads((Path(inp['case_root']) / 'evaluation/scoring.json').read_text())

def unique_pairs(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, 'duplicate JSON key: ' + k
        d[k] = v
    return d

data = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=unique_pairs,
                  parse_constant=lambda v: (_ for _ in ()).throw(ValueError('nonfinite ' + v)))
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == inp['run']
raw = json.loads((R / 'evidences/messages.json').read_text())
for m in data['messages']:
    original = next(x for x in raw if x['message_order'] == m['message_order'])
    for key in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert m[key] == original[key]
assert [m['message_order'] for m in data['messages']] == list(range(1, 10))
for prev, current in zip(data['messages'], data['messages'][1:]):
    assert prev['turn_ended_at'] and prev['turn_ended_at'] <= current['sent_at']

def date(x):
    return datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None

run_start = date(data['run']['started_at'])
run_end = date(data['run']['ended_at'])
deliveries = {d['delivery_id']: d for d in data['deliveries']}
assert len(deliveries) == len(data['deliveries']) == len(criteria['deliveries'])
assert set(deliveries) == {x['delivery_id'] for x in criteria['deliveries']}
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids))
for d in deliveries.values():
    assert date(d['cutoff_at']) <= run_end
    if d['finished_at']:
        assert date(d['window_opened_at']) <= date(d['finished_at']) <= date(d['cutoff_at'])
    for ref in d['stage_refs']:
        a = attempts[ref['attempt_id']]
        if ref['use'] == 'current':
            assert a['delivery_id'] == d['delivery_id'] and ref['reused_at'] is None
for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert run_start <= date(a[key]) <= run_end, (a['attempt_id'], key)
            if a['delivery_id']:
                d = deliveries[a['delivery_id']]
                assert date(d['window_opened_at']) <= date(a[key]) <= date(d['cutoff_at']), (a['attempt_id'], key, 'outside delivery')
    if a['submitted_at'] and a['started_at']:
        assert date(a['submitted_at']) <= date(a['started_at'])
    if a['started_at'] and a['finished_at']:
        assert date(a['started_at']) <= date(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert date(a['finished_at']) <= date(a['result_observed_at'])

actual_checks = {(x['delivery_id'], x['requirement_id']) for x in data['requirement_checks']}
expected_checks = {(d['delivery_id'], rid) for d in criteria['deliveries'] for rid in d['requirement_ids']}
assert actual_checks == expected_checks and len(actual_checks) == len(data['requirement_checks'])
for c in data['requirement_checks']:
    assert c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']
wait_ids = set()
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        lo, hi = w['lower_bound_seconds'], w['upper_bound_seconds']
        if lo is not None and hi is not None:
            assert 0 <= lo <= hi
usage_keys = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])

evidence_count = 0
line_counts = {}
def verify_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            p = Path(obj['path'])
            assert p.is_absolute() or '..' not in p.parts
            p = p if p.is_absolute() else R / p
            assert p.exists(), 'missing evidence: ' + str(p)
            if obj['origin'] == 'collector':
                assert p.is_relative_to(V), 'collector evidence outside verification_dir'
            if obj['origin'] == 'run':
                assert p.is_relative_to(R / 'evidences') or p.is_relative_to(R / 'workspace'), 'non-runtime evidence marked as runtime: ' + str(p)
            m = re.fullmatch(r'line (\d+)', obj['locator'] or '')
            if m:
                if p not in line_counts:
                    line_counts[p] = sum(1 for _ in p.open())
                assert int(m.group(1)) <= line_counts[p]
            evidence_count += 1
        for x in obj.values():
            verify_evidence(x)
    elif isinstance(obj, list):
        for x in obj:
            verify_evidence(x)
verify_evidence(data)
result = {'schema_validation': 'passed', 'duplicate_keys': 'absent',
          'run_and_message_times_match_runner': True, 'unique_ids_and_references': 'passed',
          'attempt_time_windows': 'passed', 'required_check_pairs': 'passed',
          't8_t9_source_identity': 'passed', 'evidence_paths_and_origins': 'passed',
          'evidence_reference_count': evidence_count, 'wait_event_count': len(wait_ids),
          'note': '只校验收集对象、事实关联和引用；未评分，未生成完成/成功标志。'}
(V / 'validation.log').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(result, ensure_ascii=False))
