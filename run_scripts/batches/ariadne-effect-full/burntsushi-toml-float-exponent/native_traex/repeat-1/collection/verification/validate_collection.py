import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import jsonschema

V=Path(__file__).resolve().parent
B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
runtime_roots=[(B/s['path']).resolve() for s in I['sources']]
def unique_object(pairs):
    result={}
    for key,value in pairs:
        assert key not in result, 'duplicate JSON key '+key
        result[key]=value
    return result
out=json.loads(Path(I['output_file']).read_text(),object_pairs_hook=unique_object,
               parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run']==I['run']
score=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert [d['delivery_id'] for d in out['deliveries']]==[d['delivery_id'] for d in score['deliveries']]
ids=[a['attempt_id'] for a in out['stage_attempts']]
assert len(ids)==len(set(ids))
attempts={a['attempt_id']:a for a in out['stage_attempts']}
task_ids=[a['task_id'] for a in out['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))==6
for d in out['deliveries']:
    assert d['window_opened_at']==I['run']['started_at']
    assert d['cutoff_at']==I['run']['ended_at']
    assert d['snapshot_at']==I['delivery_snapshots'][0]['snapshot_at']
    assert len(d['stage_refs'])==len(ids)
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use']=='current' and ref['reused_at'] is None
for a in out['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key] is not None:
            assert dt.datetime.fromisoformat(a[key])<=dt.datetime.fromisoformat(I['run']['ended_at'])
    if a['started_at'] and a['finished_at']:
        assert a['started_at']<=a['finished_at']
    if a['task_id']:
        assert a['submitted_at']<=a['started_at']<=a['finished_at']<=a['result_observed_at']
waitids=[]
for trace in out['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert (trace['task_id'],trace['stage'])==(a['task_id'],a['stage'])
    for w in trace['waits']:
        waitids.append(w['wait_id'])
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
assert len(waitids)==len(set(waitids))==92
expected={(d['delivery_id'],rid) for d in score['deliveries'] for rid in d['requirement_ids']}
actual={(c['delivery_id'],c['requirement_id']) for c in out['requirement_checks']}
assert expected==actual and len(actual)==len(out['requirement_checks'])
keys=[(u['session_id'],u['call_id']) for u in out['model_usage']]
assert len(keys)==len(set(keys))==158
assert out['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
evidence_count=0
paths=set()
line_counts={}
def check_evidence(obj):
    global evidence_count
    if isinstance(obj,dict):
        if 'path' in obj and 'origin' in obj:
            evidence_count+=1
            p=Path(obj['path'])
            if not p.is_absolute():p=B/p
            p=p.resolve()
            assert p.is_file(),str(p)
            if obj['origin']=='collector':
                assert p.is_relative_to(V)
            else:
                assert any(p==root or p.is_relative_to(root) for root in runtime_roots), 'non-runtime evidence marked as runtime: '+str(p)
            paths.add(str(p.relative_to(B)))
            loc=obj['locator'] or ''
            match=re.fullmatch(r'line (\d+)',loc)
            if match:
                if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                assert 1<=int(match[1])<=line_counts[p]
        for value in obj.values():check_evidence(value)
    elif isinstance(obj,list):
        for value in obj:check_evidence(value)
check_evidence(out)
inspection=json.loads((V/'logs/source-inspection.json').read_text())
for name,root in [('candidate_manifest',B/I['delivery_snapshots'][0]['path']),
                  ('baseline_manifest',B/'case_snapshot/setups/toml')]:
    current={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
    assert current==inspection[name], 'original snapshot content changed'
assert inspection['changes']=={'added':['encode_float_exponent_test.go'],'removed':[],'modified':['encode.go']}
report={'schema_valid':True,'single_json_object':True,'duplicate_keys':False,
        'run_identity_and_message_sources_checked':True,'id_references_and_times_valid':True,
        'evidence_origin_boundaries_valid':True,
        'evidence_references_checked':evidence_count,'unique_evidence_files':len(paths),
        'attempt_count':len(ids),'platform_task_count':len(task_ids),'wait_event_count':len(waitids),
        'model_call_count':len(keys),'original_snapshot_hashes_unchanged':True,
        'evidence_paths':sorted(paths)}
(V/'logs/collection-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='evidence_paths'},ensure_ascii=False))
