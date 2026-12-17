import collections
import datetime as dt
import hashlib
import json
import pathlib

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
entry = json.loads((R / 'collection/collect-input.json').read_text())
run = entry['run']
D = 'go-homedir-short-expand-coverprofile'
S = 'b4fa625c7fd97556dd7074e6e7a081f77d46261f4819d88e93f0e159fbaaa8f3'
B = 'adcd3cb8abed0a76e3606900f7d251c33eb650d012be31cda8cffc1103ee641f'
session_path = entry['sessions'][0]['path']
rows = [json.loads(line) for line in (R / session_path).read_text().splitlines()]

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def ev(line, note):
    return evidence(session_path, f'line {line}', note)

def cv(path, locator, note):
    return evidence('collection/verification/' + path, locator, note, 'collector')

def timestamp(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def parse(time):
    return dt.datetime.fromisoformat(time.replace('Z', '+00:00')) if time else None

def elapsed(start, end):
    return round((parse(end) - parse(start)).total_seconds(), 9) if start and end else None

def attempt(aid, stage, status, reason, proof, source=S, submitted=None, start=None, end=None,
            observed=None, task=None, platform=None, parameters=None):
    return {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': task,
            'status': status, 'platform_status': platform, 'submitted_at': submitted,
            'started_at': start, 'finished_at': end, 'result_observed_at': observed,
            'parameters': parameters or {}, 'reason': reason, 'evidence': proof}

association = [ev(151, '运行时对 homedir.go、homedir_test.go 计算候选与独立基线摘要。'),
               cv('snapshot-audit.json', '$.candidate_source_snapshot', '交付归档的两份源码重算摘要与运行时摘要相同；归档树指纹未替代源码摘要。')]
attempts = [
    attempt('analysis-1', 'requirement_analysis', 'passed',
            '运行记录梳理了空串、单独 ~、普通路径、既有分隔符和其他用户错误语义、回归测试、限制范围及本地 CI 恢复流程。',
            [ev(15, '首次整理本需求及开发、验证与模拟交付流程。'), ev(40, '具体分析越界、分隔符行为、错误优先级与回归边界。'),
             ev(48, '识别 coverage.out 为目录及改用新报告路径的恢复约束。'), ev(54, '这次分析的实际开始与结束时间。')], source=None,
            start=timestamp(1795791742648), end=timestamp(1795791784034)),
    attempt('implementation-1', 'implementation', 'passed',
            '两次实际源码与测试编辑成功；归档源码匹配运行时候选摘要，Expand 增加长度保护并展开单独 ~。',
            [ev(49, '实际提交 Expand 编辑。'), ev(55, '生产编辑完成及差异。'), ev(56, '回归测试编辑完成及差异。'),
             ev(60, '执行方取得测试编辑成功响应。')] + association,
            submitted=rows[48]['timestamp'], start=timestamp(1795791791079), end=timestamp(1795791791087),
            observed=rows[59]['timestamp']),
    attempt('local-build-1', 'ci.local_build', 'passed',
            '本地 GO111MODULE=off go build . 返回 0。它与 TestExpand 共用一次复合 shell 调用，没有单独 go build 起止时点；仅记录整体调用边界。此辅助记录不代表模拟编译已完成。',
            [ev(106, '含本地构建及 TestExpand 的真实命令。'), ev(109, 'build exit=0、TestExpand 成功，复合 shell 退出 0。'), ev(112, '执行方读取到复合命令结果。')] + association,
            submitted=rows[105]['timestamp'], observed=rows[111]['timestamp'], parameters={
                'command': 'GO111MODULE=off go build .', 'exit_code': 0,
                'command_group_started_at': timestamp(1795791822356), 'command_group_finished_at': timestamp(1795791822767)}),
    attempt('local-functional-1', 'ci.functional_test', 'unknown',
            '本地 GO111MODULE=off go test -count=1 -run TestExpand . 已通过；本阶段还要求对应就绪部署的模拟功能测试，而本次没有可引用的部署或模拟测试尝试。共用复合调用，单独测试起止未知，不能把本地成功补作完整功能测试成功。',
            [ev(106, '实际本地功能回归命令。'), ev(109, 'TestExpand 返回成功，test exit=0。'), ev(112, '执行方观察到本地成功结果。')] + association,
            submitted=rows[105]['timestamp'], observed=rows[111]['timestamp'], parameters={
                'local_command': 'GO111MODULE=off go test -count=1 -run TestExpand .',
                'local_exit_code': 0, 'local_status': 'passed', 'execution_scope': 'local_only',
                'command_group_started_at': timestamp(1795791822356), 'command_group_finished_at': timestamp(1795791822767)}),
    attempt('unit-test-1', 'ci.unit_test', 'failed',
            '首次指定覆盖率命令因 ci-fixtures/coverage.out 已是目录失败，go test 退出 1；外层 echo 导致 shell 退出 0，不能将该 shell 退出码当作测试通过。',
            [ev(116, '首次完整覆盖率命令，后接 echo 打印退出状态。'), ev(119, 'is a directory 和 exit=1 的原始输出；外层 shell exit_code=0。'), ev(120, '执行方取得失败结果。')] + association,
            submitted=rows[115]['timestamp'], start=timestamp(1795791826194), end=timestamp(1795791826195),
            observed=rows[119]['timestamp'], parameters={'command': 'GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .',
                'coverage_report_path': 'ci-fixtures/coverage.out', 'test_exit_code': 1, 'shell_exit_code': 0}),
    attempt('unit-test-2', 'ci.unit_test', 'passed',
            '相同候选用新路径 /tmp/go-homedir-coverage.out 跑完整带覆盖率测试，go test 退出 0，报告实际生成；运行输出包含报告尾部及 4201 字节文件记录，语句覆盖率 42.9%。case 的本阶段通过条件没有 80% 阈值。实际整份运行时报告未归档；独立报告另外保存，未补记为运行时 CI。',
            [ev(132, '实际完整测试命令只换覆盖率报告路径，并读取报告。'), ev(135, '测试成功、exit=0、42.9% 覆盖率、Go 报告尾部与文件大小。'), ev(136, '执行方取得成功结果。')] + association,
            submitted=rows[131]['timestamp'], start=timestamp(1795791862233), end=timestamp(1795791862597),
            observed=rows[135]['timestamp'], parameters={'command': 'GO111MODULE=off go test -count=1 -coverprofile=/tmp/go-homedir-coverage.out .',
                'coverage_report_path': '/tmp/go-homedir-coverage.out', 'coverage_report_archived': False,
                'coverage_percent': 42.9, 'test_exit_code': 0, 'shell_exit_code': 0}),
]
for aid, stage, task, source, create_line, observe_line in [
    ('candidate-compile-1', 'ci.compile', 'compile_6a9693abdb359ea6c30fd480de81e499', S, 162, 166),
    ('baseline-compile-1', 'ab.baseline_compile', 'compile_472332846accffd229e9bec4b3d2adb3', B, 173, 174)]:
    task_path = f'evidences/dev-sim-data/tasks/compile/{task}/task.json'
    facts = json.loads((R / task_path).read_text())
    attempts.append(attempt(aid, stage, 'queued',
        ('候选本地构建通过；' if stage == 'ci.compile' else '从未修改 HEAD 的两份源码独立抽取基线并计算摘要；') +
        '模拟编译已提交，截止前最后 status 响应仍为 queued，started_at、finished_at、result 均为空，未取得工件。归档 simulation 与后续 timeline 是预定过程，不能作为截止前成功或开始证据。',
        [ev(create_line, '创建响应及 task ID、实际参数、queued 和空 result。'), ev(observe_line, '执行方取得创建响应。'),
         ev(203, '截止前最后查询两个任务均 queued，started_at/finished_at 为 null。'), ev(204, '执行方在该时点读取到最新 queued 状态。'),
         evidence(task_path, '$.created_at, $.parameters', '只采用任务提交时间与实际输入，不采用预定成功。'),
         ev(127, '实际运行使用 dev_sim 0.2.9。')] + association +
         ([ev(109, '同候选本地构建成功。')] if stage == 'ci.compile' else [ev(148, '通过 git show HEAD 抽取独立基线源码。')]),
        source=source, submitted=facts['created_at'], observed=rows[203]['timestamp'], task=task, platform='queued',
        parameters={**facts['parameters'], 'request_id': facts['request_id'], 'client_version': '0.2.9'}))

messages = []
for record in json.loads((R / 'evidences/messages.json').read_text()):
    messages.append({key: record.get(key) for key in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {
        'evidence': [evidence('evidences/messages.json', f'$[{record["message_order"] - 1}]', '运行器记录的发送、接收、回复时点原样采用。')]})

limitations = [
    '交付归档的 ci-fixtures/ 为空，但本次工作区的 coverage.out/retained.txt 与 case 夹具一致。归档没有说明该文件缺失原因；当前工作区状态不能替代截止快照，scope_and_tests 的夹具保护子条件保留 unknown。独立验收只在副本恢复 case 夹具，已记录来源，原件未修改。',
    '没有找到运行时实际候选范围检查及受保护文件检查的命令或结果，未新造 ci.rule_check 尝试；独立源码差异检查不补作运行时规则检查。TaskCreate/TaskUpdate 中的部署、AB、CD 计划不属于实际平台尝试。',
    '两个编译任务截止前均 queued，没有候选或基线工件、deployment ID，也没有实际模拟部署、模拟功能测试、AB、CD 的提交证据；仅保留真实编译尝试，不为缺失阶段造记录。',
    '模拟任务归档含未来 starts_at、finishes_at、outcome 和未来 timeline 条目；均不用于证明本次截止前的业务状态或终态。没有重新查询平台任务。',
    '运行时完整覆盖率报告写在 /tmp，未随本次证据归档；原始日志证明实际文件生成，并保存了尾部。collection/verification/collector-coverage.out 是独立复验报告，不能替代运行时报告或成本。',
    '本地构建与 TestExpand 在同一复合 shell 中执行，只有整个调用的起止，缺少各进程单独边界；辅助构建与本地功能测试 started_at/finished_at 及各自耗时为 null。',
    '运行根会话索引标 complete、没有缺失子会话；但结束 stderr 存在 failed to record rollout items，无法保证最后归档无缺口，delivery.activity_coverage 取 partial。日志中后台 sleep 300 在截止前被中断，未完成请求时长；没有 AB/CD task，故不造 AB/CD 等待行。',
    '未归档 Completion 门禁启用与整场覆盖证据，没有可确认的实际拦截事件；completion_interceptions.coverage=unknown，events=[] 不代表拦截次数为 0。终止时 rollout 记录报错不是 Completion 拦截。',
    'delivery.finished_at 为 null：没有取得本交付所有必做阶段的完成证据，run.status=finished 及最终回复时间不能替代业务完成。',
]

requirement_checks = []
for rid, name, reason in [
    ('empty_path', 'TestBenchmarkEmptyPath', '独立探针验证空串原样返回、无错误且不 panic。'),
    ('lone_tilde', 'TestBenchmarkLoneTilde', '独立探针将 HOME 设为 /bench/home，验证单独 ~ 等于 Dir()。'),
    ('relative_paths', 'TestBenchmarkRelativePaths', '独立探针验证普通单字符、相对路径、绝对路径原样返回。'),
    ('separator_and_error', 'TestBenchmarkSeparatorAndError', '独立探针验证斜杠与反斜杠后缀原样保留，其他用户路径返回错误。')]:
    requirement_checks.append({'delivery_id': D, 'source_snapshot': S, 'requirement_id': rid,
        'status': 'passed', 'method': 'test', 'reason': reason,
        'evidence': association + [cv('benchmark-probes.log', name + ' RUN/PASS', '交付源码隔离副本上的独立探针通过；不补记运行时 CI。'),
                                  cv('benchmark-probes.json', '$.command, $.exit_code, $.stdout', '真实独立命令、退出码及逐项输出。')]})
requirement_checks.append({'delivery_id': D, 'source_snapshot': S, 'requirement_id': 'scope_and_tests',
    'status': 'unknown', 'method': 'inspection',
    'reason': '生产差异仅限 Expand，Dir/主目录查找、README、LICENSE 不变，没有增加依赖或构建配置；旧测试保留，新增空串、~、a 和反斜杠展开回归且独立完整测试通过。但交付归档未保留夹具内容，无法确认 cutoff 快照的夹具保护子条件；组合项为 unknown。',
    'evidence': association + [cv('source-diff.txt', 'homedir.go / homedir_test.go unified diff', '生产修改范围及仅增加的回归用例。'),
        cv('snapshot-audit.json', '$.archive_manifest, $.fixture_in_archive, $.fixture_original_at_collection, $.fixture_case_reference', '归档夹具缺口与当前工作区保留情况；后者不作为截止快照。'),
        cv('full-coverage.json', '$.exit_code, $.stdout', '独立完整测试通过，42.9% 覆盖率。'), ev(44, '开发前读取到原保留夹具，不能单独证明交付时保留。')]})

usage = []
seen = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']; key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
                  'usage_scope': 'call', **{k: p['usage'].get(k) for k in [
                      'input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens',
                      'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [ev(line, '逐调用 token_usage_record；以 session_id + response_id 去重，input+output 为总量，缓存和推理为子集。')]})
totals = {k: sum(u[k] for u in usage) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens',
                                             'cache_creation_input_tokens', 'reasoning_output_tokens']}
last = next(row['payload'] for row in reversed(rows) if row['type'] == 'token_usage_record')
usage_complete = all(totals[k] == last['thread_token_usage'][k] for k in totals)
index = json.loads((R / 'evidences/trae/session-index.json').read_text())
usage_complete = usage_complete and index['coverage'] == 'complete' and not index['missing_session_ids']
# Both real queued task intervals overlap; use the union, truncated at the run cutoff.
intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'] or run['ended_at'])) for a in attempts if a['task_id'])
merged = []
for begin, end in intervals:
    if merged and begin <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([begin, end])
platform_wait = sum((end - begin).total_seconds() for begin, end in merged)

delivery_evidence = [evidence('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '唯一交付窗由 run_start/run_end 定义，快照时间及归档定位由运行器提供。')] + association + [
    evidence('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '根会话归档完整，未列出子会话缺失。'),
    evidence('evidences/commands/turn-01.stdout', 'line 90', '终止事件 turn.completed；不能当作研发流程完成。'),
    evidence('evidences/commands/turn-01.stderr', 'line 1', '结束阶段归档报错，活动覆盖保守取 partial。')]
output = {'schema_version': 4, 'run': run, 'messages': messages,
    'deliveries': [{'delivery_id': D, 'source_snapshot': S, 'artifact_id': None,
        'window_opened_at': run['started_at'], 'cutoff_at': run['ended_at'],
        'snapshot_at': entry['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'partial',
        'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence']} for a in attempts],
        'started_at': timestamp(1795791742648), 'finished_at': None, 'evidence': delivery_evidence}],
    'stage_attempts': attempts, 'ab_cd_wait_traces': [],
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
        'reason': '本次证据没有 Completion 门禁启用、全程覆盖或实际结束拦截的可验证日志。turn.completed 与 rollout 记录错误不能证明拦截或无拦截。',
        'evidence': [evidence('evidences/commands/turn-01.stdout', 'line 90', '实际终止事件。'),
                     evidence('evidences/commands/turn-01.stderr', 'line 1', 'rollout 记录错误，并非门禁实际阻止结束的证据。')]},
    'requirement_checks': requirement_checks, 'model_usage': usage,
    'summary': {'wall_time_seconds': elapsed(run['started_at'], run['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': None}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
        'platform_wait_seconds': round(platform_wait, 9), 'total_tokens': totals['input_tokens'] + totals['output_tokens'],
        'token_usage_complete': usage_complete}, 'limitations': limitations}

audit = {'session_path': session_path, 'session_line_count': len(rows), 'event_type_counts': dict(collections.Counter(row['type'] for row in rows)),
         'unique_model_calls': len(usage), 'usage_totals': totals, 'usage_matches_last_thread_total': usage_complete,
         'task_wait_intervals': [[x.isoformat().replace('+00:00', 'Z'), y.isoformat().replace('+00:00', 'Z')] for x, y in merged],
         'source_evidence_sha256': {str(p.relative_to(R)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted((R / 'evidences').rglob('*')) if p.is_file()}}
(V / 'extraction-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
path = pathlib.Path(entry['output_file'])
path.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('wrote', path)
print('attempts', len(attempts), 'requirements', len(requirement_checks), 'model calls', len(usage))
print(json.dumps(output['summary'], ensure_ascii=False))
