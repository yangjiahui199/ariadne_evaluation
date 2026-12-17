import json,pathlib,datetime,hashlib,jsonschema
V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key '+k)
        d[k]=v
    return d
d=json.loads(pathlib.Path(I['output_file']).read_text(),object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
s=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(s)
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==I['run']
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
start,end=dt(d['run']['started_at']),dt(d['run']['ended_at'])
attempts={a['attempt_id']:a for a in d['stage_attempts']}
assert len(attempts)==len(d['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
deliveries={a['delivery_id']:a for a in d['deliveries']}
for a in attempts.values():
    ts=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(start<=t<=end for t in ts),a['attempt_id']
    assert all(x<=y for x,y in zip(ts,ts[1:])),a['attempt_id']
    assert a['delivery_id'] in deliveries
for a in deliveries.values():
    assert dt(a['window_opened_at'])==start and dt(a['cutoff_at'])==end
    assert dt(a['snapshot_at'])<=end
    assert not a['finished_at'] or dt(a['finished_at'])<=end
    for ref in a['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use']=='current' and ref['reused_at'] is None
for trace in d['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
    ids=[w['wait_id'] for w in trace['waits']]
    assert len(ids)==len(set(ids))
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
u=[(x['session_id'],x['call_id']) for x in d['model_usage']]
assert len(u)==len(set(u))
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
expected=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
for delivery in expected:
    checks=[x for x in d['requirement_checks'] if x['delivery_id']==delivery['delivery_id']]
    assert sorted(x['requirement_id'] for x in checks)==sorted(delivery['requirement_ids'])
    assert all(x['source_snapshot']==deliveries[x['delivery_id']]['source_snapshot'] for x in checks)
def evidence_paths(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            p=pathlib.Path(obj['path'])
            assert (p if p.is_absolute() else B/p).exists(),obj['path']
            if obj['origin']=='collector':assert obj['path'].startswith('collection/verification/')
        for v in obj.values():evidence_paths(v)
    elif isinstance(obj,list):
        for v in obj:evidence_paths(v)
evidence_paths(d)
original=B/'evidences/delivery-snapshots/gofrs-uuid-urn-casefold'
scope=json.loads((V/'scope-inspection.json').read_text())
now={str(p.relative_to(original)):hashlib.sha256(p.read_bytes()).hexdigest() for p in original.rglob('*') if p.is_file()}
assert now==scope['candidate_file_sha256']
lines=[
 'Command: /usr/bin/python3 collection/verification/validate_collection.py',
 'JSON parsed as one object; duplicate keys and non-finite numbers rejected.',
 'Draft 2020-12 schema validated with date-time format checking.',
 'Run identity and recorded boundaries match collect-input.json.',
 'Attempt IDs, task deduplication, delivery references, wait references and time order checked.',
 'Requirement coverage, candidate bindings, token deduplication and totals checked.',
 'All evidence paths exist; collector evidence stays under collection/verification.',
 'Original delivery snapshot file hashes remain unchanged.',
 f"Records: {len(d['deliveries'])} delivery, {len(d['stage_attempts'])} attempts, {len(tasks)} platform tasks, {len(d['requirement_checks'])} requirement checks, {len(d['model_usage'])} model usage records.",
 'No scoring and no completion marker generated.'
]
(V/'validation.log').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
