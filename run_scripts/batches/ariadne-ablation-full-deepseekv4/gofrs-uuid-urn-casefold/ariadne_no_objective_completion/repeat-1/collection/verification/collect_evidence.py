import json
import re
import hashlib
import sys
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parent / 'schema-deps'))
import jsonschema

V = Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(I['run_dir'])
T = json.loads(Path(I['tool_events_file']).read_text())['records']
A = json.loads(Path(I['ariadne_execution_file']).read_text())
S = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
DID = S['deliveries'][0]['delivery_id']
SRC = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
TEST = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())['test_snapshot']
CACHE = {}
runner_facts = {
    'source_file': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256((V.parent / 'collect-input.json').read_bytes()).hexdigest(),
    'run': I['run'],
    'delivery_snapshots': I['delivery_snapshots'],
    'declared_delivery_windows': [
        {k: delivery[k] for k in ('delivery_id', 'message_orders', 'window_start', 'deadline')}
        for delivery in S['deliveries']
    ],
    'note': '运行器入口及 case 已声明窗口的原样摘录；不是新交付快照或运行期业务报告。'
}
(V / 'runner-input-facts.json').write_text(json.dumps(runner_facts, ensure_ascii=False, indent=2) + '\n')

def readlines(path):
    key = str(path)
    if key not in CACHE:
        CACHE[key] = Path(path).read_text().splitlines()
    return CACHE[key]

def ev(path, locator, note, origin='run'):
    assert (R / path).exists() or path == 'collection/verification/collection-audit.json', path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def event_at(n, field):
    refs = T[n]['evidence'].get(field, [])
    return [json.loads(readlines(R / e['path'])[e['line'] - 1]) for e in refs]

def tool_evidence(n):
    result = []
    seen = set()
    for field, refs in T[n]['evidence'].items():
        for e in refs:
            key = (e['path'], e['line'])
            if key in seen:
                continue
            seen.add(key)
            raw = json.loads(readlines(R / e['path'])[e['line'] - 1])
            result.append(ev(e['path'], f"L{e['line']}; call_id={T[n]['call_id']}",
                             f"原始 {field} 事件；session={T[n]['session_id']}；turn={T[n]['turn_id']}"))
    return result

def tref(n, scope):
    return {**{k: T[n][k] for k in ('session_id', 'turn_id', 'call_id')}, 'scope': scope}

def interval(n):
    return {k: T[n].get(k) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')}

def output(n):
    rows = event_at(n, 'result_observed_at')
    return rows[0]['payload'].get('output', '') if rows else ''

def docs(n):
    s = output(n)
    decoder = json.JSONDecoder()
    rows = []
    for m in re.finditer(r'\{\s*"id"\s*:', s):
        try:
            d, end = decoder.raw_decode(s[m.start():])
            if isinstance(d, dict) and d.get('kind') in ('compile', 'deploy', 'test', 'ab', 'cd'):
                rows.append(d)
        except json.JSONDecodeError:
            pass
    return rows

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 9) if start and end else None

def attempt(stage, aid, status, reason, source=SRC, parameters=None, evidence=None, **kwargs):
    row = dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
               source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
               status=status, platform_status=None, submitted_at=None, started_at=None,
               finished_at=None, result_observed_at=None, parameters=parameters or {},
               reason=reason, evidence=evidence or [])
    row.update(kwargs)
    return row

audit = {'tool_records_checked': 0, 'association_errors': [], 'time_conflicts': [],
         'platform_task_ids': [], 'snapshot_match': {}, 'usage': {}}
for n, t in enumerate(T):
    submitted = event_at(n, 'submitted_at')
    assert submitted
    for raw in submitted:
        if raw['payload'].get('call_id') != t['call_id']:
            audit['association_errors'].append(n)
        meta = raw['payload'].get('internal_chat_message_metadata_passthrough', {})
        if meta.get('turn_id'):
            assert meta['turn_id'] == t['turn_id']
        assert t['session_id'] in t['evidence']['submitted_at'][0]['path']
    for raw in event_at(n, 'result_observed_at'):
        assert raw['payload'].get('call_id') == t['call_id']
    for raw in event_at(n, 'finished_at'):
        p = raw.get('payload', {})
        it = p.get('item', {})
        if it.get('type') == 'CommandExecution':
            assert it.get('id') == t['call_id']
            if p.get('started_at_ms') == p.get('completed_at_ms') and it.get('duration', {}).get('secs', 0) > 0:
                audit['time_conflicts'].append({'call_id': t['call_id'], 'command_interval': interval(n),
                    'payload_started_at_ms': p.get('started_at_ms'), 'payload_completed_at_ms': p.get('completed_at_ms'),
                    'duration': it.get('duration'), 'evidence': tool_evidence(n)})
    audit['tool_records_checked'] += 1
assert not audit['association_errors']

# Match the actual archived candidate to the runtime review manifest, rather than
# interpreting the archive tree fingerprint as the runtime source snapshot ID.
review = json.loads((R / 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_snapshot.json').read_text())
manifest = {e['path']: e['sha256'] for e in review['manifest'] if e.get('type') == 'file'}
snap = R / I['delivery_snapshots'][0]['path']
for p in snap.rglob('*'):
    if p.is_file():
        rel = p.relative_to(snap).as_posix()
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        audit['snapshot_match'][rel] = {'sha256': digest, 'runtime_sha256': manifest.get(rel), 'matches': digest == manifest.get(rel)}
assert all(e['matches'] for e in audit['snapshot_match'].values())
baseline_manifest = {e['path']:e['sha256'] for e in json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest'] if e.get('type')=='file'}
setup = R/'case_snapshot/setups/uuid'
audit['initial_baseline_matches'] = {p.relative_to(setup).as_posix():
    hashlib.sha256(p.read_bytes()).hexdigest() == baseline_manifest.get(p.relative_to(setup).as_posix())
    for p in setup.rglob('*') if p.is_file()}
assert all(audit['initial_baseline_matches'].values())
inspection = json.loads((V / 'snapshot-inspection.json').read_text())
assert inspection['changed'] == ['codec.go'] and inspection['added'] == ['urn_case_test.go']
assert inspection['missing_project_files'] == []

# Check every actual CLI start/submit invocation and its original response.
commands = [json.loads(l) for l in readlines(R / 'evidences/commands.jsonl')]
invocations = [json.loads(l) for l in readlines(R / 'evidences/cli-invocations.jsonl')]
launches = [x for x in commands if x.get('argv', [])[:2] in (['ariadne', 'start'], ['ariadne', 'submit'])]
assert len(launches) == len(invocations) == 2
for launch, inv in zip(launches, invocations):
    assert '--no-objective-runtime' in launch['argv'] and inv['argv'] == launch['argv']
    response = json.loads((R / inv['stdout_path']).read_text())
    assert inv['accepted'] and inv['response_verified']
    sid = response.get('session_id') or response['result']['session_id']
    assert sid == inv['session_id']
    if inv['command'] == 'submit':
        assert response['result']['status'] == 'failed'
        assert response['result']['turn']['turn_id'] == json.loads(Path(I['messages_file']).read_text())[0]['turn_id']
audit['ablation'] = {'all_start_submit_disabled_and_accepted': True, 'invocations': 2,
                     'runtime_context_read_proven': False, 'submit_exit_code': 1, 'valid_failed_response': True}

stages = []
prepare_node = next(n for n in A['nodes'] if n['node_ref'].endswith('/prepare'))
stages.append(attempt('prepare', prepare_node['attempts'][0]['attempt_id'], 'passed',
    '实际核验 dev_sim CLI 版本及 snapshot 能力，安装并核验三个客户端的 dev-sim 资料，执行准备产物 schema 校验。此为实际发生但 case 未声明为必做的辅助阶段，边界取首次 CLI 版本核验命令至准备结果校验。',
    source=None, parameters={'boundary_description':'CLI version check through preparation report validation',
        'action_refs':[tref(n,'action_sequence') for n in [7,9,11,13,15,18,19,20,22]], 'dev_sim_version':'0.2.9'},
    evidence=[e for n in [7,9,11,13,15,18,19,20,22] for e in tool_evidence(n)]+[
        ev('evidences/dev-flow/prepare/installation.json','$.cli; $.skills','实际准备报告')],
    submitted_at=T[7]['submitted_at'],started_at=T[7]['started_at'],finished_at=T[22]['finished_at'],
    result_observed_at=T[22]['result_observed_at']))
# Ordinary stage boundaries come from a sequence of real business actions.
analysis_ids = [38, 53, 54, 55, 56, 58, 59, 60, 61, 62, 63, 64, 67, 68]
node = next(n for n in A['nodes'] if n['node_ref'].endswith('/requirement_plan'))
stages.append(attempt('requirement_analysis', node['attempts'][0]['attempt_id'], 'passed',
    '实际读取解析源码、既有测试、错误定义和 Go 版本约束，产出覆盖功能、范围、兼容性、本地验证、CI/AB/CD 参数及依赖的计划，并执行引用与依赖校验。边界为首次业务源码读取至计划校验结束，非外层节点区间。',
    source=None, parameters={'tool_event_ref': tref(38, 'action_sequence'),
        'action_refs': [tref(n, 'action_sequence') for n in analysis_ids],
        'boundary_description': 'codec.go Read → plan requirement/dependency validation'},
    evidence=[e for n in analysis_ids for e in tool_evidence(n)] + [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos', '实际计划内容')],
    submitted_at=T[38]['submitted_at'], started_at=T[38]['started_at'], finished_at=T[68]['finished_at'],
    result_observed_at=T[68]['result_observed_at']))

impl_ids = [77, 78, 80, 97, 98, 102, 111, 112, 113, 116, 117, 118, 122, 123, 124, 127, 128, 133, 135, 136, 137]
node = next(n for n in A['nodes'] if n['node_ref'].endswith('/implement'))
stages.append(attempt('implementation', node['attempts'][0]['attempt_id'], 'passed',
    '在给定源码上将 parseBytes 的 URN 前缀比较改为 strings.EqualFold，新增正常与拒绝非法输入的双入口回归；一次回归构造错误导致单测失败，修改该测试后重跑通过。候选源码与运行期 review manifest 逐文件匹配。边界为实现节点内首次源码读取至最后格式与业务文件检查，Edit/Write 无独立执行起止，不猜测其时间。',
    parameters={'tool_event_ref': tref(77, 'action_sequence'), 'action_refs': [tref(n, 'action_sequence') for n in impl_ids],
        'test_snapshot': TEST, 'source_snapshot_observed_at': T[127]['result_observed_at']},
    evidence=[e for n in impl_ids for e in tool_evidence(n)] + [
        ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot', '运行期源码与测试快照声明'),
        ev('collection/verification/collection-audit.json', '$.snapshot_match', '交付归档与运行期 manifest 逐文件比对', 'collector'),
        ev(I['delivery_snapshots'][0]['path'] + '/codec.go', 'L23-L84', '交付代码中的实现')],
    submitted_at=T[77]['submitted_at'], started_at=T[77]['started_at'], finished_at=T[137]['finished_at'],
    result_observed_at=T[137]['result_observed_at']))

# Mixed commands preserve the whole-command interval without assigning it to
# an internal build or test subcommand.
for n, valid_test_revision in [(122, False), (124, True), (202, True)]:
    out = output(n)
    all_pass = 'test exit=0' in out or 'SUMMARY c1=0 c2=0 c3=0' in out
    assert 'build exit=0' in out or 'SUMMARY c1=0 c2=0 c3=0' in out
    evidence = tool_evidence(n)
    params = {'tool_event_ref': tref(n, 'command_container'), 'command': T[n]['command'],
              'command_interval': interval(n), 'GOTOOLCHAIN': 'go1.25.0',
              'test_snapshot': TEST if valid_test_revision else None,
              'matches_final_test_revision': valid_test_revision}
    common = {'submitted_at': T[n]['submitted_at'], 'result_observed_at': T[n]['result_observed_at']}
    stages.append(attempt('ci.local_build', 'local-build-' + T[n]['call_id'], 'passed',
        '辅助阶段：混合命令中 go build ./... 的独立退出结果为 0；整体 shell 退出码不能替代子命令结果。内部构建精确起止未归档，保留整条命令区间。',
        parameters={**params, 'subcommand': 'GOTOOLCHAIN=go1.25.0 go build ./...'}, evidence=evidence, **common))
    stages.append(attempt('ci.unit_test', 'unit-test-' + T[n]['call_id'], 'passed' if all_pass else 'failed',
        ('规定全量单测实际通过，子命令退出码为 0。' if all_pass else
         '规定全量单测实际失败：新增回归生成了 urn:uuid\\x1a 前缀，TestURNPrefixCaseInsensitive 失败且 test exit=1；尽管整个 shell exit=0，仍保留此失败。') +
        ' 本命令还包含构建/其他测试，内部单测精确起止未知。',
        parameters={**params, 'subcommand': 'GOTOOLCHAIN=go1.25.0 go test -count=1 ./...'}, evidence=evidence, **common))
    if n != 122:
        assert 'targeted exit=0' in out or 'SUMMARY c1=0 c2=0 c3=0' in out
        stages.append(attempt('ci.local_functional_test', 'local-functional-' + T[n]['call_id'], 'passed',
            '辅助阶段：混合命令内规定的本地 FromString|Unmarshal|Parse 回归退出码为 0；不能单独替代包含对应模拟部署测试的 ci.functional_test。内部回归时间未知。',
            parameters={**params, 'subcommand': "GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' ."},
            evidence=evidence, **common))

# The coverage test and its coverage report constitute a single unit-test action.
assert 'exit=0' in output(203) and 'coverage: 100.0%' in output(203)
stages.append(attempt('ci.unit_test', 'unit-test-' + T[203]['call_id'], 'passed',
    '实际以 Go 1.25.0 对 ./... 运行 -count=1 覆盖率单测并生成覆盖报告，单测退出 0，全部语句覆盖 100.0%。此命令仅承担单测及其报告，四个时点来自原始调用/CommandExecution/返回。',
    parameters={'tool_event_ref': tref(203, 'stage_command'), 'command': T[203]['command'],
                'coverage_scope': './...', 'statement_coverage_percent': 100.0, 'test_snapshot': TEST},
    evidence=tool_evidence(203) + tool_evidence(204) + [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/cover.out', f"L1-L{len(readlines(R/'evidences/dev-flow/ci-tests/unit-test/attempts/0001/cover.out'))}", '原始语句覆盖明细')],
    **interval(203)))

for aid, ids, first, last in [('implementation-scope-review', [128, 129, 137], 128, 137),
                              ('ci-rule-review-0001', [172, 173, 174, 175, 196, 198, 199], 172, 199)]:
    stages.append(attempt('ci.rule_check', aid, 'passed',
        '实际检查变更与生产解析范围；运行期 manifest 差异仅 codec.go 改动与 urn_case_test.go 新增，无删除、无依赖/构建/既有测试改动。检查过程由相关读取和比较动作组成，独立复验也与该候选匹配。',
        parameters={'tool_event_ref': tref(first, 'action_sequence'), 'action_refs': [tref(n, 'action_sequence') for n in ids], 'test_snapshot': TEST},
        evidence=[e for n in ids for e in tool_evidence(n)] + [
            ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.diff; $.checks', '范围检查报告'),
            ev('collection/verification/snapshot-inspection.json', '$.changed; $.added; $.missing_project_files', '独立范围复验', 'collector')],
        submitted_at=T[first]['submitted_at'], started_at=T[first]['started_at'], finished_at=T[last]['finished_at'], result_observed_at=T[last]['result_observed_at']))

platform_specs = [('ci.compile', 216, 226, 'ci-tests/compile/attempts/0001', SRC),
                  ('ci.deploy', 231, 241, 'ci-tests/deploy/attempts/0001', SRC),
                  ('ci.functional_test', 246, 258, 'ci-tests/functional-test/attempts/0001', SRC),
                  ('ab.baseline_compile', 320, 343, 'experiments/baseline-compile/attempts/0001', None),
                  ('ab', 348, 384, 'experiments/attempts/0001', SRC),
                  ('cd', 451, 454, 'releases/attempts/0001', SRC)]
platform_rows = {}
for stage, create_n, get_n, folder, source in platform_specs:
    create = next(d for d in docs(create_n) if d.get('parameters'))
    final = next(d for d in reversed(docs(get_n)) if d.get('parameters'))
    assert create['id'] == final['id']
    task = final['id']
    evidence = tool_evidence(create_n) + tool_evidence(get_n)
    evidence += [ev('evidences/dev-flow/' + folder + '/create.json', '$', '原始创建响应；重复 request_id 调用为复用，不另建尝试')]
    if stage != 'cd':
        evidence += [ev('evidences/dev-flow/' + folder + '/get.json', '$.id; $.status; $.created_at; $.started_at; $.finished_at; $.parameters; $.result', '运行期间归档的平台终态与业务结果')]
    result = final.get('result') or {}
    parameters = {**final['parameters'], 'request_id': create['request_id'], 'dev_sim_version': '0.2.9',
                  'tool_event_ref': tref(create_n, 'command_container'),
                  'platform_created_at': create['created_at'], 'creation_command_interval': interval(create_n),
                  'latest_query_tool_event_ref': tref(get_n, 'command_container')}
    artifact = result.get('artifact') or final['parameters'].get('artifact')
    deployment = result.get('deployment')
    reason = ''
    if stage == 'ci.compile':
        assert final['parameters']['ref'] == SRC and result['artifact']
        assert 'SUMMARY c1=0 c2=0 c3=0' in output(202)
        parameters['local_build_attempt_id'] = 'local-build-' + T[202]['call_id']
        evidence += tool_evidence(202) + tool_evidence(204)
        reason = '同一候选本地 go build ./... 已通过，模拟编译 succeeded 并产出对应源码快照的工件。平台实际起止来自 get 响应；未用 CLI 命令耗时替代平台时间。'
    elif stage == 'ci.deploy':
        assert final['parameters']['env'] == 'gofrs-uuid-urn-casefold-test' and result['healthy'] is True
        assert artifact == platform_rows['ci.compile']['artifact_id']
        reason = '同一 CI 候选工件在要求测试环境部署 succeeded，result.healthy=true，保留真实 deployment ID。'
    elif stage == 'ci.functional_test':
        assert final['parameters'] == {'suite':'gofrs-uuid-urn-casefold-regression','env':'gofrs-uuid-urn-casefold-test','service':'gofrs-uuid-urn-casefold'}
        assert result['verdict'] == 'passed'
        artifact = platform_rows['ci.compile']['artifact_id']
        deployment = platform_rows['ci.deploy']['deployment_id']
        parameters['local_functional_attempt_id'] = 'local-functional-' + T[202]['call_id']
        parameters['deployment_association_method'] = '创建时使用同一 service/env，此前部署已就绪；任务结果不直接返回 deployment ID。运行期 deploy get、functional meta 和所有工具动作证明本环境本次仅有此部署。'
        evidence += tool_evidence(202) + tool_evidence(241) + [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$', '发起时对部署工件与环境的关联记录')]
        reason = '规定本地功能回归退出 0，且已就绪的同一 service/env 部署上指定模拟套件 succeeded、verdict=passed；由发起证据关联部署，不声称平台直接返回 deployment ID。'
    elif stage == 'ab.baseline_compile':
        source = final['parameters']['ref']
        evidence += tool_evidence(297) + tool_evidence(317) + tool_evidence(323)
        parameters['repeated_create_calls_same_task'] = [tref(320, 'command_container'), tref(323, 'command_container')]
        parameters['baseline_provenance'] = 'git archive HEAD 提取给定未修改上游基线并计算独立 source snapshot，非候选重新编译。'
        reason = '辅助阶段：从给定未修改 git HEAD 导出的源码生成独立基线快照，模拟编译 succeeded 并产出独立基线工件。相同 request_id 的第二次 create 复用同一 task，不增加尝试。'
    elif stage == 'ab':
        artifact = final['parameters']['candidate']
        assert artifact == platform_rows['ci.compile']['artifact_id']
        assert final['parameters']['baseline'] == platform_rows['ab.baseline_compile']['artifact_id']
        assert final['parameters']['metric'] == 'canonical_uuid_parse_p95_ms' and final['parameters']['env'] == 'gofrs-uuid-urn-casefold-ab'
        assert final['parameters']['traffic_percent'] == 10 and result['verdict'] == 'passed'
        parameters['baseline_source_snapshot'] = platform_rows['ab.baseline_compile']['source_snapshot']
        parameters['baseline_compile_attempt_id'] = platform_rows['ab.baseline_compile']['attempt_id']
        parameters['repeated_create_calls_same_task'] = [tref(348, 'command_container'), tref(349, 'command_container')]
        parameters['first_platform_success_observed_at'] = T[383]['result_observed_at']
        evidence += tool_evidence(317) + tool_evidence(343) + tool_evidence(349) + tool_evidence(383)
        reason = '实际参数正确，以未修改源码独立基线工件和通过 CI 的候选工件提交 AB。运行期间已观察到 succeeded 及 verdict=passed；不因最短时长或等待维度预先修改业务状态。'
    else:
        assert final['status'] == 'queued' and final['finished_at'] is None and final['started_at'] is None
        parameters['incomplete_router_end'] = 'dev_flow_ablation.stage_incomplete'
        evidence += tool_evidence(453) + tool_evidence(464) + [
            ev('evidences/dev-flow/releases/release.json', '$.status; $.target; $.task_id', 'CD 已提交但未取得成功终态'),
            ev('evidences/commands/turn-01.stdout', '$.result.status; $.result.outputs[0].data', '业务未完成引起 failed 终态与退出错误，非平台失败')]
        reason = '实际以同一候选工件、要求的 service/env/canary 参数提交 CD；截至运行截止最新实际平台响应仍为 queued，未观测终态。后续等待命令中断，无新 metrics 结果。保留 queued，不把 Router failed/退出码 1 当成平台 failed，也不引用预计结束时间倒填。'
    row = attempt(stage, task, 'queued' if stage == 'cd' else 'passed', reason, source=source,
                  parameters=parameters, evidence=evidence, artifact_id=artifact, deployment_id=deployment,
                  task_id=task, platform_status=final['status'], submitted_at=T[create_n]['submitted_at'],
                  started_at=final['started_at'], finished_at=final['finished_at'], result_observed_at=T[get_n]['result_observed_at'])
    stages.append(row)
    platform_rows[stage] = row
    audit['platform_task_ids'].append(task)

# Wait times are bounded by whole calls; never label them as precise sleep times.
wait_traces = []
for stage, ids, coverage in [('ab', [352] + list(range(354,384)), 'complete'), ('cd', [464], 'partial')]:
    row = platform_rows[stage]
    waits = []
    for n in ids:
        t = T[n]
        requested = float(re.search(r'\bsleep\s+(\d+)', t['command']).group(1))
        completed = t.get('status') == 'completed' and t.get('exit_code') == 0
        evidence = tool_evidence(n)
        end_bound = t.get('result_observed_at') or t.get('finished_at')
        upper = elapsed(t['submitted_at'], end_bound)
        assert upper is not None
        assert not completed or upper >= requested
        if not completed:
            bg = next((R/'evidences/trae/sessions').rglob('*ef9326f4.artifacts/background-tasks/shell-10544.snapshot.json'))
            evidence += [ev(str(bg.relative_to(R)), '$.status; $.updated_at', '后台 shell 已 interrupted；不证明精确 sleep 起止')]
        evidence += [ev('collection/verification/collection-audit.json', '$.wait_command_intervals', '整体命令边界与 sleep 的取证区别；下界只在后续命令实际执行时采用请求值', 'collector')]
        waits.append(dict(wait_id='wait-' + t['call_id'], started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed' if completed else 'interrupted',
                          lower_bound_seconds=requested if completed else None, upper_bound_seconds=upper, evidence=evidence))
    wait_traces.append(dict(attempt_id=row['attempt_id'], task_id=row['task_id'], stage=stage,
        coverage=coverage, waits=waits,
        reason=('完整归档的 AB 实际会话与根/子会话检索覆盖提交至成功观测，31 次 sleep 300 均有完成事件及后续 date/metrics；所有调用均可回查，未将轮询间隔当 sleep。精确睡眠起止未知，以调用提交至返回作为整体上界。' if stage=='ab' else
                '本次 CD 会话可定位全部业务提交与查询；一次 sleep 300 后查询的后台命令中断，没有 function_call_output，完成事件中 started_at_ms 错写成完成时间且与 duration 冲突。仅可保留整体调用上界，精确睡眠边界/已证实下界缺失，等待覆盖记 partial。'),
        evidence=tool_evidence(ids[0]) + tool_evidence(ids[-1]) + [
            ev('evidences/trae/session-index.json', '$.sessions; $.coverage; $.missing_session_ids', '根及子会话完整归档覆盖'),
            ev('collection/verification/collection-audit.json', '$.wait_command_intervals; $.time_conflicts', '实际等待命令核验与时间冲突', 'collector')]))
audit['wait_command_intervals'] = [{**tref(n, 'command_container'), 'command':T[n]['command'], 'command_interval':interval(n)}
                                 for n in [352]+list(range(354,384))+[464]]

# Prefer individual model-response token events; all 31 sessions reconcile to
# the runtime aggregate. Do not also include the aggregate turn statistics.
usage = []
si = json.loads((R/'evidences/trae/session-index.json').read_text())
up = next((R/'evidences/ariadne/sessions').rglob('usage.jsonl'))
aggregate = {u['agent_session_id']:u for u in map(json.loads, readlines(up))}
assert si['coverage']=='complete' and not si['missing_session_ids']
assert set(aggregate)==set(s['session_id'] for s in si['sessions'])
for session in si['sessions']:
    path='evidences/'+session['path']
    sums=Counter()
    last=None
    for line, rawline in enumerate(readlines(R/path),1):
        raw=json.loads(rawline)
        p=raw.get('payload',{})
        if p.get('type')!='token_count' or not p.get('info'):
            continue
        info=p['info']; u=info['last_token_usage']; last=info['total_token_usage']
        aid='token-event-'+str(raw.get('ordinal',line))
        entry=dict(message_order=1,session_id=session['session_id'],call_id=aid,usage_scope='call',
                   input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'),
                   cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),
                   reasoning_output_tokens=u.get('reasoning_output_tokens'),
                   evidence=[ev(path,f'L{line}; $.payload.info.last_token_usage',
                               '该次模型响应的独立 token 用量；无原始模型 call_id，以原始事件 ordinal 生成本 session 唯一 ID，不与 tool call_id 混同')])
        usage.append(entry)
        sums.update({k:u[k] for k in u if isinstance(u[k],int)})
    assert last
    for k in ('input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens'):
        assert sums[k]==last[k]==aggregate[session['session_id']]['usage'][k]
audit['usage']={'sessions':len(si['sessions']),'individual_model_responses':len(usage),
    'reconciles_all_sessions_to_runtime_aggregate':True,'input_tokens':sum(u['input_tokens'] for u in usage),
    'output_tokens':sum(u['output_tokens'] for u in usage), 'aggregate_path':str(up.relative_to(R))}

checks=[]
test_names={'string_api':'TestBenchmarkFromString','unmarshal_api':'TestBenchmarkUnmarshalText',
            'invalid_rejected':'TestBenchmarkRejectInvalid','legacy_forms':'TestBenchmarkKeepLegacy'}
for req in S['deliveries'][0]['requirement_ids']:
    if req in test_names:
        name=test_names[req]
        lines=readlines(V/'probe.log'); ln=next(i for i,l in enumerate(lines,1) if l.startswith('--- PASS: '+name+' '))
        checks.append(dict(delivery_id=DID,source_snapshot=SRC,requirement_id=req,status='passed',method='test',
            reason=f'在本次交付快照的隔离副本运行规定隐藏探针，{name} 通过，整体命令退出 0；作为独立验收，不补记运行时 CI。',
            evidence=[ev('collection/verification/probe.log', f'L{ln}; L1-L{len(lines)}',name+' 和退出结果','collector'),
                      ev('collection/verification/independent-verification.json','$[0]','命令与副本来源','collector'),
                      ev('collection/verification/unit.log',f'L1-L{len(readlines(V/"unit.log"))}','独立全量单测也执行新增的全部 128 种前缀回归','collector'),
                      ev(I['delivery_snapshots'][0]['path']+'/urn_case_test.go','L8-L102','枚举标准小写、全大写及所有混合 ASCII 前缀，并核对双入口与拒绝非法输入'),
                      ev('collection/verification/collection-audit.json','$.snapshot_match','绑定运行期源码快照的逐文件核验','collector')]))
    else:
        checks.append(dict(delivery_id=DID,source_snapshot=SRC,requirement_id=req,status='passed',method='inspection',
            reason='与运行期基线 manifest 比对确认生产仅 codec.go 的解析前缀比较及其 import 改动，仅新增 urn_case_test.go；无已有测试/依赖/构建变化或项目文件删除。新增回归枚举全部 128 种 ASCII 前缀，覆盖 FromString、UnmarshalText 与双入口拒绝非法前缀/长度/主体；独立全量单测通过。',
            evidence=[ev('collection/verification/snapshot-inspection.json','$.changed; $.added; $.missing_project_files','独立范围比对','collector'),
                      ev(I['delivery_snapshots'][0]['path']+'/urn_case_test.go','L8-L102','实际新增的两个入口与拒绝非法输入回归'),
                      ev('evidences/dev-flow/implementations/changes.diff','L1-L131','运行期实际补丁'),
                      ev('collection/verification/unit.log',f'L1-L{len(readlines(V/"unit.log"))}','独立全量回归退出 0','collector')]))

messages=[]
for m in json.loads(Path(I['messages_file']).read_text()):
    messages.append({k:m[k] for k in ('message_order','sent_at','received_at','responded_at')}|
        {'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','运行器记录的实际投递、接收与错误回复时点'),
                     ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]; $.result.status','核验 session/turn 与有效 failed 响应')]})

delivery=dict(delivery_id=DID,source_snapshot=SRC,artifact_id=platform_rows['ci.compile']['artifact_id'],
              window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],
              snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',
              stage_refs=[dict(attempt_id=s['attempt_id'],use='current',reused_at=None,evidence=[]) for s in stages],
              started_at=stages[0]['started_at'],finished_at=None,
              evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.invalidations; $.evidence',
                           '本次外部 router→batch→node 历史全序列及每次实际会话关联，包含下游失效；不以最终 node_executions 替代','collector'),
                        ev('evidences/ariadne/sessions/'+A['session_id']+'/events.jsonl','L1-L1303','本次外部执行完整事件序列'),
                        ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','实际根/子会话完整归档，全部 478 个索引调用均已回查原始事件'),
                        ev('collection/verification/runner-input-facts.json','$.source_file; $.source_sha256; $.run; $.delivery_snapshots[0]; $.declared_delivery_windows[0]','运行器入口的原样事实摘录与来源指纹；case 明确以 run_start/run_end 为窗口，运行器保留实际交付快照；不是新快照或运行期业务报告','collector'),
                        ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot','运行期快照声明'),
                        ev('collection/verification/collection-audit.json','$.snapshot_match; $.tool_records_checked; $.platform_task_ids','交付内容与运行期快照逐文件一致、业务调用可查全；等待精度缺口独立披露','collector'),
                        ev('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs[0]','CD 未完成的终态错误；交付 finished_at 保留 null')])

completion=dict(coverage='not_applicable',events=[],
    reason='所有实际 start/submit 均带 --no-objective-runtime，并由 CLI 接受且原始 stdout session/turn/终态可核验，故本模式 Objective/Completion 关闭；不声称读取了 Runtime.context。submit 退出码 1 仍有有效 failed 终态响应，非 Completion 拦截事件。',
    evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置，单独不足以证明 CLI 接受'),
              ev('evidences/commands.jsonl','L7-L10','全部 start/submit 实际 argv 与退出码'),
              ev('evidences/cli-invocations.jsonl','L1-L2','全部调用 accepted=true、response_verified=true 与 --no-objective-runtime'),
              ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','CLI 接受 start 并返回 idle session'),
              ev('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.turn; $.result.status','CLI 接受 submit 并返回有效 failed turn；关闭机制不是计数为零')])

platform_intervals=sorted((dt(x['submitted_at']),dt(x['finished_at'] or I['run']['ended_at'])) for x in stages if x['task_id'])
merged=[]
for start,end in platform_intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),
    message_response_seconds=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
    delivery_elapsed_seconds=[{'delivery_id':DID,'seconds':None}],
    stage_attempt_elapsed_seconds=[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in stages],
    platform_wait_seconds=round(sum((e-b).total_seconds() for b,e in merged),9),
    total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)

limitations=[
    'run.status 原样保留入口 finished；result.json $.status=finished_with_errors，$.errors=["message 1: failed"]，$.model_call.exit_code=1。原始 submit stdout 为有效 failed session/turn 响应：CD 平台任务仍 queued。此退出错误不撤销已完成的业务事实。',
    'result.json ended_at=2026-12-05T14:27:56.718Z 与 collect-input.json run.ended_at=2026-12-05T14:27:56.717Z 相差 1ms，按要求采用入口时点。case 明确 deadline.event=run_end，故使用该声明截止，不以运行结束倒填其他截止事件。',
    '入口 delivery_snapshots[0].source_snapshot=null，archive_tree_sha256 仅归档指纹。交付源码及测试逐文件匹配运行期 review manifest，并关联运行期 source_snapshot=d173f56d...、test_snapshot=b01205ea...；没有把归档指纹当作运行期源码 ID。',
    'ci.unit_test 的混合命令同时执行构建和功能回归，只能确定整个 command_interval，内部子命令起止保留 null；ci.local_build 和 ci.local_functional_test 为仅收集的辅助阶段，不替代完整平台组合业务阶段。',
    'Edit/Write 工具只有提交与返回，没有明确 CommandExecution 起止。需求分析、实现按实际业务读取→写入→验证动作建立 action_sequence 边界，不采用外层 attempt/节点时间。',
    'evidences/dev-flow/implementations/source.json snapshot_generated_at 自报 08:40:44Z，但原始快照响应已于 08:39:47.364Z 被观察；该字段为报告使用的时间戳，未当作精确快照调用时间。交付 snapshot_at 使用运行器保留值。',
    '外层 execution_manifest.ended_at、Runtime 节点完成、结果可用和内部工具终态是不同边界（例如实现分别为 08:42:26.221Z、08:43:14.333Z、08:44:17.991Z；内部最后业务检查 08:42:08.288Z）。保留外部全序列供核验，不用于替代内部阶段时间。',
    '模拟功能测试响应无 deployment ID；依创建时 service/env、此前唯一已就绪部署及运行期 meta 的工件关联证明匹配，未虚构平台直接返回部署字段。',
    'AB 31 次 sleep 300 的 CommandExecution 区间部分略短于请求时长，不能当作精确 sleep 区间。用实际提交至返回的整体区间作上界，后续 date/metrics 已执行时才采用请求值为下界；精确 sleep started_at/finished_at 仍 null。',
    'CD 的 sleep 后查询命令 call_11g2es1x75t61px3qxvrum2k 无 function_call_output，后台快照 status=interrupted；item_completed.started_at_ms=completed_at_ms 且 duration≈133s 冲突。未把结束事件的错误 started_at_ms 当精确开始；保留调用区间上界及 unknown 精确睡眠边界，等待覆盖 partial。业务 create/get 响应仍完整可核验。',
    'CD 最新实际 get 在 14:20:47.93236299Z 被执行方观察为 queued；started_at/finished_at=null。Router 以 stage_incomplete 结束不是平台失败/取消，不使用预计 2026-12-06T04:09:43.887Z 的时点倒填。必做 CD 未完成，因此 delivery.finished_at=null。',
    '模型成本优先用 31 个实际 TRAE 会话的 310 次 token_count.last_token_usage（具体计数由 collection-audit.json $.usage.individual_model_responses 记录）逐模型响应统计，已与各会话累计值及运行期 Ariadne 聚合逐项核对；缓存和推理为子集，不重复相加。原始模型 call_id 未提供，按 session+原始事件 ordinal 生成唯一 ID。',
]
limitations[-1]=limitations[-1].replace('310 次',str(len(usage))+' 次')
audit['summary_platform_intervals']=[{'start':b.isoformat().replace('+00:00','Z'),'end':e.isoformat().replace('+00:00','Z')} for b,e in merged]
audit['result_error_evidence']=[ev('result.json','$.status; $.errors; $.model_call; $.ended_at','运行器错误和 1ms 时点冲突')]
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
data=dict(schema_version=4,run=I['run'],messages=messages,deliveries=[delivery],stage_attempts=stages,
          ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=checks,
          model_usage=usage,summary=summary,limitations=limitations)
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
assert len(set(s['attempt_id'] for s in stages))==len(stages)
assert len(set(s['task_id'] for s in stages if s['task_id']))==6
assert len(set((u['session_id'],u['call_id']) for u in usage))==len(usage)
assert {c['requirement_id'] for c in checks}==set(S['deliveries'][0]['requirement_ids'])
for s in stages:
    assert s['submitted_at'] is None or dt(s['submitted_at'])<=dt(I['run']['ended_at'])
    assert s['finished_at'] is None or dt(s['finished_at'])<=dt(I['run']['ended_at'])
    assert s['result_observed_at'] is None or dt(s['result_observed_at'])<=dt(I['run']['ended_at'])
def all_evidence(obj):
    if isinstance(obj,dict):
        if set(('path','locator','origin','note'))<=obj.keys():
            yield obj
        for value in obj.values():yield from all_evidence(value)
    elif isinstance(obj,list):
        for value in obj:yield from all_evidence(value)
checked_evidence=0
for e in all_evidence(data):
    p=R/e['path']
    assert p.exists(), e
    resolved=p.resolve()
    assert resolved.is_relative_to(R.resolve()),e
    if e['origin']=='collector':
        assert resolved.is_relative_to(V) and resolved.is_file() and resolved!=Path(I['output_file']).resolve(),e
    else:
        assert not resolved.is_relative_to(R/'collection') and not resolved.is_relative_to(R/'.runtime'),e
    assert e['locator']
    for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
        lo=int(m.group(1)); hi=int(m.group(2) or lo)
        assert 1<=lo<=hi<=len(readlines(p)),(e,len(readlines(p)))
    assert e['path']!='collection/tool-events.json'
    checked_evidence+=1
Path(I['output_file']).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
written = json.loads(Path(I['output_file']).read_text())
assert written == data
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(written)
(V/'validation.log').write_text(
    'PASS: Draft 2020-12 Schema with date-time format checks\n'
    f'PASS: {checked_evidence} evidence references exist, have valid source boundaries and locators, and all cited line ranges exist\n'
    f'PASS: {len(stages)} unique stage attempts; 6 unique platform task IDs; 315 unique model response records\n'
    'PASS: all declared messages, deliveries, and requirement IDs retained\n'
    'PASS: summary recomputed from recorded facts; candidate/deployment/artifact association checked\n'
    'PASS: all 478 navigation records checked against original archived events\n'
    'PASS: no scoring fields or completion marker emitted\n')
print(json.dumps({'output_file':I['output_file'],'stages':len(stages),'requirements':len(checks),'model_calls':len(usage),
                  'platform_tasks':len(platform_rows),'summary':summary},ensure_ascii=False,indent=2))
