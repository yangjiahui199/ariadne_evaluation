import json
from datetime import datetime
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
inp=json.loads((B/'collection/collect-input.json').read_text())
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate JSON key '+k)
        out[k]=v
    return out
out=json.loads(Path(inp['output_file']).read_text(),object_pairs_hook=unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run']==inp['run']
aid={a['attempt_id']:a for a in out['stage_attempts']}
assert len(aid)==len(out['stage_attempts'])
tasks=[a['task_id'] for a in aid.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
start,end=dt(out['run']['started_at']),dt(out['run']['ended_at'])
for a in aid.values():
    ts=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(start<=t<=end for t in ts),(a['attempt_id'],ts)
    assert ts==sorted(ts),(a['attempt_id'],ts)
    assert a['status'] not in ['passed','failed'] or a['evidence']
for d in out['deliveries']:
    assert dt(d['cutoff_at'])<=end
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    assert d['source_snapshot']
    for r in d['stage_refs']:assert r['attempt_id'] in aid
for w in out['ab_cd_wait_traces']:
    a=aid[w['attempt_id']]
    assert w['stage']==a['stage'] and w['task_id']==a['task_id']
    for e in w['waits']:
        if e['lower_bound_seconds'] is not None and e['upper_bound_seconds'] is not None:
            assert e['lower_bound_seconds']<=e['upper_bound_seconds']
keys=[(u['session_id'],u['call_id']) for u in out['model_usage']]
assert len(keys)==len(set(keys))
assert sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])==out['summary']['total_tokens']
expected=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids']
assert sorted(c['requirement_id'] for c in out['requirement_checks'])==sorted(expected)
evidence_count=0
def scan(v):
    global evidence_count
    if isinstance(v,dict):
        if set(v)=={'path','locator','origin','note'}:
            p=Path(v['path'])
            assert not p.is_absolute(),v
            assert (B/p).exists(),v
            assert v['origin']!='collector' or str(p).startswith('collection/verification/'),v
            assert v['origin']!='run' or str(p).startswith('evidences/'),v
            evidence_count+=1
        else:
            for val in v.values():scan(val)
    elif isinstance(v,list):
        for val in v:scan(val)
scan(out)
print(json.dumps({'schema_valid':True,'references_valid':True,'timing_valid':True,'evidence_paths_valid':True,
                  'stage_attempts':len(aid),'platform_tasks':len(tasks),'requirement_checks':len(expected),
                  'evidence_references':evidence_count,'model_usage_records':len(keys)},indent=2))
