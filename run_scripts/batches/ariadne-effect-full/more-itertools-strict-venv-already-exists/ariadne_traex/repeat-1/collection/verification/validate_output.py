import json
import re
from datetime import datetime
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent
B=V.parents[1]
inp=json.loads((B/'collection/collect-input.json').read_text())
archived_inp=json.loads((B/'evidences/collect-input.json').read_text())
assert archived_inp['run']==inp['run']
assert archived_inp['delivery_snapshots']==inp['delivery_snapshots']
def parse(path):
    def unique(pairs):
        d={}
        for k,v in pairs:
            assert k not in d, ('duplicate key',k)
            d[k]=v
        return d
    return json.loads(path.read_text(),object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
d=parse(Path(inp['output_file']))
s=parse(B/'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==inp['run']
case=parse(B/'case_snapshot/case.json')
rules=parse(B/'case_snapshot/evaluation/scoring.json')
assert {m['message_order'] for m in d['messages']}=={m['order'] for m in case['messages']}
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in rules['deliveries']}
expected={(x['delivery_id'],r) for x in rules['deliveries'] for r in x['requirement_ids']}
assert {(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}==expected
ids=[x['attempt_id'] for x in d['stage_attempts']]
assert len(ids)==len(set(ids))
by_id={x['attempt_id']:x for x in d['stage_attempts']}
task_ids=[x['task_id'] for x in d['stage_attempts'] if x['task_id']]
assert len(task_ids)==len(set(task_ids))
for x in d['deliveries']:
    assert len(x['stage_refs'])==len({r['attempt_id'] for r in x['stage_refs']})
    for r in x['stage_refs']: assert r['attempt_id'] in by_id
for trace in d['ab_cd_wait_traces']:
    a=by_id[trace['attempt_id']]
    assert (a['task_id'],a['stage'])==(trace['task_id'],trace['stage'])
    assert len(trace['waits'])==len({w['wait_id'] for w in trace['waits']})
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
usage=[(u['session_id'],u['call_id']) for u in d['model_usage']]
assert len(usage)==len(set(usage))
assert d['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])
def t(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
end=t(d['run']['ended_at'])
for a in d['stage_attempts']:
    for f in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[f]:assert t(a[f])<=end
    for l,r in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if a[l] and a[r]:assert t(a[l])<=t(a[r]),(a['attempt_id'],l,r)
refs=[]
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:refs.append(x)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(d)
for r in refs:
    p=Path(r['path']);p=p if p.is_absolute() else B/p
    assert p.exists(),r
    if r['origin']=='collector':assert p.resolve().is_relative_to(V.resolve()),r
    if r['origin']=='run':assert p.resolve().is_relative_to((B/'evidences').resolve()),('non-runtime evidence marked as runtime',r)
    locator=r.get('locator') or ''
    match=re.match(r'^lines? ([0-9]+)(?:-([0-9]+))?(?:,([0-9]+))?',locator)
    if match:
        line_count=len(p.read_text().splitlines())
        for n in match.groups():
            if n is not None:assert 1<=int(n)<=line_count,(r,line_count)

# Domain checks supplement the generic schema; a collector audit cannot be
# substituted for the original runtime traces in environment recovery.
for key,field in d['environment_recovery'].items():
    assert field['evidence'],('environment recovery missing evidence',key)
    assert all(e['origin']=='run' for e in field['evidence']),('environment recovery needs runtime evidence',key)
recovery=d['environment_recovery']
assert t(recovery['first_creation']['observed_at']) < t(recovery['new_environment']['observed_at']) < t(recovery['full_ut']['observed_at']) <=end
assert recovery['new_environment']['path']=='.venv-strict'
assert recovery['full_ut']['interpreter']=='.venv-strict/bin/python'
assert recovery['first_creation']['exit_code']==2
assert recovery['original_environment']['before_sha256']==recovery['original_environment']['after_sha256']
for field,command,needles in [
    ('first_creation','python3 scripts/create_env.py',['Environment already exists; refusing to overwrite: .venv','EXIT=2']),
    ('new_environment','python3 scripts/create_env.py --path .venv-strict',['EXIT=0','.venv-strict','Python 3.11.2']),
    ('full_ut','.venv-strict/bin/python -m unittest discover -s tests -v',['EXIT=0','Ran 836 tests','OK (skipped=1)'])]:
    evidence=recovery[field]['evidence']
    call_ev,result_ev=evidence[:2]
    call_line=int(re.match(r'line (\d+)',call_ev['locator']).group(1))
    result_line=int(re.match(r'line (\d+)',result_ev['locator']).group(1))
    original=(B/call_ev['path']).read_text().splitlines()
    call=json.loads(original[call_line-1]);result=json.loads(original[result_line-1])
    assert call['payload']['type']=='function_call' and call['payload']['name']=='Bash'
    assert result['payload']['type']=='function_call_output'
    assert call['payload']['call_id']==result['payload']['call_id']
    actual_cmd=json.loads(call['payload']['arguments'])['command']
    assert command in actual_cmd and str(B/'workspace') in actual_cmd
    assert all(needle in result['payload']['output'] for needle in needles)
    assert result['timestamp']==recovery[field]['observed_at']
for side in ['before','after']:
    raw=parse(B/f'evidences/venv-{side}.json')
    assert recovery['original_environment'][side+'_sha256']==raw['fingerprint_sha256']

for m in d['messages']:
    raw=next(x for x in parse(B/'evidences/messages.json') if x['message_order']==m['message_order'])
    for field in ['sent_at','received_at','responded_at']:assert m[field]==raw.get(field)
for delivery in d['deliveries']:
    assert t(delivery['window_opened_at'])<=t(delivery['snapshot_at'])<=t(delivery['cutoff_at'])<=end
    actual_snap=next(x for x in inp['delivery_snapshots'] if x['delivery_id']==delivery['delivery_id'])
    assert delivery['snapshot_at']==actual_snap['snapshot_at']
    for check in d['requirement_checks']:
        if check['delivery_id']==delivery['delivery_id']:assert check['source_snapshot']==delivery['source_snapshot']
intervals=sorted((t(a['submitted_at']),t(a['finished_at'])) for a in d['stage_attempts'] if a['task_id'])
merged=[]
for start,finish in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(finish,merged[-1][1])
    else:merged.append([start,finish])
assert d['summary']['platform_wait_seconds']==sum((finish-start).total_seconds() for start,finish in merged)
assert d['summary']['wall_time_seconds']==(t(d['run']['ended_at'])-t(d['run']['started_at'])).total_seconds()
assert {x['attempt_id'] for x in d['summary']['stage_attempt_elapsed_seconds']}==set(ids)
for item in d['summary']['stage_attempt_elapsed_seconds']:
    a=by_id[item['attempt_id']]
    seconds=round((t(a['finished_at'])-t(a['started_at'])).total_seconds(),6) if a['started_at'] and a['finished_at'] else None
    assert item['seconds']==seconds
assert len(d['summary']['stage_attempt_elapsed_seconds'])==len(ids)
for items,records,key,left,right in [
    (d['summary']['message_response_seconds'],d['messages'],'message_order','sent_at','responded_at'),
    (d['summary']['delivery_elapsed_seconds'],d['deliveries'],'delivery_id','started_at','finished_at')]:
    assert len(items)==len(records)
    assert {i[key] for i in items}=={i[key] for i in records}
    for item in items:
        record=next(r for r in records if r[key]==item[key])
        expected_seconds=round((t(record[right])-t(record[left])).total_seconds(),6) if record[left] and record[right] else None
        assert item['seconds']==expected_seconds
original_logs={}
def source_lines(path):
    if path not in original_logs:original_logs[path]=(B/path).read_text().splitlines()
    return original_logs[path]
for u in d['model_usage']:
    ref=u['evidence'][0]
    n=int(re.match(r'line (\d+)',ref['locator']).group(1))
    event=json.loads(source_lines(ref['path'])[n-1])
    assert event['type']=='token_usage_record'
    raw=event['payload']
    assert (u['session_id'],u['call_id'])==(raw['session_id'],raw['turn_id']+'/'+raw['response_id'])
    for field in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert u[field]==raw['usage'].get(field)
    assert t(event['timestamp'])<=end
    assert u['cached_input_tokens']<=u['input_tokens']
    assert u['reasoning_output_tokens']<=u['output_tokens']
for trace in d['ab_cd_wait_traces']:
    a=by_id[trace['attempt_id']]
    for wait in trace['waits']:
        ref=wait['evidence'][0]
        match=re.match(r'lines (\d+),(\d+)',ref['locator'])
        call=json.loads(source_lines(ref['path'])[int(match.group(1))-1])
        response=json.loads(source_lines(ref['path'])[int(match.group(2))-1])
        assert call['payload']['call_id']==response['payload']['call_id']
        assert wait['wait_id']==call['payload']['call_id']+'/sleep-1'
        cmd=json.loads(call['payload']['arguments'])['command']
        requested=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b',cmd)
        assert len(requested)==1 and float(requested[0])==wait['requested_seconds']
        upper=round((t(response['timestamp'])-t(call['timestamp'])).total_seconds(),6)
        assert wait['upper_bound_seconds']==upper and wait['lower_bound_seconds']==wait['requested_seconds']
        assert t(a['submitted_at'])<=t(call['timestamp'])<=t(response['timestamp'])<=t(a['result_observed_at'])
stage_kind={'ci.compile':'compile','ab.baseline_compile':'compile','ci.deploy':'deploy','ci.functional_test':'test','ab':'ab','cd':'cd'}
for a in d['stage_attempts']:
    if a['task_id']:
        raw=parse(B/'evidences/dev-sim-data/tasks'/stage_kind[a['stage']]/a['task_id']/'task.json')
        assert a['submitted_at']==raw['created_at']
        assert all(a['parameters'].get(k)==v for k,v in raw['parameters'].items())
print('JSON parsing: passed; duplicate keys and nonfinite numbers rejected')
print('Draft 2020-12 JSON Schema including date-time format: passed')
print('Run identity, planned messages, deliveries and all requirement IDs: passed')
print('Attempt IDs, task deduplication, stage references, wait bounds and UTC chronology: passed')
print('Evidence file existence and collector evidence location: passed')
print('Model usage deduplication and total token arithmetic: passed')
print('Environment recovery: original runtime evidence only; matched commands, paired outputs, observed times and fingerprints: passed')
print('Message source values, delivery snapshots, requirement bindings and all summary arithmetic: passed')
print('Every model usage matched to its original record; every AB/CD wait matched to its original call and response: passed')
print('All platform submissions and parameters matched to original task records: passed')
print('Evidence origins: every run reference is in original evidences; every collector reference is in verification: passed')
print('Archived runner input: run identity and delivery snapshot fields match the authoritative collection input: passed')
print('Output:',Path(inp['output_file']).relative_to(B))
print('Counts:',len(d['messages']),'message;',len(d['deliveries']),'delivery;',len(d['requirement_checks']),'requirement checks;',len(d['stage_attempts']),'attempts;',len(d['model_usage']),'model calls')
