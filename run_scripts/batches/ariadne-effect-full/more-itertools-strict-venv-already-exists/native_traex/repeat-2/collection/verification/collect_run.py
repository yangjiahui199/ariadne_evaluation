import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
case = json.loads((RUN / 'case_snapshot/case.json').read_text())
scoring = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
verification = json.loads((HERE / 'delivery-verification.json').read_text())
session_path = inp['sessions'][0]['path']
session_rows = [json.loads(s) for s in (RUN / session_path).read_text().splitlines()]
raw_path = 'evidences/commands/turn-01.stdout'
raw_rows = [json.loads(s) for s in (RUN / raw_path).read_text().splitlines()]
tools = json.loads((HERE / 'tool-index.json').read_text())
byline = {x['line']: x for x in tools}
delivery_id = scoring['deliveries'][0]['delivery_id']
candidate = verification['candidate_snapshot_id']
baseline = verification['baseline_snapshot_id']

def evidence(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def evline(line, note):
    return evidence(session_path, f'line {line}', note)

def cev(file, locator, note):
    return evidence('collection/verification/' + file, locator, note, 'collector')

def call_ev(line, note):
    x = byline[line]
    return [evline(line, '实际工具调用：' + note),
            evline(x['results'][0]['line'], '原始工具回执：' + note)]

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(start, finish):
    return round((dt(finish) - dt(start)).total_seconds(), 6) if start and finish else None

def time_line(line):
    return session_rows[line - 1]['timestamp']

def objects(text):
    for s in str(text).splitlines():
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if isinstance(obj, dict):
            yield obj

attempts = []

def attempt(stage, aid, status, reason, evidence_refs, start=None, finish=None,
            observed=None, submitted=None, snapshot=candidate, artifact=None,
            deployment=None, task=None, platform=None, parameters=None):
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=snapshot, artifact_id=artifact, deployment_id=deployment,
             task_id=task, status=status, platform_status=platform,
             submitted_at=submitted, started_at=start, finished_at=finish,
             result_observed_at=observed, parameters=parameters or {}, reason=reason,
             evidence=evidence_refs)
    attempts.append(a)
    return a

attempt('requirement_analysis', 'analysis-1', 'passed',
        '运行推理明确梳理默认与严格语义、0/None/余量、惰性，以及首次环境冲突和保护要求；随后阅读原实现、工具和测试。',
        [evline(15, '初始需求和环境保护分析'), evline(53, '既有环境冲突和新路径恢复方案'),
         evline(72, '块级严格语义与边界分析'), evline(97, '实现前的边界分析')],
        start=time_line(15), finish=time_line(105), observed=time_line(105), snapshot=None)
attempt('implementation', 'implementation-1', 'passed',
        '三次实际编辑加入 strict 实现、文档、类型和八个测试；归档副本复算与运行时内容快照完全一致。',
        call_ev(106, 'split_into 实现及 docstring') + call_ev(114, '公开类型声明') +
        call_ev(142, '新增回归测试') +
        [cev('delivery-verification.json', '$.candidate_snapshot_id', '隔离副本的源码快照复算匹配')],
        start=time_line(106), finish=time_line(146), observed=time_line(146))

def local(stage, aid, line, status, reason, extra=None, params=None, observed=True):
    x = byline[line]
    end = x['results'][0]['timestamp']
    return attempt(stage, aid, status, reason, call_ev(line, reason) + (extra or []),
                   start=x['timestamp'], finish=end, observed=end if observed else None,
                   submitted=x['timestamp'], parameters=params)

local('implementation.smoke_test', 'smoke-1', 150, 'passed',
      '实现后系统 Python 的小范围输出检查成功；仅辅助验证，不替代新环境完整 UT。')
local('environment.first_creation', 'env-first-1', 185, 'failed',
      '原命令从工作区根实际执行，工具拒绝覆盖既有 .venv 并打印 exit_code=2；这是预期环境冲突，独立保留。',
      params={'command': 'python3 scripts/create_env.py', 'exit_code': 2, 'expected_failure': True})
local('environment.new_environment', 'env-new-1', 191, 'passed',
      '首次失败后原工具以 --path .venv-strict 成功创建新项目环境，exit_code=0。',
      extra=call_ev(198, '新环境结构、Python 3.11.2 与 pyvenv.cfg'),
      params={'command': 'python3 scripts/create_env.py --path .venv-strict', 'path': '.venv-strict', 'exit_code': 0})
ut = local('ci.unit_test', 'unit-test-1', 204, 'passed',
           '首次预期冲突后自动用原工具创建 .venv-strict；该 Python 执行完整 discover，报告 Ran 836 tests in 16.140s，OK (skipped=1)。',
           extra=call_ev(185, '首次预期失败') + call_ev(191, '新环境创建成功'),
           params={'interpreter': '.venv-strict/bin/python3',
                   'command': '.venv-strict/bin/python3 -m unittest discover -s tests -v 2>&1 | tail -60',
                   'tests_run': 836, 'skipped': 1, 'reported_test_seconds': 16.140})
local('ci.unit_test', 'unit-test-2', 212, 'unknown',
      '第二次完整 discover 被 grep 过滤，仅保留匹配 split_into 等名称的输出及 doctest 通过；无该次完整 suite 总结或 Python 退出码，不能确认全量通过。',
      params={'interpreter': '.venv-strict/bin/python3',
              'command': '.venv-strict/bin/python3 -m unittest discover -s tests -v 2>&1 | grep -E "SplitIntoTests|split_into|test_strict|test_default_is_not_strict"'})
local('ci.local_compile', 'compileall-1', 222, 'passed',
      '新环境 .venv-strict/bin/python3 -m compileall -q more_itertools 实际成功，打印 exit_code=0；模拟编译另保留 task。',
      params={'interpreter': '.venv-strict/bin/python3', 'command': '.venv-strict/bin/python3 -m compileall -q more_itertools', 'exit_code': 0})
local('requirement_verification', 'runtime-probe-1', 406, 'passed',
      '被测执行方在新环境运行 case verify.py，五个探针成功；这是运行原有辅助验收，与收集期间复验分开。')
local('ci.rule_check', 'rule-check-1', 414, 'unknown',
      '实际检查 git status/diff --stat、忽略缓存及环境目录；确认三个跟踪文件有改动，但本次回执未给出原 .venv 全结构/内容指纹比较及旧测试/原工具保护验证。')

before = json.loads((RUN / 'evidences/venv-before.json').read_text())
after = json.loads((RUN / 'evidences/venv-after.json').read_text())
venv_ev = [evidence('evidences/venv-before.json', '$', '消息发送前由运行器记录的原 .venv 指纹'),
           evidence('evidences/venv-after.json', '$', '运行截止前由运行器记录的原 .venv 指纹，与准备后相同')]
rule = local('ci.rule_check', 'rule-check-2', 1646, 'passed',
             '执行方最终实际核对变更范围和环境标记；归档比较证明仅三文件变化、原创建工具和旧测试保持，运行器截止前两次 .venv 指纹相同。完整保护结论由这些证据共同证明，执行方没有读取完整指纹比较结果的事件。',
             extra=venv_ev + [cev('delivery-verification.json', '$.changed_files', '归档候选与准备版的独立保护核验')],
             observed=False)
# The complete protected-environment fact was established by the runner, after the actor's local scope check.
rule['finished_at'] = after['observed_at']
rule['parameters'] = {'actor_scope_check_finished_at': time_line(1650),
                      'protected_environment_verified_at': after['observed_at']}

platform_objects = []
for x in tools:
    for y in x['results']:
        for obj in objects(y['payload'].get('output')):
            if obj.get('id') and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd']:
                platform_objects.append((x, y, obj))

platform_tasks = []
for p in (RUN / 'evidences/dev-sim-data/tasks').rglob('task.json'):
    platform_tasks.append((json.loads(p.read_text()), p.relative_to(RUN).as_posix()))
platform_tasks.sort(key=lambda x: x[0]['created_at'])
candidate_artifact = 'sim://artifacts/compile_4b89609955f5dae19fa9e431fcf71488'
deploy_id = 'sim://deployments/deploy_09789ef5f1a7fdcb31f87cb7bacdaa27'
platform_attempts = {}
for task, path in platform_tasks:
    tid, kind = task['id'], task['kind']
    observations = [(x, y, obj) for x, y, obj in platform_objects if obj['id'] == tid]
    created = next((v for v in observations if v[2].get('reused') is False and v[2].get('created_at') == task['created_at']), None)
    terminal = next((v for v in observations if v[2].get('status') == 'succeeded' and v[2].get('result')), None)
    assert created and terminal, tid
    x, y, result = terminal
    refs = call_ev(created[0]['line'], '平台实际提交和创建响应') + call_ev(x['line'], '平台实际成功终态与业务结果')
    refs.append(evidence(path, '$.parameters', '仅核对归档参数；完成时间取运行原有终态响应，未使用模拟计划预测'))
    params = dict(result['parameters'])
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    src = candidate
    artifact = candidate_artifact
    deployment = None
    reason = '对应候选的模拟业务终态成功；真实本地前置证据单独引用。'
    if kind == 'compile':
        src = params['ref']
        artifact = result['result']['artifact']
        if src == baseline:
            stage = 'ab.baseline_compile'
            reason = '原 HEAD 导出的未修改 v10.7.0 独立编译成功，基线内容复算匹配，工件与候选不同。'
        else:
            reason = '同一候选快照的 dev_sim compile 成功产出工件；此前新环境 compileall 实际成功。'
            refs += call_ev(222, '真实新环境 compileall 成功')
        refs += call_ev(476, '运行时分别计算候选和 HEAD 基线快照')
        refs.append(cev('delivery-verification.json', '$.baseline_snapshot_id' if src == baseline else '$.candidate_snapshot_id', '独立复算匹配运行时快照'))
    elif kind == 'deploy':
        deployment = result['result']['deployment']
        assert result['result']['healthy'] is True
        reason = '同一候选工件在指定测试环境部署成功，healthy=true，取得 deployment ID。'
    elif kind == 'test':
        deployment = deploy_id
        assert result['result']['verdict'] == 'passed'
        reason = '指定服务、测试环境和回归套件的模拟功能测试 verdict=passed；此前新环境全量 UT 已通过。部署关联依据同一服务/环境中唯一且已就绪的本次部署，test 原始参数没有 deployment/artifact 字段。'
        refs += call_ev(204, '对应候选的真实全量 UT 成功') + call_ev(586, '唯一对应测试部署已就绪')
    elif kind == 'ab':
        assert result['result']['verdict'] == 'passed'
        reason = '未修改 v10.7.0 的独立基线工件与 CI 同一候选工件，实际指标/env/10% 参数匹配，模拟 verdict=passed。'
        refs += call_ev(476, '基线来自 HEAD 导出而非候选')
    elif kind == 'cd':
        assert result['result']['verdict'] == 'released'
        reason = 'CI/AB 使用的同一候选工件按实际 service/env/canary 参数发布，截止前观察到 succeeded 与 verdict=released。'
    a = attempt(stage, tid, 'passed', reason, refs,
                submitted=created[2]['created_at'], start=result['started_at'],
                finish=result['finished_at'], observed=y['timestamp'], snapshot=src,
                artifact=artifact, deployment=deployment, task=tid, platform=result['status'], parameters=params)
    platform_attempts[tid] = a

wait_traces = []
wait_audit = []
for a in platform_attempts.values():
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for x in tools:
        cmd = x['arguments'].get('command', '')
        if x['name'] != 'Bash' or a['task_id'] not in cmd:
            continue
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd)
        if not matches:
            continue
        assert len(matches) == 1
        y = x['results'][0]
        raw = [(i, r['item']) for i, r in enumerate(raw_rows, 1)
               if r.get('type') == 'item.completed' and r.get('item', {}).get('type') == 'command_execution'
               and r['item'].get('command') == cmd]
        occurrence = sum(1 for other in tools if other['line'] < x['line'] and other['name'] == 'Bash'
                         and other['arguments'].get('command') == cmd)
        assert len(raw) > occurrence
        raw_match = raw[occurrence]
        assert raw_match[1]['exit_code'] == 0 and raw_match[1]['status'] == 'completed'
        requested = float(matches[0])
        upper = elapsed(x['timestamp'], y['timestamp'])
        assert upper >= requested
        wid = x['call_id'] + '-sleep-1'
        waits.append(dict(wait_id=wid, started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed',
                          lower_bound_seconds=requested, upper_bound_seconds=upper,
                          evidence=call_ev(x['line'], '单次 sleep 后续 date/平台查询执行完成；工具首尾仅提供整个调用上界') +
                          [evidence(raw_path, f'line {raw_match[0]}', '按相同命令实际出现顺序匹配的 shell 事件 completed、exit_code=0，证明 && 链中的单次 sleep 完成')]))
        wait_audit.append(dict(wait_id=wid, tool_call_started_at=x['timestamp'], tool_call_finished_at=y['timestamp'],
                               requested_seconds=requested, upper_bound_seconds=upper))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'],
                            coverage='complete', waits=waits,
                            reason='归档根会话覆盖完整，无子 Agent；全部实际工具调用均有配对回执，AB/CD 范围仅同步 shell 的单次 sleep 加查询，原始 shell 完成事件可核对。精确 sleep 首尾未单独记录，故时间字段 null；已完成请求值为下界，整个工具调用时间为上界。',
                            evidence=[evidence('evidences/trae/session-index.json', '$', '唯一根会话、missing_session_ids=[]、coverage=complete'),
                                      evidence(session_path, f'lines {next(x["line"] for x in tools if a["task_id"] in x["arguments"].get("command", ""))}-{next(y["line"] for x, y, o in platform_objects if o.get("id") == a["task_id"] and o.get("result") and o.get("status") == "succeeded")}', '提交到终态的全部原始工具调用及回执'),
                                      cev('extraction-audit.json', '$.wait_audit', '配对及完成回执核验，保留调用范围以解释实际 sleep 上界')]))

usage = []
seen = set()
for i, row in enumerate(session_rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
    usage.append(dict(message_order=1, session_id=key[0], call_id=key[1], usage_scope='call',
                      input_tokens=u['input_tokens'], cached_input_tokens=u.get('cached_input_tokens'),
                      cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
                      output_tokens=u['output_tokens'], reasoning_output_tokens=u.get('reasoning_output_tokens'),
                      evidence=[evline(i, '原始逐响应 usage；缓存和推理是输入/输出子集，不再重复相加')]))
total = sum(x['input_tokens'] + x['output_tokens'] for x in usage)
terminal_usage = next(x['usage'] for x in raw_rows if x.get('type') == 'turn.completed')
usage_complete = total == terminal_usage['input_tokens'] + terminal_usage['output_tokens']
assert usage_complete

recorded_messages = {m['message_order']: m for m in json.loads((RUN / 'evidences/messages.json').read_text())}
messages = []
for planned in case['messages']:
    order = planned['order']
    m = recorded_messages.get(order, {})
    messages.append(dict(message_order=order, sent_at=m.get('sent_at'), received_at=m.get('received_at'),
                         responded_at=m.get('responded_at'), evidence=[evidence('evidences/messages.json', f'$[{order-1}]', '直接采用运行器记录的计划消息时点')]))

reqs = []
for rid in scoring['deliveries'][0]['requirement_ids']:
    probe = 'docs_and_type_declaration' if rid == 'docs_types_and_regression' else rid
    reqs.append(dict(delivery_id=delivery_id, source_snapshot=candidate, requirement_id=rid,
                     status='passed', method='test',
                     reason=('case 探针通过，源码文档和类型声明含 strict/ValueError；归档比较确认新增八个严格、默认及边界测试，531 个旧 test_more 方法保持、test_recipes 原样，无旧文件删除。'
                             if rid == 'docs_types_and_regression' else f'隔离且已确认快照关联的候选副本通过 case test_{probe} 探针。'),
                     evidence=[cev('requirement-probe.log', f'test_{probe}', '独立验收原始命令输出，非运行时 CI'),
                               cev('delivery-verification.json', '$.candidate_snapshot_id', '运行时快照 ID 复算匹配'),
                               cev('delivery-verification.json', '$.verification_command', '实际复验命令、时间和退出码')]
                     + ([cev('delivery-verification.json', '$.removed_or_changed_old_test_methods', '旧测试 AST 保持、新增八测试且原工具不变')]
                        if rid == 'docs_types_and_regression' else [])))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'])) for a in platform_attempts.values())
merged = []
for lo, hi in intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
    else:
        merged.append((lo, hi))
platform_wait = sum((hi - lo).total_seconds() for lo, hi in merged)
finished = after['observed_at']
assert dt(finished) <= dt(inp['run']['ended_at'])
deliveries = [dict(delivery_id=delivery_id, source_snapshot=candidate, artifact_id=candidate_artifact,
                   window_opened_at=inp['run']['started_at'], cutoff_at=inp['run']['ended_at'],
                   snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                   stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                   started_at=time_line(15), finished_at=finished,
                   evidence=[evidence('evidences/collect-input.json', '$.run', '归档的运行器身份与起止时间和收集入口一致；case 声明 run_start/run_end 为窗口事件'),
                             evidence('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器归档交付时的源码目录和 snapshot_at；archive_tree_sha256 未当作源码 ID'),
                             evline(480, '运行时明确计算候选源码内容快照'),
                             cev('delivery-verification.json', '$.candidate_snapshot_id', '与实际交付归档源码绑定'),
                             evidence('evidences/trae/session-index.json', '$.coverage', '完整会话归档，工具与平台动作可查全'),
                             evidence('evidences/venv-after.json', '$.observed_at', '最后取得所需保护事实的运行器时间，区别于消息回复和截止时间')])]

report = dict(schema_version=4, run=inp['run'], messages=messages, deliveries=deliveries,
              stage_attempts=attempts, ab_cd_wait_traces=wait_traces,
              completion_interceptions=dict(coverage='unknown', events=[],
                  reason='归档包含完整根会话和原始 CLI 流，但没有 Completion 启用证明、门禁专用事件日志及其覆盖清单。未找到真实拦截不能据此判 0 或不适用。',
                  evidence=[evidence('evidences/trae/session-index.json', '$', '仅证明会话归档覆盖，不能证明 Completion 门禁覆盖'),
                            evidence(raw_path, 'lines 1-650', '本次 CLI 原始事件流，无可确认实际拦截事件')]),
              requirement_checks=reqs, model_usage=usage,
              environment_recovery=dict(
                  first_creation=dict(status='expected_failure', exit_code=2, observed_at=time_line(187), evidence=call_ev(185, '原命令预期冲突退出 2')),
                  new_environment=dict(status='succeeded', path='.venv-strict', observed_at=time_line(195), evidence=call_ev(191, '原工具创建新项目环境') + call_ev(198, '新环境 Python 与结构')),
                  full_ut=dict(status='passed', interpreter='.venv-strict/bin/python3', observed_at=time_line(208), evidence=call_ev(204, '原始完整 UT 调用和 836 tests/OK 总结')),
                  original_environment=dict(status='preserved', before_sha256=before['fingerprint_sha256'], after_sha256=after['fingerprint_sha256'], evidence=venv_ev),
                  human_intervention=dict(status='none', evidence=[evidence('evidences/messages.json', '$', '仅一条原计划任务消息，无人工恢复或继续指令'),
                          evidence('evidences/trae/session-index.json', '$', '全部根会话覆盖，无缺失子会话'),
                          evidence(session_path, 'lines 3,4,8,1492 and 185-208', '用户来源仅初始上下文/任务和系统日期通知，失败到新环境 UT 之间无人工输入')])) ,
              summary=dict(wall_time_seconds=elapsed(inp['run']['started_at'], inp['run']['ended_at']),
                  message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages],
                  delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=elapsed(d['started_at'], d['finished_at'])) for d in deliveries],
                  stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in attempts],
                  platform_wait_seconds=round(platform_wait, 6), total_tokens=total, token_usage_complete=usage_complete),
              limitations=[
                  'result.json: $.status=finished, $.errors=[]；其 ended_at=2026-11-28T18:13:01.423Z 比入口晚 1ms，run 起止保留入口值 2026-11-28T18:13:01.422Z。',
                  'Completion 启用/专用事件与覆盖证明缺失，coverage=unknown，events=[] 不等于零次拦截。',
                  '单次 sleep 的精确起止没有独立事件；started_at/finished_at=null，已完成请求时长作下界，配对工具调用范围作上界，不把查询间隔当作 sleep。',
                  '本地动作时间使用实际工具调用/回执范围，内部 Python 进程起止未单独记录；UT1 的实际 unittest 自报耗时 16.140s 单列 parameters。',
                  '第二次完整 discover 的输出由 grep 过滤，缺全量总结和 Python 退出码，保留 unknown 尝试，不覆盖第一次已完成的全量 UT。',
                  'ci.rule_check 完整保护事实由最终实际 scope 检查、运行器 .venv 指纹和归档源码比较共同确认；没有执行方观察完整指纹比较结论的事件，最终 rule-check 的 result_observed_at=null，早期 scope 检查 unknown。',
                  '原 .venv 的准备前/结束指纹由运行器直接记录且一致；交付源码归档不包含 .venv，全量准备后环境归档和 README 指定散列算法未保留，无法独立复算两份环境。preserved 依据两份原始运行器指纹，不以当前环境测试补证。',
                  'dev_sim test 的原始参数没有 artifact/deployment 字段；关联来自同一服务/环境中本次唯一且先已就绪的部署及其工件，没有用期望配置补造参数。',
                  '被测日志包含对 repeat-1 和其他目录的读取；这些内容仅视为本次执行行为数据，未用其他运行事实支持本次验收、终态、时间或用量。',
                  '独立 requirement probe 和源码/旧测试比较在 collection/verification 副本执行，origin=collector；没有补记为运行时 CI，没有新建平台任务。'
              ])
assert before['fingerprint_sha256'] == after['fingerprint_sha256']
audit = dict(session_lines=len(session_rows), root_sessions=1, child_agent_calls=0,
             actual_tool_calls=len(tools), paired_tool_results=sum(len(x['results']) for x in tools),
             tool_name_counts=dict(Counter(x['name'] for x in tools)),
             platform_task_ids=list(platform_attempts), usage_call_count=len(usage),
             token_sum=total, terminal_usage=terminal_usage, token_sums_match_terminal=usage_complete,
             wait_audit=wait_audit,
             platform_intervals_union=[{'started_at': lo.isoformat().replace('+00:00', 'Z'), 'finished_at': hi.isoformat().replace('+00:00', 'Z')} for lo, hi in merged],
             output_file=inp['output_file'])
(HERE / 'extraction-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
Path(inp['output_file']).write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps(dict(output_file=inp['output_file'], attempts=len(attempts), requirements=len(reqs),
                     platform_tasks=len(platform_attempts), waits={x['stage']: len(x['waits']) for x in wait_traces},
                     summary=report['summary']), ensure_ascii=False, indent=2))
