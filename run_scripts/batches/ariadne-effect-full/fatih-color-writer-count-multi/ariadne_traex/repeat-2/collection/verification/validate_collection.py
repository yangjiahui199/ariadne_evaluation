import json, datetime, hashlib, collections, re
from pathlib import Path
import jsonschema

V=Path(__file__).resolve().parent;R=V.parent.parent
log=[];errors=[]
def check(ok,name):
    log.append(('PASS ' if ok else 'FAIL ')+name)
    if not ok:errors.append(name)
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate JSON key: '+k)
        out[k]=v
    return out
def dt(x):return datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
inp=json.loads((R/'collection/collect-input.json').read_text());p=Path(inp['output_file'])
d=json.loads(p.read_text(),object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
s=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
schema_errors=list(jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).iter_errors(d))
check(not schema_errors,'JSON Schema validation, UTC date-time formats, no duplicate keys or non-finite numbers')
for e in schema_errors:log.append(str(list(e.path))+': '+e.message)
check(d['run']==inp['run'],'run identity and all run time fields match runner input exactly')
runner=json.loads((R/'evidences/messages.json').read_text())
check(len(d['messages'])==9 and all({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}=={k:r[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} for m,r in zip(d['messages'],runner)),'all nine message time records match runner evidence exactly')
spec=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
check([x['delivery_id'] for x in d['deliveries']]==[x['delivery_id'] for x in spec['deliveries']],'all seven declared deliveries occur once')
allowed=set(json.loads((R/'case_snapshot/evaluation/collection.json').read_text())['stages'])
check(all(a['stage'] in allowed for a in d['stage_attempts']),'all attempts use declared stage types; local scope distinctions remain in parameters')
attempts={a['attempt_id']:a for a in d['stage_attempts']}
check(len(attempts)==len(d['stage_attempts']),'attempt IDs are unique')
task_ids=[a['task_id'] for a in d['stage_attempts'] if a['task_id']]
check(len(task_ids)==len(set(task_ids)),'each actual platform task occurs once despite polls and recovery')
deliveries={a['delivery_id']:a for a in d['deliveries']}
for delivery in d['deliveries']:
    sp=next(x for x in spec['deliveries'] if x['delivery_id']==delivery['delivery_id']);order=sp['message_orders'][0];m=runner[order-1]
    check(delivery['window_opened_at']==m['received_at'] and delivery['cutoff_at']==(d['run']['ended_at'] if order==9 else m['turn_ended_at']),delivery['delivery_id']+': exact declared acceptance window')
    for ref in delivery['stage_refs']:
        check(ref['attempt_id'] in attempts and attempts[ref['attempt_id']]['delivery_id']==delivery['delivery_id'] and ref['use']=='current' and ref['reused_at'] is None,delivery['delivery_id']+': valid current attempt reference '+ref['attempt_id'])
    check(not delivery['finished_at'] or dt(delivery['window_opened_at'])<=dt(delivery['finished_at'])<=dt(delivery['cutoff_at']),delivery['delivery_id']+': business completion is inside its own window')
expected={(sp['delivery_id'],r) for sp in spec['deliveries'] for r in sp['requirement_ids']}
check({(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}==expected and len(d['requirement_checks'])==len(expected),'exactly one check for each applicable delivery requirement')
for a in d['stage_attempts']:
    check(a['submitted_at'] is None or dt(a['submitted_at'])<=dt(d['run']['ended_at']),a['attempt_id']+': submission no later than run cutoff')
    check(a['finished_at'] is None or dt(a['finished_at'])<=dt(d['run']['ended_at']),a['attempt_id']+': actual terminal time no later than run cutoff')
    if a['finished_at'] and a['result_observed_at']:check(dt(a['finished_at'])<=dt(a['result_observed_at']),a['attempt_id']+': terminal precedes observed result')
    if a['started_at'] and a['finished_at']:check(dt(a['submitted_at'])<=dt(a['started_at'])<=dt(a['finished_at']),a['attempt_id']+': platform start/end order')
    if a['source_snapshot'] and a['stage']!='ab.baseline_compile':check(a['source_snapshot']==deliveries[a['delivery_id']]['source_snapshot'],a['attempt_id']+': associated candidate matches its delivery')
for w in d['ab_cd_wait_traces']:
    a=attempts.get(w['attempt_id']);check(a and (a['task_id'],a['stage'])==(w['task_id'],w['stage']),w['stage']+': wait trace matches original platform attempt')
    for e in w['waits']:
        check(e['lower_bound_seconds'] is None or e['upper_bound_seconds'] is None or e['lower_bound_seconds']<=e['upper_bound_seconds'],e['wait_id']+': valid wait bounds')
        if e['execution_status']=='unknown':check(e['lower_bound_seconds'] is None and e['upper_bound_seconds'] is None,e['wait_id']+': unknown background duration is not inferred')
check(deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot'],'T8 and T9 use identical full source/test/documentation scope')
inspection=json.loads((V/'inspection.json').read_text())
check(all(inspection['checks'].values()),'baseline, candidate scope, additive tests, documentation-only delta and source identity inspection')
for snap in inp['delivery_snapshots']:
    root=R/snap['path'];actual={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(root.rglob('*')) if f.is_file()}
    check(actual==inspection['snapshots'][snap['delivery_id']]['manifest'],snap['delivery_id']+': original archived snapshot remains unchanged')
usage=d['model_usage'];check(len({(u['session_id'],u['call_id']) for u in usage})==len(usage),'token usage de-duplicates per session and original response ordinal')
check(d['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage),'token total counts input plus output without re-adding cache or reasoning subsets')
check(d['summary']['wall_time_seconds']==round((dt(d['run']['ended_at'])-dt(d['run']['started_at'])).total_seconds(),6),'wall time computed from runner boundaries')
def walk(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():yield x
        for y in x.values():yield from walk(y)
    elif isinstance(x,list):
        for y in x:yield from walk(y)
paths={e['path']:e['origin'] for e in walk(d)}
runtime_evidence=[e for e in walk(d) if e['origin']=='run']
runtime_roots=[str(x['path']).rstrip('/') for x in inp['sources']]
check(all(any(e['path']==root or e['path'].startswith(root+'/') for root in runtime_roots) for e in runtime_evidence),'all runtime evidence belongs to runner-declared original sources, never collection input or collector files')
check(all(not Path(p).is_absolute() and (R/p).exists() for p in paths),'all evidence paths are existing files relative to this run_dir')
check(all(p.startswith('collection/verification/') for p,o in paths.items() if o=='collector'),'all independently generated evidence lives under verification_dir')
log.extend([f'Counts: messages={len(d["messages"])}, deliveries={len(d["deliveries"])}, attempts={len(attempts)}, tasks={len(task_ids)}, requirement_checks={len(expected)}, model_usage={len(usage)}',f'Validation errors: {len(errors)}'])
(V/'validation.log').write_text('\n'.join(log)+'\n')
print('\n'.join(log[-3:]))
if errors:raise SystemExit(1)
