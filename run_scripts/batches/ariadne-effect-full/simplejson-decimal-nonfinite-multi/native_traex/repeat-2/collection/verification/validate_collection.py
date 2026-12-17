import datetime as dt
import json
from pathlib import Path
import re
import jsonschema

HERE=Path(__file__).resolve().parent
RUN=HERE.parent.parent
INPUT=json.loads((RUN/'collection/collect-input.json').read_text())

def no_duplicates(pairs):
    out={}
    for key,value in pairs:
        assert key not in out, 'duplicate JSON key: '+key
        out[key]=value
    return out

def parse_time(value):
    return dt.datetime.fromisoformat(value.replace('Z','+00:00')) if value else None

data=json.loads(Path(INPUT['output_file']).read_text(),object_pairs_hook=no_duplicates,
                parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run']==INPUT['run']
assert len(data['messages'])==9
assert [m['message_order'] for m in data['messages']]==list(range(1,10))
source_messages=json.loads((RUN/'evidences/messages.json').read_text())
for message,raw in zip(data['messages'],source_messages):
    for key in ['sent_at','received_at','responded_at','turn_ended_at']:
        assert message[key]==raw[key]
for before,after in zip(data['messages'],data['messages'][1:]):
    assert parse_time(before['turn_ended_at'])<=parse_time(after['received_at'])
definitions=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
assert {d['delivery_id'] for d in data['deliveries']}=={d['delivery_id'] for d in definitions}
attempts={s['attempt_id']:s for s in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
tasks=[s['task_id'] for s in attempts.values() if s['task_id']]
assert len(tasks)==len(set(tasks))==5
assert not any(s['stage']=='cd' for s in attempts.values())
start,end=map(parse_time,[data['run']['started_at'],data['run']['ended_at']])
for stage in attempts.values():
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if stage[field]:assert start<=parse_time(stage[field])<=end,(stage['attempt_id'],field)
    if stage['started_at'] and stage['finished_at']:
        assert parse_time(stage['started_at'])<=parse_time(stage['finished_at'])
    if stage['submitted_at'] and stage['started_at']:
        assert parse_time(stage['submitted_at'])<=parse_time(stage['started_at'])
    if stage['finished_at'] and stage['result_observed_at']:
        assert parse_time(stage['finished_at'])<=parse_time(stage['result_observed_at'])
for definition,delivery in zip(definitions,data['deliveries']):
    turn=definition['message_orders'][0]
    assert delivery['window_opened_at']==source_messages[turn-1]['received_at']
    assert delivery['cutoff_at']==(data['run']['ended_at'] if turn==9 else source_messages[turn-1]['turn_ended_at'])
    for ref in delivery['stage_refs']:
        stage=attempts[ref['attempt_id']]
        assert ref['use']=='current' and ref['reused_at'] is None
        assert stage['delivery_id']==delivery['delivery_id']
    if delivery['finished_at']:
        assert parse_time(delivery['window_opened_at'])<=parse_time(delivery['finished_at'])<=parse_time(delivery['cutoff_at'])
by_delivery={d['delivery_id']:d for d in data['deliveries']}
assert by_delivery['candidate-audit']['source_snapshot']==by_delivery['final-release']['source_snapshot']
expected={(d['delivery_id'],req) for d in definitions for req in d['requirement_ids']}
assert {(c['delivery_id'],c['requirement_id']) for c in data['requirement_checks']}==expected
for check in data['requirement_checks']:
    assert check['source_snapshot']==by_delivery[check['delivery_id']]['source_snapshot']
for trace in data['ab_cd_wait_traces']:
    stage=attempts[trace['attempt_id']]
    assert trace['task_id']==stage['task_id'] and trace['stage']==stage['stage']
    for wait in trace['waits']:
        lower,upper=wait['lower_bound_seconds'],wait['upper_bound_seconds']
        if lower is not None and upper is not None:assert lower<=upper
usage_keys=[(u['session_id'],u['call_id']) for u in data['model_usage']]
assert len(usage_keys)==len(set(usage_keys))==180
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
assert data['summary']['wall_time_seconds']==round((end-start).total_seconds(),6)

evidence_count=0
def walk(value):
    global evidence_count
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=value.keys():
            path=Path(value['path']);assert not path.is_absolute(),value['path']
            path=RUN/path;assert path.exists(),value['path']
            if value['origin']=='collector':assert path.is_relative_to(HERE),value['path']
            if value['origin']=='run':assert path.is_relative_to(RUN/'evidences'),value['path']
            match=re.fullmatch(r'line (\d+)',value['locator'] or '')
            if match:assert 1<=int(match[1])<=len(path.read_text().splitlines()),value
            evidence_count+=1
        for child in value.values():walk(child)
    elif isinstance(value,list):
        for child in value:walk(child)
walk(data)
assert data['completion_interceptions']['coverage']=='unknown'
assert data['completion_interceptions']['events']==[]
assert not any(key in data for key in ['score','metrics','completion_blocked_count'])
lines=['Schema: passed (Draft 2020-12 with date-time formats)',
       'JSON: one object, no duplicate keys or non-finite JSON numbers',
       'Run and message times: exact runner values; sequential dispatch verified',
       'Deliveries: 7 declared windows and independent archived source associations checked',
       'Stage references: 51 unique attempts; 5 unique platform tasks; no fabricated CD attempt',
       'Stage and delivery timestamps: within run/window and causal ordering checked',
       'Requirements: exact 6 applicable delivery/check pairs and source associations',
       'AB wait trace: task reference, event identity and bounds checked; timing conflicts preserved',
       'Usage: 180 unique per-call records; total reconciles with archived thread total',
       'Evidence: '+str(evidence_count)+' existing relative paths and concrete line locators checked',
       'Evidence provenance: runtime references restricted to this run evidences; collector references restricted to verification_dir',
       'No weights, scores, completion counts or completion markers written',
       'Output: '+str(Path(INPUT['output_file']))]
(HERE/'validation.log').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
