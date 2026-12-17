import collections
import hashlib
import json
import pathlib
import re
from datetime import datetime, timezone

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((V.parent / 'collect-input.json').read_text())
RULES = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads((V.parent / 'tool-events.json').read_text())['records']
EXTERNAL = json.loads((V / 'ariadne-execution.json').read_text())
RUN = INPUT['run']
DELIVERY = RULES['deliveries'][0]['delivery_id']
SOURCE = 'fb5c130c88047645bf0ab3c285f82234d22f77079dfc5cfcf20c35391206768b'
BASELINE = '535f66dc87c6db8bbd4718f65eae95fd2dc1b2c9ac4a54dc4e75d10a5c419054'
UPSTREAM = json.loads((B / 'case_snapshot/case.json').read_text())['source']['baseline_commit']
ROOT = next((B / 'evidences/ariadne/sessions').glob('*'))
RAW = {}


def read_lines(path):
    path = str(path)
    if path not in RAW:
        RAW[path] = (B / path).read_text().splitlines()
    return RAW[path]


def ev(path, locator, note, origin='run'):
    assert (B / path).is_file(), path
    assert locator
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def full(path, note, origin='run'):
    return ev(path, f'L1-L{max(1, len(read_lines(path)))} (full file)', note, origin)


def payload_at(ref):
    return json.loads(read_lines(ref['path'])[ref['line'] - 1])


def output(i):
    r = INDEX[i]
    return '\n'.join(str(payload_at(e)['payload'].get('output', ''))
                     for e in r['evidence'].get('result_observed_at', []))


def arguments(i):
    d = payload_at(INDEX[i]['evidence']['submitted_at'][0])['payload']['arguments']
    return json.loads(d) if isinstance(d, str) else d


def refs(i):
    r = INDEX[i]
    result = []
    seen = set()
    for kind, items in r['evidence'].items():
        for e in items:
            key = (e['path'], e['line'])
            if key in seen:
                continue
            seen.add(key)
            result.append(ev(e['path'], f'L{e["line"]}',
                             '原始工具事件；关联 session_id + turn_id + call_id；支持 ' + kind))
    return result


def interval(i):
    r = INDEX[i]
    return {k: r[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}


def toolref(i, scope):
    r = INDEX[i]
    return {k: r[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}


def seconds(start, end):
    if start is None or end is None:
        return None
    return round((datetime.fromisoformat(end.replace('Z', '+00:00')) -
                  datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 6)


def objects(text):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        found = text.find('{', pos)
        if found < 0:
            break
        try:
            obj, n = decoder.raw_decode(text[found:])
        except json.JSONDecodeError:
            pos = found + 1
            continue
        pos = found + n
        if isinstance(obj, dict):
            yield obj


def attempt(stage, aid, source=SOURCE):
    return {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': source, 'artifact_id': None, 'deployment_id': None,
            'task_id': None, 'status': 'unknown', 'platform_status': None,
            'submitted_at': None, 'started_at': None, 'finished_at': None,
            'result_observed_at': None, 'parameters': {}, 'reason': '', 'evidence': []}


# Recover and audit the raw tool records. The navigation index is never cited as run evidence.
audit = {'tool_records': [], 'source_manifest_check': {}, 'usage_coverage': [],
         'stage_coverage': [], 'completion_coverage': {}}
for i, r in enumerate(INDEX):
    call = payload_at(r['evidence']['submitted_at'][0])
    assert call['payload']['call_id'] == r['call_id']
    assert call['timestamp'] == r['submitted_at']
    a = arguments(i)
    obs = r['evidence'].get('result_observed_at', [])
    for o in obs:
        d = payload_at(o)
        assert d['payload']['call_id'] == r['call_id']
    for k in ['started_at', 'finished_at']:
        for ref in r['evidence'].get(k, []):
            d = payload_at(ref)
            assert d['type'] == 'event_msg' and d['payload']['type'] == 'item_completed'
            ms = d['payload'].get('started_at_ms' if k == 'started_at' else 'completed_at_ms')
            if ms is not None:
                value = datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
                assert value == r[k], (i, k, value, r[k])
    audit['tool_records'].append({'index': i, 'tool_event_ref': toolref(i, 'command_container'),
                                 **interval(i), 'command': r['command'],
                                 'arguments_path': a.get('file_path') if isinstance(a, dict) else None,
                                 'status': r['status'], 'exit_code': r['exit_code'],
                                 'evidence': refs(i), 'conflicts': r.get('conflicts', [])})

# Match the archived delivery to the actual runtime review manifest.
manifest = next(o for o in objects(output(183)) if 'manifest' in o)['manifest']
snapshot_dir = B / INPUT['delivery_snapshots'][0]['path']
matched = []
for e in manifest:
    p = snapshot_dir / e['path']
    ok = p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == e['sha256']
    matched.append({'path': e['path'], 'expected_sha256': e['sha256'], 'matches': ok})
assert all(e['matches'] for e in matched)
assert SOURCE in output(116) and SOURCE in output(183) and SOURCE in output(315)
audit['source_manifest_check'] = {'source_snapshot': SOURCE, 'runtime_manifest': matched,
                                  'all_match': True, 'runtime_evidence': refs(116) + refs(183) + refs(315),
                                  'delivery_snapshot_path': INPUT['delivery_snapshots'][0]['path']}

stages = []


def sequence(stage, aid, ids, reason, source=SOURCE, exact_start=None, exact_end=None, observation=None):
    a = attempt(stage, aid, source)
    a['status'] = 'passed'
    a['submitted_at'] = INDEX[ids[0]]['submitted_at']
    a['started_at'] = INDEX[exact_start]['started_at'] if exact_start is not None else None
    a['finished_at'] = INDEX[exact_end]['finished_at'] if exact_end is not None else None
    a['result_observed_at'] = INDEX[observation if observation is not None else ids[-1]]['result_observed_at']
    a['parameters'] = {'tool_event_ref': toolref(ids[0], 'action_sequence'),
                       'action_sequence': [{'tool_event_ref': toolref(i, 'action_sequence'), **interval(i)} for i in ids],
                       'first_action_submitted_at': INDEX[ids[0]]['submitted_at'],
                       'last_action_result_observed_at': INDEX[ids[-1]]['result_observed_at']}
    a['reason'] = reason
    a['evidence'] = sum((refs(i) for i in ids), [])
    stages.append(a)
    return a


# The install command also contains shell setup and an exit-reporting command.
# Its CommandExecution timestamps bound the whole container, not the inner
# installation action. Supporting checks likewise retain their own intervals.
prepare = attempt('prepare', 'local-prepare-01', source=None)
install_result = next(o for o in objects(output(11)) if o.get('skill') == 'dev-sim')
assert {i['agent'] for i in install_result['installations']} == {'codex', 'claude-code', 'traex'}
assert all(i['status'] == 'installed' for i in install_result['installations'])
assert 'exit=0' in output(11)
prepare.update(interval(11))
prepare['started_at'] = None
prepare['finished_at'] = None
prepare['status'] = 'passed'
prepare['parameters'] = {
    'command': INDEX[11]['command'],
    'tool_event_ref': toolref(11, 'command_container'),
    'command_interval': interval(11),
    'action': '安装三处 dev-sim skill',
    'installation_result': install_result,
    'supporting_checks': [
        {'tool_event_ref': toolref(i, 'command_container'), **interval(i)}
        for i in range(22) if i != 11
    ],
}
prepare['reason'] = ('本辅助 prepare 尝试绑定实际 dev_sim skill install --agent all 命令：'
                     '原始返回显示 codex、claude-code、traex 三处均 installed，内部退出为0。'
                     '提交及观察时间取该调用自身事件。调用包含 cd、安装及 echo，'
                     '原始 CommandExecution 只测量整个命令容器；该区间保存在 command_interval，'
                     '安装动作内部精确起止缺少独立事件，started_at/finished_at 均为 null。'
                     '版本、snapshot 能力、安装后可读性/current 状态及产物检查作为支持证据，'
                     '分别保留各自区间，不将整个准备节点或多条命令过程当作这条命令的起止。')
prepare['evidence'] = refs(11) + sum((refs(i) for i in range(22) if i != 11), [])
prepare['evidence'] += [full('evidences/dev-flow/prepare/installation.json', '实际安装检查产物')]
stages.append(prepare)
analysis = sequence('requirement_analysis', 'local-analysis-01',
                    [25, 41, 42, 43, 44, 45, 54, 55, 56, 58, 59],
                    '实际读取解析、输出、错误与既有测试，写明两入口、ASCII 大小写、非法输入、保护范围与 CI/AB/CD 验收。Write 只有提交与返回事件，无法给出整个分析过程的精确终态时间；保留 finished_at=null，业务产物和观察成立。',
                    source=None, exact_start=25, observation=59)
analysis['evidence'] += [full('evidences/dev-flow/requirement-plans/plan.md', '需求、约束、兼容性和验收项'),
                         ev('evidences/dev-flow/requirement-plans/plan.json', '$', '结构化需求计划')]
impl = sequence('implementation', 'local-implementation-01', [102, 103, 104, 105, 106, 109],
                '多次实际 Edit 在 codec.go 增加 ASCII 前缀匹配并修改解析分支；Write 新增正常/非法输入两入口回归。源码与交付快照清单一致。Edit/Write 无内部精确起止事件，两个边界填 null；提交与观察时点保留。',
                observation=109)
impl['evidence'] += refs(116) + [full('evidences/dev-flow/implementations/changes.diff', '实际实现差异'),
                                 ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '运行时源码指纹'),
                                 full(INPUT['delivery_snapshots'][0]['path'] + '/codec.go', '对应交付的实现源码')]
review = sequence('ci.rule_check', 'local-rule-check-01', [179, 183, 185, 187, 188],
                  '实际 git 范围检查、基线/候选 manifest 对照与 diff 审查支持：生产仅 codec.go 解析及注释，新加 _test.go，依赖、生成、SQL、构建及既有测试未改。范围检查报告 Write 无内部完成时间，因此 finished_at=null；不把导出 diff 的单次命令当整个 review。',
                  exact_start=179, observation=188)
review['evidence'] += [full('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', '规则检查报告（与实际 diff 和 manifest 交叉核验）'),
                       ev('evidences/dev-flow/worktree/baseline.json', '$.manifest', '改动前实际基线清单')]


def local(stage, aid, i, source=SOURCE, mixed=False, result_marker=None):
    a = attempt(stage, aid, source)
    raw = output(i)
    # Test output plus explicit inner exit markers; never infer a test pass from pipeline/echo exit alone.
    if result_marker:
        assert result_marker in raw
    else:
        assert 'ok ' in raw or 'BUILD_OK' in raw
    a['status'] = 'passed'
    a['submitted_at'] = INDEX[i]['submitted_at']
    a['result_observed_at'] = INDEX[i]['result_observed_at']
    a['parameters'] = {'command': INDEX[i]['command'],
                       'tool_event_ref': toolref(i, 'command_container' if mixed else 'stage_command')}
    if mixed:
        a['parameters']['command_interval'] = interval(i)
    else:
        a['started_at'] = INDEX[i]['started_at']
        a['finished_at'] = INDEX[i]['finished_at']
    a['reason'] = ('原始运行命令及实际输出证明本地业务通过。' +
                   ('混合命令只证明整条执行区间，内部子命令精确起止未知，保留 null。' if mixed else '采用对应 CommandExecution 的内部起止和 function_call_output 的观察时间。') +
                   (' 此为实现前未修改基线的检查，不能替代候选 CI。' if source == BASELINE else ' 与候选源码/测试清单匹配。'))
    a['evidence'] = refs(i)
    stages.append(a)
    return a


local('ci.local_build', 'local-baseline-build-01', 49, BASELINE, True, 'BUILD_OK')
local('ci.unit_test', 'local-baseline-unit-01', 49, BASELINE, True)
local('ci.unit_test', 'local-baseline-unit-02', 89, BASELINE, False)
local('ci.local_build', 'local-candidate-build-01', 112, mixed=True, result_marker='build_exit=0')
local('ci.unit_test', 'local-candidate-unit-01', 112, mixed=True, result_marker='test_all_exit=0')
local('ci.local_functional_test', 'local-candidate-functional-01', 112, mixed=True, result_marker='test_targeted_exit=0')
regression = local('ci.local_regression', 'local-candidate-regression-01', 113, result_marker='PASS')
regression['parameters']['stage_action'] = '格式检查及一次目标回归验证'
regression['parameters']['command_interval'] = interval(113)
regression['reason'] += (' 此命令整体执行一个本地回归验证阶段：附带 gofmt -l 格式检查，'
                         '只执行一次 TestURNPrefix 目标测试，原始输出逐项 PASS。'
                         '阶段起止为该直接验证命令的 CommandExecution 区间，未声明内部 go test 子进程的单独精确起止。')
ut = local('ci.unit_test', 'local-candidate-unit-02', 180, result_marker='EXIT_TEST_ALL=0')
build = local('ci.local_build', 'local-candidate-build-02', 181, result_marker='EXIT_BUILD=0')
ft = local('ci.local_functional_test', 'local-candidate-functional-02', 182, result_marker='EXIT_TEST_TARGETED=0')
cov = local('ci.unit_test', 'local-candidate-unit-coverage-01', 184, result_marker='EXIT_COV=0')
cov['parameters']['stage_action'] = '一次全量单测及其覆盖率报告'
cov['parameters']['command_interval'] = interval(184)
cov['reason'] += (' 此命令整体是一次全量单测验证阶段，包含测试输出目录准备和同次覆盖率报告。'
                  '原始输出 go test 为 ok、EXIT_COV=0、EXIT_FUNC=0，覆盖率为99.7%。'
                  '起止为该直接单测验证命令的 CommandExecution 区间，未声明内部 go test 子进程的单独精确起止。')
assert '99.7%' in output(184)
cov['parameters']['statement_coverage_percent'] = 99.7

# All simulated create/get/status responses come from executor tool output before cutoff.
platform = collections.defaultdict(list)
for i, r in enumerate(INDEX):
    if r['name'] != 'Bash' or 'dev_sim ' not in r['command']:
        continue
    for obj in objects(output(i)):
        if obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and obj.get('id'):
            platform[obj['id']].append((i, obj))
expected_tasks = {
    'compile_53ebd75ae025a44437661a48cd2502ea': ('ci.compile', 196, 208),
    'deploy_4d4da5332a03b62225cabad76bb20012': ('ci.deploy', 212, 220),
    'test_56d985725a6a7b4e46442c4ceb9678d4': ('ci.functional_test', 224, 235),
    'compile_3fa1f440bd3f263511f93a700618d9fb': ('ab.baseline_compile', 319, 336),
    'ab_9ffd3c6ef97dd4a63ded2ce8dc42163e': ('ab', 340, 384),
}
assert set(platform) == set(expected_tasks), set(platform)
for tid, (stage, submitted_i, success_i) in expected_tasks.items():
    history = platform[tid]
    terminal = next(o for i, o in history if i == success_i and o.get('status') == 'succeeded' and o.get('result'))
    assert seconds(RUN['started_at'], INDEX[success_i]['result_observed_at']) >= 0
    assert seconds(INDEX[success_i]['result_observed_at'], RUN['ended_at']) >= 0
    a = attempt(stage, tid, UPSTREAM if stage == 'ab.baseline_compile' else SOURCE)
    a.update({'task_id': tid, 'status': 'passed', 'platform_status': 'succeeded',
              'submitted_at': INDEX[submitted_i]['submitted_at'], 'started_at': terminal['started_at'],
              'finished_at': terminal['finished_at'], 'result_observed_at': INDEX[success_i]['result_observed_at']})
    a['parameters'] = terminal['parameters'] | {
        'request_id': terminal['request_id'], 'platform_created_at': terminal['created_at'],
        'submit_tool_event_ref': toolref(submitted_i, 'stage_command'),
        'platform_observations': [{'tool_event_ref': toolref(i, 'command_container'),
                                   'result_observed_at': INDEX[i]['result_observed_at'],
                                   'platform_status': o['status'], 'platform_started_at': o.get('started_at'),
                                   'platform_finished_at': o.get('finished_at')} for i, o in history],
        'platform_result': terminal['result']}
    a['artifact_id'] = terminal['result'].get('artifact') or terminal['parameters'].get('artifact') or terminal['parameters'].get('candidate')
    a['deployment_id'] = terminal['result'].get('deployment')
    a['evidence'] = sum((refs(i) for i, _ in history), [])
    a['reason'] = '原始创建及终态响应证明模拟任务成功；排队和重复查询保留为同一 task_id 的历史，不增加尝试。时间取实际响应的开始/终态，提交及观察取原始工具事件，未使用预计结束。'
    if stage == 'ci.compile':
        a['parameters']['local_build_attempt_id'] = build['attempt_id']
        a['evidence'] += build['evidence'] + refs(183)
        a['reason'] += ' 对应候选本地 go build ./... 退出 0，工件 ref 与源码指纹一致。'
    elif stage == 'ci.deploy':
        assert terminal['result']['healthy'] is True
        a['reason'] += ' 相同编译工件在指定测试环境部署，实际 deployment ID 已记录，healthy=true。'
    elif stage == 'ci.functional_test':
        dep = next(s for s in stages if s['stage'] == 'ci.deploy')
        a['deployment_id'] = dep['deployment_id']
        a['artifact_id'] = dep['artifact_id']
        a['parameters']['local_functional_attempt_id'] = ft['attempt_id']
        a['parameters']['deployment_link_method'] = '提交前已观察到唯一成功测试部署，service/env 相同；创建响应未提供 deployment ID，以发起前 get 与 create 原始事件证明关联。'
        assert seconds(dep['result_observed_at'], a['submitted_at']) >= 0
        assert terminal['result']['verdict'] == 'passed'
        a['evidence'] += ft['evidence'] + refs(220) + refs(224)
        a['reason'] += ' 本地规定范围回归通过；模拟套件、service/env 正确，提交前唯一同环境部署已被观察到 healthy=true，业务组合条件通过。'
    elif stage == 'ab.baseline_compile':
        a['evidence'] += [ev('case_snapshot/case.json', '$.source.baseline_commit', '本次案例固定未修改上游版本，与实际 baseline compile ref 一致')]
        a['reason'] += ' 独立使用案例规定上游 baseline_commit，未把候选编译当作基线。'
    elif stage == 'ab':
        assert terminal['parameters'] == {'baseline': 'sim://artifacts/compile_3fa1f440bd3f263511f93a700618d9fb',
                                          'candidate': 'sim://artifacts/compile_53ebd75ae025a44437661a48cd2502ea',
                                          'metric': 'canonical_uuid_parse_p95_ms', 'env': 'gofrs-uuid-urn-casefold-ab', 'traffic_percent': 10}
        assert terminal['result']['verdict'] == 'passed'
        a['evidence'] += refs(319) + refs(336) + refs(315)
        a['reason'] += ' 独立上游基线和 CI 候选工件正确，实际 metric/env/traffic=10% 符合要求，实验 verdict=passed。后续外层 ab_validate 因输出 Schema 失败不否定此前业务成功。'
    stages.append(a)

# Only the one existing AB task has waits; no CD task is invented.
ab = next(a for a in stages if a['stage'] == 'ab')
waits = []
for i, r in enumerate(INDEX):
    if r['name'] != 'Bash' or seconds(ab['submitted_at'], r['submitted_at']) < 0:
        continue
    if seconds(r['submitted_at'], ab['result_observed_at']) < 0:
        continue
    matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', r['command']))
    for j, match in enumerate(matches):
        completed = r['status'] == 'completed' and bool(r['finished_at']) and bool(r['result_observed_at'])
        requested = float(match.group(1))
        upper = seconds(r['submitted_at'], r['result_observed_at']) if completed else None
        assert not completed or upper >= requested
        waits.append({'wait_id': f'ab-wait-{len(waits)+1:03d}', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed' if completed else 'unknown',
                      'lower_bound_seconds': requested if completed else None, 'upper_bound_seconds': upper,
                      'evidence': [dict(e, note=e['note'] + '; sleep 与后续查询混合：整条提交至返回为上界，不能当作精确 sleep 起止；完成且后续查询已返回才取请求值作下界。') for e in refs(i)]})
assert len(waits) == 41
wait_traces = [{'attempt_id': ab['attempt_id'], 'task_id': ab['task_id'], 'stage': 'ab', 'coverage': 'complete',
                'waits': waits,
                'reason': '本次外部全历史仅五个实际节点；AB 原始关联会话及全部工具调用覆盖提交到成功被观察范围，41 次 sleep 后查询均返回，无后台 sleep 或额外子会话。单次 sleep 的精确起止未测量；上下界从明确完成事实与整个调用区间取得。部分 CommandExecution 区间比请求短约几十毫秒，披露时钟冲突并用提交至返回区间作上界，不虚构精确 sleep 秒数。',
                'evidence': [ev('collection/verification/ariadne-execution.json', '$.nodes[4].attempts', '全历史 AB 节点及实际会话关联', 'collector'),
                             full(str(ROOT.relative_to(B) / 'events.jsonl'), '完整外部事件覆盖与节点关联'),
                             full(INDEX[340]['evidence']['submitted_at'][0]['path'], 'AB 实际会话完整工具轨迹，从创建到终态观察')]}]

# Token usage is per response in raw TRAE records, not repeated cumulative Ariadne snapshots.
usage = []
seen = set()
usage_complete = True
session_ids = set()
for path in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [(i, json.loads(l)) for i, l in enumerate(path.read_text().splitlines(), 1)]
    entries = [(i, d['payload']) for i, d in rows if d.get('type') == 'token_usage_record']
    if not entries:
        usage_complete = False
        continue
    sid = entries[0][1]['session_id']
    session_ids.add(sid)
    sums = collections.Counter()
    for line, p in entries:
        # response_id restarts at resp_2 on each resumed TRAE turn.
        call_id = p['turn_id'] + ':' + p['response_id']
        key = (p['session_id'], call_id)
        if key in seen:
            continue
        seen.add(key)
        u = p['usage']
        item = {'message_order': 1, 'session_id': p['session_id'], 'call_id': call_id, 'usage_scope': 'call',
                **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                'evidence': [ev(str(path.relative_to(B)), f'L{line}: $.payload.usage; $.payload.turn_id; $.payload.response_id', '逐模型响应实际增量用量；call_id 用原始 turn_id:response_id 组合，避免续轮响应 ID 重用；缓存与推理为子集，不再相加。')]}
        usage.append(item)
        sums.update({k: u.get(k, 0) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']})
    last = entries[-1][1]['thread_token_usage']
    match = all(sums[k] == last[k] for k in sums)
    usage_complete = usage_complete and match
    audit['usage_coverage'].append({'session_id': sid, 'call_count': len(entries), 'increment_sum': dict(sums),
                                   'last_thread_usage': last, 'matches': match,
                                   'evidence': [ev(str(path.relative_to(B)), f'L{entries[-1][0]}: $.payload.thread_token_usage', '会话累计数与逐调用增量和核验')]})
runtime_usage_path = str(next(ROOT.glob('model_usage/usage.jsonl')).relative_to(B))
ariadne_usage = [json.loads(l) for l in read_lines(runtime_usage_path)]
assert session_ids == {s['session_id'] for s in INPUT['sessions'] if s['path'].startswith('evidences/trae/')}
assert session_ids == {u['agent_session_id'] for u in ariadne_usage}
audit['usage_policy'] = '逐 session_id + turn_id + response_id 去重，call_id=turn_id:response_id（续轮 response_id 会重用）；Ariadne 的同一 agent_session_id 多次 usage 快照累计包含前次值，故不与 TRAE 逐响应增量重复相加。覆盖全部 25 个实际 TRAE 会话及 Runtime/Router/handler/output_analysis/失败修复开销。'

# Completion is enabled; complete logs show a failed batch, with no attempted completion interception.
event_path = str(ROOT.relative_to(B) / 'events.jsonl')
events = [json.loads(l) for l in read_lines(event_path)]
assert len(events) == 1112 and [e['seq'] for e in events] == list(range(1, 1113))
state = json.loads((ROOT / 'session.json').read_text())
assert state['execution_state']['objective_contract']['completion_policy']['requires_validation'] is True
for name in ['trace_events.meta.json', 'recovery_events.meta.json']:
    assert json.loads((ROOT / name).read_text())['indexed_event_seq'] == 1112
interceptions = []
assert not any('completion' in e['type'].lower() for e in events)
completion_evidence = [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '本次消融预期，须结合实际调用与 Runtime 合约核验'),
                       full('evidences/cli-invocations.jsonl', '实际 start/submit 均接受 summary-only-context，没有 no-objective-runtime'),
                       full('evidences/commands.jsonl', '全部实际调用参数及退出码'),
                       ev(event_path, 'L2: $.contract.completion_policy', '运行实际建立合约 requires_validation=true'),
                       ev(str(ROOT.relative_to(B) / 'session.json'), '$.execution_state.objective_contract.completion_policy; $.execution_state.completion_gate', '实际 Runtime 合约与门禁状态；非请求参数推断'),
                       full(event_path, '连续 seq=1..1112，包含收消息、五次路由/节点尝试、batch.failed 与 execution_state.finished；无 Completion 拦截事件'),
                       ev(str(ROOT.relative_to(B) / 'trace_events.meta.json'), '$.indexed_event_seq', 'trace 索引覆盖至终态 seq1112'),
                       ev(str(ROOT.relative_to(B) / 'recovery_events.meta.json'), '$.indexed_event_seq', 'recovery 索引覆盖至终态 seq1112'),
                       full('evidences/commands/turn-01.stdout', 'exit=1 仍有有效 session/turn/status=failed 与 Schema 错误，未把异常退出当作 Completion 拦截')]
audit['completion_coverage'] = {'event_count': len(events), 'contiguous_sequence': True,
                               'completion_event_types': [], 'enabled': True, 'evidence': completion_evidence}
(V / 'collection-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

messages_raw = json.loads((B / 'evidences/messages.json').read_text())
messages = [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} |
            {'evidence': [ev('evidences/messages.json', f'$[{i}]', '运行器记录实际发送、接收、响应时间及失败终态；未改用 waiting 边界'),
                          ev(event_path, 'L1', '原始 turn.received 接收时间'),
                          ev('evidences/commands/turn-01.stdout', '$.result.status; $.result.turn.turn_id; $.result.session_id; $.result.diagnostics', '原始有效失败响应和会话关联')]} for i, m in enumerate(messages_raw)]
delivery_ev = [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage', '本次原始外部 router→batch→节点→结果全历史解析，包含 AB 外层失败，未以最终节点表替代历史', 'collector'),
               full(event_path, '原始全历史路由、内部输出附件与结束事件'),
               ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器起止及本交付归档快照事实，deadline 明确为 run_end'),
               full('result.json', '保留 finished_with_errors 与 message 1: failed；入口 run.status=finished 仍原样保留'),
               ev('evidences/commands/turn-01.stdout', '$.result.status; $.result.turn.turn_id; $.result.diagnostics; $.result.latest_session_status', 'submit exit1 的有效失败终态，AB 节点输出 Schema 错误'),
               ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '运行期间声明的源码指纹'),
               ev('collection/verification/collection-audit.json', '$.source_manifest_check', '逐文件核验运行 manifest 与交付快照一致，关联源码身份', 'collector'),
               ev('evidences/dev-flow/ci-tests/compile/attempts/0001/get.json', '$.result.artifact; $.parameters.ref', '本交付候选工件与源码关联')]
delivery = {'delivery_id': DELIVERY, 'source_snapshot': SOURCE,
            'artifact_id': 'sim://artifacts/compile_53ebd75ae025a44437661a48cd2502ea',
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:2]} for a in stages],
            'started_at': INDEX[0]['started_at'], 'finished_at': None, 'evidence': delivery_ev}

checks = []
probe_names = {'string_api': 'TestBenchmarkFromString', 'unmarshal_api': 'TestBenchmarkUnmarshalText',
               'invalid_rejected': 'TestBenchmarkRejectInvalid', 'legacy_forms': 'TestBenchmarkKeepLegacy'}
independent = json.loads((V / 'independent-verification.json').read_text())
assert all(c['exit_code'] == 0 for c in independent['commands'])
assert [r['path'] for r in independent['baseline_comparison'] if not r['equal']] == ['codec.go']
assert independent['added_files'] == ['codec_urn_casefold_test.go']
probe_lines = read_lines('collection/verification/probe.log')
for c in RULES['requirements']['checks']:
    rid = c['id']
    evidence = [ev('collection/verification/collection-audit.json', '$.source_manifest_check', '对应交付快照与运行时源码/测试 manifest 一致', 'collector')]
    if rid in probe_names:
        test = probe_names[rid]
        line = next(i for i, text in enumerate(probe_lines, 1) if text.startswith('--- PASS: ' + test))
        evidence += [ev('collection/verification/probe.log', f'L{line}', test + ' 在归档交付的隔离副本通过', 'collector'),
                     ev('collection/verification/independent-verification.json', '$.commands[3]', '独立探针命令和退出码0；不补记运行时 CI', 'collector')]
        reason = c['check'] + ' 对应独立命名探针通过，绑定本交付已核验快照。'
        method = 'test'
    else:
        evidence += [ev('collection/verification/independent-verification.json', '$.baseline_comparison; $.added_files; $.commands', '原始 case 源码逐文件比较，仅 codec.go 改动及新增 _test.go；独立本地回归通过', 'collector'),
                     full(INPUT['delivery_snapshots'][0]['path'] + '/codec_urn_casefold_test.go', '两入口128种 ASCII 大小写组合，非法命名空间、分隔符、长度、损坏主体回归'),
                     full('evidences/dev-flow/implementations/changes.diff', '生产解析部分及相关注释改动；原有依赖、构建及测试不变')]
        method = 'inspection'
        reason = '范围合规：生产仅 codec.go 的解析与相关注释；新增回归同时覆盖 FromString/UnmarshalText 和非法输入，既有源码、依赖、构建与测试未改。独立全量回归通过。'
    checks.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': rid,
                   'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence})

for required in RULES['deliveries'][0]['required_stages']:
    found = [s['attempt_id'] for s in stages if s['stage'] == required]
    audit['stage_coverage'].append({'stage': required, 'attempt_ids': found,
                                   'reason': '实际尝试按原始事件保留。' if found else '完整本次轨迹中无实际提交/执行；不造 attempt。'})

# Compute union of actual submit-to-terminal platform intervals, including queue time.
spans = sorted((datetime.fromisoformat(a['submitted_at'].replace('Z', '+00:00')),
                datetime.fromisoformat((a['finished_at'] or RUN['ended_at']).replace('Z', '+00:00')))
               for a in stages if a['task_id'] and a['submitted_at'])
merged = []
for start, end in spans:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
summary = {'wall_time_seconds': seconds(RUN['started_at'], RUN['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in stages],
           'platform_wait_seconds': round(sum((end-start).total_seconds() for start, end in merged), 6),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
           'token_usage_complete': usage_complete}

limitations = [
    '入口 run.status=finished 原样保留，但 result.json.status=finished_with_errors、errors=[message 1: failed]，submit exit_code=1；原 stdout $.result 是有效 session/turn 失败终态，diagnostics 记录 Value does not match JSON Schema。原始 events L1108-L1112 证明 ab_validate 外层输出校验失败后执行终止，不能把该失败当 Completion 拦截，也不能清零已观察到的 AB 成功。',
    '完整实际路由/平台/关联会话中未提交 CD；因此没有 CD attempt 或等待记录，交付 finished_at=null，保留所有必做阶段的缺项审计，不报告整体业务交付完成。',
    '需求分析、实现和规则检查包含 Read/Edit/Write 过程；Edit/Write 没有内部 CommandExecution 精确起止。保存实际提交/观察及动作序列，缺失过程边界为 null，未使用外层节点/manifest 起止补齐。',
    '本地混合命令49、112同时执行 build 与 test，其 CommandExecution 区间属于整个命令，不能作内部 go build/go test 精确起止；分阶段保留 command_interval，内部边界 null。命令113只执行一次目标回归并附带格式检查，命令184只执行一次全量单测并生成同次覆盖率报告，按直接阶段命令记录整个阶段命令区间，不声称内部测试子进程的单独起止。基线检查不替代最终候选 CI。',
    '部分 sleep && 查询 CommandExecution 时钟区间比请求的300秒短几十毫秒（例如344）；请求值不当作精确测量。明确完成且查询已返回才作实际等待下界，以提交至返回总区间作上界，sleep 的精确起止为 null。等待覆盖与普通活动覆盖分别审计。',
    '模拟功能测试 create/get 未返回 deployment ID；以提交前已观察到的唯一 healthy 测试部署、相同 service/env 和工件证明关联，parameters 记录该取证方法。',
    '运行器 delivery_snapshots.source_snapshot=null、archive_tree_sha256 仅为归档指纹；本次用原始运行源码指纹116/183/315及逐文件 manifest 与交付一致性建立 source_snapshot，不把 archive_tree_sha256 冒充运行源码指纹。',
    'Ariadne attempts/manifest、节点 runtime_finished_at 和 result_available_at 是不同外层时点（AB handler约15:20:29、外层失败15:28:58），不用于业务阶段时间；业务终态AB为15:17:49.453、原始成功被观察15:18:03.517。',
    'Ariadne model_usage/usage.jsonl 对同一 agent_session_id 的 output_analysis 多次记录累计用量，stdout 汇总也重复包含旧累计值且 total_tokens=0；不使用该汇总计成本，采用原始 TRAE token_usage_record 逐响应增量，核验每会话累计和及全部25会话覆盖。',
    '独立验收发生于收集期间，仅在 collection/verification/candidate-copy 添加探针并运行本地命令，全部证据 origin=collector；未修改原工作区/归档，未查询或创建任何新平台任务。',
]
audit['summary_computation'] = {'platform_intervals': [{'started_at': s.isoformat().replace('+00:00', 'Z'), 'finished_at': e.isoformat().replace('+00:00', 'Z')} for s, e in merged],
                                 'summary': summary, 'stage_count': len(stages), 'model_call_count': len(usage), 'session_count': len(session_ids)}
(V / 'collection-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
candidate = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery],
             'stage_attempts': sorted(stages, key=lambda a: a['submitted_at'] or ''), 'ab_cd_wait_traces': wait_traces,
             'completion_interceptions': {'coverage': 'complete', 'events': interceptions,
                                          'reason': '实际 start/submit 接受 summary-only-context，未关闭 Objective Runtime；原始运行合约 requires_validation=true。连续根事件与 trace/recovery 覆盖到失败终态，无执行方尝试结束被 Completion 门禁实际挡住的事件；batch/output Schema 失败是执行错误。结论来自启用证据及完整日志，非空列表推断。',
                                          'evidence': completion_evidence},
             'requirement_checks': checks, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
out = pathlib.Path(INPUT['output_file'])
out.write_text(json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': str(out), 'stage_count': len(stages), 'wait_count': len(waits), 'usage_call_count': len(usage), 'summary': summary}, ensure_ascii=False, indent=2))
