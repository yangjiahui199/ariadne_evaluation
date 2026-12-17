import pathlib,json,re,sys,datetime,collections,hashlib
V=pathlib.Path(__file__).resolve().parent;R=V.parent.parent
sys.path.insert(0,str(V/'validator-deps'))
import jsonschema
x=json.loads((V/'candidate.json').read_text());schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[str(e) for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(x)]
evidence_count=0
def resolve(doc,loc):
    cur=doc
    for name,idx in re.findall(r'\.([\w]+)|\[(\d+)\]',loc):
        cur=cur[name] if name else cur[int(idx)]
    return cur
def walk(z):
    global evidence_count
    if isinstance(z,dict):
        if all(k in z for k in ['path','locator','origin','note']):
            evidence_count+=1;p=pathlib.Path(z['path']);p=p if p.is_absolute() else R/p
            if not p.is_file():errors.append('Missing evidence '+str(p));return
            if z['origin']=='collector' and not p.resolve().is_relative_to(V.resolve()):
                errors.append('Independent evidence outside verification '+str(p))
            if z['origin']=='run' and not (p.resolve().is_relative_to((R/'evidences').resolve()) or p.resolve()==(R/'result.json').resolve()):
                errors.append('Non-runtime evidence marked as runtime '+str(p))
            loc=z['locator']
            if not loc:errors.append('Empty locator '+str(p));return
            if loc.startswith('L'):
                match=re.match(r'L(\d+)(?:-L?(\d+))?',loc);lines=p.read_text().splitlines()
                if not match or not 1<=int(match[1])<=len(lines) or (match[2] and not int(match[1])<=int(match[2])<=len(lines)):errors.append('Invalid line locator '+str(z))
            elif loc.startswith('$'):
                doc=json.loads(p.read_text())
                for l in loc.split(';'):
                    try:resolve(doc,l.strip())
                    except (KeyError,IndexError,TypeError) as e:errors.append('Invalid JSON locator '+str(z)+' '+str(e))
            else:errors.append('Unrecognized locator '+str(z))
            if z['origin']=='run' and z['path']=='collection/tool-events.json':errors.append('Index used as runtime evidence')
        for q in z.values():walk(q)
    elif isinstance(z,list):
        for q in z:walk(q)
walk(x)
attempts={a['attempt_id']:a for a in x['stage_attempts']}
if len(attempts)!=len(x['stage_attempts']):errors.append('Duplicate attempt IDs')
task_ids=[a['task_id'] for a in attempts.values() if a['task_id']]
if len(task_ids)!=len(set(task_ids)):errors.append('Duplicate platform tasks')
for d in x['deliveries']:
    for a in d['stage_refs']:
        if a['attempt_id'] not in attempts:errors.append('Invalid stage ref')
for t in x['ab_cd_wait_traces']:
    if attempts[t['attempt_id']]['task_id']!=t['task_id']:errors.append('Wait task association mismatch')
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None and w['lower_bound_seconds']>w['upper_bound_seconds']:errors.append('Wait bounds inconsistent')
def time(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
end=time(x['run']['ended_at'])
for a in attempts.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k] and time(a[k])>end:errors.append('Post-run stage timestamp '+a['attempt_id']+' '+k)
    times=[time(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    if times!=sorted(times):errors.append('Stage times out of sequence '+a['attempt_id'])
if {a['attempt_id'] for a in x['summary']['stage_attempt_elapsed_seconds']}!=set(attempts):errors.append('Summary lacks attempts')
if {m['message_order'] for m in x['summary']['message_response_seconds']}!={m['message_order'] for m in x['messages']}:errors.append('Summary lacks messages')
if {d['delivery_id'] for d in x['summary']['delivery_elapsed_seconds']}!={d['delivery_id'] for d in x['deliveries']}:errors.append('Summary lacks deliveries')

# Cross-check navigation timestamps against original CommandExecution payloads.
idx=json.loads((R/'collection/tool-events.json').read_text())['records'];raw_time_checks=0;raw_conflicts=[];raw_lines={}
for rec in idx:
    for k,mskey in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for e in rec['evidence'].get(k,[]):
            if e['path'] not in raw_lines:raw_lines[e['path']]=(R/e['path']).read_text().splitlines()
            raw=json.loads(raw_lines[e['path']][e['line']-1]);item=raw.get('payload',{}).get('item',{})
            if item.get('type')!='CommandExecution':continue
            ms=raw.get('payload',{}).get(mskey)
            if ms is None:continue
            actual=datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc);raw_time_checks+=1
            if time(rec[k])!=actual:raw_conflicts.append({'call_id':rec['call_id'],'key':k,'index':rec[k],'raw_ms':ms})
used_calls=set()
def tool_refs(z):
    if isinstance(z,dict):
        if 'call_id' in z and 'scope' in z:used_calls.add(z['call_id'])
        for q in z.values():tool_refs(q)
    elif isinstance(z,list):
        for q in z:tool_refs(q)
tool_refs(x)
used_conflicts=[c for c in raw_conflicts if c['call_id'] in used_calls]
if used_conflicts:errors.append('Referenced command timestamp conflict '+str(used_conflicts))
entry=json.loads((R/'collection/collect-input.json').read_text())
if x['run']!=entry['run']:errors.append('Run identity/status mismatch')
if pathlib.Path(entry['output_file']).resolve()!=(V/'candidate.json').resolve():errors.append('Wrong output path')
scoring=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
if set((q['delivery_id'],q['requirement_id']) for q in x['requirement_checks'])!=set((d['delivery_id'],q) for d in scoring['deliveries'] for q in d['requirement_ids']):errors.append('Requirement checks omitted')
cmds=[json.loads(l) for l in (R/'evidences/commands.jsonl').read_text().splitlines()]
actual=[c for c in cmds if c.get('argv') and c['argv'][:2] in [['ariadne','start'],['ariadne','submit']]]
if len(actual)!=2 or any('--no-objective-runtime' not in c['argv'] for c in actual):errors.append('Ablation command mismatch')
cli=[json.loads(l) for l in (R/'evidences/cli-invocations.jsonl').read_text().splitlines()]
if len(cli)!=len(actual) or any(not c['accepted'] or not c['response_verified'] or '--no-objective-runtime' not in c['cli_options'] for c in cli):errors.append('CLI acceptance mismatch')
if x['completion_interceptions']['coverage']!='not_applicable' or x['completion_interceptions']['events']:errors.append('Completion ablation mismatch')
original_messages=json.loads((R/'evidences/messages.json').read_text())
planned=json.loads((R/'case_snapshot/case.json').read_text())['messages']
if len(x['messages'])!=len(planned):errors.append('Planned message count mismatch')
for m in x['messages']:
    original=next(z for z in original_messages if z['message_order']==m['message_order'])
    if any(m[k]!=original[k] for k in ['sent_at','received_at','responded_at']):errors.append('Original message timestamp mismatch')
if len(x['deliveries'])!=len(scoring['deliveries']):errors.append('Delivery count mismatch')
if len(x['requirement_checks'])!=sum(len(d['requirement_ids']) for d in scoring['deliveries']):errors.append('Requirement count mismatch')
for d in x['deliveries']:
    declared=next(z for z in scoring['deliveries'] if z['delivery_id']==d['delivery_id'])
    if declared['window_start']['event']=='run_start' and d['window_opened_at']!=entry['run']['started_at']:errors.append('Delivery window mismatch')
    if declared['deadline']['event']=='run_end' and d['cutoff_at']!=entry['run']['ended_at']:errors.append('Delivery cutoff mismatch')
    archived=next(z for z in entry['delivery_snapshots'] if z['delivery_id']==d['delivery_id'])
    if d['snapshot_at']!=archived['snapshot_at']:errors.append('Snapshot time mismatch')
source=json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())
candidate=R/entry['delivery_snapshots'][0]['path']
for e in source['raw']['review']['manifest']:
    if not (candidate/e['path']).is_file() or hashlib.sha256((candidate/e['path']).read_bytes()).hexdigest()!=e['sha256']:errors.append('Snapshot manifest mismatch '+e['path'])
for q in x['requirement_checks']:
    delivery=next(z for z in x['deliveries'] if z['delivery_id']==q['delivery_id'])
    if q['source_snapshot']!=delivery['source_snapshot']:errors.append('Requirement snapshot mismatch')
index_calls={(z['session_id'],z['turn_id'],z['call_id']):z for z in idx}
def verify_tool_ref(z):
    if isinstance(z,dict):
        if all(k in z for k in ['session_id','turn_id','call_id','scope']) and (z['session_id'],z['turn_id'],z['call_id']) not in index_calls:errors.append('Tool call association mismatch '+str(z))
        for q in z.values():verify_tool_ref(q)
    elif isinstance(z,list):
        for q in z:verify_tool_ref(q)
verify_tool_ref(x)
def seconds(a,b):return round((time(b)-time(a)).total_seconds(),6) if a and b and time(b)>=time(a) else None
expected_wall=seconds(x['run']['started_at'],x['run']['ended_at'])
expected_message=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in x['messages']]
expected_delivery=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in x['deliveries']]
expected_stage=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in x['stage_attempts']]
intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
expected_platform=round(sum((b-a).total_seconds() for a,b in merged),6)
expected_tokens=sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
for key,value in [('wall_time_seconds',expected_wall),('message_response_seconds',expected_message),('delivery_elapsed_seconds',expected_delivery),('stage_attempt_elapsed_seconds',expected_stage),('platform_wait_seconds',expected_platform),('total_tokens',expected_tokens)]:
    if x['summary'][key]!=value:errors.append('Recomputed summary mismatch '+key)
if len({(u['session_id'],u['call_id']) for u in x['model_usage']})!=len(x['model_usage']):errors.append('Duplicate token usage')
report={'schema_valid':not errors,'evidence_reference_count':evidence_count,'raw_command_timestamp_checks':raw_time_checks,'raw_timestamp_conflicts':raw_conflicts,'referenced_command_timestamp_conflicts':used_conflicts,'message_count':len(x['messages']),'delivery_count':len(x['deliveries']),'requirement_check_count':len(x['requirement_checks']),'stage_attempt_count':len(attempts),'platform_task_count':len(task_ids),'errors':errors}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False));sys.exit(bool(errors))
