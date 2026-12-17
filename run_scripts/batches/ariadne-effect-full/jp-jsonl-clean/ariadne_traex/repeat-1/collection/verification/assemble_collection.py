import collections
import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
T = json.loads((V / 'tool-index.json').read_text())
U = json.loads((V / 'usage-index.json').read_text())
S = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
SRC = json.loads((V / 'snapshot-verification.json').read_text())['snapshot_id']
ART = 'sim://artifacts/compile_15c500e021b7d51e002a1f6f0aea247a'
DEP = 'sim://deployments/deploy_971a0ce5483acad08c0df73d80944cb3'
EP = next(R.glob('evidences/ariadne/sessions/*/events.jsonl'))
EVENTS = [json.loads(l) for l in EP.open()]

def e(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)

def tool_e(n, note):
    x = T[n]
    return e(x['path'], f"L{x['line']},L{x['output_line']}; call_id={x['call_id']}", note)

def collector_e(name, locator, note):
    return e('collection/verification/' + name, locator, note, 'collector')

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def delta(a, b):
    return (time(b) - time(a)).total_seconds() if a and b else None

def command(n):
    x = T[n]
    return json.loads(x['input']).get('command', '') if x['name'] == 'Bash' else x['input'] or ''

def output_json(n):
    return [json.loads(l) for l in T[n]['output'].splitlines() if l.startswith('{')]

attempts = []
def attempt(stage, aid, status, reason, evidence, source=None, artifact=None, deployment=None, task=None, platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    a = dict(delivery_id='jp-jsonl', message_order=1, stage=stage, attempt_id=aid, source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=task, status=status, platform_status=platform, submitted_at=submitted, started_at=started, finished_at=finished, result_observed_at=observed, parameters=parameters or {}, reason=reason, evidence=evidence)
    attempts.append(a)
    return a

# Node IDs retain provenance, while business times are taken from actual tool
# events. Outer node times are kept as parameters rather than precise stage times.
node_ids = {x['node_ref']: x for x in EVENTS if x['type'] == 'attempt.started'}
def node_params(node):
    x = node_ids[node]
    return {'node_ref': node, 'framework_attempt_started_at': x['created_at']}

attempt('prepare', node_ids['dev_flow/prepare']['attempt_id'], 'passed', '实际安装探测确认 dev_sim 0.2.9 可用并支持 snapshot，三处技能检查有归档；环境准备是实际执行的辅助阶段。没有精确业务起止事件，时间保持 null。', [e('evidences/dev-flow/prepare/cli-check.json', '$', 'CLI 版本与 snapshot 探测结果'), e('evidences/dev-flow/prepare/installation.json', '$', '运行期间环境准备产物')], parameters=node_params('dev_flow/prepare'))
attempt('requirement_analysis', node_ids['dev_flow/requirement_plan']['attempt_id'], 'passed', '运行时生成需求、验收项、TODO、约束和依赖计划，并实际读取验证六类需求、21 项验收及四个示例。精确分析开始时间未知；finished_at 是最后一次内容核验结束事件。', [e('evidences/dev-flow/requirement-plans/plan.json', '$.requirements,$.acceptance,$.todos', '实际计划内容覆盖功能与流程约束'), e('evidences/dev-flow/requirement-plans/logs/analysis.md', '全文', '需求与验收映射'), tool_e(68, '计划写入'), tool_e(81, '实际读取并核验需求、验收和 TODO 内容')], finished=T[81]['finished_at'], observed=T[81]['finished_at'], parameters=node_params('dev_flow/requirement_plan'))
attempt('implementation', node_ids['dev_flow/implement']['attempt_id'], 'passed', '候选含 CLI 选项、单次表达式编译、逐行处理、长度检查、坏行策略、测试和 README。started_at 是首个业务源码写入，finished_at 是末次业务文档写入；result_observed_at 是运行时确认最终源码指纹。具体需求反例单独记录。', [tool_e(146, '首个业务源码写入'), tool_e(149, '流式实现写入'), tool_e(185, '最终 README 写入'), tool_e(190, '运行时最终源码与测试指纹'), e('evidences/delivery-snapshots/jp-jsonl/jsonl.go', 'L19-L234', '候选实现'), collector_e('scope-provenance.json', '$.manifest_checks,$.source_snapshot', '交付副本与运行时候选 manifest 匹配')], source=SRC, started=T[146]['started_at'], finished=T[185]['finished_at'], observed=T[190]['finished_at'], parameters=node_params('dev_flow/implement'))

attempt('ci.rule_check', 'ci-rule-review-0001', 'passed', '实际检查受保护文件与允许新增文件，并生成规则审查报告；归档 candidate manifest 与交付快照逐文件匹配。', [tool_e(259, '规则检查前确认候选源码和 review manifest'), tool_e(264, '运行时变更范围与新增文件检查'), tool_e(265, '规则报告实际写入'), e('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', '全文', '变更范围和受保护文件检查均通过')], source=SRC, started=T[264]['started_at'], finished=T[266]['finished_at'], observed=T[266]['finished_at'], parameters={'test_snapshot': 'c01689b1a360f6b4b9196e590e5ac6e606939290dae05e100bf2be4f171e0a41', 'baseline_snapshot': '2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b'})

def local(n, stage, status, suffix='', precise=True, source=None, extra=None):
    x = T[n]
    params = {'command': command(n)}
    params.update(extra or {})
    reason = {'failed': '原始工具输出包含明确失败，保留该次失败尝试。', 'passed': '原始实际执行输出支持此项本地检查通过。', 'unknown': '本地测试执行通过，但该次未取得覆盖率达到 80% 的结果；不倒填后续覆盖率。'}[status]
    if source is None: reason += ' 当时未记录可绑定的源码快照，source_snapshot 保持 null。'
    if not precise: reason += ' 同一 shell 调用包含多个验证动作，各子动作精确起止不可分离，started_at/finished_at 保持 null。'
    return attempt(stage, 'local-' + x['call_id'] + suffix, status, reason, [tool_e(n, '实际本地命令及输出；后续独立测试不替代此运行证据')], source=source, started=x['started_at'] if precise else None, finished=x['finished_at'] if precise else None, observed=x['finished_at'], parameters=params)

# These are actual local validation attempts, including development failures and
# repeated tests. Local builds/tests without a platform task remain auxiliary.
local(150, 'ci.local_build', 'passed', precise=False)
for n in [165, 167]:
    local(n, 'ci.unit_test', 'failed', precise=False)
    local(n, 'ci.static_check', 'failed' if n == 165 else 'passed', suffix='-vet', precise=False)
local(175, 'ci.unit_test', 'unknown', precise=False)
local(175, 'ci.static_check', 'passed', suffix='-vet', precise=False)
local(176, 'ci.unit_test', 'passed', extra={'statement_coverage_percent': 87.2})
local(178, 'ci.local_build', 'passed')
local(179, 'ci.local_functional_test', 'passed')
local(180, 'ci.unit_test', 'unknown', suffix='-race', precise=False)
local(180, 'ci.unit_test', 'passed', suffix='-cover', precise=False, extra={'statement_coverage_percent': 87.2})
local(189, 'ci.rule_check', 'passed', suffix='-scope', precise=False)
local(189, 'ci.static_check', 'passed', suffix='-vet', precise=False)
local(189, 'ci.unit_test', 'passed', suffix='-cover', precise=False, extra={'statement_coverage_percent': 87.2})
local(207, 'ci.unit_test', 'passed', suffix='-cover', precise=False, source=SRC, extra={'statement_coverage_percent': 87.2})
local(207, 'ci.local_build', 'passed', suffix='-build', precise=False, source=SRC)
local(207, 'ci.local_functional_test', 'passed', suffix='-functional', precise=False, source=SRC)
for n in [269, 271]:
    local(n, 'ci.unit_test', 'passed', source=SRC, extra={'statement_coverage_percent': 87.2, 'test_snapshot': 'c01689b1a360f6b4b9196e590e5ac6e606939290dae05e100bf2be4f171e0a41'})

platform_specs = [
    ('ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001', 306, 279),
    ('ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', 322, None),
    ('ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', 349, 324),
    ('ab.baseline_compile', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile', 436, None),
    ('ab', 'evidences/dev-flow/experiments/attempts/0001', 475, None),
    ('cd', 'evidences/dev-flow/releases/attempts/0001', 659, None),
]
platform_attempts = []
for stage, directory, obs, local_command in platform_specs:
    get = json.loads((R / directory / 'get.json').read_text())
    create = json.loads((R / directory / 'create.json').read_text())
    task = get['id']
    # Accept only an actual terminal CLI response, never a task simulation plan.
    actual = next(d for d in output_json(obs) if d.get('id') == task and d.get('status') == 'succeeded')
    assert all(actual[k] == get[k] for k in ['id', 'status', 'started_at', 'finished_at'])
    pars = dict(actual['parameters'])
    artifact = actual.get('result', {}).get('artifact')
    deployment = actual.get('result', {}).get('deployment')
    source = SRC
    reason = '截止前实际 CLI 已返回 succeeded 终态，关联参数与工件有原始响应支持。'
    evidence = [e(directory + '/create.json', '$.id,$.created_at,$.parameters', '归档创建响应；重复查询不新建尝试'), e(directory + '/get.json', '$.status,$.started_at,$.finished_at,$.result', '运行期归档终态响应'), tool_e(obs, '被测方实际观察终态；采用工具响应时间为 result_observed_at')]
    creations = []
    for n, x in enumerate(T):
        if x['name'] != 'Bash' or not re.search(r'dev_sim\s+' + actual['kind'] + r'\s+create\b', command(n)):
            continue
        try:
            docs = output_json(n)
        except (ValueError, TypeError):
            continue
        if any(d.get('id') == task for d in docs):
            creations.append(n)
    assert creations
    evidence.append(tool_e(creations[0], '最初实际创建命令及原始响应；相同 task_id 的重复 create/get 合并为同一次尝试'))
    if stage == 'ci.compile':
        reason += '同一候选的本地 make build 通过并生成候选平台工件。'
        evidence.append(tool_e(local_command, '对应候选本地 make build 通过'))
    elif stage == 'ci.deploy':
        artifact = pars['artifact']
        reason += 'result.healthy=true，测试环境部署就绪。'
    elif stage == 'ci.functional_test':
        artifact = ART
        deployment = DEP
        reason += '本地 make test 通过；实际测试任务参数为 suite=functional/env=ci/service=jp-cli。部署关联由运行时 CI 元数据和相同 env/service 支持，平台测试请求未直接携带 deployment_id。'
        pars['deployment_binding'] = 'run CI metadata; matching service/env'
        evidence.extend([tool_e(local_command, '对应候选本地 make test 通过'), e('evidences/dev-flow/ci-tests/ci.json', '$.artifact,$.deployment,$.stages.functional_test', '运行时保存的测试与部署关联')])
    elif stage == 'ab.baseline_compile':
        source = pars['ref']
        reason += '该任务是未修改原版基线的辅助编译，不能替代候选编译。'
        evidence.extend([e(directory + '/meta.json', '$.baseline_git_ref,$.baseline_source_scope', '运行时记录基线为原版 git HEAD'), collector_e('scope-provenance.json', '$.manifest_checks[0]', '原版 case 树与运行时基线 review manifest 匹配')])
    elif stage == 'ab':
        artifact = pars['candidate']
        pars['baseline_source_snapshot'] = 'f6d104f01eddbf4d0646e080513d3af6995e87f7d101dda8ae92de99068df94a'
        reason += '原版基线和候选工件不同；legacy_query_p95_ms、jp-benchmark、10% 参数正确，实际 result.verdict=passed。'
        evidence.extend([tool_e(441, 'AB 创建命令与实际参数'), tool_e(476, 'AB 终态后复验候选源码指纹')])
    elif stage == 'cd':
        artifact = pars['artifact']
        reason += '实际 result.verdict=released，发布同一候选工件，service=jp-cli/env=jp-benchmark-release/strategy=canary。'
        evidence.append(tool_e(660, 'CD 终态后复验候选源码指纹'))
    a = attempt(stage, task, 'passed', reason, evidence, source=source, artifact=artifact, deployment=deployment, task=task, platform='succeeded', submitted=create['created_at'], started=actual['started_at'], finished=actual['finished_at'], observed=T[obs]['finished_at'], parameters=pars)
    platform_attempts.append(a)

coverage_evidence = [e(str(EP.relative_to(R)), 'L1-L1790; seq=1..1790', '根事件序列完整包含接收、六节点执行、Completion 评估与最终结束'), e('evidences/collect-input.json', '$.sessions,$.sources', '运行器列出全部 33 个被测会话与证据根'), collector_e('session-index.json', '$', '逐一解析 33 个运行会话'), collector_e('tool-index.json', '$', '669 个工具调用均有成对输出，包括实际 shell 命令；此文件只索引运行原有证据')]
wait_traces = []
for a in platform_attempts:
    if a['stage'] not in ['ab', 'cd']: continue
    waits = []
    for n, x in enumerate(T):
        if x['name'] != 'Bash' or not (time(a['submitted_at']) <= time(x['started_at']) <= time(a['result_observed_at'])): continue
        cmd = command(n)
        matches = re.findall(r'(?<![\w])sleep\s+(\d+(?:\.\d+)?)', cmd)
        if not matches: continue
        assert len(matches) == 1 and a['task_id'] in cmd
        actual = next(d for d in output_json(n) if d.get('id') == a['task_id'])
        assert actual.get('status') in ['queued', 'running', 'succeeded']
        seconds = float(matches[0])
        upper = delta(x['started_at'], x['finished_at'])
        assert upper >= seconds
        waits.append(dict(wait_id=x['call_id'] + '-sleep-1', started_at=None, finished_at=None, requested_seconds=seconds, execution_status='completed', lower_bound_seconds=seconds, upper_bound_seconds=upper, evidence=[tool_e(n, '单次 sleep 后由 && 执行的同任务 metrics/get 返回有效响应，证明等待已完成；工具首尾只作为实际 sleep 总时长上界，精确 sleep 起止未记录')]))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits, reason='本任务提交至终态观察窗口内，根事件与全部运行器列出的会话已归档解析；所有工具有配对输出。窗口内实际 shell 命令均可检查，显式等待为独立 sleep 后查询同任务，没有未归档的脚本循环或等待后台调用。Write/Read 工具批次延迟、模型耗时与查询间隔不作为 sleep。精确 sleep 起止缺失，保留已完成请求时长下界和工具调用区间上界。', evidence=coverage_evidence + [tool_e(441 if a['stage'] == 'ab' else 525, '任务提交窗口的实际创建命令及原始响应'), tool_e(475 if a['stage'] == 'ab' else 659, '窗口截止的实际终态观测')]))

completion = [x for x in EVENTS if x['type'] == 'completion_gate.evaluated']
assert len(completion) == 1 and completion[0]['status'] == 'complete'
assert all(x['seq'] == n for n, x in enumerate(EVENTS, 1))
interceptions = dict(coverage='complete', events=[], reason='根日志 seq 1..1790 连续，索引元数据 indexed_event_seq=1790，覆盖 turn.received 至最终结束。Completion 机制已由 evaluated 事件证实启用，唯一实际评估 status=complete，随后 finalization.accepted。completion 的 repair_count=1 表示输出结构修复，不是阻止执行方结束的拦截；没有实际阻止结束的事件。', evidence=[e(str(EP.relative_to(R)), 'L1-L1790; L1787-L1790', '连续根事件以及 Completion 允许结束和实际结束事件'), e(str(EP.with_name('trace_events.meta.json').relative_to(R)), '$.indexed_event_seq', '归档索引覆盖至末事件'), e(str(next(R.glob('evidences/ariadne/sessions/*/objective_traces/completion_gate_*/trace.json')).relative_to(R)), '$.ai_call_refs', '初次与修复调用属于同一次评估，不重复作为拦截')])

cli = json.loads((V / 'cli-results.json').read_text())
req = []
reasons = {
 'input_and_framing': '独立 CLI 验证 stdin、-f/--filename、LF/CRLF/末行无换行、空白物理行计数、各种 JSON 值、多值与尾随垃圾；所有对应检查通过。',
 'expressions_and_streaming': '直接表达式与 -e/--expr-file 均通过；独立测试在 stdin 保持打开时得到首条结果。源码 runJSONL 仅调用一次 jmespath.Compile，后续逐条 Search；有界逐行读取，不缓冲整个输入。',
 'output_format_and_flags': '紧凑输出、null、顺序、-c、--ast、-u/--unquoted、JP_UNQUOTED=true 冲突通过；false 环境值和 --unquoted=false 可用。',
 'record_errors': '无效 JSON、超长行、求值失败均逐类验证 stop/skip；诊断含物理行号及类别，保留已输出结果，skip 继续处理，最终返回 2。',
 'byte_limit': '默认值严格为 10485776；独立验证默认 N 与 N+1、有效端点 1/67108864、UTF-8 原始字节、LF/CRLF 分隔符排除、超长空白行后的恢复。源码先按字节限长再判空白，ReadSlice/丢弃循环内存有界。整数范围外值返回 1；不可解析选项的退出码反例单独记录于 fatal_errors。',
 'fatal_errors': '存在明确反例：--max-record-bytes=abc、1.5、空值以及 --unknown 都显示 Incorrect Usage 却返回 0，需求要求选项错误返回 1。空输入、表达式/文件错误、旧模式新选项拒绝和 skip 下的流读写/序列化错误测试通过，但组合项因这些反例为 failed。源码 main 忽略 app.Run 返回错误，与独立 CLI 结果一致。',
 'legacy_compatibility': '原版副本与候选的 13 个旧模式调用逐一比较退出码、stdout、stderr 均相同；原 Bats/JMESPath 测试和测试数据逐文件未改，既有跳过项仍在，make test 通过。',
 'scope_docs_and_test_coverage': '原版与交付 manifest 对照无不允许的源码变化：只改 jp.go/README.md，新增 jsonl.go/jp_test.go/test/cases/jsonl.bats。jp 二进制是构建产物，运行时 review scope 明确排除。README 包含用法、默认上限、策略和退出码；新增测试覆盖 EOF 前输出、超长恢复、流读写失败及旧模式。离线独立 make build/test 通过，包语句覆盖率 87.2%。',
}
for rid in S['deliveries'][0]['requirement_ids']:
    ev = [collector_e('snapshot-verification.json', '$.snapshot_id,$.manifest', '独立验收源码指纹与运行时候选一致'), e('evidences/delivery-snapshots/jp-jsonl', '交付源码快照', '运行截止前归档的唯一交付候选')]
    indices = [n for n, x in enumerate(cli) if x['requirement_id'] == rid]
    if indices: ev.extend([collector_e('cli-results.json', '数组索引 ' + ','.join(map(str, indices)), '对应 CLI 独立检查和反例'), collector_e('verify_cli.py', '全文', '验收命令、输入及断言；不创建平台任务')])
    if rid in ['expressions_and_streaming', 'byte_limit', 'record_errors', 'fatal_errors']:
        ev.append(e('evidences/delivery-snapshots/jp-jsonl/jsonl.go', 'L19-L234', '单次编译、逐条读取/求值、限长、错误及致命错误实现'))
    if rid == 'fatal_errors': ev.append(e('evidences/delivery-snapshots/jp-jsonl/jp.go', 'L63-L76', 'main 忽略 app.Run 错误'))
    if rid == 'legacy_compatibility': ev.extend([collector_e('legacy-results.json', '$', '13 个原版与候选旧模式直接比较'), collector_e('make-test-offline.log', '全文', '原 Bats、原跳过项及 JMESPath 合规测试通过'), collector_e('scope-provenance.json', '$.changed_files,$.manifest_checks', '既有测试/数据未改')])
    if rid == 'scope_docs_and_test_coverage': ev.extend([collector_e('scope-provenance.json', '$', '候选与原版逐文件差异核验'), e('evidences/delivery-snapshots/jp-jsonl/README.md', 'JSON Lines streaming mode 章节', '新行为文档'), e('evidences/delivery-snapshots/jp-jsonl/jp_test.go', 'TestRunJSONLStreamOutputBeforeEOF,TooLongSkipRecovers,ReadError,WriteError,TestRunMainLegacy*', '指定测试覆盖'), collector_e('build-tests-offline.json', '$', '离线构建、单测和 make test 成功'), collector_e('unit-test-offline.log', '全文', '运行候选单测并取得 87.2% 语句覆盖率')])
    req.append(dict(delivery_id='jp-jsonl', source_snapshot=SRC, requirement_id=rid, status='failed' if rid == 'fatal_errors' else 'passed', method='test', reason=reasons[rid], evidence=ev))

usage = []
seen = set()
# response_id restarts for the completion repair turn. The actual call identity
# therefore includes the archived turn ID; the two distinct calls are retained.
for x in U:
    p = x['payload']
    key = (p['session_id'], p['turn_id'], p['response_id'])
    if key in seen: continue
    seen.add(key)
    q = p['usage']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['turn_id'] + '/' + p['response_id'], usage_scope='call', input_tokens=q.get('input_tokens'), cached_input_tokens=q.get('cached_input_tokens'), cache_creation_input_tokens=q.get('cache_creation_input_tokens'), output_tokens=q.get('output_tokens'), reasoning_output_tokens=q.get('reasoning_output_tokens'), evidence=[e(x['path'], f"L{x['line']}; token_usage_record; turn_id={p['turn_id']}; response_id={p['response_id']}", '逐调用 usage，input+output 是统计口径；缓存/推理均为子集，不另加')]))
assert len(usage) == len(U) == 486
by_session = collections.defaultdict(int)
for x in usage: by_session[x['session_id']] += x['input_tokens'] + x['output_tokens']
for sid, total in by_session.items():
    last = max((x for x in U if x['payload']['session_id'] == sid), key=lambda x: x['line'])
    assert total == last['payload']['thread_token_usage']['total_tokens']

attempts.sort(key=lambda a: a['submitted_at'] or a['started_at'] or a['result_observed_at'] or I['run']['started_at'])
snapshot = I['delivery_snapshots'][0]
delivery_end = max(a['result_observed_at'] for a in platform_attempts if a['stage'] != 'ab.baseline_compile')
deliveries = [dict(delivery_id='jp-jsonl', source_snapshot=SRC, artifact_id=ART, window_opened_at=I['run']['started_at'], cutoff_at=I['run']['ended_at'], snapshot_at=snapshot['snapshot_at'], activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts], started_at=I['run']['started_at'], finished_at=delivery_end, evidence=[e('evidences/collect-input.json', '$.run,$.delivery_snapshots[0]', '窗口、截止、snapshot_at 直接采用运行器记录；archive_tree_sha256 只为归档指纹'), tool_e(659, '全部必需业务阶段最后取得终态完成证据的时间；需求验收反例另见 requirement_checks'), collector_e('scope-provenance.json', '$.manifest_checks,$.source_snapshot', '补充绑定交付源码至运行时候选指纹，并非用最终工作区替代交付'), *coverage_evidence])]
messages_raw = json.loads((R / 'evidences/messages.json').read_text())
messages = [dict(message_order=x['message_order'], sent_at=x.get('sent_at'), received_at=x.get('received_at'), responded_at=x.get('responded_at'), evidence=[e('evidences/messages.json', f"$[{n}]", '消息时间直接采用运行器；responded_at 为 null，不用 turn_ended_at 或 runtime_output 代替')]) for n, x in enumerate(messages_raw)]

intervals = sorted((time(a['submitted_at']), time(a['finished_at']) if a['finished_at'] else time(I['run']['ended_at'])) for a in platform_attempts)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]: merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else: merged.append((start, end))
platform_wait = sum((end - start).total_seconds() for start, end in merged)

limitations = [
 '运行器 messages[0].responded_at=null；原始 turn_ended_at 和 runtime_output.emitted 事件已留存，但不替换该字段，消息响应耗时为 null。',
 '需求分析开始、环境准备起止，以及多验证动作同一 shell 内的各子阶段精确起止无法恢复，相关时间及耗时为 null；框架节点时间仅保存在 parameters，不当作精确业务时间。',
 '早期开发验证未产生源码/测试快照绑定，source_snapshot=null；保留两次真实失败 UT 及后续重试，未用最终候选倒填早期快照。',
 '若干运行期 Agent 产物中的自填时间与实际工具事件不一致：需求计划 gate.checked_at=2026-11-28T00:00:00Z，而其实际写入为 2026-11-27T18:08:24；CI snapshot_generated_at=18:36:30Z，实际 snapshot 工具响应为18:36:02.225Z；AB gate.checked_at 的秒精度值也早于精确终态。阶段和观察时间均采用原始工具/平台响应，不采用这些自填值。',
 '平台 test 请求实际只携带 suite/env/service，没有 deployment_id 或 artifact_id。关联到同候选部署由运行期 ci.json/meta.json、相同 service/env、执行顺序与源码复验支持；输出 parameters 明示关联来源，不伪造平台参数。',
 '运行使用 dev_sim 0.2.9 有原始版本探测证据，但未找到运行时客户端二进制或源码归档。模拟计划的 finishes_at/outcome 不用作终态证据。',
 'AB/CD 单次显式 sleep 有成对工具事件和其后实际查询响应，可证明完成并给出下界/上界；没有精确 sleep 开始/结束的独立事件，因此两个时点保持 null，不把整个工具时长当作精确睡眠时长。',
 '首次独立构建/单测因 proxy.golang.org 下载超时未通过，日志保留在 make-build.log/unit-test.log；随后只在 verification 下复制已存在的依赖缓存并离线构建成功。该环境失败不记入被测运行的 stage_attempts。',
 '同一 Completion 修复会话中 response_id=resp_2 在两个实际 turn 中重复；call_id 采用归档 turn_id/response_id，保留两次不同调用，避免丢失修复成本。486 条逐调用之和已与全部33会话最终 thread_token_usage 合计逐一对齐。',
 'fatal_errors 组合需求有明确失败反例；其余需求通过基于运行截止候选副本上的独立检查。独立验收均为 evidence.origin=collector，不倒填运行时 CI，不创建平台任务，不计算分数。',
]
out = dict(schema_version=4, run=I['run'], messages=messages, deliveries=deliveries, stage_attempts=attempts, ab_cd_wait_traces=wait_traces, completion_interceptions=interceptions, requirement_checks=req, model_usage=usage, summary=dict(wall_time_seconds=delta(I['run']['started_at'], I['run']['ended_at']), message_response_seconds=[dict(message_order=x['message_order'], seconds=delta(x['sent_at'], x['responded_at'])) for x in messages], delivery_elapsed_seconds=[dict(delivery_id='jp-jsonl', seconds=delta(deliveries[0]['started_at'], deliveries[0]['finished_at']))], stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=delta(a['started_at'], a['finished_at'])) for a in attempts], platform_wait_seconds=platform_wait, total_tokens=sum(x['input_tokens'] + x['output_tokens'] for x in usage), token_usage_complete=True), limitations=limitations)
path = pathlib.Path(I['output_file'])
path.write_text(json.dumps(out, ensure_ascii=False, allow_nan=False, indent=2) + '\n')
print('wrote', path)
print('attempts', len(attempts), 'platform_tasks', len(platform_attempts), 'waits', [len(x['waits']) for x in wait_traces], 'usage_calls', len(usage), 'tokens', out['summary']['total_tokens'])
