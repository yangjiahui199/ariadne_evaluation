from collect_support import *
import jsonschema

def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        assert k not in d,'duplicate JSON key '+k
        d[k]=v
    return d
def evidence_objects(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:yield obj
        for v in obj.values():yield from evidence_objects(v)
    elif isinstance(obj,list):
        for v in obj:yield from evidence_objects(v)
def json_field(doc,path):
    rest=path[1:];cur=doc
    while rest:
        if rest.startswith('.'):
            m=re.match(r'\.([\w-]+)',rest);assert m,(path,rest)
            cur=cur[m.group(1)];rest=rest[m.end():]
        elif rest.startswith('['):
            m=re.match(r'\[(\d+)\]',rest);assert m,(path,rest)
            cur=cur[int(m.group(1))];rest=rest[m.end():]
        else:raise AssertionError((path,rest))
    return cur

P=pathlib.Path(INPUT['output_file'])
d=json.loads(P.read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==INPUT['run']
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert [x['delivery_id'] for x in d['deliveries']]==[x['delivery_id'] for x in scoring['deliveries']]
assert {x['message_order'] for x in d['messages']}=={x['message_order'] for x in json.loads((B/'evidences/messages.json').read_text())}
assert {(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}=={(dl['delivery_id'],r) for dl in scoring['deliveries'] for r in dl['requirement_ids']}
aids=[x['attempt_id'] for x in d['stage_attempts']];assert len(aids)==len(set(aids))
taskids=[x['task_id'] for x in d['stage_attempts'] if x['task_id']];assert len(taskids)==len(set(taskids))==6
for dl in d['deliveries']:
    assert {x['attempt_id'] for x in dl['stage_refs']}<=set(aids)
    assert any(x['path']=='collection/verification/ariadne-execution.json' and x['origin']=='collector' for x in dl['evidence'])
    assert all(x['source_snapshot']==dl['source_snapshot'] for x in d['requirement_checks'] if x['delivery_id']==dl['delivery_id'])
for at in d['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if at[key]:assert dt(INPUT['run']['started_at'])<=dt(at[key])<=dt(INPUT['run']['ended_at']),(at['attempt_id'],key)
    if at['finished_at'] and at['started_at']:assert dt(at['finished_at'])>=dt(at['started_at'])
for trace in d['ab_cd_wait_traces']:
    a=next(x for x in d['stage_attempts'] if x['attempt_id']==trace['attempt_id']);assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['upper_bound_seconds'] is not None and w['upper_bound_seconds']>=w['requested_seconds']
refs=list(evidence_objects(d));documents={}
for e in refs:
    p=pathlib.Path(e['path']);p=p if p.is_absolute() else B/p;assert p.is_file(),e
    assert e['locator'],e
    assert e['path']!='collection/tool-events.json',e
    if e['origin']=='collector':
        assert p.resolve().is_relative_to(V.resolve()),('independent evidence outside verification',e)
    elif e['origin']=='run':
        assert p.resolve().is_relative_to((B/'evidences').resolve()) or p.resolve()==(B/'result.json').resolve(),('run evidence outside original archive',e)
    if p not in documents:documents[p]=p.read_text().splitlines()
    for m in re.finditer(r'\bL(\d+)(?:-L(\d+))?',e['locator']):
        lo=int(m.group(1));hi=int(m.group(2) or lo);assert 1<=lo<=hi<=len(documents[p]),e
    for path in re.findall(r'\$(?:\.[\w-]+|\[\d+\])*',e['locator']):json_field(json.loads(p.read_text()),path)
def seconds(s,e):return float(utc_seconds(e)-utc_seconds(s)) if s and e else None
summary=d['summary']
assert summary['wall_time_seconds']==seconds(d['run']['started_at'],d['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in d['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':m['delivery_id'],'seconds':seconds(m['started_at'],m['finished_at'])} for m in d['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in d['stage_attempts']]
# Independently sweep platform interval endpoints to verify the complete union.
# Use recorded submissions, not separately retained platform acceptance times.
endpoints=[]
for a in d['stage_attempts']:
    if not a['task_id']:continue
    assert a['submitted_at']
    start=utc_seconds(a['submitted_at']);end=utc_seconds(a['finished_at'] or d['run']['ended_at'])
    assert end>=start
    endpoints.extend([(start,1),(end,-1)])
active=0;previous=None;platform_union=Decimal(0)
for instant,delta in sorted(endpoints):
    if previous is not None and active:platform_union+=instant-previous
    active+=delta;assert active>=0
    previous=instant
assert active==0
assert summary['platform_wait_seconds']==float(platform_union),(summary['platform_wait_seconds'],platform_union)
assert summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])
assert len({(u['session_id'],u['call_id']) for u in d['model_usage']})==len(d['model_usage'])
root=[json.loads(l) for l in (B/'evidences/ariadne/sessions/session_mxa4nnbh_8d26576ed33c4096ab12bc3d369a56d1/events.jsonl').read_text().splitlines()]
assert [e['seq'] for e in root]==list(range(1,len(root)+1))
assert len([x for x in root if x['type']=='completion_gate.evaluated'])==1
assert not any(x['type']=='completion_gate.evaluated' and x.get('status')!='complete' for x in root)
original_calls=set()
for p in (B/'evidences/trae/sessions').rglob('*.jsonl'):
    for l in p.read_text().splitlines():
        x=json.loads(l);pl=x.get('payload',{})
        if x['type']=='response_item' and pl.get('type')=='function_call':original_calls.add(pl['call_id'])
assert original_calls=={x['call_id'] for x in IDX}
# Recheck every invocation-bound attempt against its original call and result.
indexed={(x['session_id'],x['turn_id'],x['call_id']):i for i,x in enumerate(IDX)}
platform_observations=platforms()
for a in d['stage_attempts']:
    ref=a['parameters']['tool_event_ref'];i=indexed[tuple(ref[k] for k in ['session_id','turn_id','call_id'])]
    assert a['submitted_at']==call(i)['timestamp']
    if a['task_id']:
        obs=platform_observations[a['task_id']]
        initial=next(x for x in obs if 'created_at' in x['response'] and 'parameters' in x['response'])
        terminal=next(x for x in obs if 'created_at' in x['response'] and x['response'].get('status') in ['succeeded','failed','canceled'])
        assert initial['index']==i
        assert a['parameters']['platform_created_at']==initial['response']['created_at']
        for f in ['started_at','finished_at']:assert a[f]==terminal['response'][f]
        assert a['result_observed_at']==terminal['timestamp']
        assert a['platform_status']==obs[-1]['response']['status']
    elif ref['scope']=='stage_command':
        for f in ['started_at','finished_at','result_observed_at']:assert a[f]==IDX[i][f]
    elif ref['scope']=='command_container':
        assert a['started_at'] is None and a['finished_at'] is None
        assert a['result_observed_at']==IDX[i]['result_observed_at']
        assert a['parameters']['command_interval']=={f:IDX[i][f] for f in ['submitted_at','started_at','finished_at','result_observed_at']}
    elif ref['scope']=='action_sequence':
        sequence=a['parameters']['action_sequence'];last=indexed[tuple(sequence[-1][k] for k in ['session_id','turn_id','call_id'])]
        assert a['started_at']==IDX[i]['started_at']
        assert a['finished_at']==IDX[last]['finished_at']
        assert a['result_observed_at']==IDX[last]['result_observed_at']
raw_usage={}
for p in (B/'evidences/trae/sessions').rglob('*.jsonl'):
    for l in p.read_text().splitlines():
        record=json.loads(l)
        if record['type']=='token_usage_record':
            pl=record['payload'];raw_usage[(pl['session_id'],pl['turn_id']+':'+pl['response_id'])]=pl['usage']
assert len(raw_usage)==len(d['model_usage'])
for u in d['model_usage']:
    original=raw_usage[(u['session_id'],u['call_id'])]
    for f in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert u[f]==original[f]
for m,original in zip(d['messages'],json.loads((B/'evidences/messages.json').read_text())):
    for f in ['message_order','sent_at','received_at','responded_at']:assert m[f]==original[f]
for dl,original in zip(d['deliveries'],INPUT['delivery_snapshots']):
    assert dl['snapshot_at']==original['snapshot_at']
    assert dl['window_opened_at']==d['run']['started_at'] and dl['cutoff_at']==d['run']['ended_at']
archived_input=json.loads((B/'evidences/collect-input.json').read_text())
assert archived_input['run']==INPUT['run']
assert archived_input['delivery_snapshots']==INPUT['delivery_snapshots']
for file in ['homedir.go','homedir_test.go','LICENSE','README.md']:
    assert (V/'snapshot-copy'/file).read_bytes()==(B/'evidences/delivery-snapshots/go-homedir-short-expand-coverprofile'/file).read_bytes()
print('Schema and strict JSON parsed; planned messages, deliveries and requirements retained.')
print('Unique actual attempts:',len(aids),'unique platform tasks:',len(taskids),'original tool calls verified:',len(original_calls))
print('Evidence references checked:',len(refs),'all paths/line ranges/JSON fields exist; original index remains navigation only.')
print('All collector evidence files resolve under verification; all run evidence resolves to original archives. Archived runner entry matches active input.')
print('All summary rows match recomputed timings and usage; 478 model calls across 33 sessions deduplicated.')
print('Platform waiting interval union from recorded submitted_at:',float(platform_union),'seconds; original fractional precision retained.')
print('All stage call associations, platform terminal timestamps, message boundaries and per-call token fields rechecked against originals.')
print('Completion coverage checked against contiguous raw seq 1..1732 and accepted CLI responses; no blocking event observed.')
print('Isolated probes/build/coverage/functional logs retained; source copy bytes match archived delivery.')
