"""Read-only validation of every candidate field and archived evidence reference."""
import hashlib
import json
from pathlib import Path
import re
import sys

V=Path(__file__).resolve().parent
B=V.parent.parent
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, validate
from run_scripts.collector.facts import calculated_summary, evidence_rows, locator_lines
from run_scripts.collector.tool_events import _instant

I=json.loads((B/'collection/collect-input.json').read_text())
P=Path(I['output_file'])
duplicates=[]
def strict_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:duplicates.append(key)
        result[key]=value
    return result
D=json.loads(P.read_text(),object_pairs_hook=strict_pairs,
             parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
assert not duplicates,duplicates
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(I['messages_file']).read_text())}
index=json.loads(Path(I['tool_events_file']).read_text())
validate(D,make_validator(schema),I['run'],messages,criteria,B,event_index=index)
print('PASS: full caller validation: schema, run/messages, delivery windows, stage/task references, requirements, calculated summaries, operational facts, Completion mode, evidence origins/locations, raw Ariadne execution, and tool-event timing')

cache={}
def text_lines(path):
    if path not in cache:cache[path]=(B/path).read_text().splitlines()
    return cache[path]
def raw(ref):return json.loads(text_lines(ref['path'])[ref['line']-1])
record_map={(r['session_id'],r['turn_id'],r['call_id']):r for r in index['records']}
field_refs=0
for e in evidence_rows(D):
    locator=e['locator'];path=e['path']
    selectors=re.findall(r'\$(?:(?:\.[A-Za-z_][A-Za-z_0-9]*)|(?:\[\d+\]))*',locator)
    if not selectors:continue
    if path.endswith('.jsonl'):
        numbers=locator_lines(locator)
        assert len(numbers)==1,(path,locator)
        root=json.loads(text_lines(path)[next(iter(numbers))-1])
    else:root=json.loads((B/path).read_text())
    for expr in selectors:
        value=root
        for key,n in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',expr[1:]):
            value=value[key] if key else value[int(n)]
        field_refs+=1
print('PASS: all',field_refs,'JSON/JSONL/stdout field locators resolve')

containers=[]
for a in D['stage_attempts']:
    ref=a['parameters'].get('tool_event_ref') or a['parameters'].get('command_container_ref')
    if not ref:continue
    r=record_map[tuple(ref[k] for k in ['session_id','turn_id','call_id'])]
    assert a['submitted_at']==r['submitted_at'],a['attempt_id']
    scope=ref['scope']
    if a['task_id']:
        terminal=a['parameters']['terminal_call_id']
        tr=record_map[(ref['session_id'],ref['turn_id'],terminal)]
        assert a['result_observed_at']==tr['result_observed_at'],a['attempt_id']
        out='\n'.join(raw(z)['payload']['output'] for z in tr['evidence']['result_observed_at'])
        terminal_object=next(json.loads(line) for line in out.splitlines() if line.startswith('{') and a['task_id'] in line)
        assert terminal_object['id']==a['task_id']
        assert all(a[k]==terminal_object[k] for k in ['started_at','finished_at'])
        assert terminal_object['status']==a['platform_status']=='succeeded'
    elif scope=='command_container':
        assert a['started_at'] is None and a['finished_at'] is None,a['attempt_id']
        assert a['result_observed_at']==r['result_observed_at'],a['attempt_id']
        interval=a['parameters']['command_interval']
        assert interval=={k:r[k] for k in ['started_at','finished_at']},a['attempt_id']
        containers.append(a['attempt_id'])
    elif scope=='stage_command':
        assert r['scope_hint']=='stage_command',a['attempt_id']
        assert all(a[k]==r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']),a['attempt_id']
    else:
        assert scope=='action_sequence' and a['stage'] in ['requirement_analysis','implementation','ci.rule_check']
        action_refs=a['parameters']['action_refs']
        assert len(action_refs)>1,a['attempt_id']
        actions=[record_map[tuple(x[k] for k in ['session_id','turn_id','call_id'])] for x in action_refs]
        assert a['started_at']==actions[0]['started_at']
        assert a['finished_at']==actions[-1]['finished_at']
        assert a['result_observed_at']==actions[-1]['result_observed_at']
print('PASS: every command-container keeps only its whole-command interval; all direct-command, action-sequence and platform timestamps match original evidence')

total=0
for u in D['model_usage']:
    assert len(u['evidence'])==1
    e=u['evidence'][0];numbers=locator_lines(e['locator']);assert len(numbers)==1
    item=json.loads(text_lines(e['path'])[next(iter(numbers))-1]);usage=item['payload']['info']['last_token_usage']
    assert u['call_id']=='model-response-ordinal-'+str(item['ordinal'])
    assert all(u[k]==usage.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens'])
    total+=u['input_tokens']+u['output_tokens']
assert total==D['summary']['total_tokens']
print('PASS: all',len(D['model_usage']),'model usage records match original incremental usage; total',total)

before=json.loads((V/'candidate.before-repair-1.json').read_text())
changes=[]
for old,new in zip(before['stage_attempts'],D['stage_attempts']):
    assert old['attempt_id']==new['attempt_id']
    assert all(old[k]==new[k] for k in ['status','source_snapshot','artifact_id','deployment_id','task_id','platform_status','submitted_at','result_observed_at']),old['attempt_id']
    assert [(e['path'],e['locator'],e['origin']) for e in old['evidence']]==[(e['path'],e['locator'],e['origin']) for e in new['evidence']],old['attempt_id']
    if old['stage']!=new['stage']:
        assert old['attempt_id']=='unit-command-133' and old['stage']=='ci.unit_test' and new['stage']=='local.validation'
    if old!=new:changes.append(new['attempt_id'])
assert changes==['rule-review-final','unit-command-133','unit-command-255','local-command-112','local-command-117','local-command-137','local-command-220'],changes
assert before['requirement_checks']==D['requirement_checks']
assert before['messages']==D['messages']
def omit_evidence_notes(value):
    if isinstance(value,dict):return {k:omit_evidence_notes(v) for k,v in value.items() if k!='note'}
    if isinstance(value,list):return [omit_evidence_notes(v) for v in value]
    return value
assert omit_evidence_notes(before['deliveries'])==omit_evidence_notes(D['deliveries'])
assert before['completion_interceptions']==D['completion_interceptions']
assert before['model_usage']==D['model_usage']
for row in D['summary']['stage_attempt_elapsed_seconds']:
    if row['attempt_id'] in changes:assert row['seconds'] is None
print('PASS: repaired stage timing only; business results, runtime errors, requirements, delivery snapshot, Completion evidence and token usage retained')

fingerprints=json.loads((V/'repair-1-input-fingerprints.json').read_text())
for path,digest in fingerprints.items():assert hashlib.sha256((B/path).read_bytes()).hexdigest()==digest,path
print('PASS:',len(fingerprints),'input, archived evidence, case and schema files unchanged')
result=dict(caller_validation='passed',json_field_locators=field_refs,mixed_commands_checked=containers,
            corrected_attempts=changes,source_fingerprints_checked=len(fingerprints),
            summary_recomputed=True,model_usage_records=len(D['model_usage']))
(V/'repair-1-validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
