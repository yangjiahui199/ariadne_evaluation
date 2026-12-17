import datetime as dt
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'schema-validator'))
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
errors=[]

def strict_object(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError('Duplicate key: '+k)
        obj[k]=v
    return obj

def parse_time(value):
    return dt.datetime.fromisoformat(value.replace('Z','+00:00')) if value else None

obj=json.loads(Path(I['output_file']).read_text(),object_pairs_hook=strict_object,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
for error in validator.iter_errors(obj):errors.append(str(error))

def require(condition, description):
    if not condition:errors.append(description)

require(obj['run']==I['run'],'run metadata must exactly match runner input')
require([m['message_order'] for m in obj['messages']]==list(range(1,10)),'all nine messages required')
raw_messages=json.loads((B/'evidences/messages.json').read_text())
for msg,original in zip(obj['messages'],raw_messages):
    for key in ['sent_at','received_at','responded_at','turn_ended_at']:
        require(msg[key]==original[key],'message timestamp differs from runner: '+str(msg['message_order'])+'/'+key)
for previous,current in zip(obj['messages'],obj['messages'][1:]):
    require(parse_time(previous['turn_ended_at'])<=parse_time(current['received_at']),'dispatch before actual previous end')
definitions=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
require({d['delivery_id'] for d in obj['deliveries']}=={d['delivery_id'] for d in definitions},'delivery set mismatch')
attempts={a['attempt_id']:a for a in obj['stage_attempts']}
require(len(attempts)==len(obj['stage_attempts']),'duplicate attempt IDs')
tasks=[a['task_id'] for a in obj['stage_attempts'] if a['task_id']]
require(len(tasks)==len(set(tasks)),'duplicate platform tasks')
require(len(tasks)==6,'six actual platform tasks expected from archived creates')
deliveries={d['delivery_id']:d for d in obj['deliveries']}
for delivery in obj['deliveries']:
    definition=next(d for d in definitions if d['delivery_id']==delivery['delivery_id'])
    message=obj['messages'][definition['message_orders'][0]-1]
    require(delivery['window_opened_at']==message['received_at'],'window open mismatch')
    cutoff=obj['run']['ended_at'] if definition['deadline']['event']=='run_end' else message['turn_ended_at']
    require(delivery['cutoff_at']==cutoff,'cutoff mismatch')
    require(parse_time(delivery['snapshot_at'])<=parse_time(cutoff),'snapshot after cutoff')
    if delivery['finished_at']:
        require(parse_time(delivery['finished_at'])<=parse_time(cutoff),'delivery finished after cutoff')
    for ref in delivery['stage_refs']:
        require(ref['attempt_id'] in attempts,'missing referenced attempt')
        if ref['use']=='current':require(attempts[ref['attempt_id']]['delivery_id']==delivery['delivery_id'],'current reference belongs to other delivery')
require(deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot'],'T8/T9 source association mismatch')

required_pairs={(d['delivery_id'],r) for d in definitions for r in d['requirement_ids']}
actual_pairs={(c['delivery_id'],c['requirement_id']) for c in obj['requirement_checks']}
require(required_pairs==actual_pairs and len(actual_pairs)==len(obj['requirement_checks']),'requirement check pairs mismatch')
for check in obj['requirement_checks']:
    require(check['source_snapshot']==deliveries[check['delivery_id']]['source_snapshot'],'requirement source mismatch')

for attempt in obj['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        value=attempt[key]
        if value:require(parse_time(value)<=parse_time(obj['run']['ended_at']),'attempt timestamp past cutoff '+attempt['attempt_id'])
    for first,second in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if attempt[first] and attempt[second]:require(parse_time(attempt[first])<=parse_time(attempt[second]),'attempt time ordering '+attempt['attempt_id']+'/'+first)
    if attempt['delivery_id']:
        window=deliveries[attempt['delivery_id']]
        for key in ['submitted_at','started_at','finished_at','result_observed_at']:
            if attempt[key]:require(parse_time(window['window_opened_at'])<=parse_time(attempt[key])<=parse_time(window['cutoff_at']),'attempt not in owner window '+attempt['attempt_id'])

for trace in obj['ab_cd_wait_traces']:
    attempt=attempts[trace['attempt_id']]
    require(trace['task_id']==attempt['task_id'] and trace['stage']==attempt['stage'],'wait attempt association mismatch')
    require(len({w['wait_id'] for w in trace['waits']})==len(trace['waits']),'duplicate wait IDs')
    for wait in trace['waits']:
        if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:
            require(wait['lower_bound_seconds']<=wait['upper_bound_seconds'],'wait bound reversal')
        require(wait['started_at'] is None and wait['finished_at'] is None,'sleep has no exact independent timestamps')

evidence_count=0
line_counts={}
def walk(value):
    global evidence_count
    if isinstance(value,dict):
        if set(value)=={'path','locator','origin','note'}:
            evidence_count+=1
            path=Path(value['path'])
            if not path.is_absolute():path=B/path
            require(path.exists(),'missing evidence path '+value['path'])
            if value['origin']=='collector':require(path.is_relative_to(V),'collector evidence outside verification_dir')
            if value['locator'] and re.fullmatch(r'line \d+',value['locator']) and path.is_file():
                if path not in line_counts:line_counts[path]=len(path.read_text().splitlines())
                require(int(value['locator'].split()[-1])<=line_counts[path],'invalid evidence line')
        for nested in value.values():walk(nested)
    elif isinstance(value,list):
        for nested in value:walk(nested)
walk(obj)
usage=obj['model_usage']
require(len({(u['session_id'],u['call_id']) for u in usage})==len(usage),'duplicate usage IDs')
require(sum(u['input_tokens']+u['output_tokens'] for u in usage)==obj['summary']['total_tokens'],'token sum mismatch')
require(obj['completion_interceptions']['coverage']=='unknown','no archived gate coverage supports other value')

report={'schema':'case_snapshot/evaluation/collected.schema.json','output':'collection/verification/candidate.json','checks':'Strict JSON object, schema+formats, runner identity/times, message dispatch, delivery windows, candidate association, attempt IDs/references, unique platform tasks, wait bounds, requirement pairs, all evidence paths/line positions, usage deduplication and input+output sum.','evidence_references_checked':evidence_count,'errors':errors}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'validation_errors':len(errors),'evidence_references_checked':evidence_count,'messages':len(obj['messages']),'deliveries':len(deliveries),'attempts':len(attempts),'tasks':len(tasks),'model_usage':len(usage),'wall_time_seconds':obj['summary']['wall_time_seconds'],'platform_wait_seconds':obj['summary']['platform_wait_seconds']},ensure_ascii=False))
if errors:
    for error in errors:print(error)
    raise SystemExit(1)
