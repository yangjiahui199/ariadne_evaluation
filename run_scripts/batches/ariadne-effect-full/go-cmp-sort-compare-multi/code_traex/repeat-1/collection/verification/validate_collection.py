import pathlib,json,datetime,hashlib,collections
from jsonschema import Draft202012Validator,FormatChecker
R=pathlib.Path(__file__).resolve().parents[2];V=pathlib.Path(__file__).resolve().parent
def pairs(items):
    d={}
    for k,v in items:
        if k in d: raise ValueError('duplicate key '+k)
        d[k]=v
    return d
o=json.loads((V/'candidate.json').read_text(),object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
s=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
errors=[str(list(e.path))+': '+e.message for e in Draft202012Validator(s,format_checker=FormatChecker()).iter_errors(o)]
def check(ok,msg):
    if not ok:errors.append(msg)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
attempts={a['attempt_id']:a for a in o['stage_attempts']};deliveries={d['delivery_id']:d for d in o['deliveries']};msgs={m['message_order']:m for m in o['messages']}
check(len(attempts)==len(o['stage_attempts']),'duplicate attempt ID')
check(len(deliveries)==7,'delivery count')
check(set(msgs)==set(range(1,10)),'missing planned messages')
tasks=[a['task_id'] for a in attempts.values() if a['task_id']];check(len(tasks)==len(set(tasks)),'duplicate platform task ID')
run_end=dt(o['run']['ended_at'])
for n,m in msgs.items():
    check(dt(m['received_at'])<=dt(m['turn_ended_at'])<=run_end,'message window '+str(n))
    if n>1:check(dt(msgs[n-1]['turn_ended_at'])<=dt(m['sent_at']),'dispatch precedes previous end '+str(n))
for d in deliveries.values():
    check(dt(d['snapshot_at'])<=dt(d['cutoff_at']),'snapshot after cutoff '+d['delivery_id'])
    if d['finished_at']:check(dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at']),'delivery finish outside window '+d['delivery_id'])
    for ref in d['stage_refs']:
        check(ref['attempt_id'] in attempts,'dangling ref '+ref['attempt_id'])
        if ref['attempt_id'] in attempts and ref['use']=='current':check(attempts[ref['attempt_id']]['delivery_id']==d['delivery_id'],'wrong current attribution '+ref['attempt_id'])
for a in attempts.values():
    if a['delivery_id']:check(a['delivery_id'] in deliveries,'unknown delivery '+a['attempt_id'])
    known=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    check(known==sorted(known),'attempt time ordering '+a['attempt_id'])
    if a['result_observed_at']:check(dt(a['result_observed_at'])<=run_end,'observed after run '+a['attempt_id'])
    if a['delivery_id'] and a['submitted_at']:check(dt(deliveries[a['delivery_id']]['window_opened_at'])<=dt(a['submitted_at'])<=dt(deliveries[a['delivery_id']]['cutoff_at']),'submission outside delivery '+a['attempt_id'])
for t in o['ab_cd_wait_traces']:
    check(t['attempt_id'] in attempts,'wait dangling attempt')
    check(attempts[t['attempt_id']]['task_id']==t['task_id'],'wait wrong task')
    for w in t['waits']:
        if w['upper_bound_seconds'] is not None and w['lower_bound_seconds'] is not None:check(w['lower_bound_seconds']<=w['upper_bound_seconds'],'wait bounds '+w['wait_id'])
expected=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
expected_keys={(d['delivery_id'],q) for d in expected['deliveries'] for q in d['requirement_ids']}
check(expected_keys=={(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']},'requirement keys')
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=pathlib.Path(x['path']);p=p if p.is_absolute() else R/p
            check(p.exists(),'missing evidence '+str(p))
            if x['origin']=='collector':check(p.is_relative_to(V),'collector evidence outside verification '+str(p))
            if x['origin']=='run':check(p.resolve().is_relative_to((R/'evidences').resolve()),'non-runtime evidence marked as runtime: '+str(p))
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(o)
saved=json.load(open(V/'snapshot-verification.json'))
for d in json.load(open(R/'collection/collect-input.json'))['delivery_snapshots']:
    p=R/d['path'];current={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and (str(f.relative_to(p)).startswith('cmp/') or str(f.relative_to(p))=='go.mod')}
    check(current==saved[d['delivery_id']]['manifest'],'original snapshot changed '+d['delivery_id'])
check(deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot'],'T8/T9 source IDs differ')
keys=[(u['session_id'],u['call_id']) for u in o['model_usage']];check(len(keys)==len(set(keys)),'duplicate usage')
summary={'schema_valid':not errors,'validation_errors':errors,'messages':len(msgs),'deliveries':len(deliveries),'stage_attempts':len(attempts),'platform_tasks':len(tasks),'requirement_checks':len(o['requirement_checks']),'usage_calls':len(keys),'wait_events':{t['stage']:len(t['waits']) for t in o['ab_cd_wait_traces']},'original_delivery_manifests_unchanged':not any('snapshot changed' in x for x in errors),'token_usage_complete':o['summary']['token_usage_complete']}
(V/'validation.log').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False,indent=2))
raise SystemExit(bool(errors))
