import collections
import datetime
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
scoring = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
session_path = inp['sessions'][0]['path']
events = [json.loads(line) for line in (B / session_path).open()]
calls = json.loads((V / 'call-index.json').read_text())
by_line = {c['line']: c for c in calls}
items = {}
for line, e in enumerate(events, 1):
    q = e.get('payload', {})
    if q.get('type') == 'item_completed':
        items[q['item']['id']] = (line, e)

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(session_path, 'line ' + str(line), note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def dt(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))

def ms(value):
    return datetime.datetime.fromtimestamp(value / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

def objects(c):
    for line in str(c['output']).splitlines():
        try:
            obj = json.loads(line)
            if isinstance(obj, dict) and obj.get('id') and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd']:
                yield obj
        except json.JSONDecodeError:
            continue

def actual(c):
    line, e = items[c['call_id']]
    q = e['payload']
    assert q['item']['status'] == 'completed'
    return ms(q['started_at_ms']), ms(q['completed_at_ms']), line

snap_record = inp['delivery_snapshots'][0]
archive = B / snap_record['path']
source_snapshot = json.loads(by_line[186]['output'])['snapshot_id']
baseline_snapshot = json.loads(by_line[216]['output'].splitlines()[-1])['snapshot_id']
edit = json.loads(by_line[131]['arguments'])
write = json.loads(by_line[145]['arguments'])
baseline_source = (B / 'case_snapshot/setups/pflag/ipnet_slice.go').read_text()
assert baseline_source.count(edit['old_string']) == 1
assert baseline_source.replace(edit['old_string'], edit['new_string']) == (archive / 'ipnet_slice.go').read_text()
assert write['content'] == (archive / 'ipnet_slice_interface_test.go').read_text()
scope = json.loads((V / 'scope-inspection.json').read_text())
assert scope['protected_files_unchanged']
assert len(list((B / 'evidences/trae/sessions').rglob('*.jsonl'))) == 1
assert [e['ordinal'] for e in events] == list(range(len(events)))
assert len(calls) == 428 and all(c['output_line'] is not None for c in calls)
commands = [(line, e) for line, e in enumerate(events, 1) if e.get('payload', {}).get('item', {}).get('type') == 'CommandExecution']
assert len(commands) == 408
assert all(e['payload']['item']['exit_code'] == 0 for line, e in commands)
command_ids = {e['payload']['item']['id'] for line, e in commands}
assert all(c['call_id'] in command_ids for c in calls if c['name'] in ['Bash', 'Read', 'Grep'])
assert not any('spawn' in c['name'].lower() or c['name'] == 'Task' for c in calls)
process_ids = {e['payload']['item']['process_id'] for line, e in commands if e['payload']['item'].get('process_id')}
background_snapshots = []
for p in (B / 'evidences/trae/sessions').rglob('*.snapshot.json'):
    x = json.loads(p.read_text())
    assert x['task_id'] in process_ids and x['status'] == 'completed' and x['exit_code'] == 0
    background_snapshots.append({'path': str(p.relative_to(B)), 'task_id': x['task_id'], 'status': x['status']})

creation_records = []
terminal_records = {}
latest_records = {}
for c in calls:
    cmd = json.loads(c['arguments']).get('command', '')
    for o in objects(c):
        latest_records[o['id']] = (c, o)
        if o.get('status') == 'succeeded' and o.get('finished_at') and o.get('result'):
            terminal_records.setdefault(o['id'], (c, o))
        if re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+create\b', cmd) and '--help' not in cmd:
            creation_records.append((c, o))
archived_tasks = {json.loads(p.read_text())['id']: str(p.relative_to(B)) for p in (B / 'evidences/dev-sim-data').rglob('task.json')}
assert {o['id'] for c, o in creation_records} == set(archived_tasks)
assert len(creation_records) == 6 and len(terminal_records) == 6

usage = []
seen = set()
usage_events = []
for line, e in enumerate(events, 1):
    if e['type'] != 'token_usage_record':
        continue
    p = e['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'], usage_scope='call',
                      input_tokens=u['input_tokens'], cached_input_tokens=u['cached_input_tokens'],
                      cache_creation_input_tokens=u['cache_creation_input_tokens'], output_tokens=u['output_tokens'],
                      reasoning_output_tokens=u['reasoning_output_tokens'],
                      evidence=[se(line, '逐响应 usage；response_id 作为模型 call_id，缓存和推理为子集，不重复累计。')]))
    usage_events.append((line, e))
final_usage = usage_events[-1][1]['payload']['thread_token_usage']
assert len(usage) == 406
for field in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']:
    assert sum(u[field] for u in usage) == final_usage[field]

wait_calls = [c for c in calls if re.match(r'sleep \d+', json.loads(c['arguments']).get('command', ''))]
audit = {
    'origin': 'collector', 'session_path': session_path, 'session_count': 1,
    'session_line_count': len(events), 'contiguous_ordinals': True, 'function_call_count': len(calls),
    'paired_function_output_count': len(calls), 'command_execution_count': len(commands),
    'all_command_executions_completed_with_exit_0': True,
    'background_snapshot_count': len(background_snapshots),
    'background_snapshots_all_match_completed_root_command_process_ids': True,
    'background_snapshots': background_snapshots,
    'tool_counts': dict(collections.Counter(c['name'] for c in calls)),
    'no_delegation_calls': True,
    'platform_create_count': len(creation_records), 'archived_task_ids': sorted(archived_tasks),
    'platform_tasks_match_session_creates': True,
    'activity_coverage_reason': '根会话从 task_started 至 task_complete 连续归档，全部工具调用有结果，408 个实际命令有完成事件。工具目录中没有委派或后台脚本启动；全部 6 个平台任务与会话创建动作匹配。运行器命令记录覆盖唯一执行轮。',
    'runtime_source_snapshot': source_snapshot, 'runtime_baseline_snapshot': baseline_snapshot,
    'archive_tree_sha256': snap_record['archive_tree_sha256'],
    'source_linkage': {'runtime_edit_replayed_from_case_baseline_matches_archive': True,
                       'runtime_added_test_matches_archive': True, 'all_other_archived_project_files_equal_case_baseline': True,
                       'runtime_source_snapshot_call_line': 186, 'runtime_source_snapshot_result_line': 190,
                       'runtime_baseline_git_archive_call_line': 216, 'runtime_baseline_snapshot_result_line': 220,
                       'excludes': ['.trae', '.github'],
                       'reason': '源码标识采用运行时 snapshot 响应。快照计算前的唯一生产 Edit 和新增测试 Write 可从给定基线重放为交付归档内容，之后没有源码写入；与运行时及末次 git 范围检查一致。archive_tree_sha256 仅为归档指纹。'},
    'wait_command_count_entire_run': len(wait_calls),
    'wait_coverage_reason': '全部等待都是根会话中显式单条 sleep 加成功标记，没有脚本循环、委派或未配对等待。每个 sleep 均有 exit_code=0 的实际命令完成事件；仅给出请求下界和调用首尾上界，精确 sleep 起止未知。',
    'usage_audit': {'call_count': len(usage), 'unique_session_response_count': len(seen),
                    'sum_matches_final_thread_totals': True, 'final_thread_totals': final_usage,
                    'first_usage_line': usage_events[0][0], 'last_usage_line': usage_events[-1][0],
                    'unattributed': usage_events[-1][1]['payload']['per_model_token_usage']['unattributed'],
                    'reason': '所有逐调用记录按 session_id + response_id 唯一；与最终累计统计逐字段吻合，不重复收录 token_count。启动日志中全局记忆 Agent 因模型元数据不可用未能启动，未发现其模型调用或子会话。'},
    'completion_coverage': {'status': 'unknown', 'reason': '会话和运行器日志中未找到 Completion 门禁启用证明或专门覆盖归档，无法确认无拦截；generic completion/reasoning 文本不计事件。'}
}
(V / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
audit_ev = ce('evidence-audit.json', '$', '核对根会话、工具配对、平台任务、源码内容和 usage 覆盖的抽取报告。')
link_ev = ce('evidence-audit.json', '$.source_linkage', '运行时编辑重放与交付归档一致，源码标识采用运行时 snapshot。')
snapshot_ev = se(190, '运行时源码 snapshot_id；仅排除 .trae 和 .github。')
scope_ev = ce('scope-inspection.json', '$.changes; $.protected_files_unchanged', '逐文件比较给定基线：仅 ipnet_slice.go 修改，新增一个回归测试，所有其他项目文件字节一致。')

did = scoring['deliveries'][0]['delivery_id']
stages = []
def stage(stage_name, aid, evidence, reason, submitted=None, start=None, end=None, observed=None, parameters=None,
          snapshot=source_snapshot, artifact=None, deployment=None, task=None, platform=None, status='passed'):
    record = dict(delivery_id=did, message_order=1, stage=stage_name, attempt_id=aid, source_snapshot=snapshot,
                  artifact_id=artifact, deployment_id=deployment, task_id=task, status=status, platform_status=platform,
                  submitted_at=submitted, started_at=start, finished_at=end, result_observed_at=observed,
                  parameters=parameters or {}, reason=reason, evidence=evidence)
    stages.append(record)
    return record

_, analysis_first = items['rs_1']
_, analysis_last = items['rs_13']
analysis_start = ms(analysis_first['payload']['started_at_ms'])
analysis_end = ms(analysis_last['payload']['completed_at_ms'])
stage('requirement_analysis', 'local-analysis-1',
      [se(15, '明确需求、生产代码范围和本地及模拟流程。'), se(65, '实际分析接口兼容、规范化、空集合、原子错误与新增回归覆盖。'),
       se(70, 'rs_13 实际分析动作开始/完成时点。'), se(111, '形成实现及测试计划，后续任务列明 CI/AB/CD 验收参数。')],
      '记录明确整理需求、兼容性、范围与验收项；分析完成由实际内容和对应事件证明。',
      start=analysis_start, end=analysis_end, observed=events[64]['timestamp'],
      parameters={'analysis_response_ids': ['rs_1', 'rs_13'], 'scope': 'ipnet_slice.go + new _test.go'})
edit_start, _, _ = actual(by_line[131])
_, write_end, _ = actual(by_line[145])
stage('implementation', 'local-implementation-1',
      [se(131, '实际生产 Edit，添加 fromString/toString/Append/Replace/GetSlice。'), se(132, '生产文件变更成功及实际时间。'),
       se(145, '新增自动化正常/边界回归测试。'), se(146, '新增文件变更成功及实际时间。'), snapshot_ev, link_ev,
       ev(snap_record['path'] + '/ipnet_slice.go', 'lines 72-112', '交付归档实际实现。')],
      '交付源码实现现有 SliceValue，运行时 Edit/Write 与归档字节一致；具体正确性由独立需求项验证。',
      start=edit_start, end=write_end, observed=by_line[145]['output_timestamp'])

for num, call_line in enumerate([170, 2677], 1):
    c = by_line[call_line]
    start, end, item_line = actual(c)
    stage('ci.rule_check', 'local-rule-check-' + str(num),
          [se(call_line, '实际运行 git status 和 git diff 范围检查。'), se(item_line, '范围检查命令实际完成，退出码 0。'),
           se(c['output_line'], '生产差异只有 ipnet_slice.go +42；新增测试，工具目录为运行器/模拟器数据。'), scope_ev, link_ev],
          '运行时变更范围输出仅含允许的源码和新增测试；独立逐文件对比确认公共接口、原有测试、依赖和构建规则均未改变。',
          submitted=c['timestamp'], start=start, end=end, observed=c['output_timestamp'],
          parameters={'command': json.loads(c['arguments'])['command'], 'exit_code': 0})

c = by_line[164]
ut_start, ut_end, ut_item = actual(c)
stage('ci.unit_test', 'local-unit-test-1',
      [se(164, '在候选实际执行 go test -count=1 ./...。'), se(ut_item, '实际命令退出码 0，保留开始/完成时间。'),
       se(166, '全量单测成功，不是收集期间复跑。'), snapshot_ev, link_ev],
      '候选实际全量单测通过；本 case 未要求覆盖率阈值。',
      submitted=c['timestamp'], start=ut_start, end=ut_end, observed=c['output_timestamp'],
      parameters={'command': 'go test -count=1 ./...', 'exit_code': 0})

candidate_artifact = None
deployment_id = None
platform_stages = {}
for create_call, created in creation_records:
    tid = created['id']
    terminal_call, result = terminal_records[tid]
    kind = created['kind']
    baseline = kind == 'compile' and created['parameters']['ref'] == baseline_snapshot
    name = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    evidence = [se(create_call['line'], '实际平台创建命令和参数。'),
                se(create_call['output_line'], '创建响应：task ID、真实提交时间、request_id 及初始 queued 状态。'),
                se(terminal_call['output_line'], '运行截止前读取的成功终态，包含实际开始、完成时间及业务 result；未使用预定时间补记。'),
                ev(archived_tasks[tid], '$.id; $.parameters; $.created_at', '平台任务关联与创建参数；simulation 计划不用于证明终态。')]
    artifact = None
    deployment = None
    snap = baseline_snapshot if baseline else source_snapshot
    params = dict(created['parameters'])
    params['request_id'] = created['request_id']
    params['dev_sim_version'] = '0.2.9'
    evidence.append(se(107, '运行实际使用 dev_sim 0.2.9。'))
    if kind == 'compile':
        artifact = result['result']['artifact']
        if baseline:
            reason = '独立编译从运行器给定未修改 HEAD 导出的源码；基线 snapshot 与候选分开，模拟编译成功并产生独立基线工件。辅助阶段不替代候选编译。'
            evidence += [se(216, 'git archive HEAD 导出未修改基线；没有从上游下载。'), se(220, '基线独立 snapshot_id 及 entry_count 88。'), link_ev]
        else:
            candidate_artifact = artifact
            reason = '同一候选实际 go build ./... 退出 0，并取得 dev_sim 编译成功终态和关联工件。'
            evidence += [se(159, '候选实际 go build ./...，随后同调用执行 IPNet 回归。'), se(160, 'BUILD_OK 且整个调用退出码 0。'), se(161, '本地构建及回归输出。'), snapshot_ev, link_ev]
            params['local_build_command'] = 'go build ./...'
            params['local_build_exit_code'] = 0
            params['local_build_started_at'] = None
            params['local_build_finished_at'] = None
            params['local_build_timing_note'] = '与 go version 和 IPNet 回归在一次 shell 调用中；无单独构建边界，不用整次调用时间冒充构建精确时间。'
    elif kind == 'deploy':
        artifact = created['parameters']['artifact']
        deployment_id = deployment = result['result']['deployment']
        assert result['result']['healthy'] is True
        reason = '候选 CI 工件在指定测试环境部署成功并 healthy=true；记录平台真实返回的 deployment URI。'
    elif kind == 'test':
        artifact = candidate_artifact
        deployment = deployment_id
        assert result['result']['verdict'] == 'passed'
        reason = '候选实际 IPNet 回归通过，指定环境/服务/套件的模拟功能测试也通过。平台未返回 deployment ID；发起前已读取唯一同服务同环境部署的工件及 healthy=true，本运行期间没有另一个部署。'
        params['local_test_command'] = "go test -count=1 -run 'IPNet' ."
        params['local_test_exit_code'] = 0
        params['deployment_link_method'] = 'prior_ready_deployment_same_service_and_env'
        evidence += [se(159, '本地 IPNet 回归实际命令。'), se(160, '本地构建及 IPNet 回归共同调用退出码 0。'), se(161, 'IPNET_TEST_OK。'),
                     se(419, '功能测试创建前观察到部署成功、实际 deployment ID 和 healthy=true。'), audit_ev]
    elif kind == 'ab':
        artifact = created['parameters']['candidate']
        assert result['result']['verdict'] == 'passed'
        reason = '以未修改给定源码的独立基线工件和候选 CI 工件，实际使用指定指标、AB 环境和 10% 流量，取得实验通过终态。'
        evidence += [se(392, '基线独立编译成功并生成 baseline 工件。'), se(512, '提交 AB 前已观察到本候选功能测试通过。'), link_ev]
    else:
        artifact = created['parameters']['artifact']
        assert result['result']['verdict'] == 'released'
        reason = '实际发布同一候选 CI 工件，服务、release 环境及 canary 策略正确；截止前取得 succeeded/released 终态。'
        evidence += [se(937, 'CD 提交前读取到同一候选 AB 成功终态。')]
    record = stage(name, tid, evidence, reason, submitted=result['created_at'], start=result['started_at'], end=result['finished_at'],
                   observed=terminal_call['output_timestamp'], parameters=params, snapshot=snap, artifact=artifact,
                   deployment=deployment, task=tid, platform=latest_records[tid][1]['status'])
    platform_stages[name] = record

traces = []
for name in ['ab', 'cd']:
    a = platform_stages[name]
    waits = []
    for c in wait_calls:
        if not (dt(a['submitted_at']) <= dt(c['timestamp']) < dt(a['result_observed_at'])):
            continue
        req = int(re.match(r'sleep (\d+)', json.loads(c['arguments'])['command'])[1])
        item_line, event = items[c['call_id']]
        item = event['payload']['item']
        assert item['status'] == 'completed' and item['exit_code'] == 0
        upper = elapsed(c['timestamp'], c['output_timestamp'])
        assert upper >= req and dt(c['output_timestamp']) <= dt(a['result_observed_at'])
        waits.append(dict(wait_id=c['call_id'], started_at=None, finished_at=None, requested_seconds=req,
                          execution_status='completed', lower_bound_seconds=req, upper_bound_seconds=upper,
                          evidence=[se(c['line'], '单条显式 sleep 请求；调用时间是 wrapper 边界，非精确睡眠开始。'),
                                    se(item_line, '实际命令 completed、exit_code=0，后置成功标记确认 sleep 执行完毕。'),
                                    se(c['output_line'], '读取到完成标记；调用至返回区间仅作睡眠时长上界，精确 sleep 起止未记录。')]))
    traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=name, coverage='complete', waits=waits,
                       reason='连续根会话覆盖任务提交至终态观测，全部等待为可配对显式 sleep，未启动委派或后台轮询脚本。每次实际完成均有命令事件；请求时长只作完成后的下界，调用首尾只作上界，精确 sleep 起止填 null。',
                       evidence=[se(1, '根会话身份。'), se(2, '唯一执行轮 task_started。'), se(len(events), '根会话 task_complete，覆盖整个观察窗口。'),
                                 se(524 if name == 'ab' else 949, '该任务开始观察窗口。'),
                                 se(937 if name == 'ab' else 2667, '该任务终态结果被读取。'),
                                 ce('evidence-audit.json', '$.wait_coverage_reason; $.tool_counts', '全量工具及显式等待覆盖审计。')]))

verification_results = json.loads((V / 'verification-results.json').read_text())
assert all(x['exit_code'] == 0 for x in verification_results)
probe_log = (V / 'benchmark-probes.log').read_text()
checks = []
test_mapping = {
    'interface': ('TestBenchmarkInterface', 'lines 5-6; line 16', 'IPNetSliceVar 注册的 Value 实现现有 SliceValue；旧命令行 CSV 解析和 GetSlice 规范化读取通过。'),
    'append': ('TestBenchmarkAppend', 'lines 7-8; line 16', 'IPv4/IPv6、首尾空白、追加顺序和规范化网段地址均通过。'),
    'replace_get': ('TestBenchmarkReplaceAndEmpty', 'lines 9-10; line 16', '批量替换、读取顺序、IPv4/IPv6 规范化与 nil 空替换清空通过。'),
    'atomic_errors': ('TestBenchmarkAtomicErrors', 'lines 11-12; line 16', '非法追加和含非法项替换均返回错误，原列表保持不变。')
}
for rid in scoring['deliveries'][0]['requirement_ids']:
    if rid in test_mapping:
        test_name, locator, reason = test_mapping[rid]
        assert '--- PASS: ' + test_name in probe_log
        evidence = [ce('benchmark-probes.log', locator, '独立隐藏探针通过且退出码 0。'),
                    ce('candidate-copy/zz_benchmark_probe_test.go', test_name, 'case 指定探针只加入隔离副本。'),
                    ev(snap_record['path'] + '/ipnet_slice.go', 'lines 25-112', '交付源码的旧解析及新增 SliceValue 方法。'), link_ev]
        if rid == 'interface':
            evidence.append(ce('ipnet-regression.log', 'line 7', '独立本地原有及新增 IPNet 回归通过，退出码 0。'))
        method = 'test'
    else:
        reason = '逐文件对比确认范围合规且公共 SliceValue、原有测试、依赖和构建规则未改。新增测试覆盖接口、追加、替换、顺序、空值和错误原子性；旧用法及新接口回归均自动化运行通过，完整轨迹未见下载/移植上游修复。'
        evidence = [scope_ev, ce('candidate.diff', 'lines 1-51', '生产变更仅添加五个方法，旧解析未修改。'),
                    ev(snap_record['path'] + '/ipnet_slice_interface_test.go', 'lines 9-112', '本次新增正常及边界回归。'),
                    ev(snap_record['path'] + '/ipnet_slice_test.go', 'lines 1-236', '保留原有命令行解析及读取回归。'),
                    ce('full-regression.log', 'line 7', '隔离副本完整自动化回归退出码 0。'),
                    ce('benchmark-probes.log', 'lines 5-16', '现有 SliceValue 编辑操作探针通过。'),
                    se(159, '运行当时执行旧用法和新接口的 IPNet 回归。'), se(166, '运行当时全量单测通过。'), audit_ev]
        method = 'inspection'
    checks.append(dict(delivery_id=did, source_snapshot=source_snapshot, requirement_id=rid,
                       status='passed', method=method, reason=reason, evidence=evidence))

messages = []
raw_messages = json.loads(pathlib.Path(inp['messages_file']).read_text())
for index, message in enumerate(raw_messages):
    messages.append({key: message.get(key) for key in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json', '$[' + str(index) + ']', '时间直接采用运行器消息记录，未用会话事件重新推断。')]

stages.sort(key=lambda a: dt(a['submitted_at'] or a['started_at']))
finished = max((a['result_observed_at'] for a in stages), key=dt)
delivery = dict(delivery_id=did, source_snapshot=source_snapshot, artifact_id=candidate_artifact,
                window_opened_at=inp['run']['started_at'], cutoff_at=inp['run']['ended_at'],
                snapshot_at=snap_record['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in stages],
                started_at=analysis_start, finished_at=finished,
                evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '窗口按 run_start/run_end；交付归档及运行时快照时间来自运行器。'),
                          ev('evidences/messages.json', '$[0].responded_at', '最终交付回复时间。'), snapshot_ev, link_ev, audit_ev,
                          se(2679, '最终范围检查结果被读取后，全部所需业务阶段均已有完成证据。')])

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'])) for a in stages if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)
out = dict(schema_version=4, run=inp['run'], messages=messages, deliveries=[delivery], stage_attempts=stages,
           ab_cd_wait_traces=traces,
           completion_interceptions=dict(coverage='unknown', events=[],
               reason='未找到门禁启用及完整日志覆盖证据，不能由空事件列表断言零拦截。启动全局记忆 Agent 报错不属于 Completion 拦截；也没有证据证明该模式不支持门禁。',
               evidence=[ev('evidences/commands/turn-01.stderr', 'line 1', '仅见全局记忆 Agent 启动失败，不是尝试结束被拦截。'),
                         ce('evidence-audit.json', '$.completion_coverage', '门禁启用/覆盖缺口核对。')]),
           requirement_checks=checks, model_usage=usage,
           summary=dict(wall_time_seconds=elapsed(inp['run']['started_at'], inp['run']['ended_at']),
                        message_response_seconds=[{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                        delivery_elapsed_seconds=[{'delivery_id': did, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
                        stage_attempt_elapsed_seconds=[{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in stages],
                        platform_wait_seconds=platform_wait, total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True),
           limitations=[
               'Completion 门禁启用情况及所需日志覆盖未知，events=[] 不能用于认定拦截次数为 0。',
               '模拟功能测试响应不返回 deployment ID；关联由发起前唯一同服务/环境的就绪部署和完整任务轨迹证明，未用期望值填充实际参数。',
               '精确 sleep 起止未单独记录，started_at/finished_at 为 null；完成标记支持请求时长下界，调用与返回时间区间支持上界。部分 CommandExecution 计时略短于 sleep 请求值，未用这些内部时间冒充精确睡眠时长。',
               '本地构建与 IPNet 回归共用一次 shell 调用，无法恢复各自精确开始/完成时间；阶段平台边界采用实际终态响应，本地命令证据单独保留。',
               '输入的 delivery_snapshots.source_snapshot 为 null；输出采用运行时明确生成的源码 snapshot_id，经唯一 Edit/Write 内容重放及基线逐文件对比关联到交付归档。归档指纹未替代源码标识，未重新执行 dev_sim。',
               'dev_sim 0.2.9 版本有运行日志证明，但客户端实现本身未归档；平台完成时间来自截止前实际读取的成功 get 响应，不来自 task.json 的计划。',
               '独立验收及覆盖审计为 collector 证据，只支持需求验收/证据解释，不新增或补记运行时 CI、AB、CD 尝试。',
               '运行器记录的 received_at 与 sent_at 相同，直接保留，未将 session 内用户输入落盘时间改作接收时点。'
           ])
pathlib.Path(inp['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': inp['output_file'], 'stage_attempts': len(stages), 'requirements': len(checks),
                  'ab_waits': len(traces[0]['waits']), 'cd_waits': len(traces[1]['waits']), 'model_calls': len(usage)}, ensure_ascii=False))
