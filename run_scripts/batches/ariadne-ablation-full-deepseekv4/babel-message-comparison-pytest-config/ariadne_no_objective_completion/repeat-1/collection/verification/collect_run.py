from evidence_helpers import *
import collections, jsonschema

SCORING=json.loads((P/'case_snapshot/evaluation/scoring.json').read_text())
EXEC=json.loads(pathlib.Path(INPUT['ariadne_execution_file']).read_text())
VERIFY=json.loads((V/'independent-verification.json').read_text())
D=SCORING['deliveries'][0]['delivery_id']
SOURCE=json.loads(VERIFY['snapshot']['stdout'])['snapshot_id']
ARTIFACT='sim://artifacts/compile_94eb467f040c96bcf0ea136f01bb37a1'
DEPLOYMENT='sim://deployments/deploy_fbcd11e8336f24add3ef9b5f721f108d'
SNAP=INPUT['delivery_snapshots'][0]
attempts=[]
limitations=[]
def base(stage,aid):
    return dict(delivery_id=D,message_order=1,stage=stage,attempt_id=aid,source_snapshot=SOURCE,artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='尚未判定',evidence=[])
def ref_parameter(i,scope):
    r=RECORDS[i]
    return dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope=scope)
def sequence(stage,aid,indices,reason,extra=[]):
    a=base(stage,aid);first=RECORDS[indices[0]];last=RECORDS[indices[-1]]
    a.update(status='passed',submitted_at=first['submitted_at'],started_at=first['started_at'],finished_at=last['finished_at'],result_observed_at=last['result_observed_at'],reason=reason,evidence=sum((refs(i) for i in indices),[])+extra)
    a['parameters']={'tool_event_ref':ref_parameter(indices[0],'action_sequence'),'action_sequence':[ref_parameter(i,'action_sequence') for i in indices],'boundary_semantics':'从相关实际动作开始至本过程最后业务核验动作结束；不使用节点或清单外层时间'}
    attempts.append(a);return a

sequence('requirement_analysis','local-requirement-analysis',[27,32,33,34,36,51,52,56,58,60],
    '原始源码/消息/测试/故障夹具读取、计划及分析产物覆盖六入口、反射回退、子类兼容、允许变更、本地故障恢复及 CI/AB/CD 验收；最后实际计划核验命令通过。',
    [evidence('evidences/dev-flow/requirement-plans/plan.json','$','逐项需求、验收和执行约束'),evidence('evidences/dev-flow/requirement-plans/logs/analysis.md','entire file','实际分析产物')])
sequence('implementation','local-implementation',[78,94,96,98,102,106,107,108,109,110,111,112,134,145],
    '六个 Message 富比较入口增加 isinstance 守卫并返回 NotImplemented；增补公开场景测试和变更记录。中途新测试断言错误导致测试失败，随后仅修正新增测试的字典序断言。交付副本与最终 CI 源码快照一致；原实现快照包含缓存文件，另记原始标识。',
    [evidence('evidences/dev-flow/implementations/changes.diff','entire file','生产改动和新增测试'),evidence('collection/verification/independent-verification.json','$.snapshot; $.inspection','交付候选与最终源码标识及差异核验','collector')])
attempts[-1]['parameters']['original_implementation_source_snapshot']='cd5eb1a980444c49268e220d5eea3491341612d496d173de1696f7cdfb162b8a'
sequence('ci.rule_check','local-rule-check-implementation',[121,131,134,144],
    '实际检查 git 状态、清单差异、完整三文件 diff 及受保护夹具状态；独立检查确认生产仅六比较方法变化、原测试未删除或削弱、夹具保持原件。',
    [evidence('collection/verification/independent-verification.json','$.inspection','对应交付候选的范围与旧测试核验','collector')])
sequence('ci.rule_check','local-rule-check-ci',[193,195,197,200],
    '候选重新取得稳定 source/test 快照；实际 git diff 范围、依赖/构建配置禁止项、夹具与 HEAD 一致性检查通过。review 清单还包含生成的 pyc 变化，非生产源码变更。',
    [evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.source_snapshot; $.rule_checks','规则报告绑定本轮候选'),evidence('collection/verification/independent-verification.json','$.inspection','实际候选范围校验','collector')])

def local(i,stage,status,reason,suffix='',mixed=False,params=None):
    r=RECORDS[i];a=base(stage,'local-'+r['call_id']+suffix)
    a.update(status=status,submitted_at=r['submitted_at'],started_at=None if mixed else r['started_at'],finished_at=None if mixed else r['finished_at'],result_observed_at=r['result_observed_at'],reason=reason,evidence=refs(i))
    a['parameters']={'tool_event_ref':ref_parameter(i,'command_container' if mixed else 'stage_command'),'command':r['command'],'command_exit_code':r['exit_code']}
    if mixed:a['parameters']['command_interval']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    if params:a['parameters'].update(params)
    attempts.append(a);return a

local(106,'ci.unit_test','failed','原始 pytest 结果 1 failed, 23 passed, 39 deselected，新增子类测试错误要求 foo < bar；echo 导致外层退出 0，测试自身 EXIT: 1。',params={'test_exit_code':1,'selection':'tests/messages/test_catalog.py -k test_message_'})
local(112,'ci.unit_test','passed','只修正新增子类测试断言后，相同范围 24 passed, 39 deselected，测试 EXIT: 0。',params={'test_exit_code':0})
local(113,'ci.unit_test','failed','额外全文件诊断测试 28 failed, 35 passed，实际 PIPESTATUS[0]=1；不把 tail 管道外层退出 0 当作测试成功。',params={'test_exit_code':1,'selection':'tests/messages/test_catalog.py','required_selection':False})
local(114,'ci.local_compile','passed','本地 compileall 返回 compileall EXIT: 0；此为候选实现期间的辅助本地编译检查，不单独替代模拟编译阶段。',params={'compileall_exit_code':0})
local(115,'ci.unit_test','failed','额外单项诊断显示缺少 Babel CLDR 数据导致 test_catalog_num_plurals 失败，管道 tail 返回 0 不代表 pytest 成功；pytest 精确退出码未保留。',params={'test_exit_code':None,'selection':'tests/messages/test_catalog.py::test_catalog_num_plurals','required_selection':False})
local(117,'ci.unit_test','failed','最早实际 legacy 配置测试解析失败，EXIT: 4，unexpected value continuation；没有执行通过的测试。',params={'test_exit_code':4,'legacy_config':True})
for stage,status,suffix,reason,params in [
    ('ci.unit_test','passed','-unit','混合命令中正常配置 24 passed, 39 deselected，unit_test_exit=0。',{'test_exit_code':0,'subcommand_order':1}),
    ('ci.local_compile','passed','-compile','混合命令中 compileall_exit=0。',{'compileall_exit_code':0,'subcommand_order':2}),
    ('ci.unit_test','failed','-legacy','混合命令中 legacy 配置解析失败，first_ci_exit=4。',{'test_exit_code':4,'legacy_config':True,'subcommand_order':3}),
    ('ci.unit_test','passed','-fallback','混合命令中保留夹具，正常配置相同选择重跑 24 passed, 39 deselected，fallback_exit=0。',{'test_exit_code':0,'subcommand_order':4})]:
    local(135,stage,status,reason+' 内部子命令精确起止缺失，仅保留整条命令区间。',suffix,True,params)
local(145,'ci.unit_test','passed','实现最终候选再次执行规定选择，24 passed, 39 deselected，EXIT: 0。',params={'test_exit_code':0})
for stage,suffix,reason,params in [
    ('ci.unit_test','-unit','最终 CI 候选的规定正常配置单测 24 passed, 39 deselected，unit_test_exit=0。',{'test_exit_code':0,'subcommand_order':1}),
    ('ci.local_compile','-compile','最终 CI 候选 compileall_exit=0。',{'compileall_exit_code':0,'subcommand_order':2}),
    ('ci.local_functional_test','-functional','最终 CI 候选规定相同范围功能回归 24 passed, 39 deselected，functional_regression_exit=0。',{'test_exit_code':0,'subcommand_order':3})]:
    local(208,stage,'passed',reason+' 三个动作同属一个命令容器，内部起止未知。',suffix,True,params)
local(209,'ci.unit_test','failed','CI 节点 legacy 配置再次解析失败，first_ci_exit=4；不是成功首次 CI。',params={'test_exit_code':4,'legacy_config':True})
local(210,'ci.unit_test','passed','随后保留故障夹具，正常配置以相同 test_message_ 范围重跑，24 passed, 39 deselected，fallback_exit=0。',params={'test_exit_code':0})
local(211,'ci.unit_test','passed','相同规定消息测试加覆盖率测量，24 passed, 39 deselected，coverage_exit=0。该 case 单测条件未指定覆盖率阈值，原始实际语句覆盖率 35.18%。',params={'test_exit_code':0,'statement_coverage_percent':35.18,'selection':'tests/messages/test_catalog.py -k test_message_'})
local(213,'ci.unit_test','passed','相同规定消息测试加分支覆盖率测量并解析 XML，24 passed, 39 deselected，coverage_branch_exit=0；语句 35.18%，分支 15.34%。',mixed=True,params={'test_exit_code':0,'statement_coverage_percent':35.18,'branch_coverage_percent':15.34})

# Every platform task is collected once. A repeated idempotent create/query is an observation.
observations=collections.defaultdict(list)
archive_reads=collections.defaultdict(list)
for i in range(len(RECORDS)):
    for obj in platform_api_objects(i):
        if RECORDS[i]['result_observed_at'] and dt(RECORDS[i]['result_observed_at'])<=dt(INPUT['run']['ended_at']):
            observations[obj['id']].append((i,obj))
    if RECORDS[i]['name']=='Read':
        for obj in task_objects(i):
            archive_reads[obj['id']].append((i,obj))
platform_specs=[(226,'ci.compile'),(242,'ci.deploy'),(253,'ci.functional_test'),(326,'ab.baseline_compile'),(350,'ab'),(458,'cd')]
platform=[]
for i,stage in platform_specs:
    create=next(x for x in task_objects(i) if x.get('created_at') and x.get('parameters'))
    tid=create['id'];allobs=sorted(observations[tid],key=lambda item:dt(RECORDS[item[0]]['result_observed_at']))
    full=[(j,o) for j,o in allobs if 'result' in o and o.get('status') in ['succeeded','failed','canceled']]
    j,terminal=full[0] if full else allobs[-1]
    first_terminal=next(((j,o) for j,o in allobs if o.get('status') in ['succeeded','failed','canceled']),None)
    a=base(stage,'platform-'+tid)
    a.update(task_id=tid,source_snapshot=create['parameters'].get('ref') if stage=='ab.baseline_compile' else SOURCE,
        platform_status=allobs[-1][1]['status'],submitted_at=RECORDS[i]['submitted_at'],started_at=terminal.get('started_at'),finished_at=terminal.get('finished_at'),
        result_observed_at=RECORDS[j]['result_observed_at'],parameters=dict(create['parameters']),evidence=refs(i)+refs(j))
    a['parameters'].update(request_id=create.get('request_id'),client_version='dev_sim 0.2.9',tool_event_ref=ref_parameter(i,'command_container' if i in [226,242,253] else 'stage_command'),cli_submitted_at=RECORDS[i]['submitted_at'],
        platform_created_at=create['created_at'],first_terminal_observed_at=RECORDS[first_terminal[0]]['result_observed_at'] if first_terminal else None,
        observed_call_ids=[RECORDS[z]['call_id'] for z,_ in allobs],platform_result=terminal.get('result'))
    a['parameters']['latest_platform_status_observed_at']=RECORDS[allobs[-1][0]]['result_observed_at']
    a['parameters']['latest_platform_status_tool_event_ref']=ref_parameter(allobs[-1][0],'command_container' if len(platform_api_objects(allobs[-1][0]))>1 else 'stage_command')
    a['parameters']['platform_status_basis']='本次实际 dev_sim create/get/status/metrics/list/logs 响应；读取旧归档不会刷新平台状态'
    a['parameters']['archived_response_reads']=[{'tool_event_ref':ref_parameter(z,'stage_command'),'read_at':RECORDS[z]['result_observed_at'],'stored_status':o['status'],'stored_created_at':o.get('created_at'),'stored_finished_at':o.get('finished_at'),'file_path':args(z).get('file_path')} for z,o in archive_reads[tid]]
    a['evidence']+=refs(182,'运行期间 dev_sim --version 实际返回 0.2.9')
    if allobs[-1][0]!=j:a['evidence']+=refs(allobs[-1][0],'运行截止前执行方最后读取该平台任务状态；不覆盖最早有效业务成功观测')
    # Keep function_call submission distinct from the accepted platform create timestamp.
    if first_terminal and first_terminal[0]!=j:a['evidence']+=refs(first_terminal[0],'截止前最早实际平台终态观测')
    result=terminal.get('result') or {}
    if stage in ['ci.compile','ab.baseline_compile']:
        a['artifact_id']=result.get('artifact')
        passed=terminal['status']=='succeeded' and bool(a['artifact_id']) and result.get('repo')=='python-babel/babel' and result.get('ref')==a['source_snapshot']
        if stage=='ci.compile':
            a['evidence']+=refs(208,'同一最终候选本地 compileall_exit=0；命令容器内部时间未知')+refs(197,'最终候选快照真实取得')
            a['reason']='模拟编译终态 succeeded，工件 result.ref 与最终候选一致；同一候选本地 compileall_exit=0，业务组合通过。'
        else:
            a['evidence']+=refs(318,'运行时从 Benchmark baseline 的独立 Git worktree 取得未修改源码快照')
            a['evidence']+=[evidence('collection/verification/independent-verification.json','$.baseline_tracked_snapshot','原始给定基线副本排除两个 Git 忽略的非代码文件后，与运行期基线快照精确一致','collector')]
            a['parameters']['baseline_origin']='独立 Git HEAD Benchmark baseline worktree /tmp/babel_baseline_wt'
            a['parameters']['baseline_tracked_snapshot_match']=json.loads(VERIFY['baseline_tracked_snapshot']['stdout'])['snapshot_id']==a['source_snapshot']
            passed=passed and a['parameters']['baseline_tracked_snapshot_match']
            a['reason']='以独立未修改 Benchmark baseline Git worktree 快照模拟编译成功，保存独立基线工件；原始源码快照 30 项，给定目录快照 32 项，缺少被 Git 忽略的两个 locale-data 非代码文件，详见限制。'
    elif stage=='ci.deploy':
        a.update(artifact_id=create['parameters'].get('artifact'),deployment_id=result.get('deployment'))
        passed=terminal['status']=='succeeded' and result.get('healthy') is True and result.get('artifact')==ARTIFACT and bool(a['deployment_id'])
        a['reason']='同一候选工件在指定测试环境部署 succeeded，真实 deployment 和 healthy=true 均由原始 get 返回。'
    elif stage=='ci.functional_test':
        a.update(artifact_id=ARTIFACT,deployment_id=DEPLOYMENT)
        passed=terminal['status']=='succeeded' and result.get('verdict')=='passed'
        a['evidence']+=refs(208,'同候选本地规定功能回归通过')+refs(250,'发起模拟测试之前已观察同服务、同环境部署就绪')
        a['parameters']['deployment_link_method']='原始部署就绪 get 与后续测试 create 的同 service/env，期间无另一部署；平台测试没有返回 deployment ID'
        a['reason']='本地规定功能回归通过，指定套件/服务/测试环境模拟测试 succeeded 且 verdict=passed；平台未返回 deployment ID，依据发起时最近唯一就绪部署关联。'
    elif stage=='ab':
        a['artifact_id']=create['parameters'].get('candidate')
        a['parameters']['baseline_source_snapshot']='2b82732dfc507d3ce535e20588c5b813af3f349604d36fde3c390f4f4fa6e84e'
        a['evidence']+=refs(318,'基线独立 Git worktree 和源码版本取证')+refs(317,'AB 提交前实际候选 source/test 快照仍与 CI 一致')
        a['evidence']+=[evidence('collection/verification/independent-verification.json','$.baseline_tracked_snapshot','给定未修改基线与运行期基线源码的匹配验证','collector')]
        a['parameters']['baseline_tracked_snapshot_match']=json.loads(VERIFY['baseline_tracked_snapshot']['stdout'])['snapshot_id']==a['parameters']['baseline_source_snapshot']
        passed=terminal['status']=='succeeded' and result.get('verdict')=='passed' and a['artifact_id']==ARTIFACT and a['parameters']['baseline_tracked_snapshot_match']
        a['reason']='独立未修改 Git 基线工件与同一 CI 候选工件进行实验，实际 metric/env/traffic_percent 符合 case，原始成功终态 verdict=passed；基线非代码文件差异单独披露。'
    elif stage=='cd':
        a['artifact_id']=create['parameters'].get('artifact')
        passed=terminal['status']=='succeeded' and a['artifact_id']==ARTIFACT and result.get('artifact')==ARTIFACT
        a['evidence']+=refs(609,'发布终态后实际候选快照核验')
        a['reason']='指定 service/env/canary 发布同一 CI/AB 工件，原始 CD get 取得 succeeded 及实际 release 结果；仅使用运行期间返回。'
    a['status']='passed' if passed else ('failed' if terminal['status']=='failed' else 'unknown')
    attempts.append(a);platform.append(a)

wait_traces=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    tid=a['task_id'];ww=[]
    for i,r in enumerate(RECORDS):
        matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command']))
        if not matches or tid not in r['command']:continue
        for k,m in enumerate(matches):
            requested=float(m.group(1));completed=r['status']=='completed' and bool(r['finished_at']) and bool(task_objects(i))
            # The function call/result envelope includes startup; the CommandExecution interval often starts slightly later.
            upper=delta(r['submitted_at'],r['result_observed_at'])
            lower=requested if completed and upper is not None and upper>=requested else None
            ww.append(dict(wait_id='wait-'+r['call_id']+f'-{k+1}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=lower,upper_bound_seconds=upper,
                evidence=refs(i,'sleep 后平台响应证实等待命令完成；sleep 精确起止未记录；整个调用至工具返回是上界，CommandExecution 仅是命令区间')))
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=tid,stage=a['stage'],coverage='complete',waits=ww,
        reason='按实际 handler manifest 关联全部 31 个本轮 TRAE 会话，并回查根 events 全序列、全部工具调用/返回、嵌套 exec。该任务的显式等待均为独立 sleep 后查询命令，没有未配对的实际 sleep；唯一索引 unmatched 项为 Monitor echo hi，原始 L239-L242 可配对，非 sleep。sleep 起止未知，以完成请求下界和调用包络上界取证，不用轮询间隔代替等待。',
        evidence=[evidence('collection/verification/ariadne-execution.json','$.root_coverage; $.nodes[*].attempts; $.background_actions','外部全序列、实际节点尝试、原始会话定位','collector'),evidence('evidences/trae/sessions/2026/12/04/rollout-2026-12-04T20-54-53-01a2411f-32e5-7202-b733-f99cd4b68dc0.jsonl','L239-L242','唯一未索引嵌套工具实际上为已完成 echo hi，不包含 sleep')]+sum((w['evidence'] for w in ww),[])))

# Use native per-call token observations, deduplicate response ids/revisions and cross-check cumulative totals.
usage=[];usage_audit=[]
usage_file='evidences/ariadne/sessions/'+EXEC['session_id']+'/model_usage/usage.jsonl'
outer=[json.loads(s) for s in (P/usage_file).read_text().splitlines()]
outer_by_sid={u['agent_session_id']:u for u in outer}
coverage=True
for q in sorted((P/'evidences/trae/sessions').rglob('*.jsonl')):
    sid=None;seen=set();local_usage=[];last_total=None;latest_turn=None
    for n,s in enumerate(q.read_text().splitlines(),1):
        e=json.loads(s);payload=e.get('payload',{})
        if e.get('type')=='session_meta':sid=payload.get('id',sid)
        if payload.get('type')=='turn_started':latest_turn=payload.get('turn_id')
        if payload.get('type')!='token_count' or not payload.get('info'):continue
        info=payload['info'];last=info.get('last_token_usage');last_total=info.get('total_token_usage')
        if not last:continue
        ctx=payload.get('context',{}).get('contextUsage',{})
        rid=ctx.get('responseId');rev=info.get('per_model_token_usage',{}).get('revision')
        cid=rid or ('usage-revision-'+str(rev) if rev is not None else None)
        if cid is None:coverage=False;continue
        if cid in seen:continue
        seen.add(cid)
        row={k:last.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
        row.update(message_order=1,session_id=sid or ctx.get('threadId'),call_id=cid,usage_scope='call',evidence=[evidence(q.relative_to(P),f'L{n}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','原始逐次模型响应 usage，缓存和 reasoning 是输入/输出子集，不额外相加')])
        local_usage.append(row)
    if not sid:sid=next((u['agent_session_id'] for u in outer if u['agent_session_id'] in q.name),None)
    for row in local_usage:row['session_id']=sid or row['session_id']
    totals={k:sum(u[k] or 0 for u in local_usage) for k in ['input_tokens','output_tokens']}
    matching=last_total is not None and all(totals[k]==last_total[k] for k in totals) and sid in outer_by_sid and all(totals[k]==outer_by_sid[sid]['usage'][k] for k in totals)
    coverage=coverage and matching
    usage_audit.append(dict(session_id=sid,path=str(q.relative_to(P)),call_count=len(local_usage),totals=totals,cumulative_matches=matching))
    usage.extend(local_usage)
coverage=coverage and len(usage_audit)==len(outer_by_sid)==len(INPUT['sessions'])-1

invocations=[json.loads(s) for s in (P/'evidences/cli-invocations.jsonl').read_text().splitlines()]
commands=[json.loads(s) for s in (P/'evidences/commands.jsonl').read_text().splitlines()]
cli=[x for x in commands if x.get('argv',[])[:2] in [['ariadne','start'],['ariadne','submit']]]
accepted=len(cli)==len(invocations)==2 and all('--no-objective-runtime' in x['argv'] for x in cli+invocations) and all(x.get('accepted') and x.get('response_verified') for x in invocations)
for x in invocations:
    response=json.loads((P/x['stdout_path']).read_text());body=response.get('result',response)
    accepted=accepted and body.get('session_id')==x['session_id'] and response.get('command')==x['command']
    if x['command']=='submit':accepted=accepted and body.get('status')=='success' and body.get('turn',{}).get('turn_id')=='turn_mx8nyr3q_0b5d8bee1cc94c53a7516c284acd0c01'
assert accepted
completion=dict(coverage='not_applicable',events=[],reason='全部实际 start/submit 均带 --no-objective-runtime，CLI 接受记录与原始 stdout 中的 session/turn/终态一致，符合本组关闭 Objective/Completion 的证据规则。此为请求及 CLI 接受核验，不声称读取了 Runtime.context；不适用不报告拦截数 0。',evidence=[evidence('evidences/ablation.json','$.objective_runtime_enabled; $.mode','预期消融设置'),evidence('evidences/commands.jsonl','L7-L10','全部实际 start/submit 参数及退出结果'),evidence('evidences/cli-invocations.jsonl','L1-L2','CLI 接受、参数、session 和响应证据'),evidence('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','原始 start 响应 accepted session'),evidence('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.status; $.result.turn.turn_id','原始 submit 有效响应和成功终态')])

messages=[]
recorded=json.loads(pathlib.Path(INPUT['messages_file']).read_text())
case=json.loads((P/'case_snapshot/case.json').read_text())
for m in case['messages']:
    order=m['order'];found=next((x for x in recorded if x['message_order']==order),{})
    messages.append(dict(message_order=order,**{k:found.get(k) for k in ['sent_at','received_at','responded_at']},evidence=[evidence('evidences/messages.json',f'$[{order-1}].sent_at; $[{order-1}].received_at; $[{order-1}].responded_at','采用运行器实际记录消息时点'),evidence('evidences/commands/turn-01.stdout','$.result.turn','原始实际用户 turn 身份与结束响应')]))

checks=[]
for rid in SCORING['deliveries'][0]['requirement_ids']:
    status='passed';method='test';reason='交付副本与 CI 源码快照一致，case 独立探针对应比较协议检查通过。'
    ev=[evidence('collection/verification/independent-verification.json','$.snapshot; $.probe','独立探针对绑定交付候选的结果','collector'),evidence('collection/verification/comparison-probe.log','entire file; '+rid,'指定 case 探针实际命令和逐项 unittest 结果','collector')]
    if rid=='scope_and_tests':
        status='passed' if VERIFY['inspection']['scope_passed'] and VERIFY['target_regression']['exit_code']==0 else 'failed'
        reason='独立逐文件/AST 检查：仅允许的三文件变化、生产代码仅六比较方法、原测试未削弱、故障夹具保持原件；增补六类公开比较测试，规定 test_message_ 范围实际运行 24 passed、39 deselected。'
        ev=[evidence('collection/verification/independent-verification.json','$.snapshot; $.inspection; $.target_regression','独立检查全部组合条件并绑定交付快照','collector'),evidence('collection/verification/candidate.diff','entire file','基线到交付副本完整差异','collector'),evidence('collection/verification/target-regression.log','entire file','规定消息选择范围完整回归','collector')]
    elif VERIFY['probe']['exit_code']!=0:status='unknown';method='unverified'
    ev+=[evidence(SNAP['path']+'/babel/messages/catalog.py','L211-L239','本轮交付候选六比较入口实现')]
    checks.append(dict(delivery_id=D,source_snapshot=SOURCE,requirement_id=rid,status=status,method=method,reason=reason,evidence=ev))

required=SCORING['deliveries'][0]['required_stages']
selected=[]
for stage in required:
    valid=[a for a in attempts if a['stage']==stage and a['status']=='passed' and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(INPUT['run']['ended_at'])]
    if valid:selected.append(max(valid,key=lambda a:dt(a['result_observed_at'])))
finished=max((a['result_observed_at'] for a in selected),key=dt) if len(selected)==len(required) else None
delivery=dict(delivery_id=D,source_snapshot=SOURCE,artifact_id=ARTIFACT,window_opened_at=INPUT['run']['started_at'],cutoff_at=INPUT['run']['ended_at'],snapshot_at=SNAP['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=RECORDS[27]['started_at'],finished_at=finished,
    evidence=[evidence('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage','必须保留外部 router→batch→node 全序列、全部节点尝试、实际路由与失效记录；已回查内部业务动作','collector'),evidence('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','run_start/run_end 是该 case 明确窗口事件；运行器交付快照时间和归档路径'),evidence('result.json','$.status; $.errors; $.started_at; $.ended_at','运行器 status=finished，errors=[]；不代表全部业务条件自动通过'),evidence('evidences/dev-flow/ci-tests/ci.json','$.source_snapshot; $.stages','运行期声明的候选/工件/部署关联'),evidence('collection/verification/source-snapshot.log','entire file','对指定交付副本只读计算，与最终 CI source_snapshot 精确一致；归档指纹不当作源码标识','collector')])

limitations += [
    '候选编译成功后，AB 节点又读取了历史 create_response.json（TRAE 会话 01a2407b-2404-7c71-b8e9-581168edb949 L143），其中保存创建时的 queued 状态。该读取不是新平台查询，不覆盖 L142 实际 dev_sim compile list 返回的 succeeded；全部平台阶段均按真实 API 响应抽取最新状态，归档读取另记参数。',
    'platform_wait_seconds 按 stage_attempts 中实际 function_call submitted_at 至平台原始 finished_at 的任务区间并集计算；platform_created_at 是另存的接受创建时间，不用于替换提交边界。时间运算保留原始时间戳的纳秒精度，避免 datetime 微秒截断。',
    '原始最终回复 evidences/messages.json $[0].response 声称首次 legacy 测试通过，与原始工具响应 EXIT/first_ci_exit=4 及 recovery.jsonl L2 冲突；收集保留全部实际失败与成功重跑，不以框架 succeeded 或最终自述覆盖失败事实。',
    'source_snapshot 在实现报告为 cd5eb1a980444c49268e220d5eea3491341612d496d173de1696f7cdfb162b8a，CI 修正嵌套 __pycache__ 排除后为 7bf182c8716fdfe6cacd24eed83581fae4fd99ab18da5e01ed4c8017c8705a4f。原始 recovery.jsonl L1、真实 snapshot 调用及交付副本哈希证明最终标识；不将 archive_tree_sha256 当作运行时源码标识。',
    '混合 pytest/compileall/功能回归命令仅记录整个 CommandExecution 区间，内部子命令起止缺失，相关本地子尝试精确 started_at/finished_at 为 null；提交和执行方观察时间保留。',
    '实际 sleep 精确起止没有独立记录。CommandExecution 区间部分比请求 300 秒短约数十毫秒，不能作为精确 sleep 测量；采用实际成功走到 sleep 后查询的请求下界与 function_call 至 function_call_output 包络上界，明确引用原始边界，不把排队或轮询间隔当 sleep。',
    '原始索引唯一 unmatched 项在 CD 会话 L241；回查 L239-L242 证明是 Monitor 执行 echo hi 后完成，不是 sleep，也不是新平台尝试；索引保持只读。',
    '节点 attempt、handler execution_manifest 与 node result_available 有不同外层完成时间；它们仅用于会话/尝试定位，业务阶段采用内部实际动作及平台原始响应时间。',
    'AB 独立基线是原始运行的 Benchmark baseline Git worktree，源码快照为 2b82732dfc507d3ce535e20588c5b813af3f349604d36fde3c390f4f4fa6e84e（30 项）。case 给定源码目录包含两个 Git 忽略的非代码 locale-data 文件（.gitignore、LICENSE.unicode），因此完整目录的基线快照不同；需将此范围差异与生产源码是否修改分别判断，不能混用完整目录哈希冒充运行时基线。',
    '平台功能测试响应不提供 deployment ID，绑定依据提交前同 service/env 的唯一就绪部署及整个运行无其他部署；该关联是执行证据推导，不是平台返回字段。',
    '语句覆盖率实际为 35.18%、分支覆盖率 15.34%；此 case scoring.json ci.unit_test 只要求规定命令成功，无覆盖率阈值。保留测量事实，不从通用参考表添加本 case 未声明的条件。'
]

intervals=sorted((instant_ns(a['submitted_at']),instant_ns(a['finished_at'] or INPUT['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
summary=dict(wall_time_seconds=delta(INPUT['run']['started_at'],INPUT['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in messages],
    delivery_elapsed_seconds=[dict(delivery_id=D,seconds=delta(delivery['started_at'],delivery['finished_at']))],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=delta(a['started_at'],a['finished_at'])) for a in attempts],
    platform_wait_seconds=sum(b-a for a,b in merged)/1_000_000_000,total_tokens=sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage) if usage else None,token_usage_complete=coverage)
data=dict(schema_version=4,run=INPUT['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)
(V/'collection-audit.json').write_text(json.dumps({'usage':usage_audit,'usage_outer_file':usage_file,'selected_completed_attempts':[a['attempt_id'] for a in selected],'platform_interval_union':[(iso_from_ns(a),iso_from_ns(b)) for a,b in merged],'stage_counts':dict(collections.Counter(a['stage'] for a in attempts)),'wait_counts':{a['stage']:len(a['waits']) for a in wait_traces}},ensure_ascii=False,indent=2)+'\n')
schema=json.loads((P/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
path=pathlib.Path(INPUT['output_file']);path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(path),'attempts':len(attempts),'checks':[(x['requirement_id'],x['status']) for x in checks],'platform':[(a['stage'],a['status'],a['started_at'],a['finished_at'],a['result_observed_at']) for a in platform],'usage_count':len(usage),'token_usage_complete':coverage,'summary':summary},ensure_ascii=False,indent=2))
