import hashlib
import json
from datetime import datetime
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent
B=V.parents[1]
inp=json.loads((B/'collection/collect-input.json').read_text())
def no_duplicates(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError('duplicate JSON key: '+k)
        result[k]=v
    return result
data=json.loads(Path(inp['output_file']).read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
def t(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def check(ok,msg):
    if not ok:raise AssertionError(msg)
check(data['run']==inp['run'],'run identity/times differ')
raw=json.loads((B/'evidences/messages.json').read_text())
for m,r in zip(data['messages'],raw):
    check(all(m[k]==r[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']),'message times differ')
for prev,nxt in zip(data['messages'],data['messages'][1:]):check(t(prev['turn_ended_at'])<=t(nxt['sent_at']),'dispatch lacked preceding actual turn end')
check([m['message_order'] for m in data['messages']]==list(range(1,10)),'missing messages')
aid={a['attempt_id']:a for a in data['stage_attempts']}
check(len(aid)==len(data['stage_attempts']),'duplicate attempt IDs')
tasks=[a['task_id'] for a in data['stage_attempts'] if a['task_id']]
check(len(tasks)==len(set(tasks)),'task polls duplicated as attempts')
deliveries={d['delivery_id']:d for d in data['deliveries']}
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
check(set(deliveries)=={d['delivery_id'] for d in scoring['deliveries']},'missing delivery')
for d in data['deliveries']:
    for ref in d['stage_refs']:
        check(ref['attempt_id'] in aid,'dangling stage reference')
        a=aid[ref['attempt_id']]
        check(ref['use']!='current' or a['delivery_id']==d['delivery_id'],'incorrect current reference')
    check(not d['finished_at'] or t(d['window_opened_at'])<=t(d['finished_at'])<=t(d['cutoff_at']),'delivery finish outside window')
for a in data['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        check(not a[k] or t(inp['run']['started_at'])<=t(a[k])<=t(inp['run']['ended_at']),'stage time outside run')
    if a['task_id']:
        check(t(a['submitted_at'])<=t(a['started_at'])<=t(a['finished_at'])<=t(a['result_observed_at']),'invalid platform chronology')
for trace in data['ab_cd_wait_traces']:
    a=aid[trace['attempt_id']]
    check(a['task_id']==trace['task_id'] and a['stage']==trace['stage'],'wait attempt mismatch')
    check(len({w['wait_id'] for w in trace['waits']})==len(trace['waits']),'duplicate waits')
    for w in trace['waits']:check(w['lower_bound_seconds']<=w['upper_bound_seconds'],'invalid wait bounds')
expected={(d['delivery_id'],rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
check({(r['delivery_id'],r['requirement_id']) for r in data['requirement_checks']}==expected,'missing or extra requirement checks')
for r in data['requirement_checks']:check(r['source_snapshot']==deliveries[r['delivery_id']]['source_snapshot'],'requirement snapshot mismatch')
check(len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage']),'duplicate usage')
check(data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage']),'token sum mismatch')
def walk(x):
    if isinstance(x,dict):
        for k,v in x.items():
            if k=='evidence':
                for e in v:
                    target=(B/e['path']).resolve()
                    check(target.exists(),'missing evidence: '+e['path'])
                    if e['origin']=='run':
                        check(any(target.is_relative_to((B/s['path']).resolve()) for s in inp['sources']),'non-runtime evidence marked as runtime: '+str(target))
                    else:
                        check(target.is_relative_to(V),'collector evidence outside verification_dir: '+str(target))
            else:walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(data)
snapshots=json.loads((V/'snapshot-verification.json').read_text())
for spec in inp['delivery_snapshots']:
    root=B/spec['path']
    for path,hash_value in snapshots[spec['delivery_id']]['manifest'].items():
        check(hashlib.sha256((root/path).read_bytes()).hexdigest()==hash_value,'original snapshot changed')
check(deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot'],'T8/T9 source ID mismatch')
check(snapshots['t8_t9_comparison']['identical'],'T8/T9 candidate differs')
log={'output_file':str(Path(inp['output_file']).relative_to(B)),'schema_valid':True,'checks':['single JSON object; no duplicate keys or nonfinite values','exact runner identity and message times','all 9 messages and 7 deliveries','unique attempts, tasks, usage and valid references','UTC timestamps and platform observation chronology','exact applicable requirement check set','evidence paths exist under this run','runtime evidence restricted to original sources; collector evidence restricted to verification_dir','original delivery snapshot file hashes unchanged','same T8/T9 candidate over all evaluated files'],'counts':{'stage_attempts':len(aid),'platform_tasks':len(tasks),'requirement_checks':len(data['requirement_checks']),'usage_calls':len(data['model_usage'])}}
(V/'validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False,indent=2))
