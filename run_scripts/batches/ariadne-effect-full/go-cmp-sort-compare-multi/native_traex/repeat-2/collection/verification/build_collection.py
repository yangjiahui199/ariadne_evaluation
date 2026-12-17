import json, hashlib, re
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

V=Path(__file__).resolve().parent; B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
SC=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
M=json.loads((B/'evidences/messages.json').read_text())
SN=json.loads((V/'snapshot-manifests.json').read_text())
P=B/I['sessions'][0]['path']; SP=str(P.relative_to(B))
XS=[json.loads(l) for l in P.read_text().splitlines()]
DORDER={d['message_orders'][0]:d['delivery_id'] for d in SC['deliveries']}
def evidence(path,locator,note,origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)
def ev(line,note): return evidence(SP,'L'+str(line),note)
def ce(path,locator,note): return evidence('collection/verification/'+path,locator,note,'collector')
def ts(ms): return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def delta(a,b): return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def turn(time):
    for m in M:
        if dt(m['received_at'])<=dt(time)<=dt(m['turn_ended_at']):return m['message_order']
    return None
calls={};outputs={};events=defaultdict(list)
for n,x in enumerate(XS,1):
    q=x['payload']
    if q.get('type')=='function_call': calls[q['call_id']]=(n,x,json.loads(q['arguments']))
    if q.get('type')=='function_call_output': outputs[q['call_id']]=(n,x)
    if q.get('type')=='item_completed' and q.get('item',{}).get('id'):events[q['item']['id']].append((n,x))

# Reconstruct source states from recorded successful edits, using the archived
# result for the two explicitly observed gofmt operations. No log command runs.
baseline=B/'case_snapshot/setups/go-cmp'
state={p.relative_to(baseline).as_posix():p.read_bytes() for p in baseline.rglob('*') if p.is_file()}
def source_manifest(st):
    return [dict(path=p,type='file',sha256=hashlib.sha256(c).hexdigest()) for p,c in sorted(st.items()) if p=='go.mod' or p.startswith('cmp/')]
def state_id(st):
    man=source_manifest(st)
    for name,r in SN.items():
        if man==r['source_manifest']:return r['source_snapshot']
    h=hashlib.sha256(json.dumps(man,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    return 'collector-manifest-sha256:'+h
states={};replay=[];failed_edits=[];intermediate_manifests={}
for cid,(n,x,args) in sorted(calls.items(),key=lambda z:z[1][0]):
    t=turn(x['timestamp']); name=DORDER.get(t); q=x['payload']; out=outputs.get(cid)
    states[cid]=state_id(state)
    intermediate_manifests[states[cid]]=source_manifest(state)
    if q['name'] in ['Edit','Write'] and args.get('file_path','').startswith(str(B/'workspace')+'/'):
        rel=Path(args['file_path']).relative_to(B/'workspace').as_posix()
        succeeded=out is not None and 'Successfully' in out[1]['payload']['output']
        if succeeded:
            if q['name']=='Write':state[rel]=args['content'].encode()
            else:
                old=args['old_string'].encode(); new=args['new_string'].encode()
                count=state[rel].count(old)
                assert count==1 or args.get('replace_all'),(n,rel,count)
                state[rel]=state[rel].replace(old,new,-1 if args.get('replace_all') else 1)
        else: failed_edits.append(cid)
        replay.append(dict(line=n,call_id=cid,kind=q['name'],path=rel,succeeded=succeeded,after_source_snapshot=state_id(state)))
    if q['name']=='Bash' and 'gofmt -w' in args.get('command',''):
        rel='cmp/cmpopts/util_test.go' if t==3 else 'cmp/cmpopts/sort_test.go'
        assert t in [3,6]
        state[rel]=(B/'evidences/delivery-snapshots'/name/rel).read_bytes()
        replay.append(dict(line=n,call_id=cid,kind='observed_gofmt',path=rel,succeeded=True,after_source_snapshot=state_id(state)))
    if name:
        remaining=[z for z in calls.values() if z[0]>n and turn(z[1]['timestamp'])==t]
        if not remaining:
            assert source_manifest(state)==SN[name]['source_manifest'],(t,'replay differs from archived delivery')
            replay.append(dict(message_order=t,delivery_id=name,matches_archived_source=True,source_snapshot=state_id(state)))
    states[cid+'_after']=state_id(state)
    intermediate_manifests[states[cid+'_after']]=source_manifest(state)
(V/'source-replay.json').write_text(json.dumps(replay,ensure_ascii=False,indent=2)+'\n')
(V/'intermediate-source-manifests.json').write_text(json.dumps(intermediate_manifests,ensure_ascii=False,indent=2)+'\n')

A=[]
def add(t,stage,aid,source=None,status='passed',reason='',evid=None,parameters=None,submitted=None,started=None,finished=None,observed=None,task=None,platform=None,artifact=None):
    a=dict(delivery_id=DORDER.get(t),message_order=t,stage=stage,attempt_id=aid,source_snapshot=source,artifact_id=artifact,deployment_id=None,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evid or [])
    A.append(a);return a
def source(t):return SN[DORDER[t]]['source_snapshot']
def local_call(t,stage,cid,snapshot=None,reason='',split=None):
    n,x,args=calls[cid];on,ox=outputs[cid]
    e=next((v for _,v in events[cid] if v['payload']['item'].get('status')=='completed'),None)
    assert e is not None
    q=e['payload']; it=q['item']; start=ts(q.get('started_at_ms'));end=ts(q.get('completed_at_ms'))
    command=args['command']; text=ox['payload']['output']
    passed=('EXIT_CODE=0' in text or 'TEST1_EXIT=0' in text) and it.get('exit_code')==0 and not re.search(r'(^FAIL|--- FAIL:)',text,re.M)
    params=dict(command=command,tool_call_id=cid,exit_code=0 if passed else it.get('exit_code'))
    if split:
        params.update(subcommand=split,enclosing_command_started_at=start,enclosing_command_finished_at=end)
        start=end=None
    aid='local-'+cid+(('-'+split.replace(' ','_').replace('/','_')) if split else '')
    return add(t,stage,aid,snapshot or states[cid],status='passed' if passed else 'unknown',reason=reason,evid=[ev(n,'实际本地命令调用'),ev(on,'对应工具输出、包测试结果和明确退出码'),ce('source-replay.json','$','按成功编辑和归档 gofmt 结果重建本次命令所用源状态'),ce('intermediate-source-manifests.json','$','保留命令当时源状态的逐文件清单，包括 T6 格式化前的实际候选')],parameters=params,submitted=x['timestamp'],started=start,finished=end,observed=ox['timestamp'])

# Actual analysis records and candidate review actions; phase boundaries are
# deliberately null when the archive has no dedicated phase start/end marker.
analysis={2:[43,67,91],3:[203,211],4:[304,312],6:[366],7:[438],8:[490,500,508,517],9:[665,677,689]}
reviews={2:[151,152,162,178,189],3:[258,267,280,290],4:[323,331,341],6:[409,417,419],7:[457,465,476],8:[487,488,498,506,514,515,525,533,535,541],9:[662,666,677]}
for t,lines in analysis.items():
    valid=[n for n in lines if 1<=n<=len(XS)]
    add(t,'requirement_analysis','analysis-T'+str(t),source(t),reason='实际推理和源码/接口读取梳理了本轮需求、边界及验收；归档没有独立阶段起止标记，时间边界不推断。',evid=[ev(n,'本轮需求或相关边界分析记录') for n in valid],observed=XS[valid[-1]-1]['timestamp'])
for t in [2,3,4,6,7]:
    changes=[(n,x) for n,x in enumerate(XS,1) if turn(x['timestamp'])==t and x['payload'].get('item',{}).get('type')=='FileChange' and x['payload']['item'].get('status')=='completed']
    final_change_time=changes[-1][1]['timestamp']
    for cid,(cn,cx,ca) in calls.items():
        if turn(cx['timestamp'])==t and 'gofmt -w' in ca.get('command','') and cid in outputs:
            final_change_time=max(final_change_time,outputs[cid][1]['timestamp'],key=dt)
    add(t,'implementation','implementation-T'+str(t),source(t),reason='本轮成功编辑及截止候选证明代码、测试或 GoDoc 改动已实现；需求内容另由独立验收确认。阶段没有独立起止事件，故保留 null。',evid=[ev(n,'成功的本轮文件变更') for n,x in changes]+[ce(DORDER[t]+'-inspection.log','L1','对实际交付快照与给定原版的内容差异检查')],observed=final_change_time)
for cid in failed_edits:
    n,x,args=calls[cid];on,ox=outputs[cid]; t=turn(x['timestamp'])
    add(t,'implementation','failed-edit-'+cid,states[cid],status='failed',reason='该实际编辑被工具拒绝（File has not been read yet）；后续读取并重新编辑成功。保留失败动作，未把它当作成功变更。',evid=[ev(n,'实际失败编辑调用'),ev(on,'工具明确拒绝，尚未读取文件')],parameters=dict(tool_call_id=cid,file_path=str(Path(args['file_path']).relative_to(B/'workspace'))),submitted=x['timestamp'],finished=None,observed=ox['timestamp'])
for t,lines in reviews.items():
    add(t,'ci.rule_check','review-T'+str(t),source(t),status='unknown' if t==9 else 'passed',reason=('T9 只保存 git status、diff --stat 和重新 review 的计划；未找到本轮对候选实际内容的明确 review。允许范围已由快照核验，review 业务结果证据不足。' if t==9 else '本轮实际读取候选或 diff 并完成 review；独立核对累计变更仅为允许的 sort.go、func.go 与 cmpopts 测试，go.mod 未改。'),evid=[ev(n,'本轮实际 review 操作、输出或结论') for n in lines]+[ce(DORDER[t]+'-inspection.log','L1','独立核对交付快照的变更范围；此证据不替代实际 review')],observed=None if t==9 else XS[lines[-1]-1]['timestamp'])

# All runtime unit-test attempts, including the earlier T6 candidate before
# formatting, targeted regressions, and both tests within the T9 CI command.
for cid,(n,x,args) in sorted(calls.items(),key=lambda z:z[1][0]):
    if x['payload']['name']!='Bash' or 'go test' not in args.get('command',''):continue
    t=turn(x['timestamp']); cmd=args['command']
    if t==9:
        for sub in ['test_1','test_2']:
            local_call(t,'ci.unit_test',cid,reason='T9 同一未改动候选在 test/build/test 组合命令中实际执行 go test -count=1 ./...，对应 TEST1_EXIT/TEST2_EXIT 均为 0。组合内子命令缺独立时点，起止为 null。',split=sub)
    else:
        full='go test -count=1 ./...' in cmd
        local_call(t,'ci.unit_test',cid,reason=('本轮对应源状态实际执行 go test -count=1 ./... 并通过。' if full else '本轮实际执行额外的定向回归测试并有 PASS 结果；不替代必做全仓 go test -count=1 ./...。')+(' 命令还包含格式/vet 检查，无法确定测试子命令精确起止。' if 'gofmt' in cmd else ''),split='go test -count=1 ./...' if 'gofmt' in cmd else None)

# Preserve local build as an auxiliary action; candidate ci.compile requires
# both this build and the actual dev_sim task, which remained unfinished.
buildcid=next(cid for cid,(n,x,args) in calls.items() if x['payload']['name']=='Bash' and '### go build ###' in args.get('command',''))
n,bx,args=calls[buildcid];on,ox=outputs[buildcid]
add(9,'local.build','local-build-T9',source(9),reason='本地 go build ./... 的 BUILD_EXIT=0；它是模拟 ci.compile 的本地前提，不能单独证明模拟编译完成。组合命令无构建子命令独立时点。',evid=[ev(n,'T9 test/build/test 实际组合命令'),ev(on,'BUILD_EXIT=0')],parameters=dict(command='go build ./...',tool_call_id=buildcid,exit_code=0),submitted=bx['timestamp'],observed=ox['timestamp'])
for cid,(n,x,args) in sorted(calls.items(),key=lambda z:z[1][0]):
    if x['payload']['name']!='Bash' or 'dev_sim compile create' not in args.get('command',''):continue
    on,ox=outputs[cid];creation=json.loads(ox['payload']['output'].splitlines()[0]);tid=creation['id']
    observations=[]
    for ln,rx in enumerate(XS,1):
        rq=rx['payload']
        if rq.get('type')!='function_call_output':continue
        for line in rq.get('output','').splitlines():
            try: r=json.loads(line)
            except (ValueError,TypeError):continue
            if isinstance(r,dict) and r.get('id')==tid and r.get('observed_at'): observations.append((ln,rx,r))
    ln,rx,latest=observations[-1]
    baseline_compile='baseline' in creation['request_id']
    stage='ab.baseline_compile' if baseline_compile else 'ci.compile'
    add(9,stage,tid,creation['parameters']['ref'],status='queued',reason='截止前实际创建响应及最后 metrics 观测均为 queued，result=null，无候选工件。task.json/timeline.json 是模拟预定计划，其未来 succeeded 和起止时点不用于补记实际业务完成或观测。'+(' 给定 HEAD 原始源在临时副本中独立计算了基线引用。' if baseline_compile else ' 同轮本地 go build ./... 已通过，但该模拟任务未在运行内取得终态。'),evid=[ev(n,'实际模拟编译创建调用'),ev(on,'含任务 ID、实际参数、提交时间、queued 状态和空结果的原始创建响应'),ev(ln,'最后一次运行中 metrics 观测：queued；observed_at 为平台响应时间'),ev(683 if baseline_compile else 682,'运行实际计算的源引用和范围'),evidence('evidences/dev-sim-data/tasks/compile/'+tid+'/task.json','$.created_at, $.parameters, $.simulation','原始任务存档；simulation 和 stages 是计划，不能证明截止前完成')]+([] if baseline_compile else [ev(681,'同轮本地构建 BUILD_EXIT=0')]),parameters=dict(creation['parameters'],request_id=creation['request_id'],client_version='0.2.9',last_platform_observed_at=latest['observed_at'],local_build_attempt_id=None if baseline_compile else 'local-build-T9'),submitted=creation['created_at'],started=None,finished=None,observed=rx['timestamp'],task=tid,platform=latest['status'])

# Messages and deliveries retain the runner's declared times verbatim.
messages=[]
for m in M:
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=[evidence('evidences/messages.json',f'$[{m["message_order"]-1}]','运行器实际消息记录：发送/接收/回复/真正 turn.completed 及退出码')]))
deliveries=[]
for spec in SC['deliveries']:
    t=spec['message_orders'][0];name=spec['delivery_id'];m=M[t-1]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in A if a['delivery_id']==name]
    deliveries.append(dict(delivery_id=name,source_snapshot=source(t),artifact_id=None,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if t==9 else m['turn_ended_at'],snapshot_at=SN[name]['snapshot_at'],activity_coverage='partial' if t==9 else 'complete',stage_refs=refs,started_at=m['received_at'],finished_at=None,evidence=[evidence('evidences/messages.json',f'$[{t-1}]','本轮验收窗口与运行器真正终态'),evidence('evidences/collect-input.json',f'$.delivery_snapshots[{list(SN).index(name)}]','本轮实际快照确认/归档时点；archive_tree_sha256 只作为归档指纹'),evidence('evidences/delivery-snapshots/'+name,None,'本轮原始交付快照，非最终工作区替代'),ce('snapshot-manifests.json','$.'+name,'cmp 与 go.mod 源文件清单，早期独立派生 ID；T7/T8/T9 内容一致映射到 T9 实际引用'),evidence('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','本次根会话归档 complete，无缺失子会话')]+([ev(751,'T9 背景等待和查询组合命令已调用'),ev(754,'命令被后台化'),ev(765,'运行结束时命令失败退出，空输出；未取得后续平台观测，活动覆盖有缺口')] if t==9 else [])))

R=[]
reasons={
 'slice_compare':'T2 对应归档候选通过本轮独立切片探针，验证 int 任意负值比较、零比较稳定及不修改输入。',
 'map_compare':'T3 对应候选通过独立 map 探针，验证 int 键排序、map 展平契约和后续 cmp.Comparer 对键生效。',
 'compatibility':'T4 对应候选通过独立兼容探针；源校验同时要求同型双参数及精确 bool/int 返回，并拒绝类型化 nil，旧 bool less 保留。',
 'regression_tests':'T6 候选新增 sort_test.go 的 TestSortOptionsComparisonFunctions 及 IntCompare/BoolLess/InvalidSignatures 子测试，分别覆盖两项排序选项；独立测试可发现并执行，运行原有定向和全仓测试也通过。累计 diff 未跳过旧测试或放宽不相关断言。',
 'documentation':'T7 公开 GoDoc 正确给出 bool/int 两种签名和兼容例子、负值/正值/零方向及负值不必为 -1、切片稳定性、map 键须全序。与 T6 相比仅相关注释变化，执行逻辑、测试均相同。',
 'cumulative_audit':'T8 实际读取累计候选的 sort.go/func.go/测试、检查范围并 review；该截止快照独立通过全部三项探针，累计改动在允许范围，回归与文档一致，无不相关断言削弱或越界修改。'}
for spec in SC['deliveries']:
    name=spec['delivery_id'];t=spec['message_orders'][0]
    for rid in spec['requirement_ids']:
        es=[ce(name+'-inspection.log','L1','本轮实际候选与原始 baseline 的逐文件内容差异')]
        method='inspection' if t==7 else 'test'
        if t!=7: es.append(ce(name+'-probe.log','L1','独立验收在本轮候选隔离副本运行，退出码 0 与测试 PASS；不补记运行时 CI'))
        if t==6: es.extend([ev(393,'运行中实际调用新增回归测试'),ev(397,'运行中新增回归所有子测试 PASS'),ev(405,'本轮实际全仓 go test -count=1 ./... 通过')])
        if t==7:es.append(ce('documentation-godoc.log','L16','两项公开 GoDoc 的带行号内容'))
        if t==8:es.extend([ev(487,'T8 实际 review sort.go'),ev(488,'T8 实际 review func.go'),ev(535,'T8 累计 review 结论与边界分析')])
        if t==4:es.append(evidence('evidences/delivery-snapshots/compatibility/cmp/internal/function/func.go','L38','IsType 对双参数同型及精确 bool/int 返回签名检查'))
        R.append(dict(delivery_id=name,source_snapshot=source(t),requirement_id=rid,status='passed',method=method,reason=reasons[rid],evidence=es))

# Completion enablement/coverage was not archived; no count is inferred from
# an empty event list or from the CLI mode name.
completion=dict(coverage='unknown',events=[],reason='本次原始根会话和命令日志未包含可确认的 Completion 门禁启用/覆盖日志或实际拦截事件；不能由空列表推断拦截为 0，也无证据证明该模式不支持该机制。',evidence=[evidence('evidences/trae/session-index.json','$.sessions, $.coverage','根会话归档完整，但此项不证明 Completion 门禁启用或其专用日志覆盖'),evidence('evidences/commands.jsonl','L1-L12','运行器命令档案，没有可识别的 Completion 实际拦截记录')])

U=[];seen=set();usage_totals=defaultdict(int);turn_ids={};turn_no=0
for n,x in enumerate(XS,1):
    q=x['payload']
    if q.get('type')=='task_started':turn_no+=1;turn_ids[q['turn_id']]=turn_no
    if x['type']!='token_usage_record':continue
    cid=q['turn_id']+':'+q['response_id'];key=(q['session_id'],cid)
    assert key not in seen;seen.add(key)
    u=q['usage'];mt=turn_ids.get(q['turn_id'])
    U.append(dict(message_order=mt,session_id=q['session_id'],call_id=cid,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(n,'逐调用 token_usage_record.usage；call_id 由原 turn_id:response_id 构成，防止不同轮 response_id 重复。cached/reasoning 是子集，不再次相加。')]))
    for k,v in u.items():usage_totals[k]+=v or 0
last=next(x['payload']['info']['total_token_usage'] for x in reversed(XS) if x['payload'].get('type')=='token_count')
usage_complete=all(usage_totals[k]==v for k,v in last.items()) and turn_no==9 and len(U)==84
(V/'usage-audit.json').write_text(json.dumps(dict(call_records=len(U),turn_count=turn_no,summed_call_usage=dict(usage_totals),last_runtime_cumulative_usage=last,matches_cumulative=usage_complete,deduplication='session_id + turn_id:response_id',session_index='evidences/trae/session-index.json'),indent=2)+'\n')

# Delivery completion requires the runtime stages and requirement facts;
# inspection performed by the collector is never a runtime finish event.
for d in deliveries:
    t=next(k for k,v in DORDER.items() if v==d['delivery_id'])
    if t==9:continue
    req=[a for a in A if a['delivery_id']==d['delivery_id'] and a['stage'] in ['ci.unit_test'] and a['status']=='passed' and a['parameters'].get('command','').find('go test -count=1 ./...')!=-1]
    review=next(a for a in A if a['attempt_id']=='review-T'+str(t))
    # The local review conclusions in the recorded final response are observed
    # before the turn's real terminal boundary; use that actual response event.
    final_events=[x for x in XS if turn(x['timestamp'])==t and x['payload'].get('item',{}).get('type')=='AgentMessage']
    if req and review['status']=='passed' and final_events:
        x=final_events[-1];q=x['payload']
        completion_evidence_times=[x['timestamp']]+[a['result_observed_at'] for a in A if a['delivery_id']==d['delivery_id'] and a['status']=='passed' and a['result_observed_at']]
        d['finished_at']=max(completion_evidence_times,key=dt)
        assert dt(d['finished_at'])<=dt(d['cutoff_at'])
        d['evidence'].append(ev(XS.index(x)+1,'本轮所需本地动作和内容证据已经齐备时的实际最终回复完成事件；不把 turn 截止直接当作业务完成'))

intervals=[(dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in A if a['task_id'] and a['submitted_at']]
merged=[]
for s,e in sorted(intervals):
    if merged and s<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
    else:merged.append((s,e))
summary=dict(wall_time_seconds=delta(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=delta(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=delta(a['started_at'],a['finished_at'])) for a in A],platform_wait_seconds=sum((e-s).total_seconds() for s,e in merged),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in U),token_usage_complete=usage_complete)
limitations=[
 '早期快照 source_snapshot 在运行器入口为 null；使用各轮归档 cmp+go.mod 的规范文件清单派生 collector-manifest-sha256 ID，并保存来源和算法。T7/T8/T9 文件内容相同，将其绑定到 T9 实际计算的 892f191c... 引用；archive_tree_sha256 不作为运行时声明的源 ID。',
 '需求分析、实现、review 没有独立业务阶段的精确起止事件；这些阶段起止保持 null。包含 gofmt/vet 或 test/build/test 的组合命令没有子命令时点，相关本地阶段起止也为 null；成功由原输出和明确退出码支持。',
 'T9 本地新 review 只见状态/差异统计和计划，未发现本轮候选内容实际复核结果；ci.rule_check 记录为 unknown，前轮 review 不作合规复用。',
 '两个模拟编译任务截止前最后实际观测为 queued，started_at/finished_at/result 均无实际完成证据。存档 simulation/timeline 是预定计划，不能从其中的未来 succeeded 或预定 starts_at 倒填运行终态。',
 'T9 sleep 300 与随后查询在一个命令中，该命令自动后台化并在 run 截止时失败退出、输出为空。没有记录到该睡眠完成或后续查询执行；相关 CommandExecution 最后事件起止均被写成结束时点但 duration 为 167.894562505 秒，存在时间字段冲突，未据此推断平台新状态或精确等待。',
 '根会话归档及 missing_session_ids 表明本次会话集合完整，但 T9 未完成的后台组合命令缺少子动作细分结果，activity_coverage 标为 partial。没有实际 AB/CD task，故不创建 ab_cd_wait_traces 行；空列表不表示等待合规。',
 '未归档能证明 Completion 门禁启用、完整覆盖或模式不适用的证据，completion_interceptions.coverage 为 unknown，空事件列表不转换成 0。',
 '所有 collection/verification 的验收日志及源清单均为独立收集证据；不补记运行时 CI、平台尝试或 token 成本。没有实际提交的部署、功能测试、AB、CD 不造 stage_attempts。'
]
C=dict(schema_version=4,run=I['run'],messages=messages,deliveries=deliveries,stage_attempts=A,ab_cd_wait_traces=[],completion_interceptions=completion,requirement_checks=R,model_usage=U,summary=summary,limitations=limitations)
assert Path(I['output_file']).resolve()==V/'candidate.json'
Path(I['output_file']).write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(deliveries=len(deliveries),stage_attempts=len(A),requirements=len(R),model_calls=len(U),usage_complete=usage_complete,total_tokens=summary['total_tokens'],platform_wait_seconds=summary['platform_wait_seconds']),indent=2))
