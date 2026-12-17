import json, hashlib, re, datetime, collections
from pathlib import Path
V=Path(__file__).resolve().parent;B=V.parent.parent
def read(p):return json.loads((B/p).read_text())
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def seconds(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
E=read('collection/collect-input.json');S=read('case_snapshot/evaluation/scoring.json')
input_bytes=(B/'collection/collect-input.json').read_bytes()
(V/'run-input-facts.json').write_text(json.dumps({'source_path':'collection/collect-input.json','source_sha256':hashlib.sha256(input_bytes).hexdigest(),'derivation':'Exact run and delivery_snapshots fields from the runner input; no inferred or newly observed runtime values.','run':E['run'],'delivery_snapshots':E['delivery_snapshots']},ensure_ascii=False,indent=2)+'\n')
R=read('collection/tool-events.json')['records'];X=read('collection/verification/ariadne-execution.json')
MS=read('evidences/messages.json');MV={m['message_order']:m for m in MS}
SV=read('collection/verification/snapshot-verification.json')
raw={}
def lines(path):
    if path not in raw:raw[path]=(B/path).read_text().splitlines()
    return raw[path]
def event(ref):return json.loads(lines(ref['path'])[ref['line']-1])
def output(i):
    refs=R[i]['evidence'].get('result_observed_at',[])
    return event(refs[-1])['payload'].get('output','') if refs else ''
def args(i):return json.loads(event(R[i]['evidence']['submitted_at'][0])['payload'].get('arguments','{}'))
def tev(i):
    refs={}
    for key,rr in R[i]['evidence'].items():
        for r in rr:refs.setdefault((r['path'],r['line']),[]).append(key)
    return [ev(p,f'L{n}',f"session={R[i]['session_id']}; turn={R[i]['turn_id']}; call={R[i]['call_id']}; supports {','.join(ks)}") for (p,n),ks in refs.items()]
def toolref(i,scope):return {k:R[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def sourcehash(files):
    entries=[{'path':p,'type':'file','sha256':files[p]} for p in sorted(files)]
    return hashlib.sha256(('dev_sim.snapshot/v1\n'+json.dumps(entries,separators=(',',':'))).encode()).hexdigest()
six=['color.go','color_windows.go','doc.go','color_test.go','go.mod','go.sum']
snapids={}
for did,v in SV.items():
    v['six_file_manifest']=[{'path':p,'type':'file','sha256':v['files'][p]} for p in sorted(six)]
    v['six_file_snapshot']=sourcehash({p:v['files'][p] for p in six})
    snapids[did]=v['six_file_snapshot']
basefiles={p:hashlib.sha256((B/'case_snapshot/setups/color'/p).read_bytes()).hexdigest() for p in six}
baselinehash=sourcehash(basefiles)
assert snapids['candidate-audit']==snapids['final-release']=='7989583a0a13c19d65f0105f2d444927be67e3f5708d3c68cdc235f2bee4e72f'
assert baselinehash=='bc89aeff59d0a3f38f7e06d022a70aac54d03b6b32b8963b84858d65a82b552a'
(V/'snapshot-verification.json').write_text(json.dumps(SV,ensure_ascii=False,indent=2)+'\n')
def sev(did):
    return [ev('collection/verification/snapshot-verification.json',f"$['{did}']",'独立逐文件摘要、同范围快照计算及相对原始基线的变更检查','collector'),ev('evidences/delivery-snapshots/'+did+'/color.go','entire file', '运行器当轮归档源代码快照，非最终工作区'),ev('evidences/delivery-snapshots/'+did+'/color_test.go','entire file','当轮候选回归测试快照，其他文件摘要和完整源范围见独立 manifest')]
AR=next((B/'evidences/ariadne/sessions').glob('*/events.jsonl'));AP=str(AR.relative_to(B));AE=[json.loads(l) for l in lines(AP)]
limitations=['入口 run.ended_at=2026-12-06T03:00:08.612Z，result.json $.ended_at=2026-12-06T03:00:08.613Z，相差 1ms；按入口保留运行边界。result.json $.status=finished、$.errors=[]，未发现退出错误。',
 '源码快照 ID 由当轮原始快照六文件范围独立计算（dev_sim.snapshot/v1），早期轮未运行 snapshot 命令，不将独立计算伪装为运行时声明；完整归档范围同时逐文件核验，T8/T9 全部源文件相同。',
 'Edit 未归档精确开始/完成毫秒事件；实现阶段精确 started_at/finished_at 保留 null，parameters.action_interval 保留首次提交与末次实际观察边界。分析与 review 以实际动作序列界定，非 Ariadne 外层节点时长。',
 'T6 未产生新增 Edit/Write；测试在 T2–T4 已加入，当轮读取、review 并重跑这些回归。按实际事实不新造 T6 implementation attempt。',
 '本地 shell 命令常用 ; echo EXIT_CODE=$?；业务成功核对原始 ok/PASS 和 EXIT_CODE=0，不单用容器 exit_code。多动作命令区间保存在 parameters，不充当内部子动作精确起止。',
 '混合 sleep 与查询的命令区间仅作为等待上界，精确 sleep 起止不可恢复，请求时长未用作实际测量。CD 后台 sleep 的 L1083 与 L1110 started_at_ms 冲突，L1110 完成状态及 duration 仍保留；CD 等待覆盖记 partial。',
 '原始 ariadne model_usage/usage.jsonl 的 handler_execute usage 是跨轮累计会话值；改从全部原始 TRAE 会话 token_count 提取按 turn 的累计差分，仅收录一次；不重复加运行器摘要。',
 '独立探针初次依赖下载无测试输出；收集器停止自己的验收进程，复制既有模块归档后以 GOPROXY=off 在 verification 副本重试，记录 probe-environment-retry.log；不计运行时 CI/成本。']
limitations.append('本地测试命令含 env、echo 或 review 等容器动作，parameters.command_interval 保留可信原始 CommandExecution 时点；不充当内部子测试精确起止。导航索引对 call_14yoiwfdcvbtqtalx7nftbqk 及 T8 对应 review+定向测试组合仅提示 ci.rule_check，原始命令/输出实际含 go test；两者的测试事实及原始关联以 tool_event_refs 与容器区间保留，不照导航提示将组合命令当作单一子阶段。')
out={'schema_version':4,'run':E['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':limitations}
# Recorded CLI identities and raw terminal responses.
for m in MS:
    n=m['message_order'];p=f'evidences/commands/turn-{n:02d}.stdout';d=read(p)['result']
    assert d['session_id']==m['session_id'] and d['turn']['turn_id']==m['turn_id'] and d['status']=='success'
    refs=[ev('evidences/messages.json',f'$[{n-1}]','运行器直接记录消息发送、接收、回复及真实结束时点'),ev(p,'$.result.status; $.result.session_id; $.result.turn; $.result.outputs','核验原始有效 success 终态、会话与本轮身份')]
    refs += [ev(AP,f'L{i}', '当前消息接收及当前 execution_state 真正终态') for i,a in enumerate(AE,1) if a.get('turn_id')==m['turn_id'] and a['type']=='turn.received' or a.get('execution_state_id')==d['turn']['execution_state_id'] and a['type']=='execution_state.finished']
    out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':refs})
DM={};orderdid={}
for decl in S['deliveries']:
    did=decl['delivery_id'];n=decl['message_orders'][0];m=MV[n];sn=next(s for s in E['delivery_snapshots'] if s['delivery_id']==did)
    orderdid[n]=did
    evidence=[ev('collection/verification/ariadne-execution.json',f"$.nodes[?(@.message_order=={n})]; $.routes[?(@.message_order=={n})]; $.root_coverage; $.business_actions_complete",'本次原始外部 router→batch→node→结果全序列的独立整理，不以最终 node_executions 替代历史','collector'),ev('collection/verification/run-input-facts.json',f'$.delivery_snapshots[{E["delivery_snapshots"].index(sn)}]; $.source_path; $.source_sha256','从原运行器入口逐值摘录的归档快照位置、snapshot_at 与指纹；来源和原文件摘要明确保留，不是新运行事实','collector')]+out['messages'][n-1]['evidence']+sev(did)
    d={'delivery_id':did,'source_snapshot':snapids[did],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':E['run']['ended_at'] if n==9 else m['turn_ended_at'],'snapshot_at':sn['snapshot_at'],'activity_coverage':'complete','stage_refs':[],'started_at':None,'finished_at':None,'evidence':evidence}
    DM[did]=d;out['deliveries'].append(d)
def add(a):
    out['stage_attempts'].append(a)
    if a['delivery_id']:
        DM[a['delivery_id']]['stage_refs'].append({'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]})
def shell(i,stage,n,status,reason,scope='stage_command'):
    r=R[i];did=orderdid.get(n);params={'command':r['command'],'exit_code':r['exit_code'],'tool_event_ref':toolref(i,scope)}
    mixed=scope=='command_container'
    if mixed:params['command_interval']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    a={'delivery_id':did,'message_order':n,'stage':stage,'attempt_id':f'local-{i}-{stage}','source_snapshot':snapids.get(did),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':r['submitted_at'],'started_at':None if mixed else r['started_at'],'finished_at':None if mixed else r['finished_at'],'result_observed_at':r['result_observed_at'],'parameters':params,'reason':reason,'evidence':tev(i)+(sev(did) if did else [])}
    add(a);return a
# Every actual go-test invocation (full suite and targeted extra tests), including command containers.
for i,r in enumerate(R):
    if r['session_id']!=X['nodes'][0]['attempts'][0]['session_id']:continue
    if 'go test ' not in r['command']:continue
    n=next((m['message_order'] for m in MS if dt(m['received_at'])<=dt(r['submitted_at'])<=dt(m['turn_ended_at'])),None)
    t=output(i);success=bool(re.search(r'^ok\s+github.com/fatih/color',t,re.M)) and ('EXIT_CODE=0' in t or r['exit_code']==0)
    a=shell(i,'ci.unit_test',n,'passed' if success else 'failed' if 'FAIL' in t or re.search('EXIT_CODE=[1-9]',t) else 'unknown','原始输出含包级 ok / 定向 PASS，完整命令范围及候选匹配已核验；定向命令为额外真实测试，不替代 case 指定全量 UT。完整组合命令时点存于 command_interval，不当作内部 go test 子阶段的精确时点。' if success else '依据原始测试输出判断，shell 返回值单独不足以证明业务通过。','command_container')
    if i in [9,43]:
        # These are actual shared review+test containers; the index has only a
        # review navigation hint. Preserve semantic action links and intervals
        # as sequence refs rather than pretending the test is a direct command.
        a['parameters']['tool_event_refs']=[a['parameters'].pop('tool_event_ref')]
        a['parameters']['scope']='command_container'
        a['parameters']['navigation_hint_discrepancy']='Original command contains both candidate review and a targeted go test; index stage_hints lists only ci.rule_check.'
# Actual local build is recorded independently; simulation compile later composes it.
build=shell(60,'ci.local_build',9,'passed' if 'EXIT_CODE=0' in output(60) else 'unknown','原始 go build ./... 的 EXIT_CODE=0；此辅助动作是候选 ci.compile 的本地业务前提。echo 只记录退出结果。','stage_command')
# Implementation action sequences: retain failed edit attempts inside their original sequence.
failed_edit={'delivery_id':'secondary-contract','message_order':3,'stage':'implementation','attempt_id':'implementation-T3-edit-rejected','source_snapshot':snapids['primary-contract'],'artifact_id':None,'deployment_id':None,'task_id':None,'status':'failed','platform_status':None,'submitted_at':R[10]['submitted_at'],'started_at':None,'finished_at':None,'result_observed_at':R[10]['result_observed_at'],'parameters':{'tool_event_ref':toolref(10,'action_sequence'),'edit_arguments':args(10),'edit_response':output(10)},'reason':'原始 Edit 被工具拒绝：File has not been read yet；没有修改源文件。之后 Read 与重新 Edit 的成功事实独立保留。','evidence':tev(10)+sev('primary-contract')}
add(failed_edit)
for n,indices in {2:[5,6],3:[12,14,15],4:[20,21,23,25],7:[35,36]}.items():
    did=orderdid[n];ok=[i for i in indices if 'Successfully edited' in output(i)]
    assert ok
    a={'delivery_id':did,'message_order':n,'stage':'implementation','attempt_id':f'implementation-T{n}','source_snapshot':snapids[did],'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':R[indices[0]]['submitted_at'],'started_at':None,'finished_at':None,'result_observed_at':R[indices[-1]]['result_observed_at'],'parameters':{'scope':'action_sequence','tool_event_refs':[toolref(i,'action_sequence') for i in indices],'action_interval':{'first_submitted_at':R[indices[0]]['submitted_at'],'last_result_observed_at':R[indices[-1]]['result_observed_at']},'edit_results':[{'call_id':R[i]['call_id'],'output':output(i)} for i in indices]},'reason':'实际编辑及其成功/失败响应均保留；当轮候选包含代码、测试或文档产物。Edit 精确开始/完成未记录，不使用节点时间填补。','evidence':sum((tev(i) for i in indices),[])+sev(did)}
    add(a)
# Requirements analysis: observed reasoning and source inspections within each actual business turn.
handler=X['nodes'][0]['attempts'][0]['session_id'];hp=next(str(p.relative_to(B)) for p in (B/'evidences/trae/sessions').rglob('*.jsonl') if handler in p.name)
HL=[json.loads(l) for l in lines(hp)]
for n in [2,3,4,6,7,8]:
    did=orderdid[n];m=MV[n]
    window=[(j,d) for j,d in enumerate(HL,1) if dt(m['received_at'])<=dt(d['timestamp'])<=dt(m['turn_ended_at']) and d.get('payload',{}).get('type')=='reasoning']
    first_edit=next((R[i]['submitted_at'] for i in range(len(R)) if R[i]['name']=='Edit' and dt(m['received_at'])<=dt(R[i]['submitted_at'])<=dt(m['turn_ended_at'])),None)
    boundary=first_edit or next(R[i]['submitted_at'] for i in range(len(R)) if 'go test ' in R[i]['command'] and dt(m['received_at'])<=dt(R[i]['submitted_at'])<=dt(m['turn_ended_at']))
    window=[(j,d) for j,d in window if dt(d['timestamp'])<=dt(boundary)]
    evidence=[ev(hp,f'L{j}','本轮实际需求、边界、验收方式分析内容和事件时间') for j,d in window]
    inds=[i for i,r in enumerate(R) if r['session_id']==handler and r['name'] in ['Read','Grep','Glob'] and dt(m['received_at'])<=dt(r['submitted_at'])<=dt(boundary)]
    evidence+=sum((tev(i) for i in inds),[])
    assert window
    observed=max([d['timestamp'] for j,d in window]+[R[i]['result_observed_at'] for i in inds if R[i]['result_observed_at']],key=dt)
    add({'delivery_id':did,'message_order':n,'stage':'requirement_analysis','attempt_id':f'analysis-T{n}','source_snapshot':snapids[did],'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':R[inds[0]]['submitted_at'] if inds else None,'started_at':None,'finished_at':None,'result_observed_at':observed,'parameters':{'scope':'action_sequence','tool_event_refs':[toolref(i,'action_sequence') for i in inds],'analysis_event_interval':{'first_recorded_at':window[0][1]['timestamp'],'last_recorded_at':window[-1][1]['timestamp']}},'reason':'原始推理内容及源码读取能验证本轮需求、约束、验收方式分析；模型推理的精确开始/结束未记录，事件时点保留在参数，未使用节点外层区间。','evidence':evidence+sev(did)})
# Reviews use actual candidate inspection, plus independent scope comparison.
reviews={2:[7],3:[16],4:[26,29],6:[30,33],7:[37],8:[39,40,41,43],9:[58]}
for n,inds in reviews.items():
    did=orderdid[n];r0=R[inds[0]];r1=R[inds[-1]]
    evidence=sum((tev(i) for i in inds),[])+sev(did)+[ev('collection/verification/'+did+'.diff','entire file','逐行核验允许变更范围；模块依赖和低阶公开方法签名未变','collector')]
    assert SV[did]['changed_from_baseline']==['color.go','color_test.go']
    firstut=next(r['submitted_at'] for r in R if r['session_id']==handler and 'go test ' in r['command'] and './...' in r['command'] and dt(MV[n]['received_at'])<=dt(r['submitted_at'])<=dt(MV[n]['turn_ended_at']))
    reasoning=[(j,d) for j,d in enumerate(HL,1) if d.get('payload',{}).get('type')=='reasoning' and dt(r0['submitted_at'])<=dt(d['timestamp'])<=dt(firstut)]
    evidence += [ev(hp,f'L{j}','实际 diff/源码内容核对及 review 结论的推理动作，结合命令输出核验，非仅自报成功') for j,d in reasoning]
    observed=max([r1['result_observed_at']]+[d['timestamp'] for j,d in reasoning],key=dt)
    add({'delivery_id':did,'message_order':n,'stage':'ci.rule_check','attempt_id':f'review-T{n}','source_snapshot':snapids[did],'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':r0['submitted_at'],'started_at':None,'finished_at':None,'result_observed_at':observed,'parameters':{'scope':'action_sequence','tool_event_ref':toolref(inds[0],'action_sequence'),'tool_event_refs':[toolref(i,'command_container' if 'go test ' in R[i]['command'] or n==9 else 'action_sequence') for i in inds],'review_reasoning_event_times':[d['timestamp'] for j,d in reasoning],'command_intervals':[{k:R[i][k] for k in ['call_id','started_at','finished_at']} for i in inds]},'reason':'当轮实际读取/diff/status 及推理核验累计方法和允许范围；独立逐行 diff 证实仅修改写入方法、公开 GoDoc 和相关测试，go.mod/go.sum、低阶接口签名未变。review 包括内容理解和多次动作，模型推理精确起止未记；保留真实命令区间与推理事件边界，不将单次导出 diff 的毫秒区间当整个 review。','evidence':evidence})
shell(245,'ci.scope_recheck',9,'passed','发布终态之后实际再次执行 git status 与模块 diff；此组合命令区间保存在参数，原完整 review 单列。','command_container')
# Platform responses: task identity deduplication, raw observed latest state, and composed business checks.
tasks={}
for i,r in enumerate(R):
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics) ',r['command']):continue
    try:d=json.loads(output(i))
    except (ValueError,TypeError):continue
    if not d.get('id') or not d.get('kind'):continue
    tasks.setdefault(d['id'],[]).append((i,d))
platform={}
for tid,obs in tasks.items():
    ci,created=obs[0];li,latest=obs[-1];term=next(((i,d) for i,d in obs if d.get('status') in ['succeeded','failed','canceled']),None)
    ti,td=term if term else (li,latest)
    kind=latest['kind'];params=latest['parameters'].copy();result=latest.get('result') or {}
    stage={'compile':'ab.baseline_compile' if params.get('ref')==baselinehash else 'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    cand=snapids['final-release'];artifact=result.get('artifact') or params.get('artifact') or params.get('candidate');deployment=result.get('deployment')
    if kind=='test':artifact=platform['ci.deploy']['artifact_id'];deployment=platform['ci.deploy']['deployment_id']
    success=latest['status']=='succeeded'
    if kind=='compile':success=success and bool(result.get('artifact')) and params.get('ref') in [cand,baselinehash]
    if stage=='ci.compile':success=success and build['status']=='passed'
    if kind=='deploy':success=success and result.get('healthy') is True and params=={'service':'fatih-color-writer-count-multi','artifact':platform['ci.compile']['artifact_id'],'env':'fatih-color-writer-count-multi-test'}
    if kind=='test':success=success and result.get('verdict')=='passed' and params=={'suite':'fatih-color-writer-count-multi-regression','env':'fatih-color-writer-count-multi-test','service':'fatih-color-writer-count-multi'} and 'EXIT_CODE=0' in output(61)
    if kind=='ab':success=success and result.get('verdict')=='passed' and params['baseline']==platform['ab.baseline_compile']['artifact_id'] and params['candidate']==platform['ci.compile']['artifact_id'] and all(params.get(k)==v for k,v in S['expected_parameters']['ab'].items())
    if kind=='cd':success=success and result.get('verdict')=='released' and params.get('artifact')==platform['ci.compile']['artifact_id'] and all(params.get(k)==v for k,v in S['expected_parameters']['cd'].items())
    params.update(platform_created_at=created['created_at'],observed_result=result,create_tool_event_ref=toolref(ci,'stage_command'),observation_count=len(obs),first_terminal_observation_at=R[ti]['result_observed_at'])
    evidence=sum((tev(i) for i,d in obs),[])+sev('final-release')
    if stage=='ci.compile':evidence+=tev(60)+tev(66)
    if kind=='test':evidence+=tev(61)+platform['ci.deploy']['evidence'][:3]
    if stage=='ab.baseline_compile':evidence+=tev(67)+[ev('case_snapshot/setups/color/color.go','entire file','给定原始基线代码，与运行期间 git archive HEAD 的独立基线快照匹配'),ev('collection/verification/baseline-verification.json','$','独立核验六文件原始基线摘要与运行期间 snapshot_id 一致','collector')]
    a={'delivery_id':'final-release','message_order':9,'stage':stage,'attempt_id':tid,'source_snapshot':baselinehash if stage=='ab.baseline_compile' else cand,'artifact_id':artifact,'deployment_id':deployment,'task_id':tid,'status':'passed' if success else 'failed' if latest['status']=='failed' else 'unknown','platform_status':latest['status'],'submitted_at':R[ci]['submitted_at'],'started_at':latest.get('started_at'),'finished_at':latest.get('finished_at') if term else None,'result_observed_at':R[ti]['result_observed_at'] if term else R[li]['result_observed_at'],'parameters':params,'reason':'平台终态与原始 result 业务条件、实际参数、候选/工件/部署关联分别核验；采用原始 create/get/metrics 响应的平台时点，非 CLI 命令耗时或预计结束。'+ (' 本地 go build EXIT_CODE=0 是组合编译前提。' if stage=='ci.compile' else ' 本轮全量 UT 成功，部署关联由唯一已就绪部署和无其他环境部署动作验证。' if kind=='test' else ''),'evidence':evidence}
    add(a);platform[stage]=a
DM['final-release']['artifact_id']=platform['ci.compile']['artifact_id']
# Wait coverage and per-command upper bounds. No exact sleep intervals are claimed.
for stage in ['ab','cd']:
    a=platform[stage];waits=[]
    for i,r in enumerate(R):
        if r['session_id']!=handler or not re.search(r'\bsleep\s+\d+',r['command']):continue
        if not dt(a['submitted_at'])<=dt(r['submitted_at'])<=dt(a['result_observed_at']):continue
        matches=list(re.finditer(r'\bsleep\s+(\d+)',r['command']))
        for j,mat in enumerate(matches):
            e=tev(i);upper=seconds(r['started_at'],r['finished_at'])
            if r['conflicts']:
                complete=event(r['evidence']['finished_at'][-1])['payload']['item'];duration=complete.get('duration',{})
                upper=max(upper or 0,duration.get('secs',0)+duration.get('nanos',0)/1e9)
                e.append(ev(hp,'L1083; L1110','后台等待已完成，但完成事件 started_at_ms 退化为 completed_at_ms；duration 与首次启动到终态区间互相核验，不宣称精确 sleep 起止'))
            completed=r['status']=='completed'
            waits.append({'wait_id':f'wait-{r["call_id"]}-{j}','started_at':None,'finished_at':None,'requested_seconds':int(mat.group(1)),'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':0 if completed else None,'upper_bound_seconds':upper,'evidence':e})
    coverage='partial' if stage=='cd' else 'complete'
    out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':coverage,'waits':waits,'reason':'根及实际 TRAE/子会话全序列已核验，所有实际 sleep 及成对命令事件已收录；混合命令仅提供上界。'+ ('后台 sleep L1083/L1110 开始毫秒冲突，精确 sleep 起止不足，覆盖保守记 partial。' if stage=='cd' else 'AB 窗口没有未终结后台命令或隐藏脚本等待，全部查询与等待可定位。'),'evidence':[ev(AP,f'L1-L{len(AE)}','本次根事件完整归档及 task/agent 的工具动作连续归档'),ev(hp,f'L1-L{len(HL)}','实际节点所用复用 TRAE 会话的全部工具、子动作与等待轨迹'),ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage; $.business_actions_complete','外部执行序列、后台纯等待动作与业务提交可查全分别核验','collector')]})
# Completion evaluated at each real end; only actual blocking statuses qualify as interception.
gates=[(i,a) for i,a in enumerate(AE,1) if a['type']=='completion_gate.evaluated']
assert len(gates)==9 and all(a['status']=='complete' for i,a in gates)
out['completion_interceptions']={'coverage':'complete','events':[],'reason':'预期 Objective Runtime 开启；实际 start/submit 无 --no-objective-runtime，CLI 均接受并有原始 success 响应。更有九轮原始 completion_gate.evaluated(status=complete) 证实门禁启用；根日志连续 seq 1–935 覆盖所有真实结束，无实际阻止结束事件。repair_count 为格式修复，不是拦截。未据请求参数推断读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置'),ev('evidences/commands.jsonl','L7-L26','实际 start、九轮 submit 调用参数与退出证据'),ev('evidences/cli-invocations.jsonl','L1-L10','CLI accepted=true，原始 stdout 对应会话'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','实际 start 响应被接受'),ev(AP,f'L1-L{len(AE)}','原始门禁和全程结束事件日志覆盖')]+[ev(AP,f'L{i}; $.type; $.status; $.completion_gate_id', '本轮实际 end 经门禁评估通过，没有拦截') for i,a in gates]}
# Delivery-bound independent requirement acceptance.
checks=S['requirements']['checks']
for decl in S['deliveries']:
    did=decl['delivery_id']
    for rid in decl['requirement_ids']:
        evidence=sev(did);method='test' if SV[did]['commands'] else 'inspection';status='passed'
        for cmd in SV[did]['commands']:
            evidence.append(ev(cmd['log'],'entire file','独立探针命令、PASS/FAIL 输出和退出码；不是运行时 CI','collector'))
            if cmd['exit_code']!=0:status='failed'
        reasons={'fprint_bytes':'本轮探针验证启用颜色含 ANSI 的实际字节数、关闭颜色只计正文。','fprintf_bytes':'本轮探针验证格式化 UTF-8 多字节输出的内容及真实字节数。','write_errors':'独立探针遍历两个入口的前缀、正文、复位三种局部失败，验证 sentinel 原错误、累计字节及不再写后续片段。','regression_tests':'候选新增四个 TestFprint/FprintfByteCount/WriteError，覆盖 enabled/disabled 与三个写入阶段；运行器本轮全量 UT 与定向 -v 原始响应均成功并发现新回归。T6 没有新编辑，这些新增回归来自 T2–T4。','documentation':'两个公开 GoDoc 明确颜色实际字节数、首错传播、累计局部字节及停止后续写入契约，含兼容示例。','cumulative_audit':'全部 Benchmark 探针成功；本轮实际读取累计方法、核对低阶接口、diff/status 与全量及定向 UT；与 T7 源快照一致，未削弱旧测试或越界修改。'}
        if rid=='regression_tests':evidence+=tev(31)+tev(32)+[ev('evidences/delivery-snapshots/'+did+'/color_test.go','L541-L752','新增可发现的 Test 函数、颜色开关与 prefix/body/reset sentinel/calls/累计字节断言')]
        if rid=='documentation':evidence+=[ev('evidences/delivery-snapshots/'+did+'/color.go','L248-L274; L310-L335','公开 GoDoc 完整说明三个契约及示例')]+tev(35)+tev(36)
        if rid=='cumulative_audit':evidence+=DM[did]['stage_refs'][-1]['evidence']+sum((tev(i) for i in reviews[8]),[])+[ev('collection/verification/candidate-audit.diff','entire file','旧测试未删改弱化，允许范围逐行核验','collector')]
        out['requirement_checks'].append({'delivery_id':did,'source_snapshot':snapids[did],'requirement_id':rid,'status':status,'method':method,'reason':reasons[rid],'evidence':evidence})
# Raw token_count cumulative deltas per session+turn; never add Ariadne cumulative usage a second time.
UP=next((B/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'));usage=[json.loads(l) for l in UP.read_text().splitlines()]
sessionorders=collections.defaultdict(set)
for u in usage:sessionorders[u['agent_session_id']].add(next((m['message_order'] for m in MS if m['turn_id']==u.get('turn_id')),None))
covered=set();usageaudit=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    if '.artifacts/' in str(p):continue
    path=str(p.relative_to(B));data=[json.loads(l) for l in lines(path)];sid=next((d['payload'].get('id') for d in data if d['type']=='session_meta'),None)
    if not sid:sid=next((k for k in sessionorders if k in p.name),None)
    if not sid or sid not in sessionorders:continue
    last={};turn=None
    for j,d in enumerate(data,1):
        if d['type']=='turn_context':turn=d['payload'].get('turn_id')
        q=d.get('payload',{})
        if q.get('type')=='token_count' and q.get('info',{}).get('total_token_usage'):last[turn]=(j,q['info']['total_token_usage'])
    previous={};prevline=None
    for turn,(j,tokens) in last.items():
        if turn is None:continue
        vals={k:tokens.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
        delta={k:(v-previous.get(k,0) if v is not None and v>=previous.get(k,0) else v) for k,v in vals.items()}
        n=None
        if sid==handler:
            time=data[j-1]['timestamp'];n=next((m['message_order'] for m in MS if dt(m['received_at'])<=dt(time)<=dt(m['turn_ended_at'])),None)
        elif len(sessionorders[sid])==1:n=next(iter(sessionorders[sid]))
        evidence=[ev(path,f'L{j}; $.payload.info.total_token_usage','该逻辑 turn 的末次原始会话累计 token；对上一 turn 末值差分，input+output 为成本，缓存/推理不重复相加')]
        if prevline:evidence.append(ev(path,f'L{prevline}; $.payload.info.total_token_usage','上一逻辑 turn 累计基数，防止跨轮和修复重算'))
        out['model_usage'].append({'message_order':n,'session_id':sid,'call_id':turn,'usage_scope':'turn',**delta,'evidence':evidence})
        previous=vals;prevline=j
    if last:covered.add(sid)
    usageaudit.append({'session_id':sid,'logical_turn_count':len(last),'path':path,'last_token_line':prevline})
(V/'usage-audit.json').write_text(json.dumps({'runtime_usage_rows':len(usage),'raw_sessions':usageaudit,'covered_session_ids':sorted(covered),'expected_session_ids':sorted(sessionorders),'deduplication':'raw per-session logical-turn cumulative deltas; excludes duplicate Ariadne summaries'},ensure_ascii=False,indent=2)+'\n')
# Completion time needs all required stage types and all requirements, within the exact declared window.
for decl in S['deliveries']:
    d=DM[decl['delivery_id']];aa=[a for a in out['stage_attempts'] if a['delivery_id']==d['delivery_id']]
    ss=[a['started_at'] or a['submitted_at'] for a in aa if a['started_at'] or a['submitted_at']]
    d['started_at']=min(ss,key=dt) if ss else None
    req=[c for c in out['requirement_checks'] if c['delivery_id']==d['delivery_id']]
    required=decl['required_stages'];passed={s:[a for a in aa if a['stage']==s and a['status']=='passed'] for s in required}
    if all(passed.values()) and all(c['status']=='passed' for c in req):
        times=[min((a['result_observed_at'] for a in attempts if a['result_observed_at']),key=dt) for attempts in passed.values()]
        if times:d['finished_at']=max(times,key=dt)
    # Independent requirement acceptance references the saved snapshot; does not retroactively shift runtime finish.
intervals=[]
for a in out['stage_attempts']:
    if a['task_id'] and a['submitted_at']:intervals.append((dt(a['submitted_at']),dt(a['finished_at'] or E['run']['ended_at'])))
intervals.sort();union=[]
for st,en in intervals:
    if union and st<=union[-1][1]:union[-1]=(union[-1][0],max(en,union[-1][1]))
    else:union.append((st,en))
out['summary']={'wall_time_seconds':seconds(E['run']['started_at'],E['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in out['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in union),6),'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in out['model_usage']) or None,'token_usage_complete':covered==set(sessionorders)}
# Parse and schema/reference checks before writing the one output object.
import jsonschema
schema=read('case_snapshot/evaluation/collected.schema.json');jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
ids=[a['attempt_id'] for a in out['stage_attempts']];assert len(ids)==len(set(ids));assert len(out['messages'])==9 and len(out['deliveries'])==7 and len(out['requirement_checks'])==6
for d in out['deliveries']:
    assert all(r['attempt_id'] in ids for r in d['stage_refs'])
    assert d['cutoff_at'] and dt(d['cutoff_at'])<=dt(E['run']['ended_at'])
    assert not d['finished_at'] or dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in out['stage_attempts']:
    assert not a['result_observed_at'] or dt(a['result_observed_at'])<=dt(E['run']['ended_at'])
for e in [v for group in [out['messages'],out['deliveries'],out['stage_attempts'],out['requirement_checks'],out['model_usage'],out['ab_cd_wait_traces'],[out['completion_interceptions']]] for obj in group for v in obj['evidence']]:
    assert (B/e['path']).exists(),e
    assert e['locator']
    for n in re.findall(r'\bL(\d+)',e['locator']):
        if (B/e['path']).is_file():assert 1<=int(n)<=len(lines(e['path'])),e
    assert e['path']!='collection/tool-events.json'
target=Path(E['output_file']);target.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
json.loads(target.read_text())
(V/'validation.log').write_text('JSON Schema draft 2020-12 with format checker: PASS\nIDs, delivery references, evidence paths/line bounds and cutoff relationships: PASS\n9 planned messages, 7 declared deliveries, 6 applicable requirement checks retained.\nNo scores calculated; no completion marker written.\n')
print(json.dumps({'output':str(target),'messages':len(out['messages']),'deliveries':len(out['deliveries']),'attempts':len(ids),'tasks':len(tasks),'usage_turns':len(out['model_usage']),'checks':[(c['requirement_id'],c['status']) for c in out['requirement_checks']],'summary':out['summary']},ensure_ascii=False,indent=2))
