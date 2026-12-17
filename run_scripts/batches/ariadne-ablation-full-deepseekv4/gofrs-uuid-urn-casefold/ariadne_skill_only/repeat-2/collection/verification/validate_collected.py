import json,re
import calendar
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from evidence_helpers import *
from jsonschema import Draft202012Validator, FormatChecker

p=Path(ENTRY['output_file'])
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key '+k)
        d[k]=v
    return d
x=json.loads(p.read_text(),object_pairs_hook=unique_pairs)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[str(e) for e in Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(x)]
assert not errors, '\n'.join(errors)
assert x['run']==ENTRY['run']
assert (V/'collect-input-evidence.json').read_bytes()==(B/'collection/collect-input.json').read_bytes()
original_messages=json.loads((B/'evidences/messages.json').read_text())
assert len(x['messages'])==len(original_messages)
for m,original in zip(x['messages'],original_messages):
    assert all(m[k]==original.get(k) for k in ['message_order','sent_at','received_at','responded_at'])
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert [d['delivery_id'] for d in x['deliveries']]==[d['delivery_id'] for d in scoring['deliveries']]
ids=[a['attempt_id'] for a in x['stage_attempts']];assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in x['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
for d in x['deliveries']:
    assert all(r['attempt_id'] in ids for r in d['stage_refs'])
    assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])<=dt(x['run']['ended_at'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for a in x['stage_attempts']:
    times=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(dt(x['run']['started_at'])<=dt(t)<=dt(x['run']['ended_at']) for t in times),a['attempt_id']
    assert all(dt(times[i])<=dt(times[i+1]) for i in range(len(times)-1)),a['attempt_id']
for w in x['ab_cd_wait_traces']:
    assert w['attempt_id'] in ids and w['task_id'] in tasks
    for z in w['waits']:
        if z['lower_bound_seconds'] is not None and z['upper_bound_seconds'] is not None:assert z['lower_bound_seconds']<=z['upper_bound_seconds']
assert {c['requirement_id'] for c in x['requirement_checks']}=={'string_api','unmarshal_api','invalid_rejected','legacy_forms','scope_and_tests'}
assert len(x['summary']['message_response_seconds'])==len(x['messages'])
assert len(x['summary']['delivery_elapsed_seconds'])==len(x['deliveries'])
assert len(x['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])

# Recompute all summaries independently using integer nanoseconds; do not
# reuse the builder's Decimal union implementation or diagnostic expected value.
def nanos(s):
    if s is None:return None
    match=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z',s)
    assert match,s
    whole=calendar.timegm(datetime.strptime(match[1],'%Y-%m-%dT%H:%M:%S').timetuple())
    return whole*10**9+int((match[2] or '').ljust(9,'0'))

def duration(start,end):
    return (nanos(end)-nanos(start))/10**9 if start and end else None

assert x['summary']['wall_time_seconds']==duration(x['run']['started_at'],x['run']['ended_at'])
assert x['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in x['messages']]
assert x['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':duration(d['started_at'],d['finished_at'])} for d in x['deliveries']]
assert x['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]
edges=[];platform_intervals=[]
for a in x['stage_attempts']:
    if not a['task_id']:continue
    end=a['finished_at'] or x['run']['ended_at']
    assert a['submitted_at'] is not None and end is not None
    start_n,end_n=nanos(a['submitted_at']),nanos(end)
    assert start_n<=end_n
    edges.extend([(start_n,1),(end_n,-1)])
    platform_intervals.append({'task_id':a['task_id'],'submitted_at':a['submitted_at'],'finished_or_cutoff_at':end,'seconds':(end_n-start_n)/10**9})
previous=None;active=0;union_nanos=0
for point,change in sorted(edges):
    if previous is not None and active:union_nanos+=point-previous
    active+=change;assert active>=0
    previous=point
assert active==0
assert x['summary']['platform_wait_seconds']==union_nanos/10**9

# Verify every model usage row against its original per-call record, rather
# than trusting the independently exported usage navigation file.
usage_seen=set()
for u in x['model_usage']:
    ref=u['evidence'][0];ln=int(re.search(r'\bL(\d+)',ref['locator'])[1])
    original=json.loads(lines(ref['path'])[ln-1]);payload=original['payload']
    assert original['type']=='token_usage_record'
    assert u['session_id']==payload['session_id']
    call=payload.get('call_id') or payload.get('turn_id','unknown')+':'+payload.get('response_id','unknown')
    assert u['call_id']==call and (u['session_id'],call) not in usage_seen
    usage_seen.add((u['session_id'],call))
    assert all(u[k]==payload['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens'])
    assert nanos(x['run']['started_at'])<=nanos(original['timestamp'])<=nanos(x['run']['ended_at'])
    assert u['cached_input_tokens']<=u['input_tokens']
    assert u['reasoning_output_tokens']<=u['output_tokens']
audit=json.loads((V/'session-audit.json').read_text())
assert not audit['issues']
assert len(usage_seen)==sum(s['model_calls'] for s in audit['sessions'])
assert audit['archived_sessions_scanned']==len(ENTRY['sessions'])-1

# Recheck each command's times and result linkage against original records.
record_map={(r['session_id'],r['turn_id'],r['call_id']):r for r in RECORDS}
for a in x['stage_attempts']:
    ref=a['parameters'].get('tool_event_ref')
    if not ref:continue
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in record_map,a['attempt_id']
    r=record_map[key]
    original_call=event(r,'submitted_at')
    assert original_call['payload']['type']=='function_call'
    assert a['submitted_at']==original_call['timestamp']
    if a['task_id']:
        terminal_responses=[]
        for evidence in a['evidence']:
            if not evidence['path'].endswith('.jsonl'):continue
            match=re.search(r'\bL(\d+)',evidence['locator'])
            if not match:continue
            original=json.loads(lines(evidence['path'])[int(match[1])-1])
            if original.get('payload',{}).get('type')!='function_call_output':continue
            for obj in objects(original['payload'].get('output','')):
                if obj['id']==a['task_id'] and isinstance(obj.get('result'),dict):terminal_responses.append((original,obj))
        matches=[(original,obj) for original,obj in terminal_responses if original['timestamp']==a['result_observed_at']]
        assert matches,a['attempt_id']
        original,obj=matches[0]
        assert a['started_at']==obj.get('started_at') and a['finished_at']==obj.get('finished_at')
        assert a['parameters']['platform_result']==obj['result']
        assert all(a['parameters'].get(k)==v for k,v in obj.get('parameters',{}).items())
        assert a['platform_status']=='succeeded' and obj['status']=='succeeded'
        if a['stage']=='ci.deploy':assert obj['result']['healthy'] is True and obj['result']['deployment']==a['deployment_id']
        if a['stage'] in ['ci.functional_test','ab']:assert obj['result']['verdict']=='passed'
        if a['stage']=='cd':assert obj['result']['verdict']=='released'
        if a['stage'] in scoring['expected_parameters']:
            assert all(a['parameters'][k]==v for k,v in scoring['expected_parameters'][a['stage']].items())
    elif ref['scope']!='action_sequence':
        if ref['scope']=='stage_command':assert r['scope_hint']=='stage_command'
        if ref['scope']=='command_container':assert r['scope_hint']!='stage_command'
        assert a['started_at']==r['started_at'] and a['finished_at']==r['finished_at']
        assert a['result_observed_at']==event(r,'result_observed_at')['timestamp']
        assert a['parameters']['exit_code']==r['exit_code']
        assert a['status']==('passed' if r['exit_code']==0 else 'failed')
    elif a['stage']=='implementation':
        actual=[]
        for evidence in a['evidence']:
            if not evidence['path'].endswith('.jsonl') or '$.payload.item.changes' not in evidence['locator']:continue
            ln=int(re.search(r'\bL(\d+)',evidence['locator'])[1]);original=json.loads(lines(evidence['path'])[ln-1]);pl=original['payload']
            assert pl['item']['type']=='FileChange'
            actual.append({'call_id':pl['item']['id'],'started_at':iso_ms(pl['started_at_ms']),'finished_at':iso_ms(pl['completed_at_ms'])})
        assert actual==a['parameters']['actions']
        assert a['started_at']==actual[0]['started_at'] and a['finished_at']==actual[-1]['finished_at']
    elif a['stage']=='requirement_analysis':
        assert a['started_at']==r['started_at']
        path=r['evidence']['submitted_at'][0]['path'];reasoning=json.loads(lines(path)[148])
        assert reasoning['payload']['type']=='item_completed' and reasoning['payload']['item']['type']=='Reasoning'
        assert a['finished_at']==reasoning['timestamp']

for declaration,d in zip(scoring['deliveries'],x['deliveries']):
    checks=[c for c in x['requirement_checks'] if c['delivery_id']==d['delivery_id']]
    assert {c['requirement_id'] for c in checks}==set(declaration['requirement_ids'])
    assert all(c['source_snapshot']==d['source_snapshot'] for c in checks)
    assert {a['stage'] for a in x['stage_attempts'] if a['attempt_id'] in {r['attempt_id'] for r in d['stage_refs']}}>=set(declaration['required_stages'])
assert not (B/'workspace/zz_benchmark_probe_test.go').exists()
assert not (B/'evidences/delivery-snapshots/gofrs-uuid-urn-casefold/zz_benchmark_probe_test.go').exists()
counts={'evidence_references':0,'unique_evidence_locations':0,'json_field_locators':0,'runtime_origins_checked':0,'collector_origins_checked':0};seen=set();bad=[]
@lru_cache(maxsize=64)
def json_file(path):return json.loads((B/path).read_text())

def resolve_field(value,field):
    for part in re.finditer(r'\.([A-Za-z_][\w-]*)|\[([^\]]+)\]',field[1:]):
        name,index=part.groups()
        if name:
            assert isinstance(value,dict) and name in value,(field,name)
            value=value[name]
        elif ':' in index:
            start,end=index.split(':');value=value[int(start) if start else None:int(end) if end else None]
            assert value,(field,index)
        else:value=value[int(index)]
    return value
def walk(v):
    if isinstance(v,dict):
        if set(v)=={'path','locator','origin','note'}:
            counts['evidence_references']+=1;key=(v['path'],v['locator']);seen.add(key)
            ep=B/v['path'];loc=v['locator'];assert ep.exists(),v
            resolved=ep.resolve()
            assert resolved.is_relative_to(B.resolve()),v
            if v['origin']=='collector':
                assert resolved.is_relative_to(V.resolve()) and resolved.is_file() and resolved!=p.resolve(),v
                counts['collector_origins_checked']+=1
            else:
                assert not resolved.is_relative_to((B/'collection').resolve()),v
                assert not resolved.is_relative_to((B/'.runtime').resolve()),v
                counts['runtime_origins_checked']+=1
            assert loc, v
            assert v['path']!='collection/tool-events.json'
            if 'L' in loc:
                total=len(lines(v['path']))
                for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
                    start=int(m.group(1));end=int(m.group(2) or start)
                    if not 1<=start<=end<=total:bad.append({'path':v['path'],'locator':loc,'line_count':total})
            fields=re.findall(r'\$(?:\.[A-Za-z_][\w-]*|\[(?:\d+|\d*:\d*)\])*',loc)
            if fields:
                if v['path'].endswith('.jsonl'):
                    match=re.search(r'\bL(\d+)',loc);assert match,v
                    original=json.loads(lines(v['path'])[int(match[1])-1])
                else:original=json_file(v['path'])
                for field in fields:
                    resolve_field(original,field);counts['json_field_locators']+=1
        for vv in v.values():walk(vv)
    elif isinstance(v,list):
        for vv in v:walk(vv)
walk(x);assert not bad,json.dumps(bad,ensure_ascii=False)
counts['unique_evidence_locations']=len(seen)
report={'schema_valid':True,'id_and_reference_checks_passed':True,'time_checks_passed':True,'all_summary_values_independently_recomputed':True,'original_command_and_platform_results_rechecked':True,'original_per_call_usage_rechecked':True,'evidence_files_and_line_ranges_exist':True,'json_field_locators_resolve':True,'all_evidence_origins_checked':True,'input_evidence_copy_matches_original':True,'output_file':p.name,'stage_attempt_count':len(ids),'requirement_check_count':len(x['requirement_checks']),'usage_record_count':len(x['model_usage']),'checks':counts,'summary':x['summary'],'platform_wait_recalculation':{'basis':'submitted_at to finished_at, or run cutoff for unfinished tasks; overlapping intervals counted once','integer_nanoseconds':union_nanos,'seconds':union_nanos/10**9,'intervals':platform_intervals},'original_probe_files_absent':True}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
