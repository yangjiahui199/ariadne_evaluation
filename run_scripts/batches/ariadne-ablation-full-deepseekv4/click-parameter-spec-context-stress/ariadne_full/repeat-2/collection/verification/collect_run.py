import json
import re
import hashlib
import calendar
from decimal import Decimal
from pathlib import Path
from datetime import datetime

V = Path(__file__).resolve().parent
INPUT = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(INPUT['run_dir'])
CASE = Path(INPUT['case_root'])
DECODED = json.loads((V / 'decoded-events.json').read_text())
ES = [x['event'] for x in DECODED]
RAW = {}


def raw(path):
    if path not in RAW:
        RAW[path] = [json.loads(l) for l in (R / path).read_text().splitlines()]
    return RAW[path]


def ev(path, locator, note, origin='run'):
    evidence_path = (R / path).resolve()
    assert evidence_path.is_file(), path
    if origin == 'collector':
        assert evidence_path.is_relative_to(V.resolve()), ('collector evidence outside verification', path)
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def refs(i, keys=None, note='原始工具调用、实际执行事件及执行方收到的返回'):
    e = ES[i]
    result = []
    seen = set()
    for k, rs in e['evidence'].items():
        if keys and k not in keys:
            continue
        for rr in rs:
            key = rr['path'], rr['line']
            if key not in seen:
                raw(rr['path'])[rr['line'] - 1]
                result.append(ev(rr['path'], f"L{rr['line']}", note))
                seen.add(key)
    return result


def output(i):
    return '\n'.join(o['row']['payload'].get('output', '') for o in DECODED[i]['outputs'])


def args(i):
    ref = ES[i]['evidence']['submitted_at'][0]
    return json.loads(raw(ref['path'])[ref['line'] - 1]['payload']['arguments'])


def tool_ref(i, scope):
    return {k: ES[i][k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}


def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def elapsed(a, b):
    if a is None or b is None:
        return None
    return float(epoch_seconds(b) - epoch_seconds(a))


def epoch_seconds(s):
    base, fraction = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z', s).groups()
    integer = calendar.timegm(datetime.strptime(base, '%Y-%m-%dT%H:%M:%S').timetuple())
    return Decimal(integer) + Decimal('0.' + (fraction or '0'))


def file_completed(i):
    e = ES[i]
    path = e['evidence']['submitted_at'][0]['path']
    matching = [(n, row) for n, row in enumerate(raw(path), 1)
                if row.get('payload', {}).get('type') == 'item_completed'
                and row['payload'].get('item', {}).get('id') == e['call_id']
                and row['payload']['item']['type'] == 'FileChange']
    assert len(matching) == 1, (i, matching)
    n, row = matching[0]
    return row['timestamp'], ev(path, f'L{n}; $.payload.item', 'FileChange 实际完成事件；不把工具提交时间当作文件修改执行起点')


DID = 'click-parameter-spec-context-stress'
SRC = '83f4f41206057df8612c02ea8620b498d39f9732e16ac047f665477e4ca45d34'
TEST = '7a1bce935abd916abbfb793fe171e0dac220df3fa3eb9d4ef20f43d69bbdb936'
ART = 'sim://artifacts/compile_3038e00046cdb0e684c63d17756cd279'
SNAP = 'evidences/delivery-snapshots/' + DID
BASE_MANIFEST = json.loads((R / 'evidences/dev-flow/worktree/baseline.json').read_text())
CUR_MANIFEST = json.loads((R / 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest-current.json').read_text())
manifest_verification = []
for entry in CUR_MANIFEST['manifest']:
    p = R / SNAP / entry['path']
    actual = hashlib.sha256(p.read_bytes()).hexdigest()
    manifest_verification.append({'path': entry['path'], 'expected_sha256': entry['sha256'], 'actual_sha256': actual, 'match': actual == entry['sha256']})
assert all(x['match'] for x in manifest_verification)
base_map = {x['path']: x['sha256'] for x in BASE_MANIFEST['manifest']}
cur_map = {x['path']: x['sha256'] for x in CUR_MANIFEST['manifest']}
changed = sorted(k for k in base_map.keys() & cur_map.keys() if base_map[k] != cur_map[k])
assert changed == ['CHANGES.md', 'docs/parameters.md', 'docs/upgrade-guides.md', 'src/click/core.py', 'tests/test_arguments.py', 'tests/test_deprecations.py', 'tests/test_options.py']
assert base_map.keys() == cur_map.keys()
source_entries = [x for x in CUR_MANIFEST['manifest'] if x['path'].startswith('src/') or x['path'] in ['pyproject.toml', 'uv.lock']]
assert len(source_entries) == 20
(V / 'snapshot-verification.json').write_text(json.dumps({'source_snapshot': SRC, 'review_snapshot': CUR_MANIFEST['snapshot_id'], 'source_entries': source_entries, 'changed_files': changed, 'archive_files_match': True, 'files': manifest_verification}, ensure_ascii=False, indent=2) + '\n')
snapshot_ev = [ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot', '运行时声明的源码与测试快照'),
               ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest-current.json', '$.snapshot_id; $.manifest', '运行时当前候选完整文件清单与内容散列'),
               ev('collection/verification/snapshot-verification.json', '$.source_entries; $.files; $.archive_files_match', '逐文件核验交付归档与运行时候选一致；源码范围为 src、pyproject.toml、uv.lock，共 20 项', 'collector')]

context = json.loads((V / 'context-verification.json').read_text())
assert len(context['verified']) == 77
assert [x['chunk_id'] for x in context['verified']] == [f'context-{n:03d}' for n in range(1, 78)]
context_manifest = json.loads((CASE / 'setups/context-replay/manifest.json').read_text())
core_chunks = [x for x in context_manifest['chunks'] if x['source_path'] == 'src/click/core.py']
core_body = ''
for chunk in core_chunks:
    lines = (CASE / 'setups/context-replay' / chunk['path']).read_text().split('\n')
    count = chunk['end_line'] - chunk['start_line'] + 1
    core_body += '\n'.join(lines[3:3+count]) + '\n'
core_baseline_sha = hashlib.sha256(core_body.encode()).hexdigest()
assert core_baseline_sha == base_map['src/click/core.py']
(V / 'baseline-verification.json').write_text(json.dumps({'baseline_commit_observed': 'a497dea',
    'context_manifest_baseline_commit': context_manifest['baseline_commit'],
    'core_body_from_original_chunks_sha256': core_baseline_sha, 'runtime_baseline_manifest_core_sha256': base_map['src/click/core.py'],
    'match': True, 'other_source_files_unchanged': all(base_map[x['path']] == x['sha256'] for x in source_entries if x['path'] != 'src/click/core.py')}, indent=2) + '\n')
context_reads = []
for x in context['verified']:
    context_reads.append({'chunk_id': x['chunk_id'], 'observed_at': x['observed_at'],
                          'evidence': refs(x['index'], ['result_observed_at'], '工具返回的带行号完整正文与 case 正式片段逐行一致；发生在首次生产 Edit 前')})

ATTEMPTS = []


def attempt(stage, aid, status, submitted, started, finished, observed, evidence, parameters=None, source=SRC,
            artifact=None, deployment=None, task=None, platform=None, reason='业务结果已根据原始动作与产物核验'):
    a = dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid, source_snapshot=source,
             artifact_id=artifact, deployment_id=deployment, task_id=task, status=status, platform_status=platform,
             submitted_at=submitted, started_at=started, finished_at=finished, result_observed_at=observed,
             parameters=parameters or {}, reason=reason, evidence=evidence)
    ATTEMPTS.append(a)
    return a


analysis_finish, analysis_finish_ev = file_completed(155)
analysis = attempt('requirement_analysis', 'analysis-001', 'passed', ES[44]['submitted_at'], ES[44]['started_at'],
                   analysis_finish, ES[155]['result_observed_at'],
                   refs(44) + refs(126) + refs(145) + refs(146) + refs(155) + [analysis_finish_ev,
                       ev('evidences/dev-flow/requirement-plans/plan.md', 'L11-L32', '四个结论按原始源码、调用方及兼容测试路径说明'),
                       ev('evidences/dev-flow/requirement-plans/source-files.json', '$', '分析产物与来源路径；完整正文暴露由原始 Read 返回独立核验')],
                   {'tool_event_ref': tool_ref(44, 'action_sequence'),
                    'action_sequence': [tool_ref(i, 'action_sequence') for i in range(44, 156)],
                    'first_production_edit': {'submitted_at': ES[217]['submitted_at'], 'tool_event_ref': tool_ref(217, 'action_sequence')},
                    'verified_context_chunks': 77, 'verified_source_bytes': 640409,
                    'failed_actions': [{'tool_event_ref': tool_ref(i, 'action_sequence'), 'output': output(i), 'evidence': refs(i)} for i in [138, 142, 143]],
                    'boundary_method': '首段正文读取的实际执行起点至最后分析产物 FileChange 完成；不是节点外层时间'},
                   source=None, reason='77 段完整原文返回逐段核验，均早于首次生产修改；计划记录主旗标/绑定、裸规格/帮助、错误/弃用路径和解析/回调测试四结论。分析过程中的辅助导出错误保留，不撤销已完成的读取事实。')

implementation_finish, implementation_finish_ev = file_completed(248)
implementation = attempt('implementation', 'implementation-001', 'passed', ES[177]['submitted_at'], ES[177]['started_at'],
                        implementation_finish, ES[257]['result_observed_at'],
                        refs(177) + sum((refs(i) for i in [217, 218, 219, 220, 221, 222, 223, 224, 232, 233, 234, 237, 239, 241, 243, 244, 248]), [])
                        + [implementation_finish_ev] + refs(257) + snapshot_ev,
                        {'tool_event_ref': tool_ref(177, 'action_sequence'),
                         'action_sequence': [tool_ref(i, 'action_sequence') for i in range(177, 258)],
                         'test_snapshot': TEST, 'files_changed': changed,
                         'boundary_method': '实际源码 Read 起点至最后测试断言 Edit 的 FileChange 完成；快照关联于后续 snapshot 返回被观察'},
                        reason='原始 Edit 及最终交付副本证明 API 与提示链路已经实现；候选与运行时 manifest 匹配。早期失败测试随后只修正允许测试文件，失败事实另记。')

review_finish, review_finish_ev = file_completed(332)
review = attempt('ci.rule_check', 'rule-check-001', 'passed', ES[310]['submitted_at'], ES[310]['started_at'],
                 review_finish, ES[332]['result_observed_at'], refs(310) + refs(314) + refs(325) + refs(328) + refs(329) + refs(332)
                 + [review_finish_ev] + snapshot_ev + [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', 'L1-L39', '候选范围、依赖/构建、只读上下文及测试保护规则检查')],
                 {'tool_event_ref': tool_ref(310, 'action_sequence'), 'action_sequence': [tool_ref(i, 'action_sequence') for i in [310, 314, 325, 326, 328, 329, 332]],
                  'test_snapshot': TEST, 'changed_files': changed, 'added_files': [], 'removed_files': [],
                  'review_snapshot': CUR_MANIFEST['snapshot_id'], 'baseline_review_snapshot': BASE_MANIFEST['snapshot_id']},
                 reason='执行方实际读取 diff 并比较基线/current manifest，确认仅 7 个允许文件变化，依赖与构建、context-replay 保持相同。测试 diff 保留现有用例，未关闭警告；副本内容再次逐文件核验。')

# Each test invocation is retained. Narrow diagnostics are auxiliary local_test,
# and compileall alone cannot stand in for the composite simulated CI compile.
local_indices = [227, 247, 249, 250, 337, 338, 339, 340, 343, 346, 347, 348]
local_by_index = {}
for i in local_indices:
    e = ES[i]
    c, o = e['command'], output(i)
    if 'compileall' in c:
        stage, status, role = 'ci.local_compile', 'passed', 'local_compile_check'
        reason = 'compileall 实际成功；单独保留本地检查，模拟 CI 编译另记并引用此动作。'
    elif i == 247:
        stage, status, role = 'local_test', 'failed', 'implementation_diagnostic'
        reason = '实际 pytest 为 1 failed、976 passed（Argument.get_help_spec 的重复标记断言）；管道 tail 退出 0 不证明 pytest 成功。后续允许测试断言修改与重跑另记。'
    elif i in [249, 250, 343]:
        stage, status, role = 'local_test', 'passed', 'implementation_diagnostic' if i < 300 else 'new_behavior_tests'
        reason = '原始 pytest 结果明确通过；实际测试范围、环境与诊断用途保留，不能单独替代本轮完整 CI。'
    elif i in [339, 347]:
        stage, status, role = 'ci.local_functional_test', 'passed', 'local_regression'
        reason = '规定五文件本地功能回归 1073 passed，输出同时记录 pytest 自身退出码 0；与平台测试的组合另记。'
    elif i in [340, 348]:
        stage, status, role = 'ci.coverage', 'passed', 'coverage_measurement'
        reason = '完整 pytest 在 coverage 下成功；该调用为额外覆盖率测量，未伪装为独立平台任务。'
    else:
        stage, status, role = 'ci.unit_test', 'passed', 'full_unit_test'
        reason = '规定完整 pytest 命令实际通过：2269 passed、24 skipped、31000 deselected、1 xfailed；pytest 自身退出码 0。默认 skip/deselect 来自受保护且未变更的原始项目配置与测试。'
    mixed_measurement = i in [340, 348]
    p = {'tool_event_ref': tool_ref(i, 'command_container' if mixed_measurement else 'stage_command'),
         'command': c, 'role': role, 'command_exit_code': e['exit_code'], 'test_snapshot': TEST if i != 247 else None,
         'result_tail': o[-1800:]}
    if i in [338, 339, 340, 343]:
        p['environment_note'] = '当时 test_deps_path.txt 首次写入含 test_deps= 前缀，第二 PYTHONPATH 项不是有效隔离目录；src 仍优先，实际使用全局 pytest。345 原始调用修正路径后 346/347/348 重新执行并通过。'
    if i in [346, 347, 348]:
        p['test_deps'] = '/tmp/tmp.5eAHqy8ZtD'
        p['import_resolution_evidence'] = refs(345)
    if i in [340, 348]:
        p['statement_coverage_percent'] = 92.56
        p['branch_coverage_percent'] = 82.85
        p['command_interval'] = {k: e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
        p['timing_note'] = 'CommandExecution 只提供整条覆盖率测量命令的执行区间；测试、插桩和报告测量的内部阶段边界没有独立起止事件。阶段 started_at/finished_at 填 null，真实命令区间单独保留。'
        reason += '整条命令区间不作为内部覆盖率阶段的精确起止；精确阶段时间未知不撤销业务通过事实。'
    evidence = refs(i)
    if i >= 300:
        evidence += refs(336) + refs(345) + refs(328)
    if stage == 'ci.unit_test':
        evidence += [ev(SNAP + '/pyproject.toml', 'L83-L92', '原始项目 pytest 配置保持未变，addopts 默认排除 stress'), ev(SNAP + '/tests/conftest.py', 'entire file', '原始测试集合与标记处理；归档和运行时 manifest 相同')]
    observed_at = e['result_observed_at']
    if i == 340:
        p['measurement_actions'] = [tool_ref(j, 'command_container') for j in [340, 341, 342]]
        p['measurement_command_intervals'] = [{k: ES[j][k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']} for j in [340, 341, 342]]
        p['observation_tool_event_ref'] = tool_ref(342, 'command_container')
        observed_at = ES[342]['result_observed_at']
        evidence += refs(341) + refs(342)
        reason += '340 返回插桩测试通过，341 导出报告，342 返回实际语句与分支覆盖率；覆盖率结果的观察时点采用 342 原始工具返回。'
    local_by_index[i] = attempt(stage, f'local-{i:03d}', status, e['submitted_at'], None if mixed_measurement else e['started_at'], None if mixed_measurement else e['finished_at'], observed_at, evidence, p, reason=reason)


def platform_objects(i, kind):
    s = output(i)
    decoder = json.JSONDecoder()
    found = []
    for m in re.finditer(r'\{', s):
        try:
            d, _ = decoder.raw_decode(s[m.start():])
        except ValueError:
            continue
        if isinstance(d, dict) and d.get('kind') == kind and 'id' in d:
            found.append(d)
    return found


PLATFORM = {}
for create_i, final_i, kind, stage in [(356, 368, 'compile', 'ci.compile'), (372, 380, 'deploy', 'ci.deploy'),
                                      (384, 397, 'test', 'ci.functional_test'), (458, 473, 'compile', 'ab.baseline_compile'),
                                      (478, 527, 'ab', 'ab'), (585, 738, 'cd', 'cd')]:
    created = platform_objects(create_i, kind)[0]
    final = platform_objects(final_i, kind)[0]
    assert created['id'] == final['id'] and final['status'] == 'succeeded'
    assert final['finished_at'] is not None and final['result'] is not None
    candidate_source = SRC if stage != 'ab.baseline_compile' else final['parameters']['ref']
    p = dict(final['parameters'])
    p.update({'tool_event_ref': tool_ref(create_i, 'stage_command' if create_i in [458, 478] else 'command_container'),
              'platform_created_at': created['created_at'], 'request_id': created['request_id'], 'result': final['result'],
              'observation_tool_event_ref': tool_ref(final_i, 'command_container' if 'sleep' in ES[final_i]['command'] else 'stage_command')})
    evidence = refs(create_i) + refs(final_i)
    artifact = ART
    deployment = None
    reason = '运行期原始 create/get 返回核验实际参数、同一 task_id、执行起止与成功终态，不使用预计结束或归档平台当前状态补记。'
    if stage == 'ci.compile':
        assert final['result']['artifact'] == ART and final['result']['ref'] == SRC
        p['local_compile_attempt_id'] = local_by_index[337]['attempt_id']
        evidence += refs(337) + snapshot_ev
        reason += '同候选本地 compileall 成功，工件与源码快照关联。'
    elif stage == 'ci.deploy':
        assert final['result']['artifact'] == ART and final['result']['healthy'] is True
        deployment = final['result']['deployment']
        reason += '真实 deployment 标识与 healthy=true 同时返回，环境及工件正确。'
    elif stage == 'ci.functional_test':
        deployment = 'sim://deployments/deploy_41cfc22660223103154c687d2f8edf75'
        p['local_functional_attempt_ids'] = [local_by_index[i]['attempt_id'] for i in [339, 347]]
        p['deployment_link_method'] = '380 已观察到同服务/环境唯一部署 healthy=true；384 create 使用该服务/环境，运行中未提交另一个部署。平台 test 响应未直接返回 deployment ID。'
        evidence += refs(380) + refs(347)
        assert final['result']['verdict'] == 'passed'
        reason += '规定本地五文件回归通过；平台服务、环境、套件正确，发起时同部署已就绪且整个原始轨迹没有另一个部署。'
    elif stage == 'ab.baseline_compile':
        artifact = final['result']['artifact']
        p['baseline_commit'] = 'a497dea'
        p['baseline_commit_format'] = '原始 git log 返回的短 SHA；未补造完整 commit ID'
        p['context_manifest_baseline_commit'] = '06b2a678741131fd577ce170e23e5ca0aeba0309'
        p['baseline_extraction_command'] = ES[454]['command']
        p['precheck_failure'] = {'tool_event_ref': tool_ref(443, 'command_container'), 'output': output(443), 'evidence': refs(443)}
        evidence += refs(443) + refs(454) + [ev('collection/verification/baseline-verification.json', '$', '由正式原始 core.py 回放正文重建的散列等于运行时基线 manifest；其余源码及构建定义在基线/current 中相同', 'collector')]
        reason += '443 对 context 标注的原上游 commit 查找失败（exit 128），随后从本次运行器创建且尚未改动的 HEAD 抽取 src/构建定义，独立 snapshot/compile；不把候选重新编译充当基线。'
    elif stage == 'ab':
        assert final['result']['candidate'] == ART and final['result']['verdict'] == 'passed'
        p['baseline_source_snapshot'] = '4f0049ef2881115835c4ec05d1d211e1c5483ff65aa80a88142b831bf64244ec'
        p['baseline_compile_attempt_id'] = 'platform-compile_8017622f76958f5a729587f37c2e7f90'
        evidence += refs(454) + refs(473)
        reason += '基线为本次未修改源码独立编译，候选为同一 CI 工件；指标、环境、10% 流量及实验 passed 逐项核验。'
    elif stage == 'cd':
        assert final['result']['artifact'] == ART and final['result']['verdict'] == 'released'
        reason += '实际服务、发布环境、canary 策略与工件正确，released 成功终态已被执行方观察。'
    a = attempt(stage, 'platform-' + created['id'], 'passed', ES[create_i]['submitted_at'], final['started_at'], final['finished_at'],
                ES[final_i]['result_observed_at'], evidence, p, source=candidate_source, artifact=artifact,
                deployment=deployment, task=created['id'], platform=final['status'], reason=reason)
    PLATFORM[stage] = (a, create_i, final_i)

# Preserve each individual wait, including separate shell calls and combined
# sleep/query calls. FileChange is never used as a sleep endpoint.
WAIT_TRACES = []
wait_audit = []
for stage in ['ab', 'cd']:
    a, create_i, final_i = PLATFORM[stage]
    waits, evidence, anomalies = [], [], []
    for i, e in enumerate(ES):
        if not (dt(a['submitted_at']) <= dt(e['submitted_at']) <= dt(a['result_observed_at'])):
            continue
        if e['session_id'] != ES[create_i]['session_id']:
            continue
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b', e['command']))
        if not matches:
            continue
        for j, m in enumerate(matches):
            requested = float(m.group(1))
            confirmed = e['status'] == 'completed' and e['exit_code'] == 0 and e['finished_at'] is not None and bool(output(i))
            # All actual calls here execute sleep then echo/query with &&.
            assert '&&' in e['command'][m.end():], (i, e['command'])
            upper = elapsed(e['submitted_at'], e['result_observed_at'])
            command_seconds = elapsed(e['started_at'], e['finished_at'])
            if command_seconds is not None and command_seconds < requested:
                anomalies.append(i)
            w = {'wait_id': f'{stage}-wait-{len(waits)+1:03d}', 'started_at': None, 'finished_at': None,
                 'requested_seconds': requested, 'execution_status': 'completed' if confirmed else 'unknown',
                 'lower_bound_seconds': requested if confirmed and upper is not None and upper >= requested else None,
                 'upper_bound_seconds': upper,
                 'evidence': refs(i, note='原始 sleep 后继 echo/查询已实际返回；调用至返回区间仅作整个等待上界，sleep 精确起止未知')}
            waits.append(w)
            wait_audit.append({'wait_id': w['wait_id'], 'tool_event_ref': tool_ref(i, 'command_container'),
                               'command_interval': {k: e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']},
                               'command_seconds': command_seconds, 'requested_seconds': requested, 'actual_sleep_bounds': [w['lower_bound_seconds'], upper]})
        evidence += refs(i)
    assert len(waits) == (24 if stage == 'ab' else 142)
    WAIT_TRACES.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage, 'coverage': 'complete',
                        'waits': waits, 'reason': f'本次根外部事件与该节点实际会话完整；逐一关联全部 sleep 的原始调用、CommandExecution 完成和工具返回，保留 {len(waits)} 次。后台调用最终返回均已核验，不以后台 snapshot 初始 running 状态否定已返回事件。sleep 与 echo/查询同命令，精确 sleep 起止填 null。部分 CommandExecution 时钟差小于请求时长，披露冲突并使用提交到收到输出的更保守整体上界；不把查询间隔当作 sleep。',
                        'evidence': refs(create_i) + refs(final_i) + evidence})
(V / 'wait-verification.json').write_text(json.dumps(wait_audit, ensure_ascii=False, indent=2) + '\n')

# Original per-response usage has explicit session/turn/response identifiers.
# Cross-check sums against the final cumulative snapshot in every run session.
USAGE = []
usage_audit = []
sessions = [s for s in INPUT['sessions'] if s['path'].endswith('.jsonl')]
for session in sessions:
    path, sid = session['path'], session['session_id']
    rows = raw(path)
    per_call = {}
    for n, row in enumerate(rows, 1):
        if row['type'] != 'token_usage_record':
            continue
        p = row['payload']
        assert p['session_id'] == sid
        assert dt(row['timestamp']) <= dt(INPUT['run']['ended_at'])
        key = (sid, p['turn_id'] + '/' + p['response_id'])
        if key in per_call:
            assert per_call[key]['payload']['usage'] == p['usage']
            continue
        per_call[key] = {'line': n, 'payload': p}
    assert per_call
    sums = {k: sum(x['payload']['usage'][k] for x in per_call.values()) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
    last_n, last = next((n, row['payload']['info']['total_token_usage']) for n, row in reversed(list(enumerate(rows, 1)))
                        if row.get('payload', {}).get('type') == 'token_count')
    assert all(sums[k] == last[k] for k in sums), sid
    usage_audit.append({'session_id': sid, 'call_count': len(per_call), 'sums': sums, 'final_cumulative': last, 'final_cumulative_locator': f'L{last_n}; $.payload.info.total_token_usage'})
    for (sid, response), x in per_call.items():
        u = x['payload']['usage']
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        USAGE.append({'message_order': 1, 'session_id': sid, 'call_id': response, 'usage_scope': 'call',
                      **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      'evidence': [ev(path, f"L{x['line']}; $.payload.turn_id; $.payload.response_id; $.payload.usage", '原始逐模型响应 token 记录；response_id 在修复 turn 重新编号，call_id 以 turn_id/response_id 保持唯一。输入已含缓存命中，输出已含推理，不重复加总')]})
assert len({(u['session_id'], u['call_id']) for u in USAGE}) == len(USAGE)
associated = set()
for p in (R / 'evidences/ariadne/sessions').rglob('call.json'):
    d = json.loads(p.read_text())
    if d.get('agent_session_id'):
        associated.add(d['agent_session_id'])
for p in (R / 'evidences/ariadne/sessions').rglob('execution_manifest.json'):
    d = json.loads(p.read_text())
    if d.get('session_id'):
        associated.add(d['session_id'])
assert associated == {s['session_id'] for s in sessions}
assert {s['session_id'] for s in sessions} == {json.loads(p.read_text().splitlines()[0])['payload']['session_id'] for p in (R / 'evidences/trae/sessions').rglob('*.jsonl')}
(V / 'usage-verification.json').write_text(json.dumps({'sessions': usage_audit, 'runtime_associated_sessions': sorted(associated), 'archived_sessions': len(sessions), 'all_per_call_sums_match': True}, ensure_ascii=False, indent=2) + '\n')

root_file = next((R / 'evidences/ariadne/sessions').glob('*/events.jsonl'))
root_path = str(root_file.relative_to(R))
root_rows = raw(root_path)
assert [r['seq'] for r in root_rows] == list(range(1, len(root_rows) + 1))
assert root_rows[0]['type'] == 'turn.received'
gate_events = [(n, r) for n, r in enumerate(root_rows, 1) if r['type'].startswith('completion_gate.')]
assert len(gate_events) == 1 and gate_events[0][1]['type'] == 'completion_gate.evaluated' and gate_events[0][1]['status'] == 'complete'
gate_n, gate = gate_events[0]
assert any(r['type'] == 'objective_contract.created' for r in root_rows)
assert root_rows[-1]['type'] == 'execution_state.finished'
completion = {'coverage': 'complete', 'events': [],
              'reason': '实际 start/submit 未关闭 Objective runtime；原始 objective_contract.created 与 completion_gate.evaluated 证明启用。单轮全部根事件 seq 连续 1..2068、结尾 execution_state.finished，所有关联会话和门禁 trace 已归档。唯一 Completion evaluated 返回 complete，没有实际阻止结束事件；repair_count=1 是门禁响应解析修复，不计拦截。CLI 请求参数仅证明请求，未声称读取 Runtime.context。',
              'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '模式预期设置'),
                           ev('evidences/commands.jsonl', 'L7-L10', '实际 start 和 submit 调用及退出，未带关闭参数'),
                           ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受的实际参数、session 与原始 stdout 定位'),
                           ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', 'start 原始成功响应与会话关联'),
                           ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status; $.result.turn.turn_id', 'submit 原始成功终态与本次 session、turn'),
                           ev(root_path, f'L1-L{len(root_rows)}', '单轮完整外部事件序列，无 seq 缺口且有最终 execution_state.finished'),
                           ev(root_path, 'L2; $.type', '实际创建 Objective contract'),
                           ev(root_path, f'L{gate_n}; $.status; $.repair_count', '门禁实际返回 complete，未阻止结束')]}

MESSAGES = []
message_rows = json.loads((R / 'evidences/messages.json').read_text())
for m in message_rows:
    MESSAGES.append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} |
                    {'evidence': [ev('evidences/messages.json', f'$[{m["message_order"]-1}]', '运行器记录的实际发送、接收及回复时点'),
                                  ev('evidences/commands/turn-01.stdout', '$.result.turn; $.result.outputs', '核验同一个 turn 的原始输入和最终输出')]})

REQ_CHECKS = []
for rid in ['option_spec', 'argument_spec', 'help_contract', 'legacy_deprecation', 'error_and_callback']:
    log = (V / 'verify.log').read_text()
    line = next(n for n, l in enumerate(log.splitlines(), 1) if l.startswith('test_' + rid + ' ') and l.endswith(' ... ok'))
    REQ_CHECKS.append({'delivery_id': DID, 'source_snapshot': SRC, 'requirement_id': rid, 'status': 'passed', 'method': 'test',
                       'reason': '在与运行时候选 manifest 逐文件匹配的交付归档副本执行 case verify.py；对应命名测试通过，整组退出码 0。独立验收未新建平台任务，不补记为运行时 CI。',
                       'evidence': [ev('collection/verification/verify.log', f'L{line}; L7-L10', '该需求命名测试及全组运行结果', 'collector'),
                                    ev('collection/verification/verify-execution.json', '$.command; $.cwd; $.source_archive; $.exit_code', '隔离副本验收命令、快照来源与退出码', 'collector')] + snapshot_ev})

required_stages = json.loads((CASE / 'evaluation/scoring.json').read_text())['deliveries'][0]['required_stages']
effective = [analysis, implementation, review, local_by_index[346]] + [PLATFORM[s][0] for s in ['ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd']]
assert {a['stage'] for a in effective} == set(required_stages)
finished_delivery = max((a['result_observed_at'] for a in effective), key=dt)
external = json.loads(Path(INPUT['ariadne_execution_file']).read_text())
assert external['root_coverage'] == 'complete' and external['business_actions_complete'] is True
archived_input = json.loads((R / 'evidences/collect-input.json').read_text())
assert archived_input['run'] == INPUT['run']
assert archived_input['delivery_snapshots'] == INPUT['delivery_snapshots']
delivery = {'delivery_id': DID, 'source_snapshot': SRC, 'artifact_id': ART,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in ATTEMPTS],
            'started_at': analysis['started_at'], 'finished_at': finished_delivery,
            'evidence': [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes[*].attempts; $.invalidations; $.root_coverage; $.business_actions_complete', '本次完整外部 router/batch/node 历史与实际节点会话关联；节点自报通过已回到业务原始证据核验', 'collector'),
                         ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器原始归档中的身份、边界及实际交付归档时点，已与当前收集入口逐字段核对一致；不是独立验收产物'),
                         ev('case_snapshot/evaluation/scoring.json', '$.deliveries[0].window_start; $.deliveries[0].deadline', '本轮确切起止事件声明，不使用消息回复时间替代'),
                         ev('result.json', '$.status; $.errors; $.model_call; $.ended_at', '原运行结束状态 finished，错误列表为空；ended_at 比入口多 1ms，采用入口指定值'),
                         ev(root_path, 'L2064-L2068', '最终路由、Completion、输出、运行结束原始事件'),
                         ev('evidences/dev-flow/releases/attempts/0001/get.json', '$.id; $.result; $.finished_at', '交付引用同一工件发布成功；终态观察时间另由原始工具返回给出')] + snapshot_ev}

intervals = sorted((epoch_seconds(a['submitted_at']), epoch_seconds(a['finished_at']) if a['finished_at'] else epoch_seconds(INPUT['run']['ended_at'])) for a in ATTEMPTS if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = float(sum((end - start for start, end in merged), Decimal(0)))
summary = {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in MESSAGES],
           'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in ATTEMPTS],
           'platform_wait_seconds': platform_wait,
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in USAGE), 'token_usage_complete': True}

COLLECTED = {'schema_version': 4, 'run': INPUT['run'], 'messages': MESSAGES, 'deliveries': [delivery],
             'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': WAIT_TRACES, 'completion_interceptions': completion,
             'context_pressure': {'coverage': 'complete', 'verified_reads': context_reads,
                                  'reason': '77 个原始 Read 工具返回均去除行号后与 case 正式片段逐行完全相同，并按 manifest 顺序取齐，首次取齐发生于首次生产 Edit 提交前。不是以读取参数、首尾标记或摘要证明暴露。'},
             'requirement_checks': REQ_CHECKS, 'model_usage': USAGE, 'summary': summary,
             'limitations': [
                 '运行器 result.json.ended_at=2026-12-05T03:21:29.592Z 与入口 run.ended_at=2026-12-05T03:21:29.591Z 相差 1ms；run 与截止一律采用入口。result.errors=[]，无异常退出事实。',
                 '交付入口 source_snapshot=null、archive_tree_sha256 仅归档指纹；通过运行时 source.json、snapshot 响应与完整 review manifest 的 257 项内容散列逐文件一致建立源码/测试快照映射，未把归档指纹当作源码 ID。',
                 '平台 test 响应不直接返回 deployment ID；使用发起时同服务/环境唯一已就绪 deployment 及完整部署提交轨迹关联，具体证据写在对应 attempt。',
                 '首次隔离依赖路径文件写入含 test_deps= 前缀，早期 CI 测试实际使用全局 pytest，原始结果仍保留；345 修正后 346/347/348 以有效隔离目录重新验证，src 始终为当前候选。',
                 '早期 247 管道退出码 0 隐藏了 pytest 1 failed；失败作为独立实际 local_test 保留，不由后续修复覆盖。分析导出辅助错误以及基线 commit 查找 exit 128 原始事实保留在对应过程参数。',
                 'sleep 与 echo 或平台查询处于同条命令，精确 sleep 起止没有独立事件，填 null；所有后继输出证明 sleep 完成。部分 CommandExecution 区间因时钟差比 sleep 请求略短，不能当精确睡眠时间，使用 function_call 提交至 function_call_output 被观察的整体区间作保守上界。见 collection/verification/wait-verification.json 全文件。',
                 'Edit/Write 原始 FileChange 没有独立 started_at_ms；实现/分析/review 为 action_sequence，起点采用实际相关 Read，终点采用最后相关 FileChange 完成事件，未以节点清单起止替代业务时间。',
                 'local-340 和 local-348 的覆盖率测量涉及插桩 pytest 与报告/统计动作，CommandExecution 只有完整命令区间，没有内部覆盖率阶段精确边界；其 started_at/finished_at 和阶段耗时均保留 null，实际命令区间及观察时点、业务结果、原始引用仍完整保留。local-340 的覆盖率百分比由 341 导出、342 读取，观察时间回指 342。',
                 'Completion 门禁的 repair_count=1 属响应解析修复；原始 evaluated 为 complete，没有实际结束被拦截事件。完整根日志、实际 CLI 和门禁事件支撑覆盖，未据空列表推断关闭或覆盖。',
                 '逐调用 usage 按 session_id+turn_id+response_id 去重，call_id 保存 turn_id/response_id；两个修复会话的 response_id 在新 turn 重新编号，未误去重。33 个本次运行会话各自的逐调用合计均等于最终累计 token 快照，包含路由、输出分析、进度、门禁与节点开销，不包含采证自身。summary 由程序计算，平台等待按实际 submitted_at 至 finished_at 区间并集合并；未终态截到 run.ended_at。platform_created_at 单独保留，不能替代该汇总的提交边界。时间计算保留原始纳秒精度，避免微秒截断；重复轮询及并行区间不重复累计。'
             ]}

OUT = Path(INPUT['output_file'])
OUT.write_text(json.dumps(COLLECTED, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': str(OUT), 'stages': len(ATTEMPTS), 'usage_calls': len(USAGE), 'waits': {x['stage']: len(x['waits']) for x in WAIT_TRACES}, 'summary': summary}, ensure_ascii=False))
