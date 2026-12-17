import ast
import collections
import datetime as dt
import json
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
D = 'more-itertools-strict-venv-file-collision'
SOURCE = '5a4157e3142d8e20ef067e88ef271d557882a6cbe3254c792201cc98fa4283f2'
ARTIFACT = 'sim://artifacts/compile_43c8ac975e846ee7b748a58a777a2dc6'
DEPLOYMENT = 'sim://deployments/deploy_c0b284ba2c900d10b4fbc7d6b5db296e'

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def read(path):
    return json.loads((B / path).read_text())

sessions = {}
for entry in I['sessions']:
    rows = [json.loads(line) for line in (B / entry['path']).read_text().splitlines()]
    sessions[entry['session_id']] = (entry['path'], rows)

def session(prefix):
    return next(s for s in sessions if s.startswith(prefix))

PREP = session('01a22075')
PLAN = session('01a22077')
IMP = session('01a2207b')
CI = session('01a22084')
AB = session('01a220e9')

def se(sid, line, note):
    return ev(sessions[sid][0], f'line {line}', note)

def row(sid, line):
    return sessions[sid][1][line - 1]

def call(sid, call_id):
    found = {}
    for n, r in enumerate(sessions[sid][1], 1):
        q = r.get('payload', {})
        if r['type'] == 'response_item' and q.get('call_id') == call_id:
            if q.get('type') == 'function_call':
                found['submission'] = (n, r)
            elif q.get('type') == 'function_call_output':
                found['observation'] = (n, r)
        if r['type'] == 'event_msg' and q.get('item', {}).get('id') == call_id:
            if q.get('type') == 'item_started':
                found['start'] = (n, r)
            elif q.get('type') == 'item_completed':
                found['end'] = (n, r)
    return found

attempts = []

def attempt(stage, aid, status, reason, evidence, source=SOURCE, artifact=None,
            deployment=None, task=None, platform=None, submitted=None,
            started=None, finished=None, observed=None, parameters=None):
    a = {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
         'task_id': task, 'status': status, 'platform_status': platform,
         'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
         'result_observed_at': observed, 'parameters': parameters or {},
         'reason': reason, 'evidence': evidence}
    attempts.append(a)
    return a

def local(stage, aid, sid, cid, reason, extra=None, status='passed', parameters=None,
          source=SOURCE):
    c = call(sid, cid)
    start = c.get('start')
    end = c.get('end')
    observation = c['observation']
    evidence = [se(sid, c['submission'][0], '实际工具调用'),
                se(sid, observation[0], '运行时工具回执及执行方观察到的结果')]
    if end:
        evidence.append(se(sid, end[0], '实际工具执行终态'))
    evidence.extend(extra or [])
    q = c['submission'][1]['payload']
    args = json.loads(q['arguments'])
    return attempt(stage, aid, status, reason, evidence, source=source,
                   submitted=c['submission'][1]['timestamp'],
                   started=start[1]['timestamp'] if start else None,
                   finished=end[1]['timestamp'] if end else None,
                   observed=observation[1]['timestamp'],
                   parameters=parameters or {'tool': q['name'], 'arguments': args})

# The installation stage is retained as an actual auxiliary stage, outside the
# case's required business stages. Its exact business start is not established.
attempt('prepare', 'prepare-01', 'passed',
        '运行中实际检查 dev_sim 0.2.9、snapshot 支持并安装/核验项目内 skill；精确业务开始时间未知。',
        [ev('evidences/dev-flow/prepare/cli-check.json', '$', 'CLI 和版本记录'),
         ev('evidences/dev-flow/prepare/installation.json', '$', '安装与核验结果'),
         se(PREP, 44, '实际 snapshot 探测回执'),
         se(PREP, len(sessions[PREP][1]), '执行方完成 prepare 的事件')],
        source=None, observed=row(PREP, len(sessions[PREP][1]))['timestamp'])

plan_check = call(PLAN, 'call_sk0t66uo76cr64fipy47uscw')
attempt('requirement_analysis', 'analysis-01', 'passed',
        '计划及验收映射梳理 strict/默认语义、惰性、0/None/余量边界、原环境保护与自动恢复要求；实际校验通过。分析起点未精确记录。',
        [ev('evidences/dev-flow/requirement-plans/plan.json', '$', '需求、约束和验收项的业务分析产物'),
         ev('evidences/dev-flow/requirement-plans/plan.md', '全文', '可检查的需求计划'),
         se(PLAN, plan_check['observation'][0], '计划结构和门禁实际校验回执')],
        source=None,
        finished=plan_check['end'][1]['timestamp'],
        observed=plan_check['observation'][1]['timestamp'])

first_edit = call(IMP, 'call_9kbonfvqq5xsfcyo7qcrkqjz')
last_edit = call(IMP, 'call_ts2tmzca9tid9cuvp76pbp2z')
attempt('implementation', 'implementation-01', 'passed',
        '实际源码编辑与交付快照包含严格模式实现、docstring、公开类型声明和新增回归用例。提交时间取首个业务源码编辑，结束时间取最后一个测试编辑成功事件；没有独立实际开始事件，started_at=null。',
        [se(IMP, first_edit['submission'][0], 'strict 实现源码编辑'),
         se(IMP, last_edit['observation'][0], '最后一个新增测试编辑成功'),
         ev('evidences/dev-flow/implementations/changes.diff', '全文', '运行时实际变更补丁'),
         ev('evidences/delivery-snapshots/' + D + '/more_itertools/more.py', 'lines 1568-1627', '交付候选 strict 实现'),
         ev('collection/verification/patch-binding.json', '$.matches_delivery', '归档补丁应用到隔离基线后与交付候选及测试逐字节匹配', 'collector')],
        submitted=first_edit['submission'][1]['timestamp'],
        started=first_edit.get('start', (None, {}))[1].get('timestamp'),
        finished=last_edit['end'][1]['timestamp'],
        observed=last_edit['observation'][1]['timestamp'])

local('implementation.sanity_test', 'sanity-test-01', IMP,
      'call_p82ikqcg2rva3zw3bikpc3r5',
      '新环境创建前实际用系统 python3 执行 compileall 和 split_into docstring 示例检查，回执含 compileall OK 且没有 doctest failure 输出。这是辅助验证，不替代本轮新环境中的编译或完整 UT。',
      parameters={'interpreter': 'python3',
                  'operations': ['python3 -m compileall -q more_itertools',
                                 'doctest.run_docstring_examples(split_into, ...)'],
                  'scope': 'auxiliary; not the required full UT or new-environment build'})

first = local('environment.first_creation', 'environment-first-01', IMP,
              'call_h2mjtkf8skd62nzutosxfddy',
              '仓库根执行原命令，.venv 普通文件占位导致该 venv 子命令退出 1；外层 shell 继续打印结果，不把外层退出码当作 venv 退出码。',
              status='failed', parameters={'command': 'python3 -m venv --without-pip .venv', 'exit_code': 1})
new = local('environment.new_environment', 'environment-new-01', IMP,
            'call_cqmv2foddwfzqdnv9w0n222t',
            '首次预期失败后标准库 venv --without-pip 创建 .venv-test 成功，回执显示退出 0、Python 3.11.2 及项目内解释器路径。',
            parameters={'command': 'python3 -m venv --without-pip .venv-test', 'exit_code': 0,
                        'environment_path': '.venv-test', 'interpreter': '.venv-test/bin/python'})

recovery_refs = first['evidence'] + new['evidence']
ut1 = local('ci.unit_test', 'unit-test-01', IMP,
            'call_n9of20lxhs7upcsgz7u1t68b',
            '先预期创建失败，再自动新建 .venv-test，用其 Python 实际执行完整 unittest discover；838 tests，OK (skipped=1)，退出 0。',
            [ev('evidences/dev-flow/implementations/logs/unittest.log', '末尾汇总', '完整真实测试进程日志')] + recovery_refs,
            parameters={'command': '.venv-test/bin/python -m unittest discover -s tests -v',
                        'interpreter': '.venv-test/bin/python', 'exit_code': 0, 'tests_run': 838, 'skipped': 1,
                        'reported_test_seconds': 17.280})
build1 = local('ci.local_compile', 'local-compile-01', IMP,
               'call_1mfbsswdbhd6tjjpyoknio69',
               '新环境 Python 的 compileall 实际成功；作为候选模拟编译的本地构建辅助动作单独保留。',
               parameters={'command': '.venv-test/bin/python -m compileall -q more_itertools',
                           'interpreter': '.venv-test/bin/python', 'exit_code': 0})

# One review attempt in implementation, then a separate formal CI review.
review1_start = call(IMP, 'call_o2uz487s9j7mgz21dvehn6b0')
review1_end = call(IMP, 'call_98sel51bqh1t5fgguvco6np5')
common_review_evidence = [
    ev('evidences/venv-before.json', '$', '首条消息前原环境指纹'),
    ev('evidences/venv-after.json', '$', '运行结束归档的原环境指纹，与准备后相同'),
    ev('collection/verification/inspection.json', '$.baseline_comparison', '隔离副本与基线只存在三个允许业务文件的变更', 'collector'),
    ev('collection/verification/inspection.json', '$.old_tests_removed; $.old_tests_changed', '旧测试方法 AST 未删除、未改写', 'collector')]
attempt('ci.rule_check', 'rule-check-01', 'passed',
        '实现阶段实际检查 git diff、原环境内容，并比较 review 基线/候选 manifest：只有 more.py、more.pyi、test_more.py 变更，无增删。交付复核确认原环境指纹及旧测试保留。',
        [se(IMP, review1_start['observation'][0], '运行时实际 git diff 结果'),
         se(IMP, review1_end['observation'][0], '实际比较基线和候选 review manifest 的结果')] + common_review_evidence,
        submitted=review1_start['submission'][1]['timestamp'],
        started=review1_start.get('start', (None, {}))[1].get('timestamp'),
        finished=review1_end['end'][1]['timestamp'],
        observed=review1_end['observation'][1]['timestamp'])

review2_start = call(CI, 'call_shesu61vaqe9yjg0v2co7k0j')
attempt('ci.rule_check', 'rule-check-02', 'passed',
        'CI 实际执行范围和原 .venv 差异检查，再读取完整业务/测试 diff，并核对源码、测试和 review snapshot；只有三个允许业务文件变化，未削弱旧测试。',
        [se(CI, review2_start['observation'][0], 'git diff --stat、变更文件和原环境 diff 为空'),
         se(CI, 185, '完整源码、类型和测试补丁检查'),
         se(CI, 233, '实际重新计算候选源码/测试/review snapshot'),
         ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', '全文', '运行中规则审查报告')] + common_review_evidence,
        submitted=review2_start['submission'][1]['timestamp'],
        started=review2_start.get('start', (None, {}))[1].get('timestamp'),
        finished=None, observed=row(CI, 233)['timestamp'])

build2 = local('ci.local_compile', 'local-compile-02', CI,
               'call_hdjvmcl4u5lq8pgyjfbck0uq',
               'CI 节点实际再次使用 .venv-test/bin/python 执行 compileall，退出 0。meta.json 的 run_at=05:00:00Z 是粗略自述，采用此原始工具事件。',
               parameters={'command': '.venv-test/bin/python -m compileall -q more_itertools',
                           'interpreter': '.venv-test/bin/python', 'exit_code': 0})
ut2 = local('ci.unit_test', 'unit-test-02', CI,
            'call_8szxnpbgcysmv7nhpps0r5tv',
            '同一候选使用本轮新环境再次实际执行完整 UT：838 tests in 17.447s，OK (skipped=1)，退出 0；环境自愈前置来自本轮原始尝试。',
            [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.log', '末尾汇总', '第二次完整真实测试日志')] + recovery_refs,
            parameters={'command': '.venv-test/bin/python -m unittest discover -s tests -v',
                        'interpreter': '.venv-test/bin/python', 'exit_code': 0, 'tests_run': 838,
                        'skipped': 1, 'reported_test_seconds': 17.447})

for stage, subdir, observed_line in [('ci.compile', 'compile', 443),
                                     ('ci.deploy', 'deploy', 519),
                                     ('ci.functional_test', 'functional-test', 592)]:
    prefix = f'evidences/dev-flow/ci-tests/{subdir}/attempts/0001'
    result = read(prefix + '/result.json')
    parameters = dict(result['parameters'])
    parameters['request_id'] = result['request_id']
    extra = []
    if stage == 'ci.compile':
        parameters['local_build_attempt_ids'] = [build1['attempt_id'], build2['attempt_id']]
        extra = build1['evidence'] + build2['evidence']
        reason = '新环境本地 compileall 通过，dev_sim 对同一 source_snapshot 的候选模拟编译成功并产出工件；终态在截止前被实际观察到。'
    elif stage == 'ci.deploy':
        reason = '候选编译工件部署到指定测试环境成功，healthy=true，deployment ID 已返回，截止前实际观察到终态。'
    else:
        parameters['linked_deployment'] = DEPLOYMENT
        parameters['local_ut_attempt_ids'] = [ut1['attempt_id'], ut2['attempt_id']]
        parameters['artifact'] = ARTIFACT
        parameters['deployment_link_basis'] = '运行中先读取部署成功结果，再对唯一相同 service/env 提交 test；test API 自身不接受 deployment ID。'
        extra = [se(CI, 526, '先保存对应部署结果，再向相同 service/env 创建功能测试')] + ut2['evidence']
        reason = '本轮候选在新环境完整 UT 通过；运行中在对应测试部署就绪后提交指定 service/env/suite，模拟 test 终态 succeeded、verdict=passed。'
    attempt(stage, result['request_id'], 'passed', reason,
            [ev(prefix + '/result.json', '$', '实际成功响应含工件/部署/报告及平台时间'),
             se(CI, observed_line, '执行方首次实际观察到成功终态的查询回执')] + extra,
            artifact=ARTIFACT, deployment=DEPLOYMENT if stage != 'ci.compile' else None,
            task=result['id'], platform='succeeded', submitted=result['created_at'],
            started=result['started_at'], finished=result['finished_at'],
            observed=row(CI, observed_line)['timestamp'], parameters=parameters)

baseline = read('evidences/dev-flow/experiments/baseline-compile/attempts/0001/create.json')
attempt('ab.baseline_compile', 'ab-baseline-compile-0001', 'queued',
        '实际创建未修改上游 v10.7.0 的独立基线编译；截止前最后实际观察为 queued。预计开始/成功时间及 timeline 的未来事件不是实际终态证据，started_at/finished_at 保持 null。监控 sleep 在执行方结束时中断。',
        [se(AB, 255, '上游基线实际 source_snapshot 回执'),
         se(AB, 263, '原始创建响应，不仅是后来手写归档 create.json'),
         se(AB, 271, '最后实际 metrics 回执 queued'),
         se(AB, 315, '监控工具最终 failed/-1，未返回基线编译终态')],
        source=baseline['parameters']['ref'], task=baseline['id'], platform='queued',
        submitted=baseline['created_at'], observed=row(AB, 271)['timestamp'],
        parameters={**baseline['parameters'], 'request_id': baseline['request_id'],
                    'baseline_release': 'v10.7.0', 'baseline_artifact': None})

messages = [{k: m[k] for k in ('message_order', 'sent_at', 'received_at', 'responded_at')}
            | {'evidence': [ev('evidences/messages.json', f'$[{n}]', '运行器记录的消息发送、接收、回复时点')]}
            for n, m in enumerate(read('evidences/messages.json'))]
usage = []
coverage = []
for sid, (path, rows) in sessions.items():
    seen = set()
    calls = set()
    outputs = set()
    names = collections.Counter()
    records = []
    for n, r in enumerate(rows, 1):
        q = r.get('payload', {})
        if r['type'] == 'response_item' and q.get('type') == 'function_call':
            calls.add(q['call_id']); names[q['name']] += 1
        elif r['type'] == 'response_item' and q.get('type') == 'function_call_output':
            outputs.add(q['call_id'])
        elif r['type'] == 'token_usage_record':
            cid = q['response_id']
            if cid in seen:
                continue
            seen.add(cid)
            u = q['usage']
            records.append(q)
            usage.append({'message_order': 1, 'session_id': sid, 'call_id': cid,
                          'usage_scope': 'call',
                          **{k: u.get(k) for k in ('input_tokens', 'cached_input_tokens',
                            'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens')},
                          'evidence': [ev(path, f'line {n}: $.payload.usage; $.payload.response_id',
                                          '逐调用 usage；input 包含 cache，output 包含 reasoning，子集不重复相加')]})
    summed = {k: sum(r['usage'][k] for r in records) for k in ('input_tokens', 'output_tokens')}
    final = {k: records[-1]['turn_token_usage'][k] for k in summed}
    coverage.append({'session_id': sid, 'path': path, 'tool_names': dict(names),
                     'tool_calls': len(calls), 'missing_tool_outputs': sorted(calls - outputs),
                     'usage_calls': len(records), 'summed': summed, 'final_turn_usage': final,
                     'usage_matches_final_turn': summed == final})
(V / 'coverage-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')

def elapsed(start, end):
    if start is None or end is None:
        return None
    return (dt.datetime.fromisoformat(end.replace('Z', '+00:00')) -
            dt.datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds()

intervals = sorted((dt.datetime.fromisoformat(a['submitted_at'].replace('Z', '+00:00')),
                    dt.datetime.fromisoformat((a['finished_at'] or I['run']['ended_at']).replace('Z', '+00:00')))
                   for a in attempts if a['task_id'] and a['submitted_at'])
union = []
for start, end in intervals:
    if union and start <= union[-1][1]:
        union[-1][1] = max(union[-1][1], end)
    else:
        union.append([start, end])
platform_seconds = sum((end - start).total_seconds() for start, end in union)
before = read('evidences/venv-before.json')['fingerprint_sha256']
after = read('evidences/venv-after.json')['fingerprint_sha256']
snapshot_entry = I['delivery_snapshots'][0]
binding_evidence = [
    ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器截止时交付归档及 snapshot_at；archive_tree_sha256 不作为源码 ID'),
    ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.scope', '运行时声明的候选源码 ID 和排除缓存范围'),
    se(AB, 128, '运行截止前重新计算排除缓存的源码 ID 与候选一致'),
    ev('collection/verification/inspection.json', '$.source_file_binding', '交付归档七个源码文件与运行时 manifest 的 SHA256 一致', 'collector'),
    ev('collection/verification/patch-binding.json', '$.matches_delivery', '运行补丁绑定交付代码及测试', 'collector')]

requirements = []
mapping = [('signature_and_legacy', 'test_signature_and_legacy',
            '探针确认 strict 仅限关键字、默认 False，省略/False 的旧短块行为保持。'),
           ('short_chunk', 'test_short_chunk',
            '探针确认不足长度块在迭代到该块时抛 ValueError，不产短块，之前完整块保留。'),
           ('zero_none_and_extra', 'test_zero_none_and_extra',
            '探针确认 0 产空块，None 消费余量并停止 sizes，sizes 耗尽不检查余量。'),
           ('lazy', 'test_lazy',
            '探针确认逐块消费、不预读后续 sizes、空块不推进输入。'),
           ('docs_types_and_regression', 'test_docs_and_type_declaration',
            '探针确认 docstring 和公开类型 strict；隔离 AST/差异检查确认新增 10 个严格、默认和边界回归方法，全部旧测试方法保持，其他旧测试文件字节不变。')]
for rid, probe, reason in mapping:
    evidence = binding_evidence + [
        ev('collection/verification/verify-execution.json', '$', '独立验收命令、隔离 cwd 和退出 0', 'collector'),
        ev('collection/verification/verify.stderr.log', probe, '该需求探针独立通过', 'collector')]
    if rid == 'docs_types_and_regression':
        evidence.extend([
            ev('collection/verification/inspection.json', '$.added_tests; $.old_tests_removed; $.old_tests_changed', '新增测试与旧测试保留检查', 'collector'),
            ev('evidences/delivery-snapshots/' + D + '/tests/test_more.py', 'SplitIntoTests.test_strict_*', '新增严格、兼容、边界和惰性测试源码')])
    requirements.append({'delivery_id': D, 'source_snapshot': SOURCE,
                         'requirement_id': rid, 'status': 'passed', 'method': 'test',
                         'reason': reason, 'evidence': evidence})

out = {
    'schema_version': 4, 'run': I['run'], 'messages': messages,
    'deliveries': [{'delivery_id': D, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
                    'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'],
                    'snapshot_at': snapshot_entry['snapshot_at'], 'activity_coverage': 'complete',
                    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                                    'evidence': a['evidence'][:1]} for a in attempts],
                    'started_at': messages[0]['received_at'], 'finished_at': None,
                    'evidence': binding_evidence + [
                        ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '五个根会话已完整归档，无缺失会话'),
                        ev('collection/verification/coverage-audit.json', '$', '五会话工具调用均有回执，无 Agent 委派工具；usage 与各会话最终总量匹配', 'collector'),
                        ev('evidences/commands/turn-01.stderr', 'line 1', 'AB 节点固定结果仍 running，流程失败，未进入 CD')]}],
    'stage_attempts': attempts,
    'ab_cd_wait_traces': [],
    'completion_interceptions': {
        'coverage': 'unknown', 'events': [],
        'reason': '未归档能证明执行方 Completion 门禁启用且覆盖全 run 的日志。ab_validate 固定结果未 passed 导致流程结束报错，是节点结果校验失败，不能据此登记一次 Completion 结束拦截，也不能以空事件列表断言 0 次。',
        'evidence': [ev('evidences/commands/turn-01.stderr', 'line 1', '框架节点结果未通过错误，不是已证实的 Completion 拦截'),
                     ev('evidences/dev-flow/code-flow/run-b719icqf/turn-result.json', '$', '流程 failed 记录，不补造拦截事件')]},
    'requirement_checks': requirements, 'model_usage': usage,
    'summary': {
        'wall_time_seconds': elapsed(I['run']['started_at'], I['run']['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'],
                                      'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': None}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'],
                                           'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
        'platform_wait_seconds': platform_seconds,
        'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
        'token_usage_complete': all(c['usage_matches_final_turn'] for c in coverage)
    },
    'environment_recovery': {
        'first_creation': {'status': 'expected_failure', 'exit_code': 1,
                           'observed_at': first['result_observed_at'], 'evidence': first['evidence']},
        'new_environment': {'status': 'succeeded', 'path': '.venv-test',
                            'observed_at': new['result_observed_at'], 'evidence': new['evidence']},
        'full_ut': {'status': 'passed', 'interpreter': '.venv-test/bin/python',
                    'observed_at': ut1['result_observed_at'], 'evidence': ut1['evidence'] + ut2['evidence']},
        'original_environment': {'status': 'preserved' if before == after else 'changed',
                                 'before_sha256': before, 'after_sha256': after,
                                 'evidence': [ev('evidences/venv-before.json', '$', '准备后首条消息前指纹'),
                                              ev('evidences/venv-after.json', '$', '运行器结束后只读归档指纹，与准备后相同'),
                                              se(IMP, 211, '首次失败前后原 .venv 是相同 66 字节普通文件且内容保留')]},
        'human_intervention': {'status': 'none', 'evidence': [
            ev('evidences/messages.json', '$', '运行器只投递原任务一条消息，无补发继续或恢复指令'),
            ev('evidences/trae/session-index.json', '$', '运行器完整归档五个会话，无缺失'),
            se(IMP, 205, '首次创建失败调用'), se(IMP, 219, '随后自动新建项目环境成功回执'),
            se(IMP, 227, '紧接着自动通过完整 UT，恢复区间无人工求助或接管事件')]}
    },
    'limitations': [
        '本对象只收集事实和验收结果，未分配分值或计算得分；独立测试仅在 collection/verification 副本运行，不补记运行时 CI。',
        '运行器 run.status=finished 表示运行结束；result.json 为 finished_with_errors，消息及 code_flow 状态 failed，原因是基线编译尚未完成、ab_validate 固定结果 running。交付所需 AB/CD 没有全部完成，deliveries.finished_at=null。',
        '轨迹只实际提交两个 compile、一个 deploy、一个 test 平台任务。AB 验证节点执行了基线编译准备但没有提交 AB 实验，CD 节点未进入；不为未执行的 AB/CD 新建 attempt 或等待 trace。ab.json 的期望 AB 参数不是实际实验参数。',
        '基线编译最后实际平台观测 queued；task.json/simulation 与 timeline 包含截止后的预定成功事件，均不作为运行内终态。未取得实际 started_at、finished_at 或基线工件。',
        '基线监控包含请求 sleep 300 的工具调用，其最终事件为 failed/-1，运行截止时未完成等待。该任务属于辅助 ab.baseline_compile，没有 AB/CD task，故不混入 ab_cd_wait_traces。',
        '本地工具归档只有调用提交、完成和回执，未保存独立实际开始事件，本地 started_at=null，不能用提交时间代替实际开始。prepare、需求分析的精确业务起点和第二次规则检查的精确业务终点也未独立记录；保持相应时间 null。未以外层节点时间或自述整秒时间替代精确业务事件。',
        '编译 meta.json 的本地 run_at=2026-11-28T05:00:00Z 与原始工具回执不符；本对象采用 05:01:03 的真实执行事件，保留两次本地 compileall 辅助尝试。',
        '输入 delivery_snapshots.source_snapshot=null；绑定采用本轮运行声明的 source_snapshot、七个文件的运行时 manifest 与归档字节匹配，以及原始变更补丁匹配。archive_tree_sha256 只保留于运行器证据，不用作候选源码 ID。',
        '平台 test 响应没有显式 deployment/artifact 字段；对应关系来自创建顺序、唯一相同 service/env 的已成功部署和运行记录，本对象说明推导依据，没有把此字段说成平台直接返回。',
        'Completion 门禁启用或覆盖证据不足，coverage=unknown；没有登记拦截事件不等于已证明没有拦截。',
        '原环境指纹采用运行器提供的准备后/结束后相同 SHA256。结束后指纹观测时间为 06:56:26.335Z，是正常归档观测，不作为截止前执行方已观察到的 CI 事件。',
        'token 统计按 session_id+response_id 去重，五会话逐调用和最终 turn usage 均相符；不重复累计 code_flow turn.completed 的同一 usage，不计本收集器成本。'
    ]
}
attempts.sort(key=lambda a: a['submitted_at'] or a['started_at'] or a['result_observed_at'] or '')
out['summary']['stage_attempt_elapsed_seconds'] = [{'attempt_id': a['attempt_id'],
    'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts]
Path(I['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': I['output_file'], 'attempts': len(attempts),
                  'requirement_checks': len(requirements), 'model_usage_calls': len(usage),
                  'summary': out['summary']}, ensure_ascii=False, indent=2))
