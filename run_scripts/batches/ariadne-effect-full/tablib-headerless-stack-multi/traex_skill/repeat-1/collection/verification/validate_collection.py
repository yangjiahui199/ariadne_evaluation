import json
from pathlib import Path
from datetime import datetime
from collections import Counter
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
O=json.loads(Path(I['output_file']).read_text())
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(O)
def unique(xs):
    assert len(xs)==len(set(xs)),xs
def time(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def ordered(a,b):return not(a and b) or time(a)<=time(b)
unique([x['message_order'] for x in O['messages']])
assert [x['message_order'] for x in O['messages']]==list(range(1,10))
assert O['run']==I['run']
recorded=json.loads((B/'evidences/messages.json').read_text())
for actual,expected in zip(O['messages'],recorded):
    for k in ['sent_at','received_at','responded_at','turn_ended_at']:assert actual[k]==expected.get(k)
for prev,nxt in zip(O['messages'],O['messages'][1:]):assert ordered(prev['turn_ended_at'],nxt['sent_at'])
unique([x['delivery_id'] for x in O['deliveries']])
unique([x['attempt_id'] for x in O['stage_attempts']])
unique([x['task_id'] for x in O['stage_attempts'] if x['task_id']])
unique([(x['session_id'],x['call_id']) for x in O['model_usage']])
unique([(x['delivery_id'],x['requirement_id']) for x in O['requirement_checks']])
assert {(x['delivery_id'],x['requirement_id']) for x in O['requirement_checks']}=={(x['delivery_id'],r) for x in S['deliveries'] for r in x['requirement_ids']}
D={x['delivery_id']:x for x in O['deliveries']}
A={x['attempt_id']:x for x in O['stage_attempts']}
for d,expected in zip(O['deliveries'],S['deliveries']):
    order=expected['message_orders'][0]
    assert d['window_opened_at']==O['messages'][order-1]['received_at']
    assert d['cutoff_at']==(I['run']['ended_at'] if order==9 else O['messages'][order-1]['turn_ended_at'])
    assert ordered(d['window_opened_at'],d['snapshot_at']) and ordered(d['snapshot_at'],d['cutoff_at'])
    assert ordered(d['started_at'],d['finished_at']) and ordered(d['finished_at'],d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in A
        a=A[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for a in A.values():
    assert ordered(a['submitted_at'],a['started_at']) and ordered(a['started_at'],a['finished_at'])
    assert ordered(a['finished_at'],a['result_observed_at'])
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        assert ordered(I['run']['started_at'],a[k]) and ordered(a[k],I['run']['ended_at'])
        if a['delivery_id']:
            assert ordered(D[a['delivery_id']]['window_opened_at'],a[k]) and ordered(a[k],D[a['delivery_id']]['cutoff_at'])
for r in O['requirement_checks']:assert r['source_snapshot']==D[r['delivery_id']]['source_snapshot']
assert D['candidate-audit']['source_snapshot']==D['final-release']['source_snapshot']
assert O['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in O['model_usage'])
assert not any(a['stage'] in ['ci.deploy','ab','cd'] for a in A.values())
assert not O['ab_cd_wait_traces']
assert D['final-release']['finished_at'] is None and D['final-release']['artifact_id'] is None
paths=[]
def evidence_walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=Path(x['path']);assert not p.is_absolute(),p
            assert (B/p).exists(),p
            if x['origin']=='run':assert str(p).startswith('evidences/'),p
            if x['origin']=='collector':assert str(p).startswith('collection/verification/'),p
            paths.append(str(p))
        for v in x.values():evidence_walk(v)
    elif isinstance(x,list):
        for v in x:evidence_walk(v)
evidence_walk(O)
for x in I['delivery_snapshots']:
    archived=B/x['path'];m=json.loads((V/(x['delivery_id']+'-inspection.json')).read_text())['full_archived_manifest']
    import hashlib
    for f in m:assert hashlib.sha256((archived/f['path']).read_bytes()).hexdigest()==f['sha256']
report={'output_file':'collection/verification/candidate.json','schema_validation':'passed','reference_validation':'passed',
        'evidence_origin_validation':'passed',
        'time_association_validation':'passed','source_archive_integrity_validation':'passed','message_records':len(O['messages']),
        'deliveries':len(D),'stage_attempts':len(A),'requirement_checks':len(O['requirement_checks']),
        'model_usage_records':len(O['model_usage']),'unique_evidence_paths':len(set(paths)),
        'notes':['Validation report only; no completion marker or score generated.']}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
