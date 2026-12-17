from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
sys.path.insert(0, str(HERE / 'schema-validator'))
import jsonschema

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result

data = json.loads((HERE / 'candidate.json').read_text(), object_pairs_hook=unique_pairs,
                  parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
scoring = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
assert data['run'] == inp['run']
start = datetime.fromisoformat(data['run']['started_at'].replace('Z', '+00:00'))
end = datetime.fromisoformat(data['run']['ended_at'].replace('Z', '+00:00'))

def check_times(obj):
    if isinstance(obj, dict):
        for k,v in obj.items():
            if k.endswith('_at') and isinstance(v,str) and v.endswith('Z'):
                t=datetime.fromisoformat(v.replace('Z','+00:00'))
                assert start<=t<=end, (k,v)
            check_times(v)
    elif isinstance(obj,list):
        for v in obj:
            check_times(v)

check_times(data)
attempts = {a['attempt_id']:a for a in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
for d in data['deliveries']:
    for r in d['stage_refs']:
        assert r['attempt_id'] in attempts
        assert r['use']=='current' and r['reused_at'] is None
        assert attempts[r['attempt_id']]['delivery_id']==d['delivery_id']
    assert d['cutoff_at']==data['run']['ended_at']
    assert d['window_opened_at']==data['run']['started_at']

assert {(r['delivery_id'],r['requirement_id']) for r in data['requirement_checks']}=={
    (d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
assert len(data['requirement_checks'])==8
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
wait_ids=set()
for trace in data['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert (trace['task_id'],trace['stage'])==(a['task_id'],a['stage'])
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']

platform={a['stage']:a for a in attempts.values() if a['task_id']}
assert platform['ci.compile']['artifact_id']==platform['ci.deploy']['artifact_id']==platform['ci.functional_test']['artifact_id']==platform['ab']['artifact_id']==platform['cd']['artifact_id']==data['deliveries'][0]['artifact_id']
assert platform['ci.deploy']['deployment_id']==platform['ci.functional_test']['deployment_id']
assert platform['ab']['parameters']['baseline']!=platform['ab']['artifact_id']
for a in attempts.values():
    if a['started_at'] and a['finished_at']:
        assert a['started_at']<=a['finished_at']
    if a['finished_at'] and a['result_observed_at']:
        assert datetime.fromisoformat(a['finished_at'].replace('Z','+00:00'))<=datetime.fromisoformat(a['result_observed_at'].replace('Z','+00:00'))

def evidence_check(obj):
    if isinstance(obj,dict):
        for e in obj.get('evidence',[]):
            p=Path(e['path'])
            assert not p.is_absolute(), p
            assert (RUN/p).exists(), p
            if e['origin']=='collector':
                assert str(p).startswith('collection/verification/')
            elif e['origin']=='run':
                runtime_roots = [(RUN / source['path']).resolve() for source in inp['sources']]
                assert any((RUN / p).resolve().is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime', p)
        for v in obj.values():
            evidence_check(v)
    elif isinstance(obj,list):
        for v in obj:
            evidence_check(v)

evidence_check(data)
inspection=json.loads((HERE/'snapshot-inspection.json').read_text())
for f,h in inspection['snapshot_file_hashes'].items():
    assert hashlib.sha256((RUN/'evidences/delivery-snapshots/jp-jsonl'/f).read_bytes()).hexdigest()==h

print(json.dumps({'schema_validation':'passed','unique_ids_and_references':'passed','run_and_message_timestamps':'passed',
                  'time_bounds':'passed','evidence_paths':'passed','evidence_origin_boundaries':'passed','candidate_artifact_chain':'passed',
                  'original_snapshot_hashes_unchanged':'passed','json_object_count':1,
                  'stage_attempts':len(attempts),'platform_tasks':len(tasks),'wait_events':len(wait_ids),
                  'token_call_records':len(data['model_usage']),'requirement_checks':len(data['requirement_checks'])},indent=2))
