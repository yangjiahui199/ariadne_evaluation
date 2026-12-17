import json, pathlib, re, hashlib, datetime, math
import jsonschema

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
I=json.loads((V.parent/'collect-input.json').read_text())
D=json.loads(pathlib.Path(I['output_file']).read_text())
S=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
index=json.loads(pathlib.Path(I['tool_events_file']).read_text())
log=[]
def check(condition,description):
    assert condition,description
    log.append(description)

jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(D)
check(True,'All output fields satisfy the exact case JSON Schema and UTC date-time formats.')
check(D['run']==I['run'],'Run identity, status, and all run times equal the runner input.')
extract=json.loads((V/'runner-input-evidence.json').read_text())
check(extract['run']==I['run'] and extract['delivery_snapshots']==I['delivery_snapshots'] and extract['source_input_sha256']==hashlib.sha256((V.parent/'collect-input.json').read_bytes()).hexdigest(),'Verification input extraction preserves exact fields and the source fingerprint.')

def time(x):return datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def delta(a,b):return round((time(b)-time(a)).total_seconds(),6) if a and b else None
start,end=time(D['run']['started_at']),time(D['run']['ended_at'])
actual_messages=json.loads(pathlib.Path(I['messages_file']).read_text())
check({m['message_order'] for m in D['messages']}=={m['message_order'] for m in actual_messages},'All runner message records are retained.')
for m in D['messages']:
    original=next(x for x in actual_messages if x['message_order']==m['message_order'])
    for field in ['sent_at','received_at','responded_at']:assert m[field]==original[field],(m['message_order'],field)
check(True,'Every message time equals its original runner record.')

attempts={a['attempt_id']:a for a in D['stage_attempts']}
check(len(attempts)==len(D['stage_attempts']),'Attempt IDs are unique.')
task_ids=[a['task_id'] for a in attempts.values() if a['task_id']]
check(len(task_ids)==len(set(task_ids)),'Each actual platform task has one attempt, including all polls.')
check({d['delivery_id'] for d in D['deliveries']}=={d['delivery_id'] for d in S['deliveries']},'All declared deliveries are retained.')
check({(c['delivery_id'],c['requirement_id']) for c in D['requirement_checks']}=={(d['delivery_id'],r) for d in S['deliveries'] for r in d['requirement_ids']},'Every declared delivery and applicable acceptance item has one requirement check.')
check(len(D['requirement_checks'])==sum(len(d['requirement_ids']) for d in S['deliveries']),'Requirement checks have no duplicate items.')
for delivery in D['deliveries']:
    declared=next(x for x in S['deliveries'] if x['delivery_id']==delivery['delivery_id'])
    assert declared['window_start']['event']=='run_start' and declared['deadline']['event']=='run_end'
    assert delivery['window_opened_at']==D['run']['started_at'] and delivery['cutoff_at']==D['run']['ended_at']
    assert delivery['snapshot_at']==next(x for x in I['delivery_snapshots'] if x['delivery_id']==delivery['delivery_id'])['snapshot_at']
    used=[s['attempt_id'] for s in delivery['stage_refs']]
    assert len(used)==len(set(used)) and all(a in attempts for a in used)
    assert set(declared['required_stages'])<={attempts[a]['stage'] for a in used}
    assert any(e['origin']=='collector' and (R/e['path']).resolve()==pathlib.Path(I['ariadne_execution_file']).resolve() for e in delivery['evidence'])
    assert time(delivery['finished_at'])<=time(delivery['cutoff_at'])
    for c in D['requirement_checks']:
        if c['delivery_id']==delivery['delivery_id']:assert c['source_snapshot']==delivery['source_snapshot']
check(True,'Delivery windows, actual snapshot times, external execution evidence, required-stage references, and requirement snapshot bindings match.')

file_cache={}
def filetext(p):
    if p not in file_cache:file_cache[p]=p.read_text(errors='replace')
    return file_cache[p]
def jsonpath(doc,expression):
    assert expression.startswith('$'),expression
    tokens=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',expression[1:])
    reconstructed='$'+''.join('.'+key if key else '['+num+']' for key,num in tokens)
    assert reconstructed==expression,expression
    current=doc
    for key,num in tokens:current=current[key] if key else current[int(num)]
    return current
evidence_count=0
def walk(value):
    global evidence_count
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=value.keys():
            evidence_count+=1
            p=(R/value['path']).resolve();loc=value['locator']
            assert p.is_file(),p
            assert loc,('missing locator',p)
            assert p.is_relative_to(R),('outside this run',p)
            assert p!=pathlib.Path(I['tool_events_file']).resolve(),('navigation index used as evidence',p)
            if value['origin']=='collector':assert p.is_relative_to(V),('collector evidence outside verification',p)
            else:assert p.is_relative_to(R/'evidences') or p==R/'result.json',('unexpected runtime source',p)
            lines=filetext(p).splitlines()
            line_refs=[int(n) for n in re.findall(r'L(\d+)',loc)]
            assert all(1<=n<=len(lines) for n in line_refs),(p,loc,len(lines))
            expressions=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',loc)
            for expression in expressions:
                if p.suffix=='.jsonl':
                    assert line_refs,(p,loc)
                    assert any(_path_exists(json.loads(lines[n-1]),expression) for n in line_refs),(p,loc,expression)
                else:jsonpath(json.loads(filetext(p)),expression)
        for v in value.values():walk(v)
    elif isinstance(value,list):
        for v in value:walk(v)
def _path_exists(doc,expression):
    try:jsonpath(doc,expression);return True
    except (KeyError,IndexError,TypeError):return False
walk(D)
check(True,f'All {evidence_count} evidence references resolve to actual files, valid line numbers or JSON fields, and the correct run/collector boundary.')

lookup={(e['session_id'],e['turn_id'],e['call_id']):e for e in index['records']}
scope_review={
 'local-111-format-and-build':('stage_command','One auxiliary validation command; internal format failure and build success are distinct business_results with unknown component clocks.'),
 'local-112-unit-test':('stage_command','One complete unit-test validation command.'),
 'local-113-targeted-test':('stage_command','One targeted regression command; PASS output establishes success independently of tail exit status.'),
 'local-118-unit-test':('command_container','One command runs unit test, build, and functional regression as distinct stages.'),
 'local-118-build':('command_container','Build component of the three-stage command; no exact component clock.'),
 'local-118-functional-test':('command_container','Functional component of the three-stage command; no exact component clock.'),
 'local-172-fixture-test':('stage_command','One failed fixture unit-test command; internal exit 1 despite shell echo exit 0.'),
 'local-174-recovery-test':('stage_command','Cache setup plus one recovered unit-test command.'),
 'local-175-build':('command_container','Build and functional regression are distinct stages in one command.'),
 'local-175-functional-test':('command_container','Build and functional regression are distinct stages in one command.'),
 'local-176-coverage-test':('stage_command','One unit-test validation workflow with fixture hash and coverage report; component test clock remains unknown.'),
 'local-177-targeted-test':('stage_command','One iterator regression validation workflow with coverage inspection; component test clock remains unknown.'),
 'local-197-fixture-retry':('command_container','Repeated fixture failure, recovery, build, and functional regression in one command.'),
 'local-197-recovery-retry':('command_container','Recovery component of the mixed repeated validation command.'),
 'local-197-build':('command_container','Build component of the mixed repeated validation command.'),
 'local-197-functional-test':('command_container','Functional component of the mixed repeated validation command.'),
 'local-198-coverage-test':('stage_command','One complete unit-test coverage workflow; report extraction belongs to the same stage.'),
}
for attempt in attempts.values():
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if attempt[field]:assert start<=time(attempt[field])<=end,(attempt['attempt_id'],field)
    if attempt['started_at'] and attempt['finished_at']:assert time(attempt['started_at'])<=time(attempt['finished_at'])
    if attempt['finished_at'] and attempt['result_observed_at']:assert time(attempt['finished_at'])<=time(attempt['result_observed_at'])
    ref=attempt['parameters'].get('tool_event_ref') or attempt['parameters'].get('submission_tool_event_ref')
    if ref:
        original=lookup[(ref['session_id'],ref['turn_id'],ref['call_id'])]
        assert attempt['submitted_at']==original['submitted_at']
        if ref['scope']=='stage_command' and not attempt['task_id']:
            for field in ['started_at','finished_at','result_observed_at']:assert attempt[field]==original[field],(attempt['attempt_id'],field)
        if ref['scope']=='command_container':assert attempt['started_at'] is None and attempt['finished_at'] is None
        if attempt['attempt_id'] in scope_review:
            expected,reason=scope_review[attempt['attempt_id']]
            assert ref['scope']==expected,(attempt['attempt_id'],reason)
            assert original['scope_hint']==expected,(attempt['attempt_id'],'raw-command review conflicts with index navigation classification')
            if expected=='stage_command':
                assert attempt['parameters']['command_interval']['started_at']==attempt['started_at']
                assert attempt['parameters']['command_interval']['finished_at']==attempt['finished_at']
                for component in attempt['parameters'].get('business_results',[]):assert component['started_at'] is None and component['finished_at'] is None
                if component:=attempt['parameters'].get('test_component_interval'):assert component['started_at'] is None and component['finished_at'] is None
    terminal=attempt['parameters'].get('terminal_tool_event_ref')
    if terminal:
        original=lookup[(terminal['session_id'],terminal['turn_id'],terminal['call_id'])]
        assert attempt['result_observed_at']==original['result_observed_at']
check(True,'All attempt timestamps are in the run window; raw invocation/observation times match, and mixed commands preserve unknown component boundaries.')
check(set(scope_review)=={a['attempt_id'] for a in attempts.values() if not a['task_id'] and a['parameters'].get('tool_event_ref',{}).get('scope')!='action_sequence'},'Every local command scope was reviewed against the complete raw command; full-command and internal-component timing are distinguished.')

wait_ids=[]
for trace in D['ab_cd_wait_traces']:
    attempt=attempts[trace['attempt_id']]
    assert trace['task_id']==attempt['task_id'] and trace['stage']==attempt['stage']
    for wait in trace['waits']:
        wait_ids.append(wait['wait_id'])
        assert wait['started_at'] is None and wait['finished_at'] is None
        assert wait['lower_bound_seconds'] is None and wait['upper_bound_seconds'] is not None
check(len(wait_ids)==len(set(wait_ids)),'All wait records have unique actual calls and valid task/attempt links; only whole-command upper bounds are used.')

summary=D['summary']
assert summary['wall_time_seconds']==delta(D['run']['started_at'],D['run']['ended_at'])
assert summary['message_response_seconds']==[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in D['messages']]
assert summary['delivery_elapsed_seconds']==[dict(delivery_id=d['delivery_id'],seconds=delta(d['started_at'],d['finished_at'])) for d in D['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[dict(attempt_id=a['attempt_id'],seconds=delta(a['started_at'],a['finished_at'])) for a in D['stage_attempts']]
spans=sorted((time(a['submitted_at']),time(a['finished_at'] or D['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged=[]
for a,b in spans:
    if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
    else:merged.append([a,b])
assert math.isclose(summary['platform_wait_seconds'],sum((b-a).total_seconds() for a,b in merged),abs_tol=1e-6)
assert summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in D['model_usage'])
assert len({(u['session_id'],u['call_id']) for u in D['model_usage']})==len(D['model_usage'])
check(True,'All message, delivery, attempt, platform interval-union, and deduplicated token summaries recompute exactly.')

scope=json.loads((V/'scope-verification.json').read_text())
archive=R/I['delivery_snapshots'][0]['path']
actual_hashes={str(p.relative_to(archive)):hashlib.sha256(p.read_bytes()).hexdigest() for p in archive.rglob('*') if p.is_file()}
assert actual_hashes==scope['candidate_hashes']
assert actual_hashes['ci-fixtures/go-cache']==hashlib.sha256((R/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()).hexdigest()
assert set(scope['changed_files'])=={'README.md','gjson.go','go.mod','gjson_iter_test.go'}
verification=json.loads((V/'independent-verification.json').read_text())
for result in verification['results']:
    assert result['exit_code']==0
    assert 'EXIT_CODE=0' in filetext(R/result['log'])
assert (V/'candidate-copy/zz_benchmark_probe_test.go').read_bytes()==(R/'case_snapshot/evaluation/verify_test.go.txt').read_bytes()
assert all(c['status']=='passed' for c in D['requirement_checks'])
check(True,'Saved independent tests, exact case probe, delivered file hashes, protected files, and the initial fixture remain consistent.')

(V/'validation.log').write_text('\n'.join(log)+'\n')
print('\n'.join(log))
print('Validated output:',I['output_file'])
