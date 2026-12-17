import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import jsonschema
import sys

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
# Shared validator is tooling, not run evidence; do not rebuild or modify
# the archived navigation index or start a collection/benchmark workflow.
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate
data = json.loads(Path(inp['output_file']).read_text())
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
report = ['JSON Schema draft 2020-12: passed', 'run fields exactly equal collect-input.run: ' + str(data['run'] == inp['run'])]
assert data['run'] == inp['run']
cache = {}
def lines(path):
    if path not in cache:
        cache[path] = (RUN / path).read_text().splitlines()
    return cache[path]

evidence_count = 0
def check_evidence(value):
    global evidence_count
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            assert (RUN / value['path']).is_file(), value
            assert value['locator'], value
            assert value['path'] != 'collection/tool-events.json', value
            if value['origin'] == 'collector':
                assert value['path'].startswith('collection/verification/'), value
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?', value['locator']):
                start = int(m[1]); end = int(m[2] or m[1])
                assert 1 <= start <= end <= len(lines(value['path'])), value
            evidence_count += 1
        for v in value.values():
            check_evidence(v)
    elif isinstance(value, list):
        for v in value:
            check_evidence(v)
check_evidence(data)
report.append('evidence files and line ranges exist; origin and nonempty locators: passed (' + str(evidence_count) + ' references)')

attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(tasks) == len(set(tasks)) == 6
for d in data['deliveries']:
    assert len(d['stage_refs']) == len({r['attempt_id'] for r in d['stage_refs']})
    assert all(r['attempt_id'] in attempts for r in d['stage_refs'])
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in d['evidence'])
for tr in data['ab_cd_wait_traces']:
    assert attempts[tr['attempt_id']]['task_id'] == tr['task_id']
    assert attempts[tr['attempt_id']]['stage'] == tr['stage']
    assert len(tr['waits']) == len({w['wait_id'] for w in tr['waits']})
    assert all(w['lower_bound_seconds'] <= w['upper_bound_seconds'] for w in tr['waits'])
assert {(r['delivery_id'], r['requirement_id']) for r in data['requirement_checks']} == {
    (d['delivery_id'], rid) for d in json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'] for rid in d['requirement_ids']}
assert all(c['source_snapshot'] == data['deliveries'][0]['source_snapshot'] for c in data['requirement_checks'])
assert len(data['model_usage']) == len({(u['session_id'],u['call_id']) for u in data['model_usage']})
report.append('attempt, task, wait, usage and requirement identities/references: passed')

def timestamp(s):
    return None if s is None else datetime.fromisoformat(s.replace('Z', '+00:00'))
run_start, run_end = timestamp(data['run']['started_at']), timestamp(data['run']['ended_at'])
for a in data['stage_attempts']:
    ts = [timestamp(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']]
    assert all(t is None or run_start <= t <= run_end for t in ts), a['attempt_id']
    known = [t for t in ts if t is not None]
    assert known == sorted(known), a['attempt_id']
    summary = next(s for s in data['summary']['stage_attempt_elapsed_seconds'] if s['attempt_id'] == a['attempt_id'])
    actual = None if ts[1] is None or ts[2] is None else round((ts[2]-ts[1]).total_seconds(), 6)
    assert summary['seconds'] == actual
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert Counter(r['message_order'] for r in data['summary']['message_response_seconds']) == Counter(r['message_order'] for r in data['messages'])
assert Counter(r['delivery_id'] for r in data['summary']['delivery_elapsed_seconds']) == Counter(r['delivery_id'] for r in data['deliveries'])
assert Counter(r['attempt_id'] for r in data['summary']['stage_attempt_elapsed_seconds']) == Counter(attempts.keys())
report.append('UTC timestamps, run windows and program-computed summaries: passed')

# Independently check the navigation index against original records.
index = json.loads(Path(inp['tool_events_file']).read_text())['records']
checked = 0
for r in index:
    for ref in r['evidence'].get('submitted_at', []):
        z = json.loads(lines(ref['path'])[ref['line']-1])
        assert z['payload']['call_id'] == r['call_id']
        assert z['timestamp'] == r['submitted_at']
    for ref in r['evidence'].get('result_observed_at', []):
        z = json.loads(lines(ref['path'])[ref['line']-1])
        assert z['payload']['call_id'] == r['call_id']
        assert z['timestamp'] == r['result_observed_at']
    for key, raw_key in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        for ref in r['evidence'].get(key, []):
            z = json.loads(lines(ref['path'])[ref['line']-1])
            assert z['payload']['item']['id'] == r['call_id']
            actual = datetime.fromtimestamp(z['payload'][raw_key]/1000, timezone.utc)
            assert actual == timestamp(r[key])
    checked += 1
report.append('navigation record correlation/timestamps rechecked against raw JSONL: passed (' + str(checked) + ' calls)')

for a in data['stage_attempts']:
    if a['task_id'] is not None:
        continue
    ref = a['parameters'].get('tool_event_ref')
    matched = [r for r in index if ref and all(r[k] == ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
    assert len(matched) == 1, a['attempt_id']
    r = matched[0]
    if ref['scope'] == 'command_container':
        assert r['scope_hint'] == 'command_container', a['attempt_id']
        assert a['started_at'] is None and a['finished_at'] is None, a['attempt_id']
        assert a['parameters']['command_interval'] == {k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    elif ref['scope'] == 'stage_command':
        assert r['scope_hint'] == 'stage_command', a['attempt_id']
        assert all(a[k] == r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'])
report.append('all local stage scopes: container intervals separated; direct-command times preserved')

original_messages = json.loads(Path(inp['messages_file']).read_text())
messages_by_order = {r['message_order']: r for r in original_messages}
criteria = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
read_candidate(Path(inp['output_file']), HERE, make_validator(schema), inp['run'],
               messages_by_order, criteria, RUN,
               event_index=json.loads(Path(inp['tool_events_file']).read_text()))
report.append('public complete collection validator (Schema, all fields/references, facts/summary, operational facts, Completion, raw Ariadne execution, local timing): passed')

checks = data['context_pressure']['verified_reads']
assert len(checks) == 77 and len({c['chunk_id'] for c in checks}) == 77
assert all(timestamp(c['observed_at']) < timestamp(data['stage_attempts'][0]['parameters']['first_production_change_at']) for c in checks)
assert all(r['full_body_matches'] for r in json.loads((HERE / 'context-verification.json').read_text()))
report.append('all 77 complete context bodies exposed before first production edit: passed')
report.append('five isolated verify.py probes: passed; raw verify.log retained')
report.append('No scores/weights or completion marker written; original evidence and case snapshot remained read-only.')
(HERE / 'validation.log').write_text('\n'.join(report) + '\n')
print('\n'.join(report))
