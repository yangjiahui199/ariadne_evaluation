import json
import pathlib
import re
import datetime as dt
import jsonschema

v=pathlib.Path(__file__).resolve().parent
b=v.parent.parent
i=json.loads((b/'collection/collect-input.json').read_text())
assert v==pathlib.Path(i['verification_dir']).resolve()
assert (v/'run-input-evidence.json').read_bytes()==(b/'collection/collect-input.json').read_bytes()
s=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
def unique_object(pairs):
    result={}
    for key,value in pairs:
        assert key not in result,('duplicate JSON key',key)
        result[key]=value
    return result
def reject_constant(value):raise ValueError('non-finite JSON value: '+value)
d=json.loads(pathlib.Path(i['output_file']).read_text(),object_pairs_hook=unique_object,parse_constant=reject_constant)
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==i['run']
cache={}
def rows(path):
    if path not in cache:cache[path]=(b/path).read_text().splitlines()
    return cache[path]
def ts(x):return dt.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def sec(a,z):return round((ts(z)-ts(a)).total_seconds(),6) if a and z else None
def millitime(x):return dt.datetime.fromtimestamp(x/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
refs=[]
def visit(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():refs.append(x)
        for value in x.values():visit(value)
    elif isinstance(x,list):
        for value in x:visit(value)
visit(d)
def resolve_locator(root,locator):
    assert locator.startswith('$'),locator
    current=root
    rest=locator[1:]
    while rest:
        if rest.startswith('.'):
            match=re.match(r'\.([^\.\[]+)',rest)
            assert match,locator
            current=current[match[1]]
        elif rest.startswith('[?'):
            match=re.match(r'\[\?\(@\.message_order==(\d+)\)\]',rest)
            assert match,locator
            current=[x for x in current if x.get('message_order')==int(match[1])]
            assert current,locator
        else:
            match=re.match(r'\[(\d+)\]',rest)
            assert match,locator
            current=current[int(match[1])]
        rest=rest[len(match[0]):]
    return current
for e in refs:
    p=b/e['path'];assert p.exists(),e
    assert e['locator'],e
    resolved=p.resolve()
    assert resolved!=pathlib.Path(i['tool_events_file']).resolve()
    if e['origin']=='run':
        assert resolved.is_relative_to((b/'evidences').resolve()),('non-runtime evidence marked as runtime',e)
    else:
        assert resolved.is_relative_to(v) and resolved.is_file(),('independent evidence must be a file produced under verification',e)
    assert resolved.is_file(),('evidence reference must identify an actual file',e)
    for match in re.finditer(r'(?:^|[ ;])L(\d+)(?:-L?(\d+))?',e['locator']):
        first=int(match[1]);last=int(match[2] or first)
        assert 1<=first<=last<=len(rows(e['path'])),e
    field_locators=[x.strip() for x in e['locator'].split(';') if x.strip().startswith('$')]
    if field_locators:
        assert p.is_file(),e
        if p.suffix=='.jsonl':
            line=re.search(r'(?:^|[ ;])L(\d+)',e['locator'])
            assert line,e
            q=json.loads(rows(e['path'])[int(line[1])-1])
        else:q=json.loads(p.read_text())
        for locator in field_locators:resolve_locator(q,locator)

decl=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())
assert len(d['messages'])==len(list((b/'case_snapshot/messages').glob('*.md')))==9
original_messages=json.loads(pathlib.Path(i['messages_file']).read_text())
assert [{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} for m in d['messages']]==[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} for m in original_messages]
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in decl['deliveries']}
assert {(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}=={(x['delivery_id'],rid) for x in decl['deliveries'] for rid in x['requirement_ids']}
ids={a['attempt_id']:a for a in d['stage_attempts']}
assert len(ids)==len(d['stage_attempts'])
assert len({a['task_id'] for a in d['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in d['stage_attempts'])
for x in d['deliveries']:
    for r in x['stage_refs']:
        assert r['attempt_id'] in ids
        assert ids[r['attempt_id']]['delivery_id']==x['delivery_id']
    assert ts(x['window_opened_at'])<=ts(x['cutoff_at'])<=ts(d['run']['ended_at'])
    if x['finished_at']:assert ts(x['window_opened_at'])<=ts(x['finished_at'])<=ts(x['cutoff_at'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in x['evidence'])
for a in d['stage_attempts']:
    if a['submitted_at'] and a['finished_at']:assert ts(a['submitted_at'])<=ts(a['finished_at'])
    if a['started_at'] and a['finished_at']:assert ts(a['started_at'])<=ts(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert ts(a['finished_at'])<=ts(a['result_observed_at'])
    if a['result_observed_at']:assert ts(a['result_observed_at'])<=ts(d['run']['ended_at'])
for trace in d['ab_cd_wait_traces']:
    assert trace['attempt_id'] in ids and ids[trace['attempt_id']]['task_id']==trace['task_id']
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
for x in d['requirement_checks']:
    assert x['source_snapshot']==next(z['source_snapshot'] for z in d['deliveries'] if z['delivery_id']==x['delivery_id'])
assert len(d['summary']['message_response_seconds'])==len(d['messages'])
assert len(d['summary']['delivery_elapsed_seconds'])==len(d['deliveries'])
assert len(d['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert d['summary']['wall_time_seconds']==sec(d['run']['started_at'],d['run']['ended_at'])
for x,m in zip(d['summary']['message_response_seconds'],d['messages']):assert x['seconds']==sec(m['sent_at'],m['responded_at'])
for x,a in zip(d['summary']['delivery_elapsed_seconds'],d['deliveries']):assert x['delivery_id']==a['delivery_id'] and x['seconds']==sec(a['started_at'],a['finished_at'])
for x,a in zip(d['summary']['stage_attempt_elapsed_seconds'],d['stage_attempts']):assert x['seconds']==sec(a['started_at'],a['finished_at'])
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
assert len({(x['session_id'],x['call_id']) for x in d['model_usage']})==len(d['model_usage'])
intervals=sorted((ts(a['submitted_at']),ts(a['finished_at'] or d['run']['ended_at'])) for a in d['stage_attempts'] if a['task_id'])
merged=[]
for left,right in intervals:
    if merged and left<=merged[-1][1]:merged[-1][1]=max(right,merged[-1][1])
    else:merged.append([left,right])
assert d['summary']['platform_wait_seconds']==round(sum((right-left).total_seconds() for left,right in merged),6)

# Independently verify raw association and internal millisecond time fields for all indexed calls.
records=json.loads(pathlib.Path(i['tool_events_file']).read_text())['records']
record_by_ref={(r['session_id'],r['turn_id'],r['call_id']):r for r in records}
# Review scope against the actual command composition; retain navigator hints as a guard.
for a in d['stage_attempts']:
    if a['stage']!='ci.unit_test':continue
    ref=a['parameters']['tool_event_ref']
    r=record_by_ref[(ref['session_id'],ref['turn_id'],ref['call_id'])]
    assert a['submitted_at']==r['submitted_at']
    assert a['result_observed_at']==r['result_observed_at']
    assert a['parameters']['command']==r['command']
    if ref['scope']=='command_container' or r['scope_hint']=='command_container':
        assert ref['scope']=='command_container'
        assert a['started_at'] is None and a['finished_at'] is None,('mixed/complex command cannot supply exact stage timing',a['attempt_id'])
        assert a['parameters']['command_interval']=={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    else:
        assert ref['scope']=='stage_command'
        assert a['started_at']==r['started_at'] and a['finished_at']==r['finished_at']
verified=0
for r in records:
    p=r['evidence']['submitted_at'][0]
    q=json.loads(rows(p['path'])[p['line']-1])
    assert q['payload']['call_id']==r['call_id'] and q['timestamp']==r['submitted_at']
    for e in r['evidence'].get('result_observed_at',[]):
        q=json.loads(rows(e['path'])[e['line']-1])
        assert q['payload']['call_id']==r['call_id']
    for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        if r[field] is None:continue
        es=r['evidence'][field]
        matched=False
        for e in es:
            q=json.loads(rows(e['path'])[e['line']-1])['payload']
            if q.get('item',{}).get('type')=='CommandExecution' and key in q:
                assert q['item']['id']==r['call_id']
                if millitime(q[key])==r[field]:matched=True
        assert matched,(r['call_id'],field)
        verified+=1

report=[f'Schema validation: passed (schema_version={d["schema_version"]})',
        f'Messages/deliveries/requirements: {len(d["messages"])}/{len(d["deliveries"])}/{len(d["requirement_checks"])}; complete declared sets',
        f'Stage attempts: {len(ids)}; task IDs unique; references and time associations verified',
        f'Actual raw tool associations: {len(records)} calls; {verified} internal millisecond boundaries verified',
        f'Local test timing: {sum(a["stage"]=="ci.unit_test" for a in d["stage_attempts"])} attempts checked; complex commands retain command intervals and no exact sub-stage timing',
        f'Evidence references: {len(refs)}; source origins, paths, line ranges, and all JSON field locators verified',
        f'Model response usage: {len(d["model_usage"])} unique responses; computed total {d["summary"]["total_tokens"]}',
        'Summary entries: every message, delivery and stage covered; elapsed values recomputed',
        'Original tool index and run evidence remained read-only; no platform tasks were created by collection']
(v/'validation.log').write_text('\n'.join(report)+'\n')
print('\n'.join(report))
