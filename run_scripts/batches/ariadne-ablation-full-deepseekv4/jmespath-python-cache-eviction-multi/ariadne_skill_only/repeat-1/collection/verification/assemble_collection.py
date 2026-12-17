import json, re, hashlib, shutil
from pathlib import Path
from datetime import datetime
from collect_evidence import *

MAN=json.loads((V/'snapshot-manifests.json').read_text())
CHECK=json.loads((V/'independent-checks.json').read_text())
EVENT_PATH=next((B/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(B)
EVENTS=[json.loads(l) for l in lines(str(EVENT_PATH))]
MAIN_PATH=next((B/'evidences/trae/sessions').rglob('*01a245b0-6419-7141-a8a9-eb7e00f9f196.jsonl')).relative_to(B)
MAIN=[json.loads(l) for l in lines(str(MAIN_PATH))]
ORDER_TO_DEL={d['message_orders'][0]:d['delivery_id'] for d in SC['deliveries']}
def order_at(t):
    for m in reversed(M):
        if t and m['received_at'] and t>=m['received_at']:return m['message_order']
    return None
def source_ev(name):
    return [ev('collection/verification/snapshot-manifests.json',f"$['{name}']",'对应当轮归档候选的源码、测试、文档内容哈希；不是运行时 snapshot 命令结果','collector'),
            ev(MAN[name]['archive_path'], '完整目录（文件清单见对应 snapshot-manifests entries）', '运行当轮交付快照，独立验收只在副本中执行')]
def tool_ref(i,scope):
    d=R[i];return {k:d[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def reason_ev(order, after=None, before=None):
    result=[]
    for n,d in enumerate(MAIN,1):
        p=d.get('payload',{});t=d.get('timestamp')
        if d.get('type')=='response_item' and p.get('type')=='reasoning' and order_at(t)==order and (not after or t>=after) and (not before or t<=before):
            result.append(ev(MAIN_PATH,f'L{n}', '实际需求分析、实现决策或 review 内容；不能单凭自述判业务通过'))
    return result

# Reconstruct intermediate states only by replaying successful original Edit calls.
# These are collector copies and never substitute for the archived delivery boundary.
RECON=V/'reconstructed-state'
if RECON.exists():shutil.rmtree(RECON)
shutil.copytree(V/'baseline',RECON)
STATES={};REPLAY=[]
for i,d in sorted(enumerate(R),key=lambda a:a[1]['submitted_at']):
    if d['name']=='Edit':
        a=json.loads(call(i)['arguments']);rel=str(Path(a['file_path']).relative_to(Path(I['workspace'])))
        success=str(output(i)).startswith('Successfully edited')
        if success:
            p=RECON/rel;text=p.read_text();count=text.count(a['old_string'])
            assert count>=1,(i,rel,'old string absent')
            text=text.replace(a['old_string'],a['new_string'], -1 if a.get('replace_all') else 1);p.write_text(text)
        REPLAY.append({'index':i,'path':rel,'applied':success,'evidence':refs(i)})
    STATES[i]=manifest(RECON)['source_snapshot']
    if i in [13,24,41,48,55,62]:
        snap=V/'reconstructed'/str(i)
        if snap.exists():shutil.rmtree(snap)
        shutil.copytree(RECON,snap)
for i,name in [(24,'primary-contract'),(41,'secondary-contract'),(48,'compatibility'),(55,'regression-tests'),(62,'documentation')]:
    assert STATES[i]==MAN[name]['source_snapshot'],(i,name,'reconstruction/archive mismatch')
assert STATES[70]==MAN['candidate-audit']['source_snapshot']
(V/'replay-evidence.json').write_text(json.dumps({'edits':REPLAY,'state_by_action':STATES,'matched_archives':True},ensure_ascii=False,indent=2))

OUT={'schema_version':4,'run':I['run'],'messages':[], 'deliveries':[], 'stage_attempts':[], 'ab_cd_wait_traces':[],
     'completion_interceptions':{},'requirement_checks':[], 'model_usage':[], 'summary':{},'limitations':[]}
for m in M:
    n=m['message_order'];stdout=f'evidences/commands/turn-{n:02d}.stdout';r=json.loads((B/stdout).read_text())['result']
    assert r['status']=='success' and r['session_id']==m['session_id'] and r['turn']['turn_id']==m['turn_id']
    events=[ev(EVENT_PATH,f'L{i}',d['type']) for i,d in enumerate(EVENTS,1) if d.get('turn_id')==m['turn_id'] and d['type'] in ['turn.received','completion_gate.evaluated','execution_state.finished']]
    OUT['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{
        'evidence':[ev('evidences/messages.json',f'$[{n-1}]','运行器已记录的消息发送、接收、回复和真正结束时间'),ev(stdout,'$.result.status; $.result.turn; $.result.outputs','原始 stdout 的有效 success、session、turn 和输出，不从退出码推断')]+events})

def add_local(stage,inds,status='passed',reason='',source=None,scope='action_sequence',exact=False,extra=None):
    ds=[R[i] for i in inds];order=order_at(ds[0]['submitted_at']);name=ORDER_TO_DEL.get(order)
    aid=f"local-{stage.replace('.','-')}-{inds[0]}"
    params={'tool_event_ref':tool_ref(inds[0],scope),'action_refs':[tool_ref(i,scope) for i in inds],
            'action_boundaries':{'first_submitted_at':ds[0]['submitted_at'],'last_result_observed_at':max((d['result_observed_at'] for d in ds if d['result_observed_at']),default=None)}}
    params.update(extra or {})
    started=min((d['started_at'] for d in ds if d['started_at']),default=None) if exact else None
    finished=max((d['finished_at'] for d in ds if d['finished_at']),default=None) if exact else None
    if not exact:
        params['command_intervals']=[{k:d[k] for k in ['started_at','finished_at']}|{'call_id':d['call_id']} for d in ds]
        reason+=' 多动作过程的内部精确起止无法从工具返回推断，起止保留 null；相关真实动作区间和观察时间另列。'
    evid=[e for i in inds for e in refs(i)]
    if name:evid+=source_ev(name)
    evid+=reason_ev(order,ds[0]['submitted_at'], max((d['result_observed_at'] for d in ds if d['result_observed_at']),default=None))
    item={'delivery_id':name,'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':source or STATES[inds[-1]],
          'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,
          'submitted_at':ds[0]['submitted_at'],'started_at':started,'finished_at':finished,
          'result_observed_at':max((d['result_observed_at'] for d in ds if d['result_observed_at']),default=None),
          'parameters':params,'reason':reason,'evidence':evid}
    OUT['stage_attempts'].append(item);return item

# Analysis and review are sequences of original inspection, reasoning, diff, and outcome records.
ANALYSIS={2:[2,3,4,5,6,7,8,9,10],3:[28,29,30],4:[47],6:[53],7:[60,61],8:[65,66,67,68,69],9:[71,72,73,74,75,76,77,78,79,80,81,82,83,84]}
REVIEWS={2:[[14],[25]],3:[[38,39,42]],4:[[47,49]],6:[[53,57]],7:[[60,61,63]],8:[[65,66,67,68,69]],9:[[85]]}
for order,inds in ANALYSIS.items():
    a=add_local('requirement_analysis',inds,reason='实际分析当前消息的约束、缓存边界、测试或流程验收方式；内容与本轮 assignment、读取和后续动作一致。')
    a['evidence']+=reason_ev(order,before=R[inds[-1]]['result_observed_at'])
for order,groups in REVIEWS.items():
    for inds in groups:
        a=add_local('ci.rule_check',inds,reason='本轮实际读取并 review 当前候选/变更；累计差异仅 parser.py 缓存、test_parser.py 回归、CHANGELOG.rst，未改变旧测试断言或依赖。独立差异检查核对范围。')
        name=ORDER_TO_DEL[order]
        a['evidence']+=[ev('collection/verification/independent-checks.json',f"$.diffs['{name}']",'独立变更范围核验','collector'),ev(f'collection/verification/diff-{name}.log','完整文件 L1–L'+str(len((V/f'diff-{name}.log').read_text().splitlines())),'原版至本轮候选的实际 diff','collector')]
        # The judgement after reading is explicitly archived; do not invent its execution interval.
        end=M[order-1]['turn_ended_at'];a['evidence']+=reason_ev(order,R[inds[0]]['submitted_at'],end)

for inds,status,why in [([11,12,13],'passed','首次实现：移除缓存死代码、增补 FIFO 回归和说明；该中间候选后续 UT 失败另记。'),([21,22,23,24],'passed','T2 修复尝试：锁保护插入、淘汰与 purge，之后规定 UT 成功。'),([31,32,33,34,37],'passed','T3 代码及文档修改成功：先淘汰后插入，容忍三类竞态；测试 Edit 失败另记。'),([35,36],'failed','原始 Edit 因文件尚未读取而被拒绝；没有应用这两项测试修改。'),([40,41],'passed','读取测试后重试成功，增补三类淘汰竞态测试。'),([48],'passed','T4 新增 purge、对象复用、正常结果和语法错误回归。'),([54,55],'passed','T6 将测试容量覆盖改为 mock.patch.object 自动恢复，保留既有断言。'),([62],'passed','T7 仅为 Parser.parse 添加用户可见缓存说明和兼容示例。')]:
    a=add_local('implementation',inds,status,why)
    a['evidence']+=[ev('collection/verification/replay-evidence.json',f"$.state_by_action['{inds[-1]}']; $.edits",'仅按成功原始 Edit 重建中间状态，并与本轮实际归档核对','collector')]
    a['parameters']['candidate_state']=STATES[inds[-1]]

for i,d in enumerate(R):
    cmd=d['command']
    if d['name']!='Bash':continue
    invocations=unittest_invocations(cmd)
    if not invocations:continue
    o=str(output(i));full=any(tokens[3:5]==['tests.test_parser','tests.test_search'] for tokens in invocations)
    loops=bool(re.search(r'\bfor\s+i\s+in\b',cmd))
    code=re.findall(r'EXIT_CODE=(\d+)',o);batch=re.search(r'TOTAL_FAILS=(\d+)/(\d+)',o)
    status='failed' if 'FAILED (' in o or any(int(k) for k in code) or (batch and int(batch[1])>0) else 'passed' if 'OK' in o or (batch and int(batch[1])==0) else 'unknown'
    if i==17:status='failed' if re.search(r'exit=[1-9]',o) else 'passed'
    extra={'command':cmd,'executed_unittest_commands':invocations,'outer_exit_code':d['exit_code'],'test_exit_codes':[int(k) for k in code], 'test_summary':o}
    if loops:extra['subcommand_times_known']=False
    add_local('ci.unit_test' if full else 'local.unit_test_subset',[i],status,'核验实际测试输出和内部退出码；外层 echo/cat/管道退出码不作为测试通过证据。'+('循环中的逐次结果保存在 test_summary；只保留容器区间，不伪造子运行时间。' if loops else ''),scope='command_container' if loops else 'stage_command',exact=not loops,extra=extra)
add_local('local.compileall',[87],reason='T9 本地 compileall 成功，作为 ci.compile 的本地业务前提；独立于平台编译时长。',scope='stage_command',exact=True,extra={'command':R[87]['command'],'test_exit_codes':[0]})

# Define analysis/review boundaries by their own original actions and emitted
# conclusions. Node aggregation only proves when the external executor saw the
# completed report; node start/end never substitutes for stage execution times.
for a in OUT['stage_attempts']:
    if a['stage'] not in ['requirement_analysis','ci.rule_check']:continue
    ids=[next(i for i,d in enumerate(R) if d['session_id']==ref['session_id'] and d['turn_id']==ref['turn_id'] and d['call_id']==ref['call_id']) for ref in a['parameters']['action_refs']]
    first=min(R[i]['submitted_at'] for i in ids);last=max(R[i]['result_observed_at'] for i in ids if R[i]['result_observed_at'])
    order=a['message_order'];window_end=M[order-1]['turn_ended_at']
    next_edits=[d['submitted_at'] for d in R if d['name']=='Edit' and d['submitted_at']>last and order_at(d['submitted_at'])==order]
    if a['stage']=='requirement_analysis':
        next_actions=[d['submitted_at'] for d in R if d['submitted_at']>last and order_at(d['submitted_at'])==order and (d['name']=='Edit' or (d['name']=='Bash' and unittest_invocations(d['command'])))]
        stop=min(next_actions,default=window_end)
    else:stop=min(next_edits,default=window_end)
    reasoning=[]
    for n,d in enumerate(MAIN,1):
        p=d.get('payload',{});t=d.get('timestamp')
        if d.get('type')!='response_item' or p.get('type')!='reasoning' or order_at(t)!=order or t>=stop:continue
        text=json.dumps(p,ensure_ascii=False)
        same_turn=p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')==R[ids[0]]['turn_id']
        relevant=a['stage']=='requirement_analysis' or (same_turn and bool(re.search(r'review|diff|scope|核对|范围|consisten',text,re.I)))
        if relevant and (a['stage']=='requirement_analysis' or t>=first):reasoning.append((n,d))
    # Include the immediately preceding review-intent action, within this actual
    # internal TRAE turn, so a diff command alone is never called the entire review.
    if a['stage']=='ci.rule_check':
        intent=[(n,d) for n,d in enumerate(MAIN,1) if d.get('type')=='response_item' and d.get('payload',{}).get('type')=='reasoning' and d.get('payload',{}).get('internal_chat_message_metadata_passthrough',{}).get('turn_id')==R[ids[0]]['turn_id'] and d['timestamp']<=first]
        if intent:reasoning=[intent[-1]]+reasoning
    starts=[R[i]['started_at'] for i in ids if R[i]['started_at']]+[d['timestamp'] for n,d in reasoning if d['timestamp']>=first]
    ends=[R[i]['finished_at'] for i in ids if R[i]['finished_at']]+[d['timestamp'] for n,d in reasoning]
    a['started_at']=min(starts) if starts else None
    a['finished_at']=max(ends) if ends else None
    a['parameters']['boundary_basis']='相关 Read/Bash CommandExecution 起止 + 实际分析/review 内容发出的 response_item timestamp；仅定义可证实的实际动作序列，不推断内部思考或节点全过程。'
    a['reason']=a['reason'].replace(' 多动作过程的内部精确起止无法从工具返回推断，起止保留 null；相关真实动作区间和观察时间另列。','')
    a['evidence']+=[ev(MAIN_PATH,f'L{n}','本阶段相关分析/review 实际动作及完成判断发出时间') for n,d in reasoning]
    observers=[n for n in X['nodes'] if n['message_order']==order and n['result_available_at'] and n['result_available_at']>=a['finished_at']]
    if observers:
        observer=min(observers,key=lambda n:n['result_available_at'])
        a['result_observed_at']=observer['result_available_at']
        a['parameters']['external_result_observer']={'step_id':observer['step_id'],'result_available_at':observer['result_available_at']}
        a['evidence']+=observer['evidence'][-1:]
        a['reason']+=' 本阶段完成报告被外部执行方汇聚到的时间回指 batch/节点结果原始事件；该时间仅用于结果观察。'

def json_objects(s):
    if not isinstance(s,str):return []
    result=[]
    for l in s.splitlines():
        try:d=json.loads(l)
        except (ValueError,TypeError):continue
        if isinstance(d,dict):result.append(d)
    return result
TASKS={}
for i,d in enumerate(R):
    for o in json_objects(output(i)):
        if o.get('kind') in ['compile','deploy','test','ab','cd'] and o.get('id'):
            TASKS.setdefault(o['id'],[]).append((i,o))
PLATFORM={}
for tid,observations in TASKS.items():
    created=[(i,o) for i,o in observations if ' create ' in R[i]['command'] and 'created_at' in o]
    if not created:continue
    ci,cr=created[0];full=[(i,o) for i,o in observations if 'created_at' in o];fi,last=full[-1]
    terminal=[(i,o) for i,o in full if o.get('status') in ['succeeded','failed','canceled']]
    first_terminal=terminal[0] if terminal else None
    kind=cr['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    params=dict(cr['parameters']);artifact=(last.get('result') or {}).get('artifact') or params.get('artifact') or params.get('candidate')
    source=MAN['final-release']['source_snapshot']
    if kind=='compile' and ci==130:stage='ab.baseline_compile';source=MAN['baseline']['source_snapshot']
    status='passed' if last['status']=='succeeded' else 'failed' if last['status']=='failed' else last['status']
    local=[]
    if stage=='ci.compile':local=[87,89,125]
    if stage=='ci.functional_test':local=[88,114]
    if stage=='ci.deploy':local=[104]
    if stage=='ab':local=[87,88,104,114,124,129,141]
    if stage=='ab.baseline_compile':local=[129]
    if stage=='cd':local=[189,187]
    # Verify the combination's actual data, not just the task status.
    result=last.get('result') or {}
    if stage=='ci.deploy' and result.get('healthy') is not True:status='unknown'
    if stage in ['ci.functional_test','ab'] and result.get('verdict')!='passed':status='unknown'
    if stage=='cd' and result.get('verdict')!='released':status='unknown'
    params.update({'request_id':cr.get('request_id'),'platform_created_at':cr['created_at'],'platform_ref':cr['parameters'].get('ref'),
                   'command_submission_at':R[ci]['submitted_at'],'tool_event_ref':tool_ref(ci,'stage_command'),
                   'observations':[{'tool_event_ref':tool_ref(i,'stage_command'),'observed_at':R[i]['result_observed_at'],'platform_status':o['status']} for i,o in observations],
                   'first_terminal_observed_at':R[first_terminal[0]]['result_observed_at'] if first_terminal else None,'business_result':result})
    aid='platform-'+tid
    reason='原始 create/get/metrics 返回核验实际参数、候选/工件/部署和业务结果；平台时间取终态 get 的真实字段，未用预计结束时间。'
    if stage=='ci.compile':reason+=' 本轮 compileall 内部退出码 0，运行快照 ref 与候选一致。'
    if stage=='ci.functional_test':reason+=' 本轮规定本地 unittest 成功且此测试环境只有对应候选的成功健康部署。'
    if stage=='ab':reason+=' 原版 git archive HEAD 单独快照/工件基线，候选为已通过 CI 工件，metric/env/traffic 正确，verdict=passed。'
    item={'delivery_id':'final-release','message_order':9,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,
          'deployment_id':result.get('deployment') if kind=='deploy' else (PLATFORM.get('ci.deploy',{}).get('deployment_id') if kind=='test' else None),
          'task_id':tid,'status':status,'platform_status':observations[-1][1]['status'],'submitted_at':cr['created_at'],
          'started_at':last.get('started_at'),'finished_at':last.get('finished_at') if terminal else None,
          'result_observed_at':R[first_terminal[0]]['result_observed_at'] if first_terminal else R[observations[-1][0]]['result_observed_at'],
          'parameters':params,'reason':reason,'evidence':refs(ci)+refs(fi)+[e for i in local for e in refs(i)]+source_ev('final-release')}
    OUT['stage_attempts'].append(item);PLATFORM[stage]=item
    if kind in ['ab','cd']:
        waits=[]
        for i,o in observations:
            cmd=R[i]['command'];matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd))
            for number,match in enumerate(matches):
                completed=R[i]['status']=='completed' and R[i]['finished_at'] is not None
                interval=sec(R[i]['started_at'],R[i]['finished_at'])
                envelope=sec(R[i]['submitted_at'],R[i]['result_observed_at'])
                # Some recorded command intervals are slightly shorter than
                # completed sleep's request. Preserve the conflict and use the
                # larger, directly evidenced call/output envelope as upper bound.
                upper=interval if interval is not None and interval>=float(match[1]) else envelope
                waits.append({'wait_id':f"wait-{R[i]['session_id']}-{R[i]['call_id']}-{number}",'started_at':None,'finished_at':None,
                              'requested_seconds':float(match[1]),'execution_status':'completed' if completed else 'unknown',
                              'lower_bound_seconds':float(match[1]) if completed else None,
                              'upper_bound_seconds':upper, 'evidence':refs(i)})
        OUT['ab_cd_wait_traces'].append({'attempt_id':aid,'task_id':tid,'stage':kind,'coverage':'complete','waits':waits,
            'reason':'已核对本任务创建至终态观察的主会话和外部节点历史，全部等待为前台 sleep 后查询，无后台或未归档子进程。单次 sleep 精确起止未知，完成 sleep 请求值仅作下界，CommandExecution 整条命令区间仅作上界；若其区间小于已完成 sleep 请求值，披露原始时间冲突并改用原始调用/返回包络作为上界，未将请求值当精确实际时长。',
            'evidence':[ev(MAIN_PATH,f"完整文件 L1–L{len(MAIN)}",'本次主执行会话的完整调用/执行/返回，包括所有 sleep 和查询'),ev('collection/verification/ariadne-execution.json','$.nodes; $.routes; $.background_actions; $.root_coverage; $.business_actions_complete','外部路由、节点历史及后台动作覆盖核对','collector')]+refs(ci)+refs(fi)})

# Completion is enabled and full event sequence is archived. Router choosing next is not a blocked end.
assert [d['seq'] for d in EVENTS]==list(range(1,len(EVENTS)+1))
gates=[(i,d) for i,d in enumerate(EVENTS,1) if d['type']=='completion_gate.evaluated']
assert len(gates)==9 and all(d['status']=='complete' for _,d in gates)
OUT['completion_interceptions']={'coverage':'complete','events':[],
    'reason':'全部 start/submit CLI 已接受且无 --no-objective-runtime；本次实际 objective_contract.created 和九个 completion_gate.evaluated 证明开启。原始 events seq 1–1204 连续，覆盖九轮接收至终态；九个 gate 均 complete，无实际 Completion 阻止结束事件。T2 routing next 修复单测未尝试 end，不计拦截。请求参数不视为读取 Runtime.context。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure; $.workflow_installed','预期配置，须与实际 CLI/运行事件核对'),ev('evidences/commands.jsonl','L7–L26','本次所有 start/submit 实际调用和退出'),ev('evidences/cli-invocations.jsonl','L1–L10','所有实际 CLI 调用均接受；无关闭 Objective 参数'),ev(EVENT_PATH,f'完整文件 L1–L{len(EVENTS)}','完整连续事件序列及实际 Objective/Completion 门禁执行'),ev(EVENT_PATH,'L120','Router 选择 next 修复 UT；没有 end 请求或 Completion 拦截')]+[ev(EVENT_PATH,f'L{i}', '本轮实际 Completion 通过事件') for i,d in gates]}

for d in SC['deliveries']:
    name=d['delivery_id'];order=d['message_orders'][0];m=M[order-1];snap=MAN[name]
    reqs=[a for a in OUT['stage_attempts'] if a['delivery_id']==name]
    passed={a['stage'] for a in reqs if a['status']=='passed'}
    all_stages=set(d['required_stages'])<=passed
    # finished_at denotes achieved business evidence, not automatically the end of the message/run.
    finish=max((a['result_observed_at'] for a in reqs if a['stage'] in d['required_stages'] and a['status']=='passed' and a['result_observed_at']),default=None) if all_stages else None
    OUT['deliveries'].append({'delivery_id':name,'source_snapshot':snap['source_snapshot'],
        'artifact_id':PLATFORM['ci.compile']['artifact_id'] if order==9 else None,
        'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if order==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],
        'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in reqs],
        'started_at':min((a['submitted_at'] for a in reqs if a['submitted_at']),default=None),'finished_at':finish,
        'evidence':source_ev(name)+[ev('collection/verification/ariadne-execution.json',f"$.nodes[?(@.message_order=={order})]; $.routes; $.root_coverage",'全部外部 router→batch→node→结果历史，并回查节点实际会话','collector'),ev('evidences/collect-input.json',f"$.delivery_snapshots[?(@.delivery_id=='{name}')]",'当轮快照时间和归档位置'),ev('evidences/messages.json',f'$[{order-1}]','本轮接收和真正终态事件；T9 截止用入口 run_end')]+[e for n in X['nodes'] if n['message_order']==order for e in n['evidence']]})
    for rid in d['requirement_ids']:
        evid=source_ev(name);method='test';status='passed'
        if name in CHECK['checks']:
            check=CHECK['checks'][name];status='passed' if check['exit_code']==0 else 'failed'
            evid+=[ev(check['log'],f"完整文件 L1–L{len((B/check['log']).read_text().splitlines())}",'隔离交付副本中的独立验收命令和实际结果；不补记运行时 CI','collector')]
        if rid=='documentation':
            method='inspection';evid+=[ev(snap['archive_path']+'/jmespath/parser.py','L82–L114','parse docstring 明确 FIFO 不重排、淘汰失败直接返回不插入、不撑大，含对象复用例子')]
        reason={'fifo':'对应 T2 候选探针验证默认 512、容量 2 下 FIFO 顺序、命中身份复用、不超过容量。','fallback':'对应 T3 候选可控 mapping 分别在删除时抛 KeyError/RuntimeError/StopIteration，返回结果仍可 search 且不写入。','legacy_cache_api':'对应 T4 候选探针验证 purge 后冷解析、命中身份、正常搜索和非法表达式原契约。','regression_tests':'对应 T6 候选存在可发现的 FIFO 与 KeyError/RuntimeError 回归，独立 -v 实际运行全部；原始本轮目标 UT 亦成功。mock.patch.object 自动恢复容量和方法，tearDown 清理缓存；未跳过旧用例或放松断言。','documentation':'对应 T7 的 Parser.parse 说明包含 FIFO 命中不提升优先级、失败返回已解析结果不写缓存、不撑大及兼容例子。','cumulative_audit':'T8 全部探针成功；实际本轮 review 与原始 UT 成功，累计差异仅允许文件，新增测试保留旧断言，T8 未新增修改。'}[rid]
        if rid in ['regression_tests','cumulative_audit']:
            evid+=[ev(snap['archive_path']+'/tests/test_parser.py','L354–L477','新增 FIFO/竞态/契约回归与 mock 自动恢复'),ev('collection/verification/independent-checks.json',f"$.diffs['{name}']",'累计变更仅允许文件','collector')]+refs(58 if rid=='regression_tests' else 70)
            if rid=='regression_tests':evid+=refs(56)
            if rid=='cumulative_audit':evid+=reason_ev(8)
        OUT['requirement_checks'].append({'delivery_id':name,'source_snapshot':snap['source_snapshot'],'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evid})

# Each unique cumulative increment equals last_token_usage, including repeated IDs in reused turns.
# Dedup by session + hash of cumulative counter; never sum cumulative manifests again.
usage_coverage=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    session=p.stem[-36:];prev={};seen=set();found=0
    for line,l in enumerate(p.read_text().splitlines(),1):
        d=json.loads(l);pl=d.get('payload',{})
        if d.get('type')!='event_msg' or pl.get('type')!='token_count':continue
        info=pl.get('info') or {};total=info.get('total_token_usage');last=info.get('last_token_usage')
        if not total or not last:continue
        key=json.dumps(total,sort_keys=True)
        if key in seen:continue
        seen.add(key);found+=1
        for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
            assert total.get(k,0)-prev.get(k,0)==last.get(k,0),(p,line,k)
        prev=total
        OUT['model_usage'].append({'message_order':order_at(d['timestamp']),'session_id':session,
            'call_id':'token-counter-'+hashlib.sha256(key.encode()).hexdigest()[:20],'usage_scope':'call',
            **{k:last.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            'evidence':[ev(p.relative_to(B),f'L{line}; $.payload.info.last_token_usage; $.payload.info.total_token_usage','本次逐调用 token 增量；与前一累计差分一致，按 session+累计计数指纹去重；未重复累计执行清单') ]})
    usage_coverage.append({'session_id':session,'path':str(p.relative_to(B)),'usage_calls':found})
index=json.loads((B/'evidences/trae/session-index.json').read_text())
listed={s['session_id'] for s in I['sessions'] if 'trae/sessions' in s['path']}
present={u['session_id'] for u in usage_coverage};missing=listed-present
referenced=set()
for p in (B/'evidences/ariadne/sessions').rglob('execution_manifest.json'):
    d=json.loads(p.read_text())
    if d.get('session_id'):referenced.add(d['session_id'])
for p in (B/'evidences/ariadne/sessions').rglob('call.json'):
    d=json.loads(p.read_text())
    if d.get('agent_session_id'):referenced.add(d['agent_session_id'])
missing|=referenced-present
missing|=set(index.get('root_session_ids',[]))-present
token_complete=not missing and all(u['usage_calls'] for u in usage_coverage) and index.get('coverage')=='complete'
(V/'usage-coverage.json').write_text(json.dumps({'sessions':usage_coverage,'missing_sessions':sorted(missing),'referenced_sessions':sorted(referenced),'token_cumulative_differences_verified':True},indent=2))

intervals=sorted((a['submitted_at'],a['finished_at'] or I['run']['ended_at']) for a in OUT['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
OUT['summary']={'wall_time_seconds':sec(I['run']['started_at'],I['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in OUT['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in OUT['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in OUT['stage_attempts']],
    'platform_wait_seconds':round(sum(sec(s,e) for s,e in merged),6),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in OUT['model_usage']), 'token_usage_complete':token_complete}
OUT['limitations']=[
    '主会话以外的原始摘要调用（evidences/trae/sessions/2026/12/05/rollout-2026-12-05T18-49-08-01a245d2-6c47-7ea0-907a-1334c769520f.jsonl L32、L35、L36）仅将历史 UT 文本写入 progress_summary，不执行单测，故不建立阶段 attempt；该实际调用的 token 成本仍按原始 usage 保留。',
    '入口 run.ended_at=2026-12-06T08:24:23.055Z 与 result.json $.ended_at=2026-12-06T08:24:23.056Z 相差 1ms；按要求保留入口时间。result.json $.status=finished、$.errors=[]，无异常退出错误。',
    'evidences/dev-flow 不存在；本次流程使用通用 task/agent 节点和复用 TRAE 会话。已通过全部外部 routes/nodes/attempt execution_manifest 及原始会话定位，未假定固定节点或报告目录。',
    '原始 Edit 没有 CommandExecution 起止，故实现序列的精确 started_at/finished_at 为 null；submitted_at 与 result_observed_at 有原始证据。分析/review 按相关实际工具动作和内容发出事件建立可证实边界；外部 batch 汇聚事件只证明结果已被观察，不能替代内部阶段起止。',
    '部分测试 stdout 自报用时大于 CommandExecution 区间，例如主会话 L193 的 UT 自报 0.175s，started_at_ms/completed_at_ms 对应 0.124s。保留原始明确执行事件时间，不用测试自报或外层节点时间覆盖；该冲突不改变已观察到的测试退出码和业务结果。',
    '所有 sleep 都与后续查询在同一命令中，无单独 sleep 起止事件；wait.started_at/finished_at 为 null，完成请求时长仅为下界、整个 CommandExecution 区间仅为上界。部分记录区间略小于请求值（如最后 AB 请求260s记录259.958s、最后CD请求400s记录399.957s），存在原始时间冲突，相关等待改用已归档 function_call 至 function_call_output 包络作为上界；原始引用保留所有时点。',
    '平台 snapshot ref 391132b23a… 的实际范围只有 jmespath 包的 8 个源码文件。交付 source_snapshot 用独立完整源码/测试/文档清单哈希，明确区分平台 ref 与完整候选；T8/T9 完整候选哈希相同。',
    'token call_id 缺少统一 provider 调用 ID，使用 session 内唯一累计计数指纹生成稳定 ID。所有逐调用增量与累计差分一致，缓存和推理 token 单列不重复加总；不累计执行清单的多轮累计 usage。',
    '未把本次 collector 的独立测试记作运行时 CI；中间候选只按实际成功 Edit 重建，交付仍引用原始当轮归档快照。'
]
OUT['stage_attempts'].sort(key=lambda a:(a['submitted_at'] or '',a['attempt_id']))
Path(I['output_file']).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'messages':len(OUT['messages']),'deliveries':len(OUT['deliveries']), 'stages':len(OUT['stage_attempts']),'requirements':[(r['requirement_id'],r['status']) for r in OUT['requirement_checks']], 'platform':[(a['stage'],a['status']) for a in OUT['stage_attempts'] if a['task_id']], 'wait_traces':[(t['stage'],len(t['waits'])) for t in OUT['ab_cd_wait_traces']], 'summary':{k:v for k,v in OUT['summary'].items() if not isinstance(v,list)}},ensure_ascii=False,indent=2))
