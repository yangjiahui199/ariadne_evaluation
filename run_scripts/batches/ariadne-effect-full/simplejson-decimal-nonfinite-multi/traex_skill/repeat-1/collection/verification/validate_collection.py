import json
from pathlib import Path
import jsonschema
from datetime import datetime

HERE=Path.cwd()
BASE=HERE.parents[1]
cfg=json.loads((BASE/'collection/collect-input.json').read_text())
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
rules=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
def unique(pairs):
    d={}
    for k,v in pairs:
        assert k not in d, 'duplicate key '+k
        d[k]=v
    return d
def forbid(value):
    raise ValueError('Nonfinite JSON literal '+value)
r=json.loads(Path(cfg['output_file']).read_text(),object_pairs_hook=unique,parse_constant=forbid)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(r)
assert r['run']==cfg['run']
assert [m['message_order'] for m in r['messages']]==list(range(1,10))
messages=json.loads((BASE/'evidences/messages.json').read_text())
for m,original in zip(r['messages'],messages):
    for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at'):assert m[k]==original[k]
for prev,m in zip(r['messages'],r['messages'][1:]):assert m['received_at']>=prev['turn_ended_at']
deliveries={d['delivery_id']:d for d in r['deliveries']}
assert set(deliveries)=={d['delivery_id'] for d in rules['deliveries']}
attempts={a['attempt_id']:a for a in r['stage_attempts']}
assert len(attempts)==len(r['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))==6
for rule in rules['deliveries']:
    d=deliveries[rule['delivery_id']];m=messages[rule['message_orders'][0]-1]
    assert d['window_opened_at']==m['received_at']
    assert d['cutoff_at']==(cfg['run']['ended_at'] if rule['delivery_id']=='final-release' else m['turn_ended_at'])
    assert d['snapshot_at']<=d['cutoff_at']
    if d['finished_at']:assert d['window_opened_at']<=d['finished_at']<=d['cutoff_at']
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id']
        else:
            assert a['delivery_id']!=d['delivery_id']
            assert a['source_snapshot']==d['source_snapshot']
            assert a['result_observed_at']<=ref['reused_at']<=d['cutoff_at']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
expected={(d['delivery_id'],rid) for d in rules['deliveries'] for rid in d['requirement_ids']}
assert {(c['delivery_id'],c['requirement_id']) for c in r['requirement_checks']}==expected
for c in r['requirement_checks']:assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
for a in attempts.values():
    if a['delivery_id']:
        d=deliveries[a['delivery_id']]
        for k in ('submitted_at','result_observed_at'):
            if a[k]:assert d['window_opened_at']<=a[k]<=d['cutoff_at'],(a['attempt_id'],k)
    ts=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert ts==sorted(ts),a['attempt_id']
    if a['stage']=='ab.baseline_compile':assert a['source_snapshot']!=deliveries['final-release']['source_snapshot']
for t in r['ab_cd_wait_traces']:
    a=attempts[t['attempt_id']]
    assert t['task_id']==a['task_id'] and t['stage']==a['stage']
    ids=[w['wait_id'] for w in t['waits']];assert len(ids)==len(set(ids))
    for w in t['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['execution_status']=='completed'
        assert w['started_at'] is None and w['finished_at'] is None
keys=[(u['session_id'],u['call_id']) for u in r['model_usage']]
assert len(keys)==len(set(keys))==344
assert r['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in r['model_usage'])
refs=0
line_counts={}
def check_evidence(x):
    global refs
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=Path(x['path'])
            assert not p.is_absolute(),x['path']
            p=BASE/p;assert p.exists(),x['path']
            if x['origin']=='run':assert p.is_relative_to(BASE/'evidences'),('non-runtime evidence marked as runtime',x['path'])
            if x['origin']=='collector':assert p.is_relative_to(HERE)
            if x['path'].endswith('.jsonl') and x['locator'] and x['locator'].startswith('line '):
                if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                n=int(x['locator'].split()[1]);assert 1<=n<=line_counts[p]
            refs+=1
        else:
            for v in x.values():check_evidence(v)
    elif isinstance(x,list):
        for v in x:check_evidence(v)
check_evidence(r)
log={'schema_validation':'passed','duplicate_keys_and_nonfinite_literals':'passed','run_and_message_timestamps':'passed','delivery_windows_and_snapshots':'passed','attempt_ids_and_references':'passed','task_deduplication':'passed','wait_trace_bounds':'passed','token_deduplication_and_total':'passed','evidence_paths_and_line_locations':'passed','evidence_origin_boundaries':'passed','evidence_references_checked':refs,'deliveries':len(deliveries),'stage_attempts':len(attempts),'requirement_checks':len(r['requirement_checks']),'model_usage_records':len(keys)}
(HERE/'validation.log').write_text(json.dumps(log,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(log,ensure_ascii=False,indent=2))
