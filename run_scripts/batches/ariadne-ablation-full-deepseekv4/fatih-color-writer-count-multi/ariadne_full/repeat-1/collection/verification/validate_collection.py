import json,re
from pathlib import Path
from datetime import datetime
import jsonschema
import sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from evidence_helpers import B,V,I,INDEX,raw_times,original,rows
from run_scripts.collector.collect import validate as validate_full, make_validator

path=Path(I['output_file']);d=json.loads(path.read_text());schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[]
for error in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(d):errors.append(str(error))
def all_evidence(o):
    if isinstance(o,dict):
        if all(k in o for k in ['path','locator','origin','note']):yield o
        else:
            for v in o.values():yield from all_evidence(v)
    elif isinstance(o,list):
        for v in o:yield from all_evidence(v)
count=0;line_counts={}
json_cache={};checked_locators=set();field_locators=0
def resolve_json_locator(value,locator):
    rest=locator[1:]
    while rest:
        key=re.match(r'^\.([A-Za-z_][A-Za-z_0-9-]*)',rest)
        index=re.match(r'^\[(\d+)\]',rest)
        condition=re.match(r'^\[\?\(@\.([A-Za-z_][A-Za-z_0-9-]*)==(\d+)\)\]',rest)
        if key:
            if not isinstance(value,dict) or key[1] not in value:raise ValueError('missing JSON field '+key[1])
            value=value[key[1]];rest=rest[key.end():]
        elif index:
            if not isinstance(value,list) or int(index[1])>=len(value):raise ValueError('invalid JSON array index')
            value=value[int(index[1])];rest=rest[index.end():]
        elif condition:
            if not isinstance(value,list):raise ValueError('JSON filter on non-array')
            value=[x for x in value if isinstance(x,dict) and x.get(condition[1])==int(condition[2])]
            if not value:raise ValueError('JSON filter has no matching event')
            rest=rest[condition.end():]
        else:raise ValueError('unsupported locator suffix '+rest)
    return value
for e in all_evidence(d):
    count+=1;p=Path(e['path']);p=p if p.is_absolute() else B/p
    if not p.exists():errors.append('missing evidence path: '+e['path']);continue
    if not e['locator']:errors.append('empty locator: '+e['path']);continue
    if e['path']=='collection/tool-events.json':errors.append('navigation index incorrectly used as evidence')
    for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
        n=int(m[2] or m[1])
        if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
        lines=line_counts[p]
        if n>lines:errors.append('evidence line outside file: '+str(e))
    if (p,e['locator']) not in checked_locators:
        checked_locators.add((p,e['locator']))
        for locator in [x.strip() for x in e['locator'].split(';') if x.strip().startswith('$')]:
            try:
                if p.suffix=='.jsonl':
                    line_match=re.search(r'\bL(\d+)',e['locator'])
                    if not line_match:raise ValueError('JSONL field locator needs an event line')
                    cache_key=(p,int(line_match[1]))
                    if cache_key not in json_cache:
                        json_cache[cache_key]=rows(str(p.relative_to(B)))[cache_key[1]-1]
                else:
                    cache_key=(p,None)
                    if cache_key not in json_cache:json_cache[cache_key]=json.loads(p.read_text())
                resolve_json_locator(json_cache[cache_key],locator);field_locators+=1
            except Exception as error:errors.append('invalid field evidence '+e['path']+' '+locator+': '+str(error))
aid={a['attempt_id'] for a in d['stage_attempts']}
if len(aid)!=len(d['stage_attempts']):errors.append('duplicate attempt IDs')
tids=[a['task_id'] for a in d['stage_attempts'] if a['task_id']]
if len(tids)!=len(set(tids)):errors.append('platform task duplicated across polls')
def parse(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
end=parse(d['run']['ended_at'])
for a in d['stage_attempts']:
    for f in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[f] and parse(a[f])>end:errors.append('after-run stage time: '+a['attempt_id']+' '+f)
    if a['started_at'] and a['finished_at'] and parse(a['started_at'])>parse(a['finished_at']):errors.append('reversed stage interval')
    if a['finished_at'] and a['result_observed_at'] and parse(a['finished_at'])>parse(a['result_observed_at']):errors.append('result observed before execution finished')
for delivery in d['deliveries']:
    for ref in delivery['stage_refs']:
        if ref['attempt_id'] not in aid:errors.append('missing stage ref')
    if not any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in delivery['evidence']):errors.append('missing external Ariadne evidence')
    if delivery['finished_at'] and delivery['cutoff_at'] and parse(delivery['finished_at'])>parse(delivery['cutoff_at']):errors.append('delivery finished after cutoff')
requirements=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
expected={(x['delivery_id'],rid) for x in requirements for rid in x['requirement_ids']}
actual={(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}
if expected!=actual or len(actual)!=len(d['requirement_checks']):errors.append('requirement coverage mismatch')
for check in d['requirement_checks']:
    delivery=next(x for x in d['deliveries'] if x['delivery_id']==check['delivery_id'])
    if check['source_snapshot']!=delivery['source_snapshot']:errors.append('requirement not bound to delivery snapshot')
for trace in d['ab_cd_wait_traces']:
    if trace['attempt_id'] not in aid:errors.append('wait ref missing')
    for wait in trace['waits']:
        a,b=wait['lower_bound_seconds'],wait['upper_bound_seconds']
        if a is not None and b is not None and a>b:errors.append('reversed wait bounds')
summary=d['summary']
if {x['message_order'] for x in summary['message_response_seconds']}!={x['message_order'] for x in d['messages']}:errors.append('message summary coverage missing')
if {x['delivery_id'] for x in summary['delivery_elapsed_seconds']}!={x['delivery_id'] for x in d['deliveries']}:errors.append('delivery summary coverage missing')
if {x['attempt_id'] for x in summary['stage_attempt_elapsed_seconds']}!=aid:errors.append('stage summary coverage missing')
if sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])!=summary['total_tokens']:errors.append('token summary mismatch')
# Resolve every explicit command/action/polling/fixture reference, including
# raw-backed containers that a navigation hint cannot classify correctly.
indexed_tools={(r['session_id'],r['turn_id'],r['call_id']):r for r in INDEX}
reference_count=0
def refs(o):
    if isinstance(o,dict):
        if all(k in o for k in ['session_id','turn_id','call_id','scope']):yield o
        for value in o.values():yield from refs(value)
    elif isinstance(o,list):
        for value in o:yield from refs(value)
for attempt in d['stage_attempts']:
    for ref in refs(attempt['parameters']):
        reference_count+=1;key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
        if key not in indexed_tools:errors.append('unresolved tool reference '+attempt['attempt_id']);continue
        if ref['scope'] not in ['stage_command','command_container','action_sequence']:errors.append('unknown reference scope')
        if ref['scope']=='action_sequence' and attempt['stage'] not in ['requirement_analysis','implementation','ci.rule_check']:errors.append('command stage with action_sequence '+attempt['attempt_id'])
    container=attempt['parameters'].get('command_container_ref')
    if container:
        record=indexed_tools[tuple(container[k] for k in ['session_id','turn_id','call_id'])];times=raw_times(record)
        for field in ['submitted_at','result_observed_at']:
            if parse(attempt[field])!=parse(times[field]):errors.append('container original timestamp mismatch '+attempt['attempt_id']+' '+field)
        for field in ['started_at','finished_at']:
            if parse(attempt['parameters']['command_interval'][field])!=parse(times[field]):errors.append('container interval mismatch '+attempt['attempt_id']+' '+field)
            if attempt[field] is not None:errors.append('internal mixed stage given exact time '+attempt['attempt_id'])
        if record['command']!=attempt['parameters'].get('command'):errors.append('container original command mismatch')
        for field in ['submitted_at','started_at','finished_at','result_observed_at']:
            for ref in record['evidence'].get(field,[]):
                if field in ['submitted_at','result_observed_at']:
                    raw=original(ref)
                    if parse(raw.get('timestamp'))!=parse(times[field]):errors.append('raw timestamp linkage mismatch')
public_error=None
try:
    validate_full(d,make_validator(schema),I['run'],{m['message_order']:m for m in json.loads(Path(I['messages_file']).read_text())},json.loads((B/'case_snapshot/evaluation/scoring.json').read_text()),B,event_index=json.loads(Path(I['tool_events_file']).read_text()))
except Exception as error:
    public_error=str(error);errors.append('public complete validator: '+public_error)
report={'schema_valid':not list(jsonschema.Draft202012Validator(schema).iter_errors(d)),'complete_validation_passed':not errors,'public_complete_validator_passed':public_error is None,'evidence_references_checked':count,'json_field_locators_checked':field_locators,'tool_references_checked':reference_count,'messages':len(d['messages']),'deliveries':len(d['deliveries']),'stage_attempts':len(d['stage_attempts']),'platform_tasks':len(tids),'requirement_checks':len(d['requirement_checks']),'model_calls':len(d['model_usage']),'errors':errors}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
raise SystemExit(bool(errors))
