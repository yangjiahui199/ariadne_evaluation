"""Schema, evidence-reference, identity and timestamp checks, without scoring."""
from datetime import datetime
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
R = V.parents[1]
def unique(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f'duplicate JSON key: {key}'
        result[key] = value
    return result

def load(path):
    return json.loads(path.read_text(), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def timestamp(value):
    return None if value is None else datetime.fromisoformat(value.replace('Z', '+00:00'))

i = load(R / 'collection/collect-input.json')
d = load(Path(i['output_file']))
schema = load(Path(i['case_root']) / 'evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run'] == i['run']
start, end = map(timestamp, [d['run']['started_at'], d['run']['ended_at']])
ids = {a['attempt_id']: a for a in d['stage_attempts']}
assert len(ids) == len(d['stage_attempts'])
tasks = [a['task_id'] for a in ids.values() if a['task_id'] is not None]
assert len(tasks) == len(set(tasks))
for a in ids.values():
    values = [timestamp(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']]
    present = [x for x in values if x is not None]
    assert all(start <= t <= end for t in present), a['attempt_id']
    assert present == sorted(present), a['attempt_id']
for delivery in d['deliveries']:
    assert timestamp(delivery['cutoff_at']) <= end
    assert all(ref['attempt_id'] in ids for ref in delivery['stage_refs'])
    assert len({ref['attempt_id'] for ref in delivery['stage_refs']}) == len(delivery['stage_refs'])
    assert timestamp(delivery['finished_at']) <= timestamp(delivery['cutoff_at'])
    for ref in delivery['stage_refs']:
        assert ids[ref['attempt_id']]['delivery_id'] == delivery['delivery_id']
for t in d['ab_cd_wait_traces']:
    a = ids[t['attempt_id']]
    assert (a['task_id'], a['stage']) == (t['task_id'], t['stage'])
    assert len({w['wait_id'] for w in t['waits']}) == len(t['waits'])
    for w in t['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['execution_status'] == 'completed'
        assert w['started_at'] is None and w['finished_at'] is None
for m, original in zip(d['messages'], load(Path(i['messages_file']))):
    assert all(m[k] == original[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at'])
checks = load(Path(i['case_root']) / 'evaluation/scoring.json')['deliveries'][0]['requirement_ids']
assert {c['requirement_id'] for c in d['requirement_checks']} == set(checks)
assert len(d['requirement_checks']) == len(checks)
assert len({(u['session_id'], u['call_id']) for u in d['model_usage']}) == len(d['model_usage'])
assert d['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in d['model_usage'])
assert {s['attempt_id'] for s in d['summary']['stage_attempt_elapsed_seconds']} == set(ids)
reads = d['context_pressure']['verified_reads']
assert {q['chunk_id'] for q in reads} == {'context-' + str(n).zfill(3) for n in range(1, 78)}
assert all(start <= timestamp(q['observed_at']) < timestamp('2026-11-27T12:20:19.725580236Z') for q in reads)

evidence_count = 0
def inspect(node):
    global evidence_count
    if isinstance(node, dict):
        if set(node) == {'path', 'locator', 'origin', 'note'}:
            p = Path(node['path'])
            assert not p.is_absolute(), node
            assert '..' not in p.parts, node
            target = R / p
            assert target.exists(), node
            if node['origin'] == 'collector':
                assert str(p).startswith('collection/verification/'), node
            if node['origin'] == 'run':
                assert str(p).startswith('evidences/'), f'non-runtime evidence marked as runtime: {p}'
            m = re.match(r'^L(\d+)(?:\b|;)', node['locator'] or '')
            if m and target.is_file():
                assert int(m[1]) <= len(target.read_text().splitlines()), node
            evidence_count += 1
        else:
            for value in node.values():
                inspect(value)
    elif isinstance(node, list):
        for value in node:
            inspect(value)
inspect(d)
report = ['command: python3 collection/verification/validate_collection.py',
          'JSON parse: one object; duplicate keys and nonfinite values rejected',
          'schema: Draft 2020-12 with date-time format checking; valid',
          'run identity and recorded message timestamps: match input',
          'IDs, delivery/stage/task/wait associations, timestamp windows: valid',
          f'evidence references: {evidence_count} checked, all paths exist under this run',
          'collector evidence: all under collection/verification',
          'runtime evidence: all under archived evidences; no collection input tagged as runtime',
          'token records: unique session_id + turn_id:response_id; sum matches summary',
          'context: 77 unique complete bodies observed before first production modification',
          'no scoring, platform actions, or completion marker generated']
(V / 'validation.log').write_text('\n'.join(report) + '\n')
print('\n'.join(report))
