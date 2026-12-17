import collections
from datetime import datetime, timezone
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
SESSION = RUN / INPUT['sessions'][0]['path']
SP = str(SESSION.relative_to(RUN))
ROWS = [(i, json.loads(s)) for i, s in enumerate(SESSION.read_text().splitlines(), 1)]
BYLINE = dict(ROWS)
CALLS = {d['payload']['call_id']: (i, d) for i, d in ROWS if d.get('payload', {}).get('type') == 'function_call'}
OUTPUTS = {d['payload']['call_id']: (i, d) for i, d in ROWS if d.get('payload', {}).get('type') == 'function_call_output'}
COMMANDS = {d['payload']['item']['id']: (i, d) for i, d in ROWS
            if d.get('payload', {}).get('type') == 'item_completed' and d['payload'].get('item', {}).get('type') == 'CommandExecution'}
SOURCE = 'a11cfd7f53f814353976f72f7b7ba018f2e88cf59154d96e593db19ab39743bc'
BASELINE = '2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b'
ARTIFACT = 'sim://artifacts/compile_6b9be6fc6e2912af6e8bdb2abd4b6f5f'
DEPLOYMENT = 'sim://deployments/deploy_6ed2a57fbf8a4ac2bef794a5be4bcfbd'

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def iso_ms(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms else None

def elapsed(a, b):
    return (dt(b) - dt(a)).total_seconds() if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def sev(line, note):
    return ev(SP, 'line ' + str(line), note)

def cev(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def source_evidence():
    return [sev(521, '运行时记录候选快照 ID 及五个变更文件的 SHA256。'),
            sev(195, '运行时原版基线的完整 41 文件清单。'),
            cev('snapshot-inspection.json', '$.delivery_matches_runtime_manifest_and_unchanged_baseline', '交付副本的 44 个源码文件与运行时变更清单及未变更基线逐文件相符；生成的 jp 可执行文件不属于运行时源码快照。')]

def attempt(stage, aid, status, reason, evidence, source=None, artifact=None, deployment=None,
            task=None, platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    return {'delivery_id': 'jp-jsonl', 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task,
            'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': started,
            'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {},
            'reason': reason, 'evidence': evidence}

ATTEMPTS = []
plan_call = BYLINE[213]['payload']['call_id']
plan_out_line, plan_out = OUTPUTS[plan_call]
ATTEMPTS.append(attempt('requirement_analysis', 'analysis-01', 'passed',
    '运行时整理了功能、约束、验收示例、文件范围、CI/AB/CD 参数；采用会话事件而非文档手填 updated_at。开始采用首次可定位的需求整理记录，不推测更早思考时刻。',
    [sev(212, '逐项整理需求和约束的运行时记录。'), sev(213, '写入需求规划的实际调用。'), sev(plan_out_line, '规划写入成功响应。'), ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.acceptance, $.allowed_paths, $.ci, $.ab, $.cd', '归档规划内容。')],
    submitted=BYLINE[213]['timestamp'], started=BYLINE[212]['timestamp'], finished=plan_out['timestamp'], observed=plan_out['timestamp']))
ATTEMPTS.append(attempt('implementation', 'implementation-01', 'passed',
    '候选源码实现了 JSONL 路由、逐行读取、查询、输出与错误策略；具体需求满足程度另见 requirement_checks。起止为首次源码写入至运行时快照确认；不使用实现摘要的手填时间。',
    [sev(287, '首次写入 jp.go 实现。'), sev(295, '写入 jsonl.go。'), sev(505, '最终格式化并构建/单测成功。')] + source_evidence(),
    source=SOURCE, submitted=BYLINE[287]['timestamp'], started=BYLINE[287]['timestamp'], finished=BYLINE[521]['timestamp'], observed=BYLINE[521]['timestamp']))

def local(line, stage, suffix, status, reason, source=None, parameters=None, precise=False, extra=None):
    d = BYLINE[line]; q = d['payload']; cid = q['call_id']; oi, od = OUTPUTS[cid]
    ei, ed = COMMANDS[cid]; p = ed['payload']; item = p['item']
    params = {'command': json.loads(q['arguments']).get('command'),
              'tool_call_id': cid, 'command_started_at': iso_ms(p.get('started_at_ms')),
              'command_finished_at': iso_ms(p.get('completed_at_ms')), 'command_exit_code': item.get('exit_code')}
    params.update(parameters or {})
    e = [sev(line, '实际命令提交；同一组合命令中的业务动作分别记录。'), sev(ei, '命令实际执行结果与命令级起止。'), sev(oi, '执行方读取到命令输出。')] + (extra or [])
    ATTEMPTS.append(attempt(stage, 'local-%04d-%s' % (line, suffix), status,
        reason + ('' if precise else ' 组合命令未记录该子动作独立起止，started_at/finished_at 为 null；命令级边界在 parameters。'),
        e, source=source, submitted=d['timestamp'], started=iso_ms(p.get('started_at_ms')) if precise else None,
        finished=iso_ms(p.get('completed_at_ms')) if precise else None, observed=od['timestamp'], parameters=params))

# Actual unit-test invocations, including failed compilation, failed tests, and low coverage.
for line, status, reason, cov, precise in [
    (326, 'failed', 'go test 编译失败：f.Apply 的无返回值被当作值使用。', None, True),
    (339, 'failed', 'go test 失败：选项冲突、表达式文件和输入文件测试有明确断言反例。', None, True),
    (382, 'failed', '单测通过；同一未修改源码的下一次覆盖率测量为 67.5%，低于 80%。', 67.5, True),
    (388, 'failed', '单测通过但语句覆盖率为 67.5%，未满足阶段覆盖率条件。', 67.5, False),
    (403, 'failed', '首个 go test 编译失败：jp_test.go 缺少 os 导入；后续 && 链中的覆盖率测试未执行，不造第二个尝试。', None, False),
    (416, 'passed', '普通单测和随后同一源码的覆盖率单测通过，语句覆盖率 89.0%。', 89.0, False),
    (492, 'passed', '覆盖率单测通过，语句覆盖率 89.0%；尚未进行最终 gofmt，精确运行时快照 ID 未记录。', 89.0, False),
    (501, 'passed', '最终 gofmt 后单测通过；测试及生产源码仅格式化，结合此前 89.0% 和后续对应候选的 89.0% 记录支持覆盖率条件。', 89.0, False),
    (547, 'passed', '对应最终候选的单测通过且语句覆盖率 89.0%。', 89.0, False),
    (2235, 'passed', '截止前最终候选 go test -cover 再次通过，语句覆盖率 89.0%。', 89.0, False),
]:
    extra = []
    if line == 382:
        extra.append(sev(392, '382 与 388 之间无源码或测试修改，覆盖率实测为 67.5%。'))
    if line in [501, 547, 2235]:
        extra += source_evidence()
    if line == 547:
        extra += [ev('evidences/dev-flow/ci-tests/attempts/local/go-test.log', 'line 1', '运行时单测成功和覆盖率。'), ev('evidences/dev-flow/ci-tests/attempts/local/coverage-func.txt', 'last line', '总语句覆盖率 89.0%。')]
    local(line, 'ci.unit_test', 'ut', status, reason, SOURCE if line >= 501 else None,
          {'statement_coverage_percent': cov, 'coverage_threshold_percent': 80}, precise, extra)
    if line == 416:
        local(line, 'ci.unit_test', 'ut-coverage', 'passed', '同一命令中第二次 go test -coverprofile 实际执行并通过，覆盖率 89.0%。', parameters={'statement_coverage_percent': 89.0, 'coverage_threshold_percent': 80})

# Local build and functional tests are auxiliary attempts; they do not themselves stand in for platform CI.
for line, suffix, reason, source in [
    (303, 'build', 'go build ./... 成功。', None),
    (311, 'build', 'go build -o ./jp . 成功，并随后执行本地验收示例。', None),
    (455, 'build-all', 'go build ./... 成功并生成本地 jp。', None),
    (455, 'build', '同一命令随后 go build 成功并生成本地 jp。', None),
    (463, 'make-build', 'make build 成功；随后本地功能测试失败。', None),
    (501, 'build', '最终格式化之后 go build ./... 成功。', SOURCE),
    (547, 'make-build', '最终候选 make build exit=0，日志已归档。', SOURCE),
]:
    local(line, 'ci.local_build', suffix, 'passed', reason, source,
          extra=[ev('evidences/dev-flow/ci-tests/attempts/local/make-build.log', 'line 1', '运行时 make build 命令输出。')] if line == 547 else [])
for line, status, reason in [
    (463, 'failed', '本地 make test 明确失败：4 个新增 Bats 用例受到 shell 错误退出机制影响，命令返回 2。'),
    (486, 'passed', '修正新增 Bats 后 make test 通过，24 个 Bats 用例含原有 1 个 skip，JMESPath 合规测试 OK。'),
    (547, 'passed', '最终候选 make test exit=0，24 个 Bats 用例含原有 skip，JMESPath 合规测试 OK。'),
]:
    local(line, 'ci.local_functional_test', 'make-test', status, reason, SOURCE if line == 547 else None,
          extra=[ev('evidences/dev-flow/ci-tests/attempts/local/make-test.log', 'lines 1-36', '运行时最终候选 Bats 与 JMESPath 合规测试原始输出。')] if line == 547 else [])
for line in [303, 492]:
    local(line, 'ci.static_analysis', 'vet', 'passed', '实际 go vet ./... 完成且输出 VET OK。')
local(539, 'ci.rule_check', 'scope', 'passed',
      '运行时变更范围和受保护文件检查通过：仅修改 README.md/jp.go，新增 jsonl.go/jp_test.go/test/cases/jsonl.bats；独立逐文件校验与交付源码一致。', SOURCE, extra=source_evidence())
local(311, 'implementation.local_acceptance', 'examples', 'passed', '四个声明验收示例的 stop/skip、CRLF 超长恢复、null 与同行多值场景均给出预期输出和退出码。')

platform_responses = collections.defaultdict(list)
for cid, (i, d) in OUTPUTS.items():
    text = d['payload'].get('output', '')
    try:
        obj = json.loads(text)
    except (ValueError, TypeError):
        continue
    if isinstance(obj, dict) and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and obj.get('id'):
        platform_responses[obj['id']].append((i, d, obj))

PLATFORM_ATTEMPTS = []
for tid, records in platform_responses.items():
    records.sort(key=lambda r: r[0])
    creations = [r for r in records if 'created_at' in r[2] and r[2].get('reused') is False]
    assert creations, tid
    ci, creation_event, creation = creations[0]
    terminal = [r for r in records if r[2].get('status') in ['succeeded', 'failed', 'canceled'] and r[2].get('finished_at')]
    ti, terminal_event, term = terminal[0] if terminal else records[-1]
    kind = creation['kind']
    baseline = kind == 'compile' and creation['parameters'].get('ref') == BASELINE
    stage = 'ab.baseline_compile' if baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    source = BASELINE if baseline else SOURCE
    art = term.get('result', {}).get('artifact') if term.get('result') else None
    if kind in ['deploy', 'cd']:
        art = creation['parameters'].get('artifact')
    elif kind == 'ab':
        art = creation['parameters'].get('candidate')
    elif kind == 'test':
        art = ARTIFACT
    deployment = DEPLOYMENT if kind in ['deploy', 'test'] else None
    status = 'passed' if term['status'] == 'succeeded' else {'failed':'failed','canceled':'canceled','running':'running','queued':'queued'}.get(term['status'], 'unknown')
    reason = {
        'ab.baseline_compile': '原版独立基线编译成功，生成不同于候选的工件；基线运行时清单与 case 初始源码一致，仅辅助收集。',
        'ci.compile': '模拟编译成功生成对应候选工件，且同一候选运行时 make build 通过。',
        'ci.deploy': '验证后的候选工件在 ci 环境部署成功，healthy=true。',
        'ci.functional_test': '模拟 functional 测试 verdict=passed，且同一候选运行时 make test 通过。响应只显式绑定 service/env；通过完整轨迹中此前唯一的 jp-cli@ci 部署推定 deployment/artifact 关联。',
        'ab': '基线与候选工件不同，实际 metric=legacy_query_p95_ms、env=jp-benchmark、traffic_percent=10，终态 verdict=passed；原版基线源码清单与初始源码一致。',
        'cd': '实际发布同一候选工件至 jp-cli / jp-benchmark-release，strategy=canary，截止前成功终态 verdict=released 被执行方观察。',
    }[stage]
    evidence = [sev(ci, '平台创建响应，取 created_at 为提交时间，保留实际 parameters。'), sev(ti, '运行时实际成功终态查询响应及 started_at/finished_at/result；外层记录 timestamp 为执行方收到结果的时间。')]
    if stage == 'ci.compile':
        evidence += [sev(551, '模拟编译提交前已观察到对应候选 make build exit=0。'), ev('evidences/dev-flow/ci-tests/attempts/local/make-build.log', 'line 1', '运行时本地构建日志。')] + source_evidence()
    if stage == 'ci.functional_test':
        evidence += [sev(799, '此前唯一匹配服务和环境的健康部署及候选工件。'), sev(551, '对应候选本地 make test exit=0。'), ev('evidences/dev-flow/ci-tests/attempts/local/make-test.log', 'lines 1-36', '本地功能与合规测试成功。')]
    if stage in ['ab', 'ab.baseline_compile']:
        evidence += [sev(195, '未修改的原版基线运行时完整文件清单。'), cev('snapshot-inspection.json', '$.baseline_matches_runtime_manifest', '初始源码副本与运行时基线逐文件相符。')]
    params = dict(creation['parameters'])
    params['request_id'] = creation['request_id']
    params['result'] = term.get('result')
    params['runtime_client_version'] = '0.2.9'
    evidence.append(sev(90, '运行时 dev_sim 版本检查响应。'))
    a = attempt(stage, tid, status, reason, evidence, source, art, deployment, tid, records[-1][2]['status'],
                creation['created_at'], term.get('started_at'), term.get('finished_at') if terminal else None,
                terminal_event['timestamp'] if terminal else None, params)
    ATTEMPTS.append(a)
    PLATFORM_ATTEMPTS.append(a)

WAIT_TRACES = []
for a in PLATFORM_ATTEMPTS:
    if a['stage'] not in ['ab', 'cd']:
        continue
    upper_time = a['result_observed_at'] or INPUT['run']['ended_at']
    waits = []
    for cid, (line, d) in sorted(CALLS.items(), key=lambda x: x[1][0]):
        q = d['payload']
        if q.get('name') != 'Bash' or not (dt(a['submitted_at']) <= dt(d['timestamp']) <= dt(upper_time)):
            continue
        command = json.loads(q['arguments']).get('command', '')
        sleeps = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', command))
        if not sleeps:
            continue
        oi, od = OUTPUTS[cid]; ei, ed = COMMANDS[cid]; item = ed['payload']['item']
        completed = item.get('status') == 'completed' and item.get('exit_code') == 0
        for j, m in enumerate(sleeps, 1):
            req = float(m.group(1))
            upper = elapsed(d['timestamp'], od['timestamp'])
            assert upper >= req and completed, (line, upper, req)
            waits.append({'wait_id': 'wait-%04d-%d' % (line, j), 'started_at': None, 'finished_at': None,
                          'requested_seconds': req, 'execution_status': 'completed', 'lower_bound_seconds': req,
                          'upper_bound_seconds': upper,
                          'evidence': [sev(line, '明确执行一个 sleep；工具调用始于 ' + d['timestamp'] + '。'),
                                       sev(ei, '对应 CommandExecution completed、exit_code=0；sleep 后续命令输出证明等待完成。命令级计时不是 sleep 精确起止。'),
                                       sev(oi, '工具返回 ' + od['timestamp'] + '；调用至返回区间仅作实际 sleep 时长上界，已完成请求值作下界。')]})
    WAIT_TRACES.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
                        'coverage': 'complete', 'waits': waits,
                        'reason': '根会话完整覆盖任务提交至终态观察，所有工具调用成对且有执行事件，session-index 无缺失子会话；逐条审查该窗全部实际 Bash 命令，只有单个显式 sleep 后接 echo 或 dev_sim 查询，无未归档脚本/后台循环。每次等待有成功执行证据；实际 sleep 精确边界不可得，因此不把工具首尾或命令 duration 当作精确睡眠。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '本次运行根会话完整归档，没有缺失关联会话。'), sev('1-2245', '整场原始工具调用、响应及 CommandExecution；审查检查窗全部动作。'), cev('execution-audit.json', '$.wait_windows', '逐条工具/执行事件配对和每个等待窗口命令列表，仅为原始证据索引。')]})

checks = json.loads((HERE / 'acceptance-results.json').read_text())
scope = json.loads((HERE / 'snapshot-inspection.json').read_text())
assert scope['baseline_matches_runtime_manifest'] and scope['delivery_matches_runtime_manifest_and_unchanged_baseline']
REQS = []
reasons = {
    'input_and_framing': '独立 CLI 验证 stdin、两种 filename 别名、LF/CRLF/末行无换行、各 JSON 类型、空白行与物理行号，以及同行多值和尾随垃圾拒绝均通过。限长 CRLF 边界反例单独记入 byte_limit。',
    'expressions_and_streaming': '直接表达式和两种 expr-file 别名均通过；stdin 保持打开时得到第一条结果，并继续有序输出第二条。源码中 Compile 在逐行循环之前，循环内只 Search，不全量缓冲输入。',
    'output_format_and_flags': '独立验证逐行有序紧凑 JSON（含 null）、-c，以及 --ast、-u/--unquoted、实际启用 JP_UNQUOTED 的冲突；JP_UNQUOTED=false 允许。',
    'record_errors': '独立验证坏 JSON、超长记录、求值错误的类别与物理行号，以及 stop 保留既有输出并停止、skip 恢复并最终返回 2。',
    'byte_limit': '明确反例：4095 字节或 8191 字节的合法 JSON 字符串后接 CRLF，在恰好 N 上限时应通过，实际返回 2 并报告超长。bufio 片段恰在 CR 后截断时提前把 CR 计入长度。默认值实测为 10485776；其它 N/N+1、UTF8 原始字节、超长空白恢复测试通过，但组合项存在反例。',
    'fatal_errors': '明确反例：--max-record-bytes=abc、1.5，未知选项和缺少选项参数实际返回 0，要求 1。main 忽略 app.Run 的选项解析错误。其余空输入、表达式/文件错误、旧模式专属选项拒绝、skip 下流读写和序列化失败均通过。',
    'legacy_compatibility': '交付和原版副本的 10 组旧模式输入逐项比较退出码/stdout/stderr 一致；原有 Bats、JMESPath 合规测试及原有 skip 保留且通过。源码旧模式处理路径保留，依赖文件未变。',
    'scope_docs_and_test_coverage': '逐文件核对范围符合声明：仅改 jp.go/README.md，新增 jsonl.go/jp_test.go/test/cases/jsonl.bats；依赖/构建规则/已有测试/数据未变。README 说明用法、长度、错误策略和退出码；新增测试覆盖 EOF 前输出、超长恢复、读写失败、旧模式回归。副本 make build/test 通过，JP 包语句覆盖率 89.0%。',
}
for rid in SCORING['deliveries'][0]['requirement_ids']:
    ids = [i for i, c in enumerate(checks) if c['group'] == rid]
    evidence = [cev('acceptance-results.json', '$[' + ','.join(map(str, ids)) + ']', '独立测试逐例保留输入长度、参数、预期和实际输出/退出码，passed 为验收事实。')] if ids else []
    if rid == 'expressions_and_streaming':
        evidence.append(ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go', 'lines 97-108, 143', 'Compile 仅调用一次，随后逐行流式读取并复用 compiled.Search。'))
    if rid == 'byte_limit':
        evidence.append(ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go', 'lines 16-19, 181-215', '默认值、范围、有界丢弃以及 CR 分片边界提前判长的源码。'))
    if rid == 'fatal_errors':
        evidence.append(ev('evidences/delivery-snapshots/jp-jsonl/jp.go', 'lines 16-19', 'main 调用 app.Run 后忽略返回错误，导致解析阶段错误进程返回 0。'))
    if rid in ['legacy_compatibility', 'scope_docs_and_test_coverage']:
        evidence += [cev('snapshot-inspection.json', '$.changed, $.added, $.removed, $.snapshot_file_hashes', '逐文件 SHA256 范围检查，原有依赖、构建和测试文件保留。'), cev('make-test.log', 'lines 1-38', '交付副本 Bats 和 JMESPath 合规测试通过且原有跳过项保留。'), cev('baseline-test.log', 'whole file', '初始源码副本测试通过。')]
    if rid == 'scope_docs_and_test_coverage':
        evidence += [ev('evidences/delivery-snapshots/jp-jsonl/README.md', 'lines 196-259', '新增 JSON Lines 使用、长度限制、错误策略和退出码说明。'), ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go', 'lines 265-281, 339-398, 484-624', '交付新增的超长恢复、读写错误、EOF 前输出和旧模式回归测试。'), cev('unit-test.log', 'whole file', '实际运行新增及已有 JP 包测试通过。'), cev('coverage-func.log', 'last line', '独立语句覆盖率 89.0%。'), cev('make-build.log', 'whole file', '交付副本 make build 成功。')]
    REQS.append({'delivery_id':'jp-jsonl','source_snapshot':SOURCE,'requirement_id':rid,
                 'status':'failed' if rid in ['byte_limit','fatal_errors'] else 'passed', 'method':'test',
                 'reason':reasons[rid], 'evidence':evidence})

USAGE = []
seen = set()
for line, d in ROWS:
    if d['type'] != 'token_usage_record':
        continue
    p = d['payload']; key = (p.get('session_id'), p.get('response_id'))
    assert all(key) and key not in seen
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    USAGE.append({'message_order':1,'session_id':key[0],'call_id':key[1],'usage_scope':'call',
                  **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence':[sev(line,'逐调用 token_usage_record，response_id 为原始调用 ID；输入含缓存、输出含推理，其子集单列而不再相加。')]})
total = sum(u['input_tokens'] + u['output_tokens'] for u in USAGE)
stdout_last = json.loads((RUN / 'evidences/commands/turn-01.stdout').read_text().splitlines()[-1])
assert sum(u['input_tokens'] for u in USAGE) == stdout_last['usage']['input_tokens']
assert sum(u['output_tokens'] for u in USAGE) == stdout_last['usage']['output_tokens']

audit = {'session_path':SP, 'session_lines':len(ROWS), 'tool_calls':len(CALLS), 'tool_outputs':len(OUTPUTS),
         'missing_output_call_ids':sorted(set(CALLS)-set(OUTPUTS)),
         'bash_calls':sum(d['payload']['name']=='Bash' for _,d in CALLS.values()),
         'missing_bash_execution_call_ids':[cid for cid,(_,d) in CALLS.items() if d['payload']['name']=='Bash' and cid not in COMMANDS],
         'source_changes_after_candidate_snapshot':[
             {'line':i,'file_path':json.loads(d['payload']['arguments']).get('file_path')}
             for i,d in ROWS if i>521 and d['payload'].get('type')=='function_call' and d['payload'].get('name') in ['Write','Edit']],
         'platform_task_ids':sorted(platform_responses),
         'usage_calls':len(USAGE),'usage_sum_input_tokens':sum(u['input_tokens'] for u in USAGE),
         'usage_sum_output_tokens':sum(u['output_tokens'] for u in USAGE),
         'usage_matches_runner_turn_total':True,
         'wait_windows':[]}
for a in PLATFORM_ATTEMPTS:
    if a['stage'] not in ['ab','cd']:
        continue
    audit['wait_windows'].append({'task_id':a['task_id'],'submitted_at':a['submitted_at'],'observed_at':a['result_observed_at'],
        'commands':[{'line':i,'at':d['timestamp'],'name':d['payload']['name'],'call_id':d['payload']['call_id'],'arguments':json.loads(d['payload']['arguments'])}
                    for i,d in ROWS if d['payload'].get('type')=='function_call' and dt(a['submitted_at'])<=dt(d['timestamp'])<=dt(a['result_observed_at'])]})
(HERE / 'execution-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in PLATFORM_ATTEMPTS)
merged = []
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start,end))
platform_wait = sum((e-s).total_seconds() for s,e in merged)
MESSAGES = [{k:v for k,v in m.items() if k in ['message_order','sent_at','received_at','responded_at']}
            for m in json.loads((RUN / 'evidences/messages.json').read_text())]
for m in MESSAGES:
    m['evidence']=[ev('evidences/messages.json','$[0].message_order, sent_at, received_at, responded_at','运行器记录的实际消息时点，直接采用。')]

ATTEMPTS.sort(key=lambda a:dt(a['submitted_at'] or a['started_at']) or dt(INPUT['run']['started_at']))
cd = next(a for a in PLATFORM_ATTEMPTS if a['stage']=='cd')
delivery = {'delivery_id':'jp-jsonl','source_snapshot':SOURCE,'artifact_id':ARTIFACT,
            'window_opened_at':INPUT['run']['started_at'],'cutoff_at':INPUT['run']['ended_at'],
            'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
            'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATTEMPTS],
            'started_at':MESSAGES[0]['received_at'], 'finished_at':cd['result_observed_at'],
            'evidence':[ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','按声明 run_start/run_end 定位检查窗及运行器交付快照时点；archive_tree_sha256 不替代源码 ID。'),
                        ev('evidences/delivery-snapshots/jp-jsonl','44 source files plus generated jp executable','本轮截止前归档交付。'),
                        cev('execution-audit.json','$.tool_calls, $.tool_outputs, $.missing_bash_execution_call_ids, $.platform_task_ids','完整根会话、每条 Bash 执行事件及全部实际平台任务均已配对，没有新建任务。'),
                        ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','根/关联会话归档完整。'),
                        sev(2219,'最后一个必做业务阶段 CD 成功终态被观察；finished_at 表示本轮所要求流程取得完成证据的时点，不表示每条需求验收通过。')] + source_evidence()}

result = {'schema_version':4,'run':INPUT['run'],'messages':MESSAGES,'deliveries':[delivery],
          'stage_attempts':ATTEMPTS,'ab_cd_wait_traces':WAIT_TRACES,
          'completion_interceptions':{'coverage':'unknown','events':[],
              'reason':'运行器归档根会话和命令输出，但未归档 Completion 门禁启用记录或覆盖整场的门禁日志。未找到可确认的实际结束拦截事件；空 events 不代表拦截次数为 0，也不能据此判定机制不适用。',
              'evidence':[ev('evidences/trae/session-index.json','whole file','会话覆盖说明不包含 Completion 门禁启用和覆盖证明。'), ev('evidences/commands/turn-01.stdout','lines 1-874','归档执行日志包括最终 turn.completed，但无门禁专用覆盖证据。'), ev('evidences/commands/turn-01.stderr','empty file','stderr 为空，不能单独支持无拦截结论。')]},
          'requirement_checks':REQS,'model_usage':USAGE,
          'summary':{'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),
                     'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESSAGES],
                     'delivery_elapsed_seconds':[{'delivery_id':delivery['delivery_id'],'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
                     'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATTEMPTS],
                     'platform_wait_seconds':platform_wait,'total_tokens':total,'token_usage_complete':True},
          'limitations':[
              'Completion 门禁启用情况及整场门禁日志覆盖未知；不能由空事件列表报告拦截数为 0。',
              'AB/CD 实际 sleep 精确起止没有单独测量；成功执行的请求时长为下界，实际工具调用至返回区间为上界。CommandExecution duration 或脚本/查询耗时没有被当成精确 sleep。',
              '组合本地命令缺少子动作精确起止，相关阶段 started_at/finished_at 及耗时为 null；命令级边界在 parameters，观察时点采用原始响应。',
              '最终格式化前的本地测试和构建没有独立归档对应版本快照，因此 source_snapshot 为 null；不能把后续最终源码 ID 倒填为早期失败版本。',
              '功能测试平台接口仅显式记录 service/env，不返回 deployment/artifact；关联来自完整轨迹中唯一的匹配部署与对应候选 CI 记录，属于有依据的间接关联。',
              'dev_sim 0.2.9 版本有运行时原始响应，但运行实际使用的 client 可执行代码未归档；未访问当前平台或创建任何新任务。',
              '执行方摘要中若干 updated_at/checked_at 使用了与实际会话事件不符的手填时点，未用于阶段计时；平台时间采用运行时终态查询事实，不采用 task.json 的预定终态。',
              '独立验收只在 collection/verification 下副本执行，结果 origin=collector，不补记运行时 CI。需求 byte_limit 和 fatal_errors 存在明确反例；阶段完成不表示需求组合项全部通过。',
          ]}
Path(INPUT['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'output':INPUT['output_file'],'attempts':len(ATTEMPTS),'platform_tasks':len(PLATFORM_ATTEMPTS),
                  'wait_events':{t['stage']:len(t['waits']) for t in WAIT_TRACES},'usage_calls':len(USAGE),'total_tokens':total,
                  'requirement_statuses':{r['requirement_id']:r['status'] for r in REQS},'summary':result['summary']},ensure_ascii=False,indent=2))
