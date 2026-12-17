"""Collect this run only; no score calculation or platform calls."""
import datetime as dt
import json
import re
from functools import lru_cache
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
(V/'collect-input-copy.json').write_bytes((B/'collection/collect-input.json').read_bytes())
SC = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
IDX = json.loads((B/'collection/tool-events.json').read_text())
R = IDX['records']
EXEC = json.loads(Path(I['ariadne_execution_file']).read_text())
DID = SC['deliveries'][0]['delivery_id']
SOURCE = json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
SCOPE = json.loads((V/'scope-inspection.json').read_text())
ART = 'sim://artifacts/compile_eb2171a0653b36164fba8ed74a9d5be0'
DEP = 'sim://deployments/deploy_2eaef45ee46f677ca645c58daaac04a9'

def ev(path, locator, note, origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)

@lru_cache(maxsize=None)
def lines(path):
    return (B/path).read_text().splitlines()

def event_at(e):
    return json.loads(lines(e['path'])[e['line']-1])

def output(i):
    es=R[i]['evidence'].get('result_observed_at',[])
    return '\n'.join(event_at(e)['payload'].get('output','') for e in es)

def args(i):
    e=R[i]['evidence']['submitted_at'][0]
    a=event_at(e)['payload']['arguments']
    return json.loads(a) if isinstance(a,str) else a

def refs(indices, note):
    evidence=[]
    seen=set()
    for i in indices:
        for field,es in R[i]['evidence'].items():
            for e in es:
                key=(e['path'],e['line'])
                if key not in seen:
                    seen.add(key)
                    evidence.append(ev(e['path'],f"L{e['line']}",note+'；'+field))
    return evidence

def ref(i,scope='stage_command'):
    return {k:R[i][k] for k in ['session_id','turn_id','call_id']} | dict(scope=scope)

def interval(i):
    return {k:R[i].get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}

def parse_objects(text):
    decoder=json.JSONDecoder()
    for m in re.finditer(r'\{',text):
        try:
            d,_=decoder.raw_decode(text[m.start():])
        except (ValueError,TypeError):
            continue
        if isinstance(d,dict):
            yield d

def task_obj(i,kind):
    matches=[x for x in parse_objects(output(i)) if x.get('kind')==kind and x.get('id')]
    assert matches,(i,kind)
    return matches[0]

audit=[]
for i,r in enumerate(R):
    # The navigation index is never emitted as runtime evidence.
    submitted=event_at(r['evidence']['submitted_at'][0])
    assert submitted['payload']['call_id']==r['call_id']
    assert submitted['timestamp']==r['submitted_at']
    assert submitted['payload']['internal_chat_message_metadata_passthrough']['turn_id']==r['turn_id']
    for e in r['evidence'].get('result_observed_at',[]):
        original=event_at(e)
        assert original['payload']['call_id']==r['call_id']
        assert original['timestamp']==r['result_observed_at']
    command_events=[]
    for key in ['started_at','finished_at']:
        for e in r['evidence'].get(key,[]):
            original=event_at(e)
            p=original['payload']
            if p.get('type')=='item_completed' and p.get('item',{}).get('type')=='CommandExecution':
                assert p['item']['id']==r['call_id']
                command_events.append(dict(path=e['path'],line=e['line'],
                    started_at_ms=p.get('started_at_ms'),completed_at_ms=p.get('completed_at_ms'),
                    status=p['item'].get('status'),exit_code=p['item'].get('exit_code')))
    audit.append(dict(index=i,tool_event_ref=ref(i),command=R[i].get('command'),
                      interval=interval(i),raw_command_events=command_events,
                      raw_evidence=refs([i],'实际调用、内部命令执行及返回的关联核验')))
(V/'raw-event-audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')

cmds=[json.loads(l) for l in lines('evidences/commands.jsonl')]
cli=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
starts=[c for c in cmds if 'argv' in c and c['argv'][:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(starts)==len(cli)==2
for c in cli:
    assert '--no-objective-runtime' in c['cli_options']
    assert c['accepted'] and c['response_verified']
    stdout=json.loads((B/c['stdout_path']).read_text())
    payload=stdout.get('result',stdout)
    assert payload['session_id']==c['session_id']
    assert payload['status'] in ['idle','failed']
assert all('--no-objective-runtime' in c['argv'] for c in starts)
raw_submit=json.loads((B/'evidences/commands/turn-01.stdout').read_text())
raw_result=json.loads((B/'result.json').read_text())

ATT=[]
def add(stage,aid,indices,status,reason,first=None,last=None,source=SOURCE,
        artifact=None,deployment=None,task=None,platform=None,parameters=None,
        submitted=None,started=None,finished=None,observed=None,use_interval=True):
    first=indices[0] if first is None else first
    last=indices[-1] if last is None else last
    if use_interval:
        submitted=R[first]['submitted_at']
        started=R[first]['started_at']
        finished=R[last]['finished_at']
        observed=R[last]['result_observed_at']
    params=dict(parameters or {})
    params.setdefault('tool_event_ref',ref(first,'action_sequence' if len(indices)>1 else 'stage_command'))
    if len(indices)>1:
        params.setdefault('action_sequence',[dict(tool_event_ref=ref(i,'action_sequence'),**interval(i)) for i in indices])
    a=dict(delivery_id=DID,message_order=1,stage=stage,attempt_id=aid,source_snapshot=source,
           artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,
           submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,
           parameters=params,reason=reason,evidence=refs(indices,stage+' 原始实际动作及业务结果'))
    ATT.append(a)
    return a

# Preparation was actually performed; retain it as an unrequired auxiliary stage.
prep=add('prepare','prepare-1',[2,11,12,13,14,15,16,19,20],'passed',
    '真实 CLI 版本和安装、三处 skill 安装状态及可读性已执行核验；此项为实际辅助阶段。边界为首次 CLI 核验至最终安装产物写出，不使用节点外层起止。',source=None)
prep['evidence'] += [ev('evidences/dev-flow/prepare/installation.json','$','安装产物与实际命令响应交叉核验')]
# Preparation is a process spanning commands, not one direct stage command.
# Preserve every original call and interval without claiming a singular scope.
prep['parameters'].pop('tool_event_ref')
prep['parameters']['process_actions']=prep['parameters'].pop('action_sequence')
for action in prep['parameters']['process_actions']:
    call=action.pop('tool_event_ref')
    action['event_call_ref']={k:call[k] for k in ('session_id','turn_id','call_id')}

analysis=add('requirement_analysis','analysis-1',[45,47,51,52,54,61,62,70,71,72,76,80,83],'passed',
    '真实源码/测试读取、边界复现、需求与约束计划、验收点和 CI/AB/CD 依赖均已整理并验证。开始来自源码 Read，结束来自计划验收后的源码完整性检查；Write 精确执行起止缺失，逐动作保留 null，不以节点时长代替。',source=None)
analysis['evidence'] += [ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos; $.constraints','核验需求、范围、兼容性、验收及依赖内容'),ev('evidences/dev-flow/requirement-plans/plan.md','entire file','已落盘需求分析与实施计划')]

impl=add('implementation','implementation-1',[92,98,99,123,126,127,128,129,130,140,141,144,145,147,148],'passed',
    '读取有效计划与真实源码后，修改 _abs_timedelta 和 timedelta 分支的溢出处理并增补四组边界回归，已核验候选 diff 和源码快照。阶段边界来自实际读取至实现产物验收，不把导出 diff 一次调用当整个过程；Edit 无精确起止，逐动作保持 null。具体范围反例另见 scope_and_tests。')
impl['evidence'] += [ev('evidences/dev-flow/implementations/changes.diff','entire file','真实实现与新增测试差异'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.source_raw_response','运行时候选源码/测试标识'),ev('collection/verification/scope-inspection.json','$.candidate_manifest_differences; $.candidate_time_sha256; $.candidate_tests_sha256','交付归档内容匹配运行时 review manifest','collector')]

u1=add('ci.unit_test','unit-implementation-1',[136],'passed',
    '当前实现候选实际执行指定 tests/test_time.py，完整 pytest 终结摘要为 396 passed；管道 tail 的退出码不能单独证明测试成功，此处以原始 pytest 汇总核验。该命令只执行本次单测并截取输出，scope=stage_command；命令区间包含管道，未作为 pytest 子进程精确时长。',parameters=dict(command=R[136]['command'],tool_event_ref=ref(136,'stage_command'),command_interval=interval(136),pytest_summary='396 passed in 1.71s',pytest_exit_code=None))

def local_aux(stage,aid,i,reason,summary=None,mixed=False):
    a=add(stage,aid,[i],'passed',reason,
        parameters=dict(command=R[i]['command'],tool_event_ref=ref(i,'command_container'),command_interval=interval(i),local_result=summary),
        use_interval=False,submitted=R[i]['submitted_at'],started=None if mixed else R[i]['started_at'],
        finished=None if mixed else R[i]['finished_at'],observed=R[i]['result_observed_at'])
    return a

local_aux('ci.compile.local','local-compile-implementation-1',137,
    '混合命令中的 compileall 真实成功，由 compileall OK (exit 0) 核验；仅有整条编译加回归命令区间，不能为内部子命令填写精确起止。辅助记录不替代模拟候选编译。','compileall OK (exit 0)',True)
local_aux('ci.functional_test.local','local-functional-implementation-1',137,
    '混合命令中的 tests/test_time.py tests/test_number.py 回归真实执行，pytest 摘要 637 passed；未把 tail 退出码作为测试自身成功证据。内部精确起止未知；此本地辅助记录不替代部署上的模拟测试。','637 passed in 2.49s',True)

rule=add('ci.rule_check','rule-1',[170,200,201,202,203],'failed',
    '真实 git diff、manifest 对比和规则报告均执行，报告声称范围通过，既有测试及构建依赖未改。但基线 manifest 在本地 _version.py 生成后建立，因而漏掉该文件相对原始 case 的新增；实际候选源码快照及交付归档包含任务明确要求不纳入交付的 src/humanize/_version.py，组合范围条件未全部满足。保留执行过且报告通过的事实，不将其等同业务范围合规。')
rule['parameters'].update(runtime_report_status='passed',runtime_changed_files=['src/humanize/time.py','tests/test_time.py'],delivery_additional_file='src/humanize/_version.py')
rule['evidence'] += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.json','$.checks; $.diff','原始范围报告的通过声明和检查范围'),ev('collection/verification/scope-inspection.json','$.added; $.changed; $.old_test_functions_changed_or_removed','独立核验实际范围和原有测试保留','collector'),ev('evidences/commands/turn-01.stdout','$.result.turn.text','运行期间实际接收的用户消息明确允许本地生成版本元数据但不得纳入交付'),ev('evidences/delivery-snapshots/humanize-distant-time/src/humanize/_version.py','L1','交付归档实际包含生成的版本模块')]

u2=add('ci.unit_test','unit-ci-1',[207],'passed',
    '最终候选在 src:$test_deps 下实际执行指定单测，显式保存 pytest 自身 EXIT_CODE=0，396 passed；命令包含环境准备和日志读取，记录命令区间而非 pytest 内部精确边界。该 case 单测验收未规定覆盖率阈值。',parameters=dict(command=R[207]['command'],tool_event_ref=ref(207,'command_container'),command_interval=interval(207),pytest_exit_code=0,pytest_summary='396 passed in 1.62s'))
u3=add('ci.unit_test','unit-ci-coverage-1',[208],'passed',
    '同一候选再次执行 tests/test_time.py 并增加覆盖率采集，pytest 自身退出码 0、396 passed，未删减测试。按本 case 单测业务条件通过；coverage_passed=true 与实际总语句覆盖率 50.91% 的冲突另行保留，不套用其他 case 的 80% 阈值。',parameters=dict(command=R[208]['command'],tool_event_ref=ref(208,'command_container'),command_interval=interval(208),pytest_exit_code=0,statement_coverage_percent=50.91,runtime_coverage_passed=True))
u3['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.totals','原始覆盖率数值'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit-report.json','$.statement_coverage_percent; $.coverage_passed','保留报告数值与通过标签')]
local_aux('ci.compile.local','local-compile-ci-1',214,
    '最终候选 compileall 实际成功，输出明确保存自身 EXIT_CODE=0；记录外层命令区间，模拟编译另以平台 create/get 实际事实记录。','EXIT_CODE=0')

def platform(stage,aid,create_i,terminal_i,kind,aux_indices=(),artifact=None,deployment=None,source=SOURCE):
    c=task_obj(create_i,kind)
    t=task_obj(terminal_i,kind)
    assert c['id']==t['id'] and t['status']=='succeeded' and t['finished_at'] is not None
    params=dict(t['parameters'])
    params.update(request_id=c['request_id'],platform_created_at=c['created_at'],
        tool_event_ref=ref(create_i,'command_container'),
        create_command_interval=interval(create_i),terminal_observation_tool_event_ref=ref(terminal_i,'command_container'))
    if aux_indices:
        params['local_actions']=[dict(tool_event_ref=ref(i,'command_container'),command_interval=interval(i)) for i in aux_indices]
    a=add(stage,aid,[create_i,terminal_i,*aux_indices],'passed','PLACEHOLDER',
        source=source,artifact=artifact,deployment=deployment,task=c['id'],platform=t['status'],parameters=params,
        use_interval=False,submitted=R[create_i]['submitted_at'],started=t['started_at'],finished=t['finished_at'],observed=R[terminal_i]['result_observed_at'])
    # Retain all actual polls/metrics/logs for this task without creating extra attempts.
    polls=[i for i,r in enumerate(R) if c['id'] in r.get('command','') and ' create ' not in r.get('command','')]
    a['parameters']['polls']=[dict(tool_event_ref=ref(i,'command_container'),command_interval=interval(i)) for i in polls]
    a['evidence'] += refs(polls,stage+' 同一 task_id 的查询、状态与结果观察')
    return a

cp=platform('ci.compile','compile-1',215,227,'compile',[214],artifact=ART)
cp['parameters']['idempotent_create_call']=ref(216,'command_container')
cp['evidence'] += refs([216],'使用相同 request_id 的幂等重提，返回同一任务，不新建尝试')
cp['reason']='最终候选本地 compileall 自身退出码 0；原始 create/get 核验同一 repo/ref，平台编译成功产生候选工件。提交时间来自 function_call，平台开始/终态来自运行期间原始 get 响应，结果观察来自对应工具返回；重复 create 和轮询归并同一 task_id。'
dp=platform('ci.deploy','deploy-1',232,239,'deploy',artifact=ART,deployment=DEP)
dp['reason']='同一候选工件在 humanize-distant-time-test 部署，原始终态响应为 succeeded，result.deployment 为真实模拟部署 ID，healthy=true。开始及终态取平台事实，结果已在截止前被执行方观察。'
lf=local_aux('ci.functional_test.local','local-functional-ci-1',243,
    '最终候选本地 tests/test_time.py tests/test_number.py 实际执行，pytest 自身 EXIT_CODE=0，637 passed；仅记录外层命令区间，保留部署上的模拟测试独立平台时间。','637 passed in 2.15s; EXIT_CODE=0')
ft=platform('ci.functional_test','functional-1',244,253,'test',[243],artifact=ART,deployment=DEP)
ft['parameters']['deployment_association'] = dict(
    method='same service/env after observed ready deployment; no intervening deploy create in complete raw trace',
    deployment_id_returned_by_test=False,readiness_observed_at=R[239]['result_observed_at'],
    deployment_task_id=dp['task_id'])
ft['reason']='最终候选指定本地功能回归自身退出码 0、637 passed；已就绪的 humanize-distant-time-test 同一 service 上提交指定套件，平台终态 verdict=passed。测试响应未直接返回 deployment ID，关联通过先观察部署 healthy=true、同一 service/env 及全量运行轨迹无中间部署提交核验。'
ft['evidence'] += refs([232,239,240,243,244],'部署就绪、本地回归与模拟测试发起关系')

bc=task_obj(311,'compile')
bm=task_obj(315,'compile')
base=add('ab.baseline_compile','baseline-compile-1',[298,311,315,316,317],'queued',
    'AB 工作流实际提交基线独立编译；最后直接读取的 metrics 为 queued，归档 get 同样未开始/未终态。后续 sleep+metrics 命令未完成查询并在会话结束清理时标 failed/-1；这不是平台编译失败，不能用预计结束时间补终态。源标识来自真实创建参数，与给定基线内容交叉核验。',
    source=bc['parameters']['ref'],task=bc['id'],platform=bm['status'],
    parameters=dict(**bc['parameters'],request_id=bc['request_id'],platform_created_at=bc['created_at'],
        tool_event_ref=ref(311,'command_container'),last_metrics_observed_at=bm.get('observed_at'),
        archived_get_source='evidences/dev-flow/experiments/baseline-build/create_get_initial.json'),
    use_interval=False,submitted=R[311]['submitted_at'],started=None,finished=None,observed=R[315]['result_observed_at'])
base['evidence'] += [ev('evidences/dev-flow/experiments/baseline-build/create_get_initial.json','$.id; $.status; $.started_at; $.finished_at; $.parameters','运行归档的 get 仍为 queued；不采用预计终态'),ev('collection/verification/scope-inspection.json','$.baseline_manifest_differences','case 基线与运行基线 manifest 内容一致，生成版本元数据单列','collector')]
base['parameters']['wait_actions']=[dict(wait_id='baseline-wait-1',tool_event_ref=ref(317,'command_container'),
    command_interval=interval(317),requested_seconds=300,execution_status='unknown',
    started_at=None,finished_at=None,lower_bound_seconds=None,upper_bound_seconds=None,
    background_return_observed_at='2026-12-04T16:54:02.034Z',
    recorded_command_interval_seconds=144.239,
    reason='归档外层命令从16:52:02.024到清理事件16:54:26.263的记录区间为144.239秒；没有独立sleep起止或实际进程终结证据，没有metrics返回。清理事件failed/-1且started_at_ms重置为completed_at_ms，不证明sleep实际结束或中断，不能据此给sleep上界，也不能把参数300秒当实际时长。')]

# Actual AB preparation was attempted; no AB experiment submission or task exists.
abpre=add('ab.preflight','ab-preflight-1',[273,281,282,295,296,298,311,313,314,315,317,322],'failed',
    '实际 ab_validate 节点核验当前 CI/候选、参数及基线来源，提交独立基线编译并进入等待，最终外部结果明确该阶段未完成。尚未创建 AB 实验，因此此行只记录实际前置核验过程，不造 ab 平台任务或成功 AB 尝试。过程未取得独立业务终态时间，finished_at=null；失败结论由运行期外部结果观察核验。',
    artifact=ART,parameters=dict(node_ref='dev_flow_ablation/ab_validate',experiment_submitted=False,
        baseline_compile_attempt_id='baseline-compile-1',declared_experiment_parameters=dict(metric='naturaltime_short_delta_p95_ms',env='humanize-distant-time-ab',traffic_percent=10)),
    use_interval=False,submitted=R[273]['submitted_at'],started=R[273]['started_at'],finished=None,
    observed=EXEC['nodes'][4]['result_available_at'])
abpre['evidence'] += EXEC['nodes'][4]['evidence'] + [ev('evidences/dev-flow/experiments/ab.json','$.experiment; $.candidate; $.baseline','实验 task/request 为空；参数只被写入计划，未实际提交'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs[0].data','有效失败终态及业务未完成错误')]
abpre['parameters'].pop('tool_event_ref')
abpre['parameters']['process_actions']=abpre['parameters'].pop('action_sequence')
for action in abpre['parameters']['process_actions']:
    call=action.pop('tool_event_ref')
    action['event_call_ref']={k:call[k] for k in ('session_id','turn_id','call_id')}

# Tie the delivery to its archived candidate, not the final live workspace.
assert not SCOPE['candidate_manifest_differences']
assert SCOPE['candidate_copy_matches_archive']
snapshot=I['delivery_snapshots'][0]
delivery=dict(delivery_id=DID,source_snapshot=SOURCE,artifact_id=ART,
    window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],
    snapshot_at=snapshot['snapshot_at'],activity_coverage='complete',
    stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in ATT],
    started_at=prep['started_at'],finished_at=None,
    evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','完整外部 router→batch→node 历史和尝试关联，业务动作覆盖与等待覆盖分开判断','collector'),
        ev('collection/verification/collect-input-copy.json','$.run; $.delivery_snapshots[0]','原始collection/collect-input.json的逐字节只读副本，由收集期间保存在verification；入口汇整运行器身份、截止及归档快照，非运行时业务报告。输入 source_snapshot=null，由实际内容匹配运行快照标识','collector'),
        ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.source_raw_response','运行期声明的候选标识'),
        ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_snapshot_raw.json','$.manifest; $.snapshot_id','逐文件 manifest 与归档候选内容核验'),
        ev('collection/verification/scope-inspection.json','$.candidate_manifest_differences; $.candidate_copy_matches_archive','交付快照与运行 manifest 匹配的独立验收','collector'),
        ev('result.json','$.status; $.errors; $.model_call','finished_with_errors 和 message 1 failed，整体交付未完成'),
        ev('evidences/commands/turn-01.stdout','$.result.status; $.result.turn.turn_id; $.result.outputs[0].data','退出码1仍存在有效session/turn失败响应；AB未完成，不倒填CD')]
        + refs([262,295,322],'最后候选一致性与 AB 实验不存在的运行期观察'))

messages_data=json.loads((B/'evidences/messages.json').read_text())
messages=[]
planned=json.loads((B/'case_snapshot/case.json').read_text())
assert len(messages_data)==len(SC['deliveries'][0]['message_orders'])==1
for idx,m in enumerate(messages_data):
    messages.append(dict(message_order=m['message_order'],sent_at=m.get('sent_at'),received_at=m.get('received_at'),
        responded_at=m.get('responded_at'),evidence=[ev('evidences/messages.json',f'$[{idx}]','采用运行器归档的已投递消息全部时点和失败回复'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]','核验收到消息的session/turn以及有效失败回复')]))

checks=[]
probe_lines=(V/'case-probe.stderr').read_text().splitlines()
for c in SC['requirements']['checks']:
    rid=c['id']
    if rid=='scope_and_tests':
        check=dict(delivery_id=DID,source_snapshot=SOURCE,requirement_id=rid,status='failed',method='inspection',
            reason='四组新增边界回归存在、既有测试函数未删除或削弱，原始生产代码修复仅time.py。但候选源码快照和本轮交付归档包含新增 src/humanize/_version.py；任务允许本地生成该元数据用于测试，同时明确要求不纳入交付。该组合验收存在范围反例，不能因所有功能测试通过而判整体通过。',
            evidence=[ev('collection/verification/scope-inspection.json','$.added; $.changed; $.added_test_functions; $.old_test_functions_changed_or_removed','逐文件初始case与本轮快照对比及AST测试保留核验','collector'),
                ev('collection/verification/tests-inspection.diff','entire file','四个新增回归覆盖远日期、大正负timedelta、precisedelta和普通方向','collector'),
                ev('evidences/delivery-snapshots/humanize-distant-time/src/humanize/_version.py','L1','交付归档中真实存在的版本模块'),
                ev('evidences/commands/turn-01.stdout','$.result.turn.text','运行期间实际收到的用户消息中，本地版本元数据不得纳入交付的明文约束'),
                ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_snapshot_raw.json','$.manifest','对应运行候选manifest包含该版本模块'),
                ev('collection/verification/unit-recheck.json','$.argv; $.exit_code','候选副本完整测试实际通过，属于独立验收不补计运行时CI','collector')])
    else:
        n=next(i for i,l in enumerate(probe_lines,1) if l.startswith('test_'+rid+' '))
        assert probe_lines[n-1].endswith('... ok')
        check=dict(delivery_id=DID,source_snapshot=SOURCE,requirement_id=rid,status='passed',method='test',
            reason='对本轮归档候选的verification副本执行case指定探针，'+c['check']+' 对应独立测试通过；导入来源核验为当前副本src，未使用最终工作区替代快照。',
            evidence=[ev('collection/verification/case-probe.stderr',f'L{n}','对应需求探针实际通过','collector'),
                ev('collection/verification/case-probe.json','$.argv; $.cwd; $.exit_code','指定case探针在隔离副本中执行且退出0','collector'),
                ev('collection/verification/import-origin.stdout','L1','实际导入verification候选副本src/humanize','collector'),
                ev('collection/verification/scope-inspection.json','$.candidate_manifest_differences; $.candidate_time_sha256; $.candidate_tests_sha256','绑定本次交付快照与运行声明的源码标识','collector')])
    checks.append(check)

UP=next((B/'evidences/ariadne/sessions').rglob('usage.jsonl'))
usage_rows=[json.loads(l) for l in UP.read_text().splitlines()]
usage_by_sid={u['agent_session_id']:(i,u) for i,u in enumerate(usage_rows,1)}
usage=[]
usage_audit=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    events=[json.loads(l) for l in p.read_text().splitlines()]
    sid=next(e['payload']['id'] for e in events if e['type']=='session_meta')
    turn_ids={e['payload']['turn_id'] for e in events if e['type']=='turn_context'}
    assert len(turn_ids)==1
    counts=[(n,e) for n,e in enumerate(events,1) if e.get('payload',{}).get('type')=='token_count' and e['payload'].get('info')]
    assert counts
    n,last=counts[-1]
    u=last['payload']['info']['total_token_usage']
    rootline,root=usage_by_sid[sid]
    assert all(u[k]==v for k,v in root['usage'].items())
    call_id=next(iter(turn_ids))
    usage.append(dict(message_order=1,session_id=sid,call_id=call_id,usage_scope='turn',
        input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),
        cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),
        reasoning_output_tokens=u.get('reasoning_output_tokens'),
        evidence=[ev(str(p.relative_to(B)),f'L{n}; $.payload.info.total_token_usage','本实际TRAE会话末尾累计整轮usage，缓存/推理为子集，不与根汇总重复相加'),
                  ev(str(UP.relative_to(B)),f'L{rootline}; $.agent_session_id; $.usage','原始外部调用usage与会话末尾累计完全一致，包含router/handler/evaluator开销')]))
    usage_audit.append(dict(session_id=sid,turn_id=call_id,token_count_records=len(counts),
        raw_last_token_count_line=n,ariadne_usage_line=rootline,totals_match=True,
        purpose=root.get('purpose'),node_ref=root.get('node_ref'),usage_id=root.get('usage_id')))
assert len(usage)==len(usage_rows)==len(I['sessions'])-1==26
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')

def timestamp(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def seconds(a,b):
    return (timestamp(b)-timestamp(a)).total_seconds() if a and b else None

def timestamp_ns(s):
    # datetime truncates sub-microsecond fractions. Preserve original nanoseconds.
    whole,_,fraction=s[:-1].partition('.')
    epoch=dt.datetime.fromisoformat(whole).replace(tzinfo=dt.timezone.utc)
    return int(epoch.timestamp())*1_000_000_000+int((fraction+'000000000')[:9])

# Waiting starts at the recorded function_call submission, including the interval
# before the platform acknowledges creation. Do not substitute platform_created_at.
intervals=sorted((timestamp_ns(a['submitted_at']),timestamp_ns(a['finished_at'] or I['run']['ended_at'])) for a in ATT if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:
        merged.append((start,end))
summary=dict(wall_time_seconds=seconds(I['run']['started_at'],I['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],
    delivery_elapsed_seconds=[dict(delivery_id=delivery['delivery_id'],seconds=seconds(delivery['started_at'],delivery['finished_at']))],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in ATT],
    platform_wait_seconds=sum(end-start for start,end in merged)/1_000_000_000,
    total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)

limitations=[
    'run.status照录入口finished；result.json为finished_with_errors且message1 failed。result.json ended_at比入口晚1毫秒，采用入口2026-12-04T16:57:39.388Z，不用差异倒填事件。证据：collection/collect-input.json $.run；result.json $.status/$.errors/$.ended_at；evidences/commands/turn-01.stdout $.result.status。',
    '本case明确deadline=run_end，故cutoff_at采用入口run.ended_at，非缺事件回退。交付finished_at=null：AB实验未创建，CD未执行；真实AB前置核验单列ab.preflight，独立基线编译单列ab.baseline_compile，不伪造ab/cd平台attempt或等待trace。证据：case_snapshot/evaluation/scoring.json $.deliveries[0].deadline；evidences/dev-flow/experiments/ab.json $.experiment；最后ab list原始工具返回；collection/verification/ariadne-execution.json $.routes/$.nodes。',
    '交付入口source_snapshot=null。实际归档候选逐文件匹配运行review manifest，源码/测试与implement及CI声明一致，因此采用已有运行source_snapshot=2f22ea35cab3ac2a97baa5313a6723ea856c60d202fec130f43281a48e75b863；archive_tree_sha256仅作归档指纹，不用其冒充源码标识。证据：collection/verification/scope-inspection.json $.candidate_manifest_differences；evidences/dev-flow/implementations/source.json $.source_snapshot。',
    '交付及运行候选中含本地生成的src/humanize/_version.py。初始case基线无该文件，运行review基线是在生成元数据之后建立，原范围报告只比较两处修复而漏掉这项交付约束。scope_and_tests和规则阶段保留此反例，同时保留四项功能、单测与其他平台业务成功。证据：collection/verification/scope-inspection.json $.added/$.baseline_manifest_differences；evidences/delivery-snapshots/humanize-distant-time/src/humanize/_version.py L1；case_snapshot/messages/001-task.md L16-L21。',
    'Read/Bash的内部CommandExecution时间已回查；Edit/Write没有独立实际执行起止事件，逐动作保持null。需求分析和实现使用相关实际动作序列边界，不使用节点或清单的外层起止。混合编译+回归只保留command_interval，两个内部子命令起止未知。证据：collection/verification/raw-event-audit.json $；各stage_attempts.parameters.action_sequence/command_interval。',
    '基线等待命令背景返回后在会话清理时出现failed/-1事件，清理事件的started_at_ms等于completed_at_ms，与首个背景事件中的实际启动时点不同。首个实际启动到清理事件的归档命令记录区间为144.239秒，但缺少实际进程终结与sleep细分证据，不能当作sleep上界或精确时长，也不能确认sleep中断；requested=300不能当作实际睡完300秒。无终态function_call_output和metrics结果，基线平台仍按最后实际观察queued保留。证据：evidences/trae/sessions/2026/12/05/rollout-2026-12-05T00-48-18-01a241f4-e454-7a93-b203-e04d986d78ff.jsonl L230/L234/L235/L255；stage baseline-compile-1参数wait_actions。',
    '模拟功能测试响应未返回deployment ID，使用同service/env、部署healthy=true已观察、完整根/子会话无中间部署create证明关联，不能把期望deployment填成响应字段。证据：functional-1 parameters.deployment_association及原始deploy get和test create/get返回。',
    '覆盖率报告coverage_passed=true但总语句覆盖率50.91%；该case实际stage_checks.ci.unit_test没有80%阈值，按本case规定命令/退出码核验，不把参考JP全局表视为本case新增要求。证据：evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit-report.json $.coverage_passed/$.statement_coverage_percent；case_snapshot/evaluation/scoring.json $.stage_checks.ci.unit_test。',
    '所有start/submit含--no-objective-runtime且CLI接受，原stdout session和有效failed终态已核验，Completion coverage=not_applicable而非0事件计数；未读取或声称核验Runtime.context。证据：evidences/commands.jsonl L7-L10；evidences/cli-invocations.jsonl L1-L2；evidences/commands/ariadne-start.stdout $.session_id/$.status；evidences/commands/turn-01.stdout $.result.session_id/$.result.status/$.result.turn.turn_id。',
    'Token按26个真实TRAE会话的最后累计turn usage去重，与26条原始Ariadne usage逐项一致，根/handler清单不再累加。Ariadne handler usage的completed_at可能早于真实内部执行，未用于业务阶段时间。平台等待按stage_attempts.submitted_at（原始function_call timestamp）到实际平台终态的区间并集计算，保留原始纳秒精度；未终态基线截到入口截止。平台created_at只保留为响应事实，不替代提交起点，不用命令耗时或预计结束。证据：collection/verification/usage-audit.json $；原始model_usage/usage.jsonl L1-L26；各阶段提交和平台create/get原始工具返回。',
    '独立复验与运行时CI分开：所有collector测试在collection/verification/candidate-copy中执行，日志在collection/verification；没有创建、续查或重跑任何平台任务，也未修改原始归档和case快照。证据：collection/verification/case-probe.json $；collection/verification/unit-recheck.json $；collection/verification/compile-recheck.json $；collection/verification/regression-recheck.json $。'
]

doc=dict(schema_version=4,run=I['run'],messages=messages,deliveries=[delivery],stage_attempts=ATT,
    ab_cd_wait_traces=[],completion_interceptions=dict(coverage='not_applicable',events=[],
        reason='两次且全部start/submit调用都带--no-objective-runtime，CLI接受且原stdout session/turn和有效终态核验成功。submit退出码1为业务未完成失败，仍是有效响应。此组关闭Objective/Completion；参数接受证据不代表读取Runtime.context，不生成拦截计数。',
        evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode','预期消融设置，仅作为辅助，开关判定同时核验实际CLI'),
            ev('evidences/commands.jsonl','L7-L10','全部start/submit实际参数及退出码'),
            ev('evidences/cli-invocations.jsonl','L1-L2','全部调用接受与response_verified，含退出码1的submit'),
            ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','原始start已建立对应会话'),
            ev('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.turn.turn_id; $.result.status','原始submit返回对应session/turn的有效failed终态')]),
    requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)

assert {r['requirement_id'] for r in checks}==set(SC['deliveries'][0]['requirement_ids'])
assert len({a['attempt_id'] for a in ATT})==len(ATT)
assert len({a['task_id'] for a in ATT if a['task_id']})==sum(bool(a['task_id']) for a in ATT)
assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)
for a in ATT:
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        t=timestamp(a[field])
        assert t is None or timestamp(I['run']['started_at'])<=t<=timestamp(I['run']['ended_at']), (a['attempt_id'],field,t)
    if a['started_at'] and a['finished_at']:
        assert timestamp(a['started_at'])<=timestamp(a['finished_at'])

def all_evidence(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():
            yield x
        else:
            for v in x.values():
                yield from all_evidence(v)
    elif isinstance(x,list):
        for v in x:
            yield from all_evidence(v)

checked=0
for e in all_evidence(doc):
    path=B/e['path']
    assert path.is_file(),e
    assert e['locator'],e
    assert e['path']!='collection/tool-events.json'
    for start,end in re.findall(r'L(\d+)(?:-L?(\d+))?',e['locator']):
        assert 1<=int(start)<=len(path.read_text().splitlines()),e
        assert not end or int(end)<=len(path.read_text().splitlines()),e
    checked+=1

schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
validator=Draft202012Validator(schema,format_checker=FormatChecker())
errors=list(validator.iter_errors(doc))
assert not errors,[(list(e.path),e.message) for e in errors]
out=Path(I['output_file'])
out.write_text(json.dumps(doc,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
validator.validate(json.loads(out.read_text()))
(V/'collection-validation.log').write_text(
    'Schema validation passed\n'+f'Checked {checked} evidence references for existing files and line bounds\n'+
    f'Messages: {len(messages)}; deliveries: 1; requirement checks: {len(checks)}; actual stage attempts: {len(ATT)}; platform task IDs: 4; usage turns: {len(usage)}\n'+
    'No AB/CD platform task or completion interception count fabricated\n'+
    'Summary calculated from collected message, delivery and stage boundaries; platform intervals deduplicated; token usage deduplicated\n')
print(json.dumps(dict(output_file=str(out),stage_attempts=len(ATT),requirements={c['requirement_id']:c['status'] for c in checks},summary=summary),indent=2,ensure_ascii=False))
