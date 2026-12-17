import collections
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
inp = json.loads((R / 'collection/collect-input.json').read_text())
criteria = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
index = json.loads(Path(inp['tool_events_file']).read_text())
records = index['records']
external = json.loads(Path(inp['ariadne_execution_file']).read_text())
parsed = json.loads((V / 'parsed-responses.json').read_text())
cache = {}

def lines(path):
    if path not in cache:
        cache[path] = (R / path).read_text().splitlines()
    return cache[path]

def raw(ref):
    return json.loads(lines(ref['path'])[ref['line'] - 1])

def ev(path, locator, note, origin='run'):
    assert (R / path).exists(), path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def full(path, note, origin='run'):
    return ev(path, f'L1-L{len(lines(path))}', note, origin)

def evidence_for(i):
    result = []
    seen = set()
    for field, refs in records[i]['evidence'].items():
        for ref in refs:
            key = (ref['path'], ref['line'])
            raw(ref)
            if key not in seen:
                seen.add(key)
                result.append(ev(ref['path'], f"L{ref['line']}",
                                 f"session={records[i]['session_id']}; turn={records[i]['turn_id']}; call={records[i]['call_id']}; 原始调用、CommandExecution 或执行方返回，支持 {field}"))
    return result

def toolref(i, scope):
    return dict(session_id=records[i]['session_id'], turn_id=records[i]['turn_id'],
                call_id=records[i]['call_id'], scope=scope)

def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def timing(i):
    r = records[i]
    submit = raw(r['evidence']['submitted_at'][0])['timestamp']
    start = finish = None
    for ref in r['evidence'].get('started_at', []):
        z = raw(ref)
        payload = z.get('payload', {})
        if payload.get('item', {}).get('type') == 'CommandExecution':
            # Native millisecond timestamps, not enclosing node/attempt times.
            if payload.get('started_at_ms') is not None:
                start = iso(payload['started_at_ms'])
            if payload.get('completed_at_ms') is not None:
                finish = iso(payload['completed_at_ms'])
    observed = None
    for ref in r['evidence'].get('result_observed_at', []):
        z = raw(ref)
        if z['payload'].get('type') == 'function_call_output':
            observed = z['timestamp']
    assert start == r.get('started_at') and finish == r.get('finished_at'), (i, start, finish)
    assert submit == r['submitted_at'] and observed == r.get('result_observed_at'), i
    return dict(submitted_at=submit, started_at=start, finished_at=finish, result_observed_at=observed)

def command_output(i):
    return '\n'.join(raw(e)['payload'].get('output', '') for e in records[i]['evidence'].get('result_observed_at', []))

def seconds(a, b):
    if a is None or b is None:
        return None
    return round((dt.datetime.fromisoformat(b.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 6)

source_file = 'evidences/dev-flow/implementations/source.json'
source = json.loads((R / source_file).read_text())
S = source['source_snapshot']
T = source['test_snapshot']
review = source['review_snapshot']
baseline = 'c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed'
delivery_id = 'humanize-distant-time'
artifact = 'sim://artifacts/compile_c0c91db46018c8e737edd4a1e90a95ac'
deployment = 'sim://deployments/deploy_9c74fe3c3e4386f392511965eeba05aa'
match_evidence = [ev(source_file, '$.source_snapshot; $.test_snapshot; $.snapshot_responses', '运行时源码/测试/固定基线 manifest 与候选 ID'),
                  ev('collection/verification/snapshot-verification.json', '$.source; $.test; $.review', '交付副本每个文件 SHA-256 与运行时 manifest 一致', 'collector')]
attempts = []

def attempt(stage, aid, status, reason, evidence, source_snapshot=S, parameters=None, **times):
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=source_snapshot, artifact_id=None, deployment_id=None,
             task_id=None, status=status, platform_status=None, submitted_at=None,
             started_at=None, finished_at=None, result_observed_at=None,
             parameters=parameters or {}, reason=reason, evidence=evidence)
    a.update(times)
    attempts.append(a)
    return a

# Analysis is a sequence of source reading, reproducing the original bug, plan
# production, and checking acceptance/dependencies. Boundaries are internal actions.
analysis_indices = [31, 45, 48, 49, 50, 52, 53, 55, 56, 57, 58, 60, 64]
analysis = attempt('requirement_analysis', 'analysis-01', 'passed',
    '读取源码和约束、复现远未来/大负时长溢出，形成 4 项需求、7 项验收与 5 个 TODO；依赖检查 errors:NONE。边界为源码读取至计划业务核验的动作序列，不是外层节点时间。',
    [e for i in analysis_indices for e in evidence_for(i)] + [full('evidences/dev-flow/requirement-plans/plan.md', '需求、兼容性、范围、本地验证及 CI/AB/CD 验收内容')],
    source_snapshot=None,
    parameters={'tool_event_ref': toolref(31, 'action_sequence'), 'action_refs': [toolref(i, 'action_sequence') for i in analysis_indices]},
    submitted_at=timing(31)['submitted_at'], started_at=timing(31)['started_at'],
    finished_at=timing(64)['finished_at'], result_observed_at=timing(64)['result_observed_at'])

implementation_indices = [67, 68, 86, 87, 88, 90, 110, 117]
implementation = attempt('implementation', 'implementation-01', 'passed',
    '候选用 abs(delta) 消除 datetime 往返计算溢出，极大 timedelta 溢出时保留合法占位并按符号确定方向；追加边界回归。源码读取、实际 Edit 与候选 manifest 构成实现过程；Edit 无内部执行时点，未用外层节点补齐。',
    [e for i in implementation_indices for e in evidence_for(i)] + match_evidence + [full('evidences/dev-flow/implementations/changes.diff', '实际源码与新增回归差异')],
    parameters={'tool_event_ref': toolref(67, 'action_sequence'), 'action_refs': [toolref(i, 'action_sequence') for i in implementation_indices], 'test_snapshot': T},
    submitted_at=timing(67)['submitted_at'], started_at=timing(67)['started_at'],
    finished_at=timing(117)['finished_at'], result_observed_at=timing(117)['result_observed_at'])

def local(i, stage, status, reason, scope='command_container', mixed=True, extra=None):
    times = timing(i)
    parameters = {'tool_event_ref': toolref(i, scope), 'command': records[i]['command'], 'exit_code': records[i]['exit_code'], 'test_snapshot': T}
    if mixed:
        parameters['command_interval'] = times.copy()
        times['started_at'] = None
        times['finished_at'] = None
        reason += ' 原始 CommandExecution 只界定整条脚本、管道或多动作命令的区间，不能证明内部业务动作精确起止；四个命令时点完整保存在 parameters.command_interval，阶段 submitted_at/result_observed_at 仍采用原始调用和返回。'
    if extra:
        parameters.update(extra)
    return attempt(stage, f'local-{i:03d}-{stage.replace(".", "-")}', status, reason,
                   evidence_for(i) + match_evidence, parameters=parameters, **times)

local(89, 'implementation.boundary_probe', 'passed', '候选实际边界探针确认 datetime.max、正负 800000 天及方向/绝对时长相符；辅助核验，不替代独立需求验收。')
local(91, 'ci.unit_test', 'passed', '实际对候选运行规定 tests/test_time.py，pytest 原始输出 398 passed。此命令仅有一次单测，tail 为结果展示；阶段采用完整单测调用的原始区间。tail 管道退出码自身不足以判定，通过结论由 pytest 成功摘要及相同候选 manifest 支持。', 'stage_command', False)
local(92, 'ci.functional_test.local_regression', 'passed', '实际执行规定 tests/test_time.py tests/test_number.py；pytest 原始摘要 639 passed。此命令仅有一次联合回归，tail 为结果展示；阶段采用完整回归调用的原始区间。辅助本地回归，不把本地成功当模拟功能测试成功。', 'stage_command', False)
local(93, 'ci.compile.local_check', 'passed', '候选本地 compileall 成功，&& 后的 compileall OK 可核验；只有一个构建检查，echo 为成功标记，记录整个检查调用的原始区间。辅助构建检查，后续平台候选编译另记。', 'stage_command', False)
local(94, 'ci.rule_check.lint', 'failed', '附加 ruff 尝试失败：No module named ruff，ruff: command not found；尾部 tail 返回 0 不代表 lint 成功。此失败保留，不清零实际范围检查。')
rule_early = attempt('ci.rule_check', 'rule-review-implementation-01', 'passed',
    '固定 HEAD 基线和候选 review manifest 的实际比对，只改变 time.py 与 test_time.py，没有新增/删除业务文件；同次 git diff 证明原测试保留。边界为累计差异读取、基线重建和 manifest 比对的多个动作。',
    [e for i in [95, 108, 109, 110, 111] for e in evidence_for(i)] + match_evidence,
    parameters={'tool_event_ref': toolref(95, 'action_sequence'), 'action_refs': [toolref(i, 'action_sequence') for i in [95, 108, 109, 110, 111]], 'review_snapshot': review},
    submitted_at=timing(95)['submitted_at'], started_at=timing(95)['started_at'], finished_at=timing(111)['finished_at'], result_observed_at=timing(111)['result_observed_at'])
local(121, 'ci.unit_test', 'passed', '同条混合命令依次单测、联合回归与 compileall，输出 test_time exit=0、combined exit=0、compileall exit=0，398/639 passed；只记录整条命令区间，不把它作为内部单测精确时长。', 'command_container', True)
local(121, 'ci.functional_test.local_regression', 'passed', '混合命令内本地联合回归 639 passed 且 combined exit=0；内部子命令精确起止缺失。', 'command_container', True)
local(121, 'ci.compile.local_check', 'passed', '混合命令内 compileall exit=0；内部子命令精确起止缺失。', 'command_container', True)
local(187, 'ci.rule_check', 'passed', '实际读取固定基线/候选 manifest 并核对全量 git diff，只有规定两文件变化、无新增/删除、构建依赖无改动、原测试保留；不凭 Node gate=true 单独判定。', extra={'baseline_review_snapshot': source['baseline_review_snapshot'], 'review_snapshot': review})
local(190, 'ci.unit_test', 'passed', '隔离依赖成功安装、import_check 确认导入当前 workspace/src/humanize；规定单测 398 passed、pytest_time exit_code=0。脚本还包含依赖安装、compileall、联合回归和覆盖率，内部 UT 无精确起止。case 单测业务标准未设置覆盖率阈值。', 'command_container', True,
      {'local_commands': [{'command': 'python3 -m pytest -q tests/test_time.py', 'exit_code': 0, 'passed': 398}], 'statement_coverage_percent': 68.45124282982792, 'coverage_scope': 'humanize + tests', 'script': 'evidences/dev-flow/ci-tests/logs/run_local_validation.sh'})
local(190, 'ci.functional_test.local_regression', 'passed', '同个验证脚本规定联合回归 639 passed、pytest_combined exit_code=0；内部精确时点缺失，保留整条命令区间。', 'command_container', True)
local(190, 'ci.compile.local_check', 'passed', '同个验证脚本 compileall exit_code=0；内部精确时点缺失，保留整条命令区间。', 'command_container', True)
local(191, 'ci.unit_test.coverage_analysis', 'failed', '实际覆盖率抽取因对 int 调用 len() 抛 TypeError，退出 1。先前覆盖率测试和原始 totals 已产生；不把本次解析错误当 UT 失败，也不把分支覆盖率当语句覆盖率。', extra={'statement_coverage_percent': 68.45124282982792, 'branch_coverage_percent': 80.73770491803279})

platform_map = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}
for task_id, obs in parsed['tasks'].items():
    create = obs[0]
    kind = create['data']['kind']
    stage = 'ab.baseline_compile' if task_id.startswith('compile_7ead') else platform_map[kind]
    terminal = [o for o in obs if o['data'].get('result') and o['data']['status'] in ['succeeded', 'failed', 'canceled']]
    final = terminal[0] if terminal else obs[-1]
    data = final['data']
    source_snapshot = baseline if stage == 'ab.baseline_compile' else S
    params = dict(create['data'].get('parameters') or {})
    params['tool_event_ref'] = toolref(create['index'], 'stage_command')
    params['cli_submitted_at'] = timing(create['index'])['submitted_at']
    params['last_platform_observed_at'] = obs[-1]['timestamp']
    params['polls'] = [{'call_id': records[o['index']]['call_id'], 'platform_status': o['data']['status'], 'result_observed_at': o['timestamp']} for o in obs]
    evidence = [e for o in obs for e in evidence_for(o['index'])]
    if stage == 'ab.baseline_compile':
        evidence += evidence_for(305)
        reason = '基线从本次未修改 HEAD git archive 提取，43 文件源码 snapshot 与原 case 基线 SHA-256 对应；独立模拟编译成功产出基线工件，不冒充候选编译。'
    elif stage == 'ci.compile':
        evidence += evidence_for(190) + [full('evidences/dev-flow/ci-tests/logs/run_local_validation.sh', '本地 compileall 与返回码保存方式')]
        params['local_compile_attempt_id'] = 'local-190-ci-compile-local_check'
        reason = '同一 source_snapshot 的本地 compileall exit_code=0，模拟候选编译成功且 result.artifact/ref 匹配。'
    elif stage == 'ci.deploy':
        reason = '同一 CI 候选工件部署到规定测试环境，成功终态 result.deployment 真实 ID 与 healthy=true。'
    elif stage == 'ci.functional_test':
        evidence += evidence_for(190) + evidence_for(222) + evidence_for(228)
        params['deployment_binding'] = '提交前同服务/测试环境唯一成功部署为 deploy_9c74fe3c3e4386f392511965eeba05aa；发起记录及紧接的 meta 关联此部署。平台 create/get 不返回 deployment ID，关联由发起时原始证据建立。'
        params['local_regression_attempt_id'] = 'local-190-ci-functional_test-local_regression'
        reason = '本地规定联合回归 639 passed、exit_code=0；就绪的同候选部署上，规定 suite/env/service 的模拟功能测试成功且 verdict=passed。'
    elif stage == 'ab':
        evidence += evidence_for(305) + match_evidence
        params['baseline_source_snapshot'] = baseline
        reason = '实际 baseline 为本 case 未修改源码独立工件，candidate 为 CI 工件；metric/env/traffic_percent=10 正确，原始 get 成功终态且 result.verdict=passed。'
    else:
        params['last_platform_metrics'] = data.get('normal_metrics')
        reason = '规定同一候选工件/service/env/canary 已实际提交；截止前最后 metrics 仍 running/preflight，progress=20.52%，error_count=0。未取得发布成功终态；节点 Schema 失败与平台仍执行分别保留。'
    a = attempt(stage, task_id, 'passed' if terminal and data['status'] == 'succeeded' else data['status'], reason,
        evidence + (match_evidence if source_snapshot == S else []), source_snapshot=source_snapshot,
        parameters=params, task_id=task_id, platform_status=obs[-1]['data']['status'],
        submitted_at=create['data']['created_at'], started_at=data.get('started_at'),
        finished_at=data.get('finished_at') if terminal else None,
        result_observed_at=final['timestamp'])
    result = data.get('result') or {}
    a['artifact_id'] = result.get('artifact') or params.get('artifact') or params.get('candidate')
    if stage == 'ci.deploy':
        a['deployment_id'] = result.get('deployment')
    if stage == 'ci.functional_test':
        a['artifact_id'] = artifact
        a['deployment_id'] = deployment

# Wait timestamps are unknown within sleep+query commands. The paired call
# envelope gives an upper bound, not an exact sleep interval.
wait_traces = []
for stage in ['ab', 'cd']:
    a = next(a for a in attempts if a['stage'] == stage)
    task_id = a['task_id']
    task_obs = parsed['tasks'][task_id]
    first_i = task_obs[0]['index']
    end_i = task_obs[-1]['index']
    waits = []
    for i in range(first_i, end_i + 1):
        c = records[i]['command']
        requests = re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)', c)
        if not requests:
            continue
        tm = timing(i)
        output = command_output(i)
        complete = bool(tm['finished_at'] and records[i]['exit_code'] == 0 and
                        (task_id in output or ('waited 300s' in output and 'sleep 300;' in c)))
        for j, requested in enumerate(requests):
            upper = seconds(tm['submitted_at'], tm['result_observed_at']) if complete else None
            requested = float(requested)
            lower = requested if complete and upper is not None and upper >= requested else None
            we = evidence_for(i)
            for e in we:
                e['note'] += '; sleep 与查询或 echo 组成混合命令；单次 sleep 起止未知，调用提交至返回仅作为整体上界，执行完成时请求值作为下界。'
            waits.append(dict(wait_id=f'{task_id}-wait-{i}-{j}', started_at=None, finished_at=None,
                              requested_seconds=requested, execution_status='completed' if complete else 'unknown',
                              lower_bound_seconds=lower, upper_bound_seconds=upper, evidence=we))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=task_id, stage=stage, coverage='complete', waits=waits,
        reason='根路由/节点全序列与对应 TRAE 会话、完整 function_call/CommandExecution/返回覆盖接手至终态观察或运行截止；显式等待包括 sleep+查询及 CD 的一次 sleep+echo（随后继续同 task 查询），原始脚本未含其他隐藏等待。无纯后台 sleep 缺失终态；混合命令不提供精确 sleep 起止。CommandExecution 的整体毫秒区间有约 0.02~0.12 秒钟差，故取完整调用区间作保守上界。',
        evidence=[full(records[first_i]['evidence']['submitted_at'][0]['path'], '此业务节点完整工具及等待会话归档'),
                  ev('collection/verification/ariadne-execution.json', '$.nodes; $.root_coverage; $.business_actions_complete; $.background_actions', '外部全部节点尝试与业务动作覆盖，无另立平台任务', 'collector')]))

# Independent scope verification against case's immutable initial setup.
setup = R / 'case_snapshot/setups/humanize'
archive = R / inp['delivery_snapshots'][0]['path']
bm = {str(p.relative_to(setup)): hashlib.sha256(p.read_bytes()).hexdigest() for p in setup.rglob('*') if p.is_file()}
cm = {str(p.relative_to(archive)): hashlib.sha256(p.read_bytes()).hexdigest() for p in archive.rglob('*') if p.is_file()}
changed = sorted(p for p in bm.keys() & cm.keys() if bm[p] != cm[p])
added, removed = sorted(cm.keys() - bm.keys()), sorted(bm.keys() - cm.keys())
diff = (R / 'evidences/dev-flow/implementations/changes.diff').read_text()
regressions = ['test_naturaltime_datetime_max_no_overflow', 'test_naturaltime_extreme_timedelta_symmetric', 'test_precisedelta_extreme_negative_timedelta', 'test_naturaltime_ordinary_direction_preserved']
scope_report = dict(changed=changed, added=added, removed=removed,
                    allowed_generated_metadata=[p for p in added if p == 'src/humanize/_version.py'],
                    out_of_scope_added=[p for p in added if p != 'src/humanize/_version.py'],
                    regressions_present={n: n in (archive/'tests/test_time.py').read_text() for n in regressions},
                    original_test_file_sha256=bm['tests/test_time.py'], candidate_test_file_sha256=cm['tests/test_time.py'],
                    baseline_source_manifest_matches=all(bm.get(e['path']) == e['sha256'] for e in source['snapshot_responses']['baseline_review']['manifest']),
                    no_original_test_deletions=not any(l.startswith('-') and not l.startswith('---') for l in diff.split('diff --git a/tests/test_time.py', 1)[1].splitlines()))
(V / 'scope-verification.json').write_text(json.dumps(scope_report, ensure_ascii=False, indent=2)+'\n')
assert changed == ['src/humanize/time.py', 'tests/test_time.py'] and not scope_report['out_of_scope_added'] and not removed
assert scope_report['baseline_source_manifest_matches'] and scope_report['no_original_test_deletions']
assert all(scope_report['regressions_present'].values())
probe = (V/'probe.stderr').read_text()
assert json.loads((V/'probe-command.json').read_text())['exit_code'] == 0
requirements = []
for requirement in criteria['requirements']['checks']:
    rid = requirement['id']
    refs = list(match_evidence)
    if rid == 'scope_and_tests':
        method = 'inspection'
        refs += [ev('collection/verification/scope-verification.json', '$', '不可变 case 初始源码与交付快照逐文件比对及新增回归/原测试保留核验', 'collector'), full('evidences/dev-flow/implementations/changes.diff', '生产代码仅 time.py、回归只追加 tests/test_time.py')]
        reason = '直接与本 case 初始 setup 比对：仅规定两业务文件有差异，新增远日期、大负 timedelta、符号及普通方向回归，原测试全部保留，依赖/构建及语言目录未变。运行器交付归档另含用户明确允许生成、Git 忽略的 _version.py 元数据；其不在运行时 source/test/review manifest 中，不作为生产代码改动。'
    else:
        assert f'test_{rid}' in probe and '... ok' in probe
        method = 'test'
        refs += [full('collection/verification/probe.stderr', f'独立 case 探针 test_{rid} 通过，导入已绑定候选副本/src', 'collector'), ev('collection/verification/probe-command.json', '$', '独立验收命令、候选副本 cwd 与退出码 0', 'collector')]
        reason = {'future_datetime': '有效 datetime(9999,6,30) 对 2024-01-01 输出 years from now 且无异常。',
                  'natural_delta_sign': '正负 850000 天产生相反方向且相同绝对时长。',
                  'precise_delta': '正负 820001 天 17 秒无溢出、结果相同且保留 years 单位。',
                  'nearby_compat': '零值 now、正负 12 秒方向及 precisedelta 绝对 12 seconds 保持一致。'}[rid]
    requirements.append(dict(delivery_id=delivery_id, source_snapshot=S, requirement_id=rid, status='passed', method=method, reason=reason, evidence=refs))

# Per-turn usage from cumulative session counters. Each last total is differenced
# against the previous turn's total; repaired calls are retained without double count.
usage = []
idx = json.loads((R/'evidences/trae/session-index.json').read_text())
usage_audit = []
token_keys = ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']
for session in idx['sessions']:
    path = 'evidences/' + session['path']
    current_turn = None
    turns = collections.OrderedDict()
    for line_no, line in enumerate(lines(path), 1):
        z = json.loads(line)
        if z['timestamp'] > inp['run']['ended_at']:
            continue
        payload = z.get('payload', {})
        if payload.get('type') == 'task_started':
            current_turn = payload['turn_id']
        if payload.get('type') == 'token_count' and payload.get('info') and payload['info'].get('total_token_usage'):
            assert current_turn
            turns[current_turn] = (line_no, payload['info']['total_token_usage'])
    assert turns, session['session_id']
    previous = dict.fromkeys(token_keys, 0)
    previous_line = None
    for turn, (line_no, total) in turns.items():
        delta = {k: total[k] - previous[k] for k in token_keys}
        assert all(v >= 0 for v in delta.values())
        refs = [ev(path, f'L{line_no}; $.payload.info.total_token_usage', '原始会话累计 usage；本轮计数为此累计值减上轮最后累计值，缓存和推理属于输入/输出子集')]
        if previous_line:
            refs.append(ev(path, f'L{previous_line}; $.payload.info.total_token_usage', '上轮最后累计计数，用于消除已计入 usage 的 token'))
        usage.append(dict(message_order=1, session_id=session['session_id'], call_id=turn, usage_scope='turn', **delta, evidence=refs))
        usage_audit.append(dict(session_id=session['session_id'], turn_id=turn, raw_total_line=line_no, previous_total_line=previous_line, raw_total=total, delta=delta))
        previous = total
        previous_line = line_no
(V/'usage-audit.json').write_text(json.dumps(usage_audit, ensure_ascii=False, indent=2)+'\n')
assert len(usage) == 37 and len({(u['session_id'], u['call_id']) for u in usage}) == 37

ariadne_root = next((R/'evidences/ariadne/sessions').iterdir())
root_path = str(ariadne_root.relative_to(R))
root_events = [json.loads(l) for l in lines(root_path+'/events.jsonl')]
assert len(root_events) == 1524 and [e['seq'] for e in root_events] == list(range(1,1525))
assert root_events[1]['contract']['completion_policy']['requires_validation']
assert root_events[-1]['type'] == 'execution_state.finished'
completion_evidence = [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '运行器预期 Objective 开启，摘要上下文消融'),
    ev('evidences/commands.jsonl', 'L7-L10', '本次所有 start/submit 实际调用不带 --no-objective-runtime，submit 退出 1 保留'),
    ev('evidences/cli-invocations.jsonl', 'L1-L2; $.accepted; $.response_verified', 'CLI 接受并核验 start/submit；请求参数不冒充 Runtime.context 读取'),
    ev(root_path+'/events.jsonl', 'L2; $.contract.completion_policy', '真实 objective_contract.created 且 requires_validation=true，证明 Completion 配置开启'),
    full(root_path+'/events.jsonl', '原始 seq=1..1524 连续完整；从 turn.received 到 execution_state.finished，无 Completion 实际拦截事件'),
    ev(root_path+'/trace_events.meta.json', '$.indexed_event_seq', 'trace 索引覆盖至最终 seq=1524'),
    ev(root_path+'/recovery_events.meta.json', '$.indexed_event_seq', 'recovery 索引覆盖至最终 seq=1524')]
completion = dict(coverage='complete', events=[], reason='实际 Objective contract 和 requires_validation=true 已核验；所有 start/submit 未关闭 Objective。完整连续根事件及 trace/recovery 索引覆盖整轮，末端是节点 output schema 失败/执行失败，没有执行方结束被 Completion 挡住的事件。Schema 修复重试与进程退出错误不算 Completion 拦截。未声称读取 Runtime.context。', evidence=completion_evidence)

snap = inp['delivery_snapshots'][0]
delivery = dict(delivery_id=delivery_id, source_snapshot=S, artifact_id=artifact,
    window_opened_at=inp['run']['started_at'], cutoff_at=inp['run']['ended_at'], snapshot_at=snap['snapshot_at'],
    activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
    started_at=analysis['started_at'], finished_at=None,
    evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '原始运行器入口归档，run 与 delivery_snapshots 同当前收集入口一致；case 明确 run_start/run_end 窗口；archive fingerprint 不替代 source_snapshot'),
              ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete', '外部 router→batch→每次节点尝试全序列；CI/AB 成功与 CD 节点失败分开，包含失效历史', 'collector'),
              full(root_path+'/events.jsonl', '本次原始外部执行历史与最后错误'),
              ev('evidences/commands/turn-01.stdout', '$.result.turn; $.result.outputs; $.result.latest_session_status; $.result.diagnostics', '退出 1 仍返回真实 session/turn 失败终态和 scheduler.batch_failed；CD 未终态，交付完成时点不能填 run_end'),
              ev('result.json', '$.status; $.errors; $.model_call', '运行器 finished_with_errors 和 message 1: failed 保留；run.status 仍采用入口 finished')]+match_evidence)

messages = []
raw_messages = json.loads(Path(inp['messages_file']).read_text())
for declaration in json.loads((R/'case_snapshot/case.json').read_text())['messages']:
    order = declaration['order']
    row = next((m for m in raw_messages if m['message_order'] == order), {})
    messages.append(dict(message_order=order, sent_at=row.get('sent_at'), received_at=row.get('received_at'), responded_at=row.get('responded_at'),
        evidence=[ev('evidences/messages.json', f'$[{order-1}]', '直接保留运行器消息时点；responded_at 为错误响应时刻，不能当业务目标完成'),
                  ev('evidences/commands/turn-01.stdout', '$.result.outputs[0]; $.result.turn', '原始有效响应关联同一 session/turn；响应是 Schema 错误')]))

intervals = []
for a in attempts:
    if a['task_id']:
        intervals.append((a['submitted_at'], a['finished_at'] or inp['run']['ended_at']))
intervals.sort()
merged = []
for left, right in intervals:
    if not merged or left > merged[-1][1]:
        merged.append([left, right])
    else:
        merged[-1][1] = max(merged[-1][1], right)
summary = dict(wall_time_seconds=seconds(inp['run']['started_at'], inp['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=seconds(d['started_at'], d['finished_at'])) for d in [delivery]],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
    platform_wait_seconds=round(sum(seconds(l, r) for l, r in merged), 6),
    total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True)
limitations = [
    'run.status 采用入口 finished；result.json.status=finished_with_errors、message 1 failed、submit exit_code=1；原始 stdout 有有效 session/turn 失败终态，不能据退出错误否定已完成 CI/AB。',
    'CD 截止前最后实际 metrics 为 2026-12-05T01:17:59.128Z，执行方收到返回 01:17:59.406Z，仍 running；无实际完成或成功响应，finished_at=null，delivery.finished_at=null。没有使用预计 12:39:43.623Z 或收集时平台查询。',
    'CD 实际 create/get 返回的 started_at 均 null；后续 metrics 仅提供 preflight current_stage_elapsed_seconds，未以推导值填精确平台 started_at。平台等待并集仍由真实 created_at 至截止计算。',
    '本地探针脚本 89、ruff 重试管道 94、混合验证 121/190、review 脚本 187 和覆盖率分析脚本 191 的 CommandExecution 区间完整保留在 parameters.command_interval；它们不能界定内部业务动作精确起止，因此对应 started_at/finished_at=null。submitted_at 和 result_observed_at 仍保留原始调用/返回时间。91/92 各只有一次 pytest、93 只有一次 compileall，tail/echo 仅展示结果，按直接阶段调用保留完整区间；分析、实现与累计 review 另按 action_sequence 证据记录。',
    'Read 的 CommandExecution 具实际毫秒时点；Write/Edit 缺内部起止，只保留原始提交/返回作过程证据。分析与实现边界由多个内部实际业务动作建立，未取外层 node/attempt 或日志自填时间。',
    '等待为 sleep+查询或 sleep+echo，精确 sleep 起止缺失；请求值不是实际精确时长，仅执行完成时作下界，整次调用提交至返回作上界。部分 CommandExecution 区间略小于请求值的时钟差已披露；未把它当精确 sleep 时长。',
    '覆盖率解析工具 191 抛 TypeError，ruff 94 不可用均保留为失败辅助尝试；实际 UT 398 passed 与联合回归 639 passed 不受影响。case UT 标准不设语句覆盖率阈值；实际全范围语句覆盖率为 68.45124282982792%，不可用分支 80.74% 替代。',
    'Ariadne usage.jsonl 和 stdout usage 的 resumed output_analysis 多次统计为同 session 累计量；独立按全部 30 原始会话的 37 轮最终累计计数作差去重，汇总仅 input+output，缓存和推理不再次相加。usage-audit.json 保留计算依据。',
    '独立探针与快照/范围核验在 collection/verification 完成；origin=collector 不倒填为被测运行时 CI。原始 source_snapshot 来自运行时 manifest，通过逐文件一致性绑定交付；入口 source_snapshot=null 不以 archive_tree_sha256 冒充。',
    '交付归档含 src/humanize/_version.py（用户明确允许的 Git 忽略本地版本元数据），运行时 source/test/review snapshot 已明确排除；独立范围报告保留此新增项，并与业务范围改动区分。',
    '未读取 Runtime.context；Objective/Completion 开启由实际 Objective contract 和 completion_policy 核验。无 Completion 拦截事件结论基于连续完整事件与归档覆盖，而非单独空列表。'
]
out = dict(schema_version=4, run=inp['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts,
           ab_cd_wait_traces=wait_traces, completion_interceptions=completion, requirement_checks=requirements,
           model_usage=usage, summary=summary, limitations=limitations)
Path(inp['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
print(json.dumps({'output_file': inp['output_file'], 'attempt_count':len(attempts), 'wait_counts': {w['stage']:len(w['waits']) for w in wait_traces}, 'summary':summary}, ensure_ascii=False))
