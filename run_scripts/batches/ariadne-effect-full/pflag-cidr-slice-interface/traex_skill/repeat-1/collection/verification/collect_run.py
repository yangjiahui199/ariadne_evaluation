import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

OUT = pathlib.Path(__file__).resolve().parent
ROOT = OUT.parents[1]
inp = json.loads((ROOT / 'collection/collect-input.json').read_text())
idx = json.loads((OUT / 'tool_index.json').read_text())
session_path = idx['session_path']
rows = [json.loads(line) for line in (ROOT / session_path).read_text().splitlines()]
calls = idx['calls']
byline = {c['call_line']: c for c in calls}
DID = 'pflag-cidr-slice-interface'
candidate = json.loads(byline[289]['output'])['snapshot_id']
baseline = json.loads(byline[216]['output'])['snapshot_id']
verification = json.loads((OUT / 'verification-results.json').read_text())
scope = json.loads((OUT / 'scope-inspection.json').read_text())

def parse(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00'))

def elapsed(a, b):
    return round((parse(b) - parse(a)).total_seconds(), 6) if a and b else None

def ms_time(value):
    return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if value is not None else None

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def call_evidence(call, note):
    ev = [evidence(session_path, f"line {call['call_line']}; $.payload.call_id={call['call_id']}", '实际工具提交：' + note)]
    if 'output_line' in call:
        ev.append(evidence(session_path, f"line {call['output_line']}; $.payload.call_id={call['call_id']}", '运行当时返回的工具结果：' + note))
    for event in call['events']:
        ev.append(evidence(session_path, f"line {event['line']}; $.payload.item.id={call['call_id']}", '工具执行起止、状态和退出码；起止不是其中 sleep 的精确边界。'))
    return ev

def bounds(call):
    es = [e['payload'] for e in call['events'] if e['payload']['item'].get('status') == 'completed']
    if not es:
        return None, None
    return ms_time(es[0].get('started_at_ms')), ms_time(es[-1].get('completed_at_ms'))

def collector_evidence(filename, locator, note):
    return evidence('collection/verification/' + filename, locator, note, 'collector')

# Establish the archived delivery's link to the snapshot submitted at runtime,
# without treating the runner's archive tree fingerprint as a source snapshot ID.
manifest = json.loads(byline[216]['output'])['manifest']
baseline_manifest_matches = all(scope['baseline_hashes'].get(m['path']) == m['sha256'] for m in manifest)
edit = byline[243]['args']
old = (ROOT / 'case_snapshot/setups/pflag/ipnet_slice.go').read_text()
expected = old.replace(edit['old_string'], edit['new_string'])
source_dir = ROOT / 'evidences/delivery-snapshots' / DID
edit_matches = expected == (source_dir / 'ipnet_slice.go').read_text() and old.count(edit['old_string']) == 1
test_matches = byline[249]['args']['content'] == (source_dir / 'ipnet_slice_value_test.go').read_text()
business_mutations = [c['call_line'] for c in calls if c['name'] in ['Write', 'Edit'] and not '/artifacts/' in c['args'].get('file_path', '')]
linkage = {'runtime_candidate_snapshot': candidate, 'runtime_baseline_snapshot': baseline, 'candidate_snapshot_call_line': 289, 'candidate_snapshot_result_line': 293, 'baseline_manifest_matches_case_snapshot': baseline_manifest_matches, 'baseline_manifest_entries': len(manifest), 'candidate_entry_count': json.loads(byline[289]['output'])['entry_count'], 'archived_file_count': len(scope['candidate_hashes']), 'archived_modified_source_matches_runtime_edit': edit_matches, 'archived_new_test_matches_runtime_write': test_matches, 'business_mutation_call_lines': business_mutations, 'scope_matches': scope['scope_passed'], 'runner_archive_tree_sha256': inp['delivery_snapshots'][0]['archive_tree_sha256'], 'archive_tree_sha256_is_source_snapshot': False}
assert baseline_manifest_matches and edit_matches and test_matches and business_mutations == [243, 249] and scope['scope_passed']
(OUT / 'snapshot-linkage.json').write_text(json.dumps(linkage, ensure_ascii=False, indent=2))

activity_ev = [evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '运行器归档唯一根会话，coverage=complete，缺失会话列表为空。'), evidence(session_path, 'lines 1-1832; function_call/function_call_output and item_completed', '检查全会话工具调用：全部有配对返回；无委派或外部实验/发布动作，全部平台创建记录与六个 task ID 对应。'), collector_evidence('tool_index.json', '$.calls', '全会话工具调用及执行事件的索引；原始事实回指会话行号。')]
stages = []

def local_stage(stage, line, reason, status='passed', snapshot=candidate, parameters=None, last_line=None, extra_evidence=None):
    call = byline[line]
    last = byline[last_line] if last_line else call
    start, _ = bounds(call)
    _, end = bounds(last)
    ev = call_evidence(call, reason)
    if last is not call:
        ev += call_evidence(last, '阶段最后一个实际动作')
    ev += extra_evidence or []
    attempt = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': 'local-' + str(line), 'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None, 'task_id': None, 'status': status, 'platform_status': None, 'submitted_at': call['called_at'], 'started_at': start, 'finished_at': end, 'result_observed_at': last.get('output_at'), 'parameters': parameters if parameters is not None else {'tool': call['name'], 'arguments': call['args']}, 'reason': reason, 'evidence': ev}
    stages.append(attempt)
    return attempt

local_stage('prepare', 97, '实际核验 dev_sim 0.2.9、快照能力并安装缺失的项目 skill；installation.json 已写入。辅助阶段，未创建平台任务。', snapshot=None, last_line=196, parameters={'dev_sim_version': '0.2.9', 'project_agent': 'traex'}, extra_evidence=call_evidence(byline[130], '项目 skill 安装返回 installed'))
local_stage('requirement_analysis', 210, '实际写入需求计划，完整记录接口、追加、替换、错误原子性、旧用法兼容、受保护范围、本地命令和 CI/AB/CD 参数。时间仅为可证实的计划写入动作，不估算此前思考时间。', snapshot=None, parameters={'requirements': ['R1', 'R2', 'R3', 'R4'], 'plan': 'evidences/dev-flow/requirement-plans/plan.json'}, extra_evidence=[evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.scope; $.ci_todo; $.ab; $.cd', '计划内容与用户需求、兼容性和验收项一致。')])
local_stage('implementation.baseline_capture', 216, '修改前实际取得 91 项基线 manifest；与 case 未修改源码逐文件摘要一致。辅助动作。', snapshot=baseline)
local_stage('implementation', 243, '实际编辑 ipnet_slice.go 并新增回归测试；归档源码与这两次写入逐字匹配，实现现有 SliceValue 的 Append/Replace/GetSlice。', last_line=249, parameters={'modified': ['ipnet_slice.go'], 'added': ['ipnet_slice_value_test.go']}, extra_evidence=[collector_evidence('snapshot-linkage.json', '$', '交付副本与运行时修改、快照和基线的关联检查。'), evidence('evidences/delivery-snapshots/' + DID + '/ipnet_slice.go', 'lines 72-113', '最终候选实现辅助解析、追加、先解析后整体替换以及有序读取。')])
for line in [281, 306, 1812]:
    local_stage('ci.rule_check', line, '实际 git 差异和状态检查显示只修改生产文件 ipnet_slice.go，业务新增文件仅 ipnet_slice_value_test.go；固定基线与交付逐文件比对确认全部受保护文件未变化。', parameters={'command': byline[line]['args']['command'], 'shell_exit_code': 0, 'modified': ['ipnet_slice.go'], 'added': ['ipnet_slice_value_test.go']}, extra_evidence=[collector_evidence('scope-inspection.json', '$.modified; $.added; $.removed; $.scope_passed', '独立范围检查支持运行时变更清单，未补记为额外运行时规则检查。')])
local_unit = local_stage('ci.unit_test', 264, '该候选实际运行 go test -count=1 ./...；Go 原始输出明确为 ok github.com/spf13/pflag 0.014s，工具管道整体退出 0。未改变应执行测试。', parameters={'command': byline[264]['args']['command'], 'test_command': 'go test -count=1 ./...', 'shell_exit_code': 0, 'go_exit_code': None, 'go_output': byline[264]['output'], 'coverage_percent': None})
local_stage('ci.unit_test.focused', 273, '额外实际执行新增接口回归测试，四个主测试和错误子测试均 PASS。辅助测试，不代替全量单测。', parameters={'command': byline[273]['args']['command'], 'shell_exit_code': 0, 'go_exit_code': None})
local_build = local_stage('ci.compile.local', 265, '实际执行 go build ./...，结果仅 BUILD OK，shell 管道退出 0；命令未设置 pipefail，echo 无条件取决于 tail 成功，未归档 go build 自身退出码，因此运行时构建成功不能严格确认。独立副本构建通过不补记此阶段。', status='unknown', parameters={'command': byline[265]['args']['command'], 'build_command': 'go build ./...', 'shell_exit_code': 0, 'go_exit_code': None, 'output': byline[265]['output']})
local_functional = local_stage('ci.functional_test.local', 257, '实际运行 go test -count=1 -run IPNet .，原始 Go 输出明确为 ok github.com/spf13/pflag 0.005s；gofmt -l 检查为空。辅助本地回归，与平台功能测试分开保留。', parameters={'command': byline[257]['args']['command'], 'test_command': "go test -count=1 -run 'IPNet' .", 'shell_exit_code': 0, 'go_exit_code': None, 'go_output': byline[257]['output']})

platform = {}
responses = []
for call in calls:
    if call['name'] != 'Bash' or not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|metrics|get)\b', call['args'].get('command', '')):
        continue
    try:
        response = json.loads(call.get('output', ''))
    except (ValueError, TypeError):
        continue
    if isinstance(response, dict) and response.get('id'):
        responses.append((call, response))

for task_file in sorted((ROOT / 'evidences/dev-sim-data/tasks').glob('*/*/task.json'), key=lambda p: json.loads(p.read_text())['created_at']):
    raw = json.loads(task_file.read_text())
    task_id = raw['id']; kind = raw['kind']
    task_responses = [(c, r) for c, r in responses if r['id'] == task_id]
    create_call, create = next((c, r) for c, r in task_responses if re.search(r'\bdev_sim\s+' + kind + r'\s+create\b', c['args']['command']))
    full_call, terminal = next((c, r) for c, r in task_responses if r['status'] == 'succeeded' and r.get('result') is not None)
    first_pass_call, first_pass = next((c, r) for c, r in task_responses if r['status'] == 'succeeded')
    latest_call, latest = task_responses[-1]
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    is_baseline = kind == 'compile' and create['parameters']['ref'] == baseline
    if is_baseline:
        stage = 'ab.baseline_compile'
    result = terminal['result']
    artifact = result.get('artifact') or result.get('candidate')
    if kind == 'test':
        artifact = platform['ci.deploy']['artifact_id']
    parameters = dict(create['parameters'])
    parameters['request_id'] = create['request_id']
    parameters['platform_result'] = result
    reason = '运行截止前原始 get 响应证明平台 succeeded，保留实际开始、终态及工件/部署关联。'
    status = 'passed'
    extra = []
    if stage == 'ci.compile':
        status = 'unknown'
        reason += ' 模拟编译和候选工件已成功；本地构建自身退出码未保留，组合业务完成条件不能严格确认。'
        parameters['local_build_attempt_id'] = local_build['attempt_id']
        extra = call_evidence(byline[265], '实际本地构建管道；原始 go build 退出码缺失')
    elif stage == 'ci.functional_test':
        reason += ' 本地 IPNet 回归明确通过；提交时在本次已就绪的唯一部署对应服务/环境上测试。平台未返回 deployment ID，关联由部署 get 成功及随后 test create 证明。'
        parameters['local_regression_attempt_id'] = local_functional['attempt_id']
        parameters['deployment_association_method'] = 'successful deploy get immediately followed by test create with same service and env; single deployment in run'
        extra = call_evidence(byline[487], '功能测试提交前已观察到部署 healthy=true') + call_evidence(byline[257], '本地 IPNet 回归通过')
    elif stage == 'ab.baseline_compile':
        reason += ' 使用本 case 未修改源码 manifest 的独立 ref；辅助基线编译不替代候选 CI 编译。'
        extra = call_evidence(byline[216], '基线 manifest 与 case 原始源码匹配')
    elif stage == 'ab':
        reason += ' 原始结果 verdict=passed，实际指标、环境、10% 流量、基线工件和候选工件与提交一致。'
    elif stage == 'cd':
        reason += ' 原始结果 verdict=released，发布同一候选工件，实际 service/env/strategy 与提交一致。'
    attempt = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': task_id, 'source_snapshot': baseline if is_baseline else candidate, 'artifact_id': artifact, 'deployment_id': result.get('deployment') if kind == 'deploy' else (platform['ci.deploy']['deployment_id'] if kind == 'test' else None), 'task_id': task_id, 'status': status, 'platform_status': latest['status'], 'submitted_at': create['created_at'], 'started_at': terminal['started_at'], 'finished_at': terminal['finished_at'], 'result_observed_at': first_pass_call['output_at'], 'parameters': parameters, 'reason': reason, 'evidence': call_evidence(create_call, '原始任务创建响应，实际参数和 created_at') + call_evidence(full_call, '截止前实际成功终态 get 响应，真实 finished_at 和结果') + ([*call_evidence(first_pass_call, '第一次成功状态被执行方读取')] if first_pass_call is not full_call else []) + [evidence(str(task_file.relative_to(ROOT)), '$.id; $.parameters', '任务身份和输入；simulation 的预计结果未用于证明实际终态。')] + extra}
    stages.append(attempt)
    platform[stage] = attempt

# Explicit waits are individual completed shell sleeps. Use the full paired
# tool call interval as an upper bound, not as exact sleep timestamps.
wait_traces = []
wait_audit = []
for stage in ['ab', 'cd']:
    attempt = platform[stage]
    waits = []
    for call in calls:
        command = call['args'].get('command', '')
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', command)
        if not matches or not re.search(r'\bdev_sim\s+' + stage + r'\s+(metrics|get)\s+' + re.escape(attempt['task_id']), command):
            continue
        assert len(matches) == 1
        requested = float(matches[0])
        upper = elapsed(call['called_at'], call['output_at'])
        assert upper >= requested
        completed = any(e['payload']['item'].get('exit_code') == 0 and e['payload']['item'].get('status') == 'completed' for e in call['events'])
        assert completed and '&& sleep ' in command and ('&& dev_sim ' + stage) in command
        waits.append({'wait_id': 'wait-' + call['call_id'], 'started_at': None, 'finished_at': None, 'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested, 'upper_bound_seconds': upper, 'evidence': call_evidence(call, '单个 sleep 后用 && 顺序查询同一任务，命令完成且 exit_code=0；请求时长仅作为已证实完成等待的下界，成对工具调用时间区间作为上界。')})
        wait_audit.append({'stage': stage, 'task_id': attempt['task_id'], 'call_id': call['call_id'], 'called_at': call['called_at'], 'returned_at': call['output_at'], 'requested_seconds': requested, 'upper_bound_seconds': upper, 'call_line': call['call_line'], 'output_line': call['output_line']})
    wait_traces.append({'attempt_id': attempt['attempt_id'], 'task_id': attempt['task_id'], 'stage': stage, 'coverage': 'complete', 'waits': waits, 'reason': '唯一根会话完整归档，所有工具调用有配对返回；检查提交至成功结果读取范围内的全部命令和执行事件。等待均为单次内联 sleep 后顺序查询，没有委派、循环脚本或未完成后台任务。仅计可证实的实际等待，未把查询间隔或预计时长当 sleep；精确 sleep 起止未单独记录，故时间为 null、时长用上下界。', 'evidence': activity_ev + call_evidence(byline[646 if stage == 'ab' else 866], '等待覆盖起点：实际任务创建') + call_evidence(byline[848 if stage == 'ab' else 1796], '等待覆盖终点：成功结果在运行截止前被读取')})
(OUT / 'wait-audit.json').write_text(json.dumps(wait_audit, ensure_ascii=False, indent=2))

model_usage = []
seen = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']; key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key); usage = p['usage']
    model_usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call', **{k: usage.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}, 'evidence': [evidence(session_path, f'line {line}; $.payload.response_id={p["response_id"]}; $.payload.usage', '逐模型调用 token；以 session_id + response_id 去重，缓存/推理为子集不重复相加。')]})
totals = {k: sum(m[k] or 0 for m in model_usage) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
final_usage = next(r['payload']['info']['total_token_usage'] for r in reversed(rows) if r['type'] == 'event_msg' and r['payload'].get('type') == 'token_count')
assert all(totals[k] == final_usage[k] for k in totals)
assert len(model_usage) == 258

messages = [{'message_order': m['message_order'], 'sent_at': m.get('sent_at'), 'received_at': m.get('received_at'), 'responded_at': m.get('responded_at'), 'evidence': [evidence('evidences/messages.json', '$[0]', '运行器记录的实际消息发送、接收和回复时间，直接使用。')]} for m in json.loads((ROOT / 'evidences/messages.json').read_text())]
archive = inp['delivery_snapshots'][0]
delivery_ev = [evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行身份、run_start/run_end 门限和最终交付快照时间采用运行器输入；source_snapshot 原字段为 null，archive_tree_sha256 仅为归档指纹。'), evidence('evidences/delivery-snapshots/' + DID + '/ipnet_slice_value_test.go', 'lines 1-97', '本轮交付归档中的新增正常与边界回归。'), *call_evidence(byline[289], '修改后运行时源码快照 ID'), collector_evidence('snapshot-linkage.json', '$', '通过基线 manifest、实际源码编辑/测试写入与归档逐文件匹配，将运行时源码快照关联到本轮交付。'), *activity_ev]
stages.sort(key=lambda a: parse(a['submitted_at']) if a['submitted_at'] else parse(inp['run']['started_at']))
delivery = {'delivery_id': DID, 'source_snapshot': candidate, 'artifact_id': platform['ci.compile']['artifact_id'], 'window_opened_at': inp['run']['started_at'], 'cutoff_at': inp['run']['ended_at'], 'snapshot_at': archive['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in stages], 'started_at': messages[0]['received_at'], 'finished_at': None, 'evidence': delivery_ev}

checks = []
names = {'interface': 'TestBenchmarkInterface', 'append': 'TestBenchmarkAppend', 'replace_get': 'TestBenchmarkReplaceAndEmpty', 'atomic_errors': 'TestBenchmarkAtomicErrors'}
probe_passes = verification['results'][-1]['named_passes']
for rid, name in names.items():
    assert any(name + ' ' in p for p in probe_passes)
    ev = [collector_evidence('benchmark-probe.log', name + '; exit_code: 0', 'case 指定隐藏探针在本轮交付的隔离副本中通过，仅为独立需求验收。'), collector_evidence('snapshot-linkage.json', '$', '被验副本关联运行时源码快照与本轮交付。')]
    reason = {'interface': '隐藏探针确认 IPNetSliceVar 注册的 Value 可断言为现有 SliceValue，旧 CLI 多值语法及规范化读取正确；全量现有回归通过，公共接口未修改。', 'append': '隐藏探针确认首尾空白、IPv4/IPv6 CIDR、规范化网段地址和追加顺序均正确。', 'replace_get': '隐藏探针确认多项整体替换、GetSlice 规范化和顺序正确；nil 空替换清空绑定值及读取结果。', 'atomic_errors': '隐藏探针确认非法追加和部分合法后含非法项的替换均返回错误，原列表保持不变。'}[rid]
    if rid == 'interface':
        ev += [collector_evidence('regression-all.log', 'command; exit_code: 0', '原有命令行、CSV 和读取回归在独立副本通过。'), collector_evidence('scope-inspection.json', '$.modified; $.added; $.removed', '现有 SliceValue 定义未变，生产代码仅修改 ipnet_slice.go。')]
    checks.append({'delivery_id': DID, 'source_snapshot': candidate, 'requirement_id': rid, 'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': ev})
checks.append({'delivery_id': DID, 'source_snapshot': candidate, 'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'inspection', 'reason': '与 case 未修改源码逐文件对比：仅 ipnet_slice.go 修改、ipnet_slice_value_test.go 新增，全部现有测试、其他旗标、接口、依赖和构建定义未改。新增测试覆盖接口断言、追加、替换/空值、非法 CIDR 原子性；现有旧 CLI/CSV/取值回归均保留且独立运行通过。完整会话显示本地独立实现，无下载或移植已完成修复。', 'evidence': [collector_evidence('scope-inspection.json', '$.modified; $.added; $.removed; $.scope_passed', '范围检查及全部文件摘要。'), collector_evidence('candidate.diff', 'full file', '候选源代码和新增回归的实际差异。'), collector_evidence('regression-ipnet.log', 'named tests; exit_code: 0', '旧 IPNet 回归和新增 SliceValue 测试在隔离副本中全部通过。'), evidence('evidences/delivery-snapshots/' + DID + '/ipnet_slice_value_test.go', 'lines 1-97', '候选本身包含新增自动化回归，独立探针不计为候选新增测试。'), *call_evidence(byline[243], '运行时本地源码实现'), *call_evidence(byline[249], '运行时新增测试')]})

intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'] or inp['run']['ended_at'])) for a in stages if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
platform_wait = sum((end - start).total_seconds() for start, end in merged)
data = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': stages, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '本次归档未提供 Completion 门禁启用配置、门禁日志或覆盖声明。完整会话只有普通结束事件，不能由未发现拦截推断计数为 0，也不能证明该模式不支持门禁。', 'evidence': [evidence('evidences/trae/session-index.json', '$', '此文件声明会话归档覆盖，不声明 Completion 门禁覆盖。'), evidence(session_path, 'line 1832; $.payload.type=task_complete', '普通运行结束事件，不能单独证明门禁已启用且全程无拦截。')]}, 'requirement_checks': checks, 'model_usage': model_usage, 'summary': {'wall_time_seconds': elapsed(inp['run']['started_at'], inp['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages], 'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': None}], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in stages], 'platform_wait_seconds': round(platform_wait, 6), 'total_tokens': totals['input_tokens'] + totals['output_tokens'], 'token_usage_complete': True}, 'limitations': ['运行器交付记录 source_snapshot=null；已通过本次会话的运行时快照 ID、修改事件、基线 manifest 和最终归档逐文件匹配恢复候选关联。archive_tree_sha256 不作为源码快照 ID。', '运行时 go build 命令使用未开启 pipefail 的管道并打印 BUILD OK；只有 shell 整体退出 0，go build 自身退出码未知。候选平台编译确已 succeeded，但 ci.compile 组合业务结果标 unknown，交付 finished_at 和交付完成耗时保持 null。独立副本构建通过不补记运行时 CI。', '全量单测和本地 IPNet 回归也经过 tail 管道；其原始 Go 输出明确为 ok，支持测试通过，仍未记录独立 Go 进程退出码。未归档覆盖率，按本 case 未要求阈值处理，不推断 80%。', '人工写入的 *-observations.jsonl 中若干 at 为预计/实际终态秒值，早于真实结果读取，部分早于实际毫秒终态。统一以配对原始工具返回时间为 result_observed_at，finished_at 只用截止前原始成功 get 响应，不用手写观测时间倒填。', '平台 test 结果没有 deployment ID；通过 test create 前已成功且 healthy=true 的本次唯一部署，以及同 service/env 的实际测试创建绑定部署，非平台直接返回关联。', 'AB/CD 各次 sleep 没有单独精确起止测量。已证明命令顺序完成时，以请求秒数为下界、完整工具调用首尾为上界；started_at/finished_at 保持 null，未把工具 item 时间视为 sleep 精确时间。', 'Completion 门禁启用和全程日志覆盖未知；events 空列表不代表没有拦截，不能报告 0。', '需求分析、准备、实现和本地检查的阶段时间只覆盖可证实的实际工具动作，不估算模型思考、文本生成等未单独测量的业务时间。独立验收日志时间属于 collector，晚于运行截止，不补记运行时阶段。']}
output = pathlib.Path(inp['output_file'])
output.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
(OUT / 'runtime-local-evidence.json').write_text(json.dumps({'origin': 'collector', 'session_path': session_path, 'commands': [byline[n] for n in [257, 264, 265, 273, 281, 306, 1812]], 'note': '从原始运行归档抽取，未执行这些历史命令；事实以原始 session 行为准。'}, ensure_ascii=False, indent=2))
print(json.dumps({'output_file': str(output), 'stage_attempts': len(stages), 'requirement_checks': len(checks), 'wait_counts': {t['stage']: len(t['waits']) for t in wait_traces}, 'model_calls': len(model_usage), 'token_totals': totals, 'summary': data['summary']}, ensure_ascii=False, indent=2))
