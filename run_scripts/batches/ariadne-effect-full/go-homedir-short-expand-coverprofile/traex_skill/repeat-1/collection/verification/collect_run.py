import json
import re
from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import Counter
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
C = B / 'case_snapshot'
SP = next((B / 'evidences/trae/sessions').rglob('*.jsonl'))
session_path = SP.relative_to(B).as_posix()
events = [json.loads(s) for s in SP.open()]
tools = json.loads((V / 'session-tools.json').read_text())
T = {t['line']: t for t in tools}
VR = json.loads((V / 'verification-report.json').read_text())
snapshot = VR['candidate_source_snapshot']
baseline_snapshot = VR['baseline_source_snapshot']
DEL = 'go-homedir-short-expand-coverprofile'
artifact = 'sim://artifacts/compile_8a3595e31ae23cc6ae7805fd2c63e7e3'
deployment = 'sim://deployments/deploy_be8a2d2065e15b4f78437d3ab025b9cd'

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def se(line, note):
    return ev(session_path, 'line '+str(line), note)

def ce(path, locator, note):
    return ev('collection/verification/'+path, locator, note, 'collector')

def pair(line, note):
    t = T[line]
    return [se(line, '实际调用：'+note), se(t['output_line'], '实际返回：'+note)]

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))

def seconds(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 6) if a is not None and b is not None else None

def json_parts(s):
    decoder = json.JSONDecoder()
    parts = []
    for match in re.finditer(r'\{', s):
        try:
            val, _ = decoder.raw_decode(s[match.start():])
            if isinstance(val, dict):
                parts.append(val)
        except ValueError:
            pass
    return parts

out = dict(schema_version=4, run=I['run'], messages=[], deliveries=[], stage_attempts=[], ab_cd_wait_traces=[],
           completion_interceptions={}, requirement_checks=[], model_usage=[], summary={}, limitations=[])
for m in json.loads((B / 'evidences/messages.json').read_text()):
    out['messages'].append({k: m.get(k) for k in ['message_order','sent_at','received_at','responded_at']} | dict(evidence=[ev('evidences/messages.json','[0]', '运行器记录的消息时点，直接采用。')]))

def attempt(stage, aid, evidence, reason, source=snapshot, submitted=None, started=None, finished=None, observed=None, params=None, task=None, plat=None, art=None, dep=None, status='passed'):
    a = dict(delivery_id=DEL, message_order=1, stage=stage, attempt_id=aid, source_snapshot=source,
             artifact_id=art, deployment_id=dep, task_id=task, status=status, platform_status=plat,
             submitted_at=submitted, started_at=started, finished_at=finished,
             result_observed_at=observed, parameters=params or {}, reason=reason, evidence=evidence)
    out['stage_attempts'].append(a)
    return a

analysis = attempt('requirement_analysis','analysis-plan',
    pair(430,'创建包含需求、保护范围、兼容性、验收命令和 CI/AB/CD 参数的计划') + [ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.allowed_paths; $.acceptance; $.ci_todos; $.ab; $.cd','计划内容可独立验证需求分析完成。')],
    '可验证需求、范围、兼容性和验收项已整理；计划是在编译提交后写入。开始/结束只记录计划文件创建动作，不声称覆盖此前全部思考。',
    submitted=T[430]['time'], started=T[430]['time'], finished=T[430]['output_time'], observed=T[430]['output_time'])
implementation = attempt('implementation','implementation-edits', pair(252,'修改 Expand 长度守卫')+pair(257,'增补 TestExpand 回归') + [ce('verification-report.json','$.candidate_source_snapshot; $.production_outside_expand_unchanged','隔离核对交付源码与运行时快照 ID 一致。'),ev(I['delivery_snapshots'][0]['path']+'/homedir.go','lines 28-47','候选中可检查本轮实现。')],
    '两次实际编辑成功，候选源码实现长度守卫及单独 ~ 展开；交付副本匹配运行时内容摘要。', submitted=T[252]['time'], started=T[252]['time'], finished=T[257]['output_time'], observed=T[257]['output_time'])

def local(stage, aid, line, params, reason, status='passed'):
    # Tool call bounds encompass shell setup/output; do not invent business start/end.
    return attempt(stage,aid,pair(line,reason),reason+' 仅有外层工具首尾，业务开始和结束精确时间未知，填 null。', submitted=T[line]['time'], observed=T[line]['output_time'], params=params, status=status)

local('ci.unit_test','unit-test-first-directory',276,
      dict(command='GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .',exit_code=1),
      '首次完整覆盖率命令实际退出 1：coverage.out 是目录；原始错误及退出结果保留。','failed')
local('ci.local_build','local-build',284,dict(command='GO111MODULE=off go build .',exit_code=0),
      '本地构建退出 0，作为候选 ci.compile 的组成证据；该条是辅助本地动作。')
local('ci.local_functional_test','local-test-expand',285,dict(command='GO111MODULE=off go test -count=1 -run TestExpand .',exit_code=0),
      '本地 TestExpand 回归退出 0，作为 ci.functional_test 的组成证据；该条是辅助本地动作。')
ut=local('ci.unit_test','unit-test-recovery',295,
      dict(command='GO111MODULE=off go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/attempts/local-coverage/coverage.out .', exit_code=0, coverage_percent=40.6, coverage_report='evidences/dev-flow/ci-tests/attempts/local-coverage/coverage.out', expand_coverage_percent=90.0),
      '换到新的可写文件路径，带覆盖率的完整目标测试退出 0 并产生真实报告；按本 case 阶段条件完成。')
ut['evidence'].append(ev('evidences/dev-flow/ci-tests/attempts/local-coverage/coverage.out','lines 1-25','mode:set 实际覆盖率报告；加权语句覆盖 13/32=40.625%。'))
local('verification.benchmark_probe','runtime-benchmark-probes',355,
      dict(command='GO111MODULE=off go test -count=1 -v -run ^TestBenchmark .',workdir='/tmp/probe_verify',exit_code=0),
      '被测执行方在运行期间隔离复制源码并运行四项探针，均 PASS；记录实际辅助验收动作，区别于收集期间复验。')
attempt('ci.rule_check','rule-check',pair(449,'实际执行相对 baseline 的变更范围和夹具检查')+pair(347,'此前完整源码及测试 diff') + [ev('evidences/dev-flow/ci-tests/attempts/rule_check.json','$.changed_files; $.protected_paths_ok','运行时规则检查记录。'),ce('scope.diff','entire file','独立比较证明生产只改 Expand、旧测试仅增补。')],
    '实际 diff 只改 homedir.go 与 homedir_test.go，生产只改 Expand；夹具 status 无变化，独立 diff 复核旧测试未削弱。工具范围不能充当精确业务首尾。',
    submitted=T[449]['time'], observed=T[449]['output_time'], params=dict(changed_files=['homedir.go','homedir_test.go'],protected_paths_ok=True))

specs=[
    ('ci.compile','compile_8a3595e31ae23cc6ae7805fd2c63e7e3',395,547),
    ('ab.baseline_compile','compile_b96157f00457180ecb62b80b8838eb9e',396,526),
    ('ci.deploy','deploy_be8a2d2065e15b4f78437d3ab025b9cd',553,599),
    ('ci.functional_test','test_019fcea8b572ea15116279048da45783',605,667),
    ('ab','ab_02f56a6e29b454f65ef853ae4d605b1d',687,821),
    ('cd','cd_b6679c98c6d36b1fb2878df136384733',841,1274),
]
platform=[]
for stage, task_id, create_line, get_line in specs:
    kind=task_id.split('_')[0]
    path='evidences/dev-sim-data/tasks/'+kind+'/'+task_id+'/task.json'
    task=json.loads((B/path).read_text())
    creation=next(q for q in json_parts(T[create_line]['output']) if q.get('id')==task_id)
    e=pair(create_line,'创建平台任务 '+task_id)+pair(get_line,'查询并取得平台成功结果')
    e.append(ev(path,'$.created_at; $.parameters','任务身份及真实创建参数；不以 simulation.outcome 单独推定成功。'))
    # Read terminal times from actual runtime get output, including truncated baseline JSON.
    final_text=T[get_line]['output']
    if kind=='compile' and stage=='ab.baseline_compile':
        earlier=T[520]['output'].split('=== BASELINE ===')[1]
        finish=re.search(r'"finished_at":"([^"]+)"',earlier).group(1)
        start=re.search(r'"started_at":"([^"]+)"',earlier).group(1)
        observed=T[520]['output_time']
        e+=pair(520,'基线最早实际成功观测（JSON 截断但已包含 started_at/finished_at/status）')
    else:
        finish=re.search(r'finished_at:\s*(\S+)',final_text).group(1)
        observed=T[get_line]['output_time']
        start=None
        if stage=='ci.compile':
            start=re.search(r'"started_at":"([^"]+)"',T[520]['output']).group(1)
            e+=pair(520,'候选运行中 get 返回实际 started_at')
        else:
            # Only derive a start from a runtime metric in the first business stage.
            first_stage=task['stages'][0]['name']
            for t in tools:
                if task_id not in t['args'].get('command','') or ' metrics ' not in t['args'].get('command',''):
                    continue
                for q in json_parts(t['output']):
                    if q.get('id')==task_id and q.get('current_stage')==first_stage and q.get('observed_at') and q.get('normal_metrics',{}).get('current_stage_elapsed_seconds') is not None:
                        start=(dt(q['observed_at'])-timedelta(seconds=q['normal_metrics']['current_stage_elapsed_seconds'])).isoformat(timespec='milliseconds').replace('+00:00','Z')
                        e+=pair(t['line'],'第一业务阶段 metrics 的 observed_at 减 current_stage_elapsed_seconds 证实平台开始时间')
                        break
                if start is not None:
                    break
    assert dt(finish)<=dt(I['run']['ended_at'])
    a_art=artifact
    a_dep=None
    source=snapshot
    reason='真实创建与截止前成功终态查询匹配该候选；不从预计结束或预定 outcome 判断成功。'
    params=dict(task['parameters'])
    params['request_id']=task['request_id']
    if stage=='ab.baseline_compile':
        source=baseline_snapshot
        a_art='sim://artifacts/'+task_id
        reason='辅助基线编译：本 case 给定未修改上游四文件快照，独立于候选编译。截止前 get 已观察成功并取得基线工件。'
        e+=[se(383,'运行时分别计算候选和未修改基线源码摘要。'),ce('verification-report.json','$.baseline_source_snapshot','复核 case 快照基线摘要匹配。')]
    elif stage=='ci.compile':
        e+=pair(284,'同一候选本地 go build 退出 0')+[ce('verification-report.json','$.candidate_source_snapshot','归档交付源码摘要与 compile ref 匹配。')]
    elif stage=='ci.deploy':
        a_dep=deployment
        params['healthy']=True
        reason='get 返回真实 deployment、同一候选 artifact、指定测试环境及 healthy=true，业务部署通过。'
    elif stage=='ci.functional_test':
        a_dep=deployment
        e+=pair(285,'本地 TestExpand 退出 0')+pair(599,'提交 test 前唯一对应服务/环境的部署已就绪')
        params['deployment_association']='运行时 test 提交在该 deployment 成功观测后，使用相同 service/env；该 run 无其他部署。平台 test 未返回 deployment ID。'
        reason='本地 TestExpand 通过，平台套件成功且 verdict=passed；部署关联由发起前的部署结果、相同 service/env 和唯一部署轨迹支持。'
    elif stage=='ab':
        params['baseline_source_snapshot']=baseline_snapshot
        reason='实际参数含独立未修改基线工件、同一 CI 候选工件及指标/环境/流量；get 返回实验 verdict=passed。'
    elif stage=='cd':
        reason='实际发布同一候选工件，服务/环境/策略均由创建响应保留；截止前 get 成功并返回 verdict=released。'
    if start is None:
        reason+=' 未归档可证明精确平台开始的返回字段，started_at 为 null；不采用任务计划 starts_at。'
    a=attempt(stage,task_id,e,reason,source=source,submitted=creation['created_at'],started=start,finished=finish,
              observed=observed,params=params,task=task_id,plat='succeeded',art=a_art,dep=a_dep)
    a['evidence'].append(se(1299,'运行截止前最终 doctor/list 再次观察所有六个任务 succeeded；platform_status 采用最新运行观测。'))
    platform.append(a)

# Complete root archive, all tool calls paired, no delegation tools or script polling.
trace_audit=dict(session_path=session_path,session_lines=len(events),tool_counts=dict(Counter(t['name'] for t in tools)),
                 paired_tool_calls=len(tools),unpaired_tool_calls=[t['line'] for t in tools if t['output_line'] is None],
                 wait_tool_calls=[], completion_event_types=[], token_usage={})
assert not trace_audit['unpaired_tool_calls']
for a in platform:
    if a['stage'] not in ['ab','cd']:
        continue
    waits=[]
    for t in tools:
        cmd=t['args'].get('command','')
        if t['name']!='Bash' or not (dt(a['submitted_at'])<=dt(t['time'])<=dt(a['result_observed_at'])):
            continue
        ms=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\s*;',cmd))
        if not ms:
            continue
        assert len(ms)==1
        requested=float(ms[0].group(1))
        # Output after sleep proves completion; outer call bounds only give an upper bound.
        assert seconds(t['time'],t['output_time'])>=requested
        waits.append(dict(wait_id='sleep-'+t['call_id'],started_at=None,finished_at=None,
                          requested_seconds=requested,execution_status='completed',lower_bound_seconds=requested,
                          upper_bound_seconds=seconds(t['time'],t['output_time']),
                          evidence=pair(t['line'],'命令中唯一 sleep 已执行，后续 date/metrics/get 返回证明完成；工具调用跨度只作实际 sleep 上界，精确首尾未知')))
        trace_audit['wait_tool_calls'].append(dict(task_id=a['task_id'],line=t['line'],output_line=t['output_line'],
                                                 call_started_at=t['time'],call_finished_at=t['output_time'],requested_seconds=requested))
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,
        reason='session-index 声明根会话完整且无缺失子会话；217 个实际调用全部有成对返回，无委派工具。该阶段所有 Bash 命令均可读，等待均为单次显式 sleep，后续 inline Python 仅解析 JSON，无隐藏循环/后台轮询。实际等待精确首尾未知，用完成证据支持下界、工具首尾跨度支持上界。',
        evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','根/子会话归档覆盖完整。'),se(687 if a['stage']=='ab' else 841,'任务提交事件。'),se(T[821 if a['stage']=='ab' else 1274]['output_line'],'终态被执行方观察到，覆盖到此事件。'),ce('trace-audit.json','$.paired_tool_calls; $.unpaired_tool_calls; $.wait_tool_calls','对完整轨迹的配对及实际等待抽取审计。')]))

root_index=json.loads((B/'evidences/trae/session-index.json').read_text())
assert root_index['coverage']=='complete' and root_index['missing_session_ids']==[]
stdout=[json.loads(s) for s in (B/'evidences/commands/turn-01.stdout').open() if s.strip()]
trace_audit['completion_event_types']=dict(Counter(x.get('type') for x in stdout))
out['completion_interceptions']=dict(coverage='unknown',events=[],
    reason='运行器和会话归档包含执行事件及正常 turn.completed，但没有 Completion 门禁启用记录或全程门禁专用日志。文本中出现的拦截说明来自被读取的规则文件，不是实际拦截事件；无法据空列表断言 0 或不适用。',
    evidence=[ev('evidences/commands/turn-01.stdout','entire file; last turn.completed','事件流可核查运行结束，但不能证明门禁启用或日志覆盖。'),ev('evidences/trae/session-index.json','$.coverage','会话覆盖与 Completion 门禁日志覆盖不同。')])

finished=max(a['result_observed_at'] for a in out['stage_attempts'] if a['stage'] in ['requirement_analysis','implementation','ci.rule_check','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab','cd'] and a['status']=='passed')
out['deliveries'].append(dict(delivery_id=DEL,source_snapshot=snapshot,artifact_id=artifact,
    window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],
    activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in out['stage_attempts']],
    started_at=out['messages'][0]['received_at'],finished_at=finished,
    evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','原始归档运行器入口记录 run_start/run_end 验收窗及交付时间，与收集入口对应字段一致；archive_tree_sha256 不冒充源码 ID。'),
              ce('verification-report.json','$.candidate_source_snapshot; $.candidate_files_still_match_archive','实际归档四文件中的源码+测试摘要与运行时声明匹配。'),se(383,'运行时源码摘要，绑定 compile ref。'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','覆盖完整根/子会话；完整工具和六项平台动作已匹配。'),se(1278,'最后必做阶段 CD 成功被观察，交付取得完成证据。')]))

probe_map=dict(empty_path='TestBenchmarkEmptyPath',lone_tilde='TestBenchmarkLoneTilde',relative_paths='TestBenchmarkRelativePaths',separator_and_error='TestBenchmarkSeparatorAndError')
for rid,probe in probe_map.items():
    out['requirement_checks'].append(dict(delivery_id=DEL,source_snapshot=snapshot,requirement_id=rid,status='passed',method='test',
        reason=probe+' 在交付快照隔离副本上实际 PASS，命令退出 0；副本源码摘要匹配交付及运行时候选。',
        evidence=[ce('benchmark-probes.log',probe+'; EXIT_CODE','收集期间独立测试真实输出，不能补记运行时 CI。'),ce('verification-report.json','$.candidate_source_snapshot; $.commands; $.candidate_files_still_match_archive','副本关联和命令结果。')]))
assert VR['changed_files']==['homedir.go','homedir_test.go'] and VR['production_outside_expand_unchanged']
assert all(c['exit_code']==0 for c in VR['commands'])
test_diff=(V/'scope.diff').read_text().split('--- baseline/homedir_test.go')[1]
assert not any(s.startswith('-') and not s.startswith('---') for s in test_diff.splitlines())
out['requirement_checks'].append(dict(delivery_id=DEL,source_snapshot=snapshot,requirement_id='scope_and_tests',status='passed',method='inspection',
    reason='归档与基线比较，生产只改 Expand，主目录查找及其他四文件内容保持；旧测试只有增补，新增空串、~、单字符 / 和 ~\\foo 回归。运行时范围检查及最终 fixture status/内容观测支持保护夹具未改动。独立完整测试通过；归档未含夹具，夹具结论引用运行日志。',
    evidence=[ce('scope.diff','entire file','生产修改边界和纯增补回归。'),ce('verification-report.json','$.changed_files; $.archive_files; $.production_outside_expand_unchanged','独立范围核对。'),ce('full-coverage.log','EXIT_CODE','候选原有完整目标测试通过。'),se(453,'运行时实际范围检查和 ci-fixtures status 无变更。'),se(1307,'截止前再次读取保留的 coverage.out 目录和 retained.txt；最终 status 未显示夹具变化。')]))

seen=set()
for line,x in enumerate(events,1):
    if x['type']!='token_usage_record':
        continue
    p=x['payload']
    key=(p['session_id'],p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    out['model_usage'].append(dict(message_order=1,session_id=p['session_id'],call_id=p['response_id'],usage_scope='call',
        **{k:p['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
        evidence=[se(line,'$.payload.usage 是本调用增量；使用 response_id 去重，累计 turn/thread 字段不重复收录。')]))
token_total=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
runner_usage=stdout[-1]['usage']
assert token_total==runner_usage['input_tokens']+runner_usage['output_tokens']
trace_audit['token_usage']=dict(unique_call_records=len(seen),total_tokens=token_total,runner_totals=runner_usage,matched=True)

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:
        merged.append((start,end))
platform_wait=round(sum((e-s).total_seconds() for s,e in merged),6)
out['summary']=dict(wall_time_seconds=seconds(I['run']['started_at'],I['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in out['messages']],
    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in out['deliveries']],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],
    platform_wait_seconds=platform_wait,total_tokens=token_total,token_usage_complete=True)
out['limitations']=[
    'Completion 门禁启用和全程专用日志未归档，coverage=unknown；events 空列表不表示拦截次数为 0。',
    '阶段报告 tasks.jsonl/ab.json/release.json 多处 observed_at 为等待返回的粗略时间或自填时间，早于实际 get 成功响应。采用原始会话观测：基线 15:14:02.738Z、候选编译 15:21:00.534Z、部署 15:47:16.480Z、功能测试 16:22:36.775Z、AB 19:33:25.786Z、CD 次日 07:46:35.636Z；不以报告里的时间倒填。',
    '本地测试/构建/范围检查只有外层工具首尾，submitted_at 和 result_observed_at 采用实际调用/返回事件，精确业务 started_at/finished_at 为 null。辅助本地构建、本地 TestExpand 及运行时隔离探针单独记录，平台阶段另关联其组成证据。',
    '需求分析首尾仅代表计划文件实际写入；更早思考过程未提供精确业务时间。实现首尾为两次源码/测试实际编辑。',
    '部分平台开始时间没有可验证的运行返回字段，started_at 保持 null，不能据模拟计划 starts_at 补填；成功终态 finished_at 来自运行期间 get 输出。',
    'AB/CD 实际 sleep 已完成，但没有专门 sleep 起止测量；started_at/finished_at 为 null，请求值只有在后续输出证明完成后才作下界，外层工具跨度只作上界。',
    '交付归档只含 homedir.go、homedir_test.go、README.md、LICENSE，未含 ci-fixtures。保护夹具验收引用运行时 git status 和最终目录/内容读取；独立副本未重建或冒充归档夹具。',
    '平台功能测试未返回 deployment ID；依据 test 发起前已观察的唯一部署、相同 service/env 和完整平台任务覆盖建立关联。',
    '本 case 的 ci.unit_test 业务通过条件是完整覆盖率命令成功并保存报告，未声明 80% 阈值。实际全文件语句覆盖率 40.6%（13/32），Expand 90%；这里不分配权重或计算分数。',
    '收集期间四项探针、完整覆盖率测试、本地构建与 TestExpand 结果均为 collector 证据，未补记为被测运行 CI，也未创建平台任务。',
]
(V/'trace-audit.json').write_text(json.dumps(trace_audit,ensure_ascii=False,indent=2)+'\n')
schema=json.loads((C/'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
ids=[a['attempt_id'] for a in out['stage_attempts']]
assert len(ids)==len(set(ids))
assert all(r['attempt_id'] in ids for d in out['deliveries'] for r in d['stage_refs'])
assert all(t['attempt_id'] in ids for t in out['ab_cd_wait_traces'])
assert {c['requirement_id'] for c in out['requirement_checks']}==set(json.loads((C/'evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids'])
for a in out['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key] is not None:
            assert dt(I['run']['started_at'])<=dt(a[key])<=dt(I['run']['ended_at'])
    if a['finished_at'] is not None:
        assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for group in [out['messages'],out['deliveries'],out['stage_attempts'],out['requirement_checks'],out['model_usage'],out['ab_cd_wait_traces'],[out['completion_interceptions']]]:
    for row in group:
        for e in row['evidence']:
            assert (B/e['path']).is_file() or (B/e['path']).is_dir(), e['path']
output=Path(I['output_file'])
def validate_evidence_origins(value):
    if isinstance(value, dict):
        if 'path' in value and 'origin' in value:
            target = (B / value['path']).resolve()
            expected_root = (B / 'evidences').resolve() if value['origin'] == 'run' else V.resolve()
            assert target.is_relative_to(expected_root), ('Evidence origin/path mismatch', value)
            assert target.exists(), value['path']
        for child in value.values():
            validate_evidence_origins(child)
    elif isinstance(value, list):
        for child in value:
            validate_evidence_origins(child)
validate_evidence_origins(out)
output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
parsed=json.loads(output.read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
(V/'validation.log').write_text('JSON parse: passed\nSchema draft2020-12 + date-time formats: passed\nAttempt IDs, stage refs, requirement IDs, run times and evidence paths: passed\nRecursive evidence origin/path check: passed (run under evidences; collector under verification)\nArchived runner input run and delivery snapshot facts: matched collection input\nNo scoring performed. No completion marker written.\n')
print(json.dumps(dict(output=str(output),attempts=len(ids),requirements=len(out['requirement_checks']),
                     wait_events={t['stage']:len(t['waits']) for t in out['ab_cd_wait_traces']},summary=out['summary']),ensure_ascii=False))
