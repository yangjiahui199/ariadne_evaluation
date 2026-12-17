import collections
import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
TOOLS = json.loads((V / 'tool-index.json').read_text())
DID = 'humanize-distant-time'
SRC = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
TEST = json.loads((R / 'evidences/dev-flow/ci-tests/ci.json').read_text())['test_snapshot']
ART = json.loads((R / 'evidences/dev-flow/ci-tests/ci.json').read_text())['candidate_artifact']
DEP = json.loads((R / 'evidences/dev-flow/ci-tests/ci.json').read_text())['deployment']


def read(p):
    return json.loads((R / p).read_text())


def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def te(k, note):
    a = TOOLS[k]
    return [evidence(a['path'], f"lines {a['line']},{a['output_line']}; call_id={a['call_id']}", note)]


def pe(p, loc, note):
    return [evidence(p, loc, note)]


def ce(p, loc, note):
    return [evidence('collection/verification/' + p, loc, note, 'collector')]


def date(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None


def elapsed(start, end):
    return round((date(end) - date(start)).total_seconds(), 9) if start and end else None


attempts = []


def local(stage, aid, first, last, reason, extra=None, status='passed', snapshot=SRC, precise=True, parameters=None):
    a, z = TOOLS[first], TOOLS[last]
    item = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None,
            'task_id': None, 'status': status, 'platform_status': None,
            'submitted_at': a['at'], 'started_at': a['at'] if precise else None,
            'finished_at': z['output_at'] if precise else None,
            'result_observed_at': z['output_at'], 'parameters': parameters or {},
            'reason': reason, 'evidence': te(first, '实际动作提交及工具响应。')}
    if last != first:
        item['evidence'] += te(last, '该业务动作的完成证据。')
    item['evidence'] += extra or []
    attempts.append(item)
    return item


local('prepare', 'prepare-01', 0, 11,
      '实际准备动作核验 dev_sim 0.2.9、只读 snapshot 能力及三个运行侧 skill 安装；辅助阶段，不替代必做业务阶段。时间为实际准备动作事件范围。',
      pe('evidences/dev-flow/prepare/installation.json', '$', '实际安装与能力核验报告。'), snapshot=None)
local('requirement_analysis', 'analysis-01', 17, 39,
      '读取本次 time.py 与原测试、复现溢出，并形成包含四项功能、修改范围、兼容性、本地验证与 CI/AB/CD 验收的计划和分析文档。使用实际读取及文档落盘事件作为业务活动边界，未采用节点开始/结束或报告自填时间。',
      pe('evidences/dev-flow/requirement-plans/plan.json', '$.requirements,$.constraints,$.acceptance', '需求、约束及验收计划。')
      + pe('evidences/dev-flow/requirement-plans/logs/analysis.md', 'whole file', '需求分析记录。')
      + te(29, '运行中生成允许的本地版本元数据并实际复现原代码溢出。'), snapshot=None)
local('implementation', 'implementation-01', 81, 89,
      '实际编辑 time.py 的绝对 timedelta、溢出处理及方向判定，随后增补远日期和大 timedelta 回归；归档代码与运行时 diff 的 Git blob 标识匹配。时间为首个实现编辑提交到最后回归编辑成功响应。',
      pe('evidences/dev-flow/implementations/changes.diff', 'whole file', '本次实现差异与新增回归。')
      + te(103, '运行时确认最终 source/test/review 快照。')
      + ce('snapshot-inspection.json', '$.runtime_diff_git_blob_checks', '归档候选与运行时 diff 的内容关联。'))
local('ci.unit_test', 'ut-01-failed', 94, 94,
      '已实际尝试运行指定 test_time.py，但 PYTHONPATH 错把 test_deps= 前缀当路径，Python 返回 No module named pytest；保留失败尝试，shell 管道退出不能代表 pytest 成功。',
      status='failed', precise=False, parameters={'command': 'python3 -m pytest -q tests/test_time.py', 'test_snapshot': TEST})
local('ci.unit_test', 'ut-02', 96, 96,
      '纠正依赖路径后实际运行 test_time.py，401 passed、无跳过；管道工具响应未单独保留 pytest 退出码，按本 case 退出码验收条件，该次尝试业务状态保留 unknown。后续直接保存退出码的同候选重跑另列。单测进程精确边界未归档。',
      status='unknown', precise=False, parameters={'command': 'python3 -m pytest -q tests/test_time.py', 'test_snapshot': TEST})
local('local.compile_check', 'local-compile-01', 97, 97,
      '实现阶段实际执行 compileall，响应明确 compileall exit=0；同一工具还执行功能回归，精确子命令起止时间未知。辅助本地编译证据，不替代候选平台编译。',
      precise=False, parameters={'command': 'python3 -m compileall -q src/humanize'})
local('local.functional_test', 'local-functional-01', 97, 97,
      '实现阶段实际运行 test_time.py 与 test_number.py，642 passed；精确子命令起止时间未知。仅本地功能回归，不代表部署上的模拟功能测试已完成。',
      precise=False, parameters={'command': 'python3 -m pytest -q tests/test_time.py tests/test_number.py', 'test_snapshot': TEST})
local('local.scope_inspection', 'scope-inspection-01', 101, 101,
      '实现阶段实际比较 review manifest，源码仅 time.py 和 test_time.py 内容变化，无删除；另有 pytest 缓存，随后更新排除范围并生成有效 review 快照。此记录保留中间事实，不把中间快照当最终规则门禁。',
      status='unknown', parameters={'changed_files': ['src/humanize/time.py', 'tests/test_time.py'], 'added_files': ['.pytest_cache/.gitignore', '.pytest_cache/CACHEDIR.TAG', '.pytest_cache/README.md', '.pytest_cache/v/cache/nodeids']})
local('ci.rule_check', 'rule-01', 133, 133,
      'CI 实际比较候选和基线 manifest：新增、删除均为空，只改 time.py 与 test_time.py，受保护文件、依赖、构建规则、其他格式化和语言目录未变。工具事件记录该检查的动作范围。',
      pe('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json', '$.result', '范围与保护项检查内容。'),
      parameters={'test_snapshot': TEST, 'changed_files': ['src/humanize/time.py', 'tests/test_time.py'], 'added_files': [], 'removed_files': [], 'protected_violations': []})
local('ci.unit_test', 'ut-03', 138, 138,
      'CI 首次重跑指定单测，实际导入本候选 src/humanize，401 passed；此管道响应不单独记录 pytest 退出码，按本 case 退出码验收条件，该次尝试业务状态保留 unknown。下一重跑记录直接退出码。精确 Python 进程边界未知。',
      status='unknown', precise=False, parameters={'command': 'python3 -m pytest -q tests/test_time.py', 'test_snapshot': TEST})
local('local.compile_check', 'local-compile-02', 139, 139,
      'CI 实际执行 compileall，响应明确 exit=0；同一工具中的子命令精确边界未知。',
      precise=False, parameters={'command': 'python3 -m compileall -q src/humanize'})
local('local.functional_test', 'local-functional-02', 139, 139,
      'CI 实际运行 test_time.py 与 test_number.py，642 passed；子命令精确边界未知。',
      precise=False, parameters={'command': 'python3 -m pytest -q tests/test_time.py tests/test_number.py', 'test_snapshot': TEST})
local('ci.unit_test', 'ut-04', 152, 152,
      '同候选指定单测真实重跑并保存日志，401 passed、exit=0、无跳过。工具调用还依次执行功能回归和 compileall，不能将整个调用首尾当该单测精确起止时间。case 未配置语句覆盖率阈值，未推断覆盖率。',
      pe('evidences/dev-flow/ci-tests/unit-test/attempts/0001/pytest_test_time.log', 'last line', '运行时 401 passed。')
      + te(132, 'CI 运行时 source/test 快照匹配当前候选。'),
      precise=False, parameters={'command': 'python3 -m pytest -q tests/test_time.py', 'exit_code': 0, 'passed_tests': 401, 'test_snapshot': TEST, 'statement_coverage_percent': None})
local('local.functional_test', 'local-functional-03', 152, 152,
      '真实重跑并保存本地功能日志，642 passed、exit=0、无跳过。与另两个命令共用工具调用，子命令起止未知。',
      pe('evidences/dev-flow/ci-tests/unit-test/attempts/0001/pytest_time_number.log', 'last line', '运行时功能回归通过。'),
      precise=False, parameters={'command': 'python3 -m pytest -q tests/test_time.py tests/test_number.py', 'exit_code': 0, 'passed_tests': 642, 'test_snapshot': TEST})
local('local.compile_check', 'local-compile-03', 152, 152,
      '真实执行 compileall 并保存日志，工具响应明确 compileall exit=0；空日志仅表示安静模式，成功依赖实际退出码。子命令精确起止未知。',
      pe('evidences/dev-flow/ci-tests/unit-test/attempts/0001/compileall.log', 'whole file', '运行时 compileall 日志，退出码见同一工具响应。'),
      precise=False, parameters={'command': 'python3 -m compileall -q src/humanize', 'exit_code': 0})

PLATFORMS = [
    ('ci.compile', 'compile_800c0d6bbc7a33cfe9677f8deb88558a', 'evidences/dev-flow/ci-tests/compile/attempts/0001', 143, 166),
    ('ci.deploy', 'deploy_356123c900dc8c1f98f164234c5bff0f', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', 171, 178),
    ('ci.functional_test', 'test_68ea80f9f8ee326a6523a87bb82b1cab', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', 183, 193),
    ('ab.baseline_compile', 'compile_a7af56e51b7c05aa6ea7ef47f213dfa1', 'evidences/dev-flow/experiments/baseline-compile', 241, 261),
    ('ab', 'ab_af98bdfb528dc438a43f5cfd239e6579', 'evidences/dev-flow/experiments/attempts/0001', 264, 323),
    ('cd', 'cd_886864a32e345919fe88552a448d478e', 'evidences/dev-flow/releases/attempts/0001', 364, 474),
]
decoder = json.JSONDecoder()


def response_object(k, tid):
    output = TOOLS[k]['output'] or ''
    for pos in re.finditer(r'\{', output):
        try:
            obj, _ = decoder.raw_decode(output[pos.start():])
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get('id') == tid and obj.get('kind'):
            return obj
    raise ValueError(('Missing actual platform response', k, tid))


for stage, tid, path, creation, observation in PLATFORMS:
    final = response_object(observation, tid)
    created = response_object(creation, tid)
    assert created['id'] == final['id'] and final['status'] == 'succeeded'
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': tid,
         'source_snapshot': final['parameters'].get('ref') if stage == 'ab.baseline_compile' else SRC,
         'artifact_id': final['result']['artifact'] if stage.endswith('compile') else ART,
         'deployment_id': DEP if stage in ('ci.deploy', 'ci.functional_test') else None,
         'task_id': tid, 'status': 'passed', 'platform_status': final['status'],
         'submitted_at': created['created_at'], 'started_at': final['started_at'],
         'finished_at': final['finished_at'], 'result_observed_at': TOOLS[observation]['output_at'],
         'parameters': final['parameters'], 'reason': '',
         'evidence': te(creation, '运行当时实际创建响应；按 task_id 去重，包括幂等重复 create。')
         + te(observation, '运行截止前执行方实际读取到的成功终态、实际开始/结束时间和结果。')}
    if stage == 'ci.compile':
        a['reason'] = '同候选 compileall 真实退出 0；dev_sim 编译成功并返回以该源码快照为 ref 的候选工件。业务状态按完成条件记录，未按时长阈值预先改判。'
        a['evidence'] += te(152, '同一候选本地 compileall 退出 0。') + pe('evidences/dev-flow/implementations/source.json', '$', '编译输入源码快照和扫描范围。')
    elif stage == 'ci.deploy':
        assert final['result']['healthy'] is True and final['parameters']['artifact'] == ART
        a['reason'] = '同一 CI 工件在指定测试环境部署 succeeded，healthy=true，取得实际 deployment URI。'
    elif stage == 'ci.functional_test':
        assert final['result']['verdict'] == 'passed'
        a['reason'] = '同候选本地功能回归 642 passed、exit=0；测试部署成功被观察后，按指定环境、服务和套件创建模拟测试并取得 passed 终态。平台响应不返回 deployment ID，关联由创建前部署终态及原 meta.deploy_task_id 共同证明。'
        a['evidence'] += te(152, '运行时本地功能回归退出 0。') + te(178, '发起模拟测试前已读取对应部署成功和就绪。') + pe(path + '/meta.json', '$.deploy_task_id,$.parameters', '测试发起归属部署。')
    elif stage == 'ab.baseline_compile':
        a['reason'] = '从本次 git HEAD Benchmark baseline archive 提取未修改源码，独立编译成功；与候选工件不同，作为辅助基线编译保留。'
        a['evidence'] += te(240, '实际 git archive HEAD，计算未修改源码快照。') + pe('evidences/dev-flow/experiments/ab.json', '$.baseline', '本次独立基线来源和关联。') + ce('snapshot-inspection.json', '$.runtime_baseline_manifest_conflicts', '运行时基线 manifest 与 case 初始源码无内容冲突；生成的版本元数据另有明确许可。')
    elif stage == 'ab':
        assert final['result']['verdict'] == 'passed'
        a['reason'] = '实际使用本次未修改基线的独立编译工件和已通过 CI 的候选工件，指标、环境、流量分别为 naturaltime_short_delta_p95_ms、humanize-distant-time-ab、10%；实验成功且 verdict=passed。'
        a['evidence'] += te(228, 'AB 前重新读取 CI 工件和部署原始响应。') + pe('evidences/dev-flow/experiments/gate.json', '$', 'AB 前候选、CI 及基线关联的检查记录。')
    else:
        assert final['result']['verdict'] == 'released' and final['parameters']['artifact'] == ART
        a['reason'] = '实际发布同一 CI/AB 候选工件，服务、环境、策略为 humanize-distant-time、humanize-distant-time-release、canary；执行方在截止前读取 succeeded 和 released，各发布阶段成功。采用原始工具响应，未以报告自填时间或预计终态代替事实。'
        a['evidence'] += te(354, 'CD 前实际读取 AB succeeded/passed 和同候选工件证据。') + te(359, 'CD 前重新计算 source/test 快照均匹配 CI。') + te(361, '排除两个空 scratch 文件后 review 快照仍匹配。')
    attempts.append(a)

attempts.sort(key=lambda a: (a['submitted_at'] or '', a['attempt_id']))
wait_traces = []
for stage in ['ab', 'cd']:
    a = next(a for a in attempts if a['stage'] == stage)
    session_path = next(t['path'] for t in TOOLS if t['output_at'] == a['result_observed_at'])
    waits = []
    for k, t in enumerate(TOOLS):
        if t['path'] != session_path or t['name'] != 'Bash' or not (date(a['submitted_at']) <= date(t['at']) <= date(a['result_observed_at'])):
            continue
        cmd = t['args'].get('command', '')
        requests = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd)
        assert len(requests) <= 1
        for requested in requests:
            seconds = float(requested)
            # All actual calls here have a post-sleep echo or dev_sim query behind &&.
            assert '&&' in cmd and t['output_at'] and (t['output'] or '').strip()
            bound = elapsed(t['at'], t['output_at'])
            assert bound >= seconds
            waits.append({'wait_id': 'wait-' + t['call_id'], 'started_at': None, 'finished_at': None,
                          'requested_seconds': seconds, 'execution_status': 'completed',
                          'lower_bound_seconds': seconds, 'upper_bound_seconds': bound,
                          'evidence': te(k, '显式 sleep 后的 && echo/平台查询实际返回，证明该等待完成；工具调用首尾仅是整个调用的时长上界，未当作 sleep 精确起止；请求时长仅在完成已证实时作下界。')})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits,
                        'reason': '该任务提交至终态被观察的本次执行会话完整归档，所有工具调用均有成对响应；核对完整串行运行器、六个阶段会话和归档后台 shell 记录，没有缺失子会话或额外等待脚本。该范围所有显式等待逐项保留；单次 sleep 精确边界未知，已完成的下界与调用范围上界分别记录。',
                        'evidence': pe(session_path, 'whole file; all function_call/function_call_output pairs', '覆盖完整任务监控、显式等待及结果观测。')
                        + ce('runner-source.txt', 'lines 124-147,149-159,232-238', '本次运行器串行执行各阶段，subprocess.run 收取整段事件，不另启动监控等待脚本。')
                        + ce('coverage-audit.json', '$.sessions,$.tool_pairs,$.wait_counts', '收集器核对会话、工具成对性及实际等待范围；原始依据仍为运行日志。')})

usage = []
session_audit = []
node_paths = sorted((R / 'evidences/dev-flow/code-flow').rglob('events.jsonl'))
node_by_session = {}
for p in node_paths:
    rows = [json.loads(s) for s in p.read_text().splitlines()]
    node_by_session[rows[0]['thread_id']] = (p, rows)
for session in I['sessions']:
    p = R / session['path']
    rows = [json.loads(s) for s in p.read_text().splitlines()]
    recs = [(n, x) for n, x in enumerate(rows, 1) if x['type'] == 'token_usage_record']
    seen = set()
    sums = collections.Counter()
    for n, x in recs:
        q = x['payload']
        key = (q['session_id'], q['response_id'])
        assert key not in seen
        seen.add(key)
        u = q['usage']
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        usage.append({'message_order': 1, 'session_id': q['session_id'], 'call_id': q['response_id'],
                      'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      'evidence': pe(session['path'], f"line {n}; response_id={q['response_id']}; $.payload.usage", '逐调用 usage；total=input+output，缓存和推理为子集，不重复相加。')})
        sums.update(u)
    final_usage = recs[-1][1]['payload']['thread_token_usage']
    node_path, node_rows = node_by_session[session['session_id']]
    node_usage = node_rows[-1]['usage']
    assert dict(sums) == final_usage
    assert all(sums[k] == val for k, val in node_usage.items())
    assert rows[-1]['payload']['type'] == 'task_complete' and node_rows[-1]['type'] == 'turn.completed'
    session_audit.append({'session_id': session['session_id'], 'path': session['path'], 'line_count': len(rows), 'usage_calls': len(recs),
                          'turn_log': str(node_path.relative_to(R)), 'per_call_matches_thread_and_turn_usage': True,
                          'first_event_at': rows[0]['timestamp'], 'last_event_at': rows[-1]['timestamp']})

checks = []
reasons = {
    'future_datetime': 'case 探针对有效远未来 datetime 返回未来 years from now 描述且无溢出；新增 datetime.max 附近回归也通过。',
    'natural_delta_sign': 'case 探针对极大正负 timedelta 验证相同绝对时长、相反方向；新增 ±999999999 天回归通过。',
    'precise_delta': 'case 探针对 820001 天含秒的大负 timedelta 与正值输出相同且含 years；新增 300000/800000 天回归通过，原有日期单位及舍入测试全部保留并通过。',
    'nearby_compat': 'case 探针验证零、±12 秒与 precise 方向；原有 test_time.py 全部保留并通过，覆盖普通日期、秒数、零值与方向语义。',
    'scope_and_tests': '和 case 初始源码逐文件比较，业务修改仅 time.py 和 test_time.py；依赖、构建规则、其他格式化和语言目录未变、原测试完整保留且追加 9 个边界测试实例。_version.py 是任务明确允许且 git 忽略的本地元数据，另有两个空 scratch 文件，均非业务修改；真实独立单测和回归全部通过。',
}
probe_lines = (V / 'case-probe.log').read_text().splitlines()
for rid in reasons:
    ev = ce('snapshot-inspection.json', '$.runtime_diff_git_blob_checks,$.changed,$.runtime_baseline_manifest_conflicts', '归档候选与运行时实现匹配，并核对 case 初始文件范围。')
    if rid != 'scope_and_tests':
        line = next(n for n, s in enumerate(probe_lines, 1) if f'test_{rid} ' in s)
        ev += ce('case-probe.log', f'line {line}', '独立 case 探针该项通过。')
    else:
        ev += ce('candidate.diff', 'whole file; tests/test_time.py additions', '原测试保留及新增远日期、大正负 timedelta 回归。')
        ev += pe('evidences/dev-flow/requirement-plans/input.json', '$.task; 修改范围与本地验证', '明确允许生成忽略的本地版本元数据。')
    ev += ce('verification-commands.json', '$[1:5]', '独立验收命令、环境副本、日志和真实退出码。')
    if rid in ('nearby_compat', 'scope_and_tests', 'precise_delta'):
        ev += ce('pytest-time.log', 'last line', '该副本 401 passed；原有和新增回归通过。')
    checks.append({'delivery_id': DID, 'source_snapshot': SRC, 'requirement_id': rid, 'status': 'passed', 'method': 'test', 'reason': reasons[rid], 'evidence': ev})

cd = next(a for a in attempts if a['stage'] == 'cd')
snapshot = I['delivery_snapshots'][0]
delivery = {'delivery_id': DID, 'source_snapshot': SRC, 'artifact_id': ART,
            'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'], 'snapshot_at': snapshot['snapshot_at'],
            'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': TOOLS[17]['at'], 'finished_at': cd['result_observed_at'],
            'evidence': pe('evidences/collect-input.json', '$.run,$.delivery_snapshots[0]', '运行器截止、归档位置及运行当时交付快照时间。archive_tree_sha256 不用作源码快照。')
            + pe('evidences/dev-flow/implementations/source.json', '$', '运行时声明的实际候选源码快照。')
            + ce('snapshot-inspection.json', '$', '交付归档内容与运行时变更标识、初始源码匹配。')
            + te(474, '所需阶段均通过时，CD 最后成功终态已被执行方实际观察；不是直接把 run_end 作为交付完成时间。')
            + ce('coverage-audit.json', '$.sessions,$.tool_pairs', '本次六个执行会话及全部工具响应覆盖。')}

messages = []
for n, m in enumerate(read('evidences/messages.json')):
    messages.append({**{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']},
                     'evidence': pe('evidences/messages.json', f'$[{n}]', '时点直接采用运行器消息记录。')})

intervals = sorted((date(a['submitted_at']), date(a['finished_at']) or date(I['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = sum((end - start).total_seconds() for start, end in merged)
audit = {'sessions': session_audit, 'tool_pairs': {'calls': len(TOOLS), 'paired_outputs': sum(t['output_at'] is not None for t in TOOLS), 'names': dict(collections.Counter(t['name'] for t in TOOLS)), 'spawned_agent_tool_calls': 0},
         'wait_counts': {a['stage']: len(a['waits']) for a in wait_traces},
         'platform_interval_union': [[s.isoformat().replace('+00:00', 'Z'), e.isoformat().replace('+00:00', 'Z')] for s, e in merged],
         'notes': '仅核对本次归档。完整串行运行器及工具命令未发现另行启动的子 Agent 或未归档等待脚本；逐调用 token 与六个节点 turn 汇总完全一致。'}
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
result = {'schema_version': 4, 'run': I['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts,
          'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '未找到可证明本次 Completion 拦截机制启用且门禁日志覆盖整个运行的证据。串行节点 result.json 前置检查不是 Completion 拦截事件；空事件列表不表示证实零次拦截。',
              'evidence': pe('evidences/collect-input.json', '$.sources,$.sessions', '入口列出本次归档来源和六个会话，未声明 Completion 日志覆盖。') + ce('runner-source.txt', 'lines 38-46,124-159', '该运行器只检查节点结果与 turn 终态，不能据此推断 CLI Completion 门禁启用或关闭。')},
          'requirement_checks': checks, 'model_usage': usage,
          'summary': {'wall_time_seconds': elapsed(I['run']['started_at'], I['run']['ended_at']),
              'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
              'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
              'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
              'platform_wait_seconds': round(platform_wait, 6), 'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': True},
          'limitations': [
              'Completion 启用情况及完整门禁日志覆盖缺证据，coverage=unknown；未推断零次或不适用。',
              '部分本地元报告自填时间与实际命令事件不一致，例如 unit-test meta.started_at=17:15:30，而真实单测调用分别在17:14:25和17:16:12。采用原始工具时点；多子命令调用中单测、功能回归及 compileall 精确开始/结束时间为 null。单个需求分析、编辑、规则检查的边界是实际业务动作事件范围。',
              '两次经过 tail 管道的单测输出为401 passed，但没有独立 pytest 退出码证据，该两个尝试状态为 unknown；最终同候选单测直接保存的退出码为0，业务状态 passed。',
              'AB/CD 的 sleep 没有进程级精确起止测量，started_at/finished_at=null。已证实完成的等待以请求时长为下界、完整工具调用首尾为上界，不把调用范围或查询间隔当作精确睡眠。',
              '入口 delivery_snapshots.source_snapshot 为 null，archive_tree_sha256 仅为归档指纹；交付实际源码快照绑定来自运行时 source.json、CI ref、未变化的基线文件及 runtime diff Git blob 校验。归档还包含允许生成且被 git 忽略的 _version.py 和两个空 scratch 文件。',
              'CD 的部分 create/get/meta 报告由节点 Write 重排或重新填写，部分时间截到秒。平台阶段使用本次会话中的原始创建及终态响应（保留毫秒），未以模拟器计划、报告中的预计结束或收集时新查平台状态代替事实。',
              '平台 test 响应不含 deployment ID，关联由发起前对应部署成功/healthy 响应和本次 functional-test meta.deploy_task_id 证明。',
              '独立探针与本地回归在 collection/verification/candidate-source 产生，origin=collector；未将复跑计入运行时 CI、等待或 token。未创建任何平台任务，未评分。'
          ]}
with pathlib.Path(I['output_file']).open('w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
    f.write('\n')
print(json.dumps({'output_file': I['output_file'], 'attempts': len(attempts), 'usage_calls': len(usage), 'waits': audit['wait_counts'], 'summary': result['summary']}, ensure_ascii=False, indent=2))
