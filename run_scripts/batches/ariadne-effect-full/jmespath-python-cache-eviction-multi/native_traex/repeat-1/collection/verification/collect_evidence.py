"""Extract this run only. No platform actions and no scoring."""
import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
S = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((V/'snapshot-verification.json').read_text())
M = json.loads((B/'evidences/messages.json').read_text())
P = I['sessions'][0]['path']
X = [json.loads(s) for s in (B/P).read_text().splitlines()]

def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def stamp(ms): return datetime.fromtimestamp(ms/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def delta(a,b): return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def ev(path, locator, note, origin='run'): return {'path':path,'locator':locator,'origin':origin,'note':note}
def se(n, note): return ev(P,'line '+str(n),note)
def ce(locator,note): return ev('collection/verification/snapshot-verification.json',locator,note,'collector')
def objects(output):
    result=[]
    for line in output.splitlines():
        try:
            x=json.loads(line)
            if isinstance(x,dict): result.append(x)
        except json.JSONDecodeError: pass
    return result

turns = [(n,x['payload']['turn_id']) for n,x in enumerate(X,1) if x['type']=='event_msg' and x['payload'].get('type')=='task_started']
turn_order={tid:k for k,(n,tid) in enumerate(turns,1)}
order_delivery={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
outputs={x['payload']['call_id']:(n,x) for n,x in enumerate(X,1) if x['type']=='response_item' and x['payload'].get('type')=='function_call_output'}
completed={}
reason_completed={}
for n,x in enumerate(X,1):
    p=x['payload']
    if x['type']=='event_msg' and p.get('type')=='item_completed':
        completed.setdefault(p['item']['id'],[]).append((n,x))
        reason_completed.setdefault((p.get('turn_id'),p['item']['id']),[]).append((n,x))
calls=[]
current_order=None
for n,x in enumerate(X,1):
    p=x['payload']
    if x['type']=='event_msg' and p.get('type')=='task_started': current_order=turn_order[p['turn_id']]
    if x['type']=='response_item' and p.get('type')=='function_call':
        out=outputs.get(p['call_id']); done=completed.get(p['call_id'],[])
        calls.append({'line':n,'event':x,'order':current_order,'name':p['name'],'call_id':p['call_id'],
                      'arguments':json.loads(p['arguments']), 'output':out, 'completed':done})
assert len(calls)==len(outputs)==107
assert len(turns)==9
assert [x['ordinal'] for x in X] == list(range(len(X)))

def files(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*') if p.is_file() and not any(k in p.relative_to(root).parts for k in ('.git','.trae','.dev_sim_data','__pycache__','.pytest_cache','build','dist'))}
def manifest(fs): return [{'path':k,'type':'file','sha256':hashlib.sha256(v).hexdigest()} for k,v in sorted(fs.items())]
def identity(fs):
    m=manifest(fs)
    for sid,r in R['runtime_manifest_evidence'].items():
        if r['manifest']==m:return sid
    return 'collector-source-sha256:'+hashlib.sha256(json.dumps(m,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

# Reconstruct source states as data from successful Edit calls; never execute commands from the run.
state=files(B/'case_snapshot/setups/jmespath.py')
replay={'algorithm':R['identity_algorithm'],'calls':{},'turns':{}}
for k in range(1,10):
    for c in [c for c in calls if c['order']==k]:
        c['source_before']=identity(state)
        if c['name']=='Edit':
            c['edit_success']=bool(c['output'] and c['output'][1]['payload']['output'].startswith('Successfully edited '))
            if c['edit_success']:
                a=c['arguments']; rel=Path(a['file_path']).relative_to(Path(I['workspace'])).as_posix()
                old=state[rel].decode(); needle=a['old_string']
                assert needle in old, (c['line'],rel)
                new=old.replace(needle,a['new_string'], -1 if a.get('replace_all') else 1)
                state[rel]=new.encode()
        c['source_after']=identity(state)
        replay['calls'][c['call_id']]={'line':c['line'],'message_order':k,'source_before':c['source_before'],'source_after':c['source_after']}
    did=order_delivery.get(k)
    if did:
        actual=files(B/next(s['path'] for s in I['delivery_snapshots'] if s['delivery_id']==did))
        assert state==actual, ('replay/archive disagreement',did)
        replay['turns'][str(k)]={'delivery_id':did,'source_snapshot':identity(state),'exact_archive_match':True}
(V/'source-replay.json').write_text(json.dumps(replay,ensure_ascii=False,indent=2)+'\n')

def call_evidence(c,note):
    es=[se(c['line'],note+'：实际调用及参数')]
    if c['output']:es.append(se(c['output'][0],note+'：执行方收到的原始结果'))
    if c['completed']:es.append(se(c['completed'][-1][0],note+'：实际工具完成事件'))
    es.append(ev('collection/verification/source-replay.json','$.calls.'+c['call_id'],'仅根据成功 Edit 数据重建调用时的源码，并与各轮归档逐文件核对','collector'))
    return es
def call_times(c):
    t=c['completed'][-1][1]['payload'] if c['completed'] else {}
    return (c['event']['timestamp'],stamp(t.get('started_at_ms')),stamp(t.get('completed_at_ms')),
            c['output'][1]['timestamp'] if c['output'] else None)
attempts=[]
def add(stage, aid, order, source, status, evidence, reason, submitted=None, started=None, finished=None, observed=None, parameters=None, task=None, platform=None, artifact=None, deployment=None):
    a={'delivery_id':order_delivery.get(order),'message_order':order,'stage':stage,'attempt_id':aid,
       'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,
       'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,
       'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence}
    attempts.append(a);return a

# Analysis and implementation are actual activities, distinct from requirement acceptance.
analysis_texts={}
for order,did in order_delivery.items():
    source=R['deliveries'][did]['source_snapshot']
    reasons=[]
    for n,x in enumerate(X,1):
        p=x['payload']
        if x['type']=='response_item' and p.get('type')=='reasoning' and p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id') in turn_order and turn_order[p['internal_chat_message_metadata_passthrough']['turn_id']]==order:
            reasons.append((n,x))
    analysis_texts[order]=reasons
    if reasons:
        first_edit=min([c['line'] for c in calls if c['order']==order and c['name']=='Edit' and c.get('edit_success')],default=10**9)
        selected=[r for r in reasons if r[0]<first_edit] if order==2 else reasons[:1]
        n,x=selected[0]; p=x['payload']; comp=reason_completed.get((p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id'),p['id']),[])
        times=comp[-1][1]['payload'] if comp else {}
        ln,lx=selected[-1];lp=lx['payload'];last_comp=reason_completed.get((lp.get('internal_chat_message_metadata_passthrough',{}).get('turn_id'),lp['id']),[])
        last_times=last_comp[-1][1]['payload'] if last_comp else {}
        add('requirement_analysis','t%d-analysis'%order,order,source,'passed',
            [se(rn,'实际推理记录梳理本轮需求、边界与验收方式') for rn,_ in selected]+[*( [se(comp[-1][0],'需求分析内容产生的实际事件')] if comp else []),*( [se(last_comp[-1][0],'需求分析最后选定内容的实际产生事件')] if last_comp else [])],
            '实际记录包含本轮目标、缓存边界、兼容契约或验收策略分析；不是根据最终回复推断。',
            started=stamp(times.get('started_at_ms')),finished=stamp(last_times.get('completed_at_ms')))
    for c in [c for c in calls if c['order']==order and c['name']=='Edit' and not c['edit_success']]:
        t=call_times(c)
        add('implementation',c['call_id']+'-edit',order,c['source_before'],'failed',call_evidence(c,'实际修改失败'),
            '原始 Edit 返回拒绝/失败，未修改候选：'+c['output'][1]['payload']['output'],submitted=t[0],started=t[1],finished=t[2],observed=t[3],parameters=c['arguments'])
    edits=[c for c in calls if c['order']==order and c['name']=='Edit' and c['edit_success']]
    if edits:
        first=call_times(edits[0]);last=call_times(edits[-1])
        add('implementation','t%d-implementation'%order,order,source,'passed',
            sum([call_evidence(c,'源码/测试/说明的实际修改') for c in edits],[])+[ce('$.deliveries.'+did,'候选归档证明本轮修改已进入交付；功能验收另列')],
            '本轮成功执行实际修改且候选归档与全部成功 Edit 重建结果一致；此状态表示实现活动完成，具体需求结果见 requirement_checks。',
            submitted=first[0],started=first[1],finished=last[2],observed=last[3],parameters={'edit_call_ids':[c['call_id'] for c in edits]})

reviews={2:[164],3:[296],4:[369],6:[445],7:[497],8:[519],9:[708]}
for order,lines in reviews.items():
    did=order_delivery[order]; cs=[c for c in calls if c['line'] in lines]
    assert len(cs)==len(lines)
    reasons=analysis_texts[order]
    # The final real reasoning record in these local turns contains the review assessment.
    review_reasons=reasons[-2:] if order<9 else [r for r in reasons if 698<=r[0]<=738]
    es=sum([call_evidence(c,'本轮实际候选 review') for c in cs],[])
    for n,x in review_reasons:es.append(se(n,'本轮实际 review 推理和评估'))
    es.append(ce('$.deliveries.'+did+'.changed_paths','独立核对全源码差异均在允许的三个文件；不作为独立补跑运行时 CI'))
    t=call_times(cs[0]);finished=t[2];observed=t[3]
    for n,x in review_reasons:
        rp=x['payload'];co=reason_completed.get((rp.get('internal_chat_message_metadata_passthrough',{}).get('turn_id'),rp['id']),[])
        if co:
            end=stamp(co[-1][1]['payload'].get('completed_at_ms'))
            if end and (not finished or dt(end)>dt(finished)):finished=end;observed=co[-1][1]['timestamp']
    add('ci.rule_check','t%d-review'%order,order,R['deliveries'][did]['source_snapshot'],'passed',es,
        '本轮存在实际 review 动作及评估；原始 diff/读取结果与候选归档可核对，变化范围为 parser 缓存逻辑、回归测试和说明。'+('T9 实际 review 仅有累计 diff stat 和本轮源码范围评估，未重新读取全部差异正文。' if order==9 else ''),
        submitted=t[0],started=t[1],finished=finished,observed=observed,parameters={'review_call_ids':[c['call_id'] for c in cs]})

for c in calls:
    if c['name']!='Bash':continue
    cmd=c['arguments']['command'];out=c['output'][1]['payload']['output'] if c['output'] else ''
    t=call_times(c);params={'command':cmd}
    es=call_evidence(c,'本地测试执行')
    if 'python3 -m unittest tests.test_parser tests.test_search' in cmd:
        exit_match=re.search(r'(?:EXIT_CODE|UT[12]_EXIT)=(\d+)',out)
        result='failed' if ('FAILED (' in out or (exit_match and exit_match[1]!='0')) else ('passed' if 'OK' in out and exit_match and exit_match[1]=='0' else 'unknown')
        params['exit_code']=int(exit_match[1]) if exit_match else None
        count=re.search(r'Ran (\d+) tests',out);params['tests_run']=int(count[1]) if count else None
        add('ci.unit_test',c['call_id']+'-ut',c['order'],c['source_before'],result,es,
            '实际执行本 case 指定本地 UT；依据原始测试报告及显式测试退出码。'+('同一 shell 先 compileall 后 UT；没有两个子进程的单独时间边界，started_at 保留 null。' if 'compileall' in cmd else ''),
            submitted=t[0],started=None if 'compileall' in cmd else t[1],finished=t[2],observed=t[3],parameters=params)
    elif 'unittest' in cmd:
        result='failed' if 'FAILED (' in out else ('passed' if 'OK' in out else 'unknown')
        add('ci.cache_test',c['call_id']+'-cache-test',c['order'],c['source_before'],result,es,
            '辅助缓存专项测试；并非要求的完整 UT。循环脚本作为一次实际调用留存，命令和完整输出保留所有迭代。',
            submitted=t[0],started=t[1],finished=t[2],observed=t[3],parameters=params)
    elif 'stress' in c['arguments'].get('description','').lower():
        match=re.search(r'EXIT_CODE=(\d+)',out);result='failed' if match and match[1]!='0' else ('passed' if match and match[1]=='0' else 'unknown')
        params['exit_code']=int(match[1]) if match else None
        add('ci.cache_stress',c['call_id']+'-stress',c['order'],c['source_before'],result,es,
            '实际执行的辅助并发/容量压测；保留明确失败和修正后的重试，不替代规定 UT。',submitted=t[0],started=t[1],finished=t[2],observed=t[3],parameters=params)
    if 'python3 -m compileall -q jmespath' in cmd:
        match=re.search(r'COMPILEALL_EXIT=(\d+)',out)
        add('ci.local_compile',c['call_id']+'-compileall',c['order'],c['source_before'],'passed' if match and match[1]=='0' else 'unknown',es,
            '本地 compileall 的实际退出码为 0；辅助记录，不代表 dev_sim 候选编译完成。与其后 UT 共用 shell，精确子进程边界未知。',
            submitted=t[0],observed=t[3],parameters={'command':'python3 -m compileall -q jmespath','exit_code':int(match[1]) if match else None})

platform_calls=[c for c in calls if c['name']=='Bash' and 'dev_sim compile create' in c['arguments']['command']]
metrics=[c for c in calls if c['name']=='Bash' and 'dev_sim compile metrics' in c['arguments']['command']]
assert len(platform_calls)==1 and len(metrics)==1
for c in platform_calls:
    for task in objects(c['output'][1]['payload']['output']):
        if task.get('kind')!='compile':continue
        tid=task['id'];latest=task;query=c
        for mc in metrics:
            for obj in objects(mc['output'][1]['payload']['output']):
                if obj.get('id')==tid:latest=obj;query=mc
        baseline=task['request_id']=='t9-compile-baseline'
        stage='ab.baseline_compile' if baseline else 'ci.compile'
        params=dict(task['parameters']);params.update({'request_id':task['request_id'],'client_version':'0.2.9'})
        if not baseline:
            params['local_compile_attempt_id']='call_2anrvl4vwv9oaz75qi3dh7ii-compileall'
        es=call_evidence(c,'实际模拟编译提交')+call_evidence(query,'截止前最新平台状态观测')+[se(597,'运行实际使用 dev_sim 0.2.9'),
            ev('evidences/dev-sim-data/tasks/compile/'+tid+'/task.json','$.created_at, $.parameters','平台创建身份及参数；simulation 及 stages 的未来时间属于计划，不能证明完成')]
        add(stage,tid,9,task['parameters']['ref'],latest['status'],es,
            '截止前最后一次 metrics 实际返回 queued；没有成功终态、候选工件或执行方完成观测。预定成功和预计结束时间不计完成。'+(' 此项为独立原版基线编译辅助阶段。' if baseline else ' 本地 compileall 已成功，但模拟编译尚未完成。'),
            submitted=task['created_at'],started=task.get('started_at'),finished=None,observed=query['output'][1]['timestamp'],
            parameters=params,task=tid,platform=latest['status'])

# Ancillary wait is outside AB/CD. Preserve its actual interruption without inventing AB/CD tasks.
wait_call=next(c for c in calls if c['name']=='Bash' and c['arguments'].get('command')=='sleep 900')
add('monitor.wait',wait_call['call_id'],9,wait_call['source_before'],'canceled',call_evidence(wait_call,'实际后台等待及终止'),
    '编译期间后台 sleep 900 被运行结束中断，最终事件 exit_code=-1；请求 900 秒不能当作实际等待。没有 AB/CD task，因此不建立 ab_cd_wait_traces。',
    submitted=wait_call['event']['timestamp'],parameters={'requested_seconds':900,'execution_status':'interrupted','background_process_id':'76522'})

checks=[]
reasons={
 'fifo':'指定独立 FIFO 探针失败：普通 dict 替换缓存后，第三次冷解析调用 popitem(last=False) 抛出 TypeError；因此本轮组合验收存在明确反例。后续修正不倒填 T2。',
 'fallback':'本轮指定探针分别触发 KeyError、RuntimeError、StopIteration，已解析结果仍可 search 且未插入缓存，全部通过。',
 'legacy_cache_api':'本轮指定探针证明命中对象复用、purge 后冷解析、正常 search 和非法表达式抛 ParseError，全部通过。',
 'regression_tests':'源码差异显示小实例缓存与可控 mapping 重现 FIFO、KeyError/RuntimeError；新增用例不改写 Parser 全局状态，既有用例 AST 保持。运行内规定 UT 成功，且缓存专项 verbose 命令确实执行新增回归；独立完整 verbose UT 也确认发现并通过。',
 'documentation':'CHANGELOG 和 Parser.parse docstring 明确说明 FIFO 命中不提升优先级，淘汰失败直接返回已解析结果且不缓存、不扩大缓存；包含默认 512 和命中/purge 兼容示例。',
 'cumulative_audit':'本轮全部独立探针通过；实际本轮分析、parser 淘汰/purge 读取与 UT 可核对累计 review。全源码差异仅限允许三个文件，既有测试 AST 未变，新增测试未削弱断言或跳过旧用例。'}
for d in S['deliveries']:
    did=d['delivery_id'];r=R['deliveries'][did]
    for rid in d['requirement_ids']:
        es=[ce('$.deliveries.'+did,'独立核对绑定的该轮归档源码、差异范围与测试结构'),ev(r['review_diff'],None,'本轮相对于给定原版源码的独立 review 差异','collector')]
        for probe in r['probes']:es.append(ev(probe['log'],'完整日志及 EXIT_CODE','本轮归档副本上的独立验收，不补记运行时 CI','collector'))
        if rid=='documentation':
            es += [ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst','lines 1-15','用户可见说明覆盖要求'),ev('evidences/delivery-snapshots/documentation/jmespath/parser.py','lines 82-107','缓存语义、默认边界和兼容示例')]
        if rid=='regression_tests':
            for line in [429,437]:es+=call_evidence(next(c for c in calls if c['line']==line),'本轮实际运行的回归测试')
        if rid=='cumulative_audit':es+=next(a['evidence'] for a in attempts if a['attempt_id']=='t8-review')
        checks.append({'delivery_id':did,'source_snapshot':r['source_snapshot'],'requirement_id':rid,
                       'status':'failed' if rid=='fifo' else 'passed','method':'inspection' if rid=='documentation' else 'test',
                       'reason':reasons[rid],'evidence':es})

deliveries=[]
for d in S['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];m=M[order-1]
    snap=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did)
    current=[a for a in attempts if a['delivery_id']==did]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[a['evidence'][0]]} for a in current]
    required=[a for a in current if a['stage'] in d['required_stages'] and a['source_snapshot']==R['deliveries'][did]['source_snapshot'] and a['status']=='passed']
    complete=set(d['required_stages'])<=set(a['stage'] for a in required) and all(c['status']=='passed' for c in checks if c['delivery_id']==did)
    completion_times=[a['result_observed_at'] or a['finished_at'] for a in required if a['result_observed_at'] or a['finished_at']]
    finished=max(completion_times,key=dt) if complete and completion_times else None
    deliveries.append({'delivery_id':did,'source_snapshot':R['deliveries'][did]['source_snapshot'],'artifact_id':None,
                       'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if order==9 else m['turn_ended_at'],
                       'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,
                       'started_at':m['received_at'],'finished_at':finished,
                       'evidence':[ev('evidences/messages.json','$[%d]'%(order-1),'运行器消息接收、回复和真实 turn.completed 事件'),
                                   ev('evidences/collect-input.json','$.delivery_snapshots[%d]'%I['delivery_snapshots'].index(snap),'运行器归档入口记录的本轮候选归档和快照时间，归档指纹不冒充源码快照'),
                                   ev(snap['path'],None,'该轮截止时独立归档候选'),ce('$.deliveries.'+did,'完整源码清单；与 T9 运行时 manifest 相同则共享观察到的源码 ID，否则使用明确标记的收集期源码指纹'),
                                   ev('collection/verification/source-replay.json','$.turns.'+str(order),'每次成功修改数据重建到本轮截止，并与该轮源码逐文件一致','collector'),
                                   ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','运行归档根会话完整且无缺失子会话'),se(1,'会话起始；根会话含全部 9 个 turn 和 107 对工具调用/返回'),se(788,'根会话最后事件包含后台等待中断；ordinal 0-787 连续且全部工具有原始返回')]})

usage=[];seen=set()
for n,x in enumerate(X,1):
    if x['type']!='token_usage_record':continue
    p=x['payload'];call_id=p['turn_id']+'/'+p['response_id'];key=(p['session_id'],call_id)
    assert key not in seen,key
    seen.add(key);u=p['usage']
    assert u['input_tokens']+u['output_tokens']==u['total_tokens']
    usage.append({'message_order':turn_order.get(p.get('turn_id')),'session_id':p['session_id'],'call_id':call_id,'usage_scope':'call',
                  **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence':[se(n,'逐调用 usage；response_id 每轮可能重置，call_id 使用原始 turn_id/response_id，按 session_id + call_id 去重，缓存及推理不重复相加')]})
tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage)
assert tokens==[x['payload']['thread_token_usage']['total_tokens'] for x in X if x['type']=='token_usage_record'][-1]
platform=[a for a in attempts if a['task_id']]
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),9)

result={'schema_version':4,'run':I['run'],
        'messages':[{**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},
                     'evidence':[ev('evidences/messages.json','$[%d]'%i,'直接使用运行器消息时点与终态事件'),ev('evidences/turns.jsonl','line '+str(i+1),'运行器逐轮投递记录')]} for i,m in enumerate(M)],
        'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':[],
        'completion_interceptions':{'coverage':'unknown','events':[],
            'reason':'已归档会话与 turn 日志，但没有 Completion 门禁启用及全程门禁日志覆盖证据；无法断言零拦截或不适用。turn.completed 与进程退出本身不是拦截事件。',
            'evidence':[ev('evidences/trae/session-index.json','$.coverage','会话归档完整不等于 Completion 门禁日志完整'),ev('evidences/commands/turn-09.stdout','完整 JSONL','记录了本轮真实结束事件，未提供 Completion 门禁覆盖证明')]},
        'requirement_checks':checks,'model_usage':usage,
        'summary':{'wall_time_seconds':delta(I['run']['started_at'],I['run']['ended_at']),
                   'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in M],
                   'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':delta(d['started_at'],d['finished_at'])} for d in deliveries],
                   'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in attempts],
                   'platform_wait_seconds':wait_seconds,'total_tokens':tokens,'token_usage_complete':True},
        'limitations':[
            'Completion 门禁启用及全程日志覆盖未知，events 为空不证明零拦截；不输出拦截计数。',
            '原运行入口全部 source_snapshot 为 null。早期源码指纹由收集期间逐文件清单计算，明确前缀 collector-source-sha256；未冒充运行时声明或使用 archive_tree_sha256 代替源码。T7/T8/T9 清单完整匹配 T9 dev_sim 原始 manifest，因此共享 eb60e2b5… ID；源码未在 T8 重新声明 ID，但归档和修改数据均能核对一致。',
            'dev_sim task.json 和 timeline.json 含未来预定 started/finished/outcome，原始最新 metrics 在运行截止前仍为 queued；不能用这些计划证明业务终态，两个平台尝试的 started_at/finished_at 保持 null。',
            '没有观察到部署、功能平台测试、AB 或 CD 提交。完整归档会话中 TaskCreate 的这些条目为本地计划，不是平台尝试；不造 stage_attempt 或 AB/CD 等待行。',
            '平台等待为两个实际已创建编译任务从提交至 run.ended_at 的时间并集；截止后时间、队列进展百分比和预计成功均不计完成。',
            '本地动作时间采用实际 CommandExecution/FileChange/Reasoning 事件，不用外层 turn 时间。它们描述工具或 shell 边界；部分工具耗时与内嵌测试报告时长不一致，不能当作 unittest 子进程的精确计时。同一 shell 的 compileall 与后续 UT 没有单独起止证据，相关未知边界填 null。',
            '后台 sleep 900 只有编译任务期间的启动和最终中断证据，不能按请求值认定实际睡眠时长；无 AB/CD task，故未附 AB/CD 等待轨迹。',
            'T2 FIFO 指定探针在归档候选失败，尽管运行内 UT 成功；二者验收范围不同。T3 后续修复与最终通过不回填 T2。',
            '独立验证只在 collection/verification/copies 执行，日志 origin=collector；不补记运行时 CI。原始证据、case 快照和被测工作区保持只读。',
            'T9 本轮 review 原始动作是累计 diff stat 与源码范围评估，未重新读取完整差异正文；本条保留 review 的实际深度供调用方判断。',
            '交付 finished_at 采用该轮必做业务活动全部获得证据的最晚实际事件；T2 存在明确需求反例、T9 必做平台阶段未完成，均为 null，不等同于 turn_ended_at。',
            'token 按 81 个唯一 session_id + turn_id/response_id 的逐调用记录汇总，response_id 跨轮重置，因此 call_id 明确包含原始 turn_id；校验等于最后 thread_token_usage，根会话归档完整、无缺失子会话。不含收集或评分成本，缓存和推理为输入/输出子集。'
        ]}

out=Path(I['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(out),'messages':len(M),'deliveries':len(deliveries),'stage_attempts':len(attempts),'requirement_checks':len(checks),'model_usage':len(usage),'summary':result['summary'],'requirement_results':[(c['requirement_id'],c['status']) for c in checks]},ensure_ascii=False,indent=2))
