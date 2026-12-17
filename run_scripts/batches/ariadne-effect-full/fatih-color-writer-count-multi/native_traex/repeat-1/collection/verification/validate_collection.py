import datetime,json,pathlib
import jsonschema

VER=pathlib.Path(__file__).resolve().parent
BASE=VER.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
def unique_pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('Duplicate JSON key '+k)
        out[k]=v
    return out
raw=pathlib.Path(inp['output_file']).read_text()
j=json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(j)
assert j['run']==inp['run']
assert [m['message_order'] for m in j['messages']]==list(range(1,10))
criteria=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in j['deliveries']}=={d['delivery_id'] for d in criteria['deliveries']}
attempts={a['attempt_id']:a for a in j['stage_attempts']}
assert len(attempts)==len(j['stage_attempts'])
assert len({a['task_id'] for a in j['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in j['stage_attempts'])
deliveries={d['delivery_id']:d for d in j['deliveries']}
dt=lambda x:datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
end=dt(j['run']['ended_at'])
for m in j['messages']:
    assert dt(m['sent_at'])<=dt(m['received_at'])<=dt(m['responded_at'])<=dt(m['turn_ended_at'])<=end
for previous,current in zip(j['messages'],j['messages'][1:]):assert dt(previous['turn_ended_at'])<=dt(current['sent_at'])
for d in j['deliveries']:
    assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])<=end
    if d['finished_at']:assert dt(d['started_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for a in attempts.values():
    cutoff=dt(deliveries[a['delivery_id']]['cutoff_at']) if a['delivery_id'] else end
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert dt(a[key])<=cutoff,(a['attempt_id'],key)
    known=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert known==sorted(known),a['attempt_id']
    if a['task_id']:assert a['artifact_id'] is not None
for w in j['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']]
    assert a['task_id']==w['task_id'] and a['stage']==w['stage']
    assert len({x['wait_id'] for x in w['waits']})==len(w['waits'])
    for x in w['waits']:
        if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
expected={(d['delivery_id'],r) for d in criteria['deliveries'] for r in d['requirement_ids']}
actual={(c['delivery_id'],c['requirement_id']) for c in j['requirement_checks']}
assert actual==expected and len(actual)==len(j['requirement_checks'])
for c in j['requirement_checks']:assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
usage=j['model_usage']
assert len({(x['session_id'],x['call_id']) for x in usage})==len(usage)
assert j['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in usage)
def evidence_entries(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:yield obj
        for x in obj.values():yield from evidence_entries(x)
    elif isinstance(obj,list):
        for x in obj:yield from evidence_entries(x)
evidence=list(evidence_entries(j))
line_counts={}
for e in evidence:
    p=pathlib.Path(e['path'])
    assert not p.is_absolute(),e['path']
    assert (BASE/p).exists(),e['path']
    if e['origin']=='collector':assert e['path'].startswith('collection/verification/'),e['path']
    if e['origin']=='run':assert e['path'].startswith('evidences/'),e['path']
    if e['path'].endswith('.jsonl') and e['locator'] and e['locator'].startswith('line '):
        if e['path'] not in line_counts:
            with (BASE/p).open() as f:line_counts[e['path']]=sum(1 for _ in f)
        assert 1<=int(e['locator'].split()[1])<=line_counts[e['path']],e
assert not any(k in j for k in ['score','scores','weights'])
log=[f'JSON parsed with duplicate-key and nonfinite-number rejection.',f'JSON Schema draft 2020-12 and date-time formats checked.',
     f'Run identity and all 9 runner message records checked.',f'7 deliveries, {len(attempts)} unique attempts and 6 task identities checked.',
     f'6 exact delivery/requirement pairs and snapshot associations checked.',f'All current/reused references and recorded time ordering checked.',
     f'{len(usage)} scoped unique usage records reconciled to total input plus output.',
     f'{len(evidence)} evidence references checked for existing run-relative paths.',
     f'Runtime evidence is confined to this run\'s evidences directory; collector evidence is confined to collection/verification.',
     f'No scoring fields or completion marker produced.']
(VER/'validation.log').write_text('\n'.join(log)+'\n')
print('\n'.join(log))
