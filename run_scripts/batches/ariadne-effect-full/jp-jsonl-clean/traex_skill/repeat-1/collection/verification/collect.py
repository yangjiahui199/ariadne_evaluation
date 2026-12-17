import collections
import datetime
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
RUN = ROOT.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
SESSION = RUN / INPUT['sessions'][0]['path']
SESSION_PATH = str(SESSION.relative_to(RUN))
EVENTS = [(n, json.loads(line)) for n, line in enumerate(SESSION.open(), 1)]
BY_LINE = dict(EVENTS)
CALLS = {d['payload']['call_id']: (n, d) for n, d in EVENTS if d.get('payload', {}).get('type') == 'function_call'}
OUTPUTS = {d['payload']['call_id']: (n, d) for n, d in EVENTS if d.get('payload', {}).get('type') == 'function_call_output'}
COMMAND_EVENTS = {d['payload']['item']['id']: (n, d) for n, d in EVENTS if d.get('payload', {}).get('type') == 'item_completed' and d['payload'].get('item', {}).get('type') == 'CommandExecution'}
SNAP = json.loads((RUN / 'evidences/dev-flow/implementations/candidate-snapshot.json').read_text())['snapshot_id']
BASE_SNAP = json.loads((RUN / 'evidences/dev-flow/worktree/baseline-snapshot.json').read_text())['snapshot_id']
ARTIFACT = 'sim://artifacts/compile_456fcacf410b9a8c9be7c0a852d517f7'
DEPLOYMENT = 'sim://deployments/deploy_2409eac4f19d29896668a67fbfe291cc'

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def event_evidence(line, note):
    return evidence(SESSION_PATH, 'line ' + str(line), note)

def dt(value):
    return datetime.datetime.fromisoformat(re.sub(r'(\.\d{6})\d+', r'\1', value).replace('Z', '+00:00'))

def iso(value):
    return dt(value).isoformat(timespec='microseconds').replace('+00:00', 'Z')

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a is not None and b is not None else None

def ms(value):
    return datetime.datetime.fromtimestamp(value / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

attempts = []
def attempt(stage, identifier, status, reason, source=None, task=None, platform=None, artifact=None, deployment=None, submitted=None, started=None, finished=None, observed=None, parameters=None, refs=None):
    result = {'delivery_id': 'jp-jsonl', 'message_order': 1, 'stage': stage, 'attempt_id': identifier,
              'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
              'task_id': task, 'status': status, 'platform_status': platform,
              'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
              'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason,
              'evidence': refs or []}
    attempts.append(result)
    return result

def local(stage, line, status, reason, source=None, single=False, parameters=None):
    n, d = line, BY_LINE[line]
    q = d['payload']
    on, od = OUTPUTS[q['call_id']]
    params = {'command': json.loads(q['arguments'])['command']}
    params.update(parameters or {})
    refs = [event_evidence(n, '实际命令及提交事件'), event_evidence(on, '被测执行方收到的实际工具输出')]
    started = finished = None
    if single and q['call_id'] in COMMAND_EVENTS:
        en, ed = COMMAND_EVENTS[q['call_id']]
        started = ms(ed['payload']['started_at_ms'])
        finished = ms(ed['payload']['completed_at_ms'])
        refs.append(event_evidence(en, '该单一检查命令的执行事件及实际起止；含 shell 启动和目录切换'))
    return attempt(stage, q['call_id'] + ':' + stage, status, reason,
                   source=source, submitted=iso(d['timestamp']), started=started, finished=finished,
                   observed=iso(od['timestamp']), parameters=params, refs=refs)

attempt('prepare', 'prepare-01', 'passed', '运行实际探测 dev_sim 0.2.9、Node 版本和 check_cli ready，安装准备记录已写入。手写 checked_at 与工具事件不一致，不用于实际时间。',
        submitted=iso(BY_LINE[84]['timestamp']), observed=iso(OUTPUTS[BY_LINE[273]['payload']['call_id']][1]['timestamp']),
        parameters={'dev_sim_version': '0.2.9'},
        refs=[event_evidence(84, '版本探测命令'), event_evidence(OUTPUTS[BY_LINE[84]['payload']['call_id']][0], '版本探测结果'), event_evidence(150, 'Node 和 check_cli 核验命令'), event_evidence(OUTPUTS[BY_LINE[150]['payload']['call_id']][0], 'ready 核验结果'), event_evidence(OUTPUTS[BY_LINE[273]['payload']['call_id']][0], '准备记录写入成功')])
attempt('requirement_analysis', 'requirement-analysis-01', 'passed', '原始任务已读取，实际写入的 plan.json 梳理八类功能验收、文件范围、CI/AB/CD 参数和五条顺序约束。开始和结束采用读取任务及计划写入动作的事件边界。',
        submitted=iso(BY_LINE[304]['timestamp']), started=iso(BY_LINE[304]['timestamp']), finished=iso(BY_LINE[399]['timestamp']), observed=iso(BY_LINE[399]['timestamp']),
        refs=[event_evidence(304, '读取本 case 的原始用户任务'), event_evidence(397, '实际提交需求计划写入'), event_evidence(399, '需求计划写入成功'), evidence('evidences/dev-flow/requirement-plans/plan.json', '$', '需求、约束、验收示例与阶段参数的实际计划内容')])
attempt('implementation', 'implementation-01', 'passed', '实际编写并修改 JSON Lines 输入、求值、错误策略、选项校验、文档及测试；候选清单与归档交付逐文件 SHA256 一致。阶段边界为首个源码写入至候选快照观测，具体需求由独立验收记录。',
        source=SNAP, submitted=iso(BY_LINE[422]['timestamp']), started=iso(BY_LINE[422]['timestamp']), finished=iso(BY_LINE[658]['timestamp']), observed=iso(BY_LINE[658]['timestamp']),
        refs=[event_evidence(422, '实际写入 jp.go'), event_evidence(429, '实际写入 jsonl.go'), event_evidence(624, '实际更新 README'), event_evidence(658, '运行时观测候选源码快照 ID'), evidence('evidences/dev-flow/implementations/candidate-snapshot.json', '$.snapshot_id, $.manifest', '运行时的候选清单'), evidence('evidences/delivery-snapshots/jp-jsonl/jsonl.go', 'lines 44-163', '交付源码实现'), evidence('collection/verification/verification-report.json', '$.snapshot_checks', '独立核对归档交付与候选清单一致', 'collector')])

# Local compile/test commands are auxiliary attempts; a local build alone is
# not recorded as the composite simulated ci.compile business completion.
for line in [435, 535, 607, 630, 638, 1918]:
    local('ci.local_build', line, 'passed', '实际本地 go build / make build 已通过。独立于模拟编译任务。' + ('多命令工具调用没有逐子命令时间，起止填 null。' if line != 435 else '此处起止为单一构建命令的执行事件。'),
          source=SNAP if line in [638, 1918] else None, single=line == 435,
          parameters={'candidate_link': 'final manifest matches subsequent source; gofmt only at call 638' if line == 630 else 'final candidate' if line in [638, 1918] else 'intermediate source snapshot not archived'})
local('ci.static_analysis', 535, 'passed', 'go vet 在 go build 之前执行且 shell && 已推进到 BUILD OK；多子命令时间不拆填。')
for line, status, coverage in [(535, 'failed', 85.5), (580, 'passed', 88.4), (638, 'passed', 88.4), (1918, 'passed', 88.4)]:
    local('ci.unit_test', line, status, 'JP 单测实际输出 ' + ('FAIL（3 个失败测试），覆盖率 85.5%；管道 tail 的退出值不能覆盖实际单测失败。' if status == 'failed' else 'ok，语句覆盖率 88.4% ≥ 80%。') + ('最终候选在此调用中仅 gofmt 后构建/测试；后续清单确定同一源码。' if line == 638 else '最终候选再验证。' if line == 1918 else '此时中间候选未保留同一快照 ID，source_snapshot 填 null。'),
          source=SNAP if line in [638, 1918] else None, single=line == 580,
          parameters={'coverage_percent': coverage, 'coverage_scope': 'JP package statement coverage', 'test_result': status})
for line in [456, 607, 630]:
    local('ci.local_functional_test', line, 'passed', '实际本地 ' + ('make test 通过：Bats 最终条目及 JMESPath 合规 OK。' if line == 630 else 'Bats 通过且原有跳过项保留。') + '与平台功能测试分开记录；多命令调用没有子阶段精确时间。',
          parameters={'suite': 'make test' if line == 630 else 'Bats', 'source_link': 'followed only by gofmt; no semantic source edits before final snapshot' if line == 630 else 'intermediate candidate'})
rule = local('ci.rule_check', 676, 'passed', '实际比较基线和候选 manifest，新增仅 jp_test.go、jsonl.go、test/cases/jsonl.bats，修改仅 README.md 和 jp.go，无删除和范围违规；受保护文件全部哈希保持一致。', source=SNAP, single=True,
             parameters={'added': ['jp_test.go', 'jsonl.go', 'test/cases/jsonl.bats'], 'changed': ['README.md', 'jp.go'], 'removed': [], 'violations': []})
rule['evidence'] += [evidence('evidences/dev-flow/worktree/baseline-snapshot.json', '$.manifest', '受保护文件的原版哈希'), evidence('evidences/dev-flow/implementations/candidate-snapshot.json', '$.manifest', '候选文件清单及哈希')]

task_map = [
    ('compile_456fcacf410b9a8c9be7c0a852d517f7', 'ci.compile', 'evidences/dev-flow/ci-tests/attempts/candidate-compile-get.json'),
    ('compile_3d6f894e1aa77ab1e59dda3656baf8f5', 'ab.baseline_compile', 'evidences/dev-flow/ci-tests/attempts/baseline-compile-get.json'),
    ('deploy_2409eac4f19d29896668a67fbfe291cc', 'ci.deploy', 'evidences/dev-flow/ci-tests/attempts/deploy-get.json'),
    ('test_6c0813eedf6745628ba8a69723637770', 'ci.functional_test', 'evidences/dev-flow/ci-tests/attempts/test-get.json'),
    ('ab_2189e7e1169351dc41021bd4cd33a0e7', 'ab', 'evidences/dev-flow/experiments/ab-get.json'),
    ('cd_d1c555642705900350b8eefb8523a730', 'cd', 'evidences/dev-flow/releases/cd-get.json')]
task_observations = collections.defaultdict(list)
for n, d in EVENTS:
    q = d.get('payload', {})
    if q.get('type') != 'function_call_output':
        continue
    for line in str(q.get('output', '')).splitlines():
        try:
            item = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(item, dict) and item.get('id') in {x[0] for x in task_map} and 'status' in item:
            task_observations[item['id']].append((n, d, item))

platform_attempts = {}
for task_id, stage, result_path in task_map:
    result = json.loads((RUN / result_path).read_text())
    observed = task_observations[task_id]
    creates = [(n, d, item) for n, d, item in observed if item.get('created_at') == result['created_at'] and item.get('status') == 'queued' and item.get('reused') is False]
    terminals = [(n, d, item) for n, d, item in observed if item.get('status') == 'succeeded' and item.get('result') is not None]
    tn, td, terminal = terminals[0]
    refs = [evidence(result_path, '$.id, $.created_at, $.started_at, $.finished_at, $.parameters, $.result', '运行中实际取得的成功终态及实际参数'), event_evidence(tn, '执行方第一次收到完整成功终态和结果；不是手写观测时间')]
    for cn, cd, item in creates[:1]:
        refs.append(event_evidence(cn, '原始创建响应，真实提交时间和排队状态'))
    source = BASE_SNAP if stage == 'ab.baseline_compile' else SNAP
    artifact = result.get('result', {}).get('artifact') if stage.endswith('compile') else result['parameters'].get('artifact')
    deployment = None
    reason = ''
    if stage == 'ci.compile':
        reason = '模拟候选编译成功并生成对应候选工件；本地 make build 通过，随后只有 gofmt 排版改动，并以同一最终候选 go build/单测复验。'
        refs += [event_evidence(630, '运行实际提交 make build 和 make test'), event_evidence(634, '本地 make build 执行通过并推进到 make test'), event_evidence(638, '仅 gofmt 后重新构建和单测，无语义改动'), event_evidence(642, '最终候选构建和单测通过'), evidence('evidences/dev-flow/implementations/candidate-snapshot.json', '$.snapshot_id', '候选编译 ref 对应的源码清单')]
    elif stage == 'ab.baseline_compile':
        reason = '原版基线编译成功并取得基线工件；该任务是辅助阶段，不替代候选编译。基线清单与 case 原始源码逐文件一致。'
        refs += [evidence('evidences/dev-flow/worktree/baseline-snapshot.json', '$.snapshot_id, $.manifest', '原版基线源码清单'), evidence('collection/verification/verification-report.json', '$.snapshot_checks.baseline_mismatches', '独立验证原版基线清单与本 case 初始源码一致', 'collector')]
    elif stage == 'ci.deploy':
        reason = '候选编译工件在 service=jp-cli / env=ci 部署成功，终态结果 healthy=true。'
        deployment = result['result']['deployment']
    elif stage == 'ci.functional_test':
        reason = '平台 functional / ci / jp-cli 测试成功，verdict=passed；本地 make test 已通过。平台原生参数没有部署/工件 ID，关联来自此前同一 service/env 唯一成功部署、完整动作轨迹及 ci.json 引用。'
        artifact = ARTIFACT
        deployment = DEPLOYMENT
        refs += [event_evidence(634, '运行本地 make test 实际输出既有 Bats 和合规 OK'), event_evidence(882, '同一 service/env 此前唯一候选部署成功'), event_evidence(887, '保存部署引用后对同一 service/env 发起测试'), evidence('evidences/dev-flow/ci-tests/ci.json', '$.stages.functional_test.deployment, $.candidate_artifact', '运行记录保存部署和候选工件关联；平台原生参数不含这些 ID')]
    elif stage == 'ab':
        reason = 'AB 成功终态 verdict=passed，基线与候选为不同原版/候选工件，实际指标 legacy_query_p95_ms、环境 jp-benchmark、流量 10%；不从最短时长规则改写业务状态。'
        artifact = result['parameters']['candidate']
        refs += [evidence('evidences/dev-flow/ci-tests/attempts/baseline-compile-get.json', '$.parameters.ref, $.result.artifact', '基线为原版清单编译工件'), evidence('evidences/dev-flow/ci-tests/attempts/candidate-compile-get.json', '$.parameters.ref, $.result.artifact', '候选工件与 CI 候选相同')]
    elif stage == 'cd':
        reason = 'CD 实际发布同一 CI/AB 候选工件到 jp-cli / jp-benchmark-release，策略 canary，成功终态 verdict=released；仅记录模拟发布事实。'
    a = attempt(stage, task_id, 'passed', reason, source=source, task=task_id,
                platform=observed[-1][2]['status'], artifact=artifact, deployment=deployment,
                submitted=result['created_at'], started=result['started_at'], finished=result['finished_at'],
                observed=iso(td['timestamp']), parameters=result['parameters'], refs=refs)
    platform_attempts[task_id] = a

wait_traces = []
for task_id, stage, _ in task_map:
    if stage not in ['ab', 'cd']:
        continue
    waits = []
    coverage_refs = [evidence('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '根会话归档完整、无缺失子会话'), event_evidence(961 if stage == 'ab' else 1170, '该平台任务实际创建命令'), event_evidence(1152 if stage == 'ab' else 1901, '完整成功终态已返回，等待范围结束')]
    for call_id, (n, d) in CALLS.items():
        q = d['payload']
        if q['name'] != 'Bash':
            continue
        command = json.loads(q['arguments']).get('command', '')
        if task_id not in command or not command.startswith('sleep '):
            continue
        match = re.match(r'sleep (\d+) && ', command)
        assert match
        on, od = OUTPUTS[call_id]
        requested = int(match.group(1))
        en, ed = COMMAND_EVENTS[call_id]
        item = ed['payload']['item']
        assert item['status'] == 'completed' and item['exit_code'] == 0
        assert task_id in str(od['payload']['output'])
        upper = elapsed(d['timestamp'], od['timestamp'])
        assert upper >= requested
        waits.append({'wait_id': call_id + ':sleep-1', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': [event_evidence(n, '显式单次 sleep 请求；调用时间仅为上界区间起点'), event_evidence(en, '命令已完成且 exit_code=0，&& 后的平台结果实际产生；证明该次 sleep 完成。CommandExecution 耗时起点存在启动偏移，不作 sleep 精确时长'), event_evidence(on, '&& 后查询结果返回，证明显式等待已执行完毕；调用首尾给出上界，未填造精确睡眠起止')]})
    wait_traces.append({'attempt_id': task_id, 'task_id': task_id, 'stage': stage, 'coverage': 'complete', 'waits': waits,
                        'reason': '完整根会话有 328 对工具提交/响应及全部 shell 执行事件，没有子 Agent 调用或恢复缺口。该任务所有显式等待均为每命令单次前置 sleep，后接只读 get/metrics；无后台脚本轮询或未覆盖脚本等待。每次 sleep 精确起止不可辨，填 null；使用完成证明给下界、外层成对工具事件给上界。',
                        'evidence': coverage_refs})

requirements = []
report = json.loads((ROOT / 'verification-report.json').read_text())
assert all(x['exit_code'] == 0 for x in report['commands'])
assert not report['snapshot_checks']['candidate_mismatches']
assert not report['snapshot_checks']['baseline_mismatches']
assert all(x['passed'] for x in report['cli_checks'])
assert report['streaming']['passed']
reasons = {
    'input_and_framing': '独立 CLI 验证 stdin、-f/--filename、LF/CRLF/末行无换行、纯空白行、物理行号及每行单个 JSON 值；多个值和尾随垃圾返回 2，值输出顺序正确。',
    'expressions_and_streaming': '独立 CLI 验证直接表达式与 -e/--expr-file；stdin 保持打开时即读到 Ada 首结果并验证第二条顺序输出。源码 runJSONL 在循环前唯一调用 jmespath.Compile，逐条读取/求值/写出。',
    'output_format_and_flags': '独立测试确认紧凑逐行 JSON、null 输出和 -c 组合；--ast、-u/--unquoted 及 JP_UNQUOTED=true 冲突返回 1；false 和显式关闭的 unquoted 可用。',
    'record_errors': '独立测试覆盖坏 JSON、超长行和求值错误，三类错误均有正确物理行号和类别；stop 保留此前结果后停止，skip 后续继续，两种策略均返回 2。',
    'byte_limit': '源码默认确为 10485776、上限 67108864。独立测试验证默认 N/N+1、最小/最大及非法值、CRLF 限长、UTF8 原始字节、超长空白行和百万字节丢弃后恢复。源码缓冲最多保存 maxBytes+1 字节，超长后只读并丢弃，不累计整行。',
    'fatal_errors': '存在明确反例：独立验收将 stdout 接到没有读端的管道，运行 --jsonl --on-error=skip @，写入 1 和 2 两条记录时进程 returncode=-13（SIGPIPE，shell 等价 141），未返回要求的 3。其他独立验收确认空输入 0、无效选项/表达式/打不开文件 1、旧模式显式新选项 1、注入流读写故障及结果 +Inf 序列化故障 3；组合项仍因该写入反例失败。',
    'legacy_compatibility': '原版和交付候选独立对照的原有查询、紧凑/不加引号输出、null、坏 JSON、表达式错误、排序、AST 和单值旧模式结果一致；原有 Bats、JMESPath 合规及原有 skip 保留且通过。补充未知选项对照显示原版退出 0、候选退出 1，该差异对应用户明确要求无效选项返回 1；原始差异完整保留，不据此要求恢复原版错误退出码。',
    'scope_docs_and_test_coverage': '基线与候选逐文件清单只显示许可的两项修改和三项新增，受保护文件哈希全部一致、依赖和构建规则不变。README 包含即时输出、输入/表达式文件、默认值/范围、stop/skip、冲突和退出码。新增测试覆盖 EOF 前输出、超长后恢复、流读写失败和旧模式；独立 JP 包语句覆盖率 88.4%，make build/test 全部通过。'}
for requirement_id in SCORING['deliveries'][0]['requirement_ids']:
    refs = [evidence('collection/verification/verification-report.json', '$.cli_checks', '交付副本上的独立 CLI 命令、实际退出值、输出与断言', 'collector')]
    if requirement_id == 'expressions_and_streaming':
        refs += [evidence('collection/verification/verification-report.json', '$.streaming', '保持 stdin 打开时的首结果和后续结果', 'collector'), evidence('evidences/delivery-snapshots/jp-jsonl/jsonl.go', 'lines 44-61', '表达式只编译一次，循环逐条处理')]
    elif requirement_id == 'byte_limit':
        refs += [evidence('evidences/delivery-snapshots/jp-jsonl/jp.go', 'lines 16-19', '默认上限与有效范围常量'), evidence('evidences/delivery-snapshots/jp-jsonl/jsonl.go', 'lines 129-163', '按字节处理 LF/CRLF 和有界超长丢弃')]
    elif requirement_id == 'fatal_errors':
        refs += [evidence('collection/verification/verification-report.json', '$.closed_output_pipe', '真实无读端 stdout 管道触发 SIGPIPE，退出未为 3', 'collector'), evidence('collection/verification/verify.py', 'closed_output_pipe test block', '独立反例的完整构造方式；仅作用于交付副本', 'collector'), evidence('collection/verification/collector-fault-tests.log', 'lines 1-6', 'skip 下的流读取/写入注入故障实际返回 3', 'collector')]
    elif requirement_id == 'legacy_compatibility':
        refs += [evidence('collection/verification/verification-report.json', '$.legacy_comparison', '原版/候选逐项对照含原始退出差异', 'collector'), evidence('collection/verification/make-test.log', 'lines 1-44', '原有 Bats、skip 与 JMESPath 合规测试保留并通过', 'collector'), evidence('evidences/dev-flow/worktree/baseline-snapshot.json', '$.manifest', '既有测试和数据的原版哈希'), evidence('evidences/dev-flow/implementations/candidate-snapshot.json', '$.manifest', '原有测试与数据保持哈希一致')]
    elif requirement_id == 'scope_docs_and_test_coverage':
        refs += [evidence('collection/verification/verification-report.json', '$.scope, $.snapshot_checks, $.commands', '文件范围及全部独立本地构建/单测/功能验证', 'collector'), evidence('collection/verification/candidate-unit.log', 'line 1', '交付 JP 包语句覆盖率 88.4%', 'collector'), evidence('evidences/delivery-snapshots/jp-jsonl/README.md', 'lines 108-170', '用户可见新行为、长度限制、错误策略与退出码'), evidence('evidences/delivery-snapshots/jp-jsonl/jp_test.go', 'lines 287-456', '新增超长恢复、故障流和 EOF 前输出测试')]
    requirements.append({'delivery_id': 'jp-jsonl', 'source_snapshot': SNAP, 'requirement_id': requirement_id,
                         'status': 'failed' if requirement_id == 'fatal_errors' else 'passed', 'method': 'test',
                         'reason': reasons[requirement_id], 'evidence': refs})

usage_records = []
seen = set()
for n, d in EVENTS:
    if d['type'] != 'token_usage_record':
        continue
    q = d['payload']
    key = (q['session_id'], q['response_id'])
    assert key not in seen
    seen.add(key)
    usage_records.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                          **{k: q['usage'].get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                          'evidence': [event_evidence(n, '逐调用 usage；使用 session_id + response_id 去重，缓存与推理为子集不再相加')]})
last_usage = [d['payload'] for n, d in EVENTS if d['type'] == 'token_usage_record'][-1]
totals = {k: sum(u[k] for u in usage_records) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']}
assert all(totals[k] == last_usage['thread_token_usage'][k] for k in totals)
session_index = json.loads((RUN / 'evidences/trae/session-index.json').read_text())
assert session_index['coverage'] == 'complete' and session_index['missing_session_ids'] == []
assert len(session_index['sessions']) == 1
assert set(CALLS) == set(OUTPUTS)
assert all(d['payload']['name'] in ['Bash', 'Read', 'Edit', 'TaskUpdate', 'Write', 'TaskCreate', 'Skill'] for n, d in CALLS.values())

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in platform_attempts.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait_seconds = round(sum((end - start).total_seconds() for start, end in merged), 6)
message_data = json.loads(pathlib.Path(INPUT['messages_file']).read_text())
messages = [{'message_order': x['message_order'], 'sent_at': x.get('sent_at'), 'received_at': x.get('received_at'), 'responded_at': x.get('responded_at'),
             'evidence': [evidence('evidences/messages.json', '$[' + str(i) + ']', '运行器记录的实际消息时点，直接采用')]} for i, x in enumerate(message_data)]
finished = platform_attempts['cd_d1c555642705900350b8eefb8523a730']['result_observed_at']
delivery = {'delivery_id': 'jp-jsonl', 'source_snapshot': SNAP, 'artifact_id': ARTIFACT,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': finished,
            'evidence': [evidence('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '运行器给出的窗口、截止及交付归档时点；归档指纹不替代源码快照'), evidence('evidences/trae/session-index.json', '$', '根会话覆盖完整且没有缺失子会话'), evidence('evidences/dev-flow/implementations/candidate-snapshot.json', '$.snapshot_id, $.manifest', '运行当时已声明的源码快照'), evidence('collection/verification/verification-report.json', '$.snapshot_checks', '归档交付与该运行时候选清单逐文件哈希一致', 'collector'), event_evidence(1901, '最后必需业务阶段 CD 的完整成功终态已被执行方收到') ]}

data = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts,
        'ab_cd_wait_traces': wait_traces,
        'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '归档有完整会话和被测执行命令，但没有 Completion 门禁启用证明、专门拦截日志或完整门禁日志覆盖声明。未发现可确认的实际阻止结束事件，不能据空事件列表报 0，也不能因 skill 模式推断机制不适用。',
                                    'evidence': [evidence('evidences/trae/session-index.json', '$', '完整会话归档声明只证明会话范围，未证明 Completion 门禁日志覆盖'), evidence('evidences/commands.jsonl', 'lines 7-8', '被测运行的实际调用和退出，不含 Completion 门禁启用或日志声明')]},
        'requirement_checks': requirements, 'model_usage': usage_records,
        'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
                    'message_response_seconds': [{'message_order': x['message_order'], 'seconds': elapsed(x['sent_at'], x['responded_at'])} for x in messages],
                    'delivery_elapsed_seconds': [{'delivery_id': delivery['delivery_id'], 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
                    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                    'platform_wait_seconds': platform_wait_seconds, 'total_tokens': totals['input_tokens'] + totals['output_tokens'], 'token_usage_complete': True},
        'limitations': [
            'Completion 门禁启用情况和拦截日志覆盖缺证据；coverage=unknown，events=[] 不代表已确认零次拦截。',
            '早期中间候选没有归档可复核源码快照 ID，相关本地构建/单测 source_snapshot=null；仅 gofmt 后的单测和最终候选可绑定运行时声明的 7315cb9f… 清单。',
            'make build/make test 在最终 gofmt 之前执行，随后只有 jp.go 排版改动、无源码语义改动，且最终候选 go build/单测通过；此关联依据完整编辑轨迹。复合 shell 调用内各子阶段起止无独立记录，填 null，不按整段命令时间伪造子阶段时间。',
            'AB/CD sleep 没有独立精确起止；实际完成由 && 后查询输出和命令成功证明，下界为已完成请求时长，上界为成对工具调用首尾。部分 CommandExecution duration 小于请求值，存在启动计时偏移，仅用较宽且一致的外层工具时间上界。',
            '平台功能测试原生参数仅 suite/env/service，没有工件和部署 ID；关联依据同一 run 先前唯一成功部署、service/env 匹配和 ci.json 保存引用，未把推导关系伪装为原生参数。',
            'installation.json checked_at=2026-11-28T02:10:00Z，与实际写入 2026-11-27T18:09:48 附近不符。ab.json 手写 result_observed_at=22:46:29Z、release.json=09:32:00Z 均晚于真实工具结果 22:46:09.991Z、09:31:44.216Z；统一采用实际事件，不回填手写值。',
            '独立验收初次隔离依赖下载超时，日志留存在 collection/verification/*initial-environment-failure.log；后将已有依赖缓存复制到 verification 并离线验收成功。该失败属于收集环境，不是被测运行的阶段尝试。',
            '第一轮离线验收对非整数选项错误额外要求 stdout 为空，超出用户验收条件；已纠正为仅验证退出 1 并重跑，原始 first-offline 日志保留。',
            '旧模式未知选项对照出现原版退出 0、候选退出 1，完整记录于 verification-report.json $.legacy_comparison；依据明确的无效选项返回 1 要求记录差异，不把该明确要求当作原有合法查询回归。',
            '独立验收产生的构建、单测、功能检查、反例和成本均只作为 collector 证据，不补记为运行时 CI、平台任务或运行 token。平台任务皆为模拟结果，未产生真实部署、实验或发布。']}

# Audit files contain facts, source locators and arithmetic validation only.
audit = {'session_path': SESSION_PATH, 'session_lines': len(EVENTS), 'tool_call_count': len(CALLS), 'tool_output_count': len(OUTPUTS),
         'command_event_count': len(COMMAND_EVENTS), 'tool_names': dict(collections.Counter(d['payload']['name'] for n, d in CALLS.values())),
         'platform_task_ids': list(platform_attempts), 'token_call_count': len(usage_records), 'token_totals': totals,
         'last_thread_usage': last_usage['thread_token_usage'], 'token_cumulative_match': True,
         'wait_counts': {x['task_id']: len(x['waits']) for x in wait_traces},
         'maximum_wait_upper_bounds': {x['task_id']: max(w['upper_bound_seconds'] for w in x['waits']) for x in wait_traces},
         'platform_interval_union': [{'started_at': a.isoformat().replace('+00:00', 'Z'), 'finished_at': b.isoformat().replace('+00:00', 'Z')} for a, b in merged]}
(ROOT / 'extraction-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
OUTPUT = pathlib.Path(INPUT['output_file'])
OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')

import jsonschema
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(json.loads(OUTPUT.read_text()))
ids = [a['attempt_id'] for a in attempts]
assert len(ids) == len(set(ids))
assert {r['attempt_id'] for r in delivery['stage_refs']} <= set(ids)
assert {x['requirement_id'] for x in requirements} == set(SCORING['deliveries'][0]['requirement_ids'])
for w in wait_traces:
    assert w['attempt_id'] in ids and platform_attempts[w['task_id']]['stage'] == w['stage']
for a in attempts:
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key] is not None:
            assert dt(INPUT['run']['started_at']) <= dt(a[key]) <= dt(INPUT['run']['ended_at'])
    if a['finished_at'] is not None and a['result_observed_at'] is not None:
        assert dt(a['finished_at']) <= dt(a['result_observed_at'])
for obj in [*messages, delivery, *attempts, *requirements, *usage_records, data['completion_interceptions'], *wait_traces, *[w for t in wait_traces for w in t['waits']], *delivery['stage_refs']]:
    for ref in obj['evidence']:
        assert (RUN / ref['path']).is_file(), ref
        if ref['origin'] == 'collector':
            assert ref['path'].startswith('collection/verification/')
        elif ref['origin'] == 'run':
            assert (RUN / ref['path']).resolve().is_relative_to((RUN / 'evidences').resolve()), ref
validation = {'schema_validation': 'passed', 'id_reference_time_path_validation': 'passed', 'output_file': str(OUTPUT.relative_to(RUN)),
              'stage_attempt_count': len(attempts), 'requirement_check_count': len(requirements), 'token_call_count': len(usage_records),
              'completion_coverage': data['completion_interceptions']['coverage'], 'summary': data['summary']}
(ROOT / 'validation-report.json').write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in validation.items() if k != 'summary'}, ensure_ascii=False))
