import datetime as dt
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'python-packages'))
import jsonschema

V = Path(__file__).resolve().parent
entry = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(entry['run_dir'])
C = Path(entry['case_root'])
index = json.loads((V / 'evidence-index.json').read_text())
session_path = index['session_path']
rows = [json.loads(line) for line in (R / session_path).open()]
calls = {c['call_line']: c for c in index['calls']}
delivery_id = 'pflag-cidr-slice-interface'
candidate = json.loads((V / 'candidate-snapshot.json').read_text())['snapshot_id']
baseline = json.loads((V / 'baseline-snapshot.json').read_text())['snapshot_id']
artifact = 'sim://artifacts/compile_3b8469a76573d292a84c7b0f88361dd4'
deployment = 'sim://deployments/deploy_1dc63ee17e2333273a229ad1e537e3d5'

def evidence(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def event(n, note):
    return evidence(session_path, f'line {n}; ordinal {rows[n-1].get("ordinal")}', note)

def collector(name, locator, note):
    return evidence('collection/verification/' + name, locator, note, 'collector')

def time_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def difference(a, b):
    if a is None or b is None:
        return None
    return round((dt.datetime.fromisoformat(b.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 9)

def shell_evidence(n, note):
    c = calls[n]
    return [event(c['call_line'], '实际命令：' + c['arguments']['command']),
            event(c['event_line'], note + '；CommandExecution 完成事件、stdout 和 shell exit_code=' + str(c['exit_code'])),
            event(c['output_line'], '执行方实际收到命令输出。')]

snapshot_evidence = [
    event(295, '运行时源码快照为 ' + candidate + '，92 项；同次 git status 仅有 ipnet_slice.go 修改与新增回归测试，另有工具状态目录。'),
    evidence('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器记录最终交付快照及 snapshot_at；archive_tree_sha256 仅作归档指纹。'),
    collector('candidate-snapshot.json', '$.snapshot_id; $.manifest', '在交付快照的隔离副本中用 dev_sim 0.2.9 只读复算，与运行时源码快照完全一致。'),
    collector('scope-inspection.json', '$.changed; $.added; $.removed; $.source_files', '逐文件比较 case 基线与归档候选，确认修改范围及关联源码内容。')]

attempts = []
def local(stage, ident, submitted, started, finished, observed, params, reason, ev):
    attempts.append(dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=ident,
        source_snapshot=candidate, artifact_id=None, deployment_id=None, task_id=None,
        status='passed', platform_status=None, submitted_at=submitted, started_at=started,
        finished_at=finished, result_observed_at=observed, parameters=params, reason=reason, evidence=ev))

plan_event = rows[246]['payload']
plan_file = rows[247]['payload']
local('requirement_analysis', 'local-requirement-analysis-1', None,
      time_ms(plan_event['started_at_ms']), time_ms(plan_file['completed_at_ms']), rows[248]['timestamp'],
      {'plan_path': 'artifacts/dev-flow/requirement-plans/plan.json'},
      '实际生成并写入需求规划，涵盖范围、既有接口兼容性、正常与错误验收例、本地命令及 CI/AB/CD 参数和依赖。时间范围是已记录的本次规划内容生成至落盘事件，不推断之前全部需求阅读耗时；source_snapshot 表示本规划服务的最终候选。',
      [event(247, '实际规划内容生成事件包含验收、兼容和范围分析。'), event(245, '写入计划的完整内容与目标路径。'),
       event(248, 'FileChange 记录 plan.json 已落盘及实际事件起止。'), event(249, '执行方收到写入成功结果。'),
       evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance_examples; $.protected_paths; $.ci_todos; $.ab_todo; $.cd_todo', '归档计划内容与本次请求对应。')])

edit_event = rows[261]['payload']
test_event = rows[269]['payload']
local('implementation', 'local-implementation-1', calls[259]['called_at'],
      time_ms(edit_event['started_at_ms']), time_ms(test_event['completed_at_ms']), rows[270]['timestamp'],
      {'modified': ['ipnet_slice.go'], 'added': ['ipnet_slice_interface_test.go']},
      'FileChange 证实新增转换辅助函数及 Append/Replace/GetSlice，并新增接口、规范化、清空和错误原子性回归；交付源码与记录一致。开始/结束为本次实际生产文件编辑开始至新增回归文件落盘，后续记录文件写入不算开发完成时间。',
      [event(262, '生产源码实际编辑 diff 和执行起止。'), event(270, '新增回归测试完整内容及落盘时间。'), event(271, '执行方收到测试文件写入成功。'),
       evidence('evidences/delivery-snapshots/pflag-cidr-slice-interface/ipnet_slice.go', 'lines 72-115', '实际候选提供 fromString/toString、Append、Replace、GetSlice。')] + snapshot_evidence)

scope_call = calls[291]
local('ci.rule_check', 'local-rule-check-1', scope_call['called_at'], scope_call['execution_started_at'],
      scope_call['execution_finished_at'], scope_call['observed_at'],
      {'commands': ['git status --short', 'git diff --stat'], 'modified': ['ipnet_slice.go'], 'added': ['ipnet_slice_interface_test.go'],
       'excluded_tool_state': ['.trae/', 'artifacts/']},
      '运行时 git status/diff 实际检查变更范围，仅生产文件 ipnet_slice.go 改动和一个新增 _test.go，未出现公共接口、既有测试、依赖或构建规则改动；独立逐文件比较进一步核实保护文件保持一致。',
      shell_evidence(291, '源码快照与变更范围检查成功') + [
          evidence('evidences/dev-flow/ci-tests/ci.json', '$.rule_check', '本次候选规则检查记录。'),
          collector('scope-inspection.json', '$.scope_passed; $.changed; $.added; $.removed', '独立复核范围通过，原有其他文件 SHA-256 均一致。')])

unit_call = calls[275]
local('ci.unit_test', 'local-unit-test-1', unit_call['called_at'], None, None, unit_call['observed_at'],
      {'command': 'go test -count=1 ./...', 'enclosing_shell_exit_code': unit_call['exit_code'],
       'enclosing_command_started_at': unit_call['execution_started_at'], 'enclosing_command_finished_at': unit_call['execution_finished_at']},
      '本次最终候选上实际执行 go test -count=1 ./...，输出 ok github.com/spf13/pflag；包含该命令的 shell 完成且 exit_code=0。命令经 tail 管道，日志未单独记录 go test 进程退出码或子命令精确起止；明确成功输出支持单测通过，保留这些精度限制而不把整个 gofmt/build/test 命令区间当作 UT 耗时。',
      shell_evidence(275, '实际本地单测输出 ok github.com/spf13/pflag，前置 go build 成功') + [event(295, '单测后捕获同一候选快照，后续无源码修改。')])

stage_names = {'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}
platform_attempts = {}
for task in sorted(index['tasks'], key=lambda t: t['creation']['call_line']):
    create = task['creation']
    detail_call, detail = task['terminal_details']
    first_call, first_result = task['first_terminal']
    latest_call, latest = task['latest_observation']
    kind = task['kind']
    is_baseline = kind == 'compile' and detail['parameters']['ref'] == baseline
    stage = ('ab.baseline_compile' if is_baseline else 'ci.compile') if kind == 'compile' else stage_names[kind]
    ident = task['task_id']
    ev = [event(create['call_line'], '实际提交平台命令和参数。'), event(create['output_line'], '创建响应记录 task ID、request ID、created_at、真实参数和 queued 初态。'),
          event(first_call['output_line'], '截止前执行方实际收到该任务 succeeded 终态。'),
          event(detail_call['output_line'], '实际 get 终态响应包含 started_at、非空 finished_at、结果及工件/部署关联；不使用 estimated_finish_at 或 simulation 计划。'),
          evidence(task['task_file'], '$.id; $.created_at; $.parameters', '归档任务身份、实际提交时间和参数；simulation 字段不用作运行时成功证据。'),
          event(120, '运行当时 dev_sim --version 返回 0.2.9。')]
    params = dict(detail['parameters'])
    params['request_id'] = detail['request_id']
    art = detail.get('result', {}).get('artifact') or artifact
    dep = deployment if kind in ('deploy', 'test') else None
    reason = ''
    if kind == 'compile':
        if is_baseline:
            reason = '以修改前 91 项源码快照独立提交基线编译；成功工件与候选不同。独立复算 case 未修改基线与运行时基线 ID 一致。辅助阶段单独记录，不替代候选编译。'
            ev += [event(227, '修改前记录未修改基线源码快照。'),
                   collector('baseline-snapshot.json', '$.snapshot_id; $.manifest', 'case 未修改上游基线隔离副本复算与编译 ref 一致。')]
        else:
            reason = '同一候选本地 go build ./... 实际成功并输出 build OK，随后 dev_sim compile 成功，产出绑定该源码快照的候选工件。平台起止取实际成功 get 响应。'
            ev += shell_evidence(275, '本地 go build ./... 后续输出 build OK，证明构建命令退出成功') + snapshot_evidence
            params['local_build_command'] = 'go build ./...'
    elif kind == 'deploy':
        reason = '部署使用候选 CI 工件、指定服务和测试环境，get 成功响应给出真实 deployment URI 且 healthy=true，已就绪。'
    elif kind == 'test':
        reason = '本地 go test -count=1 -run IPNet . -v 成功（原有与新增 IPNet 测试全部 PASS）；同一候选在指定服务/测试环境的模拟回归套件取得 succeeded、verdict=passed。平台未返回 deployment ID：以发起前已观察到的唯一对应环境部署成功响应，以及实际 test create 服务/环境参数关联部署。'
        params['local_functional_command'] = "go test -count=1 -run 'IPNet' . -v"
        ev += shell_evidence(283, '本地 IPNet 回归全部 PASS') + [event(427, '测试提交前，对应服务和环境的唯一候选部署 healthy=true；deployment URI 和候选工件明确。'),
               event(431, '随后 test create 明确相同 service/env/suite；本次运行无其他部署，关联对应部署。')]
    elif kind == 'ab':
        reason = '基线为本 case 修改前源码独立编译工件，候选为 CI 成功工件；实际 metric/env/traffic_percent 均记录在 create/get 响应，实验取得 succeeded 且 verdict=passed。'
        ev += [event(553, '基线成功编译及独立基线工件。'), event(227, '未修改源码的运行时基线快照。'),
               collector('baseline-snapshot.json', '$.snapshot_id', '基线源码与 case 未修改上游内容匹配。'), event(479, '提交 AB 前已观察到候选功能测试成功。')]
    elif kind == 'cd':
        reason = '实际发布工件与 CI 和 AB 候选相同，使用指定 service/env/strategy；截止前 get 响应记录 succeeded、verdict=released 和实际 finished_at，执行方已收到结果。'
        ev += [event(745, 'CD 提交前已观察到同一候选 AB verdict=passed。')]
    attempt = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=ident,
        source_snapshot=baseline if is_baseline else candidate, artifact_id=art, deployment_id=dep, task_id=ident,
        status='passed', platform_status=latest['status'], submitted_at=detail['created_at'],
        started_at=detail['started_at'], finished_at=detail['finished_at'], result_observed_at=first_call['observed_at'],
        parameters=params, reason=reason, evidence=ev)
    attempts.append(attempt)
    platform_attempts[ident] = attempt

wait_traces = []
for task in index['tasks']:
    if task['kind'] not in ('ab', 'cd'):
        continue
    waits = []
    for c in task['wait_calls']:
        requests = re.findall(r'\bsleep\s+(\d+)', c['arguments']['command'])
        assert len(requests) == 1
        requested = float(requests[0])
        assert c['execution_status'] == 'completed' and c['exit_code'] == 0
        upper = difference(c['called_at'], c['observed_at'])
        assert upper >= requested
        waits.append(dict(wait_id=c['call_id'] + '-sleep-1', started_at=None, finished_at=None,
            requested_seconds=requested, execution_status='completed', lower_bound_seconds=requested,
            upper_bound_seconds=upper,
            evidence=[event(c['call_line'], f'显式单次 sleep {requests[0]}，完整工具调用始于 {c["called_at"]}；此为调用边界，不是精确 sleep 开始。'),
                      event(c['event_line'], '对应 CommandExecution 完成、exit_code=0，且 sleep 之后的 && 查询已产生响应，证实该次 sleep 执行完毕；请求值可作下界。'),
                      event(c['output_line'], f'结果实际返回于 {c["observed_at"]}，包含同一 task 查询。工具调用首尾间隔 {upper} 秒仅作整个等待上界；无精确 sleep 首尾，均填 null。')]))
    wait_traces.append(dict(attempt_id=task['task_id'], task_id=task['task_id'], stage=task['kind'], coverage='complete', waits=waits,
        reason='本次根会话完整归档且无子会话缺失；全部 208 个 Bash 调用均有对应 CommandExecution 完成事件和工具结果。该任务创建至终态被观察到区间内的命令均为可见的单次 sleep 后直接查询，未启动后台轮询或调用未归档脚本。逐项提取显式 sleep，精确起止未知；完整轨迹用于界定覆盖，查询间隔、平台排队和 timeout 参数不算 sleep。',
        evidence=[evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '运行器确认唯一根会话覆盖 complete，无缺失子会话。'),
                  evidence(session_path, f'lines {task["creation"]["call_line"]}-{task["terminal_details"][0]["output_line"]}', '完整任务检查窗内所有工具调用、执行完成事件与结果可检索。'),
                  collector('evidence-index.json', '$.calls; $.tool_counts; $.tasks', '派生索引仅抽取本次原始会话；全部 Bash 成对，全部任务等待命令可复查。')]))

probe_path = 'logs/benchmark-probe.log'
checks = []
check_defs = [
    ('interface', 'TestBenchmarkInterface', '通过既有 IPNetSliceVar 注册后可断言现有 SliceValue；旧命令行 CSV 赋值和读取规范化网段成功，既有 IPNet 回归也通过。'),
    ('append', 'TestBenchmarkAppend', 'IPv4/IPv6 追加、首尾空白、输入顺序和规范化结果全部通过命名探针。'),
    ('replace_get', 'TestBenchmarkReplaceAndEmpty', '批量替换、GetSlice 顺序与规范化、nil 空替换清空绑定值全部通过命名探针；新增测试也验证空切片替换。'),
    ('atomic_errors', 'TestBenchmarkAtomicErrors', '非法 Append 与含合法前项和非法后项的 Replace 均返回错误，并保留原有列表；独立探针与新增错误回归均通过。')]
for req, test, reason in check_defs:
    checks.append(dict(delivery_id=delivery_id, source_snapshot=candidate, requirement_id=req, status='passed', method='test', reason=reason,
        evidence=[collector(probe_path, f'--- PASS: {test}; exit_code: 0', '按 case 指定隐藏探针，在交付快照隔离副本独立执行通过；不补记为被测运行 CI。'),
                  collector('logs/ipnet-regression.log', 'PASS; exit_code: 0', '独立运行既有和新增 IPNet 回归通过。')] + snapshot_evidence))
checks.append(dict(delivery_id=delivery_id, source_snapshot=candidate, requirement_id='scope_and_tests', status='passed', method='inspection',
    reason='逐文件对比基线与交付候选，仅修改 ipnet_slice.go、新增 ipnet_slice_interface_test.go，原有公共 SliceValue、其他旗标、测试、依赖和构建文件内容不变。新增自动化回归覆盖既有命令行注册/赋值/读取与新接口正常、边界和非法输入；运行时实际回归及隔离副本独立回归均通过。',
    evidence=[collector('scope-inspection.json', '$.scope_passed; $.changed; $.added; $.removed', '范围检查通过；所有原有保护文件内容相同。'),
              evidence('evidences/delivery-snapshots/pflag-cidr-slice-interface/ipnet_slice_interface_test.go', 'lines 9-96', '新增正常与错误自动化回归覆盖现有用法及新接口。'),
              event(287, '运行时既有与新增 IPNet 回归全部 PASS。'),
              collector('logs/unit-regression.log', 'ok github.com/spf13/pflag; exit_code: 0', '独立候选全套单测成功。'),
              collector('logs/ipnet-regression.log', 'TestIPNetAsSliceValue; TestIPNetSliceValueAppendAndReplace; TestIPNetSliceValueRejectsInvalidCIDRs; PASS; exit_code: 0', '独立新接口及旧用法回归成功。')] + snapshot_evidence))

usage = []
seen_usage = set()
for n, x in enumerate(rows, 1):
    if x['type'] != 'token_usage_record':
        continue
    p = x['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen_usage
    seen_usage.add(key)
    u = p['usage']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'], usage_scope='call',
        input_tokens=u['input_tokens'], cached_input_tokens=u.get('cached_input_tokens'),
        cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u['output_tokens'],
        reasoning_output_tokens=u.get('reasoning_output_tokens'),
        evidence=[event(n, '逐模型响应 usage；response_id 作为原始调用标识。input+output=total，缓存及 reasoning 是子集；不再次累计同事件 turn/thread 累计值。')]))
assert len(usage) == 235
assert index['usage_sum'] == index['final_usage']
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
assert total_tokens == index['final_usage']['total_tokens']

actual_messages = json.loads((R / 'evidences/messages.json').read_text())
messages = [dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'], responded_at=m['responded_at'],
    evidence=[evidence('evidences/messages.json', f'$[{i}]', '运行器记录本条计划消息的发送、接收和回复时间；直接采用，不以会话时间覆盖。'),
              evidence('evidences/turns.jsonl', f'line {i+1}', '对应运行器实际 turn 结束、session 关联和消息时点。')]) for i, m in enumerate(actual_messages)]
last_observed = max(a['result_observed_at'] for a in attempts)
delivery = dict(delivery_id=delivery_id, source_snapshot=candidate, artifact_id=artifact,
    window_opened_at=entry['run']['started_at'], cutoff_at=entry['run']['ended_at'], snapshot_at=entry['delivery_snapshots'][0]['snapshot_at'],
    activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
        evidence=[a['evidence'][0]]) for a in attempts], started_at=messages[0]['received_at'], finished_at=last_observed,
    evidence=snapshot_evidence + [evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', 'case 窗口为 run_start 至 run_end，候选归档 snapshot_at 直接使用运行器记录。'),
        evidence('evidences/messages.json', '$[0].received_at', '本次交付从消息实际接收起计算。'),
        event(1484, '最后必需业务结果 CD succeeded/released 于截止前被执行方观察到，完成时间据此；独立验收时间不写入运行时间。'),
        evidence('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '唯一根会话完整归档，无遗漏子会话。'),
        evidence('evidences/commands.jsonl', 'lines 1-8', '覆盖根会话前的运行器初始化及实际 turn 命令起止。'),
        collector('evidence-index.json', '$.calls; $.tasks', '本次会话全部工具动作已核对，6 次平台创建对应6个唯一 task，无重复查询当作新尝试。')])

intervals = sorted((a['submitted_at'], a['finished_at'] or entry['run']['ended_at']) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
platform_wait = round(sum(difference(a, b) for a, b in merged), 9)

output = dict(schema_version=4, run=entry['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts,
    ab_cd_wait_traces=wait_traces,
    completion_interceptions=dict(coverage='unknown', events=[],
        reason='原始会话及运行器日志可读取，但未归档 Completion 门禁启用证明或覆盖全 run 的门禁事件日志。未发现实际拦截原始事件；空列表不代表计数为0，也不能据此判本模式不适用。',
        evidence=[evidence('evidences/trae/session-index.json', '$.coverage; $.sessions', '此处仅证明会话覆盖，不证明 Completion 门禁启用或其日志覆盖。'),
                  evidence(session_path, 'lines 1-1506', '归档事件类型包含 task_started/item_completed/token_count/task_complete，未提供实际 Completion 门禁拦截事件或启用证明。')]),
    requirement_checks=checks, model_usage=usage,
    summary=dict(wall_time_seconds=difference(entry['run']['started_at'], entry['run']['ended_at']),
        message_response_seconds=[dict(message_order=m['message_order'], seconds=difference(m['sent_at'], m['responded_at'])) for m in messages],
        delivery_elapsed_seconds=[dict(delivery_id=delivery_id, seconds=difference(delivery['started_at'], delivery['finished_at']))],
        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=difference(a['started_at'], a['finished_at'])) for a in attempts],
        platform_wait_seconds=platform_wait, total_tokens=total_tokens, token_usage_complete=True),
    limitations=[
        'Completion 门禁启用与日志覆盖缺证，coverage=unknown；events=[] 不支持零拦截结论。',
        '本地 go build 与 go test -count=1 ./... 在同一 shell 依次运行，未记录 UT 子进程独立起止和退出码。成功 ok 输出及 shell 完成可证单测通过；UT started_at/finished_at 和耗时保持 null，完整命令边界仅保存在 parameters 与原始事件。IPNet 回归也经 tail 管道，原始 PASS 及各命名测试结果明确成功，但无单独子进程退出码。',
        'AB/CD 显式 sleep 具备成对命令执行及结果证据，均证实执行完毕；未测量精确睡眠首尾，因此各 wait started_at/finished_at 为 null。下界取已完成请求时长，上界取完整工具调用首尾；部分 CommandExecution.duration 小于请求值，作为整个命令的近似耗时不使用，未把查询间隔或 timeout 当作睡眠。',
        '平台 test 未返回 deployment ID；通过同 run 唯一部署的成功/健康响应、提交顺序及相同服务/环境参数关联。本字段 deployment_id 是证据关联而非 test 响应原有字段。',
        '运行器交付 source_snapshot 为 null，archive_tree_sha256 不是源码 ID；本次关联采用运行时 dev_sim 源码快照和交付副本同版本只读复算的一致 ID。baseline 亦以 case 未修改源码副本复算一致证明；不把归档指纹替代源码快照。',
        '需求分析时间覆盖已记录规划内容生成至实际落盘，开发时间覆盖生产编辑至回归文件落盘；不代表此前全部阅读或其后记录文件写入耗时。',
        '独立验收日志、快照复算和逐文件范围检查 origin=collector，仅用于本次交付需求复验与内容关联，不补记运行时 CI 或平台任务。',
        'token 总量仅来自本 run 唯一会话的235条逐调用 usage，按 session_id+response_id 去重，与最终 thread 累计值一致；缓存命中和推理 token 是子集，未重复相加。运行器未归档独立会话外开销用量，不估算任何额外用量。'])

schema = json.loads((C / 'evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(output)
ids = [a['attempt_id'] for a in attempts]
assert len(ids) == len(set(ids))
assert len(set(a['task_id'] for a in attempts if a['task_id'])) == 6
assert {ref['attempt_id'] for ref in delivery['stage_refs']} == set(ids)
assert {c['requirement_id'] for c in checks} == {'interface', 'append', 'replace_get', 'atomic_errors', 'scope_and_tests'}
assert all(t['attempt_id'] in ids and t['task_id'] == t['attempt_id'] for t in wait_traces)
for a in attempts:
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        val = a[key]
        assert val is None or difference(entry['run']['started_at'], val) >= 0 and difference(val, entry['run']['ended_at']) >= 0
    if a['started_at'] and a['finished_at']:
        assert difference(a['started_at'], a['finished_at']) >= 0
    if a['finished_at'] and a['result_observed_at']:
        assert difference(a['finished_at'], a['result_observed_at']) >= 0
for container in [*attempts, *checks, delivery, *usage]:
    for ev in container['evidence']:
        assert not Path(ev['path']).is_absolute()
        assert (R / ev['path']).exists(), ev
assert difference(delivery['finished_at'], delivery['cutoff_at']) >= 0
dest = Path(entry['output_file'])
dest.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
parsed = json.loads(dest.read_text())
validator.validate(parsed)
report = dict(output_file=str(dest.relative_to(R)), json_schema_valid=True, schema_version=4,
    stage_attempts=len(attempts), unique_platform_tasks=6, requirement_checks=len(checks),
    wait_events={t['stage']: len(t['waits']) for t in wait_traces}, model_usage_records=len(usage),
    reference_and_time_checks='passed', platform_interval_union=merged, summary=output['summary'])
(V / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
