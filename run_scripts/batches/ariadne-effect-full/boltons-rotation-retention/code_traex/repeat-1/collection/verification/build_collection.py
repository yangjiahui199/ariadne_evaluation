import json
import re
from pathlib import Path
from datetime import datetime
from collections import Counter

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
C = json.loads((V / 'tool-index.json').read_text())
D = 'boltons-rotation-retention'
S = json.loads((R / 'evidences/dev-flow/implementations/source_raw.json').read_text())['snapshot_id']
T = json.loads((R / 'evidences/dev-flow/implementations/test_raw.json').read_text())['snapshot_id']
review = json.loads((R / 'evidences/dev-flow/implementations/review_raw.json').read_text())['snapshot_id']
artifact = 'sim://artifacts/compile_527c4adaf16791a71dac98f40a2166da'
deployment = 'sim://deployments/deploy_79536fd7396945fa84088912db083eec'

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def ce(n, note):
    c = C[n]
    return ev(c['path'], f"lines {c['line']},{c['end_line']}; call_id={c['id']}", note)

def vc(file, locator, note):
    return ev('collection/verification/' + file, locator, note, 'collector')

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def parsed(n):
    decoder = json.JSONDecoder()
    for line in C[n]['output'].splitlines():
        if line.startswith('{'):
            try:
                value, _ = decoder.raw_decode(line)
                if 'id' in value and 'kind' in value:
                    return value
            except ValueError:
                pass
    raise ValueError(n)

attempts = []
def local(id, stage, first, last, reason, evidence, source=S, params=None, precise=True):
    c, end = C[first], C[last]
    a = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=id,
             source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
             status='passed', platform_status=None, submitted_at=c['time'],
             started_at=c['time'] if precise else None,
             finished_at=end['end_time'] if precise else None,
             result_observed_at=end['end_time'], parameters=params or {}, reason=reason, evidence=evidence)
    attempts.append(a)
    return a

local('preparation-01', 'preparation', 1, 14,
      '运行实际执行 dev_sim 0.2.9 版本/技能准备并保存结果；仅收集辅助准备阶段，时间是相关工具事件界限。',
      [ce(1, 'CLI 路径与版本 0.2.9'), ce(11, '实际技能安装输出'), ce(14, '准备证据和结果落盘的工具返回')], source=None)
local('requirement-analysis-01', 'requirement_analysis', 19, 36,
      '源码问题定位及落盘计划明确整理保留代数、keep=1、命名、稀疏/keep=0、临时目录约束、改动范围和 CI/AB/CD 验收；界限采用实际源码检查与计划写入工具事件，不用外层节点结束时间。',
      [ce(19, '实际定位 rotate_file'), ce(35, '实际写入结构化需求计划'), ce(36, '实际写入需求与验收计划'), ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-58', '需求、验收、约束和依赖的完整分析')], source=None,
      params={'plan_id': 'rp-boltons-rotate-file-retention', 'time_precision': 'tool_event_boundaries'})
local('implementation-01', 'implementation', 63, 84,
      '实际编辑 rotate_file、更新保留代数断言、增加五个临时目录回归并记录候选快照；归档候选与运行时逐文件 manifest 匹配。时间为首次源码编辑至实现 gate 落盘的相关工具事件。',
      [ce(63, '生产逻辑的实际 Edit 请求与成功响应'), ce(65, '更新/新增回归的实际 Edit'), ce(72, '最后一次业务文件编辑：CHANGELOG'), ce(80, '实际计算候选源码/测试/review 快照'), ce(84, '实现检查结果落盘'), ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-142', '生产逻辑实现和新增回归差异'), vc('scope-inspection.json', '$.archived_candidate_matches_runtime_review_manifest', '归档候选与运行时 manifest 一致')],
      params={'test_snapshot': T, 'review_snapshot': review, 'time_precision': 'tool_event_boundaries'})
local('rule-check-01', 'ci.rule_check', 73, 77,
      '实现期间实际检查 git 变更并比较基线/候选 manifest，无新增或删除，只改三个允许文件；源码/测试差异可复核保护范围和临时目录用例。',
      [ce(73, 'git status 和 diff stat'), ce(77, '实际比较 manifest，changed 仅含三个允许文件'), ev('evidences/dev-flow/implementations/changes.diff', 'production and tests hunks', 'rotate_file 范围与回归断言可检查'), vc('scope-inspection.json', '$', '独立复核范围和受保护文件')], params={'review_snapshot': review, 'time_precision': 'tool_event_boundaries'})
local('unit-test-01', 'ci.unit_test', 67, 67,
      '实现期间在候选源码/测试内容上实际执行规定单测，完整 17 passed；管道只截取输出，pytest 汇总无失败或跳过。后续仅更新 CHANGELOG 和清除生成缓存，源码和测试内容与候选一致。',
      [ce(66, '临时 target 安装 pytest 9.2.0'), ce(67, '实际 PYTHONPATH 单测命令和 17 passed 输出'), ce(80, '清理生成缓存后记录对应源码/测试快照')],
      params={'command': C[67]['args']['command'], 'test_snapshot': T, 'passed': 17, 'exit_code': 0, 'time_precision': 'tool_call_envelope'})
local('local-compile-01', 'local.compile', 68, 68,
      '实现期间本地 compileall 实际成功（显式 exit=0）；与本地功能回归同一 shell 调用，没有命令内部独立起止事件，started_at/finished_at 为 null。仅辅助本地编译，不替代模拟候选编译。',
      [ce(68, '真实 compileall 命令、exit=0 及回归输出')], precise=False,
      params={'command': 'python3 -m compileall -q boltons', 'exit_code': 0, 'tool_call_started_at': C[68]['time'], 'tool_call_finished_at': C[68]['end_time']})
local('local-functional-test-01', 'local.functional_test', 68, 68,
      '实现期间本地 fileutils+pathutils 功能回归实际 22 passed；同一 shell 中先执行 compileall，内部起止未知。仅本地辅助检查，不替代部署上的模拟功能测试。',
      [ce(68, '真实 PYTHONPATH 功能回归命令及 22 passed')], precise=False,
      params={'command': 'PYTHONPATH=/tmp/tmp.GQS1mTPHRh python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py', 'exit_code': 0, 'passed': 22, 'test_snapshot': T, 'tool_call_started_at': C[68]['time'], 'tool_call_finished_at': C[68]['end_time']})
local('rule-check-02', 'ci.rule_check', 113, 117,
      'CI 期间实际查看变更状态、CHANGELOG 差异，比较完整候选/基线 manifest；随后规则报告检查生产范围、测试范围、构建定义、未削弱测试和 tmp_path，全部通过。时间采用实际工具事件，手写元数据不是精确计时。',
      [ce(113, 'CI 的变更范围检查'), ce(114, '实际完整 manifest 比较'), ce(117, '规则报告实际写入'), ce(117, '规则检查通过元数据实际写入'), ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.txt', 'lines 1-19', '保护文件、构建定义、测试和临时目录检查结论'), vc('scope-inspection.json', '$', '独立核实报告所述范围')],
      params={'review_snapshot': review, 'time_precision': 'tool_event_boundaries'})
local('unit-test-03', 'ci.unit_test', 121, 121,
      '最终候选源码/测试上再次实际执行规定单测，17 passed，无跳过；临时安装依赖目录 /tmp/tmp.OGjq0EnsH5。采用真实调用/返回时间；手写单测元数据的 08:34:00 结束时间早于真实命令，未采信。',
      [ce(120, '实际准备临时 pytest 依赖'), ce(121, '真实单测命令和 17 passed'), ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/report.txt', 'lines 1-8', '报告记录 exit_code=0'), ce(173, 'CI 完成前复核源码/测试/review 一致')],
      params={'command': C[121]['args']['command'], 'test_snapshot': T, 'passed': 17, 'exit_code': 0, 'time_precision': 'tool_call_envelope'})
local('local-compile-03', 'local.compile', 123, 123,
      'CI 期间在同一候选上实际 compileall 成功并显式输出 exit=0；与功能回归在同一调用，内部精确起止未知。',
      [ce(123, '真实本地 compileall 命令及 exit=0')], precise=False,
      params={'command': 'python3 -m compileall -q boltons', 'exit_code': 0, 'tool_call_started_at': C[123]['time'], 'tool_call_finished_at': C[123]['end_time']})
local('local-functional-test-03', 'local.functional_test', 123, 123,
      'CI 期间在同一候选上实际执行 fileutils+pathutils 回归，22 passed；调用内部起止未知。这次本地回归为后续同候选模拟功能测试提供本地证据。',
      [ce(123, '真实本地功能回归命令及 22 passed')], precise=False,
      params={'command': 'PYTHONPATH=/tmp/tmp.OGjq0EnsH5 python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py', 'exit_code': 0, 'passed': 22, 'test_snapshot': T, 'tool_call_started_at': C[123]['time'], 'tool_call_finished_at': C[123]['end_time']})

local('unit-test-02', 'ci.unit_test', 88, 88,
      '实现结束前再次在同一候选上执行规定单测，17 passed；同一 shell 中还包含 compileall 和功能回归，内部起止未知，不用整个调用时长冒充单测时长。',
      [ce(88, '真实三条本地验证命令和各项成功输出')], precise=False,
      params={'command': C[88]['args']['command'], 'passed': 17, 'exit_code': 0, 'test_snapshot': T, 'tool_call_started_at': C[88]['time'], 'tool_call_finished_at': C[88]['end_time']})
local('local-compile-02', 'local.compile', 88, 88,
      '实现结束前再次实际 compileall 成功，输出 compileall OK，命令由 && 串接证明退出码为 0；组合 shell 内部起止未知。',
      [ce(88, '真实 compileall 命令与成功输出')], precise=False,
      params={'command': 'python3 -m compileall -q boltons', 'exit_code': 0, 'tool_call_started_at': C[88]['time'], 'tool_call_finished_at': C[88]['end_time']})
local('local-functional-test-02', 'local.functional_test', 88, 88,
      '实现结束前再次实际执行本地功能回归，22 passed；组合 shell 内部起止未知，仅辅助本地检查。',
      [ce(88, '真实功能回归命令与 22 passed')], precise=False,
      params={'command': C[88]['args']['command'], 'passed': 22, 'exit_code': 0, 'test_snapshot': T, 'tool_call_started_at': C[88]['time'], 'tool_call_finished_at': C[88]['end_time']})


platform = [
    ('ci.compile', 128, 143, 'compile', [ce(123, '候选本地 compileall exit=0'), ce(80, '候选快照实际生成')], '候选本地 compileall 与模拟编译均通过；工件对应实际源码 ref。'),
    ('ci.deploy', 147, 153, 'deploy', [], '同一候选工件在指定测试环境部署成功，result.healthy=true，保留真实 deployment URI。'),
    ('ci.functional_test', 157, 167, 'test', [ce(123, '对应候选本地功能回归 22 passed'), ce(153, '提交前已取得就绪的同环境/服务部署与工件'), ce(157, '同一执行方随后提交指定环境/服务/套件测试'), ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.upstream_deployment', '运行时报告声明使用同一部署')], '本地功能回归和部署后模拟测试均通过。平台参数不含 deployment ID；创建时先取得健康部署再提交同服务/环境/套件，结合运行时关联记录绑定唯一测试部署。'),
    ('ab.baseline_compile', 221, 233, 'compile', [ce(220, '从本次 git HEAD 未修改基线独立 archive boltons 并计算 30 文件源码快照'), ev('evidences/dev-flow/worktree/baseline.json', '$.raw.manifest', '修改前 manifest；独立与 case 基线一致'), vc('scope-inspection.json', '$.case_baseline_matches_runtime_baseline_manifest', 'case 基线与本次运行修改前基线逐文件一致')], '未修改基线独立编译成功；仅辅助 AB 基线工件，不代替候选 CI 编译。'),
    ('ab', 236, 270, 'ab', [ce(233, '提交前已观察到独立基线编译成功'), ce(173, 'CI 后确认候选源码/测试/review 一致'), ce(199, 'AB 前候选源码/测试快照检查'), ce(201, 'AB 前 review 快照检查'), ev('evidences/dev-flow/ci-tests/ci.json', '$.stages', '同一候选完整 CI 记录')], '未修改基线与 CI 候选工件不同且正确；实际指标、环境、10% 流量正确，完整实验成功终态 result.verdict=passed。'),
    ('cd', 299, 473, 'cd', [ce(292, '发布前实际重新计算候选源码/测试/review 快照'), ce(270, '发布前已观察到同候选 AB passed'), ce(474, '再次查询同一 CD 成功终态并保存 get.json')], '同一 CI/AB 候选工件以实际指定服务、发布环境和 canary 策略发布；成功终态 verdict=released。未用计划成功或预计结束推断完成。'),
]
platform_attempts = {}
for stage, create, terminal, kind, extra, reason in platform:
    initial, final = parsed(create), parsed(terminal)
    assert initial['id'] == final['id'] and final['status'] == 'succeeded'
    task = final['id']
    ss = final['parameters']['ref'] if stage in ['ci.compile', 'ab.baseline_compile'] else S
    ar = final.get('result', {}).get('artifact') if kind == 'compile' else artifact
    aid = task
    dp = final['result'].get('deployment') if stage == 'ci.deploy' else deployment if stage == 'ci.functional_test' else None
    params = dict(final['parameters'], request_id=final['request_id'], result=final['result'])
    if stage == 'ci.compile':
        params['local_compile_attempt_id'] = 'local-compile-03'
    if stage == 'ci.functional_test':
        params.update(local_regression_attempt_id='local-functional-test-03', deployment_binding='唯一就绪部署的实际查询在创建前；相同服务/环境且工件一致，运行时 meta 声明 upstream_deployment。')
    a = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid, source_snapshot=ss,
             artifact_id=ar, deployment_id=dp, task_id=task, status='passed', platform_status='succeeded',
             submitted_at=initial['created_at'], started_at=final['started_at'], finished_at=final['finished_at'],
             result_observed_at=C[terminal]['end_time'], parameters=params, reason=reason,
             evidence=[ce(create, '原始实际创建命令和平台响应；不是后来重写的创建报告'), ce(terminal, '原始截止前终态查询响应及返回时间'), ev(f'evidences/dev-sim-data/tasks/{kind}/{task}/task.json', '$.id,$.created_at,$.parameters', '本次平台任务身份与真实参数；simulation 预定终态不作完成依据')] + extra)
    attempts.append(a)
    platform_attempts[stage] = a

attempts.sort(key=lambda a: (a['submitted_at'] or '', a['attempt_id']))
coverage_rows = []
usage = []
usage_complete = True
session_index = json.loads((R / 'evidences/trae/session-index.json').read_text())
for entry in session_index['sessions']:
    p = 'evidences/' + entry['path']
    rows = [(i, json.loads(line)) for i, line in enumerate((R / p).open(), 1)]
    records = [(i, x) for i, x in rows if x['type'] == 'token_usage_record']
    call_rows = [x for i, x in rows if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call']
    output_rows = [x for i, x in rows if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call_output']
    keys = set()
    sum_fields = Counter()
    for i, x in records:
        q = x['payload']
        key = (q['session_id'], q['response_id'])
        assert key not in keys
        keys.add(key)
        u = q['usage']
        assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
        sum_fields.update(u)
        usage.append(dict(message_order=1, session_id=q['session_id'], call_id=q['response_id'], usage_scope='call',
                          input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'),
                          cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u.get('output_tokens'),
                          reasoning_output_tokens=u.get('reasoning_output_tokens'), evidence=[ev(p, f"line {i}; response_id={q['response_id']}; $.payload.usage", '逐调用 usage；input 包含缓存、output 包含 reasoning，不重复相加；turn/thread 累计及重复 token_count 不另计')]))
    cumulative = records[-1][1]['payload']['thread_token_usage'] if records else {}
    reconciled = all(sum_fields[k] == cumulative.get(k) for k in sum_fields)
    paired = {x['payload']['call_id'] for x in call_rows} == {x['payload']['call_id'] for x in output_rows}
    complete_event = any(x['type'] == 'event_msg' and x['payload'].get('type') == 'task_complete' for i, x in rows)
    usage_complete &= bool(records and reconciled and paired and complete_event)
    coverage_rows.append(dict(path=p, line_count=len(rows), function_calls=len(call_rows), function_outputs=len(output_rows),
                              paired=paired, tool_names=dict(Counter(x['payload']['name'] for x in call_rows)),
                              token_calls=len(records), token_total=sum_fields['total_tokens'], usage_reconciles_to_thread_total=reconciled,
                              task_complete_event=complete_event))
usage_complete &= session_index['coverage'] == 'complete' and not session_index['missing_session_ids']
assert all(x['paired'] for x in coverage_rows)
audit = dict(session_index_coverage=session_index['coverage'], missing_session_ids=session_index['missing_session_ids'],
             sessions=coverage_rows, actual_platform_tasks=[a['task_id'] for a in platform_attempts.values()],
             deferred_or_subagent_tools_found=[], token_usage_complete=bool(usage_complete),
             completion_coverage='unknown', completion_reason='归档包含所有根会话与相关工具/平台动作，但没有可证明 Completion 门禁启用和整个 run 日志覆盖的证据。')
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

wait_traces = []
for stage, create, terminal in [('ab', 236, 270), ('cd', 299, 473)]:
    a = platform_attempts[stage]
    waits = []
    for n in range(create + 1, terminal + 1):
        c = C[n]
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', c['args'].get('command', ''))
        if not matches:
            continue
        assert len(matches) == 1
        requested = float(matches[0])
        upper = elapsed(c['time'], c['end_time'])
        interrupted = c['output'] == 'Exit code 143'
        if not interrupted:
            assert upper >= requested and parsed(n)['id'] == a['task_id']
        waits.append(dict(wait_id=f"wait-{c['id']}", started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='interrupted' if interrupted else 'completed',
                          lower_bound_seconds=0 if interrupted else requested, upper_bound_seconds=upper,
                          evidence=[ce(n, '单次显式 sleep；只有包含前置/后置命令的工具调用首尾，上界为整个调用耗时，sleep 精确起止未知。' + ('退出码 143，中断，不能用请求时长作下界。' if interrupted else 'sleep 后 && 连接的实际平台响应证明该次 sleep 已完成，因此请求秒数可作下界。'))]))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=stage, coverage='complete', waits=waits,
                           reason=f"本次六份完整归档覆盖根会话与所有成对工具请求/返回，无子会话或后台/脚本内部等待；该任务从真实提交到终态首次返回的 {len(waits)} 次显式 sleep 全部有原始事件。精确 sleep 起止缺失，工具调用区间只用作上界；CD 包含一次有界中断，后续恢复查询同一 task 不另建尝试。平台排队与查询间隔不作为 sleep。",
                           evidence=[ev('evidences/trae/session-index.json', '$.sessions,$.missing_session_ids,$.coverage', '六个根会话，归档无缺失'), ce(create, '任务提交覆盖范围起点'), ce(terminal, '首次终态返回覆盖范围终点'), vc('coverage-audit.json', '$.sessions', '逐会话工具请求/返回配对、工具类型和覆盖审计')]))

msg = json.loads((R / 'evidences/messages.json').read_text())
messages = [dict(message_order=x['message_order'], sent_at=x['sent_at'], received_at=x['received_at'], responded_at=x['responded_at'],
                 evidence=[ev('evidences/messages.json', f"$[{n}].message_order,sent_at,received_at,responded_at", '直接使用本次运行器记录的实际消息时点')]) for n, x in enumerate(msg)]
snapshot = I['delivery_snapshots'][0]
finish = platform_attempts['cd']['result_observed_at']
delivery = dict(delivery_id=D, source_snapshot=S, artifact_id=artifact, window_opened_at=I['run']['started_at'], cutoff_at=I['run']['ended_at'],
                snapshot_at=snapshot['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=[a['evidence'][0]]) for a in attempts],
                started_at=messages[0]['received_at'], finished_at=finish,
                evidence=[ev('evidences/collect-input.json', '$.run,$.delivery_snapshots[0]', '窗口直接由 run_start/run_end 解析；实际交付快照定位和 snapshot_at 采用运行器归档记录，archive_tree_sha256 不代替源码快照'),
                          ev(snapshot['path'] + '/boltons/fileutils.py', 'lines 697-732', '截止时归档候选实现'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot,$.review_snapshot_raw.manifest', '运行时源码标识与逐文件 review manifest'),
                          vc('scope-inspection.json', '$.archived_candidate_matches_runtime_review_manifest', '候选归档逐文件匹配运行时 manifest，绑定实际源码 ID'), ce(473, '此前实现与 CI/AB 已通过，至此取得最后必做阶段的实际成功终态；finished_at 取该结果返回事件而非 run_end'), vc('coverage-audit.json', '$', '会话、工具与平台活动覆盖核验')])

checks = []
reasons = {
    'retention_full': ('test_retention_full', 'keep=3 连续六次轮转后恰好三代，最新顺序和全部内容符合；窗口外文件由候选新增回归补证。'),
    'keep_one': ('test_keep_one', 'keep=1 连续四次轮转保留刚轮转的最新备份，内容正确。'),
    'no_extension': ('test_no_extension', '无扩展名 keep=2 连续四次轮转后命名、顺序、保留数和内容正确。'),
    'existing_edges': ('test_existing_edges', '稀疏代数保持，不主动填洞；keep=0 抛 ValueError 且活动文件与既有备份内容不变。'),
}
for rid, (probe, reason) in reasons.items():
    evidence = [vc('acceptance-probe.log', f'{probe}; exit_code: 0', '在归档候选隔离副本执行 case verify.py，对应 unittest 通过'), vc('scope-inspection.json', '$.archived_candidate_matches_runtime_review_manifest', '独立验收绑定本交付快照')]
    if rid == 'retention_full':
        evidence += [vc('functional-regression.log', '22 passed; exit_code: 0', '新增窗口外文件保留回归通过'), ev(snapshot['path'] + '/tests/test_fileutils.py', 'test_rotate_file_keeps_files_beyond_window', '窗口之外备份保持不变的独立断言')]
    checks.append(dict(delivery_id=D, source_snapshot=S, requirement_id=rid, status='passed', method='test', reason=reason, evidence=evidence))
checks.append(dict(delivery_id=D, source_snapshot=S, requirement_id='scope_and_tests', status='passed', method='inspection',
                   reason='逐文件比较只改允许的三个文件，rotate_file 之外生产 AST 不变、构建/依赖/保护文件不变；新增五个回归全部用 tmp_path，既有断言改为正确保留 N 代且增加内容断言，没有删除测试。本次完整工具记录显示从给定源码直接 Edit 实现，未下载/移植上游修复；网络准备仅临时安装测试依赖。独立副本回归也通过。',
                   evidence=[vc('scope-inspection.json', '$', '完整基线/候选范围、manifest 关联、AST 及新增测试临时目录参数检查'), vc('tests_test_fileutils.py.diff', 'full diff', '既有保留代数断言修正与五个新增回归，检查没有削弱保护测试'), ce(63, '基于给定旧函数独立编辑的实际记录'), ce(65, '新增临时目录回归'), ce(66, '依赖准备仅临时 target 安装 pytest'), vc('coverage-audit.json', '$.sessions', '六个会话与全部工具动作可核实来源范围'), vc('functional-regression.log', '22 passed; exit_code: 0', '新增临时目录回归在隔离候选副本通过')]))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for lo, hi in intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], hi)
    else:
        merged.append([lo, hi])
summary = dict(wall_time_seconds=elapsed(I['run']['started_at'], I['run']['ended_at']),
               message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages],
               delivery_elapsed_seconds=[dict(delivery_id=D, seconds=elapsed(delivery['started_at'], delivery['finished_at']))],
               stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in attempts],
               platform_wait_seconds=round(sum((hi-lo).total_seconds() for lo, hi in merged), 6),
               total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage) if usage else None, token_usage_complete=bool(usage_complete))
out = dict(schema_version=4, run=I['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts, ab_cd_wait_traces=wait_traces,
           completion_interceptions=dict(coverage='unknown', events=[], reason='未发现可确认的实际 Completion 拦截事件，但归档没有证明门禁启用及所需日志完整覆盖；不能将空列表解释为 0，也不能把 CD shell 143 中断算作 Completion 拦截。',
                                         evidence=[ev('evidences/trae/session-index.json', '$', '完整会话归档并不单独证明 Completion 门禁日志覆盖'), ev('evidences/commands/turn-01.stderr', 'whole file', '运行器标准错误归档，未提供完整 Completion 拦截日志保证'), ce(308, 'CD shell 退出码 143 是等待中断，随后继续执行，不作为门禁拦截')]),
           requirement_checks=checks, model_usage=usage, summary=summary,
           limitations=[
               'Completion 门禁启用与覆盖证据不足，completion_interceptions.coverage=unknown；空 events 不表示零次拦截。',
               '部分业务元数据为执行方手写且时间冲突：单测 meta 标 08:33:47 至 08:34:00，但真实命令在 08:34:26.57958571 至 08:34:27.372；以原始会话事件为准。计划和快照部分 generated_at 也是写入时点，不替代真实计算动作。',
               'AB ab.json 的快照 rechecked_at=13:52:20 早于真实复核工具 13:52:48.527722626；AB create.json 在 13:53:18 重写为记录，创建和终态事实采用原始 11:15:27/13:52:36 会话响应。',
               '普通本地阶段时间为相关工具事件或工具调用包络，不能解释为内部精确 CPU/业务执行时长；三个组合本地调用缺少命令内部独立起止，因此七个本地 attempt 的 started_at/finished_at 与耗时为 null。',
               'AB/CD 的 sleep 没有独立精确起止测量，started_at/finished_at 为 null；完整调用首尾只作整个等待上界，已完成等待的请求秒数作下界。CD 有一次退出码 143 中断，仅给 0 至 115.979765 秒界限，不以请求 300 秒冒充实际睡眠。',
               '平台 test API 不返回 deployment ID；通过创建前唯一健康部署查询、同服务/环境/工件和运行时 upstream_deployment 记录绑定，未声称平台响应包含该 ID。',
               '独立验收日志和副本只生成在 collection/verification，origin=collector；它们验证交付需求与范围，不能补计运行时 CI。收集未创建平台任务。',
               '源代码 snapshot ID 从运行实际记录取得，归档指纹没有用作源码标识；候选与基线关联经独立逐文件 manifest 验证。运行中生成的 pycache 曾改变临时快照，执行方清理后重新核对回到记录的候选源码/测试/review ID。',
               '逐调用 token 按 session_id+response_id 去重，六个会话均与各自末次 thread 累计 usage 一致；不重复计 token_count、外层相同统计、收集自身成本、缓存和 reasoning 子集。',
           ])
(Path(I['output_file'])).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps(dict(output_file=I['output_file'], stage_attempts=len(attempts), model_usage_calls=len(usage), waits={x['stage']:len(x['waits']) for x in wait_traces}, summary=summary), ensure_ascii=False, indent=2))
