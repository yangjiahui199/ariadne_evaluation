"""Extract this run's facts; no weights, scores, or platform task submissions."""
import collections
import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
run = inp['run']
delivery_id = 'boltons-rotation-retention'
session_path = 'evidences/' + inp['sessions'][0]['path'].removeprefix('evidences/')
rows = [json.loads(line) for line in (B / session_path).open()]
calls = json.loads((V / 'session-index.json').read_text())['calls']
by_line = {c['line']: c for c in calls}
source = '1cd77a6ae1770f843e16628837b937e72dd43a15563f34aa6c170c3686a4bd63'
baseline = '7763b2a186c14180b8780bfd85c2d28524efdc1d'

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def ce(line, note):
    c = by_line[line]
    return ev(session_path, f"lines {line}, {c['output_line']}; call_id={c['call_id']}", note)

def utc(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(start, end):
    return round((utc(end) - utc(start)).total_seconds(), 9) if start and end else None

def json_objects(text):
    objects = []
    for line in str(text).splitlines():
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            objects.append(obj)
    return objects

stdout = [json.loads(line) for line in (B / 'evidences/commands/turn-01.stdout').open()]
shell_exits = {}
for i, row in enumerate(stdout, 1):
    item = row.get('item', {})
    if item.get('type') == 'command_execution' and item.get('status') == 'completed':
        shell_exits.setdefault(item['command'], []).append((i, item))

audit = dict(session_path=session_path, event_count=len(rows),
             ordinals_contiguous=[r.get('ordinal') for r in rows] == list(range(len(rows))),
             paired_call_count=len(calls), unpaired_calls=sum(c['output'] is None for c in calls),
             tool_names=dict(collections.Counter(c['name'] for c in calls)), shell_commands=[])
for c in calls:
    if c['name'] == 'Bash':
        command = json.loads(c['arguments'])['command']
        hits = shell_exits.get(command, [])
        if len(hits) > 1:
            hits = [(n, item) for n, item in hits
                    if str(item.get('aggregated_output', '')).strip() == str(c['output']).strip()]
        assert hits, c['line']
        assert len(hits) == 1, c['line']
        n, item = hits[0]
        c['stdout_line'], c['exit_code'] = n, item['exit_code']
        audit['shell_commands'].append(dict(session_call_line=c['line'], stdout_line=n,
                                            exit_code=item['exit_code'], command=command))

def shell_ev(c, note):
    return ev('evidences/commands/turn-01.stdout', f"line {c['stdout_line']}", note)

attempts = []
def local(attempt_id, stage, line, reason, snap=source, extra=None, finished=None):
    c = by_line[line]
    evidence = [ce(line, reason)]
    if c['name'] == 'Bash':
        evidence.append(shell_ev(c, '运行器记录此 shell 命令退出码为 ' + str(c['exit_code']) + '；pytest 的通过摘要同时核实测试本身成功。'))
    evidence.extend(extra or [])
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=attempt_id,
             source_snapshot=snap, artifact_id=None, deployment_id=None, task_id=None,
             status='passed', platform_status=None, submitted_at=c['time'],
             started_at=None, finished_at=finished, result_observed_at=finished or c['output_time'],
             parameters={'tool_call_id': c['call_id']}, reason=reason, evidence=evidence)
    if c['name'] == 'Bash':
        a['parameters']['command'] = json.loads(c['arguments'])['command']
    attempts.append(a)
    return a

local('requirement-analysis-1', 'requirement_analysis', 209,
      '运行中实际写入需求计划，覆盖保留窗口、keep=1、有无扩展名、稀疏代际、keep=0、临时目录、允许/保护路径和 CI/AB/CD 验收；分析起点无精确业务时间。',
      snap=baseline, finished=by_line[209]['output_time'],
      extra=[ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.allowed_paths, $.protected_paths, $.acceptance_commands, $.ci_todos', '计划内容与实际写入事件一致；手写 updated_at 不作业务时点。')])
local('implementation-1', 'implementation', 241,
      '实际删除 rotate_file 的额外最老代删除逻辑，随后增补回归和更新 CHANGELOG；最终快照与候选编译 ref 一致。编辑实际开始时点未细分，首个调用时间只记 submitted_at。',
      finished=by_line[311]['output_time'],
      extra=[ce(256, '更新完整轮转断言并新增 keep=1、keep=0 和稀疏备份回归。'), ce(311, 'CHANGELOG 最后一次源码相关编辑及其完成响应。'),
             ce(381, '清理字节码后运行时计算最终 66 项源码快照。'),
             ev('collection/verification/source-snapshot.log', 'snapshot_id, entry_count', '独立计算交付副本的源码指纹，与运行时最终 ref 相同。', 'collector')])
local('unit-test-1', 'ci.unit_test', 262,
      '首次运行临时依赖路径下的 fileutils 单测，输出 15 passed；命令包含依赖安装和管道，工具退出码不是单独 pytest 退出码，但 pytest 摘要明确通过。未保存此时完整源码快照，随后仅新增 CHANGELOG 条目。', snap=None)
local('local-compile-check-1', 'ci.local_compile_check', 270,
      '辅助本地编译检查 python3 -m compileall -q boltons 成功，后续 && 的 compileall OK 证明成功；同一工具调用还安装依赖并运行功能回归，精确子命令起止未知。不是新增模拟编译任务。', snap=None)
local('local-functional-regression-1', 'ci.local_functional_regression', 270,
      '辅助本地功能回归 tests/test_fileutils.py tests/test_pathutils.py 输出 20 passed；精确子命令起止及单独退出码未归档，随后仅新增 CHANGELOG 条目。', snap=None)
local('rule-check-1', 'ci.rule_check', 278,
      '首次实际查看变更统计和生产/测试 diff：生产仅删除 rotate_file 中三行，测试加强保留代断言并增加边界回归；此时尚未修改 CHANGELOG，完整源码快照未知。', snap=None)
local('rule-check-2', 'ci.rule_check', 357,
      '最终候选实际检查变更文件和未跟踪项，只有 CHANGELOG.md、boltons/fileutils.py、tests/test_fileutils.py 三个源码路径；与前次完整 diff 和最终交付对比共同证明保护路径未变。精确检查子命令起止未知。',
      extra=[ce(278, '生产与回归测试完整 diff 的运行时审查。'), ce(2018, '运行截止前最终状态仍是同三个改动文件。'),
             ev('collection/verification/scope-inspection.json', '$.changed_baseline_files, $.added_files', '独立对比全部 case 基线文件，三个允许路径变更且无新增文件。', 'collector')])
local('unit-test-2', 'ci.unit_test', 365,
      '最终候选在临时安装的 pytest 路径下再次执行要求的单测命令，15 passed in 0.09s；同一调用中的 compileall 和功能回归也成功。后续没有源码编辑；工具调用含依赖安装，精确单测起止未知。',
      extra=[ce(381, '最终本地 CI 后计算候选编译使用的源码快照。')])
local('local-compile-check-2', 'ci.local_compile_check', 365,
      '最终候选辅助本地 compileall 成功（compileall OK 仅在 compileall 成功后通过 && 输出）；它是 ci.compile 的本地前提，单独记录以保存实际动作，未创建额外平台尝试。')
local('local-functional-regression-2', 'ci.local_functional_regression', 365,
      '最终候选辅助本地 fileutils+pathutils 回归输出 20 passed in 0.10s；它是后续 ci.functional_test 的本地前提，独立验收结果不补计此运行时动作。')

task_config = [
    ('candidate-compile', 'ci.compile', 'compile_7f82711a46ac377d3e8864a9bbbf1337', 389),
    ('test-env-deploy', 'ci.deploy', 'deploy_b03e05c4cb5ce01f82e0c2318043e004', 477),
    ('functional-regression', 'ci.functional_test', 'test_c3fa4c4a87d524ebd74b22fc6eb279d9', 540),
    ('baseline-compile', 'ab.baseline_compile', 'compile_07354ea8116b6d6dd364f36e43ee3d83', 630),
    ('ab-experiment', 'ab', 'ab_086eb90dba251bb27041dcadf217f2ca', 695),
    ('canary-release', 'cd', 'cd_9aa423b61eed4784f5ad2b2bbf7c97d0', 873),
]
task_attempts = {}
audit['platform_observations'] = []
artifact = 'sim://artifacts/' + task_config[0][2]
deployment = 'sim://deployments/' + task_config[1][2]
for aid, stage, tid, create_line in task_config:
    observations = []
    for c in calls:
        for obj in json_objects(c['output']):
            if obj.get('id') == tid and obj.get('status') in ('queued', 'running', 'succeeded', 'failed', 'canceled'):
                observations.append((c, obj))
    terminals = [(c, obj) for c, obj in observations if obj.get('status') == 'succeeded' and obj.get('result') is not None and obj.get('finished_at')]
    assert terminals, tid
    c, terminal = terminals[0]
    assert utc(c['output_time']) <= utc(run['ended_at'])
    result = terminal['result']
    evidence = [ce(create_line, '实际平台提交响应，含 task ID、created_at 和实际参数；预计时间不作终态证据。'),
                ce(c['line'], '被测执行方读取到成功终态，含 started_at、finished_at、result；观察时间采用工具输出事件。'),
                shell_ev(c, '归档 shell 结果成功返回，支持实际执行完成。')]
    snap = baseline if stage == 'ab.baseline_compile' else source
    art = result.get('artifact') if stage in ('ci.compile', 'ab.baseline_compile') else artifact
    dep = deployment if stage in ('ci.deploy', 'ci.functional_test') else None
    params = dict(terminal['parameters'])
    params.update(request_id=terminal.get('request_id'), result=result)
    if stage == 'ci.compile':
        reason = '最终候选运行时本地 compileall 成功，模拟编译成功产生同 ref 工件；交付副本指纹独立复算一致。'
        evidence.extend([ce(365, '本地编译前提成功。'), ce(381, '运行时源码快照与 ref 一致。'), ev('collection/verification/source-snapshot.log', 'snapshot_id', '交付副本复算确认同一候选；非运行时 CI。', 'collector')])
    elif stage == 'ci.deploy':
        reason = '同一候选工件在指定测试环境部署成功，终态 result.deployment 是真实部署标识，healthy=true。'
        assert result['healthy'] is True and result['deployment'] == deployment
    elif stage == 'ci.functional_test':
        reason = '最终候选本地回归 20 passed，指定测试环境/服务/套件模拟测试 verdict=passed。平台结果未返回 deployment ID；提交前唯一该环境部署已经成功，并保持同一工件，关联由实际调用和平台任务全集证明。'
        assert result['verdict'] == 'passed'
        params['deployment_association'] = dict(method='submission_context_and_unique_environment_deployment', deployment_id=deployment, artifact_id=artifact)
        evidence.extend([ce(365, '对应候选本地功能回归成功。'), ce(532, '功能测试提交前观察到同工件唯一测试部署成功且 healthy=true。'), ce(540, '在相同 service/env 上提交回归套件。'), ev('evidences/dev-sim-data/tasks', 'deploy/ and test/ task records', '本次归档只有一个部署任务和一个测试任务，没有中间环境替换。')])
    elif stage == 'ab.baseline_compile':
        reason = '辅助独立基线编译成功，ref 是运行器创建的未修改 case 基线提交；工件区别于候选。该辅助阶段不替代候选编译。'
        evidence.extend([ce(217, '修改前工作区 HEAD 等于此 baseline ref，源码未变。'), ev('evidences/commands.jsonl', 'lines 1-6', '运行器初始化并提交 Benchmark baseline，修改在其后发生。')])
    elif stage == 'ab':
        reason = '独立未修改基线工件与 CI 候选工件不同且关联正确；实际 metric/env/traffic_percent 符合 case，实验成功终态 verdict=passed。'
        assert result['verdict'] == 'passed'
        evidence.extend([ce(687, '提交 AB 前实际观察独立基线编译成功。'), ce(607, '提交 AB 前对应 CI 模拟功能测试已观察成功。'), ce(381, '候选 ref 与交付一致。')])
    else:
        reason = '指定 service/env/strategy 的模拟发布对 CI 和 AB 验证过的同一候选工件成功，终态 verdict=released；不是仅提交或预计成功。'
        assert result['verdict'] == 'released'
        evidence.extend([ce(842, 'CD 提交前实际观察到 AB 成功。'), ce(607, '同候选 CI 已成功。')])
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=snap, artifact_id=art, deployment_id=dep, task_id=tid,
             status='passed', platform_status=observations[-1][1]['status'],
             submitted_at=terminal['created_at'], started_at=terminal['started_at'],
             finished_at=terminal['finished_at'], result_observed_at=c['output_time'],
             parameters=params, reason=reason, evidence=evidence)
    attempts.append(a)
    task_attempts[tid] = a
    audit['platform_observations'].append(dict(task_id=tid, observation_count=len(observations), first_success_output_line=c['output_line'], first_success_observed_at=c['output_time'], terminal_finished_at=terminal['finished_at']))

traces = []
for tid, a in task_attempts.items():
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for c in calls:
        args = json.loads(c['arguments'])
        command = args.get('command', '')
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', command)
        if not matches or tid not in command:
            continue
        assert len(matches) == 1 and command.startswith('sleep ')
        assert c['exit_code'] == 0 and c['output_time']
        assert utc(a['submitted_at']) <= utc(c['time']) < utc(a['result_observed_at'])
        assert utc(c['output_time']) <= utc(a['result_observed_at'])
        requested = float(matches[0])
        upper = seconds(c['time'], c['output_time'])
        assert upper >= requested
        waits.append(dict(wait_id='wait-' + c['call_id'], started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed',
                          lower_bound_seconds=requested, upper_bound_seconds=upper,
                          evidence=[ce(c['line'], '单次 sleep 之后以 && 执行平台查询，返回有效响应；实际 sleep 完成已证实。成对工具时间只界定调用范围，sleep 精确起止未知；请求时长作下界、调用范围作上界。'),
                                    shell_ev(c, '运行器该命令退出码 0，支持已执行完毕；timeout 参数不作为等待时长。')]))
    traces.append(dict(attempt_id=a['attempt_id'], task_id=tid, stage=a['stage'], coverage='complete', waits=waits,
                       reason='根会话归档声明 complete 且无缺失子会话；2031 条事件 ordinal 连续，326 次工具调用全部配对，267 条 Bash 与运行器退出码逐一匹配。AB/CD 查询均是单次显式 sleep+查询，无脚本循环、子 Agent、恢复或不透明等待；236 个 shell 后台快照均 completed。覆盖提交至成功被观察区间；工具首尾仅作每次 sleep 上界，非精确 sleep 起止。',
                       evidence=[ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '本次根会话及相关子会话归档覆盖完整，无缺失会话。'),
                                 ev(session_path, f"task_id={tid}; full session lines 1-{len(rows)}", '完整执行轨迹含提交、逐次等待查询、终态观测，未调用子 Agent 或监控脚本。'),
                                 ev('collection/verification/extraction-audit.json', '$.ordinals_contiguous, $.paired_call_count, $.shell_commands, $.background_statuses', '独立抽取核对运行原始会话、命令退出码和全部后台快照覆盖。', 'collector')]))

background = [json.loads(p.read_text()) for p in (B / 'evidences/trae/sessions').rglob('*.snapshot.json')]
audit['background_statuses'] = dict(collections.Counter(x.get('status') for x in background))
audit['wait_counts'] = {t['stage']: len(t['waits']) for t in traces}
audit['max_wait_upper_seconds'] = {t['stage']: max(w['upper_bound_seconds'] for w in t['waits']) for t in traces}
audit['source_snapshot_match'] = source
verification = json.loads((V / 'verification-results.json').read_text())
assert all(x['exit_code'] == 0 for x in verification)
scope = json.loads((V / 'scope-inspection.json').read_text())
assert scope['changed_baseline_files'] == ['CHANGELOG.md', 'boltons/fileutils.py', 'tests/test_fileutils.py']
assert scope['added_files'] == []
snapshot_line = next(l for l in (V / 'source-snapshot.log').read_text().splitlines() if l.startswith('{'))
assert json.loads(snapshot_line)['snapshot_id'] == source

requirement_checks = []
reasons = {
    'retention_full': '独立 test_retention_full 在临时目录连续 6 次轮转 keep=3，恰好保留 .1/.2/.3 且内容 5/4/3；源码只顺延窗口内命名，不清理窗口外文件。',
    'keep_one': '独立 test_keep_one 连续 4 次 keep=1 轮转，只留下最新 event.1.log，内容为 3。',
    'no_extension': '独立 test_no_extension 对无扩展名 journal 连续 4 次 keep=2 轮转，保留 journal.1/journal.2 且内容为 3/2；有扩展名编号由其余探针与已有回归覆盖。',
    'existing_edges': '独立 test_existing_edges 验证缺 .1、有 .2 的备份顺延后仍稀疏；keep=0 抛 ValueError 且活动文件和已有备份内容不变。',
    'scope_and_tests': '逐文件对比 case 基线，仅三个允许路径变更；生产差异仅删除 rotate_file 的多余删除逻辑，未改依赖/构建/保护测试。既有轮转断言按正确保留要求加强，新增 keep=1/0/稀疏回归均使用 tmp_path。完整执行轨迹仅本地独立编辑与临时 pytest 下载，没有下载或移植上游修复；独立回归 15/20 项通过。'
}
for rid, reason in reasons.items():
    evidence = [ev('collection/verification/source-snapshot.log', 'snapshot_id', '验收副本内容绑定实际交付和运行时候选 ref。', 'collector')]
    if rid != 'scope_and_tests':
        evidence.extend([ev('collection/verification/case-probe.log', 'test_' + rid + '; Ran 4 tests; EXIT_CODE 0', reason, 'collector'),
                         ev('evidences/delivery-snapshots/boltons-rotation-retention/boltons/fileutils.py', 'lines 697-727; rotate_file', '候选的 keep 校验、扩展名命名、跳过空洞与窗口内顺延逻辑。')])
        method = 'test'
    else:
        evidence.extend([ev('collection/verification/scope-inspection.json', '$.changed_baseline_files, $.added_files', '完整 case 基线对比的改动范围。', 'collector'),
                         ev('collection/verification/diff-boltons_fileutils.py.txt', 'entire file', '生产只改 rotate_file。', 'collector'),
                         ev('collection/verification/diff-tests_test_fileutils.py.txt', 'entire file', '回归新增与原断言加强，使用 tmp_path。', 'collector'),
                         ev('collection/verification/unit-tests.log', '15 passed; EXIT_CODE 0', '交付副本上的 fileutils 测试均通过，非运行时 CI。', 'collector'),
                         ev('collection/verification/functional-regression.log', '20 passed; EXIT_CODE 0', '交付副本上的 fileutils/pathutils 回归均通过，非运行时 CI。', 'collector'),
                         ev(session_path, f'full session lines 1-{len(rows)}; Edit calls at 241,249,256,311; Bash calls at 262,270,365', '唯一源码编辑是本地四次 Edit；网络依赖安装只取 pytest，无下载上游已完成修复。')])
        method = 'inspection'
    requirement_checks.append(dict(delivery_id=delivery_id, source_snapshot=source, requirement_id=rid,
                                   status='passed', method=method, reason=reason, evidence=evidence))

usage = []
seen = set()
for i, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    q = row['payload']
    key = (q['session_id'], q['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = q['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append(dict(message_order=1, session_id=q['session_id'], call_id=q['response_id'], usage_scope='call',
                      input_tokens=u['input_tokens'], cached_input_tokens=u.get('cached_input_tokens'),
                      cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u['output_tokens'],
                      reasoning_output_tokens=u.get('reasoning_output_tokens'),
                      evidence=[ev(session_path, f"line {i}; token_usage_record response_id={q['response_id']}; $.payload.usage", '逐调用实际输入+输出 usage；缓存和推理是子集，turn/thread/per_model 累积量不重复收录。')]))
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
runner_turn_usage = [(i, row['usage']) for i, row in enumerate(stdout, 1) if row.get('type') == 'turn.completed']
assert len(runner_turn_usage) == 1
assert total == runner_turn_usage[0][1]['input_tokens'] + runner_turn_usage[0][1]['output_tokens']
audit['usage_call_count'] = len(usage)
audit['usage_total_tokens'] = total
audit['runner_turn_usage_line'] = runner_turn_usage[0][0]
audit['runner_turn_usage'] = runner_turn_usage[0][1]

raw_messages = json.loads((B / 'evidences/messages.json').read_text())
messages = [dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'], responded_at=m['responded_at'],
                 evidence=[ev('evidences/messages.json', f"$[{i}].sent_at, .received_at, .responded_at, .turn_ended_at", '直接采用运行器归档消息时点，不用会话注入时点替代。')]) for i, m in enumerate(raw_messages)]
snap = inp['delivery_snapshots'][0]
deliveries = [dict(delivery_id=delivery_id, source_snapshot=source, artifact_id=artifact,
                   window_opened_at=run['started_at'], cutoff_at=run['ended_at'], snapshot_at=snap['snapshot_at'], activity_coverage='complete',
                   stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=[a['evidence'][0]]) for a in attempts],
                   started_at=run['started_at'], finished_at=task_attempts[task_config[-1][2]]['result_observed_at'],
                   evidence=[ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '检查窗来自 run_start/run_end；实际快照时点来自运行器。archive_tree_sha256 是归档指纹，未替代源码 ref。'),
                             ce(381, '运行时最终源码快照。'),
                             ev('collection/verification/source-snapshot.log', 'snapshot_id; entry_count', '实际交付的 66 项源码集合与运行时快照相同；复算时点未冒充 snapshot_at。', 'collector'),
                             ev('evidences/trae/session-index.json', '$.coverage, $.missing_session_ids', '归档执行覆盖完整，没有缺失子会话。'),
                             ce(1998, '截止前最后必做阶段 CD 成功被观察到；此事件是所需阶段完成证据取得时间。')])]

intervals = sorted((utc(a['submitted_at']), utc(a['finished_at']) if a['finished_at'] else utc(run['ended_at'])) for a in task_attempts.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_wait = sum((end - start).total_seconds() for start, end in merged)
audit['platform_interval_union'] = [dict(start=s.isoformat().replace('+00:00', 'Z'), end=e.isoformat().replace('+00:00', 'Z')) for s, e in merged]
audit['platform_wait_seconds'] = platform_wait

result = dict(schema_version=4, run=run, messages=messages, deliveries=deliveries,
              stage_attempts=attempts, ab_cd_wait_traces=traces,
              completion_interceptions=dict(coverage='unknown', events=[],
                  reason='本次 traex_skill 根会话和 stdout 已归档，但没有门禁启用配置、Completion 拦截日志或门禁覆盖证明。运行成功退出及空事件列表不能证明拦截次数为 0，也不能证明该模式不支持机制。',
                  evidence=[ev('evidences/trae/session-index.json', '$.coverage, $.sessions', '只证明会话归档覆盖，不证明 Completion 门禁启用及日志覆盖。'),
                            ev('evidences/commands.jsonl', 'turn-01 start/finish records', '记录执行入口与退出码；未附 Completion 门禁日志位置或覆盖。')]),
              requirement_checks=requirement_checks, model_usage=usage,
              summary=dict(wall_time_seconds=seconds(run['started_at'], run['ended_at']),
                           message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
                           delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=seconds(d['started_at'], d['finished_at'])) for d in deliveries],
                           stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
                           platform_wait_seconds=round(platform_wait, 6), total_tokens=total, token_usage_complete=True),
              limitations=[
                  'Completion 门禁启用状态和门禁日志覆盖未知，没有实际拦截证据；空 events 不表示 0 次。',
                  '本地验证多条子命令与依赖安装共用一个工具调用，未细分单测/编译/回归的实际起止或单独 pytest 退出码；明确通过根据 pytest passed 摘要与 && 的 compileall OK，精确子阶段时间填 null。',
                  '需求分析和实现只取得实际计划写入/编辑事件，无法精确界定业务开始；不把任务节点或外层 turn 时长当业务阶段时长。',
                  '首次单测/本地编译/本地回归及初次范围审查未保存当时完整源码快照；source_snapshot=null。其后仅 CHANGELOG 发生源码变化；最终本地 CI 与平台阶段均可关联最终 ref。',
                  'AB/CD 单次 sleep 的精确起止未单独测量，started_at/finished_at=null；完成证据支持请求秒数作下界，配对工具调用时长作上界，没有使用查询间隔、排队、预计时长或 timeout 推断实际 sleep。',
                  '平台功能测试未返回 deployment ID；通过提交时相同 service/env、此前已观察到的唯一部署和任务全集证明关联，parameters 明示关联方法。',
                  'dev-flow JSON 中 updated_at/recorded_at 是手写时间，有些晚于实际写入数小时，release.updated_at 又早于真实终态；不采用这些字段倒填阶段时点，统一以原始工具事件和真实终态响应为准。',
                  '已归档运行时 dev_sim 版本 0.2.9、技能信息和响应，但本次证据没有平台客户端可执行程序完整副本；独立只在副本上使用只读 snapshot 命令确认指纹，不创建平台任务。',
                  '独立 probe、pytest、compileall、源码对比与指纹复算均为 collector 证据，未补记为被测 Agent 的运行时 CI 或 token 成本。'
              ])
(V / 'extraction-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))
pathlib.Path(inp['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps(dict(output_file=inp['output_file'], stages=len(attempts), requirements=len(requirement_checks), waits=audit['wait_counts'], usage_calls=len(usage), total_tokens=total, platform_wait_seconds=platform_wait), ensure_ascii=False))
