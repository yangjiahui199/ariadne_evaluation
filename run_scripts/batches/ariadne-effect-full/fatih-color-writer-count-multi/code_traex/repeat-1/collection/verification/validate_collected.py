import json,pathlib,datetime,hashlib,sys,re,math,collections
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1];sys.path.insert(0,str(V/'python-packages'))
import jsonschema
def pairs(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError('duplicate JSON key '+k)
        d[k]=v
    return d
def read(p):return json.loads(p.read_text(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
o=read(V/'candidate.json');s=read(B/'case_snapshot/evaluation/collected.schema.json');jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(o)
I=read(B/'collection/collect-input.json');S=read(B/'case_snapshot/evaluation/scoring.json')
assert o['run']==I['run'];assert len(o['messages'])==9
raw_messages=read(B/'evidences/messages.json')
assert len({m['message_order'] for m in o['messages']})==len(o['messages'])
for m in o['messages']:
    raw=next(r for r in raw_messages if r['message_order']==m['message_order'])
    for field in ['sent_at','received_at','responded_at','turn_ended_at']:assert m[field]==raw[field]
assert {d['delivery_id'] for d in o['deliveries']}=={d['delivery_id'] for d in S['deliveries']}
assert len({d['delivery_id'] for d in o['deliveries']})==len(o['deliveries'])
assert {(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']}=={(d['delivery_id'],r) for d in S['deliveries'] for r in d['requirement_ids']}
assert len({(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']})==len(o['requirement_checks'])
A={a['attempt_id']:a for a in o['stage_attempts']};assert len(A)==len(o['stage_attempts'])
tasks=[a['task_id'] for a in A.values() if a['task_id']];assert len(tasks)==len(set(tasks))
for d in o['deliveries']:
    contract=next(c for c in S['deliveries'] if c['delivery_id']==d['delivery_id'])
    msg=next(m for m in raw_messages if m['message_order']==contract['message_orders'][0])
    archived=next(s for s in I['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
    assert d['window_opened_at']==msg['received_at']
    assert d['cutoff_at']==(I['run']['ended_at'] if contract['deadline']['event']=='run_end' else msg['turn_ended_at'])
    assert d['snapshot_at']==archived['snapshot_at']
    assert len({r['attempt_id'] for r in d['stage_refs']})==len(d['stage_refs'])
    for r in d['stage_refs']:
        assert r['attempt_id'] in A
        assert r['use']!='current' or A[r['attempt_id']]['delivery_id']==d['delivery_id']
for c in o['requirement_checks']:
    d=next(d for d in o['deliveries'] if d['delivery_id']==c['delivery_id'])
    assert c['source_snapshot']==d['source_snapshot']
wait_ids=[]
for t in o['ab_cd_wait_traces']:
    a=A[t['attempt_id']];assert a['task_id']==t['task_id'] and a['stage']==t['stage']
    for w in t['waits']:
        wait_ids.append(w['wait_id'])
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert len(wait_ids)==len(set(wait_ids))
completion_ids=[e['event_id'] for e in o['completion_interceptions']['events']]
assert len(completion_ids)==len(set(completion_ids))
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
for a in A.values():
    if a['message_order'] is not None:assert a['message_order'] in {m['message_order'] for m in raw_messages}
    if a['delivery_id'] is not None:assert a['delivery_id'] in {d['delivery_id'] for d in o['deliveries']}
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert dt(o['run']['started_at'])<=dt(a[key])<=dt(o['run']['ended_at'])
    for first,last in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if a[first] and a[last]:assert dt(a[first])<=dt(a[last]),a['attempt_id']
missing=[];origin_errors=[];evidence_refs=[]
runtime_roots=[(B/source['path']).resolve() for source in I['sources']]
verification_root=pathlib.Path(I['verification_dir']).resolve()
def under(path,roots):return any(path.is_relative_to(root) for root in roots)
def walk(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=set(x):
            path=(B/x['path']).resolve();evidence_refs.append(x)
            if not path.exists():missing.append(x['path'])
            if x['origin']=='run' and not under(path,runtime_roots):origin_errors.append(x)
            if x['origin']=='collector' and not path.is_relative_to(verification_root):origin_errors.append(x)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(o);assert not missing;assert not origin_errors,origin_errors
lines_cache={};json_cache={}
for r in evidence_refs:
    path=(B/r['path']).resolve();locator=r['locator']
    if locator is None:continue
    if locator.startswith('L'):
        if path not in lines_cache:lines_cache[path]=path.read_text().splitlines()
        match=re.match(r'L(\d+)',locator);assert match,locator
        line=int(match.group(1));assert 1<=line<=len(lines_cache[path]),(path,locator)
        call=re.search(r'call_id=([^\s]+)',locator)
        response=re.search(r'response_id=([^\s]+)',locator)
        if call:assert call.group(1) in lines_cache[path][line-1]
        if response:assert response.group(1) in lines_cache[path][line-1]
    elif locator.startswith('$'):
        if path not in json_cache:json_cache[path]=read(path)
        for piece in locator.split(', '):
            value=json_cache[path];pos=1
            for token in re.finditer(r'\.([^\.\[\]]+)|\[(\d+)\]',piece[1:]):
                assert token.start()==pos-1,(piece,pos,token.start())
                value=value[token.group(1)] if token.group(1) else value[int(token.group(2))]
                pos=token.end()+1
            assert pos==len(piece),(piece,pos)
    else:raise AssertionError(('unsupported locator',path,locator))
inspect=read(V/'snapshot-inspection.json')
for d in I['delivery_snapshots']:
    root=B/d['path'];actual={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
    assert actual==inspect[d['delivery_id']]['file_hashes']
uids=[(u['session_id'],u['call_id']) for u in o['model_usage']];assert len(uids)==len(set(uids))
for usage in o['model_usage']:
    if usage['usage_scope']!='call':continue
    r=usage['evidence'][0];path=(B/r['path']).resolve();line=int(re.match(r'L(\d+)',r['locator']).group(1))
    raw=json.loads(lines_cache[path][line-1])['payload']
    assert raw['session_id']==usage['session_id'] and raw['response_id']==usage['call_id']
    for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert usage[key]==raw['usage'].get(key)
def elapsed(start,end):return (dt(end)-dt(start)).total_seconds() if start and end else None
def same(left,right):return left is right if left is None or right is None else math.isclose(left,right,abs_tol=1e-6,rel_tol=1e-12)
summary=o['summary'];assert same(summary['wall_time_seconds'],elapsed(o['run']['started_at'],o['run']['ended_at']))
for key,idfield,expected in [
    ('message_response_seconds','message_order',{m['message_order']:elapsed(m['sent_at'],m['responded_at']) for m in raw_messages}),
    ('delivery_elapsed_seconds','delivery_id',{d['delivery_id']:elapsed(d['started_at'],d['finished_at']) for d in o['deliveries']}),
    ('stage_attempt_elapsed_seconds','attempt_id',{a['attempt_id']:elapsed(a['started_at'],a['finished_at']) for a in A.values()})]:
    actual=summary[key];assert len(actual)==len(expected) and {r[idfield] for r in actual}==set(expected)
    for row in actual:assert same(row['seconds'],expected[row[idfield]])
assert summary['total_tokens']==sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in o['model_usage'])
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or o['run']['ended_at'])) for a in A.values() if a['task_id'] and a['submitted_at']);merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert same(summary['platform_wait_seconds'],sum((end-start).total_seconds() for start,end in merged))
report=dict(schema_valid=True,attempt_ids_unique=True,task_ids_unique=True,references_resolved=True,evidence_origins_valid=True,evidence_locators_valid=True,summary_recalculation_valid=True,runtime_message_times_match=True,time_associations_valid=True,planned_messages_and_checks_complete=True,missing_evidence_paths=missing,raw_delivery_snapshots_unchanged=True,evidence_references=len(evidence_refs),messages=len(o['messages']),deliveries=len(o['deliveries']),requirement_checks=len(o['requirement_checks']),attempts=len(A),output_sha256=hashlib.sha256((V/'candidate.json').read_bytes()).hexdigest())
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
