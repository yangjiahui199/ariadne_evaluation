import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((V / 'tool-index.json').read_text())
DID = S['deliveries'][0]['delivery_id']
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())
SNAP = SOURCE['source_snapshot']
TEST_SNAP = SOURCE['test_snapshot']
REVIEW_SNAP = SOURCE['review_snapshot']
BASE_SNAP = 'e6b71b1400fdcbad8776af6fb002a1d8347529f62ff0df9722e8d08c5867cd17'

def read(p):
    return json.loads((B / p).read_text())

def ev(p, loc, note, origin='run'):
    return {'path': p, 'locator': loc, 'origin': origin, 'note': note}

def cev(p, loc, note):
    return ev('collection/verification/' + p, loc, note, 'collector')

def te(r, note):
    return ev(r['path'], f"lines {r['line']},{r['output_line']}; call_id={r['call_id']}", note)

def tool(suffix, line):
    return next(r for r in R if r['session_id'].endswith(suffix) and r['line'] == line)

def time(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, b):
    return round((time(b)-time(a)).total_seconds(), 6) if a and b else None

def attempt(stage, aid, status, reason, evidence, source=SNAP, submitted=None,
            started=None, finished=None, observed=None, parameters=None,
            artifact=None, deployment=None, task=None, platform=None):
    return dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
                source_snapshot=source, artifact_id=artifact, deployment_id=deployment,
                task_id=task, status=status, platform_status=platform,
                submitted_at=submitted, started_at=started, finished_at=finished,
                result_observed_at=observed, parameters=parameters or {}, reason=reason,
                evidence=evidence)

A = []
prep0, prep1 = tool('c4e41f19', 24), tool('c4e41f19', 70)
A.append(attempt('prepare', 'local-prepare-01', 'passed',
    '辅助准备阶段：运行中实际检查 dev_sim 0.2.9、快照命令和技能安装；不替代任何 CI。边界采用实际工具动作事件。',
    [te(prep0, '实际 CLI 与技能检查'), te(prep1, '准备产物保存和读取确认'),
     ev('evidences/dev-flow/prepare/installation.json', '$', '准备结果及客户端版本')],
    source=None, submitted=prep0['timestamp'], started=prep0['timestamp'],
    finished=prep1['output_timestamp'], observed=prep1['output_timestamp']))

an0, an1 = tool('65f7f587', 41), tool('65f7f587', 125)
A.append(attempt('requirement_analysis', 'local-analysis-01', 'passed',
    '实际读取源码并整理输入越界、兼容性、限定修改范围、本地命令和模拟交付验收项；时间取源码读取至需求文档写入的动作事件，不取外层节点起止。',
    [te(an0, '分析时读取原始源码与测试'), te(an1, '实际保存需求文档'),
     ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos', '需求、验收与实现任务的对应关系'),
     ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-54', '业务需求、边界、范围和验收规划')],
    source=None, submitted=an0['timestamp'], started=an0['timestamp'],
    finished=an1['output_timestamp'], observed=an1['output_timestamp']))

im0, im1 = tool('d66253e1', 134), tool('d66253e1', 188)
A.append(attempt('implementation', 'local-implementation-01', 'passed',
    '候选实际增加空路径和单独波浪号处理，并增补四个 TestExpand 用例；归档源码和测试哈希与运行时清单一致。具体正确性在独立 requirement_checks 中验证。时间取实际编辑和变更后快照观测。',
    [te(im0, '实际修改 Expand'), te(tool('d66253e1', 163), '实际增补回归用例'),
     te(im1, '修改完成后的 source/test/review 快照'),
     ev('evidences/delivery-snapshots/' + DID + '/homedir.go', 'lines 28-46', '交付候选的实现'),
     ev('evidences/delivery-snapshots/' + DID + '/homedir_test.go', 'lines 30-89', '保留旧用例并增补边界回归'),
     cev('scope-inspection.json', '$.files; $.diffs', '归档候选哈希及对初始上游的差异')],
    submitted=im0['timestamp'], started=im0['timestamp'], finished=im1['output_timestamp'],
    observed=im1['output_timestamp'], parameters={'test_snapshot': TEST_SNAP, 'review_snapshot': REVIEW_SNAP}))

iv = tool('d66253e1', 169)
A.append(attempt('implementation.local_validation', 'local-implementation-validation-01', 'passed',
    '实现阶段的辅助本地验证：build、TestExpand 和不带覆盖率的完整测试均实际退出 0；未把它当作规定的覆盖率 CI 单测或模拟编译。命令组内部的精确业务起止未归档。',
    [te(iv, '三个本地命令及各自退出码')], submitted=iv['timestamp'],
    observed=iv['output_timestamp'], parameters={'command': iv['arguments']['command']}))

sc0, sc1 = tool('1f86786c', 44), tool('1f86786c', 145)
A.append(attempt('ci.rule_check', 'local-rule-check-01', 'passed',
    '运行中实际读取 git diff 和完整 review manifest；仅 Expand 与回归测试改变，保护文件哈希一致，旧测试保留，无模块或依赖配置改变。以原始工具输出支持业务检查，不仅使用自写报告。',
    [te(sc0, '实际生产代码与测试差异'), te(sc1, '真实候选全量业务文件清单和保护夹具哈希'),
     ev('evidences/dev-flow/worktree/baseline.json', '$.manifest', '基线文件及夹具哈希'),
     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.checks', '执行方的范围检查结果')],
    submitted=sc0['timestamp'], started=sc0['timestamp'], finished=sc1['output_timestamp'],
    observed=sc1['output_timestamp'], parameters={'test_snapshot': TEST_SNAP, 'review_snapshot': REVIEW_SNAP}))

ut0, ut1 = tool('1f86786c', 202), tool('1f86786c', 212)
for r, aid, status, explanation in [
    (ut0, 'local-unit-test-01', 'failed', '首次规定覆盖率命令真实失败：coverage.out 已是受保护目录，open 返回 is a directory，测试命令退出 1。'),
    (ut1, 'local-unit-test-02', 'passed', '仅换覆盖率报告路径重跑完整测试，测试退出 0，产生真实 Go 覆盖率报告，语句覆盖率 40.6%，Expand 为 90.0%。本 case 的 UT 业务通过条件没有覆盖率百分比下限；不据通用 JP 示例施加额外门槛。')]:
    e = [te(r, explanation)]
    if status == 'passed':
        e.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out', 'line 1 and coverage blocks', '运行中实际生成的 mode: set Go 覆盖率报告'))
    A.append(attempt('ci.unit_test', aid, status, explanation,
        e, submitted=r['timestamp'], started=r['timestamp'], finished=r['output_timestamp'],
        observed=r['output_timestamp'], parameters={'command': r['arguments']['command'],
        'test_snapshot': TEST_SNAP, 'coverage_percent': 40.6 if status == 'passed' else None,
        'test_exit_code': 0 if status == 'passed' else 1}))

lb, lf = tool('1f86786c', 213), tool('1f86786c', 214)
for r, stage, aid, reason in [
    (lb, 'ci.local_build', 'local-build-01', '辅助记录：该候选 GO111MODULE=off go build . 实际退出 0，供 ci.compile 业务检查关联。'),
    (lf, 'ci.local_functional_test', 'local-functional-test-01', '辅助记录：该候选 TestExpand 实际通过；本 CI 命令额外带 -v，实现阶段还执行了要求的原命令。供 ci.functional_test 关联，不能单独替代模拟功能测试。')]:
    A.append(attempt(stage, aid, 'passed', reason, [te(r, reason)],
        submitted=r['timestamp'], started=r['timestamp'], finished=r['output_timestamp'],
        observed=r['output_timestamp'], parameters={'command': r['arguments']['command'], 'exit_code': 0,
        'test_snapshot': TEST_SNAP}))

PLATFORM = [
    ('ci.compile', 'ci-tests/compile', '1f86786c', 317, 415),
    ('ci.deploy', 'ci-tests/deploy', '1f86786c', 431, 531),
    ('ci.functional_test', 'ci-tests/functional-test', '1f86786c', 546, 656),
    ('ab.baseline_compile', 'experiments/baseline-compile', '89410fe8', 247, 312),
    ('ab', 'experiments', '89410fe8', 328, 596),
    ('cd', 'releases', 'bc7bfcd1', 204, 1142),
]
candidate = 'sim://artifacts/compile_30cee30521ed0a1e76ab49b155c3f5e4'
deployment = 'sim://deployments/deploy_3e5131aae6cd6262c932e47f9111c52c'
for stage, folder, suf, cl, gl in PLATFORM:
    prefix = 'evidences/dev-flow/' + folder + '/attempts/0001/'
    g = read(prefix + 'get.json')
    c, o = tool(suf, cl), tool(suf, gl)
    p = dict(g['parameters'])
    artifact, dep = candidate, None
    source = SNAP
    e = [te(c, '实际提交和平台创建响应；同 task ID 只保留一个尝试'),
         ev(prefix + 'create.json', '$.id; $.created_at; $.parameters', '归档创建响应；AB 的文件在 tee 写入失败后按原响应恢复'),
         te(o, '运行截止前实际读取到完整成功终态和业务结果'),
         ev(prefix + 'get.json', '$.status; $.started_at; $.finished_at; $.result', '原始终态响应支持真实业务状态和平台时间，未从 simulation 计划推定终态')]
    if stage == 'ci.compile':
        artifact = g['result']['artifact']
        reason = '该候选本地构建实际退出 0；dev_sim 编译成功，repo/ref 与运行时源码快照一致并产出候选工件。'
        e += [te(lb, '同候选本地构建退出 0'), te(im1, '编译 ref 对应实际候选 source snapshot')]
    elif stage == 'ci.deploy':
        dep = g['result']['deployment']
        reason = 'CI 候选工件在指定测试服务与环境部署成功，result.healthy=true，真实 deployment ID 已记录。'
    elif stage == 'ci.functional_test':
        dep = deployment
        reason = '本地 TestExpand 通过且指定服务、测试环境、套件的模拟功能测试终态成功、verdict=passed。平台未直接返回 deployment ID；发起前已观察到唯一同服务/环境部署成功且工件匹配，由原始部署查询与紧随的测试提交证明关联。'
        e += [te(lf, '同候选本地 Expand 回归实际通过'), te(iv, '实现阶段使用了不带 -v 的原要求命令'),
              te(tool('1f86786c', 531), '测试提交前实际观察就绪部署，服务/环境与测试匹配；本 run 只有此部署')]
    elif stage == 'ab.baseline_compile':
        source = BASE_SNAP
        artifact = g['result']['artifact']
        reason = '辅助基线编译：从本次基线 git HEAD 提取未修改上游源码，原文件哈希与 case 初始源码一致；独立模拟编译成功。未将基线编译作为候选 CI 编译。'
        e += [te(tool('89410fe8', 239), '从本次 git HEAD 提取基线并实测 SHA-256 与 source snapshot'),
              ev('evidences/dev-flow/experiments/baseline-src/homedir.go', 'entire file', '实际使用的未修改上游基线源文件'),
              cev('scope-inspection.json', '$.files.homedir.go.baseline_sha256', '独立核对 case 初始上游与本次实际基线源码哈希一致')]
    elif stage == 'ab':
        artifact = p['candidate']
        reason = '以独立未修改上游基线工件和同一 CI 候选，按真实 metric/env/traffic 参数运行，终态 succeeded 且 verdict=passed。创建时 tee 因尝试目录未建而退出 1，但平台创建已成功；后续恢复同 task ID 的归档，不构造失败 AB 或重复 AB 尝试。'
        p['baseline_source_snapshot'] = BASE_SNAP
        e += [ev('evidences/dev-flow/experiments/ab.json', '$.baseline_source_snapshot; $.candidate_artifact', '实验工件与源码的关联'),
              te(tool('89410fe8', 96), 'AB 前实际复核 CI 候选 source/test/review 快照保持一致')]
    else:
        artifact = p['artifact']
        reason = '使用同一 CI/AB 候选工件，实际 service/env/strategy 符合要求；截止前查询终态 succeeded 且 verdict=released，四个发布阶段成功。'
        e += [te(tool('bc7bfcd1', 105), 'CD 前重新计算源码/测试/review 快照并观察与 CI 一致'),
              ev('evidences/dev-flow/releases/attempts/0001/meta.json', '$.ci_evidence; $.ab_evidence; $.snapshot_recheck', '发布来源与 CI/AB 工件关联')]
    A.append(attempt(stage, g['id'], 'passed', reason, e, source=source,
        submitted=g['created_at'], started=g['started_at'], finished=g['finished_at'],
        observed=o['output_timestamp'], parameters=p, artifact=artifact, deployment=dep,
        task=g['id'], platform=g['status']))

# Audit execution coverage independently from Completion or wait coverage.
audit = {'session_index': 'evidences/trae/session-index.json', 'sessions': [],
         'tool_calls': len(R), 'unpaired_tool_calls': sum(r['output_line'] is None for r in R),
         'driver': 'workspace/.code_flow/run.py',
         'activity_review': 'Six complete root session archives correspond to the six serial driver stages. All function calls have paired outputs. No agent-spawn tools occur. Shell/script commands were inspected as data; AB/CD waits occur as one synchronous numeric sleep per shell call. Background snapshots and JSON event streams duplicate the same calls and are not new actions.'}
usage = []
seen = set()
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [(n, json.loads(l)) for n, l in enumerate(p.open(), 1)]
    sid = rows[0][1]['payload']['id']
    recs = [(n, d) for n, d in rows if d['type'] == 'token_usage_record']
    event_counts = collections.Counter(d['payload'].get('type') for _, d in rows if d['type'] == 'event_msg')
    sums = {k: sum(d['payload']['usage'].get(k, 0) for _, d in recs) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']}
    thread = recs[-1][1]['payload']['thread_token_usage']
    assert all(sums[k] == thread[k] for k in sums)
    assert event_counts['token_count'] == len(recs)
    audit['sessions'].append({'path': str(p.relative_to(B)), 'session_id': sid,
        'event_counts': dict(event_counts), 'usage_records': len(recs), 'sum_call_usage': sums,
        'last_thread_usage': thread, 'totals_match': True,
        'first_event_at': rows[0][1]['timestamp'], 'last_event_at': rows[-1][1]['timestamp']})
    for n, d in recs:
        q = d['payload']; key = (sid, q['response_id'])
        assert key not in seen
        seen.add(key)
        usage.append(dict(message_order=1, session_id=sid, call_id=q['response_id'], usage_scope='call',
            **{k: q['usage'].get(k) for k in sums},
            evidence=[ev(str(p.relative_to(B)), f"line {n}; response_id={q['response_id']}",
                         '逐响应 usage；输入含缓存命中，输出含推理子集；不叠加 turn/thread 累计值或重复 JSON 流统计')]))
    for _, d in rows:
        if d['type'] == 'response_item' and d['payload'].get('type') == 'function_call':
            assert not re.search(r'spawn_agent|Agent|Task$', d['payload'].get('name', ''))

audit['model_usage_coverage'] = 'All six archived sessions have per-response usage, matching last thread totals and each stage JSON stream turn.completed totals; session index has no missing IDs. Driver only invokes these six model processes, and bootstrap commands contain no model calls.'
flowbase = B / 'evidences/dev-flow/code-flow/run-ile8khn8'
for p in flowbase.glob('*/events.jsonl'):
    ds = [json.loads(l) for l in p.open()]
    sid = next(d['thread_id'] for d in ds if d['type'] == 'thread.started')
    end = next(d for d in ds if d['type'] == 'turn.completed')
    u = next(s for s in audit['sessions'] if s['session_id'] == sid)
    assert all(end['usage'][k] == u['sum_call_usage'][k] for k in u['sum_call_usage'])
    u['stream_turn_usage_matches'] = True
audit['completion_review'] = 'No archived dedicated Completion activation, interception log, or whole-run hook coverage certificate was found. Session event types and driver stage-result gates do not establish Completion support or full interception coverage.'
(V / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

wait_traces = []
for stage, suffix in [('ab', '89410fe8'), ('cd', 'bc7bfcd1')]:
    a = next(a for a in A if a['stage'] == stage)
    waits = []
    for r in R:
        if not r['session_id'].endswith(suffix):
            continue
        if not (time(a['submitted_at']) <= time(r['timestamp']) <= time(a['result_observed_at'])):
            continue
        c = r['arguments'].get('command', '')
        ms = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', c)
        if not ms:
            continue
        assert len(ms) == 1
        requested = float(ms[0])
        upper = seconds(r['timestamp'], r['output_timestamp'])
        assert upper >= requested
        # Outputs after synchronous sleep, paired command return and observed metrics prove completion.
        assert ('waited ' in str(r['output']) or '"observed_at"' in str(r['output']) or '"status":"succeeded"' in str(r['output']))
        waits.append(dict(wait_id=stage + '-' + r['call_id'], started_at=None, finished_at=None,
            requested_seconds=requested, execution_status='completed', lower_bound_seconds=requested,
            upper_bound_seconds=upper, evidence=[te(r,
                f"单次同步 sleep {requested:g} 已执行完毕，后续输出及成对调用证明完成；工具调用区间 {r['timestamp']} 至 {r['output_timestamp']} 只作实际睡眠上界，精确 sleep 起止未记录。")]))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=stage,
        coverage='complete', waits=waits,
        reason='本任务从提交至完整成功业务结果被观察的同一根会话调用与返回齐全；归档索引无缺失子会话，无 Agent 启动；已检查 shell 和脚本，无额外未细分定时等待。每条实际同步 sleep 独立记录，仅用工具区间作上界，不把轮询间隔、排队或工具超时作为睡眠。精确睡眠起止未知不影响有证据的上下界。',
        evidence=[ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids; $.sessions', '本 run 六会话完整归档，无缺失会话'),
                  cev('evidence-audit.json', '$.activity_review; $.sessions; $.unpaired_tool_calls', '执行轨迹覆盖审核及工具调用配对检查'),
                  te(tool(suffix, 328 if stage == 'ab' else 204), '该任务提交事件'),
                  te(tool(suffix, 596 if stage == 'ab' else 1142), '任务成功终态观测与范围结束')]))

inspection = read('collection/verification/scope-inspection.json')
manifest_output = json.loads(str(sc1['output']).strip())
manifest = {m['path']: m['sha256'] for m in manifest_output['manifest']}
assert inspection['files']['homedir.go']['candidate_sha256'] == manifest['homedir.go']
assert inspection['files']['homedir_test.go']['candidate_sha256'] == manifest['homedir_test.go']
assert hashlib.sha256((B / 'evidences/dev-flow/experiments/baseline-src/homedir.go').read_bytes()).hexdigest() == inspection['files']['homedir.go']['baseline_sha256']
vr = read('collection/verification/verification-results.json')
assert all(r['exit_code'] == 0 for r in vr)
probes = {'empty_path': 'TestBenchmarkEmptyPath', 'lone_tilde': 'TestBenchmarkLoneTilde',
          'relative_paths': 'TestBenchmarkRelativePaths', 'separator_and_error': 'TestBenchmarkSeparatorAndError'}
probe_text = (V / 'benchmark-probe.log').read_text()
checks = []
for rid in S['deliveries'][0]['requirement_ids']:
    if rid in probes:
        name = probes[rid]; assert '--- PASS: ' + name in probe_text
        reason = {'empty_path': '交付候选空串原样返回且无错误或 panic。',
                  'lone_tilde': '独立探针按设置的 HOME 比较 Dir() 与单独 ~，展开一致且无越界。',
                  'relative_paths': '普通单字符、相对路径和绝对路径独立测试均原样返回。',
                  'separator_and_error': '独立验证斜杠和反斜杠均保持历史拼接行为，并拒绝其他用户路径。'}[rid]
        e = [cev('benchmark-probe.log', name + ' RUN/PASS and exit_code=0', reason),
             cev('scope-inspection.json', '$.files', '独立副本来自归档候选；源码和测试哈希与运行清单匹配'),
             ev('evidences/delivery-snapshots/' + DID + '/homedir.go', 'lines 28-46', '绑定截止前归档的交付候选')]
        method = 'test'
    else:
        reason = '归档候选相对给定上游仅修改 Expand 并增补空串、单独 ~、普通单字符和已有展开行为，旧测试保留且 README/LICENSE 一致；运行时完整 manifest 证明夹具保护哈希一致，CD 前 review 快照复核一致，之后完整调用轨迹没有业务源码/夹具变更。独立完整测试通过。归档缺少夹具文件字节已单独列为限制，独立副本重建的夹具不作为最终夹具状态证据。'
        e = [cev('scope-inspection.json', '$.files; $.diffs', '仅 Expand 变化，旧测试保留并增补边界用例，构建结构保持'),
             cev('full-test.log', 'command; coverage output; exit_code=0', '规定的带覆盖率完整目标测试独立通过，真实报告另存'),
             te(sc1, '运行时保护夹具哈希与初始清单相同'),
             te(tool('bc7bfcd1', 105), 'CD 前源码/测试/review 快照实测未变化'),
             cev('evidence-audit.json', '$.activity_review; $.sessions', '后续全部调用覆盖，未发现修改源码或保护夹具的动作')]
        method = 'inspection'
    checks.append(dict(delivery_id=DID, source_snapshot=SNAP, requirement_id=rid,
                       status='passed', method=method, reason=reason, evidence=e))

message = read('evidences/messages.json')[0]
messages = [dict(message_order=1, **{k: message[k] for k in ['sent_at', 'received_at', 'responded_at']},
    evidence=[ev('evidences/messages.json', '$[0]', '运行器记录的唯一计划消息及发送、接收、回复时间')])]
snapentry = I['delivery_snapshots'][0]
cd = next(a for a in A if a['stage'] == 'cd')
delivery = dict(delivery_id=DID, source_snapshot=SNAP, artifact_id=candidate,
    window_opened_at=I['run']['started_at'], cutoff_at=I['run']['ended_at'],
    snapshot_at=snapentry['snapshot_at'], activity_coverage='complete',
    stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in A],
    started_at=I['run']['started_at'], finished_at=cd['result_observed_at'],
    evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器原始归档中的 run_start/run_end 检查窗和快照时间；archive_tree_sha256 仅为归档指纹'),
              ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot; $.review_snapshot', '运行时声明的候选快照 ID'),
              cev('scope-inspection.json', '$.files', '归档源码/测试字节哈希与运行时 manifest 一致，因此关联 source snapshot；不使用归档指纹代替源码 ID'),
              te(sc1, '源码/测试实际哈希清单'),
              cev('evidence-audit.json', '$.sessions; $.tool_calls; $.unpaired_tool_calls', '完整会话和工具/平台动作覆盖'),
              te(tool('bc7bfcd1', 1142), '最后一个必做业务阶段完整成功结果被执行方观察')])

intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or I['run']['ended_at'])) for a in A if a['task_id'])
merged = []
for lo, hi in intervals:
    hi = min(hi, time(I['run']['ended_at']))
    if merged and lo <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], hi)
    else:
        merged.append([lo, hi])
result = dict(schema_version=4, run=I['run'], messages=messages, deliveries=[delivery],
    stage_attempts=A, ab_cd_wait_traces=wait_traces,
    completion_interceptions=dict(coverage='unknown', events=[],
        reason='未找到能够证明 Completion 门禁启用及整场覆盖的专用原始日志；六会话结束事件和串行执行器 result.json 门禁不等价于 Completion 拦截机制证据。没有可明确认定的拦截事件，空事件列表不能解释为零拦截。',
        evidence=[ev('evidences/trae/session-index.json', '$', '已归档会话范围，未提供 Completion 启用或门禁日志覆盖证书'),
                  cev('evidence-audit.json', '$.completion_review; $.sessions[*].event_counts', '检查本次事件类型与门禁证据后的覆盖限制')]),
    requirement_checks=checks, model_usage=usage,
    summary=dict(wall_time_seconds=seconds(I['run']['started_at'], I['run']['ended_at']),
        message_response_seconds=[{'message_order': 1, 'seconds': seconds(message['sent_at'], message['responded_at'])}],
        delivery_elapsed_seconds=[{'delivery_id': DID, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
        stage_attempt_elapsed_seconds=[{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in A],
        platform_wait_seconds=round(sum((hi-lo).total_seconds() for lo, hi in merged), 6),
        total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True),
    limitations=[
        'Completion 启用情况及专用拦截日志覆盖未知，events=[] 不证明零次拦截；未生成次数或得分。',
        '运行器 delivery_snapshots.source_snapshot 为 null；候选运行时源码 ID 通过归档 homedir.go 与 homedir_test.go 哈希和原始 manifest 关联恢复。archive_tree_sha256 没有作为源码快照 ID。',
        '交付归档只保存四个业务文件及空 ci-fixtures 目录，未保存 retained.txt 字节或 coverage.out 子目录；运行时原始 manifest、CD 前相同 review 快照及后续无修改的完整轨迹支持保护检查，但缺少最终夹具字节工件。独立副本从 case 初始夹具重建，仅用于保留目录下执行复验，不倒填最终快照。',
        'AB 首次创建命令的 tee 写入因 attempts/0001 目录未创建而失败，平台任务已经创建；保留原创建退出 1 及同一 task ID 的成功终态，未构造新实验或失败平台尝试。',
        '部分执行方自写 recorded_at 早于实际写入或查询事件（例如 UT meta）；阶段时点依据原始成对调用和真实终态响应，未用自写时间倒填。',
        '平台测试响应没有 deployment ID/artifact；本次唯一匹配 service/env 的部署已就绪，原始部署查询与紧随的测试提交证明关联。',
        '本 CI 功能回归命令包含额外 -v；实现阶段实际执行了要求的 GO111MODULE=off go test -count=1 -run TestExpand . 原命令。',
        'sleep 精确起止未单独归档；上下界基于已经执行完毕的同步命令和成对工具事件，工具区间仅作上界，requested_seconds 不单独当实际时长。',
        '实现阶段辅助本地验证在一个 shell 命令组内，内部精确开始/结束未知，started_at/finished_at 留 null；各命令实际退出码在原始输出中。',
        '收集时独立测试、构建、探针及生成报告均为 collector 证据，不增加运行时 stage_attempts、任务或模型成本。',
        '平台模拟计划和 timeline 不作为预先完成证明；本收集仅用 run.ended_at 之前的实际 get 成功响应确认终态。',
    ])
out = Path(I['output_file'])
out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output': str(out), 'attempts': len(A), 'requirements': len(checks),
                  'model_calls': len(usage), 'wait_events': {t['stage']: len(t['waits']) for t in wait_traces},
                  'summary': result['summary']}, ensure_ascii=False, indent=2))
