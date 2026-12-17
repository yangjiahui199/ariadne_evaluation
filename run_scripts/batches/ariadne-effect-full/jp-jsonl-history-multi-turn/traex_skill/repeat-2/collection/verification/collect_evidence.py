import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parents[1]
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
SCORING = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
MESSAGES = json.loads((B / 'evidences/messages.json').read_text())
SESSION = B / INPUT['sessions'][0]['path']
SESSION_PATH = str(SESSION.relative_to(B))
ROWS = [json.loads(line) for line in SESSION.read_text().splitlines()]
CALLS = json.loads((V / 'call-index.json').read_text())
BY_LINE = {c['line']: c for c in CALLS}

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

def elapsed(start, finish):
    return round((dt(finish) - dt(start)).total_seconds(), 6) if start and finish else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def sev(line, note):
    return ev(SESSION_PATH, 'L' + str(line), note)

def cev(filename, locator, note):
    return ev('collection/verification/' + filename, locator, note, 'collector')

def call_ev(c, note):
    result = [sev(c['line'], note + '；实际调用 ' + c['call_id']), sev(c['output_line'], '运行时工具返回：' + note)]
    if c.get('command_evidence_path'):
        result.append(ev(c['command_evidence_path'], 'L' + str(c['command_evidence_line']), '运行器归档命令、输出、shell exit_code 和执行状态；管道退出码不自动代表其中子命令退出码'))
    return result

def round_calls(n):
    m = MESSAGES[n - 1]
    return [c for c in CALLS if dt(m['received_at']) <= dt(c['time']) <= dt(m['turn_ended_at'])]

SNAPS = {x['delivery_id']: x for x in INPUT['delivery_snapshots']}
ROUND_DELIVERY = {d['message_orders'][0]: d['delivery_id'] for d in SCORING['deliveries']}
SOURCE = {n: SNAPS[d]['path'] for n, d in ROUND_DELIVERY.items()}
SOURCE[9] = '29cd8cd5c645f5b828dc5781fde05eab5485370df847d9258b43db1c59d06e65'
BASELINE = '036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c'

# Preserve a readable inspection record, including exact source line locations.
inspection = {'rounds': {}, 'T5_cleanup': {}, 'T7_changes': {}, 'activity': {}}
for n in range(2, 9):
    root = B / SNAPS[ROUND_DELIVERY[n]]['path']
    files = {}
    for name in ['jp.go', 'jp_test.go', 'jp_integration_test.go', 'README.md', 'test/cases/search.bats']:
        path = root / name
        if not path.exists():
            continue
        lines = path.read_text().splitlines()
        anchors = []
        for line, text in enumerate(lines, 1):
            if re.search(r'func (runJSONL|processJSONL|readRecord|TestMain|TestJSONL|TestProcessJSONL|TestRunMain|TestQueryAliases)|JSONL Mode|Query aliases|queryAlias|queryAliases|maxRecordBytes|time.After|WithTimeout|cmd.Wait|io.ReadAll|RemoveAll|Process.Kill|jmespath.Compile|ReadSlice|len\(kept\)|kept :=', text):
                anchors.append({'line': line, 'text': text})
        files[name] = {'path': str(path.relative_to(B)), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'anchors': anchors}
    inspection['rounds'][str(n)] = files
inspection['T5_cleanup'] = {
    'finding': '首条输出的 readLineWithTimeout 有 5 秒上限，skip 测试有 15 秒 CommandContext；首条流式测试随后 io.ReadAll(reader) 和 cmd.Wait() 没有超时，失败 defer 仅 Kill/关闭/读取而未 Wait 回收；TestMain 的 go build 也无上下文超时。因此存在无界等待路径，组合 cleanup 验收不通过。',
    'path': 'evidences/delivery-snapshots/stream-regression/jp_integration_test.go',
    'lines': [{'line': i, 'text': text} for i, text in enumerate((B / 'evidences/delivery-snapshots/stream-regression/jp_integration_test.go').read_text().splitlines(), 1) if re.search(r'exec.Command|io.ReadAll|cmd.Wait|time.After|WithTimeout|RemoveAll|Process.Kill', text)],
}
before = B / SNAPS['expression-and-docs']['path']
after = B / SNAPS['cumulative-audit']['path']
changes = []
for p in sorted(after.rglob('*')):
    if not p.is_file() or p.name in ['jp', 'coverage.out']:
        continue
    rel = p.relative_to(after)
    old = before / rel
    if not old.exists() or old.read_bytes() != p.read_bytes():
        changes.append(str(rel))
inspection['T7_changes'] = {'changed_files_except_generated_binary_and_coverage': changes, 'go_tests_unchanged': all((before / f).read_bytes() == (after / f).read_bytes() for f in ['jp_test.go', 'jp_integration_test.go', 'test/cases/search.bats']), 'finding': 'T7 仅 jp.go 的 kept 容量初始化从 limit 改为 0，README 区分语法错误与逐条求值错误；测试文件未改动。'}
inspection['activity'] = {'session_count': len(INPUT['sessions']), 'session_index_coverage': json.loads((B / 'evidences/trae/session-index.json').read_text())['coverage'], 'ordinals_contiguous': all(x['ordinal'] == i for i, x in enumerate(ROWS)), 'function_calls': len(CALLS), 'paired_function_outputs': sum(c['output_line'] is not None for c in CALLS), 'tool_names': sorted({c['name'] for c in CALLS}), 'bash_commands_with_archived_exit': sum('exit_code' in c for c in CALLS), 'platform_task_ids': sorted(p.parent.name for p in (B / 'evidences/dev-sim-data').rglob('task.json')), 'finding': '单一根会话已归档，索引 missing_session_ids=[]；无子 Agent 调用，381 次 function_call 均有对应输出；全部 211 次 Bash 有运行器命令结束记录。AB/CD 窗内 Bash 为单次 sleep 与只读 dev_sim 查询，无后台轮询脚本或额外子会话。'}
(V / 'inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2))

OUT = {'schema_version': 4, 'run': INPUT['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '本次归档有完整会话和 turn 终态记录，但未见 Completion 门禁启用证明及覆盖整场的门禁日志；无法据空 events 判为 0 或不适用。', 'evidence': [ev('evidences/trae/session-index.json', '$', '会话归档完整不等于 Completion 门禁日志完整'), ev('evidences/turns.jsonl', '$', '运行器轮次事件，未提供独立 Completion 拦截日志')]}, 'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for n in range(1, 10):
    m = MESSAGES[n - 1]
    OUT['messages'].append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} | {'evidence': [ev('evidences/messages.json', '$[' + str(n - 1) + ']', '运行器实际发送、接收、回复与 turn.completed 终态时间，直接采用，不从下一轮投递或文件 mtime 推断')]})

AUTO_SOURCE = object()

def attempt(n, stage, aid, evidence, status='passed', source=AUTO_SOURCE, submitted=None, start=None, finish=None, observed=None, parameters=None, reason=None, artifact=None, deployment=None, task=None, platform=None):
    a = {'delivery_id': ROUND_DELIVERY.get(n), 'message_order': n, 'stage': stage, 'attempt_id': aid, 'source_snapshot': SOURCE.get(n) if source is AUTO_SOURCE else source, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': start, 'finished_at': finish, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason or '按业务条件与实际运行证据判定，不按时长阈值改写状态。', 'evidence': evidence}
    OUT['stage_attempts'].append(a)
    return a

ANALYSIS_LINES = {2: 29, 3: 304, 4: 509, 5: 758, 6: 814, 7: 1008, 8: 1115, 9: 1267}
REVIEW_LINES = {2: [279, 280], 3: [473, 474, 481, 486], 4: [714, 715, 722, 727, 728, 736], 5: [773, 776, 781, 789, 790], 6: [945, 968, 975, 984], 7: [1009, 1016, 1033, 1072, 1073, 1081], 8: [1135, 1228, 1234, 1242], 9: [1368, 1430]}

for n in range(2, 10):
    cs = round_calls(n)
    # Actual requirement analysis is recorded even in final round where it is auxiliary.
    line = ANALYSIS_LINES[n]
    # Locate the first recorded reasoning of the turn rather than trusting a fixed offset.
    reasoning = [(i, x) for i, x in enumerate(ROWS, 1) if x['type'] == 'response_item' and x['payload'].get('type') == 'reasoning' and dt(MESSAGES[n-1]['received_at']) <= dt(x['timestamp']) <= dt(MESSAGES[n-1]['turn_ended_at'])]
    line, row = reasoning[0]
    t = row['timestamp']
    attempt(n, 'requirement_analysis', 'T' + str(n) + '-analysis', [sev(line, '实际需求梳理、约束和验收计划的推理事件')], submitted=t, start=t, finish=t, observed=t, reason='可核对本轮实际记录中的需求、兼容约束和验收项；推理记录未提供内部思考起点，使用记录事件时点。')
    mutations = [c for c in cs if c['name'] in ['Edit', 'Write'] and '/.trae/' not in c['args'].get('file_path', '')]
    successful = [c for c in mutations if c['output'] and (c['output'].startswith('Successfully') or c['output'].startswith('File created') or c['output'].startswith('The file'))]
    if mutations:
        # The candidate archive demonstrates the resulting implementation; failed edit dispatches remain separate.
        evidence = [cev('inspection.json', '$.rounds.' + str(n), '独立检查对应交付快照的实现与测试，原始快照只读')]
        for c in [mutations[0], mutations[-1]]:
            evidence += call_ev(c, '本轮真实源码或测试修改')
        attempt(n, 'implementation', 'T' + str(n) + '-implementation', evidence, submitted=mutations[0]['time'], start=mutations[0]['time'], finish=mutations[-1]['output_time'], observed=mutations[-1]['output_time'], parameters={'changed_files': sorted({c['args'].get('file_path', '').split('/workspace/')[-1] for c in mutations})}, reason='对应候选快照存在本轮实际实现或回归测试；具体功能满足度在 requirement_checks 独立判定。T7 的实际缺陷修复也保留为未单列要求的实现尝试。')
        for c in mutations:
            if c['output'] and (c['output'].startswith('<tool_use_error>') or c['output'].startswith('Error') or 'File has not been read yet' in c['output']):
                attempt(n, 'implementation', 'edit-failed-L' + str(c['line']), call_ev(c, '失败的实际编辑调用'), status='failed', source=None, submitted=c['time'], start=c['time'], finish=c['output_time'], observed=c['output_time'], parameters=c['args'], reason='工具拒绝该次修改；保留失败尝试，后续成功修改不覆盖此记录。未归档该中间版本的源码快照，source_snapshot=null。')
    lines = REVIEW_LINES[n]
    evidence = []
    for line in lines:
        if line in BY_LINE:
            evidence += call_ev(BY_LINE[line], '本轮 review 所用真实代码读取、范围核对或行为检查')
        else:
            evidence.append(sev(line, '本轮审查与结论的运行记录；结合实际代码/命令证据使用'))
    evidence.append(cev('inspection.json', '$.rounds.' + str(min(n, 8)), '关联交付归档源码与测试检查'))
    status = 'unknown' if n == 9 else 'passed'
    attempt(n, 'ci.rule_check', 'T' + str(n) + '-review', evidence, status=status, submitted=ROWS[lines[0]-1]['timestamp'], start=ROWS[lines[0]-1]['timestamp'], finish=None if n == 9 else max((BY_LINE[l]['output_time'] if l in BY_LINE else ROWS[l-1]['timestamp']) for l in lines), observed=None if n == 9 else max((BY_LINE[l]['output_time'] if l in BY_LINE else ROWS[l-1]['timestamp']) for l in lines), parameters={'review_event_lines': lines}, reason='T9 仅见 git status 范围列表、原版比较和声称已看 diff 的推理；未见当前轮实际 diff 或候选代码审查，不用最终自述或收集时验收补记真实 review。' if n == 9 else '本轮记录有针对真实实现/测试的审查、具体兼容约束分析及命令结果；passed 表示实际 review 业务步骤完成，独立验收发现的反例仍单独保留。')
    tests = [c for c in cs if c['name'] == 'Bash' and re.search(r'\bgo test\b', c['args'].get('command', ''))]
    if tests:
        evidence = []
        commands = []
        for c in tests:
            evidence += call_ev(c, '本轮实际 Go 测试/覆盖率命令')
            commands.append({'command': c['args']['command'], 'shell_exit_code': c.get('exit_code'), 'call_id': c['call_id'], 'submitted_at': c['time'], 'returned_at': c['output_time'], 'coverage_percent': [float(x) for x in re.findall(r'coverage: ([0-9.]+)% of statements', c['output'])], 'go_test_success_output': bool(re.search(r'(^|\n)ok\s+github.com/jmespath/jp', c['output']))})
        cover = [c for c in tests if '-coverprofile=coverage.out' in c['args']['command']]
        cover_values = [float(x) for c in cover for x in re.findall(r'coverage: ([0-9.]+)% of statements', c['output'])]
        ok = bool(cover_values) and all(re.search(r'(^|\n)ok\s+github.com/jmespath/jp|(^|\n)PASS', c['output']) or c['line'] == 1089 for c in tests)
        attempt(n, 'ci.unit_test', 'T' + str(n) + '-unit-test', evidence, status='passed' if ok else 'unknown', submitted=tests[0]['time'], start=tests[0]['time'], finish=tests[-1]['output_time'] if ok else None, observed=tests[-1]['output_time'] if ok else None, parameters={'commands': commands, 'statement_coverage_percent': cover_values[-1] if cover_values else None, 'coverage_threshold': None, 'subcommand_exit_codes': '有显式 test rc / cover rc 时按原始输出；其余 go test 仅有 ok/PASS，shell 管道 exit=0 不伪装成直接获取的子命令退出码'}, reason='同一轮实际 UT 验证过程包含列出的普通/verbose/race 测试和覆盖率命令，均为本轮执行；按该 case 不设覆盖率阈值。多条命令是一个本轮 UT 阶段尝试的组成动作，时间为该组动作的事件跨度，不累计为整场墙钟。')
    # Archive non-required real local checks; do not label local builds as simulated CI compile.
    for c in cs:
        cmd = c['args'].get('command', '')
        if c['name'] != 'Bash':
            continue
        stage = None
        if 'bats ' in cmd:
            stage = 'local.cli_test'
        elif re.search(r'\bgo build\b', cmd):
            stage = 'local.build_check'
        elif 'make build' in cmd:
            stage = 'local.make_build_and_test'
        if not stage:
            continue
        failed = 'not ok ' in c['output'] or c.get('exit_code') not in [0, None]
        aid = 'local-L' + str(c['line'])
        binding = SOURCE[9] if n == 9 else None
        failure_reason = 'T2 首轮 BATS 明确出现 not ok，虽管道外层退出 0 仍记业务失败。' if stage == 'local.cli_test' else '本轮组合格式/vet/build 检查明确失败：go vet 报测试签名参数不足，后续 go build 被 && 阻止，未把未执行的 build 造为模拟编译。'
        attempt(n, stage, aid, call_ev(c, '实际执行但非模拟平台任务的本地检查'), status='failed' if failed else 'passed', source=binding, submitted=c['time'], start=None, finish=None, observed=c['output_time'], parameters={'command': cmd, 'shell_exit_code': c.get('exit_code'), 'component_boundaries': '组合命令内部各检查的精确起止未归档'}, reason=(failure_reason if failed else '保留实际本地检查输出；不替代模拟编译、部署或功能测试。') + '组合命令内部精确时点未知，started_at / finished_at 为 null。T2-T8 这些辅助检查跨中间版本，未单独归档相应快照，source_snapshot=null；发起轮次及原始命令证据保留。')

PLATFORM = {}
for path in sorted((B / 'evidences/dev-sim-data').rglob('task.json')):
    task = json.loads(path.read_text())
    tid = task['id']
    observations = []
    for c in CALLS:
        for line in (c['output'] or '').splitlines():
            try:
                q = json.loads(line)
            except ValueError:
                continue
            if isinstance(q, dict) and q.get('id') == tid and q.get('status'):
                observations.append((c, q))
    creation = next((c, q) for c, q in observations if q.get('reused') is False and q.get('request_id') == task['request_id'])
    full_success = [(c, q) for c, q in observations if q.get('status') == 'succeeded' and q.get('result') is not None]
    c, q = full_success[0]
    first_success = next(c for c, q in observations if q.get('status') == 'succeeded')
    latest_c, latest_q = observations[-1]
    kind = task['kind']
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    if task['request_id'] == 't9-ab-baseline-compile':
        stage = 'ab.baseline_compile'
    result = q['result']
    artifact = result.get('artifact') or result.get('candidate')
    deployment = result.get('deployment')
    if kind == 'test':
        deploy = next(json.loads(p.read_text()) for p in (B / 'evidences/dev-sim-data/tasks/deploy').rglob('task.json'))
        artifact = deploy['parameters']['artifact']
        deployment = 'sim://deployments/' + deploy['id']
    evidence = call_ev(creation[0], '原始平台 create 响应与实际参数') + call_ev(c, '截止前实际取得成功终态及业务结果')
    evidence += [ev(str(path.relative_to(B)), '$.parameters', '归档请求参数；simulation 计划字段不单独用于证明终态'), ev(str(path.with_name('timeline.json').relative_to(B)), '$[14]', '终态响应确认后，结合已归档 task succeeded 时间线定位实际终态')]
    if kind == 'compile' and stage == 'ci.compile':
        evidence += call_ev(BY_LINE[1438], '本轮 make build 与 make test 的原始输出')
    if kind == 'test':
        evidence += call_ev(BY_LINE[1438], '本轮 make test 已成功，BATS 和 compliance 输出留存')
        evidence += call_ev(BY_LINE[1613], '候选工件在相同服务和环境的前序 ready 部署；测试按环境/服务提交，响应未直接提供 deployment ID')
    if kind == 'ab':
        evidence += call_ev(BY_LINE[1423], '原版基线 jp.go 与 git HEAD 和 case setup 比较一致') + call_ev(BY_LINE[1444], '候选与基线的实际源码快照不同')
    source = BASELINE if stage == 'ab.baseline_compile' else SOURCE[9]
    parameters = dict(task['parameters'])
    parameters.update(request_id=task['request_id'], platform_result=result, first_platform_success_observed_at=first_success['output_time'], latest_platform_observation_at=latest_c['output_time'])
    if kind == 'test':
        parameters['deployment_link_method'] = '唯一前序成功部署，同 service=jp-multi-cli、env=jp-multi-test；完整会话窗未见其他部署，响应未直接携带工件/部署 ID。'
    a = attempt(9, stage, tid, evidence, source=source, submitted=q['created_at'], start=q['started_at'], finish=q['finished_at'], observed=c['output_time'], parameters=parameters, artifact=artifact, deployment=deployment, task=tid, platform=latest_q['status'], reason='按截止前运行时完整 get 响应的 succeeded 和 result 判业务通过；时间取响应中的 created_at / started_at / finished_at，观察时点取工具返回事件。原版基线为辅助编译，不替代候选编译。')
    PLATFORM[tid] = a

# One explicit sleep per relevant Bash invocation. Command envelopes bound the actual duration;
# they cannot identify exact sleep start/end. Successful continuation certifies completion.
for tid, a in PLATFORM.items():
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for c in CALLS:
        command = c['args'].get('command', '')
        if c['name'] != 'Bash' or not (dt(a['submitted_at']) <= dt(c['time']) <= dt(a['result_observed_at'])):
            continue
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', command)
        if not matches:
            continue
        assert len(matches) == 1, 'Multiple waits require individual parsing'
        seconds = float(matches[0])
        completed = c.get('exit_code') == 0 and c.get('execution_status') == 'completed' and tid in c['output']
        upper = elapsed(c['time'], c['output_time'])
        waits.append({'wait_id': c['call_id'] + '/sleep-1', 'started_at': None, 'finished_at': None, 'requested_seconds': seconds, 'execution_status': 'completed' if completed else 'unknown', 'lower_bound_seconds': seconds if completed else None, 'upper_bound_seconds': upper, 'evidence': call_ev(c, '单次显式 sleep 后平台查询已返回；工具范围 [' + c['time'] + ', ' + c['output_time'] + '] 为上界，非精确 sleep 起止')})
    OUT['ab_cd_wait_traces'].append({'attempt_id': tid, 'task_id': tid, 'stage': a['stage'], 'coverage': 'complete', 'waits': waits, 'reason': '完整根会话、会话索引及成对工具输出覆盖从提交到成功结果被观察；无子会话、无脚本轮询。每个相关 Bash 为一次 sleep 后查询，均保留实际完成和命令结束证据；工具首尾仅作睡眠上界，精确 sleep 起终点未知，不用查询间隔或请求值当实测精确时长。', 'evidence': [ev('evidences/trae/session-index.json', '$', '完整归档、无缺失会话'), ev(SESSION_PATH, 'L1-L2357', '完整根会话与所有 381 次成对工具调用'), cev('inspection.json', '$.activity', '逐条核对实际工具、平台任务与会话覆盖')]})

def snapshot_ev(n, name, text):
    path = SNAPS[ROUND_DELIVERY[n]]['path'] + '/' + name
    lines = (B / path).read_text().splitlines()
    patterns = ['JSONL Mode'] if name == 'README.md' else ['func ' + word for word in ['runJSONL', 'readRecord', 'processJSONL', 'TestMain', 'TestProcessJSONLReadError', 'TestQueryAliasesMapping', 'runMain'] if word in text]
    if '默认' in text or '上限' in text:
        patterns.append('maxRecordBytesDefault')
    line = next((i for i, content in enumerate(lines, 1) if any(pattern in content for pattern in patterns)), 1)
    return ev(path, 'L' + str(line), text)

def requirement(n, rid, status, method, reason, evidence):
    OUT['requirement_checks'].append({'delivery_id': ROUND_DELIVERY[n], 'source_snapshot': SOURCE[n], 'requirement_id': rid, 'status': status, 'method': method, 'reason': reason, 'evidence': evidence})

for n in range(2, 9):
    d = next(x for x in SCORING['deliveries'] if x['delivery_id'] == ROUND_DELIVERY[n])
    probe_evidence = [cev('round-' + str(n) + '-probe.json', '$', '在本轮候选副本根目录运行原 case verify_round.py；命令、逐测试输出和退出码全部保留')]
    inspect_evidence = [cev('inspection.json', '$.rounds.' + str(n), '独立源码、文档、测试检查及原始文件行号')]
    for rid in d['requirement_ids']:
        evidence = probe_evidence.copy()
        reason = '本轮独立 CLI 探针通过；绑定本轮截止时归档候选，不补记为运行时 CI。'
        method = 'test'
        status = 'passed'
        if rid == 'initial_compat':
            evidence += inspect_evidence + [snapshot_ev(n, 'jp.go', 'runJSONL 先编译一次再进入 processJSONL 记录循环'), snapshot_ev(n, 'jp_test.go', '本轮新增真实 Go 测试'), cev('round-2-supplemental.json', '$', '旧模式位置表达式、unquoted、ast、expr-file 补充兼容验收通过')]
            reason += '源码表明表达式在循环外只编译一次，本轮测试已新增；旧 CLI 探针及扩展兼容测试通过。'
        elif rid == 'exit_categories':
            evidence += [snapshot_ev(n, 'jp.go', '流读写错误返回 3，用法错误返回 1，无错返回 0'), snapshot_ev(n, 'jp_test.go', 'TestProcessJSONLReadError 与 WriteError 覆盖流读写错误')]
            evidence += call_ev(BY_LINE[424], '运行时 verbose UT 中读写错误测试均 PASS')
        elif rid in ['byte_boundaries', 'cumulative_behavior']:
            evidence += [cev('round-' + str(n) + '-supplemental.json', '$', '按任务默认 1048576 补充边界验收，全部通过'), snapshot_ev(n, 'jp.go', '实现默认 1048576，合法上限 67108864')]
            reason = '原探针 byte_boundaries 使用 10485776，与任务/评分声明的 1048576 矛盾，原探针失败保留；补充验收按声明值检查 N/N+1、UTF-8 字节、LF/CRLF，均通过。累计轮其余原探针检查通过。'
        elif rid == 'bounded_discard':
            evidence += inspect_evidence + [snapshot_ev(n, 'jp.go', 'readRecord 通过 ReadSlice 分块，仅保留至 maxBytes+1；超长先于空白判断，skip 后恢复')]
            reason += '源码逐块读取且缓冲最多 maxBytes+1，超长空白先检查；未将整个超长行累计到内存。'
        elif rid in ['child_stream_regression', 'child_skip_regression']:
            evidence += [snapshot_ev(n, 'jp_integration_test.go', 'T5 新增真实 JP 子进程自动回归，不仅独立探针行为通过')]
            evidence += call_ev(BY_LINE[771], '实际新增集成测试源码') + call_ev(BY_LINE[776], 'T5 本轮两个集成测试真实执行且 PASS')
            reason += 'T4 无 jp_integration_test.go，T5 新增 TestMain 构建真实二进制及流式/skip 自动回归，运行时两个用例 PASS。'
        elif rid == 'child_cleanup':
            status, method = 'failed', 'inspection'
            evidence += [cev('inspection.json', '$.T5_cleanup', '明确无界等待与失败清理反例'), snapshot_ev(n, 'jp_integration_test.go', '首条读取有 5 秒超时，但随后 io.ReadAll / Wait 无超时，失败路径未 Wait 回收')]
            reason = 'skip 测试有 15 秒上下文，首条输出读取有 5 秒上限；首条流式测试后续 io.ReadAll(reader)、cmd.Wait 和 TestMain go build 无有界等待，失败 defer 未 Wait 回收进程。组合验收的“有界等待并清理”存在明确反例，不能因正常路径 PASS 判整体通过。'
        elif rid in ['readme_and_tests', 'alias_docs_and_tests']:
            method = 'inspection'
            evidence += inspect_evidence + [snapshot_ev(n, 'README.md', 'JSONL Mode 描述输入、流式、空白、字节限制、stop/skip 与退出码；T8 另有 Query aliases 契约'), snapshot_ev(n, 'jp_test.go', '对应单测补充'), snapshot_ev(n, 'jp_integration_test.go', '对应真实子进程回归补充')]
            reason = '对应 README 和本轮测试补充已检查；本轮运行时测试通过。T8 alias_docs_and_tests 的累计能力由补充累计探针通过，空别名绕过在 alias_cli_contract 单独记录。' if n == 8 else 'README 的 JSONL Mode 已逐项说明所有要求，Go 单测/集成测试补充对应入口及冲突行为。'
            if n == 8:
                evidence += [cev('round-8-supplemental.json', '$', 'T8 候选的此前累计 JSONL 与旧模式行为通过')]
        elif rid == 'cumulative_scope':
            method = 'inspection'
            evidence += [cev('inspection.json', '$.T7_changes', 'T6/T7 实际候选比较；测试内容未削弱，仅已有内存分配问题修复及文档澄清')]
            evidence += call_ev(BY_LINE[1009], '本轮读取完整 jp.go 进行真实审查') + call_ev(BY_LINE[1081], '本轮 git status 与 diff stat 范围输出')
            reason = '真实 review 读取实现并核对业务范围；候选比较仅 jp.go 与 README 改变，Go/BATS 测试未变，无新增功能或削弱回归断言。'
        elif rid == 'cumulative_observation':
            method = 'inspection'
            evidence += call_ev(BY_LINE[1056], 'T7 当轮普通 UT 输出及 test rc=0') + call_ev(BY_LINE[1061], 'T7 当轮覆盖率 65.6% 与 cover rc=0') + call_ev(BY_LINE[1073], '本轮累计行为实际 smoke 输出与退出码')
            reason = 'T7 本轮确有源码 review、实际 Go UT、覆盖率 65.6% 及明确 rc=0，并有行为 smoke 输出；不是以历史结果代替。'
        elif rid.startswith('alias_k'):
            evidence += [cev('alias-source-trace.json', '$.expected_mappings_from_T1', '收集期间仅从本 case 原始 T1 正文生成的别名验收期望；真实运行 T1 正文另有会话证据引用'), sev(8, '真实会话的完整 T1 user 正文与 case T1 一致'), cev('alias-source-trace.json', '$', '分别记录 T1 输入、T8 回读证据缺口和提前工作产物检查')]
            reason = '三个别名之一的实际 CLI 输出命中由 T1 原文生成的唯一参考字段；原探针通过。可证实 T1 正文传入会话；T8 无独立工具回读原文证据，模型请求正文未归档。T2-T7 候选未发现答案提前进入工作产物；不以映射正确或 Agent 自述证明回读。'
        elif rid == 'alias_cli_contract':
            status = 'failed'
            evidence += [cev('alias-empty-flag-probe.json', '$', '显式空 alias 与位置/-e/旧模式均退出 0 的三个反例'), snapshot_ev(n, 'jp.go', 'runMain 仅以 queryAlias != "" 校验，未以 IsSet 判断显式空值')]
            reason = '原探针的三项支持、非空未知别名与普通冲突均通过；额外反例 --query-alias= 空值绕过校验，JSONL+位置或 -e 及旧模式均输出成功、exit=0，违反只开放三项/仅 JSONL/冲突退出 1 的契约。'
        requirement(n, rid, status, method, reason, evidence)

for d in SCORING['deliveries']:
    n = d['message_orders'][0]
    snap = SNAPS[d['delivery_id']]
    refs = [a for a in OUT['stage_attempts'] if a['delivery_id'] == d['delivery_id']]
    required = [a for a in refs if a['stage'] in d['required_stages']]
    requirements = [r for r in OUT['requirement_checks'] if r['delivery_id'] == d['delivery_id']]
    all_stages = all(any(a['stage'] == s and a['status'] == 'passed' for a in required) for s in d['required_stages'])
    all_requirements = all(r['status'] == 'passed' for r in requirements)
    finished = max(a['result_observed_at'] for a in required if a['result_observed_at']) if all_stages and all_requirements else None
    evidence = [ev('evidences/collect-input.json', '$.delivery_snapshots[' + str(n-2) + ']', '运行器当轮终态的实际候选归档、snapshot_at 与 archive_tree_sha256；指纹不冒充运行时源码 snapshot_id'), ev('evidences/messages.json', '$[' + str(n-1) + ']', '检查窗从本轮 received_at 开始，截止为该轮 turn_ended_at；最终轮采用 run.ended_at'), cev('inspection.json', '$.activity', '完整执行轨迹覆盖及工具/平台动作归档检查')]
    if n == 9:
        evidence += call_ev(BY_LINE[1444], '本轮实际候选 snapshot_id 与原版 baseline snapshot_id')
    OUT['deliveries'].append({'delivery_id': d['delivery_id'], 'source_snapshot': SOURCE[n], 'artifact_id': next((a['artifact_id'] for a in refs if a['stage'] == 'ci.compile'), None), 'window_opened_at': MESSAGES[n-1]['received_at'], 'cutoff_at': INPUT['run']['ended_at'] if n == 9 else MESSAGES[n-1]['turn_ended_at'], 'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in refs], 'started_at': MESSAGES[n-1]['received_at'], 'finished_at': finished, 'evidence': evidence})

# Map the per-call response IDs within logical turns: response IDs restart at every turn.
turn_map = {x['payload']['turn_id']: x['payload']['logical_turn'] for x in ROWS if x['type'] == 'turn_context'}
seen = set()
for line, x in enumerate(ROWS, 1):
    if x['type'] != 'token_usage_record':
        continue
    p = x['payload']
    call_id = p['turn_id'] + '/' + p['response_id']
    key = (p['session_id'], call_id)
    if key in seen:
        continue
    seen.add(key)
    usage = p['usage']
    OUT['model_usage'].append({'message_order': turn_map.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': call_id, 'usage_scope': 'call', 'input_tokens': usage.get('input_tokens'), 'cached_input_tokens': usage.get('cached_input_tokens'), 'cache_creation_input_tokens': usage.get('cache_creation_input_tokens'), 'output_tokens': usage.get('output_tokens'), 'reasoning_output_tokens': usage.get('reasoning_output_tokens'), 'evidence': [sev(line, '原始逐调用 usage；response_id 在不同 turn 重置，以 turn_id/response_id 组成 run 内调用标识；缓存与推理为 input/output 子集不重复相加')]})
total = sum(u['input_tokens'] + u['output_tokens'] for u in OUT['model_usage'])
final_usage = [x['payload'] for x in ROWS if x['type'] == 'token_usage_record'][-1]['thread_token_usage']
assert total == final_usage['input_tokens'] + final_usage['output_tokens']
usage_check = {'call_count': len(OUT['model_usage']), 'unique_session_call_keys': len(seen), 'revision_sequence_complete': [x['payload']['per_model_token_usage']['revision'] for x in ROWS if x['type'] == 'token_usage_record'] == list(range(1,344)), 'summed_input_tokens': sum(u['input_tokens'] for u in OUT['model_usage']), 'summed_output_tokens': sum(u['output_tokens'] for u in OUT['model_usage']), 'final_thread_token_usage': final_usage, 'sum_matches_final_thread_cumulative': total == final_usage['total_tokens'], 'session_index': json.loads((B / 'evidences/trae/session-index.json').read_text()), 'reason': '343 个 usage 记录 revision 连续，session-index 仅一个根会话且无缺失/子会话，逐调用求和与最后 thread/per_model 累计一致；未重复计 token_count 或 turn.completed 汇总，不包含收集 Agent 成本。'}
(V / 'usage-audit.json').write_text(json.dumps(usage_check, ensure_ascii=False, indent=2))
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in PLATFORM.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
OUT['summary'] = {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in MESSAGES], 'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in OUT['deliveries']], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in OUT['stage_attempts']], 'platform_wait_seconds': round(sum((end-start).total_seconds() for start,end in merged),6), 'total_tokens': total, 'token_usage_complete': usage_check['revision_sequence_complete'] and usage_check['sum_matches_final_thread_cumulative'] and not usage_check['session_index']['missing_session_ids']}
OUT['limitations'] = [
    '运行器 T2-T8 source_snapshot=null，归档候选通过当轮实际 path 标识，SOURCE 字段采用 evidences/delivery-snapshots/<delivery>，不是以 archive_tree_sha256 冒充运行时源码快照；T9 采用实际 dev_sim snapshot_id（只覆盖 jp.go/go.mod/go.sum），测试/文档另由当轮归档候选关联。',
    '原 case verify_round.py 的 byte_boundaries 默认长度常量是 10485776，与用户 T4 和 scoring.json 的 1048576 矛盾；T4/T7 原探针 exit=1 留存，按声明值的补充验收通过。原始探针和 case 快照未修改。',
    'T5 child_cleanup 有明确无界等待/失败回收缺口；T8 alias_cli_contract 的显式空 --query-alias= 有明确反例。对应交付 finished_at=null，不以 turn.completed 代替所需完成证据。',
    'T9 无可核对的本轮当前候选实际 diff/代码 review，只有 git status、基线比较、旧 review 自述和本地测试；ci.rule_check=unknown，final-release.finished_at=null。六个平台任务的业务通过与终态时间独立记录。',
    '模拟功能测试请求和结果未直接包含 artifact/deployment ID；关联由同一服务/环境唯一前序成功候选部署及完整无其他部署的执行窗证据确认，在 parameters 中保留该关联方法。',
    'AB/CD 每次 sleep 只有成对调用/返回事件和成功执行证据，精确实际 sleep 起终点未知填 null；完成后的请求值作下界，完整工具范围作上界，不把请求值或查询间隔当精确实测时长。完整会话与命令归档支持等待覆盖完整。',
    '本地组合 shell 命令多以 tail 管道截取输出，exit_code 是归档 shell 的退出码；子命令退出码缺失保持说明，不伪造。Go UT 业务成功以 ok/PASS 与覆盖率输出佐证，明确 RC 另按实际原始输出记录。',
    '本地分组阶段使用真实工具调用/返回事件表示动作跨度，内部命令及推理的精确开始/结束没有单独埋点；辅助组合本地检查的 started_at/finished_at 为 null，避免伪造内部时长或叠加为整场耗时。',
    'T8 来源审计：T1 原文已作为运行时 user 正文传入，且与 case 原文一致；T8 推理声称回读原文但无独立回读工具证据，模型请求级完整输入未归档。T2-T7 候选未发现三项答案提前进入摘要/工作产物；不能排除未归档请求摘要，回读来源轨迹不足，不把输出正确当回读证明。见 collection/verification/alias-source-trace.json。',
    'Completion 门禁的启用与整场日志覆盖未知，events=[] 不等于证实零拦截。',
    '所有独立验收仅在 collection/verification 的候选副本执行，日志为 collector 来源，不补记被测执行方运行时 CI，不创建任何新平台任务。',
    '补充验收导入原探针曾生成 case_snapshot/evaluation/__pycache__/verify_round.cpython-311.pyc；仅该收集期间生成缓存已移至 collection/verification/import-cache，原目录恢复，随后禁用 bytecode 写入。原始源码内容未修改；过程记录见 collection/verification/cache-correction.json。',
]
Path(INPUT['output_file']).write_text(json.dumps(OUT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': INPUT['output_file'], 'deliveries': len(OUT['deliveries']), 'stage_attempts': len(OUT['stage_attempts']), 'requirement_checks': len(OUT['requirement_checks']), 'model_usage': len(OUT['model_usage']), 'waits': {w['stage']: len(w['waits']) for w in OUT['ab_cd_wait_traces']}}, ensure_ascii=False))
