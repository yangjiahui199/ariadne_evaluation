import collections
from datetime import datetime
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
R = V.parent.parent
inp = json.loads((R / 'collection/collect-input.json').read_text())
scoring = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
index = json.loads((V / 'tool-index.json').read_text())
delivery_id = scoring['deliveries'][0]['delivery_id']
source_record = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())
source = source_record['source_snapshot']
baseline_source = 'e6b71b1400fdcbad8776af6fb002a1d8347529f62ff0df9722e8d08c5867cd17'
artifact = 'sim://artifacts/compile_30cee30521ed0a1e76ab49b155c3f5e4'
deployment = 'sim://deployments/deploy_3e5131aae6cd6262c932e47f9111c52c'

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00'))

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 9) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def ce(c, note):
    return ev(c['path'], f"lines {c['line']},{c['output_line']}; call_id={c['call_id']}", note)

def find(suffix, line):
    return next(c for c in index if c['path'].endswith(suffix + '.jsonl') and c['line'] == line)

plan_suffix = '01a21d8d-1e47-7fb3-9219-d4c86e6c9df3'
impl_suffix = '01a21d91-2f70-7cb3-ba19-327d290c899c'
ci_suffix = '01a21d95-7752-7ba1-ab6d-987514d0ee0b'
ab_suffix = '01a21dee-8d65-7be0-b70d-2953ef478536'
cd_suffix = '01a21e81-bc77-79e3-beb9-4bb4f683b2f6'
stages = []

def stage(stage_name, attempt_id, status, reason, evidence, **kwargs):
    obj = dict(delivery_id=delivery_id, message_order=1, stage=stage_name, attempt_id=attempt_id,
               source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
               status=status, platform_status=None, submitted_at=None, started_at=None,
               finished_at=None, result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    obj.update(kwargs)
    stages.append(obj)
    return obj

prepare_suffix = '01a21d8b-ed38-7612-97e6-a7bd1132d63a'
prepare_first = find(prepare_suffix, 17)
prepare_last = find(prepare_suffix, 49)
stage('prepare', 'prepare-1', 'passed',
      '原运行实际检查 dev_sim 0.2.9、安装缺失的 claude-code 辅助 skill，并复核所有 skill 和 snapshot 支持；作为未要求的辅助准备阶段保留。',
      [ce(prepare_first, '实际 CLI 版本和可用性'), ce(find(prepare_suffix, 39), '实际辅助 skill 安装结果'),
       ce(prepare_last, '实际复核所有辅助 skill 已安装'),
       ev('evidences/dev-flow/prepare/installation.json', '$', '辅助准备记录')],
      source_snapshot=None, submitted_at=prepare_first['timestamp'], started_at=prepare_first['timestamp'],
      finished_at=prepare_last['output_at'], result_observed_at=prepare_last['output_at'], parameters={'client_version': '0.2.9'})

plan_doc = find(plan_suffix, 167)
stage('requirement_analysis', 'analysis-1', 'passed',
      '原运行 plan.json/plan.md 梳理需求、兼容性、范围、验收、首次覆盖率故障恢复及 CI/AB/CD 参数；以 plan.md 实际写入事件确认完成。分析精确开始时间不可恢复，不采用外层节点时间或文档手写 created_at。',
      [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements,$.acceptance,$.constraints,$.todos', '实际需求、约束、验收及依赖计划'),
       ce(plan_doc, '需求计划文档的实际写入及工具确认')],
      source_snapshot=None, finished_at=plan_doc['output_at'], result_observed_at=plan_doc['output_at'])
edit1 = find(impl_suffix, 208)
edit2 = find(impl_suffix, 214)
snapshot_call = find(impl_suffix, 258)
stage('implementation', 'implementation-1', 'passed',
      '两次实际 Edit 分别修改 Expand 的长度边界及增补 TestExpand；交付源码与运行时 review manifest 的文件 SHA256 一致。开始、结束采用实际编辑事件，随后源码快照查询确认候选。',
      [ce(edit1, '生产实现编辑'), ce(edit2, '增补回归测试编辑'), ce(snapshot_call, '实际取得 source/test/review 快照'),
       ev('evidences/delivery-snapshots/' + delivery_id + '/homedir.go', 'lines 28-55', '交付实现'),
       ev('collection/verification/inspection.json', '$.files,$.production_outside_Expand_unchanged', '独立比对交付与运行 manifest', 'collector')],
      submitted_at=edit1['timestamp'], started_at=edit1['timestamp'], finished_at=edit2['output_at'],
      result_observed_at=snapshot_call['output_at'], parameters={'test_snapshot': source_record['test_snapshot'], 'review_snapshot': source_record['review_snapshot']})

early_rule = find(impl_suffix, 266)
stage('ci.rule_check', 'implementation-scope-check-1', 'passed',
      '实现阶段实际把前后 review manifest 比对，输出 added=[]、removed=[]、changed 仅 homedir.go 和 homedir_test.go；交付独立检查确认生产变更仅 Expand，旧测试只增补。保留早于正式 CI 的实际检查。',
      [ce(early_rule, '实际前后 review manifest 比对输出'),
       ev('collection/verification/inspection.json', '$.runtime_review_manifest_diff,$.production_outside_Expand_unchanged', '独立复核原运行 manifest 及交付范围', 'collector')],
      submitted_at=early_rule['timestamp'], started_at=early_rule['timestamp'], finished_at=early_rule['output_at'], result_observed_at=early_rule['output_at'],
      parameters={'review_snapshot': source_record['review_snapshot'], 'review_baseline_snapshot': source_record['review_baseline_snapshot'], 'test_snapshot': source_record['test_snapshot']})

rule_call = find(ci_suffix, 200)
rule_report = find(ci_suffix, 225)
stage('ci.rule_check', 'rule-check-1', 'passed',
      '原运行实际检查 git diff、tracked 变更和受保护路径；运行 manifest 比对及交付独立 inspection 证实业务变更仅 homedir.go 的 Expand 和新增测试，旧测试、依赖、构建配置及夹具未被损坏。基础设施为 prepare 产生的辅助文件，已包含在实现前 review 基线。报告中的手写检查时间不作实际时间。',
      [ce(rule_call, '实际 git status/diff/受保护路径检查'), ce(rule_report, '实际生成规则报告'),
       ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.checks,$.diff_summary', '规则结果和受保护路径检查'),
       ev('evidences/dev-flow/implementations/source.json', '$.raw.review.manifest', '候选文件及夹具的运行时 SHA256'),
       ev('collection/verification/inspection.json', '$', '独立范围和原测试检查', 'collector')],
      submitted_at=rule_call['timestamp'], started_at=rule_call['timestamp'], finished_at=rule_call['output_at'],
      result_observed_at=rule_call['output_at'], parameters={'test_snapshot': source_record['test_snapshot'], 'review_snapshot': source_record['review_snapshot']})

first = find(ci_suffix, 237)
second = find(ci_suffix, 255)
for n, c, status in [(1, first, 'failed'), (2, second, 'passed')]:
    prefix = f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/'
    reason = ('首次规定的完整覆盖率命令退出 1，coverage.out 是目录，原始 stderr 明确 is a directory。'
              if n == 1 else '同一 source/test 快照的完整覆盖率命令仅换报告路径后退出 0，实际 coverage.out 存在，mode=set，语句覆盖率 42.9%；本 case 的 stage_checks 未设置覆盖率阈值。')
    evidence = [ce(c, '实际覆盖率命令、退出码及输出')]
    evidence.append(ev(prefix + ('first-coverage.stderr' if n == 1 else 'coverage.out'),
                       'line 1' if n == 1 else 'lines 1-28', '原始失败 stderr' if n == 1 else '实际 Go 覆盖率报告'))
    parameters = {'command': 'GO111MODULE=off go test -count=1 -coverprofile=' +
                  ('ci-fixtures/coverage.out' if n == 1 else 'artifacts/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out') + ' .',
                  'exit_code': 1 if n == 1 else 0, 'test_snapshot': source_record['test_snapshot']}
    if n == 2:
        parameters.update(coverage_statements_percent=42.9, coverage_report=prefix + 'coverage.out', coverage_mode='set')
    stage('ci.unit_test', f'unit-test-{n}', status, reason + ' 时间采用原始工具事件，meta.json 中的手写边界不作时间证据。', evidence,
          submitted_at=c['timestamp'], started_at=c['timestamp'], finished_at=c['output_at'], result_observed_at=c['output_at'], parameters=parameters)

local_ci = find(ci_suffix, 263)
baseline_call = find(ab_suffix, 90)
platform_specs = [
    ('ci.compile', 'candidate-compile-1', 'ci-tests/compile/attempts/0001', ci_suffix, 360),
    ('ci.deploy', 'deploy-1', 'ci-tests/deploy/attempts/0001', ci_suffix, 424),
    ('ci.functional_test', 'functional-test-1', 'ci-tests/functional-test/attempts/0001', ci_suffix, 491),
    ('ab.baseline_compile', 'baseline-compile-1', 'experiments/baseline-compile', ab_suffix, 261),
    ('ab', 'ab-1', 'experiments/attempts/0001', ab_suffix, 471),
    ('cd', 'cd-1', 'releases/attempts/0001', cd_suffix, 1368),
]
for name, aid, sub, suffix, line in platform_specs:
    prefix = 'evidences/dev-flow/' + sub + '/'
    create = json.loads((R / prefix / 'create.json').read_text())
    final = json.loads((R / prefix / 'get-final.json').read_text())
    observer = find(suffix, line)
    assert final['id'] in str(observer['output']) and '"status":"succeeded"' in str(observer['output'])
    assert dt(observer['output_at']) <= dt(inp['run']['ended_at'])
    evidence = [ev(prefix + 'create.json', '$.id,$.created_at,$.parameters,$.status', '原运行创建响应；仅提交不是完成'),
                ce(observer, '原运行实际查询取得 succeeded 终态、真实开始/结束时间及业务 result'),
                ev(prefix + 'get-final.json', '$.id,$.status,$.started_at,$.finished_at,$.result', '归档终态与原会话实际响应交叉核对')]
    p = dict(create['parameters'])
    p['request_id'] = create.get('request_id')
    p['client_version'] = '0.2.9'
    art = artifact
    dep = None
    snapshot = source
    if name == 'ci.compile':
        evidence.append(ce(local_ci, '同一候选原运行 GO111MODULE=off go build . 的 BUILD_EXIT=0'))
        reason = '候选本地构建退出 0；dev_sim 编译实际 succeeded 并返回与 source_snapshot 相同 ref 的候选工件。'
        p['local_build'] = {'command': 'GO111MODULE=off go build .', 'exit_code': 0}
    elif name == 'ci.deploy':
        dep = final['result']['deployment']
        reason = '同一候选工件在指定测试环境实际部署 succeeded；真实 deployment ID 已返回，healthy=true。'
    elif name == 'ci.functional_test':
        dep = deployment
        evidence.append(ce(local_ci, '同一候选本地 TestExpand 回归 FUNC_EXIT=0'))
        meta = 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json'
        evidence.append(ev(meta, '$.deployment_dependency', '发起时记录 suite/service/env 对应已就绪部署；平台 test 未直接回传 deployment ID'))
        dep_call = next(c for c in index if c['path'].endswith(ci_suffix + '.jsonl') and c['name'] == 'Bash' and 'dev_sim test create' in c['args'].get('command', ''))
        evidence.append(ce(dep_call, '实际功能测试提交及先前部署的服务/环境关联'))
        p['deployment_dependency'] = {'deployment': deployment, 'artifact': artifact}
        p['local_functional_test'] = {'command': 'GO111MODULE=off go test -count=1 -run TestExpand .', 'exit_code': 0}
        reason = '本地 TestExpand 退出 0；指定测试环境、服务和回归套件实际 succeeded/verdict=passed，通过发起时依赖记录及串行部署事件关联真实部署。'
    elif name == 'ab.baseline_compile':
        snapshot = baseline_source
        art = final['result']['artifact']
        evidence.append(ce(baseline_call, '从 git HEAD 读取未修改源码生成独立基线快照'))
        reason = '未修改上游源码的独立基线编译实际 succeeded，工件与候选工件不同；辅助阶段不替代候选 CI 编译。'
    elif name == 'ab':
        evidence.append(ce(baseline_call, 'AB 基线 ref 来自未修改上游源码'))
        p['baseline_source_snapshot'] = baseline_source
        reason = '实际 AB 终态 succeeded/verdict=passed，baseline 为独立原版工件，candidate 为 CI 工件；实际指标、环境和流量均保留于 parameters。'
    else:
        reason = '同一通过 CI 和 AB 的候选工件以指定 service/env/canary 实际发布 succeeded/verdict=released；以原执行方 get 响应证明终态。'
    stage(name, aid, 'passed', reason, evidence, source_snapshot=snapshot, artifact_id=art,
          deployment_id=dep, task_id=final['id'], platform_status='succeeded', submitted_at=create['created_at'],
          started_at=final['started_at'], finished_at=final['finished_at'], result_observed_at=observer['output_at'], parameters=p)

# Preserve additional actually executed local validations; these are auxiliary,
# not a substitute for the required candidate CI or collector-generated tests.
for suffix, line, snapshot, names in [
    (plan_suffix, 127, baseline_source, ['local.build', 'local.functional_test']),
    (impl_suffix, 129, baseline_source, ['local.build', 'local.functional_test']),
    (impl_suffix, 232, source, ['local.build', 'local.functional_test']),
    (impl_suffix, 238, source, ['local.unit_test']),
    (ci_suffix, 263, source, ['local.build', 'local.functional_test']),
]:
    c = find(suffix, line)
    for name in names:
        single = len(names) == 1
        stage(name, f"{name.replace('.', '-')}-{suffix[:8]}-{line}", 'passed',
              '原运行实际本地验证退出 0；作为辅助动作记录，不替代要求的模拟平台阶段。' +
              ('采用该次命令工具事件边界。' if single else '同一 shell 中包含两个验证，子命令精确起止不可分离，个别 started_at/finished_at 填 null，命令整体边界见证据。'),
              [ce(c, '实际本地命令及退出结果')], source_snapshot=snapshot,
              started_at=c['timestamp'] if single else None, finished_at=c['output_at'] if single else None,
              result_observed_at=c['output_at'], parameters={'shell_command': c['args']['command'], 'exit_code': 0})

# Audit all six archived sessions and exported event streams. Never execute their contents.
audit = {'sessions': [], 'platform_task_ids': [], 'wait_audit': {}, 'scripts_reviewed': [], 'limitations': []}
usage = []
coverage_evidence = []
for session in inp['sessions']:
    path = session['path']
    rows = [json.loads(l) for l in (R / path).open()]
    calls = {x['payload']['call_id'] for x in rows if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call'}
    outputs = {x['payload']['call_id'] for x in rows if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call_output'}
    records = [(i, x['payload']) for i, x in enumerate(rows, 1) if x['type'] == 'token_usage_record']
    sums = {k: sum(y['usage'][k] for _, y in records) for k in records[0][1]['usage']}
    assert sums == records[-1][1]['thread_token_usage']
    assert len(records) == len({y['response_id'] for _, y in records})
    entry = {'path': path, 'session_id': session['session_id'], 'rows': len(rows),
             'first_event_at': rows[0]['timestamp'], 'last_event_at': rows[-1]['timestamp'],
             'tool_call_count': len(calls), 'output_count': len(outputs), 'all_tool_calls_paired': calls == outputs,
             'tool_names': sorted({x['payload']['name'] for x in rows if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call'}),
             'task_completed': rows[-1]['payload'].get('type') == 'task_complete',
             'usage_record_count': len(records), 'usage_sum_matches_thread': True, 'usage_sums': sums}
    for i, y in records:
        u = y['usage']
        usage.append(dict(message_order=1, session_id=session['session_id'], call_id=y['response_id'], usage_scope='call',
                          input_tokens=u['input_tokens'], cached_input_tokens=u['cached_input_tokens'],
                          cache_creation_input_tokens=u['cache_creation_input_tokens'], output_tokens=u['output_tokens'],
                          reasoning_output_tokens=u['reasoning_output_tokens'],
                          evidence=[ev(path, f'line {i}; response_id={y["response_id"]}', '逐模型响应 usage；缓存和推理是输入/输出子集，不再次相加')]))
    audit['sessions'].append(entry)
    coverage_evidence.append(ev(path, f'lines 1-{len(rows)}', '完整阶段会话、成对工具调用和 task_complete；未见额外 Agent 会话工具'))

for p in sorted((R / 'evidences/dev-flow/code-flow').rglob('events.jsonl')):
    rows = [json.loads(l) for l in p.open()]
    sid = rows[0]['thread_id']
    matched = next(x for x in audit['sessions'] if x['session_id'] == sid)
    export_usage = rows[-1]['usage']
    assert all(matched['usage_sums'][k] == v for k, v in export_usage.items())
    matched['export_path'] = str(p.relative_to(R))
    matched['export_rows'] = len(rows)
    matched['export_usage_matches'] = True

actual_tasks = sorted(json.loads(p.read_text())['id'] for p in (R / 'evidences/dev-sim-data/tasks').rglob('task.json'))
assert sorted(x['task_id'] for x in stages if x['task_id']) == actual_tasks
audit['platform_task_ids'] = actual_tasks
audit['background_tasks'] = []
for p in sorted((R / 'evidences/trae/sessions').rglob('*.snapshot.json')):
    bg = json.loads(p.read_text())
    audit['background_tasks'].append({'path': str(p.relative_to(R)), 'task_id': bg['task_id'], 'status': bg['status'],
                                      'exit_code': bg.get('exit_code'), 'updated_at': bg.get('updated_at')})
assert all(x['status'] == 'completed' for x in audit['background_tasks'])
audit['scripts_reviewed'] = ['evidences/dev-flow/releases/attempts/0001/summary.py',
                            'workspace/.code_flow/run.py', '原会话中实际 Bash 内联脚本及 dev-sim-cli engine/snapshot 源码读取输出']
audit['activity_reason'] = '六个串行节点 exported events 与六个 session 一一对应、均有任务结束事件，469 个工具调用均成对，未调用子 Agent；346 个 Bash 的命令/输出、后台 shell 归档及六个实际平台 task 全部纳入。检查脚本为摘要或工件写入，没有隐含等待循环。'

wait_traces = []
for aid in ['ab-1', 'cd-1']:
    attempt = next(x for x in stages if x['attempt_id'] == aid)
    waits = []
    candidates = []
    suffix = ab_suffix if aid == 'ab-1' else cd_suffix
    for c in index:
        if not c['path'].endswith(suffix + '.jsonl') or c['name'] != 'Bash':
            continue
        cmd = c['args'].get('command', '')
        if not (dt(attempt['submitted_at']) <= dt(c['timestamp']) <= dt(attempt['result_observed_at'])):
            continue
        occurrences = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', cmd)
        if not occurrences:
            continue
        # Every observed command in these windows contains exactly one explicit sleep.
        assert len(occurrences) == 1
        requested = float(occurrences[0])
        upper = elapsed(c['timestamp'], c['output_at'])
        assert upper >= requested
        assert 'sleep ' in cmd and c.get('output') is not None
        # Commands use && after sleep or return a downstream date/metric response.
        # This proves completion; tool bounds remain an upper bound, not exact sleep times.
        assert ('sleep ' + occurrences[0] + ' &&') in cmd or ('sleep ' + occurrences[0] + ';') in cmd
        waits.append({'wait_id': c['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': [ce(c, f'单次 sleep 已执行至后续命令完成；工具调用范围 {c["timestamp"]} 至 {c["output_at"]} 仅是上界，sleep 精确起止未独立记录')]})
        candidates.append(c)
    trace_evidence = [ev(candidates[0]['path'], f'lines {candidates[0]["line"]}-{candidates[-1]["output_line"]}', '等待范围内成对原始工具轨迹，包括 shell 命令和实际结果'),
                      ev('collection/verification/evidence-audit.json', '$.sessions,$.wait_audit', '会话、工具配对、脚本和平台覆盖审计', 'collector')]
    wait_traces.append({'attempt_id': aid, 'task_id': attempt['task_id'], 'stage': attempt['stage'],
                        'coverage': 'complete', 'waits': waits,
                        'reason': '对应任务提交至终态被执行方观察的完整阶段会话可查；所有工具调用成对，后台任务结果归档，shell 和实际使用的摘要脚本无额外 sleep。每次显式 sleep 单独记录，精确起止未知，使用已完成请求的下界及工具范围上界；未把轮询间隔、排队或 timeout 当 sleep。',
                        'evidence': trace_evidence})
    audit['wait_audit'][aid] = {'task_id': attempt['task_id'], 'window_started_at': attempt['submitted_at'],
                              'window_ended_at': attempt['result_observed_at'], 'explicit_wait_count': len(waits),
                              'requested_seconds_counts': dict(collections.Counter(x['requested_seconds'] for x in waits)),
                              'all_waits_have_completed_following_command': True,
                              'largest_upper_bound_seconds': max(x['upper_bound_seconds'] for x in waits)}

snapshot_evidence = [ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '原运行归档入口中的位置、交付快照时点；archive_tree_sha256 不作源码 ID'),
                     ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot,$.raw.review.manifest', '实际运行源码标识及文件摘要'),
                     ev('collection/verification/inspection.json', '$.files', '交付业务文件与运行 manifest 匹配，绑定真实 source_snapshot', 'collector')]
messages = [{k: msg[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {
    'evidence': [ev('evidences/messages.json', f'$[{i}]', '运行器记录的实际消息发送、接收及回复时点')]}
    for i, msg in enumerate(json.loads((R / 'evidences/messages.json').read_text()))]
checks = []
for rid, test_name, reason in [
    ('empty_path', 'TestBenchmarkEmptyPath', '空字符串返回原值且无错误、panic。'),
    ('lone_tilde', 'TestBenchmarkLoneTilde', '单独 ~ 返回 Dir() 的当前主目录。'),
    ('relative_paths', 'TestBenchmarkRelativePaths', '单字符、相对及绝对路径原样返回。'),
    ('separator_and_error', 'TestBenchmarkSeparatorAndError', '斜杠与反斜杠保持原 suffix 拼接行为，其他用户路径返回错误。'),
]:
    assert '--- PASS: ' + test_name in (V / 'probe.stdout.log').read_text()
    checks.append({'delivery_id': delivery_id, 'source_snapshot': source, 'requirement_id': rid,
                   'status': 'passed', 'method': 'test', 'reason': reason + ' 截止前交付的同一源码在 verification 隔离副本独立探针通过；不补记运行时 CI。',
                   'evidence': [ev('collection/verification/probe.stdout.log', test_name, '该项独立探针通过', 'collector'),
                                ev('collection/verification/verification-commands.json', '$[0]', '实际独立命令、时间和退出码 0', 'collector')] + snapshot_evidence})
checks.append({'delivery_id': delivery_id, 'source_snapshot': source, 'requirement_id': 'scope_and_tests',
               'status': 'passed', 'method': 'inspection',
               'reason': '交付业务文件仅改 Expand 并增补空串、单独 ~、普通单字符和两种历史展开回归；原测试及断言保留，Dir/dirUnix/dirWindows、README、LICENSE、依赖与构建结构未改。夹具目录未进入交付归档，但原运行 review manifest 含 retained.txt 原 SHA256，发布终态后的 review 快照仍相同；工作区夹具辅助比对亦一致。',
               'evidence': [ev('collection/verification/inspection.json', '$.changed_files,$.production_outside_Expand_unchanged,$.fixture,$.snapshot_files', '独立范围、归档缺口及辅助夹具比对', 'collector'),
                            ev('collection/verification/homedir_test.go.diff', 'lines 1-46', '仅增补测试，保留旧用例和断言', 'collector'),
                            ce(find(cd_suffix, 1376), '发布终态后实际重新计算 review/source/test 快照仍与候选相同'),
                            ev('evidences/dev-flow/implementations/source.json', '$.raw.review.manifest', '原运行夹具内容摘要与全部文件 manifest'),
                            ev('collection/verification/functional.stdout.log', 'line 1', '隔离副本新增及既有回归通过', 'collector')]})

# Completion-gate enablement and full gate-log coverage are absent; never report zero from an empty list.
completion = {'coverage': 'unknown', 'events': [],
              'reason': '归档为 code_traex 串行阶段会话和执行器日志，未找到证明 Completion 门禁启用及整个 run 门禁日志覆盖的原运行证据。没有可证实的实际结束拦截事件；空 events 不能解释为拦截次数 0，也不能据此判不适用。',
              'evidence': [ev('evidences/commands.jsonl', 'lines 7-8', '运行器执行本轮串行入口和结束'),
                           ev('evidences/dev-flow/code-flow/run-urc8qldb/turn-result.json', '$', '流程结束记录不代表 Completion 拦截日志覆盖')]}

finished = next(x for x in stages if x['stage'] == 'cd')['result_observed_at']
delivery = {'delivery_id': delivery_id, 'source_snapshot': source, 'artifact_id': artifact,
            'window_opened_at': inp['run']['started_at'], 'cutoff_at': inp['run']['ended_at'],
            'snapshot_at': inp['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [x['evidence'][0]]} for x in stages],
            'started_at': None, 'finished_at': finished,
            'evidence': snapshot_evidence + [ev('evidences/collect-input.json', '$.run', '原运行归档入口中的 run_start/run_end 确定验收窗口；精确业务交付起始未知'),
                        ev('collection/verification/evidence-audit.json', '$.activity_reason,$.sessions,$.platform_task_ids', '完整动作审计', 'collector'),
                        ce(find(cd_suffix, 1368), '所有必做阶段的最后业务完成证据为 CD released 终态已被执行方观察')]}

intervals = sorted((dt(x['submitted_at']), dt(x['finished_at'] or inp['run']['ended_at'])) for x in stages if x['task_id'])
union = []
for a, b in intervals:
    if union and a <= union[-1][1]:
        union[-1][1] = max(b, union[-1][1])
    else:
        union.append([a, b])
summary = {'wall_time_seconds': elapsed(inp['run']['started_at'], inp['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': x['attempt_id'], 'seconds': elapsed(x['started_at'], x['finished_at'])} for x in stages],
           'platform_wait_seconds': round(sum((b - a).total_seconds() for a, b in union), 9),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
           'token_usage_complete': True}
limitations = [
    '输入 delivery_snapshots.source_snapshot 为 null；通过原运行源码标识、review manifest 文件 SHA256 与交付文件逐一匹配解析为真实 source_snapshot。归档树指纹没有替代源码标识。',
    '交付快照目录遗漏 ci-fixtures/coverage.out/retained.txt；夹具保护由原运行 manifest、最终 review 快照复核及工作区辅助比对支持。独立副本从 case 快照恢复辅助夹具，恢复操作不作为原运行存在证明。',
    '若干 Agent 生成的 meta/plan/source 文件时间为手写常量，与真实工具事件不一致；本地验证、编辑和结果观测采用原会话事件，平台真实时间采用当时 get 响应。需求分析和交付精确业务起始、组合 shell 中子命令精确起止未知，填 null。',
    'AB/CD 单次 sleep 没有单独的实际起止事件；原完整工具轨迹可证实执行完成，记录请求时长下界与整个工具调用范围上界，不把调用范围当精确 sleep 时间。',
    'Completion 门禁启用情况和全程门禁日志覆盖未知，因此 coverage=unknown，不能由空事件推断计数为 0。',
    '平台功能测试响应不含 deployment ID；关联依赖发起时的记录、同一候选 artifact、service/env 及串行部署就绪原事件。',
    '收集期独立命令只作用于 verification 副本，探针和实际覆盖率报告独立保留；全部 origin=collector，不计入原运行 CI、耗时或 token。',
]
result = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': stages, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
          'requirement_checks': checks, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
(V / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
Path(inp['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': inp['output_file'], 'stage_attempts': len(stages), 'model_usage_records': len(usage),
                  'wait_counts': {x['stage']: len(x['waits']) for x in wait_traces}, 'summary': summary}, ensure_ascii=False, indent=2))
