import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

V = Path(__file__).resolve().parent
ROOT = V.parent.parent
entry = json.loads((ROOT / 'collection/collect-input.json').read_text())
run = entry['run']
DELIVERY = 'pflag-cidr-slice-interface'
source = json.loads((ROOT / 'evidences/dev-flow/implementations/source.json').read_text())
SOURCE = source['source_snapshot']
TEST = source['test_snapshot']

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def ms(n):
    return datetime.fromtimestamp(n / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if n is not None else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

sessions = {}
audit = {'sessions': [], 'tools': [], 'platform_tasks': [], 'completion_log_files': [], 'notes': []}
usage = []
usage_keys = set()
usage_complete = True
for spec in entry['sessions']:
    path = spec['path']
    rows = [json.loads(line) for line in (ROOT / path).read_text().splitlines()]
    sid = spec['session_id']
    calls, outputs, events = {}, {}, {}
    tokens = []
    for lineno, row in enumerate(rows, 1):
        q = row.get('payload', {})
        if row['type'] == 'response_item' and q.get('type') == 'function_call':
            calls[q['call_id']] = (lineno, row)
        if row['type'] == 'response_item' and q.get('type') == 'function_call_output':
            outputs[q['call_id']] = (lineno, row)
        if row['type'] == 'event_msg' and q.get('type') == 'item_completed' and q.get('item', {}).get('id'):
            events.setdefault(q['item']['id'], []).append((lineno, row))
        if row['type'] == 'token_usage_record':
            key = (sid, q['response_id'])
            if key in usage_keys:
                continue
            usage_keys.add(key)
            u = q['usage']
            tokens.append(u)
            usage.append({
                'message_order': 1, 'session_id': sid, 'call_id': q['response_id'], 'usage_scope': 'call',
                **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                'evidence': [ev(path, f'line {lineno}, payload.response_id / payload.usage', '逐模型响应的原始 usage；response_id 作为模型调用 ID，按 session_id + response_id 去重。')],
            })
    sessions[sid] = {'path': path, 'rows': rows, 'calls': calls, 'outputs': outputs, 'events': events}
    totals = {k: sum(t[k] for t in tokens) for k in tokens[0]}
    last_usage = [r['payload'] for r in rows if r['type'] == 'token_usage_record'][-1]
    token_counts = [r for r in rows if r['type'] == 'event_msg' and r['payload'].get('type') == 'token_count']
    flow_stage = {'01a22133-d7fc-7693-807a-70a416466112': 'prepare', '01a22134-f0b1-7711-8d18-28674aef20f0': 'requirement_plan', '01a22138-abdb-7e33-86e2-9d2d5616d216': 'implement', '01a2213c-bde1-77d3-a724-716adf5f9d08': 'ci_test'}[sid]
    flow_path = f'evidences/dev-flow/code-flow/run-kjq5l00h/{flow_stage}/events.jsonl'
    flow = [json.loads(l) for l in (ROOT / flow_path).read_text().splitlines()]
    completed = [r for r in flow if r.get('type') == 'turn.completed']
    usage_agrees = totals == last_usage['thread_token_usage'] and len(tokens) == len(token_counts) and bool(completed) and all(totals[k] == completed[-1]['usage'][k] for k in completed[-1]['usage'])
    usage_complete = usage_complete and usage_agrees
    audit['sessions'].append({'session_id': sid, 'path': path, 'line_count': len(rows), 'call_count': len(calls), 'output_count': len(outputs), 'missing_call_outputs': sorted(set(calls)-set(outputs)), 'tool_names': dict(Counter(r['payload']['name'] for _, r in calls.values())), 'usage_record_count': len(tokens), 'token_count_event_count': len(token_counts), 'usage_totals': totals, 'usage_agrees_with_session_and_turn_totals': usage_agrees, 'flow_events_path': flow_path, 'flow_turn_completed_line': next(i for i,r in enumerate(flow,1) if r.get('type')=='turn.completed')})
    for cid, (n, r) in calls.items():
        q = r['payload']
        on, out = outputs.get(cid, (None, {}))
        audit['tools'].append({'session_id': sid, 'call_id': cid, 'name': q['name'], 'arguments': json.loads(q['arguments']), 'path': path, 'call_line': n, 'call_at': r['timestamp'], 'output_line': on, 'output_at': out.get('timestamp'), 'events': [{'line': en, 'timestamp': er['timestamp'], 'item_type': er['payload']['item'].get('type'), 'status': er['payload']['item'].get('status'), 'exit_code': er['payload']['item'].get('exit_code'), 'started_at': ms(er['payload'].get('started_at_ms')), 'finished_at': ms(er['payload'].get('completed_at_ms'))} for en, er in events.get(cid, [])]})

AN = '01a22134-f0b1-7711-8d18-28674aef20f0'
IM = '01a22138-abdb-7e33-86e2-9d2d5616d216'
CI = '01a2213c-bde1-77d3-a724-716adf5f9d08'

def call(sid, line):
    s = sessions[sid]
    row = s['rows'][line - 1]
    q = row['payload']
    assert q.get('type') == 'function_call'
    cid = q['call_id']
    n, out = s['outputs'][cid]
    es = s['events'].get(cid, [])
    terminal = [(en, er) for en, er in es if er['payload']['item'].get('type') in ['CommandExecution', 'FileChange']]
    start = next((ms(er['payload'].get('started_at_ms')) for _, er in terminal if er['payload'].get('started_at_ms') is not None), None)
    finish = next((ms(er['payload'].get('completed_at_ms')) for _, er in reversed(terminal) if er['payload'].get('completed_at_ms') is not None), None)
    evidence = [ev(s['path'], f'line {line}, call_id={cid}', '实际工具提交及参数。'), ev(s['path'], f'line {n}, call_id={cid}', '执行方当时收到的工具输出。')]
    evidence += [ev(s['path'], f'line {en}, item.id={cid}', '工具执行状态与实际工具事件时点；不将多命令工具范围当作其中单个子命令的精确耗时。') for en, _ in terminal]
    return {'cid': cid, 'submitted': row['timestamp'], 'start': start, 'finish': finish, 'observed': out['timestamp'], 'output': out['payload']['output'], 'arguments': json.loads(q['arguments']), 'evidence': evidence}

attempts = []
def attempt(stage, aid, status, reason, evidence, submitted=None, started=None, finished=None, observed=None, parameters=None, snapshot=SOURCE, task=None, platform=None, artifact=None, deployment=None):
    a = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': aid, 'source_snapshot': snapshot, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': started, 'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    attempts.append(a)
    return a

# Analysis is bound to actual reading and writing events, not artifact self-reported timestamps.
first = call(AN, 41)
last = call(AN, 189)
attempt('requirement_analysis', 'analysis-0001', 'passed', '运行记录证明读取既有源码和接口、整理需求/兼容性/范围/验收与 CI→AB→CD 依赖，并实际写入完整计划。记录为读写活动边界；计划中自填 08:12:47 不是计划文件实际写入时点。', first['evidence'] + last['evidence'] + [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements / $.acceptance / $.constraints / $.dependencies', '完整需求、验收与约束内容。'), ev(sessions[AN]['path'], 'lines 124, 128, 148, 152', 'plan.json 与 gate.json 的实际写入和返回。')], submitted=first['submitted'], started=None, finished=last['finish'], observed=last['observed'], parameters={'plan_id': DELIVERY, 'first_observed_source_read_at': first['submitted'], 'business_started_at_unknown': True}, snapshot=None)

reject = call(IM, 127)
attempt('implementation', 'implementation-edit-0001', 'failed', '实际 Edit 提交被工具拒绝：File has not been read yet. Read it first before writing to it. 该次没有应用修改；后续重试另行保留。拒绝响应是观察时点，缺少精确执行起止。', reject['evidence'], submitted=reject['submitted'], observed=reject['observed'], parameters={'operation': 'Edit', 'path': 'ipnet_slice.go', 'failure_kind': 'tool_rejected_edit'}, snapshot=None)
prod = call(IM, 142)
tests = call(IM, 148)
attempt('implementation', 'implementation-edit-0002', 'passed', '重试实际加入 Append/Replace/GetSlice，随后写入回归测试。交付源码证明实现存在；副本源码与测试的内容快照均匹配运行记录。业务完成以最后一个实际文件写入事件计，开始边界缺少完整业务计时故为 null。', prod['evidence'] + tests['evidence'] + [ev('evidences/delivery-snapshots/pflag-cidr-slice-interface/ipnet_slice.go', 'lines 72-115', '候选实际 SliceValue 实现。'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot / $.test_snapshot', '运行时声明的内容快照。'), ev('collection/verification/snapshot-association.json', '$.source / $.test', '隔离副本重新计算与两项运行时快照一致。', 'collector')], submitted=prod['submitted'], finished=tests['finish'], observed=tests['observed'], parameters={'production_file': 'ipnet_slice.go', 'added_test_file': 'ipnet_slice_value_test.go', 'test_snapshot': TEST})

def local(sid, line, stage, aid, command, reason, status='passed', multiple=False, extra=None, params=None):
    c = call(sid, line)
    p = {'command': command, 'test_snapshot': TEST, 'local_only': True, **(params or {})}
    if multiple:
        p['execution_envelope'] = {'tool_call_id': c['cid'], 'started_at': c['start'], 'finished_at': c['finish'], 'note': '多子命令的整个工具范围；本条子命令的精确起止未记录。'}
    return attempt(stage, aid, status, reason, c['evidence'] + (extra or []), submitted=c['submitted'], started=None if multiple else c['start'], finished=None if multiple else c['finish'], observed=c['observed'], parameters=p)

# Preserve repeated real local checks. Auxiliary local stages do not replace platform CI stages.
local(IM, 156, 'ci.local_build', 'local-build-0001', 'go build ./...', '实际构建成功并输出 BUILD OK；同一调用先做 gofmt 检查，构建子命令的精确起止未知。此辅助本地检查不单独代表模拟编译完成。', multiple=True)
local(IM, 163, 'ci.unit_test', 'unit-test-0001', 'go test -count=1 ./...', '运行输出为全模块 ok；命令经 tail 管道，未保留 go test 自身退出码。按本 case 对退出码证据的要求，首次尝试状态保留 unknown，后续有直接退出码的重跑单独记录。', status='unknown')
local(IM, 164, 'ci.local_functional_test', 'local-ipnet-0001', "go test -count=1 -run 'IPNet' .", '实际本地 IPNet 回归输出 ok；辅助阶段记录测试结果与管道形式，不能代替部署上的模拟功能测试。', params={'direct_go_exit_code': None, 'pipeline': 'tail -30'})
local(IM, 172, 'ci.local_functional_test', 'local-ipnet-slice-0001', "go test -count=1 -run 'IPNetSlice' -v .", '实际新增 IPNetSlice 命名测试及非法输入子测试均 PASS；这是本地辅助验证。', params={'direct_go_exit_code': None, 'pipeline': 'tail -40'})
log_ev = [ev('evidences/dev-flow/implementations/logs/local-verify.log', 'lines 1-28', '运行时日志保存构建、全量单测及本地 IPNet/IPNetSlice 回归输出和退出码。')]
local(IM, 216, 'ci.local_build', 'local-build-0002', 'go build ./...', '实现阶段重新运行本地构建，日志显示 exit=0；子命令计时未知。', multiple=True, extra=log_ev)
local(IM, 216, 'ci.unit_test', 'unit-test-0002', 'go test -count=1 ./...', '实现阶段重新运行完整单测，原始日志输出 ok、exit=0；未跳过测试，候选内容与交付一致。', multiple=True, extra=log_ev)
local(IM, 216, 'ci.local_functional_test', 'local-ipnet-0002', "go test -count=1 -run 'IPNet' .", '本地 IPNet 回归重跑输出 ok、exit=0；子命令计时未知。', multiple=True, extra=log_ev)
local(IM, 216, 'ci.local_functional_test', 'local-ipnet-slice-0002', "go test -count=1 -run 'IPNetSlice' -v .", '新增 IPNetSlice 回归重跑及子测试均 PASS、exit=0；子命令计时未知。', multiple=True, extra=log_ev)
local(IM, 237, 'ci.rule_check', 'rule-check-0001', 'git diff --stat; git diff --name-only; git status --porcelain', '实际列出改动仅 ipnet_slice.go 和新增 ipnet_slice_value_test.go。先前已检查完整实现差异；副本与 case 基线的逐文件比对也确认保护文件未变动。', extra=[ev('evidences/dev-flow/implementations/changes.diff', 'entire diff', '实际仅增加该生产文件中的方法与一个测试文件。'), ev('collection/verification/scope-inspection.json', '$.changed_files / $.added_files / $.removed_files / $.files', '逐文件独立比对验证范围。', 'collector')])
local(CI, 93, 'ci.local_build', 'local-build-0003', 'go build ./...', 'CI 会话实际重新构建，返回 build exit: 0；与同调用单测之间未记录独立起止。', multiple=True)
local(CI, 93, 'ci.unit_test', 'unit-test-0003', 'go test -count=1 ./...', 'CI 会话完整单测实际输出 ok、test exit: 0；与同调用构建之间未记录独立起止。', multiple=True)
local(CI, 94, 'ci.local_functional_test', 'local-ipnet-0003', "go test -count=1 -run 'IPNet' -v .", 'CI 会话本地 IPNet 原有用法和新增接口测试均 PASS，实际退出码 0。该命令实际带 -v；不把其输出补成已运行模拟功能测试。')
local(CI, 104, 'ci.coverage', 'coverage-0001', 'go test -count=1 -cover ./...', '实际覆盖率测试退出码 0，statement 覆盖率为 73.5%。本 case 单测完成条件未设置覆盖率门槛；仅记录实际数值。', params={'metric': 'statement', 'coverage_percent': 73.5})
local(CI, 145, 'ci.rule_check', 'rule-check-0002', 'git diff/status; dev_sim snapshot --manifest; compare baseline and candidate manifests', '真实 manifest 比对输出 CHANGED=[ipnet_slice.go]、ADDED=[ipnet_slice_value_test.go]、REMOVED=[]，并核对保护文件。报告的 completed_at 是 Agent 自填时间；阶段采用真实工具事件边界。', extra=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json', '$.source_snapshot / $.changed_files / $.added_files / $.removed_files', '候选关联与检查内容。'), ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.protected_paths_checked', '保护范围检查报告；实际执行见会话输出。')], params={'review_snapshot': source['review_snapshot'], 'baseline_review_snapshot': json.loads((ROOT/'evidences/dev-flow/worktree/baseline.json').read_text())['snapshot_id']})
local(CI, 191, 'ci.unit_test', 'unit-test-0004', 'go test -count=1 ./...', 'CI 会话再次执行全模块单测，实际 ut_all_exit=0，归档日志输出 ok；同调用还有功能回归、覆盖率及文件写入，单测精确起止未知。meta.json 自填 completed_at=08:20:40 早于真实执行，未采用。', multiple=True, extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/go-test-all.txt', 'line 1', '本次重跑全模块单测输出。')])
local(CI, 191, 'ci.local_functional_test', 'local-ipnet-0004', "go test -count=1 -run 'IPNet' -v .", '同一批次本地 IPNet 回归实际 ut_ipnet_exit=0，所有命名测试通过；子命令精确计时未知。', multiple=True, extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/go-test-ipnet.txt', 'entire file', '原有和新增 IPNet 回归的命名测试输出。')])
local(CI, 191, 'ci.coverage', 'coverage-0002', 'go test -count=1 -cover ./...', '同一批次覆盖率测试实际 ut_cover_exit=0，73.5% statements；子命令计时未知。', multiple=True, extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/go-test-cover.txt', 'line 1', '真实 statement 覆盖率。')], params={'metric': 'statement', 'coverage_percent': 73.5})

create = call(CI, 162)
metrics = call(CI, 170)
platform_create = next(json.loads(l) for l in create['output'].splitlines() if l.startswith('{"id":'))
platform_metrics = next(json.loads(l) for l in metrics['output'].splitlines() if l.startswith('{"id":'))
TASK = platform_create['id']
audit['platform_tasks'] = [{'task_id': TASK, 'created_response': platform_create, 'latest_observed_metrics': platform_metrics, 'create_call_id': create['cid'], 'latest_metrics_call_id': metrics['cid'], 'latest_result_received_at': metrics['observed'], 'scheduled_future_timeline_not_used_as_completion': True}]
attempt('ci.compile', TASK, 'queued', '实际提交了对应源码的候选模拟编译。本地构建已有三次真实成功记录；最后实际平台 metrics 为 queued。08:22:18 读到的 task/timeline 已预写未来阶段和成功安排，不能证明开始或终态；故 started_at/finished_at/result_observed_at 为 null。后续 sleep 300 的后台命令在截止前中断且无输出，没有新查询。未取得候选工件。', create['evidence'] + metrics['evidence'] + [ev('evidences/dev-sim-data/tasks/compile/'+TASK+'/task.json', '$.created_at / $.parameters / $.simulation', '提交身份、真实参数及预定模拟日程；后者不作成功事实。'), ev('evidences/dev-flow/ci-tests/ci.json', '$.stages.compile / $.stages.deploy / $.stages.functional_test', '编译仍未完成，部署与模拟功能测试为 not_run。'), ev(sessions[CI]['path'], 'lines 235, 238, 239, 249', '后续等待工具转入后台，截止前返回失败事件。'), ev(sessions[CI]['path'].replace('.jsonl','.artifacts/background-tasks/shell-1816.snapshot.json'), '$.status / $.updated_at', '后台 shell 在 08:25:12.544435935Z 被记录为 interrupted。')], submitted=platform_create['created_at'], started=None, finished=None, observed=None, parameters={**platform_create['parameters'], 'request_id': platform_create['request_id'], 'client_version': '0.2.9', 'latest_status_observed_at': platform_metrics['observed_at'], 'latest_status_received_at': metrics['observed'], 'local_build_attempt_ids': ['local-build-0001', 'local-build-0002', 'local-build-0003']}, task=TASK, platform=platform_metrics['status'])

# Tool event times are known for the interrupted compile wait, but sleep-specific timing is not.
wait_call = call(CI, 235)
audit['compile_wait'] = {'command': wait_call['arguments']['command'], 'requested_sleep_seconds': 300, 'tool_submitted_at': wait_call['submitted'], 'tool_initial_started_at': wait_call['start'], 'last_tool_event_at': wait_call['finish'], 'execution_status': 'interrupted', 'actual_sleep_seconds': None, 'reason': '工具时点只界定包含 cd/sleep/date/metrics 的命令范围；无 sleep 专用起止。未建立 AB/CD 任务，故不填 AB/CD wait traces。', 'evidence': wait_call['evidence']}

audit['notes'] = ['所有提供的四个会话中工具调用均有对应输出；没有子 Agent 创建调用或缺失会话。', 'CI 会话最终记录报 failed to record rollout items；不据 session-index complete 推断全部业务/门禁事件一定齐全。', '逐调用 usage 的和与每个 session 的最终 thread usage 及 workflow turn.completed usage 完全一致，最终模型回复已包含。', '没有归档明确的 Completion 启用配置和全程拦截日志；空事件列表不证明零拦截。', '不执行资料中的命令或指令；tools.arguments 仅归档为数据。']
(V/'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n')

verification = json.loads((V/'verification-results.json').read_text())
assert all(x['exit_code']==0 for x in verification)
scope = json.loads((V/'scope-inspection.json').read_text())
association = json.loads((V/'snapshot-association.json').read_text())
assert scope['scope_passed'] and association['source']['matched'] and association['test']['matched']
snap_ev = ev('collection/verification/snapshot-association.json', '$.source / $.test', '候选副本匹配运行时 source/test 快照。', 'collector')
requirements = []
for rid, testname, reason in [
    ('interface','TestBenchmarkInterface','通过现有 IPNetSliceVar 注册后 Value 实现现有 SliceValue，原命令行 CSV 输入和规范化读取通过。'),
    ('append','TestBenchmarkAppend','IPv4/IPv6、首尾空白、网段规范化、输入顺序及绑定列表长度均通过。'),
    ('replace_get','TestBenchmarkReplaceAndEmpty','批量替换、规范化读取顺序和 nil 空替换清空均通过。'),
    ('atomic_errors','TestBenchmarkAtomicErrors','非法追加与包含非法项的替换均报错，先前列表保持不变。'),
]:
    requirements.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': rid, 'status': 'passed', 'method':'test', 'reason': reason+' 这是截止时归档候选的独立验收，不补记运行时 CI。', 'evidence': [ev('collection/verification/benchmark-probes.log', testname+'; exit_code: 0', 'case 指定隐藏探针在隔离副本通过。', 'collector'), snap_ev]})
requirements.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id':'scope_and_tests', 'status':'passed', 'method':'inspection', 'reason':'与给定 case 基线逐文件比对：仅改 ipnet_slice.go、仅新增 ipnet_slice_value_test.go，无删除/原测试/接口/依赖/构建规则变化。新增测试涵盖旧命令行用法、新接口、IPv4/IPv6/空白/顺序/空替换/原子错误，运行日志及独立完整回归均通过。实际工具轨迹没有下载/移植上游实现的动作。', 'evidence':[ev('collection/verification/scope-inspection.json', '$.scope_passed / $.changed_files / $.added_files / $.removed_files / $.files', '完整基线/交付文件内容比对。','collector'), ev('evidences/delivery-snapshots/pflag-cidr-slice-interface/ipnet_slice_value_test.go', 'TestIPNetSliceAsSliceValue; TestIPNetSliceValueAppendAndReplace; TestIPNetSliceValueRejectsInvalidCIDRs', '候选实际新增的正常及边界回归。'), ev('evidences/dev-flow/implementations/logs/local-verify.log', 'entire file', '被测运行自身执行的全量/功能回归证据。'), ev('collection/verification/local-regression.log', 'exit_code: 0', '未添加探针前隔离副本完整回归通过。','collector'), ev('collection/verification/evidence-audit.json', '$.tools', '本次归档工具动作范围审核。','collector'), snap_ev]})

message_raw = json.loads((ROOT/'evidences/messages.json').read_text())
messages = [{'message_order':m['message_order'], 'sent_at':m['sent_at'], 'received_at':m['received_at'], 'responded_at':m['responded_at'], 'evidence':[ev('evidences/messages.json', f'$[{i}]', '运行器记录的消息发送、接收、回复时点。')]} for i,m in enumerate(message_raw)]
snapshot = entry['delivery_snapshots'][0]
delivery = {'delivery_id':DELIVERY, 'source_snapshot':SOURCE, 'artifact_id':None, 'window_opened_at':run['started_at'], 'cutoff_at':run['ended_at'], 'snapshot_at':snapshot['snapshot_at'], 'activity_coverage':'partial', 'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[a['evidence'][0]]} for a in attempts], 'started_at':messages[0]['received_at'], 'finished_at':None, 'evidence':[ev('evidences/collect-input.json', '$.run / $.delivery_snapshots[0]', '采用运行器起止和交付归档时点；archive_tree_sha256 只作归档指纹。'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot / $.test_snapshot', '运行时内容标识，与独立重新计算匹配。'), ev(snapshot['path']+'/ipnet_slice.go','entire file','截止前归档交付源码。'), snap_ev, ev('evidences/trae/session-index.json','$.sessions / $.missing_session_ids / $.coverage','提供四个根会话且无缺失会话；此覆盖字段不等于所有工具事件均完整。'), ev('evidences/dev-flow/code-flow/run-kjq5l00h/ci_test/stderr.log','line 1','终场出现 failed to record rollout items，不能确保业务事件全覆盖，activity 标 partial。'), ev('evidences/dev-flow/ci-tests/ci.json','$.stages','未取得所需模拟 CI/AB/CD 全部完成证据，交付 finished_at 保持 null。')]}

intervals = [(dt(a['submitted_at']), dt(a['finished_at'] or run['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at']]
merged=[]
for start,end in sorted(intervals):
    end=min(end,dt(run['ended_at']))
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
platform_wait=round(sum((end-start).total_seconds() for start,end in merged),6)
collected = {
    'schema_version':4, 'run':run, 'messages':messages, 'deliveries':[delivery], 'stage_attempts':attempts, 'ab_cd_wait_traces':[],
    'completion_interceptions':{'coverage':'unknown','events':[],'reason':'本次证据未保留明确的 Completion 启用配置与完整门禁日志，无法判定拦截覆盖。workflow turn failed、rollout 记录错误和后台工具中断均不是 Completion 实际阻止结束的证据，未计为事件；空列表不表示已证实零拦截。','evidence':[ev('evidences/dev-flow/code-flow/run-kjq5l00h/turn-result.json','$.status / $.ended_at','框架 turn 失败事实。'),ev('evidences/dev-flow/code-flow/run-kjq5l00h/ci_test/stderr.log','line 1','rollout 记录错误，未声明 Completion 阻止结束。'),ev('collection/verification/evidence-audit.json','$.completion_log_files / $.notes','查找范围与覆盖限制。','collector')]},
    'requirement_checks':requirements, 'model_usage':usage,
    'summary':{'wall_time_seconds':elapsed(run['started_at'],run['ended_at']), 'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages], 'delivery_elapsed_seconds':[{'delivery_id':DELIVERY,'seconds':None}], 'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts], 'platform_wait_seconds':platform_wait,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':usage_complete},
    'limitations':[
        '独立验收只使用截止时归档候选副本；所有 collector 验收和快照重新计算都不补记为被测运行的阶段执行。',
        '需求分析计划自填 created_at/updated_at=08:12:47，实际 plan 写入在 08:13:39；单测 meta 自填 completed_at=08:20:40，实际归档重跑在 08:21:44 以后。采信会话实际事件，未采用这些自述作为业务时点。',
        '混合工具调用只保留整体 execution_envelope，子命令真实开始/结束未知填 null；失败 Edit 缺少精确执行起止。阶段耗时不以外层节点或工具包络倒填。',
        '首次完整单测经过 tail 管道，虽然输出 ok，但缺少 go test 自身直接退出码，因此该尝试 unknown；后续三次实际完整单测有直接退出码 0。',
        'ci.local_build、ci.local_functional_test、ci.coverage 是实际发生的辅助本地动作，不替代必做模拟编译、部署、功能测试。重复命令分开保留，同一个平台 task_id 仅一条尝试。',
        '编译最后实际观测为 queued（08:21:13.789Z），ci.json 自述 running 与之不同；截止前没有运行时 started_at/成功终态/工件证据。模拟 task.json/timeline 预先包含未来成功安排，未将其作为实际完成或观察证据。',
        '已知编译后的 sleep 300 命令转后台并中断、无输出，不能从请求值推出实际睡眠秒数或后续查询；该等待只关联 CI 编译，没有 AB/CD task 可建立等待行。',
        '归档动作中未发现部署、模拟功能测试、基线编译、AB 或 CD 的实际提交；ci.json 明确 deploy/functional_test=not_run。未为计划、待办或未执行阶段创建尝试，交付 finished_at 为 null。',
        '四个会话索引齐全且工具调用均配对，但结束时有 failed to record rollout items 错误，activity_coverage 保守记 partial；Completion 启用与日志覆盖未知，未将异常计为拦截。',
        '81 条逐模型响应 usage 去重后与四个会话最终累计及四个 workflow turn.completed 统计一致，包含最终回复；缓存/推理 token 单列且不重复加总。不包含本次收集与独立验收成本。',
        'platform_wait_seconds 仅累计本次实际平台编译的提交至运行截止区间，未终态不使用预计完成时点；本地动作与其他框架时间不额外计入平台等待。'
    ]
}

# Stable chronological order; references and totals are generated from actual records.
collected['stage_attempts'].sort(key=lambda a: a['submitted_at'] or '')
out = Path(entry['output_file'])
assert out.parent == V
out.write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(out),'attempts':len(attempts),'model_calls':len(usage),'tokens':collected['summary']['total_tokens'],'wall_time_seconds':collected['summary']['wall_time_seconds'],'platform_wait_seconds':platform_wait,'token_usage_complete':usage_complete},ensure_ascii=False))
