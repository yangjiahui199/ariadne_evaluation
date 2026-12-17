import json
from pathlib import Path
from datetime import datetime
import jsonschema

V=Path(__file__).resolve().parent;R=V.parent.parent
input_data=json.loads((R/'collection/collect-input.json').read_text())
p=Path(input_data['output_file'])

def no_duplicate_keys(items):
    d={}
    for k,v in items:
        if k in d: raise ValueError('duplicate JSON key: '+k)
        d[k]=v
    return d

x=json.loads(p.read_text(),object_pairs_hook=no_duplicate_keys,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run']==input_data['run']
assert len(x['deliveries'])==1
attempts={a['attempt_id']:a for a in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))==6
cutoff=datetime.fromisoformat(x['run']['ended_at'].replace('Z','+00:00'))
def time(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
for a in attempts.values():
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert time(a[key])<=cutoff
    if a['submitted_at'] and a['started_at']:assert time(a['submitted_at'])<=time(a['started_at'])
    if a['started_at'] and a['finished_at']:assert time(a['started_at'])<=time(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert time(a['finished_at'])<=time(a['result_observed_at'])
for d in x['deliveries']:
    assert d['cutoff_at']==x['run']['ended_at']
    assert len(d['stage_refs'])==len(attempts)
    for s in d['stage_refs']:assert s['attempt_id'] in attempts
for t in x['ab_cd_wait_traces']:
    a=attempts[t['attempt_id']]
    assert (t['task_id'],t['stage'])==(a['task_id'],a['stage'])
    for w in t['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
expected=set(json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids'])
assert {q['requirement_id'] for q in x['requirement_checks']}==expected
paths=set()
runtime_sources=[(R/s['path']).resolve() for s in input_data['sources']]
def walk(v):
    if isinstance(v,dict):
        if set(v)=={'path','locator','origin','note'}:
            paths.add(v['path']); path=Path(v['path']); assert (path if path.is_absolute() else R/path).exists(),v
            if v['origin']=='collector':assert v['path'].startswith('collection/verification/')
            if v['origin']=='run':
                resolved=(path if path.is_absolute() else R/path).resolve()
                assert any(resolved==source or resolved.is_relative_to(source) for source in runtime_sources), 'non-runtime evidence marked as runtime: '+str(resolved)
        for item in v.values():walk(item)
    elif isinstance(v,list):
        for item in v:walk(item)
walk(x)
report={'json_schema':'passed','unique_ids_and_references':'passed','run_identity_and_time_associations':'passed','evidence_paths':'passed','evidence_origins':'passed','evidence_path_count':len(paths),'required_requirement_coverage':'passed','token_dedup_and_totals':'passed','attempt_count':len(attempts),'platform_task_count':len(tasks),'wait_event_count':sum(len(t['waits']) for t in x['ab_cd_wait_traces']),'model_usage_count':len(x['model_usage']),'note':'仅验证收集文件的 schema、关联、证据路径和来源；不评分，不写完成标志。'}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
