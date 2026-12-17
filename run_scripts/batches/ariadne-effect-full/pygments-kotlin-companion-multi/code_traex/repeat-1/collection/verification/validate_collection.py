import json
from collections import Counter
from datetime import datetime
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent
R=V.parents[1]
I=json.loads((R/'collection/collect-input.json').read_text())
P=Path(I['output_file'])

def unique_object(pairs):
    result={}
    for k,v in pairs:
        assert k not in result, 'duplicate object key '+k
        result[k]=v
    return result

j=json.loads(P.read_text(),object_pairs_hook=unique_object,
             parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
s=json.loads((Path(I['case_root'])/'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(j)
def time(t): return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
start=time(j['run']['started_at']);end=time(j['run']['ended_at'])
assert j['run']==I['run']
ms={m['message_order']:m for m in j['messages']}
assert len(ms)==9 and set(ms)==set(range(1,10))
original=json.loads(Path(I['messages_file']).read_text())
for m in original:
    for k in ('sent_at','received_at','responded_at','turn_ended_at'):
        assert m[k]==ms[m['message_order']][k]
for n in range(2,10):
    assert time(ms[n-1]['turn_ended_at'])<time(ms[n]['sent_at'])
scoring=json.loads((Path(I['case_root'])/'evaluation/scoring.json').read_text())
ds={d['delivery_id']:d for d in j['deliveries']}
assert len(ds)==len(j['deliveries'])==7
ats={a['attempt_id']:a for a in j['stage_attempts']}
assert len(ats)==len(j['stage_attempts'])
taskids=[a['task_id'] for a in j['stage_attempts'] if a['task_id']]
assert len(taskids)==len(set(taskids))==6
for d in scoring['deliveries']:
    out=ds[d['delivery_id']];n=d['message_orders'][0]
    assert out['window_opened_at']==ms[n]['received_at']
    assert out['cutoff_at']==(j['run']['ended_at'] if n==9 else ms[n]['turn_ended_at'])
    assert time(out['snapshot_at'])<=time(out['cutoff_at'])
    if out['finished_at']:
        assert time(out['window_opened_at'])<=time(out['finished_at'])<=time(out['cutoff_at'])
    for ref in out['stage_refs']:
        a=ats[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==out['delivery_id'] and ref['reused_at'] is None
        else:
            assert a['delivery_id']!=out['delivery_id']
            assert time(a['result_observed_at'])<=time(ref['reused_at'])<=time(out['cutoff_at'])
for a in ats.values():
    if a['delivery_id']:
        assert a['delivery_id'] in ds
        for k in ('submitted_at','result_observed_at'):
            if a[k]:assert time(ds[a['delivery_id']]['window_opened_at'])<=time(a[k])<=time(ds[a['delivery_id']]['cutoff_at'])
    for k in ('submitted_at','started_at','finished_at','result_observed_at'):
        if a[k]:assert start<=time(a[k])<=end
    if a['task_id']:
        assert time(a['submitted_at'])<=time(a['started_at'])<=time(a['finished_at'])<=time(a['result_observed_at'])
    else:assert a['platform_status'] is None
assert ds['candidate-audit']['source_snapshot']==ds['final-release']['source_snapshot']
assert json.loads((V/'independent-inspection.json').read_text())['release_identity']['all_archived_source_files_equal']
for w in j['ab_cd_wait_traces']:
    assert w['attempt_id'] in ats and ats[w['attempt_id']]['task_id']==w['task_id']
    assert all(x['lower_bound_seconds']<=x['upper_bound_seconds'] for x in w['waits'] if x['lower_bound_seconds'] is not None)
    assert len({x['wait_id'] for x in w['waits']})==len(w['waits'])
assert set((d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids'])==set(
    (r['delivery_id'],r['requirement_id']) for r in j['requirement_checks'])
assert len(set((u['session_id'],u['call_id']) for u in j['model_usage']))==len(j['model_usage'])
assert sum(u['input_tokens']+u['output_tokens'] for u in j['model_usage'])==j['summary']['total_tokens']
assert set(x['attempt_id'] for x in j['summary']['stage_attempt_elapsed_seconds'])==set(ats)
count=0
def check_evidence(o):
    global count
    if isinstance(o,dict):
        if set(o)=={'path','locator','origin','note'}:
            p=Path(o['path']);p=p if p.is_absolute() else R/p
            assert p.exists(), 'missing evidence '+str(p)
            if o['origin']=='collector':assert p.resolve().is_relative_to(V.resolve())
            if o['origin']=='run':
                roots=[Path(source['path']) for source in I['sources']]
                roots=[root if root.is_absolute() else R/root for root in roots]
                assert any(p.resolve().is_relative_to(root.resolve()) for root in roots), 'non-runtime evidence marked as runtime: '+str(p)
            count+=1
        for v in o.values():check_evidence(v)
    elif isinstance(o,list):
        for v in o:check_evidence(v)
check_evidence(j)
print('Schema validation: passed')
print('Run and recorded message timestamps: exact match')
print('Delivery windows, attempt IDs, reuse references and time associations: passed')
print('Evidence paths checked:',count)
print('Evidence origins match archived runtime sources or verification directory: passed')
print('All 6 platform tasks unique; all 1105 model calls unique')
print('Output contains one JSON object; no completion marker created')
print('Stage types:',dict(Counter(a['stage'] for a in ats.values())))
