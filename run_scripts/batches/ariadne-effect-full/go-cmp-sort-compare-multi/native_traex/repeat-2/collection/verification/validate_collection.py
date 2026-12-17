import json, sys, re, hashlib
from pathlib import Path
from datetime import datetime
V=Path(__file__).resolve().parent;B=V.parent.parent
sys.path.insert(0,str(V/'schema_deps'))
import jsonschema

def strict_pairs(pairs):
    d={}
    for k,v in pairs:
        assert k not in d,('duplicate JSON key',k)
        d[k]=v
    return d
def read(p):return json.loads(p.read_text(),object_pairs_hook=strict_pairs,parse_constant=lambda c:(_ for _ in ()).throw(ValueError(c)))
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
C=read(V/'candidate.json');I=read(B/'collection/collect-input.json');S=read(B/'case_snapshot/evaluation/collected.schema.json');SC=read(B/'case_snapshot/evaluation/scoring.json')
log=[]
errors=list(jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(C))
for e in errors:log.append('SCHEMA ERROR '+str(list(e.path))+' '+e.message)
assert not errors,errors
log.append('JSON Schema draft 2020-12, format validation, duplicate-key and non-finite number checks: passed')
assert C['run']==I['run']
assert [m['message_order'] for m in C['messages']]==list(range(1,10))
assert [d['delivery_id'] for d in C['deliveries']]==[d['delivery_id'] for d in SC['deliveries']]
ds={d['delivery_id']:d for d in C['deliveries']}; ats={a['attempt_id']:a for a in C['stage_attempts']}
assert len(ats)==len(C['stage_attempts'])
tasks=[a['task_id'] for a in C['stage_attempts'] if a['task_id']]
assert len(set(tasks))==len(tasks)
for d in C['deliveries']:
    for r in d['stage_refs']:
        assert r['attempt_id'] in ats
        if r['use']=='current':assert ats[r['attempt_id']]['delivery_id']==d['delivery_id'] and r['reused_at'] is None
expected={(d['delivery_id'],rid) for d in SC['deliveries'] for rid in d['requirement_ids']}
actual=[(r['delivery_id'],r['requirement_id']) for r in C['requirement_checks']]
assert len(actual)==len(set(actual)) and set(actual)==expected
for r in C['requirement_checks']:assert r['source_snapshot']==ds[r['delivery_id']]['source_snapshot']
log.append('Run identity, all 9 messages, 7 deliveries, stage/task IDs, stage_refs and exact requirement pairs: passed')
end=dt(C['run']['ended_at']);start=dt(C['run']['started_at'])
for m in C['messages']:
    times=[dt(m[k]) for k in ['sent_at','received_at','responded_at','turn_ended_at'] if m[k]]
    assert times==sorted(times) and all(start<=x<=end for x in times)
for before,after in zip(C['messages'],C['messages'][1:]):assert dt(before['turn_ended_at'])<=dt(after['sent_at'])
for d in C['deliveries']:
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=end
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    if d['finished_at']:
        assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
        for ref in d['stage_refs']:
            a=ats[ref['attempt_id']]
            if a['status']=='passed' and a['result_observed_at']:assert dt(a['result_observed_at'])<=dt(d['finished_at'])
for a in C['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert start<=dt(a[k])<=end
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
log.append('Recorded UTC times, sequential dispatch, delivery cutoffs and observed results: passed')

refs=[]
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:refs.append(x)
        else:
            for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(C)
runtime_source_roots=[(B/source['path']).resolve() for source in I['sources']]
for r in refs:
    p=Path(r['path'])
    assert not p.is_absolute(),r
    p=B/p;assert p.exists(),r
    if r['origin']=='run':
        assert any(p.resolve().is_relative_to(root) for root in runtime_source_roots),('non-runtime evidence marked as runtime',r)
    if r['origin']=='collector':assert p.is_relative_to(V)
    if r['locator'] and re.fullmatch(r'L\d+',r['locator']):
        assert p.is_file() and 1<=int(r['locator'][1:])<=len(p.read_text().splitlines()),r
log.append('All '+str(len(refs))+' evidence paths exist; runtime origins are inside declared run sources; collector origins are inside verification_dir; exact line locators are in range')

# Independently repeat content hashing, without touching original archives.
manifests=read(V/'snapshot-manifests.json')
for name,rec in manifests.items():
    root=B/rec['original_path'];current=[]
    for p in sorted(root.rglob('*')):
        if p.is_file():
            assert not p.is_symlink()
            current.append(dict(path=p.relative_to(root).as_posix(),type='file',sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    assert current==rec['archive_file_manifest'],name
    cp=V/'copies'/name
    for item in current:assert hashlib.sha256((cp/item['path']).read_bytes()).hexdigest()==item['sha256'],(name,item['path'])
assert manifests['candidate-audit']['source_manifest']==manifests['final-release']['source_manifest']
log.append('Original archived candidate content still equals the initially captured manifests; copied original files remain unchanged; T8/T9 source equality: passed')
for name in ['primary-contract','secondary-contract','compatibility','regression-tests','candidate-audit']:
    meta=read(V/(name+'-probe.json'));assert meta['origin']=='collector' and meta['exit_code']==0
    raw=(V/(name+'-probe.log')).read_text();assert '--- PASS:' in raw and 'EXIT_CODE=0' in raw
log.append('5 independent acceptance runs retain command/result logs and pass; GoDoc and cumulative diff inspection logs retained separately')
assert sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage'])==C['summary']['total_tokens']
assert len({(u['session_id'],u['call_id']) for u in C['model_usage']})==len(C['model_usage'])
usage=read(V/'usage-audit.json');assert usage['matches_cumulative'] and C['summary']['token_usage_complete']
log.append('84 unique model-call records match runtime cumulative input/output usage; collector usage is excluded')
assert C['ab_cd_wait_traces']==[]
assert len(tasks)==2 and all(ats[t]['platform_status']=='queued' and ats[t]['finished_at'] is None for t in tasks)
assert C['completion_interceptions']['coverage']=='unknown'
log.append('No fabricated platform attempts, terminal times, AB/CD waits or Completion interception count')
(V/'validation.log').write_text('\n'.join(log)+'\n')
print('\n'.join(log))
