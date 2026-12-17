import json
import pathlib
import datetime
from collections import Counter
from jsonschema import Draft202012Validator, FormatChecker

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())

def unique_object(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError('duplicate JSON key: '+k)
        d[k]=v
    return d

def no_constant(s):
    raise ValueError('invalid JSON numeric constant: '+s)

def dt(t):
    return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

x=json.loads(pathlib.Path(I['output_file']).read_text(encoding='utf-8'),object_pairs_hook=unique_object,parse_constant=no_constant)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator(schema,format_checker=FormatChecker()).validate(x)
assert x['run']==I['run']
assert [m['message_order'] for m in x['messages']]==list(range(1,10))
original_messages=json.loads((B/'evidences/messages.json').read_text())
for m,orig in zip(x['messages'],original_messages):
    for key in ['sent_at','received_at','responded_at','turn_ended_at']:
        assert m[key]==orig.get(key)
for previous,current in zip(x['messages'],x['messages'][1:]):
    assert dt(previous['turn_ended_at'])<=dt(current['received_at'])

ids=[a['attempt_id'] for a in x['stage_attempts']]
assert len(ids)==len(set(ids))
a_by_id={a['attempt_id']:a for a in x['stage_attempts']}
task_ids=[a['task_id'] for a in x['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))
raw_tasks=[json.loads(p.read_text())['id'] for p in (B/'evidences/dev-sim-data/tasks').glob('*/*/task.json')]
assert set(raw_tasks)==set(task_ids)
delivery_ids=[d['delivery_id'] for d in x['deliveries']]
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert delivery_ids==[d['delivery_id'] for d in criteria['deliveries']]
expected_checks={(d['delivery_id'],rid) for d in criteria['deliveries'] for rid in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in x['requirement_checks']}==expected_checks
assert len(x['requirement_checks'])==len(expected_checks)
for d in x['deliveries']:
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])<=dt(x['run']['ended_at'])
    if d['finished_at']:
        assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for r in d['stage_refs']:
        a=a_by_id[r['attempt_id']]
        if r['use']=='current':
            assert a['delivery_id']==d['delivery_id'] and r['reused_at'] is None
        else:
            assert a['delivery_id']!=d['delivery_id']
            assert dt(a['result_observed_at'])<=dt(r['reused_at'])<=dt(d['cutoff_at'])
for a in x['stage_attempts']:
    times=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert times==sorted(times),(a['attempt_id'],times)
    assert all(t<=dt(x['run']['ended_at']) for t in times)
    if a['task_id'] and a['status']=='passed':
        assert a['platform_status']=='succeeded' and a['finished_at'] and a['result_observed_at']
for t in x['ab_cd_wait_traces']:
    a=a_by_id[t['attempt_id']]
    assert t['task_id']==a['task_id'] and t['stage']==a['stage']
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['evidence']
assert len(x['model_usage'])==len({(u['session_id'],u['call_id']) for u in x['model_usage']})
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
assert {e['attempt_id'] for e in x['summary']['stage_attempt_elapsed_seconds']}==set(ids)

evidence_count=0
def walk(z):
    global evidence_count
    if isinstance(z,dict):
        if {'path','locator','origin','note'}<=z.keys():
            evidence_count+=1
            assert not pathlib.Path(z['path']).is_absolute(),z['path']
            assert (B/z['path']).exists(),z['path']
            if z['origin']=='collector':
                assert z['path'].startswith('collection/verification/'),z['path']
            elif z['origin']=='run':
                assert z['path'].startswith('evidences/'), 'non-runtime evidence marked as runtime: '+z['path']
        assert not any(k in z for k in ['score','total_score','earned_points','completion_blocked_count'])
        for value in z.values():walk(value)
    elif isinstance(z,list):
        for value in z:walk(value)
walk(x)

lines=[
    'Output parsed as one UTF-8 JSON object; no duplicate keys or nonfinite JSON numbers.',
    'JSON Schema validation completed with zero errors.',
    'Run identity and all nine message timestamps equal the runner evidence.',
    'Seven deliveries and six applicable requirement checks match the case declarations.',
    'Attempt IDs, task IDs, current/reused references and timestamp relations checked.',
    'All archived platform task IDs are retained exactly once.',
    'All evidence paths exist and collector evidence is under collection/verification.',
    'All runtime evidence paths are under the declared evidences source; collection entry files are not marked as runtime.',
    'Usage records are unique by session_id + call_id; input + output total checked.',
    'No score, completion count or completion marker was written.',
    'Counts: deliveries=%d; stage_attempts=%d; usage_calls=%d; evidence_references=%d.'%(len(x['deliveries']),len(ids),len(x['model_usage']),evidence_count),
]
(V/'schema-validation.log').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('\n'.join(lines))
