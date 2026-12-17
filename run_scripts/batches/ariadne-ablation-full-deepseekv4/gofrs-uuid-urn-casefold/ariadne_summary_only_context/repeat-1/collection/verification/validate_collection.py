"""Read-only audit of the candidate and archived evidence; write audit log only."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

V = Path(__file__).resolve().parent
B = V.parents[1]
def unique(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, f'duplicate JSON key: {k}'
        d[k] = v
    return d
def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
I = read(B/'collection/collect-input.json')
C = read(Path(I['output_file']))
schema = read(B/'case_snapshot/evaluation/collected.schema.json')
Draft202012Validator(schema, format_checker=FormatChecker()).validate(C)
SC = read(B/'case_snapshot/evaluation/scoring.json')
assert C['run'] == I['run'] == read(B/'evidences/collect-input.json')['run']
def time(t): return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
def seconds(a, b): return round((time(b)-time(a)).total_seconds(), 9) if a and b else None

cache = {}
def textlines(p):
    if p not in cache: cache[p] = p.read_text().splitlines()
    return cache[p]
def jsonpath(obj, expr):
    assert expr.startswith('$')
    tokens = re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+|\*)\]', expr[1:])
    assert ''.join('.'+a if a else '['+b+']' for a,b in tokens) == expr[1:]
    values = [obj]
    for name, sub in tokens:
        next_values = []
        for value in values:
            if name:
                assert isinstance(value, dict) and name in value, expr
                next_values.append(value[name])
            elif sub == '*':
                assert isinstance(value, list), expr
                next_values.extend(value)
            else:
                assert isinstance(value, list) and int(sub) < len(value), expr
                next_values.append(value[int(sub)])
        values = next_values
    return values

refs = []
tool_refs = []
def walk(obj, loc='$'):
    if isinstance(obj, dict):
        if set(obj) == {'path','locator','origin','note'}:
            refs.append((loc, obj))
        if {'session_id','turn_id','call_id','scope'} <= obj.keys():
            tool_refs.append(obj)
        for k, v in obj.items(): walk(v, loc+'.'+k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj): walk(v, loc+f'[{i}]')
walk(C)
for loc, e in refs:
    p = (B/e['path']).resolve()
    assert p.is_file(), (loc, p)
    if e['origin'] == 'run':
        assert p.is_relative_to(B/'evidences'), f'non-runtime evidence marked as runtime: {p}'
    else:
        assert p.is_relative_to(V), f'collector evidence outside verification: {p}'
    assert p != Path(I['tool_events_file']).resolve()
    locator = e['locator']
    assert locator
    ls = textlines(p)
    nums = [int(n) for n in re.findall(r'L(\d+)', locator)]
    assert all(1 <= n <= len(ls) for n in nums), (loc, locator)
    expressions = re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[(?:\d+|\*)\])*', locator)
    for expr in expressions:
        if p.suffix == '.jsonl':
            assert nums, (loc, 'JSONL field reference requires line locator')
            jsonpath(json.loads(ls[nums[0]-1]), expr)
        else: jsonpath(read(p), expr)
    call = re.search(r'call_id=(\S+)', locator)
    if call:
        assert nums and call.group(1) in ls[nums[0]-1], (loc, locator)
    assert nums or expressions or 'entire file' in locator

idx = read(Path(I['tool_events_file']))
records = {(r['session_id'],r['turn_id'],r['call_id']):r for r in idx['records']}
assert len(records) == len(idx['records'])
raw_calls = set()
for entry in read(B/'evidences/trae/session-index.json')['sessions']:
    p = B/'evidences'/entry['path']
    for line in textlines(p):
        d = json.loads(line); q = d.get('payload', {})
        if q.get('type') == 'function_call':
            raw_calls.add((entry['session_id'],q['internal_chat_message_metadata_passthrough']['turn_id'],q['call_id']))
assert raw_calls == set(records)
for r in tool_refs:
    assert (r['session_id'],r['turn_id'],r['call_id']) in records
    assert r['scope'] in ['stage_command','command_container','action_sequence']

actual = read(Path(I['messages_file']))
planned = read(B/'case_snapshot/case.json')['messages']
assert {m['message_order'] for m in C['messages']} == {m['order'] for m in planned}
for m in C['messages']:
    original = next(x for x in actual if x['message_order']==m['message_order'])
    assert all(m[k] == original[k] for k in ['sent_at','received_at','responded_at'])
    assert time(m['sent_at']) <= time(m['received_at']) <= time(m['responded_at'])

attempts = {a['attempt_id']:a for a in C['stage_attempts']}
deliveries = {d['delivery_id']:d for d in C['deliveries']}
assert len(attempts)==len(C['stage_attempts']) and len(deliveries)==len(C['deliveries'])
assert set(deliveries)=={d['delivery_id'] for d in SC['deliveries']}
for declared in SC['deliveries']:
    d = deliveries[declared['delivery_id']]
    assert d['window_opened_at']==I['run']['started_at']
    assert d['cutoff_at']==I['run']['ended_at']
    assert d['snapshot_at']==next(s['snapshot_at'] for s in I['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
    assert time(d['window_opened_at']) <= time(d['snapshot_at']) <= time(d['cutoff_at'])
    assert {r['attempt_id'] for r in d['stage_refs']}==set(attempts)
    assert any((B/e['path']).resolve()==Path(I['ariadne_execution_file']).resolve() and e['origin']=='collector' for e in d['evidence'])
    assert {r['requirement_id'] for r in C['requirement_checks'] if r['delivery_id']==d['delivery_id']}==set(declared['requirement_ids'])
    assert all(r['source_snapshot']==d['source_snapshot'] for r in C['requirement_checks'] if r['delivery_id']==d['delivery_id'])

for a in attempts.values():
    assert a['delivery_id'] in deliveries and a['message_order'] in {m['message_order'] for m in C['messages']}
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[field]: assert time(I['run']['started_at']) <= time(a[field]) <= time(I['run']['ended_at'])
    if a['started_at'] and a['finished_at']: assert time(a['started_at']) <= time(a['finished_at'])
    if a['finished_at']: assert time(a['finished_at']) <= time(a['result_observed_at'])
    r = a['parameters']['tool_event_ref']; record=records[(r['session_id'],r['turn_id'],r['call_id'])]
    if a['task_id'] is None:
        assert a['submitted_at']==record['submitted_at']
        sequence=a['parameters'].get('action_sequence')
        last=sequence[-1] if sequence else r
        # Review report writes are separate from the last business check.
        assert any(a['result_observed_at']==x['result_observed_at'] for x in records.values())
        if a['started_at']:assert a['started_at']==record['started_at']
        if a['finished_at']:assert any(a['finished_at']==x['finished_at'] for x in records.values())
    else:
        folder={'ci.compile':'compile','ci.deploy':'deploy','ci.functional_test':'functional-test'}[a['stage']]
        p = B/f'evidences/dev-flow/ci-tests/{folder}/attempts/0001/get.json'
        final=read(p)
        assert a['task_id']==final['id']
        assert a['submitted_at']==final['created_at'] and a['started_at']==final['started_at'] and a['finished_at']==final['finished_at']
        assert a['platform_status']==final['status']
        final_ref=a['parameters']['final_observation_tool_event_ref']
        assert a['result_observed_at']==records[(final_ref['session_id'],final_ref['turn_id'],final_ref['call_id'])]['result_observed_at']

scope=read(V/'scope-verification.json')
root=B/next(s['path'] for s in I['delivery_snapshots'])
actual_manifest={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
assert actual_manifest==scope['candidate_manifest']
baseline=B/'case_snapshot/setups/uuid'
assert {str(p.relative_to(baseline)):hashlib.sha256(p.read_bytes()).hexdigest() for p in baseline.rglob('*') if p.is_file()}==scope['baseline_manifest']
assert scope['added']==['urn_casefold_test.go'] and scope['modified']==['codec.go'] and scope['deleted']==[]

model_ids=set()
for u in C['model_usage']:
    key=u['session_id'],u['call_id'];assert key not in model_ids;model_ids.add(key)
    e=u['evidence'][0];ln=int(re.search(r'L(\d+)',e['locator']).group(1))
    raw=json.loads(textlines(B/e['path'])[ln-1])['payload']['info']['last_token_usage']
    assert all(u[k]==raw.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens'])

S=C['summary']
assert S['wall_time_seconds']==seconds(I['run']['started_at'],I['run']['ended_at'])
assert S['message_response_seconds']==[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in C['messages']]
assert S['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in C['deliveries']]
assert S['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in C['stage_attempts']]
assert S['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage'])
intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or I['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
    else:merged.append((lo,hi))
assert S['platform_wait_seconds']==round(sum((hi-lo).total_seconds() for lo,hi in merged),9)
assert len({a['task_id'] for a in attempts.values() if a['task_id']})==3
assert not any(a['stage'] in ['ab','cd','ab.baseline_compile'] for a in attempts.values())
assert C['ab_cd_wait_traces']==[] and all(d['finished_at'] is None for d in deliveries.values())

log = {'schema':'passed','evidence_provenance':'passed','all_locators':'passed',
       'fields_and_references':'passed','messages_and_deliveries':'passed','time_and_summary':'passed',
       'snapshot_bytes':'passed','model_usage':'passed','raw_tool_calls':len(raw_calls),
       'evidence_references':len(refs),'stage_attempts':len(attempts),'model_usage_records':len(model_ids),
       'runtime_evidence_roots':['evidences'],'collector_evidence_root':'collection/verification',
       'scope':'本次修正只复核原始证据与已保存复验日志，未重跑被测任务或新建平台任务。'}
(V/'repair-validation.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
with (V/'collection-validation.log').open('a') as f:f.write('Repair audit: '+json.dumps(log,ensure_ascii=False)+'\n')
print(json.dumps(log,ensure_ascii=False,indent=2))
