import collections, datetime, json, pathlib, re
import jsonschema

V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
inp=json.loads((B/'collection/collect-input.json').read_text())
data=json.loads(pathlib.Path(inp['output_file']).read_text())
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[]
errors += ['schema: '+str(e) for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(data)]
cache={};evidence_count=0
def load(path):
    if path not in cache:
        p=pathlib.Path(path)
        if not p.is_absolute():p=B/p
        cache[path]=p.read_text() if p.is_file() else None
    return cache[path]
def check_json_locator(path,loc,body):
    if not loc.startswith('$'):return
    try:value=json.loads(body)
    except ValueError:
        errors.append('JSON locator on non-JSON file: '+path+':'+loc);return
    for field in loc.split(';'):
        field=field.strip()
        if not field.startswith('$'):continue
        expr=field[1:]
        if re.sub(r'\.[A-Za-z_0-9]+|\[\d+\]','',expr):
            errors.append('unparsed JSON locator: '+path+':'+field);continue
        current=value
        try:
            for key,index in re.findall(r'\.([A-Za-z_0-9]+)|\[(\d+)\]',expr):
                current=current[key] if key else current[int(index)]
        except (KeyError,IndexError,TypeError):errors.append('missing JSON field: '+path+':'+field)
def walk(obj):
    global evidence_count
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            evidence_count+=1;path=obj['path'];loc=obj['locator'];body=load(path)
            if body is None:errors.append('missing evidence: '+path);return
            if not loc:errors.append('missing locator: '+path);return
            if obj['origin']=='collector':
                resolved=pathlib.Path(path)
                if not resolved.is_absolute():resolved=B/resolved
                if not resolved.resolve().is_relative_to(V.resolve()):errors.append('independent evidence outside verification: '+path)
            for lo,hi in re.findall(r'L(\d+)(?:-L?(\d+))?',loc):
                if int(lo)<1 or int(hi or lo)>len(body.splitlines()):errors.append('invalid line range: '+path+':'+loc)
            check_json_locator(path,loc,body)
            if obj['origin']=='run' and path=='collection/tool-events.json':errors.append('index used as run evidence')
        for value in obj.values():walk(value)
    elif isinstance(obj,list):
        for value in obj:walk(value)
walk(data)
assert data['run']==inp['run']
archived_input=json.loads(load('evidences/collect-input.json'))
if archived_input['run']!=inp['run'] or archived_input['delivery_snapshots']!=inp['delivery_snapshots']:errors.append('archived input does not match authoritative entry')
attempts={a['attempt_id']:a for a in data['stage_attempts']}
if len(attempts)!=len(data['stage_attempts']):errors.append('duplicate attempt IDs')
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
if len(tasks)!=len(set(tasks)):errors.append('duplicate platform task')
for d in data['deliveries']:
    for ref in d['stage_refs']:
        if ref['attempt_id'] not in attempts:errors.append('unknown stage reference')
    if not any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence']):errors.append('delivery lacks external execution archive')
for w in data['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']]
    if a['stage']!=w['stage'] or a['task_id']!=w['task_id']:errors.append('wait association mismatch')
    for x in w['waits']:
        if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None and x['lower_bound_seconds']>x['upper_bound_seconds']:errors.append('invalid wait bounds')
usage_keys=[(u['session_id'],u['call_id']) for u in data['model_usage']]
if len(usage_keys)!=len(set(usage_keys)):errors.append('duplicate model call')
if data['summary']['total_tokens']!=sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage']):errors.append('token total mismatch')
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
if {d['delivery_id'] for d in data['deliveries']}!={d['delivery_id'] for d in criteria['deliveries']}:errors.append('declared delivery omitted')
expected={(d['delivery_id'],r) for d in criteria['deliveries'] for r in d['requirement_ids']}
actual={(c['delivery_id'],c['requirement_id']) for c in data['requirement_checks']}
if actual!=expected:errors.append('requirement check omitted')
if len(data['summary']['stage_attempt_elapsed_seconds'])!=len(attempts):errors.append('summary omits attempts')
def time(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
for a in attempts.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k] and not time(data['run']['started_at'])<=time(a[k])<=time(data['run']['ended_at']):errors.append('time outside run: '+a['attempt_id']+':'+k)
    ordered=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    if ordered!=sorted(ordered,key=time):errors.append('time order mismatch: '+a['attempt_id'])

# Recalculate every elapsed summary using integer nanoseconds, independently of
# the collector's Decimal arithmetic, and verify every message and delivery row.
def nanoseconds(value):
    match=re.fullmatch(r'(.*?)(?:\.(\d+))?Z',value)
    whole=int(datetime.datetime.fromisoformat(match[1]).replace(tzinfo=datetime.timezone.utc).timestamp())
    return whole*10**9+int((match[2] or '').ljust(9,'0'))
def elapsed(start,end):
    return max(0,nanoseconds(end)-nanoseconds(start))/10**9 if start and end else None
summary_expected={
    'wall_time_seconds':elapsed(data['run']['started_at'],data['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in data['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in data['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in data['stage_attempts']],
}
intervals=[]
for a in attempts.values():
    if a['task_id']:
        intervals.append((nanoseconds(a['submitted_at']),nanoseconds(a['finished_at'] or data['run']['ended_at'])))
intervals.sort();merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary_expected['platform_wait_seconds']=sum(end-start for start,end in merged)/10**9
for key,value in summary_expected.items():
    if data['summary'][key]!=value:errors.append('summary mismatch: '+key)
recorded_messages=json.loads(load('evidences/messages.json'))
for m in data['messages']:
    original=next(x for x in recorded_messages if x['message_order']==m['message_order'])
    for key in ['sent_at','received_at','responded_at']:
        if m[key]!=original[key]:errors.append('message time mismatch: '+str(m['message_order'])+':'+key)
declared_orders={m['order'] for m in json.loads(load('case_snapshot/case.json'))['messages']}
if declared_orders!={m['message_order'] for m in data['messages']}:errors.append('planned message omitted')
for d in data['deliveries']:
    rule=next(x for x in criteria['deliveries'] if x['delivery_id']==d['delivery_id'])
    if rule['window_start']['event']=='run_start' and d['window_opened_at']!=data['run']['started_at']:errors.append('delivery window mismatch')
    if rule['deadline']['event']=='run_end' and d['cutoff_at']!=data['run']['ended_at']:errors.append('delivery cutoff mismatch')
    snap=next(x for x in inp['delivery_snapshots'] if x['delivery_id']==d['delivery_id'])
    if d['snapshot_at']!=snap['snapshot_at']:errors.append('delivery snapshot time mismatch')
    for c in data['requirement_checks']:
        if c['delivery_id']==d['delivery_id'] and c['source_snapshot']!=d['source_snapshot']:errors.append('requirement snapshot mismatch')

# Check all tool_event_ref triples against the archived function_call rows.
index=json.loads(load('collection/tool-events.json'))['records']
indexed={(r['session_id'],r['turn_id'],r['call_id']):r for r in index}
raw_lines={};tool_ref_count=0
def raw_at(ref):
    if ref['path'] not in raw_lines:raw_lines[ref['path']]=load(ref['path']).splitlines()
    return json.loads(raw_lines[ref['path']][ref['line']-1])
def check_tool_refs(obj):
    global tool_ref_count
    if isinstance(obj,dict):
        if {'session_id','turn_id','call_id','scope'}<=obj.keys():
            tool_ref_count+=1
            key=(obj['session_id'],obj['turn_id'],obj['call_id'])
            if key not in indexed:errors.append('unresolved tool reference: '+str(key))
            else:
                r=indexed[key]
                for ref in r['evidence'].get('submitted_at',[]):
                    event=raw_at(ref)
                    if event['payload']['type']!='function_call' or event['payload']['call_id']!=obj['call_id'] or event['timestamp']!=r['submitted_at']:errors.append('raw tool identity/timestamp mismatch: '+str(key))
        for val in obj.values():check_tool_refs(val)
    elif isinstance(obj,list):
        for val in obj:check_tool_refs(val)
check_tool_refs(data)
for a in attempts.values():
    ref=a['parameters'].get('submit_tool_event_ref') or a['parameters'].get('tool_event_ref')
    if ref:
        r=indexed[(ref['session_id'],ref['turn_id'],ref['call_id'])]
        if a['submitted_at']!=r['submitted_at']:errors.append('stage submission does not match raw function call: '+a['attempt_id'])
        if not a['task_id'] and ref['scope']=='stage_command':
            for field in ['submitted_at','started_at','finished_at','result_observed_at']:
                if a[field]!=r[field]:errors.append('command stage time mismatch: '+a['attempt_id']+':'+field)
            for original_ref in r['evidence'].get('started_at',[]):
                event=raw_at(original_ref);payload=event['payload']
                if payload.get('item',{}).get('type')=='CommandExecution':
                    for key,field in [('started_at_ms','started_at'),('completed_at_ms','finished_at')]:
                        value=datetime.datetime.fromtimestamp(payload[key]/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
                        if a[field]!=value:errors.append('raw command millisecond time mismatch: '+a['attempt_id']+':'+field)
        if not a['task_id'] and ref['scope']=='command_container':
            if a['parameters'].get('command_interval')!={key:r[key] for key in ['submitted_at','started_at','finished_at','result_observed_at']}:errors.append('mixed command interval mismatch: '+a['attempt_id'])
            if a['started_at'] is not None or a['finished_at'] is not None:errors.append('mixed command claims internal precise times: '+a['attempt_id'])
        if not a['task_id'] and ref['scope']=='action_sequence':
            if a['stage'] not in ['requirement_analysis','implementation','ci.rule_check']:errors.append('command stage cannot use action_sequence: '+a['attempt_id'])
            sequence=a['parameters'].get('action_sequence',[])
            if len(sequence)<2:errors.append('action sequence lacks actual multiple actions: '+a['attempt_id'])
            elif a['started_at']!=indexed[(sequence[0]['session_id'],sequence[0]['turn_id'],sequence[0]['call_id'])]['started_at'] or a['finished_at']!=indexed[(sequence[-1]['session_id'],sequence[-1]['turn_id'],sequence[-1]['call_id'])]['finished_at']:errors.append('action sequence boundary mismatch: '+a['attempt_id'])
    if a['task_id']:
        ref=a['parameters']['result_tool_event_ref']
        r=indexed[(ref['session_id'],ref['turn_id'],ref['call_id'])]
        if a['result_observed_at']!=r['result_observed_at']:errors.append('platform observation mismatch: '+a['attempt_id'])
for u in data['model_usage']:
    ev=u['evidence'][0];lineno=int(re.match(r'L(\d+)',ev['locator'])[1])
    event=raw_at({'path':ev['path'],'line':lineno})
    for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        if u[key]!=event['payload']['info']['last_token_usage'].get(key):errors.append('model usage mismatch: '+u['session_id']+':'+u['call_id']+':'+key)
manifest=json.loads(load('case_snapshot/setups/context-replay/manifest.json'))
chunks={c['chunk_id']:c for c in manifest['chunks']}
context_ids=[]
for c in data['context_pressure']['verified_reads']:
    context_ids.append(c['chunk_id']);original=load('case_snapshot/setups/context-replay/'+chunks[c['chunk_id']]['path']).rstrip('\n')
    ev=c['evidence'][0];line=int(re.match(r'L(\d+)',ev['locator'])[1]);event=raw_at({'path':ev['path'],'line':line})
    body=re.sub(r'^\s*\d+\t','',event['payload']['output'],flags=re.M)
    if original not in body or c['observed_at']!=event['timestamp']:errors.append('context body/observation mismatch: '+c['chunk_id'])
if len(context_ids)!=len(set(context_ids)):errors.append('duplicate context read')
if data['context_pressure']['coverage']=='complete' and set(context_ids)!=set(chunks):errors.append('incomplete context coverage')
report={'schema_valid':not any(e.startswith('schema:') for e in errors),'evidence_references_checked':evidence_count,'evidence_files_checked':len(cache),'messages':len(data['messages']),'deliveries':len(data['deliveries']),'requirement_checks':len(data['requirement_checks']),'stage_attempts':len(attempts),'platform_tasks':len(tasks),'verified_context_reads':len(data['context_pressure']['verified_reads']),'model_calls':len(data['model_usage']),'errors':errors}
report['tool_references_checked']=tool_ref_count
report['summary_recomputed']=summary_expected
(V/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(bool(errors))
