import json, re, sys, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'python-deps'))
import jsonschema
from collect_facts import B,V,I,T,dt,seconds,local_test_scope,raw
j=json.loads(Path(I['output_file']).read_text())
s=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
issues=[dict(path=list(e.path),error=e.message) for e in jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).iter_errors(j)]
ids=[a['attempt_id'] for a in j['stage_attempts']]
assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in j['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))
assert [m['message_order'] for m in j['messages']]==list(range(1,10))
assert len(j['deliveries'])==7 and len(j['requirement_checks'])==6
assert all(r['attempt_id'] in ids for d in j['deliveries'] for r in d['stage_refs'])
assert all(any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence']) for d in j['deliveries'])
refs=[]
def walk(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():refs.append(x)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(j)
linecounts={}
jsonfiles={}
unique_refs=set()
for e in refs:
    p=(B/e['path']).resolve();assert p.is_file(),str(p);assert e['locator'],e
    if e['origin']=='collector':assert p.is_relative_to(V.resolve()),('collector evidence outside verification',e)
    if e['origin']=='run':assert not p.is_relative_to(V.resolve()),('run evidence inside verification',e)
    assert e['path']!='collection/tool-events.json'
    unique_refs.add((str(p),e['locator'],e['origin']))
    if re.search(r'L\d',e['locator']):
        if p not in linecounts:linecounts[p]=sum(1 for _ in p.open())
        n=linecounts[p]
        for a,z in re.findall(r'L(\d+)(?:-L?(\d+))?',e['locator']):
            assert 1<=int(a)<=n,(e,n)
            if z:assert int(a)<=int(z)<=n,(e,n)
    for path in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',e['locator']):
        if p not in jsonfiles:jsonfiles[p]=json.loads(p.read_text())
        value=jsonfiles[p]
        for field,index in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',path[1:]):
            if field:
                assert isinstance(value,dict) and field in value,('invalid JSON field locator',e,path,field)
                value=value[field]
            else:
                assert isinstance(value,list) and int(index)<len(value),('invalid JSON index locator',e,path,index)
                value=value[int(index)]
assert j['completion_interceptions']['coverage']=='not_applicable'
assert j['completion_interceptions']['events']==[]
assert j['deliveries'][-1]['finished_at'] is None
assert len(j['summary']['message_response_seconds'])==9
assert len(j['summary']['delivery_elapsed_seconds'])==7
assert len(j['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert all(w['lower_bound_seconds'] is None or w['upper_bound_seconds'] is None or w['lower_bound_seconds']<=w['upper_bound_seconds'] for t in j['ab_cd_wait_traces'] for w in t['waits'])
for a in j['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(a[k])<=dt(j['run']['ended_at']),(a['attempt_id'],k)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at']),a['attempt_id']
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at']),a['attempt_id']
    assert next(x['seconds'] for x in j['summary']['stage_attempt_elapsed_seconds'] if x['attempt_id']==a['attempt_id'])==seconds(a['started_at'],a['finished_at'])
    if a['stage']=='ci.unit_test' and a['task_id'] is None:
        ref=a['parameters']['tool_event_ref']
        r=next(r for r in T if (r['session_id'],r['turn_id'],r['call_id'])==(ref['session_id'],ref['turn_id'],ref['call_id']))
        scope,tests,builds,reviews=local_test_scope(a['parameters']['command'])
        assert ref['scope']==scope,(a['attempt_id'],'scope disagrees with actual actions')
        assert ref['scope']==r['scope_hint'],(a['attempt_id'],'scope needs further navigation/raw reconciliation')
        assert a['submitted_at']==r['submitted_at'] and a['result_observed_at']==r['result_observed_at']
        if scope=='stage_command':
            assert a['started_at']==r['started_at'] and a['finished_at']==r['finished_at'],a['attempt_id']
            assert len(tests)==1 and not builds and not reviews,a['attempt_id']
        else:
            assert a['started_at'] is None and a['finished_at'] is None,a['attempt_id']
            assert len(tests)>1 or builds or reviews,a['attempt_id']
        # Read the original call/return rather than treating index hints as facts.
        calls=raw(r,'submitted_at')
        call=next(x for x in calls if x['payload'].get('type')=='function_call')
        assert call['timestamp']==a['submitted_at']
        returns=raw(r,'result_observed_at')
        if a['result_observed_at']:
            assert any(x['timestamp']==a['result_observed_at'] and x['payload'].get('type')=='function_call_output' and x['payload'].get('call_id')==ref['call_id'] for x in returns)
        completed=raw(r,'finished_at')
        for x in completed:
            payload=x['payload']
            if payload.get('item',{}).get('type')=='CommandExecution':
                assert payload['item']['id']==ref['call_id']
                for source_key,time_key in [('started_at_ms','started_at'),('completed_at_ms','finished_at')]:
                    if payload.get(source_key) is not None:
                        from datetime import datetime,timezone
                        expected=datetime.fromtimestamp(payload[source_key]/1000,tz=timezone.utc)
                        assert expected==dt(r[time_key]),(a['attempt_id'],source_key)
assert j['run']==I['run']
runner=json.loads((V/'runner-input-evidence.json').read_text())
assert runner['run']==I['run'] and runner['delivery_snapshots']==I['delivery_snapshots']
assert runner['source_sha256']==hashlib.sha256((B/'collection/collect-input.json').read_bytes()).hexdigest()
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in j['deliveries']}=={d['delivery_id'] for d in scoring['deliveries']}
assert {(r['delivery_id'],r['requirement_id']) for r in j['requirement_checks']}=={(d['delivery_id'],rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
snapshots=json.loads((V/'snapshot-verification.json').read_text())['snapshots']
for d in j['deliveries']:
    declaration=next(x for x in scoring['deliveries'] if x['delivery_id']==d['delivery_id'])
    mo=declaration['message_orders'][0];message=j['messages'][mo-1]
    assert d['window_opened_at']==message['received_at']
    assert d['cutoff_at']==(j['run']['ended_at'] if declaration['deadline']['event']=='run_end' else message['turn_ended_at'])
    original_snapshot=next(x for x in I['delivery_snapshots'] if x['delivery_id']==d['delivery_id'])
    assert d['snapshot_at']==original_snapshot['snapshot_at']
    for key in ['snapshot_at','started_at','finished_at']:
        if d[key] and d['cutoff_at']:assert dt(d[key])<=dt(d['cutoff_at']),(d['delivery_id'],key)
    assert next(x['seconds'] for x in j['summary']['delivery_elapsed_seconds'] if x['delivery_id']==d['delivery_id'])==seconds(d['started_at'],d['finished_at'])
    for ref in d['stage_refs']:
        a=next(a for a in j['stage_attempts'] if a['attempt_id']==ref['attempt_id'])
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for r in j['requirement_checks']:
    assert r['source_snapshot']==next(d['source_snapshot'] for d in j['deliveries'] if d['delivery_id']==r['delivery_id'])
    snap=next(x for x in snapshots if x['delivery_id']==r['delivery_id'])
    if r['method']=='test' and r['status']=='passed':
        assert snap['verification']['exit_code']==0
        log=(B/snap['verification']['log']).read_text();assert 'EXIT_CODE: 0' in log and 'PASS' in log
for m in j['messages']:
    assert next(x['seconds'] for x in j['summary']['message_response_seconds'] if x['message_order']==m['message_order'])==seconds(m['sent_at'],m['responded_at'])
assert j['summary']['wall_time_seconds']==seconds(j['run']['started_at'],j['run']['ended_at'])
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or j['run']['ended_at'])) for a in j['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
assert j['summary']['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),6)
toolkeys={(r['session_id'],r['turn_id'],r['call_id']) for r in T}
def verify_toolrefs(x):
    if isinstance(x,dict):
        if {'session_id','turn_id','call_id','scope'}<=x.keys():
            assert (x['session_id'],x['turn_id'],x['call_id']) in toolkeys,x
            assert x['scope'] in ['stage_command','command_container','action_sequence'],x
        for v in x.values():verify_toolrefs(v)
    elif isinstance(x,list):
        for v in x:verify_toolrefs(v)
verify_toolrefs(j)
assert len({(u['session_id'],u['call_id']) for u in j['model_usage']})==len(j['model_usage'])
known=sum(x['input_tokens']+x['output_tokens'] for x in j['model_usage'] if x['input_tokens'] is not None and x['output_tokens'] is not None)
assert known==j['summary']['total_tokens']
result=dict(schema_errors=issues,evidence_reference_count=len(refs),unique_evidence_references=len(unique_refs),checks=['single JSON object','schema and formats','all planned messages','all declared deliveries and requirements','unique attempt/task IDs','valid stage_refs and tool triples','mandatory Ariadne execution references','collector files under verification','original run evidence outside verification','existing evidence files, line and JSON locators','runner input exact values and fingerprint','no tool index as runtime evidence','local stage scope from actual actions','direct/container stage time rules','original call/CommandExecution/return timestamps','stage and delivery times and cutoff','requirement snapshot and saved probe results','AB/CD bounds','all summary time/token recomputation'],status='passed' if not issues else 'failed')
(V/'schema-validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
assert not issues
