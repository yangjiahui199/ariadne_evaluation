import json,re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
import jsonschema
from evidence_helpers import RUN,INPUT,raw,RECORDS

def strict(p):
    def pairs(xs):
        out={}
        for k,v in xs:
            assert k not in out, 'duplicate key: '+k
            out[k]=v
        return out
    return json.loads(Path(p).read_text(),object_pairs_hook=pairs,parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def sec(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
output=Path(INPUT['output_file']);x=strict(output)
schema=strict(Path(INPUT['case_root'])/'evaluation/collected.schema.json')
errors=[{'path':list(e.path),'message':e.message} for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(x)]
assert not errors,errors
case=strict(Path(INPUT['case_root'])/'case.json');criteria=strict(Path(INPUT['case_root'])/'evaluation/scoring.json')
assert x['run']==INPUT['run']
archived_input=strict(RUN/'evidences/collect-input.json')
assert archived_input['run']==INPUT['run']
assert archived_input['delivery_snapshots']==INPUT['delivery_snapshots']
assert {m['message_order'] for m in x['messages']}=={m['order'] for m in case['messages']}
assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in criteria['deliveries']}
attempts={a['attempt_id']:a for a in x['stage_attempts']};assert len(attempts)==len(x['stage_attempts'])
task_ids=[a['task_id'] for a in attempts.values() if a['task_id']];assert len(task_ids)==len(set(task_ids))
for d,c in zip(x['deliveries'],criteria['deliveries']):
    assert len(d['stage_refs'])==len({r['attempt_id'] for r in d['stage_refs']})
    assert all(r['attempt_id'] in attempts for r in d['stage_refs'])
    checks=[r for r in x['requirement_checks'] if r['delivery_id']==d['delivery_id']]
    assert {r['requirement_id'] for r in checks}==set(c['requirement_ids'])
    assert len(checks)==len(c['requirement_ids'])
    assert all(r['source_snapshot']==d['source_snapshot'] for r in checks)
    assert d['window_opened_at']==x['run']['started_at'] and d['cutoff_at']==x['run']['ended_at']
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for a in attempts.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(a[k])<=dt(x['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
recordkeys={(r['session_id'],r['turn_id'],r['call_id']):r for r in RECORDS}
local_timing_audit=[]
for a in attempts.values():
    if a['task_id'] is not None:continue
    ref=a['parameters'].get('tool_event_ref') or a['parameters'].get('command_container_ref')
    assert ref,'missing local action association: '+a['attempt_id']
    r=recordkeys[(ref['session_id'],ref['turn_id'],ref['call_id'])]
    scope=ref['scope']
    if scope=='command_container':
        assert a['started_at'] is None and a['finished_at'] is None,'mixed/complex command cannot supply exact stage timing: '+a['attempt_id']
        interval=a['parameters']['command_interval']
        assert interval=={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        assert a['submitted_at']==r['submitted_at'] and a['result_observed_at']==r['result_observed_at']
    elif scope=='stage_command':
        assert r['name']=='Bash' and '<<' not in r['command'],'complex script requires command_container: '+a['attempt_id']
        assert not re.search(r'\b(python[0-9]*|git\s+status)\b',r['command']),'multiple business actions require command_container: '+a['attempt_id']
        if re.search(r'\b(gofmt|vet)\b',r['command']):
            assert a['stage']=='ci.unit_test' and a['parameters'].get('timing_definition')
            assert a['parameters']['go_test_subcommand_interval']=={'started_at':None,'finished_at':None}
        assert all(a[k]==r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'])
        # 核验的是命令执行事件的真实毫秒字段，不能仅凭索引存在时间就通过。
        for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
            expected=[]
            for e in r['evidence'].get(field,[]):
                actual=raw(e['path'],e['line']);p=actual['payload']
                assert p['type']=='item_completed' and p['item']['type']=='CommandExecution'
                assert p['item']['id']==r['call_id']
                assert p['thread_id']==r['session_id'] and p['turn_id']==r['turn_id']
                expected.append(p[key])
            assert expected and all(dt(a[field]).timestamp()==value/1000 for value in expected)
    else:
        assert scope=='action_sequence'
        assert len(a['parameters'].get('action_refs',[]))>1
        assert a['parameters'].get('boundary_definition')
    local_timing_audit.append({'attempt_id':a['attempt_id'],'scope':scope,'timing_valid':True,'has_exact_stage_interval':a['started_at'] is not None and a['finished_at'] is not None})
for t in x['ab_cd_wait_traces']:
    a=attempts[t['attempt_id']];assert a['task_id']==t['task_id'] and a['stage']==t['stage']
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
usagekeys=[(u['session_id'],u['call_id']) for u in x['model_usage']];assert len(usagekeys)==len(set(usagekeys))
for u in x['model_usage']:
    e=u['evidence'][0];n=int(re.search(r'\bL(\d+)',e['locator']).group(1));p=raw(e['path'],n)['payload']
    assert p['session_id']==u['session_id'] and p['turn_id']+'/'+p['response_id']==u['call_id']
    for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert p['usage'][k]==u[k]
s=x['summary'];assert s['wall_time_seconds']==sec(x['run']['started_at'],x['run']['ended_at'])
assert s['message_response_seconds']==[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in x['messages']]
assert s['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in x['deliveries']]
assert s['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]
assert s['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
assert s['token_usage_complete']==strict(output.parent/'usage-audit.json')['usage_complete']
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) or dt(x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert s['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),6)
@lru_cache(None)
def linecount(p):return len(Path(p).read_text().splitlines())
evidence_count=0;tool_refs=0;collector_evidence_count=0
def walk(v):
    global evidence_count,tool_refs,collector_evidence_count
    if isinstance(v,dict):
        if set(v)=={'path','locator','origin','note'}:
            p=Path(v['path']);p=p if p.is_absolute() else RUN/p
            assert p.is_file() and v['locator'], 'evidence must reference an actual file: '+str(p)
            if v['origin']=='collector':
                assert p.resolve().is_relative_to(Path(INPUT['verification_dir']).resolve()), 'independent evidence must be under verification: '+str(p)
                collector_evidence_count+=1
            else:
                assert p.resolve().is_relative_to(RUN.resolve()), 'run evidence must belong to this run: '+str(p)
                assert not p.resolve().is_relative_to(Path(INPUT['verification_dir']).resolve()), 'collector output must not be labeled run evidence: '+str(p)
            assert v['path']!='collection/tool-events.json'
            if p.is_file():
                for a,b in re.findall(r'\bL(\d+)(?:-L(\d+))?',v['locator']):assert int(a)<=linecount(str(p)) and (not b or int(b)<=linecount(str(p)))
            evidence_count+=1
        if set(v)=={'session_id','turn_id','call_id','scope'}:
            assert v['scope'] in ['stage_command','command_container','action_sequence']
            r=recordkeys[(v['session_id'],v['turn_id'],v['call_id'])];se=r['evidence']['submitted_at'][0]
            actual=raw(se['path'],se['line']);assert actual['payload']['call_id']==v['call_id']
            assert actual['timestamp']==r['submitted_at'];tool_refs+=1
        for z in v.values():walk(z)
    elif isinstance(v,list):
        for z in v:walk(z)
walk(x)
audit={'schema_valid':True,'format_checks':True,'duplicate_keys_absent':True,'nonfinite_numbers_absent':True,
       'run_metadata_preserved':True,'all_planned_messages_present':True,'all_declared_deliveries_present':True,
       'all_declared_requirement_checks_present':True,'attempt_ids_and_references_valid':True,'platform_tasks_deduplicated':True,
       'candidate_bound_requirement_checks':True,'time_and_wait_bounds_valid':True,'summaries_recomputed_and_matched':True,
       'usage_matches_raw_per_call_records':True,'evidence_paths_and_line_locators_valid':True,'tool_refs_match_raw_calls':True,
       'tool_index_not_runtime_evidence':True,'all_evidence_references_are_files':True,'independent_evidence_within_verification':True,
       'run_evidence_within_this_run':True,'archived_runner_metadata_matches_input':True,
       'local_stage_timing_scope_checked':True,'mixed_command_intervals_not_exact_stage_timing':True,
       'evidence_count':evidence_count,'tool_event_ref_count':tool_refs,'collector_evidence_count':collector_evidence_count,
       'messages':len(x['messages']),'deliveries':len(x['deliveries']),'requirement_checks':len(x['requirement_checks']),
       'stage_attempts':len(x['stage_attempts']),'platform_tasks':len(task_ids),'model_usage_records':len(x['model_usage'])}
(output.parent/'validation.log').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
(output.parent/'local-timing-validation.json').write_text(json.dumps(local_timing_audit,ensure_ascii=False,indent=2)+'\n')
(output.parent/'schema-validation.json').write_text(json.dumps({'schema':'case_snapshot/evaluation/collected.schema.json','output_file':str(output.relative_to(RUN)), 'validator':'jsonschema.Draft202012Validator + FormatChecker','errors':errors,'valid':True},ensure_ascii=False,indent=2)+'\n')
print(json.dumps(audit,ensure_ascii=False,indent=2))
