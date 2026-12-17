import json
from datetime import datetime
from pathlib import Path
import jsonschema

here = Path(__file__).resolve().parent
run = here.parent.parent
inp = json.loads((run/'collection/collect-input.json').read_text())
target = Path(inp['output_file'])
duplicates = []
def pairs(items):
    out = {}
    for k, v in items:
        if k in out:
            duplicates.append(k)
        out[k] = v
    return out
x = json.loads(target.read_text(), object_pairs_hook=pairs,
               parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
assert not duplicates
schema = json.loads((run/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
criteria = json.loads((run/'case_snapshot/evaluation/scoring.json').read_text())
def dt(t): return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
assert x['run'] == inp['run']
assert len(x['messages']) == 9
assert [m['message_order'] for m in x['messages']] == list(range(1,10))
original = json.loads((run/'evidences/messages.json').read_text())
for m, o in zip(x['messages'], original):
    for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:
        assert m[k] == o[k]
for a,b in zip(x['messages'],x['messages'][1:]):
    assert dt(a['turn_ended_at']) <= dt(b['sent_at'])
decls = {d['delivery_id']:d for d in criteria['deliveries']}
deliveries = {d['delivery_id']:d for d in x['deliveries']}
assert len(deliveries)==len(x['deliveries'])==7
assert deliveries.keys()==decls.keys()
attempts={s['attempt_id']:s for s in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
tasks=[s['task_id'] for s in x['stage_attempts'] if s['task_id']]
assert len(tasks)==len(set(tasks))==6
for did,d in deliveries.items():
    mo=decls[did]['message_orders'][0]
    assert d['window_opened_at']==original[mo-1]['received_at']
    assert d['cutoff_at']==(inp['run']['ended_at'] if mo==9 else original[mo-1]['turn_ended_at'])
    if d['finished_at']: assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        s=attempts[ref['attempt_id']]
        assert s['delivery_id']==did and ref['use']=='current' and ref['reused_at'] is None
for s in attempts.values():
    if s['delivery_id']:
        d=deliveries[s['delivery_id']]
        for k in ['submitted_at','started_at','finished_at','result_observed_at']:
            if s[k]: assert dt(d['window_opened_at'])<=dt(s[k])<=dt(d['cutoff_at'])
    for a,b in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if s[a] and s[b]:assert dt(s[a])<=dt(s[b]),(s['attempt_id'],a,b)
for trace in x['ab_cd_wait_traces']:
    s=attempts[trace['attempt_id']]
    assert (s['stage'],s['task_id'])==(trace['stage'],trace['task_id'])
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
expected={(d['delivery_id'],r) for d in criteria['deliveries'] for r in d['requirement_ids']}
assert {(c['delivery_id'],c['requirement_id']) for c in x['requirement_checks']}==expected
for c in x['requirement_checks']:
    assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])==x['summary']['total_tokens']
refs=[]
def evidence(v):
    if isinstance(v,dict):
        if {'path','locator','origin','note'}<=v.keys():refs.append(v)
        else:
            for item in v.values():evidence(item)
    elif isinstance(v,list):
        for item in v:evidence(item)
evidence(x)
runtime_roots=[(run/s['path']).resolve() for s in inp['sources']]
for ref in refs:
    path=Path(ref['path'])
    assert not path.is_absolute(),ref
    assert (run/path).exists(),ref
    if ref['origin']=='run':
        assert any((run/path).resolve().is_relative_to(root) for root in runtime_roots),ref
    if ref['origin']=='collector':assert ref['path'].startswith('collection/verification/'),ref
report={'schema_valid':True,'duplicate_keys':0,'run_and_message_times_match_runner':True,
        'delivery_windows_valid':True,'attempt_refs_valid':True,'unique_platform_tasks':6,
        'requirement_pairs_complete':True,'all_evidence_paths_exist':True,
        'evidence_references_checked':len(refs),'evidence_origins_match_source_boundaries':True,'model_usage_unique':True,
        'token_sum_verified':x['summary']['total_tokens'],
        'output_file':str(target)}
(here/'validation-provenance.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
