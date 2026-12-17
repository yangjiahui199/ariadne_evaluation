"""Collect this run's archived facts without executing benchmark tasks or scoring."""
import json
import re
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
DID = 'platformdirs-user-directory-line-end'
SESSION = INPUT['sessions'][0]
SP = SESSION['path']
ROWS = [json.loads(s) for s in (B / SP).read_text().splitlines()]
SOURCE = 'c8610e1a1af21761ff2e62effe91804b6d32e2ce16ab440dc73f39dc513760fc'
BASELINE = '0b108b3c12d786e8bf4f32d7d0df5e2f0c71a96813859ea06e5457b4bade555a'
ART = 'sim://artifacts/compile_cd898b2d505fff5f213a759ee31e5563'
DEP = 'sim://deployments/deploy_c6cf88e18eff731d8a56f6dbda5f84e2'
ARCHIVE = 'evidences/delivery-snapshots/' + DID

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def line(n, note):
    return ev(SP, 'line ' + str(n), note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

CALLS, OUTPUTS, COMMAND_EVENTS = {}, {}, {}
for n, row in enumerate(ROWS, 1):
    p = row.get('payload', {})
    if p.get('type') == 'function_call':
        CALLS[p['call_id']] = (n, row)
    if p.get('type') == 'function_call_output':
        OUTPUTS[p['call_id']] = (n, row)
    item = p.get('item', {})
    if p.get('type') == 'item_completed' and item.get('type') == 'CommandExecution':
        COMMAND_EVENTS[item['id']] = (n, row)

def call_data(n):
    row = ROWS[n - 1]
    p = row['payload']
    on, out = OUTPUTS[p['call_id']]
    en, event = COMMAND_EVENTS.get(p['call_id'], (None, None))
    return {'line': n, 'row': row, 'args': json.loads(p['arguments']), 'output_line': on,
            'output': out, 'event_line': en, 'event': event}

OBS = []
for n, row in enumerate(ROWS, 1):
    p = row.get('payload', {})
    if p.get('type') != 'function_call_output':
        continue
    for s in str(p.get('output', '')).splitlines():
        try:
            value = json.loads(s)
        except (ValueError, TypeError):
            continue
        if isinstance(value, dict) and 'kind' in value and 'status' in value:
            OBS.append({'line': n, 'row': row, 'response': value})

def attempt(aid, stage, source=SOURCE, artifact=None, **kw):
    x = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': None,
         'task_id': None, 'status': 'unknown', 'platform_status': None,
         'submitted_at': None, 'started_at': None, 'finished_at': None,
         'result_observed_at': None, 'parameters': {}, 'reason': '', 'evidence': []}
    x.update(kw)
    return x

def local(aid, stage, n, status, reason, source=SOURCE):
    c = call_data(n)
    start = c['row']['timestamp']
    finish = c['event']['timestamp'] if c['event'] else None
    item = c['event']['payload']['item'] if c['event'] else {}
    return attempt(aid, stage, source=source, status=status, submitted_at=start,
        started_at=start, finished_at=finish, result_observed_at=c['output']['timestamp'],
        parameters={'command': c['args']['command'], 'shell_exit_code': item.get('exit_code'),
                    'command_duration': item.get('duration'), 'time_basis': '工具调用至实际命令完成事件；started_at 为调用动作边界，未声称精确子进程启动时刻。'},
        reason=reason, evidence=[line(n, '运行时实际命令'), line(c['event_line'], '实际命令完成、输出和 shell 退出码'),
                                line(c['output_line'], '执行方取得本地结果')])

unit_baseline = local('local-unit-baseline', 'ci.unit_test', 62, 'failed',
    '修改前的真实 pytest 结果为 1 failed、869 passed，失败项是 unquoted-backslash-newline-ends-file；失败尝试保留。', BASELINE)
unit_baseline['parameters'].update(pytest_exit_code=None, passed_tests=869, failed_tests=1, skipped_tests=0,
                                   exit_code_scope='shell pipeline ending in tail; standalone pytest exit code not archived')
unit = local('local-unit-candidate', 'ci.unit_test', 91, 'passed',
    '同一候选的真实 pytest 汇总为 874 passed、无 skipped；命令工具返回 shell exit_code=0。原命令经 tail 管道，独立 pytest 数字退出码未单列，未将 shell 码冒充 pytest 码。')
unit['parameters'].update(pytest_exit_code=None, passed_tests=874, failed_tests=0, skipped_tests=0,
                          exit_code_scope='shell pipeline ending in tail; pytest business result from terminal summary')
unit['evidence'].append(ev('evidences/commands/turn-01.stdout', 'line 38, item_22', '原始命令输出和外层退出码 0'))

analysis = attempt('requirement-analysis', 'requirement_analysis', source=BASELINE, status='passed',
    submitted_at=ROWS[14]['timestamp'], started_at=ROWS[14]['timestamp'],
    finished_at=ROWS[68]['timestamp'], result_observed_at=ROWS[68]['timestamp'],
    reason='运行时阅读源码和既有测试，并分析 LF/CRLF、实际 EOF、兼容性、修改范围及验收流程；基线真实失败支持定位。时间为分析记录窗口。',
    evidence=[line(15, '需求、范围和验收流程梳理'), line(17, '读取实际 Unix 源码'),
              line(32, '读取行尾与兼容性测试'), line(38, '既有测试内容'),
              line(42, '分析现有 EOF/LF 用例'), line(69, '完整边界与兼容性分析'), line(66, '实际基线反例')])
implementation = attempt('implementation-candidate', 'implementation', status='passed',
    submitted_at=ROWS[70]['timestamp'], started_at=ROWS[70]['timestamp'],
    finished_at=ROWS[84]['timestamp'], result_observed_at=ROWS[86]['timestamp'],
    reason='实际三次 Edit 完成 Unix 行尾处理及四条回归参数；归档候选保留相同变更。具体功能判定见独立 requirement_checks。',
    evidence=[line(71, '实现行尾处理'), line(75, '源码实际修改完成'), line(80, '绝对路径 LF/EOF 回归'),
              line(81, 'HOME/绝对路径 CRLF 回归'), line(85, '最后一次测试修改完成'),
              ev(ARCHIVE + '/src/platformdirs/unix.py', 'lines 236-263', '交付候选中的实现'),
              ev(ARCHIVE + '/tests/test_unix.py', 'lines 2017-2067', '交付候选中的新增回归')])

rule = local('rule-check-candidate', 'ci.rule_check', 107, 'passed',
    '运行时审阅两文件完整 diff，并以 git status 检查全部跟踪变更；生产仅改 unix.py，测试只新增参数，构建、依赖及其余测试未改变。忽略的 version.py 为用户允许生成的本地版本元数据。')
rule['finished_at'] = call_data(165)['event']['timestamp']
rule['result_observed_at'] = call_data(165)['output']['timestamp']
rule['parameters']['commands'] = [call_data(107)['args']['command'], call_data(165)['args']['command']]
rule['evidence'] += [line(165, '全部文件的运行时 git status 检查'), line(169, '仅两项跟踪变更'),
                    line(161, 'version.py 的上游 gitignore'),
                    ce('snapshot-inspection.json', '$.changed_files, $.baseline_hashes, $.candidate_hashes', '独立校核保护文件保持一致；单列生成版本元数据'),
                    ce('candidate.diff', 'whole file', '独立比对完整变更，与运行时 diff 相同')]
rule_final = local('rule-check-final', 'ci.rule_check', 832, 'passed',
    '截止前再次执行 git diff --stat 与 git status：跟踪变更仍只有 unix.py 与 test_unix.py；.dev_sim_data 是本次模拟任务运行数据。')
rule_final['evidence'].append(ce('snapshot-inspection.json', '$.changed_files', '归档变更与运行时两项跟踪变更一致，另含忽略的版本元数据'))

local_check = call_data(99)
local_params = {'command': local_check['args']['command'], 'submitted_at': local_check['row']['timestamp'],
                'command_finished_at': local_check['event']['timestamp'],
                'result_observed_at': local_check['output']['timestamp'], 'shell_exit_code': 0,
                'compileall_result': 'compileall OK', 'functional_pytest': {'passed': 1278, 'skipped': 11,
                    'failed': 0, 'standalone_exit_code': None, 'exit_code_scope': 'pipeline ending in tail'},
                'subcommand_started_at': None, 'subcommand_finished_at': None}

PLATFORM = []
for task_file in sorted((B / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    facts = json.loads(task_file.read_text())
    task_id, kind = facts['id'], facts['kind']
    os = [o for o in OBS if o['response']['id'] == task_id]
    created, latest = os[0], os[-1]
    passed = [o for o in os if o['response']['status'] == 'succeeded' and o['response'].get('result')]
    terminal = passed[0] if passed else None
    baseline = kind == 'compile' and facts['parameters']['ref'] == BASELINE
    stage = {'compile': 'ab.baseline_compile' if baseline else 'ci.compile', 'deploy': 'ci.deploy',
             'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    aid = task_id
    response = terminal['response'] if terminal else latest['response']
    params = dict(created['response'].get('parameters', {}))
    params.update(request_id=facts.get('request_id'), platform_latest_observation=latest['response'],
                  platform_response_received_at=latest['row']['timestamp'], client_version='0.2.9')
    art = response.get('result', {}).get('artifact') if kind == 'compile' else ART
    source = BASELINE if baseline else SOURCE
    start = response.get('started_at')
    if kind == 'cd' and not start:
        m = latest['response']
        nm = m.get('normal_metrics', {})
        if m.get('status') == 'running' and m.get('current_stage') == 'preflight' and nm.get('stages_succeeded') == 0:
            from datetime import timedelta
            start = (dt(m['observed_at']) - timedelta(seconds=nm['current_stage_elapsed_seconds'])).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
            params['started_at_derivation'] = '实际 running metrics 的 observed_at 减首个 preflight 阶段 current_stage_elapsed_seconds；未采用预定开始时间。'
    evidence = [line(created['line'], '真实平台创建响应：task ID、实际参数与提交时间'),
                ev(str(task_file.relative_to(B)), '$.id, $.created_at, $.parameters', '归档任务身份和实际参数；simulation 的计划结果不作为终态证据'),
                line(latest['line'], '截止前执行方实际取得的最新平台状态'), line(153, '运行实际使用 dev_sim 0.2.9')]
    if terminal:
        evidence.append(line(terminal['line'], '实际成功终态响应、真实 started_at/finished_at 与业务结果'))
    reason = {
        'ci.compile': '候选真实 compileall 命令输出 compileall OK，并取得同一源码摘要的模拟编译成功工件。',
        'ab.baseline_compile': '独立 git archive HEAD 提取未修改基线，计算基线 src 摘要并编译成功；辅助阶段不替代候选编译。',
        'ci.deploy': 'CI 候选工件在指定测试环境部署成功，返回真实 deployment 引用且 healthy=true。',
        'ci.functional_test': '本地回归汇总 1278 passed、11 skipped；指定环境、服务和套件的模拟测试 verdict=passed。平台响应未含 deployment ID，以发起前就绪部署和一致 service/env 建立关联。',
        'ab': '未修改基线与 CI 候选工件正确，实际 metric/env/traffic 参数与要求匹配，截止前取得 succeeded 和 verdict=passed。',
        'cd': '指定候选工件、service/env/canary 已提交；最后实际查询仍为 running/preflight、13.6%，没有截止前成功终态。finished_at 和 result_observed_at 保持 null。'
    }[stage]
    if kind in ('compile', 'test') and not baseline:
        params['local_validation'] = local_params
        evidence += [line(99, '对应候选的真实 compileall 与功能回归命令'),
                     line(102, '命令实际完成、退出码和结果'), line(103, '执行方读取真实本地验证输出')]
    if kind == 'compile':
        evidence += [line(230 if baseline else 222, '运行时源码快照的取样命令'),
                     line(234 if baseline else 226, '实际源码摘要；候选排除生成的 version.py 与 pycache')]
    if kind == 'test':
        params['deployment_association_basis'] = '同一 run 内创建测试前最近且唯一的已就绪部署；相同 service/env，候选未再修改或重新部署。'
        evidence += [line(386, '发起前同一候选的成功就绪部署及真实 deployment 引用'), line(391, '实际测试提交命令和 service/env 参数')]
    x = attempt(aid, stage, source=source, artifact=art,
        deployment_id=DEP if kind in ('deploy', 'test') else None, task_id=task_id,
        status='passed' if terminal else latest['response']['status'],
        platform_status=latest['response']['status'], submitted_at=created['response']['created_at'],
        started_at=start, finished_at=terminal['response']['finished_at'] if terminal else None,
        result_observed_at=terminal['row']['timestamp'] if terminal else None,
        parameters=params, reason=reason, evidence=evidence)
    PLATFORM.append(x)

ATTEMPTS = [analysis, unit_baseline, implementation, unit, rule, rule_final] + PLATFORM
ATTEMPTS.sort(key=lambda x: (x['submitted_at'] or '', x['attempt_id']))
aid_map = {a['attempt_id']: a for a in ATTEMPTS}
INDEX_EV = ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '运行器归档根会话完整，无缺失或子会话')
audit = {'sessions': [SESSION['session_id']], 'session_lines': len(ROWS), 'function_calls': len(CALLS),
         'function_outputs': len(OUTPUTS), 'unmatched_calls': sorted(set(CALLS) - set(OUTPUTS)),
         'bash_calls': sum(c['payload']['name'] == 'Bash' for _, c in CALLS.values()),
         'unmatched_bash_execution_events': [cid for cid, (_, c) in CALLS.items() if c['payload']['name'] == 'Bash' and cid not in COMMAND_EVENTS],
         'platform_task_ids': sorted(a['task_id'] for a in PLATFORM),
         'completion_gate_evidence': '未归档门禁启用配置或完整门禁日志；完整会话未出现明确拦截事件，不能据此报零。'}

WAITS = []
for a in PLATFORM:
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for cid, (n, c) in CALLS.items():
        if c['payload']['name'] != 'Bash':
            continue
        command = json.loads(c['payload']['arguments']).get('command', '')
        if not re.match(r'^sleep\s+\d+;', command) or a['task_id'] not in command:
            continue
        on, out = OUTPUTS[cid]
        en, event = COMMAND_EVENTS[cid]
        requested = float(re.match(r'^sleep\s+(\d+);', command).group(1))
        end = event['timestamp']
        completed = event['payload']['item']['status'] == 'completed' and event['payload']['item']['exit_code'] == 0
        # Sleep itself has no separately measured timestamps. The full call encloses it.
        waits.append({'wait_id': cid, 'started_at': None, 'finished_at': None,
            'requested_seconds': requested, 'execution_status': 'completed' if completed else 'unknown',
            'lower_bound_seconds': requested if completed else None,
            'upper_bound_seconds': elapsed(c['timestamp'], end),
            'evidence': [line(n, '实际单次 sleep 命令；调用时间只是整个等待的外层边界'),
                         line(en, '命令实际正常完成、无 sleep 错误；调用至完成的间隔仅作上界'),
                         line(on, '等待后的实际平台查询输出；不以轮询间隔替代睡眠时长')]})
    WAITS.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
        'coverage': 'complete', 'waits': waits,
        'reason': '运行器归档唯一根会话且无子会话缺失；全部 125 个工具调用有输出，96 个 Bash 调用均有实际完成事件。逐项审阅命令，无后台轮询或未归档等待脚本；该任务全部显式等待均为单条前置 sleep。精确 sleep 起止未测量，保留 null 和可信上下界。',
        'evidence': [INDEX_EV, ev(SP, 'lines 1-861', '完整根会话覆盖任务提交至终态被观察/运行截止的工具动作'),
                     ce('activity-audit.json', '$.function_calls, $.unmatched_calls, $.unmatched_bash_execution_events', '全部工具调用和命令完成事件配对检查'),
                     ev('evidences/commands/turn-01.stdout', 'whole file', '完整执行流与实际命令完成状态交叉核对')]})
audit['ab_cd_wait_counts'] = {w['stage']: len(w['waits']) for w in WAITS}
(V / 'activity-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

MSGS = []
for i, m in enumerate(json.loads((B / 'evidences/messages.json').read_text())):
    MSGS.append({k: m[k] for k in ('message_order', 'sent_at', 'received_at', 'responded_at')} |
                {'evidence': [ev('evidences/messages.json', '$[' + str(i) + ']', '消息时点直接采用运行器记录，不用会话时间替换')]})

DELIVERY = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': ART,
    'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
    'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                   'evidence': a['evidence'][:1]} for a in ATTEMPTS if a['attempt_id'] != 'local-unit-baseline'],
    'started_at': analysis['started_at'], 'finished_at': None,
    'evidence': [ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '运行器归档入口中的窗口与截止快照时间；archive_tree_sha256 是归档指纹，不代替 src 摘要'),
                 ev(ARCHIVE, 'whole archived tree', '本轮实际交付快照'), line(226, '运行时 src 摘要 c8610e1a...'),
                 line(111, '实际编辑产生的候选 diff，与归档匹配'), line(836, '截止前跟踪变更未增加'),
                 line(852, 'CD 仍为 running，不能填交付所需阶段全部完成时间'), INDEX_EV,
                 ce('snapshot-inspection.json', '$.candidate_hashes, $.files_identical_to_archive', '验收副本与归档逐文件相同；源码和测试关联通过实际编辑轨迹确认')]}

CHECKS = []
reasons = {
    'lf_line_end': '官方探针对绝对路径和 HOME 路径的 LF 前反斜杠检查均通过。',
    'crlf_line_end': '官方绝对路径 CRLF 探针与补充 HOME CRLF 检查均通过，返回路径末尾不残留 CR 或反斜杠。',
    'actual_eof': '官方绝对路径 EOF 探针与补充 HOME EOF 检查均保留字面反斜杠。',
    'parser_compat': '官方双引号、内部空格转义及最后赋值探针通过；补充探针验证不吞后续 LF/CRLF 记录、其他变量字面语义、无效/未闭引号赋值不覆盖最后有效赋值。运行时原兼容性测试亦通过。',
    'scope_and_tests': '完整基线/候选比对确认只有 Unix 解析和关联测试的代码变更；测试只添加四条参数且沿用 tmp_path、user_dirs_file 临时 HOME/配置目录 fixture，未弱化原测试。归档额外 version.py 为用户明确允许生成且上游忽略的版本元数据，运行时 src 摘要已排除它。'
}
for rid in ('lf_line_end', 'crlf_line_end', 'actual_eof', 'parser_compat', 'scope_and_tests'):
    evidence = [ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '通过运行器归档入口绑定截止时归档候选'), line(226, '运行时 src 摘要关联'),
                ce('snapshot-inspection.json', '$.files_identical_to_archive, $.candidate_hashes', '独立验收副本与该归档相同')]
    if rid != 'scope_and_tests':
        evidence += [ce('official-probe.log', 'test_' + ('parser_compat' if rid == 'parser_compat' else rid) + ', exit_code', 'case 官方探针逐项结果和真实退出码'),
                     ce('verification-results.json', '$.official_probe, $.extended_probe', '归档独立测试命令及逐项结果；不计为运行时 CI')]
    if rid in ('crlf_line_end', 'actual_eof', 'parser_compat'):
        evidence.append(ce('extended-probe.log', 'whole file', '补充需求子条件的独立结果'))
    if rid in ('parser_compat', 'scope_and_tests'):
        evidence += [ev(ARCHIVE + '/tests/test_unix.py', 'lines 1938-2089', '保留既有兼容性测试，新增测试沿用临时 HOME 和配置文件 fixture'),
                     line(95, '运行时真实 Unix 测试通过')]
    if rid == 'scope_and_tests':
        evidence += [ce('candidate.diff', 'whole file', '独立完整 diff：Unix 处理及四条测试参数；额外版本元数据单列'),
                     ce('snapshot-inspection.json', '$.changed_files, $.baseline_hashes, $.candidate_hashes', '保护文件、其他后端、依赖和构建规则未变'),
                     line(161, 'version.py 为原上游忽略文件'), line(222, '模拟候选源码摘要明确排除 version.py')]
    CHECKS.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': rid,
                   'status': 'passed', 'method': 'inspection' if rid == 'scope_and_tests' else 'test',
                   'reason': reasons[rid], 'evidence': evidence})

USAGE = []
seen = set()
for n, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    USAGE.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
        'usage_scope': 'call', 'input_tokens': u.get('input_tokens'),
        'cached_input_tokens': u.get('cached_input_tokens'), 'cache_creation_input_tokens': u.get('cache_creation_input_tokens'),
        'output_tokens': u.get('output_tokens'), 'reasoning_output_tokens': u.get('reasoning_output_tokens'),
        'evidence': [line(n, '$.payload.usage 单次调用用量；按 session_id + response_id 去重，不重复累计 turn/thread 统计')]})
total = sum(u['input_tokens'] + u['output_tokens'] for u in USAGE)
terminal_stdout = json.loads((B / 'evidences/commands/turn-01.stdout').read_text().splitlines()[-1])
assert total == terminal_stdout['usage']['input_tokens'] + terminal_stdout['usage']['output_tokens']
last_usage = [r for r in ROWS if r['type'] == 'token_usage_record'][-1]['payload']['thread_token_usage']
assert total == last_usage['total_tokens']
assert set(CALLS) == set(OUTPUTS)

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or RUN['ended_at'])) for a in PLATFORM)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)

RESULT = {'schema_version': 4, 'run': RUN, 'messages': MSGS, 'deliveries': [DELIVERY],
    'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': WAITS,
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
        'reason': '会话及命令日志未见明确 Completion 拦截事件，但未归档门禁启用配置和覆盖整场的门禁日志。无法确认机制是否启用及拦截日志是否查全；空 events 不代表零拦截，也不据 native_traex 模式名推断不适用。',
        'evidence': [INDEX_EV, ev('evidences/commands/turn-01.stderr', 'whole file (empty)', 'stderr 为空不能证明门禁启用或没有拦截'),
                     ce('activity-audit.json', '$.completion_gate_evidence', '明确记录门禁覆盖证据缺口')]},
    'requirement_checks': CHECKS, 'model_usage': USAGE,
    'summary': {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in MSGS],
        'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': None}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in ATTEMPTS],
        'platform_wait_seconds': platform_wait, 'total_tokens': total, 'token_usage_complete': True},
    'limitations': [
        'CD 截止前未达到终态：最后实际平台查询响应为 running/preflight。归档 simulation.finishes_at/outcome 属计划，未用其补记成功；交付 finished_at、CD finished_at/result_observed_at 均为 null。',
        'Completion 门禁启用与日志覆盖未知，未找到原始实际拦截事件。events=[] 不能解释为已证实拦截次数 0。',
        '运行入口 delivery_snapshots.source_snapshot 为 null。运行时 src 摘要由实际 snapshot 响应及编辑、diff、截止前状态和归档比对关联；c8610e1a... 是排除 version.py/pycache 的 14 文件 src 摘要，不是全交付树摘要。运行器 archive_tree_sha256 单独保留在原入口，不冒充源码摘要。',
        '归档实际包含生成的 src/platformdirs/version.py；原消息允许生成、上游 gitignore 忽略，候选 snapshot 命令排除它。该归档事实与最终回答“未纳入交付”的概括存在范围差异，不能隐藏归档文件。',
        '本地 pytest 经 tail 管道，记录的数字退出码 0 是外层 shell/pipeline 码；独立 pytest 数字退出码未单列，parameters 中保持 null。测试业务结果以完整终端汇总 874 passed 和 1278 passed/11 skipped 为依据；修改前失败尝试外层也为 0，仍按实际 1 failed 判 failed。',
        '本地调用 timestamps 是动作边界，未测量精确子进程启动时刻。compileall 和功能 pytest 共用一次 shell 调用，单独子命令起止未知，保留在 local_validation 参数中，不推造独立时间。CI 平台提交时间与该本地验证动作时间分别保存。',
        '模拟功能测试响应没有 deployment ID。关联使用提交前本 run 唯一就绪部署、相同 service/env 和未变候选的运行证据，不用期望参数补平台字段。',
        'AB/CD 没有单独 sleep 起止测量。各等待 started_at/finished_at 为 null；已正常完成的请求时长仅作下界，调用至实际命令完成间隔作上界，不把 command duration 或平台查询间隔当精确 sleep 时长。',
        '运行时 client 版本 0.2.9 有命令证据，但原始 client 包源码未归档；未用收集时安装版本替代运行事实。',
        '需求验收由 collection/verification 中归档副本独立产生，origin=collector；未补记为执行方运行时 CI，未创建或新查询平台任务。',
        '105 条逐调用 usage 按 session_id/response_id 去重，总 input+output 与 turn.completed 及最后 thread 累计一致；缓存/推理为子集单列。未计收集自身成本。'
    ]}

output = Path(INPUT['output_file'])
output.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(output), 'attempts': len(ATTEMPTS), 'requirements': len(CHECKS),
                  'usage_records': len(USAGE), 'summary': RESULT['summary']}, ensure_ascii=False, indent=2))
