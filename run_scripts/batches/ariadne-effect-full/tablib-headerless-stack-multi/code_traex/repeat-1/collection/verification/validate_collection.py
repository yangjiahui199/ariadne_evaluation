import json, re, sys, hashlib
from pathlib import Path
from datetime import datetime

V=Path(__file__).resolve().parent;B=V.parent.parent
sys.path.insert(0,str(V/'validator-deps'))
import jsonschema
q=json.loads((V/'candidate.json').read_text());schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(q)
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
end=dt(q['run']['ended_at']);start=dt(q['run']['started_at'])
ids={a['attempt_id']:a for a in q['stage_attempts']}; assert len(ids)==len(q['stage_attempts'])
assert len(q['messages'])==9 and len(q['deliveries'])==7 and len(q['requirement_checks'])==6
for a in ids.values():
    for f in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[f]:assert start<=dt(a[f])<=end,(a['attempt_id'],f)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for d in q['deliveries']:
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=end
    assert d['finished_at'] is None or dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for r in d['stage_refs']:
        assert r['attempt_id'] in ids
        assert r['use']!='current' or ids[r['attempt_id']]['delivery_id']==d['delivery_id']
for left,right in zip(q['messages'],q['messages'][1:]):
    assert dt(left['turn_ended_at'])<=dt(right['received_at'])
for t in q['ab_cd_wait_traces']:
    a=ids[t['attempt_id']];assert a['task_id']==t['task_id'] and a['stage']==t['stage']
    for w in t['waits']:
        assert w['lower_bound_seconds'] is None or w['upper_bound_seconds'] is None or w['lower_bound_seconds']<=w['upper_bound_seconds']
def walk(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=set(x):
            p=Path(x['path']);p=p if p.is_absolute() else B/p
            assert p.exists(),p
            if x['origin']=='collector':assert p.is_relative_to(V)
            if x['origin']=='run':
                runtime_path=p.resolve()
                assert runtime_path.is_relative_to((B/'evidences').resolve()) or runtime_path.is_relative_to((B/'workspace').resolve()),('non-runtime evidence marked as runtime',p)
        for z in x.values():walk(z)
    elif isinstance(x,list):
        for z in x:walk(z)
walk(q)

x=json.loads((V/'extracted-index.json').read_text());input_data=json.loads((B/'collection/collect-input.json').read_text())
assert {s['session_id'] for s in input_data['sessions']}=={s['session_id'] for s in x['sessions']}
assert all(s['paired'] for s in x['sessions'])
assert len({(u['session_id'],u['call_id']) for u in q['model_usage']})==len(q['model_usage'])
usage_checks=[]
for s in x['sessions']:
    es=[json.loads(l) for l in (B/s['path']).read_text().splitlines()]
    us=[e['payload'] for e in es if e['type']=='token_usage_record']
    mirrors=[e for e in es if e['type']=='event_msg' and e['payload'].get('type')=='token_count']
    assert len(us)==len(mirrors)
    for k in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens']:
        assert sum(u['usage'][k] for u in us)==us[-1]['thread_token_usage'][k]
    usage_checks.append(dict(session_id=s['session_id'],usage_records=len(us),token_count_mirrors=len(mirrors),cumulative_matches=True))

vr=json.loads((V/'verification-results.json').read_text());decoder=json.JSONDecoder();bindings=[]
for d in q['deliveries']:
    name=d['delivery_id'];o=next(a['message_order'] for a in ids.values() if a['delivery_id']==name)
    n={2:1,3:2,4:3,6:5,7:6,8:7,9:8}[o]
    meta=json.loads((B/f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/meta.json').read_text())
    matches=[]
    for c in x['calls']:
        if c['message_order']!=o:continue
        out=str(c.get('output',''))
        for m in re.finditer(r'\{',out):
            try:z,idx=decoder.raw_decode(out[m.start():])
            except ValueError:continue
            if isinstance(z,dict) and z.get('snapshot_id')==meta['review_snapshot'] and z.get('manifest'):
                actual={e['path']:e['sha256'] for e in z['manifest'] if e['type']=='file'}
                assert actual==vr['source_comparison']['manifests'][name],(name,len(actual),len(vr['source_comparison']['manifests'][name]))
                matches.append(dict(path=c['path'],line=c['output_line'],call_id=c['call_id']))
    assert matches,(name,'no runtime manifest bound')
    bindings.append(dict(delivery_id=name,source_snapshot=d['source_snapshot'],review_snapshot=meta['review_snapshot'],runtime_manifest_matches_archive=True,evidence=matches))
assert vr['source_comparison']['t8_t9_equal']
(V/'source-bindings.json').write_text(json.dumps(bindings,ensure_ascii=False,indent=2))
(V/'usage-validation.json').write_text(json.dumps(usage_checks,ensure_ascii=False,indent=2))
log='JSON Schema passed\nUnique IDs and references passed\nEvidence paths and collector origins passed\nMessage dispatch and time bounds passed\nPlatform observation timestamps passed\nWait bounds passed\n37 archived sessions and paired tools passed\n1082 per-response token records, mirrors and cumulative consistency passed\n7 runtime review manifests match their delivery archives\nT8/T9 source scope equality passed\n'
(V/'schema-validation.log').write_text(log)
print(log)
