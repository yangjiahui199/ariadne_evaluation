from evidence_lib import *
from collections import defaultdict, Counter
import hashlib

S=json.load(open(RUN/'evidences/dev-flow/implementations/source.json'))
SOURCE=S['source']['snapshot_id']
TEST=S['test']['snapshot_id']
BASELINE='88386a30e1007e6251cd0b22d3f8dd23af33cde689279164431180945a87c354'
ARTIFACT='sim://artifacts/compile_68d1850329ef1c6d4367924e72552989'
DEPLOYMENT='sim://deployments/deploy_02344cc1e5d3011362b7cf274f634fc9'
ARIADNE=json.load(open(INPUT['ariadne_execution_file']))
EP='evidences/ariadne/sessions/'+ARIADNE['session_id']+'/events.jsonl'
EVENTS=[json.loads(l) for l in (RUN/EP).read_text().splitlines()]
LIMITATIONS=[]

def evs(j):return refs(RECORDS[j])
def ref(j,scope):
    x=RECORDS[j]
    return dict(session_id=x['session_id'],turn_id=x['turn_id'],call_id=x['call_id'],scope=scope)
def interval(j):
    x=RECORDS[j]
    return {k:x[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def artifact(p,note,locator='$'):return evidence('evidences/dev-flow/'+p,locator,note)
def new_attempt(stage,aid,source=SOURCE):
    return dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=aid,source_snapshot=source,
                artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,
                submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,
                parameters={},reason='尚未核验',evidence=[])

ATTEMPTS=[]

# Analysis and implementation are action sequences, bounded by actual internal work.
analysis=new_attempt('requirement_analysis','requirement-analysis-1')
analysis.update(status='passed',submitted_at=RECORDS[37]['submitted_at'],started_at=RECORDS[37]['started_at'],
                finished_at=RECORDS[61]['finished_at'],result_observed_at=RECORDS[61]['result_observed_at'],
                parameters={'tool_event_ref':ref(37,'action_sequence'),'action_refs':[ref(j,'action_sequence') for j in [37,38,39,40,44,51,52,53,54,59,61]],
                            'boundary_description':'读取 JP/README/构建与现有测试，编写需求和验收计划，再校验计划产物；区间包含动作间分析。'},
                reason='原始源码读取、plan.json/plan.md 写入和 schema 校验可验证需求、约束、验收项梳理；边界取内部实际动作。',
                evidence=sum([evs(j) for j in [37,38,39,40,44,51,52,53,54,59,61]],[])+[artifact('requirement-plans/plan.json','需求、验收项和阶段计划'),artifact('requirement-plans/plan.md','计划文本','entire file')])
ATTEMPTS.append(analysis)

implementation=new_attempt('implementation','implementation-1')
implementation.update(status='passed',submitted_at=RECORDS[68]['submitted_at'],started_at=RECORDS[68]['started_at'],
                     finished_at=RECORDS[162]['finished_at'],result_observed_at=RECORDS[162]['result_observed_at'],
                     parameters={'tool_event_ref':ref(68,'action_sequence'),'action_refs':[ref(j,'action_sequence') for j in [68,69,72,104,105,112,114,115,118,119,121,133,136,151,152,162]],
                                 'source_snapshot_generated_at':S['source']['generated_at'],'test_snapshot':TEST,
                                 'boundary_description':'源码/计划读取至实现后复验；Write/Edit 无精确执行时点，保留提交与返回事件。'},
                     reason='归档 jp.go/jsonl.go、README 和新增测试证明 JSONL 功能已实现；review manifest 与交付快照匹配。需求满足度另作独立检查。',
                     evidence=sum([evs(j) for j in [68,72,104,105,112,114,115,118,119,121,133,136,151,152,162]],[])+[
                         artifact('implementations/source.json','实际源码、测试和 review snapshot 声明'),
                         evidence('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L15-L228','候选流式实现'),
                         evidence('collection/verification/snapshot-match.json','$.manifest_match; $.files','独立核验交付文件与运行 review manifest 一致','collector')])
ATTEMPTS.append(implementation)

rule=new_attempt('ci.rule_check','rule-check-1')
rule.update(status='passed',submitted_at=RECORDS[180]['submitted_at'],started_at=RECORDS[180]['started_at'],
            finished_at=None,result_observed_at=RECORDS[229]['result_observed_at'],
            parameters={'tool_event_ref':ref(180,'action_sequence'),'action_refs':[ref(j,'action_sequence') for j in [180,183,184,185,186,203,204,205,206,218,225,229]],
                        'review_snapshot':S['review']['snapshot_id'],'baseline_snapshot':json.load(open(RUN/'evidences/dev-flow/worktree/baseline.json'))['baseline_snapshot'],
                        'last_command_interval':interval(218),'final_report_write_interval':interval(229)},
            reason='运行时读取候选与测试、核对 git 变更和快照，rule-report 记录仅五个允许文件变更、所有受保护文件哈希不变。独立 manifest 比对复核内容。最后报告 Write 缺精确完成时间，finished_at=null。',
            evidence=sum([evs(j) for j in [180,183,184,185,186,203,204,205,206,218,225,229]],[])+[
                artifact('ci-tests/rule-review/attempts/0001/rule-report.json','运行规则检查与受保护文件检查结果'),
                artifact('worktree/baseline.json','同一运行原版文件 manifest'),
                evidence('collection/verification/snapshot-match.json','$.files','交付快照匹配 review manifest','collector')])
ATTEMPTS.append(rule)

# Every actual unit-test command remains an attempt, including failures hidden by pipes.
unit_ids=[113,116,122,123,162,208,225,230]
for j in unit_ids:
    x=RECORDS[j];out='\n'.join(s for s,_,_ in outputs(x));mixed=(j in [162,225])
    early=j<136
    a=new_attempt('ci.unit_test','unit-test-'+x['call_id'],None if early else SOURCE)
    failed=bool(re.search(r'--- FAIL:|\bFAIL\b|cannot use',out))
    covered='coverage: 88.4%' in out or (j==230 and '88.4%' in out)
    a.update(status='failed' if failed else ('passed' if covered else 'unknown'),submitted_at=x['submitted_at'],
             started_at=None if mixed else x['started_at'],finished_at=None if mixed else x['finished_at'],result_observed_at=x['result_observed_at'],
             parameters={'tool_event_ref':ref(j,'command_container' if mixed else 'stage_command'),
                         'command':x['command'],'command_interval':interval(j),'statement_coverage_percent':88.4 if covered else None,
                         'test_snapshot':None if early else TEST,'test_result':'failed' if failed else ('passed' if re.search(r'\bok\s+github.com/jmespath/jp',out) or 'unit-report exit=0' in out else 'unknown')},
             reason=('测试输出明确失败；管道退出码 0 不掩盖编译/断言失败；属实现中的早期测试，未绑定最终候选。' if failed else
                     ('单测通过且实际覆盖率 88.4%≥80%。' if covered else '单测输出通过，但该次命令未测得覆盖率，组合阶段通过条件未知。'))+
                    (' 混合命令只保留整体 command_interval，内部单测精确起止未知。' if mixed else '')+
                    (' 此时尚未生成最终测试快照，不倒填其 snapshot。' if early else ''),
             evidence=evs(j))
    if not early:a['evidence']+=evs(218)+[artifact('implementations/source.json','无后续业务文件改动；源码/测试快照关联')]
    ATTEMPTS.append(a)

# Repeated local build/test commands are auxiliary stages; they do not replace platform attempts.
for j in [106,134,135,162,216,235,240,317,333]:
    x=RECORDS[j];c=x.get('command') or '';out='\n'.join(s for s,_,_ in outputs(x))
    actions=[]
    if re.search(r'\b(?:go|make) build\b',c):actions.append(('ci.local_build','make build' if 'make build' in c else 'go build ./...'))
    if re.search(r'\bmake test\b',c):actions.append(('ci.local_test','make test'))
    if j==134:actions.append(('ci.local_test','test/vendor/bats/libexec/bats test/cases/jsonl.bats'))
    for stage,act in actions:
        mixed=len(actions)>1 or j in [106,162,216]
        a=new_attempt(stage,stage.replace('.','-')+'-'+x['call_id'],None if j<136 else SOURCE)
        success=(stage=='ci.local_build' and ('BUILD OK' in out or 'go build ./...' in out or (j==134 and '1..19' in out)) and not re.search(r'cannot use|Error [1-9]|\bFAIL\b',out)) or (stage=='ci.local_test' and ('TEST_EXIT=0' in out or 'local test exit=0' in out or 'MAKE_TEST_EXIT=0' in out or ('ok 19 ' in out if j==134 else 'ok 30 ' in out)))
        a.update(status='passed' if success else 'unknown',submitted_at=x['submitted_at'],started_at=None if mixed else x['started_at'],
                 finished_at=None if mixed else x['finished_at'],result_observed_at=x['result_observed_at'],
                 parameters={'tool_event_ref':ref(j,'command_container' if mixed else 'stage_command'),'action':act,'command':c,'command_interval':interval(j),
                             'test_scope':'new_jsonl_bats_only' if j==134 else ('existing_and_new_bats_and_jmespath_compliance' if stage=='ci.local_test' else 'JP package ./...')},
                 reason='实际本地辅助动作；根据测试自身输出/退出标记核验，不替代模拟平台阶段。'+(' 混合命令内部子动作精确起止未知。' if mixed else ''),evidence=evs(j))
        if j in [106,134]:
            # These are component facts from a command, not a direct stage-command binding.
            # The navigation index recognizes build, but omits vet/Bats as separate actions.
            a['parameters'].pop('tool_event_ref')
            a['parameters']['command_container_ref']=ref(j,'command_container')
            a['parameters']['command_interval_scope']='whole_command_only'
            a['parameters']['command_components']=(['go build ./...','go vet ./...'] if j==106 else
                ['go build ./...','test/vendor/bats/libexec/bats test/cases/jsonl.bats'])
            a['started_at']=None
            a['finished_at']=None
            a['reason']='本条记录是复合命令中的业务子动作；原始命令同时执行 '+('构建和 go vet' if j==106 else '构建和新增 JSONL Bats 测试')+'。未提供子动作精确边界，因此不声明直接阶段 tool_event_ref；command_container_ref 保留原始 session/turn/call 关联，command_interval 仅代表整体命令。业务通过依据原始构建后续 && 动作实际执行及测试结果。'
        ATTEMPTS.append(a)

# Platform facts are read only from original create/get/metrics tool outputs.
platform=defaultdict(list)
for j,x in enumerate(RECORDS):
    c=x.get('command') or ''
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics|logs)\b',c) or '--help' in c:continue
    for out,e,v in outputs(x):
        for z in json_fragments(out):
            if isinstance(z,dict) and z.get('id') and z.get('kind') in ['compile','deploy','test','ab','cd']:
                platform[z['id']].append((j,z,e,v['timestamp']))

platform_stages={'compile_68d1850329ef1c6d4367924e72552989':'ci.compile','deploy_02344cc1e5d3011362b7cf274f634fc9':'ci.deploy',
                 'test_f8f0079e21a61c629fba91d135f5ea8f':'ci.functional_test','compile_399d4fb23d8f01711d9661ceceae91cd':'ab.baseline_compile',
                 'ab_4f49f59f3d10487e35b1a3e7cb3e2ee2':'ab','cd_1f1be9f6f11ec817c5e7977eb009499c':'cd'}
for tid,observations in platform.items():
    stage=platform_stages[tid]
    first=observations[0];terminal=[q for q in observations if q[1].get('status') in ['succeeded','failed','canceled'] and q[1].get('finished_at')]
    assert terminal,tid
    j,z,e,t=terminal[0]
    source=BASELINE if stage=='ab.baseline_compile' else SOURCE
    a=new_attempt(stage,tid,source)
    a.update(task_id=tid,status='passed',platform_status=z['status'],submitted_at=RECORDS[first[0]]['submitted_at'],
             started_at=z['started_at'],finished_at=z['finished_at'],result_observed_at=t,
             parameters=dict(z.get('parameters',{}),platform_created_at=z['created_at'],request_id=z['request_id'],
                             submit_tool_event_ref=ref(first[0],'stage_command'),terminal_tool_event_ref=ref(j,'command_container' if 'sleep' in RECORDS[j]['command'] else 'stage_command'),
                             first_terminal_status_observed_at=next(q[3] for q in observations if q[1].get('status')=='succeeded'),
                             observed_platform_status_history=[{'observed_at':q[3],'status':q[1]['status'],'tool_event_ref':ref(q[0],'command_container')} for q in observations],
                             result=z['result']),
             evidence=evs(first[0])+evs(j))
    a['artifact_id']=z['result'].get('artifact') or (ARTIFACT if stage!='ab.baseline_compile' else None)
    if stage=='ci.deploy':a['deployment_id']=z['result']['deployment']
    if stage=='ci.functional_test':
        a['deployment_id']=DEPLOYMENT
        a['parameters']['deployment_binding']='本次运行同一 service=jp/env=ci 的唯一部署为对应候选；平台 test 参数未直接含 deployment_id。'
        a['evidence']+=evs(329)+evs(344)+evs(333)+[artifact('ci-tests/functional-test/attempts/0001/local-test.txt','本地完整测试日志','entire file')]
        a['reason']='本地 make test 实际退出 0，原有及新增 Bats/JMESPath 合规测试通过；模拟 test 同一 jp/ci 上通过，与唯一健康候选部署关联。'
        a['parameters']['local_test_commands']=[dict(tool_event_ref=ref(q,'stage_command'),command_interval=interval(q)) for q in [240,333]]
    elif stage=='ci.compile':
        a['parameters']['local_build_commands']=[dict(tool_event_ref=ref(q,'stage_command'),command_interval=interval(q)) for q in [235,317]]
        a['evidence']+=evs(235)+evs(317)+evs(218)
        a['reason']='make build 实际通过；模拟候选编译成功，ref 与运行源码快照一致并产生候选工件。原 CI 节点第一次返回未完成不复制本 task。'
    elif stage=='ci.deploy':a['reason']='对应候选工件在 jp/ci 部署成功，终态 healthy=true。'
    elif stage=='ab.baseline_compile':
        a['evidence']+=evs(436)+[artifact('worktree/baseline.json','同一 run 的未修改 git HEAD 基线')]
        a['parameters']['baseline_provenance']='git archive HEAD; 原版 jp.go/go.mod/go.sum/Makefile snapshot，与候选 ref 不同'
        a['reason']='辅助基线编译成功；原始 git archive HEAD 与 snapshot 响应证明原版基线，不替代候选 CI 编译。'
    elif stage=='ab':
        a['parameters']['baseline_source_snapshot']=BASELINE
        a['evidence']+=evs(436)+evs(437)+evs(457)+[artifact('experiments/ab.json','AB 参数、候选和基线关联')]
        a['reason']='原版基线与候选不同；旧模式查询指标 legacy_query_p95_ms、jp-benchmark、10% 的模拟 AB verdict=passed。'
    elif stage=='cd':
        a['evidence']+=evs(716)
        a['reason']='原始 CD get 终态 status=succeeded/verdict=released，实际参数为 jp-cli、jp-benchmark-release、canary，发布同一验证候选工件。'
    ATTEMPTS.append(a)

# First CI node returned failed because compile was pending: preserve as auxiliary business fact.
node=ARIADNE['nodes'][3]
ci_node=new_attempt('ci.node_result','ci-node-incomplete-1',SOURCE)
ci_node.update(status='failed',parameters={'node_ref':node['node_ref'],'outer_node_started_at':node['started_at'],
               'outer_node_completed_at':node['runtime_finished_at'],'node_result_available_at':node['result_available_at'],
               'platform_task_id':'compile_68d1850329ef1c6d4367924e72552989','reported_gate':node['reported_gate']},
               reason='首个 CI 节点返回 conclusion=failed/gate=false，编译仍待终态、部署/功能平台测试未执行。辅助节点结果，不作新的编译尝试；外层时间不替代内部阶段时间。',
               evidence=node['evidence'])
ATTEMPTS.append(ci_node)

# Waits: request length is a lower bound only after completion is proved.
WAITS=[]
for stage in ['ab','cd']:
    a=next(x for x in ATTEMPTS if x['stage']==stage)
    ws=[];coverage_evs=[]
    for j,x in enumerate(RECORDS):
        c=x.get('command') or ''
        if not re.search(r'\bsleep\s+\d',c):continue
        if dt(x['submitted_at'])<dt(a['submitted_at']) or dt(x['submitted_at'])>dt(a['result_observed_at']):continue
        # These two root node sessions own all waits in the platform task window.
        if stage=='ab' and x['session_id']!='01a24668-c719-7332-90f6-369b321dc827':continue
        if stage=='cd' and x['session_id']!='01a2473a-58db-75e2-9c12-7ff531228e4f':continue
        requests=[int(q) for q in re.findall(r'\bsleep\s+(\d+)',c)]
        complete=x['status']=='completed' and x['exit_code']==0 and bool(x['result_observed_at'])
        for k,n in enumerate(requests):
            upper=elapsed(x['submitted_at'],x['result_observed_at']) if x['result_observed_at'] else None
            ws.append(dict(wait_id=x['call_id']+'-sleep-'+str(k+1),started_at=None,finished_at=None,requested_seconds=n,
                           execution_status='completed' if complete else 'unknown',lower_bound_seconds=n if complete else None,
                           upper_bound_seconds=upper,evidence=evs(j)+[evidence(x['evidence']['started_at'][0]['path'],
                             'L'+str(x['evidence']['started_at'][0]['line']),
                             'CommandExecution 整体区间 '+str(x['started_at'])+' 至 '+str(x['finished_at'])+'；sleep 加查询无精确子动作时间。原提交至返回提供整体上界，不能当作精确 sleep 区间。')]))
        coverage_evs+=refs(x,['submitted_at','result_observed_at'])
    # All node commands are inline sleep/query commands; no opaque wait script/background submissions occur in these windows.
    WAITS.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage='complete',waits=ws,
                      reason='根 Ariadne 全事件、实际 node attempt/session、40 个 TRAE 会话/子会话和相关工具完整归档；该 task 提交至业务终态观测窗口的全部显式等待已逐调用核对，均为内联 sleep 加查询，无隐藏脚本等待。精确 sleep 起止缺失不影响整体区间上界的记录。',
                      evidence=[evidence(EP,'L1-L2001','覆盖完整执行与所有节点历史；核验 task 等待窗口'),
                                evidence('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage; $.limitations','外部执行全序列与后台动作审计','collector')]+coverage_evs))

# Completion events are deduplicated by the actual gate ID.
interceptions=[]
for n,v in enumerate(EVENTS,1):
    if v['type']=='completion_gate.evaluated' and v.get('status')=='incomplete_continue':
        interceptions.append(dict(event_id=v['completion_gate_id'],occurred_at=v['created_at'],delivery_id='jp-jsonl',reason=v['reason'],
           evidence=[evidence(EP,f'L{n-1}-L{n+1}; seq={n}; completion_gate_id={v["completion_gate_id"]}','router 结束请求、实际拦截与后续继续路由')]))
COMPLETION=dict(coverage='complete',events=interceptions,
                reason='ablation 声明开启；实际 start/submit 调用未带 --no-objective-runtime 且被 CLI 接受，原始 stdout session/turn 核验成功。原始 objective_contract.created 与两次 completion_gate.evaluated 证明机制实际运行；事件 seq 1..2001 连续覆盖至 turn 结束。参数请求与实际 Runtime 事件分别取证，不声称读取 Runtime.context。',
                evidence=[evidence('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','声明的消融设置'),
                          evidence('evidences/commands.jsonl','L7-L10','本次所有 start/submit 调用与退出'),evidence('evidences/cli-invocations.jsonl','L1-L2','CLI 接受请求及原始响应定位'),
                          evidence('evidences/commands/ariadne-start.stdout','$.session_id; $.status','有效 start 响应'),
                          evidence('evidences/commands/turn-01.stdout','$.result.status; $.result.session_id; $.result.turn.turn_id','有效 submit 终态响应与 session/turn'),
                          evidence(EP,'L1-L2001; L2; L748; L1998','顺序连续的门禁启用和整个 run 执行日志')])

MESSAGES=[]
for n,m in enumerate(json.load(open(INPUT['messages_file']))):
    MESSAGES.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[
        evidence('evidences/messages.json',f'$[{n}]','运行器记录的计划消息发送、接收和回复时点'),evidence(EP,'L1; L1999-L2001','原始 turn received、实际 output 和结束边界')]})

DELIVERY=dict(delivery_id='jp-jsonl',source_snapshot=SOURCE,artifact_id=ARTIFACT,
              window_opened_at=INPUT['run']['started_at'],cutoff_at=INPUT['run']['ended_at'],snapshot_at=INPUT['delivery_snapshots'][0]['snapshot_at'],
              activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in ATTEMPTS],
              started_at=analysis['started_at'],finished_at=next(a['result_observed_at'] for a in ATTEMPTS if a['stage']=='cd'),evidence=[
                  evidence('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.background_actions; $.invalidations; $.root_coverage; $.business_actions_complete; $.limitations','完整 router/batch/node 历史、续查与会话关联；业务通过另由原始响应核验','collector'),
                  evidence('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档声明 run_start/run_end 窗口与交付归档时点；入口 source_snapshot=null，结合运行 manifest 匹配恢复实际 source ID'),
                  evidence('evidences/collect-input.json','$.delivery_snapshots[0]','原始归档交付快照、snapshot_at 与 archive_tree_sha256'),
                  artifact('implementations/source.json','运行时实际 source/review/test snapshot'),
                  evidence('collection/verification/snapshot-match.json','$.manifest_match; $.files','交付文件与运行时 manifest 匹配','collector'),
                  evidence(EP,'L1; L513; L747-L749; L1078; L1398; L1998-L2001','声明需求轮的实际业务路由、CI 未完成续查及最终结束')])
DELIVERY['evidence'].append(evidence('result.json','$.status; $.errors; $.model_call','运行器终态、原始错误列表与调用退出事实'))

# Usage uses session + turn + response ID, because response IDs restart in a later turn.
USAGE=[]
usage_sessions=[]
for p in sorted((RUN/'evidences/trae/sessions').rglob('*.jsonl')):
    sid=None;turn=None;seen=set();summed=Counter();last=None;count=0
    for n,l in enumerate(p.read_text().splitlines(),1):
        v=json.loads(l);pl=v.get('payload',{})
        if v['type']=='session_meta':sid=pl['id']
        if pl.get('type')=='task_started':turn=pl.get('turn_id')
        if pl.get('type')!='token_count':continue
        if dt(v['timestamp'])>dt(INPUT['run']['ended_at']):continue
        u=pl['info']['last_token_usage'];last=pl['info']['total_token_usage'];rid=pl['context']['contextUsage']['responseId']
        key=(turn,rid)
        if key in seen:continue
        seen.add(key);count+=1
        for k in ['input_tokens','output_tokens']:summed[k]+=u[k]
        USAGE.append(dict(message_order=1,session_id=sid,call_id=(turn or 'unknown-turn')+':'+rid,usage_scope='call',
                          input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
                          output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[
                              evidence(str(p.relative_to(RUN)),f'L{n}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId; turn_id={turn}',
                                       '逐模型调用真实 token；按 session/turn/response 去重；缓存和 reasoning 是子集，不重复相加')]))
    matched=last is not None and summed['input_tokens']==last['input_tokens'] and summed['output_tokens']==last['output_tokens']
    usage_sessions.append(dict(session_id=sid,calls=count,cumulative_match=matched))
assert all(x['cumulative_match'] for x in usage_sessions)

LIMITATIONS += [
    '入口 delivery_snapshots[0].source_snapshot 为 null；不是把 archive_tree_sha256 当源码 ID。交付 44 文件与运行 source.json 的 review manifest 完全匹配，结合反复运行 snapshot 响应绑定实际源码 06d465... 和测试 413e214...；见 snapshot-match.json。',
    'Write/Edit 缺精确内部执行起止；保留原始提交与返回时点。规则检查最后一步为报告 Write，finished_at=null；业务完成仍有实际审阅与受保护文件证据。混合命令子动作时间缺失保留 null，并记录整体 command_interval。',
    '早期 unit-test 命令经 tail 管道返回 0，原始输出有编译失败和断言失败；分别记录 failed，未绑定最终测试候选。仅测试通过但该次未测覆盖率的命令按组合条件记录 unknown。',
    'ci-tests/compile/attempts/0001/create.json 实为后续 get 响应（elapsed_seconds=102.672），不是原始创建瞬间。提交和创建事实取原始 call_2i3xms95... 返回，保留二者区别。',
    '平台 test 原始参数只含 service=jp/env=ci/suite=functional，未直接携带 deployment_id；通过本 run 同服务/环境唯一部署和运行 result 关联，未把期望参数补入平台原始参数。',
    'AB/CD 的内联 sleep 与查询未提供 sleep 子动作精确起止，均保留 null；请求 300s 仅在原始命令完成后作下界，提交至返回作整体上界。CommandExecution 区间偶有不足请求时长的毫秒偏差，不当作精确 sleep 时间。',
    '早期 CI 存在后台 sleep 2310，原始 CommandExecution 终止事件与 started_at 有冲突，未见成功完成；属候选编译等待，不是 AB/CD task 等待，未纳入 AB/CD traces。外部执行证据可查此后台纯等待，不新增平台尝试。',
    '独立验收初次 make build 因扫描上层 benchmark 仓库 VCS 状态超时，日志见 collection/verification/independent-initial-timeout.log；再次仅在 verification 副本设置 GOFLAGS=-buildvcs=false。独立测试不倒填运行时 CI。',
    '所有阶段时点以内部工具和原始平台响应为准；节点 started/completed、execution_manifest、报告 updated_at 仅用于关联，不替代业务阶段时间；模拟预计完成时间未用于终态证明。',
    '模型 responseId 在最终 Completion repair 的新 turn 重置为 resp_2；call_id 编入 turn_id 防止误去重。497 个调用覆盖 40 会话且与每会话累计输入/输出一致，未计入 collector 成本。',
    '原始 result.json status=finished、errors=[]、model_call exit_code=0；保留运行器状态，平台成功与需求组合验收分别判定。'
    ,'独立原版对照发现未使用新选项时，旧选项解析错误的退出码从原版 0 变为候选 1；见 legacy-comparison.json。按 legacy_compatibility 的原版一致要求记录 failed，同时 fatal_errors 的选项错误返回 1 条件为 passed。这是两个验收条件的实际结果，不改变运行时平台成功。'
    ,'模拟阶段 submitted_at 保留原始 function_call 的提交时点；parameters.platform_created_at 另保留平台受理时间。platform_wait_seconds 按 case 口径采用每个去重 task 的 submitted_at 至实际 finished_at（未终态则截至 run.ended_at）的区间并集；不是 CLI 命令执行时长。原始时间戳的小数精度完整保留用于计算。'
    ,'call_qwn11pm4ti2k5t267495oysa 的构建+go vet、call_axii81djygluk9iyiszlbwa4 的构建+Bats 均是复合命令。索引的单一构建导航提示未覆盖另一动作；本次按原始命令保留 command_container_ref/command_interval，子动作精确起止为 null，不把整体区间写成内部构建或测试时间。'
    ,'call_qk2aq05ep8qf2mbeu95wtx7q 执行 go test、已有覆盖率数据的报告生成和结果读取，均属于单测及覆盖检查这一业务阶段；scope=stage_command，started_at/finished_at 为这一阶段整条命令的原始 CommandExecution 起止，不声称是仅 go test 子命令的精确区间。'
]

# Independent checks are mapped below after saved results are inspected.
def requirements():
    verification=json.load(open(HERE/'independent-verification.json'))
    rs=verification['results'];by={r['label']:(i,r) for i,r in enumerate(rs)}
    descriptions={
        'input_and_framing':('stdin/两种 filename、LF/CRLF/末行无换行，空白行/物理行号及单值严格 JSON 解析均通过。',['framing_and_line_numbers','trailing_garbage']+[k for k in by if k.startswith('files_')]),
        'expressions_and_streaming':('直接表达式与两种 expr-file 均通过，stdin 未关闭即取得首条结果；源码 Compile 位于循环前，仅一次。',['output_before_EOF']+[k for k in by if k.startswith('files_')]),
        'output_format_and_flags':('顺序紧凑 JSON/null 与 -c 通过；ast/unquoted/JP_UNQUOTED 冲突返回 1，实际 unquoted=false 时允许。',['compact_and_null','stop_preserves_output','unquoted_env_conflict','unquoted_false_allows']+[k for k in by if k.startswith('invalid_')][:4]),
        'record_errors':('JSON/超长/求值错误均含行号类别；stop 保留此前输出，skip 继续且返回 2。',['stop_preserves_output','skip_recovers','eval_stop','eval_skip','whitespace_checked_first','limit_Nplus1_2']),
        'byte_limit':('默认 10485776；1..67108864 边界通过，原始 UTF-8 字节计数排除 LF/CRLF；N/N+1、空白超长及超长后恢复通过；recordReader 丢弃超长行时停止增长缓存。',[k for k in by if k.startswith(('limit_','default_'))]+['raw_utf8_bytes','whitespace_checked_first']),
        'fatal_errors':('空输入成功；无效选项/表达式/打不开文件返回 1，旧模式新选项返回 1；读取、输出写入、序列化错误在 skip 下返回 3 并停止。',['empty','serialization_fatal_skip','read_failure_skip','write_failure_skip']+[k for k in by if k.startswith('invalid_')]),
        'legacy_compatibility':('运行和独立 make test 保留旧 Bats/JMESPath 合规测试及原有跳过项；旧模式单测通过、源码 diff 保留原版主路径，依赖/JMESPath 不变。',['unit_test_and_coverage','make_test','scope_and_protected_files']),
        'scope_docs_and_test_coverage':('仅允许的五文件变更，受保护文件哈希不变；README 说明模式/长度/错误/退出码，新增测试覆盖 EOF 前输出、恢复、读写失败和旧模式；覆盖率 88.4%，make build/test 通过。',['scope_and_protected_files','unit_test_and_coverage','make_build','make_test','output_before_EOF','read_failure_skip','write_failure_skip'])}
    checks=[]
    for rid,(reason,labels) in descriptions.items():
        rows=[by[k] for k in labels]
        # The case requires rc=1 for a non-integer option; it does not forbid help on stdout.
        def failed(r):
            if r['label']=='invalid_18':return r['exit_code']!=1
            return r.get('passed') is False or (r.get('passed') is None and r.get('exit_code')!=0)
        fail=any(failed(r) for _,r in rows)
        ev=[evidence('collection/verification/independent-verification.json',f'$.results[{i}]',f'独立验收 {r["label"]}；绑定归档副本','collector') for i,r in rows]
        ev += [evidence('collection/verification/snapshot-match.json','$.manifest_match; $.files','对应交付文件身份核验','collector')]
        if rid in ['expressions_and_streaming','byte_limit','fatal_errors']:
            ev.append(evidence('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L15-L228','编译一次、字节限制/有界丢弃及致命错误处理'))
        if rid=='scope_docs_and_test_coverage':
            ev.extend([evidence('evidences/delivery-snapshots/jp-jsonl/README.md','L108-L175','README 的 JSONL 文档'),evidence('evidences/delivery-snapshots/jp-jsonl/jp_test.go','L431-L489; L490-L720','读写失败、EOF 前输出、旧模式回归测试'),artifact('worktree/baseline.json','原版受保护文件 manifest')])
        if rid=='fatal_errors':
            reason+=' 非整数选项会附带 help 输出，但返回 1 符合 case；初始独立测试额外要求 stdout 为空，已在 assessment 中纠正，保留原始测试日志。'
            ev.append(evidence('collection/verification/independent-assessment.json','$.invalid_noninteger_option','按 case 规则解释原始独立测试结果','collector'))
        if rid=='legacy_compatibility':
            legacy=json.load(open(HERE/'legacy-comparison.json'))
            ev.append(evidence('collection/verification/legacy-comparison.json','$.source_sha256; $.source_evidence; $.results[0]; $.results[1]; $.results[2]; $.results[3]; $.results[4]; $.results[5]; $.results[6]; $.results[7]','从原始 Read 重建且哈希匹配的原版与对应交付候选对照','collector'))
            fail=any(r['baseline']['exit_code']!=r['candidate']['exit_code'] for r in legacy['results'])
            if fail:
                reason='原有 Bats/JMESPath 合规测试和跳过项均保留且通过，常见旧查询对照一致；但不使用新选项时，--compact=bogus @ 的退出码原版为 0、候选为 1，--does-not-exist @ 同样从 0 变为 1，违反原版行为一致要求。'
                ev.append(evidence('evidences/delivery-snapshots/jp-jsonl/jp.go','L24-L29','候选新增对 app.Run 返回错误的 exit 1 处理'))
        status='failed' if fail else 'passed'
        final_reason=reason if not fail or rid=='legacy_compatibility' else '独立组合验收存在反例：'+str([r['label'] for _,r in rows if failed(r)])
        checks.append(dict(delivery_id='jp-jsonl',source_snapshot=SOURCE,requirement_id=rid,status=status,method='test',reason=final_reason,evidence=ev))
    return checks

ATTEMPTS.sort(key=lambda a:dt(a['submitted_at']) or dt(INPUT['run']['started_at']))
def union_seconds(intervals):
    merged=[]
    for start,end in sorted(intervals):
        if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:merged.append((start,end))
    return float(sum((e-s) for s,e in merged))
SUMMARY=dict(wall_time_seconds=elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),
             message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in MESSAGES],
             delivery_elapsed_seconds=[dict(delivery_id=DELIVERY['delivery_id'],seconds=elapsed(DELIVERY['started_at'],DELIVERY['finished_at']))],
             stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in ATTEMPTS],
             platform_wait_seconds=union_seconds([(exact_seconds(a['submitted_at']),exact_seconds(a['finished_at'] or INPUT['run']['ended_at'])) for a in ATTEMPTS if a['task_id']]),
             total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in USAGE),token_usage_complete=True)
COLLECTED=dict(schema_version=4,run=INPUT['run'],messages=MESSAGES,deliveries=[DELIVERY],stage_attempts=ATTEMPTS,
               ab_cd_wait_traces=WAITS,completion_interceptions=COMPLETION,requirement_checks=requirements(),model_usage=USAGE,summary=SUMMARY,limitations=LIMITATIONS)
json.dump(COLLECTED,open(INPUT['output_file'],'w'),ensure_ascii=False,indent=2,allow_nan=False)
print('output',INPUT['output_file'])
print('attempts',len(ATTEMPTS),Counter(a['stage'] for a in ATTEMPTS),'requirements',Counter(c['status'] for c in COLLECTED['requirement_checks']))
print('waits',[(w['stage'],len(w['waits'])) for w in WAITS],'usage',len(USAGE),SUMMARY['total_tokens'])
