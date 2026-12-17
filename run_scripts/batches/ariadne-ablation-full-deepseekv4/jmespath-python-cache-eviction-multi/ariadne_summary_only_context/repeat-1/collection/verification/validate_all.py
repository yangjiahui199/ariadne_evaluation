"""Read-only validation of collection contents; write a report only in verification."""
import datetime as dt
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import jsonschema

V=Path(__file__).resolve().parent
R=V.parent.parent
errors=[]
counts={'evidence_references':0,'tool_references':0}
def check(ok, message):
    if not ok: errors.append(message)
def no_duplicates(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError('duplicate JSON key: '+k)
        out[k]=v
    return out
def read(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=no_duplicates,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
entry=read(R/'collection/collect-input.json')
x=read(entry['output_file'])
schema=read(R/'case_snapshot/evaluation/collected.schema.json')
spec=read(R/'case_snapshot/evaluation/scoring.json')
collection=read(R/'case_snapshot/evaluation/collection.json')
nav=read(entry['tool_events_file'])['records']
execution=read(entry['ariadne_execution_file'])
archive_entry=read(R/'evidences/collect-input.json')
messages=read(R/'evidences/messages.json')
acceptance=read(V/'acceptance-report.json')
associations=read(V/'source-associations.json')
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(x):
    errors.append('schema '+str(list(e.path))+': '+e.message)
check(x['run']==entry['run'],'run must exactly match runner entry')
check(archive_entry['run']==entry['run'],'archived entry run differs')
check(archive_entry['delivery_snapshots']==entry['delivery_snapshots'],'archived snapshots differ')
line_cache={}
json_cache={}
def lines(path):
    if path not in line_cache:line_cache[path]=path.read_text().splitlines()
    return line_cache[path]
def json_path(obj,expr):
    check(expr.startswith('$'),'invalid JSON locator '+expr)
    text=expr[1:]
    while text:
        m=re.match(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["((?:\\.|[^"\\])*)"\]',text)
        if not m:raise ValueError('unsupported JSON locator: '+expr)
        key=m[1] if m[1] else int(m[2]) if m[2] else json.loads('"'+m[3]+'"')
        obj=obj[key];text=text[m.end():]
    return obj
def evidence(ref,where):
    counts['evidence_references']+=1
    path=(R/ref['path']).resolve()
    check(path.is_file(),where+': evidence is not a file '+str(path))
    if not path.is_file():return
    if ref['origin']=='collector':
        check(path.is_relative_to(V),where+': collector file outside verification '+str(path))
    else:
        check(path.is_relative_to(R/'evidences'),where+': runtime evidence outside run archive '+str(path))
    check(path!=Path(entry['tool_events_file']).resolve(),where+': index used as business evidence')
    loc=ref['locator']
    if loc=='entire file':return
    if loc.startswith('L'):
        m=re.match(r'L(\d+)(?:-L?(\d+))?(?:;.*)?$',loc)
        check(m is not None,where+': invalid line locator '+loc)
        if m:check(1<=int(m[1])<=int(m[2] or m[1])<=len(lines(path)),where+': line range outside file '+loc)
    elif loc.startswith('$'):
        if path not in json_cache:json_cache[path]=read(path)
        for expr in loc.split(';'):
            try:json_path(json_cache[path],expr.strip())
            except Exception as e:errors.append(where+': missing JSON location '+expr+': '+str(e))
    else:errors.append(where+': unsupported evidence locator '+str(loc))
nav_by_id={(r['session_id'],r['turn_id'],r['call_id']):r for r in nav}
def walk(obj,where='$'):
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=obj.keys():evidence(obj,where)
        if {'session_id','turn_id','call_id','scope'}<=obj.keys():
            counts['tool_references']+=1
            check((obj['session_id'],obj['turn_id'],obj['call_id']) in nav_by_id,where+': unknown tool reference')
            check(obj['scope'] in ('stage_command','command_container','action_sequence'),where+': invalid tool scope')
        for key,value in obj.items():walk(value,where+'.'+key)
    elif isinstance(obj,list):
        for i,value in enumerate(obj):walk(value,where+'['+str(i)+']')
    elif isinstance(obj,float):check(math.isfinite(obj),where+': nonfinite number')
walk(x)
def timestamp(t):
    return dt.datetime.fromisoformat(re.sub(r'(\.\d{6})\d+',r'\1',t).replace('Z','+00:00')) if t else None
def duration(a,b):return round((timestamp(b)-timestamp(a)).total_seconds(),6) if a and b else None
start,end=timestamp(x['run']['started_at']),timestamp(x['run']['ended_at'])
for m in x['messages']:
    original=next(z for z in messages if z['message_order']==m['message_order'])
    for k in ('sent_at','received_at','responded_at','turn_ended_at'):
        check(m[k]==original.get(k),'message '+str(m['message_order'])+' differs: '+k)
        if m[k]:check(start<=timestamp(m[k])<=end,'message time outside run '+k)
    stdout=read(R/f'evidences/commands/turn-{m["message_order"]:02d}.stdout')['result']
    check(stdout['session_id']==original['session_id'],'stdout session differs')
    check(stdout['turn']['turn_id']==original['turn_id'],'stdout turn differs')
check([m['message_order'] for m in x['messages']]==spec['sequential_message_orders'],'planned message coverage')
check([d['delivery_id'] for d in x['deliveries']]==[d['delivery_id'] for d in spec['deliveries']],'declared delivery coverage')
attempts={a['attempt_id']:a for a in x['stage_attempts']}
check(len(attempts)==len(x['stage_attempts']),'duplicate attempt IDs')
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
check(len(tasks)==len(set(tasks)),'duplicate platform tasks')
delivery_map={d['delivery_id']:d for d in x['deliveries']}
for a in attempts.values():
    check(a['stage'] in collection['stages'],'stage not declared in collection '+a['stage'])
    if a['delivery_id']:
        check(a['delivery_id'] in delivery_map,'attempt has missing delivery')
    for k in ('submitted_at','started_at','finished_at','result_observed_at'):
        if a[k]:check(start<=timestamp(a[k])<=end,'attempt time outside run '+a['attempt_id']+' '+k)
    if a['started_at'] and a['finished_at']:check(timestamp(a['started_at'])<=timestamp(a['finished_at']),'reversed attempt times')
    if a['finished_at'] and a['result_observed_at']:check(timestamp(a['finished_at'])<=timestamp(a['result_observed_at']),'observation precedes terminal result')
    if a['task_id']:check(bool(a['artifact_id']),'platform artifact missing '+a['attempt_id'])
    command_ref=a['parameters'].get('tool_event_ref')
    if a['task_id'] is None and command_ref and command_ref['scope']!='action_sequence':
        key=tuple(command_ref[k] for k in ('session_id','turn_id','call_id'))
        record=nav_by_id[key]
        scope=command_ref['scope']
        check(scope==record['scope_hint'],'command scope differs from verified command structure '+a['attempt_id'])
        if scope=='command_container':
            check(a['started_at'] is None and a['finished_at'] is None,'container command used as exact stage timing '+a['attempt_id'])
            interval=a['parameters'].get('command_interval')
            check(interval=={k:record[k] for k in ('started_at','finished_at')},'container execution interval missing or differs '+a['attempt_id'])
        else:
            for field in ('submitted_at','started_at','finished_at','result_observed_at'):
                check(a[field]==record[field],'direct command timing differs '+a['attempt_id']+' '+field)
for d in x['deliveries']:
    rule=next(z for z in spec['deliveries'] if z['delivery_id']==d['delivery_id'])
    message=next(z for z in x['messages'] if z['message_order']==rule['message_orders'][0])
    cutoff=x['run']['ended_at'] if rule['deadline']['event']=='run_end' else message['turn_ended_at']
    check(d['cutoff_at']==cutoff,'delivery cutoff differs '+d['delivery_id'])
    check(d['window_opened_at']==message['received_at'],'delivery window differs')
    snap=next(z for z in entry['delivery_snapshots'] if z['delivery_id']==d['delivery_id'])
    check(d['snapshot_at']==snap['snapshot_at'],'snapshot time differs')
    check(d['source_snapshot']==acceptance['snapshots'][d['delivery_id']]['source_snapshot'],'delivery snapshot differs')
    check(any((R/e['path']).resolve()==Path(entry['ariadne_execution_file']).resolve() and e['origin']=='collector' for e in d['evidence']),'missing external execution evidence')
    for r in d['stage_refs']:
        check(r['attempt_id'] in attempts,'stage reference missing')
        if r['attempt_id'] in attempts and r['use']=='current':
            check(attempts[r['attempt_id']]['delivery_id']==d['delivery_id'],'current stage belongs elsewhere')
            check(r['reused_at'] is None,'current stage has reused time')
    if d['started_at']:check(timestamp(d['window_opened_at'])<=timestamp(d['started_at'])<=timestamp(cutoff),'delivery start outside window')
    if d['finished_at']:check(timestamp(d['window_opened_at'])<=timestamp(d['finished_at'])<=timestamp(cutoff),'delivery finish outside window')
expected={(d['delivery_id'],r) for d in spec['deliveries'] for r in d['requirement_ids']}
observed=[(c['delivery_id'],c['requirement_id']) for c in x['requirement_checks']]
check(len(observed)==len(set(observed)) and set(observed)==expected,'requirement check coverage')
for c in x['requirement_checks']:check(c['source_snapshot']==delivery_map[c['delivery_id']]['source_snapshot'],'requirement candidate differs')
check(delivery_map['candidate-audit']['source_snapshot']==delivery_map['final-release']['source_snapshot'] and associations['release_matches_audit'],'T8/T9 source association differs')
for trace in x['ab_cd_wait_traces']:
    a=attempts.get(trace['attempt_id'])
    check(a is not None and a['task_id']==trace['task_id'] and a['stage']==trace['stage'],'wait task association')
    check(len({w['wait_id'] for w in trace['waits']})==len(trace['waits']),'duplicate waits')
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:check(w['lower_bound_seconds']<=w['upper_bound_seconds'],'wait bounds reversed')
events=x['completion_interceptions']['events']
check(len({e['event_id'] for e in events})==len(events),'duplicate interceptions')
for event in events:check(all(e['origin']=='run' for e in event['evidence']),'interception lacks original evidence')
usage=x['model_usage'];check(len({(u['session_id'],u['call_id']) for u in usage})==len(usage),'duplicate usage')
summary=x['summary']
check(summary['wall_time_seconds']==duration(x['run']['started_at'],x['run']['ended_at']),'wall time summary')
check(summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in x['messages']],'message summary')
check(summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':duration(d['started_at'],d['finished_at'])} for d in x['deliveries']],'delivery summary')
check(summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in x['stage_attempts']],'attempt summary')
intervals=sorted((timestamp(a['submitted_at']),timestamp(a['finished_at'] or x['run']['ended_at'])) for a in attempts.values() if a['task_id'] and a['submitted_at'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
check(summary['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in merged),6),'platform union summary')
check(summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage),'token total')
# Use the caller's read-only validation function; never call prepare/process/main.
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as caller_validate, make_validator
caller_error=None
try:
    caller_validate(x,make_validator(schema),entry['run'],{m['message_order']:m for m in messages},spec,R,event_index=read(entry['tool_events_file']))
except Exception as e:
    caller_error=type(e).__name__+': '+str(e)
    errors.append('caller validation: '+caller_error)
report={'passed':not errors,'errors':errors,'caller_validation_passed':caller_error is None,'counts':counts,'messages':len(x['messages']),'deliveries':len(x['deliveries']),'attempts':len(attempts),'requirement_checks':len(observed),'candidate_sha256':hashlib.sha256(Path(entry['output_file']).read_bytes()).hexdigest(),'checks':['full JSON Schema and formats','duplicate keys and finite numbers','all evidence files and provenance boundaries','all JSON fields and line-range locators','tool session/turn/call reference identities','direct versus compound command timing and original intervals','runner run/message/window/snapshot fields','stage and wait references; task and usage deduplication','source associations and all requirement checks','all summaries recalculated','full caller read-only validation including original outer execution comparison']}
(V/'repair-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
raise SystemExit(0 if report['passed'] else 1)
