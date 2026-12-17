import json
import re
import sys
from pathlib import Path
from datetime import datetime
import jsonschema

v=Path(__file__).resolve().parent
r=v.parents[1]
i=json.loads((r/'collection/collect-input.json').read_text())
p=Path(i['output_file'])
def reject_duplicates(pairs):
    out={}
    for key,val in pairs:
        assert key not in out, 'duplicate JSON key: '+key
        out[key]=val
    return out
d=json.loads(p.read_text(),object_pairs_hook=reject_duplicates)
schema=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==i['run']
s=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text())
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in s['deliveries']}
assert {(c['delivery_id'],c['requirement_id']) for c in d['requirement_checks']}=={(x['delivery_id'],q) for x in s['deliveries'] for q in x['requirement_ids']}
attempts={x['attempt_id']:x for x in d['stage_attempts']}
assert len(attempts)==len(d['stage_attempts'])
assert len({x['task_id'] for x in attempts.values() if x['task_id']})==sum(x['task_id'] is not None for x in attempts.values())
for x in d['deliveries']:
    for ref in x['stage_refs']: assert ref['attempt_id'] in attempts
    for q in d['requirement_checks']:
        if q['delivery_id']==x['delivery_id']:assert q['source_snapshot']==x['source_snapshot']
for x in d['ab_cd_wait_traces']:
    a=attempts[x['attempt_id']]
    assert (a['task_id'],a['stage'])==(x['task_id'],x['stage'])
    for wait in x['waits']:
        if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:
            assert wait['lower_bound_seconds']<=wait['upper_bound_seconds']
assert len({(x['session_id'],x['call_id']) for x in d['model_usage']})==len(d['model_usage'])
def t(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
for a in attempts.values():
    for f in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[f]:assert t(i['run']['started_at'])<=t(a[f])<=t(i['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert t(a['started_at'])<=t(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert t(a['finished_at'])<=t(a['result_observed_at'])
for key,source,idkey in [('message_response_seconds','messages','message_order'),('delivery_elapsed_seconds','deliveries','delivery_id'),('stage_attempt_elapsed_seconds','stage_attempts','attempt_id')]:
    assert {x[idkey] for x in d['summary'][key]}=={x[idkey] for x in d[source]}
evidence_refs=[]
def walk(x):
    if isinstance(x,list):
        for val in x:walk(val)
    elif isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}: evidence_refs.append(x)
        for val in x.values():walk(val)
walk(d)
verified=set()
for e in evidence_refs:
    key=(e['path'],e['locator'],e['origin'])
    if key in verified:continue
    verified.add(key)
    path=r/e['path'];assert path.exists(), e
    assert path.resolve().is_relative_to(r.resolve()), ('evidence outside current run', e)
    if e['origin']=='collector':
        assert path.is_file() and path.resolve().is_relative_to(v.resolve()), ('independent evidence must be a file under verification', e)
        assert path.resolve()!=p.resolve(), ('candidate cannot cite itself as evidence', e)
    else:
        assert not path.resolve().is_relative_to((r/'collection').resolve()), ('collection output cannot be runtime evidence', e)
        assert not path.resolve().is_relative_to((r/'.runtime').resolve()), ('live runtime files cannot replace original archive evidence', e)
        assert path.resolve()!=(r/'collection/tool-events.json').resolve(), ('navigation index cannot be runtime evidence', e)
    loc=e['locator'];assert loc
    if path.is_dir():assert loc.startswith('entire directory');continue
    txt=path.read_text()
    for begin,end in re.findall(r'L(\d+)(?:-L(\d+))?',loc):
        assert 1<=int(begin)<=len(txt.splitlines()),e
        if end:assert int(begin)<=int(end)<=len(txt.splitlines()),e
    for expr in loc.split(';'):
        expr=expr.strip()
        if not expr.startswith('$'):continue
        obj=json.loads(txt)
        parts=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["([^"]+)"\]',expr)
        for field,index,stringkey in parts:
            obj=obj[int(index)] if index else obj[field or stringkey]
raw_calls=set()
idx=json.loads((r/'collection/tool-events.json').read_text())['records']
for se in json.loads((r/'evidences/trae/session-index.json').read_text())['sessions']:
    records=[json.loads(l) for l in (r/'evidences'/se['path']).read_text().splitlines()]
    for z in records:
        pl=z.get('payload',{})
        if pl.get('type')=='function_call':raw_calls.add((se['session_id'],pl['internal_chat_message_metadata_passthrough']['turn_id'],pl['call_id']))
index_calls={(x['session_id'],x['turn_id'],x['call_id']) for x in idx}
assert raw_calls==index_calls
original_input=json.loads((r/'evidences/collect-input.json').read_text())
assert original_input['run']==i['run']
assert original_input['delivery_snapshots']==i['delivery_snapshots']
def seconds(a,b):
    return round((t(b)-t(a)).total_seconds(),6) if a and b else None
assert d['summary']['wall_time_seconds']==seconds(d['run']['started_at'],d['run']['ended_at'])
for key,source,idkey,begin,end in [('message_response_seconds','messages','message_order','sent_at','responded_at'),('delivery_elapsed_seconds','deliveries','delivery_id','started_at','finished_at'),('stage_attempt_elapsed_seconds','stage_attempts','attempt_id','started_at','finished_at')]:
    computed={x[idkey]:seconds(x[begin],x[end]) for x in d[source]}
    assert all(x['seconds']==computed[x[idkey]] for x in d['summary'][key])
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
intervals=sorted((t(x['submitted_at']),t(x['finished_at'] or d['run']['ended_at'])) for x in d['stage_attempts'] if x['task_id'] and x['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert d['summary']['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in merged),6)
lookup={(x['session_id'],x['turn_id'],x['call_id']):x for x in idx}
for a in d['stage_attempts']:
    params=a['parameters'];ref=params.get('tool_event_ref')
    if ref:
        key=tuple(ref[k] for k in ['session_id','turn_id','call_id']);assert key in lookup
        assert ref['scope'] in ['stage_command','command_container','action_sequence']
        event=lookup[key]
        if 'command_interval' in params:
            for k in ['submitted_at','started_at','finished_at','result_observed_at','command']:
                assert params['command_interval'][k]==event[k], (a['attempt_id'],k)
            assert params['command_interval']['shell_exit_code']==event['exit_code']
    for action in params.get('actions',[]):
        assert tuple(action[k] for k in ['session_id','turn_id','call_id']) in lookup
    for command in params.get('command_intervals',[]):
        matches=[x for x in idx if x['command']==command['command'] and x['submitted_at']==command['submitted_at']]
        assert len(matches)==1
        for field in ['submitted_at','started_at','finished_at','result_observed_at']:
            assert command[field]==matches[0][field]
for a in d['stage_attempts']:
    if a['task_id'] and a['stage']!='ab.baseline_compile':
        assert a['source_snapshot']==d['deliveries'][0]['source_snapshot']
for delivery in d['deliveries']:
    assert any(e['origin']=='collector' and (r/e['path']).resolve()==Path(i['ariadne_execution_file']).resolve() for e in delivery['evidence'])
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as validate_complete, make_validator
original_messages=json.loads((r/'evidences/messages.json').read_text())
event_index=json.loads((r/'collection/tool-events.json').read_text())
validate_complete(d,make_validator(schema),i['run'],{x['message_order']:x for x in original_messages},s,r,event_index=event_index)
shared={'validator':'run_scripts.collector.collect.validate','full_validation':'passed','includes':['schema','run_and_message_identity','delivery_windows_and_stage_references','all_requirement_checks','facts_and_summary','operational_wait_facts','completion_mode','all_evidence_paths_and_locators','outer_ariadne_execution_verified_against_raw_archive','all_local_attempt_timing_and_scope'],'checked_output':str(p.relative_to(r))}
(v/'shared-validation-report.json').write_text(json.dumps(shared,ensure_ascii=False,indent=2)+'\n')
report={'schema_valid':True,'full_runner_collection_validation_passed':True,'run_identity_matches':True,'archived_input_metadata_matches':True,'all_declared_messages_deliveries_requirements_present':True,'ids_references_and_runtime_timestamps_valid':True,'summary_covers_every_message_delivery_attempt':True,'summary_values_recomputed_and_match':True,'collector_evidence_files_all_under_verification':True,'runtime_evidence_not_collector_outputs_or_navigation_index':True,'evidence_references_checked':len(verified),'raw_tool_calls':len(raw_calls),'all_raw_tool_calls_indexed':True,'all_stage_tool_event_refs_and_command_intervals_match':True,'no_duplicate_platform_attempts_or_model_usage':True,'candidate_file':str(p.relative_to(r))}
(v/'collection-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
