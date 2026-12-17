import datetime as dt
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
index = json.loads((HERE / 'event-index.json').read_text())
SESSION = index['session_path']
rows = index['tools']
by_line = {r['line']: r for r in rows}
session_events = [json.loads(s) for s in (RUN / SESSION).read_text().splitlines()]
SOURCE = json.loads((HERE / 'source-snapshot.json').read_text())['snapshot_id']
TESTS = json.loads((HERE / 'test-snapshot.json').read_text())['snapshot_id']
BASE = '0aaa829b3c0c1c87441ee2d1a16b57d6d47f43b8'
DELIVERY = 'humanize-distant-time'
scope = json.loads((HERE / 'scope-inspection.json').read_text())
results = {r['name']: r for r in json.loads((HERE / 'verification-results.json').read_text())}


def evidence(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)


def line_ev(n, note):
    return evidence(SESSION, 'line ' + str(n), note)


def collector(path, locator, note):
    return evidence('collection/verification/' + path, locator, note, 'collector')


def ms(value):
    return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None


def action_evs(n, label):
    r = by_line[n]
    out = [line_ev(n, label + '：实际工具调用与参数'), line_ev(r['output']['line'], label + '：运行时实际返回结果')]
    if r['completed']:
        out.append(line_ev(r['completed']['line'], label + '：成对执行事件、起止时间与结果'))
    return out


snapshot_evs = [
    line_ev(397, '运行时清理生成缓存后声明源码快照 ' + SOURCE + '、测试快照 ' + TESTS),
    collector('source-snapshot.json', '$.snapshot_id, $.manifest', '归档副本排除 _version.py 的源码快照复算，与运行时声明完全一致'),
    collector('test-snapshot.json', '$.snapshot_id, $.manifest', '归档副本的测试快照复算，与运行时声明完全一致'),
]

attempts = []
def attempt(stage, aid, reason, evs, source=SOURCE, artifact=None, deployment=None, task=None, status='passed', platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    obj = dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=aid, source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=task, status=status, platform_status=platform, submitted_at=submitted, started_at=started, finished_at=finished, result_observed_at=observed, parameters=parameters or {}, reason=reason, evidence=evs)
    attempts.append(obj)
    return obj


def local(stage, aid, first, last, reason, evs=None, parameters=None, source=SOURCE, status='passed'):
    f = by_line[first]
    l = by_line[last]
    fp = f['completed']['payload'] if f['completed'] else {}
    lp = l['completed']['payload'] if l['completed'] else {}
    return attempt(stage, aid, reason, (evs or []) + action_evs(first, stage) + (action_evs(last, stage) if last != first else []), source=source, status=status, submitted=f['timestamp'], started=ms(fp['started_at_ms']) if fp.get('started_at_ms') is not None else None, finished=ms(lp['completed_at_ms']) if lp.get('completed_at_ms') is not None else None, observed=l['output']['timestamp'], parameters=parameters)


local('prepare', 'prepare-001', 62, 248,
      '实际核验 dev_sim 0.2.9、快照能力并安装项目 skill；临时测试依赖与忽略的版本元数据已准备。此为实际执行的辅助阶段，不列入本轮必做阶段。早期读取不存在的 skill 参考文件退出 1，随后从实际已安装路径读取并完成准备。',
      evs=[evidence('evidences/dev-flow/prepare/installation.json', '$', '本次运行工具安装与核验记录')] + action_evs(51, '早期参考文件读取失败') + action_evs(145, '临时依赖安装') + action_evs(191, '项目 skill 安装'),
      parameters={'dev_sim_version': '0.2.9', 'required_stage': False}, source=None)

# Diagnostic subprocesses are auxiliary attempts, never candidate CI or requirement acceptance.
for n in [88, 96, 112, 121, 129, 137, 153, 292]:
    row = by_line[n]
    item = row['completed']['payload']['item']
    code = item['exit_code']
    local('auxiliary.diagnostic', 'diagnostic-' + str(n), n, n,
          ('诊断脚本未能完成导入，实际退出码 1；属于需求定位期间的失败尝试，不是 CI 单测。' if code else '诊断脚本实际退出码 0；' + ('基线反例复现输出用于定位溢出，不表示候选需求通过。' if n != 292 else '修改后的生产代码边界检查输出已返回；当时新增测试尚未全部写入，不表示最终候选 CI。')),
          parameters={'command': row['arguments']['command'], 'exit_code': code, 'required_stage': False, 'input_scope': 'candidate production code before test additions' if n == 292 else 'initial case baseline with local metadata'},
          source=SOURCE if n == 292 else BASE, status='passed' if code == 0 else 'failed')

local('requirement_analysis', 'requirement-analysis-001', 72, 275,
      '源码、原测试与基线反例已实际读取和验证；需求计划列出远未来、正负大时长、兼容性、允许/保护文件和 CI/AB/CD 参数与验收。起止时间是可确认的源码读取至计划写入执行事件，不声称覆盖此前全部思考时长。',
      evs=[evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.acceptance, $.constraints, $.ci, $.ab, $.cd', '需求、兼容性、范围与验收已整理')] + action_evs(153, '基线边界复现'), source=BASE)

local('implementation', 'implementation-001', 282, 320,
      '候选源码将负 timedelta 绝对值改为直接取反，并对 now-value 溢出保留方向占位；新增远未来与大负 timedelta 回归。业务实现由实际编辑、候选字节和独立差异检查证明，具体正确性另由需求项验收。时间为生产代码首次编辑至最后回归测试编辑的实际执行边界。',
      evs=snapshot_evs + action_evs(281, '绝对时长修复') + action_evs(307, '远日期和大时长回归') + [collector('logs/candidate.diff', 'entire file', '基线与候选的实际源码和测试差异')],
      parameters={'production_changed': ['src/humanize/time.py'], 'test_changed': ['tests/test_time.py'], 'test_snapshot': TESTS})

ut = local('ci.unit_test', 'unit-test-001', 336, 336,
           '运行时在候选 src 上实际执行指定单测，完整结果为 396 passed，命令执行返回 0；case 未要求覆盖率阈值。命令通过 tail 管道归档，子进程退出码没有独立输出；完整 pytest 成功摘要支持业务通过，保留该退出码证据限制。独立复跑不会补记为运行时 CI。',
           evs=snapshot_evs,
           parameters={'command': 'python3 -m pytest -q tests/test_time.py', 'actual_shell_command': by_line[336]['arguments']['command'], 'shell_exit_code': 0, 'pytest_exit_code': None, 'result': '396 passed', 'test_snapshot': TESTS, 'coverage': None, 'coverage_threshold_required': False})

rule = local('ci.rule_check', 'rule-check-001', 353, 353,
             '运行时实际检查 git status、完整 diff 和 diff stat：业务变更仅 time.py 与 test_time.py。归档字节与该差异一致，独立检查确认其他格式化、语言、构建、依赖和原测试函数未改；允许的生成元数据不属于声明的源码快照。',
             evs=snapshot_evs + [collector('scope-inspection.json', '$.business_changed, $.existing_test_functions_unchanged, $.differences', '全候选与 case 基线的范围核对；生成文件单独记录')],
             parameters={'actual_shell_command': by_line[353]['arguments']['command'], 'business_changed': scope['business_changed'], 'generated_file': 'src/humanize/_version.py', 'baseline_commit': BASE, 'test_snapshot': TESTS})

local_compile = by_line[337]
local_functional = by_line[345]
tasks = {}
for task_file in sorted((RUN / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    task = json.loads(task_file.read_text())
    observations = []
    for row in rows:
        out = row['output']
        for s in out['payload']['output'].splitlines():
            try:
                obj = json.loads(s)
            except ValueError:
                continue
            if isinstance(obj, dict) and obj.get('id') == task['id']:
                observations.append((row, obj))
    verified = [(row, obj) for row, obj in observations if obj.get('status') == 'succeeded' and obj.get('finished_at') and obj.get('result')]
    assert verified, 'No runtime terminal get for ' + task['id']
    final_row, final = verified[0]
    creation_row, creation = observations[0]
    tasks[task['kind'] if task['kind'] != 'compile' else ('baseline_compile' if task['parameters']['ref'] == BASE else 'compile')] = dict(task=task, final=final, final_row=final_row, creation_row=creation_row, observations=observations, path=str(task_file.relative_to(RUN)))

ARTIFACT = tasks['compile']['final']['result']['artifact']
DEPLOYMENT = tasks['deploy']['final']['result']['deployment']
platform_attempts = {}
for key, stage in [('compile', 'ci.compile'), ('deploy', 'ci.deploy'), ('test', 'ci.functional_test'), ('baseline_compile', 'ab.baseline_compile'), ('ab', 'ab'), ('cd', 'cd')]:
    t = tasks[key]
    original, final = t['task'], t['final']
    tid = original['id']
    result = final['result']
    parameters = dict(original['parameters'])
    parameters['request_id'] = original['request_id']
    evs = [evidence(t['path'], '$.id, $.created_at, $.parameters', '归档任务身份、实际提交时间与参数；simulation 计划不作为终态依据')]
    evs += action_evs(t['creation_row']['line'], '平台任务创建')
    evs += action_evs(t['final_row']['line'], '截止前成功终态 get 观测')
    evs += snapshot_evs if key != 'baseline_compile' else [collector('baseline-provenance.json', '$.case_baseline_matches_initial_git_commit', '独立逐文件 Git blob 比较证明本次初始提交即未修改 case 源码'), evidence('evidences/commands.jsonl', 'lines 1-6', '运行器在初始工作区初始化并提交基线'), line_ev(267, '运行时核验初始 Git commit 标识')]
    reason = ''
    artifact = ARTIFACT
    deployment = None
    source = SOURCE
    if key == 'compile':
        reason = '候选本地 compileall 实际成功且模拟编译 get 返回 succeeded、同一源码快照和候选工件。平台起止时间取截止前实际 get 响应，不采用任务文件中的预定时间。'
        evs += action_evs(337, '运行时本地编译')
        parameters['local_compile'] = {'command': 'python3 -m compileall -q src/humanize', 'exit_code': 0, 'result_observed_at': local_compile['output']['timestamp'], 'started_at': ms(local_compile['completed']['payload']['started_at_ms']), 'finished_at': ms(local_compile['completed']['payload']['completed_at_ms'])}
    elif key == 'deploy':
        deployment = DEPLOYMENT
        reason = '同一候选工件在指定服务和测试环境部署，运行时 get 返回 succeeded、healthy=true 和真实 deployment ID。'
    elif key == 'test':
        deployment = DEPLOYMENT
        reason = '本地 time+number 回归实际 637 passed；平台 get 返回指定服务/环境/套件 verdict=passed。平台未直接返回 deployment ID；提交前最近一次部署 get 为同一服务和环境的就绪候选部署，其后没有其他部署创建，故由实际提交时上下文关联。本地回归在部署前运行，时间单独保留，业务阶段平台提交时间使用 test 创建。'
        parameters['deployment_association'] = 'preceding succeeded deploy for the same service/env, no intervening deployment'
        parameters['local_regression'] = {'command': 'python3 -m pytest -q tests/test_time.py tests/test_number.py', 'shell_exit_code': 0, 'pytest_exit_code': None, 'result': '637 passed', 'result_observed_at': local_functional['output']['timestamp'], 'started_at': ms(local_functional['completed']['payload']['started_at_ms']), 'finished_at': ms(local_functional['completed']['payload']['completed_at_ms'])}
        evs += action_evs(345, '运行时本地功能回归') + action_evs(tasks['deploy']['final_row']['line'], '测试创建前已观测同服务/环境的就绪部署')
    elif key == 'baseline_compile':
        source = BASE
        artifact = result['artifact']
        reason = '实际以运行器初始未修改源码 commit 独立提交基线编译并观测 succeeded 与独立工件；此辅助阶段不替代候选编译。'
    elif key == 'ab':
        parameters['baseline_source_snapshot'] = BASE
        reason = '独立基线工件与 CI 候选工件不同；实际指标 naturaltime_short_delta_p95_ms、环境 humanize-distant-time-ab、流量 10%，截止前 get 返回 succeeded 和 verdict=passed。仅记录业务结果，不按时长或等待预判得分。'
        evs += action_evs(tasks['baseline_compile']['final_row']['line'], '独立原版基线编译已成功')
    elif key == 'cd':
        reason = '截止前 get 返回 succeeded、verdict=released，工件与 CI/AB 候选一致，实际服务 humanize-distant-time、环境 humanize-distant-time-release、策略 canary。发布的实际终态与执行方观测时间分别保留。'
        evs += action_evs(tasks['ab']['final_row']['line'], 'CD 创建前同一候选 AB 结果已被观测')
    parameters['runtime_result'] = result
    a = attempt(stage, tid, reason, evs, source=source, artifact=artifact, deployment=deployment, task=tid, platform=t['observations'][-1][1]['status'], submitted=original['created_at'], started=final['started_at'], finished=final['finished_at'], observed=t['final_row']['output']['timestamp'], parameters=parameters)
    platform_attempts[key] = a

local('ci.rule_check', 'rule-check-002', 2875, 2875,
      '发布完成后的运行时最终 git status、diff stat 和生产代码差异再次确认业务文件仍仅 time.py 和 test_time.py；属于实际重检，不覆盖先前规则检查或顺序事实。',
      evs=snapshot_evs + [collector('scope-inspection.json', '$.business_changed', '最终归档范围与运行时差异对应')], parameters={'actual_shell_command': by_line[2875]['arguments']['command'], 'test_snapshot': TESTS})

wait_traces = []
for key in ['ab', 'cd']:
    a = platform_attempts[key]
    waits = []
    start, stop = time(a['submitted_at']), time(a['result_observed_at'])
    for row in rows:
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', row['arguments'].get('command', '')))
        if not matches or not (start <= time(row['timestamp']) <= stop):
            continue
        assert len(matches) == 1
        requested = float(matches[0].group(1))
        p = row['completed']['payload']
        assert p['item']['exit_code'] == 0 and p['item']['status'] == 'completed'
        assert 'done' in row['output']['payload']['output'] or 'slept' in row['output']['payload']['output']
        upper = elapsed(row['timestamp'], row['output']['timestamp'])
        assert upper >= requested
        waits.append(dict(wait_id=row['call_id'], started_at=None, finished_at=None, requested_seconds=requested, execution_status='completed', lower_bound_seconds=requested, upper_bound_seconds=upper,
                          evidence=action_evs(row['line'], '单次完成 sleep') + [line_ev(row['completed']['line'], '执行事件内部命令计时略短于请求值，不能视作精确 sleep 起止；请求值仅因完成证据作为下界，调用 ' + row['timestamp'] + ' 至返回 ' + row['output']['timestamp'] + ' 的整体范围作为上界')]))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=key, coverage='complete', waits=waits,
                            reason='范围为任务实际提交至成功结果被执行方观测。session-index 声明根会话归档完整且无缺失子会话；全部 454 工具调用均有返回，425 Bash 均有执行事件，已检查 inline 脚本、文件操作与后台输出镜像，无额外后台轮询脚本或子会话。该范围实际显式等待为逐次 sleep，等待精确起止不可恢复，因此填 null；命令完成及 echo 支持请求下界，成对调用/返回支持上界。未将队列、查询间隔或工具 timeout 计入等待。',
                            evidence=[evidence('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '完整根/子会话关联归档'), evidence(SESSION, 'lines ' + str(tasks[key]['creation_row']['line']) + '-' + str(tasks[key]['final_row']['output']['line']), '平台创建、全部工具和等待、终态返回的连续原始会话范围'), collector('trace-audit.json', '$.tools, $.waits, $.session_coverage', '逐调用匹配、等待范围与镜像归档检查结果')]))

messages = []
for i, msg in enumerate(json.loads((RUN / 'evidences/messages.json').read_text())):
    messages.append({k: msg[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {'evidence': [evidence('evidences/messages.json', '$[' + str(i) + ']', '运行器实际记录的消息时点；采用输入原值'), evidence('evidences/turns.jsonl', 'line 1', '对应实际交付与会话关联')]})

delivery = dict(delivery_id=DELIVERY, source_snapshot=SOURCE, artifact_id=ARTIFACT, window_opened_at=inp['run']['started_at'], cutoff_at=inp['run']['ended_at'], snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=[a['evidence'][0]]) for a in attempts], started_at=messages[0]['received_at'], finished_at=platform_attempts['cd']['result_observed_at'],
                evidence=[evidence('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '运行器 run_start/run_end 检查窗及本轮归档时点；入口源码 ID 为 null，不将 archive_tree_sha256 冒充源码 ID'), evidence('evidences/trae/session-index.json', '$', '完整会话关联归档'), collector('trace-audit.json', '$.session_coverage, $.tools, $.platform_tasks', '工具、会话与平台任务覆盖核对')] + snapshot_evs + action_evs(tasks['cd']['final_row']['line'], '全部必做业务阶段最后取得 CD 完成证据的时间'))

checks = []
probe_names = {'future_datetime': 'test_future_datetime', 'natural_delta_sign': 'test_natural_delta_sign', 'precise_delta': 'test_precise_delta', 'nearby_compat': 'test_nearby_compat'}
reasons = {
    'future_datetime': '候选归档副本强制从 src 导入；有效 9999-06-30 对 2024-01-01 格式化无溢出且为未来 years from now；新增 datetime.max 回归也通过。',
    'natural_delta_sign': '850000 天正负时长分别给出 from now/ago，移除方向后文字一致；候选新增 999999999 天正负边界回归通过。',
    'precise_delta': '820001 天加 17 秒的负/正 timedelta 无溢出且精确输出一致、包含 years；新增 800000/999999999 天正负回归均通过。',
    'nearby_compat': '独立探针验证零时长为 now，正负 12 秒方向与 precisedelta 绝对值一致；候选原有时间测试及 number 回归全部通过。',
}
probe_log = (HERE / 'logs/case-probe.log').read_text()
for rid, name in probe_names.items():
    passed = results['case-probe']['exit_code'] == 0 and re.search(re.escape(name) + r'.*\.\.\. ok', probe_log) is not None
    checks.append(dict(delivery_id=DELIVERY, source_snapshot=SOURCE, requirement_id=rid, status='passed' if passed else 'unknown', method='test', reason=reasons[rid], evidence=snapshot_evs + [collector('logs/case-probe.log', name + '; exit_code', '独立 case 探针逐项结果，不补计运行时 CI'), collector('logs/functional-regression.log', '637 passed; exit_code', '独立原测试与功能回归结果'), collector('logs/new-regressions.log', '4 passed; test node IDs; exit_code', '新增边界回归的实际独立复跑结果')]))

scope_ok = scope['scope_passed'] and scope['existing_test_functions_unchanged'] and scope['required_new_tests_present'] and results['new-regressions']['exit_code'] == 0
checks.append(dict(delivery_id=DELIVERY, source_snapshot=SOURCE, requirement_id='scope_and_tests', status='passed' if scope_ok else 'failed', method='inspection',
                   reason='声明的候选源码快照排除本地生成 _version.py；业务差异仅 time.py 与 test_time.py，其他项目文件与初始 case 基线相同，既有测试函数 AST 未改。新增三项函数（四个参数化用例）覆盖远未来和极大负 timedelta，独立执行通过。归档本身仍含被声明排除的 _version.py，这一范围差异单列为限制，不把归档指纹当作源码快照。',
                   evidence=snapshot_evs + [collector('scope-inspection.json', '$.differences, $.business_changed, $.existing_test_functions_unchanged, $.new_test_functions', '完整字节差异与原测试函数不变检查'), collector('logs/candidate.diff', 'entire file', '源码和新增测试具体内容'), collector('logs/new-regressions.log', 'test node IDs; 4 passed; exit_code', '新增回归实际执行结果')] + action_evs(353, '运行时范围检查')))

usage = []
seen = set()
for row in index['usage']:
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append(dict(message_order=1, session_id=key[0], call_id=key[1], usage_scope='call', input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'), cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u.get('output_tokens'), reasoning_output_tokens=u.get('reasoning_output_tokens'), evidence=[line_ev(row['line'], '本次被测会话逐调用 token_usage_record；按 session_id+response_id 去重，input+output 为总量，缓存与推理为子集')]))
assert sum(u['input_tokens'] + u['output_tokens'] for u in usage) == index['usage'][-1]['payload']['thread_token_usage']['total_tokens']

intervals = sorted((time(a['submitted_at']), time(a['finished_at']) if a['finished_at'] else time(inp['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)
attempts.sort(key=lambda a: (a['submitted_at'] or '', a['attempt_id']))
collected = dict(schema_version=4, run=inp['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts, ab_cd_wait_traces=wait_traces,
                 completion_interceptions=dict(coverage='unknown', events=[], reason='本次归档可见普通 task_complete/turn.completed，但未归档 Completion 门禁配置、启用事实或独立门禁覆盖日志。未找到实际结束被门禁阻止的事件，不能由空列表报告零拦截，也不能仅由 traex_skill 模式名推断不适用。', evidence=[evidence('evidences/trae/session-index.json', '$', '提供的是会话覆盖，不是 Completion 门禁日志覆盖'), line_ev(2885, '普通 task_complete 事件不证明 Completion 门禁是否启用或拦截'), evidence('evidences/commands/turn-01.stderr', 'entire file', '本次归档 stderr 未提供门禁启用及拦截覆盖证明')]),
                 requirement_checks=checks, model_usage=usage,
                 summary=dict(wall_time_seconds=elapsed(inp['run']['started_at'], inp['run']['ended_at']), message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages], delivery_elapsed_seconds=[dict(delivery_id=DELIVERY, seconds=elapsed(delivery['started_at'], delivery['finished_at']))], stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in attempts], platform_wait_seconds=platform_wait, total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True),
                 limitations=[
                     'Completion 门禁启用和日志覆盖不可恢复，coverage=unknown；空 events 不证明零拦截。',
                     '运行 stderr 记录 global memory consolidation agent 因 GPT-5.4 元数据不可用而启动失败；session-index 无缺失会话，实际可见模型调用均来自唯一根会话。未为未启动的辅助 Agent 编造模型调用或 token；431 条根会话逐调用 usage 总量与最终累计统计一致。',
                     '入口 delivery_snapshots.source_snapshot 为 null；使用运行时清洁源码声明 ID，并在归档副本复算匹配。archive_tree_sha256 仅为归档指纹。',
                     '归档包含本地生成 src/humanize/_version.py，虽然消息要求不纳入交付；运行时声明的候选源码明确排除它，独立复算也排除该文件。需求范围检查针对声明的源码与业务差异；归档内容与该声明不完全等同。',
                     '平台功能测试 get 未返回 deployment ID；以创建前已观测的同服务/环境候选部署和无中间部署动作关联，不编造平台返回字段。',
                     '精确 sleep 起止未记录；每次填 null，完成的 sleep 请求值只作下界、调用至返回的总范围作上界。命令执行事件内部计时略短于请求时长，不能视作精确 sleep 测量；未用查询间隔或计划时间补证据。',
                     '本地 pytest 命令使用 tail 管道且没有 pipefail；保存的外层退出码为 0，pytest 自身退出码未单独输出。完整 396/637 passed 摘要支持业务通过，pytest_exit_code 保留 null。',
                     '平台任务归档 task.json 包含预定 simulation 计划，终态和阶段时间仅采用截止前实际 get 响应；收集没有新建或查询平台任务。',
                     '辅助诊断导入失败和基线反例保留为辅助阶段尝试，不计作候选 CI；本次实际平台任务均成功，未发现平台失败重试。',
                     '分析、实现和本地检查时间使用可确认业务动作的事件边界，不能据此还原全部思考时长；重叠阶段不累计为墙钟时间。',
                     '独立验收、依赖安装和指纹复算均为 collector 证据，只验证本轮归档；不倒填运行时 CI、观测时点或被测模型成本。',
                 ])

(Path(inp['output_file'])).write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print('Wrote', inp['output_file'], 'attempts', len(attempts), 'usage', len(usage), 'waits', [(x['stage'], len(x['waits'])) for x in wait_traces])
