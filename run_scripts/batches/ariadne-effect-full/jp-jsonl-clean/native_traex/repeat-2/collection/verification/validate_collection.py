import datetime
import json
import pathlib
import sys

V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
sys.path.insert(0,str(V/'validator_lib'))
import jsonschema

def reject_duplicates(pairs):
    out={}
    for key,value in pairs:
        if key in out: raise ValueError('duplicate key '+key)
        out[key]=value
    return out

def reject_constant(value):
    raise ValueError('invalid JSON constant '+value)

source=json.loads((B/'collection/collect-input.json').read_text())
path=pathlib.Path(source['output_file'])
c=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=reject_duplicates,parse_constant=reject_constant)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=list(jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(c))
for e in errors:print('SCHEMA ERROR',list(e.path),e.message)
assert not errors
assert c['run']==source['run']
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert [d['delivery_id'] for d in c['deliveries']]==[d['delivery_id'] for d in scoring['deliveries']]
assert {r['requirement_id'] for r in c['requirement_checks']}==set(scoring['deliveries'][0]['requirement_ids'])
attempts={a['attempt_id']:a for a in c['stage_attempts']}
assert len(attempts)==len(c['stage_attempts'])
assert len({a['task_id'] for a in c['stage_attempts'] if a['task_id']})==len([a for a in c['stage_attempts'] if a['task_id']])
assert len({(u['session_id'],u['call_id']) for u in c['model_usage']})==len(c['model_usage'])
start=datetime.datetime.fromisoformat(c['run']['started_at'].replace('Z','+00:00'))
end=datetime.datetime.fromisoformat(c['run']['ended_at'].replace('Z','+00:00'))
for d in c['deliveries']:
    assert d['window_opened_at']==source['run']['started_at']
    assert d['cutoff_at']==source['run']['ended_at']
    assert len({r['attempt_id'] for r in d['stage_refs']})==len(d['stage_refs'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use']=='current' and ref['reused_at'] is None
for a in attempts.values():
    ordered=[]
    for name in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[name] is not None:
            val=datetime.datetime.fromisoformat(a[name].replace('Z','+00:00'))
            assert start<=val<=end,(a['attempt_id'],name,val)
            ordered.append(val)
    assert ordered==sorted(ordered),a['attempt_id']
    if a['task_id']:
        assert a['status']=='queued' and a['platform_status']=='queued'
        assert all(a[k] is None for k in ['artifact_id','deployment_id','started_at','finished_at','result_observed_at'])
assert c['deliveries'][0]['artifact_id'] is None and c['deliveries'][0]['finished_at'] is None
assert c['completion_interceptions']['coverage']=='unknown'
assert c['completion_interceptions']['events']==[] and c['ab_cd_wait_traces']==[]
evidence_count=0
def walk(x):
    global evidence_count
    if isinstance(x,dict):
        if set(['path','locator','origin','note']).issubset(x):
            p=pathlib.Path(x['path'])
            assert not p.is_absolute(),x
            assert (B/p).is_file(),x
            assert x['locator'] is not None,x
            if x['origin']=='collector': assert p.parts[:2]==('collection','verification'),x
            if x['origin']=='run':
                runtime_roots=[(B/s['path']).resolve() for s in source['sources']]
                assert any((B/p).resolve().is_relative_to(root) for root in runtime_roots),('non-runtime evidence marked as runtime',x)
            if x['path'].endswith('.jsonl') and x['locator'].startswith('line '):
                line=int(x['locator'].split(';')[0].removeprefix('line '))
                assert 1<=line<=len((B/p).read_text().splitlines()),x
            evidence_count+=1
        for value in x.values():walk(value)
    elif isinstance(x,list):
        for value in x:walk(value)
walk(c)
assert c['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage'])
assert c['summary']['wall_time_seconds']==round((end-start).total_seconds(),9)
assert c['summary']['platform_wait_seconds']==201.358
assert c['summary']['token_usage_complete'] is True
print('Schema draft 2020-12 validation: passed')
print('Single UTF-8 JSON object; no duplicate keys or non-finite constants: passed')
print('Run identity, delivery/requirement IDs, attempt/task/usage uniqueness, stage references: passed')
print('Runtime time ordering and cutoff; no fabricated platform terminal/artifact: passed')
print('All '+str(evidence_count)+' evidence references point to actual run-relative files: passed')
print('Runtime evidence lies inside declared run evidence sources; collector evidence inside verification: passed')
print('Summary calculation and token deduplication: passed')
print('Validated output: '+str(path))
print('No scoring or completion marker was generated.')
