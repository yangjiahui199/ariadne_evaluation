from datetime import datetime
import hashlib
import json
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
raw=Path(I['output_file']).read_text()
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('Duplicate JSON key '+k)
        d[k]=v
    return d
x=json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
s=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(x)
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
assert x['run']==I['run']
m=json.loads((B/'evidences/messages.json').read_text())
assert len(x['messages'])==len(m)==9
for a,b in zip(x['messages'],m):
    for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at'):assert a[k]==b[k]
for previous,current in zip(m,m[1:]):assert dt(previous['turn_ended_at'])<=dt(current['received_at'])
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
deliveries={d['delivery_id']:d for d in x['deliveries']}
attempts={a['attempt_id']:a for a in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
assert len(deliveries)==len(x['deliveries'])==7
assert set(deliveries)=={d['delivery_id'] for d in scoring['deliveries']}
for rule in scoring['deliveries']:
    d=deliveries[rule['delivery_id']];msg=m[rule['message_orders'][0]-1]
    assert d['window_opened_at']==msg['received_at']
    assert d['cutoff_at']==(I['run']['ended_at'] if rule['deadline']['event']=='run_end' else msg['turn_ended_at'])
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use']=='current':assert attempts[ref['attempt_id']]['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for a in x['stage_attempts']:
    if a['delivery_id']:
        d=deliveries[a['delivery_id']]
        for k in ('submitted_at','started_at','finished_at','result_observed_at'):
            if a[k]:assert dt(d['window_opened_at'])<=dt(a[k])<=dt(d['cutoff_at']), (a['attempt_id'],k,a[k])
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
    if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at'])
    if a['parameters'].get('local_compile_attempt_id'):assert a['parameters']['local_compile_attempt_id'] in attempts
expected={(r['delivery_id'],rid) for r in scoring['deliveries'] for rid in r['requirement_ids']}
actual={(c['delivery_id'],c['requirement_id']) for c in x['requirement_checks']}
assert actual==expected and len(actual)==len(x['requirement_checks'])
for c in x['requirement_checks']:assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
task_ids=[a['task_id'] for a in x['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))==2
assert not x['ab_cd_wait_traces']
assert all(a['finished_at'] is None and a['artifact_id'] is None and a['platform_status']=='queued' for a in x['stage_attempts'] if a['task_id'])
usage_keys=[(u['session_id'],u['call_id']) for u in x['model_usage']]
assert len(usage_keys)==len(set(usage_keys))==81
assert sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])==x['summary']['total_tokens']==9974968
evidence_count=0
def walk(obj):
    global evidence_count
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            p=Path(obj['path']);p=p if p.is_absolute() else B/p
            assert p.exists(),p
            if obj['origin']=='collector':assert p.is_relative_to(V),p
            if obj['origin']=='run':assert p.resolve().is_relative_to((B/'evidences').resolve()),('non-runtime evidence marked as runtime',p)
            evidence_count+=1
        else:
            for v in obj.values():walk(v)
    elif isinstance(obj,list):
        for v in obj:walk(v)
walk(x)
report=json.loads((V/'snapshot-verification.json').read_text())
for did,record in report['deliveries'].items():
    for root in (B/'evidences/delivery-snapshots'/did,V/'copies'/did):
        for item in record['manifest']:
            assert hashlib.sha256((root/item['path']).read_bytes()).hexdigest()==item['sha256'],(root,item['path'])
result={'schema_valid':True,'duplicate_keys':False,'message_times_match_runner':True,
        'ids_and_references_valid':True,'delivery_and_attempt_times_valid':True,
        'requirement_coverage_exact':True,'source_archive_and_copy_manifests_unchanged':True,
        'source_replay_matches_each_archive':True,'t8_t9_same_source':True,
        'task_ids_deduplicated':True,'model_usage_deduplicated_and_total_reconciled':True,
        'evidence_paths_checked':evidence_count,
        'output_file':str(Path(I['output_file']))}
(V/'logs/validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
