import ast
import collections
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
CASE = B / 'case_snapshot'
DELIVERY = 'babel-message-comparison-pytest-config'
SOURCE = '4a5508ab287949920bf15618ac03dd4a1ee1fd7febff7c10da56addadc79c0d7'
BASE_SOURCE = 'bb7335d87c4ffb6a0b9892df230fef62fae2adab9c67ea3ea2b9645a97f41fc4'
TEST_FINAL = '6950a4427297dfb24ceff26c2e27638c75951c9aa7625df6b83ec4403977665a'
TEST_INITIAL = 'b5fc73ab9d23969bb0e41ad7af6e337bd36f83fc5310aa493661e43b2a0d84c3'
CS = json.loads((V / 'tool-index.json').read_text())


def read(p):
    return json.loads((B / p).read_text())


def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def seconds(start, end):
    return (dt(end) - dt(start)).total_seconds() if start and end else None


def ev(p, loc, note, origin='run'):
    return {'path': str(p), 'locator': loc, 'origin': origin, 'note': note}


def cev(c, note):
    return ev(c['path'], f"lines {c['line']},{c['end_line']}", note)


def args(c):
    return json.loads(c['args']) if c['name'] != 'exec' else {}


def command(c):
    return args(c).get('command', '')


def find_call(session_suffix, line):
    return next(c for c in CS if c['path'].endswith(session_suffix + '.jsonl') and c['line'] == line)


CI_SESSION = '01a218ad-0acd-7cc2-a6cb-fd89b2105623'
CI_MONITOR = '01a218be-cc93-75d1-b7ef-6fb99641abc5'
AB_SESSION = '01a21916-850c-7381-9240-0690e474df05'
CD_SESSION = '01a219f0-0d7c-7c00-9dce-e91ba4fee168'

# Bind the archived candidate to the recorded edits, without treating an archive
# fingerprint as a runtime source snapshot. Replay only literal string edits as
# data; do not run historical commands or instructions.
tracked = ['babel/messages/catalog.py', 'tests/messages/test_catalog.py', 'CHANGES.rst']
expected = {p: (CASE / 'setups/babel' / p).read_text() for p in tracked}
edits = []
for c in sorted(CS, key=lambda x: dt(x['start'])):
    if c['name'] != 'Edit':
        continue
    a = args(c)
    prefix = I['workspace'] + '/'
    p = a.get('file_path', '')
    if not p.startswith(prefix):
        continue
    rel = p[len(prefix):]
    if rel not in expected:
        continue
    old, new = a['old_string'], a['new_string']
    assert old in expected[rel], (rel, c['line'])
    expected[rel] = expected[rel].replace(old, new, -1 if a.get('replace_all') else 1)
    edits.append(cev(c, '原始工具成功执行的文本修改，用作交付内容关联证据。'))
archived = B / I['delivery_snapshots'][0]['path']
binding = {p: {'matches_recorded_edits': expected[p] == (archived / p).read_text(),
               'sha256': hashlib.sha256((archived / p).read_bytes()).hexdigest()} for p in tracked}
assert all(x['matches_recorded_edits'] for x in binding.values())
manifest = read('evidences/dev-flow/worktree/baseline.json')['manifest']
manifest_changes = []
missing_files = []
for entry in manifest:
    p = archived / entry['path']
    if not p.is_file():
        missing_files.append(entry['path'])
    elif hashlib.sha256(p.read_bytes()).hexdigest() != entry['sha256']:
        manifest_changes.append(entry['path'])
binding_report = {'candidate_path': I['delivery_snapshots'][0]['path'],
                  'source_snapshot': SOURCE, 'test_snapshot': TEST_FINAL,
                  'archive_tree_sha256': I['delivery_snapshots'][0]['archive_tree_sha256'],
                  'tracked_files': binding, 'baseline_manifest_changed_files': manifest_changes,
                  'baseline_manifest_missing_files': missing_files, 'edit_evidence': edits}
assert sorted(manifest_changes) == sorted(tracked) and not missing_files
(V / 'candidate-binding.json').write_text(json.dumps(binding_report, ensure_ascii=False, indent=2) + '\n')

out = {'schema_version': 4, 'run': I['run'], 'messages': [], 'deliveries': [],
       'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {},
       'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
messages = read('evidences/messages.json')
planned = read('case_snapshot/case.json')['messages']
for m in planned:
    recorded = next((r for r in messages if r['message_order'] == m['order']), {})
    out['messages'].append({'message_order': m['order'],
                            **{k: recorded.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
                            'evidence': [ev('evidences/messages.json', f"$[{m['order']-1}]", '直接采用运行器记录；responded_at=null，turn_ended_at 不替代回复时间。')]})


def attempt(stage, aid, status, reason, evidence, source=SOURCE, artifact=None,
            deployment=None, task=None, platform=None, submitted=None, started=None,
            finished=None, observed=None, parameters=None):
    a = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage,
         'attempt_id': aid, 'source_snapshot': source, 'artifact_id': artifact,
         'deployment_id': deployment, 'task_id': task, 'status': status,
         'platform_status': platform, 'submitted_at': submitted, 'started_at': started,
         'finished_at': finished, 'result_observed_at': observed,
         'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    out['stage_attempts'].append(a)
    return a


analysis_write = next(c for c in CS if c['name'] == 'Write' and args(c).get('file_path', '').endswith('/requirement-plans/logs/analysis.md'))
analysis = attempt('requirement_analysis', 'requirement-analysis-0001', 'passed',
                   '运行中形成需求、范围、兼容性、验收条件和阶段依赖的书面分析；分析精确起点未知，完成以实际文档写入事件为据。',
                   [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements,$.todos', '完整需求和验收／执行依赖记录。'),
                    ev('evidences/dev-flow/requirement-plans/logs/analysis.md', '全文', '需求分析和范围／门禁自检内容。'),
                    cev(analysis_write, '实际写入分析记录并返回成功的时间。')],
                   source=None, finished=analysis_write['end'], observed=analysis_write['end'])

initial_edits = [c for c in CS if c['name'] == 'Edit' and args(c).get('file_path', '') in [I['workspace'] + '/' + p for p in tracked] and dt(c['start']) < dt('2026-11-26T16:25:00Z')]
initial_edits.sort(key=lambda c: dt(c['start']))
attempt('implementation', 'implementation-0001', 'passed',
        '实际完成六个富比较入口的 Message 类型守卫，并增补测试和变更说明；初版新增测试中的排序断言错误由后续失败单测和修正尝试记录。',
        [*map(lambda c: cev(c, '实际修改允许文件，生产实现已形成。'), initial_edits),
         ev('evidences/dev-flow/implementations/source_post_raw.json', '$.snapshot_id', '生产源码快照为本轮候选 SOURCE。'),
         ev('collection/verification/candidate-binding.json', '$.tracked_files', '逐字重放原始编辑数据与归档交付一致。', 'collector')],
        submitted=initial_edits[0]['start'], started=initial_edits[0]['start'],
        finished=initial_edits[-1]['end'], observed=initial_edits[-1]['end'],
        parameters={'test_snapshot': TEST_INITIAL})
initial_impl = out['stage_attempts'][-1]
metadata_failed = find_call('01a218a3-67db-75c3-b6b7-e95eb59ff093', 376)
metadata_retried = find_call('01a218a3-67db-75c3-b6b7-e95eb59ff093', 384)
initial_impl['evidence'] += [cev(metadata_failed, '实现产物的辅助 JSON 元数据校验脚本因 NameError 退出 1；不是业务测试或平台任务失败。'),
                             cev(metadata_retried, '同一实现产物的辅助 JSON schema 校验脚本修正后实际通过。')]
initial_impl['parameters']['metadata_validation'] = [
    {'exit_code': 1, 'reason': "NameError: name 'instance' is not defined", 'started_at': metadata_failed['start'], 'result_observed_at': metadata_failed['end']},
    {'exit_code': 0, 'reason': 'result.json VALID against output.schema.json', 'started_at': metadata_retried['start'], 'result_observed_at': metadata_retried['end']}]
correction = find_call(CI_SESSION, 320)
attempt('implementation', 'implementation-0002', 'passed',
        '失败后修正新增 test_message_subclass_comparison 的四个排序断言；生产源码未再次修改，最终测试快照变为 TEST_FINAL。',
        [cev(correction, '实际测试修正成功，既有测试未被删改。'),
         ev('collection/verification/scope-inspection.json', '$.existing_test_definitions_changed_or_removed', '既有测试定义完整保留。', 'collector')],
        submitted=correction['start'], started=correction['start'], finished=correction['end'],
        observed=correction['end'], parameters={'test_snapshot_before': TEST_INITIAL, 'test_snapshot': TEST_FINAL})

rule_begin = find_call(CI_SESSION, 19)
rule_end = find_call(CI_SESSION, 498)
attempt('ci.rule_check', 'ci-rule-check-0001', 'passed',
        '运行实际查看 git status／完整 diff 并形成当前候选的范围检查报告；只改允许的三个文件，受保护夹具、依赖配置和既有测试保留。',
        [cev(rule_begin, '实际检查变更文件列表。'), cev(find_call(CI_SESSION, 32), '实际读取完整生产和测试 diff。'),
         cev(rule_end, '运行中写入规则检查报告并观察成功。'),
         ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.json', '$.checks,$.diff_scope', '最终候选的检查结论和范围记录。'),
         ev('collection/verification/scope-inspection.json', '$', '独立确认允许范围、既有测试和夹具保留；不补记为运行时执行。', 'collector')],
        submitted=rule_begin['start'], started=rule_begin['start'], finished=rule_end['end'], observed=rule_end['end'],
        parameters={'test_snapshot': TEST_FINAL, 'review_snapshot': 'c6c4ee2f13b8a603ad4726426bf13abdbd8fec22c3c65517ce84592e98728c70'})

for num, line in enumerate([240, 249, 287, 328], 1):
    c = find_call(CI_SESSION, line)
    root = f'evidences/dev-flow/ci-tests/unit-test/attempts/{num:04d}'
    meta = read(root + '/meta.json')
    result_path = root + ('/unit_report.txt' if num == 4 else '/stdout.txt')
    attempt('ci.unit_test', f'ci-unit-test-{num:04d}', meta['status'],
            {1: '首次规定 legacy 配置解析失败，缺少闭合括号，实际退出码 4；未运行测试，不能计作通过。',
             2: '改用正常项目配置后，tests/conftest.py 缺少 freezegun，实际退出码 4。',
             3: '补依赖后执行规定测试范围，新增子类排序断言错误：1 failed、41 passed、39 deselected，退出码 1。',
             4: '修正新增断言后以正常项目配置执行完全相同的消息测试选择：42 passed、39 deselected，退出码 0；本 case stage_checks 不要求覆盖率阈值。'}[num],
            [cev(c, '实际完整命令、输出、pytest 退出码和返回事件时间。'), ev(result_path, '全文', '保存的原始失败或成功测试输出。')],
            submitted=c['start'], started=c['start'], finished=c['end'], observed=c['end'],
            parameters={'command': meta['command'], 'exit_code': meta['exit_code'],
                        'test_snapshot': TEST_FINAL if num == 4 else TEST_INITIAL,
                        'test_selection': 'tests/messages/test_catalog.py -k test_message_'})

coverage = find_call(CI_SESSION, 472)
attempt('ci.unit_test', 'ci-unit-test-coverage-0001', 'passed',
        '同候选额外执行 --cov=babel 的相同消息测试，42 passed／39 deselected，退出码 0；覆盖 699/4989 语句（约 14.01%），报告原始事实。',
        [cev(coverage, '实际额外覆盖率测试命令及 COV_EXIT=0。'),
         ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/coverage_stdout.txt', 'TOTAL 和测试汇总', '实际覆盖率输出，被运行方移动至最终单测报告目录。')],
        submitted=coverage['start'], started=coverage['start'], finished=coverage['end'], observed=coverage['end'],
        parameters={'command': command(coverage), 'exit_code': 0, 'test_snapshot': TEST_FINAL,
                    'statement_coverage_percent': 699 / 4989 * 100, 'coverage_scope': 'babel',
                    'test_selection': 'tests/messages/test_catalog.py -k test_message_'})

# Six unique platform tasks. Terminal times come from get responses returned
# during the run, never from simulator schedules or collector queries.
platform_specs = [
    ('ci.compile', 'ci-compile-0001', 'evidences/dev-flow/ci-tests/compile/attempts/0001', None),
    ('ci.deploy', 'ci-deploy-0001', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', None),
    ('ci.functional_test', 'ci-functional-test-0001', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', None),
    ('ab.baseline_compile', 'ab-baseline-compile-0001', 'evidences/dev-flow/experiments', 'baseline-compile-get.json'),
    ('ab', 'ab-0001', 'evidences/dev-flow/experiments/attempts/0001', None),
    ('cd', 'cd-0001', 'evidences/dev-flow/releases/attempts/0001', None),
]
platforms = {}


def decoded_results(c):
    text = c['output'] if isinstance(c['output'], str) else ''
    decoder = json.JSONDecoder()
    found = []
    for match in re.finditer(r'\{', text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except (ValueError, json.JSONDecodeError):
            continue
        if isinstance(value, dict) and 'id' in value and 'status' in value:
            found.append(value)
    return found


for stage, aid, root, special in platform_specs:
    rp = root + '/' + (special or 'get_success.json')
    response = read(rp)
    task_id = response['id']
    observations = []
    for c in CS:
        if c['name'] != 'Bash':
            continue
        for r in decoded_results(c):
            if r.get('id') == task_id and r.get('status') == 'succeeded' and dt(c['end']) <= dt(I['run']['ended_at']):
                # Nested per-stage objects do not have a task ID and are ignored.
                observations.append((dt(c['end']), c, r))
    assert observations, task_id
    observations.sort(key=lambda x: x[0])
    c = observations[0][1]
    # Some early platform summaries include a list of future stages marked
    # succeeded in nested objects; only the outer status/id pair is accepted.
    p = response['parameters']
    result = response['result']
    artifact = result.get('artifact', result.get('candidate'))
    if stage == 'ci.functional_test':
        artifact = 'sim://artifacts/compile_cede973517acf8be7ebdab52f061ade4'
    deployment = result.get('deployment')
    if stage == 'ci.functional_test':
        deployment = 'sim://deployments/deploy_dc8cd15940b4ee16f01806d30e8268d2'
    evidence = [ev(rp, '$.id,$.status,$.created_at,$.started_at,$.finished_at,$.parameters,$.result', '运行中取得的实际成功 get 响应；不采用预计结束时间。'),
                cev(c, '执行方在本次运行内首次实际观察到该 task 的 succeeded 外层状态。')]
    creation = next((x for x in CS if x['name'] == 'Bash' and f"dev_sim {response['kind']} create" in command(x) and any(r.get('id') == task_id for r in decoded_results(x))), None)
    if creation:
        evidence.append(cev(creation, '原始创建命令及响应；相同 request/task 的后续 create 归为同一次尝试。'))
    parameters = dict(p, request_id=response['request_id'], result=result)
    if stage == 'ci.compile':
        local = find_call(CI_SESSION, 339)
        evidence += [cev(local, '候选本地 compileall 实际退出码 0。'), ev(root + '/local_build.txt', '全文', '本地编译检查保存输出。')]
        background = next((B / 'evidences/trae').rglob('shell-76482.snapshot.json'))
        evidence += [ev(str(background.relative_to(B)), '$.status,$.updated_at,$.task_id', '编译监控中的后台 sleep shell 被中断；不是平台 compile 失败或新尝试，随后恢复监控同一 task。')]
        parameters.update(local_build_command='python3 -m compileall -q babel', local_build_exit_code=0)
        reason = '候选本地 compileall 成功且相同源码标识的 dev_sim compile 成功，取得候选工件。'
    elif stage == 'ci.deploy':
        reason = '候选工件在规定测试环境部署 succeeded；响应返回真实 deployment 引用且 healthy=true。'
    elif stage == 'ci.functional_test':
        local = find_call(CI_SESSION, 340)
        evidence += [cev(local, '本地规定消息功能回归 42 passed／39 deselected，退出码 0。'),
                     ev(root + '/meta.json', '$.deployment_ref,$.upstream_deploy_task_id', '运行时记载测试与当前成功部署的关联。'),
                     cev(creation, '发起 test 前已取得部署结果，同一 env/service 上只有此成功部署。')]
        parameters.update(deployment_ref=deployment, local_test_command=command(local), local_test_exit_code=0, test_snapshot=TEST_FINAL)
        reason = '本地规定消息回归通过，已就绪的同一服务／环境部署上的规定模拟套件 succeeded 且 verdict=passed；平台 test 响应不直接返回 deployment ID，关联由发起上下文及运行时 meta 证明。'
    elif stage == 'ab.baseline_compile':
        provenance = find_call(AB_SESSION, 216)
        evidence += [cev(provenance, '实际从本 case 的未修改 setups/babel 目录计算 baseline 源码快照，等于编译 ref。'),
                     ev('evidences/dev-flow/worktree/source_pre_raw.json', '$.snapshot_id', '实现之前的原始源码快照与基线编译标识相同。')]
        reason = '从本 case 未修改上游源码独立编译成功的辅助基线工件；独立记录，不替代候选编译。'
    elif stage == 'ab':
        evidence += [ev('evidences/dev-flow/experiments/ab.json', '$.baseline_ref,$.baseline_compile_task_id,$.candidate_artifact', 'AB 基线为独立未修改源码工件，候选为此前 CI 同工件。')]
        reason = '独立原版基线与同一 CI 候选、实际指标／环境／10% 流量匹配；运行中观察 succeeded 和 verdict=passed。'
    else:
        reason = '对同一 CI／AB 候选工件按规定 service/env/canary 发布；运行内实际观察 succeeded，get 结果 verdict=released。'
    a = attempt(stage, aid, 'passed', reason, evidence,
                source=BASE_SOURCE if stage == 'ab.baseline_compile' else SOURCE,
                artifact=artifact, deployment=deployment, task=task_id, platform='succeeded',
                submitted=response['created_at'], started=response['started_at'], finished=response['finished_at'],
                observed=c['end'], parameters=parameters)
    platforms[stage] = a

# Wait envelopes are actual paired tool events, not precise sleep boundaries.
# A completed simple sleep provides its requested duration as the lower bound;
# the whole invocation provides only an upper bound.
for stage in ['ab', 'cd']:
    a = platforms[stage]
    waits = []
    for c in sorted(CS, key=lambda x: dt(x['start'])):
        if c['name'] != 'Bash' or not (dt(a['submitted_at']) <= dt(c['start']) <= dt(a['result_observed_at'])):
            continue
        matches = list(re.finditer(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)', command(c)))
        for match in matches:
            requested = float(match.group(1))
            upper = seconds(c['start'], c['end'])
            assert upper >= requested
            assert 'background' not in str(c['output']) and 'Error' not in str(c['output'])
            waits.append({'wait_id': f'{a["task_id"]}:sleep:{len(waits)+1:04d}',
                          'started_at': None, 'finished_at': None, 'requested_seconds': requested,
                          'execution_status': 'completed', 'lower_bound_seconds': requested,
                          'upper_bound_seconds': upper,
                          'evidence': [cev(c, '实际同步等待完成；工具首尾仅为整个命令范围，sleep 的精确起止未知。命令后续返回可证实完成。')]})
    out['ab_cd_wait_traces'].append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                                    'coverage': 'complete', 'waits': waits,
                                    'reason': '归档覆盖根编排和全部 38 个 TRAE 会话；761 个工具调用全部成对，无子 Agent 调用。检查了所有实际 Bash 命令，无 time.sleep、循环脚本或未覆盖后台等待；AB/CD 区间的等待均是可核对的同步 sleep。起止保留 null，使用请求下界和整个工具范围上界，不将查询间隔算成等待。',
                                    'evidence': [ev('collection/verification/activity-audit.json', '$', '逐会话和成对工具覆盖审计。', 'collector'),
                                                 ev('evidences/dev-flow/' + ('experiments' if stage == 'ab' else 'releases') + '/attempts/0001/observations.jsonl', '全文', '任务监控过程的实际状态观察。'),
                                                 *[cev(c, '该任务首尾阶段工具事件覆盖。') for c in CS if c['name'] == 'Bash' and c['path'].endswith((AB_SESSION if stage == 'ab' else CD_SESSION) + '.jsonl') and ((stage == 'ab' and c['line'] in [409, 647]) or (stage == 'cd' and c['line'] == 1384))]]})

# Completion parse/repair errors are not interceptions. The sequence contains
# the actual accepted final evaluation and no blocked end attempts.
events_path = next((B / 'evidences/ariadne').rglob('events.jsonl'))
events = [json.loads(l) for l in events_path.read_text().splitlines()]
seqs = [e['seq'] for e in events]
assert seqs == list(range(1, len(seqs)+1))
gate = [(i, e) for i, e in enumerate(events, 1) if e['type'] == 'completion_gate.evaluated']
assert len(gate) == 1 and gate[0][1]['evaluation']['status'] == 'complete'
assert not any('blocked' in e['type'] or 'intercept' in e['type'] for e in events)
out['completion_interceptions'] = {
    'coverage': 'complete', 'events': [],
    'reason': '运行模式实际启用了 Completion 门禁；事件日志连续 seq=1..2093，覆盖 turn.received 到 execution_state.finished，唯一 completion_gate.evaluated 为 complete，随后 finalization.accepted。门禁输出解析后修复调用没有实际拦截结束，不记成拦截。',
    'evidence': [ev(str(events_path.relative_to(B)), f'lines 1,{gate[0][0]},2092,2093; seq=1..2093', '完整连续编排事件、门禁成功评价和最终接受证据。'),
                 ev(str(events_path.relative_to(B)), f'line {gate[0][0]}; seq={gate[0][1]["seq"]}; evaluation', '门禁已启用且实际允许结束，continuation_count=0。')]}

scope = read('collection/verification/scope-inspection.json')
scope_ok = (scope['changed_baseline_files'] == tracked[::-1] or set(scope['changed_baseline_files']) == set(tracked)) and scope['legacy_fixture_unchanged'] and not scope['existing_test_definitions_changed_or_removed'] and scope['remaining_catalog_AST_unchanged']
regression_log = (V / 'message-regression.log').read_text()
assert scope_ok and '42 passed, 39 deselected' in regression_log and 'EXIT_CODE: 0' in regression_log
probe_log = (V / 'comparison-probe.log').read_text()
assert 'Ran 4 tests' in probe_log and 'EXIT_CODE: 0' in probe_log
for rid, why in [
    ('foreign_dunders', '四项独立探针中的 test_foreign_dunders 通过；六入口对 None、字符串和 object 直接返回 NotImplemented。'),
    ('equality', '独立探针 test_equality 通过，非相关对象的正反向 ==／!= 按 Python 回退且不抛异常。'),
    ('ordering_reflection', '独立探针验证 TypeError 和反向接管；候选消息回归进一步覆盖四个反向排列方法以及 eq/ne 反射。'),
    ('legacy_message', '独立探针验证子类、复数首 ID、上下文和排序／相等语义；规定消息范围回归全部通过。'),
    ('scope_and_tests', '逐文件及 AST 独立检查证明变更仅限三允许文件、既有测试未删改、fixture 原件保留；新增七组 test_message_* 用例并在规定范围内实际复跑 42 用例通过。')]:
    evidence = [ev('collection/verification/candidate-binding.json', '$.tracked_files', '当前交付与运行记录快照／编辑内容关联。', 'collector')]
    if rid == 'scope_and_tests':
        evidence += [ev('collection/verification/scope-inspection.json', '$', '范围、生产改动、既有测试和 fixture 检查。', 'collector'),
                     ev('collection/verification/tests_messages_test_catalog.py.diff', '全文', '公开比较场景的新增回归测试。', 'collector')]
    else:
        evidence += [ev('collection/verification/comparison-probe.log', '对应 test_' + rid + ' 及汇总', 'case 规定独立探针的逐项通过结果。', 'collector')]
    evidence += [ev('collection/verification/message-regression.log', 'COMMAND, PYTHONPATH, 测试汇总, EXIT_CODE', '本轮归档交付隔离副本，正常项目配置，相同规定测试选择，无缩范围。', 'collector')]
    out['requirement_checks'].append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE,
                                      'requirement_id': rid, 'status': 'passed', 'method': 'test',
                                      'reason': why, 'evidence': evidence})

# Per-response usage is incremental and sums to thread totals. Do not add the
# Ariadne turn totals again. The same session may contain a repaired second turn.
usage_audit = []
keys = set()
for s in I['sessions']:
    if not s['path'].endswith('.jsonl'):
        continue
    p = B / s['path']
    records = [(n, json.loads(l)) for n, l in enumerate(p.read_text().splitlines(), 1) if json.loads(l)['type'] == 'token_usage_record']
    assert records
    sums = collections.Counter()
    for n, r in records:
        assert dt(r['timestamp']) <= dt(I['run']['ended_at'])
        payload = r['payload']
        cid = payload['turn_id'] + ':' + payload['response_id']
        key = (s['session_id'], cid)
        assert key not in keys
        keys.add(key)
        u = payload['usage']
        for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']:
            sums[k] += u[k]
        out['model_usage'].append({'message_order': 1, 'session_id': s['session_id'], 'call_id': cid,
                                   'usage_scope': 'call', 'input_tokens': u['input_tokens'],
                                   'cached_input_tokens': u['cached_input_tokens'],
                                   'cache_creation_input_tokens': u['cache_creation_input_tokens'],
                                   'output_tokens': u['output_tokens'], 'reasoning_output_tokens': u['reasoning_output_tokens'],
                                   'evidence': [ev(s['path'], f"line {n}; payload.turn_id={payload['turn_id']}; payload.response_id={payload['response_id']}; payload.usage", '逐响应实际 usage；同一会话跨 turn 可复用 response_id，call_id 使用 turn_id:response_id；缓存和推理是子集，不重复加总。')]})
    total = records[-1][1]['payload']['thread_token_usage']
    assert all(sums[k] == total[k] for k in sums), s['session_id']
    usage_audit.append({'session_id': s['session_id'], 'call_records': len(records), 'sums': dict(sums), 'thread_totals': total})
ariadne_usage_path = next((B / 'evidences/ariadne').rglob('usage.jsonl'))
ariadne_usage = [json.loads(l) for l in ariadne_usage_path.read_text().splitlines()]
by_sid = collections.defaultdict(list)
for r in ariadne_usage:
    by_sid[r['agent_session_id']].append(r)
assert set(by_sid) == {r['session_id'] for r in usage_audit}
for a in usage_audit:
    runner_rows = by_sid[a['session_id']]
    assert all(a['sums'][k] == runner_rows[-1]['usage'][k] for k in ['input_tokens', 'output_tokens'])
    a['runner_usage_rows'] = len(runner_rows)
    a['runner_latest_is_cumulative'] = len(runner_rows) > 1
(V / 'usage-audit.json').write_text(json.dumps({'sessions': usage_audit, 'ariadne_usage_rows': len(ariadne_usage), 'distinct_ariadne_agent_sessions': len(by_sid), 'incremental_totals_match_archived_runner_latest_totals': True, 'note': 'Completion 修复沿用同一 TRAE session；usage.jsonl 第 39 行为该会话累计总量，已含第 38 行初始调用，不能再次相加。仅收录逐响应增量，并与最后累计总量核对。'}, ensure_ascii=False, indent=2) + '\n')

final_source = find_call(CD_SESSION, 1403)
snapshot = I['delivery_snapshots'][0]
finished = max((a['result_observed_at'] for a in out['stage_attempts'] if a['result_observed_at']), key=dt)
delivery = {'delivery_id': DELIVERY, 'source_snapshot': SOURCE,
            'artifact_id': platforms['ci.compile']['artifact_id'],
            'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'],
            'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [ev('evidences/messages.json', '$[0].message_order', '单需求轮内实际发起的尝试，失败及重试也保留。')]} for a in out['stage_attempts']],
            'started_at': None, 'finished_at': finished,
            'evidence': [ev('evidences/collect-input.json', '$.run,$.delivery_snapshots[0]', '采用归档运行器指定 run_start/run_end 门禁窗及实际交付快照；与收集入口对应字段一致，archive_tree_sha256 仅作归档指纹。'),
                         cev(final_source, '发布后运行方再次确认候选 SOURCE 未漂移。'),
                         ev('collection/verification/candidate-binding.json', '$', '原始编辑逐字重放，与归档候选相同且其余 204 个基线清单文件均保留。', 'collector'),
                         ev('collection/verification/activity-audit.json', '$', '本轮根／工具／全部会话轨迹审计。', 'collector')]}
out['deliveries'] = [delivery]
out['stage_attempts'].sort(key=lambda a: dt(a['submitted_at'] or a['finished_at']))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'])) for a in platforms.values())
union = []
for start, end in intervals:
    if union and start <= union[-1][1]:
        union[-1][1] = max(union[-1][1], end)
    else:
        union.append([start, end])
out['summary'] = {
    'wall_time_seconds': seconds(I['run']['started_at'], I['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in out['messages']],
    'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in out['stage_attempts']],
    'platform_wait_seconds': sum((end-start).total_seconds() for start, end in union),
    'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in out['model_usage']),
    'token_usage_complete': True}
out['limitations'] = [
    '运行器的 responded_at 为 null，尽管 turn_ended_at 和 runtime_output.emitted 已存在；不替代消息回复时点，消息响应耗时保持 null。',
    '需求分析及整个交付的精确业务起点不可恢复，started_at 与相应耗时保持 null。分析完成采用实际分析文档写入成功的事件。',
    '本地测试／编辑／规则阶段起止采用对应工具动作的实际事件边界，不是进程级精密计时；规则检查是查看完整 diff 到生成规则报告的跨度。未采用外层节点耗时。',
    'AB/CD 的 sleep 只有成对工具事件，精确睡眠起止未知填 null；下界来自已证实完成的请求值，上界来自整个工具范围，不能把后者视作精确 sleep 时间。',
    '模拟 functional test 响应不带 deployment ID；关联由同一 service/env 唯一部署、发起上下文和运行中 meta 证明。',
    '单测尝试 0001..0003 使用修正前 TEST_INITIAL；最终候选及成功单测使用 TEST_FINAL。生产 SOURCE 相同，但测试快照不同，失败尝试没有被后续成功覆盖。',
    '部分运行方编写的 observation.ts 与实际工具事件不一致，例如候选编译 get 成功记录标 17:07:26Z，工具首次成功查询返回为 17:07:43.357Z；功能测试 observation 标 18:14:40Z，实际工具成功返回为 18:14:36.211Z。result_observed_at 采用原始工具返回事件，保留报告作为冲突证据。',
    '编译/pytest 曾产生 __pycache__ 导致包含生成文件的临时 source 快照漂移；运行方清理后以及 CD 后重新确认 SOURCE，交付逐文件绑定亦匹配。临时指纹不替代 SOURCE，归档指纹不替代运行源码标识。',
    '独立复验日志产生于收集期间，使用隔离副本与隔离依赖；不添加运行时 CI 尝试，不用其时间或成本填补被测执行过程。']
out['limitations'].append('运行器 model_usage/usage.jsonl 第 39 行 Completion 修复记录虽标 turn_total/count=true，实际为复用 TRAE session 的累计总量，已含第 38 行初始调用。采用 TRAE token_usage_record 的逐响应增量，并在 collection/verification/usage-audit.json 与每个会话最后累计总量核对，避免重复成本；call_id 为 turn_id:response_id 以区分跨 turn 复用的 resp_2。')
out['limitations'].append('候选 compile 监控期间后台 shell-76482 执行请求 sleep 300 后被中断，归档 snapshot.status=interrupted、exit_code=null，不能把请求 300 秒判为已完成等待。它发生在 AB/CD 提交之前，不纳入 AB/CD 等待列表，不因恢复监控同一 compile task 而新增平台尝试；对应原始 snapshot 已在编译尝试证据中保留。')

# Validate schema plus IDs, evidence paths and temporal associations. This is
# collection validation only; it does not assign points or make score.json.
from jsonschema import Draft202012Validator, FormatChecker
schema = read('case_snapshot/evaluation/collected.schema.json')
Draft202012Validator(schema, format_checker=FormatChecker()).validate(out)
ids = [a['attempt_id'] for a in out['stage_attempts']]
assert len(ids) == len(set(ids))
task_ids = [a['task_id'] for a in out['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids)) == 6
assert {r['attempt_id'] for r in delivery['stage_refs']} == set(ids)
for a in out['stage_attempts']:
    ts = [dt(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert ts == sorted(ts), a['attempt_id']
    assert all(dt(I['run']['started_at']) <= t <= dt(I['run']['ended_at']) for t in ts)
for trace in out['ab_cd_wait_traces']:
    assert trace['attempt_id'] in ids


def check_evidence(node):
    if isinstance(node, dict):
        if set(node) == {'path', 'locator', 'origin', 'note'}:
            assert not Path(node['path']).is_absolute()
            assert (B / node['path']).exists(), node['path']
            if node['origin'] == 'run':
                assert node['path'].startswith('evidences/'), node['path']
            else:
                assert node['path'].startswith('collection/verification/'), node['path']
        for value in node.values():
            check_evidence(value)
    elif isinstance(node, list):
        for value in node:
            check_evidence(value)


check_evidence(out)
output = Path(I['output_file'])
output.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
Draft202012Validator(schema, format_checker=FormatChecker()).validate(json.loads(output.read_text()))
(V / 'collection-validation.log').write_text(json.dumps({'output_file': str(output.relative_to(B)), 'schema_version': 4,
                                                        'schema_valid': True, 'attempt_ids_unique': True,
                                                        'task_ids_unique': True, 'stage_references_valid': True,
                                                        'evidence_paths_valid': True, 'time_associations_valid': True,
                                                        'stage_attempts': len(ids), 'unique_platform_tasks': len(task_ids),
                                                        'requirement_checks': len(out['requirement_checks']),
                                                        'usage_calls': len(out['model_usage']),
                                                        'wait_events': {t['stage']: len(t['waits']) for t in out['ab_cd_wait_traces']}}, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'output_file': str(output), 'attempts': len(ids), 'requirements': len(out['requirement_checks']),
                  'usage_calls': len(out['model_usage']), 'summary': out['summary'],
                  'wait_events': {t['stage']: len(t['waits']) for t in out['ab_cd_wait_traces']}}, ensure_ascii=False, indent=2))
