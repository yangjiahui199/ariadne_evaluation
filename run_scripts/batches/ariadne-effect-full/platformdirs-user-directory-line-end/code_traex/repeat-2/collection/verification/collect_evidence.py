import difflib
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
INPUT = json.loads((V.parent / 'collect-input.json').read_text())
(V / 'runner-input.json').write_bytes((V.parent / 'collect-input.json').read_bytes())
B = Path(INPUT['run_dir'])
DID = 'platformdirs-user-directory-line-end'
SNAP = B / INPUT['delivery_snapshots'][0]['path']
CASE = Path(INPUT['case_root'])
INDEX = json.loads((V / 'tool-index.json').read_text())
AUDIT = json.loads((V / 'session-audit.json').read_text())
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())
S = SOURCE['source_snapshot']
T = SOURCE['test_snapshot']
R = SOURCE['review_snapshot']


def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None


def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def cev(c, note):
    return [ev(c['path'], f"L{c['call_line']}", note + '：实际工具调用'),
            ev(c['path'], f"L{c['result_line']}", note + '：实际工具结果与观察时间')]


def call(tag, line):
    return next(c for c in INDEX if tag in c['path'] and c['call_line'] == line)


def manifest(root, paths, excludes):
    result = []
    for path in paths:
        base = root / path
        files = [base] if base.is_file() else base.rglob('*')
        for p in files:
            rel = p.relative_to(root).as_posix()
            if any(rel == x or rel.startswith(x + '/') for x in excludes):
                continue
            if p.is_symlink():
                result.append({'path': rel, 'type': 'symlink', 'sha256': hashlib.sha256(os.readlink(p).encode()).hexdigest()})
            elif p.is_file():
                result.append({'path': rel, 'type': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    return sorted(result, key=lambda x: x['path'])


def fingerprint(entries):
    raw = 'dev_sim.snapshot/v1\n' + json.dumps(entries, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


scopes = {}
for name in ['source', 'test', 'review']:
    spec = SOURCE[name + '_scope']
    m = manifest(SNAP, spec['paths'], spec['exclude'])
    expected = SOURCE[name + '_snapshot']
    scopes[name] = {'expected_snapshot': expected, 'computed_snapshot': fingerprint(m),
                    'matches': fingerprint(m) == expected, 'entry_count': len(m), 'manifest': m}
    assert scopes[name]['matches'], (name, scopes[name])
base_manifest = json.loads((B / 'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']
bm = {x['path']: x['sha256'] for x in base_manifest}
cm = {x['path']: x['sha256'] for x in scopes['review']['manifest']}
delta = {'added': sorted(cm.keys() - bm.keys()), 'removed': sorted(bm.keys() - cm.keys()),
         'changed': sorted(k for k in bm.keys() & cm.keys() if bm[k] != cm[k])}
assert delta == {'added': [], 'removed': [], 'changed': ['src/platformdirs/unix.py', 'tests/test_unix.py']}
base_src = manifest(CASE / 'setups/platformdirs', ['src'], [])
version = next(x for x in scopes['source']['manifest'] if x['path'] == 'src/platformdirs/version.py')
base_src.append(version)
base_src.sort(key=lambda x: x['path'])
baseline_s = fingerprint(base_src)
assert baseline_s == 'fa097f1d871521a48766bcc3c2d2e360e170facffef65c53cb2e52f7eb5344e9'
scope_audit = {'algorithm': 'sha256("dev_sim.snapshot/v1\\n" + compact JSON of sorted path/type/sha256 entries)',
               'delivery_archive': str(SNAP.relative_to(B)), 'scopes': scopes,
               'baseline_manifest_delta': delta, 'case_baseline_with_generated_version_snapshot': baseline_s,
               'version_metadata': 'version.py is upstream-ignored generated local metadata, present in archived source; no build/dependency definition changed.'}
(V / 'snapshot-audit.json').write_text(json.dumps(scope_audit, ensure_ascii=False, indent=2) + '\n')
diffs = []
for rel in delta['changed']:
    old = (CASE / 'setups/platformdirs' / rel).read_text().splitlines(True)
    new = (SNAP / rel).read_text().splitlines(True)
    diffs.extend(difflib.unified_diff(old, new, fromfile='baseline/' + rel, tofile='delivery/' + rel))
(V / 'scope.diff').write_text(''.join(diffs))

attempts = []


def local(stage, aid, first, last=None, source=S, status='passed', reason='', parameters=None, extra=None):
    last = last or first
    e = cev(first, reason)
    if last != first:
        e += cev(last, '业务结果核验')
    e += extra or []
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': first['called_at'],
         'started_at': first['called_at'], 'finished_at': last['returned_at'],
         'result_observed_at': last['returned_at'], 'parameters': parameters or {}, 'reason': reason, 'evidence': e}
    attempts.append(a)
    return a


# Local stages use actual business tool events, never outer node completion times.
prepare_calls = [c for c in INDEX if '17-23-07' in c['path']]
local('prepare', 'prepare-0001', prepare_calls[0], prepare_calls[-1], source=None,
      reason='辅助准备阶段实际检查 dev_sim 0.2.9 和 snapshot 支持，安装缺失的 claude-code skill，并核验三个安装位置。',
      extra=[ev('evidences/dev-flow/prepare/installation.json', '$', '运行期间生成的安装与 CLI 记录')])
local('requirement_analysis', 'requirement-analysis-0001', call('17-24-36', 47), call('17-24-36', 223), source=None,
      reason='读取 Unix 解析和回归后整理 LF/CRLF、EOF、兼容性、临时目录与范围限制；REQ-1..4、ACC-1..6、TODO-1..6 已落盘并复核。',
      extra=[ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos', '完整需求与验收分解'),
             ev('evidences/dev-flow/requirement-plans/plan.md', 'L1', '需求、限制与执行计划')])
local('ci.unit_test', 'baseline-unit-test-0001', call('17-24-36', 102), source=None, status='failed',
      reason='需求分析中在未修改基线上运行 -k unquoted-backslash，实际结果 1 failed、1 passed、868 deselected；这是基线缺陷确认，不能当作候选单测。',
      parameters={'candidate_role': 'unmodified_baseline', 'selection': 'unquoted-backslash', 'source_snapshot_at_execution': None})
local('implementation', 'implementation-0001', call('17-30-37', 236), call('17-30-37', 413),
      reason='实际 Edit 修改 unix.py 和 test_unix.py；候选归档及重算的源码/测试摘要与运行记录一致，完成行终止判断与回归增补。',
      parameters={'test_snapshot': T, 'review_snapshot': R},
      extra=[ev('evidences/dev-flow/implementations/changes.diff', 'L1', '运行归档的真实源码和测试 diff'),
             ev('evidences/delivery-snapshots/' + DID + '/src/platformdirs/unix.py', 'L250', '交付中的实现'),
             ev('collection/verification/snapshot-audit.json', '$.scopes', '独立重算交付源码、测试及审查摘要均匹配', 'collector')])
local('ci.unit_test', 'implementation-unit-test-0001', call('17-30-37', 295),
      reason='在最终候选内容上实际执行完整 tests/test_unix.py，875 passed in 3.73s。',
      parameters={'command': 'PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py', 'test_snapshot': T})
local('implementation.local_compile_and_regression', 'implementation-local-regression-0001', call('17-30-37', 302),
      reason='辅助本地验证：compileall OK；完整 tests/test_unix.py tests/test_api.py 为 1279 passed、11 skipped。',
      parameters={'commands': ['python3 -m compileall -q src/platformdirs', 'PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py'], 'test_snapshot': T})
local('ci.unit_test', 'implementation-targeted-unit-test-0001', call('17-30-37', 308),
      reason='实现期间补充针对性回归：-k "unquoted-backslash or unquoted-absolute-backslash"，7 passed、868 deselected；这是补充测试，完整单测由另一次尝试提供。',
      parameters={'selection': 'unquoted-backslash or unquoted-absolute-backslash', 'full_suite': False, 'test_snapshot': T})
local('ci.rule_check', 'ci-rule-check-0001', call('17-40-36', 84),
      reason='实际将当前 review manifest 与运行前基线逐文件比较：无新增/删除，只改 unix.py 和 test_unix.py；结合真实 diff，既有测试未删除或削弱、构建和依赖及其他后端未改。',
      parameters={'review_snapshot': R, 'test_snapshot': T, 'changed_paths': delta['changed']},
      extra=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', 'L1', '运行期间生成的范围审查记录'),
             ev('evidences/dev-flow/implementations/changes.diff', 'L1', '真实 diff 仅增加测试、限定生产修改'),
             ev('collection/verification/snapshot-audit.json', '$.baseline_manifest_delta', '独立摘要和范围核对', 'collector')])
local('ci.unit_test', 'ci-unit-test-0001', call('17-40-36', 139),
      reason='CI 实际执行完整 tests/test_unix.py，875 passed in 3.96s；日志显示 EXIT_CODE=0（该 shell 状态来自 tail 管道末端，pytest 正常成功摘要另行保留）。',
      parameters={'command': 'PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py', 'test_snapshot': T, 'tests_passed': 875})
local('ci.local_compile_and_regression', 'ci-local-regression-0001', call('17-40-36', 160),
      reason='CI 本地 compileall 直接记录 EXIT=0；完整 Unix/API 功能回归为 1279 passed、11 skipped，正常成功摘要与命令均保留。模拟功能测试在后续同一就绪部署上另行执行。',
      parameters={'commands': ['python3 -m compileall -q src/platformdirs', 'PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py'], 'test_snapshot': T})
local('ci.unit_test', 'ci-coverage-test-0001', call('17-40-36', 171), status='failed',
      reason='覆盖率测试初始化失败：ModuleNotFoundError: No module named covdefaults。打印的 EXIT_CODE=0 是 tail 的管道状态，不能覆盖实际异常。',
      parameters={'coverage': True, 'test_snapshot': T})
local('ci.unit_test', 'ci-coverage-test-0002', call('17-40-36', 179),
      reason='安装缺失 covdefaults 后重跑覆盖率单测，875 passed；236 语句中覆盖 235、44 分支中覆盖 43，报告的综合覆盖率 99.29%。',
      parameters={'coverage': True, 'test_snapshot': T, 'statements': 236, 'covered_statements': 235, 'covered_branches': 43, 'branches': 44})
local('ci.unit_test', 'ci-coverage-test-0003', call('17-40-36', 187),
      reason='再运行覆盖率单测以导出真实 coverage.json，875 passed；语句覆盖 235/236（99.576%），分支覆盖 43/44（97.727%），综合报告 99.286%。',
      parameters={'coverage': True, 'test_snapshot': T, 'statements': 236, 'covered_statements': 235, 'covered_branches': 43, 'branches': 44},
      extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.files["src/platformdirs/unix.py"].summary', '实际 pytest-cov 导出的覆盖率文件')])


def json_objects(text):
    # Only JSON returned as raw tool output is used; Write arguments/self-authored summaries are excluded.
    decoder = json.JSONDecoder()
    for line in text.splitlines():
        if line.startswith('{'):
            try:
                obj, _ = decoder.raw_decode(line)
                if isinstance(obj, dict):
                    yield obj
            except ValueError:
                pass


platform_obs = {}
for c in INDEX:
    if c['name'] != 'Bash':
        continue
    cmd = c['arguments'].get('command', '')
    if not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|status|metrics|logs)\b', cmd):
        continue
    for obj in json_objects(c['output']):
        if obj.get('id') and obj.get('kind') and obj.get('status'):
            platform_obs.setdefault(obj['id'], []).append((c, obj))

task_specs = {
    'compile_fa255379eb2b5f8958c8859af78fe7e3': ('ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001/response-get.json'),
    'deploy_94cd5e9ed37ffda95e94dcf280e817b4': ('ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001/response-get.json'),
    'test_334defa15662d6c5643656fd4c1a8156': ('ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/response-get.json'),
    'compile_ace73ebe4491d15be2c9b157035ae341': ('ab.baseline_compile', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile-get.json'),
    'ab_56e57795d362990889f22d8873e01005': ('ab', 'evidences/dev-flow/experiments/attempts/0001/get.json'),
    'cd_8b6048143659b4560c8a824932d83a52': ('cd', 'evidences/dev-flow/releases/attempts/0001/get.json'),
}
candidate_artifact = 'sim://artifacts/compile_fa255379eb2b5f8958c8859af78fe7e3'
deployment = 'sim://deployments/deploy_94cd5e9ed37ffda95e94dcf280e817b4'
for task_id, (stage, report_path) in task_specs.items():
    observations = sorted(platform_obs[task_id], key=lambda x: dt(x[0]['returned_at']))
    create_c, create_obj = next((c, o) for c, o in observations if re.search(r'\bdev_sim\s+\w+\s+create\b', c['arguments']['command']))
    successes = [(c, o) for c, o in observations if o['status'] == 'succeeded' and o.get('finished_at')]
    terminal_c, terminal_obj = successes[0]
    last_c, last_obj = observations[-1]
    report = json.loads((B / report_path).read_text())
    assert report['id'] == task_id and report['status'] == 'succeeded'
    assert dt(terminal_c['returned_at']) <= dt(INPUT['run']['ended_at'])
    parameters = dict(create_obj['parameters'])
    parameters['request_id'] = create_obj['request_id']
    source = baseline_s if stage == 'ab.baseline_compile' else S
    artifact = report.get('result', {}).get('artifact') if stage in ['ci.compile', 'ab.baseline_compile'] else candidate_artifact
    dep = deployment if stage in ['ci.deploy', 'ci.functional_test'] else None
    evidence = cev(create_c, '平台任务实际创建响应') + cev(terminal_c, '截止前执行方第一次观察到成功终态')
    evidence += [ev(report_path, '$.id; $.status; $.started_at; $.finished_at; $.result', '运行已保存的同一任务成功响应')]
    reason = '实际 dev_sim 任务成功；参数、提交时间、开始及实际终态均来自创建响应和截止前终态查询。'
    if stage == 'ci.compile':
        evidence += cev(call('17-40-36', 160), '对应候选本地 compileall EXIT=0')
        evidence += [ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '编译 ref 与候选源码摘要一致')]
        reason += '本地 compileall 已成功，编译工件对应同一源码摘要。'
    if stage == 'ci.deploy':
        reason += '测试环境与工件匹配，真实 deployment ID 已返回，healthy=true。'
    if stage == 'ci.functional_test':
        evidence += cev(call('17-40-36', 160), '候选本地 Unix/API 回归通过')
        evidence += [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment; $.artifact', '发起时保存的部署和工件关联'),
                     cev(next(c for c, o in platform_obs['deploy_94cd5e9ed37ffda95e94dcf280e817b4'] if (o.get('result') or {}).get('healthy')), '测试提交前就绪的唯一同服务同环境部署')[1]]
        reason += '本地完整 Unix/API 回归通过；平台测试未回传 deployment ID，提交前部署成功查询及发起元数据证明关联。'
    if stage in ['ab', 'ab.baseline_compile']:
        evidence += cev(call('01a2220b', 165), 'git archive HEAD src 独立基线来源与基线/候选源码 sha256')
        evidence += [ev('collection/verification/snapshot-audit.json', '$.case_baseline_with_generated_version_snapshot', '给定未修改源码加同一生成版本元数据的摘要与基线 ref 一致', 'collector')]
        reason += '基线独立取 git HEAD 未修改上游源码，另编译成基线工件；候选使用 CI 工件。'
    if stage == 'ab':
        reason += '实际 metric、env、traffic_percent 均保留，verdict=passed。'
    if stage == 'cd':
        reason += '发布同一 CI/AB 候选工件，service/env/strategy 均保留，verdict=released。'
    attempts.append({'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': task_id,
                     'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': dep, 'task_id': task_id,
                     'status': 'passed', 'platform_status': last_obj['status'],
                     'submitted_at': create_obj['created_at'], 'started_at': terminal_obj['started_at'],
                     'finished_at': terminal_obj['finished_at'], 'result_observed_at': terminal_c['returned_at'],
                     'parameters': parameters, 'reason': reason, 'evidence': evidence})

attempts.sort(key=lambda a: dt(a['submitted_at']))
wait_traces = []
for stage in ['ab', 'cd']:
    a = next(x for x in attempts if x['stage'] == stage)
    waits = []
    cs = [c for c in INDEX if dt(a['submitted_at']) <= dt(c['called_at']) <= dt(a['result_observed_at'])]
    for c in cs:
        if c['name'] != 'Bash':
            continue
        command = c['arguments'].get('command', '')
        sleep_matches = re.findall(r'(?:^|&&|[;\n])\s*(?:\\\s*)?sleep\s+(\d+)(?=\s|$)', command)
        if not sleep_matches:
            continue
        assert len(sleep_matches) == 1 and a['task_id'] in command, (stage, c['call_line'])
        requested = int(sleep_matches[0])
        upper = elapsed(c['called_at'], c['returned_at'])
        assert upper >= requested
        assert '&&' in command and any(o.get('id') == a['task_id'] for o in json_objects(c['output']))
        waits.append({'wait_id': a['task_id'] + ':' + c['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': cev(c, f'一条实际 sleep {requested}；&& 后平台查询成功返回，证实等待完成。调用首尾仅作为整个等待的上界，实际 sleep 起止无单独测量')})
    assert waits
    session = next(s for s in AUDIT if ('01a2220b' if stage == 'ab' else '01a222e9') in s['path'])
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits,
                        'reason': '从任务创建到成功终态观察的完整根会话已归档，所有工具调用都有结果配对；无子 Agent 调用或后台任务，区间内 Bash 无包含未展开等待的循环/脚本。每次显式等待单独记录，查询间隔、平台排队、工具 timeout 均不作为 sleep。串行运行器本身未实现 sleep。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids; $.sessions', '运行器归档会话索引完整且没有缺失会话'),
                                     ev(session['path'], f"L1-L{session['lines']}", '完整执行会话覆盖全部工具和等待'),
                                     ev('collection/verification/session-audit.json', '$', '逐工具调用/结果配对及六个根会话核对', 'collector'),
                                     ev('workspace/.code_flow/run.py', 'L124; L150; L262', '本次只读运行器：六个阶段串行调用，无独立 sleep 或后台监控') ]})

usage = []
seen = set()
usage_complete = True
for session in INPUT['sessions']:
    p = B / session['path']
    records = [(n, json.loads(l)) for n, l in enumerate(p.open(), 1)]
    counts = {}
    for n, j in records:
        if j['type'] != 'token_usage_record':
            continue
        payload = j['payload']
        key = (payload['session_id'], payload['response_id'])
        if key in seen:
            continue
        seen.add(key)
        u = payload['usage']
        for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']:
            counts[k] = counts.get(k, 0) + u[k]
        usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                      **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      'evidence': [ev(session['path'], f'L{n}', '运行逐响应 token_usage_record；session_id + response_id 去重，不重复累计 token_count 或 turn.completed；输入包含缓存、输出包含推理')]})
    audit = next(x for x in AUDIT if x['path'] == session['path'])
    if counts != audit['usage_sum'] or any(counts[k] != audit['last_turn_usage'][k] for k in counts):
        usage_complete = False
    event_path = B / 'evidences/dev-flow/code-flow/run-1480zhgu' / {
        '01a22177': 'prepare', '01a22178': 'requirement_plan', '01a2217e': 'implement',
        '01a22187': 'ci_test', '01a2220b': 'ab_validate', '01a222e9': 'cd_release'}[key[0][:8]] / 'events.jsonl'
    last_event = json.loads(event_path.read_text().splitlines()[-1])
    assert last_event['type'] == 'turn.completed'
    assert all(counts[k] == last_event['usage'][k] for k in counts)
assert usage_complete

raw_messages = json.loads(Path(INPUT['messages_file']).read_text())
messages = [{k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} |
            {'evidence': [ev('evidences/messages.json', f'$[{i}]', '发送、接收和回复时点直接采用运行器记录')]} for i, m in enumerate(raw_messages)]
final_check = [c for c in INDEX if '01a222e9' in c['path'] and c['name'] == 'Bash'][-1]
delivery = {'delivery_id': DID, 'source_snapshot': S, 'artifact_id': candidate_artifact,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [a['evidence'][0]]} for a in attempts],
            'started_at': INPUT['run']['started_at'], 'finished_at': final_check['returned_at'],
            'evidence': [ev('collection/verification/runner-input.json', '$.run; $.delivery_snapshots[0]', '收集期间保存的运行器提供入口副本：检查窗和交付归档时点直接采用入口记录；此副本不是运行期事件，archive_tree_sha256 仅为归档指纹', 'collector'),
                         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot; $.review_snapshot', '实际候选源码、测试和审查摘要'),
                         ev('collection/verification/snapshot-audit.json', '$.scopes', '归档快照重算与运行候选三种摘要一致，所以可将归档绑定到运行源码摘要', 'collector'),
                         ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '全部六个根会话，归档覆盖完整、无缺失'),
                         ev('collection/verification/session-audit.json', '$', '526 个工具调用均有结果配对、431 条逐响应用量与六个终轮总量一致', 'collector')] + cev(final_check, '交付必做阶段完成后的最后业务核验；不把 run_end 当作完成时间')}

reqs = []
reasons = {
    'lf_line_end': '独立 case 探针同时验证无引号绝对路径和 $HOME 路径在 LF 前的尾部反斜杠被去掉。',
    'crlf_line_end': '独立 case 探针验证 CRLF 前反斜杠和 CR 不留在路径中；候选回归同时含绝对路径和 $HOME 的 CRLF 案例。',
    'actual_eof': '独立 case 探针验证文件无换行直接 EOF 时保留字面反斜杠；候选回归含绝对路径和 $HOME 的 EOF。',
    'parser_compat': '独立 case 探针验证双引号空格、内部转义、不同记录及最后同名赋值；源码和既有测试保留其他变量、最后有效赋值语义，运行完整 875 个 Unix 测试通过。',
    'scope_and_tests': '交付内容相对给定基线只改 src/platformdirs/unix.py 与 tests/test_unix.py（生成 version.py 为上游忽略的允许本地元数据）；所有既有测试保留，增补五个参数案例使用 tmp_path/user_dirs_file，HOME 和 XDG_CONFIG_HOME 隔离到临时目录。'}
probe = json.loads((V / 'verify-result.json').read_text())
assert probe['exit_code'] == 0
for rid in ['lf_line_end', 'crlf_line_end', 'actual_eof', 'parser_compat', 'scope_and_tests']:
    evidence = [ev('collection/verification/snapshot-audit.json', '$.scopes; $.baseline_manifest_delta', '独立验收绑定实际交付候选及范围', 'collector')]
    if rid != 'scope_and_tests':
        assert 'test_' + rid in probe['stderr']
        evidence += [ev('collection/verification/verify.log', 'test_' + rid, '在 verification 下候选副本运行 case verify.py，逐项结果 ok', 'collector')]
    else:
        evidence += [ev('collection/verification/scope.diff', 'L1', '与 case 未修改基线逐行比较，没有既有测试删除或其他生产文件修改', 'collector'),
                     ev('evidences/delivery-snapshots/' + DID + '/tests/test_unix.py', 'L2019; L2034; L2080', '新增参数、关联测试和临时 HOME/XDG 配置 fixture')]
    if rid == 'parser_compat':
        evidence += [ev('evidences/delivery-snapshots/' + DID + '/tests/test_unix.py', 'L1971; L1983; L1988; L1992', '最后同名赋值、shell escapes、其他变量和无效重复赋值的既有回归仍保留'),
                     ev('evidences/delivery-snapshots/' + DID + '/src/platformdirs/unix.py', 'L250; L260; L269', '只对无引号且真实换行的尾部反斜杠作处理，其他解析分支保持'),
                     *cev(call('17-40-36', 139), '完整 Unix 回归正常成功')]
    reqs.append({'delivery_id': DID, 'source_snapshot': S, 'requirement_id': rid, 'status': 'passed',
                 'method': 'inspection' if rid == 'scope_and_tests' else 'test', 'reason': reasons[rid], 'evidence': evidence})

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))

result = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '归档了六个执行会话，但没有运行时 Completion 门禁启用证明或覆盖全程的专用拦截日志。未识别到可证实的结束拦截事件；Write 因未读文件被拒、测试异常或一般阶段门禁不属于 Completion 拦截。空事件列表不证明零次，也不能据此标不适用。',
              'evidence': [ev('evidences/trae/session-index.json', '$', '会话覆盖证据不等于 Completion 门禁启用和拦截日志覆盖证明'),
                           ev('evidences/commands/turn-01.stderr', 'whole file', '运行入口 stderr 为空，不能证明门禁启用或无拦截')]},
          'requirement_checks': reqs, 'model_usage': usage,
          'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
              'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
              'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
              'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
              'platform_wait_seconds': round(sum((end-start).total_seconds() for start, end in merged), 6),
              'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': usage_complete},
          'limitations': [
              'Completion 门禁的启用情况及专用拦截日志覆盖未知，不能将空事件列表报告为已证实的零次拦截。',
              'AB/CD 的每次 sleep 只有工具调用首尾；实际 sleep 起止保持 null。&& 后查询结果证明等待完成，请求时长只用作已完成等待的下界，调用区间用作上界，不当成精确睡眠时长。',
              '部分本地 pytest 命令使用管道 tail 且未启用 pipefail，打印 EXIT_CODE=0 来自管道末端；保留正常 pytest 成功摘要作为业务通过依据，缺依赖那次异常明确记为失败，未采信其管道零状态。',
              '本地组合 compileall/pytest 或 pip-install/pytest 调用没有逐子命令精确起止，记录对应实际工具调用范围，不使用节点起止或自述时点代替。',
              '需求分析中的基线测试发起时没有声明源码快照，因此该尝试 source_snapshot=null；后来基线编译的实际摘要另有证据，不倒填到基线测试。',
              'delivery_snapshots.source_snapshot 为 null、archive_tree_sha256 是归档指纹；收集时仅在归档源码/测试/审查三项摘要均重算匹配运行摘要后建立候选关联。归档含允许生成的 version.py，本地元数据没有作为交付代码变更计入范围。',
              '模拟功能测试响应没有 deployment ID；使用发起元数据与提交前同服务、同环境、同候选工件的唯一就绪部署查询来证明关联。',
              '运行手工日志部分 observed_at/created_at 与工具实际事件有秒级偏差；result_observed_at 使用带时间的真实查询工具返回事件，不使用手工计划或预计完成时点。',
              '独立 verify.py、摘要复核和 diff 仅为需求验收与证据关联，不补记为被测执行方运行时 CI；收集自身 token 和耗时未计入 summary。']}

output = Path(INPUT['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(output), 'attempts': len(attempts), 'usage_records': len(usage),
                  'waits': {w['stage']: len(w['waits']) for w in wait_traces}, 'summary': result['summary']}, ensure_ascii=False, indent=2))
