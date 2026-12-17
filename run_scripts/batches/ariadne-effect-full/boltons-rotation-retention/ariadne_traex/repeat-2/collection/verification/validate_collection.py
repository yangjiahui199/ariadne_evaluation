import json, hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter
import jsonschema

OUT=Path(__file__).resolve().parent
BASE=OUT.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
def no_duplicates(items):
    out={}
    for k,v in items:
        assert k not in out,f'duplicate JSON key: {k}'
        out[k]=v
    return out
data=json.loads(Path(inp['output_file']).read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run']==inp['run']
attempts={a['attempt_id']:a for a in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
platform_ids=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(platform_ids)==len(set(platform_ids))==6
expected_tasks={json.loads(f.read_text())['id'] for f in (BASE/'evidences/dev-sim-data/tasks').rglob('task.json')}
assert set(platform_ids)==expected_tasks
for delivery in data['deliveries']:
    for ref in delivery['stage_refs']:assert ref['attempt_id'] in attempts
    assert delivery['window_opened_at']==data['run']['started_at']
    assert delivery['cutoff_at']==data['run']['ended_at']
    assert delivery['snapshot_at']==inp['delivery_snapshots'][0]['snapshot_at']
for w in data['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']]
    assert a['task_id']==w['task_id'] and a['stage']==w['stage']
    assert len({x['wait_id'] for x in w['waits']})==len(w['waits'])
    for x in w['waits']:
        if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
usagekeys=[(u['session_id'],u['call_id']) for u in data['model_usage']]
assert len(usagekeys)==len(set(usagekeys))
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
def time(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
for a in attempts.values():
    times=[time(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert times==sorted(times),(a['attempt_id'],times)
    assert all(time(data['run']['started_at'])<=t<=time(data['run']['ended_at']) for t in times)
evidence_count=0
def inspect(obj):
    global evidence_count
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            f=Path(obj['path'])
            assert not f.is_absolute(),obj['path']
            assert (BASE/f).exists(),obj['path']
            if obj['origin']=='collector':assert str(f).startswith('collection/verification/')
            if obj['origin']=='run':
                assert (BASE/f).resolve().is_relative_to((BASE/'evidences').resolve()),f'non-runtime evidence marked as runtime: {obj["path"]}'
            evidence_count+=1
        else:
            for value in obj.values():inspect(value)
    elif isinstance(obj,list):
        for value in obj:inspect(value)
inspect(data)
scope=json.loads((OUT/'scope_inspection.json').read_text())
for p,sha in scope['candidate_file_sha256'].items():
    assert hashlib.sha256((BASE/inp['delivery_snapshots'][0]['path']/p).read_bytes()).hexdigest()==sha
result=dict(schema='valid',run_identity='matches_runner',unique_attempt_ids=True,unique_task_ids=True,unique_usage_ids=True,stage_references='valid',time_associations='valid',evidence_paths='exist',evidence_origins='match_source_paths',original_delivery_file_hashes='unchanged',evidence_references=evidence_count,stage_counts=dict(Counter(a['stage'] for a in attempts.values())),usage_calls=len(data['model_usage']),token_usage_complete=data['summary']['token_usage_complete'])
(OUT/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
