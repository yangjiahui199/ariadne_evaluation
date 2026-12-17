import json,pathlib,re,datetime,hashlib,collections
import jsonschema
from decimal import Decimal

V=pathlib.Path(__file__).resolve().parent
R=V.parents[1]
I=json.load(open(R/'collection/collect-input.json'))
input_evidence=json.load(open(V/'run-input-evidence.json'))
assert input_evidence['source_path']=='collection/collect-input.json'
assert input_evidence['source_sha256']==hashlib.sha256((R/input_evidence['source_path']).read_bytes()).hexdigest()
assert input_evidence['source_locators']==['$.run','$.delivery_snapshots']
assert input_evidence['run']==I['run']
assert input_evidence['delivery_snapshots']==I['delivery_snapshots']
schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        assert k not in d, 'duplicate JSON key: '+k
        d[k]=v
    return d
x=json.load(open(I['output_file']),object_pairs_hook=no_duplicates)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run']==I['run']
assert [m['message_order'] for m in x['messages']]==list(range(1,10))
messages=json.load(open(I['messages_file']))
for message,original in zip(x['messages'],messages):
    assert all(message[key]==original.get(key) for key in ['message_order','sent_at','received_at','responded_at','turn_ended_at'])
s=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in s['deliveries']}
assert {(r['delivery_id'],r['requirement_id']) for r in x['requirement_checks']}=={(d['delivery_id'],r) for d in s['deliveries'] for r in d['requirement_ids']}
attempts={a['attempt_id']:a for a in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
for d in x['deliveries']:
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    for r in d['stage_refs']:
        assert r['attempt_id'] in attempts
        if r['use']=='current':assert attempts[r['attempt_id']]['delivery_id']==d['delivery_id']
for t in x['ab_cd_wait_traces']:
    assert t['attempt_id'] in attempts and attempts[t['attempt_id']]['task_id']==t['task_id']
    for w in t['waits']:
        assert w['lower_bound_seconds'] is None or w['upper_bound_seconds'] is None or w['lower_bound_seconds']<=w['upper_bound_seconds']
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
for a in attempts.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(a[k])<=dt(I['run']['ended_at']), (a['attempt_id'],k)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['submitted_at'] and a['finished_at']:assert dt(a['submitted_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
line_counts={};evidence_count=0;file_lines={};json_files={};origin_counts=collections.Counter()
def json_path_exists(document,path):
    values=[document];pos=1
    pattern=re.compile(r'\.([A-Za-z_][A-Za-z_0-9]*)|\["([^"\n]+)"\]|\[(\d+)\]|\[\?\(@\.([A-Za-z_][A-Za-z_0-9]*)==("[^"\n]*"|\d+)\)\]')
    while pos<len(path):
        match=pattern.match(path,pos);assert match,('unsupported locator',path,pos)
        key,quoted,index,field,wanted=match.groups();new=[]
        for value in values:
            if key or quoted:
                name=key or quoted
                if isinstance(value,dict) and name in value:new.append(value[name])
            elif index is not None:
                if isinstance(value,list) and int(index)<len(value):new.append(value[int(index)])
            elif isinstance(value,list):
                new.extend(v for v in value if isinstance(v,dict) and v.get(field)==json.loads(wanted))
        values=new;pos=match.end()
    return bool(values)
def walk(a):
    global evidence_count
    if isinstance(a,dict):
        if set(a)=={'path','locator','origin','note'}:
            p=R/a['path'];assert p.is_file(),str(p)
            assert a['locator'],a
            assert a['path']!='collection/tool-events.json',a
            relative=p.resolve().relative_to(R.resolve())
            if relative.parts[0]=='collection':assert a['origin']=='collector',a
            if a['origin']=='run':assert relative.parts[0]=='evidences',a
            if a['origin']=='collector':
                assert p.resolve().is_relative_to(pathlib.Path(I['verification_dir']).resolve()),a
                assert p.resolve().is_file(),a
            origin_counts[a['origin']]+=1
            evidence_count+=1
            if p not in file_lines:file_lines[p]=p.read_text().splitlines()
            for start,end in re.findall(r'\bL(\d+)(?:-L?(\d+))?',a['locator']):
                if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                assert 1<=int(start)<=line_counts[p],a
                if end:assert int(start)<=int(end)<=line_counts[p],a
            paths=[part.strip() for part in a['locator'].split(';') if part.strip().startswith('$')]
            if paths:
                anchor=re.search(r'\bL(\d+)\b',a['locator'])
                if anchor:document=json.loads(file_lines[p][int(anchor[1])-1])
                else:
                    if p not in json_files:json_files[p]=json.loads(p.read_text())
                    document=json_files[p]
                for path in paths:assert json_path_exists(document,path),a
        for v in a.values():walk(v)
    elif isinstance(a,list):
        for v in a:walk(v)
walk(x)
assert len(x['summary']['message_response_seconds'])==len(x['messages'])
assert {r['delivery_id'] for r in x['summary']['delivery_elapsed_seconds']}=={d['delivery_id'] for d in x['deliveries']}
assert {r['attempt_id'] for r in x['summary']['stage_attempt_elapsed_seconds']}==set(attempts)
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
def exact_time(value):
    main,_,fraction=value[:-1].partition('.')
    base=datetime.datetime.fromisoformat(main+'+00:00')
    epoch=datetime.datetime(1970,1,1,tzinfo=datetime.timezone.utc)
    delta=base-epoch
    return Decimal(delta.days*86400+delta.seconds)+Decimal('0.'+(fraction or '0'))
def duration(start,end):
    return None if start is None or end is None else float(max(Decimal(0),exact_time(end)-exact_time(start)))
assert x['summary']['wall_time_seconds']==duration(x['run']['started_at'],x['run']['ended_at'])
for summary_key,items,id_key,start,end in [
    ('message_response_seconds',x['messages'],'message_order','sent_at','responded_at'),
    ('delivery_elapsed_seconds',x['deliveries'],'delivery_id','started_at','finished_at'),
    ('stage_attempt_elapsed_seconds',x['stage_attempts'],'attempt_id','started_at','finished_at')]:
    expected={item[id_key]:duration(item[start],item[end]) for item in items}
    actual={item[id_key]:item['seconds'] for item in x['summary'][summary_key]}
    assert len(actual)==len(x['summary'][summary_key]) and actual==expected,summary_key
intervals=[]
for attempt in x['stage_attempts']:
    if attempt['task_id']:
        start=attempt['submitted_at'];end=attempt['finished_at'] or x['run']['ended_at']
        assert start and end
        intervals.append((exact_time(start),exact_time(end)))
union=[]
for start,end in sorted(intervals):
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(union[-1][1],end))
    else:union.append((start,end))
expected_wait=float(sum((end-start for start,end in union),Decimal(0)))
assert x['summary']['platform_wait_seconds']==expected_wait
for usage in x['model_usage']:
    evidence=usage['evidence'][0]
    line=int(re.search(r'\bL(\d+)\b',evidence['locator'])[1])
    original=json.loads(file_lines[R/evidence['path']][line-1])
    record=original['payload']
    assert original['type']=='token_usage_record'
    assert usage['session_id']==record['session_id']
    assert usage['call_id']==record['turn_id']+':'+record['response_id']
    for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert usage[key]==record['usage'].get(key)
for requirement in x['requirement_checks']:
    delivery=next(d for d in x['deliveries'] if d['delivery_id']==requirement['delivery_id'])
    assert requirement['source_snapshot']==delivery['source_snapshot']
for declaration in s['deliveries']:
    delivery=next(d for d in x['deliveries'] if d['delivery_id']==declaration['delivery_id'])
    message=messages[declaration['message_orders'][0]-1]
    assert delivery['window_opened_at']==message['received_at']
    assert delivery['cutoff_at']==(x['run']['ended_at'] if declaration['deadline']['event']=='run_end' else message['turn_ended_at'])
    assert delivery['snapshot_at']==next(v['snapshot_at'] for v in I['delivery_snapshots'] if v['delivery_id']==delivery['delivery_id'])
sv=json.load(open(V/'snapshot-verification.json'))
for d in I['delivery_snapshots']:
    p=R/d['path']
    manifest={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file()}
    assert manifest==sv[d['delivery_id']]['files_sha256'],'original archive changed'
assert sv['candidate-audit']['files_sha256']==sv['final-release']['files_sha256']
cd=next(a for a in attempts.values() if a['stage']=='cd')
assert cd['status']=='running' and cd['platform_status']=='running' and cd['finished_at'] is None
assert next(d for d in x['deliveries'] if d['delivery_id']=='final-release')['finished_at'] is None
log=f'Output: {I["output_file"]}\nSchema: Draft 2020-12 validated with format checking\nMessages: {len(x["messages"])}\nDeliveries: {len(x["deliveries"])}\nRequirement checks: {len(x["requirement_checks"])}\nStage attempts: {len(attempts)}\nUnique platform tasks: {len(tasks)}\nEvidence references checked (files, lines, JSON fields, origins): {evidence_count}\nEvidence origins: run={origin_counts["run"]}, collector={origin_counts["collector"]}\nModel responses: {len(x["model_usage"])}\nOriginal delivery archives: unchanged\nT8/T9 files: equal\nAll summary values independently recomputed; platform_wait_seconds={expected_wait}\nID, temporal relationships, stage references and summary coverage: verified\n'
(V/'validation.log').write_text(log)
print(log)
