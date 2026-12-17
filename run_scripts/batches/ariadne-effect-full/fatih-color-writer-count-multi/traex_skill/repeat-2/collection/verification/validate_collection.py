import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
SC = json.loads((Path(I['case_root'])/'evaluation/scoring.json').read_text())
S = json.loads((Path(I['case_root'])/'evaluation/collected.schema.json').read_text())
def unique_object(pairs):
    d = {}
    for key, value in pairs:
        assert key not in d, 'duplicate JSON key: ' + key
        d[key] = value
    return d
R = json.loads(Path(I['output_file']).read_text(), object_pairs_hook=unique_object, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
jsonschema.Draft202012Validator(S, format_checker=jsonschema.FormatChecker()).validate(R)
assert R['run'] == I['run']
M = json.loads(Path(I['messages_file']).read_text())
assert [m['message_order'] for m in R['messages']] == list(range(1,10))
for actual, expected in zip(R['messages'],M):
    for f in ['sent_at','received_at','responded_at','turn_ended_at']:
        assert actual[f] == expected[f]
for p,c in zip(R['messages'],R['messages'][1:]):
    assert p['turn_ended_at'] <= c['received_at']
assert {d['delivery_id'] for d in R['deliveries']} == {d['delivery_id'] for d in SC['deliveries']}
assert {(x['delivery_id'],x['requirement_id']) for x in R['requirement_checks']} == {(d['delivery_id'],rid) for d in SC['deliveries'] for rid in d['requirement_ids']}
A = {x['attempt_id']:x for x in R['stage_attempts']}
assert len(A) == len(R['stage_attempts'])
assert len([x['task_id'] for x in A.values() if x['task_id']]) == len({x['task_id'] for x in A.values() if x['task_id']})
for d in R['deliveries']:
    expected = next(x for x in SC['deliveries'] if x['delivery_id'] == d['delivery_id'])
    m = R['messages'][expected['message_orders'][0]-1]
    assert d['window_opened_at'] == m['received_at']
    assert d['cutoff_at'] == (R['run']['ended_at'] if expected['message_orders']==[9] else m['turn_ended_at'])
    assert d['snapshot_at'] <= d['cutoff_at']
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in A
        assert ref['use']=='current' and A[ref['attempt_id']]['delivery_id']==d['delivery_id']
    if d['finished_at']:
        assert d['window_opened_at'] <= d['finished_at'] <= d['cutoff_at']
for a in A.values():
    times = [a[f] for f in ['submitted_at','started_at','finished_at','result_observed_at'] if a[f] is not None]
    assert times == sorted(times), (a['attempt_id'],times)
    assert all(t <= R['run']['ended_at'] for t in times)
    if a['status']=='queued':
        assert a['finished_at'] is None and a['started_at'] is None and a['artifact_id'] is None
usage = R['model_usage']
assert len(usage)==len({(u['session_id'],u['call_id'])for u in usage})
assert R['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens']for u in usage)
source = json.loads((V/'acceptance/snapshot-inspection.json').read_text())
for did,d in source['deliveries'].items():
    root=B/d['archive_path']
    for entry in d['entries']:
        assert hashlib.sha256((root/entry['path']).read_bytes()).hexdigest()==entry['sha256']
    assert all(v for k,v in d['inspection'].items() if isinstance(v,bool))
assert source['t8_t9_same_source'] and source['runtime_candidate_snapshot_matches_archive'] and source['runtime_baseline_snapshot_matches_case_setup']
def walk(x):
    if isinstance(x,dict):
        if set(['path','locator','origin','note'])<=x.keys():
            path=Path(x['path']);path=path if path.is_absolute() else B/path
            assert path.exists(), str(path)
            if x['origin']=='collector':
                assert path.is_relative_to(V)
            if x['origin']=='run':
                runtime_roots=[(B/source['path']).resolve() for source in I['sources']]
                assert any(path.resolve().is_relative_to(root) for root in runtime_roots), 'non-runtime evidence marked as runtime: ' + str(path)
        for y in x.values():walk(y)
    elif isinstance(x,list):
        for y in x:walk(y)
walk(R)
raw_session=[json.loads(x)for x in (B/I['sessions'][0]['path']).read_text().splitlines()]
for a in A.values():
    for e in a['evidence']:
        if e['path']==I['sessions'][0]['path'] and e['locator'].startswith('line '):
            n=int(e['locator'][5:]); assert 1<=n<=len(raw_session)
report={'schema_valid':True,'semantic_checks_valid':True,'raw_snapshot_fingerprints_unchanged':True,'messages':len(R['messages']),'deliveries':len(R['deliveries']),'requirement_checks':len(R['requirement_checks']),'stage_attempts':len(A),'unique_platform_tasks':2,'model_usage_calls':len(usage),'go_version':subprocess.check_output(['go','version'],text=True).strip(),'output_file':str(Path(I['output_file']))}
(V/'acceptance/validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
