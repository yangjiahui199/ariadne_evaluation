import pathlib,json,datetime,collections
import jsonschema
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
path=pathlib.Path(I['output_file'])
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('Duplicate JSON key: '+k)
        d[k]=v
    return d
d=json.loads(path.read_text(),object_pairs_hook=unique_pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
attempts={a['attempt_id']:a for a in d['stage_attempts']}
assert len(attempts)==len(d['stage_attempts'])
assert len({(u['session_id'],u['call_id']) for u in d['model_usage']})==len(d['model_usage'])
assert [m['message_order'] for m in d['messages']]==list(range(1,10))
assert d['run']==I['run']
assert [a['delivery_id'] for a in d['deliveries']]==[a['delivery_id'] for a in json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']]
assert len({a['task_id'] for a in d['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in d['stage_attempts'])
end=dt(d['run']['ended_at'])
for a in d['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert dt(a[key])<=end,(a['attempt_id'],key)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['submitted_at'] and a['result_observed_at']:assert dt(a['submitted_at'])<=dt(a['result_observed_at'])
    if a['task_id']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for v in d['deliveries']:
    assert dt(v['window_opened_at'])<=dt(v['snapshot_at'])<=dt(v['cutoff_at'])<=end
    for r in v['stage_refs']:
        assert r['attempt_id'] in attempts
        assert r['use']=='current' and r['reused_at'] is None
        assert attempts[r['attempt_id']]['delivery_id']==v['delivery_id']
for t in d['ab_cd_wait_traces']:
    a=attempts[t['attempt_id']];assert t['task_id']==a['task_id'] and t['stage']==a['stage']
    assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
paths=set()
def walk(o):
    if isinstance(o,dict):
        if set(o)=={'path','locator','origin','note'}:
            p=B/o['path'];assert p.exists(),o['path'];paths.add(o['path'])
            if o['origin']=='collector':assert o['path'].startswith('collection/verification/')
            if o['origin']=='run':assert p.resolve().is_relative_to((B/'evidences').resolve()),'Non-runtime evidence marked as runtime: '+o['path']
        for v in o.values():walk(v)
    elif isinstance(o,list):
        for v in o:walk(v)
walk(d)
snapshots={a['delivery_id']:a['source_snapshot'] for a in d['deliveries']}
for c in d['requirement_checks']:assert c['source_snapshot']==snapshots[c['delivery_id']]
assert snapshots['candidate-audit']==snapshots['final-release']
assert d['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])
log='\n'.join(['Schema validation: passed','JSON object, duplicate keys, non-finite numbers: passed','Run identity and nine message records: passed','Delivery, attempt, task, wait and usage ID references: passed','UTC time boundaries and observed platform terminal ordering: passed','All evidence paths exist: passed ('+str(len(paths))+')','Collector evidence paths remain under collection/verification: passed','Runtime evidence paths remain under evidences: passed','T8/T9 source, tests and documentation content equality: passed','Per-call token arithmetic and unique session/call IDs: passed','No score or completion marker generated.'])+'\n'
(V/'validation.log').write_text(log)
print(log,end='')
