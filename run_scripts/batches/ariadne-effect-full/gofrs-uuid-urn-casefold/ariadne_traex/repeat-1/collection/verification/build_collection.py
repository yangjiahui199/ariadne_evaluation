import json
import re
import hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
SCORING = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
IX = json.loads((V / 'tool_index.json').read_text())
CALLS = {x['payload']['call_id']: x for x in IX if x['payload']['type'] in ('function_call', 'custom_tool_call')}
OUTS = {x['payload']['call_id']: x for x in IX if x['payload']['type'] in ('function_call_output', 'custom_tool_call_output')}
DELIVERY = SCORING['deliveries'][0]['delivery_id']
SRC = json.loads((B / 'evidences/dev-flow/ci-tests/ci.json').read_text())['snapshots']['source_snapshot']
BASESRC = json.loads((B / 'evidences/dev-flow/experiments/baseline/meta.json').read_text())['source_snapshot']
TESTSRC = json.loads((B / 'evidences/dev-flow/ci-tests/ci.json').read_text())['snapshots']['test_snapshot']
ART = 'sim://artifacts/compile_24435cce88373de30f6c25b28b247818'
DEP = 'sim://deployments/deploy_4ba7f5526fb54bab3372f51f1a7f99e9'

def read(rel):
    return json.loads((B / rel).read_text())

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def event_ev(x, note):
    return ev(x['path'], f"line {x['line']}; call_id={x['payload'].get('call_id')}", note)

def pair(cid, note):
    return [event_ev(CALLS[cid], '实际调用：' + note), event_ev(OUTS[cid], '运行时返回：' + note)]

def time(t):
    # Python datetime supports microseconds; normalize finer log precision downward.
    return re.sub(r'(\.\d{6})\d+Z$', r'\1Z', t) if t else None

def dt(t):
    return datetime.fromisoformat(time(t).replace('Z', '+00:00'))

def elapsed(a, z):
    return round((dt(z) - dt(a)).total_seconds(), 6) if a and z else None

def json_objects(s):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(s):
        start = s.find('{', pos)
        if start < 0:
            break
        try:
            obj, end = decoder.raw_decode(s[start:])
            pos = start + end
            if isinstance(obj, dict):
                yield obj
        except ValueError:
            pos = start + 1

attempts = []
def attempt(stage, aid, source=SRC, status='passed', evidence=None, **kw):
    a = dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
             status=status, platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason='见原始证据。',
             evidence=evidence or [])
    a.update(kw)
    for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
        a[k] = time(a[k])
    attempts.append(a)
    return a

prepare_start = CALLS['call_fsvgghs65qimz3uxy17o2qrt']['time']
prepare_end = OUTS['call_5kjhrfz5e4nse6fv1934vt57']['time']
attempt('prepare', 'prepare-001', source=None, submitted_at=prepare_start,
        started_at=prepare_start, finished_at=prepare_end, result_observed_at=prepare_end,
        parameters={'client_version': '0.2.9', 'agents': ['codex', 'claude-code', 'traex']},
        reason='实际检查 dev_sim snapshot 能力、安装 dev-sim skill 并复查三处安装状态；辅助准备阶段，未把节点状态当作业务结果。',
        evidence=[*pair('call_fsvgghs65qimz3uxy17o2qrt', 'CLI 快照能力实际探测退出 0'),
                  *pair('call_16lxtg2jcyr0kjbe9hcs22ck', '三处 dev-sim skill 实际安装'),
                  *pair('call_5kjhrfz5e4nse6fv1934vt57', '实际复查安装状态'),
                  ev('evidences/dev-flow/prepare/installation.json', '$.cli.version', '运行记录的客户端版本为 0.2.9。')])

# Business analysis is supported by the actual plan content and its creation,
# rather than node completion summaries or the plan's self-entered timestamp.
plan_start = CALLS['call_d1w9klvn0nbhryy81tgxvlii']['time']
plan_end = OUTS['call_ybkju55jo5i2x7n3co0f80o0']['time']
attempt('requirement_analysis', 'analysis-001', source=BASESRC,
        submitted_at=plan_start, started_at=plan_start, finished_at=plan_end,
        result_observed_at=plan_end,
        parameters={'plan_id': DELIVERY},
        reason='实际读取 codec.go 并写出含需求、兼容性、范围、验收项、CI/AB/CD 参数与依赖的计划；时间取实际读取与写入返回事件。',
        evidence=[ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.constraints; $.dependencies', '计划梳理业务需求、修改边界与验收条件。'),
                  *pair('call_d1w9klvn0nbhryy81tgxvlii', '读取原始解析代码'),
                  *pair('call_ybkju55jo5i2x7n3co0f80o0', '创建需求计划')])
impl_start = CALLS['call_ranab9c8kgkjl5tdwaym27gz']['time']
impl_end = OUTS['call_fmxo7tsrvsa7ijhcp42m7b0a']['time']
attempt('implementation', 'implementation-001', submitted_at=impl_start,
        started_at=impl_start, finished_at=impl_end, result_observed_at=impl_end,
        parameters={'test_snapshot': TESTSRC},
        reason='实际编辑 codec.go、新增并修正回归测试，随后记录候选源码及测试快照。交付归档的全文件哈希与运行时 review manifest 一致；独立需求正确性另列。',
        evidence=[*pair('call_ranab9c8kgkjl5tdwaym27gz', '新增 ASCII URN 前缀匹配函数'),
                  *pair('call_3gxgebk6ighr9d9zstlu07k2', '替换 URN 分支匹配'),
                  *pair('call_fmxo7tsrvsa7ijhcp42m7b0a', '记录候选 review 快照'),
                  ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-262', '生产改动仅解析相关函数、URN 分支和注释，另新增回归测试。'),
                  ev('collection/verification/scope-inspection.json', '$.matches_run_review_manifest; $.candidate_manifest', '独立比对确认交付归档匹配运行时候选文件哈希。', 'collector')])

# Scope review retry: a helper error is an actual failed review execution, not a
# claim that protected source files were changed.
for cid, aid, status in [('call_plgp8e4cf98dosp15pjmay6n', 'rule-implementation-001', 'passed'),
                         ('call_0afi0c0buiqhyxim6h3aqqpo', 'rule-ci-001', 'failed'),
                         ('call_0inua1gmwhthqpac7s2yyi9s', 'rule-ci-002', 'passed')]:
    c, o = CALLS[cid], OUTS[cid]
    evidence = pair(cid, '变更范围清单比对')
    if status == 'passed':
        evidence += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/codec.diff', 'entire diff', '解析代码及注释范围审查。'),
                     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/manifest-diff.json', '$.added; $.removed; $.changed; $.unchanged', '新增测试，未删除文件，保护文件未改变。')]
    attempt('ci.rule_check', aid, status=status, submitted_at=c['time'], started_at=c['time'],
            finished_at=o['time'], result_observed_at=o['time'], evidence=evidence,
            parameters={'review_snapshot': '3c15e45a56d405168735d7997ff1edd8478d612681416f56592e32d027fa0c5f'},
            reason='范围比对脚本因 base.manifest 不可迭代而退出 1；该次未完成范围检查，随后修正脚本重试。' if status == 'failed' else '实际清单比对及 diff 检查通过：只改 codec.go 解析部分并新增回归，依赖、构建规则和既有测试保持原样。')

# Enumerate actual local test/build commands. Standalone build/regression
# helpers do not stand in for the platform-backed compile/functional stages.
local_specs = [
    ('call_vpaf27o1y44b1y00uiuskstj', 'ci.unit_test', BASESRC, 'unknown', False, '未修改基线上的全量测试输出 ok；通过 tail 管道未保存 Go 自身退出码，严格业务验收证据不全，属于辅助验证。'),
    ('call_re2i4v2oipkthuoseagqeawv', 'local.functional_test', SRC, 'passed', False, '实现期间的定向解析测试，新增测试名不匹配此筛选。'),
    ('call_6sg4clljv705ue4l6uid4wca', 'ci.unit_test', SRC, 'failed', False, '全量测试出现明确 FAIL：新增测试两个错误类型预期不符；保留失败尝试。'),
    ('call_hsclsbqt0zf92yvgt29sxkhl', 'local.build', SRC, 'unknown', False, '构建通过 tail 管道，打印的 exit 为管道末端状态，缺少该次 go build 自身退出码；输出未见错误。'),
    ('call_plpm1imsrzrij8uljj6b91ey', 'ci.unit_test', SRC, 'unknown', True, '修正新增测试错误类型预期后全量测试输出 ok；该次仍经 tail 管道未保存 Go 原始退出码。'),
    ('call_tctjjmi5uoz3jx2asazm5b5s', 'ci.unit_test', SRC, 'passed', True, '本地三项命令均输出真实 exit=0，全部测试通过。'),
    ('call_tctjjmi5uoz3jx2asazm5b5s', 'local.build', SRC, 'passed', True, '同一调用内本地 go build ./... 退出码 0。'),
    ('call_tctjjmi5uoz3jx2asazm5b5s', 'local.functional_test', SRC, 'passed', True, '同一调用内定向功能回归退出码 0。'),
    ('call_uo4lfs3ax67lr4rwmx9pu26o', 'local.vet', SRC, 'passed', True, '实际 go vet ./... 退出码 0。'),
    ('call_2jhb9rarow8glgzti8xattk0', 'ci.unit_test', SRC, 'passed', True, 'CI 上实际执行全量单测及覆盖率命令，test_all_exit=0、coverage_run_exit=0；语句覆盖率 99.7%。'),
    ('call_2jhb9rarow8glgzti8xattk0', 'local.build', SRC, 'passed', True, 'CI 同一调用内本地构建 build_exit=0。'),
    ('call_2jhb9rarow8glgzti8xattk0', 'local.functional_test', SRC, 'passed', True, 'CI 同一调用内定向功能回归 regression_exit=0。'),
]
for idx, (cid, stage, source, status, final_tests, why) in enumerate(local_specs, 1):
    c, o = CALLS[cid], OUTS[cid]
    p = {'command': json.loads(c['payload']['arguments'])['command'],
         'test_snapshot': TESTSRC if final_tests else None,
         'timing_basis': 'tool envelope' if cid not in ('call_tctjjmi5uoz3jx2asazm5b5s', 'call_2jhb9rarow8glgzti8xattk0') else 'multiple commands in one tool call; individual starts/ends unknown'}
    if cid == 'call_2jhb9rarow8glgzti8xattk0' and stage == 'ci.unit_test':
        p['statement_coverage_percent'] = 99.7
    multi = cid in ('call_tctjjmi5uoz3jx2asazm5b5s', 'call_2jhb9rarow8glgzti8xattk0')
    e = pair(cid, why)
    if cid == 'call_2jhb9rarow8glgzti8xattk0':
        e += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit-report.json', '$.commands; $.coverage', '本地命令及覆盖率结果，有实际会话返回佐证。')]
    attempt(stage, f'local-{idx:03d}', source=source, status=status,
            submitted_at=c['time'], started_at=None if multi else c['time'],
            finished_at=None if multi else o['time'], result_observed_at=o['time'],
            parameters=p, reason=why + (' 各命令独立执行起止无法从合并调用细分，时间不拼造。' if multi else ' 时间取工具调用边界，不能细分 Go 进程精确起止。'), evidence=e)

for cid, aid, status in [('call_6eohcydphl77pbyemo0pmdc5', 'baseline-snapshot-001', 'failed'),
                         ('call_lesdnsv3l1vbdvtjfoigxab9', 'baseline-snapshot-002', 'passed')]:
    c, o = CALLS[cid], OUTS[cid]
    attempt('ab.baseline_snapshot', aid, source=BASESRC if status == 'passed' else None,
            status=status, submitted_at=c['time'], started_at=c['time'], finished_at=o['time'],
            result_observed_at=o['time'], parameters={'command': json.loads(c['payload']['arguments'])['command']},
            reason='基线快照准备的实际辅助尝试：重复 --project-root 参数导致退出 2；不是平台编译任务。' if status == 'failed' else '修正调用后从给定未修改 case 源码获得基线快照；不是候选编译。',
            evidence=pair(cid, '基线快照准备及实际结果'))

# Read platform outcomes only from response objects actually emitted during the
# run. task.json simulation plans are deliberately not used for completion.
platforms = [
    ('ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001', 'compile-report.json'),
    ('ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', 'deploy-report.json'),
    ('ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', 'functional-test-report.json'),
    ('ab.baseline_compile', 'evidences/dev-flow/experiments/baseline', 'meta.json'),
    ('ab', 'evidences/dev-flow/experiments/attempts/0001', 'meta.json'),
    ('cd', 'evidences/dev-flow/releases/attempts/0001', 'meta.json')
]
platform_records = []
for stage, root, report in platforms:
    create, get = read(root + '/create.json'), read(root + '/get.json')
    tid = get['id']
    matches = []
    for x in OUTS.values():
        for obj in json_objects(str(x['payload'].get('output', ''))):
            if obj.get('id') == tid and obj.get('status') == 'succeeded' and obj.get('finished_at') and obj.get('result'):
                matches.append(x)
                break
    observation = min(matches, key=lambda x: dt(x['time']))
    evidence = [ev(root + '/create.json', '$.id; $.created_at; $.parameters', '原始提交响应与实际参数；estimated_finish_at 不用于终态判断。'),
                ev(root + '/get.json', '$.status; $.created_at; $.started_at; $.finished_at; $.result', '截止前运行实际取得成功终态及结果。'),
                event_ev(observation, '执行方在运行中读到该任务成功及结果的事件。'),
                ev(root + '/' + report, '$', '业务要求与候选关联的运行时记录。')]
    observed = observation['time']
    if stage == 'ci.compile':
        evidence += pair('call_gvi8g97w0dyn9h77cq5sf03a', '候选本地构建退出码 0')
        observed = max(observed, OUTS['call_gvi8g97w0dyn9h77cq5sf03a']['time'])
    if stage == 'ci.functional_test':
        evidence += pair('call_f1o3k7593feh0ek29gq4hyq3', '对应部署模拟测试成功后，本地定向回归退出码 0')
        evidence += [ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json', '$.result', '发起 test 前唯一成功就绪的同服务、同环境部署；test API 未返回 deployment ID。'),
                     ev(root + '/meta.json', '$.deployment_ref; $.parameters', '发起测试时记录部署关联。')]
        observed = max(observed, OUTS['call_f1o3k7593feh0ek29gq4hyq3']['time'])
    if stage in ('ab', 'ab.baseline_compile'):
        evidence += [ev('evidences/dev-flow/experiments/baseline/meta.json', '$.snapshot_scope; $.source_snapshot; $.artifact', '基线编译使用 case 给定源码与独立工件。')]
        for x in CALLS.values():
            args = json.loads(x['payload'].get('arguments', '{}'))
            if args.get('description') in ('Compute baseline source snapshot from unmodified case source', 'Verify unmodified baseline source file hashes'):
                evidence += pair(x['payload']['call_id'], '独立未修改基线的快照及文件哈希')
    source = BASESRC if stage == 'ab.baseline_compile' else SRC
    artifact = get['result'].get('artifact') if stage in ('ci.compile', 'ab.baseline_compile', 'ci.deploy', 'cd') else get['parameters'].get('candidate', ART)
    why = {
        'ci.compile': '候选本地构建退出码 0，dev_sim 编译成功产出同一 source ref 的工件。',
        'ci.deploy': '同一候选工件成功部署到测试环境，result.healthy=true，保留真实部署引用。',
        'ci.functional_test': '指定套件、服务、环境的模拟测试 verdict=passed，本地功能回归退出码 0；deployment ID 依据发起时上下文关联。',
        'ab.baseline_compile': '使用给定未修改源码的独立 source ref 编译成功，工件与候选不同；辅助阶段。',
        'ab': '未修改基线与 CI 候选工件、实际指标/环境/10% 流量正确，运行实际观察到 succeeded 且 verdict=passed。',
        'cd': '实际发布上一阶段验证过的同一候选工件，服务/环境/canary 参数正确，运行实际观察到 succeeded 且 verdict=released。'
    }[stage]
    a = attempt(stage, tid, source=source, task_id=tid, artifact_id=artifact,
                deployment_id=DEP if stage in ('ci.deploy', 'ci.functional_test') else None,
                platform_status=get['status'], submitted_at=create['created_at'],
                started_at=get['started_at'], finished_at=get['finished_at'], result_observed_at=observed,
                parameters=get['parameters'], reason=why + ' finished_at 取实际终态响应；复合业务的观察时间包含所需本地结果。', evidence=evidence)
    platform_records.append((a, observation, root))

# Save a coverage audit referring back to the archived files, not current state.
session_files = sorted((B / 'evidences/trae/sessions').rglob('*.jsonl'))
session_stats = []
usage = []
seen = set()
turns = set()
session_ids = set()
for f in session_files:
    counts = Counter()
    ids = set()
    for n, line in enumerate(f.read_text().splitlines(), 1):
        x = json.loads(line)
        counts[x['type']] += 1
        p = x.get('payload', {})
        if x['type'] == 'session_meta':
            session_ids.add(p['session_id'])
        if x['type'] == 'event_msg' and p.get('type') == 'task_complete':
            turns.add((f.name, p['turn_id']))
        if x['type'] != 'token_usage_record':
            continue
        cid = p['turn_id'] + '/' + p['response_id']
        key = (p['session_id'], cid)
        assert key not in seen, key
        seen.add(key)
        u = p['usage']
        usage.append(dict(message_order=1, session_id=p['session_id'], call_id=cid,
                          usage_scope='call', input_tokens=u.get('input_tokens'),
                          cached_input_tokens=u.get('cached_input_tokens'),
                          cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
                          output_tokens=u.get('output_tokens'), reasoning_output_tokens=u.get('reasoning_output_tokens'),
                          evidence=[ev(str(f.relative_to(B)), f'line {n}; $.payload.usage; response_id={p["response_id"]}; turn_id={p["turn_id"]}', '逐调用 usage；缓存和推理是输入/输出子集，不重复相加。')]))
    session_stats.append({'path': str(f.relative_to(B)), 'line_count': n, 'record_types': dict(counts)})
root_events = next((B / 'evidences/ariadne/sessions').glob('*/events.jsonl'))
event_rows = [json.loads(l) for l in root_events.read_text().splitlines()]
root_rel = str(root_events.relative_to(B))
gate_rows = [(n, x) for n, x in enumerate(event_rows, 1) if x['type'].startswith('completion_gate.')]
runtime_usage = next((B / 'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'))
runtime_rows = [json.loads(l) for l in runtime_usage.read_text().splitlines()]
audit = {
    'root_events': {'path': root_rel, 'line_count': len(event_rows), 'seq_start': event_rows[0]['seq'], 'seq_end': event_rows[-1]['seq'],
                    'continuous_sequences': [r['seq'] for r in event_rows] == list(range(1, len(event_rows) + 1)),
                    'first_event': event_rows[0]['type'], 'last_event': event_rows[-1]['type'],
                    'completion_gate_events': [{'line': n, 'type': x['type'], 'status': x.get('status')} for n, x in gate_rows]},
    'archived_sessions': session_stats,
    'input_agent_sessions_all_present': {s['session_id'] for s in INPUT['sessions'] if '/trae/' in s['path']} == session_ids,
    'runtime_usage_agent_sessions_all_present': {r['agent_session_id'] for r in runtime_rows} == session_ids,
    'tool_calls': len(CALLS), 'tool_outputs': len(OUTS), 'paired_call_ids': set(CALLS) == set(OUTS),
    'actual_tool_names': dict(Counter(x['payload'].get('name') for x in CALLS.values())),
    'completed_turns': len(turns), 'usage_calls': len(usage),
    'per_call_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
    'raw_runtime_row_tokens': sum(r['usage']['input_tokens'] + r['usage']['output_tokens'] for r in runtime_rows),
    'token_discrepancy': 'runtime usage row 34 is the final session cumulative thread total, which already includes row 33 (82167 tokens); use individual turn/response usage records and do not add runtime aggregate rows again.'
}
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
coverage_evidence = [ev(root_rel, 'lines 1-1695; seq 1-1695', '根会话事件从接收至结束连续，含六个实际执行节点及 Completion 门禁。'),
                     ev('evidences/collect-input.json', '$.sessions; $.sources', '运行器归档中列出的本次根/关联会话及证据来源。'),
                     ev('collection/verification/coverage-audit.json', '$.archived_sessions; $.paired_call_ids; $.runtime_usage_agent_sessions_all_present', '核对全部 33 个关联 Trae 会话和 599 对实际工具调用/返回，无额外子 Agent 发起工具。', 'collector')]

# Each explicit sleep is retained. Exact sleep entry/exit is not known from
# the shell envelope, so only a completed request lower bound and envelope
# upper bound are used. Task elapsed time and query spacing are never sleeps.
traces = []
for a, observation, root in platform_records:
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for c in sorted(CALLS.values(), key=lambda x: dt(x['time'])):
        if c['payload'].get('name') != 'Bash':
            continue
        args = json.loads(c['payload']['arguments'])
        cmd = args.get('command', '')
        if a['task_id'] not in cmd:
            continue
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', cmd)
        if not matches:
            continue
        o = OUTS[c['payload']['call_id']]
        if not (dt(a['submitted_at']) <= dt(c['time']) <= dt(observation['time'])):
            continue
        assert len(matches) == 1, 'Multiple sleeps need individual trace handling'
        successful_after_sleep = any(obj.get('id') == a['task_id'] for obj in json_objects(str(o['payload'].get('output', ''))))
        assert successful_after_sleep, c['payload']['call_id']
        requested = float(matches[0])
        upper = elapsed(c['time'], o['time'])
        assert upper >= requested
        waits.append(dict(wait_id=c['payload']['call_id'] + '/sleep-1', started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed',
                          lower_bound_seconds=requested, upper_bound_seconds=upper,
                          evidence=pair(c['payload']['call_id'], f'显式 sleep {requested:g} 后执行该任务查询并返回结果；请求已完成，下界为请求值，工具首尾仅给上界，不能作为精确 sleep 起止。')))
    traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits,
                       reason='根会话与全部关联会话及成对工具返回已归档。该任务的等待均为直接 Bash sleep 后查询，未发现轮询脚本、嵌套定时阻塞或未归档子 Agent。单次实际 sleep 精确边界未知，用完成下界与整个调用上界表达；未把查询间隔、排队或后台任务状态当作 sleep。',
                       evidence=[*coverage_evidence, ev(root + '/create.json', '$.created_at; $.id', '等待检查范围起点。'), event_ev(observation, '终态被执行方观察到，等待范围终点。')]))

messages = []
for i, m in enumerate(read('evidences/messages.json')):
    messages.append({k: m[k] for k in ('message_order', 'sent_at', 'received_at', 'responded_at')})
    messages[-1]['evidence'] = [ev('evidences/messages.json', f'$[{i}]', '发送、接收、回复时点直接使用运行器记录；responded_at 为 null，不以 turn_ended_at 替换。')]
snapshot = INPUT['delivery_snapshots'][0]
delivery = dict(delivery_id=DELIVERY, source_snapshot=SRC, artifact_id=ART,
                window_opened_at=INPUT['run']['started_at'], cutoff_at=INPUT['run']['ended_at'],
                snapshot_at=snapshot['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                started_at=time(prepare_start), finished_at=next(a['result_observed_at'] for a in attempts if a['stage'] == 'cd'),
                evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器归档中的运行及交付快照记录；单轮截止为 run_end，归档指纹不代替运行 source_snapshot。'),
                          ev('evidences/dev-flow/ci-tests/ci.json', '$.snapshots; $.artifact_ref', '运行时源码标识与候选工件关联。'),
                          ev('evidences/delivery-snapshots/' + DELIVERY + '/codec.go', 'lines 59-105', '交付时保留的解析源码。'), *coverage_evidence,
                          ev('collection/verification/scope-inspection.json', '$.matches_run_review_manifest', '入口 source_snapshot=null，由运行时 manifest 与交付全文件哈希一致建立源码关联。', 'collector')])
checks = []
reasons = {
    'string_api': '独立 TestBenchmarkFromString 通过；新增测试穷举 128 种 ASCII 前缀大小写和两种主体，两入口得到相同 UUID，涵盖全大写和标准小写。',
    'unmarshal_api': '独立 TestBenchmarkUnmarshalText 重复使用同一 UUID 接受不同前缀大小写并返回规范 UUID；新增穷举两入口测试通过。',
    'invalid_rejected': '独立 TestBenchmarkRejectInvalid 对两入口验证错误前缀、分隔符、长度与损坏主体被拒绝；新增负例断言原错误类别，通过。',
    'legacy_forms': '独立 TestBenchmarkKeepLegacy 通过，全量原有测试和本地解析回归通过；String/MarshalText 规范小写输出回归通过，主体十六进制逻辑未改。',
    'scope_and_tests': '独立哈希/源码检查：仅 codec.go 解析相关代码和注释变更，新增 codec_urn_casefold_test.go，保护文件、依赖、构建及既有测试未改变；新增两入口和非法输入回归实际通过。'
}
probe_names = {'string_api': 'TestBenchmarkFromString', 'unmarshal_api': 'TestBenchmarkUnmarshalText',
               'invalid_rejected': 'TestBenchmarkRejectInvalid', 'legacy_forms': 'TestBenchmarkKeepLegacy'}
for rid in SCORING['deliveries'][0]['requirement_ids']:
    evidence = [ev('collection/verification/acceptance-results.json', '$[*].exit_code; $[*].command', '独立验证命令及退出码全部为 0，仅用于需求验收。', 'collector'),
                ev('collection/verification/scope-inspection.json', '$.matches_run_review_manifest; $.changed; $.added; $.removed', '验收副本来自截止前交付快照，未修改原始归档；范围符合约束。', 'collector')]
    if rid in probe_names:
        evidence += [ev('collection/verification/probe.log', 'named test ' + probe_names[rid] + '; EXIT_CODE: 0', 'case 隐藏探针通过。', 'collector')]
    if rid in ('string_api', 'unmarshal_api', 'invalid_rejected', 'scope_and_tests'):
        evidence += [ev('evidences/delivery-snapshots/' + DELIVERY + '/codec_urn_casefold_test.go', 'TestURNPrefixCaseInsensitive; TestURNPrefixCaseInsensitiveInvalid', '交付新增测试覆盖两解析入口和非法边界。'),
                     ev('collection/verification/added-tests.log', 'named TestURNPrefixCaseInsensitive tests; EXIT_CODE: 0', '新增回归独立执行通过。', 'collector')]
    if rid in ('legacy_forms', 'scope_and_tests'):
        evidence += [ev('collection/verification/all-tests.log', 'EXIT_CODE: 0', '原有测试和新增测试全量通过。', 'collector'),
                     ev('collection/verification/codec.diff', 'entire diff', '主体解析、输出、生成和 SQL 行为保持原有实现。', 'collector')]
    checks.append(dict(delivery_id=DELIVERY, source_snapshot=SRC, requirement_id=rid, status='passed',
                       method='inspection' if rid == 'scope_and_tests' else 'test', reason=reasons[rid], evidence=evidence))

completion = dict(coverage='complete', events=[],
                  reason='本模式实际启用 Completion 门禁，根 events.jsonl seq 1..1695 从接收至终态连续；唯一 completion_gate.evaluated 返回 complete，随后 finalization accepted。完整运行日志未见门禁实际阻止结束的事件；Completion 格式修复是 schema repair，没有形成实际拦截。',
                  evidence=[ev(root_rel, 'line 1692; completion_gate.evaluated; completion_gate_id=completion_gate_bd80f2755acf45acb68e093610f6008f', '门禁实际运行并允许结束，repair_count=1 不等于拦截。'),
                            ev(root_rel, 'lines 1693-1695', '输出发出、最终结束获准及执行终态。'), *coverage_evidence])
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'])) for a in attempts if a['task_id'])
merged = []
for a, z in intervals:
    if merged and a <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], z))
    else:
        merged.append((a, z))
summary = dict(wall_time_seconds=elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
               message_response_seconds=[{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
               delivery_elapsed_seconds=[{'delivery_id': DELIVERY, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
               stage_attempt_elapsed_seconds=[{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
               platform_wait_seconds=round(sum((z - a).total_seconds() for a, z in merged), 6),
               total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True)
limitations = [
    '运行器 messages.json responded_at=null（response 为空）；turn_ended_at 不作为回复时点，因此消息响应耗时未知。',
    '入口交付 source_snapshot=null、archive_tree_sha256 为归档指纹。源码标识由实际 source 快照记录、CI ref、review manifest 与交付哈希一致建立；不直接以归档指纹替代。',
    '早期新增测试尚未修正时的 test_snapshot 没有保留，相关尝试 parameters.test_snapshot=null；生产源码自首次修改后未再变化，但失败测试不能视为最终候选验证。',
    '早期部分本地命令通过 tail 管道，未保存 Go 原始退出码；显式 FAIL 保留为失败，只有 ok 但缺直接退出码的严格单测阶段标 unknown；早期管道构建自身退出码亦未知。最终 CI 的三条本地命令均有直接退出码 0 的原始返回。',
    '多个本地命令共用一次工具调用，无法细分各子命令起止，相关 started_at/finished_at 为空；单命令边界取工具调用范围，精确进程起止不可恢复。',
    '平台 test 响应不含 deployment ID；关联取发起时 meta 及当时唯一成功就绪的相同服务/环境部署，原始 API 未提供显式部署参数。',
    'AB/CD 的精确 sleep 进出时点未记录；已证实执行完毕的请求值仅作下界，成对工具调用耗时作上界，started_at/finished_at=null；无累计或查询间隔推断。',
    'runtime model_usage/usage.jsonl 第 34 行误把最终会话累计 thread usage 当成该次 repair turn usage，重复包含第 33 行的 82167 tokens。逐调用记录采用 session_id + turn_id/response_id 去重，433 次调用总计 35235688；原始汇总相加 35317855，不重复收录累计项。全部 33 个关联会话、34 个结束 turn 均有 usage，token_usage_complete=true。',
    '收集期间首次 Go 工具链下载超时，未执行到测试；日志保留在 collection/verification/*-download-attempt.log。使用预装 Go 1.25.0 在隔离副本重跑成功，仅属于独立需求验收，不补记运行时 CI。',
    '运行时记录的部分 meta/snapshot_generated_at 为执行方填写，未代替工具事件精确边界；业务时间优先用实际调用/返回和平台终态响应。'
]
result = dict(schema_version=4, run=INPUT['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts,
              ab_cd_wait_traces=traces, completion_interceptions=completion, requirement_checks=checks,
              model_usage=usage, summary=summary, limitations=limitations)
Path(INPUT['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': INPUT['output_file'], 'attempts': len(attempts), 'waits': {t['stage']: len(t['waits']) for t in traces}, 'usage_calls': len(usage), 'summary': summary}, ensure_ascii=False))
