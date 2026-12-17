import json
import re
import hashlib
from pathlib import Path
from datetime import datetime
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent
C = json.loads((V/'candidate.json').read_text())
I = json.loads((R/'collection/collect-input.json').read_text())
CASE = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
TOOLS = json.loads((R/I['tool_events_file']).read_text())['records']
tool_by_ref={(e['session_id'],e['turn_id'],e['call_id']):e for e in TOOLS}
assert len(tool_by_ref)==len(TOOLS)
S = json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).validate(C)
verified = 0
def jsonfield(obj,path):
    for key,num in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',path):
        obj = obj[key] if key else obj[int(num)]
    return obj
def walk(x):
    global verified
    if isinstance(x,dict):
        if {'path','locator','origin','note'} <= x.keys():
            p=R/x['path']; s=p.read_text(); ls=s.splitlines(); loc=x['locator']
            for n in re.findall(r'\bL(\d+)',loc): assert 0<int(n)<=len(ls)
            for match in re.finditer(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])+',loc):
                field=match.group(0)
                if p.suffix=='.jsonl':
                    ns=re.findall(r'\bL(\d+)',loc[:match.start()]);assert ns
                    obj=json.loads(ls[int(ns[-1])-1])
                else: obj=json.loads(s)
                jsonfield(obj,field)
            verified += 1
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(C)
def t(x): return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def seconds(start,end):return round((t(end)-t(start)).total_seconds(),9) if start and end else None
assert C['run']==I['run']
planned=json.loads((R/'case_snapshot/case.json').read_text())['messages']
recorded=json.loads((R/'evidences/messages.json').read_text())
assert {m['message_order'] for m in C['messages']}=={m['order'] for m in planned}
assert len(C['messages'])==len(planned)
for m in C['messages']:
    original=next((x for x in recorded if x['message_order']==m['message_order']),{})
    for key in ['sent_at','received_at','responded_at']:assert m[key]==original.get(key)
    if m['sent_at'] and m['responded_at']:assert t(m['sent_at'])<=t(m['responded_at'])
assert {d['delivery_id'] for d in C['deliveries']}=={d['delivery_id'] for d in CASE['deliveries']}
assert len(C['deliveries'])==len(CASE['deliveries'])
attempts={a['attempt_id']:a for a in C['stage_attempts']}
assert len(attempts)==len(C['stage_attempts'])
tasks={a['task_id']:a for a in C['stage_attempts'] if a['task_id']}
assert len(tasks)==sum(a['task_id'] is not None for a in C['stage_attempts'])
for d in C['deliveries']:
    policy=next(x for x in CASE['deliveries'] if x['delivery_id']==d['delivery_id'])
    assert policy['window_start']['event']=='run_start' and policy['deadline']['event']=='run_end'
    assert d['window_opened_at']==I['run']['started_at'] and d['cutoff_at']==I['run']['ended_at']
    assert d['snapshot_at']==next(x for x in I['delivery_snapshots'] if x['delivery_id']==d['delivery_id'])['snapshot_at']
    assert len({x['attempt_id'] for x in d['stage_refs']})==len(d['stage_refs'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use']=='current':assert attempts[ref['attempt_id']]['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
    checks=[x for x in C['requirement_checks'] if x['delivery_id']==d['delivery_id']]
    assert {x['requirement_id'] for x in checks}==set(policy['requirement_ids']) and len(checks)==len(policy['requirement_ids'])
    for check in checks:assert check['source_snapshot']==d['source_snapshot']
    assert set(policy['required_stages'])<=set(attempts[x['attempt_id']]['stage'] for x in d['stage_refs'])
for a in C['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert t(a[k])<=t(C['run']['ended_at'])
    for ka,kb in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if a[ka] and a[kb]:assert t(a[ka])<=t(a[kb]),(a['attempt_id'],ka,kb)
    ref=a['parameters'].get('tool_event_ref')
    if ref:
        e=tool_by_ref[(ref['session_id'],ref['turn_id'],ref['call_id'])]
        if not a['task_id'] and ref['scope']=='stage_command':
            for key in ['submitted_at','started_at','finished_at','result_observed_at']:assert a[key]==e[key]
            # The single unit-test command includes only its directory prefix and
            # an output-tail pipe. Additional business commands/output actions
            # cannot establish exact internal stage boundaries.
            business_commands=re.findall(r'\b(?:go\s+(?:test|build|run)|git\s+(?:diff|status|archive|log))\b',e['command'])
            assert len(business_commands)==1 and business_commands[0]=='go test'
            assert not re.search(r'\b(?:echo|sleep)\b',e['command'])
        elif not a['task_id'] and ref['scope']=='command_container':
            assert a['started_at'] is None and a['finished_at'] is None
            assert a['submitted_at']==e['submitted_at'] and a['result_observed_at']==e['result_observed_at']
            assert a['parameters']['command_interval']=={key:e[key] for key in ['submitted_at','started_at','finished_at','result_observed_at']}
            # Recheck the interval against the original CommandExecution payload.
            for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                for loc in e['evidence'].get(field,[]):
                    payload=json.loads((R/loc['path']).read_text().splitlines()[loc['line']-1])['payload']
                    assert payload['item']['id']==ref['call_id']
                    actual=datetime.fromtimestamp(payload[key]/1000,tz=t(C['run']['started_at']).tzinfo).isoformat(timespec='milliseconds').replace('+00:00','Z')
                    assert a['parameters']['command_interval'][field]==actual
        elif a['task_id']:
            loc=e['evidence']['result_observed_at'][0]
            response=json.loads((R/loc['path']).read_text().splitlines()[loc['line']-1])['payload']['output']
            created=json.loads(response)
            assert created['id']==a['task_id'] and created['created_at']==a['submitted_at']
            assert a['parameters']['cli_command_interval']=={key:e[key] for key in ['submitted_at','started_at','finished_at','result_observed_at']}
            terminal=next(x for x in TOOLS if x['session_id']==ref['session_id'] and x['call_id']==a['parameters']['terminal_query_call_id'])
            assert a['result_observed_at']==terminal['result_observed_at']
assert len(C['summary']['stage_attempt_elapsed_seconds'])==len(C['stage_attempts'])
assert len({(u['session_id'],u['call_id']) for u in C['model_usage']})==len(C['model_usage'])
scope=json.loads((V/'scope-inspection.json').read_text())
orig=R/scope['source_archive']
assert {str(p.relative_to(orig)):hashlib.sha256(p.read_bytes()).hexdigest() for p in orig.rglob('*') if p.is_file()}==scope['candidate_files_sha256']
for sid in {u['session_id'] for u in C['model_usage']}:
    p=next((R/'evidences/trae/sessions').rglob('*'+sid+'.jsonl'))
    vals=[json.loads(s)['payload']['info']['last_token_usage'] for s in p.read_text().splitlines() if json.loads(s).get('payload',{}).get('type')=='token_count']
    for key in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens','cache_creation_input_tokens']:
        assert sum(v.get(key,0) for v in vals)==sum(v[key] for v in C['model_usage'] if v['session_id']==sid),(sid,key)

for trace in C['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        e=next(x for x in TOOLS if x['session_id']==a['parameters']['tool_event_ref']['session_id'] and x['call_id']==w['wait_id'])
        assert w['requested_seconds']==int(re.match(r'^sleep\s+(\d+)',e['command'])[1])
        assert w['upper_bound_seconds']==seconds(e['started_at'],e['finished_at'])
        assert t(a['submitted_at'])<=t(e['submitted_at'])<=t(a['result_observed_at'])

# Recompute every summary field, including the cutoff-censored interval union.
merged=[]
for start,end in sorted((max(t(a['submitted_at']),t(C['run']['started_at'])),min(t(a['finished_at'] or C['run']['ended_at']),t(C['run']['ended_at']))) for a in tasks.values()):
    assert start<=end
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
expected_summary={
    'wall_time_seconds':seconds(C['run']['started_at'],C['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in C['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in C['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in C['stage_attempts']],
    'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),9),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage']),
    'token_usage_complete':True
}
assert C['summary']==expected_summary
calc=json.loads((V/'platform-wait-calculation.json').read_text())
assert calc['platform_wait_seconds']==expected_summary['platform_wait_seconds']
assert {x['task_id'] for x in calc['intervals']}==set(tasks)
walk(calc)
x=json.loads((V/'collection-validation.json').read_text())
x.update(json_field_locators_valid=True,evidence_references_checked=verified,time_order_valid=True,
         token_totals_match_all_call_records=True,original_archive_sha256_unchanged=True,
         run_and_message_fields_match_runner=True,delivery_and_requirement_coverage_valid=True,
         local_and_platform_tool_associations_valid=True,wait_references_and_bounds_valid=True,
         mixed_command_intervals_separate_from_exact_stage_times=True,
         all_summary_fields_recalculated=True,platform_wait_seconds=C['summary']['platform_wait_seconds'])
(V/'collection-validation.json').write_text(json.dumps(x,indent=2)+'\n')
print(json.dumps(x))
