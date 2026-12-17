import json,re,collections,hashlib
from pathlib import Path
import jsonschema
from inspect_evidence import R,V,INPUT,records,raw
from summary_math import compute_summary,epoch_seconds

def no_duplicates(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate JSON key '+key)
        result[key]=value
    return result
p=Path(INPUT['output_file']);d=json.load(open(p),object_pairs_hook=no_duplicates,parse_constant=lambda value:(_ for _ in ()).throw(ValueError(value)))
schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'));schema_errors=[e.message for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(d)]
issues=[]
def check(ok,message):
    if not ok:issues.append(message)
ids=[x['attempt_id'] for x in d['stage_attempts']];check(len(set(ids))==len(ids),'duplicate attempt IDs');attempts={x['attempt_id']:x for x in d['stage_attempts']};delivery_ids={x['delivery_id'] for x in d['deliveries']}
check(d['run']==INPUT['run'],'run differs from runner input')
case=json.load(open(R/'case_snapshot/case.json'));scoring=json.load(open(R/'case_snapshot/evaluation/scoring.json'));original_messages=json.load(open(INPUT['messages_file']))
check([x['message_order'] for x in d['messages']]==list(range(1,len(case['messages'])+1)),'missing planned messages')
for m in d['messages']:
    src=next((x for x in original_messages if x['message_order']==m['message_order']),{})
    for k in ['sent_at','received_at','responded_at']:check(m[k]==src.get(k),'message time mismatch '+k)
check(delivery_ids=={x['delivery_id'] for x in scoring['deliveries']},'missing or extra delivery')
expected_requirements={(x['delivery_id'],rid) for x in scoring['deliveries'] for rid in x['requirement_ids']};actual_requirements=[(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']]
check(set(actual_requirements)==expected_requirements and len(actual_requirements)==len(expected_requirements),'requirement check coverage mismatch')
for x in d['deliveries']:
    rule=next(q for q in scoring['deliveries'] if q['delivery_id']==x['delivery_id'])
    if rule['window_start']['event']=='run_start':check(x['window_opened_at']==d['run']['started_at'],'delivery opening mismatch')
    if rule['deadline']['event']=='run_end':check(x['cutoff_at']==d['run']['ended_at'],'delivery cutoff mismatch')
    snapshot=next(q for q in INPUT['delivery_snapshots'] if q['delivery_id']==x['delivery_id']);check(x['snapshot_at']==snapshot['snapshot_at'],'snapshot time differs from runner')
    if x['snapshot_at'] and x['cutoff_at']:check(epoch_seconds(x['snapshot_at'])<=epoch_seconds(x['cutoff_at']),'late snapshot')
    refs=[q['attempt_id'] for q in x['stage_refs']];check(len(refs)==len(set(refs)),'duplicate delivery stage ref')
    check(all(q in attempts for q in refs),'unknown delivery stage ref')
    check(any(q['origin']=='collector' and q['path']==str(Path(INPUT['ariadne_execution_file']).relative_to(R)) for q in x['evidence']),'missing external execution evidence')
for x in d['requirement_checks']:
    delivery=next(q for q in d['deliveries'] if q['delivery_id']==x['delivery_id']);check(x['source_snapshot']==delivery['source_snapshot'],'requirement snapshot mismatch')
# Every evidence file, line range and JSON field is resolved, including nested parameter evidence.
refs=[]
verification_root=Path(INPUT['verification_dir']).resolve()
collector_scope_errors=[]
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:refs.append(x)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(d);cache={};json_field_count=0

def file_lines(path):
    if path not in cache:cache[path]=path.read_text().splitlines()
    return cache[path]
def resolve(obj,path):
    check(path.startswith('$'),'unsupported JSON locator '+path)
    if not path.startswith('$'):return
    tail=path[1:]
    while tail:
        m=re.match(r'^\.([A-Za-z_][A-Za-z0-9_]*)|^\[(\d+)\]',tail)
        if not m:raise ValueError('unsupported JSON locator '+path)
        key=m[1] if m[1] is not None else int(m[2]);obj=obj[key];tail=tail[m.end():]
    return obj
for e in refs:
    f=R/e['path'];check(f.is_file(),'missing evidence '+e['path'])
    if e['origin']=='collector':
        canonical=f.resolve()
        valid=canonical.is_file() and canonical.is_relative_to(verification_root)
        check(valid,'collector evidence outside verification '+e['path'])
        if not valid:collector_scope_errors.append(e['path'])
    if not f.is_file():continue
    loc=e['locator'];check(bool(loc),'missing locator '+e['path'])
    if not loc:continue
    try:
        if loc.startswith('line'):
            m=re.match(r'^lines? (\d+)(?:-(\d+))?(?::\s*(.*))?$',loc)
            check(bool(m),'unsupported line locator '+e['path']+':'+loc)
            if not m:continue
            n=len(file_lines(f));start=int(m[1]);end=int(m[2] or m[1]);check(1<=start<=end<=n,'invalid line range '+e['path']+':'+loc)
            if m[3]:
                obj=json.loads(file_lines(f)[start-1])
                for field in m[3].split(','):resolve(obj,field.strip());json_field_count+=1
        else:
            obj=json.loads(f.read_text())
            for field in loc.split(','):resolve(obj,field.strip());json_field_count+=1
    except (KeyError,IndexError,ValueError,TypeError) as exc:issues.append('unresolved evidence locator '+e['path']+':'+loc+': '+str(exc))
    if e['origin']=='run':check(not e['path'].startswith('collection/'),'collector artifact labeled run')
# Correlate all tool_event_ref records to original session/turn/call identity.
nav={(x['session_id'],x['turn_id'],x['call_id']):x for x in records}
def tool_record(ref):
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id']);check(key in nav,'missing tool identity '+str(key));return nav.get(key)
for x in d['stage_attempts']:
    check(x['delivery_id'] is None or x['delivery_id'] in delivery_ids,'invalid stage delivery')
    if x['started_at'] and x['finished_at']:check(epoch_seconds(x['started_at'])<=epoch_seconds(x['finished_at']),'reversed stage interval '+x['attempt_id'])
    if x['finished_at']:check(epoch_seconds(x['finished_at'])<=epoch_seconds(d['run']['ended_at']),'stage ended after cutoff')
    ref=x['parameters'].get('tool_event_ref');record=tool_record(ref) if ref else None
    if record:
        submit_ref=record['evidence']['submitted_at'][0];original=raw(submit_ref);check(x['submitted_at']==original['timestamp'],'stage submission differs from raw function_call '+x['attempt_id'])
        check(original['payload']['call_id']==ref['call_id'],'function_call identity mismatch')
        if not x['task_id'] and ref['scope']=='stage_command':
            for k in ['started_at','finished_at','result_observed_at']:check(x[k]==record[k],'local command time mismatch '+x['attempt_id']+':'+k)
        if not x['task_id'] and ref['scope']=='command_container':check(x['started_at'] is None and x['finished_at'] is None,'internal command interval invented')
    for q in x['parameters'].get('action_refs',[]):tool_record(q)
    if x['task_id']:
        check(x['platform_status'] is not None,'platform task status missing')
        term=tool_record(x['parameters']['first_terminal_tool_event_ref']);check(term['result_observed_at']==x['result_observed_at'],'platform observation mismatch')
        check(x['parameters']['platform_created_at']!=x['submitted_at'],'platform-created timestamp substituted for submission')
    for k in ['local_build_refs','local_test_attempt_refs']:
        for aid in x['parameters'].get(k,[]):check(aid in attempts,'missing referenced local attempt '+aid)
wait_ids=[]
for x in d['ab_cd_wait_traces']:
    check(x['attempt_id'] in attempts,'unknown wait attempt')
    if x['attempt_id'] in attempts:check(x['task_id']==attempts[x['attempt_id']]['task_id'] and x['stage']==attempts[x['attempt_id']]['stage'],'wait task/stage mismatch')
    for w in x['waits']:
        wait_ids.append(w['wait_id']);lo,hi=w['lower_bound_seconds'],w['upper_bound_seconds']
        if lo is not None and hi is not None:check(lo<=hi,'reversed wait bounds')
        if w['started_at'] and w['finished_at']:check(epoch_seconds(w['started_at'])<=epoch_seconds(w['finished_at']),'reversed exact wait interval')
check(len(set(wait_ids))==len(wait_ids),'duplicate wait IDs')
completion_ids=[x['event_id'] for x in d['completion_interceptions']['events']];check(len(set(completion_ids))==len(completion_ids),'duplicate Completion interception')
usage_keys=[(x['session_id'],x['call_id']) for x in d['model_usage']];check(len(set(usage_keys))==len(usage_keys),'duplicate model usage')
for x in d['model_usage']:
    e=x['evidence'][0];m=re.match(r'^line (\d+)',e['locator']);original=json.loads(file_lines(R/e['path'])[int(m[1])-1]);v=original['payload']['info']['last_token_usage']
    for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:check(x[k]==v.get(k),'model usage differs from raw '+x['call_id']+':'+k)
runner_audit=json.load(open(V/'runner-input-audit.json'))
original_input=V.parent/'collect-input.json'
check(Path(runner_audit['source_path']).resolve()==original_input.resolve(),'runner facts source path mismatch')
check(runner_audit['source_sha256']==hashlib.sha256(original_input.read_bytes()).hexdigest(),'runner facts source fingerprint mismatch')
check(runner_audit['run']==INPUT['run'] and runner_audit['delivery_snapshots']==INPUT['delivery_snapshots'],'runner facts extraction changed original values')
import sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.ariadne_execution import load_execution as load_standard_outer, VERSION as OUTER_VERSION
outer=load_standard_outer(d,R,verify_raw=True)
check(outer['version']==OUTER_VERSION and outer['run_id']==INPUT['run']['run_id'],'standard outer identity mismatch')
detail=json.load(open(V/'ariadne-execution-detail.json'))
check(detail['run_id']==INPUT['run']['run_id'] and detail['session_id']==outer['session_id'],'supplemental outer identity mismatch')
raw_events=R/('evidences/ariadne/sessions/'+outer['session_id']+'/events.jsonl')
raw_event_rows=[json.loads(line) for line in raw_events.read_text().splitlines()]
check([row['event'] for row in detail['events']]==raw_event_rows,'supplemental event detail differs from raw archive')
usage_audit=json.load(open(V/'usage-audit.json'));expected_summary=compute_summary(d,usage_audit['complete']);check(d['summary']==expected_summary,'summary differs from complete recomputation')
check(d['summary']['total_tokens']==usage_audit['raw_total_tokens'],'token audit total mismatch')
check(usage_audit['complete']==all(x['matches_cumulative'] for x in usage_audit['session_checks']),'token completeness conflicts with cumulative audit')
check(d['summary']['platform_wait_seconds']<=d['summary']['wall_time_seconds'],'platform interval union exceeds run duration')
report={'schema_errors':schema_errors,'link_and_time_errors':issues,'evidence_reference_count':len(refs),'json_field_reference_count':json_field_count,'unique_evidence_files':len(set(e['path'] for e in refs)),'messages':len(d['messages']),'deliveries':len(d['deliveries']),'requirements':len(d['requirement_checks']),'attempts':len(ids),'stage_counts':dict(collections.Counter(x['stage'] for x in d['stage_attempts'])),'runtime_only_stage_evidence':all(any(e['origin']=='run' for e in x['evidence']) for x in d['stage_attempts']),'all_summary_fields_recomputed':d['summary']==expected_summary,'collector_evidence_references':sum(x['origin']=='collector' for x in refs),'collector_evidence_scope_errors':collector_scope_errors,'standard_outer_raw_equality_verified':True,'supplemental_events_raw_equality_verified':[row['event'] for row in detail['events']]==raw_event_rows,'runner_input_provenance_verified':runner_audit['source_sha256']==hashlib.sha256(original_input.read_bytes()).hexdigest() and runner_audit['run']==INPUT['run'] and runner_audit['delivery_snapshots']==INPUT['delivery_snapshots'],'summary':d['summary']}
(V/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='summary'},ensure_ascii=False,indent=2));print('PLATFORM_WAIT',repr(d['summary']['platform_wait_seconds']))
assert not schema_errors and not issues
