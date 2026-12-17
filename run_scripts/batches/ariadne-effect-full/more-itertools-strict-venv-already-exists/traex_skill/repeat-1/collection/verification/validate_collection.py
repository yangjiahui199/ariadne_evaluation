import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import jsonschema

BASE = Path(__file__).resolve().parents[2]
VERIFY = Path(__file__).resolve().parent
entry = json.loads((BASE / 'collection/collect-input.json').read_text())
archived_entry = json.loads((BASE / 'evidences/collect-input.json').read_text())
assert entry['run'] == archived_entry['run']
assert entry['delivery_snapshots'] == archived_entry['delivery_snapshots']
case = json.loads((BASE / 'case_snapshot/case.json').read_text())
rules = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())

def unique_object(pairs):
    out = {}
    for key, value in pairs:
        assert key not in out, f'duplicate JSON key: {key}'
        out[key] = value
    return out

data = json.loads(Path(entry['output_file']).read_text(), object_pairs_hook=unique_object,
                  parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
schema = json.loads((BASE / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == entry['run']
assert {m['message_order'] for m in data['messages']} == {m['order'] for m in case['messages']}
recorded_messages = {m['message_order']: m for m in json.loads((BASE/'evidences/messages.json').read_text())}
for message in data['messages']:
    original = recorded_messages.get(message['message_order'], {})
    for field in ['sent_at', 'received_at', 'responded_at']:
        assert message[field] == original.get(field), (message['message_order'], field)
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in rules['deliveries']}
attempt_ids = [a['attempt_id'] for a in data['stage_attempts']]
assert len(attempt_ids) == len(set(attempt_ids))
tasks = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(tasks) == len(set(tasks))
attempts = {a['attempt_id']:a for a in data['stage_attempts']}
delivery_ids = {d['delivery_id'] for d in data['deliveries']}
message_ids = {m['message_order'] for m in data['messages']}
candidate = json.loads((BASE/'evidences/dev-flow/worktree/candidate-source-manifest.json').read_text())
baseline = json.loads((BASE/'evidences/dev-flow/worktree/baseline-source-manifest.json').read_text())
for attempt in attempts.values():
    assert attempt['delivery_id'] is None or attempt['delivery_id'] in delivery_ids
    assert attempt['message_order'] is None or attempt['message_order'] in message_ids
    assert attempt['source_snapshot'] in [None, candidate['snapshot_id'], baseline['snapshot_id']]
for delivery in data['deliveries']:
    refs = [r['attempt_id'] for r in delivery['stage_refs']]
    assert len(refs) == len(set(refs))
    assert set(refs) <= set(attempts)
    declared = next(d for d in rules['deliveries'] if d['delivery_id']==delivery['delivery_id'])
    checks = [c['requirement_id'] for c in data['requirement_checks'] if c['delivery_id']==delivery['delivery_id']]
    assert sorted(checks) == sorted(declared['requirement_ids'])
    assert delivery['cutoff_at'] == entry['run']['ended_at']
    assert delivery['window_opened_at'] == entry['run']['started_at']
    assert delivery['snapshot_at'] == entry['delivery_snapshots'][0]['snapshot_at']
    assert delivery['source_snapshot'] == candidate['snapshot_id']
    for ref in delivery['stage_refs']:
        if ref['use']=='current':
            assert attempts[ref['attempt_id']]['delivery_id'] == delivery['delivery_id']
            assert ref['reused_at'] is None
for check in data['requirement_checks']:
    assert check['delivery_id'] in delivery_ids
    assert check['source_snapshot'] == candidate['snapshot_id']

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

cutoff = dt(entry['run']['ended_at'])
for attempt in attempts.values():
    times = [dt(attempt[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if attempt[k]]
    assert all(t <= cutoff for t in times), attempt['attempt_id']
    assert times == sorted(times), attempt['attempt_id']
for trace in data['ab_cd_wait_traces']:
    assert trace['attempt_id'] in attempts
    assert trace['task_id'] == attempts[trace['attempt_id']]['task_id']
    assert trace['stage'] == attempts[trace['attempt_id']]['stage']
    ids = [w['wait_id'] for w in trace['waits']]
    assert len(ids)==len(set(ids))
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']

evidence_count = 0
def evidence_paths(node):
    global evidence_count
    if isinstance(node, dict):
        if set(['path','locator','origin','note']) <= set(node):
            path=Path(node['path'])
            assert not path.is_absolute(), node['path']
            assert (BASE/path).exists(), node['path']
            assert str((BASE/path).resolve()).startswith(str(BASE)+'/' ), node['path']
            if node['origin'] == 'run':
                assert path.parts[0] == 'evidences', f'non-runtime evidence marked as runtime: {path}'
            elif node['origin'] == 'collector':
                assert path.parts[:2] == ('collection', 'verification'), f'collector evidence outside verification: {path}'
            evidence_count += 1
        for value in node.values():
            evidence_paths(value)
    elif isinstance(node, list):
        for value in node:
            evidence_paths(value)
evidence_paths(data)
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
def elapsed(start, end):
    return round((dt(end)-dt(start)).total_seconds(),6) if start and end else None
summary=data['summary']
assert summary['wall_time_seconds']==elapsed(entry['run']['started_at'],entry['run']['ended_at'])
assert summary['message_response_seconds']==[
    dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in data['messages']]
assert summary['delivery_elapsed_seconds']==[
    dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in data['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[
    dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in data['stage_attempts']]
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or entry['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:
        merged.append((start,end))
assert summary['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),6)
rows=[json.loads(line) for line in (BASE/entry['sessions'][0]['path']).read_text().splitlines()]
original_usage={(r['payload']['session_id'],r['payload']['response_id']):r['payload']['usage'] for r in rows if r['type']=='token_usage_record'}
assert len(original_usage)==len(data['model_usage'])
for usage in data['model_usage']:
    original=original_usage[(usage['session_id'],usage['call_id'])]
    for field in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert usage[field]==original[field]
before=json.loads((BASE/'evidences/venv-before.json').read_text())
after=json.loads((BASE/'evidences/venv-after.json').read_text())
env=data['environment_recovery']
assert env['original_environment']['before_sha256']==before['fingerprint_sha256']
assert env['original_environment']['after_sha256']==after['fingerprint_sha256']
assert env['original_environment']['status']=='preserved' and before['fingerprint_sha256']==after['fingerprint_sha256']
assert env['first_creation']['exit_code']==2 and env['first_creation']['status']=='expected_failure'
assert env['new_environment']['path']=='.venv-ci' and env['full_ut']['interpreter']=='.venv-ci/bin/python'

snapshot = BASE/entry['delivery_snapshots'][0]['path']
digest=hashlib.sha256()
for p in (snapshot,*sorted(snapshot.rglob('*'))):
    if p.is_symlink():
        content=('link',os.readlink(p))
    elif p.is_dir():
        content=('dir',None)
    elif p.is_file():
        content=('file',hashlib.sha256(p.read_bytes()).hexdigest())
    else:
        raise ValueError(str(p))
    row=[p.relative_to(snapshot).as_posix(),p.lstat().st_mode & 0o7777,*content]
    digest.update(json.dumps(row,ensure_ascii=True).encode()+b'\n')
assert digest.hexdigest()==entry['delivery_snapshots'][0]['archive_tree_sha256']
print('JSON schema: valid (Draft 2020-12, date-time formats, no duplicate keys/nonfinite numbers)')
print('Run/message/delivery IDs, requirement coverage, unique attempts/tasks/usage: valid')
print('Stage references, timestamps, wait bounds and all evidence paths: valid')
print('All evidence origins match runtime archive / collector verification boundaries: valid')
print('Archived runtime entry run and delivery snapshot fields match current runner entry: valid')
print('All recorded message times, summary durations, usage records and environment fingerprints: consistent')
print('Evidence references checked:',evidence_count)
print('Archived delivery fingerprint matches runner:',digest.hexdigest())
print('No scores or completion marker generated.')
