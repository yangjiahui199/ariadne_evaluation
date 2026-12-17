import json, pathlib, re, datetime, shlex
import jsonschema
from decimal import Decimal
from collect_lib import RS, times as raw_times, output as raw_output, objs as raw_objects

V=pathlib.Path(__file__).resolve().parent
inp=json.load(open(V.parent/'collect-input.json')); B=pathlib.Path(inp['run_dir']); S=pathlib.Path(inp['case_root'])
c=json.load(open(inp['output_file'])); schema=json.load(open(S/'evaluation/collected.schema.json'))
errors=[]
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(c): errors.append('schema '+str(list(e.path))+': '+e.message)
sc=json.load(open(S/'evaluation/scoring.json'))
assert [m['message_order'] for m in c['messages']]==sc['sequential_message_orders']
assert {d['delivery_id'] for d in c['deliveries']}=={d['delivery_id'] for d in sc['deliveries']}
assert {(q['delivery_id'],q['requirement_id']) for q in c['requirement_checks']}=={(d['delivery_id'],r) for d in sc['deliveries'] for r in d['requirement_ids']}
attempts={a['attempt_id']:a for a in c['stage_attempts']}; assert len(attempts)==len(c['stage_attempts'])
tasks=[a['task_id'] for a in c['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
for d in c['deliveries']:
    for r in d['stage_refs']:
        assert r['attempt_id'] in attempts
        if r['use']=='current':assert attempts[r['attempt_id']]['delivery_id']==d['delivery_id']
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for w in c['ab_cd_wait_traces']:
    assert attempts[w['attempt_id']]['task_id']==w['task_id']
    assert attempts[w['attempt_id']]['stage']==w['stage']
    for x in w['waits']:
        if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
evidence_count=0
line_counts={}
file_lines={}
json_files={}
checked_locators=set()
def resolve_json_path(value,expression):
    assert expression.startswith('$'),expression
    rest=expression[1:]
    while rest:
        m=re.match(r'^\.([A-Za-z_][A-Za-z_0-9]*)',rest)
        if m:value=value[m[1]];rest=rest[m.end():];continue
        m=re.match(r'^\[(\d+)\]',rest)
        if m:value=value[int(m[1])];rest=rest[m.end():];continue
        m=re.match(r'^\[("(?:[^"\\]|\\.)*")\]',rest)
        if m:value=value[json.loads(m[1])];rest=rest[m.end():];continue
        m=re.match(r'^\[\?\(@\.([A-Za-z_][A-Za-z_0-9]*)==(\d+)\)\]',rest)
        if m:
            value=[v for v in value if v.get(m[1])==int(m[2])]
            assert value,'empty selector: '+expression
            rest=rest[m.end():];continue
        raise ValueError('unrecognized JSON path '+expression)
    return value
def walk(x):
    global evidence_count
    if isinstance(x,dict):
        if set(['path','locator','origin','note'])<=set(x):
            evidence_count+=1;p=pathlib.Path(x['path']);p=p if p.is_absolute() else B/p
            if not p.is_file():errors.append('not a file: '+x['path'])
            if not x['locator']:errors.append('missing locator: '+x['path'])
            if x['path']=='collection/tool-events.json':errors.append('navigation index used as evidence')
            if p.is_file() and x['locator']:
                if p not in line_counts:
                    file_lines[p]=p.read_text().splitlines()
                    line_counts[p]=len(file_lines[p])
                n=line_counts[p]
                for lo,hi in re.findall(r'\bL(\d+)(?:-L?(\d+))?',x['locator']):
                    if not(1<=int(lo)<=int(hi or lo)<=n):errors.append('bad line range: '+str(x))
                key=(p,x['locator'])
                if key not in checked_locators:
                    checked_locators.add(key)
                    expressions=[part.strip() for part in x['locator'].split(';') if part.strip().startswith('$')]
                    if expressions:
                        try:
                            if p.suffix=='.jsonl':
                                match=re.search(r'\bL(\d+)\b',x['locator']);assert match,'JSONL JSON path lacks line'
                                value=json.loads(file_lines[p][int(match[1])-1])
                            else:
                                if p not in json_files:json_files[p]=json.loads('\n'.join(file_lines[p]))
                                value=json_files[p]
                            for expression in expressions:resolve_json_path(value,expression)
                        except (KeyError,IndexError,ValueError,AssertionError,TypeError) as e:errors.append('invalid JSON locator '+str(p)+' '+x['locator']+': '+str(e))
        for y in x.values():walk(y)
    elif isinstance(x,list):
        for y in x:walk(y)
walk(c)
def parse(t):
    if t is None:return None
    m=re.fullmatch(r'(.*?)(?:\.(\d+))?Z',t);assert m,t
    whole=datetime.datetime.fromisoformat(m[1]).replace(tzinfo=datetime.timezone.utc)
    return Decimal(int(whole.timestamp()))+Decimal('0.'+(m[2] or '0'))
def duration(start,end):return float(parse(end)-parse(start)) if start and end and parse(end)>=parse(start) else None
def same_number(actual,expected,field):
    if actual is None or expected is None:
        if actual is not expected:errors.append('incorrect '+field+': '+str(actual)+' expected '+str(expected))
    elif abs(Decimal(str(actual))-Decimal(str(expected)))>Decimal('0.000000001'):
        errors.append('incorrect '+field+': '+str(actual)+' expected '+str(expected))
assert len(c['summary']['message_response_seconds'])==len(c['messages'])
assert len(c['summary']['delivery_elapsed_seconds'])==len(c['deliveries'])
assert len(c['summary']['stage_attempt_elapsed_seconds'])==len(c['stage_attempts'])
for a in c['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k] and parse(a[k])>parse(c['run']['ended_at']):errors.append('stage after run cutoff '+a['attempt_id']+' '+k)
    if a['started_at'] and a['finished_at'] and parse(a['finished_at'])<parse(a['started_at']):errors.append('negative stage interval '+a['attempt_id'])
same_number(c['summary']['wall_time_seconds'],duration(c['run']['started_at'],c['run']['ended_at']),'summary.wall_time_seconds')
for field,objects,key,start,end in [('message_response_seconds',c['messages'],'message_order','sent_at','responded_at'),('delivery_elapsed_seconds',c['deliveries'],'delivery_id','started_at','finished_at'),('stage_attempt_elapsed_seconds',c['stage_attempts'],'attempt_id','started_at','finished_at')]:
    values={x[key]:x['seconds'] for x in c['summary'][field]}
    assert len(values)==len(objects) and set(values)=={x[key] for x in objects}
    for x in objects:same_number(values[x[key]],duration(x[start],x[end]),'summary.'+field+' '+str(x[key]))
platform_intervals=[]
for a in c['stage_attempts']:
    if a['task_id']:
        if a['submitted_at'] is None:platform_intervals=None;break
        lo=parse(a['submitted_at']);hi=min(parse(a['finished_at'] or c['run']['ended_at']),parse(c['run']['ended_at']))
        assert lo<=hi
        platform_intervals.append((lo,hi))
union=[]
if platform_intervals is not None:
    for lo,hi in sorted(platform_intervals):
        if union and lo<=union[-1][1]:union[-1][1]=max(hi,union[-1][1])
        else:union.append([lo,hi])
    expected_wait=float(sum((hi-lo for lo,hi in union),Decimal(0)))
else:expected_wait=None
same_number(c['summary']['platform_wait_seconds'],expected_wait,'summary.platform_wait_seconds')
usage_ids=[(u['session_id'],u['call_id']) for u in c['model_usage']];assert len(usage_ids)==len(set(usage_ids))
expected_tokens=sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage']) if c['model_usage'] else None
assert c['summary']['total_tokens']==expected_tokens
usage_check=json.load(open(V/'usage-verification.json'));assert c['summary']['token_usage_complete']==usage_check['complete']
by_delivery={d['delivery_id']:d for d in c['deliveries']}
for q in c['requirement_checks']:assert q['source_snapshot']==by_delivery[q['delivery_id']]['source_snapshot']
assert by_delivery['candidate-audit']['source_snapshot']==by_delivery['final-release']['source_snapshot']
assert c['run']==inp['run']
assert c['completion_interceptions']['coverage']=='not_applicable' and not c['completion_interceptions']['events']
for d in c['deliveries']:
    spec=next(x for x in sc['deliveries'] if x['delivery_id']==d['delivery_id']);mo=spec['message_orders'][0];message=next(x for x in c['messages'] if x['message_order']==mo)
    assert d['window_opened_at']==message['received_at']
    assert d['cutoff_at']==(message['turn_ended_at'] if spec['deadline']['event']=='message_turn_ended' else c['run']['ended_at'])
    for a in c['stage_attempts']:
        for aid in a['parameters'].get('observed_prior_attempt_ids',[]):assert aid in attempts
tool_records={(r['session_id'],r['turn_id'],r['call_id']):r for r in RS}
def referenced_tool(reference):
    key=tuple(reference[k] for k in ['session_id','turn_id','call_id'])
    assert key in tool_records,('unmatched tool reference',reference)
    return tool_records[key]
local_command_count=0
container_count=0
for a in c['stage_attempts']:
    reference=a['parameters'].get('tool_event_ref')
    if reference:
        r=referenced_tool(reference);t=raw_times(r)
        assert a['submitted_at']==t['submitted_at']
        if reference['scope']=='action_sequence':
            actions=a['parameters']['action_refs'];assert actions
            for action in actions:
                rt=raw_times(referenced_tool(action))
                for field in ['submitted_at','started_at','finished_at','result_observed_at']:assert action[field]==rt[field]
            assert a['started_at']==actions[0]['started_at']
            assert a['finished_at']==actions[-1]['finished_at']
            assert a['result_observed_at']==actions[-1]['result_observed_at']
        else:
            local_command_count+=1
            assert a['result_observed_at']==t['result_observed_at']
            command=r['command']
            lexer=shlex.shlex(command,posix=True,punctuation_chars=';&|{}<>');lexer.whitespace_split=True
            words=list(lexer)
            invocation_count=sum(words[i:i+2]==['go','test'] for i in range(len(words)-1))
            extra_actions=set(words)&{'mkdir','cat','tail','python','python3','gofmt','git','dev_sim','sleep'}
            simple='\n' not in command and invocation_count==1 and not extra_actions
            if not simple:
                container_count+=1
                assert reference['scope']=='command_container',(a['attempt_id'],'complex command scope')
                assert a['started_at'] is None and a['finished_at'] is None,(a['attempt_id'],'complex command cannot supply exact stage timing')
                interval=a['parameters']['command_interval']
                assert interval['started_at']==t['started_at'] and interval['finished_at']==t['finished_at']
            else:
                assert reference['scope']=='stage_command'
                assert a['started_at']==t['started_at'] and a['finished_at']==t['finished_at']
            assert reference['scope']==r['scope_hint'],(a['attempt_id'],'independently reviewed command scope differs from navigation hint')
    if a['task_id']:
        cr=referenced_tool(a['parameters']['create_tool_event_ref']);assert a['submitted_at']==raw_times(cr)['submitted_at']
        created=[x for x in raw_objects(raw_output(cr)) if x.get('id')==a['task_id'] and 'created_at' in x]
        assert created
        assert a['parameters']['platform_created_at']==created[0]['created_at']
        fr=referenced_tool(a['parameters']['first_terminal_observation_tool_ref'])
        terminal=[x for x in raw_objects(raw_output(fr)) if x.get('id')==a['task_id'] and x.get('finished_at')]
        assert terminal
        assert a['started_at']==terminal[0]['started_at'] and a['finished_at']==terminal[0]['finished_at']
        assert a['result_observed_at']==raw_times(fr)['result_observed_at']
        for observation in a['parameters']['observation_calls']:
            rr=referenced_tool(observation);assert observation['observed_at']==raw_times(rr)['result_observed_at']
    build=a['parameters'].get('local_build')
    if build:
        br=referenced_tool(build['tool_event_ref']);bt=raw_times(br)
        assert build['tool_event_ref']['scope']=='command_container'
        assert build['started_at'] is None and build['finished_at'] is None
        assert build['submitted_at']==bt['submitted_at'] and build['result_observed_at']==bt['result_observed_at']
        assert build['command_interval']['started_at']==bt['started_at'] and build['command_interval']['finished_at']==bt['finished_at']
report=dict(schema_valid=not errors,errors=errors,message_count=len(c['messages']),delivery_count=len(c['deliveries']),stage_attempt_count=len(c['stage_attempts']),unique_platform_task_count=len(tasks),requirement_check_count=len(c['requirement_checks']),model_usage_record_count=len(c['model_usage']),evidence_reference_count=evidence_count,platform_wait_seconds_recomputed=expected_wait,checks=['schema including all fields and date-time formats','all planned messages/deliveries/requirements retained','attempt/task/reference uniqueness','original evidence files, actual line bounds and JSON field selectors','external Ariadne execution evidence on every delivery','run/message/delivery cutoff and interval consistency','all summary values independently recomputed at nanosecond precision','model usage deduplication, token total and coverage','requirement snapshot binding and T8/T9 identity','completion ablation coverage and empty events'],completion_marker_written=False)
report['checks']+=['all local command scopes and exact-versus-container timing','action sequence times matched to raw internal events','platform create/terminal/observation times matched to raw responses','local build wrapper retains only its command interval']
report['local_test_command_count']=local_command_count
report['complex_local_test_command_count']=container_count
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
assert not errors
