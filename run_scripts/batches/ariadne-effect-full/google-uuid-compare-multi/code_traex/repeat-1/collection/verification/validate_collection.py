import pathlib,json,datetime,jsonschema,re
ROOT=pathlib.Path(__file__).resolve().parent
BASE=ROOT.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
path=pathlib.Path(inp['output_file'])
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        assert k not in d,('duplicate JSON key',k)
        d[k]=v
    return d
d=json.loads(path.read_text(),object_pairs_hook=unique_pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
criteria=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
def ts(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
start,end=ts(d['run']['started_at']),ts(d['run']['ended_at'])
assert d['run']==inp['run']
assert [m['message_order'] for m in d['messages']]==list(range(1,10))
for i,m in enumerate(d['messages']):
    times=[ts(m[k]) for k in ['sent_at','received_at','responded_at','turn_ended_at']]
    assert all(start<=t<=end for t in times)
    assert times==sorted(times)
    if i:assert ts(d['messages'][i-1]['turn_ended_at'])<=times[0]
ids=[a['attempt_id'] for a in d['stage_attempts']];assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in d['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
attempts={a['attempt_id']:a for a in d['stage_attempts']}
for a in attempts.values():
    times=[ts(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(start<=t<=end for t in times),(a['attempt_id'],times)
    assert times==sorted(times),(a['attempt_id'],times)
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in criteria['deliveries']}
for delivery in d['deliveries']:
    spec=next(x for x in criteria['deliveries'] if x['delivery_id']==delivery['delivery_id'])
    o=spec['message_orders'][0];m=d['messages'][o-1]
    assert delivery['window_opened_at']==m['received_at']
    assert delivery['cutoff_at']==(d['run']['ended_at'] if o==9 else m['turn_ended_at'])
    assert ts(delivery['window_opened_at'])<=ts(delivery['finished_at'])<=ts(delivery['cutoff_at'])
    assert ts(delivery['snapshot_at'])<=ts(delivery['cutoff_at'])
    for ref in delivery['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==delivery['delivery_id']
        assert a['parameters'].get('candidate_phase')!='pre_edit'
checks={(c['delivery_id'],c['requirement_id']) for c in d['requirement_checks']}
expected={(s['delivery_id'],r) for s in criteria['deliveries'] for r in s['requirement_ids']}
assert checks==expected and len(checks)==len(d['requirement_checks'])
for trace in d['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']];assert (a['task_id'],a['stage'])==(trace['task_id'],trace['stage'])
    wids=[w['wait_id'] for w in trace['waits']];assert len(wids)==len(set(wids))
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
usage_keys=[(u['session_id'],u['call_id']) for u in d['model_usage']];assert len(usage_keys)==len(set(usage_keys))
assert d['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])
evidence_count=0
line_counts={}
def visit(x):
    global evidence_count
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=BASE/x['path'];assert p.exists(),('missing evidence',x['path']);evidence_count+=1
            if x['origin']=='collector':assert str(x['path']).startswith('collection/verification/')
            if x['origin']=='run':assert p.resolve().is_relative_to((BASE/'evidences').resolve()),('non-runtime evidence marked as runtime',x['path'])
            # Check every explicit single-line JSONL locator against its source.
            if p.is_file() and p.suffix=='.jsonl' and x['locator']:
                m=re.match(r'^L(\d+)(?:\s|$)',x['locator'])
                if m:
                    if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                    assert 1<=int(m.group(1))<=line_counts[p]
        for v in x.values():visit(v)
    elif isinstance(x,list):
        for v in x:visit(v)
visit(d)
report={'schema_valid':True,'run_identity_matches_input':True,'messages':len(d['messages']),'deliveries':len(d['deliveries']),'stage_attempts':len(d['stage_attempts']),'unique_platform_tasks':len(tasks),'requirement_checks':len(d['requirement_checks']),'model_usage_records':len(d['model_usage']),'evidence_references_checked':evidence_count,'unique_ids_and_refs_valid':True,'time_relationships_valid':True,'ab_cd_waits':{t['stage']:len(t['waits']) for t in d['ab_cd_wait_traces']},'completion_coverage':d['completion_interceptions']['coverage']}
# A validation log is evidence only; no completion/success marker is created.
(ROOT/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
