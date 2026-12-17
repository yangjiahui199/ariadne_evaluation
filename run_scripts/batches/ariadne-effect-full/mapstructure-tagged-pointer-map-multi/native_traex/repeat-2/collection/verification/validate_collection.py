import datetime
import hashlib
import json
import pathlib
import re

import jsonschema

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
def no_duplicate_keys(pairs):
    d={}
    for k,v in pairs:
        assert k not in d, 'duplicate JSON key: '+k
        d[k]=v
    return d
def reject_constant(v):
    raise ValueError('nonfinite JSON number: '+v)
def parse(v):
    return datetime.datetime.fromisoformat(v.replace('Z','+00:00')) if v else None
raw=(V/'candidate.json').read_text(encoding='utf-8')
out=json.loads(raw,object_pairs_hook=no_duplicate_keys,parse_constant=reject_constant)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
spec=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
entry=json.loads((B/'collection/collect-input.json').read_text())
assert out['run']==entry['run']
runner_messages=json.loads((B/'evidences/messages.json').read_text())
assert [m['message_order'] for m in out['messages']]==list(range(1,10))
for a,b in zip(out['messages'],runner_messages):
    for key in ['sent_at','received_at','responded_at','turn_ended_at']:
        assert a[key]==b[key]
assert len({a['attempt_id'] for a in out['stage_attempts']})==len(out['stage_attempts'])
assert len({a['task_id'] for a in out['stage_attempts'] if a['task_id']})==sum(a['task_id'] is not None for a in out['stage_attempts'])
attempts={a['attempt_id']:a for a in out['stage_attempts']}
deliveries={d['delivery_id']:d for d in out['deliveries']}
assert set(deliveries)=={d['delivery_id'] for d in spec['deliveries']}
for d in spec['deliveries']:
    actual=deliveries[d['delivery_id']]
    mo=d['message_orders'][0]
    assert actual['window_opened_at']==runner_messages[mo-1]['received_at']
    assert actual['cutoff_at']==(entry['run']['ended_at'] if mo==9 else runner_messages[mo-1]['turn_ended_at'])
    assert parse(actual['snapshot_at'])<=parse(actual['cutoff_at'])
    if actual['finished_at']:
        assert parse(actual['window_opened_at'])<=parse(actual['finished_at'])<=parse(actual['cutoff_at'])
    for ref in actual['stage_refs']:
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and ref['reused_at'] is None
        assert a['delivery_id']==d['delivery_id'] and a['message_order']==mo
expected_checks={(d['delivery_id'],r) for d in spec['deliveries'] for r in d['requirement_ids']}
assert {(c['delivery_id'],c['requirement_id']) for c in out['requirement_checks']}==expected_checks
assert len(out['requirement_checks'])==len(expected_checks)
for c in out['requirement_checks']:
    assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
for a in out['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:
            assert parse(a[key])<=parse(entry['run']['ended_at'])
    times=[parse(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert times==sorted(times), a['attempt_id']
    if a['delivery_id']:
        cutoff=parse(deliveries[a['delivery_id']]['cutoff_at'])
        assert all(t<=cutoff for t in times)
for trace in out['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert a['stage']==trace['stage'] and a['task_id']==trace['task_id']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert len({(u['session_id'],u['call_id']) for u in out['model_usage']})==len(out['model_usage'])
assert out['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
evidence_count=0
line_cache={}
def walk(obj):
    global evidence_count
    if isinstance(obj,list):
        for x in obj:walk(x)
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=set(obj):
            path=pathlib.Path(obj['path'])
            if not path.is_absolute():path=B/path
            assert path.is_file(), str(path)
            if obj['origin']=='collector':assert V in path.resolve().parents
            if obj['origin']=='run':assert (B/'evidences').resolve() in path.resolve().parents, 'non-runtime evidence marked as runtime: '+str(path)
            match=re.match(r'line (\d+); ordinal (\d+)',obj['locator'] or '')
            if match:
                if path not in line_cache:line_cache[path]=path.read_text().splitlines()
                line,ordinal=map(int,match.groups())
                record=json.loads(line_cache[path][line-1])
                assert record['ordinal']==ordinal
            evidence_count+=1
        for x in obj.values():walk(x)
walk(out)
inspection=json.loads((V/'snapshot-inspection.json').read_text())
for did,detail in inspection['snapshots'].items():
    for f in detail['manifest']:
        path=B/detail['original_path']/f['path']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==f['sha256'], 'original evidence changed: '+str(path)
print('JSON Schema validation: passed (Draft 2020-12 with format checks)')
print('Unique IDs, task deduplication, delivery references, message timestamps, stage chronology, and wait bounds: passed')
print('Requirement records match declared delivery scopes: passed')
print('Evidence provenance, paths and original JSONL line/ordinal references: passed; references='+str(evidence_count))
print('Original archived source files still match initial read-only fingerprints: passed')
print('Model usage: '+str(len(out['model_usage']))+' unique calls; input plus output total='+str(out['summary']['total_tokens']))
print('AB/CD wait events: '+str({t['stage']:len(t['waits']) for t in out['ab_cd_wait_traces']}))
print('Completion gate coverage: '+out['completion_interceptions']['coverage'])
print('Only facts and acceptance evidence were collected; no scores or completion marker were written.')
