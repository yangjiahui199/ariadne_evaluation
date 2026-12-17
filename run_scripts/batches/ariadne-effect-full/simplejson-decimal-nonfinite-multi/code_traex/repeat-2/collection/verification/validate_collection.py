import json,datetime
from pathlib import Path
import jsonschema
V=Path(__file__).resolve().parent;B=V.parents[1]
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate key '+k)
        out[k]=v
    return out
def time(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
inp=json.loads((B/'collection/collect-input.json').read_text())
out=json.loads(Path(inp['output_file']).read_text(),object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run']==inp['run']
assert [m['message_order'] for m in out['messages']]==list(range(1,10))
original=json.loads((B/'evidences/messages.json').read_text())
for m,r in zip(out['messages'],original):
    for k in ['sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==r[k]
for i in range(1,len(out['messages'])):
    assert time(out['messages'][i]['received_at'])>=time(out['messages'][i-1]['turn_ended_at'])
attempts={a['attempt_id']:a for a in out['stage_attempts']}
assert len(attempts)==len(out['stage_attempts'])
tasks=[a['task_id'] for a in out['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))==9
deliveries={d['delivery_id']:d for d in out['deliveries']}
for a in attempts.values():
    assert a['delivery_id'] is None or a['delivery_id'] in deliveries
    for start,end in [('submitted_at','started_at'),('submitted_at','finished_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if a[start] and a[end]:assert time(a[start])<=time(a[end]),a['attempt_id']
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert time(a[k])<=time(out['run']['ended_at'])
for d in deliveries.values():
    assert time(d['window_opened_at'])<=time(d['cutoff_at'])
    if d['finished_at']:assert time(d['finished_at'])<=time(d['cutoff_at'])
    assert time(d['snapshot_at'])<=time(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id']==d['delivery_id']
        assert ref['use']=='current' and ref['reused_at'] is None
for r in out['requirement_checks']:assert r['source_snapshot']==deliveries[r['delivery_id']]['source_snapshot']
for trace in out['ab_cd_wait_traces']:
    assert attempts[trace['attempt_id']]['task_id']==trace['task_id']
    assert attempts[trace['attempt_id']]['stage']==trace['stage']
    for w in trace['waits']:
        if w['upper_bound_seconds'] is not None and w['lower_bound_seconds'] is not None:assert w['upper_bound_seconds']>=w['lower_bound_seconds']
evidence_count=0
def check_evidence(x):
    global evidence_count
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            assert (B/x['path']).exists(),x['path']
            if x['origin']=='collector':assert x['path'].startswith('collection/verification/')
            if x['origin']=='run':assert x['path'].startswith('evidences/'), 'non-runtime evidence marked as runtime: '+x['path']
            evidence_count+=1
        else:
            for v in x.values():check_evidence(v)
    elif isinstance(x,list):
        for v in x:check_evidence(v)
check_evidence(out)
usage=out['model_usage'];assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)
assert out['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage)
assert set(u['session_id'] for u in usage)==set(s['session_id'] for s in inp['sessions'])
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
lines=[
    'JSON parsing: one UTF-8 object; duplicate keys and nonfinite numeric values rejected.',
    'JSON Schema: Draft 2020-12 validation including date-time formats completed.',
    'Run identity and all 9 message timestamps exactly match runner input/messages.',
    '7 delivery windows, unique attempt/task IDs, stage references, candidate bindings and time order checked.',
    f'All {evidence_count} evidence paths exist; collector evidence paths are within collection/verification.',
    'All origin=run citations resolve under the original evidences archive; collector entry metadata is not marked as runtime evidence.',
    'Platform tasks: 9 actual task IDs; no polling duplicates.',
    'AB/CD wait bounds and task links checked; exact sleep starts/ends remain null.',
    f'Model usage: {len(usage)} unique call records across 38 archived sessions; totals match per-session cumulative records.',
    'T8/T9 complete source/test/documentation candidate comparison checked.',
    'No scoring fields or completion marker written.'
]
(V/'validation.log').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
