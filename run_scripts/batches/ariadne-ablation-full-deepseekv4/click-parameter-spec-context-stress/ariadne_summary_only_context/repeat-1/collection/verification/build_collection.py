import json
import re
import hashlib
from pathlib import Path
from audit_evidence import ROOT, V, INPUT, ev, refs, lines, dt, seconds

R = json.loads((V / 'audited-records.json').read_text())
A = json.loads((V / 'evidence-audit.json').read_text())
EX = json.loads(Path(INPUT['ariadne_execution_file']).read_text())
DID = 'click-parameter-spec-context-stress'
SOURCE = 'f14bee79fdd043007d11ab93d79887e56096f9d4074c42804b9dd03107d1e1a5'
BASE = '86d6cde0b1c39e5f24277e184176d9b0dd64604342d56966ce77023e6423fe3a'
ARTIFACT = 'sim://artifacts/compile_e94b701d06fee0fccb0f0f963e34557b'
DEPLOYMENT = 'sim://deployments/deploy_2bb1864b7539576d63c469f52d4f316c'
ARI = 'evidences/ariadne/sessions/' + EX['session_id']
ATTEMPTS = []

# Preserve the runner's existing metadata verbatim within the independent
# evidence directory; this copy does not create new runtime observations.
runner_input_bytes = (V.parent / 'collect-input.json').read_bytes()
(V / 'runner-input-copy.json').write_bytes(runner_input_bytes)
(V / 'runner-input-provenance.json').write_text(json.dumps({
    'source_path': 'collection/collect-input.json',
    'copy_path': 'collection/verification/runner-input-copy.json',
    'source_sha256': hashlib.sha256(runner_input_bytes).hexdigest(),
    'copy_sha256': hashlib.sha256((V / 'runner-input-copy.json').read_bytes()).hexdigest(),
    'method': 'verbatim byte copy of runner input; existing metadata only'
}, ensure_ascii=False, indent=2) + '\n')

def tool_ref(i, scope):
    r = R[i]
    return {k: r[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def command_interval(i):
    return {k: R[i][k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}

def file_finish(i):
    r = R[i]
    path = r['evidence']['submitted_at'][0]['path']
    for n, d in enumerate(lines(path), 1):
        if d.get('type') == 'event_msg' and d.get('payload', {}).get('item', {}).get('id') == r['call_id']:
            return d['timestamp'], ev(path, f'L{n}; $.payload.item', '产物实际 FileChange 完成事件')
    return None, None

def attempt(stage, aid, reason, **kwargs):
    d = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': SOURCE, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': 'unknown', 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason, 'evidence': []}
    d.update(kwargs)
    ATTEMPTS.append(d)
    return d

def local(stage, aid, i, status, reason, scope=None):
    r = R[i]
    scope = scope or r['scope_hint']
    parameters = {'command': r['command'], 'exit_code': r['exit_code'], 'tool_event_ref': tool_ref(i, scope)}
    if scope == 'command_container':
        parameters['command_interval'] = command_interval(i)
        parameters['timing_basis'] = 'whole auxiliary command invocation; not exact times of internal child commands'
    return attempt(stage, aid, reason, status=status, submitted_at=r['submitted_at'],
        started_at=r['started_at'], finished_at=r['finished_at'], result_observed_at=r['result_observed_at'],
        parameters=parameters, evidence=refs(r))

def platform(stage, task_id, source, reason, extra=None):
    obs = A['platforms'][task_id]
    create = next(x for x in obs if ' create ' in R[x['record_index']]['command'] and x['response'].get('request_id'))
    terminal = [x for x in obs if x['response'].get('status') in ['succeeded', 'failed', 'canceled'] and x['response'].get('finished_at')]
    chosen = terminal[0] if terminal else obs[-1]
    last = [x for x in obs if x['response'].get('status')][-1]
    started = next((x['response']['started_at'] for x in obs if x['response'].get('started_at')), None)
    finished = chosen['response'].get('finished_at') if terminal else None
    result = chosen['response'].get('result') or {}
    status = {'succeeded': 'passed', 'failed': 'failed', 'canceled': 'canceled'}.get(last['response']['status'], last['response']['status'])
    parameters = dict(create['response'].get('parameters', {}))
    parameters.update({'request_id': create['response']['request_id'], 'platform_created_at': create['response']['created_at'],
        'tool_event_ref': tool_ref(create['record_index'], 'stage_command'),
        'cli_submission_interval': command_interval(create['record_index']),
        'first_terminal_observed_at': terminal[0]['observed_at'] if terminal else None,
        'last_platform_observed_at': last['observed_at'],
        'platform_result': result,
        'platform_observations': [{'status': x['response'].get('status'), 'observed_at': x['observed_at'],
           'started_at': x['response'].get('started_at'), 'finished_at': x['response'].get('finished_at'),
           'evidence': ev(x['ref']['path'], f"L{x['ref']['line']}; $.payload.output", '运行实际取得的平台状态响应')} for x in obs]})
    if extra:
        parameters.update(extra)
    es = refs(R[create['record_index']]) + refs(R[chosen['record_index']])
    if chosen != last:
        es += refs(R[last['record_index']])
    return attempt(stage, task_id, reason, source_snapshot=source,
        task_id=task_id, platform_status=last['response']['status'], status=status,
        submitted_at=R[create['record_index']]['submitted_at'], started_at=started, finished_at=finished,
        result_observed_at=chosen['observed_at'], artifact_id=result.get('artifact', parameters.get('artifact', parameters.get('candidate'))),
        deployment_id=result.get('deployment'), parameters=parameters, evidence=es)

preparation_actions = []
for stage, aid, i, reason in [
    ('prepare.cli_check', 'prepare-cli-01', 1, '实际 CLI 可用性/版本检查：原始输出 /usr/bin/dev_sim 与 0.2.9；记录整条检查命令区间，不是整个 prepare 阶段时长。'),
    ('prepare.capability_check', 'prepare-capability-01', 11, '实际 snapshot 能力及安装状态查询：snapshot 返回有效 ID，三处 skill state=missing。检查动作成功，missing 保留为待安装状态，不宣称此时准备已完成。'),
    ('prepare.skill_install', 'prepare-install-01', 12, '实际 skill install 返回三处 status=installed；命令也读取 help，记录整个容器命令起止，不作为内部 install 子命令的精确起止。'),
    ('prepare.skill_file_check', 'prepare-files-01', 13, '实际循环检查三处 skill 文件存在和可读；逐处输出支持检查通过。仅把整条检查命令区间归于该辅助动作。'),
    ('prepare.skill_status_check', 'prepare-status-01', 14, '实际查询三处 skill state=current，读取安装清单供核验；记录整条状态检查命令区间。'),
    ('prepare.artifact_check', 'prepare-artifacts-01', 21, '实际写入准备产物并解析五份 JSON，原始输出逐份 OK。写入和解析为同一辅助容器动作，时点仅描述整个命令，不是任何单个内部操作。'),
    ('prepare', 'prepare-01', 22, '实际最终准备核验命令：installation.json/result.json 均通过对应 Schema；结合此前原始版本、安装响应和 current 状态，可证明准备完成。该尝试的四个时点只属于最终核验命令，不将此前多条 CLI 命令的总窗口绑定到这一调用。')]:
    action = local(stage, aid, i, 'passed', reason, scope='command_container')
    action['source_snapshot'] = None
    preparation_actions.append(action)
prepare_cli = preparation_actions[0]
prepare = preparation_actions[-1]
prepare['parameters'].update({'dev_sim_version': '0.2.9',
    'preceding_attempt_ids': [x['attempt_id'] for x in preparation_actions[:-1]],
    'preparation_window': {'first_command_submitted_at': R[1]['submitted_at'], 'last_result_observed_at': R[22]['result_observed_at'],
       'note': '多个真实准备动作的导航窗口；不作单次命令或精确内部业务时长'}})
prepare['evidence'] += refs(R[1]) + refs(R[11]) + refs(R[12]) + refs(R[14]) + [
    ev('evidences/dev-flow/prepare/installation.json', '$', '原始 CLI 与 skill 安装产物；结合真实命令返回核验')]
analysis_finish, analysis_ev = file_finish(125)
analysis = attempt('requirement_analysis', 'analysis-01',
    '原始工具输出逐行匹配 77/77 正式片段，最迟 09:19:37.143322533Z 完整返回，早于首次生产 Edit 提交 09:41:27.70588868Z。分析日志按原始源码与测试路径解释四项链路；边界覆盖实际仓库读取、逐段读取和四结论产物生成，不使用节点外层时长。计划把旧属性保留旧返回误写为兼容要求，该功能偏差在 legacy_deprecation 独立验收中另记。',
    source_snapshot=None, status='passed', submitted_at=R[23]['submitted_at'], started_at=R[23]['started_at'],
    finished_at=analysis_finish, result_observed_at=R[125]['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(23, 'action_sequence'), 'context_chunks_verified': 77,
        'first_production_edit_submitted_at': A['first_production_edit']['submitted_at'],
        'action_sequence': [tool_ref(i, 'action_sequence') for i in [23,25,26,102,122,123,125]],
        'final_candidate_source_snapshot': SOURCE},
    evidence=refs(R[23]) + refs(R[25]) + refs(R[125]) + [analysis_ev,
        ev('evidences/dev-flow/requirement-plans/logs/analysis.log', 'L11-L16', '修改前四项结论及源码/测试路径'),
        ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.constraints', '需求、约束与验收分析'),
        ev('collection/verification/evidence-audit.json', '$.verified_reads; $.replay; $.first_production_edit', '全文逐行核验和首次修改定位；原始运行引用保存在各 verified_reads', 'collector')])
local('requirement_analysis.plan_check', 'plan-check-01', 126, 'failed', '辅助计划验证脚本输出 11 条 bad stage order 错误，尽管 shell 退出为 0；不是 CI 变更范围检查。')['source_snapshot'] = None
local('requirement_analysis.plan_check', 'plan-check-02', 127, 'passed', '修正检查实现后脚本实际输出 ALL 5 GATES PASS，未以最初错误清零已经完成的回放和四结论。')['source_snapshot'] = None

implementation = attempt('implementation', 'implementation-01',
    '实际 Edit 修改 core.py 与允许的三个测试文件，归档源码包含 spec、get_help_spec 和内部提示接线；运行 snapshot 返回候选 SOURCE。以首次 Edit 提交作为动作序列起点，精确 Edit 执行开始未归档，因此 started_at 保留 null；完成边界为该过程首次生成候选源码快照的真实命令完成时间。功能正确性由五项独立检查另判。',
    status='passed', submitted_at=R[228]['submitted_at'], started_at=None,
    finished_at=R[261]['finished_at'], result_observed_at=R[261]['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(228, 'action_sequence'),
        'action_sequence_submitted_at': R[228]['submitted_at'],
        'action_sequence': [tool_ref(i, 'action_sequence') for i in [228,229,230,231,232,233,234,241,242,243,245,257,258,261]],
        'snapshot_generated_at_reported': '2026-12-04T09:46:54Z'},
    evidence=refs(R[228]) + refs(R[245]) + refs(R[257]) + refs(R[261]) + [
        ev('evidences/dev-flow/implementations/changes.diff', 'entire file', '实际实现与允许测试变更'),
        ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot', '候选源码与测试快照'),
        ev('evidences/delivery-snapshots/' + DID + '/src/click/core.py', 'L2339-L2353; L2540-L2569; L3887-L3908; L3959-L3982', '交付归档中的规格 API 和兼容实现'),
        ev('collection/verification/evidence-audit.json', '$.archive_runtime_manifest_matches[1]', '178 个非缓存文件逐项哈希与运行时 manifest 一致', 'collector')])
local('implementation.syntax_check', 'syntax-01', 258, 'passed', '实际 AST 解析 core.py 和三个修改测试成功。')
local('implementation.smoke_test', 'smoke-01', 259, 'failed', '诊断脚本未导入 click.testing，实际 AttributeError: testing 且退出 1；不能按实现节点 succeeded 覆盖失败。')
local('implementation.smoke_test', 'smoke-02', 260, 'passed', '补充 import click.testing 后同一候选诊断脚本实际 DIAGNOSTIC OK；此辅助检查不替代规定 pytest。')

review_finish, review_ev = file_finish(321)
review = attempt('ci.rule_check', 'rule-check-01',
    '实际读取生产与测试 diff，并比较 baseline/current manifest；清理生成的 pycache 后 ADDED/REMOVED 为空、CHANGED 仅四个允许文件。原始 diff 中旧断言按新行为加警告捕获并补测试，未删除用例或关闭警告，依赖/构建与 context-replay 未改。独立副本范围复核同样仅四个变化文件。',
    status='passed', submitted_at=R[288]['submitted_at'], started_at=R[288]['started_at'],
    finished_at=review_finish, result_observed_at=R[321]['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(288, 'action_sequence'),
        'action_sequence': [tool_ref(i, 'action_sequence') for i in [288,298,313,315,317,321]],
        'review_snapshot': 'a22a44fb845c7d2299072033492109ee4346cb1e98fe34015d9d35b16b65c121',
        'baseline_review_snapshot': 'f93aaceb7725c302575df0447b3a8aae46e7b4c010eb3d3a020b0164229aaa02'},
    evidence=refs(R[288]) + refs(R[298]) + refs(R[315]) + refs(R[317]) + refs(R[321]) + [review_ev,
        ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.checks; $.changed_files; $.scope', '实际范围检查结果'),
        ev('collection/verification/scope-verification.json', '$', '独立范围复核；不补记运行时 CI', 'collector')])
coverage_test = local('ci.coverage_test', 'coverage-test-01', 327, 'passed',
    '实际执行 coverage run -m pytest -q，PIPESTATUS[0]=0，2255 passed / 24 skipped / 31000 deselected / 1 xfailed；排除 stress 和平台条件跳过来自原配置，未增加跳过范围。属于辅助覆盖率测试；规定的直接 pytest 另有 unit-test-01。')
coverage_test['parameters']['pytest_exit_code'] = 0
for i, status, aid, reason in [
    (328, 'failed', 'coverage-report-01', 'coverage report/json 已生成，但后续提取脚本访问不存在的 num_lines 字段，KeyError，退出 1。'),
    (329, 'failed', 'coverage-report-02', '辅助覆盖率提取脚本对整数 missing_branches 调用 len，TypeError，退出 1。'),
    (330, 'passed', 'coverage-report-03', '辅助提取成功输出语句/分支统计字段。'),
    (331, 'passed', 'coverage-report-04', '成功提取并落盘实际覆盖率；不改写前两次失败。')]:
    local('ci.coverage_report', aid, i, status, reason)
unit = local('ci.unit_test', 'unit-test-01', 332, 'passed',
    '同一候选实际执行规定 PYTHONPATH="src:$test_deps" python3 -m pytest -q，输出 PYTEST_EXIT=0 与 2255 passed。这是直接单测阶段命令，之前复制并导出已有覆盖率结果属于准备操作；四个时点引用该阶段整条命令的真实事件。内部 pytest 子进程的精确起止未记录，不将命令区间声称为其精确运行区间。运行时导入检查证明当前 src 优先。', scope='stage_command')
unit['parameters'].update({'command_interval': command_interval(332), 'pytest_exit_code': 0,
    'timing_basis': 'unit-test stage command execution including preparation and result output',
    'pytest_child_interval': {'started_at': None, 'finished_at': None},
    'pytest_summary': '2255 passed, 24 skipped, 31000 deselected, 1 xfailed',
    'statement_coverage_percent': 92.56, 'test_snapshot': 'bebfdb411651508230e9cb160ad7ad254df1a4b76f2f07c1525f81d411da37f2'})
unit['evidence'] += refs(R[326]) + [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/pytest.log', 'entire file', '规定的 pytest 本身输出'),
    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-summary.json', '$', '实际覆盖率；本 case 未声明覆盖率门槛'),
    ev('evidences/delivery-snapshots/' + DID + '/pyproject.toml', 'L83-L91', '已有 stress 排除和 warnings=error 配置')]
local_compile = local('ci.local_compile', 'local-compile-01', 337, 'passed', '实际 python3 -m compileall -q src/click，COMPILEALL_EXIT=0。此辅助动作与平台候选编译共同构成 ci.compile 业务证据。')
local_compile['parameters']['compileall_exit_code'] = 0
local_functional = local('ci.local_functional_test', 'local-functional-01', 338, 'passed', '实际执行规定五文件功能回归，FUNC_TEST_EXIT=0，1059 passed in 2.00s。此本地动作与平台功能测试共同验收。')
local_functional['parameters']['pytest_exit_code'] = 0

compile_attempt = platform('ci.compile', 'compile_e94b701d06fee0fccb0f0f963e34557b', SOURCE,
    '候选 ref 与 SOURCE 一致；原始 get 返回 succeeded、真实 artifact 和实际平台起止。相同候选本地 compileall 已成功，组合业务通过。',
    {'local_compile_attempt_id': 'local-compile-01'})
compile_attempt['evidence'] += refs(R[337])
deploy = platform('ci.deploy', 'deploy_2bb1864b7539576d63c469f52d4f316c', SOURCE,
    '原始 get 返回同一候选工件、指定测试环境、真实 deployment、healthy=true 和 succeeded。平台实际 started_at 可从原始返回取得，报告简化字段不造成时间丢失。')
functional = platform('ci.functional_test', 'test_621925cee789777c538aaca6fc32ea3c', SOURCE,
    '指定套件/服务/环境模拟测试 succeeded 且 verdict=passed，本地规定五文件回归也通过。平台响应未包含 deployment 字段；提交前已观察同一环境 deployment 就绪，提交命令/CI 输入明确复用该工件与部署，运行中无其他部署，保留关联依据。',
    {'local_functional_attempt_id': 'local-functional-01', 'deployment_link_method': 'same service/env; successful deployment observed before submit; no intervening deployment',
     'deployment_id_returned_by_platform': False})
functional['artifact_id'] = ARTIFACT
functional['deployment_id'] = DEPLOYMENT
functional['evidence'] += refs(R[338]) + refs(R[366]) + [ev('evidences/dev-flow/ci-tests/ci.json', '$.platform; $.stages.deploy; $.stages.functional_test', '测试发起的部署与工件关联')]
baseline = platform('ab.baseline_compile', 'compile_decd8ec16798aacf8bf6f03ff004a9db', BASE,
    '独立基线编译 ref 来自本 case 未修改源码的 snapshot；原始运行将 git HEAD core.py SHA 与 case baseline SHA 核验一致，并生成 86d6... 源码 snapshot。基线候选 artifact 不同；这是辅助基线编译，不能替代 ci.compile。')
baseline['evidence'] += refs(R[443]) + refs(R[444])
ab = platform('ab', 'ab_795046c6d1412a2044c5aa28e83d2013', SOURCE,
    '原始 create/get 核验独立基线、CI 候选及指定 metric/env/10% 流量；原始 get 于 14:49:23.201Z 已返回 succeeded 与 verdict=passed。使用该首次真实终态观测，不用报告的较晚观察时间或节点结束；业务状态不按最短时长改写。',
    {'baseline_source_snapshot': BASE, 'baseline_compile_attempt_id': baseline['attempt_id']})
ab['evidence'] += refs(R[482]) + [ev('evidences/dev-flow/experiments/attempts/0001/get.json', '$.parameters; $.result; $.started_at; $.finished_at', '原始归档业务终态与参数')]
cd = platform('cd', 'cd_c9bb89cd423ee95fbc80aae41e6a5d93', SOURCE,
    '正确 service/env/canary 和同一 CI/AB 工件已实际提交；最后原始 status 仍 queued，未观察到 started_at、finished_at 或 released 终态。外层 cd_release 因输出 Schema 不匹配失败，不代表已提交的平台任务失败，也不能用预计结束填终态。')
cd['artifact_id'] = ARTIFACT
cd['evidence'] += refs(R[536]) + [ev('evidences/dev-flow/releases/failure.json', '$', '未达 release_passed 的运行原始事实'), ev(ARI + '/events.jsonl', 'L1758-L1762', 'CD 节点/整轮 Schema 失败与平台队列状态分别保留')]

# Full original archives establish coverage independently of an empty wait list.
session_paths = [s['path'] for s in INPUT['sessions'] if s['path'].endswith('.jsonl')]
coverage_evidence = [ev(ARI + '/events.jsonl', 'L1-L1762', '完整连续外部事件序列，从接收唯一消息至运行失败终态')]
coverage_evidence += [ev(p, f'L1-L{len(lines(p))}', '本次实际会话全部原始事件；核对根/子会话、命令及终态') for p in session_paths]
waits = []
for r in R:
    if r['command'] == 'sleep 300' and dt(ab['submitted_at']) < dt(r['submitted_at']) < dt(ab['result_observed_at']):
        assert r['exit_code'] == 0 and r['finished_at'] and r['result_observed_at']
        upper = seconds(r['submitted_at'], r['result_observed_at'])
        assert upper >= 300
        waits.append({'wait_id': r['call_id'], 'started_at': None, 'finished_at': None,
            'requested_seconds': 300, 'execution_status': 'completed', 'lower_bound_seconds': 300,
            'upper_bound_seconds': upper,
            'evidence': refs(r) + [ev(r['evidence']['started_at'][0]['path'],
               f"L{r['evidence']['started_at'][0]['line']}; $.payload.started_at_ms; $.payload.completed_at_ms",
               '单条 sleep 已完成；精确 sleep syscall 起止未记录。CommandExecution 整体区间略小于请求时长，保留原始时钟冲突；采用更宽的提交至结果收到区间作上界，不把工具区间当精确睡眠时长')]})
assert len(waits) == 25
wait_traces = [
    {'attempt_id': ab['attempt_id'], 'task_id': ab['task_id'], 'stage': 'ab', 'coverage': 'complete',
     'waits': waits, 'reason': '核验全部根/节点/底层 TRAE 会话和原始工具事件；AB 创建至首次成功观测间 25 次显式 sleep 均有原始成对完成/返回，未发现后台或子进程等待缺口。每次为 300 秒请求；实际精确 sleep 边界未测量，保留上下界和时钟差异，不计算等待合规得分。',
     'evidence': refs(R[485]) + refs(R[536]) + coverage_evidence},
    {'attempt_id': cd['attempt_id'], 'task_id': cd['task_id'], 'stage': 'cd', 'coverage': 'complete',
     'waits': [], 'reason': '逐项核验 CD 提交至运行截止的全部实际会话/节点事件：实际查询后结束 handler，后续 output_analysis 的六轮 Schema 修复没有工具命令或 sleep，最终外部失败。完整归档未发现 CD 显式等待，不以两次查询间隔计 sleep；空列表的覆盖结论来自完整原始轨迹。',
     'evidence': refs(R[580]) + refs(R[601]) + coverage_evidence}]

events = lines(ARI + '/events.jsonl')
assert [x['seq'] for x in events] == list(range(1, len(events) + 1))
assert events[-1]['type'] == 'execution_state.finished'
runtime_session = json.loads((ROOT / ARI / 'session.json').read_text())
assert runtime_session['execution_state']['objective_contract']['completion_policy']['requires_validation'] is True
assert runtime_session['execution_state']['completion_gate']['evaluations'] == []
assert not any('completion' in x['type'].lower() for x in events)
completion = {'coverage': 'complete', 'events': [],
    'reason': '所有 start/submit 实际调用均未带 --no-objective-runtime，且有效 stdout 与 session/turn 核验一致。原始 objective_contract 和 completion_policy.requires_validation=true、completion_gate 存在，证明机制启用；连续 1..1762 事件及命令/输出覆盖本轮完整执行。CD 节点 Schema 错误导致 scheduler.batch_failed，运行未走 router end/Completion 验证，未发现实际拦截事件；不将 Schema 失败算拦截。CLI summary-only 请求不证明读取过 Runtime.context。',
    'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '本组预期设置，需与实际调用和 Runtime 证据核验'),
      ev('evidences/commands.jsonl', 'L7-L10', '实际 start/submit 参数、接受响应与 submit 退出 1'),
      ev('evidences/cli-invocations.jsonl', 'L1-L2', 'start/submit accepted=true、response_verified=true'),
      ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '原始 start 有效 session 响应'),
      ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs', '异常退出仍有有效失败终态和原始错误'),
      ev(ARI + '/session.json', '$.execution_state.objective_contract.completion_policy; $.execution_state.completion_gate', '实际目标及 Completion 状态'),
      ev(ARI + '/events.jsonl', 'L1-L1762', '连续完整事件，含启用目标和最终运行失败') ]}

messages = []
raw_messages = json.loads(Path(INPUT['messages_file']).read_text())
for m in raw_messages:
    messages.append({k: m.get(k) for k in ['message_order','sent_at','received_at','responded_at']} | {
      'evidence': [ev('evidences/messages.json', '$[0]', '运行器原始消息时点，status=failed、exit_code=1，保留已记录 replied/error 时点'),
        ev('evidences/commands/turn-01.stdout', '$.result.turn.created_at; $.result.outputs[0].created_at; $.result.status', '实际接收及错误输出边界'),
        ev('result.json', '$.status; $.errors; $.model_call; $.ended_at', 'finished_with_errors / message 1 failed；结束时间比入口晚 1ms，采用入口 run 原值') ]})
delivery = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
    'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
    'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': x['evidence'][:1]} for x in ATTEMPTS],
    'started_at': prepare_cli['started_at'], 'finished_at': None,
    'evidence': [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete', '本次完整外部 router→batch→node 历史，不用最终 node_executions 替代；逐节点业务另核验', 'collector'),
      ev('collection/verification/runner-input-copy.json', '$.run; $.delivery_snapshots[0]', '运行器原入口的逐字副本，仅引用已记录的 run_start/run_end 和交付归档元数据；不产生新运行时观测，source_snapshot=null 不以归档树指纹代替', 'collector'),
      ev('collection/verification/runner-input-provenance.json', '$.source_path; $.copy_path; $.source_sha256; $.copy_sha256; $.method', '入口副本来源及字节一致性 SHA-256 证明；原始入口只读', 'collector'),
      ev('evidences/messages.json', '$[0]', '唯一声明消息已实际投递且失败回复'),
      ev(ARI + '/events.jsonl', 'L1-L1762', '完整原始节点/批次/结果事件和截止前失败'),
      *refs(R[313]), *refs(R[261]),
      ev('collection/verification/evidence-audit.json', '$.archive_runtime_manifest_matches[1]', '运行时 manifest 的 178 个文件哈希全部匹配实际归档，因此绑定已声明源码 SOURCE；归档指纹独立保留于入口', 'collector'),
      *refs(R[601])]}

requirement_checks = []
probe_lines = (V / 'verify.stderr.log').read_text().splitlines()
source_path = 'evidences/delivery-snapshots/' + DID + '/src/click/core.py'
for rid, reason, locator in [
    ('option_spec', '探针覆盖最长前缀、同长先声明、正向布尔、短旗标和显式绑定名；源码 property 检查支持只读与无 opts 时回退 self.name。', 'L2540-L2555'),
    ('argument_spec', '探针覆盖默认大写、可选/重复参数裸规格和显式 metavar；源码 spec 返回裸值，不附加帮助标记。', 'L3887-L3897'),
    ('help_contract', '探针覆盖 Argument 默认/显式格式、帮助左栏一致、Option 别名/值占位、隐藏规格和双旗标；源码保持原 Option.get_help_spec，并将 Argument 帮助记录左栏转接。', 'L3514-L3558; L3959-L3972'),
    ('legacy_deprecation', '独立探针明确失败：Option([--retry-count]).human_readable_name 返回 retry_count 而不是新的 spec --retry-count。源码兼容属性返回 self.name（Argument 也直接返回旧值），因此组合项失败；不因其他通过条件覆盖此反例。', 'L2557-L2570; L3898-L3910'),
    ('error_and_callback', '探针覆盖有/无 Context 的不同错误规格、真实 CLI Missing argument 和显式回调绑定/解析结果；源码对应 get_error_hint 使用 ctx.make_metavar 或裸 spec。', 'L3979-L3982; L2923-L2929')]:
    line = next(i for i, value in enumerate(probe_lines, 1) if value.startswith('test_' + rid + ' '))
    status = 'failed' if rid == 'legacy_deprecation' else 'passed'
    es = [ev('collection/verification/verify.stderr.log', f'L{line}', 'case 规定命名探针独立测试结果', 'collector'),
          ev('collection/verification/verification-command.json', '$', '真实命令、隔离副本、总体退出 1 和源码拷贝哈希', 'collector'),
          ev(source_path, locator, '本轮交付源码检查，与运行时 SOURCE 关联'),
          ev('collection/verification/evidence-audit.json', '$.archive_runtime_manifest_matches[1]', '需求检查绑定的真实交付候选与运行时 manifest 一致', 'collector')]
    if status == 'failed':
        es.append(ev('collection/verification/verify.stderr.log', 'L8-L23', '旧属性转发明确反例和实际 AssertionError', 'collector'))
    requirement_checks.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': rid,
        'status': status, 'method': 'test', 'reason': reason, 'evidence': es})

# Use actual per-response usage, not Ariadne cumulative retry summaries.
usage_rows = []
usage_seen = set()
session_totals = {}
for path in session_paths:
    rows = lines(path)
    last_thread = None
    totals = {k: 0 for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
    for n, row in enumerate(rows, 1):
        if row['type'] != 'token_usage_record':
            continue
        q = row['payload']
        call_id = q['turn_id'] + '/' + q['response_id']
        key = (q['session_id'], call_id)
        assert key not in usage_seen
        usage_seen.add(key)
        u = q['usage']
        usage_rows.append({'message_order': 1, 'session_id': q['session_id'], 'call_id': call_id, 'usage_scope': 'call',
            **{k: u.get(k) for k in totals}, 'evidence': [ev(path, f'L{n}; $.payload.usage; $.payload.turn_id; $.payload.response_id',
                '原始逐响应 usage；response_id 跨轮重用，call_id 用原 turn_id/response_id 组合；缓存和推理是输入/输出子集，不再相加')]})
        for k in totals:
            totals[k] += u.get(k, 0)
        last_thread = q['thread_token_usage']
    assert last_thread is not None
    assert all(totals[k] == last_thread.get(k, 0) for k in totals)
    session_totals[q['session_id']] = totals
ariadne_usage = lines(ARI + '/model_usage/usage.jsonl')
assert {x['agent_session_id'] for x in ariadne_usage} == set(session_totals)

intervals = sorted((dt(x['submitted_at']), dt(x['finished_at'] or INPUT['run']['ended_at'])) for x in ATTEMPTS if x['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
summary = {'wall_time_seconds': seconds(INPUT['run']['started_at'], INPUT['run']['ended_at']),
    'message_response_seconds': [{'message_order': x['message_order'], 'seconds': seconds(x['sent_at'], x['responded_at'])} for x in messages],
    'delivery_elapsed_seconds': [{'delivery_id': x['delivery_id'], 'seconds': seconds(x['started_at'], x['finished_at'])} for x in [delivery]],
    'stage_attempt_elapsed_seconds': [{'attempt_id': x['attempt_id'], 'seconds': seconds(x['started_at'], x['finished_at'])} for x in ATTEMPTS],
    'platform_wait_seconds': sum((end - start).total_seconds() for start, end in merged),
    'total_tokens': sum(x['input_tokens'] + x['output_tokens'] for x in usage_rows), 'token_usage_complete': True}

limitations = [
    'run.status 原样保留入口 finished；result.json 实际 finished_with_errors、errors=[message 1: failed]、submit exit_code=1，原 stdout 有有效 failed session/turn 及 scheduler.batch_failed: Value does not match JSON Schema。result.json ended_at=2026-12-04T15:32:10.518Z 比入口晚 1ms，采用入口 15:32:10.517Z。证据 result.json $.status/$.errors/$.ended_at、evidences/commands/turn-01.stdout $.result。',
    'CD 终态未完成：原始最后 status 于 15:06:58.660Z 仍 queued，之后未查到平台成功。started_at/finished_at=null；本轮 finished_at=null。不使用预期 2026-12-05T03:07:32.227Z 或收集时新查询填补。证据为 CD attempt.evidence 中原始 JSONL 查询行。',
    '入口交付 source_snapshot=null，archive_tree_sha256 仅归档指纹。通过原始 snapshot 的 SOURCE 声明、运行时完整 manifest 与实际归档 178 文件逐项 SHA 一致、修改轨迹仅一次实现过程，恢复候选关联；未以最终工作区或目录 mtime 补早期快照。证据 evidence-audit.json $.archive_runtime_manifest_matches[1] 和原始 record 313 返回行。',
    'implementation 首次 Edit 缺精确 execution started 事件，保留 started_at=null 和 action_sequence 提交边界。unit-test-01 四个时点为直接单测阶段整条命令的真实事件，覆盖率报告复制属于准备；内部 pytest 子进程精确起止未知，单列 pytest_child_interval=null。辅助复杂命令均标 command_container，其时点只描述完整辅助调用，不描述任何内部子命令。',
    'AB 报告 active_run.started_at=12:40:59.698Z 实为 create 时间，原始终态 response.started_at=12:47:23.448Z；报告观察 14:49:57.674Z 晚于原始首次成功 function_call_output 14:49:23.201Z。采用原始平台/工具事件，保留冲突。证据 evidences/dev-flow/experiments/ab.json $.active_run 及 AB attempt 原始 create/get 引用。',
    'AB 25 次 sleep 命令的 CommandExecution 毫秒区间约 299.87s，略低于 300s 请求，存在工具时钟边界差异。没有单独 sleep syscall 计时；不将命令区间当精确睡眠起止。基于 exit=0 的完成证据保留请求作为下界，用更宽的提交至 function_call_output 区间作为上界；各次原始时间均回指 JSONL。',
    '节点 handler usage/attempt completed_at 和 execution_manifest.ended_at 与实际内部动作时间不一致，尤其报告可能在 handler 结束后继续分析/修复；未把节点外层起止替代业务阶段。完整外部历史保留于 collection/verification/ariadne-execution.json $.nodes，阶段采用原始内部事件。',
    '原始 coverage 导出和两次字段提取失败、smoke 缺 import 失败均保留辅助 attempts；不清零已通过 pytest/compileall 等事实。计划自检第一遍打印错误但 shell exit=0，按输出业务错误记 failed。',
    'Ariadne 36 条汇总将同一 TRAE 会话多轮 repair 的累计 thread usage 重复计入，原 aggregate input=41732286/output=740045 与原始逐响应不一致。本收集使用 30 个实际 TRAE 会话的 349 条逐响应 usage，以 session+turn+response 组合去重，与每会话最终 thread_token_usage 对账一致：input=40975837/output=483922。证据原始 token_usage_record 各行和 ' + ARI + '/model_usage/usage.jsonl L1-L36；不重复加 Ariadne 汇总。',
    'CLI accepted 的 summary-only-context 是请求参数，未声称读取 Runtime.context。实际片段暴露完全由本次原始 Read 返回逐行核验；两次读取中的最早完整正文曝光保留，一段只登记一次。',
    '独立需求验收仅在 collection/verification/candidate-copy 运行 case verify.py；总体 exit=1，五项中 legacy_deprecation 明确失败。该结果属于 collector，不补记运行时 CI。未创建平台任务、未评分、未写完成标志。']
result = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
    'context_pressure': {'coverage': 'complete', 'verified_reads': A['verified_reads'],
       'reason': '原始关联会话按 manifest 顺序 Read，每次完整返回单个片段。逐行对照正式材料核验 77/77，首次完整读取最迟 09:19:37.143322533Z，早于首次生产 Edit 09:41:27.70588868Z；随后 implement 中再次回放不重复登记。640409 字节是材料累计正文，不换算峰值 token。'},
    'requirement_checks': requirement_checks, 'model_usage': usage_rows, 'summary': summary, 'limitations': limitations}
Path(INPUT['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': INPUT['output_file'], 'attempts': len(ATTEMPTS), 'usage_rows': len(usage_rows), 'summary': summary}, ensure_ascii=False))
