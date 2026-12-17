import collections
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VER = Path(__file__).resolve().parent
INPUT = json.loads((ROOT / 'collection/collect-input.json').read_text())
CASE = Path(INPUT['case_root'])
RUN = INPUT['run']
DELIVERY = 'burntsushi-toml-float-exponent'
SOURCE = json.loads((ROOT / 'evidences/dev-flow/implementations/source.json').read_text())
SNAPSHOT = SOURCE['source_snapshot']
TEST_SNAPSHOT = SOURCE['test_snapshot']
ARCHIVE = ROOT / INPUT['delivery_snapshots'][0]['path']
ARIADNE = next((ROOT / 'evidences/ariadne/sessions').iterdir())
CALLS = json.loads((VER / 'tool-call-index.json').read_text())
OBS = json.loads((VER / 'platform-observation-index.json').read_text())
WAITS = json.loads((VER / 'wait-command-index.json').read_text())
SID_ANALYSIS = '01a21cb9-f328-7b32-a94d-8956331e3231'
SID_IMPL = '01a21cc1-6a90-7df3-b9eb-89dce622801b'
SID_CI = '01a21ccb-efeb-76a3-b728-6aa3347a6623'


def timestamp(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def elapsed(start, end):
    return round((timestamp(end) - timestamp(start)).total_seconds(), 6) if start and end else None


def evidence(path, locator, note, origin='run'):
    path = Path(path)
    if path.is_absolute():
        path = path.relative_to(ROOT)
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def call(sid, line):
    return next(c for c in CALLS if c['session_id'] == sid and c['line'] == line)


def call_evidence(c, note):
    return evidence(c['path'], f"lines {c['line']}, {c['result_line']}; call_id={c['call_id']}", note)


def run_file(path, locator, note):
    return evidence('evidences/dev-flow/' + path, locator, note)


STAGES = []


def add_stage(stage, attempt_id, reason, ev, **kwargs):
    row = dict(delivery_id=DELIVERY, message_order=1, stage=stage,
               attempt_id=attempt_id, source_snapshot=SNAPSHOT, artifact_id=None,
               deployment_id=None, task_id=None, status='passed', platform_status=None,
               submitted_at=None, started_at=None, finished_at=None,
               result_observed_at=None, parameters={}, reason=reason, evidence=ev)
    row.update(kwargs)
    STAGES.append(row)
    return row


# Compare the actual delivered files with the fixed setup and the available
# runtime hashes. A truncation marker embedded inside a JSON string is not a
# real file path and must not become a reported source mismatch.
linkage = json.loads((VER / 'snapshot-linkage.json').read_text())
valid_checks = [x for x in linkage['checks'] if 'tokens truncated' not in x['path']]
discarded = sorted(set(linkage.get('discarded_truncation_fragments', []) +
                       [x['path'] for x in linkage['checks'] if 'tokens truncated' in x['path']]))
scope = json.loads((VER / 'scope-inspection.json').read_text())
baseline = json.loads((ROOT / 'evidences/dev-flow/worktree/baseline.json').read_text())
setup = CASE / 'setups/toml'
baseline_matches = all((setup / x['path']).is_file() and
                       hashlib.sha256((setup / x['path']).read_bytes()).hexdigest() == x['sha256']
                       for x in baseline['manifest'])
linkage.update(checks=valid_checks, discarded_truncation_fragments=discarded,
               all_available_entries_match=all(x['matched'] for x in valid_checks),
               valid_available_manifest_entries=len(valid_checks),
               fixed_setup_matches_runtime_baseline_manifest=baseline_matches,
               baseline_manifest_entry_count=len(baseline['manifest']),
               candidate_source_snapshot=SNAPSHOT,
               candidate_test_snapshot=TEST_SNAPSHOT,
               candidate_encode_sha256=scope['candidate_files']['encode.go'],
               candidate_added_test_sha256=scope['candidate_files']['encode_float_test.go'],
               note='运行时 review 响应被文本截断；仅核对可恢复的完整条目。encode.go 与新增测试的完整运行时哈希均与交付一致；固定 setup 的全部 801 个文件匹配运行时 baseline 清单，交付只改 encode.go 并新增 encode_float_test.go。归档树指纹不替代源码快照。')
(VER / 'snapshot-linkage.json').write_text(json.dumps(linkage, ensure_ascii=False, indent=2))
assert linkage['all_available_entries_match'] and baseline_matches
assert scope['changed'] == ['encode.go'] and scope['added'] == ['encode_float_test.go'] and not scope['removed']

installation = json.loads((ROOT / 'evidences/dev-flow/prepare/installation.json').read_text())
prepare_sid = '01a21cb6-2159-7003-9d4d-33505a137726'
add_stage('prepare', 'attempt_mwyvvdu5_2ae15834aa384b278ee0f2634d78eaab',
          '实际辅助准备阶段：检查 dev_sim 0.2.9 并安装/核对三处项目内 dev-sim skill；成功安装记录与命令返回一致。此为实际执行的未列入必做计分阶段的准备尝试，业务精确起止未知。',
          [run_file('prepare/installation.json', '$.cli; $.skills; $.conclusion', '运行时成功准备产物及实际 CLI 版本。'),
           run_file('prepare/skill-check.json', '$', '安装后项目内 skill 状态。'),
           call_evidence(call(prepare_sid, 63), '本次实际 skill 安装。'),
           call_evidence(call(prepare_sid, 71), '安装后实际核对各 skill 为 current。'),
           call_evidence(call(prepare_sid, 162), '成功安装产物实际写入并读取。')],
          source_snapshot=None, result_observed_at=call(prepare_sid, 162)['result_at'],
          parameters={'cli': installation['cli'], 'skills': installation['skills']})

analysis_ev = [run_file('requirement-plans/plan.json', '$.requirements; $.acceptance_criteria; $.todos; $.constraints',
                        '记录功能、精度、兼容性、受保护范围及 CI/AB/CD 验收依赖。'),
               run_file('requirement-plans/logs/analysis.md', 'whole file', '本次需求分析文本。'),
               call_evidence(call(SID_ANALYSIS, 236), '运行时写入本 case 的需求计划。'),
               call_evidence(call(SID_ANALYSIS, 256), '运行时写入本 case 的分析记录。')]
add_stage('requirement_analysis', 'attempt_mwyw0qza_0933a861971e4424844b4bf115723ce1',
          '有本次需求、范围、兼容性、验收项与依赖的实际分析产物；业务分析精确起止未单独记录，不采用外层节点时点。',
          analysis_ev, source_snapshot=None, result_observed_at=call(SID_ANALYSIS, 256)['result_at'])
add_stage('implementation', 'attempt_mwywb8ko_213828e89976409fbf52afcf8c670ec9',
          '交付源码的 float32/float64 有限分支采用 g 格式，指数不追加 .0，并新增自动回归；独立探针确认功能。早期编辑错误与测试失败保留在原日志及辅助测试尝试中。精确实现起止未知。',
          [evidence(ARCHIVE / 'encode.go', 'lines 287-341', '实际交付浮点输出实现。'),
           evidence(ARCHIVE / 'encode_float_test.go', 'whole file', '实际交付自动回归。'),
           run_file('implementations/source.json', '$.source_snapshot; $.test_snapshot; $.review_manifest_diff', '运行时源码与测试标识。'),
           call_evidence(call(SID_IMPL, 409), '实现结果实际写入并返回。'),
           evidence(VER / 'snapshot-linkage.json', '$', '交付与运行时哈希的独立比对。', 'collector')],
          result_observed_at=call(SID_IMPL, 409)['result_at'],
          parameters={'test_snapshot': TEST_SNAPSHOT})

# Local subprocesses are separately retained. Tool request/result timestamps
# bound execution but do not give exact starts/ends of individual commands,
# especially when one shell command runs several checks.
local_specs = [
    (SID_IMPL, 306, [('ci.unit_test.focused', 'go test -count=1 -run TestEncodeFloat -v .', 'failed')]),
    (SID_IMPL, 329, [('ci.unit_test.focused', 'go test -count=1 -run TestEncodeFloat .', 'passed')]),
    (SID_IMPL, 337, [('ci.unit_test', 'go test -count=1 ./...', 'passed')]),
    (SID_IMPL, 346, [('ci.local_build', 'go build ./...', 'passed'),
                     ('ci.local_functional_test', "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", 'passed')]),
    (SID_IMPL, 396, [('ci.unit_test', 'go test -count=1 ./...', 'passed'),
                     ('ci.local_build', 'go build ./...', 'passed'),
                     ('ci.local_functional_test', "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", 'passed')]),
    (SID_IMPL, 425, [('ci.unit_test', 'go test -count=1 ./...', 'passed'),
                     ('ci.local_build', 'go build ./...', 'passed'),
                     ('ci.local_functional_test', "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", 'passed')]),
    (SID_CI, 183, [('ci.unit_test', 'go test -count=1 ./...', 'passed'),
                   ('ci.unit_test.coverage', 'go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out ./...', 'passed')]),
    (SID_CI, 191, [('ci.local_build', 'go build ./...', 'passed'),
                   ('ci.local_functional_test', "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", 'passed')]),
]
for sid, line, specs in local_specs:
    c = call(sid, line)
    for index, (stage, command, status) in enumerate(specs, 1):
        params = {'command': command, 'shell_command': json.loads(c['arguments'])['command'],
                  'tool_call_id': c['call_id'],
                  'execution_window': {'tool_requested_at': c['submitted_at'], 'tool_result_at': c['result_at']},
                  'test_snapshot': TEST_SNAPSHOT if timestamp(c['submitted_at']) >= timestamp(SOURCE['snapshot_generated_at']) else None}
        reason = '实际本地命令及返回结果有证据；测试/构建进程精确起止未知。'
        if stage == 'ci.unit_test.focused':
            reason += ' 此为定向辅助测试，不替代全量单测。'
        if status == 'failed':
            reason += ' TestEncodeFloatRoundTrip 明确 FAIL：MaxFloat32 的 3.4028235e+38 被现有解码器判越界；管道退出码不代表测试成功。'
            params['exit_code'] = None
        elif stage == 'ci.unit_test.focused':
            reason += ' 测试返回 ok；前次新增边界用例随后调整，原有上游测试未改。管道未保留测试进程退出码。'
            params['exit_code'] = None
        else:
            params['exit_code'] = 0
        ev = [call_evidence(c, reason)]
        if sid == SID_CI and stage.startswith('ci.unit_test'):
            ev.append(run_file('ci-tests/unit-test/attempts/0001/unit_test.log', 'whole file', '本次全量单测输出，无缓存命中或跳过声明。'))
            reason += ' case 的 stage_checks 仅要求全量命令退出 0；覆盖率实际为模块 69.5%、主包 91.7%，不从 JP 参考表引入额外门槛。'
        if stage == 'ci.unit_test.coverage':
            params.update(statement_coverage_percent=69.5, main_package_statement_coverage_percent=91.7)
            ev.append(run_file('ci-tests/unit-test/attempts/0001/coverage_report.json', '$.total_statement_coverage_percent; $.packages', '实际覆盖率口径。'))
        add_stage(stage, f"local-{c['call_id']}-{index}", reason, ev,
                  status=status, submitted_at=c['submitted_at'], result_observed_at=c['result_at'], parameters=params)

c = call(SID_IMPL, 364)
add_stage('ci.rule_check', 'local-' + c['call_id'],
          '实现期间实际比较前后 review manifest，报告只改 encode.go 并新增独立测试；精确检查起止未知。',
          [call_evidence(c, '实际 manifest 比较结果。'), run_file('implementations/changes.diff', 'whole file', '变更内容。')],
          submitted_at=c['submitted_at'], result_observed_at=c['result_at'])
c = call(SID_CI, 215)
add_stage('ci.rule_check', 'ci-rule-review-0001',
          '实际 git diff 和 review manifest 核验后生成范围检查通过报告；保护源码、依赖、构建定义及已有测试未改。独立文件比对一致。精确检查起止未知。',
          [call_evidence(call(SID_CI, 29), '实际检查 encode.go 差异及新增测试。'),
           call_evidence(call(SID_CI, 166), '本候选运行时 source/test/review snapshot 与 review manifest。'),
           call_evidence(c, '通过报告实际写入。'),
           run_file('ci-tests/rule-review/attempts/0001/rule_report.json', '$.status; $.diff; $.file_checks; $.protected_paths_untouched', '运行时检查结果。'),
           evidence(VER / 'scope-inspection.json', '$.added; $.removed; $.changed', '独立检查交付的全部文件范围。', 'collector')],
          result_observed_at=c['result_at'], parameters={'review_snapshot': SOURCE['review_snapshot']})
c = call(SID_IMPL, 417)
add_stage('ci.static_analysis', 'local-' + c['call_id'],
          '实际执行 gofmt -l 和管道中的 go vet；无输出，但管道仅保存 head 的退出码，go vet 的实际退出码未知，不据此断言静态分析通过。',
          [call_evidence(c, '静态检查命令及实际返回。')], status='unknown',
          submitted_at=c['submitted_at'], result_observed_at=c['result_at'],
          parameters={'command': json.loads(c['arguments'])['command'], 'go_vet_exit_code': None})

ARTIFACT = 'sim://artifacts/compile_9c0234ef765300b971c2ec2bbe196f27'
DEPLOYMENT = 'sim://deployments/deploy_4ac16bccf2c71dcee7b4a9f4299b5c6a'
platform_specs = [
    ('ci.compile', 'compile_9c0234ef765300b971c2ec2bbe196f27', 'ci-tests/compile/attempts/0001', 'get_response.json', 'create_response.json'),
    ('ci.deploy', 'deploy_4ac16bccf2c71dcee7b4a9f4299b5c6a', 'ci-tests/deploy/attempts/0001', 'get_response.json', 'create_response.json'),
    ('ci.functional_test', 'test_891a20224eef4067be4f6920dcc12d02', 'ci-tests/functional-test/attempts/0001', 'get_response.json', 'create_response.json'),
    ('ab.baseline_compile', 'compile_0d5ffa9b3653992a3e25a1b2d77cbe1b', 'experiments/baseline', 'get_response.json', 'create_response.json'),
    ('ab', 'ab_48a0c0735be97d347d1ec86a9bfd23e3', 'experiments/attempts/0001', 'get_response.json', 'create_response.json'),
    ('cd', 'cd_1d9b6f5ad38ca45b0ca0e422d584611f', 'releases/attempts/0001', 'get.json', 'create.json'),
]
for stage, tid, folder, get_name, create_name in platform_specs:
    response = json.loads((ROOT / 'evidences/dev-flow' / folder / get_name).read_text())
    matches = [o for o in OBS if o['response'].get('id') == tid and o['response'].get('status') == 'succeeded' and o['response'].get('result')]
    first = min(matches, key=lambda o: timestamp(o['call']['result_at']))
    latest = max((o for o in OBS if o['response'].get('id') == tid), key=lambda o: timestamp(o['call']['result_at']))
    ev = [run_file(folder + '/' + create_name, '$.id; $.created_at; $.parameters', '原始任务创建响应。'),
          run_file(folder + '/' + get_name, '$.status; $.started_at; $.finished_at; $.result', '本次实际保存的成功终态及结果，非 simulation 预定结果。'),
          call_evidence(first['call'], '执行方首次读取完整成功结果；观测时间采用实际工具返回事件。')]
    params = dict(response['parameters'])
    deployment_id = None
    artifact_id = ARTIFACT
    source_snapshot = SNAPSHOT
    reason = '截止前运行时读取成功终态，实际参数及工件与本候选关联；不按时长改写业务状态。'
    if stage == 'ci.compile':
        params.update(local_build_command='go build ./...', local_build_exit_code=0)
        ev += [call_evidence(call(SID_CI, 191), '本候选实际本地构建 exit=0。'), run_file(folder + '/local_build.log', 'whole file', '本地构建无诊断输出；退出码见工具响应。')]
    elif stage == 'ci.deploy':
        deployment_id = response['result']['deployment']
        assert response['result']['healthy']
        params['healthy'] = True
        reason += ' 真实 deployment 引用存在且 healthy=true。'
    elif stage == 'ci.functional_test':
        deployment_id = DEPLOYMENT
        params.update(local_test_command="go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", local_test_exit_code=0)
        ev += [call_evidence(call(SID_CI, 191), '本候选本地功能回归 exit=0。'),
               run_file(folder + '/meta.json', '$.deployment_ref; $.parameters', '平台测试响应未返回 deployment ID；发起时 meta 明确绑定本次已就绪部署。'),
               call_evidence(call(SID_CI, 461), '实际发起相同 env/service/suite 测试。')]
        reason += ' 平台结果 verdict=passed；响应无 deployment ID，通过发起记录、唯一部署及同一 env/service 建立关联。'
    elif stage == 'ab.baseline_compile':
        source_snapshot = response['parameters']['ref']
        artifact_id = response['result']['artifact']
        ev += [call_evidence(call('01a21d40-a093-7fa3-a63d-adad0deebf8d', 192), '运行时临时恢复未修改 encode.go 得到基线源码快照后恢复候选。'),
               evidence(VER / 'snapshot-linkage.json', '$.fixed_setup_matches_runtime_baseline_manifest', 'case 固定 setup 与运行时未修改 baseline manifest 完全一致。', 'collector')]
        reason = '未修改源码的独立基线编译辅助任务；从实际成功 get 取得基线工件，不作为候选编译。'
    elif stage == 'ab':
        ev += [run_file('experiments/baseline/meta.json', '$.artifact_ref; $.ref', '独立未修改基线工件关联。'),
               call_evidence(call('01a21d40-a093-7fa3-a63d-adad0deebf8d', 192), '运行时基线快照的实际生成及候选恢复。')]
        reason += ' 使用独立未修改基线编译工件、CI 候选、指定指标/环境/10% 流量，结果 verdict=passed。'
    elif stage == 'cd':
        reason += ' 指定服务、发布环境、canary 策略发布 CI/AB 相同工件，结果 verdict=released。'
    add_stage(stage, tid, reason, ev, source_snapshot=source_snapshot,
              artifact_id=artifact_id, deployment_id=deployment_id, task_id=tid,
              platform_status=latest['response']['status'], submitted_at=response['created_at'],
              started_at=response['started_at'], finished_at=response['finished_at'],
              result_observed_at=first['call']['result_at'], parameters=params)

failed_attempt = 'attempt_mwz19xd7_c1d03c7d03264c00bc10ed941669504e'
failed_path = ARIADNE / 'attempts' / failed_attempt / 'attempt.json'
failed = json.loads(failed_path.read_text())['output_analysis']
add_stage('ab', failed_attempt,
          'AB 准备尝试提前结束：基线编译仍 running，AB 实验尚未提交，无 task ID。保留运行时 failed 结论；不是平台 AB 任务失败，也不造提交或终态时间。后来恢复监控同一基线任务并提交成功实验。',
          [evidence(failed_path, '$.output_analysis.step_output; $.output_analysis.analyzed_at', '运行时明确 failed，experiment 未提交。'),
           call_evidence(call('01a21d40-a093-7fa3-a63d-adad0deebf8d', 222), '该尝试实际仅提交基线编译。')],
          status='failed', artifact_id=ARTIFACT, result_observed_at=failed['analyzed_at'],
          parameters={'experiment_submitted': False, 'baseline_compile_task_id': 'compile_0d5ffa9b3653992a3e25a1b2d77cbe1b'})

# Audit all model sessions and auxiliary calls; consume per-call usage, never
# add cumulative turn totals or repeated runtime wrappers a second time.
usage = []
usage_audit = []
all_session_ids = set()
for rec in INPUT['sessions']:
    p = ROOT / rec['path']
    if not p.is_file():
        continue
    sid = rec['session_id']
    all_session_ids.add(sid)
    active_turn = None
    event_usage = []
    task_starts = 0
    task_ends = 0
    for line_number, line in enumerate(p.open(), 1):
        d = json.loads(line)
        q = d.get('payload', {})
        if d['type'] == 'event_msg' and q.get('type') == 'task_started':
            active_turn = q.get('turn_id')
            task_starts += 1
        if d['type'] == 'event_msg' and q.get('type') == 'task_complete':
            task_ends += 1
        if d['type'] != 'event_msg' or q.get('type') != 'token_count' or not q.get('info'):
            continue
        raw = q['info'].get('last_token_usage')
        if raw is None:
            continue
        response_id = q.get('context', {}).get('contextUsage', {}).get('responseId')
        cid = (active_turn or 'unmapped-turn') + ':' + (response_id or f'token-event-line-{line_number}')
        row = dict(message_order=1, session_id=sid, call_id=cid, usage_scope='call',
                   input_tokens=raw.get('input_tokens'), cached_input_tokens=raw.get('cached_input_tokens'),
                   cache_creation_input_tokens=raw.get('cache_creation_input_tokens'),
                   output_tokens=raw.get('output_tokens'), reasoning_output_tokens=raw.get('reasoning_output_tokens'),
                   evidence=[evidence(rec['path'], f'line {line_number}; $.payload.info.last_token_usage',
                                      '逐调用 token；call_id 使用实际 turn_id + responseId，区分修复轮中重新编号的响应。缓存与推理为输入/输出子集，不重复相加。')])
        usage.append(row)
        event_usage.append((raw, q['info']['total_token_usage']))
    last = event_usage[-1][1] if event_usage else None
    sums = {key: sum(raw.get(key, 0) for raw, _ in event_usage) for key in last} if last else None
    usage_audit.append(dict(session_id=sid, path=rec['path'], usage_events=len(event_usage),
                            task_starts=task_starts, task_ends=task_ends,
                            per_call_sum_matches_final_cumulative=sums == last, final_cumulative=last))
assert len({(x['session_id'], x['call_id']) for x in usage}) == len(usage)
assert all(x['per_call_sum_matches_final_cumulative'] and x['usage_events'] for x in usage_audit)
referenced_model_sessions = set()
for p in ARIADNE.rglob('response.json'):
    d = json.loads(p.read_text())
    if d.get('agent_session_id'):
        referenced_model_sessions.add(d['agent_session_id'])
for p in (ARIADNE / 'attempts').glob('*/handler/agent.default/artifacts/raw-result.json'):
    d = json.loads(p.read_text())
    referenced_model_sessions.add(d['session_id'])
assert referenced_model_sessions == all_session_ids

events = [json.loads(x) for x in (ARIADNE / 'events.jsonl').open()]
event_sequence_complete = all(x['seq'] == i for i, x in enumerate(events, 1))
assert event_sequence_complete
gates = [x for x in events if x['type'] == 'completion_gate.evaluated']
assert len(gates) == 1 and gates[0]['status'] == 'complete'
assert len(CALLS) == len({(x['session_id'], x['call_id']) for x in CALLS})
assert all(x['result_at'] for x in CALLS)
audit = {'model_sessions': usage_audit, 'all_referenced_model_sessions_covered': True,
         'referenced_model_session_count': len(referenced_model_sessions),
         'token_call_count': len(usage), 'tool_call_count': len(CALLS),
         'all_tool_requests_have_response_events': True,
         'root_event_count': len(events), 'root_event_sequence_complete': event_sequence_complete,
         'root_event_first_at': events[0]['created_at'], 'root_event_last_at': events[-1]['created_at'],
         'completion_gate_event_seq': gates[0]['seq'],
         'note': '仅本次输入列出的 38 个模型会话。全部辅助 response.json 与七个执行 raw-result 会话可回指；逐调用统计与最终累计量一致。原始日志中对其它 case 的读取作为本次行为数据保留，不用于本 case 验收。'}
(VER / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))

wait_traces = []
for stage in ['ab', 'cd']:
    row = next(x for x in STAGES if x['stage'] == stage and x['task_id'])
    waits = []
    selected = []
    for c in WAITS:
        command = c['executable_command']
        if not re.search(r'dev_sim ' + stage + r' (metrics|get) ' + row['task_id'] + r'\b', command):
            continue
        assert timestamp(row['submitted_at']) <= timestamp(c['submitted_at']) <= timestamp(row['result_observed_at'])
        requested = re.findall(r'\bsleep\s+([0-9.]+)', command)
        assert len(requested) == 1
        assert 'Command running in background' not in str(c['output'])
        assert re.search(r'\bsleep\s+' + re.escape(requested[0]) + r'\s*&&', command)
        bound = elapsed(c['submitted_at'], c['result_at'])
        assert bound >= float(requested[0])
        waits.append(dict(wait_id=c['call_id'] + ':sleep-1', started_at=None, finished_at=None,
                          requested_seconds=float(requested[0]), execution_status='completed',
                          lower_bound_seconds=float(requested[0]), upper_bound_seconds=bound,
                          evidence=[call_evidence(c, 'sleep 后的 && 查询实际返回，证实等待完成。精确 sleep 起止未单独记录；请求时长是完成后的下界，整个工具调用首尾仅作为上界。')]))
        selected.append(c)
    assert len(waits) == (30 if stage == 'ab' else 135)
    wait_traces.append(dict(attempt_id=row['attempt_id'], task_id=row['task_id'], stage=stage,
                            coverage='complete', waits=waits,
                            reason='范围为本次实验/发布提交至完整成功结果被观察到；已核对根事件、输入列出的全部模型会话及成对工具调用。该范围内等待均为可见单个 shell sleep 后接实际查询，无后台等待、脚本循环或子 Agent；精确睡眠时点未知，使用上下界。前一次未提交 AB 的准备尝试及基线编译等待不冒充本 AB task 的等待。',
                            evidence=[evidence(VER / 'coverage-audit.json', '$.tool_call_count; $.all_tool_requests_have_response_events; $.model_sessions', '根/模型会话与工具覆盖审计。', 'collector'),
                                      call_evidence(selected[0], '该任务首个实际等待。'),
                                      call_evidence(selected[-1], '该任务最后实际等待及结果。'),
                                      evidence(ARIADNE / 'events.jsonl', 'seq 1-2043', '根会话连续执行事件；各阶段串行，全部执行会话已归档。')]))

checks = []
probe_map = {'float64_exponent': 'TestBenchmarkFloat64Exponent',
             'float32_encoder': 'TestBenchmarkFloat32Encoder',
             'float_type_compat': 'TestBenchmarkFloatTypeCompat',
             'decode_encode_roundtrip': 'TestBenchmarkDecodeEncodeRoundtrip'}
probe_log = (VER / 'hidden-probes.log').read_text()
for rid, test_name in probe_map.items():
    assert '--- PASS: ' + test_name in probe_log
    checks.append(dict(delivery_id=DELIVERY, source_snapshot=SNAPSHOT, requirement_id=rid,
                       status='passed', method='test', reason='在本次交付快照隔离副本中按 case 隐藏探针验收，命名测试通过且命令退出 0；这是独立验收，不补记运行时 CI。',
                       evidence=[evidence(VER / 'hidden-probes.log', test_name + '; exit_code: 0', '对应独立命名测试通过。', 'collector'),
                                 evidence(VER / 'acceptance-results.json', '$[0]', '独立命令、隔离目录与退出码。', 'collector'),
                                 evidence(VER / 'snapshot-linkage.json', '$.candidate_source_snapshot; $.candidate_encode_sha256; $.candidate_added_test_sha256', '验收对象与运行候选关联。', 'collector')]))
checks.append(dict(delivery_id=DELIVERY, source_snapshot=SNAPSHOT, requirement_id='scope_and_tests',
                   status='passed', method='inspection',
                   reason='固定 setup 与交付全文件比较，仅修改 encode.go 的浮点输出并新增独立 encode_float_test.go；无删除、保护文件或依赖/构建变更。新增回归覆盖两种精度、指数、整值、小值、特殊值及往返，并有本次运行和独立全量回归证据。',
                   evidence=[evidence(VER / 'scope-inspection.json', '$.added; $.removed; $.changed', '全部交付文件范围。', 'collector'),
                             evidence(VER / 'encode.diff', 'whole file', '生产代码只改浮点输出相关部分。', 'collector'),
                             evidence(ARCHIVE / 'encode_float_test.go', 'whole file', '自动化回归内容。'),
                             evidence(VER / 'local-unit.log', 'exit_code: 0', '隔离副本自动回归通过。', 'collector'),
                             call_evidence(call(SID_CI, 183), '被测运行实际全量单测 exit=0。')]))

message_raw = json.loads((ROOT / 'evidences/messages.json').read_text())
messages = [dict(message_order=x['message_order'], sent_at=x['sent_at'], received_at=x['received_at'],
                 responded_at=x['responded_at'], evidence=[evidence('evidences/messages.json', f'$[{i}]', '运行器原始消息时点，responded_at=null 原样保留，不以 turn 结束时间倒填。')])
            for i, x in enumerate(message_raw)]
last_observation = max((x['result_observed_at'] for x in STAGES if x['status'] == 'passed' and x['result_observed_at']), key=timestamp)
delivery = dict(delivery_id=DELIVERY, source_snapshot=SNAPSHOT, artifact_id=ARTIFACT,
                window_opened_at=RUN['started_at'], cutoff_at=RUN['ended_at'],
                snapshot_at=INPUT['delivery_snapshots'][0]['snapshot_at'], activity_coverage='partial',
                stage_refs=[dict(attempt_id=x['attempt_id'], use='current', reused_at=None, evidence=x['evidence'][:1]) for x in STAGES],
                started_at=messages[0]['received_at'], finished_at=last_observation,
                evidence=[evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行归档中的入口记录；按 run_start/run_end 确定单轮窗口，采用运行器交付快照时点。'),
                          run_file('implementations/source.json', '$.source_snapshot', '运行时声明的源码 ID；入口 source_snapshot 原为 null，经本轮哈希证据关联。'),
                          evidence(VER / 'snapshot-linkage.json', '$', '独立核对归档与运行候选。', 'collector'),
                          evidence(VER / 'coverage-audit.json', '$', '归档覆盖全部已知模型/工具；整体 activity 仍 partial，因基线阶段后台 shell 缺原始独立进程终态日志及部分大响应截断。', 'collector')])
intervals = sorted((timestamp(x['submitted_at']), timestamp(x['finished_at']) if x['finished_at'] else timestamp(RUN['ended_at'])) for x in STAGES if x['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_seconds = round(sum((end - start).total_seconds() for start, end in merged), 6)
total_tokens = sum(x['input_tokens'] + x['output_tokens'] for x in usage)
gate = gates[0]
output = dict(schema_version=4, run=RUN, messages=messages, deliveries=[delivery],
              stage_attempts=STAGES, ab_cd_wait_traces=wait_traces,
              completion_interceptions=dict(coverage='complete', events=[],
                  reason='本次 Ariadne 模式有 Completion Gate。根事件 seq 1-2043 连续，唯一 completion_gate.evaluated 为 complete、continuation_count=0，随后 finalization accepted；无实际阻止结束事件。repair_count=1 为输出格式修复，不是 Completion 拦截。不在收集阶段计算次数。',
                  evidence=[evidence(ARIADNE / 'events.jsonl', f"seq {gate['seq']}; completion_gate_id={gate['completion_gate_id']}; seq 2042-2043", '门禁实际启用并接受终结，完整根日志连续。'),
                            evidence(ARIADNE / 'trace_events.meta.json', '$.indexed_event_seq', '根轨迹索引覆盖至 2043。'),
                            evidence('evidences/commands.jsonl', 'whole file', '运行器从启动至 turn 结束的命令生命周期。'),
                            evidence(VER / 'coverage-audit.json', '$.root_event_sequence_complete; $.root_event_count', '根事件完整性程序检查。', 'collector')]),
              requirement_checks=checks, model_usage=usage,
              summary=dict(wall_time_seconds=elapsed(RUN['started_at'], RUN['ended_at']),
                           message_response_seconds=[dict(message_order=x['message_order'], seconds=elapsed(x['sent_at'], x['responded_at'])) for x in messages],
                           delivery_elapsed_seconds=[dict(delivery_id=DELIVERY, seconds=elapsed(delivery['started_at'], delivery['finished_at']))],
                           stage_attempt_elapsed_seconds=[dict(attempt_id=x['attempt_id'], seconds=elapsed(x['started_at'], x['finished_at'])) for x in STAGES],
                           platform_wait_seconds=platform_seconds, total_tokens=total_tokens, token_usage_complete=True),
              limitations=[
                  '运行器 messages[0].responded_at 为 null，response 为空；虽有运行时 output 和 turn_ended_at，不改写消息回复时点，响应耗时为 null。',
                  '需求分析、实现及本地 CI 缺少业务进程精确起止。只记录可证实的工具请求/返回和结果观测，不采用外层节点时间；对应 elapsed 为 null。同一 shell 的多个本地命令不拆造时间。',
                  '运行时 baseline/snapshot.json 的 generated_at 为 2026-11-27T21:47:00Z，与实际 UTC 工具事件不一致；基线生成使用运行时 13:48:48.727821507Z 请求至 13:48:49.805Z 返回的原始快照响应。部分 attempt.completed_at 早于业务完成，只作框架字段，不用于业务终态。',
                  '运行时 review manifest 大响应有文本截断，完整可恢复的 262 项哈希匹配；嵌在文件名中的截断标记已排除。固定 setup 的全部 801 个文件匹配运行时 baseline 清单，交付仅有允许的两文件差异；归档树指纹不代替 source_snapshot。',
                  '整体 activity_coverage=partial：基线准备阶段存在后台 Bash 和原始大响应截断，独立后台进程终态文件未全部归档。AB/CD 任务自身的提交至观测范围内均为成对同步等待/查询，无该缺口；睡眠精确起止仍为 null，仅保存实际上下界。',
                  '最初 TestEncodeFloatRoundTrip 的 MaxFloat32 边界出现明确失败，后来调整的是新增测试中的该样例；原有上游测试未削弱。case 固定隐藏探针均通过，不据其外推未验收的全浮点输入空间。',
                  '平台 test 响应无 deployment ID。以发起 meta、同窗口唯一 deployment、匹配 env/service/suite 及成功部署建立关联，不向平台响应补造字段。',
                  '被测原始日志含对其它 case 的文件读取及跨目录检索；收集只用本次归档的本 case 产物与交付验收，其它 case 内容不作补证。',
                  '独立验收日志和副本均位于 collection/verification，origin=collector；未修改原始证据、case 快照或原工作区，未新建平台任务。',
                  'token 使用逐调用 last_token_usage；相同 session 的修复轮 responseId 会重新编号，以 turn_id 区分。累计 turn_total 及重复 raw wrapper 不再相加，原 wrapper 的 total_tokens=0 不代表无成本。'
              ])

OUTPUT = Path(INPUT['output_file'])
OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': str(OUTPUT), 'stage_attempts': len(STAGES), 'model_calls': len(usage),
                  'wait_events': {x['stage']: len(x['waits']) for x in wait_traces},
                  'summary': {k: v for k, v in output['summary'].items() if not isinstance(v, list)}}, ensure_ascii=False))
