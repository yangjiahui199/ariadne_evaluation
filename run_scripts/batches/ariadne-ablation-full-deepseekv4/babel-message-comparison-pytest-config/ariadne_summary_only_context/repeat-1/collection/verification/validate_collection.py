import json
import re
import hashlib
import sys
from pathlib import Path
from datetime import datetime
import jsonschema

ROOT=Path(__file__).resolve().parents[2]
V=ROOT/'collection/verification'
entry=json.loads((ROOT/'collection/collect-input.json').read_text())
def no_duplicates(pairs):
    out={}
    for key,value in pairs:
        assert key not in out, key
        out[key]=value
    return out
x=json.loads(Path(entry['output_file']).read_text(),object_pairs_hook=no_duplicates)
schema=json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run']==entry['run']
planned=json.loads((ROOT/'case_snapshot/case.json').read_text())['messages']
assert {m['message_order'] for m in x['messages']}=={m['order'] for m in planned}
rules=json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in rules}
assert {(d['delivery_id'],rid) for d in rules for rid in d['requirement_ids']}=={(r['delivery_id'],r['requirement_id']) for r in x['requirement_checks']}
attempts={a['attempt_id']:a for a in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
def dtime(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
for a in attempts.values():
    if a['started_at'] and a['finished_at']:assert dtime(a['started_at'])<=dtime(a['finished_at'])
    if a['finished_at']:assert dtime(a['finished_at'])<=dtime(x['run']['ended_at'])
    if a['result_observed_at']:assert dtime(a['result_observed_at'])<=dtime(x['run']['ended_at'])
for d in x['deliveries']:
    assert d['window_opened_at']==entry['run']['started_at']
    assert d['cutoff_at']==entry['run']['ended_at']
    assert {r['attempt_id'] for r in d['stage_refs']}==set(attempts)
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for w in x['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']]
    assert (a['task_id'],a['stage'])==(w['task_id'],w['stage'])
    for e in w['waits']:
        if e['upper_bound_seconds'] is not None and e['lower_bound_seconds'] is not None:
            assert e['lower_bound_seconds']<=e['upper_bound_seconds']
assert len(x['summary']['stage_attempt_elapsed_seconds'])==len(attempts)
assert len(x['summary']['message_response_seconds'])==len(x['messages'])
assert len(x['summary']['delivery_elapsed_seconds'])==len(x['deliveries'])
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
evidence=[]
def walk(o):
    if isinstance(o,dict):
        if {'path','locator','origin','note'}<=set(o):evidence.append(o)
        for v in o.values():walk(v)
    elif isinstance(o,list):
        for v in o:walk(v)
walk(x)
line_counts={}
text_cache={}
parsed_cache={}
json_fields_checked=0
def cached_text(p):
    if p not in text_cache:text_cache[p]=p.read_text()
    return text_cache[p]
def resolve_json_field(obj, field):
    assert field.startswith('$'),field
    parts=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',field[1:])
    assert ''.join('.'+k if k else '['+n+']' for k,n in parts)==field[1:],field
    for key,index in parts:
        obj=obj[key] if key else obj[int(index)]
    return obj
for e in evidence:
    p=Path(e['path'])
    if not p.is_absolute():p=ROOT/p
    assert p.is_file(), e
    assert e['locator'], e
    assert e['path']!='collection/tool-events.json', e
    m=re.match(r'L(\d+)(?:-L?(\d+))?',e['locator'])
    if m:
        if p not in line_counts:line_counts[p]=len(cached_text(p).splitlines())
        assert 1<=int(m[1])<=int(m[2] or m[1])<=line_counts[p],e
    fields=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',e['locator'])
    for field in fields:
        if m and not m[2]:
            key=(p,int(m[1]))
            if key not in parsed_cache:parsed_cache[key]=json.loads(cached_text(p).splitlines()[int(m[1])-1])
        else:
            key=(p,None)
            if key not in parsed_cache:parsed_cache[key]=json.loads(cached_text(p))
        resolve_json_field(parsed_cache[key],field)
        json_fields_checked+=1
    if e['origin']=='collector':assert p.resolve().is_relative_to(V.resolve()), e
    if e['origin']=='run':assert e['path'].startswith('evidences/') or e['path']=='result.json'
extract=json.loads((V/'runner-input-evidence.json').read_text())
assert extract['run']==entry['run']
assert extract['delivery_snapshots']==entry['delivery_snapshots']
assert extract['source_sha256']==hashlib.sha256((ROOT/extract['source_path']).read_bytes()).hexdigest()
def elapsed(a,b):
    return round((dtime(b)-dtime(a)).total_seconds(),6) if a and b else None
assert x['summary']['wall_time_seconds']==elapsed(x['run']['started_at'],x['run']['ended_at'])
assert x['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in x['messages']]
assert x['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in x['deliveries']]
assert x['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]
intervals=sorted((dtime(a['submitted_at']),dtime(a['finished_at'] or x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
assert x['summary']['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in merged),6)
# Run the caller's read-only validation as well as the stricter JSON locator audit.
# Importing this function does not invoke the runner or write completion markers.
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as caller_validate
caller_validate(x,jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()),
                entry['run'],{m['message_order']:m for m in json.loads((ROOT/'evidences/messages.json').read_text())},
                json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text()),ROOT,
                event_index=json.loads((ROOT/'collection/tool-events.json').read_text()))
report={'schema_version':x['schema_version'],'schema_errors':[],
    'evidence_references_checked':len(evidence),'unique_evidence_locations':len({(e['path'],e['locator']) for e in evidence}),
    'json_fields_resolved':json_fields_checked,
    'planned_messages':len(planned),'declared_deliveries':len(rules),'requirement_checks':len(x['requirement_checks']),
    'stage_attempts':len(attempts),'distinct_platform_tasks':len(tasks),'deduplicated_model_calls':len(x['model_usage']),
    'checks':['single JSON object and no duplicate keys','schema and UTC time formats','runner identity and run boundaries',
              'all planned messages, deliveries, requirements retained','attempt and wait references match','all evidence files and actual line locators exist',
              'raw run evidence and collector evidence separated; every collector file is under verification',
              'every referenced JSON field resolves','runner input extraction matches source bytes and values',
              'navigation index is not business evidence','all summary values recomputed including platform interval union','token and summary counts match',
              'caller full read-only validation including all direct-command scopes and raw timestamps']}
(V/'validation-log.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
