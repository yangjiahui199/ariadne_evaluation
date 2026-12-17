import json
import re
import sys
from pathlib import Path

V=Path(__file__).resolve().parent
R=V.parent.parent
sys.path.insert(0,str(V/'collector-deps'))
from jsonschema import Draft202012Validator,FormatChecker

inp=json.loads((R/'collection/collect-input.json').read_text())
p=Path(inp['output_file'])
def unique_object(pairs):
    obj={}
    for key,value in pairs:
        assert key not in obj,('duplicate JSON key',key)
        obj[key]=value
    return obj
def reject_constant(value):
    raise ValueError('non-finite JSON number: '+value)
j=json.loads(p.read_text(),object_pairs_hook=unique_object,parse_constant=reject_constant)
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=list(Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(j))
assert not errors,[(list(e.path),e.message) for e in errors]
idx=json.loads((R/'collection/tool-events.json').read_text())['records']
indexkeys={(x['session_id'],x['call_id']) for x in idx}
rawkeys=set()
miss=[]
for s in inp['sessions']:
    f=R/s['path']
    if not f.is_file():continue
    for ln,l in enumerate(f.read_text().splitlines(),1):
        e=json.loads(l);pl=e.get('payload',{})
        if pl.get('type')=='function_call':
            key=(s['session_id'],pl['call_id']);rawkeys.add(key)
            if key not in indexkeys:miss.append((s['path'],ln,pl.get('name')))
assert not miss,miss
refs=[]
def walk(z):
    if isinstance(z,dict):
        if {'path','locator','origin','note'}<=set(z):refs.append(z)
        for value in z.values():walk(value)
    elif isinstance(z,list):
        for value in z:walk(value)
walk(j)
json_locator_count=0
def resolve_json_locator(value,expression):
    assert expression.startswith('$'),expression
    pos=1
    token=re.compile(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["((?:[^"\\]|\\.)*)"\]')
    while pos<len(expression):
        match=token.match(expression,pos)
        assert match,(expression,pos)
        key=match[1] if match[1] is not None else int(match[2]) if match[2] is not None else json.loads('"'+match[3]+'"')
        value=value[key]
        pos=match.end()
    return value
for e in refs:
    f=R/e['path'];assert f.is_file(),e
    assert e['locator'],e
    for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
        n=len(f.read_text().splitlines());assert int(m[1])<=n,(e,n)
        if m[2]:assert int(m[2])<=n,(e,n)
    assert e['origin']!='run' or e['path'].startswith('evidences/') or e['path']=='result.json',('non-runtime evidence marked as runtime',e)
    assert e['origin']!='collector' or f.resolve().is_relative_to(V),('independent evidence outside verification',e)
    json_fields=[field.strip() for field in e['locator'].split(';') if field.strip().startswith('$')]
    if json_fields:
        text=f.read_text()
        if f.suffix=='.jsonl':
            line=re.search(r'\bL(\d+)\b',e['locator'])
            assert line,('JSONL field without line',e)
            value=json.loads(text.splitlines()[int(line[1])-1])
        else:value=json.loads(text)
        for field in json_fields:
            resolve_json_locator(value,field)
            json_locator_count+=1
ids=[a['attempt_id'] for a in j['stage_attempts']]
assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in j['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))
assert {a['attempt_id'] for a in j['deliveries'][0]['stage_refs']}==set(ids)
assert all(w['attempt_id'] in ids for w in j['ab_cd_wait_traces'])
sc=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
assert {c['requirement_id'] for c in j['requirement_checks']}==set(sc['deliveries'][0]['requirement_ids'])
assert j['run']==inp['run']
assert len(j['messages'])==len(json.loads((R/'case_snapshot/case.json').read_text())['messages'])
assert len(j['deliveries'])==len(sc['deliveries'])
assert len(j['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert len(j['summary']['message_response_seconds'])==len(j['messages'])
assert len(j['summary']['delivery_elapsed_seconds'])==len(j['deliveries'])
from datetime import datetime
def time(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
for a in j['stage_attempts']:
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[field]:assert time(inp['run']['started_at'])<=time(a[field])<=time(inp['run']['ended_at']),(a['attempt_id'],field)
    if a['submitted_at'] and a['result_observed_at']:assert time(a['submitted_at'])<=time(a['result_observed_at'])
    if a['started_at'] and a['finished_at']:assert time(a['started_at'])<=time(a['finished_at'])
attempt_by_id={a['attempt_id']:a for a in j['stage_attempts']}
delivery_by_id={d['delivery_id']:d for d in j['deliveries']}
for d in j['deliveries']:
    definition=next(x for x in sc['deliveries'] if x['delivery_id']==d['delivery_id'])
    assert {c['requirement_id'] for c in j['requirement_checks'] if c['delivery_id']==d['delivery_id']}==set(definition['requirement_ids'])
    for ref in d['stage_refs']:
        a=attempt_by_id[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
    if d['window_opened_at']:assert time(d['window_opened_at'])>=time(inp['run']['started_at'])
    if d['cutoff_at']:assert time(d['cutoff_at'])<=time(inp['run']['ended_at'])
    if d['snapshot_at'] and d['cutoff_at']:assert time(d['snapshot_at'])<=time(d['cutoff_at'])
for check in j['requirement_checks']:
    d=delivery_by_id[check['delivery_id']]
    assert check['source_snapshot']==d['source_snapshot']
    if check['status'] in ['passed','failed']:assert d['source_snapshot'] and d['snapshot_at'] and d['cutoff_at']
for trace in j['ab_cd_wait_traces']:
    a=attempt_by_id[trace['attempt_id']]
    assert (trace['task_id'],trace['stage'])==(a['task_id'],a['stage'])
    waitids=[w['wait_id'] for w in trace['waits']]
    assert len(waitids)==len(set(waitids))
    for w in trace['waits']:
        lower,upper=w['lower_bound_seconds'],w['upper_bound_seconds']
        if lower is not None and upper is not None:assert lower<=upper
        if w['started_at'] and w['finished_at']:assert time(w['started_at'])<=time(w['finished_at'])
modelkeys=[(u['session_id'],u['call_id']) for u in j['model_usage']]
assert len(modelkeys)==len(set(modelkeys))
def seconds(a,b):return round((time(b)-time(a)).total_seconds(),6) if a and b else None
assert j['summary']['wall_time_seconds']==seconds(j['run']['started_at'],j['run']['ended_at'])
actual_messages=json.loads(Path(inp['messages_file']).read_text())
for m in j['messages']:
    raw=next(x for x in actual_messages if x['message_order']==m['message_order'])
    assert all(m[field]==raw.get(field) for field in ['sent_at','received_at','responded_at'])
assert j['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in j['messages']]
assert j['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in j['deliveries']]
assert j['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in j['stage_attempts']]
periods=sorted((time(a['submitted_at']),time(a['finished_at'] or j['run']['ended_at'])) for a in j['stage_attempts'] if a['task_id'])
merged=[]
for start,end in periods:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
    else:merged.append([start,end])
assert j['summary']['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),6)
assert j['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in j['model_usage'])
metadata=json.loads((V/'run-metadata.json').read_text())
case=json.loads((R/'case_snapshot/case.json').read_text())
assert metadata['run']==inp['run'] and metadata['delivery_snapshots']==inp['delivery_snapshots']
assert metadata['case_source']==case['source'] and metadata['case_setups']==case['setups']
import hashlib
for source in metadata['input_sources']:
    assert hashlib.sha256((R/source['path']).read_bytes()).hexdigest()==source['sha256']
calls=[json.loads(l) for l in (R/'evidences/cli-invocations.jsonl').read_text().splitlines()]
commands=[json.loads(l) for l in (R/'evidences/commands.jsonl').read_text().splitlines()]
invocations=[x for x in commands if 'argv' in x and x['argv'][:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(invocations)==len(calls)==2
for call,command in zip(calls,invocations):
    assert '--no-objective-runtime' in call['cli_options'] and '--no-objective-runtime' in command['argv']
    assert call['accepted'] and call['response_verified']
    response=json.loads((R/call['stdout_path']).read_text())
    assert (response.get('session_id') or response['result']['session_id'])==call['session_id']
assert j['completion_interceptions']['coverage']=='not_applicable' and not j['completion_interceptions']['events']
log={'schema_validation':'passed','strict_json_no_duplicate_keys_or_non_finite_numbers':'passed','evidence_paths_and_line_locators':'passed','json_field_locators':'passed','json_field_locators_checked':json_locator_count,'evidence_provenance':'passed','unique_attempt_task_wait_and_model_call_ids':'passed','all_declared_messages_deliveries_requirements':'passed','source_snapshot_and_reference_associations':'passed','summary_recomputed':'passed','ablation_cli_acceptance':'passed','raw_function_calls':len(rawkeys),'indexed_function_calls':len(indexkeys),'missing_index_calls':miss,'evidence_references':len(refs),'output_file':str(p),'stage_attempts':len(ids),'platform_tasks':len(tasks),'time_windows':'passed','no_score_or_completion_marker_written':True}
(V/'validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False,indent=2))
