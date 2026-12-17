import datetime, json, pathlib, re
import jsonschema

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
D=json.loads(pathlib.Path(I['output_file']).read_text())
SC=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(SC,format_checker=jsonschema.FormatChecker()).validate(D)
errors=[];locators=[];cache={};json_cache={}
def require(ok,msg):
    if not ok:errors.append(msg)
def lookup(value, path):
    values=[value]
    for field,index in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[([0-9:]*)\]',path[1:]):
        next_values=[]
        for node in values:
            if field and isinstance(node,dict) and field in node:next_values.append(node[field])
            elif index and isinstance(node,list):
                if ':' in index:
                    lo,hi=index.split(':');next_values.extend(node[int(lo) if lo else 0:int(hi) if hi else len(node)])
                elif int(index)<len(node):next_values.append(node[int(index)])
        values=next_values
    return bool(values)
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=pathlib.Path(x['path']);p=p if p.is_absolute() else B/p
            resolved=p.resolve()
            if x['origin']=='collector':
                require(resolved.is_relative_to(V.resolve()),'independent evidence outside verification '+str(p))
            else:
                require(resolved.is_relative_to(B.resolve()),'run evidence outside this run '+str(p))
                require(not resolved.is_relative_to(V.resolve()),'collector artifact marked as run evidence '+str(p))
            require(p.is_file(),'missing evidence '+str(p))
            require(bool(x['locator']),'missing locator '+str(p))
            if not p.is_file():return
            if str(p) not in cache:cache[str(p)]=p.read_text().splitlines()
            lines=cache[str(p)];loc=x['locator'] or ''
            for match in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
                start=int(match.group(1));end=int(match.group(2) or start)
                require(1<=start<=end<=len(lines),f'invalid lines {p}: {loc}; count={len(lines)}')
            fields=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[[0-9:]+\])*',loc)
            if fields:
                if p.suffix=='.jsonl':
                    selected=[]
                    for match in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
                        lo=int(match.group(1));hi=int(match.group(2) or lo)
                        selected.extend(lines[lo-1:hi])
                    objects=[json.loads(line) for line in selected]
                elif p.suffix=='.json' or p.suffix=='.stdout':
                    if str(p) not in json_cache:json_cache[str(p)]=json.loads(p.read_text())
                    objects=[json_cache[str(p)]]
                else:objects=[]
                for field in fields:require(any(lookup(o,field) for o in objects),f'missing JSON field {p}: {field}; {loc}')
            if x['origin']=='run':require(x['path']!='collection/tool-events.json','navigation index used as run evidence')
            locators.append(x)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(D)
required=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
require(D['run']==I['run'],'run identity/status/times differ from input')
require([m['message_order'] for m in D['messages']]==[1],'planned message list incomplete')
require({x['delivery_id'] for x in D['deliveries']}=={x['delivery_id'] for x in required},'delivery list incomplete')
require({(x['delivery_id'],x['requirement_id']) for x in D['requirement_checks']}==
        {(d['delivery_id'],r) for d in required for r in d['requirement_ids']},'requirement list incomplete')
attempts={a['attempt_id']:a for a in D['stage_attempts']}
require(len(attempts)==len(D['stage_attempts']),'duplicate attempt id')
tasks=[a['task_id'] for a in D['stage_attempts'] if a['task_id']]
require(len(tasks)==len(set(tasks)),'same task counted twice')
for delivery in D['deliveries']:
    require(any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in delivery['evidence']), 'external execution evidence missing')
    for ref in delivery['stage_refs']:require(ref['attempt_id'] in attempts,'broken stage ref')
for trace in D['ab_cd_wait_traces']:
    require(trace['attempt_id'] in attempts,'broken wait trace ref')
    a=attempts[trace['attempt_id']]
    require(a['task_id']==trace['task_id'] and a['stage']==trace['stage'],'wait trace wrong task/stage')
    require(len({w['wait_id'] for w in trace['waits']})==len(trace['waits']),'duplicate waits')
    for w in trace['waits']:
        lo,hi=w['lower_bound_seconds'],w['upper_bound_seconds']
        require(lo is None or hi is None or lo<=hi,'wait lower bound exceeds upper bound')
def date(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
for a in D['stage_attempts']:
    if a['started_at'] and a['finished_at']:require(date(a['started_at'])<=date(a['finished_at']),'negative stage interval '+a['attempt_id'])
    if a['finished_at']:require(date(a['finished_at'])<=date(D['run']['ended_at']),'post-cutoff stage finish')
    if a['result_observed_at']:require(date(a['result_observed_at'])<=date(D['run']['ended_at']),'post-cutoff observation')
    if a['task_id']:require(date(a['result_observed_at'])>=date(a['finished_at']),'terminal observation precedes platform finish')
require(len(D['summary']['stage_attempt_elapsed_seconds'])==len(attempts),'summary does not cover stages')
require(len(D['summary']['message_response_seconds'])==len(D['messages']),'summary does not cover messages')
require(len(D['summary']['delivery_elapsed_seconds'])==len(D['deliveries']),'summary does not cover deliveries')
require(len({(u['session_id'],u['call_id']) for u in D['model_usage']})==len(D['model_usage']),'duplicate usage')
require(D['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in D['model_usage']),'token total mismatch')
def elapsed(start,end):
    return round((date(end)-date(start)).total_seconds(),6) if start and end and date(end)>=date(start) else None
summary=D['summary']
require(summary['wall_time_seconds']==elapsed(D['run']['started_at'],D['run']['ended_at']),'wall time mismatch')
require(summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in D['messages']],'message summary mismatch')
require(summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in D['deliveries']],'delivery summary mismatch')
require({x['attempt_id']:x['seconds'] for x in summary['stage_attempt_elapsed_seconds']}=={a['attempt_id']:elapsed(a['started_at'],a['finished_at']) for a in D['stage_attempts']},'stage duration summary mismatch')
spans=sorted((date(a['submitted_at']),min(date(a['finished_at'] or D['run']['ended_at']),date(D['run']['ended_at']))) for a in D['stage_attempts'] if a['task_id'])
merged=[]
for start,end in spans:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
require(summary['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),6),'platform interval union mismatch')
for delivery in D['deliveries']:
    for q in D['requirement_checks']:
        if q['delivery_id']==delivery['delivery_id']:require(q['source_snapshot']==delivery['source_snapshot'],'requirement snapshot mismatch')
    require(date(delivery['cutoff_at'])<=date(D['run']['ended_at']),'delivery cutoff after run end')
    require(delivery['snapshot_at'] is None or date(delivery['snapshot_at'])<=date(delivery['cutoff_at']),'snapshot after cutoff')
runtime_messages=json.loads((B/'evidences/messages.json').read_text())
require(all(all(m.get(k)==original.get(k) for k in ['sent_at','received_at','responded_at']) for m,original in zip(D['messages'],runtime_messages)),'message time differs from runner evidence')
audit=json.loads((V/'evidence-audit.json').read_text())
require(all(audit['candidate_reconstruction']['file_matches'].values()),'candidate replay mismatch')
if summary['token_usage_complete']:require(all(s['reconciled'] for s in audit['token_sessions']),'complete token usage lacks reconciled sessions')
navigation=json.loads((B/'collection/tool-events.json').read_text())['records']
nav_by_call={(r['session_id'],r['turn_id'],r['call_id']):r for r in navigation}
raw_sessions={};scope_audit=[]
def utc(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def verify_call(ref):
    key=tuple(ref.get(k) for k in ['session_id','turn_id','call_id'])
    require(key in nav_by_call,'unknown session/turn/call reference '+str(key))
    if key not in nav_by_call:return None
    nav=nav_by_call[key];origin=nav['evidence']['submitted_at'][0];path=origin['path']
    if path not in raw_sessions:raw_sessions[path]=[json.loads(l) for l in (B/path).read_text().splitlines()]
    raw=raw_sessions[path];call=raw[origin['line']-1]
    require(call['payload'].get('type')=='function_call' and call['payload'].get('call_id')==ref['call_id'],'raw function call mismatch')
    turn=call['payload'].get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
    require(turn is None or turn==ref['turn_id'],'raw function call turn mismatch')
    events=[x for x in raw if x['type']=='event_msg' and x['payload'].get('type')=='item_completed' and x['payload'].get('item',{}).get('id')==ref['call_id'] and x['payload'].get('turn_id')==ref['turn_id']]
    outputs=[x for x in raw if x['payload'].get('type')=='function_call_output' and x['payload'].get('call_id')==ref['call_id']]
    return {'navigation_scope':nav.get('scope_hint'),'submitted_at':call['timestamp'],'started_at':utc(events[0]['payload']['started_at_ms']) if events else None,
        'finished_at':utc(events[-1]['payload']['completed_at_ms']) if events else None,
        'result_observed_at':outputs[0]['timestamp'] if outputs else None,'command':nav['command'],'events':events}
for a in D['stage_attempts']:
    if a['task_id']:continue
    params=a['parameters'];ref=params.get('tool_event_ref') or params.get('command_container_ref')
    require(ref is not None,'missing local call identity '+a['attempt_id'])
    if ref is None:continue
    raw=verify_call(ref)
    if raw is None:continue
    scope=ref.get('scope')
    require(a['submitted_at']==raw['submitted_at'],'local submission time mismatch '+a['attempt_id'])
    if scope!='action_sequence':require(a['result_observed_at']==raw['result_observed_at'],'local observation time mismatch '+a['attempt_id'])
    interval=params.get('command_interval')
    if interval:
        for field in ['submitted_at','started_at','finished_at','result_observed_at']:
            require(interval[field]==raw[field],'local command interval mismatch '+a['attempt_id']+' '+field)
    if scope=='stage_command':
        require(raw['navigation_scope']!='command_container','complex script/container cannot supply exact stage time '+a['attempt_id'])
        for field in ['started_at','finished_at']:require(a[field]==raw[field],'direct stage lacks raw command time '+a['attempt_id'])
    elif scope=='command_container' or 'command_container_ref' in params:
        require(a['started_at'] is None and a['finished_at'] is None,'mixed component uses whole command exact times '+a['attempt_id'])
        require(interval is not None,'mixed command interval missing '+a['attempt_id'])
        if 'command_container_ref' in params:require(bool(params.get('component')),'component reference missing component description')
    else:require(scope=='action_sequence','invalid local scope '+a['attempt_id'])
    if a['attempt_id'] in ['local-build-43','local-build-45','local-build-64']:
        require(scope=='stage_command','direct local build incorrectly classified as mixed '+a['attempt_id'])
    if a['attempt_id'] in ['unit-80','unit-82','unit-149','local-build-80','local-build-82','local-functional-75','local-functional-83','local-functional-149','baseline-snapshot-failed']:
        require(scope=='command_container','mixed business actions incorrectly classified as direct '+a['attempt_id'])
    scope_audit.append({'attempt_id':a['attempt_id'],'scope':scope,'component':params.get('component'),
        'identity_checked':True,'raw_command_interval':{k:raw[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}})
(V/'local-stage-validation.json').write_text(json.dumps({'checks':scope_audit},ensure_ascii=False,indent=2)+'\n')
report={'schema_valid':True,'reference_and_time_checks_passed':not errors,'errors':errors,
    'evidence_references_checked':len(locators),'attempt_count':len(attempts),'unique_platform_task_count':len(tasks),
    'requirement_check_count':len(D['requirement_checks']),'usage_count':len(D['model_usage'])}
(V/'collection-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(1 if errors else 0)
