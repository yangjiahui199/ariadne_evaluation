import collections
import datetime as dt
import json
from pathlib import Path
import sys

V=Path(__file__).resolve().parent
B=V.parent.parent
sys.path.insert(0,str(V/'validator-deps'))
import jsonschema

def no_duplicates(pairs):
    out={}
    for k,v in pairs:
        if k in out:
            raise ValueError('duplicate JSON key: '+k)
        out[k]=v
    return out

obj=json.loads((V/'candidate.json').read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
errors=[{'path':list(e.path),'message':e.message} for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(obj)]
assert not errors,errors

def date(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def unique(rows,key):
    vals=[r[key] for r in rows]
    assert len(vals)==len(set(vals)),key
    return {r[key]:r for r in rows}

deliveries=unique(obj['deliveries'],'delivery_id')
attempts=unique(obj['stage_attempts'],'attempt_id')
unique(obj['messages'],'message_order')
assert [m['message_order'] for m in obj['messages']]==list(range(1,10))
expected=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert set(deliveries)=={d['delivery_id'] for d in expected['deliveries']}
assert {(r['delivery_id'],r['requirement_id']) for r in obj['requirement_checks']}=={(d['delivery_id'],rid) for d in expected['deliveries'] for rid in d['requirement_ids']}
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))==6
for d in deliveries.values():
    assert date(d['window_opened_at'])<=date(d['cutoff_at'])<=date(obj['run']['ended_at'])
    assert not d['finished_at'] or date(d['window_opened_at'])<=date(d['finished_at'])<=date(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        a=attempts[ref['attempt_id']]
        assert (a['delivery_id']==d['delivery_id'])==(ref['use']=='current')
for a in attempts.values():
    assert not a['delivery_id'] or a['delivery_id'] in deliveries
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:
            assert date(obj['run']['started_at'])<=date(a[k])<=date(obj['run']['ended_at']),(a['attempt_id'],k)
    if a['started_at'] and a['finished_at']:
        assert date(a['started_at'])<=date(a['finished_at'])
    if a['task_id']:
        assert date(a['submitted_at'])<=date(a['started_at'])<=date(a['finished_at'])<=date(a['result_observed_at'])
for r in obj['requirement_checks']:
    assert r['source_snapshot']==deliveries[r['delivery_id']]['source_snapshot']
for r in obj['ab_cd_wait_traces']:
    a=attempts[r['attempt_id']]
    assert a['task_id']==r['task_id'] and a['stage']==r['stage']
    unique(r['waits'],'wait_id')
    for w in r['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
usage=[(u['session_id'],u['call_id']) for u in obj['model_usage']]
assert len(usage)==len(set(usage))
assert obj['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']

evidence_count=0
paths=set()
def check_evidence(x):
    global evidence_count
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():
            p=Path(x['path'])
            assert (p if p.is_absolute() else B/p).is_file() or (B/p).is_dir(),x['path']
            resolved=(p if p.is_absolute() else B/p).resolve()
            expected_root=B/'evidences' if x['origin']=='run' else V
            assert resolved.is_relative_to(expected_root.resolve()),x
            paths.add(x['path']);evidence_count+=1
        for v in x.values():
            check_evidence(v)
    elif isinstance(x,list):
        for v in x:
            check_evidence(v)
check_evidence(obj)
report=dict(schema_errors=errors,duplicate_keys=False,reference_errors=[],time_association_errors=[],evidence_path_errors=[],evidence_references_checked=evidence_count,distinct_evidence_paths=len(paths),records=dict(messages=len(obj['messages']),deliveries=len(deliveries),stage_attempts=len(attempts),requirements=len(obj['requirement_checks']),platform_tasks=len(tasks),model_usage_calls=len(usage)),independent_verification=json.loads((V/'verification-results.json').read_text()),stage_status_counts=dict(collections.Counter(a['status'] for a in attempts.values())),scoring_performed=False,completion_marker_created=False)
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='independent_verification'},ensure_ascii=False))
