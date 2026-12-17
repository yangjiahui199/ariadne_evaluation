from evidence_lib import *
import jsonschema, collections

path=pathlib.Path(I['output_file'])
R=json.loads(path.read_text())
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(R)
assert R['run']==I['run']
assert [m['message_order'] for m in R['messages']]==list(range(1,10))
assert {d['delivery_id'] for d in R['deliveries']}=={d['delivery_id'] for d in S['deliveries']}
expected={(d['delivery_id'],r) for d in S['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in R['requirement_checks']}==expected
attempts={x['attempt_id']:x for x in R['stage_attempts']};assert len(attempts)==len(R['stage_attempts'])
tasks=[x['task_id'] for x in R['stage_attempts'] if x['task_id']];assert len(tasks)==len(set(tasks))
deliveries={d['delivery_id']:d for d in R['deliveries']}
for d in R['deliveries']:
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    assert dt(d['cutoff_at'])<=dt(R['run']['ended_at'])
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        x=attempts[ref['attempt_id']]
        assert x['delivery_id']==d['delivery_id'] and ref['use']=='current' and ref['reused_at'] is None
for r in R['requirement_checks']:assert r['source_snapshot']==deliveries[r['delivery_id']]['source_snapshot']
for x in R['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if x[k]:assert dt(x[k])<=dt(R['run']['ended_at'])
    if x['started_at'] and x['finished_at']:assert dt(x['started_at'])<=dt(x['finished_at'])
    if x['finished_at'] and x['result_observed_at']:assert dt(x['finished_at'])<=dt(x['result_observed_at'])
    if x['delivery_id']:
        d=deliveries[x['delivery_id']]
        assert dt(d['window_opened_at'])<=dt(x['submitted_at'])<=dt(d['cutoff_at'])
    if x['task_id']:
        assert x['platform_status']=='succeeded' and x['artifact_id']
        assert dt(x['submitted_at'])<=dt(x['parameters']['platform_created_at'])<=dt(x['started_at'])
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
assert deliveries['final-release']['finished_at'] is None
assert not any(x['stage'] in ['ab','cd','ab.baseline_compile'] for x in R['stage_attempts'])
assert R['ab_cd_wait_traces']==[]
assert R['messages'][0]['turn_ended_at'] is None
assert dt(M[1]['sent_at'])>=dt(A['waiting_dispatch_boundaries']['1'])
for i in range(2,9):assert dt(M[i]['sent_at'])>=dt(M[i-1]['turn_ended_at'])

evidence_count=0;unique=set();json_field_count=0;_json_files={}
def resolve_field(obj,field):
    assert field.startswith('$'),field
    position=1
    while position<len(field):
        match=re.match(r'\[(\d+)\]|\."([^"]+)"|\.([A-Za-z_][A-Za-z_0-9]*)',field[position:])
        assert match,(field,position)
        if match.group(1) is not None:
            assert isinstance(obj,list) and int(match.group(1))<len(obj),field
            obj=obj[int(match.group(1))]
        else:
            key=match.group(2) or match.group(3)
            assert isinstance(obj,dict) and key in obj,field
            obj=obj[key]
        position+=len(match.group(0))
    return obj
def walk(x):
    global evidence_count,json_field_count
    if isinstance(x,dict):
        if all(k in x for k in ['path','locator','origin','note']):
            evidence_count+=1;unique.add((x['path'],x['locator']))
            p=B/x['path'];assert p.is_file(),x
            resolved=p.resolve();assert resolved.is_relative_to(B.resolve()),x
            assert x['locator'],x
            assert x['path']!='collection/tool-events.json',x
            if x['origin']=='collector':assert resolved.is_relative_to(V.resolve()) and resolved!=path.resolve(),x
            else:assert not any(resolved.is_relative_to((B/name).resolve()) for name in ['collection','.runtime']),x
            for lo,hi in re.findall(r'\bL(\d+)(?:-L?(\d+))?',x['locator']):
                assert 1<=int(lo)<=len(lines(x['path'])),x
                if hi:assert int(lo)<=int(hi)<=len(lines(x['path'])),x
            fields=[f.strip() for f in x['locator'].split(';') if f.strip().startswith('$')]
            if fields:
                if p.suffix=='.jsonl':
                    linenumber=re.search(r'\bL(\d+)',x['locator']);assert linenumber,x
                    obj=json.loads(lines(x['path'])[int(linenumber.group(1))-1])
                else:
                    if x['path'] not in _json_files:_json_files[x['path']]=json.loads(p.read_text())
                    obj=_json_files[x['path']]
                for field in fields:resolve_field(obj,field);json_field_count+=1
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(R)
assert len(R['summary']['message_response_seconds'])==len(R['messages'])
assert len(R['summary']['delivery_elapsed_seconds'])==len(R['deliveries'])
assert len(R['summary']['stage_attempt_elapsed_seconds'])==len(R['stage_attempts'])
assert R['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in R['model_usage'])
assert all(not s['original_test_lines_removed'] for s in json.loads((V/'source-inspection.json').read_text()))

# Independently recompute every elapsed field using integer nanoseconds.
# This does not use the collector's Decimal helper, and preserves original fractions.
def nanoseconds(t):
    base,sep,fraction=t[:-1].partition('.')
    assert not fraction or len(fraction)<=9,t
    moment=datetime.datetime.fromisoformat(base+'+00:00')
    delta=moment-datetime.datetime(1970,1,1,tzinfo=datetime.timezone.utc)
    return (delta.days*86400+delta.seconds)*1_000_000_000+int(fraction.ljust(9,'0') or '0')
def independently_elapsed(start,end):
    return (nanoseconds(end)-nanoseconds(start))/1_000_000_000 if start and end else None
expected_summary={'wall_time_seconds':independently_elapsed(R['run']['started_at'],R['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':independently_elapsed(m['sent_at'],m['responded_at'])} for m in R['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':independently_elapsed(d['started_at'],d['finished_at'])} for d in R['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':independently_elapsed(x['started_at'],x['finished_at'])} for x in R['stage_attempts']]}
platform_intervals=sorted((nanoseconds(x['submitted_at']),nanoseconds(x['finished_at'] or R['run']['ended_at'])) for x in R['stage_attempts'] if x['task_id'])
union=[]
for start,end in platform_intervals:
    assert end>=start
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
expected_summary['platform_wait_seconds']=sum(end-start for start,end in union)/1_000_000_000
for field,value in expected_summary.items():assert R['summary'][field]==value,(field,R['summary'][field],value)

assert len({(u['session_id'],u['call_id']) for u in R['model_usage']})==len(R['model_usage'])
for u in R['model_usage']:
    e=u['evidence'][0];n=int(re.search(r'\bL(\d+)',e['locator']).group(1));original=json.loads(lines(e['path'])[n-1])['payload']
    assert u['session_id']==original['session_id'] and u['call_id']==original['turn_id']+':'+original['response_id']
    for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert u[k]==original['usage'].get(k),(u,k)
for i in range(len(T)):check_times(i)
for x in R['stage_attempts']:
    ref=x['parameters'].get('tool_event_ref') or x['parameters']['command_container_ref']
    associated=[t for t in T if all(t[k]==ref[k] for k in ['session_id','turn_id','call_id'])]
    assert len(associated)==1,x['attempt_id']
    assert x['submitted_at']==associated[0]['submitted_at'],x['attempt_id']

# Invoke the caller's read-only validator as well as the independent checks above.
# read_candidate never writes collected.json, scoring output, or completion markers.
import sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import read_candidate, make_validator
read_candidate(path,V,make_validator(schema),I['run'],{m['message_order']:m for m in M},S,B,
               event_index=json.loads(pathlib.Path(I['tool_events_file']).read_text()))

log={'output_file':str(path),'schema_version':R['schema_version'],'schema_validation':'passed',
     'run_identity_matches_input':True,'all_planned_messages_retained':True,'all_declared_deliveries_and_requirements_retained':True,
     'attempt_ids_unique':True,'platform_task_ids_unique':True,'evidence_files_and_line_locators_checked':evidence_count,
     'distinct_file_locator_pairs':len(unique),'source_snapshots_bound_to_deliveries':True,
     'json_field_locators_checked':json_field_count,'all_summary_fields_independently_recomputed':True,
     'caller_complete_read_only_validation':'passed','all_evidence_origins_checked':True,
     'platform_wait_seconds':R['summary']['platform_wait_seconds'],'raw_tool_times_reconciled':len(T),
     'summary_recomputed_and_checked':True,'stage_attempt_count':len(attempts),'model_usage_count':len(R['model_usage']),
     'original_test_lines_removed':0,'actual_failed_stage_attempts':[x['attempt_id'] for x in R['stage_attempts'] if x['status']=='failed']}
(V/'validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False,indent=2))
