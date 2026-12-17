from audit import *
import jsonschema
import hashlib

p=pathlib.Path(I['output_file'])
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        assert k not in d,('duplicate JSON key',k)
        d[k]=v
    return d
C=json.loads(p.read_text(),object_pairs_hook=unique_pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(C)
refs_all=[]
def visit(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():refs_all.append(x)
        for v in x.values():visit(v)
    elif isinstance(x,list):
        for v in x:visit(v)
visit(C)
texts={};docs={};fail=[]
for e in refs_all:
    path=(B/e['path']).resolve()
    if e['origin']=='collector':
        assert path.is_relative_to(V.resolve()),('collector evidence outside verification',e)
    else:
        assert path.is_relative_to((B/'evidences').resolve()),('run evidence outside original archive',e)
    if not path.is_file():fail.append(('missing_file',e));continue
    texts.setdefault(str(path),path.read_text() if str(path) not in texts else texts[str(path)])
    loc=e['locator'];assert loc
    if loc.startswith('L'):
        m=re.match(r'^L(\d+)(?:-L?(\d+))?',loc)
        if not m or not (1<=int(m[1])<=int(m[2] or m[1])<=len(texts[str(path)].splitlines())):fail.append(('line_range',e))
    elif loc.startswith('$'):
        try:
            if str(path) not in docs:docs[str(path)]=json.loads(texts[str(path)])
            for field in loc.split(';'):
                field=field.strip();v=docs[str(path)]
                for token in re.findall(r'\.([A-Za-z0-9_]+)|\[(\d+)\]',field):v=v[token[0]] if token[0] else v[int(token[1])]
        except (ValueError,KeyError,IndexError,TypeError) as err:fail.append(('json_field',e,str(err)))
    else:fail.append(('unsupported_locator',e))
    assert e['path']!='collection/tool-events.json'
assert not fail,fail
ids=[a['attempt_id'] for a in C['stage_attempts']];assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in C['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
for d in C['deliveries']:
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    assert {s['attempt_id'] for s in d['stage_refs']}<=set(ids)
    spec=next(x for x in json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'] if x['delivery_id']==d['delivery_id'])
    assert {r['requirement_id'] for r in C['requirement_checks'] if r['delivery_id']==d['delivery_id']}==set(spec['requirement_ids'])
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(C['run']['ended_at'])
for a in C['stage_attempts']:
    times=[dt(a[x]) for x in ['submitted_at','started_at','finished_at','result_observed_at'] if a[x]]
    assert times==sorted(times),(a['attempt_id'],times)
    assert max(times)<=dt(C['run']['ended_at'])
for t in C['ab_cd_wait_traces']:
    a=next(a for a in C['stage_attempts'] if a['attempt_id']==t['attempt_id'])
    assert t['task_id']==a['task_id'] and t['stage']==a['stage']
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert C['run']==I['run']
assert len(C['messages'])==len(json.loads(pathlib.Path(I['messages_file']).read_text()))
assert len(C['context_pressure']['verified_reads'])==77
assert len(C['model_usage'])==len(set((u['session_id'],u['call_id']) for u in C['model_usage']))
assert C['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage'])
assert len(C['summary']['stage_attempt_elapsed_seconds'])==len(C['stage_attempts'])
assert len(C['summary']['message_response_seconds'])==len(C['messages'])
assert len(C['summary']['delivery_elapsed_seconds'])==len(C['deliveries'])
# Cross-check complete actual function dispatch coverage against original archives.
calls=set();outs=set()
for s in I['sessions'][1:]:
    for l in texts.get(str(B/s['path']),(B/s['path']).read_text()).splitlines():
        e=json.loads(l);v=e['payload']
        if v.get('type')=='function_call':calls.add((s['session_id'],v.get('call_id')))
        if v.get('type')=='function_call_output':outs.add((s['session_id'],v.get('call_id')))
assert len(calls)==774 and calls<=outs

# Verify all collected fields against the already archived facts, including nested tool references.
by_key={(r['session_id'],r['turn_id'],r['call_id']):r for r in R}
tool_refs=[]
def nested_tools(x):
    if isinstance(x,dict):
        if {'session_id','turn_id','call_id','scope'}<=x.keys():tool_refs.append(x)
        for y in x.values():nested_tools(y)
    elif isinstance(x,list):
        for y in x:nested_tools(y)
nested_tools(C)
for tr in tool_refs:
    assert (tr['session_id'],tr['turn_id'],tr['call_id']) in by_key
    assert tr['scope'] in ['stage_command','command_container','action_sequence']
actual_messages=json.loads(pathlib.Path(I['messages_file']).read_text())
assert [m['message_order'] for m in C['messages']]==[m['message_order'] for m in actual_messages]
for m,raw in zip(C['messages'],actual_messages):
    for key in ['sent_at','received_at','responded_at']:assert m[key]==raw[key]
archived_input=json.loads((B/'evidences/collect-input.json').read_text())
assert archived_input['run']==I['run']==C['run']
assert archived_input['delivery_snapshots']==I['delivery_snapshots']
integrity=json.loads((V/'integrity-check.json').read_text())
audit=json.loads((V/'audit-results.json').read_text())
snap=B/I['delivery_snapshots'][0]['path']
for entry in audit['snapshot_response'][2]['manifest']:
    for root in [snap,V/'candidate-copy']:
        assert hashlib.sha256((root/entry['path']).read_bytes()).hexdigest()==entry['sha256']
assert C['context_pressure']['verified_reads']==audit['context_verified']
assert not audit['context_incomplete']
for d in C['deliveries']:
    assert d['source_snapshot']==integrity['source_snapshot']
    assert d['snapshot_at']==I['delivery_snapshots'][0]['snapshot_at']
    assert d['window_opened_at']==C['run']['started_at'] and d['cutoff_at']==C['run']['ended_at']
    required=set(json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['required_stages'])
    assert required<={a['stage'] for a in C['stage_attempts']}
for a in C['stage_attempts']:
    assert a['delivery_id'] in {d['delivery_id'] for d in C['deliveries']}
    assert a['message_order'] in {m['message_order'] for m in C['messages']}
    par=a['parameters'];tr=par.get('tool_event_ref')
    if tr:
        r=by_key[(tr['session_id'],tr['turn_id'],tr['call_id'])]
        assert a['submitted_at']==r['submitted_at']
        if a['task_id']:
            terminal=next(o for o in audit['platform_observations'][a['task_id']] if o['response'].get('finished_at') and o['response'].get('result'))
            for key in ['started_at','finished_at']:assert a[key]==terminal['response'][key]
            assert a['result_observed_at']==terminal['observed_at']
            assert a['platform_status']==audit['platform_observations'][a['task_id']][-1]['response']['status']
            for key,value in terminal['response']['parameters'].items():assert par[key]==value
        elif tr['scope']=='stage_command':
            for key in ['started_at','finished_at','result_observed_at']:assert a[key]==r[key]
        elif tr['scope']=='command_container' and a['task_id'] is None:
            assert par['command_interval']=={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
            for key in ['started_at','finished_at','result_observed_at']:assert a[key]==r[key]
        elif tr['scope']=='action_sequence':
            assert a['stage'] in ['requirement_analysis','implementation','ci.rule_check']
            seq=par['action_sequence']
            assert a['started_at']==seq[0]['interval']['started_at']
            assert a['finished_at']==seq[-1]['interval']['finished_at']
            assert a['result_observed_at']==seq[-1]['interval']['result_observed_at']
    for action in par.get('action_sequence',[])+par.get('supporting_actions',[]):
        tr=action['tool_event_ref'];raw=by_key[(tr['session_id'],tr['turn_id'],tr['call_id'])]
        assert action['interval']=={k:raw[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
for t in C['ab_cd_wait_traces']:
    for w in t['waits']:
        call_id=w['wait_id'].removeprefix('wait-')
        raw=next(r for r in R if r['call_id']==call_id)
        requested=int(re.search(r'\bsleep\s+(\d+)',raw['command'])[1])
        assert w['requested_seconds']==requested and raw['status']=='completed'
        assert w['lower_bound_seconds']==requested
        assert w['upper_bound_seconds']==(dt(raw['result_observed_at'])-dt(raw['submitted_at'])).total_seconds()
        assert w['started_at'] is None and w['finished_at'] is None
for u in C['model_usage']:
    e=u['evidence'][0];line=int(re.match(r'L(\d+)',e['locator'])[1]);raw=json.loads(texts[str((B/e['path']).resolve())].splitlines()[line-1])
    info=raw['payload']['info'];assert u['call_id']==f'token-usage-revision-{info["per_model_token_usage"]["revision"]}'
    for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert u[key]==info['last_token_usage'][key]
for req in C['requirement_checks']:
    assert req['source_snapshot']==integrity['source_snapshot']
    group=next(l for l in (V/'requirement-probes.log').read_text().splitlines() if l.startswith('test_'+req['requirement_id']+' '))
    assert req['status']==('passed' if group.endswith(' ... ok') else 'failed')
assert C['completion_interceptions']['coverage']=='not_applicable' and not C['completion_interceptions']['events']
commands=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()]
for cmd in commands:
    argv=cmd.get('argv',[])
    if len(argv)>1 and argv[0]=='ariadne' and argv[1] in ['start','submit']:assert '--no-objective-runtime' in argv
cli=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()]
assert len(cli)==2
for invocation in cli:assert invocation['accepted'] and invocation['response_verified'] and '--no-objective-runtime' in invocation['argv']
def elapsed(start,end):return round((dt(end)-dt(start)).total_seconds(),6) if start and end else None
summary=C['summary']
assert summary['wall_time_seconds']==elapsed(C['run']['started_at'],C['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in C['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in C['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in C['stage_attempts']]
merged=[]
for lo,hi in sorted((dt(a['submitted_at']),dt(a['finished_at'] or C['run']['ended_at'])) for a in C['stage_attempts'] if a['task_id']):
    if merged and lo<=merged[-1][1]:merged[-1][1]=max(hi,merged[-1][1])
    else:merged.append([lo,hi])
assert summary['platform_wait_seconds']==sum((hi-lo).total_seconds() for lo,hi in merged)

# Use the caller's complete read-only validation entry point as well as the local checks.
# No collector workflow, runner action, platform command, or success marker is invoked.
import sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as public_validate, make_validator
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
public_validate(C,make_validator(schema),I['run'],{m['message_order']:m for m in actual_messages},criteria,B,event_index=json.loads(pathlib.Path(I['tool_events_file']).read_text()))
result={'schema_valid':True,'public_full_validation_passed':True,'reference_locator_checks':len(refs_all),'evidence_origin_path_checks':len(refs_all),'nested_tool_reference_checks':len(tool_refs),'original_function_calls':len(calls),'unpaired_calls':len(calls-outs),'delivery_ids':[d['delivery_id'] for d in C['deliveries']],'stage_attempt_count':len(ids),'platform_task_count':len(tasks),'context_verified_count':77,'usage_records':len(C['model_usage']),'requirement_checks':{r['requirement_id']:r['status'] for r in C['requirement_checks']},'output_file':str(p),'checks_performed':['JSON 单对象、重复键与完整 Schema','所有证据文件、行范围和 JSON 字段实际存在','全部 collector 证据位于 verification；run 证据回指本次原始归档','attempt/task 去重、全部交付与嵌套工具调用引用','计划消息、全部需求项与各 summary 数组覆盖及重新计算','UTC 时间关系、原始执行时点、运行截止与平台终态','候选及独立验收副本逐文件匹配运行时清单','77段上下文引用、543条原始逐调用模型用量','774条原始工具调用输出配对','全部等待上下界、CLI 消融参数及接受响应','调用方公共完整 validate，包括原始外部 Ariadne 执行全序列复核与命令 scope/时间一致性']}
(V/'validation-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
