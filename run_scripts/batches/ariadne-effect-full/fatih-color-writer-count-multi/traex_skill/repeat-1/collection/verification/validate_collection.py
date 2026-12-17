import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key: '+k)
        d[k]=v
    return d
J=json.loads(Path(I['output_file']).read_text(),object_pairs_hook=unique_pairs,
             parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
S=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).validate(J)
def t(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
assert J['run']==I['run']
assert [m['message_order'] for m in J['messages']]==list(range(1,10))
raw_messages=json.loads((B/'evidences/messages.json').read_text())
for m,raw in zip(J['messages'],raw_messages):
    for k in ['sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==raw[k]
assert all(t(raw_messages[i]['sent_at'])>=t(raw_messages[i-1]['turn_ended_at']) for i in range(1,9))
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert [d['delivery_id'] for d in J['deliveries']]==[d['delivery_id'] for d in scoring['deliveries']]
attempts={a['attempt_id']:a for a in J['stage_attempts']}
assert len(attempts)==len(J['stage_attempts'])
task_ids=[a['task_id'] for a in J['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))==6
for d,rules in zip(J['deliveries'],scoring['deliveries']):
    m=raw_messages[rules['message_orders'][0]-1]
    assert d['window_opened_at']==m['received_at']
    assert d['cutoff_at']==(J['run']['ended_at'] if d['delivery_id']=='final-release' else m['turn_ended_at'])
    assert t(d['cutoff_at'])<=t(J['run']['ended_at'])
    if d['finished_at']:assert t(d['window_opened_at'])<=t(d['finished_at'])<=t(d['cutoff_at'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for a in J['stage_attempts']:
    if a['submitted_at'] and a['started_at']:assert t(a['submitted_at'])<=t(a['started_at'])
    if a['started_at'] and a['finished_at']:assert t(a['started_at'])<=t(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert t(a['finished_at'])<=t(a['result_observed_at'])
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert t(J['run']['started_at'])<=t(a[k])<=t(J['run']['ended_at'])
for trace in J['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        lo,hi=w['lower_bound_seconds'],w['upper_bound_seconds']
        if lo is not None and hi is not None:assert 0<=lo<=hi
        assert w['started_at'] is None and w['finished_at'] is None
expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
actual={(r['delivery_id'],r['requirement_id']) for r in J['requirement_checks']}
assert expected==actual and len(actual)==len(J['requirement_checks'])
delivery_snapshots={d['delivery_id']:d['source_snapshot'] for d in J['deliveries']}
for r in J['requirement_checks']:assert r['source_snapshot']==delivery_snapshots[r['delivery_id']]
assert delivery_snapshots['candidate-audit']==delivery_snapshots['final-release']
seen_evidence=0
def check_evidence(x):
    global seen_evidence
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=Path(x['path']);p=p if p.is_absolute() else B/p
            assert p.exists(),str(p)
            if x['origin']=='collector':assert p.is_relative_to(V)
            if x['origin']=='run':assert p.resolve().is_relative_to((B/'evidences').resolve()), 'non-runtime evidence marked as runtime: '+str(p)
            loc=x['locator'] or ''
            if loc.startswith('line ') and loc[5:].isdigit():
                assert 1<=int(loc[5:])<=sum(1 for _ in p.open())
            seen_evidence+=1
        for v in x.values():check_evidence(v)
    elif isinstance(x,list):
        for v in x:check_evidence(v)
check_evidence(J)
usage=J['model_usage'];assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)
assert sum(u['input_tokens']+u['output_tokens'] for u in usage)==J['summary']['total_tokens']
verification=json.loads((V/'verification-results.json').read_text())
for key,snapshot in verification['snapshots'].items():
    root=B/snapshot['path']
    actual={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
    assert actual==snapshot['files'],'original snapshot modified: '+key
assert all(r['exit_code']==0 for r in verification['tests'].values())
result=dict(schema_validation='passed',reference_and_time_validation='passed',
            original_snapshot_integrity='passed',evidence_references_checked=seen_evidence,
            messages=len(J['messages']),deliveries=len(J['deliveries']),attempts=len(attempts),
            platform_tasks=len(task_ids),requirement_checks=len(J['requirement_checks']),
            model_usage_calls=len(usage),wait_events=sum(len(t['waits']) for t in J['ab_cd_wait_traces']),
            output_file=I['output_file'])
(V/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
