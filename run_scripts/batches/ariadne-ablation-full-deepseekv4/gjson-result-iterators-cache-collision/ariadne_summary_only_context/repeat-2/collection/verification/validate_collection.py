import pathlib,sys,json,re,datetime,collections,hashlib,shlex
V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
sys.path.insert(0,str(V/'schema-deps'))
import jsonschema
def unique_pairs(pairs):
    result={}
    for k,v in pairs:
        assert k not in result,('duplicate JSON key',k)
        result[k]=v
    return result
def invalid_constant(value):raise ValueError('Invalid JSON constant: '+value)
c=json.loads((V/'candidate.json').read_text(),object_pairs_hook=unique_pairs,parse_constant=invalid_constant)
s=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(c)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
start,end=dt(c['run']['started_at']),dt(c['run']['ended_at'])
cache={};n_refs=0;n_json_locators=0
def resolve_json_locator(obj,locator):
    assert locator.startswith('$'),locator
    nodes=[obj]
    parts=re.findall(r'\.([^\.\[\]]+)|\[(\d+|\*)\]',locator[1:])
    assert '$'+''.join('.'+key if key else '['+index+']' for key,index in parts)==locator,locator
    for key,index in parts:
        next_nodes=[]
        for node in nodes:
            if key:
                assert isinstance(node,dict) and key in node,locator
                next_nodes.append(node[key])
            elif index=='*':
                assert isinstance(node,list) and node,locator
                next_nodes.extend(node)
            else:
                assert isinstance(node,list) and int(index)<len(node),locator
                next_nodes.append(node[int(index)])
        nodes=next_nodes
    return nodes
def check_evidence(e):
    global n_refs,n_json_locators
    p=B/e['path'];assert p.is_file(),e
    assert e['locator'],e
    if e['path'] not in cache:cache[e['path']]=p.read_text().splitlines()
    for lo,hi in re.findall(r'L(\d+)(?:-L?(\d+))?',e['locator']):
        hi=hi or lo
        assert 1<=int(lo)<=int(hi)<=len(cache[e['path']]),(e,len(cache[e['path']]))
    assert e['path']!='collection/tool-events.json'
    if e['origin']=='run':assert e['path'].startswith('evidences/') or e['path']=='result.json',e
    else:assert p.resolve().is_relative_to(V.resolve()),('collector evidence outside verification',e)
    json_paths=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[(?:\d+|\*)\])*',e['locator'])
    if json_paths:
        if p.suffix=='.jsonl':
            selected=[int(n) for n in re.findall(r'L(\d+)(?![\d-])',e['locator'])]
            assert selected,('JSONL field must bind an actual line',e)
            documents=[json.loads(cache[e['path']][n-1]) for n in selected]
        else:documents=[json.loads('\n'.join(cache[e['path']]))]
        for locator in json_paths:
            valid=False
            for document in documents:
                try:resolve_json_locator(document,locator);valid=True;break
                except AssertionError:pass
            assert valid,('unresolved JSON locator',e,locator)
            n_json_locators+=1
    n_refs+=1
def walk(o):
    if isinstance(o,dict):
        if set(o)=={'path','locator','origin','note'}:check_evidence(o)
        else:
            for x in o.values():walk(x)
    elif isinstance(o,list):
        for x in o:walk(x)
walk(c)
attempt_ids=[a['attempt_id'] for a in c['stage_attempts']]
assert len(attempt_ids)==len(set(attempt_ids))
task_ids=[a['task_id'] for a in c['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))
by_id={a['attempt_id']:a for a in c['stage_attempts']}
tool_records=json.loads((B/'collection/tool-events.json').read_text())['records']
tools_by_ref={(r['session_id'],r['turn_id'],r['call_id']):r for r in tool_records}
def find_tool(ref):
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in tools_by_ref,('unresolved tool reference',ref)
    return tools_by_ref[key]
def primary_local_actions(command):
    # Ignore echo text and shell support commands. Build plus vet is one local
    # compilation validation action; formatting and coverage reports support UT.
    tokens=list(shlex.shlex(command,posix=True,punctuation_chars=';&|'))
    actions=set()
    for i,token in enumerate(tokens):
        if token=='go' and i+1<len(tokens):
            prefix=tokens[:i]
            boundary=max([j for j,t in enumerate(prefix) if set(t)<=set(';&|') and t]+[-1])
            prior=tokens[boundary+1:i]
            if prior and not all('=' in t for t in prior):continue
            if tokens[i+1] in ['build','vet']:actions.add('compile')
            elif tokens[i+1]=='test':actions.add('unit_test')
    return actions
scope_audit=[]
for a in c['stage_attempts']:
    times=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(start<=t<=end for t in times),a['attempt_id']
    assert times==sorted(times),(a['attempt_id'],times)
    ref=a['parameters'].get('tool_event_ref')
    if not ref:continue
    tool=find_tool(ref)
    if a['task_id']:continue  # Platform facts use task responses, not CLI intervals.
    scope=ref['scope']
    if scope=='action_sequence':
        action_refs=a['parameters']['action_refs'];first=find_tool(action_refs[0]);last=find_tool(action_refs[-1])
        assert a['submitted_at']==first['submitted_at']
        assert a['started_at']==first['started_at']
        assert a['finished_at']==last['finished_at']
        assert a['result_observed_at']==last['result_observed_at']
        for action_ref in action_refs:find_tool(action_ref)
    else:
        assert a['parameters']['command']==tool['command']
        actions=primary_local_actions(tool['command'])
        is_container=len(actions)>1 or a['stage']=='environment.compile_probe'
        expected='command_container' if is_container else 'stage_command'
        assert scope==expected,('incorrect local command scope',a['attempt_id'],actions,scope,expected)
        assert a['submitted_at']==tool['submitted_at']
        assert a['result_observed_at']==tool['result_observed_at']
        if scope=='command_container':
            assert a['started_at'] is None and a['finished_at'] is None
            assert a['parameters']['command_interval']=={k:tool[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        else:
            assert a['started_at']==tool['started_at'] and a['finished_at']==tool['finished_at']
            for k,msfield in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                source=tool['evidence'][k][0];path=source['path']
                if path not in cache:cache[path]=(B/path).read_text().splitlines()
                payload=json.loads(cache[path][source['line']-1])['payload']
                assert payload['type']=='item_completed' and payload['item']['type']=='CommandExecution'
                assert payload['item']['id']==ref['call_id']
                assert payload['thread_id']==ref['session_id'] and payload['turn_id']==ref['turn_id']
                actual=datetime.datetime.fromtimestamp(payload[msfield]/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
                assert actual==a[k]
    scope_audit.append({'attempt_id':a['attempt_id'],'scope':scope,'call_id':ref['call_id']})
for d in c['deliveries']:
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    assert set(x['attempt_id'] for x in d['stage_refs'])==set(attempt_ids)
    assert all(x['attempt_id'] in by_id for x in d['stage_refs'])
    assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])<=end
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
for trace in c['ab_cd_wait_traces']:
    a=by_id[trace['attempt_id']]
    assert trace['task_id']==a['task_id'] and trace['stage']==a['stage']
    assert len(trace['waits'])==len(set(w['wait_id'] for w in trace['waits']))
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
case=json.loads((B/'case_snapshot/case.json').read_text())
rules=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
entry=json.loads((B/'collection/collect-input.json').read_text())
archived=json.loads((B/'evidences/collect-input.json').read_text())
assert c['run']==entry['run']==archived['run']
assert pathlib.Path(entry['output_file']).resolve()==(V/'candidate.json').resolve()
assert entry['delivery_snapshots']==archived['delivery_snapshots']
recorded_messages={m['message_order']:m for m in json.loads((B/'evidences/messages.json').read_text())}
for m in c['messages']:
    for k in ['sent_at','received_at','responded_at']:
        assert m[k]==recorded_messages.get(m['message_order'],{}).get(k)
assert {m['message_order'] for m in c['messages']}=={m['order'] for m in case['messages']}
assert {x['delivery_id'] for x in c['deliveries']}=={d['delivery_id'] for d in rules['deliveries']}
assert {(x['delivery_id'],x['requirement_id']) for x in c['requirement_checks']}=={(d['delivery_id'],r) for d in rules['deliveries'] for r in d['requirement_ids']}
assert {x['attempt_id'] for x in c['summary']['stage_attempt_elapsed_seconds']}==set(attempt_ids)
assert len(c['model_usage'])==len({(u['session_id'],u['call_id']) for u in c['model_usage']})
assert c['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage'])
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
expected_summary={
    'wall_time_seconds':elapsed(c['run']['started_at'],c['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in c['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in c['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in c['stage_attempts']],
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage'])}
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else end) for a in c['stage_attempts'] if a['task_id'])
merged=[]
for begin,finish in intervals:
    if merged and begin<=merged[-1][1]:merged[-1]=(merged[-1][0],max(finish,merged[-1][1]))
    else:merged.append((begin,finish))
expected_summary['platform_wait_seconds']=round(sum((finish-begin).total_seconds() for begin,finish in merged),9)
for k,v in expected_summary.items():assert c['summary'][k]==v,('summary mismatch',k,c['summary'][k],v)
for check in c['requirement_checks']:
    d=next(d for d in c['deliveries'] if d['delivery_id']==check['delivery_id'])
    assert check['source_snapshot']==d['source_snapshot']
usage_audit=json.loads((V/'usage-audit.json').read_text())
assert len({u['session_id'] for u in c['model_usage']})==len(usage_audit['sessions'])
assert c['summary']['total_tokens']==usage_audit['deduplicated_per_call_total']
assert c['summary']['token_usage_complete'] is True
for session in usage_audit['sessions']:
    calls=[u for u in c['model_usage'] if u['session_id']==session['session_id']]
    assert len(calls)==session['calls']
    for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:
        assert sum(u[k] for u in calls)==session['last_cumulative'][k]
summary={
    'schema_validation':'passed','reference_checks':'passed','time_checks':'passed',
    'collector_evidence_boundary_checks':'passed','json_locator_checks':'passed','summary_recalculation':'passed',
    'local_command_scope_and_timing_checks':'passed','local_attempt_scopes_checked':len(scope_audit),
    'verified_json_field_locators':n_json_locators,
    'evidence_reference_count':n_refs,'messages':len(c['messages']),'deliveries':len(c['deliveries']),
    'requirement_checks':len(c['requirement_checks']),'stage_attempts':len(attempt_ids),
    'platform_tasks':len(task_ids),'stage_statuses':dict(collections.Counter(a['status'] for a in c['stage_attempts'])),
    'ab_cd_wait_events':sum(len(t['waits']) for t in c['ab_cd_wait_traces']),
    'model_usage_calls':len(c['model_usage']),'total_tokens':c['summary']['total_tokens'],
    'command_execution_time_fields_verified':json.loads((V/'command-time-audit.json').read_text())['checked_time_fields'],
    'candidate_sha256':hashlib.sha256((V/'candidate.json').read_bytes()).hexdigest()
}
(V/'scope-validation.json').write_text(json.dumps(scope_audit,ensure_ascii=False,indent=2)+'\n')
(V/'validation.log').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False,indent=2))
