import json
import re
import hashlib
from pathlib import Path
from datetime import datetime
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
RULES=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
R=json.loads((B/'collection/tool-events.json').read_text())['records']
A=json.loads(Path(I['ariadne_execution_file']).read_text())
ROOT=next((B/'evidences/ariadne/sessions').iterdir())
ROOTREL=str(ROOT.relative_to(B))
CAND='ea19bdc866dfdedd0612078f1ed97ed79fbbcc3a35fe7148fa0f2ca0ea04e50f'
ART='sim://artifacts/compile_023440a53c3c214751c21261f72a0ff2'
DEP='sim://deployments/deploy_37e7d84022a7509d405673ea1fc69ea4'
CACHE={}
def lines(path):
    if path not in CACHE:CACHE[path]=(B/path).read_text().splitlines()
    return CACHE[path]
def raw(ref):return json.loads(lines(ref['path'])[ref['line']-1])
def ev(path,locator,note,origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)
def full(path,note,origin='run'):
    return ev(path,'L1-L'+str(len(lines(path))),note,origin)
def refs(i,note):
    r=R[i];out=[];seen=set()
    for kind in ['submitted_at','started_at','finished_at','result_observed_at']:
        for z in r['evidence'].get(kind,[]):
            key=(z['path'],z['line'])
            if key in seen:continue
            seen.add(key);out.append(ev(z['path'],'L'+str(z['line']),note+'; '+kind+'; call_id='+r['call_id']))
    return out
def toolref(i,scope):
    return {k:R[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def output(i):
    return '\n'.join(raw(z)['payload'].get('output','') for z in R[i]['evidence'].get('result_observed_at',[]))
def args(i):return json.loads(raw(R[i]['evidence']['submitted_at'][0])['payload']['arguments'])
def parse_time(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def sec(start,end):
    return round((parse_time(end)-parse_time(start)).total_seconds(),6) if start and end and parse_time(end)>=parse_time(start) else None
ATT=[]
def attempt(stage,id,status,reason,indices,source=CAND,submitted=None,started=None,finished=None,observed=None,params=None,artifact=None,deployment=None,task=None,platform=None,extra=None):
    evidence=[]
    for i in indices:evidence+=refs(i,stage+' 实际动作和结果')
    evidence+=extra or []
    d=dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=id,source_snapshot=source,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=params or {},reason=reason,evidence=evidence)
    ATT.append(d);return d

# Audit the index against the original session/turn/call identity and command events.
audit=[]
for i,r in enumerate(R):
    z=r['evidence']['submitted_at'][0];d=raw(z);p=d['payload']
    assert p['type']=='function_call' and p['call_id']==r['call_id'] and d['timestamp']==r['submitted_at']
    turn=p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
    assert turn==r['turn_id']
    for kind,field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for z in r['evidence'].get(kind,[]):
            event=raw(z)['payload']
            assert event['type']=='item_completed' and event['item']['type']=='CommandExecution'
            ms=event['item'].get(field)
            if ms is not None:
                assert abs(parse_time(r[kind]).timestamp()-ms/1000)<0.001
    for z in r['evidence'].get('result_observed_at',[]):
        d=raw(z);assert d['payload']['type']=='function_call_output' and d['payload']['call_id']==r['call_id']
    audit.append({'index':i,'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'command':r['command'],'submitted_at':r['submitted_at'],'started_at':r['started_at'],'finished_at':r['finished_at'],'result_observed_at':r['result_observed_at'],'conflicts':r['conflicts'],'evidence':refs(i,'原始关联核验')})
(V/'tool-event-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

analysis_ids=[23,24,30,31,32,33,34,35,36,40,41,42,44,45,46,49,50,51,56,57,58,59,60,61,62,63,64,65]
attempt('requirement_analysis','analysis-01','passed','已从本轮 task、源码和约束整理需求、39 条验收及实现/CI/AB/CD TODO，并验证交叉引用和依赖。边界取实际源码读取至分析产物校验；不使用节点起止。',analysis_ids,source=None,submitted=R[23]['submitted_at'],started=R[23]['started_at'],finished=R[65]['finished_at'],observed=R[65]['result_observed_at'],params={'tool_event_ref':toolref(23,'action_sequence'),'action_refs':[toolref(i,'action_sequence') for i in analysis_ids]},extra=[ev('evidences/dev-flow/requirement-plans/plan.json','$.effective_requirements; $.acceptance; $.todos; $.dependency_graph','本轮实际需求分析产物'),full('evidences/dev-flow/requirement-plans/plan.md','需求、约束与验收内容')])
impl_ids=[70,71,72,73,74,75,76,80,81,82,84,101,102,104,105,106,107,110,116,124,131,132,136,138,143,144,145,147,148,149,150,151,153,155,157,160,161]
attempt('implementation','implementation-01','passed','本轮候选实现了 --jsonl 的流式逐行查询。具体缺陷由 requirement_checks 独立记录。边界覆盖源码/计划阅读、实际 Write/Edit、候选标识生成及最终验证；交付源码已按运行事件重建并与归档逐字节匹配。',impl_ids,submitted=R[70]['submitted_at'],started=R[70]['started_at'],finished=R[161]['finished_at'],observed=R[161]['result_observed_at'],params={'tool_event_ref':toolref(70,'action_sequence'),'action_refs':[toolref(i,'action_sequence') for i in impl_ids]},extra=[ev('evidences/dev-flow/implementations/implementation.json','$.source_snapshot; $.todos_implemented; $.status','实现产物与候选'),ev('collection/verification/source-reconstruction.json','$.checks','运行时 Write/Edit 重建与交付源码一致','collector'),full('evidences/delivery-snapshots/jp-jsonl/jsonl.go','交付候选功能实现')])

# Review consists of actual scope and protected-file checks; report timestamps are self-reported.
for ident,ids,reason in [('rule-review-01',[223,242,250,252,253],'实际检查变更范围、受保护文件和依赖，归档报告记录通过；导出 diff 与写报告属于完整 review 动作序列。报告 Write 缺精确执行终态，finished_at 保留 null。'),('rule-review-final',[322],'最终候选实际 git status 与受保护路径 diff 检查通过；变更仅 README.md/jp.go 和新增三个允许文件。')]:
    first,last=ids[0],ids[-1]
    sequence=len(ids)>1
    parameters={'tool_event_ref':toolref(first,'action_sequence' if sequence else 'command_container'),'action_refs':[toolref(i,'action_sequence' if sequence else 'command_container') for i in ids]}
    if not sequence:
        parameters['command']=R[first]['command']
        parameters['command_interval']={k:R[first][k] for k in ['started_at','finished_at']}
        reason+=' 原始 CommandExecution 只记录包含 git status、管道过滤及受保护文件检查的整体命令区间；内部 review 动作精确起止未记录，started_at/finished_at 保留 null，整体区间单列。'
    attempt('ci.rule_check',ident,'passed',reason,ids,submitted=R[first]['submitted_at'],started=R[first]['started_at'] if sequence else None,finished=R[last]['finished_at'] if sequence else None,observed=R[last]['result_observed_at'],params=parameters,extra=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.source_snapshot','本轮候选范围检查报告')])

# Retain every actual go-test action, including early runs and coverage below threshold.
for i in [54,125,133,141,152,161,224,240,255]:
    r=R[i];o=output(i);coverage=re.search(r'coverage: ([\d.]+)%',o)
    pct=float(coverage.group(1)) if coverage else None
    mixed=i in [54,133,141,152,161,255]
    status='passed' if pct is not None and pct>=80 else 'failed' if pct is not None else 'unknown'
    reason='单测真实结果已通过，JP 包语句覆盖率为 '+str(pct)+'%。' if pct is not None else '该命令包含实际 go test，原始输出证明测试命令通过；该次未提供覆盖率≥80%证据，不能判完整单测阶段通过。'
    if i==54:reason='需求分析期间原版 go build/go test/go vet 混合命令；go test 返回 [no test files]，缺候选单测及覆盖率证据。'
    if mixed:reason+=' 混合命令时间仅证明整体区间，内部 go test 精确 started_at/finished_at 未记录。'
    if i==255:reason+=' 原始命令还包括复制覆盖率文件、生成覆盖率报告、再次执行 verbose 单测、管道过滤和统计通过用例；整体区间不写为内部单测精确起止。'
    p={'tool_event_ref':toolref(i,'command_container' if mixed or i==255 else 'stage_command'),'command':r['command'],'statement_coverage_percent':pct,'local_test_exit_code':0,'command_interval':{k:r[k] for k in ['started_at','finished_at']}}
    stage='ci.unit_test'
    if i==133:
        stage='local.validation'
        p['command_container_ref']=p.pop('tool_event_ref')
        p['business_actions']=['go test ./...', 'go vet ./...']
        reason+=' 该次为实现期间单测与静态检查组成的辅助验证，未验证覆盖率门禁；按辅助阶段保留整体混合命令，不将其写为已完成的完整 CI 单测。公共索引仅识别 go test 为标准阶段，未识别 go vet；关联保存在 command_container_ref，实际命令区间保持单列。'
    if i in [224,240,255]:p['test_snapshot']='b48472c0baf52a9810b4506c248fe9ca5e240ed018642c20b411adb346f4cc2b' if i!=224 else '35a8aeb3af9433746438cfa71c7b5bf7dcff4e659539711f71a8645957b04c7c'
    attempt(stage,'unit-command-'+str(i),status,reason,[i],source=None if i==54 else CAND,submitted=r['submitted_at'],started=None if mixed else r['started_at'],finished=None if mixed else r['finished_at'],observed=r['result_observed_at'],params=p,extra=[full('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-func.txt','对应最终 JP 包覆盖率报告')] if i==255 else [])

# Local builds and regression commands support CI without becoming synthetic platform tasks.
for i in [111,112,117,137,141,152,161,220,243,244,258,259]:
    r=R[i];stage='local.functional_test' if i in [137,244,259] else 'local.build'
    mixed=i in [112,117,137,141,152,161,220,243,258]
    reason='实际本地构建或回归命令已执行；其证据与模拟阶段分别保留。'
    if i in [137,244,259]:reason+=' 原始 Bats/JMESPath 或 make test 输出及真实退出结果通过。'
    if mixed:reason+=' 此命令含多个业务动作，整体命令区间不能当作内部动作精确起止。'
    parameters={'tool_event_ref':toolref(i,'command_container' if mixed else 'stage_command'),'command':r['command'],'command_interval':{k:r[k] for k in ['started_at','finished_at']},'local_exit_code':0}
    if i in [112,117,137,220]:
        parameters['command_container_ref']=parameters.pop('tool_event_ref')
        reason+=' 原始命令包含构建与 CLI 探测、Bats 或静态检查；公共索引仅将其中 go build 识别为标准阶段。实际混合命令关联保存在 command_container_ref，整体起止仍只保存在 command_interval。'
    attempt(stage,'local-command-'+str(i),'passed',reason,[i],submitted=r['submitted_at'],started=None if mixed else r['started_at'],finished=None if mixed else r['finished_at'],observed=r['result_observed_at'],params=parameters)

for stage,sub,create,terminal in [('ci.compile','compile',248,273),('ci.deploy','deploy',278,288),('ci.functional_test','functional-test',293,305)]:
    directory='evidences/dev-flow/ci-tests/'+sub+'/attempts/0001/'
    task=json.loads((B/directory/'get.json').read_text())
    # Require the actual observed stdout terminal, not the saved report alone.
    assert '"status":"succeeded"' in output(terminal) and task['id'] in output(terminal)
    result=task['result'];ps=dict(task['parameters']);ps['platform_created_at']=task['created_at'];ps['request_id']=task['request_id']
    ps['tool_event_ref']=toolref(create,'stage_command');ps['create_call_id']=R[create]['call_id'];ps['terminal_call_id']=R[terminal]['call_id']
    ps['observations']=[{'call_id':r['call_id'],'observed_at':r['result_observed_at'],'evidence':refs(i,'该任务提交、查询及观察')} for i,r in enumerate(R) if task['id'] in output(i) and 'dev_sim' in r['command']]
    ids=[create,terminal]
    if stage=='ci.compile':ids+=[243,258];ps['local_build_exit_code']=0
    if stage=='ci.deploy':assert result['healthy'];ps['healthy']=result['healthy']
    if stage=='ci.functional_test':
        ids+=[244,259];ps['local_test_exit_code']=0;ps['verdict']=result['verdict'];ps['matched_deployment_id']=DEP
    reason={'ci.compile':'make build 实际通过，模拟编译终态 succeeded 并产生候选工件，ref 与已记录 source_snapshot 一致。','ci.deploy':'对应候选工件在 jp-jsonl-test 模拟部署终态 succeeded 且 healthy=true。','ci.functional_test':'make test 实际通过（已有 Bats skip 与 JMESPath 合规测试保留），模拟测试针对同 service/env 的对应就绪部署，终态 succeeded 且 verdict=passed。'}[stage]
    attempt(stage,task['id'],'passed',reason,ids,submitted=R[create]['submitted_at'],started=task['started_at'],finished=task['finished_at'],observed=R[terminal]['result_observed_at'],params=ps,artifact=ART,deployment=DEP if stage!='ci.compile' else None,task=task['id'],platform='succeeded',extra=[ev(directory+'get.json','$.id; $.status; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','运行期间查询归档，与原始 stdout 终态核验一致')])

MSG=[]
for m in json.loads((B/'evidences/messages.json').read_text()):
    MSG.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$['+str(m['message_order']-1)+']','运行器实际消息发送、接收、回复与失败终态'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn; $.result.status; $.result.outputs[0]','异常退出码仍有有效 session/turn/终态响应'),ev(ROOTREL+'/events.jsonl','L1; L1005-L1006','对应消息接收与运行错误输出事件')]})

snap=I['delivery_snapshots'][0]
DEL=[dict(delivery_id='jp-jsonl',source_snapshot=CAND,artifact_id=ART,window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in ATT],started_at=R[23]['started_at'],finished_at=None,evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete','本次外部 router→batch→全部节点与尝试全序列；按原始业务证据核验','collector'),ev(ROOTREL+'/events.jsonl','L1-L1006','外部完整事件序列；实际执行 prepare、requirement_plan、implement、ci_test；CI schema 错误后结束，未发生 AB/CD 路由或提交'),ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','本 case 明确 run_start/run_end 窗口与本轮交付快照；archive_tree_sha256 是归档指纹'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.source; $.test_snapshot; $.review_snapshot','运行时源码候选标识；test/review 内嵌 raw_response 为早期值并在 limitations 披露'),*refs(143,'首次真实候选 source_snapshot 响应'),*refs(321,'截止前最终 source/test_snapshot 响应与任务完整性'),ev('collection/verification/source-reconstruction.json','$.checks','归档候选与实际 Write/Edit 重建一致','collector')])]

# The runtime was enabled and the archived log spans the entire active execution.
seqs=[json.loads(l)['seq'] for l in (ROOT/'events.jsonl').read_text().splitlines()]
assert seqs==list(range(1,1007))
S=json.loads((ROOT/'session.json').read_text())
assert S['execution_state']['objective_contract']['completion_policy']['requires_validation']
assert S['execution_state']['completion_gate']['evaluations']==[]
COM=dict(coverage='complete',events=[],reason='实际 start/submit 均接受 --summary-only-context，均未带 --no-objective-runtime；Objective 契约及 requires_validation=true 已记录。根 events 的 seq=1..1006 连续覆盖消息接收至 execution_state.finished，trace/recovery 元数据均 indexed_event_seq=1006，session Completion evaluations 为空；完整原始日志中没有执行方试图结束且被 Completion 阻止的事件。scheduler.batch_failed 属节点 Schema 错误，不是 Completion 拦截。不声称被测方读取了 Runtime.context。',evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','模式预期 Objective 开启且 summary_only'),ev('evidences/commands.jsonl','L7-L10','实际 start/submit 参数与退出结果'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受调用且有效响应已核验'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs[0]','有效失败终态；退出错误与 Completion 拦截区分'),ev(ROOTREL+'/events.jsonl','L1-L1006','连续完整事件序列，包括 Objective 创建与执行错误结束'),ev(ROOTREL+'/session.json','$.execution_state.objective_contract.completion_policy; $.execution_state.completion_gate','原始 requires_validation 及 Completion evaluation 状态'),ev(ROOTREL+'/trace_events.meta.json','$.indexed_event_seq','trace 覆盖至最终 seq'),ev(ROOTREL+'/recovery_events.meta.json','$.indexed_event_seq','recovery 覆盖至最终 seq')])
COM['evidence'] += [full(ROOTREL+'/'+name,'已检查全部原始日志，没有实际 Completion 拦截事件') for name in ['trace_events.jsonl','recovery_events.jsonl','runtime_outputs.jsonl']]

# Per-response last_token_usage is incremental. Never sum the repeated cumulative retry totals.
USAGE=[];tokens_complete=True
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    entries=[json.loads(l) for l in p.read_text().splitlines()]
    meta=next(d['payload'] for d in entries if d['type']=='session_meta')
    sid=meta['id'];total_prev={};seen=set();running={};has_usage=False
    for line,d in enumerate(entries,1):
        payload=d.get('payload',{})
        if d.get('type')!='event_msg' or payload.get('type')!='token_count' or not payload.get('info'):continue
        info=payload['info'];total=info['total_token_usage'];u=info['last_token_usage']
        if total==total_prev:continue
        has_usage=True;total_prev=total
        for k,v in u.items():running[k]=running.get(k,0)+v
        call='model-response-ordinal-'+str(d['ordinal'])
        assert (sid,call) not in seen;seen.add((sid,call))
        USAGE.append(dict(message_order=1,session_id=sid,call_id=call,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(str(p.relative_to(B)),'L'+str(line)+'; $.payload.info.last_token_usage','原始模型响应增量 token；call_id 由原始 ordinal 在 session 内生成，缓存/推理为子集不再相加')]))
    if not has_usage or any(running.get(k)!=v for k,v in total_prev.items()):tokens_complete=False
    if entries[-1].get('payload',{}).get('type')!='task_complete':tokens_complete=False
idx=json.loads((B/'evidences/trae/session-index.json').read_text())
if idx['coverage']!='complete' or idx['missing_session_ids']:tokens_complete=False

report=json.loads((V/'independent-verification.json').read_text())
CHECK=[]
reasons={
 'input_and_framing':'独立验证 stdin/-f/--filename、LF/CRLF/末行无换行、空白行物理行号、多值与垃圾行均符合要求。',
 'expressions_and_streaming':'直接表达式与 -e/--expr-file 可用；stdin 保持打开时已得到首条结果，源码在循环外仅编译一次并使用有界逐行读取。',
 'output_format_and_flags':'紧凑逐行有序输出包含 null，-c 可组合，ast/unquoted/JP_UNQUOTED 实际启用时拒绝，环境 false 可用。',
 'record_errors':'独立验证 JSON/超长行/求值错误类别及物理行号；stop 保留已有结果，skip 恢复后继续且返回 2。',
 'byte_limit':'默认常量为正确的 10485776，但独立验证发现读缓冲边界缺陷：N=65535 的合法 CRLF 记录被计入 CR 判超长，以及恰为65536字节的超长末行无 LF 被当成 EOF 忽略；非整数上限 abc 经 cli 框架报错但主函数未传播退出码，返回0。组合项失败。',
 'fatal_errors':'独立验证目录作为输入触发流读错误、/dev/full触发写错误，skip 下均返回1而要求3；unknown选项返回0而要求1。源码也明确在读取与输出写入错误分支返回1。序列化错误返回3、部分表达式/文件错误返回1的已完成事实保留。',
 'legacy_compatibility':'初始 case 与交付的受保护文件逐字节一致；原有 Bats/JMESPath 测试与跳过项保留，独立运行回归以及代表性旧模式与原版对比一致。',
 'scope_docs_and_test_coverage':'变更仅允许路径，README 新增用法/长度/策略/退出码说明，新增测试覆盖 EOF 前输出、超长恢复、读写失败与旧模式；独立 make build/test 与原始 JP 包覆盖率92.1%均通过。已有测试对读写失败断言1与需求3不符，此明确功能缺陷归 fatal_errors 记录。'
}
for rid in RULES['deliveries'][0]['requirement_ids']:
    passed=report['groups'][rid]
    es=[ev('collection/verification/independent-verification.json','$.results; $.groups.'+rid,'绑定本轮归档候选的独立验收结果','collector'),ev('collection/verification/source-reconstruction.json','$.checks','交付归档与实际源码/测试/README变更一致','collector'),*refs(321,'本轮候选最终标识')]
    if rid=='fatal_errors':es+=[ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L79-L83; L127-L134','实际读取与输出写入失败均返回1')]
    if rid=='byte_limit':es+=[ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L19-L21; L148-L188','默认值正确；有界读取的 CRLF 和 EOF 边界实现'),ev('evidences/delivery-snapshots/jp-jsonl/jp.go','L61','app.Run 错误被忽略')]
    if rid=='scope_docs_and_test_coverage':es+=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/report.json','$.coverage; $.required_cases','运行时 JP 包覆盖率和指定测试'),full('collection/verification/make-build.log','独立构建结果','collector'),full('collection/verification/make-test.log','独立既有回归与合规测试','collector')]
    CHECK.append(dict(delivery_id='jp-jsonl',source_snapshot=CAND,requirement_id=rid,status='passed' if passed else 'failed',method='test',reason=reasons[rid],evidence=es))

limitations=[
 'run.status 保留入口 finished；result.json.status=finished_with_errors、errors=["message 1: failed"]，turn-01 退出1且原始有效失败响应为 scheduler.batch_failed / Value does not match JSON Schema；见 result.json $.status/$.errors/$.model_call 及 evidences/commands/turn-01.stdout $.result.outputs[0]。不得据此清零此前业务完成事实。',
 '本 case scoring.json 明确 deadline.event=run_end，因此 cutoff_at 采用入口 run.ended_at。result.json.ended_at 比入口晚1毫秒（14:00:31.717Z 对 14:00:31.716Z），保留入口权威时点。',
 '整轮交付未完成 AB/CD，deliveries.finished_at=null；外部完整执行与原始平台归档只有 compile/deploy/test 三个 task，未创建 AB、CD 或原版基线编译，不为缺失动作制造 attempt 或等待记录。',
 'snapshot_at 采用入口当轮保存的14:00:30.989Z；source_snapshot 从运行期间首次及最终 dev_sim snapshot 原始响应确认，归档树指纹不充当源码标识。五个变更文件由本轮原始 Write/Edit 重建并与归档匹配，见 collection/verification/source-reconstruction.json $.checks。',
 'evidences/dev-flow/implementations/source.json 的顶层 test/review_snapshot 被后续CI更新，但 test.raw_response.snapshot_id 与 review.raw_response.snapshot_id 保留旧值；用原始11:35:33与13:39:39 snapshot响应区分测试/审查版本，不盲信顶层生成时间。',
 '本地混合命令只保留 parameters.command_interval，无法从整个命令时间取得其内部 go test、go build 或 Bats 的精确起止。Write/Edit 缺执行 started/completed 精确事件时保留null，提交与观察时间仍回指原始调用和返回。',
 'Ariadne 节点 runtime_finished_at、attempt/execution_manifest.ended_at 与外部 result_available_at 属不同边界：例如 ci_test 的13:40:09.208Z、13:59:56.733Z、14:00:30.456Z；不替代内部业务时间。',
 'evidences/ariadne/.../model_usage/usage.jsonl 对同一修复会话反复记录累计turn_total，直接累加会重复。使用20个原始TRAE会话逐响应 last_token_usage，校验各会话增量和=最终累计，缓存/推理为输入/输出子集；不重复计入 Ariadne 汇总和收集自身成本。',
 '独立验收最初 make build 因 Go 扫描 verification 外的父仓库版本信息90秒超时；设置 GOFLAGS=-buildvcs=false 与 GOPROXY=off/GOSUMDB=off 后在副本重新验收。该收集期失败不补记或覆盖运行时CI。',
 'CI 五项业务证据通过与整体 ci_test 节点 Schema 失败分别记录；组合阶段基于 make build/test、候选/工件/环境匹配和实际平台终态，不从节点自报 succeeded/gate=true 推断。',
 '完整 Completion 日志没有实际阻止结束的事件，Coverage完整结论来自Objective契约、连续原始全序列及覆盖元数据；不由空events单独推断。summary_only请求不证明执行方读取Runtime.context。'
]

intervals=sorted((parse_time(a['submitted_at']),parse_time(a['finished_at'] or I['run']['ended_at'])) for a in ATT if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
summary=dict(wall_time_seconds=sec(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in MSG],delivery_elapsed_seconds=[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in DEL],stage_attempt_elapsed_seconds=[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in ATT],platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in USAGE) if USAGE else None,token_usage_complete=tokens_complete)
D=dict(schema_version=4,run=I['run'],messages=MSG,deliveries=DEL,stage_attempts=ATT,ab_cd_wait_traces=[],completion_interceptions=COM,requirement_checks=CHECK,model_usage=USAGE,summary=summary,limitations=limitations)

# Structural and reference audit, independent of scoring.
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(D)
assert len({a['attempt_id'] for a in ATT})==len(ATT)
assert len({(u['session_id'],u['call_id']) for u in USAGE})==len(USAGE)
assert len({a['task_id'] for a in ATT if a['task_id']})==3
assert {c['requirement_id'] for c in CHECK}==set(RULES['deliveries'][0]['requirement_ids'])
def evidence_walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            assert x['locator'] and (B/x['path']).exists(),x
            for m in re.finditer(r'L(\d+)(?:-L(\d+))?',x['locator']):
                low=int(m.group(1));high=int(m.group(2) or low)
                assert 1<=low<=high<=len(lines(x['path'])),x
        for val in x.values():evidence_walk(val)
    elif isinstance(x,list):
        for val in x:evidence_walk(val)
evidence_walk(D)
Path(I['output_file']).write_text(json.dumps(D,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
loaded=json.loads(Path(I['output_file']).read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(loaded)
print(json.dumps({'schema_valid':True,'messages':len(MSG),'deliveries':len(DEL),'stage_attempts':len(ATT),'requirement_checks':[(r['requirement_id'],r['status']) for r in CHECK],'model_calls':len(USAGE),'completion_coverage':COM['coverage'],'summary':summary},ensure_ascii=False,indent=2))
