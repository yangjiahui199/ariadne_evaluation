import json,pathlib,datetime,jsonschema,collections,re,hashlib
B=pathlib.Path(__file__).resolve().parents[2];V=pathlib.Path(__file__).resolve().parent
inp=json.loads((B/'collection/collect-input.json').read_text());p=pathlib.Path(inp['output_file'])
def reject(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate key '+k)
        d[k]=v
    return d
d=json.loads(p.read_text(),object_pairs_hook=reject,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
end=dt(d['run']['ended_at']);start=dt(d['run']['started_at'])
assert d['run']==inp['run'];assert len(d['messages'])==9 and len(d['deliveries'])==7
actual=json.loads((B/'evidences/messages.json').read_text())
for m,a in zip(d['messages'],actual):
    for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==a[k]
for m,n in zip(d['messages'],d['messages'][1:]):assert dt(m['turn_ended_at'])<=dt(n['received_at'])
attempts={a['attempt_id']:a for a in d['stage_attempts']};assert len(attempts)==len(d['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']];assert len(tasks)==len(set(tasks))==6
for a in attempts.values():
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert start<=dt(a[key])<=end,(a['attempt_id'],key)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for delivery in d['deliveries']:
    assert dt(delivery['window_opened_at'])<=dt(delivery['cutoff_at'])<=end
    assert dt(delivery['started_at'])>=dt(delivery['window_opened_at'])
    if delivery['finished_at']:assert dt(delivery['finished_at'])<=dt(delivery['cutoff_at'])
    assert dt(delivery['snapshot_at'])<=dt(delivery['cutoff_at'])
    for r in delivery['stage_refs']:
        assert r['attempt_id'] in attempts
        if r['use']=='current':assert attempts[r['attempt_id']]['delivery_id']==delivery['delivery_id'] and r['reused_at'] is None
        else:assert r['reused_at'] and dt(r['reused_at'])<=dt(delivery['cutoff_at'])
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
expected={(v['delivery_id'],r) for v in criteria['deliveries'] for r in v['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in d['requirement_checks']}==expected
for trace in d['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']];assert trace['task_id']==a['task_id'] and trace['stage']==a['stage']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
seen=set()
for u in d['model_usage']:
    key=(u['session_id'],u['call_id']);assert key not in seen;seen.add(key)
assert sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])==d['summary']['total_tokens']
refs=0
def walk(x):
    global refs
    if isinstance(x,dict):
        if all(k in x for k in ['path','locator','origin','note']):
            refs+=1;assert (B/x['path']).exists(),x['path']
            resolved=(B/x['path']).resolve()
            if x['origin']=='run':
                assert resolved.is_relative_to((B/'evidences').resolve()),('non-runtime evidence marked as runtime',x['path'])
            else:
                assert resolved.is_relative_to(V.resolve()),('collector evidence outside verification',x['path'])
            if x['locator'] and x['path'].endswith('.jsonl'):
                m=re.match(r'lines? (\d+)(?:,(\d+))?',x['locator'])
                if m:
                    count=sum(1 for _ in (B/x['path']).open());assert int(m[1])<=count and (not m[2] or int(m[2])<=count)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(d)
inspection=json.loads((V/'snapshot-inspection.json').read_text())
for name,record in inspection.items():
    for f,h in record['files'].items():assert hashlib.sha256((B/'evidences/delivery-snapshots'/name/f).read_bytes()).hexdigest()==h
    for result in record['commands']:assert result['exit_code']==0
assert inspection['candidate-audit']['files']==inspection['final-release']['files']
text='\n'.join(['Output: '+str(p),'Schema: case_snapshot/evaluation/collected.schema.json (v4)','Single JSON object, no duplicate keys or non-finite constants: PASS','Schema and date-time validation: PASS','Runner identity and all nine message timestamps match: PASS','IDs, task deduplication, delivery windows and references: PASS','Requirement matrix, wait bounds and per-call usage deduplication: PASS','Original archived candidate file hashes unchanged: PASS','Evidence references exist and locators checked: '+str(refs),'Attempts: '+str(len(attempts)),'Platform tasks: '+str(len(tasks)),'Model calls: '+str(len(seen)),'Independent acceptance logs: all prescribed commands PASS','No score or completion marker generated.'])+'\n'
(V/'validation.log').write_text(text);print(text)
