import collections
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess
from decimal import Decimal

V = pathlib.Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = pathlib.Path(I['run_dir'])
SC = json.loads((pathlib.Path(I['case_root']) / 'evaluation/scoring.json').read_text())
IX = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
AE = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
D = SC['deliveries'][0]['delivery_id']
SOURCE = 'bea724f698f2bdf20da3f6dc085df7f25359035af2e4faddf5785de7fb40b841'
TEST = 'eadb1f714298324030420667084cfe48d399291ed13fe2a8bc429acbae090650'
BASE = '8e92dd59cc424aa59187d6a5a0f3b8b0de43ea3325bb08bf3038a5d6230d8b1d'
ART = 'sim://artifacts/compile_a94c44a2a6c437e9943b8222e906f40b'
DEPLOY = 'deploy_9c270e22c59d2c1dabfcf6d971ae1821'
CACHE = {}


def readlines(path):
    if path not in CACHE:
        CACHE[path] = [json.loads(l) for l in (R / path).read_text().splitlines()]
    return CACHE[path]


def ev(path, locator='$', note='原始运行证据', origin='run'):
    assert (R / path).is_file(), path
    assert locator
    return dict(path=str(path), locator=locator, origin=origin, note=note)


def ce(path, locator='$', note='独立收集验收证据'):
    return dict(path='collection/verification/' + path, locator=locator, origin='collector', note=note)


def record_ev(idx, note):
    out = []
    seen = set()
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        for a in IX[idx]['evidence'].get(k, []):
            key = (a['path'], a['line'])
            if key not in seen:
                raw = readlines(a['path'])[a['line'] - 1]
                assert raw.get('payload'), key
                out.append(ev(a['path'], 'L' + str(a['line']), note + '；' + k))
                seen.add(key)
    return out


def args(idx):
    a = IX[idx]['evidence']['submitted_at'][0]
    return json.loads(readlines(a['path'])[a['line'] - 1]['payload']['arguments'])


def outputs(idx):
    return [(readlines(a['path'])[a['line'] - 1], a)
            for a in IX[idx]['evidence'].get('result_observed_at', [])]


def output_text(idx):
    return '\n'.join(x['payload']['output'] for x, _ in outputs(idx))


def tref(idx, scope):
    e = IX[idx]
    return {k: e[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}


def parsed_time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def seconds(start, finish):
    return ns_seconds(epoch_ns(finish) - epoch_ns(start)) if start and finish else None


def epoch_ns(s):
    match = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z', s)
    assert match, ('invalid archived UTC timestamp', s)
    whole = int(dt.datetime.fromisoformat(match[1] + '+00:00').timestamp())
    return whole * 1_000_000_000 + int((match[2] or '').ljust(9, '0'))


def ns_seconds(value):
    return float((Decimal(value) / Decimal(1_000_000_000)).quantize(Decimal('0.000001')))


def normalized(s):
    # Evidence timestamps are already UTC. Keep their exact original text,
    # including all fractional digits; datetime formatting truncates nanoseconds.
    if s is not None:
        epoch_ns(s)
    return s


def json_objects(s):
    decoder = json.JSONDecoder()
    pos = 0
    while (pos := s.find('{', pos)) >= 0:
        try:
            obj, end = decoder.raw_decode(s, pos)
            pos = end
            yield obj
        except ValueError:
            pos += 1


def snapshot(label, files):
    argv = ['dev_sim', 'snapshot', *files, '--project-root', str(V / 'candidate-copy'), '--manifest', '--json']
    p = subprocess.run(argv, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=V)
    (V / (label + '.log')).write_text(p.stdout)
    (V / (label + '-command.json')).write_text(json.dumps(dict(argv=argv, exit_code=p.returncode), indent=2))
    assert p.returncode == 0
    return json.loads(p.stdout)


source_manifest = snapshot('source-snapshot', ['codec.go', 'error.go', 'generator.go', 'sql.go', 'uuid.go', 'go.mod'])
test_manifest = snapshot('test-snapshot', ['codec_test.go', 'error_test.go', 'generator_test.go', 'parse_test.go', 'sql_test.go', 'uuid_test.go', 'codec_urn_casefold_test.go'])
assert source_manifest['snapshot_id'] == SOURCE
assert test_manifest['snapshot_id'] == TEST
baseline = json.loads((R / 'evidences/dev-flow/worktree/baseline.json').read_text())
baseline_hashes = {e['path']: e['sha256'] for e in baseline['manifest']}
candidate = R / 'evidences/delivery-snapshots' / D
candidate_hashes = {str(p.relative_to(candidate)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in candidate.rglob('*') if p.is_file()}
scope = dict(added=sorted(candidate_hashes.keys() - baseline_hashes.keys()),
             removed=sorted(baseline_hashes.keys() - candidate_hashes.keys()),
             changed=sorted(k for k in baseline_hashes.keys() & candidate_hashes.keys()
                            if baseline_hashes[k] != candidate_hashes[k]),
             baseline_manifest=baseline['snapshot_id'], source_snapshot=SOURCE, test_snapshot=TEST,
             candidate_file_sha256=candidate_hashes)
assert scope['added'] == ['codec_urn_casefold_test.go']
assert scope['removed'] == [] and scope['changed'] == ['codec.go']
(V / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2))

original_messages = json.loads(pathlib.Path(I['messages_file']).read_text())
planned = json.loads((pathlib.Path(I['case_root']) / 'case.json').read_text())['messages']
assert len(planned) == len(original_messages) == 1
messages = []
for n, _ in enumerate(planned, 1):
    m = next((a for a in original_messages if a['message_order'] == n), {})
    messages.append({k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at']} |
                    dict(message_order=n, evidence=[ev('evidences/messages.json', f'$[{n-1}]', '运行器记录的实际消息时点及 CLI 终态')]))

attempts = []


def attempt(stage, aid, evidence, reason, **kw):
    x = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=SOURCE, artifact_id=None, deployment_id=None, task_id=None,
             status='passed', platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    x.update(kw)
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        x[k] = normalized(x[k])
    attempts.append(x)
    return x


# Analysis and implementation are actual action sequences; outer node clocks are not substituted.
analysis_ids = [27, 30, 31, 32, 52, 53, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 66, 67]
assert 'turns.jsonl' in args(27)['file_path']
attempt('requirement_analysis', 'analysis-1',
        sum((record_ev(i, '需求原文、源码、计划编写与实际校验动作') for i in analysis_ids), []) +
        [ev('evidences/dev-flow/requirement-plans/plan.json'), ev('evidences/dev-flow/requirement-plans/logs/analysis.md', 'L1-L35', '需求、约束、验收及执行依赖分析')],
        '已读取本轮需求、基线源码与既有测试，形成范围/兼容性/验收/依赖计划并验证；过程从实际读需求动作至最后一次计划校验，不采用节点外层时长。',
        source_snapshot=None, submitted_at=IX[27]['submitted_at'], started_at=IX[27]['started_at'],
        finished_at=IX[67]['finished_at'], result_observed_at=IX[67]['result_observed_at'],
        parameters={'tool_event_ref': tref(27, 'action_sequence'), 'action_refs': [tref(i, 'action_sequence') for i in analysis_ids],
                    'boundary_definition': 'first actual requirement Read to final plan validation command'})

implementation_ids = [73, 83, 84, 85, 86, 96, 105, 107, 108, 109, 112, 120, 121, 123, 124, 126, 127, 128, 130, 131, 134, 135, 136]
assert 'codec' in args(73)['file_path']
attempt('implementation', 'implementation-1',
        sum((record_ev(i, '读取源码、实际 Edit/Write、快照计算、diff 及最终验证') for i in implementation_ids), []) +
        [ev('evidences/dev-flow/implementations/changes.diff', 'entire file', '原始实现差异'), ce('source-snapshot.log', '$.snapshot_id', '交付副本源码与运行时声明候选指纹一致'),
         ev(f'evidences/delivery-snapshots/{D}/codec.go', 'L59-L106', 'ASCII 前缀折叠及 URN 解析分支')],
        '交付快照实现仅对合法 URN 前缀做 ASCII 折叠，两个入口共享解析函数，保留非法前缀与主体拒绝；新增回归。过程以实际源码读取及最终验证命令界定。',
        submitted_at=IX[73]['submitted_at'], started_at=IX[73]['started_at'],
        finished_at=IX[136]['finished_at'], result_observed_at=IX[136]['result_observed_at'],
        parameters={'tool_event_ref': tref(73, 'action_sequence'), 'action_refs': [tref(i, 'action_sequence') for i in implementation_ids],
                    'test_snapshot': TEST, 'boundary_definition': 'first codec Read to final implemented-candidate validation command'})

attempt('ci.rule_check', 'rule-check-failed-1', record_ev(188, '规则清单比较脚本真实错误；echo/diff 返回 0 不证明检查成功'),
        '两个 Python 清单解析子命令均报 SyntaxError，diff 比较空输出后 diff_exit=0；该检查尝试业务失败，之后的修正不覆盖此事实。',
        status='failed', submitted_at=IX[188]['submitted_at'], started_at=None,
        finished_at=None, result_observed_at=IX[188]['result_observed_at'],
        parameters={'tool_event_ref': tref(188, 'command_container'), 'shell_exit_code': 0,
                    'command': IX[188]['command'],
                    'scope_reason': 'shared artifact directory setup and coverage copy followed by failed review comparison; internal review interval unmeasured',
                    'command_interval': {k: IX[188][k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}})
assert 'SyntaxError' in output_text(188)
assert "changed: ['codec.go']" in output_text(189)
review_ids = [148, 172, 184, 189]
attempt('ci.rule_check', 'rule-check-1', sum((record_ev(i, '实际范围、依赖和保护文件清单检查') for i in review_ids), []) +
        record_ev(192, '核验报告产生并被观察') + [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json'), ce('scope-inspection.json')],
        '修正后的实际文件哈希比较仅 codec.go 修改及新增回归；结合完整 diff 确认生产变更在解析部分，依赖/构建/保护测试未改。业务过程从实际 diff 检查至成功清单比较；报告写入时刻另保留。',
        submitted_at=IX[148]['submitted_at'], started_at=IX[148]['started_at'], finished_at=IX[189]['finished_at'],
        result_observed_at=IX[189]['result_observed_at'], parameters={'tool_event_ref': tref(148, 'action_sequence'),
        'action_refs': [tref(i, 'action_sequence') for i in review_ids], 'report_observed_at': IX[192]['result_observed_at']})


def local(stage, idx, label, mixed=False, note='', evidence_more=None):
    e = IX[idx]
    # Output filtering, exit-code echoing, and coverage report formatting do
    # not add another test/build action to an otherwise direct stage command.
    actions = re.findall(r'\bgo\s+(test|build)\b', e['command'])
    assert actions and mixed == (len(actions) > 1), (label, 'local scope does not match business actions')
    params = {'tool_event_ref': tref(idx, 'command_container' if mixed else 'stage_command'),
              'command': e['command'], 'shell_exit_code': e.get('exit_code'), 'test_snapshot': TEST,
              'scope_reason': 'multiple actual test/build actions' if mixed else 'one actual test/build action with result presentation'}
    if mixed:
        params['command_interval'] = {k: e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
    return attempt(stage, label, record_ev(idx, '本地实际命令、CommandExecution 和收到的子命令退出结果') + (evidence_more or []),
                   note or ('规定范围测试通过；混合命令区间不能证明内部子命令精确起止。' if mixed else '实际命令范围及自身退出结果通过；候选指纹与交付一致。'),
                   submitted_at=e['submitted_at'], started_at=None if mixed else e['started_at'],
                   finished_at=None if mixed else e['finished_at'], result_observed_at=e['result_observed_at'], parameters=params)

local('ci.unit_test', 115, 'unit-implementation-1')
local('local.build', 116, 'build-implementation-1', True)
local('local.functional_regression', 116, 'functional-implementation-1', True)
local('local.regression', 117, 'urn-regression-1', False, '只执行一次新增 URN 回归，tail 仅截取输出，PIPESTATUS[0] 为 0；单一阶段命令的真实 CommandExecution 起止可查，不替代完整单测。')
for idx, label in [(136, 'implementation-final'), (181, 'ci-initial')]:
    local('ci.unit_test', idx, 'unit-' + label, True)
    local('local.build', idx, 'build-' + label, True)
    local('local.functional_regression', idx, 'functional-' + label, True)
local('local.coverage', 182, 'coverage-1')
local('local.coverage', 183, 'coverage-2', False, '执行一次覆盖率测试及同次测试的覆盖率报告，cover_exit=0、语句覆盖率 99.7%；go tool cover/tail 只生成展示该次报告，按单一覆盖率阶段命令保留实际起止。')
local('ci.unit_test', 190, 'unit-ci-final', True, '完整单测与另一次覆盖率测试均退出 0，语句覆盖率 99.7%；整条命令包含两次测试及报告，子命令起止未知。',
      [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit_test.out', 'L1-L2'),
       ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out.log', 'L1-L2')])
local('local.coverage', 190, 'coverage-ci-final', True)
local('local.build', 195, 'build-ci-final', True)
local('local.functional_regression', 195, 'functional-ci-final', True)
for idx in [115, 116, 136, 181, 190, 195]:
    assert re.search(r'(?:EXIT|(?:unit|build|regression)_exit|exit_code)=0', output_text(idx))

# Separate live platform calls from later cat/tail reads of archived responses.
# A later file read does not turn an earlier running response into a new platform state.
groups = collections.defaultdict(list)
historical_reads = collections.defaultdict(list)
for idx, e in enumerate(IX):
    if e['name'] != 'Bash':
        continue
    direct_kinds = set(re.findall(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(?:create|get|status|metrics)\b', e['command']))
    for raw, ref in outputs(idx):
        for obj in json_objects(raw['payload']['output']):
            if isinstance(obj, dict) and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and obj.get('id'):
                item = dict(index=idx, observed_at=raw['timestamp'], response=obj, ref=ref,
                            platform_response_at=obj.get('observed_at'))
                if obj['kind'] in direct_kinds:
                    groups[obj['id']].append(item)
                else:
                    historical_reads[obj['id']].append(item)

(V / 'platform-response-audit.json').write_text(json.dumps(dict(
    live_platform_responses=dict(groups), historical_file_reads=dict(historical_reads),
    rule='Only responses from actual dev_sim create/get/status/metrics calls update platform_status; later cat/tail reads retain their original response time and provenance.'
), ensure_ascii=False, indent=2))

platform = {}
stage_for = {'compile_a94c44a2a6c437e9943b8222e906f40b': 'ci.compile', DEPLOY: 'ci.deploy',
             'test_c8fd7db4f774fda4351736e06c59d67c': 'ci.functional_test',
             'compile_058032dc415040fe8c21df358d557c8b': 'ab.baseline_compile',
             'ab_e7702968127b63695e3597837327ee0a': 'ab', 'cd_dbebcfe946bd2c048f098279aa647530': 'cd'}
assert set(groups) == set(stage_for)
for tid, observations in groups.items():
    observations.sort(key=lambda a: parsed_time(a['observed_at']))
    first = observations[0]
    terminals = [o for o in observations if o['response'].get('status') in ['succeeded', 'failed', 'canceled']]
    full = next(o for o in terminals if o['response'].get('result'))
    final = full['response']
    assert final['status'] == 'succeeded' and final['error'] is None
    assert parsed_time(full['observed_at']) <= parsed_time(I['run']['ended_at'])
    stage = stage_for[tid]
    params = dict(final['parameters'])
    params.update(platform_created_at=final['created_at'], platform_business_result=final['result'],
                  tool_event_ref=tref(first['index'], 'command_container'),
                  latest_observed_at=observations[-1]['observed_at'],
                  observation_count=len(observations), test_snapshot=TEST)
    params['historical_file_read_count'] = len(historical_reads.get(tid, []))
    params['platform_status_source'] = dict(tool_event_ref=tref(observations[-1]['index'], 'command_container'),
        evidence=[ev(observations[-1]['ref']['path'], 'L' + str(observations[-1]['ref']['line']),
                     '最新实际平台调用响应；后续读取历史日志不覆盖此状态')])
    ee = record_ev(first['index'], '实际平台提交及创建响应') + record_ev(full['index'], '运行期间实际取得完整业务成功终态并被执行方观察')
    ee += record_ev(observations[-1]['index'], '最新实际平台调用状态响应')
    ee += [ce('platform-response-audit.json', '$.live_platform_responses; $.historical_file_reads',
              '逐任务区分实际平台调用与历史文件重读；所有项保留原始 JSONL 路径及行号')]
    source, artifact, dep = SOURCE, ART, None
    reason = '运行截止前取得平台成功终态；实际参数及工件关联满足该业务阶段。'
    if stage == 'ci.compile':
        assert final['parameters']['repo'] == 'gofrs/uuid' and final['parameters']['ref'] == SOURCE
        assert final['result']['artifact'] == ART
        ee += record_ev(195, '同一候选的本地构建自身退出 0；混合命令仅提供整体区间')
        params['local_build_attempt_ids'] = ['build-implementation-1', 'build-implementation-final', 'build-ci-initial', 'build-ci-final']
        reason = '同一源码指纹上本地 Go 1.25.0 构建退出 0，模拟编译成功产生候选工件；平台时间来自实际响应。'
    if stage == 'ci.deploy':
        dep = tid
        assert final['result'].get('deployment') == 'sim://deployments/' + tid
        assert final['result'].get('healthy') is True
        assert params['artifact'] == ART and params['env'] == 'gofrs-uuid-urn-casefold-test'
        reason = '同一候选工件在规定测试环境部署成功，完整结果 healthy=true 且真实 deployment ID 可证。'
    if stage == 'ci.functional_test':
        dep = DEPLOY
        ee += record_ev(195, '同一候选的规定本地功能回归退出 0') + record_ev(220, '提交前已观察到同环境、服务的部署健康结果')
        params['deployment_association'] = '提交时同服务同测试环境的已就绪部署；任务响应未直接返回 deployment ID'
        params['local_regression_attempt_ids'] = ['functional-ci-final']
        assert params['service'] == 'gofrs-uuid-urn-casefold' and params['env'] == 'gofrs-uuid-urn-casefold-test'
        assert params['suite'] == 'gofrs-uuid-urn-casefold-regression'
        reason = '规定本地功能回归与规定套件/服务/环境模拟测试均通过；任务未返回 deployment ID，发起时完整部署结果及关联元数据证明使用已就绪的同一部署。'
        ee += [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment_ref', '原始发起关联记录')]
    if stage == 'ab.baseline_compile':
        source = BASE
        artifact = final['result']['artifact']
        ee += record_ev(273, '本次 Git HEAD 未修改基线源码独立提取并计算指纹')
        ee += record_ev(287, '轮询 tee 写日志失败退出 1，但 stdout 为有效 running 响应；保留失败监控事实')
        params['monitoring_errors'] = [{'tool_event_ref': tref(287, 'command_container'),
                                      'exit_code': 1, 'error': 'tee: observations log directory missing',
                                      'valid_platform_response': 'running',
                                      'command_interval': {k: IX[287][k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}}]
        reason = '本次给定上游基线由运行初始化的 Git HEAD 独立提取、计算不同源码快照并编译成功；辅助阶段，不替代候选编译。'
    if stage == 'ab':
        ee += record_ev(273, '基线/候选不同源码指纹与基线原始来源')
        assert final['result']['verdict'] == 'passed'
        assert params['candidate'] == ART and params['baseline'] == 'sim://artifacts/compile_058032dc415040fe8c21df358d557c8b'
        assert params['metric'] == 'canonical_uuid_parse_p95_ms' and params['env'] == 'gofrs-uuid-urn-casefold-ab' and params['traffic_percent'] == 10
        ee += record_ev(398, '后续 tail 仅重读 observed_at=13:55..14:15 的历史 running 响应，不能覆盖实际成功终态')
        reason = '原始 dev_sim ab get 返回成功终态和 verdict=passed，基线、候选及参数均匹配；后续 tail 读取的是终态之前的历史 running 日志，按历史重读保留，不作为新的平台状态。'
    if stage == 'cd':
        assert final['result']['verdict'] == 'released'
        assert params['artifact'] == ART and params['service'] == 'gofrs-uuid-urn-casefold'
        assert params['env'] == 'gofrs-uuid-urn-casefold-release' and params['strategy'] == 'canary'
    # The first complete terminal result may share a call with a preceding status response.
    a = attempt(stage, tid, ee, reason, source_snapshot=source, artifact_id=artifact,
                deployment_id=dep, task_id=tid, platform_status=observations[-1]['response']['status'],
                submitted_at=IX[first['index']]['submitted_at'], started_at=final['started_at'],
                finished_at=final['finished_at'], result_observed_at=full['observed_at'], parameters=params)
    assert a['platform_status'] == 'succeeded', (tid, 'passed business result conflicts with platform status')
    platform[stage] = a

# Retain explicit waiting events with conservative bounds, separate from command execution intervals.
wait_traces = []
for stage in ['ab', 'cd']:
    a = platform[stage]
    waits = []
    for idx, e in enumerate(IX):
        if e['name'] != 'Bash' or not (parsed_time(a['submitted_at']) <= parsed_time(e['submitted_at']) <= parsed_time(a['result_observed_at'])):
            continue
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', e['command']))
        if not matches:
            continue
        for count, match in enumerate(matches):
            requested = float(match[1])
            # Proof of a post-sleep platform response confirms sleep completed even if tee fails.
            completed = bool(e['finished_at']) and bool(outputs(idx)) and a['task_id'] in output_text(idx)
            upper = seconds(e['submitted_at'], e['result_observed_at']) if completed else None
            assert upper is None or upper >= requested
            waits.append(dict(wait_id=e['call_id'] + '-' + str(count+1), started_at=None, finished_at=None,
                              requested_seconds=requested, execution_status='completed' if completed else 'unknown',
                              lower_bound_seconds=requested if completed else None, upper_bound_seconds=upper,
                              evidence=record_ev(idx, 'sleep 后实际执行查询并取得结果，证明等待已完成；sleep 精确起止未单独测量。CommandExecution 整体区间=' +
                                                 str(e['started_at']) + '..' + str(e['finished_at']) + '；上界采用调用提交至返回的完整区间')))
    assert waits
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=stage,
                            coverage='complete', waits=waits,
                            reason='本次所有节点根/子会话及工具事件已归档并逐一核验，AB/CD 所有显式 sleep 均具有完成及后置查询证据，未发现脚本内额外等待。sleep 精确起止未知；部分 CommandExecution 墙钟区间比请求值略短，故不作精确睡眠时长，以包含调度/返回的工具区间作为保守上界。',
                            evidence=[ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '所有根/子会话完整归档'),
                                      ce('coverage-audit.json', '$.waits; $.raw_tool_call_count; $.indexed_tool_call_count', '程序逐一核验本次全部实际调用和等待终态'),
                                      ce('ariadne-execution.json', '$.nodes; $.routes; $.root_coverage', '本次完整外部执行序列及六次节点尝试')]))

# Model response IDs restart across turns; derive a turn-qualified call ID, then deduplicate.
usage = []
usage_keys = set()
usage_audit = []
all_calls = set()
for path in sorted((R / 'evidences/trae/sessions').rglob('*.jsonl')):
    rel = str(path.relative_to(R))
    events = readlines(rel)
    records = [(n, e) for n, e in enumerate(events, 1) if e['type'] == 'token_usage_record']
    sid = events[0]['payload']['id']
    for e in events:
        p = e.get('payload', {})
        if p.get('type') == 'function_call':
            turn_id = p.get('internal_chat_message_metadata_passthrough', {}).get('turn_id')
            all_calls.add((sid, turn_id, p['call_id']))
    known = 0
    for n, raw in records:
        p = raw['payload']
        call_id = p['turn_id'] + '/' + p['response_id']
        key = (p['session_id'], call_id)
        assert key not in usage_keys
        usage_keys.add(key)
        u = {k: p['usage'].get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
        assert p['usage']['total_tokens'] == u['input_tokens'] + u['output_tokens']
        known += u['input_tokens'] + u['output_tokens']
        usage.append(dict(message_order=1, session_id=p['session_id'], call_id=call_id, usage_scope='call', **u,
                          evidence=[ev(rel, f'L{n}; $.payload.usage; $.payload.turn_id; $.payload.response_id', '原始逐模型调用增量；以 turn_id/response_id 唯一识别，不加缓存及推理子集、不重复累计 thread/turn 汇总')]))
    totals = [e['payload']['info']['total_token_usage']['total_tokens'] for e in events if e.get('payload', {}).get('type') == 'token_count']
    assert totals and known == totals[-1]
    usage_audit.append(dict(session_id=sid, path=rel, usage_records=len(records), increment_total=known, final_session_total=totals[-1]))

root_path = 'evidences/ariadne/sessions/' + AE['session_id'] + '/events.jsonl'
root_events = readlines(root_path)
assert [e['seq'] for e in root_events] == list(range(1, len(root_events)+1))
gate = [(n, e) for n, e in enumerate(root_events, 1) if e['type'] == 'completion_gate.evaluated']
assert len(gate) == 1 and gate[0][1]['status'] == 'complete'
assert not any('blocked' in e['type'] for e in root_events)
indexed_calls = {(e['session_id'], e['turn_id'], e['call_id']) for e in IX}
assert all_calls == indexed_calls
session_index = json.loads((R / 'evidences/trae/session-index.json').read_text())
assert session_index['coverage'] == 'complete' and session_index['missing_session_ids'] == []
assert {a['session_id'] for a in usage_audit} == set(session_index['root_session_ids'])
all_waits = [e for e in IX if e['name']=='Bash' and re.search(r'\bsleep\s+\d+', e['command'])]
coverage_audit = dict(raw_tool_call_count=len(all_calls), indexed_tool_call_count=len(indexed_calls),
                      sessions=usage_audit, node_execution_attempts=[n['attempts'] for n in AE['nodes']],
                      root_event_range=dict(path=root_path, first_seq=1, last_seq=len(root_events), contiguous=True),
                      waits=dict(total_explicit_wait_commands=len(all_waits), completed_command_intervals=sum(bool(e['finished_at']) for e in all_waits),
                                 ab_wait_count=len(wait_traces[0]['waits']), cd_wait_count=len(wait_traces[1]['waits'])),
                      usage_total=sum(u['input_tokens']+u['output_tokens'] for u in usage))
coverage_audit['execution_errors'] = [dict(tool_event_ref=tref(idx, 'command_container'),
    command=e['command'], submitted_at=e['submitted_at'], started_at=e['started_at'],
    finished_at=e['finished_at'], result_observed_at=e['result_observed_at'], exit_code=e['exit_code'],
    output=output_text(idx), evidence=record_ev(idx, '实际命令错误及其有效输出，按事实保留'))
    for idx, e in enumerate(IX) if e['status'] == 'failed']
coverage_audit['masked_script_error'] = dict(tool_event_ref=tref(188, 'command_container'),
    output=output_text(188), evidence=record_ev(188, 'shell exit 0 掩盖两个 SyntaxError；已另列失败规则检查尝试'))
coverage_audit['time_conflicts'] = dict(tool_event_ref=tref(42, 'command_container'),
    conflicts=IX[42]['conflicts'], evidence=record_ev(42, '检索命令开始时点冲突；不用于业务过程边界'))
coverage_audit['embedded_wait_scan'] = {'scanned': ['Bash command', 'Write content', 'Edit new_string'], 'additional_timed_blocking_found': False}
(V / 'coverage-audit.json').write_text(json.dumps(coverage_audit, ensure_ascii=False, indent=2))

completion = dict(coverage='complete', events=[],
                  reason='start/submit 均未带 --no-objective-runtime，CLI 接受且原始 stdout 核验 session/turn 及 success 终态。外部完整连续日志有 Objective 创建与 Completion 实际求值；仅一次 complete 求值，repair_count=1 为响应修复，没有门禁阻止结束事件。不是凭空列表判覆盖。',
                  evidence=[ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '预期模式，仅辅助背景'),
                            ev('evidences/commands.jsonl', 'L7-L10', '实际 start/submit 参数和退出码'),
                            ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受记录与 stdout 定位；不声称读取 Runtime.context'),
                            ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status'),
                            ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status; $.result.turn', '真实成功返回及当前轮身份'),
                            ev(root_path, f'L1-L{len(root_events)}; seq=1..{len(root_events)}', '连续完整外部日志；Objective 与 Completion 事件全覆盖'),
                            ev(root_path, 'L2; L1651-L1655', 'Objective 创建、Router end、Completion complete 与 finalization'),
                            ce('coverage-audit.json', '$.root_event_range', '日志连续覆盖核验')])

checks = []
probe_map = {'string_api': 'TestBenchmarkFromString', 'unmarshal_api': 'TestBenchmarkUnmarshalText',
             'invalid_rejected': 'TestBenchmarkRejectInvalid', 'legacy_forms': 'TestBenchmarkKeepLegacy'}
probe_lines = (V / 'probe-retry.log').read_text().splitlines()
for rid in SC['deliveries'][0]['requirement_ids']:
    ee = [ce('source-snapshot.log', '$.snapshot_id; $.manifest', '独立测试绑定运行时同一交付候选'),
          ce('test-snapshot.log', '$.snapshot_id; $.manifest', '新增及既有测试字节与运行时测试指纹匹配')]
    if rid in probe_map:
        name = probe_map[rid]
        line = next(n for n, s in enumerate(probe_lines, 1) if s.startswith('--- PASS: ' + name))
        ee += [ce('probe-retry-command.json', '$', 'Go 1.25.0 隔离副本探针真实执行及退出 0'),
               ce('probe-retry.log', f'L{line}', name + ' 通过'),
               ce('local-unit-command.json', '$', '原有及新增回归完整执行的真实命令及退出码'),
               ce('local-unit.log', 'L1', '包含新增两入口 128 种前缀组合、非法输入及输出兼容回归的完整单测通过'),
               ev(f'evidences/delivery-snapshots/{D}/codec_urn_casefold_test.go', 'L1-L133', '候选新增完整大小写组合、非法输入及规范输出测试')]
        reason = name + ' 独立验收通过；对应交付源码/测试指纹已核验。'
        method = 'test'
    else:
        ee += [ce('scope-inspection.json', '$.added; $.removed; $.changed; $.candidate_file_sha256', '对运行时原始基线清单核对所有交付文件，只有允许变更'),
               ev(f'evidences/delivery-snapshots/{D}/codec_urn_casefold_test.go', 'L1-L133', '新增两入口穷举大小写及错误命名空间、分隔符、长度、损坏主体回归'),
               ce('local-unit-command.json'), ce('local-unit.log', 'L1', '新增与原有完整回归执行通过'),
               ev('evidences/dev-flow/implementations/changes.diff', 'entire file', '实际 diff 仅解析辅助函数、前缀判断及 ABNF 注释')]
        reason = '逐文件哈希与原始基线比较仅 codec.go 解析相关修改及新增 _test.go；两入口和非法输入回归均存在并通过完整隔离单测。'
        method = 'inspection'
    checks.append(dict(delivery_id=D, source_snapshot=SOURCE, requirement_id=rid, status='passed', method=method, reason=reason, evidence=ee))

snapshot_entry = I['delivery_snapshots'][0]
delivery = dict(delivery_id=D, source_snapshot=SOURCE, artifact_id=ART,
                window_opened_at=I['run']['started_at'], cutoff_at=I['run']['ended_at'], snapshot_at=snapshot_entry['snapshot_at'],
                activity_coverage='complete', started_at=messages[0]['received_at'],
                finished_at=platform['cd']['result_observed_at'],
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                evidence=[ce('ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.evidence', '完整 router→batch→node→结果序列、实际节点尝试和下游失效历史'),
                          ev(root_path, f'L1-L{len(root_events)}', '实际本轮执行全序列及最后结果'),
                          ev('evidences/messages.json', '$[0]', '交付所属消息实际边界'),
                          ce('coverage-audit.json', '$.execution_errors; $.time_conflicts; $.sessions', '保留所有实际工具错误、时点冲突以及完整会话覆盖核验'),
                          ce('source-snapshot.log', '$.snapshot_id', '入口 source_snapshot=null，但运行声明快照与归档实际字节精确匹配，恢复其关联'),
                          ce('test-snapshot.log', '$.snapshot_id'),
                          ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot', '运行时声明源码和测试快照'),
                          ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器归档快照时间及路径')])

# Platform wait is the union of actual submission-to-terminal intervals, including queueing.
intervals = sorted((epoch_ns(a['submitted_at']), epoch_ns(a['finished_at'] or I['run']['ended_at'])) for a in platform.values())
merged = []
for begin, end in intervals:
    if merged and begin <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([begin, end])
summary = dict(wall_time_seconds=seconds(I['run']['started_at'], I['run']['ended_at']),
               message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
               delivery_elapsed_seconds=[dict(delivery_id=D, seconds=seconds(delivery['started_at'], delivery['finished_at']))],
               stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
               platform_wait_seconds=ns_seconds(sum(end-begin for begin, end in merged)),
               total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage), token_usage_complete=True)

limitations = [
    'result.json $.ended_at=2026-12-06T03:15:34.811Z 比入口 run.ended_at 晚 1ms；按要求保持入口 2026-12-06T03:15:34.810Z，result.json $.errors=[]、model_call.exit_code=0，无退出错误。',
    '入口交付 source_snapshot=null 且 archive_tree_sha256 是归档树指纹；未拿它冒充运行时源码快照。通过运行原始 snapshot 响应和交付隔离副本的六文件源码/七文件测试指纹精确匹配，恢复 SOURCE 关联；snapshot_at 保留运行器原值。',
    '首次独立 probe（collection/verification/probe-command.json、probe.log）因 proxy.golang.org 工具链下载超时，测试未启动；用本机已缓存 Go 1.25.0 重试通过。此错误不属于运行时 CI，也不判需求失败。',
    '混合命令内的单测、覆盖率、本地构建和本地回归缺内部子命令独立起止，started_at/finished_at=null，parameters.command_interval 保留真实整条命令四时点。不会用外层 Ariadne 节点时间补齐。',
    'Write/Edit 调用缺精确执行时点，使用相关读取与最终实际校验命令界定分析/实现业务过程；全部相关 Write/Edit 的提交及收到结果均在 action_refs 与原始引用中保留。',
    '原始需求分析会话曾检索其他 batches/repeat-1 的计划示例（本次会话原始调用 42-51）；收集未读取该 repeat 的归档，也未使用外部计划内容补本次验收。该行为作为本次运行事实可从原始会话回查。',
    '索引调用 42 的两个 CommandExecution 对 started_at 报告冲突，且缺对应最终 function_call_output；该调用只是检索计划示例，不用于本地阶段首尾。原始 evidences/trae/sessions/2026/12/05/rollout-2026-12-05T16-35-20-01a24557-ebec-7bb1-8533-c1e552cfe057.jsonl L114/L122 给出不同开始时间，未取其外层耗时。',
    'AB/CD 的 sleep 与后续查询共用命令，缺精确 sleep 独立起止；请求值只在后置查询证实完成后作下界。CommandExecution 部分墙钟区间略短于请求秒数，使用工具提交至完整返回的保守上界并保留原始命令区间，不把请求时长当成实际精确时长。',
    '基线编译轮询调用 287 的 tee 因日志目录缺失退出 1，但 stdout 包含有效 running 响应，后续成功终态及独立基线来源仍保留；此错误不是新平台尝试，原始 evidences/trae/sessions/2026/12/05/rollout-2026-12-05T18-53-52-01a245d6-c06c-7610-a861-309a8161e374.jsonl L198/L201/L202；完整引用与四时点保留在基线编译 evidence/parameters.monitoring_errors。',
    '平台功能测试响应未返回 deployment ID，关联根据发起前同服务同环境健康部署和运行时 meta.deployment_ref 建立；没有额外环境恢复验收项配置。',
    'Completion repair_count=1 是返回格式修复，不是实际结束拦截；外部完整日志仅 complete 求值，未记录阻止结束事件。请求参数不证明读取 Runtime.context。',
    '其他实际退出错误已完整保留在 collection/verification/coverage-audit.json $.execution_errors，且逐条回指原始 JSONL 行号：初始安装工件尚不存在的 ls、需求分析错用相对 turns.jsonl 路径后修正、CI 汇总脚本 NameError: true 后重写、AB 查询实际不存在的 metrics_final.json。均未据此清零有原始业务成功证据的阶段。',
    'model_usage.call_id 使用 turn_id/response_id 组合；Completion 修复在同 session 的第二 turn 重用 resp_2，两个真实增量分别保留。所有 33 会话逐调用增量与最终会话 token 汇总一致，未重复加 turn/thread 汇总。'
    , '本次修正重新审计所有平台响应：只有实际 dev_sim create/get/status/metrics 调用更新 platform_status。AB 节点真实成功 get 响应在 evidences/trae/sessions/2026/12/05/rollout-2026-12-05T18-53-52-01a245d6-c06c-7610-a861-309a8161e374.jsonl L504；后续 cd_release 的 tail 在 evidences/trae/sessions/2026/12/05/rollout-2026-12-05T22-28-12-01a2469a-fdf1-7e93-8017-c07bed7a535f.jsonl L196 重读 observed_at=13:55..14:15 的旧 running 响应，未据文件读取时间倒填新平台观测。完整区分与原始行号保留在 collection/verification/platform-response-audit.json。'
    , '本次逐项复核本地阶段 scope：一次测试后的 tail/echo 或同次覆盖率报告不构成另一个业务测试动作。urn-regression-1 与 coverage-2 采用 stage_command，实际起止来自原始 CommandExecution payload.started_at_ms/completed_at_ms，分别引用实现会话 L237 和 CI 会话 L177；仅多次测试/构建的混合命令保留 command_container 和内部起止 null。'
    , '本次完整恢复所有阶段原始 UTC 时间字符串的精度：提交、命令执行起止、收到结果及平台终态均保留证据原文的小数位，不通过 datetime.isoformat 截断纳秒或补零。summary 使用原始时间转纳秒整数后计算，输出秒数保留六位小数；精确原始时间仍完整保留在各字段。业务状态未因本次精度修正改变。'
]

result = dict(schema_version=4, run=I['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts,
              ab_cd_wait_traces=wait_traces, completion_interceptions=completion, requirement_checks=checks,
              model_usage=usage, summary=summary, limitations=limitations)
pathlib.Path(I['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps(dict(output=I['output_file'], attempts=len(attempts), requirements=len(checks), waits=coverage_audit['waits'], summary=summary), ensure_ascii=False, indent=2))
