import json,pathlib,datetime,re,collections
import jsonschema
B=pathlib.Path(__file__).resolve().parents[2];V=pathlib.Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate JSON key: '+key)
        result[key]=value
    return result
X=json.loads(pathlib.Path(I['output_file']).read_text(),object_pairs_hook=unique_object,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
S=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[]
for e in jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(X):errors.append('schema '+str(list(e.path))+': '+e.message)
def check(ok,msg):
    if not ok:errors.append(msg)
def dt(x):return datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
check(X['run']==I['run'],'run metadata does not match runner input')
runner_messages=json.loads((B/'evidences/messages.json').read_text())
check(len(X['messages'])==9,'planned message coverage is incomplete')
for m,original in zip(X['messages'],runner_messages):
    for key in ('message_order','sent_at','received_at','responded_at','turn_ended_at'):check(m[key]==original[key],'message timestamp changed: '+key)
for m,n in zip(X['messages'],X['messages'][1:]):check(dt(n['sent_at'])>=dt(m['turn_ended_at']),'sequential runner message times conflict')
A={a['attempt_id']:a for a in X['stage_attempts']};D={d['delivery_id']:d for d in X['deliveries']}
check(len(A)==len(X['stage_attempts']),'duplicate attempt IDs')
check(len(D)==8,'delivery IDs missing or duplicated')
tasks=[a['task_id'] for a in A.values() if a['task_id']]
check(len(tasks)==len(set(tasks)),'platform task polling duplicated as attempts')
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
actual=[(c['delivery_id'],c['requirement_id']) for c in X['requirement_checks']]
check(set(actual)==expected and len(actual)==len(expected),'requirement check coverage does not match declared rounds')
end=dt(X['run']['ended_at'])
for d in D.values():
    for key in ('cutoff_at','snapshot_at','finished_at'):check(d[key] is None or dt(d[key])<=end,'delivery time past run end '+d['delivery_id'])
    check(d['finished_at'] is None or dt(d['finished_at'])<=dt(d['cutoff_at']),'delivery completion past cutoff')
    for ref in d['stage_refs']:
        check(ref['attempt_id'] in A,'dangling stage reference')
        if ref['attempt_id'] in A and ref['use']=='current':check(A[ref['attempt_id']]['delivery_id']==d['delivery_id'],'current stage reference has another origin round')
for a in A.values():
    for key in ('submitted_at','started_at','finished_at','result_observed_at'):check(a[key] is None or dt(a[key])<=end,'attempt time past run cutoff '+a['attempt_id'])
    if a['started_at'] and a['finished_at']:check(dt(a['started_at'])<=dt(a['finished_at']),'attempt negative elapsed')
    if a['finished_at'] and a['result_observed_at']:check(dt(a['finished_at'])<=dt(a['result_observed_at']),'result observed before actual finish')
for w in X['ab_cd_wait_traces']:
    check(w['attempt_id'] in A and A[w['attempt_id']]['task_id']==w['task_id'],'wait task reference mismatch')
    check(len(w['waits'])==len({q['wait_id'] for q in w['waits']}),'duplicate wait ID')
    for q in w['waits']:
        check(q['lower_bound_seconds'] is None or q['upper_bound_seconds'] is None or q['lower_bound_seconds']<=q['upper_bound_seconds'],'wait lower bound exceeds upper bound')
U=X['model_usage'];check(len(U)==len({(u['session_id'],u['call_id']) for u in U}),'duplicate usage calls')
check(X['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in U),'summary token total mismatch')
check(abs(X['summary']['wall_time_seconds']-(end-dt(X['run']['started_at'])).total_seconds())<1e-6,'summary wall time mismatch')
evidence_count=0
line_counts={}
runtime_source_roots=[(B/s['path']).resolve() for s in I['sources']]
def walk(x):
    global evidence_count
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            evidence_count+=1;p=pathlib.Path(x['path']);p=p if p.is_absolute() else B/p
            check(p.exists(),'evidence path does not exist: '+x['path'])
            if x['origin']=='collector':check(p.resolve().is_relative_to(V),'collector evidence outside verification directory')
            if x['origin']=='run':check(any(p.resolve().is_relative_to(root) for root in runtime_source_roots),'non-runtime evidence marked as runtime: '+str(p))
            if x['path'].endswith('.jsonl') and x['locator']:
                match=re.fullmatch(r'line (\d+)',x['locator'])
                if match:
                    if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                    check(1<=int(match.group(1))<=line_counts[p],'line locator outside evidence file')
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(X)
report=dict(output_file=str(pathlib.Path(I['output_file']).relative_to(B)),schema_valid=not any(e.startswith('schema') for e in errors),consistency_valid=not errors,error_count=len(errors),errors=errors,evidence_references_checked=evidence_count,messages=len(X['messages']),deliveries=len(D),stage_attempts=len(A),unique_platform_tasks=len(tasks),requirement_checks=len(actual),usage_records=len(U))
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(1 if errors else 0)
