import sys, json, pathlib, re, collections
from evidence_helpers import *
if sys.version_info[:2]>=(3,13):
    sys.path.insert(0,str(V/'validator-deps'))
import jsonschema
d=json.load(open(I['output_file']));schema=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'))
errors=[]
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(d):errors.append('schema '+str(list(e.path))+': '+e.message)
if d['run']!=I['run']:errors.append('run identity/status/times differ from runner entry')
planned=json.load(open(B/'case_snapshot/case.json'))['messages']
planned_content_checks=[]
for spec in planned:
    order=spec['order'];record=d['messages'][order-1];runner=M[order-1]
    for field in ['sent_at','received_at','responded_at','turn_ended_at']:
        if record[field]!=runner[field]:errors.append('message '+str(order)+': runner '+field+' mismatch')
    response=json.load(open(B/f'evidences/commands/turn-{order:02}.stdout'))['result']
    same=(B/'case_snapshot'/spec['path']).read_text()==response['turn']['text']
    planned_content_checks.append({'message_order':order,'matches':same})
    if not same:errors.append('planned message content mismatch '+str(order))
    if response['session_id']!=runner['session_id'] or response['turn']['turn_id']!=runner['turn_id']:errors.append('message raw CLI session/turn mismatch '+str(order))
ids=[a['attempt_id'] for a in d['stage_attempts']]
if len(ids)!=len(set(ids)):errors.append('duplicate attempt_id')
taskids=[a['task_id'] for a in d['stage_attempts'] if a['task_id']]
if len(taskids)!=len(set(taskids)):errors.append('duplicate platform task')
usage_keys=[(u['session_id'],u['call_id']) for u in d['model_usage']]
if len(usage_keys)!=len(set(usage_keys)):errors.append('duplicate model usage call')
expected=json.load(open(B/'case_snapshot/evaluation/scoring.json'))['deliveries']
if [x['delivery_id'] for x in d['deliveries']]!=[x['delivery_id'] for x in expected]:errors.append('delivery declaration mismatch')
if [m['message_order'] for m in d['messages']]!=list(range(1,10)):errors.append('message declaration mismatch')
if {(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}!={(x['delivery_id'],rid) for x in expected for rid in x['requirement_ids']}:errors.append('requirement declaration mismatch')
byid={a['attempt_id']:a for a in d['stage_attempts']}
deliveries={x['delivery_id']:x for x in d['deliveries']}
tool_index={(r['session_id'],r['turn_id'],r['call_id']):r for r in T}
tool_ref_count=0
def validate_tool_ref(reference, context):
    global tool_ref_count
    tool_ref_count+=1
    keys=['session_id','turn_id','call_id']
    if not isinstance(reference,dict) or any(not isinstance(reference.get(k),str) or not reference[k] for k in keys) or reference.get('scope') not in ['stage_command','command_container','action_sequence']:
        errors.append(context+': invalid tool_event_ref structure');return None
    key=tuple(reference[k] for k in keys);r=tool_index.get(key)
    if r is None:errors.append(context+': tool reference not found in this run');return None
    for field,kind in [('submitted_at','function_call'),('result_observed_at','function_call_output')]:
        refs=r['evidence'].get(field,[])
        if not refs:errors.append(context+': missing original '+field+' event');continue
        for x in refs:
            event=raw(x);payload=event.get('payload',{})
            if payload.get('type')!=kind or payload.get('call_id')!=r['call_id']:errors.append(context+': raw call/output association mismatch')
    return r
for a in d['stage_attempts']:
    params=a['parameters'];context=a['attempt_id'];primary=params.get('tool_event_ref')
    r=validate_tool_ref(primary,context) if primary is not None else None
    for key in ['action_tool_event_refs','query_tool_event_refs','source_mutation_calls']:
        if key not in params:continue
        if not isinstance(params[key],list):errors.append(context+': '+key+' must be an array');continue
        for i,reference in enumerate(params[key]):validate_tool_ref(reference,context+':'+key+'['+str(i)+']')
    for key in ['local_command_tool_event_ref']:
        if key in params:validate_tool_ref(params[key],context+':'+key)
    if r:
        if a['submitted_at']!=r['submitted_at']:errors.append(context+': submission does not match raw function_call')
        if primary['scope']=='stage_command' and a['task_id'] is None:
            if params.get('command') and local_command_scope(params['command'])=='command_container':errors.append(context+': mixed/complex command cannot supply exact stage timing')
            for field in ['started_at','finished_at','result_observed_at']:
                if a[field]!=r[field]:errors.append(context+': local '+field+' does not match raw execution event')
        if params.get('command') is not None and params['command']!=r['command']:errors.append(context+': command differs from original call')
        if primary['scope']=='command_container':
            interval=params.get('command_interval')
            if a['task_id'] is None and (a['started_at'] is not None or a['finished_at'] is not None):errors.append(context+': command container supplies unsupported internal stage timing')
            if a['task_id'] is None and interval is None:errors.append(context+': missing original command container interval')
            if interval is not None:
                for field in ['submitted_at','started_at','finished_at','result_observed_at']:
                    if interval.get(field)!=r[field]:errors.append(context+': command_interval '+field+' mismatch')
        if primary['scope']=='action_sequence':
            references=params.get('action_tool_event_refs',[])
            if primary not in references:errors.append(context+': anchor missing from actual action sequence')
            rows=[tool_index.get(tuple(x[k] for k in ['session_id','turn_id','call_id'])) for x in references if isinstance(x,dict)]
            rows=[x for x in rows if x]
            if rows:
                for field,operation in [('submitted_at',min),('started_at',min),('finished_at',max),('result_observed_at',max)]:
                    values=[x[field] for x in rows if x[field] is not None]
                    expected_value=operation(values,key=dt) if values else None
                    if a[field]!=expected_value:errors.append(context+': action sequence '+field+' mismatch')
for x in d['deliveries']:
    spec=next(s for s in expected if s['delivery_id']==x['delivery_id']);message=d['messages'][spec['message_orders'][0]-1]
    cutoff=I['run']['ended_at'] if spec['deadline']['event']=='run_end' else message['turn_ended_at']
    if x['window_opened_at']!=message['received_at'] or x['cutoff_at']!=cutoff:errors.append('delivery window differs from declared event '+x['delivery_id'])
    snap=next(s for s in I['delivery_snapshots'] if s['delivery_id']==x['delivery_id'])
    if x['snapshot_at']!=snap['snapshot_at']:errors.append('delivery snapshot timestamp differs from runner archive '+x['delivery_id'])
    for r in x['stage_refs']:
        if r['attempt_id'] not in byid:errors.append('dangling stage reference '+r['attempt_id'])
        elif r['use']=='current' and byid[r['attempt_id']]['delivery_id']!=x['delivery_id']:errors.append('current stage belongs to another delivery '+r['attempt_id'])
    if x['snapshot_at'] and x['cutoff_at'] and dt(x['snapshot_at'])>dt(x['cutoff_at']):errors.append('late snapshot '+x['delivery_id'])
    if not any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in x['evidence']):errors.append('missing external full sequence '+x['delivery_id'])
for a in d['stage_attempts']:
    if a['task_id'] and a['finished_at'] and dt(a['finished_at'])>dt(d['run']['ended_at']):errors.append('future terminal '+a['attempt_id'])
    if a['started_at'] and a['finished_at'] and dt(a['started_at'])>dt(a['finished_at']):errors.append('reversed attempt interval '+a['attempt_id'])
    if a['result_observed_at'] and a['delivery_id'] and dt(a['result_observed_at'])>dt(deliveries[a['delivery_id']]['cutoff_at']):errors.append('observation outside delivery window '+a['attempt_id'])
    if a['finished_at'] and a['result_observed_at'] and dt(a['finished_at'])>dt(a['result_observed_at']):errors.append('terminal not yet observed '+a['attempt_id'])
    if a['task_id']:
        observations=[]
        for ref in a['parameters'].get('query_tool_event_refs',[]):
            r=tool_index.get(tuple(ref[k] for k in ['session_id','turn_id','call_id']))
            if not r:continue
            for value in objs(output(r)):
                if isinstance(value,dict) and value.get('id')==a['task_id'] and value.get('status'):observations.append((r,value))
        if not observations:errors.append('platform task has no original observations '+a['attempt_id'])
        else:
            latest=max(observations,key=lambda x:dt(x[0]['result_observed_at']))
            if latest[1]['status']!=a['platform_status']:errors.append('platform status differs from last runtime response '+a['attempt_id'])
            for field in ['started_at','finished_at']:
                if a[field] is not None and not any(v.get(field)==a[field] for r,v in observations):errors.append('platform '+field+' lacks matching original response '+a['attempt_id'])
            if not any(r['result_observed_at']==a['result_observed_at'] for r,v in observations):errors.append('platform result observation lacks raw callback '+a['attempt_id'])
for r in d['requirement_checks']:
    if r['source_snapshot']!=deliveries[r['delivery_id']]['source_snapshot']:errors.append('requirement snapshot mismatch '+r['requirement_id'])
for w in d['ab_cd_wait_traces']:
    if w['attempt_id'] not in byid or byid[w['attempt_id']]['task_id']!=w['task_id']:errors.append('wait attempt mismatch')
    for e in w['waits']:
        if e['lower_bound_seconds'] is not None and e['upper_bound_seconds'] is not None and e['lower_bound_seconds']>e['upper_bound_seconds']:errors.append('reversed wait bound '+e['wait_id'])
evidence_count=0;paths=set()
def check_evidence(x):
    global evidence_count
    if isinstance(x,list):
        for y in x:check_evidence(y)
    elif isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            evidence_count+=1;p=B/x['path'];paths.add(x['path'])
            if not p.is_file():errors.append('missing evidence file '+x['path']);return
            if not x['locator']:errors.append('missing locator '+x['path']);return
            if x['path']=='collection/tool-events.json':errors.append('navigation index cited as evidence')
            if x['origin']=='collector' and not p.is_relative_to(V):errors.append('collector evidence outside verification '+x['path'])
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',x['locator']):
                n=len(lines(x['path']));start=int(m[1]);end=int(m[2] or m[1])
                if start<1 or end>n or end<start:errors.append('invalid line locator '+x['path']+' '+m[0])
        else:
            for y in x.values():check_evidence(y)
check_evidence(d)
manifests=json.load(open(V/'source-manifests.json'))
for delivery_id,manifest in manifests.items():
    for entry in manifest['files']:
        p=B/manifest['archive_path']/entry['path'];digest=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        if digest!=entry['sha256']:errors.append('source manifest differs from archived file '+delivery_id+'/'+entry['path'])
    digest='sha256:'+hashlib.sha256(json.dumps(manifest['files'],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if digest!=manifest['source_snapshot'] or digest!=deliveries[delivery_id]['source_snapshot']:errors.append('delivery source identity mismatch '+delivery_id)
for u in d['model_usage']:
    e=u['evidence'][0];match=re.match(r'L(\d+)',e['locator']);event=json.loads(lines(e['path'])[int(match[1])-1]);payload=event.get('payload',{})
    if event['type']!='token_usage_record' or u['call_id']!=payload.get('turn_id','')+':'+payload.get('response_id',''):errors.append('model usage call association mismatch '+u['call_id'])
    for field in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        if u[field]!=payload.get('usage',{}).get(field):errors.append('model usage field differs from raw response '+u['call_id']+':'+field)
root_events=[json.loads(l) for l in lines(next((B/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(B).as_posix())]
actual_blocks={e['completion_gate_id']:e for e in root_events if e.get('type')=='completion_gate.evaluated' and e.get('status')=='incomplete_continue'}
if {e['event_id'] for e in d['completion_interceptions']['events']}!=set(actual_blocks):errors.append('completion interception events differ from complete root log')
for e in d['completion_interceptions']['events']:
    raw_event=actual_blocks[e['event_id']]
    if e['occurred_at']!=raw_event['created_at']:errors.append('completion interception timestamp mismatch')
summary=d['summary']
if summary['wall_time_seconds']!=elapsed(d['run']['started_at'],d['run']['ended_at']):errors.append('wall summary mismatch')
if summary['message_response_seconds']!=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in d['messages']]:errors.append('message summary mismatch')
if summary['delivery_elapsed_seconds']!=[{'delivery_id':x['delivery_id'],'seconds':elapsed(x['started_at'],x['finished_at'])} for x in d['deliveries']]:errors.append('delivery summary mismatch')
if summary['stage_attempt_elapsed_seconds']!=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in d['stage_attempts']]:errors.append('stage summary mismatch')
if summary['total_tokens']!=sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'] if u['input_tokens'] is not None and u['output_tokens'] is not None):errors.append('token summary mismatch')
intervals=sorted((instant(a['submitted_at']),instant(a['finished_at'] or d['run']['ended_at'])) for a in d['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
if summary['platform_wait_seconds']!=float(sum((end-start for start,end in merged),Decimal(0))):errors.append('platform interval union summary mismatch')
shared_validation_passed=False
try:
    # Invoke the caller's complete read-only validator on this one run. Do not
    # invoke its CLI/main or create any completion marker or platform work.
    sys.dont_write_bytecode=True
    sys.path.insert(0,'/data00/dev_sim_benchmark')
    from run_scripts.collector.collect import validate as caller_validate
    caller_validate(d,jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()),I['run'],{m['message_order']:m for m in M},json.load(open(B/'case_snapshot/evaluation/scoring.json')),B,event_index=json.load(open(I['tool_events_file'])))
    shared_validation_passed=True
except Exception as exc:
    errors.append('caller complete validator: '+str(exc))
report={'schema':'Draft 2020-12 with date-time format checking','errors':errors,'messages':len(d['messages']),'deliveries':len(d['deliveries']),'stage_attempts':len(d['stage_attempts']),'platform_tasks':len(taskids),'requirement_checks':len(d['requirement_checks']),'usage_records':len(d['model_usage']),'evidence_references':evidence_count,'distinct_evidence_files':len(paths),'tool_references_checked':tool_ref_count,'planned_message_content_checks':planned_content_checks,'checks':['schema and all required fields','runner identity/status/timestamps','IDs and references','all declared messages/deliveries/requirements','planned messages match original CLI input','tool reference object structure and raw call/output association','all action sequence, command and platform time references','snapshot content fingerprints and cutoff association','observations within delivery windows','platform status and terminal timestamps match original responses','actual evidence file existence and line ranges','collector evidence location','no tool-index evidence','wait bounds','raw per-call token values and deduplication','completion interception root events','all program-computed summary fields']}
report['caller_complete_read_only_validation_passed']=shared_validation_passed
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
if errors:sys.exit(1)
