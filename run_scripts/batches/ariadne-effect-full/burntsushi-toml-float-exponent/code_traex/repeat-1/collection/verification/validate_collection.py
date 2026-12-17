import json, sys, re, hashlib
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parent/'validator-deps'))
import jsonschema
V=Path(__file__).resolve().parent;B=V.parents[1]
inp=json.loads((B/'collection/collect-input.json').read_text())
path=Path(inp['output_file'])
def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate key '+k)
        d[k]=v
    return d
d=json.loads(path.read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
case=json.loads((B/'case_snapshot/case.json').read_text())
assert d['run']==inp['run']
assert {m['message_order'] for m in d['messages']}=={m['order'] for m in case['messages']}
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in scoring['deliveries']}
expected={(dl['delivery_id'],r) for dl in scoring['deliveries'] for r in dl['requirement_ids']}
assert {(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}==expected
attempts={a['attempt_id']:a for a in d['stage_attempts']}
assert len(attempts)==len(d['stage_attempts'])
tasks=[a['task_id'] for a in d['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))
for dl in d['deliveries']:
    for ref in dl['stage_refs']:assert ref['attempt_id'] in attempts
    assert dl['window_opened_at'] and dl['cutoff_at']
    for k in ['window_opened_at','snapshot_at','cutoff_at']:
        assert datetime.fromisoformat(dl[k].replace('Z','+00:00'))<=datetime.fromisoformat(d['run']['ended_at'].replace('Z','+00:00'))
for trace in d['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
    ids=[w['wait_id'] for w in trace['waits']];assert len(ids)==len(set(ids))
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
for a in d['stage_attempts']:
    times=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(datetime.fromisoformat(t.replace('Z','+00:00'))<=datetime.fromisoformat(d['run']['ended_at'].replace('Z','+00:00')) for t in times)
    if a['finished_at'] and a['result_observed_at']:assert datetime.fromisoformat(a['finished_at'].replace('Z','+00:00'))<=datetime.fromisoformat(a['result_observed_at'].replace('Z','+00:00'))
usage=[(x['session_id'],x['call_id']) for x in d['model_usage']];assert len(usage)==len(set(usage))
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
refs=[]
file_cache={}
def read_text(p):
    if p not in file_cache:file_cache[p]=p.read_text()
    return file_cache[p]
def select(root,expression):
    values=[root]
    pattern=r'\$|\.([A-Za-z_][A-Za-z_0-9]*)|\[([^]]+)\]'
    matched=list(re.finditer(pattern,expression))
    assert ''.join(m.group(0) for m in matched)==expression,expression
    for m in matched:
        field,selector=m.groups()
        if field:
            assert all(isinstance(v,dict) and field in v for v in values),expression
            values=[v[field] for v in values]
        elif selector is not None:
            assert all(isinstance(v,list) for v in values),expression
            if selector=='*':values=[x for v in values for x in v]
            elif selector.isdigit():values=[v[int(selector)] for v in values]
            else:
                key,wanted=selector.split('=',1)
                wanted=json.loads(wanted) if wanted.isdigit() else wanted
                values=[x for v in values for x in v if isinstance(x,dict) and x.get(key)==wanted]
                assert values,expression
    return values
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=Path(x['path']);p=(p if p.is_absolute() else B/p).resolve()
            assert p.is_file(),x
            if x['origin']=='run':
                assert p.is_relative_to((B/'evidences').resolve()) or p==(B/'result.json').resolve(),('non-runtime evidence marked as runtime',x)
            else:
                assert p.is_relative_to(V),('collector evidence outside verification_dir',x)
            content=read_text(p);lines=content.splitlines();loc=x['locator'] or ''
            match=re.search(r'\blines?\s+(\d+)(?:[–-](\d+))?(?:, (\d+))?',loc)
            if match:
                assert all(1<=int(n)<=len(lines) for n in match.groups() if n),x
            if 'call_id=' in loc:
                call=loc.split('call_id=',1)[1].split(';',1)[0]
                records=[json.loads(lines[int(n)-1]) for n in match.groups() if n]
                assert len(records)==2
                assert records[0]['payload']['type']=='function_call'
                assert records[1]['payload']['type']=='function_call_output'
                assert all(r['payload']['call_id']==call for r in records),x
            selectors=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[[^]]+\])*',loc)
            if selectors:
                root=json.loads(content) if p.suffix=='.json' else json.loads(lines[int(match.group(1))-1]) if p.suffix=='.jsonl' and match else None
                assert root is not None,('JSON locator has no JSON context',x)
                for expression in selectors:select(root,expression)
            refs.append(x)
        for value in x.values():walk(value)
    elif isinstance(x,list):
        for value in x:walk(value)
walk(d)
runtime_input=json.loads(read_text((B/'evidences/collect-input.json').resolve()))
assert runtime_input['run']==inp['run'] and runtime_input['delivery_snapshots']==inp['delivery_snapshots']
raw_messages=json.loads((B/'evidences/messages.json').read_text())
for m in d['messages']:
    actual=next(x for x in raw_messages if x['message_order']==m['message_order'])
    assert all(m[k]==actual[k] for k in ['sent_at','received_at','responded_at'])
for dl in d['deliveries']:
    snapshot=next(x for x in runtime_input['delivery_snapshots'] if x['delivery_id']==dl['delivery_id'])
    assert dl['snapshot_at']==snapshot['snapshot_at']
    for ref in dl['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==dl['delivery_id'] and ref['reused_at'] is None
for a in d['stage_attempts']:
    assert a['delivery_id'] in {x['delivery_id'] for x in d['deliveries']}
    assert a['message_order'] in {x['message_order'] for x in d['messages']}
    if a['task_id']:
        p=next((B/'evidences/dev-sim-data/tasks').glob('*/'+a['task_id']+'/task.json'))
        raw=json.loads(p.read_text());assert a['submitted_at']==raw['created_at']
        assert all(a['parameters'][k]==v for k,v in raw['parameters'].items())
        response_path=next(e['path'] for e in a['evidence'] if e['path'].endswith('get.json'))
        response=json.loads((B/response_path).read_text())
        assert all(a[k]==response[k] for k in ['started_at','finished_at'])
        assert a['platform_status']==response['status']
        if a['result_observed_at']:
            evidence=a['evidence'][3]
            line=int(re.search(r'lines \d+, (\d+)',evidence['locator']).group(1))
            event=json.loads((B/evidence['path']).read_text().splitlines()[line-1])
            assert a['result_observed_at']==event['timestamp']
for u in d['model_usage']:
    e=u['evidence'][0];line=int(re.search(r'line (\d+)',e['locator']).group(1))
    record=json.loads((B/e['path']).read_text().splitlines()[line-1])['payload']
    assert record['session_id']==u['session_id'] and record['response_id']==u['call_id']
    assert all(u[k]==record['usage'][k] for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens'])
def elapsed(a,b):
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),6) if a and b else None
assert d['summary']['wall_time_seconds']==elapsed(d['run']['started_at'],d['run']['ended_at'])
assert d['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in d['messages']]
assert d['summary']['delivery_elapsed_seconds']==[{'delivery_id':dl['delivery_id'],'seconds':elapsed(dl['started_at'],dl['finished_at'])} for dl in d['deliveries']]
assert d['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in d['stage_attempts']]
intervals=sorted((datetime.fromisoformat(a['submitted_at'].replace('Z','+00:00')),datetime.fromisoformat((a['finished_at'] or d['run']['ended_at']).replace('Z','+00:00'))) for a in d['stage_attempts'] if a['task_id'])
merged=[]
for low,high in intervals:
    if merged and low<=merged[-1][1]:merged[-1]=(merged[-1][0],max(high,merged[-1][1]))
    else:merged.append((low,high))
assert d['summary']['platform_wait_seconds']==round(sum((high-low).total_seconds() for low,high in merged),6)
manifest=json.loads((B/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json').read_text())
candidate=B/runtime_input['delivery_snapshots'][0]['path']
assert all(hashlib.sha256((candidate/e['path']).read_bytes()).hexdigest()==e['sha256'] for e in manifest['manifest'] if e['type']=='file')
verification=json.loads((V/'verification-results.json').read_text())
assert all(r['exit_code']==0 and 'EXIT_CODE 0' in (B/r['log']).read_text() for r in verification)
report={'json_schema':'valid draft 2020-12, all fields and date-time checked','duplicate_keys':False,'non_finite_numbers':False,'run_identity':'matches input and runtime archive','planned_messages':len(d['messages']),'declared_deliveries':len(d['deliveries']),'requirement_checks':len(d['requirement_checks']),'stage_attempts':len(d['stage_attempts']),'unique_platform_tasks':len(tasks),'unique_model_calls':len(usage),'evidence_refs_checked':len(refs),'evidence_provenance_and_locators':'valid','references_and_times':'valid','platform_and_usage_raw_records':'matched','all_summary_values':'recomputed and matched','delivery_manifest_and_independent_logs':'matched','candidate_file':str(path.relative_to(B))}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
