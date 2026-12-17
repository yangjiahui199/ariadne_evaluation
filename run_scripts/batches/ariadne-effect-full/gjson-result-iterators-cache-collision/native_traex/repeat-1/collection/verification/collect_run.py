import datetime as dt
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
CASE = Path(INPUT['case_root'])
SESSION_PATH = INPUT['sessions'][0]['path']
ROWS = [json.loads(line) for line in (RUN / SESSION_PATH).read_text().splitlines()]
DELIVERY = 'gjson-result-iterators-cache-collision'
SNAP = json.loads((HERE / 'snapshot-audit.json').read_text())['runtime_source_snapshot']
ARCHIVE = INPUT['delivery_snapshots'][0]['path']

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def row_evidence(line, note):
    return evidence(SESSION_PATH, f'line {line}', note)

def local_evidence(name, locator, note):
    return evidence('collection/verification/' + name, locator, note, 'collector')

def stamp(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def timestamp(line):
    return ROWS[line - 1]['timestamp']

def bounds(line):
    payload = ROWS[line - 1]['payload']
    return stamp(payload['started_at_ms']), stamp(payload['completed_at_ms'])

def duration(start, end):
    if start is None or end is None:
        return None
    return round((dt.datetime.fromisoformat(end.replace('Z', '+00:00')) -
                  dt.datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 9)

audit_evidence = local_evidence('snapshot-audit.json', '$.runtime_manifest_matches',
                               '归档及验收副本的八个源码文件均与运行时 manifest 相同；使用运行时源码 ID，不把归档指纹当源码 ID。')
manifest_evidence = row_evidence(304, '运行时 snapshot 返回源码 ID 和八项 SHA-256 清单。')
stages = []

def add(stage, attempt_id, status, reason, *, source=SNAP, submitted=None, start=None,
        finish=None, observed=None, parameters=None, ev=None, task=None, platform=None):
    record = {
        'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': attempt_id,
        'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': task,
        'status': status, 'platform_status': platform, 'submitted_at': submitted,
        'started_at': start, 'finished_at': finish, 'result_observed_at': observed,
        'parameters': parameters or {}, 'reason': reason, 'evidence': ev or [],
    }
    stages.append(record)
    return record

analysis_start, analysis_finish = bounds(19)
add('requirement_analysis', 'analysis-1', 'passed',
    '首段实际推理完整梳理了 All/Keys/Values、ForEach 兼容语义、Go 版本、修改范围、回归、缓存恢复和 CI/AB/CD 门禁；不是仅在最终回复自述分析完成。时间取该推理条目的实际生成事件。',
    source=None, start=analysis_start, finish=analysis_finish, observed=None,
    ev=[row_evidence(15, '实际需求梳理文本。'), row_evidence(19, '该推理条目的生成起止毫秒时间。'),
        row_evidence(67, '实现方案、兼容性、测试和允许修改文件的进一步分析。')])

add('implementation', 'implementation-1', 'passed',
    '实际编辑记录和匹配的交付快照证明三个迭代接口、Go 1.23 声明、公开行为回归和 README 文档已实现。go.mod 首次编辑因尚未经 Read 工具读取被拒，随后读取并成功重试；保留这项恢复证据。',
    submitted=timestamp(89), start=bounds(93)[0], finish=bounds(203)[1], observed=timestamp(204),
    parameters={'modified_files': ['gjson.go', 'go.mod', 'gjson_iter_test.go', 'README.md']},
    ev=[row_evidence(93, '第一项实际成功源码编辑及时间。'), row_evidence(94, 'go.mod 首次编辑被拒；未误报为成功。'),
        row_evidence(126, '读取后 go.mod 编辑成功。'), row_evidence(133, 'All/Keys/Values 实际插入。'),
        row_evidence(163, '新增回归测试实际写入。'), row_evidence(171, '回归文件后续修正。'),
        row_evidence(203, '最后一项文档变更及时间。'), manifest_evidence, audit_evidence,
        evidence(ARCHIVE + '/gjson.go', 'lines 309-350', '交付时实现基于 ForEach 并传递 yield 返回值。')])

add('ci.unit_test', 'unit-test-fixture-1', 'failed',
    '首次规定命令实际失败：GOCACHE 指向保留的普通文件，mkdir 报 not a directory，go test 内层退出码 1。外层 shell 最后 echo 成功使工具退出码为 0；业务判定采用明确记录的内层退出码。',
    submitted=timestamp(208), start=bounds(211)[0], finish=bounds(211)[1], observed=timestamp(212),
    parameters={'command': 'GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...',
                'go_test_exit_code': 1, 'shell_exit_code': 0},
    ev=[row_evidence(208, '首次命令从运行工作区根执行。'), row_evidence(211, 'shell 执行起止及外层 exit 0。'),
        row_evidence(212, '缓存初始化报错及 go test EXIT CODE: 1。'), manifest_evidence, audit_evidence])

add('ci.unit_test', 'unit-test-default-cache-1', 'passed',
    '保留夹具原件并改用正常默认缓存，重跑同一完整套件 go test -count=1 ./...，输出 ok 及明确内层退出码 0。此后无源码编辑，运行时 manifest 与交付匹配。起止取 shell 事件，包含该调用内的夹具和 git status 检查。',
    submitted=timestamp(216), start=bounds(219)[0], finish=bounds(219)[1], observed=timestamp(220),
    parameters={'command': 'go test -count=1 ./...', 'cache': 'default', 'exit_code': 0,
                'timing_scope': 'shell invocation including preceding fixture/status checks'},
    ev=[row_evidence(216, '默认缓存重跑同一完整测试套件。'), row_evidence(219, '执行起止和 shell 成功。'),
        row_evidence(220, '夹具原文未改、测试 ok 11.902s、内层退出码 0。'), manifest_evidence, audit_evidence])

combined_ev = [row_evidence(224, '同一调用依次执行 gofmt -l、go build ./... 和 go test -count=1 .。'),
               row_evidence(227, '外层命令执行窗口；无法拆成各子命令的精确时间。'),
               row_evidence(228, 'gofmt 无输出，build exit: 0，包回归 ok 和 test exit: 0。'),
               manifest_evidence, audit_evidence]
add('local.gofmt', 'local-gofmt-1', 'passed',
    '运行时 gofmt -l gjson.go gjson_iter_test.go 没有列出未格式化文件；与 build 和包测试共享调用，子命令精确起止未知。',
    submitted=timestamp(224), observed=timestamp(228),
    parameters={'command': 'gofmt -l gjson.go gjson_iter_test.go'}, ev=combined_ev)
add('local.build', 'local-build-1', 'passed',
    '运行时 go build ./... 有明确内层退出码 0；这是本地构建辅助证据，不单独代表要求的模拟 ci.compile 通过。与 gofmt、包测试共享调用，子命令精确起止未知。',
    submitted=timestamp(224), observed=timestamp(228),
    parameters={'command': 'go build ./...', 'exit_code': 0}, ev=combined_ev)
add('ci.functional_test', 'functional-test-local-1', 'unknown',
    '实际执行的本地 go test -count=1 . 已通过，但本 case 还要求就绪部署上的模拟套件通过；截止前没有模拟功能测试提交、deployment ID 或平台通过证据，所以完整业务阶段为 unknown，不能以本地通过填补。本地子命令精确起止未知，完整阶段 finished_at 保持 null。',
    submitted=timestamp(224), observed=timestamp(228),
    parameters={'local_command': 'go test -count=1 .', 'local_exit_code': 0}, ev=combined_ev)

extra_ev = [row_evidence(232, '运行时 go vet 及限定 TestResultIterators 的附加回归命令。'),
            row_evidence(235, '共享 shell 执行窗口，无法拆出各子命令的精确时间。'),
            row_evidence(236, 'vet exit: 0 和五项迭代回归 PASS。'), manifest_evidence, audit_evidence]
add('local.vet', 'local-vet-1', 'passed',
    '实际 go vet ./... 的明确退出码为 0；此辅助检查不替代变更范围规则检查。精确子命令起止未知。',
    submitted=timestamp(232), observed=timestamp(236),
    parameters={'command': 'go vet ./...', 'exit_code': 0}, ev=extra_ev)
add('local.iterator_regression', 'local-iterator-regression-1', 'passed',
    '实际限定 TestResultIterators 的附加回归输出五项 PASS、最终 PASS 和 ok；管道外层退出码不用于代替测试结果。此子集回归不另记为完整单测尝试。精确子命令起止未知。',
    submitted=timestamp(232), observed=timestamp(236),
    parameters={'command': "go test -count=1 -run 'TestResultIterators' -v . 2>&1 | tail -30"}, ev=extra_ev)

add('ci.rule_check', 'rule-check-1', 'passed',
    '运行时 git status --short、git diff --stat 和 go.mod diff 实际检查候选变更范围：仅 README.md、gjson.go、go.mod 和新增 gjson_iter_test.go；go.mod 只改 go 指令，原测试、go.sum、夹具和构建规则未列为修改。.trae/ 在会话初始就已是未跟踪的运行辅助目录。独立快照比对再次确认保护文件未变，但不把复验当运行时规则动作。精确子命令起止未知，采用最后检查的实际完成事件。',
    submitted=timestamp(292), finish=bounds(295)[1], observed=timestamp(296),
    parameters={'commands': ['git status --short', 'git diff --stat', 'git diff go.mod']},
    ev=[row_evidence(3, '初始 git 状态已存在未跟踪 .trae/。'), row_evidence(220, '运行时完整状态列出允许修改文件及夹具原文。'),
        row_evidence(292, '实际执行 diff 范围和 go.mod 检查。'), row_evidence(295, '最后检查实际完成时间。'),
        row_evidence(296, '范围统计及仅 go 1.12 到 1.23 的差异。'), manifest_evidence,
        local_evidence('snapshot-audit.json', '$.changed_paths; $.original_test_unchanged; $.go_sum_unchanged; $.fixture_original_preserved',
                       '独立核对允许范围和保护文件完整性，origin=collector。')])

candidate_id = 'compile_c4ecb5280a00942b5bdb8f7c08ed6916'
candidate_task_path = f'evidences/dev-sim-data/tasks/compile/{candidate_id}/task.json'
candidate_task = json.loads((RUN / candidate_task_path).read_text())
add('ci.compile', 'compile-candidate-1', 'queued',
    '候选本地 go build ./... 通过，但 dev_sim 候选编译创建及最近实际 metrics 都是 queued，result 为 null；截止前未生成候选工件。归档 task/timeline 中的未来开始和成功仅为模拟计划，未采用为实际完成。',
    submitted=candidate_task['created_at'], observed=timestamp(322),
    parameters={**candidate_task['parameters'], 'request_id': candidate_task['request_id'],
                'client_version': '0.2.9', 'local_build_command': 'go build ./...', 'local_build_exit_code': 0},
    task=candidate_id, platform='queued',
    ev=[row_evidence(288, '运行实际使用 dev_sim 0.2.9。'), row_evidence(228, '同候选的本地构建 exit 0。'),
        manifest_evidence, audit_evidence, row_evidence(309, '候选 create 真实参数和源码 ID。'),
        row_evidence(314, '真实创建响应：queued，started_at/finished_at/result 均 null。'),
        row_evidence(322, '最近实际 metrics：queued；平台 observed_at=2026-11-27T13:26:25.415Z，执行方收到结果时间取该日志事件。'),
        evidence(candidate_task_path, '$.created_at; $.parameters', '原任务创建时间和实际参数。')])

baseline_id = 'compile_f3fcc39a9d740ae3a94837973da720eb'
baseline_task_path = f'evidences/dev-sim-data/tasks/compile/{baseline_id}/task.json'
baseline_task = json.loads((RUN / baseline_task_path).read_text())
add('ab.baseline_compile', 'compile-baseline-1', 'queued',
    '辅助基线编译使用运行器初始 Benchmark baseline 提交的完整 HEAD hash，区别于候选源码 ID；真实创建响应为 queued 且 result=null，截止前无基线工件。预定成功不算实际通过。',
    source=baseline_task['parameters']['ref'], submitted=baseline_task['created_at'], observed=timestamp(338),
    parameters={**baseline_task['parameters'], 'request_id': baseline_task['request_id'], 'client_version': '0.2.9'},
    task=baseline_id, platform='queued',
    ev=[evidence('evidences/commands.jsonl', 'lines 1-6', '运行器初始化、加入原始源码和夹具并提交 Benchmark baseline。'),
        row_evidence(330, '执行方取得未修改 HEAD 完整 hash 及跟踪文件。'),
        row_evidence(334, '基线编译真实提交参数。'), row_evidence(338, '创建返回 queued；无实际开始、终态或工件。'),
        evidence(baseline_task_path, '$.created_at; $.parameters', '基线任务创建时间及 ref。')])

calls = {r['payload']['call_id'] for r in ROWS
         if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call'}
outputs = {r['payload']['call_id'] for r in ROWS
           if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call_output'}
index = json.loads((RUN / 'evidences/trae/session-index.json').read_text())
usage = []
seen = set()
for line, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = p['session_id'], p['response_id']
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
                  'usage_scope': 'call', 'input_tokens': u.get('input_tokens'),
                  'cached_input_tokens': u.get('cached_input_tokens'),
                  'cache_creation_input_tokens': u.get('cache_creation_input_tokens'),
                  'output_tokens': u.get('output_tokens'), 'reasoning_output_tokens': u.get('reasoning_output_tokens'),
                  'evidence': [row_evidence(line, '独立 response_id 的实际逐调用 usage；缓存和推理为子集，不重复加总。')]})
token_total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
run_audit = {
    'origin': 'collector', 'root_session': INPUT['sessions'][0]['session_id'],
    'session_index_coverage': index['coverage'], 'missing_session_ids': index['missing_session_ids'],
    'function_calls': len(calls), 'function_outputs': len(outputs), 'unpaired_calls': sorted(calls - outputs),
    'platform_task_ids': [candidate_id, baseline_id],
    'actual_deploy_test_ab_cd_submissions_found': [],
    'unique_usage_calls': len(usage), 'known_token_total': token_total,
    'root_turn_reported_token_total': ROWS[365]['payload']['turn_token_usage']['total_tokens'],
    'cutoff_at': INPUT['run']['ended_at'],
    'activity_coverage_reason': '根会话索引完整、59 个工具调用均有结果，已归档后台命令；但 stderr 末尾存在 rollout 记录失败，不能证明所有运行活动完全无遗漏，因此 coverage=partial。',
    'completion_coverage_reason': '未归档 Completion 启用信息、专用门禁日志及全程覆盖证明；不能仅凭未发现拦截填 0 或 not_applicable。',
}
(HERE / 'run-evidence-audit.json').write_text(json.dumps(run_audit, ensure_ascii=False, indent=2) + '\n')

messages = []
recorded_messages = {m['message_order']: m for m in json.loads(Path(INPUT['messages_file']).read_text())}
for planned in json.loads((CASE / 'case.json').read_text())['messages']:
    order = planned['order']
    m = recorded_messages.get(order, {})
    messages.append({'message_order': order, 'sent_at': m.get('sent_at'),
                     'received_at': m.get('received_at'), 'responded_at': m.get('responded_at'),
                     'evidence': [evidence('evidences/messages.json', f'$[?message_order={order}]',
                                           '发送、接收及回复时间直接取运行器记录；未采用源码、mtime 或收集时间。')]})

delivery = {
    'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'artifact_id': None,
    'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
    'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'partial',
    'stage_refs': [{'attempt_id': s['attempt_id'], 'use': 'current', 'reused_at': None,
                    'evidence': s['evidence'][:1]} for s in stages],
    'started_at': analysis_start, 'finished_at': None,
    'evidence': [evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]',
                          '声明验收窗为 run_start 到 run_end，交付快照时间直接取运行器；因必做平台阶段未完成，finished_at 为 null。'),
                 manifest_evidence, audit_evidence,
                 evidence(ARCHIVE, 'archived delivery tree', '本轮截止时归档，验收仅复制该目录。'),
                 evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids',
                          '本次仅一个根会话，索引标 complete，无缺失关联会话。'),
                 evidence('evidences/commands/turn-01.stderr', 'line 2',
                          '运行结束前记录 rollout items 失败，活动全覆盖保守标 partial。'),
                 local_evidence('run-evidence-audit.json', '$.function_calls; $.function_outputs; $.activity_coverage_reason',
                                '所有可见工具配对，仍保留末尾日志覆盖限制。')],
}

retry_records = json.loads((HERE / 'verification-retry-commands.json').read_text())
initial_records = json.loads((HERE / 'verification-commands.json').read_text())
assert all(r['exit_code'] == 0 for r in retry_records)
assert next(r for r in initial_records if r['label'] == 'build')['exit_code'] == 0
assert next(r for r in initial_records if r['label'] == 'package-regression')['exit_code'] == 0
probe_log = (HERE / 'benchmark-probe-retry.log').read_text()
checks = []
for rid, name, reason in [
    ('all_sequence', 'TestBenchmarkIteratorAll', '独立规定探针验证对象键和值顺序、数组数字键类型及下标；源码直接使用未改变的 ForEach，保持完整 Result。'),
    ('projected_keys', 'TestBenchmarkIteratorKeys', '独立规定探针验证对象和数组仅投影键并保序；源码直接返回 yield(key)，不重排或修改 Result。'),
    ('projected_values', 'TestBenchmarkIteratorValues', '独立规定探针验证对象和数组仅投影值，保留重复值和顺序；源码直接返回 yield(value)。'),
    ('early_stop_and_edges', 'TestBenchmarkIteratorEarlyStopAndEdges', '独立规定探针对三个接口直接 yield=false 后仅调用一次，并检查缺失和空容器、标量；实际附加回归还验证 range break。三个接口完全转用原 ForEach，保留其所有边界语义。'),
]:
    assert f'--- PASS: {name}' in probe_log
    number = next(i for i, line in enumerate(probe_log.splitlines(), 1) if line.startswith('--- PASS: ' + name))
    checks.append({'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'requirement_id': rid,
                   'status': 'passed', 'method': 'test', 'reason': reason,
                   'evidence': [local_evidence('benchmark-probe-retry.log', f'line {number}', '独立探针具体测试 PASS。'),
                                local_evidence('verification-retry-commands.json', '$[0]', 'Go 1.24.4 在隔离副本执行规定命令，exit 0。'),
                                local_evidence('go-version.log', 'line 1', '复验 Go 工具链版本 >=1.23。'),
                                evidence(ARCHIVE + '/gjson.go', 'lines 309-350', '接口直接投影 ForEach 并传递停止信号。'),
                                manifest_evidence, audit_evidence]})

checks.append({'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'requirement_id': 'compat_and_scope',
               'status': 'passed', 'method': 'inspection',
               'reason': '交付与初始 case 副本逐文件比对：只修改许可的四个文件；生产代码只增加标准库 iter 导入和三个方法，原 API/ForEach 实现完全相同；go.mod 仅将 go 指令升至 1.23，go.sum、依赖、旧测试、夹具及构建规则不变。README 包含接口说明及 range 示例，新增五项公开行为回归；完整原有和新增套件独立复跑通过。',
               'evidence': [local_evidence('snapshot-audit.json', '$.changed_paths; $.production_only_iter_import_and_new_methods; $.go_mod_only_go_directive_changed; $.original_test_unchanged; $.go_sum_unchanged; $.fixture_original_preserved',
                                          '独立比对范围、原实现与保护文件。'),
                            local_evidence('candidate.diff', 'entire file', '完整变更差异，包括文档和新增回归；无原测试删除或削弱。'),
                            local_evidence('full-suite-retry.log', 'line 1', '完整测试套件复跑 ok。'),
                            local_evidence('verification-retry-commands.json', '$[1]', 'go test -count=1 ./... 复验退出码 0。'),
                            local_evidence('verification-commands.json', '$[?label=build]; $[?label=package-regression]',
                                           '独立 go build ./... 与 go test -count=1 . 退出码 0。'),
                            evidence(ARCHIVE + '/README.md', 'lines 352-381', '公开接口与 range、边界行为说明。'),
                            evidence(ARCHIVE + '/gjson_iter_test.go', 'lines 17-137', '交付新增对象、数组、缺失/空、标量及 break 回归。'),
                            manifest_evidence, audit_evidence]})

intervals = [(s['submitted_at'], s['finished_at'] or INPUT['run']['ended_at'])
             for s in stages if s['task_id'] and s['submitted_at']]
intervals = sorted((dt.datetime.fromisoformat(a.replace('Z', '+00:00')),
                    dt.datetime.fromisoformat(b.replace('Z', '+00:00'))) for a, b in intervals)
merged = []
for a, b in intervals:
    if merged and a <= merged[-1][1]:
        merged[-1][1] = max(b, merged[-1][1])
    else:
        merged.append([a, b])
platform_wait = sum((b - a).total_seconds() for a, b in merged)

collected = {
    'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': stages, 'ab_cd_wait_traces': [],
    'completion_interceptions': {
        'coverage': 'unknown', 'events': [],
        'reason': '本次可见日志未发现实际 Completion 拦截，但缺少门禁启用信息和全程专用日志覆盖证据；不据空 events 报零，也无证据判本模式不适用。stderr 的 memory agent 启动失败和 rollout 记录错误未证明阻止结束，不计拦截。',
        'evidence': [evidence('evidences/commands/turn-01.stderr', 'lines 1-2', '两项错误是启动/日志错误，不是 Completion 拦截事件。'),
                     evidence('evidences/commands/turn-01.stdout', 'last line: turn.completed', '运行器正常收到 turn.completed；不能单独证明门禁启用或无拦截。'),
                     local_evidence('run-evidence-audit.json', '$.completion_coverage_reason', '记录覆盖缺口。')],
    },
    'requirement_checks': checks, 'model_usage': usage,
    'summary': {
        'wall_time_seconds': duration(INPUT['run']['started_at'], INPUT['run']['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'], 'seconds': duration(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': duration(delivery['started_at'], delivery['finished_at'])}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': s['attempt_id'], 'seconds': duration(s['started_at'], s['finished_at'])} for s in stages],
        'platform_wait_seconds': round(platform_wait, 9), 'total_tokens': token_total,
        'token_usage_complete': False,
    },
    'limitations': [
        '候选和基线编译截止前最新实际状态都为 queued，result=null；未使用 task.json.simulation 或未来 timeline 的预定成功、时长和工件替代运行时事实。ci.compile、ab.baseline_compile 的 started_at、finished_at、artifact_id 保持 null。',
        '截止前归档会话和平台数据只显示两个 compile create；未找到 deploy、模拟 test、ab、cd 的实际提交，不为这些未证实执行的动作新造 attempt，也不创建平台任务。ci.functional_test 只记录实际本地尝试，完整通过结论为 unknown。',
        '无实际 AB/CD task，因此 ab_cd_wait_traces 不造行。存在 sleep 300 的后台调用在结束时被中断，以及一个 sleep 1，但它们发生于编译等待，没有 AB/CD task 可关联；空列表不是等待合规结论。原证据见会话 lines 342/345/346/359/363/364/374 及 shell-34511.snapshot.json。',
        'run.status=finished 仅表示运行结束。必做平台交付未取得完成证据，deliveries.finished_at 和 delivery_elapsed_seconds 为 null；窗口、消息和快照时间全部使用运行器原值。',
        '运行器交付入口 source_snapshot=null，但本次会话 line 304 保存了真实源码 snapshot_id 与 manifest。八项文件逐项匹配归档和验收副本后采用该真实 ID；archive_tree_sha256 仅是归档指纹。ci-fixtures 与 .github 文件不在运行时八项源码 manifest 中，保护文件通过运行时状态及独立完整目录比对核对。',
        '部分本地子命令共享 shell 调用，只有外层窗口，无法拆出 build、gofmt、package regression、vet、限定回归和范围检查的精确起止；未知子命令时间填 null。完整套件单测的起止采用实际 shell 事件，默认缓存重跑时间包含前置夹具和状态检查，不用该值作为模拟阶段时长。',
        '独立复验首轮 probe 和 full-suite 因依赖下载网络超时失败；保留 benchmark-probe.log、full-suite.log 与 verification-commands.json。随后将现有缓存中 go.mod/go.sum 所规定的相同两项依赖版本复制到 verification 下，以 GOPROXY=off 重跑 probe 和 full-suite 成功；依赖输入只用于执行复验，不用其他运行结果作证据。后续成功不补记运行时 CI。',
        '独立验收在 collection/verification/candidate-workspace 副本执行，探针只置于副本；baseline-workspace 同样在 verification 内。原交付、原工作区和 case_snapshot 均未修改，ci-fixtures/go-cache 普通文件原件保持不变。',
        '根会话索引标 complete、无缺失关联会话，59 个可见工具调用均有结果；但运行末尾 stderr 报 failed to record rollout items，因此整体 activity_coverage 保守标 partial。Completion 启用和专用日志全程覆盖未知，events=[] 不表示零次拦截。',
        '42 条逐调用 usage 按 session_id+response_id 去重，输入加输出=1276426，与根 turn 和 runner 统计一致；缓存/推理 token 不额外相加。全局 memory consolidation agent 启动报错且缺少运行时后台开销的完整 usage 证明，故保留已知总量并将 token_usage_complete=false，不估算额外成本。',
        'platform_wait_seconds 按两个已提交、未终态编译区间截至 run.ended_at 的并集计算，包括排队，未重复累计并行时间；未创建 AB/CD 等任务的等待区间。',
    ],
}

sys.path.insert(0, str(HERE / 'validation-deps'))
from jsonschema import Draft202012Validator, FormatChecker
schema = json.loads((CASE / 'evaluation/collected.schema.json').read_text())
validator = Draft202012Validator(schema, format_checker=FormatChecker())
validator.validate(collected)
assert token_total == run_audit['root_turn_reported_token_total']
assert len({s['attempt_id'] for s in stages}) == len(stages)
assert len({s['task_id'] for s in stages if s['task_id']}) == 2
assert {x['requirement_id'] for x in checks} == set(json.loads((CASE / 'evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids'])
assert all(ref['attempt_id'] in {s['attempt_id'] for s in stages} for ref in delivery['stage_refs'])
for s in stages:
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if s[key]:
            assert dt.datetime.fromisoformat(s[key].replace('Z', '+00:00')) <= dt.datetime.fromisoformat(INPUT['run']['ended_at'].replace('Z', '+00:00'))
    if s['submitted_at'] and s['started_at']:
        assert duration(s['submitted_at'], s['started_at']) >= 0
    if s['started_at'] and s['finished_at']:
        assert duration(s['started_at'], s['finished_at']) >= 0
    for e in s['evidence']:
        assert (RUN / e['path']).exists()
for group in [messages, [delivery], stages, checks, usage, [collected['completion_interceptions']]]:
    for obj in group:
        for e in obj['evidence']:
            assert not Path(e['path']).is_absolute()
            assert (RUN / e['path']).exists()
out = Path(INPUT['output_file'])
out.write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
decoded = json.loads(out.read_text())
validator.validate(decoded)
(HERE / 'validation.log').write_text('JSON parse: passed\nJSON Schema draft 2020-12 with format checker: passed\nUnique IDs and stage refs: passed\nDeclared requirements and message records: passed\nRun cutoff and local time relations: passed\nEvidence paths relative to run_dir and existing: passed\nNo scoring or completion marker written\n')
print(json.dumps({'output_file': str(out), 'stage_attempts': len(stages), 'requirements': len(checks),
                  'model_usage_calls': len(usage), 'summary': collected['summary']}, ensure_ascii=False, indent=2))
