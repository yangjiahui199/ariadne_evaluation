"""Validate the complete collected object and all evidence without task execution."""
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
def unique(pairs):
    d={}
    for k,v in pairs:
        assert k not in d, 'duplicate JSON key: '+k
        d[k]=v
    return d
def load(path):
    return json.loads(Path(path).read_text(),object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
I=load(B/'collection/collect-input.json')
C=load(I['output_file'])
schema=load(B/'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(C)
assert C['run']==I['run']
assert (V/'runner-input-evidence.json').read_bytes()==(B/'collection/collect-input.json').read_bytes()

file_cache={}
def lines(path):
    if path not in file_cache:file_cache[path]=path.read_text().splitlines()
    return file_cache[path]
def json_path(obj,expr):
    assert expr.startswith('$')
    tokens=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',expr[1:])
    expected=''.join('.'+key if key else '['+index+']' for key,index in tokens)
    assert expected==expr[1:],expr
    for key,index in tokens:obj=obj[key] if key else obj[int(index)]
    return obj
counts={'evidence':0,'collector_evidence':0,'raw_evidence':0,'json_locators':0,'line_locators':0,'tool_refs':0}
def validate_evidence(e):
    counts['evidence']+=1
    path=(B/e['path']).resolve()
    assert path.is_file() and path.is_relative_to(B.resolve()),e
    assert e['locator'] and e['path']!='collection/tool-events.json',e
    if e['origin']=='collector':
        assert path.is_relative_to(V.resolve()),'independent evidence must be produced under verification: '+str(path)
        counts['collector_evidence']+=1
    else:
        assert path.is_relative_to((B/'evidences').resolve()),'run evidence must point to original archive: '+str(path)
        counts['raw_evidence']+=1
    locator=e['locator']
    ranges=re.findall(r'L(\d+)(?:-L?(\d+))?',locator)
    for first,last in ranges:
        assert 1<=int(first)<=len(lines(path)),(path,locator)
        if last:assert int(first)<=int(last)<=len(lines(path)),(path,locator)
        counts['line_locators']+=1
    for expr in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',locator):
        doc=json.loads(lines(path)[int(ranges[0][0])-1]) if ranges else load(path)
        json_path(doc,expr);counts['json_locators']+=1

index=load(I['tool_events_file'])
tools={(r['session_id'],r['turn_id'],r['call_id']):r for r in index['records']}
assert len(tools)==len(index['records'])
def walk(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:validate_evidence(obj)
        if set(obj)=={'session_id','turn_id','call_id','scope'}:
            assert (obj['session_id'],obj['turn_id'],obj['call_id']) in tools,obj
            assert obj['scope'] in ['stage_command','command_container','action_sequence']
            counts['tool_refs']+=1
        for v in obj.values():walk(v)
    elif isinstance(obj,list):
        for v in obj:walk(v)
walk(C)

def instant(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return (instant(b)-instant(a)).total_seconds() if a and b else None
run=C['run'];rstart=instant(run['started_at']);rend=instant(run['ended_at'])
def time_fields(obj,keys):
    ts=[instant(obj[k]) for k in keys if obj[k] is not None]
    assert all(rstart<=t<=rend for t in ts),(obj,keys)
    assert ts==sorted(ts),(obj,keys)

recorded_messages=load(I['messages_file'])
assert [m['message_order'] for m in C['messages']]==[m['message_order'] for m in recorded_messages]
for m,original in zip(C['messages'],recorded_messages):
    for key in ['sent_at','received_at','responded_at']:assert m[key]==original[key]
    time_fields(m,['sent_at','received_at','responded_at'])

scoring=load(B/'case_snapshot/evaluation/scoring.json')
declared={d['delivery_id']:d for d in scoring['deliveries']}
deliveries={d['delivery_id']:d for d in C['deliveries']}
assert len(deliveries)==len(C['deliveries']) and set(deliveries)==set(declared)
attempts={a['attempt_id']:a for a in C['stage_attempts']}
assert len(attempts)==len(C['stage_attempts'])
tasks=[a['task_id'] for a in C['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))
for d in C['deliveries']:
    spec=declared[d['delivery_id']]
    if spec['window_start']['event']=='run_start':assert d['window_opened_at']==run['started_at']
    if spec['deadline']['event']=='run_end':assert d['cutoff_at']==run['ended_at']
    time_fields(d,['window_opened_at','started_at','finished_at'])
    assert instant(d['snapshot_at'])<=instant(d['cutoff_at'])
    assert any(e['path']==str(Path(I['ariadne_execution_file']).relative_to(B)) and e['origin']=='collector' for e in d['evidence'])
    refs=d['stage_refs'];assert len({r['attempt_id'] for r in refs})==len(refs)
    for r in refs:
        assert r['attempt_id'] in attempts
        if r['use']=='current':assert r['reused_at'] is None and attempts[r['attempt_id']]['delivery_id']==d['delivery_id']
    if d['finished_at']:
        for stage in spec['required_stages']:assert any(attempts[r['attempt_id']]['stage']==stage and attempts[r['attempt_id']]['status']=='passed' for r in refs)
for a in C['stage_attempts']:
    assert a['delivery_id'] in deliveries
    assert a['message_order'] in declared[a['delivery_id']]['message_orders']
    time_fields(a,['submitted_at','started_at','finished_at','result_observed_at'])
    if not a['task_id']:assert a['platform_status'] is None
    if a['status'] in ['passed','failed']:assert a['evidence']
    primary=a['parameters'].get('tool_event_ref')
    if primary and a['task_id'] is None:
        scope=primary['scope']
        assert scope!='action_sequence' or a['stage'] in ['requirement_analysis','implementation','ci.rule_check']
        if scope!='action_sequence':
            indexed=tools[(primary['session_id'],primary['turn_id'],primary['call_id'])]
            for key in ['submitted_at','started_at','finished_at','result_observed_at']:
                assert a[key]==indexed[key],(a['attempt_id'],key)
        interval=a['parameters'].get('command_interval')
        if interval:
            assert all(interval[k]==a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'])

requirements={(q['delivery_id'],q['requirement_id']):q for q in C['requirement_checks']}
expected={(d['delivery_id'],rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
assert len(requirements)==len(C['requirement_checks']) and set(requirements)==expected
for q in requirements.values():
    assert q['source_snapshot']==deliveries[q['delivery_id']]['source_snapshot']
    if q['status'] in ['passed','failed']:assert q['source_snapshot'] and q['evidence'] and q['method']!='unverified'
for w in C['ab_cd_wait_traces']:
    assert w['attempt_id'] in attempts and w['task_id']==attempts[w['attempt_id']]['task_id']
    assert w['stage']==attempts[w['attempt_id']]['stage']

usage=C['model_usage'];assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)
for u in usage:
    assert u['usage_scope']=='call'
    e=u['evidence'][0];row=json.loads(lines((B/e['path']).resolve())[int(re.search(r'L(\d+)',e['locator'])[1])-1])
    assert row['type']=='token_usage_record'
    p=row['payload'];assert u['session_id']==p['session_id']
    assert u['call_id']==p['turn_id']+'/'+p['response_id']
    for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:assert u[k]==p['usage'][k]

summary=C['summary']
assert summary['wall_time_seconds']==elapsed(run['started_at'],run['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in C['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in C['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in C['stage_attempts']]
assert summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage)
intervals=sorted((instant(a['submitted_at']),instant(a['finished_at'] or run['ended_at'])) for a in C['stage_attempts'] if a['task_id'])
union=[]
for lo,hi in intervals:
    if union and lo<=union[-1][1]:union[-1][1]=max(union[-1][1],hi)
    else:union.append([lo,hi])
assert summary['platform_wait_seconds']==sum((hi-lo).total_seconds() for lo,hi in union)
audit=load(V/'collection-audit.json')
if summary['token_usage_complete']:
    assert all(s['last_cumulative_matches'] for s in audit['session_usage_coverage'])
    assert sum(s['call_count'] for s in audit['session_usage_coverage'])==len(usage)

copy_snapshot=load(V/'independent-verification.json')
assert copy_snapshot['scope_passed'] and copy_snapshot['probe_exit_code']==0 and copy_snapshot['message_regression_exit_code']==0
assert load(V/'source-snapshot.log')['snapshot_id']==C['deliveries'][0]['source_snapshot']
completion=C['completion_interceptions'];assert len({e['event_id'] for e in completion['events']})==len(completion['events'])
if completion['coverage']=='not_applicable':assert not completion['events']
if completion['coverage'] in ['complete','not_applicable']:assert completion['evidence']

# Invoke the caller's actual read-only validator. Do not call prepare, run, score,
# or any workflow entry point that writes archive state or starts tasks.
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as caller_validate, make_validator
caller_validate(C,make_validator(schema),I['run'],{m['message_order']:m for m in recorded_messages},scoring,B,event_index=index)

report=dict(status='passed',schema='draft2020-12 including date-time format',candidate=I['output_file'],counts=counts,all_fields_schema_checked=True,runner_metadata_copy_exact=True,message_delivery_requirement_sets_complete=True,all_evidence_paths_origins_locators_checked=True,all_tool_refs_resolved=True,all_time_windows_checked=True,all_command_stage_timing_checked=True,all_summary_entries_recomputed=True,usage_records_deduplicated_and_raw_matched=True,caller_full_read_only_validator_passed=True)
(V/'repair-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
with (V/'schema-validation.log').open('a') as f:
    f.write('Full repair validation: passed\nAll evidence origins inside their declared boundaries: passed\nAll JSON field and line locators resolve: passed\nAll timing, declared item sets, IDs, raw usage and summary fields: passed\n')
    f.write('Caller full read-only validate(), including validate_attempt_timing and raw Ariadne execution check: passed\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
