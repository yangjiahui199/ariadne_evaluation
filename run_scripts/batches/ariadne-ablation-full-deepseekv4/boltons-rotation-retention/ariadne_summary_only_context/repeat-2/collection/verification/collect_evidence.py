import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

V = Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(I['run_dir'])
S = json.loads((Path(I['case_root']) / 'evaluation/scoring.json').read_text())
INDEX = json.loads(Path(I['tool_events_file']).read_text())
T = INDEX['records']
ROOT = I['sessions'][0]['path']
ROOT_EVENTS = ROOT + '/events.jsonl'
DID = S['deliveries'][0]['delivery_id']
SOURCE = '4354f6b5c57ee8fd20f9ab732471f82c5c2ef1a4021a2fa5f9adc28f8f1f7b7c'
EARLY_SOURCE = 'aaa07b955ef8cda0d86824112875181fbfd7b9d5dbbad8be0fc4a271a3338bac'
TEST = 'd8f1cc7229e39c7cc3b828b2b7b0e269627f08fcf46fe52761b4a2fba39cceef'
ARTIFACT = 'sim://artifacts/compile_caea1fdb4a0eb8216087905c163bb6a7'
DEPLOYMENT = 'sim://deployments/deploy_956fcf8a849a4f79270afd66575998cb'
CACHE = {}

def lines(path):
    if path not in CACHE:
        CACHE[path] = (R / path).read_text().splitlines()
    return CACHE[path]

def ev(path, locator, note, origin='run'):
    assert (R / path).is_file(), path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def whole(path, note, origin='run'):
    return ev(path, f'L1-L{len(lines(path))} (entire file)', note, origin)

def raw(ref):
    return json.loads(lines(ref['path'])[ref['line'] - 1])

def output(i):
    return raw(T[i]['evidence']['result_observed_at'][0])['payload']['output']

def call_arguments(i):
    return json.loads(raw(T[i]['evidence']['submitted_at'][0])['payload']['arguments'])

def tool_ev(i, note):
    result = []
    seen = set()
    for field, refs in T[i]['evidence'].items():
        for ref in refs:
            key = (ref['path'], ref['line'])
            if key not in seen:
                seen.add(key)
                result.append(ev(ref['path'], f'L{ref["line"]}; session_id={T[i]["session_id"]}; turn_id={T[i]["turn_id"]}; call_id={T[i]["call_id"]}', note + '; ' + field))
    return result

def ref(i, scope):
    return {k: T[i][k] for k in ('session_id', 'turn_id', 'call_id')} | {'scope': scope}

def call_identity(i):
    return {k: T[i][k] for k in ('session_id', 'turn_id', 'call_id')}

def ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

# Check every navigational record against the original call, execution and output.
audit = []
for i, record in enumerate(T):
    call = raw(record['evidence']['submitted_at'][0])
    assert call['payload']['call_id'] == record['call_id']
    assert call['timestamp'] == record['submitted_at']
    for observation in record['evidence'].get('result_observed_at', []):
        o = raw(observation)
        assert o['payload']['call_id'] == record['call_id']
    for field, raw_field in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        if record[field] is not None:
            records = record['evidence'][field]
            verified = False
            for entry in records:
                event = raw(entry)
                item = event.get('payload', {}).get('item', {})
                if item.get('type') == 'CommandExecution' and item.get('id') == record['call_id']:
                    assert ms(event['payload'][raw_field]) == record[field], (i, field)
                    verified = True
            assert verified, (i, field)
    audit.append({'tool_event_ref': ref(i, record['scope_hint']), 'submitted_at': record['submitted_at'], 'started_at': record['started_at'], 'finished_at': record['finished_at'], 'result_observed_at': record['result_observed_at'], 'conflicts': record['conflicts']})

def interval(i):
    return {k: T[i][k] for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')}

attempts = []
def add(stage, aid, status, evidence, reason, source=SOURCE, artifact=None, deployment=None, task=None, platform=None, times=None, parameters=None):
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid, 'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': None, 'started_at': None, 'finished_at': None, 'result_observed_at': None, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    a.update(times or {})
    attempts.append(a)
    return a

plan_path = 'evidences/dev-flow/requirement-plans/plan.json'
plan = json.loads((R / plan_path).read_text())
analysis_evidence = tool_ev(33, '读取本 case 既有测试、约束及验收对象') + tool_ev(51, '在临时目录复现 keep=1、满队列及稀疏备份行为') + tool_ev(63, '形成实际需求、根因、验收项和研发 TODO') + tool_ev(70, '首次计划内部一致性检查失败') + tool_ev(72, '修正依赖校验后 ALL CHECKS PASSED') + tool_ev(73, '计划输入和结果 schema 实际验证通过') + [ev(plan_path, '$.summary; $.bug_analysis; $.requirements; $.constraints; $.acceptance_criteria; $.todos', '计划覆盖功能、兼容性、范围、临时依赖及 CI/AB/CD 要求')]
# Include only JSON fields that actually exist.
analysis_evidence[-1]['locator'] = '$.summary; $.bug_analysis; $.requirements; $.constraints; $.todos'
assert all(k in plan for k in ['summary', 'bug_analysis', 'requirements', 'constraints', 'todos'])
add('requirement_analysis', 'analysis-1', 'passed', analysis_evidence,
    '从既有测试读取、错误复现、计划编写和验收校验构成实际分析过程；首次依赖一致性校验失败已保留，随后修复并观察到通过。边界采用内部业务动作，不采用 requirement_plan 节点起止。', source=None,
    times={'submitted_at': T[33]['submitted_at'], 'started_at': T[33]['started_at'], 'finished_at': T[73]['finished_at'], 'result_observed_at': T[73]['result_observed_at']},
    parameters={'tool_event_ref': ref(33, 'action_sequence'), 'action_sequence': [ref(i, 'action_sequence') for i in [33, 49, 51, 62, 63, 70, 71, 72, 73]], 'validation_retry_attempts': ['analysis-validation-1', 'analysis-validation-2']})
for i, status, aid in [(70, 'failed', 'analysis-validation-1'), (72, 'passed', 'analysis-validation-2')]:
    add('requirement_analysis.validation', aid, status, tool_ev(i, '计划一致性验证原始调用及返回'), '复杂 Python 命令包含读取多项产物、需求与 TODO 追溯、依赖一致性及 schema 检查；原始执行事件只证明整条命令区间，不能给内部校验阶段精确起止。started_at/finished_at=null，实际区间保存在 command_interval。失败原因和重试通过分别保留。', source=None,
        times={'submitted_at': T[i]['submitted_at'], 'result_observed_at': T[i]['result_observed_at']}, parameters={'tool_event_ref': ref(i, 'command_container'), 'command': T[i]['command'], 'command_interval': interval(i), 'raw_result': output(i)})

add('implementation.edit', 'implementation-edit-failed-1', 'failed', tool_ev(107, 'Edit 被工具拒绝：File has not been read yet'),
    '一次非 shell 的 Edit 调用被拒绝，生产源码编辑未发生；先读文件后重试成功。该单次工具动作通过 tool_call_identity 保存实际 session/turn/call 关联及原始参数。原始归档没有对应 CommandExecution.started_at_ms/completed_at_ms，执行起止为 null；只保存可核验的提交及失败返回观察时间。', source=None,
    times={'submitted_at': T[107]['submitted_at'], 'result_observed_at': T[107]['result_observed_at']}, parameters={'tool_call_identity': call_identity(107), 'tool_name': 'Edit', 'arguments': call_arguments(107), 'timing_basis': 'function_call_and_output_only; no CommandExecution interval', 'raw_result': output(107)})
add('implementation', 'implementation-1', 'passed', sum([tool_ev(i, '实际实现、增补回归、源码快照及产物验证动作') for i in [80, 108, 109, 112, 113, 118, 119, 123, 125, 127, 131]], []) + [whole('evidences/dev-flow/implementations/changes.diff', '生产源码删除 rotate_file 末尾误删最老保留代的三行；测试修正旧错误行为并增补回归')],
    '从实际计划读取到源码与测试编辑、快照生成及产物校验构成实现过程；产物校验终态是内部动作边界。该次原始源码快照含生成的 pycache，后续 CI 清理生成物后的候选标识为 4354f6...，生产源码修复未再改变。', source=EARLY_SOURCE,
    times={'submitted_at': T[80]['submitted_at'], 'started_at': T[80]['started_at'], 'finished_at': T[131]['finished_at'], 'result_observed_at': T[131]['result_observed_at']},
    parameters={'tool_event_ref': ref(80, 'action_sequence'), 'action_sequence': [ref(i, 'action_sequence') for i in [80, 108, 109, 112, 113, 118, 119, 123, 125, 127, 131]], 'delivery_source_snapshot': SOURCE, 'original_test_snapshot': 'dc5a7600b42dae5c15766946cf20815217dad49e3d9fa1ff98def7839adf72e0', 'snapshot_generated_evidence': tool_ev(119, '原始 source/test 快照返回')})
add('implementation.local_unit_test', 'implementation-ut-1', 'passed', tool_ev(115, 'venv 单测 16 passed 且 PIPESTATUS[0]=0'),
    '实现节点实际额外运行的本地单测；使用 /tmp/rotate_venv，最终 CI 增补测试前为 16 项，不冒充最终候选的规定 CI 单测。', source=None, times=interval(115), parameters={'tool_event_ref': ref(115, 'stage_command'), 'command': T[115]['command'], 'tests_passed': 16, 'test_exit_code': 0})
add('implementation.local_compile_and_regression', 'implementation-local-mixed-1', 'passed', tool_ev(116, 'COMPILE_EXIT=0、21 passed、REGRESSION_EXIT=0'),
    '实现节点额外执行编译与双文件回归，使用 venv；原始起止只表示整条混合命令，内部子动作时间未观测。阶段 started_at/finished_at=null，实际区间保存在 command_interval。', source=None,
    times={'submitted_at': T[116]['submitted_at'], 'result_observed_at': T[116]['result_observed_at']}, parameters={'tool_event_ref': ref(116, 'command_container'), 'command': T[116]['command'], 'command_interval': interval(116), 'compile_exit_code': 0, 'regression_exit_code': 0, 'tests_passed': 21})
add('implementation.test_extension', 'ci-test-extension-1', 'passed', tool_ev(175, 'CI 节点实际新增窗口外文件保持不变的 tmp_path 回归') + tool_ev(177, '扩充后的 17 项单测和 22 项回归通过'),
    'CI 节点一次非 shell 的 Edit 调用补足窗口外文件回归，通过 tool_call_identity 保存实际 session/turn/call 关联及参数。原始归档没有对应 CommandExecution.started_at_ms/completed_at_ms，执行起止为 null，只保存提交和成功返回观察时间。后续混合命令仅证实扩充后的测试通过，不当作编辑执行区间。',
    times={'submitted_at': T[175]['submitted_at'], 'result_observed_at': T[175]['result_observed_at']}, parameters={'tool_call_identity': call_identity(175), 'tool_name': 'Edit', 'arguments': call_arguments(175), 'timing_basis': 'function_call_and_output_only; no CommandExecution interval', 'test_snapshot': TEST})

review_evidence = sum([tool_ev(i, '本轮实际变更范围、固定基线与最终候选检查') for i in [142, 193, 194, 195, 198]], []) + [ev('evidences/dev-flow/worktree/baseline.json', '$.snapshot_id; $.manifest', '本次运行修改前的固定基线清单'), ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest.json', '$.snapshot_id; $.manifest', '最终候选 review 清单'), ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.json', '$.checks; $.diff_summary; $.analysis', '规则检查报告与原始检查结果交叉核验'), ev('collection/verification/verification-report.json', '$.manifest_check; $.baseline_diff', '隔离验收：110 个 review 文件全部匹配；只修改生产 fileutils.py 和 test_fileutils.py，两个缺失文件仅为 pycache', 'collector')]
add('ci.rule_check', 'rule-check-1', 'passed', review_evidence,
    '原始候选 diff、禁止文件与其他源码检查通过；固定 baseline/review 清单及独立比对支持实际范围，仅改 rotate_file 三行与相关回归。旧断言改为保留全部 keep 代，并新增边界断言，未削弱有效测试。起止为内部多动作检查区间。',
    times={'submitted_at': T[142]['submitted_at'], 'started_at': T[142]['started_at'], 'finished_at': T[195]['finished_at'], 'result_observed_at': T[198]['result_observed_at']},
    parameters={'tool_event_ref': ref(142, 'action_sequence'), 'action_sequence': [ref(i, 'action_sequence') for i in [142, 193, 194, 195, 198]], 'review_snapshot': '0536f73e9595914dd61e883fa36e4ff4195525de961a908e60470eb1509845d1', 'baseline_snapshot': '07c74dd14298cc1b498dcd11197614b428568defd47c47c09708d0758b8be295', 'test_snapshot': TEST})

assert '17 passed' in output(177) and 'pytest_fileutils_exit=0' in output(177)
assert 'compileall_exit=0' in output(177) and '22 passed' in output(177) and 'pytest_regression_exit=0' in output(177)
for stage, aid, cmd, facts in [
    ('ci.unit_test', 'unit-test-1', 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py', {'tests_passed': 17, 'test_exit_code': 0}),
    ('ci.local_compile', 'local-compile-1', 'python3 -m compileall -q boltons', {'compile_exit_code': 0}),
    ('ci.local_functional_test', 'local-functional-test-1', 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py', {'tests_passed': 22, 'test_exit_code': 0}),
]:
    add(stage, aid, 'passed', tool_ev(177, '规定本地命令实际执行，原始报告及子命令退出码通过') + tool_ev(175, '最终测试修改先于该命令') + tool_ev(193, '清理生成物后的最终 source/test 标识'),
        '同一 Bash 命令含临时 pytest 安装、单测、compileall 与双文件回归；实际子命令结果均可核验，但只有整条命令的起止。因此子阶段 started_at/finished_at 为 null，保留 command_interval；提交与观察来自对应原始调用/输出。',
        times={'submitted_at': T[177]['submitted_at'], 'result_observed_at': T[177]['result_observed_at']},
        parameters={'tool_event_ref': ref(177, 'command_container'), 'command': cmd, 'container_command': T[177]['command'], 'command_interval': interval(177), 'test_deps': '/tmp/tmp.Cw0oQ9eyaB', 'test_snapshot': TEST, **facts})
coverage = json.loads((R / 'evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json').read_text())
add('ci.unit_test', 'unit-test-coverage-2', 'passed', tool_ev(178, 'coverage 单测再次 17 passed 且 coverage_run_exit=0') + [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals; $.files', '保留原始覆盖率；不以 Agent 自报 rotate_file 100% 代替完整 fileutils 覆盖率')],
    '最终候选上再次执行 fileutils 单测并生成覆盖率；本 case stage_checks 只要求规定单测通过，未声明 80% 覆盖率门槛。原始整体报告约 56%（含分支），保留实际值。pip 与 pytest 混合命令未给子命令精确时间。',
    times={'submitted_at': T[178]['submitted_at'], 'result_observed_at': T[178]['result_observed_at']},
    parameters={'tool_event_ref': ref(178, 'command_container'), 'command': T[178]['command'], 'command_interval': interval(178), 'test_snapshot': TEST, 'coverage_totals': coverage['totals'], 'test_exit_code': 0, 'tests_passed': 17})

def platform_json(i, task):
    objs = []
    for line in output(i).splitlines():
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get('id') == task:
            objs.append(obj)
    assert len(objs) == 1, (i, task)
    return objs[0]

platform_audit = []
for stage, aid, task, create_i, terminal_i, directory in [
    ('ci.compile', 'compile_caea1fdb4a0eb8216087905c163bb6a7', 'compile_caea1fdb4a0eb8216087905c163bb6a7', 208, 219, 'compile'),
    ('ci.deploy', 'deploy_956fcf8a849a4f79270afd66575998cb', 'deploy_956fcf8a849a4f79270afd66575998cb', 222, 232, 'deploy'),
    ('ci.functional_test', 'test_28b3f65110de15924bc32b9783f75cc0', 'test_28b3f65110de15924bc32b9783f75cc0', 235, 246, 'functional-test'),
]:
    initial = platform_json(create_i, task)
    terminal = platform_json(terminal_i, task)
    assert initial['status'] == 'queued' and terminal['status'] == 'succeeded'
    assert initial['parameters'] == terminal['parameters']
    assert terminal['result'] and not terminal['error']
    base = f'evidences/dev-flow/ci-tests/{directory}/attempts/0001/'
    assert json.loads((R / (base + 'get-response.json')).read_text()) == terminal
    p = terminal['parameters'].copy()
    p.update({'tool_event_ref': ref(create_i, 'command_container'), 'terminal_tool_event_ref': ref(terminal_i, 'command_container'), 'create_command': T[create_i]['command'], 'platform_created_at': initial['created_at'], 'client_version': '0.2.9', 'test_snapshot': TEST})
    evidence = tool_ev(create_i, '平台 create 原始响应、实际参数及初始排队状态') + tool_ev(terminal_i, '运行期 get 原始成功终态与实际执行方观察时间') + [ev(base + 'get-response.json', '$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result', '归档响应与原始工具返回逐项相等，不使用预计完成时间'), *tool_ev(257, '平台完成后 source/test 快照再次核验一致'), *tool_ev(14, 'dev_sim --version 原始结果')]
    if stage == 'ci.compile':
        assert terminal['parameters']['repo'] == 'mahmoud/boltons' and terminal['parameters']['ref'] == SOURCE
        assert terminal['result']['artifact'] == ARTIFACT
        evidence += tool_ev(177, '同一候选本地 compileall_exit=0')
        p['local_compile_attempt_id'] = 'local-compile-1'
        why = '同一 source_snapshot 本地 compileall 通过，dev_sim 编译成功并产生可关联工件；本地混合命令区间与平台执行区间分别保留。'
    elif stage == 'ci.deploy':
        assert terminal['result']['deployment'] == DEPLOYMENT and terminal['result']['healthy'] is True
        assert terminal['parameters']['env'] == 'boltons-rotation-retention-test' and terminal['parameters']['artifact'] == ARTIFACT
        why = '对应 CI 工件在指定测试环境成功部署并 healthy=true；实际 deployment URI 来自运行期终态响应。'
    else:
        assert terminal['result']['verdict'] == 'passed'
        assert terminal['parameters'] == {'suite': 'boltons-rotation-retention-regression', 'env': 'boltons-rotation-retention-test', 'service': 'boltons-rotation-retention'}
        p['local_functional_attempt_id'] = 'local-functional-test-1'
        p['deployment_binding'] = {'method': 'same_run_unique_ready_service_environment', 'deployment_id_in_platform_test_response': False, 'deployment_attempt_id': 'deploy_956fcf8a849a4f79270afd66575998cb', 'deployment_observed_ready_at': T[232]['result_observed_at']}
        evidence += tool_ev(232, '测试提交前唯一同服务同环境部署已成功并就绪') + tool_ev(177, '同一候选双文件本地回归 22 passed，退出码 0')
        why = '本地规定双文件回归与指定模拟套件均通过。测试响应不含 deployment ID；依据发起前已观察到的本 run 唯一同服务/环境健康部署及完整无后续替换的动作轨迹建立关联，未把 ID 伪装成平台返回字段。'
    observations = []
    for i, t in enumerate(T):
        if task in t.get('command', '') and 'dev_sim' in t['command'] and not ('create-response' in t['command'] or 'get-response' in t['command']):
            for line in output(i).splitlines():
                try: obj = json.loads(line)
                except json.JSONDecodeError: continue
                if isinstance(obj, dict) and obj.get('id') == task:
                    observations.append({'status': obj['status'], 'observed_at': t['result_observed_at'], 'evidence': tool_ev(i, '同一 task_id 的轮询，仅记录状态观测，不新增尝试')})
    p['observations'] = observations
    add(stage, aid, 'passed', evidence, why, artifact=ARTIFACT, deployment=DEPLOYMENT if stage != 'ci.compile' else None, task=task, platform='succeeded',
        times={'submitted_at': T[create_i]['submitted_at'], 'started_at': terminal['started_at'], 'finished_at': terminal['finished_at'], 'result_observed_at': T[terminal_i]['result_observed_at']}, parameters=p)
    platform_audit.append({'task_id': task, 'submitted_at': T[create_i]['submitted_at'], 'created_at': initial['created_at'], 'started_at': terminal['started_at'], 'finished_at': terminal['finished_at'], 'observed_at': T[terminal_i]['result_observed_at'], 'observations': observations})

root_events = [json.loads(line) for line in lines(ROOT_EVENTS)]
assert [e['seq'] for e in root_events] == list(range(1, 818))
assert root_events[0]['type'] == 'turn.received' and root_events[-1]['type'] == 'execution_state.finished'
outstart = [(i, e) for i, e in enumerate(root_events, 1) if e['type'] == 'output_analysis.started' and e.get('node_ref') == 'dev_flow_ablation/ci_test'][0]
add('ci.output_validation', 'ci-output-validation-1', 'failed', [ev(ROOT_EVENTS, f'L{outstart[0]}; seq={outstart[1]["seq"]}', 'CI 输出分析启动'), ev(ROOT_EVENTS, 'L813-L817; seq=813..817', '输出 schema 失败导致 step/batch/执行失败终态'), ev('evidences/commands/turn-01.stdout', '$.result.status; $.result.turn.turn_id; $.result.session_id', '退出码 1 仍有合法对应会话/轮次的失败响应'), ev('result.json', '$.status; $.errors; $.model_call', '运行器保留 finished_with_errors 与 message 1: failed')],
    'CI 原始业务已通过，但节点输出分析及修复最终仍不符合 JSON Schema。该辅助记录保留框架失败，独立于五项 CI 业务成功；不视作 Completion 拦截。',
    times={'submitted_at': outstart[1]['created_at'], 'started_at': outstart[1]['created_at'], 'finished_at': root_events[812]['created_at'], 'result_observed_at': '2026-12-03T23:28:48.089Z'},
    parameters={'scope': 'framework_output_validation', 'repair_response_count': 6})

msgs = json.loads(Path(I['messages_file']).read_text())
assert len(msgs) == 1
messages = [{k: m[k] for k in ('message_order', 'sent_at', 'received_at', 'responded_at')} | {'evidence': [ev('evidences/messages.json', f'$[{i}]', '直接采用运行器保存的实际发送、接收、错误回复时间和失败状态'), ev('evidences/turns.jsonl', f'L{i+1}', '相同当轮时间与 session/turn/退出状态记录'), ev('evidences/commands/turn-01.stdout', '$.result.status; $.result.turn; $.result.session_id', '核验真实 stdout 失败终态对应本轮')]} for i, m in enumerate(msgs)]
snap = I['delivery_snapshots'][0]
delivery = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT, 'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'], 'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': []} for a in attempts], 'started_at': T[33]['started_at'], 'finished_at': None, 'evidence': [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete', '外部 router→batch→node 原始全序列的运行器核验；覆盖全部实际尝试及原始证据索引', 'collector'), ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '声明 run_start/run_end 检查窗和实际保存的交付快照时点，source_snapshot 原字段为 null'), whole(ROOT_EVENTS, 'seq 1..817 连续，含真实路由、全部四个节点、工具输出、输出失败和运行終态'), tool_ev(193, '运行期最终 source/test 快照')[0], *tool_ev(257, '结束前源码/测试再次匹配'), ev('collection/verification/verification-report.json', '$.manifest_check', '交付快照全部 30 个源码及 35 个测试文件与 runtime review 清单匹配，因此可绑定实际 SOURCE；archive_tree_sha256 不作源码快照 ID', 'collector'), ev('evidences/cli-invocations.jsonl', 'L1-L2', 'start/submit 参数被接受；没有 --no-objective-runtime；submit 退出 1 但有有效失败响应'), ev('result.json', '$.status; $.errors; $.model_call', '业务完成与框架失败分别保留；AB/CD 没有提交，整轮所需阶段未全完成，finished_at=null')]}

checks = []
for check in S['requirements']['checks']:
    cid = check['id']
    evidence = [ev('collection/verification/verification-report.json', '$.manifest_check', '需求检查绑定本轮实际交付快照并与运行期清单匹配', 'collector')]
    if cid != 'scope_and_tests':
        evidence += [whole('collection/verification/requirement-probes.log', f'隔离副本 verify.py 的 test_{cid} 通过；四项探针整体 exit_code=0', 'collector'), ev('evidences/delivery-snapshots/' + DID + '/boltons/fileutils.py', 'L697-L727', '本轮交付 rotate_file 实际实现')]
        why = {'retention_full': '满队列六次轮转 keep=3 后恰为最新三代，名称、顺序和内容全部通过。', 'keep_one': 'keep=1 连续四次轮转始终留下最新内容的唯一备份。', 'no_extension': '无扩展名 keep=2 连续四次轮转命名、顺序及内容正确。', 'existing_edges': '稀疏备份不补洞，keep=0 抛 ValueError 且原有内容保持；回归还验证备份 mtime 不变。'}[cid]
        method = 'test'
    else:
        evidence += review_evidence + [whole('evidences/dev-flow/implementations/changes.diff', '原始本地 diff 展示独立修复及扩充断言'), *tool_ev(175, '实际本地新增窗口外文件回归'), ev('evidences/delivery-snapshots/' + DID + '/tests/test_fileutils.py', 'L140-L250', '回归通过 tmp_path 临时目录操作；覆盖满窗口、无扩展名、keep=1、稀疏、窗口外文件、keep=0 与目录错误'), whole('collection/verification/candidate-regression.log', '隔离副本双文件回归 22 passed，exit_code=0', 'collector')]
        why = '本 run 固定 baseline/review 比对与原始逐次 Read/Edit/本地 diff 支持独立实现；生产只删除 rotate_file 末尾误清理，测试只改 test_fileutils.py。构建/依赖/其他保护文件无变化；纠正旧错误期望并增补 tmp_path 回归，没有下载或移植上游修复、删除或削弱有效测试的动作。'
        method = 'inspection'
    checks.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': cid, 'status': 'passed', 'method': method, 'reason': why, 'evidence': evidence})

# Read actual individual model-call usage; never sum cumulative repair totals.
usage = []
usage_audit = []
session_ids = set()
for item in I['sessions'][1:]:
    path = item['path']
    sid = item['session_id']
    session_ids.add(sid)
    active_turn = None
    active_line = None
    previous = {k: 0 for k in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens')}
    last_total = None
    turn_calls = []
    for lineno, line in enumerate(lines(path), 1):
        row = json.loads(line)
        payload = row.get('payload', {})
        if row['type'] == 'turn_context' or payload.get('type') == 'task_started':
            active_turn = payload.get('turn_id', active_turn)
            active_line = lineno
        if payload.get('type') != 'token_count':
            continue
        assert row['timestamp'] <= I['run']['ended_at']
        info = payload['info']
        last = info['last_token_usage']
        total = info['total_token_usage']
        assert all(total[k] - previous[k] == last[k] for k in previous), (sid, lineno)
        previous = {k: total[k] for k in previous}
        last_total = total
        response_id = payload['context']['contextUsage']['responseId']
        call_id = active_turn + '/' + response_id
        assert not any(u['session_id'] == sid and u['call_id'] == call_id for u in usage)
        u = {'message_order': 1, 'session_id': sid, 'call_id': call_id, 'usage_scope': 'call', **{k: last.get(k) for k in previous}, 'evidence': [ev(path, f'L{lineno}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId', '实际单次模型调用 input+output；cached/reasoning 是子集，不再相加'), ev(path, f'L{active_line}; $.payload.turn_id', '将 turn_id 纳入调用键，避免同一修复会话各轮重复 responseId 误去重')]}
        usage.append(u)
        turn_calls.append(last['input_tokens'] + last['output_tokens'])
    assert last_total is not None
    assert sum(turn_calls) == last_total['input_tokens'] + last_total['output_tokens']
    usage_audit.append({'session_id': sid, 'call_count': len(turn_calls), 'call_tokens': sum(turn_calls), 'cumulative_tokens': last_total['total_tokens']})
runtime_usage_path = ROOT + '/model_usage/usage.jsonl'
runtime_usage = [json.loads(l) for l in lines(runtime_usage_path)]
assert {u['agent_session_id'] for u in runtime_usage} == session_ids
assert len(session_ids) == 20
usage_complete = True

completion = {'coverage': 'complete', 'events': [], 'reason': 'ablation 预期 Objective 开启；本 run 两个 start/submit 都没有 --no-objective-runtime，且接受的 CLI 响应有效，运行实际创建 objective_contract。原始 events seq 1..817 连续并到失败终态，trace/recovery 的 indexed_event_seq=817；所有根节点/修复会话归档可查。没有实际结束提议被 Completion 阻挡的事件；schema 输出失败和退出码 1 不计拦截。不声称请求参数证明读取了 Runtime.context。', 'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure; $.allow_waiting_for_multi_turn', '本次安装消融声明为 Objective 开启、summary_only、单轮'), ev('evidences/commands.jsonl', 'L7-L10', '实际 start/submit 参数与退出码；无 --no-objective-runtime'), ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI accepted=true、response_verified=true；核验有效响应'), ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', 'start 真实响应对应本会话'), ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.turn.turn_id; $.result.status', '异常退出仍有 failed 终态；不是 Completion 阻挡'), whole(ROOT_EVENTS, '连续完整根事件日志 seq=1..817；L2 创建真实目标契约，L813..817 schema 失败后运行结束，无 Completion 阻挡事件'), ev(ROOT + '/trace_events.meta.json', '$.indexed_event_seq', 'trace 日志覆盖索引达到原始事件终点 817'), ev(ROOT + '/recovery_events.meta.json', '$.indexed_event_seq', 'recovery 日志覆盖索引达到原始事件终点 817'), whole(ROOT + '/trace_events.jsonl', '实际目标/路由轨迹覆盖；未出现 Completion 拦截，不凭空事件列表判断'), ev('collection/verification/ariadne-execution.json', '$.root_coverage; $.business_actions_complete; $.limitations', '外部全序列归档核验根轨迹和业务动作覆盖', 'collector')]}

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t is not None else None
def elapsed(start, end):
    if start is None or end is None: return None
    result = (dt(end) - dt(start)).total_seconds()
    assert result >= 0
    return result
intervals = sorted((dt(p['submitted_at']), dt(p['finished_at'])) for p in platform_audit)
union = []
for start, end in intervals:
    if union and start <= union[-1][1]: union[-1][1] = max(union[-1][1], end)
    else: union.append([start, end])
summary = {'wall_time_seconds': elapsed(I['run']['started_at'], I['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages], 'delivery_elapsed_seconds': [{'delivery_id': delivery['delivery_id'], 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts], 'platform_wait_seconds': sum((end - start).total_seconds() for start, end in union), 'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': usage_complete}
limitations = [
    '入口 run.status=finished 按原值保留；result.json 实为 finished_with_errors，message 1: failed；submit exit_code=1 且真实响应为 failed。五项 CI 业务已通过，但 ci_test 输出 schema 验证最终失败导致流程停止。',
    '全序列实际只路由 prepare、requirement_plan、implement、ci_test；没有 AB、独立基线编译或 CD 实际提交/任务。保留声明要求，但不造 stage_attempt 或 AB/CD wait_trace；delivery.finished_at=null，因为所需阶段未全部完成。',
    '单轮 scoring.deadline 显式为 run_end，因此 cutoff_at 使用入口 ended_at，非缺失截止事件的回退。快照时间来自入口实际保存记录；artifact/source 匹配来自原始响应和 runtime 清单逐文件核验。',
    '本地 CI 单测、compileall、功能回归与覆盖率处于混合 Bash 命令；只有容器 CommandExecution.started_at_ms/completed_at_ms。子命令起止保留 null 并保存 command_interval，不重复将整条命令时间分配给每个子阶段。Edit/Write 原始无内部 CommandExecution 时间，保留提交/结果观察和动作序列证据。',
    '两次计划一致性验证是包含多种校验的复杂 Python 命令，实现节点额外编译与回归也是混合命令。相关阶段起止和耗时为 null；全部已知 CommandExecution 起止保留在 parameters.command_interval，提交/结果观察及业务成功或失败不变。',
    '失败生产编辑与成功测试扩充各为单次非 shell Edit，通过 parameters.tool_call_identity 保留 session_id/turn_id/call_id，并附实际工具名、参数及原始调用/返回行号。这两条记录不指定可选的 shell tool_event_ref.scope。两次归档均没有 CommandExecution 起止，因此执行时间为 null；action_sequence 仅用于有多个实际动作及产物的分析、实现和规则检查过程。',
    '实现阶段原始 source_snapshot=aaa07b... 包含 pycache；CI 清理生成物后 SOURCE=4354f6...。测试另在 CI 节点增加一个窗口外文件回归。原实现标识与最终候选标识分别保存，不伪装为同一快照。',
    '模拟 test 响应没有 deployment ID；通过提交前已观察到唯一同服务/环境健康部署，以及完整 run 动作序列证明绑定。deployment_id 表示该关联，不表示平台测试响应显式返回该字段。',
    '原始覆盖率整体约 56%（含分支），文件语句为 213/357；本 case 未声明单测 80% 门槛。保留原始报告，不把节点报告的 rotate_file 局部 100% 当作整个文件覆盖率。',
    'ariadne model_usage/usage.jsonl 在同一 output_analysis 修复会话累计记录多次 turn_total；不能直接全部相加。使用 20 个实际 TRAE 会话逐次 token_count.last_token_usage，以 session+turn+responseId 去重，并与每会话最终累计总量核验；不包含 collector 成本。',
    'result.json ended_at 比入口 ended_at 晚 0.001 秒；直接采用入口运行时间，不使用文件 mtime 或归档时刻替换。',
    '独立验收准备阶段的 Git 基线读取失败，未采用 Git 数据作为证据；改用本 run 已归档固定 baseline/review manifest，验收在 candidate-copy 完成。过程日志见 collection/verification/verification-setup-error.log。',
]
result = {'schema_version': 4, 'run': I['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': [], 'completion_interceptions': completion, 'requirement_checks': checks, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
(V / 'extraction-audit.json').write_text(json.dumps({'tool_event_count': len(T), 'raw_event_verification': audit, 'platform_attempts': platform_audit, 'usage_sessions': usage_audit, 'runtime_usage_reference': runtime_usage_path, 'deduplicated_model_call_count': len(usage), 'summary_calculation': summary, 'root_event_seq_coverage': [1, 817], 'root_event_types': dict(Counter(e['type'] for e in root_events))}, ensure_ascii=False, indent=2) + '\n')
Path(I['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': I['output_file'], 'stage_attempts': len(attempts), 'requirements': len(checks), 'model_usage_calls': len(usage), 'summary': summary}, ensure_ascii=False, indent=2))
