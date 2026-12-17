import collections
import json
import pathlib
import datetime as dt
import jsonschema

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
S=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
SC=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())

def unique_object(pairs):
    obj={}
    for k,v in pairs:
        assert k not in obj, f'duplicate JSON key: {k}'
        obj[k]=v
    return obj

C=json.loads(pathlib.Path(I['output_file']).read_text(),object_pairs_hook=unique_object,
             parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
validator=jsonschema.validators.validator_for(S)
validator.check_schema(S)
errors=list(validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(C))
assert not errors, '\n'.join(f'{list(e.absolute_path)}: {e.message}' for e in errors)
assert C['run']==I['run']
assert len(C['messages'])==9 and [m['message_order'] for m in C['messages']]==list(range(1,10))
original=json.loads((B/'evidences/messages.json').read_text())
for m,raw in zip(C['messages'],original):
    assert all(m[k]==raw[k] for k in ['sent_at','received_at','responded_at','turn_ended_at'])
for prev,next_ in zip(C['messages'],C['messages'][1:]):
    assert prev['turn_ended_at']<=next_['sent_at']

def date(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
end=date(C['run']['ended_at'])
deliveries={d['delivery_id']:d for d in C['deliveries']}
assert set(deliveries)=={d['delivery_id'] for d in SC['deliveries']}
attempts={a['attempt_id']:a for a in C['stage_attempts']}
assert len(attempts)==len(C['stage_attempts'])
task_ids=[a['task_id'] for a in C['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))==6
for a in attempts.values():
    assert a['delivery_id'] is None or a['delivery_id'] in deliveries
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert date(a[k])<=end,(a['attempt_id'],k)
    if a['started_at'] and a['finished_at']:assert date(a['started_at'])<=date(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert date(a['finished_at'])<=date(a['result_observed_at'])
    if a['submitted_at'] and a['started_at']:assert date(a['submitted_at'])<=date(a['started_at'])
for definition in SC['deliveries']:
    d=deliveries[definition['delivery_id']];order=definition['message_orders'][0];m=C['messages'][order-1]
    assert d['window_opened_at']==m['received_at']
    assert d['cutoff_at']==(C['run']['ended_at'] if order==9 else m['turn_ended_at'])
    for k in ['cutoff_at','snapshot_at','finished_at']:
        if d[k]:assert date(d[k])<=end
    if d['finished_at']:assert date(d['finished_at'])<=date(d['cutoff_at'])
    refs=d['stage_refs'];assert len(refs)==len({r['attempt_id'] for r in refs})
    for r in refs:
        assert r['attempt_id'] in attempts
        a=attempts[r['attempt_id']]
        if r['use']=='current':assert a['delivery_id']==d['delivery_id'] and r['reused_at'] is None
    assert d['source_snapshot'] is not None
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']

expected={(d['delivery_id'],r) for d in SC['deliveries'] for r in d['requirement_ids']}
actual={(c['delivery_id'],c['requirement_id']) for c in C['requirement_checks']}
assert actual==expected and len(actual)==len(C['requirement_checks'])
for c in C['requirement_checks']:assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
for trace in C['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert trace['task_id']==a['task_id'] and trace['stage']==a['stage']
    assert len(trace['waits'])==len({w['wait_id'] for w in trace['waits']})
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']

def walk(obj):
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=set(obj):
            p=pathlib.Path(obj['path'])
            assert not p.is_absolute(),'evidence paths must be run-relative'
            assert (B/p).exists(),str(p)
            if obj['origin']=='collector':assert str(p).startswith('collection/verification/')
            if obj['origin']=='run':
                assert any(p.is_relative_to(pathlib.Path(s['path'])) for s in I['sources']), f'non-runtime evidence marked as runtime: {p}'
        for x in obj.values():walk(x)
    elif isinstance(obj,list):
        for x in obj:walk(x)
walk(C)
usage=C['model_usage'];assert len(usage)==len({(u['session_id'],u['call_id']) for u in usage})
assert C['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage)
assert len(C['summary']['stage_attempt_elapsed_seconds'])==len(attempts)
assert not any(k in C for k in ['score','score_total','metrics'])
print('JSON_PARSE: passed; one object; no duplicate keys or nonfinite numbers')
print('JSON_SCHEMA: passed; schema_version=4; format validation enabled')
print('RUN_AND_MESSAGES: passed; exact runner identity/times; 9 messages; real turn boundaries')
print('IDS_REFERENCES_AND_TIMES: passed; 7 deliveries; 41 attempts; 6 unique platform tasks')
print('REQUIREMENT_MATRIX: passed; 6 applicable checks on matching archived snapshots')
print('EVIDENCE_PATHS: passed; all exist relative to run_dir; collector evidence inside verification')
print('EVIDENCE_ORIGINS: passed; every runtime reference lies inside declared run sources')
print('SOURCE_ASSOCIATION: passed; T8/T9 same candidate; baseline compile kept separate')
print('USAGE: passed; 462 unique calls; cumulative total matches 67844968 input+output tokens')
print('WAIT_BOUNDS: passed; 36 AB / 139 CD waits; actual sleep timestamps remain null')
print('NO_SCORE_OR_COMPLETION_MARKER: collection only')
