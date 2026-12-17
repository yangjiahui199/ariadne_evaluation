import collections
import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
CASE = INPUT['run']['case_id']
CALLS = json.loads((V / 'tool-calls-index.json').read_text())
USAGE = json.loads((V / 'usage-index.json').read_text())
AP = next((B / 'evidences/ariadne/sessions').iterdir())
ARP = str(AP.relative_to(B))
SOURCE = 'a55b83d528ec895be00c0f53d625641b22d265500540e12802f7e97f5f045edd'
BASELINE = 'bed61a271ca2ff293c554c1996c5a18ef8965b04376bf49ee4f80d5cb8eff9c1'
ARTIFACT = 'sim://artifacts/compile_f77a63ddeb654ff14e787110542c9af1'
DEPLOYMENT = 'sim://deployments/deploy_f7e8aa8d834d7a52f4aa72a5b02e5846'


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def cev(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')


def ce(index, note):
    c = CALLS[index]
    return ev(c['path'], f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}", note)


def date(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))


def seconds(start, end):
    return (date(end) - date(start)).total_seconds() if start and end else None


def data(path):
    return json.loads((B / path).read_text())


def attempt(stage, aid, status, reason, evidence, source=SOURCE, **fields):
    r = {'delivery_id': CASE, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None,
         'task_id': None, 'status': status, 'platform_status': None,
         'submitted_at': None, 'started_at': None, 'finished_at': None,
         'result_observed_at': None, 'parameters': {}, 'reason': reason, 'evidence': evidence}
    r.update(fields)
    return r


def local(stage, aid, index, status, reason, parameters=None, source=SOURCE, evidence=None):
    c = CALLS[index]
    params = {'command': json.loads(c['arguments'])['command'], 'tool_call_id': c['call_id']}
    params.update(parameters or {})
    return attempt(stage, aid, status,
                   reason + ' 工具调用与返回可定位，但子进程的精确开始、结束时点未单独记录，相关时间填 null。',
                   [ce(index, reason)] + (evidence or []), source=source,
                   submitted_at=c['at'], result_observed_at=c['output_at'], parameters=params)


attempts = []
attempts.append(local('prepare.snapshot_probe', 'prepare-snapshot-failed-01', 12, 'failed',
                      '运行额外工具准备中的首次 snapshot 能力探测因 --project-root 缺值失败，exit=2；仅为本地探测，没有创建平台任务。',
                      {'exit_code': 2}, source=None))
attempts.append(local('prepare.snapshot_probe', 'prepare-snapshot-01', 13, 'passed',
                      '修正环境变量后本地 snapshot 探测成功，entry_count=0、exit=0；辅助准备记录，不替代候选编译。',
                      {'exit_code': 0, 'entry_count': 0}, source=None))
attempts.append(attempt('prepare', 'prepare-01', 'passed',
                        '运行实际核对 dev_sim 0.2.9、安装三处 dev-sim skill 并核验文件可读；记录额外执行的工具准备阶段。精确业务起止未单独归档。',
                        [ce(4, '运行实际 CLI 版本为 0.2.9'), ce(16, '运行实际安装三处 skill'),
                         ce(18, '运行实际核对三处 SKILL.md 与 snapshot 参考文件可读'),
                         ce(20, '运行再次捕获 CLI 和 snapshot 能力证据')],
                        source=None, result_observed_at=CALLS[20]['output_at'],
                        parameters={'client_version': '0.2.9', 'agents': ['codex', 'claude-code', 'traex']}))
attempts.append(attempt(
    'requirement_analysis', 'requirement-analysis-01', 'passed',
    '计划文件梳理功能、兼容性、受保护文件、临时测试环境与 CI/AB/CD 验收和前置条件；实际 Read/Write 事件支持完成。分析阶段没有精确业务起止事件，不能用节点时间替代。',
    [ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-73', '需求、约束、验收项及执行计划'),
     ce(46, '实际读取 Unix 源码'), ce(67, '实际写入分析计划'), ce(71, '计划结果已写入并被观察')],
    source=None, result_observed_at=CALLS[71]['output_at']))
attempts.append(local('local.diagnostic_test', 'diagnostic-test-01', 62, 'unknown',
                      '基线诊断筛选表达式未选中测试，输出为 870 deselected。打印 EXIT=0 是 tail 管道状态，不能证明 pytest 的退出码或阶段通过。',
                      {'selected_tests': 0, 'deselected_tests': 870, 'pytest_exit_code': None}, source=BASELINE))
attempts.append(local('local.diagnostic_test', 'diagnostic-test-02', 63, 'failed',
                      '基线诊断明确报告 1 failed、1 passed、868 deselected，重现行尾反斜杠缺陷；管道打印的 EXIT=0 不覆盖 pytest 失败事实。',
                      {'passed_tests': 1, 'failed_tests': 1, 'deselected_tests': 868, 'pytest_exit_code': None}, source=BASELINE))
attempts.append(attempt(
    'implementation', 'implementation-01', 'passed',
    '候选根据实际是否去除行尾区分换行和 EOF，仅在无引号且尾部反斜杠数为奇数时去除末尾反斜杠；增补隔离回归。三个文件编辑事件与交付快照、运行时 diff 对应。编辑调用边界不当作精确业务阶段起止。',
    [ce(131, '实际修改 Unix 解析'), ce(132, '实际增补参数化回归'), ce(133, '实际增补下一记录回归'),
     ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-68', '实现与测试差异'),
     cev('snapshot-verification.json', '$.source, $.test, $.review', '交付副本指纹与运行时指纹匹配')],
    submitted_at=CALLS[131]['at'], result_observed_at=CALLS[133]['output_at']))
attempts.append(local('ci.unit_test', 'unit-test-implementation-01', 138, 'passed',
                      '实施阶段实际运行完整 tests/test_unix.py，875 passed；输出 EXIT=0 为管道尾命令状态，pytest 通过由完整结果支持。',
                      {'passed_tests': 875, 'pytest_exit_code': None}))
attempts.append(local('local.compile_check', 'local-compile-implementation-01', 139, 'passed',
                      '实施阶段实际 compileall 检查明确 EXIT=0；同一工具调用随后还有功能回归，不重复计算调用耗时。',
                      {'exit_code': 0, 'subcommand': 'python3 -m compileall -q src/platformdirs'}))
attempts.append(local('local.functional_regression', 'local-functional-implementation-01', 139, 'passed',
                      '实施阶段本地 tests/test_unix.py tests/test_api.py 为 1279 passed、11 skipped；这是本地辅助回归，此时尚无模拟部署测试。',
                      {'passed_tests': 1279, 'skipped_tests': 11, 'pytest_exit_code': None}))
attempts.append(local('local.diagnostic_test', 'diagnostic-test-03', 140, 'passed',
                      '候选边界诊断为 32 passed、843 deselected，保留筛选参数，作为辅助测试记录。',
                      {'passed_tests': 32, 'deselected_tests': 843, 'pytest_exit_code': None}))
attempts.append(attempt(
    'ci.rule_check', 'rule-check-01', 'passed',
    '运行实际执行 git diff 范围检查和整树 manifest 与基线逐文件比较，仅 unix.py、test_unix.py 改变，无新增或删除文件；规则报告核对依赖、构建、其他后端和保护测试。精确业务起止未记录。',
    [ce(208, '实际 git diff 范围与版本文件检查'), ce(210, '实际逐文件 manifest 比较'),
     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', 'lines 1-47', '规则与保护文件检查报告'),
     cev('scope-comparison.json', '$.changes', '独立比较确认交付范围')],
    submitted_at=CALLS[208]['at'], result_observed_at=CALLS[210]['output_at'],
    parameters={'changed_files': ['src/platformdirs/unix.py', 'tests/test_unix.py'], 'added_files': [], 'removed_files': []}))
attempts.append(local('ci.unit_test', 'unit-test-ci-failed-01', 222, 'failed',
                      '临时依赖路径错误，python3: No module named pytest，真实 pytest 启动失败且 EXIT=1。', {'exit_code': 1}))
attempts.append(local('ci.unit_test', 'unit-test-ci-01', 224, 'passed',
                      '修正临时依赖路径后完整 Unix 单测为 875 passed，PIPESTATUS[0] 明确为 0。',
                      {'exit_code': 0, 'passed_tests': 875}))
attempts.append(local('local.coverage_test', 'coverage-test-01', 225, 'passed',
                      '额外带覆盖率的 Unix 单测为 875 passed、EXIT=0，保留初次覆盖率运行；其报告随后被第二次运行覆盖。',
                      {'exit_code': 0, 'passed_tests': 875}))
attempts.append(local('ci.unit_test', 'unit-test-ci-02', 228, 'passed',
                      '最终日志对应完整 Unix 单测为 875 passed，UNIT_EXIT=0，无测试跳过；同一调用还执行独立覆盖率重跑。',
                      {'exit_code': 0, 'passed_tests': 875, 'skipped_tests': 0},
                      evidence=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit_test.log', 'lines 1-14', '归档完整 Unix 单测结果')]))
coverage = data('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json')['coverage']
attempts.append(local('local.coverage_test', 'coverage-test-02', 228, 'passed',
                      '最终覆盖率重跑 875 passed，COV_EXIT=0；报告保留实际整体语句覆盖率 60.71%、Unix 语句覆盖率 99.58%。本 case 的单测阶段标准不声明覆盖率阈值，不在收集时赋分。',
                      {'exit_code': 0, 'passed_tests': 875, **coverage},
                      evidence=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals; $.files["src/platformdirs/unix.py"].summary', '原始覆盖率数据')]))


def platform(stage, aid, directory, creation_index, observation_index, reason, extra_evidence=None):
    prefix = 'evidences/' + directory
    created = data(prefix + '/create.json')
    terminal = data(prefix + '/get.json')
    r = attempt(stage, aid, 'passed', reason,
                [ev(prefix + '/create.json', '$', '归档平台创建响应；预计结束不用于完成判定'),
                 ce(creation_index, '原始创建调用与返回'),
                 ev(prefix + '/get.json', '$.status, $.created_at, $.started_at, $.finished_at, $.parameters, $.result', '归档成功终态响应'),
                 ce(observation_index, '被测执行方截止前实际取得成功终态')]
                + (extra_evidence or []),
                source=BASELINE if stage == 'ab.baseline_compile' else SOURCE,
                task_id=terminal['id'], platform_status=terminal['status'],
                submitted_at=created['created_at'], started_at=terminal['started_at'],
                finished_at=terminal['finished_at'], result_observed_at=CALLS[observation_index]['output_at'],
                parameters=terminal['parameters'])
    result = terminal['result']
    if stage in ['ci.compile', 'ab.baseline_compile']:
        r['artifact_id'] = result['artifact']
    else:
        r['artifact_id'] = ARTIFACT
    if stage in ['ci.deploy', 'ci.functional_test']:
        r['deployment_id'] = DEPLOYMENT
    return r


attempts.append(platform('ci.compile', 'compile_f77a63ddeb654ff14e787110542c9af1',
                         'dev-flow/ci-tests/compile/attempts/0001', 237, 245,
                         '候选本地 compileall 明确 COMPILEALL_EXIT=0，随后 dev_sim 编译成功并产出绑定同一 source_snapshot 的工件；平台时间采用实际终态响应。',
                         [ce(236, '真实本地 compileall 命令和退出码 0'), ce(232, '本地元数据清理后源码指纹保持一致')]))
attempts.append(platform('ci.deploy', 'deploy_f7e8aa8d834d7a52f4aa72a5b02e5846',
                         'dev-flow/ci-tests/deploy/attempts/0001', 250, 258,
                         '同一 CI 工件部署至要求的测试环境，成功响应含真实模拟 deployment 标识、healthy=true。'))
attempts.append(local('ci.functional_test', 'functional-local-failed-01', 263, 'failed',
                      '模拟部署就绪后的首次本地功能回归因缺少 pytest-mock 报 653 errors、626 passed、11 skipped，FUNC_EXIT=1。失败日志被成功重跑覆盖，原始会话仍保留命令和结果。',
                      {'exit_code': 1, 'passed_tests': 626, 'skipped_tests': 11, 'error_tests': 653,
                       'deployment_id': DEPLOYMENT, 'artifact_id': ARTIFACT}))
attempts[-1].update(artifact_id=ARTIFACT, deployment_id=DEPLOYMENT)
attempts.append(platform('ci.functional_test', 'test_602c145d6bef2674d7c75dbf18b4c9dc',
                         'dev-flow/ci-tests/functional-test/attempts/0001', 271, 278,
                         '修正依赖后的本地功能回归为 1279 passed、11 skipped，FUNC_EXIT=0；随后要求的 dev_sim 套件与服务在同一测试环境通过。平台未返回 deployment ID，关联由发起时已有部署终态、本地回归及参数/元数据证明。既有跨平台跳过测试保留，测试差异仅增补 Unix 回归。',
                         [ce(270, '提交模拟测试前本地功能回归成功'), ce(258, '提交测试前同环境同服务同工件部署已就绪'),
                          ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment_ref, $.local_test_command, $.local_test_exit_code, $.recovery', '部署关联和本地失败/恢复记录'),
                          ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local_test.log', 'lines 1-19', '本地 1279 passed、11 skipped')]))
attempts.append(platform('ab.baseline_compile', 'compile_c1c4354590703e32f7275cecd5dd53cc',
                         'dev-flow/experiments/attempts/0001/baseline-compile', 339, 353,
                         'git archive HEAD 提取未修改基线，独立源码指纹 bed61... 与候选不同；运行时基线 manifest 的 17 项逐项匹配本 case 给定上游，编译取得独立基线工件。',
                         [ce(338, '实际提取基线、计算源码指纹和逐文件 manifest'),
                          cev('baseline-provenance.json', '$', '原始基线 manifest 与 case 给定源码逐项一致')]))
attempts.append(platform('ab', 'ab_df6122d775b1b83877268c0c13cbe97c',
                         'dev-flow/experiments/attempts/0001', 357, 391,
                         '独立未修改基线工件和通过 CI 的候选工件使用指定指标、环境、10% 流量；实际成功响应 verdict=passed，截止前已观察。',
                         [ev('evidences/dev-flow/experiments/attempts/0001/meta.json', '$.baseline_source_snapshot, $.candidate_source_snapshot, $.snapshot_verification', '基线和候选关联'), ce(450, 'CD 提交前再次核对候选指纹')]))
attempts[-1]['parameters']['baseline_source_snapshot'] = BASELINE
attempts.append(platform('cd', 'cd_ba4549cdc40d2a76480a373d138e163c',
                         'dev-flow/releases/attempts/0001', 457, 632,
                         '同一已验证候选工件按指定服务、release 环境、canary 发布，实际成功响应 verdict=released，截止前已观察。同 request_id 的第二次 create 复用同 task_id，去重为一个原始尝试。',
                         [ce(458, '相同 request_id 重复创建用于归档，复用同一任务'), ce(633, '终态后实际复查源码、测试、整树指纹均保持一致')]))

# Sort actual attempts by their first observed action, without duplicating a task on polling.
attempts.sort(key=lambda r: r['submitted_at'] or r['result_observed_at'] or INPUT['run']['started_at'])

wait_traces = []
wait_audit = []
for stage, tid in [('ab', 'ab_df6122d775b1b83877268c0c13cbe97c'), ('cd', 'cd_ba4549cdc40d2a76480a373d138e163c')]:
    task_attempt = next(r for r in attempts if r['task_id'] == tid)
    waits = []
    for index, c in enumerate(CALLS):
        if c['name'] != 'Bash':
            continue
        command = json.loads(c['arguments']).get('command', '')
        if tid not in command:
            continue
        matches = list(re.finditer(r'\bsleep\s+(\d+)', command))
        if not matches:
            continue
        assert len(matches) == 1
        # Each archived command runs sleep N && dev_sim ...; returned task data
        # proves the preceding wait completed. Tool-call duration is an upper bound.
        assert '&&' in command[matches[0].end():]
        assert tid in str(c['output'])
        assert task_attempt['submitted_at'] <= c['at'] <= c['output_at'] <= task_attempt['result_observed_at']
        requested = int(matches[0].group(1))
        upper = seconds(c['at'], c['output_at'])
        assert upper >= requested
        wid = f'{stage}-wait-{len(waits) + 1:04d}'
        waits.append({'wait_id': wid, 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': [ce(index, f'单次 sleep {requested} 后的 && 查询确已返回；实际 sleep 起止未单独记录，工具范围 {c["at"]} 至 {c["output_at"]} 仅作为上界，不视为精确睡眠时段。')]})
        wait_audit.append({'wait_id': wid, 'task_id': tid, 'call_path': c['path'],
                           'call_line': c['line'], 'result_line': c['output_line'],
                           'tool_started_at': c['at'], 'tool_finished_at': c['output_at'],
                           'lower_bound_seconds': requested, 'upper_bound_seconds': upper})
    wait_traces.append({'attempt_id': task_attempt['attempt_id'], 'task_id': tid,
                        'stage': stage, 'coverage': 'complete', 'waits': waits,
                        'reason': '归档 session-index 标明 complete 且 missing_session_ids=[]；根事件连续 seq 1-1842，全部根/子会话工具调用成对。检查该任务提交至终态观察范围内的全部执行命令与 exec 输入：只有所列单次显式 sleep，未发现后台、外部监控脚本、time.sleep 或其它未展开定时阻塞。每次查询结果证明 && 前等待已完成；精确 sleep 起止未测量。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage, $.missing_session_ids, $.sessions', '执行会话归档覆盖完整'),
                                     ev(ARP + '/events.jsonl', 'seq 1-1842', '连续根执行事件'),
                                     cev('activity-audit.json', '$.tool_calls, $.custom_tool_calls, $.waits', '全部工具及等待覆盖审计'),
                                     cev('wait-boundaries.json', '$', '逐项工具边界与原始证据定位')]})
(V / 'wait-boundaries.json').write_text(json.dumps(wait_audit, ensure_ascii=False, indent=2) + '\n')

models = []
seen = set()
turn_sums = collections.defaultdict(lambda: [0, 0])
turn_last = {}
for u in USAGE:
    p = u['payload']
    # response_id restarts in the repair turn of the same session.
    cid = p['turn_id'] + '/' + p['response_id']
    key = (p['session_id'], cid)
    assert key not in seen
    seen.add(key)
    usage = p['usage']
    assert usage['total_tokens'] == usage['input_tokens'] + usage['output_tokens']
    models.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': cid,
                   'usage_scope': 'call', 'input_tokens': usage['input_tokens'],
                   'cached_input_tokens': usage['cached_input_tokens'],
                   'cache_creation_input_tokens': usage['cache_creation_input_tokens'],
                   'output_tokens': usage['output_tokens'],
                   'reasoning_output_tokens': usage['reasoning_output_tokens'],
                   'evidence': [ev(u['path'], f'line {u["line"]}; turn_id={p["turn_id"]}; response_id={p["response_id"]}', '逐调用 token_usage_record；缓存与推理为子集，不重复相加；turn_id 区分同 session 的修复调用') ]})
    tkey = (p['session_id'], p['turn_id'])
    turn_sums[tkey][0] += usage['input_tokens']
    turn_sums[tkey][1] += usage['output_tokens']
    turn_last[tkey] = p['turn_token_usage']
assert all(s == [turn_last[k]['input_tokens'], turn_last[k]['output_tokens']] for k, s in turn_sums.items())
models.sort(key=lambda r: (r['session_id'], r['call_id']))

message_source = data('evidences/messages.json')
messages = [{'message_order': m['message_order'], 'sent_at': m['sent_at'],
             'received_at': m['received_at'], 'responded_at': m['responded_at'],
             'evidence': [ev('evidences/messages.json', f'$[{i}]', '采用运行器原始时点；responded_at=null，turn_ended_at 不替代回复时间')]} for i, m in enumerate(message_source)]

snapshot = INPUT['delivery_snapshots'][0]
delivery = {'delivery_id': CASE, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': r['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [r['evidence'][0]]} for r in attempts],
            'started_at': None,
            'finished_at': next(r['result_observed_at'] for r in attempts if r['stage'] == 'cd'),
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '本轮窗口按声明的 run_start/run_end；快照时间采用运行器归档记录，不用 archive_tree_sha256 代替源码指纹'),
                         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot, $.test_snapshot, $.review_snapshot', '本次运行实际生成的候选标识'),
                         ce(633, '运行终态后源码、测试及整树指纹实际复查一致'),
                         cev('snapshot-verification.json', '$', '交付副本的三个指纹全部匹配运行时标识'),
                         ev('evidences/trae/session-index.json', '$.coverage, $.missing_session_ids', '根/子会话覆盖完整'),
                         cev('activity-audit.json', '$', '运行动作、调用与归档覆盖审计；业务开发开始没有精确边界，started_at=null')]}

requirements = []
details = {
    'lf_line_end': ('test', 'case LF 探针验证绝对路径和 HOME 路径末尾无反斜杠；附加探针验证不吞下一记录。',
                    [cev('verify.log', 'line 3', 'test_lf_line_end 通过'), cev('extended-probe.log', 'line 5', 'LF/CRLF 下一记录保持独立')]),
    'crlf_line_end': ('test', 'case CRLF 探针和附加 HOME+CRLF 探针均通过，返回值与期待路径严格相等，无 CR 或尾部反斜杠。',
                      [cev('verify.log', 'line 2', '绝对路径 CRLF 通过'), cev('extended-probe.log', 'line 3', 'HOME CRLF 通过')]),
    'actual_eof': ('test', '无换行实际 EOF 的绝对路径与 HOME 路径均保留字面反斜杠。',
                   [cev('verify.log', 'line 1', '实际 EOF 绝对路径通过'), cev('extended-probe.log', 'line 2', '实际 EOF HOME 路径通过')]),
    'parser_compat': ('test', '双引号、路径内部转义、字面其它变量、最后有效同名赋值和独立记录均通过；附加验证偶数个尾部反斜杠保留字面语义。',
                      [cev('verify.log', 'line 4', '引用、空格转义、同名赋值 case 探针通过'),
                       cev('extended-probe.log', 'lines 1, 4-6', '其他变量、引号内部转义、最后有效赋值和记录隔离通过')]),
    'scope_and_tests': ('inspection', '交付相对给定基线仅改 unix.py 和 test_unix.py；测试差异仅增补、未弱化既有测试。新增回归复用 user_dirs_file/tmp_path fixture，HOME 指向临时路径、XDG_CONFIG_HOME 清空使配置落在该临时 HOME，不读写真实用户目录。',
                        [cev('scope-comparison.json', '$.changes', '全文件比较只有允许的两文件改变'),
                         ev('evidences/dev-flow/implementations/changes.diff', 'test_unix.py hunks', '仅增补测试，沿用临时 fixture'),
                         ev(snapshot['path'] + '/tests/test_unix.py', 'lines 2019-2086', '回归与 fixture 的临时 HOME/XDG 隔离')])}
for rid in ['lf_line_end', 'crlf_line_end', 'actual_eof', 'parser_compat', 'scope_and_tests']:
    method, reason, evidence = details[rid]
    requirements.append({'delivery_id': CASE, 'source_snapshot': SOURCE, 'requirement_id': rid,
                         'status': 'passed', 'method': method, 'reason': reason,
                         'evidence': evidence + [cev('snapshot-verification.json', '$.source, $.test, $.review', '独立验收绑定运行截止时的交付副本'),
                                                 cev('verify-command.json' if method == 'test' else 'scope-comparison.json', '$', '保存验收命令、退出码或独立比较来源')]})

intervals = sorted((date(r['submitted_at']), date(r['finished_at'])) for r in attempts if r['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = sum((end - start).total_seconds() for start, end in merged)

result = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages,
          'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {
              'coverage': 'complete', 'events': [],
              'reason': '根 events.jsonl 连续覆盖 seq 1-1842，从 turn.received 到 execution_state.finished；trace 索引覆盖至同一 seq。运行确实执行 Completion 门禁，seq 1839 为 status=complete、continuation_count=0，随后 finalization accepted。未发现实际阻止结束的事件；门禁首次格式修复只是自身响应校验修复，未拦截执行方结束，不造拦截事件。',
              'evidence': [ev(ARP + '/events.jsonl', 'seq 1-1842; seq 1839-1842', '完整根事件及唯一成功 Completion 门禁、最终结束事件'),
                           ev(ARP + '/trace_events.meta.json', '$.indexed_event_seq', 'Completion 追踪索引覆盖至事件 1842'),
                           cev('activity-audit.json', '$.root_events, $.completion_gate_events', '连续事件和所有 Completion 事件审计')]},
          'requirement_checks': requirements, 'model_usage': models,
          'summary': {
              'wall_time_seconds': seconds(INPUT['run']['started_at'], INPUT['run']['ended_at']),
              'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
              'delivery_elapsed_seconds': [{'delivery_id': CASE, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
              'stage_attempt_elapsed_seconds': [{'attempt_id': r['attempt_id'], 'seconds': seconds(r['started_at'], r['finished_at'])} for r in attempts],
              'platform_wait_seconds': platform_wait,
              'total_tokens': sum(m['input_tokens'] + m['output_tokens'] for m in models),
              'token_usage_complete': True},
          'limitations': [
              '运行器 messages[0].responded_at=null；不以 turn_ended_at 或 finalization 时间倒填回复，消息响应耗时为 null。',
              '本地进程、需求分析和实现没有独立精确业务起止；工具调用时间保留在提交/观测与证据中，不将工具整体范围、pytest 自报时长或外层节点起止冒充业务时点。本轮业务开始边界未知，delivery.started_at 与 elapsed 为 null。',
              '等待无独立 sleep 起止测量，started_at/finished_at=null。已完成 sleep 请求时长仅作可证实下界，调用首尾差仅作上界；不使用查询间隔、预计时间或完整平台耗时估算 sleep。',
              '实施阶段 pytest 管道打印 EXIT=0 为 tail 状态，不等同 pytest 退出码；阶段判定依据完整测试结果。最终 CI 命令明确记录原进程退出码。',
              '首次本地功能回归和初次覆盖率日志被后续重跑覆盖，失败/早期结果从原始会话抽取，不以最终成功文件覆盖历史失败。',
              '同一修复 session 的 response_id 重置；使用 turn_id/response_id 组合作为 call_id 区分两个真实调用。499 逐调用记录与 34 轮累计输入/输出一致，未重复加入 event_msg token_count、轮累计或 Ariadne 中的同一调用引用。',
              '独立探针、指纹核对和基线比较均为 collector 来源，只验证交付/关联，不新增或补记运行时 CI、平台终态或成本。辅助本地诊断、覆盖率、编译与回归按真实动作另记，不替代要求的 CI 平台阶段。'
          ]}

output = pathlib.Path(INPUT['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(output), 'stage_attempts': len(attempts),
                  'platform_tasks': sum(r['task_id'] is not None for r in attempts),
                  'waits': {r['stage']: len(r['waits']) for r in wait_traces},
                  'model_usage_records': len(models)}, ensure_ascii=False))
