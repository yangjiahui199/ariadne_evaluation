import json, pathlib, re, datetime, hashlib, shlex
import jsonschema

v=pathlib.Path(__file__).resolve().parent
r=v.parents[1]
input_data=json.loads((r/'collection/collect-input.json').read_text())
def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate JSON key: '+key)
        result[key]=value
    return result
def reject_constant(value):raise ValueError('non-finite JSON value: '+value)
j=json.loads(pathlib.Path(input_data['output_file']).read_text(),object_pairs_hook=unique_object,parse_constant=reject_constant)
schema=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[]
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(j):errors.append('schema '+str(list(e.path))+': '+e.message)

def walk(x):
    if isinstance(x,dict):
        yield x
        for child in x.values():yield from walk(child)
    elif isinstance(x,list):
        for child in x:yield from walk(child)
def timestamp(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((timestamp(b)-timestamp(a)).total_seconds(),6) if a and b else None

cache={}; evidence_count=0; collector_evidence_count=0; run_evidence_count=0
for e in walk(j):
    if set(['path','locator','origin','note'])<=set(e):
        evidence_count+=1
        path=pathlib.Path(e['path']);path=(path if path.is_absolute() else r/path).resolve()
        if not path.is_file():errors.append('evidence must be an existing file '+e['path']);continue
        if e['origin']=='collector':
            collector_evidence_count+=1
            if not path.is_relative_to(v.resolve()):errors.append('independent evidence outside verification '+e['path'])
        elif e['origin']=='run':
            run_evidence_count+=1
            if not path.is_relative_to((r/'evidences').resolve()) and path!=(r/'result.json').resolve():errors.append('run evidence outside this run original archive '+e['path'])
        else:errors.append('invalid evidence origin '+str(e['origin']))
        if path not in cache:cache[path]=path.read_text().splitlines()
        if not e['locator']:errors.append('empty locator '+e['path']);continue
        if e['path']=='collection/tool-events.json':errors.append('navigation index used as evidence')
        for match in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
            first=int(match.group(1));last=int(match.group(2) or first)
            if not 1<=first<=last<=len(cache[path]):errors.append('invalid line range '+e['path']+' '+e['locator'])
        if e['locator'].startswith('$') and path.suffix=='.json':
            source=json.loads(path.read_text())
            for loc in e['locator'].split(';'):
                loc=loc.strip()
                tokens=re.findall(r'\.([A-Za-z_][\w-]*)|\[(\d+)\]|\[(\d+):(\d+)\]',loc)
                current=source
                try:
                    for field,index,start,end in tokens:
                        if field:current=current[field]
                        elif index:current=current[int(index)]
                        else:
                            if not isinstance(current,list) or not 0<=int(start)<=int(end)<=len(current):raise IndexError('invalid array slice')
                            current=current[int(start):int(end)]
                except (KeyError,IndexError,TypeError):errors.append('invalid JSON field '+e['path']+' '+loc)

attempts={a['attempt_id']:a for a in j['stage_attempts']}
if len(attempts)!=len(j['stage_attempts']):errors.append('duplicate attempt IDs')
tasks=[a['task_id'] for a in j['stage_attempts'] if a['task_id']]
if len(tasks)!=len(set(tasks)):errors.append('duplicate task attempts')
usage_keys=[(u['session_id'],u['call_id']) for u in j['model_usage']]
if len(usage_keys)!=len(set(usage_keys)):errors.append('duplicate usage')
if [m['message_order'] for m in j['messages']]!=list(range(1,10)):errors.append('missing planned message')
scoring=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text())
if {d['delivery_id'] for d in j['deliveries']}!={d['delivery_id'] for d in scoring['deliveries']}:errors.append('missing declared delivery')
req_pairs={(c['delivery_id'],c['requirement_id']) for c in j['requirement_checks']}
declared={(s['delivery_id'],q) for s in scoring['deliveries'] for q in s['requirement_ids']}
if req_pairs!=declared:errors.append('missing requirement checks')
by_delivery={d['delivery_id']:d for d in j['deliveries']}
if j['run']!=input_data['run']:errors.append('run identity or times differ from runner input')
original_messages=json.loads(pathlib.Path(input_data['messages_file']).read_text())
for actual,original in zip(j['messages'],original_messages):
    for field in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:
        if actual[field]!=original.get(field):errors.append('message runner field mismatch '+str(actual['message_order'])+' '+field)
if len(j['messages'])!=len(original_messages):errors.append('message count differs from original archive')
snapshots={s['delivery_id']:s for s in input_data['delivery_snapshots']}
specs={s['delivery_id']:s for s in scoring['deliveries']}
for c in j['requirement_checks']:
    if c['source_snapshot']!=by_delivery[c['delivery_id']]['source_snapshot']:errors.append('requirement snapshot mismatch')
for d in j['deliveries']:
    spec=specs[d['delivery_id']];order=spec['message_orders'][0];m=original_messages[order-1]
    expected_cutoff=input_data['run']['ended_at'] if spec['deadline']['event']=='run_end' else m.get('turn_ended_at')
    if d['window_opened_at']!=m.get('received_at'):errors.append('delivery window differs from runner message')
    if d['cutoff_at']!=expected_cutoff:errors.append('delivery cutoff differs from declared event')
    if d['snapshot_at']!=snapshots[d['delivery_id']]['snapshot_at']:errors.append('snapshot time differs from runner record')
    if not any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence']):errors.append('delivery lacks external execution evidence')
    for ref in d['stage_refs']:
        if ref['attempt_id'] not in attempts:errors.append('unresolved attempt reference')
        elif ref['use']=='current' and attempts[ref['attempt_id']]['delivery_id']!=d['delivery_id']:errors.append('current stage reference has different initiating delivery')
    if d['finished_at'] and d['cutoff_at'] and timestamp(d['finished_at'])>timestamp(d['cutoff_at']):errors.append('delivery finished beyond cutoff')
tool_records=json.loads(pathlib.Path(input_data['tool_events_file']).read_text())['records']
tool_keys={(t['session_id'],t['turn_id'],t['call_id']):t for t in tool_records}
mixed_interval_count=0
def compound_command(command):
    lexer=shlex.shlex(command,posix=True,punctuation_chars=';&|<>');lexer.whitespace_split=True
    try:tokens=list(lexer)
    except ValueError:return True
    return any(token and all(c in ';&|<>' for c in token) for token in tokens) or any(token in ['cd','for','while','if','eval','bash','sh'] for token in tokens)
for a in attempts.values():
    if a['delivery_id'] is not None and a['delivery_id'] not in by_delivery:errors.append('attempt has unknown delivery')
    if a['message_order'] is not None and a['message_order'] not in range(1,10):errors.append('attempt has unknown message')
    for first,last in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if a[first] and a[last] and timestamp(a[first])>timestamp(a[last]):errors.append('time order '+a['attempt_id']+' '+first+' '+last)
    if a['result_observed_at'] and timestamp(a['result_observed_at'])>timestamp(j['run']['ended_at']):errors.append('observation after run end')
    for ref in walk(a['parameters']):
        if set(['session_id','turn_id','call_id','scope'])<=set(ref):
            key=tuple(ref[field] for field in ['session_id','turn_id','call_id'])
            if key not in tool_keys:errors.append('tool event reference does not resolve '+a['attempt_id'])
    ref=a['parameters'].get('tool_event_ref')
    if not a['task_id'] and ref:
        key=tuple(ref[field] for field in ['session_id','turn_id','call_id']);t=tool_keys.get(key)
        if t:
            if a['submitted_at']!=t['submitted_at']:errors.append('local submitted_at differs from function_call '+a['attempt_id'])
            if ref['scope'] in ['stage_command','command_container']:
                if a['result_observed_at']!=t['result_observed_at']:errors.append('local result_observed_at differs from function_call_output '+a['attempt_id'])
                if compound_command(t['command']):
                    mixed_interval_count+=1
                    if ref['scope']!='command_container':errors.append('complex command lacks command_container scope '+a['attempt_id'])
                    if a['started_at'] is not None or a['finished_at'] is not None:errors.append('mixed/complex command supplies exact stage timing '+a['attempt_id'])
                    interval=a['parameters'].get('command_interval',{})
                    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
                        if interval.get(field)!=t[field]:errors.append('command interval differs from original tool event '+a['attempt_id']+' '+field)
                elif ref['scope']=='stage_command':
                    for field in ['started_at','finished_at']:
                        if a[field]!=t[field]:errors.append('simple stage command differs from original timing '+a['attempt_id']+' '+field)
for w in j['ab_cd_wait_traces']:
    if w['task_id']!=attempts[w['attempt_id']]['task_id']:errors.append('wait task mismatch')
    for wait in w['waits']:
        lo,hi=wait['lower_bound_seconds'],wait['upper_bound_seconds']
        if lo is not None and hi is not None and lo>hi:errors.append('invalid wait bounds')
assert by_delivery['candidate-audit']['source_snapshot']==by_delivery['final-release']['source_snapshot']
summary=j['summary']
if summary['wall_time_seconds']!=elapsed(j['run']['started_at'],j['run']['ended_at']):errors.append('wall time calculation')
if summary['message_response_seconds']!=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in j['messages']]:errors.append('message summary')
if summary['delivery_elapsed_seconds']!=[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in j['deliveries']]:errors.append('delivery summary')
if summary['stage_attempt_elapsed_seconds']!=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in j['stage_attempts']]:errors.append('stage summary')
if summary['total_tokens']!=sum(u['input_tokens']+u['output_tokens'] for u in j['model_usage'] if isinstance(u['input_tokens'],int) and isinstance(u['output_tokens'],int)):errors.append('token calculation')
intervals=sorted((timestamp(a['submitted_at']),timestamp(a['finished_at'])) for a in attempts.values() if a['task_id'] and a['submitted_at'] and a['finished_at'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
    else:merged.append((a,b))
expected_wait=round(sum((b-a).total_seconds() for a,b in merged),6) if len(intervals)==len(tasks) else None
if summary['platform_wait_seconds']!=expected_wait:errors.append('platform interval union calculation')
if j['completion_interceptions']['coverage']=='not_applicable':
    invocations=[json.loads(line) for line in (r/'evidences/cli-invocations.jsonl').read_text().splitlines()]
    if not invocations or not all('--no-objective-runtime' in row['argv'] and row['accepted'] is True for row in invocations):errors.append('Completion disabled without all accepted invocations')
    if j['completion_interceptions']['events']:errors.append('disabled Completion has interceptions')
usage_audit=json.loads((v/'usage-coverage.json').read_text())
expected_complete=not usage_audit['missing_usage_sessions'] and usage_audit['identical_session_sets'] and all(row['covered_by_original_session'] for row in usage_audit['manifest_sessions']+usage_audit['router_and_node_ai_sessions'])
if summary['token_usage_complete']!=expected_complete:errors.append('token coverage differs from session audit')

# Independently recheck the candidate fingerprint from each immutable delivery archive.
manifests=json.loads((v/'source-manifests.json').read_text())
for m in manifests:
    root=r/m['source_path']
    entries=[{'path':str(p.relative_to(root)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(root.rglob('*')) if p.is_file()]
    digest='collector-sha256:'+hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if digest!=m['source_snapshot']:errors.append('archive fingerprint mismatch '+m['delivery_id'])
log=['Schema validation and collection consistency checks','messages='+str(len(j['messages'])),'deliveries='+str(len(j['deliveries'])),'stage_attempts='+str(len(attempts)),'platform_tasks='+str(len(tasks)),'requirement_checks='+str(len(req_pairs)),'usage_records='+str(len(usage_keys)),'evidence_references_checked='+str(evidence_count),'collector_evidence_under_verification='+str(collector_evidence_count),'run_evidence_under_original_archive='+str(run_evidence_count),'mixed_command_intervals_checked='+str(mixed_interval_count),'errors='+str(len(errors)),*errors]
(v/'validation.log').write_text('\n'.join(log)+'\n')
print('\n'.join(log))
raise SystemExit(1 if errors else 0)
