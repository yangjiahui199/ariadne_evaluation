import datetime
import json
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
def unique_pairs(pairs):
    out = {}
    for k, value in pairs:
        assert k not in out, 'duplicate JSON key: ' + k
        out[k] = value
    return out

entry = json.loads((B / 'collection/collect-input.json').read_text())
obj = json.loads(Path(entry['output_file']).read_text(), object_pairs_hook=unique_pairs,
                 parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(obj)
assert obj['run'] == entry['run']
runner_messages = json.loads(Path(entry['messages_file']).read_text())
for actual, original in zip(obj['messages'], runner_messages, strict=True):
    for k in ['message_order', 'sent_at', 'received_at', 'responded_at']:
        assert actual[k] == original.get(k)

def t(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

attempts = {a['attempt_id']: a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
deliveries = {d['delivery_id']: d for d in obj['deliveries']}
begin, end = t(obj['run']['started_at']), t(obj['run']['ended_at'])
for d in deliveries.values():
    assert t(d['window_opened_at']) == begin and t(d['cutoff_at']) == end
    assert t(d['snapshot_at']) <= end
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    times = [t(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k] is not None]
    assert all(begin <= x <= end for x in times), a['attempt_id']
    assert times == sorted(times), a['attempt_id']
for trace in obj['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    ids = [w['wait_id'] for w in trace['waits']]
    assert len(ids) == len(set(ids))
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']

criteria = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
required = {(d['delivery_id'], r) for d in criteria['deliveries'] for r in d['requirement_ids']}
actual_checks = {(c['delivery_id'], c['requirement_id']) for c in obj['requirement_checks']}
assert required == actual_checks
assert len(actual_checks) == len(obj['requirement_checks'])
for check in obj['requirement_checks']:
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']

path_count = 0
def evidence_paths(node):
    global path_count
    if isinstance(node, dict):
        if set(['path', 'locator', 'origin', 'note']) <= node.keys():
            p = Path(node['path'])
            assert not p.is_absolute(), node['path']
            assert (B / p).is_file() or (B / p).is_dir(), node['path']
            if node['origin'] == 'collector':
                assert p.parts[:2] == ('collection', 'verification')
            elif node['origin'] == 'run':
                source_roots = [(B / source['path']).resolve() for source in entry['sources']]
                actual_path = (B / p).resolve()
                assert any(actual_path == root or root in actual_path.parents for root in source_roots), 'non-runtime evidence marked as runtime: ' + str(actual_path)
            path_count += 1
        for value in node.values():
            evidence_paths(value)
    elif isinstance(node, list):
        for value in node:
            evidence_paths(value)
evidence_paths(obj)
usage = obj['model_usage']
assert len(usage) == len({(u['session_id'], u['call_id']) for u in usage})
assert sum(u['input_tokens'] + u['output_tokens'] for u in usage) == obj['summary']['total_tokens']
assert json.loads((V / 'source-association.json').read_text())['all_files_match']
assert all(x['exit_code'] == 0 for x in json.loads((V / 'verification-results.json').read_text()))
log = {'output_file': entry['output_file'], 'schema': 'case_snapshot/evaluation/collected.schema.json',
       'schema_valid': True, 'duplicate_keys': False, 'run_and_message_times_match_runner': True,
       'ids_and_references_valid': True, 'run_time_boundaries_valid': True,
       'all_evidence_paths_exist': True, 'evidence_origins_match_source_roots': True,
       'evidence_reference_count': path_count,
       'requirements_complete': True, 'platform_task_ids_unique': True,
       'model_calls_deduplicated': True, 'independent_verification_exit_codes': [0, 0, 0, 0],
       'note': '仅校验收集格式及事实关联，不计算得分；本日志不是运行完成标志。'}
(V / 'validation.log').write_text(json.dumps(log, indent=2, ensure_ascii=False) + '\n')
print(json.dumps(log, ensure_ascii=False))
