import json
import pathlib
import re
import datetime
import jsonschema

v=pathlib.Path(__file__).resolve().parent
b=v.parent.parent
def unique_object(pairs):
    result={}
    for key,value in pairs:
        assert key not in result,('duplicate JSON key',key)
        result[key]=value
    return result
def reject_constant(value):
    raise ValueError('invalid JSON number: '+value)
d=json.loads((v/'candidate.json').read_text(),object_pairs_hook=unique_object,parse_constant=reject_constant)
s=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(d)
evidence_count=0
collector_evidence_count=0
def check_json_locator(data,locator):
    value=data
    tokens=re.findall(r'\.([A-Za-z_][A-Za-z_0-9-]*)|\[(\d+)\]',locator[1:])
    assert '$'+''.join('.'+key if key else '['+index+']' for key,index in tokens)==locator,locator
    for key,index in tokens:
        value=value[key] if key else value[int(index)]
    return value
def walk(x):
    global evidence_count,collector_evidence_count
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():
            evidence_count+=1
            p=(b/x['path']).resolve();assert p.is_file(),x
            assert x['locator'],x
            assert x['path']!='collection/tool-events.json',x
            assert p.is_relative_to(b),x
            if x['origin']=='collector':
                collector_evidence_count+=1
                assert p.is_relative_to(v),('independent evidence outside verification',x)
            file_lines=p.read_text().splitlines()
            line_ranges=re.findall(r'L(\d+)(?:-L(\d+))?',x['locator'])
            for start,end in line_ranges:
                assert 1<=int(start)<=int(end or start)<=len(file_lines),x
            json_locators=[part.strip() for part in x['locator'].split(';') if part.strip().startswith('$')]
            if json_locators:
                if p.suffix=='.jsonl':
                    assert len(line_ranges)==1 and not line_ranges[0][1],x
                    payload=json.loads(file_lines[int(line_ranges[0][0])-1])
                else:
                    payload=json.loads(p.read_text())
                for locator in json_locators:check_json_locator(payload,locator)
        for z in x.values():walk(z)
    elif isinstance(x,list):
        for z in x:walk(z)
walk(d)
input_data=json.loads((b/'collection/collect-input.json').read_text())
assert d['run']==input_data['run']
runner_reference=json.loads((v/'runner-input-reference.json').read_text())
assert runner_reference['run']==input_data['run']
assert runner_reference['delivery_snapshots']==input_data['delivery_snapshots']
case=json.loads((b/'case_snapshot/case.json').read_text())
assert {x['message_order'] for x in d['messages']}=={x['order'] for x in case['messages']}
actual_messages=json.loads(pathlib.Path(input_data['messages_file']).read_text())
for x in d['messages']:
    actual=next(y for y in actual_messages if y['message_order']==x['message_order'])
    for field in ('sent_at','received_at','responded_at'):assert x[field]==actual[field]
scoring=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in scoring['deliveries']}
for definition in scoring['deliveries']:
    assert {x['requirement_id'] for x in d['requirement_checks'] if x['delivery_id']==definition['delivery_id']}==set(definition['requirement_ids'])
ids=[x['attempt_id'] for x in d['stage_attempts']]
assert len(ids)==len(set(ids))
tasks=[x['task_id'] for x in d['stage_attempts'] if x['task_id']]
assert len(tasks)==len(set(tasks))
for x in d['deliveries']:
    assert {z['attempt_id'] for z in x['stage_refs']}==set(ids)
    assert x['finished_at'] is None
    assert any(z['path']=='collection/verification/ariadne-execution.json' and z['origin']=='collector' for z in x['evidence'])
    snapshot=next(y for y in input_data['delivery_snapshots'] if y['delivery_id']==x['delivery_id'])
    assert x['snapshot_at']==snapshot['snapshot_at']
    assert x['window_opened_at']==d['run']['started_at']
    assert x['cutoff_at']==d['run']['ended_at']
for x in d['requirement_checks']:
    assert x['source_snapshot']==d['deliveries'][0]['source_snapshot']
parse=lambda x:datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
seconds=lambda a,z:round((parse(z)-parse(a)).total_seconds(),6) if a and z else None
end=parse(d['run']['ended_at'])
for x in d['stage_attempts']:
    for field in ('submitted_at','started_at','finished_at','result_observed_at'):
        assert not x[field] or parse(x[field])<=end,(x['attempt_id'],field)
    if x['started_at'] and x['finished_at']:assert parse(x['started_at'])<=parse(x['finished_at'])
    if x['finished_at'] and x['result_observed_at']:assert parse(x['finished_at'])<=parse(x['result_observed_at'])
    if x['task_id']:assert x['submitted_at'] and x['started_at'] and x['finished_at'] and x['result_observed_at']
assert len(d['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert len(d['summary']['message_response_seconds'])==len(d['messages'])
assert len(d['summary']['delivery_elapsed_seconds'])==len(d['deliveries'])
assert d['summary']['wall_time_seconds']==seconds(d['run']['started_at'],d['run']['ended_at'])
assert d['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':x['attempt_id'],'seconds':seconds(x['started_at'],x['finished_at'])} for x in d['stage_attempts']]
assert d['summary']['message_response_seconds']==[{'message_order':x['message_order'],'seconds':seconds(x['sent_at'],x['responded_at'])} for x in d['messages']]
assert d['summary']['delivery_elapsed_seconds']==[{'delivery_id':x['delivery_id'],'seconds':seconds(x['started_at'],x['finished_at'])} for x in d['deliveries']]
intervals=sorted((parse(x['submitted_at']),parse(x['finished_at']) or end) for x in d['stage_attempts'] if x['task_id'])
merged=[]
for left,right in intervals:
    if merged and left<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],right))
    else:merged.append((left,right))
assert d['summary']['platform_wait_seconds']==round(sum((right-left).total_seconds() for left,right in merged),6)
assert len({(x['session_id'],x['call_id']) for x in d['model_usage']})==len(d['model_usage'])
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
assert all(x['stage'] not in ('ab','ab.baseline_compile','cd') for x in d['stage_attempts'])
assert not d['ab_cd_wait_traces']
assert json.loads((v/'snapshot-match.json').read_text())['mismatches']==[]
assert all(json.loads((v/'diff-baseline-check.json').read_text())['baseline_file_matches'].values())
print(json.dumps({'schema_valid':True,'evidence_locators_checked':evidence_count,'collector_evidence_paths_checked':collector_evidence_count,'run_identity_matches':True,'message_count':len(d['messages']),'delivery_count':len(d['deliveries']),'requirement_check_count':len(d['requirement_checks']),'stage_attempt_count':len(ids),'unique_platform_task_count':len(tasks),'model_usage_turn_count':len(d['model_usage']),'total_tokens':d['summary']['total_tokens'],'reference_and_time_checks_passed':True,'all_summary_fields_recomputed':True},ensure_ascii=False,indent=2))
