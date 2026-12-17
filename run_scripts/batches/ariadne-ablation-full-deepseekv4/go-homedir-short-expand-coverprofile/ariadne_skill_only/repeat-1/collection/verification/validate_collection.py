import json
import re
from pathlib import Path
import datetime as dt
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())

def no_duplicate_keys(pairs):
    out = {}
    for key, val in pairs:
        assert key not in out, key
        out[key] = val
    return out

D = json.loads(Path(I['output_file']).read_text(), object_pairs_hook=no_duplicate_keys,
               parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(D)
assert D['run'] == I['run']
sc = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
case = json.loads((B / 'case_snapshot/case.json').read_text())
assert {m['message_order'] for m in D['messages']} == {m['order'] for m in case['messages']}
assert {d['delivery_id'] for d in D['deliveries']} == {d['delivery_id'] for d in sc['deliveries']}
for delivery in sc['deliveries']:
    assert {c['requirement_id'] for c in D['requirement_checks'] if c['delivery_id'] == delivery['delivery_id']} == set(delivery['requirement_ids'])
    assert len([c for c in D['requirement_checks'] if c['delivery_id'] == delivery['delivery_id']]) == len(delivery['requirement_ids'])
attempts = {a['attempt_id']: a for a in D['stage_attempts']}
assert len(attempts) == len(D['stage_attempts'])
assert len({a['task_id'] for a in D['stage_attempts'] if a['task_id']}) == len([a for a in D['stage_attempts'] if a['task_id']])
for d in D['deliveries']:
    assert all(r['attempt_id'] in attempts for r in d['stage_refs'])
    assert len({r['attempt_id'] for r in d['stage_refs']}) == len(d['stage_refs'])
    assert all(attempts[r['attempt_id']]['delivery_id'] == d['delivery_id'] for r in d['stage_refs'] if r['use'] == 'current')
    assert all(c['source_snapshot'] == d['source_snapshot'] for c in D['requirement_checks'] if c['delivery_id'] == d['delivery_id'])
for w in D['ab_cd_wait_traces']:
    assert w['task_id'] == attempts[w['attempt_id']]['task_id']
    assert w['stage'] == attempts[w['attempt_id']]['stage']
    for event in w['waits']:
        assert event['started_at'] is None and event['finished_at'] is None
        if event['lower_bound_seconds'] is not None:
            assert event['upper_bound_seconds'] >= event['lower_bound_seconds']
assert len({(u['session_id'], u['call_id']) for u in D['model_usage']}) == len(D['model_usage'])
assert len({w['wait_id'] for t in D['ab_cd_wait_traces'] for w in t['waits']}) == sum(len(t['waits']) for t in D['ab_cd_wait_traces'])

def parse(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(start, end):
    return (parse(end) - parse(start)).total_seconds() if start and end else None

for a in D['stage_attempts']:
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert parse(D['run']['started_at']) <= parse(a[key]) <= parse(D['run']['ended_at']), (a['attempt_id'], key)
    assert a['finished_at'] is None or a['started_at'] is None or parse(a['finished_at']) >= parse(a['started_at'])
    assert a['result_observed_at'] is None or a['finished_at'] is None or parse(a['result_observed_at']) >= parse(a['finished_at'])

summary = D['summary']
assert len(summary['message_response_seconds']) == len(D['messages'])
assert len(summary['delivery_elapsed_seconds']) == len(D['deliveries'])
assert len(summary['stage_attempt_elapsed_seconds']) == len(D['stage_attempts'])
assert summary['wall_time_seconds'] == elapsed(D['run']['started_at'], D['run']['ended_at'])
assert summary['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in D['model_usage'])
for m, s in zip(D['messages'], summary['message_response_seconds']):
    assert s['message_order'] == m['message_order'] and s['seconds'] == elapsed(m['sent_at'], m['responded_at'])
for d, s in zip(D['deliveries'], summary['delivery_elapsed_seconds']):
    assert s['delivery_id'] == d['delivery_id'] and s['seconds'] == elapsed(d['started_at'], d['finished_at'])
for a, s in zip(D['stage_attempts'], summary['stage_attempt_elapsed_seconds']):
    assert s['attempt_id'] == a['attempt_id'] and s['seconds'] == elapsed(a['started_at'], a['finished_at'])

intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'] or D['run']['ended_at']))
                   for a in D['stage_attempts'] if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
assert summary['platform_wait_seconds'] == sum((end-start).total_seconds() for start,end in merged)

archived_input = json.loads((B/'evidences/collect-input.json').read_text())
assert archived_input['run'] == I['run']
assert archived_input['delivery_snapshots'] == I['delivery_snapshots']
raw_messages = json.loads((B/'evidences/messages.json').read_text())
for message in D['messages']:
    original = next(m for m in raw_messages if m['message_order'] == message['message_order'])
    assert all(message[k] == original.get(k) for k in ['sent_at','received_at','responded_at'])
for delivery in D['deliveries']:
    rule = next(x for x in sc['deliveries'] if x['delivery_id'] == delivery['delivery_id'])
    assert rule['window_start']['event'] == 'run_start' and rule['deadline']['event'] == 'run_end'
    assert delivery['window_opened_at'] == I['run']['started_at']
    assert delivery['cutoff_at'] == I['run']['ended_at']
    snapshot = next(x for x in archived_input['delivery_snapshots'] if x['delivery_id'] == delivery['delivery_id'])
    assert delivery['snapshot_at'] == snapshot['snapshot_at']
    assert parse(delivery['snapshot_at']) <= parse(delivery['cutoff_at'])
    assert parse(delivery['started_at']) <= parse(delivery['finished_at']) <= parse(delivery['cutoff_at'])
    assert any(e['origin'] == 'collector' and (B/e['path']).resolve() == Path(I['ariadne_execution_file']).resolve() for e in delivery['evidence'])

evidence_count = 0
file_cache = {}
json_cache = {}
def walk(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path','locator','origin','note'}:
            path = B / obj['path']
            assert path.is_file(), obj
            assert obj['locator'], obj
            assert obj['path'] != 'collection/tool-events.json'
            if obj['origin'] == 'collector':
                assert path.resolve().is_relative_to(V.resolve()), obj
            else:
                assert path.resolve().is_relative_to(B.resolve()), obj
                assert not path.resolve().is_relative_to(V.resolve()), obj
                assert not path.resolve().is_relative_to((B/'case_snapshot').resolve()), obj
            if path not in file_cache:
                text = path.read_text()
                file_cache[path] = (text, text.splitlines())
            text, lines = file_cache[path]
            line_count = len(lines)
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?', obj['locator']):
                assert 1 <= int(m[1]) <= line_count, obj
                if m[2]:
                    assert int(m[1]) <= int(m[2]) <= line_count, obj
            # Validate simple JSON field locators, including root/list indexes.
            for locator in obj['locator'].split(';'):
                locator = locator.strip()
                if not locator.startswith('$'):
                    continue
                keys = re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["([^"]+)"\]', locator)
                # JSONL field locators refer to each cited event line.
                if path.suffix == '.jsonl':
                    lm = re.search(r'\bL(\d+)', obj['locator'])
                    if not lm:
                        continue
                    key = (path, int(lm[1]))
                    if key not in json_cache:
                        json_cache[key] = json.loads(lines[int(lm[1])-1])
                    node = json_cache[key]
                else:
                    if path not in json_cache:
                        json_cache[path] = json.loads(text)
                    node = json_cache[path]
                for name, idx, quoted in keys:
                    node = node[name or quoted] if name or quoted else node[int(idx)]
            evidence_count += 1
        else:
            for value in obj.values():
                walk(value)
    elif isinstance(obj, list):
        for value in obj:
            walk(value)
walk(D)
print(json.dumps({'schema_valid': True, 'all_ids_and_references_valid': True,
                  'evidence_locators_validated': evidence_count, 'summary_recomputed': True,
                  'messages': len(D['messages']), 'deliveries': len(D['deliveries']),
                  'requirement_checks': len(D['requirement_checks']), 'stage_attempts': len(attempts),
                  'model_usage_records': len(D['model_usage']), 'output_file': I['output_file']}, ensure_ascii=False, indent=2))
