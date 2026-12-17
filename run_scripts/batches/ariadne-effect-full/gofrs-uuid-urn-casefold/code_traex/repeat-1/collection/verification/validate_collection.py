from pathlib import Path
import datetime
import json
import re
import jsonschema

HERE=Path(__file__).resolve().parent
RUN=HERE.parent.parent
inp=json.loads((RUN/'collection/collect-input.json').read_text())
runtime_sources=[(RUN/s['path']).resolve() for s in inp['sources']]
collector_root=Path(inp['verification_dir']).resolve()
def no_duplicates(pairs):
    out={}
    for k,v in pairs:
        if k in out:
            raise ValueError('duplicate key '+k)
        out[k]=v
    return out
x=json.loads((HERE/'candidate.json').read_text(),object_pairs_hook=no_duplicates)
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
ids=[a['attempt_id'] for a in x['stage_attempts']]
assert len(ids)==len(set(ids))
byid={a['attempt_id']:a for a in x['stage_attempts']}
assert len([a['task_id'] for a in x['stage_attempts'] if a['task_id']])==len({a['task_id'] for a in x['stage_attempts'] if a['task_id']})
for d in x['deliveries']:
    assert all(r['attempt_id'] in byid for r in d['stage_refs'])
wait_ids=[]
for t in x['ab_cd_wait_traces']:
    a=byid[t['attempt_id']]
    assert t['task_id']==a['task_id'] and t['stage']==a['stage']
    for w in t['waits']:
        wait_ids.append(w['wait_id'])
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert len(wait_ids)==len(set(wait_ids))
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert {c['requirement_id'] for c in x['requirement_checks']}=={'string_api','unmarshal_api','invalid_rejected','legacy_forms','scope_and_tests'}
missing=[]
refs=0
linecounts={}
def scan(v):
    global refs
    if isinstance(v,dict):
        if {'path','locator','origin','note'}<=v.keys():
            refs+=1
            path=RUN/v['path']
            resolved=path.resolve()
            if v['origin']=='run':
                assert any(resolved==root or resolved.is_relative_to(root) for root in runtime_sources),('non-runtime evidence marked as runtime',path)
            elif v['origin']=='collector':
                assert resolved.is_relative_to(collector_root),('collector evidence outside verification_dir',path)
            if not path.is_file():
                missing.append(str(path))
            else:
                if path not in linecounts:
                    linecounts[path]=sum(1 for _ in path.open())
                for n in re.findall(r'(?:line |lines )(\d+)',v['locator'] or ''):
                    assert int(n)<=linecounts[path],(path,n)
        for q in v.values():scan(q)
    elif isinstance(v,list):
        for q in v:scan(q)
scan(x)
assert not missing,missing
def dt(s):
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
end=dt(x['run']['ended_at'])
for a in x['stage_attempts']:
    times=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert times==sorted(times),(a['attempt_id'],times)
    assert all(t<=end for t in times)
for d in x['deliveries']:
    assert dt(d['window_opened_at'])<=dt(d['started_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])<=end
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
audit=json.loads((HERE/'evidence_audit.json').read_text())
for flow in audit['flow_nodes']:
    session=next(s for s in audit['sessions'] if s['session_id']==flow['thread_id'])
    assert flow['usage']['input_tokens']+flow['usage']['output_tokens']==session['summed_input_output']
platform_ids={a['task_id'] for a in x['stage_attempts'] if a['task_id']}
archived_ids={json.loads(p.read_text())['id'] for p in (RUN/'evidences/dev-sim-data/tasks').rglob('task.json')}
assert platform_ids==archived_ids
report={'schema_validation':'passed','single_json_object':True,'duplicate_keys':False,
    'unique_attempt_ids':True,'unique_platform_tasks':True,'all_archived_platform_tasks_collected':True,
    'unique_usage_calls':True,'flow_and_session_token_totals_match':True,'requirement_ids_match':True,
    'all_evidence_paths_exist':True,'all_checked_line_locators_in_range':True,'evidence_origin_boundaries':'passed',
    'stage_time_order_and_cutoff':'passed','delivery_time_order_and_cutoff':'passed',
    'evidence_references_checked':refs,'attempt_count':len(ids),'usage_count':len(x['model_usage']),
    'wait_event_counts':{t['stage']:len(t['waits']) for t in x['ab_cd_wait_traces']}}
(HERE/'validation_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
