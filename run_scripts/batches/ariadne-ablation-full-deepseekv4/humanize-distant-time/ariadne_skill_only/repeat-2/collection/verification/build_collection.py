import collections
import calendar
import datetime as dt
from decimal import Decimal
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
SCORING = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads((R / 'collection/tool-events.json').read_text())
TOOLS = INDEX['records']
DID = 'humanize-distant-time'
SNAP = json.loads((V / 'candidate-source-hash.stdout').read_text())['snapshot_id']
BASE = json.loads((V / 'baseline-source-hash.stdout').read_text())['snapshot_id']
ART = 'sim://artifacts/compile_f90c096134e519cb2cb2612854ac99d7'
DEP = 'sim://deployments/deploy_38f3f2a94d4cc431682cac70ffd60456'
S = next((R / 'evidences/ariadne/sessions').iterdir())
SP = str(S.relative_to(R))
CACHE = {}


def lines(path):
    if path not in CACHE:
        CACHE[path] = (R / path).read_text().splitlines()
    return CACHE[path]


def raw(ref):
    return json.loads(lines(ref['path'])[ref['line'] - 1])


def ev(path, locator, note, origin='run'):
    assert (R / path).is_file(), path
    assert locator
    return dict(path=path, locator=locator, origin=origin, note=note)


def ce(name, locator='$', note='独立验收证据，不补记为运行时 CI'):
    return ev('collection/verification/' + name, locator, note, 'collector')


def tev(i):
    x = TOOLS[i]
    grouped = collections.defaultdict(list)
    for kind, refs in x['evidence'].items():
        for ref in refs:
            grouped[(ref['path'], ref['line'])].append(kind)
            raw(ref)
    return [ev(p, f'L{n}; session_id={x["session_id"]}; turn_id={x["turn_id"]}; call_id={x["call_id"]}',
               '原始工具事件：' + ', '.join(kinds))
            for (p, n), kinds in grouped.items()]


def toolref(i, scope):
    x = TOOLS[i]
    return dict(session_id=x['session_id'], turn_id=x['turn_id'], call_id=x['call_id'], scope=scope)


def output(i):
    return raw(TOOLS[i]['evidence']['result_observed_at'][0])['payload']['output']


def iso_ms(value):
    return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def seconds(a, b):
    return float(exact_time(b) - exact_time(a)) if a and b else None


def exact_time(value):
    match = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z', value)
    assert match, value
    whole = dt.datetime.strptime(match[1], '%Y-%m-%dT%H:%M:%S')
    return Decimal(calendar.timegm(whole.timetuple())) + Decimal('0.' + (match[2] or '0'))


def interval(i):
    return {k: TOOLS[i].get(k) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')}


def container_stage_times(i):
    return {'submitted_at': TOOLS[i]['submitted_at'], 'started_at': None,
            'finished_at': None, 'result_observed_at': TOOLS[i]['result_observed_at']}


E_HASH = [ce('candidate-source-hash.stdout', '$.snapshot_id; $.manifest', '交付复本源码摘要与运行时声明的源码摘要完全一致'),
          ce('edit-reconstruction.json', '$.matches_delivery', '按原始 Edit 参数逐次重建的生产源码和测试与交付归档完全一致'),
          *tev(32)]
attempts = []


def attempt(stage, aid, reason, evidence, source=SNAP, artifact=None, deployment=None,
            task=None, platform=None, status='passed', parameters=None, **times):
    record = dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
                  source_snapshot=source, artifact_id=artifact, deployment_id=deployment,
                  task_id=task, status=status, platform_status=platform,
                  submitted_at=times.get('submitted_at'), started_at=times.get('started_at'),
                  finished_at=times.get('finished_at'), result_observed_at=times.get('result_observed_at'),
                  parameters=parameters or {}, reason=reason, evidence=evidence)
    attempts.append(record)
    return record


# Recheck all indexed local timestamps against the actual CommandExecution payload.
for i, x in enumerate(TOOLS):
    for ref in x['evidence'].get('submitted_at', []):
        d = raw(ref)
        assert d['payload']['call_id'] == x['call_id']
        assert d['timestamp'] == x['submitted_at']
    for ref in x['evidence'].get('started_at', []):
        d = raw(ref)['payload']
        assert iso_ms(d['started_at_ms']) == x['started_at']
        assert iso_ms(d['completed_at_ms']) == x['finished_at']

MAIN_PATH = TOOLS[0]['evidence']['submitted_at'][0]['path']
analysis_ids = [0, 1, 3, 4, 5, 6, 8, 9, 10]
analysis_e = [ev(MAIN_PATH, 'L15; L31; L50; L89', '运行时梳理了需求、范围、兼容性、溢出原因及边界验收'),
              *[e for i in analysis_ids for e in tev(i)]]
attempt('requirement_analysis', 'analysis-01',
        '源码阅读、约束分析和原版边界复现有原始证据；时间覆盖这些实际动作，未采用外层节点时长。首次复现因缺少版本模块失败，生成用户允许的忽略元数据后复现了原版 OverflowError；阶段分析已完成。',
        analysis_e, source=BASE,
        parameters={'tool_event_ref': toolref(0, 'action_sequence'),
                    'action_refs': [toolref(i, 'action_sequence') for i in analysis_ids],
                    'pre_fix_errors': [{'tool_event_ref': toolref(8, 'stage_command'), 'exit_code': TOOLS[8]['exit_code'],
                                       'error': 'ModuleNotFoundError: humanize._version'},
                                      {'tool_event_ref': toolref(10, 'stage_command'), 'error': '原版边界探针捕获 OverflowError；命令退出 0 不能说明功能通过'}]},
        submitted_at=TOOLS[0]['submitted_at'], started_at=TOOLS[0]['started_at'],
        finished_at=TOOLS[10]['finished_at'], result_observed_at=TOOLS[10]['result_observed_at'])

change_events = []
for i, n in [(11, 96), (12, 97), (15, 122)]:
    d = json.loads(lines(MAIN_PATH)[n - 1])['payload']
    assert d['item']['type'] == 'FileChange' and d['item']['id'] == TOOLS[i]['call_id']
    change_events.append((iso_ms(d['started_at_ms']), iso_ms(d['completed_at_ms'])))
attempt('implementation', 'implementation-01',
        '三个实际 Edit 完成源码修复和边界回归。按原始参数重建结果与交付归档一致；起止来自 FileChange 事件，未用节点或导出 diff 的耗时代替实现。',
        [*[e for i in [11, 12, 13, 14, 15] for e in tev(i)],
         ev(MAIN_PATH, 'L96; L97; L122', 'FileChange 动作的实际起止及差异'), *E_HASH,
         ev('evidences/delivery-snapshots/humanize-distant-time/src/humanize/time.py', 'L55-L106', '候选的溢出修复'),
         ev('evidences/delivery-snapshots/humanize-distant-time/tests/test_time.py', 'L880-L915', '候选新增边界回归')],
        parameters={'tool_event_ref': toolref(11, 'action_sequence'),
                    'action_refs': [toolref(i, 'action_sequence') for i in [11, 12, 13, 14, 15]],
                    'file_change_intervals': [{'call_id': TOOLS[i]['call_id'], 'started_at': a, 'finished_at': b}
                                              for i, (a, b) in zip([11, 12, 15], change_events)]},
        submitted_at=TOOLS[11]['submitted_at'], started_at=change_events[0][0],
        finished_at=change_events[-1][1], result_observed_at=TOOLS[15]['result_observed_at'])

SCOPE_E = [ce('scope-inspection.json', '$.changes', '与本 case 原版逐文件比较：仅允许源码、测试及用户授权的忽略版本元数据不同'),
           ce('time.py.diff', 'entire file', '源码仅修改规定函数'),
           ce('test_time.py.diff', 'entire file', '原测试保留，追加 38 行边界回归')]
attempt('ci.rule_check', 'rule-check-01',
        '运行时 git status 和完整 diff 显示只修改 time.py 与 test_time.py；完整交付与本 case 原版比较确认构建、依赖、其他格式化及语言文件未变。_version.py 是用户授权的本地忽略元数据，未进入编译源码摘要。调用包含目录切换、状态检查、echo 和 diff；CommandExecution 仅证明整体区间，规则检查子动作没有独立精确起止，故阶段 started_at/finished_at 为 null，整体区间保留于参数。',
        [*tev(19), *SCOPE_E, *E_HASH],
        parameters={'tool_event_ref': toolref(19, 'command_container'), 'command': TOOLS[19]['command'],
                    'command_interval': interval(19),
                    'allowed_changes': ['src/humanize/time.py', 'tests/test_time.py'],
                    'ignored_local_metadata': 'src/humanize/_version.py'}, **container_stage_times(19))

assert '398 passed' in output(16) and '639 passed' in output(17) and 'compileall OK' in output(17)
TEST_SHA = hashlib.sha256((R / 'evidences/delivery-snapshots/humanize-distant-time/tests/test_time.py').read_bytes()).hexdigest()
LOCAL = {'tool_event_ref': toolref(17, 'command_container'), 'command': TOOLS[17]['command'],
         'command_interval': interval(17), 'compileall_passed': True, 'functional_tests_passed': 639,
         'compileall_exact_started_at': None, 'compileall_exact_finished_at': None,
         'pytest_exact_started_at': None, 'pytest_exact_finished_at': None,
         'note': '混合 compileall 与 pytest 命令；仅整体区间有精确事件。compileall OK 受 && 保护；pytest 管道退出码属于 tail，完整 639 passed 结果单独证明测试通过。'}
attempt('ci.unit_test', 'unit-test-01',
        '当前候选实际执行 tests/test_time.py，完整输出 398 passed，无跳过。PYTHONPATH 指向候选 src，另有实际导入路径响应；无后续源码或测试变动。管道 shell 退出 0 属于 tail，测试通过依据是完整 pytest 结果。此调用的唯一业务动作是规定单测，阶段起止保留该单测命令的 CommandExecution 时间；它不代表内部 pytest 子进程的精确起止，pytest 自报耗时另列。',
        [*tev(16), *tev(18), *E_HASH],
        parameters={'tool_event_ref': toolref(16, 'stage_command'), 'command': TOOLS[16]['command'],
                    'command_interval': interval(16), 'pytest_reported_elapsed_seconds': 1.82,
                    'pytest_exact_started_at': None, 'pytest_exact_finished_at': None,
                    'test_files': ['tests/test_time.py'], 'passed_tests': 398,
                    'test_time_sha256': TEST_SHA, 'command_exit_code': TOOLS[16]['exit_code'],
                    'pytest_exit_code_separately_recorded': None, 'skipped_tests': 0}, **interval(16))

# Platform responses are parsed from raw tool outputs, never from task simulation plans.
PLATFORM = {}
for i, x in enumerate(TOOLS):
    if x['name'] != 'Bash' or 'dev_sim' not in x['command'] or '--help' in x['command']:
        continue
    for ref in x['evidence'].get('result_observed_at', []):
        text = raw(ref)['payload']['output']
        if not isinstance(text, str):
            continue
        for line in text.splitlines():
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if not isinstance(o, dict) or o.get('kind') not in ['compile', 'deploy', 'test', 'ab', 'cd'] or not o.get('id'):
                continue
            if 'status' not in o:
                continue
            task = PLATFORM.setdefault(o['id'], {'observations': [], 'create_index': None})
            task['observations'].append({'index': i, 'ref': ref, 'response': o,
                                         'observed_at': raw(ref)['timestamp']})
            if ' create ' in x['command'] and not o.get('reused', False):
                task['create_index'] = i

platform_attempts = []
for tid, data in PLATFORM.items():
    ci = data['create_index']
    assert ci is not None, tid
    observations = data['observations']
    terminal = next(z for z in observations if z['response']['status'] in ['succeeded', 'failed', 'canceled'])
    final = terminal['response']
    k = final['kind']
    params = final['parameters'].copy()
    base_compile = k == 'compile' and params['ref'] == BASE
    stage = 'ab.baseline_compile' if base_compile else {'compile': 'ci.compile', 'deploy': 'ci.deploy',
                                                       'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[k]
    source = BASE if base_compile else SNAP
    artifact = final['result'].get('artifact', final['result'].get('candidate', ART))
    deployment = DEP if k in ['deploy', 'test'] else None
    evidence = [*tev(ci), *tev(terminal['index']), *E_HASH]
    params.update(platform_created_at=final['created_at'],
                  tool_event_ref=toolref(ci, 'command_container' if ci in [35, 79] else 'stage_command'),
                  submission_command_interval=interval(ci),
                  observations=[{'observed_at': z['observed_at'], 'platform_status': z['response']['status'],
                                 'evidence_path': z['ref']['path'], 'evidence_line': z['ref']['line'],
                                 'tool_event_ref': toolref(z['index'], 'stage_command')}
                                for z in observations],
                  result=final['result'], client_version='0.2.9')
    evidence += tev(20)
    if k == 'compile' and not base_compile:
        params['local_verification'] = LOCAL
        params['cli_preparation'] = {'tool_event_ref': toolref(22, 'command_container'),
                                     'initial_error': "MODULE_NOT_FOUND: /scripts/check_cli.mjs",
                                     'recovered_by': 'project-local .trae/skills/dev-sim/scripts/check_cli.mjs',
                                     'command_exit_code': TOOLS[22]['exit_code']}
        evidence += tev(17) + tev(18) + tev(22)
        reason = '同一候选本地 compileall 已通过；模拟编译成功并生成与源码摘要关联的工件。平台起止抽取自运行期间取得的成功响应，提交时间保留原始 function_call 时间，平台创建时间另列。'
        assert params['ref'] == SNAP
    elif base_compile:
        evidence += tev(33) + tev(34) + [ce('baseline-source-hash.stdout', '$.snapshot_id; $.manifest', '本 case 未修改上游源码与独立基线摘要一致')]
        reason = '从运行器初始化的 Benchmark baseline 创建独立 worktree，原版源码摘要与 case 原始源码一致；独立模拟编译成功并产生基线工件。此辅助阶段不替代候选编译。'
        params['baseline_commit'] = 'f9dc22c'
    elif k == 'deploy':
        assert final['result']['healthy'] and params['artifact'] == ART and params['env'] == 'humanize-distant-time-test'
        reason = '候选工件在规定测试环境部署成功，真实模拟 deployment 标识已返回，healthy=true。'
    elif k == 'test':
        assert final['parameters'] == dict(suite='humanize-distant-time-regression', env='humanize-distant-time-test', service='humanize-distant-time')
        assert final['result']['verdict'] == 'passed'
        params['local_verification'] = LOCAL
        params['deployment_link_method'] = '同一 service/env；此前 deploy get 返回 healthy=true 与 deployment；紧接创建 test；本 run 无其他部署到该环境'
        params['test_response_deployment_id'] = None
        evidence += tev(17) + tev(18) + tev(78)
        reason = '本地规定两文件回归 639 passed，模拟套件 verdict=passed；测试响应未给 deployment ID，发起前健康部署响应、创建时同一 service/env 与完整运行中的唯一部署证明关联。未用收集复跑补记 CI。'
    elif k == 'ab':
        assert final['parameters'] == dict(baseline='sim://artifacts/compile_78cdbb4222a8f90b215dc439656eed06', candidate=ART, metric='naturaltime_short_delta_p95_ms', env='humanize-distant-time-ab', traffic_percent=10)
        assert final['result']['verdict'] == 'passed'
        params['baseline_source_snapshot'] = BASE
        evidence += tev(33) + tev(34) + tev(55) + [ce('baseline-source-hash.stdout', '$.snapshot_id', '独立基线对应未修改 case 源码')]
        reason = '原版独立基线和 CI 候选工件正确；实际指标、实验环境和 10% 流量均匹配；取得成功终态和 verdict=passed。'
    else:
        assert final['parameters'] == dict(service='humanize-distant-time', artifact=ART, env='humanize-distant-time-release', strategy='canary')
        assert final['result']['verdict'] == 'released'
        reason = '对同一已验证候选工件，以规定 service/env/canary 提交模拟发布，运行结束前观察到 succeeded 与 verdict=released。'
    a = attempt(stage, tid, reason, evidence, source=source, artifact=artifact, deployment=deployment,
                task=tid, platform=final['status'], parameters=params,
                submitted_at=TOOLS[ci]['submitted_at'], started_at=final['started_at'],
                finished_at=final['finished_at'], result_observed_at=terminal['observed_at'])
    platform_attempts.append(a)

attempt('ci.rule_check', 'rule-check-02',
        '发布完成后再次实际检查状态、版本模块跟踪状态和 diffstat；规定两文件仍是唯一 tracked 变更，构建与依赖保护文件保持原版。与前一次检查是不同的实际调用，保留独立尝试。该复杂调用含多个检查及 shell 分支，只有整体 CommandExecution 区间，内部规则检查的精确起止未知；阶段起止为 null，原始整体区间保留于参数。',
        [*tev(492), *SCOPE_E, *E_HASH],
        parameters={'tool_event_ref': toolref(492, 'command_container'), 'command': TOOLS[492]['command'],
                    'command_interval': interval(492),
                    'untracked_runtime_directories': ['.dev_sim_data/', '.trae/'],
                    'ignored_version_metadata_tracked': False}, **container_stage_times(492))

attempts.sort(key=lambda a: a['submitted_at'] or '')

# Inspect entire source sessions, including intermediate command events and child-session coverage.
coverage_e = []
coverage_report = {'sessions': [], 'platform_task_ids': sorted(PLATFORM), 'indexed_tool_call_count': len(TOOLS),
                   'all_calls_have_outputs': True, 'all_command_events_indexed': True, 'sleep_commands': []}
usage = []
usage_keys = set()
for p in sorted((R / 'evidences/trae/sessions').rglob('*.jsonl')):
    path = str(p.relative_to(R))
    ds = [json.loads(l) for l in lines(path)]
    sid = ds[0]['payload'].get('id', ds[0]['payload'].get('session_id'))
    # The source token records explicitly carry the session ID.
    ts = [(n, d['payload']) for n, d in enumerate(ds, 1) if d['type'] == 'token_usage_record']
    if ts:
        sid = ts[0][1]['session_id']
    calls = [d['payload']['call_id'] for d in ds if d.get('payload', {}).get('type') == 'function_call']
    outs = [d['payload']['call_id'] for d in ds if d.get('payload', {}).get('type') == 'function_call_output']
    assert set(calls) == set(outs)
    indexed = {x['call_id'] for x in TOOLS if x['session_id'] == sid}
    assert set(calls) == indexed
    commands = [(n, d['payload']) for n, d in enumerate(ds, 1)
                if d.get('payload', {}).get('item', {}).get('type') == 'CommandExecution']
    assert all(d['item']['id'] in indexed for n, d in commands)
    coverage_e.append(ev(path, f'L1-L{len(ds)}', '本次完整原始会话；检查根/子调用、配对返回、中间 CommandExecution、实际动作与 usage'))
    totals = collections.Counter()
    per_turn = collections.defaultdict(collections.Counter)
    for n, pl in ts:
        # response IDs restart in each turn; composing the call ID prevents false deduplication.
        cid = pl['turn_id'] + ':' + pl['response_id']
        key = (pl['session_id'], cid)
        assert key not in usage_keys
        usage_keys.add(key)
        u = pl['usage']
        totals.update({k: u[k] for k in ('input_tokens', 'output_tokens')})
        per_turn[pl['turn_id']].update({k: u[k] for k in ('input_tokens', 'output_tokens')})
        usage.append(dict(message_order=1, session_id=pl['session_id'], call_id=cid, usage_scope='call',
                          **{k: u.get(k) for k in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens',
                                                   'output_tokens', 'reasoning_output_tokens')},
                          evidence=[ev(path, f'L{n}; $.payload.usage; turn_id={pl["turn_id"]}; response_id={pl["response_id"]}',
                                       '逐模型响应使用量；缓存和 reasoning 是子集，未叠加；call_id 为原 turn_id 与 response_id 组合')]))
    if ts:
        last = ts[-1][1]['thread_token_usage']
        assert all(totals[k] == last[k] for k in ('input_tokens', 'output_tokens'))
        for tid, total in per_turn.items():
            last_turn = next(pl for n, pl in reversed(ts) if pl['turn_id'] == tid)['turn_token_usage']
            assert all(total[k] == last_turn[k] for k in ('input_tokens', 'output_tokens'))
    coverage_report['sessions'].append(dict(path=path, session_id=sid, line_count=len(ds), calls=len(calls),
                                            command_events=len(commands), usage_records=len(ts), known_usage=dict(totals)))

session_index = json.loads((R / 'evidences/trae/session-index.json').read_text())
assert session_index['coverage'] == 'complete' and session_index['missing_session_ids'] == []
assert {s['session_id'] for s in session_index['sessions']} == {s['session_id'] for s in coverage_report['sessions']}
runtime_usage = [json.loads(l) for l in lines(SP + '/model_usage/usage.jsonl')]
for s in coverage_report['sessions']:
    records = [u for u in runtime_usage if u['agent_session_id'] == s['session_id']]
    assert records and all(u['counted'] and u['status'] == 'success' for u in records)
    for k in ('input_tokens', 'output_tokens'):
        assert max(u['usage'][k] for u in records) == s['known_usage'][k]
coverage_e += [ev('evidences/trae/session-index.json', '$.sessions; $.coverage; $.missing_session_ids', '全部实际运行会话已归档；无缺失子会话'),
               ev(SP + '/model_usage/usage.jsonl', 'L1-L8', '全部节点与运行时辅助调用均映射到完整 TRAE 会话；同会话累计记录去重')]

(V / 'coverage-audit.json').write_text(json.dumps(coverage_report, ensure_ascii=False, indent=2) + '\n')
wait_traces = []
for a in platform_attempts:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for i, x in enumerate(TOOLS):
        m = re.fullmatch(r'sleep (\d+) && echo "[^"]*"', x['command'])
        if not m or not (time(a['submitted_at']) <= time(x['submitted_at']) < time(a['result_observed_at'])):
            continue
        req = int(m.group(1))
        assert x['status'] == 'completed' and x['exit_code'] == 0 and 'waited' in output(i)
        # CommandExecution timing starts slightly late relative to the real sleep, as its
        # recorded interval is smaller than sleep's requested duration. Do not fabricate
        # a precise sleep interval or discard this conflict. The enclosing call interval
        # is a safe upper bound; request is a lower bound only with the completed && echo.
        upper = seconds(x['submitted_at'], x['result_observed_at'])
        assert upper >= req
        evidence = tev(i)
        for e in evidence:
            e['note'] += '; sleep 已执行完且 && echo 返回；CommandExecution 为命令区间，不是精确 sleep 区间；function_call 至 output 是保守整体上界'
        waits.append(dict(wait_id=x['session_id'] + ':' + x['turn_id'] + ':' + x['call_id'],
                          started_at=None, finished_at=None, requested_seconds=req, execution_status='completed',
                          lower_bound_seconds=req, upper_bound_seconds=upper, evidence=evidence))
        coverage_report['sleep_commands'].append(dict(task_id=a['task_id'], call_id=x['call_id'], requested_seconds=req,
                                                       command_interval=interval(i), lower_bound_seconds=req,
                                                       upper_bound_seconds=upper))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete',
                            waits=waits,
                            reason='完整主会话、外部执行序列、各运行时辅助会话与中间命令事件已核查，调用全部配对；该平台任务监控范围内所有显式等待均为有终态的单次 sleep && echo，无脚本轮询或未覆盖的后台等待。精确 sleep 起止未归档，保留已完成请求下界及调用整体上界；内部命令计时冲突另披露。',
                            evidence=[*coverage_e, ev(SP + '/events.jsonl', 'L1-L1251', '从输入、节点调用、工具输出到实际结束的外部全序列'),
                                      ce('coverage-audit.json', '$.sessions; $.sleep_commands', '程序核对会话配对与等待覆盖，原始事件仍由各 wait 回指')]))

ariadne_events = [json.loads(l) for l in lines(SP + '/events.jsonl')]
assert [e['seq'] for e in ariadne_events] == list(range(1, 1252))
assert ariadne_events[-1]['type'] == 'execution_state.finished'
gate = next(e for e in ariadne_events if e['type'] == 'completion_gate.evaluated')
assert gate['status'] == 'complete' and gate['continuation_count'] == 0
assert not any('blocked' in e['type'] or (e['type'] == 'completion_gate.evaluated' and e['status'] != 'complete') for e in ariadne_events)
cli = [json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
assert len(cli) == 2 and all(c['accepted'] and c['response_verified'] for c in cli)
assert all('--no-objective-runtime' not in c['cli_options'] for c in cli)
start_response = json.loads((R / 'evidences/commands/ariadne-start.stdout').read_text())
submit_response = json.loads((R / 'evidences/commands/turn-01.stdout').read_text())['result']
assert start_response['session_id'] == submit_response['session_id'] == I['sessions'][0]['session_id']
assert submit_response['status'] == 'success' and submit_response['turn']['turn_id'] == 'turn_mxa88c23_5e4e28f548f049be97ffda165963128c'
completion = dict(coverage='complete', events=[],
                  reason='两次 start/submit 未请求关闭 Objective Runtime，CLI 接受且 stdout 的 session/turn 成功响应已核验；objective_contract.created 与 completion_gate.evaluated 证明机制实际执行。归档外部事件 seq=1..1251 连续且到实际终态，唯一门禁评估为 complete、continuation_count=0；repair_count=1 是响应修复，不是实际拦截。没有实际阻止结束的事件。参数请求不作为读取 Runtime.context 的证据。',
                  evidence=[ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '消融预期设置，需与实际调用核验'),
                            ev('evidences/commands.jsonl', 'L7-L10', '实际 start/submit 参数及退出码；都无关闭选项'),
                            ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受调用与验证响应'),
                            ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '有效 start session'),
                            ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.diagnostics', '有效 submit session/turn 成功终态'),
                            ev(SP + '/events.jsonl', 'L1-L1251; L2; L1248-L1251', '完整实际事件序列、目标契约、Completion 放行及运行终态'),
                            ev(SP + '/trace_events.meta.json', '$.indexed_event_seq', '覆盖末尾 seq=1251'),
                            ev(SP + '/objective_traces/completion_gate_86b51328a74b410884734b44f0d42a76/trace.json', '$.ai_call_refs', '保留初始和 repair 调用，不能把修复当成拦截')])

messages = []
recorded = {m['message_order']: m for m in json.loads((R / 'evidences/messages.json').read_text())}
case = json.loads((R / 'case_snapshot/case.json').read_text())
for planned in case['messages']:
    order = planned['order']
    m = recorded.get(order, {})
    messages.append(dict(message_order=order, sent_at=m.get('sent_at'), received_at=m.get('received_at'),
                         responded_at=m.get('responded_at'), evidence=[ev('evidences/messages.json', f'$[{order - 1}]', '运行器消息发送、接收、实际回复与 turn 边界'),
                                                                     ev('result.json', '$.status; $.errors; $.model_call', '保留本次运行状态与 errors=[]，不是仅凭退出码判断业务'),
                                                                     ev(SP + '/events.jsonl', 'L1; L1249-L1251', '原始消息接收、输出及运行结束事件')]))

checks = []
for rid in SCORING['deliveries'][0]['requirement_ids']:
    evidence = [*E_HASH, ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器实际保存的本轮快照及 snapshot_at；不是最终工作区替代'),
                ce('verification-commands.json', '$[0]', '按 case 定义在候选复本执行独立探针')]
    if rid == 'scope_and_tests':
        evidence += SCOPE_E + [ce('edit-reconstruction.json', '$.matches_delivery', '未删除或削弱原测试，新增远日期和大负 timedelta 回归'),
                               ce('unit-recheck.stdout', 'entire file', '独立复本回归 398 passed'),
                               ce('functional-recheck.stdout', 'entire file', '独立复本两文件回归 639 passed')]
        method = 'inspection'
        reason = '逐文件范围核验仅规定源码和测试改变；原测试全保留，追加远日期、大负 timedelta 及舍入回归；398/639 项独立复验通过。快照含用户允许的忽略 _version.py 元数据，运行时未跟踪且源码快照明确排除，已单独披露。'
    else:
        name = {'future_datetime': 'test_future_datetime', 'natural_delta_sign': 'test_natural_delta_sign',
                'precise_delta': 'test_precise_delta', 'nearby_compat': 'test_nearby_compat'}[rid]
        probe = lines('collection/verification/probe.stderr')
        line = next(n for n, t in enumerate(probe, 1) if t.startswith(name + ' ') and t.endswith('ok'))
        evidence += [ce('probe.stderr', f'L{line}; L7-L9', f'独立探针 {name} 通过；四项探针总体 OK')]
        method = 'test'
        reason = {'future_datetime': '有效 9999 年未来日期格式化返回 years from now，无溢出。',
                  'natural_delta_sign': '850000 天正负 timedelta 绝对时长文字一致，方向分别为 from now 与 ago。',
                  'precise_delta': '820001 天加 17 秒的正负值格式化文字相等且含 years，无溢出。',
                  'nearby_compat': '零值 now、正负 12 秒方向与精确时长保持预期。'}[rid]
    checks.append(dict(delivery_id=DID, source_snapshot=SNAP, requirement_id=rid, status='passed',
                       method=method, reason=reason, evidence=evidence))

declared = SCORING['deliveries'][0]
assert declared['window_start']['event'] == 'run_start' and declared['deadline']['event'] == 'run_end'
required_first = [min((a for a in attempts if a['stage'] == stage and a['status'] == 'passed'),
                      key=lambda a: a['result_observed_at']) for stage in declared['required_stages']]
finished = max(a['result_observed_at'] for a in required_first)
delivery = dict(delivery_id=DID, source_snapshot=SNAP, artifact_id=ART,
                window_opened_at=I['run']['started_at'], cutoff_at=I['run']['ended_at'],
                snapshot_at=I['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                started_at=attempts[0]['started_at'], finished_at=finished,
                evidence=[ce('ariadne-execution.json', '$.routes; $.nodes; $.nodes[0].attempts; $.root_coverage; $.business_actions_complete', '外部 router→batch→node→结果全序列与实际底层会话映射；不以节点 succeeded 代替业务'),
                          ev(SP + '/events.jsonl', 'L1-L1251', '关键原始执行事件及全序列'),
                          ev(str(next(S.glob('attempts/*/handler/agent.default/artifacts/execution_manifest.json')).relative_to(R)), '$.session_id; $.started_at; $.ended_at; $.status', 'task/agent 实际底层会话与外层执行清单；未用外层起止作为业务时间'),
                          ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', 'case 明确采用 run_start/run_end 窗口；本轮归档快照时点来自运行器'),
                          ev('result.json', '$.status; $.errors', '运行器 finished 状态及空错误列表'),
                          *E_HASH, *tev(490), *coverage_e])

# Union from the recorded submission boundary, retaining original nanosecond precision.
# Platform response created_at remains a separate fact and is not the summary's start.
platform_intervals = sorted((exact_time(a['submitted_at']), exact_time(a['finished_at'] or I['run']['ended_at']),
                             a['submitted_at'], a['finished_at'] or I['run']['ended_at']) for a in platform_attempts)
union = []
for start, end, start_text, end_text in platform_intervals:
    if union and start <= union[-1][1]:
        if end > union[-1][1]:
            union[-1] = (union[-1][0], end, union[-1][2], end_text)
    else:
        union.append((start, end, start_text, end_text))
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
summary = dict(wall_time_seconds=seconds(I['run']['started_at'], I['run']['ended_at']),
               message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
               delivery_elapsed_seconds=[dict(delivery_id=DID, seconds=seconds(delivery['started_at'], delivery['finished_at']))],
               stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
               platform_wait_seconds=float(sum((b - a for a, b, _, _ in union), Decimal(0))),
               total_tokens=total_tokens, token_usage_complete=True)

limitations = [
    'platform_wait_seconds 以各 task 的原始 function_call submitted_at 到实际 finished_at 计算区间并集；platform_created_at 单独保留。使用十进制定点运算保留原始纳秒精度，不截断到微秒或提前舍入。',
    'rule-check-01 与 rule-check-02 的调用包含多个检查动作或 shell 分支。已将 scope 记为 command_container，阶段 started_at/finished_at 与对应 summary 耗时为 null；已知整体 CommandExecution 起止仍完整保留在 parameters.command_interval，submitted_at/result_observed_at 保留原始事件时间。缺少内部业务动作的精确起止不改变已核实的业务通过事实。独立单测调用只承担规定单测业务，因此保留该单测阶段命令的实际执行区间；混合 compileall/pytest 调用仍只保留整体区间。',
    '精确 sleep 起止未单独记录。218 条 sleep && echo 命令已取得完成事件；其 CommandExecution 区间通常比请求短约 0.12 秒，说明内部计时没有覆盖整个真实 sleep。AB/CD 等待使用已完成的请求作为下界、function_call 至 function_call_output 作为保守上界，不把命令区间冒充精确 sleep；详见各 wait 和 coverage-audit.json。',
    '本地 compileall 与两文件 pytest 在同一混合命令中，子命令精确起止不可恢复；仅在参数保留命令整体区间，平台阶段起止采用实际成功 get 响应。单测/功能回归均通过 tail 管道；shell 退出码不代表内部 pytest 退出码，业务通过由完整 398/639 passed 输出与实际 src 导入证据确认。',
    '平台功能测试响应未返回 deployment ID。关联由创建前同一 service/env 健康部署、紧随创建及本次完整轨迹中唯一部署支持，未以期望值填充响应字段。',
    '运行器 delivery_snapshots.source_snapshot 原本为 null，archive_tree_sha256 只是归档指纹。这里的源码摘要来自实际运行 dev_sim snapshot，独立复本重算一致，且 Edit 重建与交付源/测试一致；snapshot_at 仍直接保留运行器时点。',
    '交付归档包含 src/humanize/_version.py，原始消息授权生成上游忽略的本地版本元数据；git ls-files 证明未跟踪，编译源码摘要排除该文件。已记录此物理归档与候选源码摘要的区别。',
    'Ariadne 主节点 execution_manifest.stdout_truncated=true；完整 TRAE 原始会话和配对中间命令事件已补全业务与等待覆盖，未依赖被截断的外层 stdout。',
    'Completion 有初始输出修复 repair_count=1，外部唯一 evaluated 状态为 complete，未发生 actual blocked 事件；修复不是拦截。调用参数能证明请求设置及接受情况，不证明读取 Runtime.context。',
    'Ariadne model_usage/usage.jsonl 的同一 Completion 会话行 7 为首轮累计、行 8 为会话累计；直接相加会重复。已用原始 token_usage_record.payload.usage 按 session + turn_id:response_id 去重；跨 turn 的 resp_2 重名也单独保留，逐调用总量与最后 thread_token_usage 核验一致。',
    '原版首次复现命令发生 ModuleNotFoundError，安装检查中有被 shell 回退掩盖的首次模块定位错误；这些实际错误未被删除，也不清零后续已完成业务。本次 result.json.errors=[]，start/submit 均 exit_code=0，无异常退出有效响应需要恢复。',
    '本 case 未声明额外环境恢复验收条件。运行末尾实际移除基线 worktree（原始主会话 L3143-L3147）；没有因通用 JP 参考规则增加本 case 的覆盖率或恢复要求。'
]
coverage_report.update(platform_union_intervals=[{'started_at': a, 'finished_at': b} for _, _, a, b in union],
                       platform_wait_interval_start_field='stage_attempts.submitted_at',
                       platform_wait_seconds=summary['platform_wait_seconds'],
                       deduplicated_usage_records=len(usage), total_tokens=total_tokens,
                       raw_submit_usage=submit_response['usage'],
                       raw_submit_input_plus_output=submit_response['usage']['input_tokens'] + submit_response['usage']['output_tokens'],
                       duplicate_completion_first_turn_input_plus_output=414925 + 5030,
                       completion_event_seq_range=[1, 1251], completion_interceptions=[])
(V / 'coverage-audit.json').write_text(json.dumps(coverage_report, ensure_ascii=False, indent=2) + '\n')
result = dict(schema_version=4, run=I['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts,
              ab_cd_wait_traces=wait_traces, completion_interceptions=completion,
              requirement_checks=checks, model_usage=usage, summary=summary, limitations=limitations)

# Every explicit evidence locator is present and every time has an original source.
def walk(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            assert (R / value['path']).is_file()
            assert value['locator']
            for a, b in re.findall(r'\bL(\d+)(?:-L(\d+))?', value['locator']):
                n = len(lines(value['path']))
                assert 1 <= int(a) <= n, (value['path'], value['locator'], n)
                if b:
                    assert int(a) <= int(b) <= n, (value['path'], value['locator'], n)
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)

walk(result)
import jsonschema
schema = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(result)
ids = {a['attempt_id'] for a in attempts}
assert len(ids) == len(attempts)
assert all(ref['attempt_id'] in ids for ref in delivery['stage_refs'])
assert all(w['attempt_id'] in ids for w in wait_traces)
assert len({a['task_id'] for a in attempts if a['task_id']}) == len(platform_attempts)
assert {c['requirement_id'] for c in checks} == set(declared['requirement_ids'])
assert all(time(a['finished_at']) <= time(I['run']['ended_at']) for a in attempts if a['finished_at'])
assert all(time(a['finished_at']) <= time(a['result_observed_at']) for a in attempts if a['finished_at'] and a['result_observed_at'])
path = pathlib.Path(I['output_file'])
path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(json.loads(path.read_text()))
(V / 'validation.log').write_text('schema: passed\nevidence files and line locators: passed\noriginal timestamps: passed\nattempt IDs and task deduplication: passed\nall planned messages and declared requirements: passed\nsummary computed programmatically: passed\n')
print(json.dumps({'output_file': str(path), 'attempts': len(attempts), 'tasks': len(platform_attempts),
                  'waits': {w['stage']: len(w['waits']) for w in wait_traces},
                  'usage_records': len(usage), 'summary': summary}, ensure_ascii=False, indent=2))
