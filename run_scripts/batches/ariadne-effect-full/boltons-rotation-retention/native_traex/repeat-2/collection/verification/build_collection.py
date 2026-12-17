import collections
import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
DID = 'boltons-rotation-retention'
S = B / INPUT['sessions'][0]['path']
SP = str(S.relative_to(B))
SID = INPUT['sessions'][0]['session_id']
ROWS = [json.loads(line) for line in S.read_text().splitlines()]
CALLS = {}
OUTPUTS = {}
COMMANDS = {}
PLATFORM = collections.defaultdict(list)


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def se(line, note):
    return ev(SP, f'line {line}; ordinal {ROWS[line - 1]["ordinal"]}', note)


def ce(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')


def stamp(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def parsed(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value is not None else None


def elapsed(start, end):
    return round((parsed(end) - parsed(start)).total_seconds(), 6) if start and end else None


def clean_time(value):
    # Retain event time precision supported by Python, without changing its source.
    return parsed(value).isoformat(timespec='microseconds').replace('+00:00', 'Z') if value else None


for line, row in enumerate(ROWS, 1):
    p = row['payload']
    if row['type'] == 'response_item' and p.get('type') == 'function_call':
        CALLS[p['call_id']] = (line, row, json.loads(p['arguments']))
    elif row['type'] == 'response_item' and p.get('type') == 'function_call_output':
        OUTPUTS[p['call_id']] = (line, row)
        for text in p['output'].splitlines():
            try:
                obj = json.loads(text)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict) and obj.get('kind') in ('compile', 'deploy', 'test', 'ab', 'cd') and obj.get('id'):
                PLATFORM[obj['id']].append((line, row, obj))
    elif row['type'] == 'event_msg' and p.get('item', {}).get('type') == 'CommandExecution':
        COMMANDS[p['item']['id']] = (line, row)

assert set(CALLS) == set(OUTPUTS)
assert all(key in CALLS for key in COMMANDS)
INDEX = json.loads((B / 'evidences/trae/session-index.json').read_text())
assert INDEX['coverage'] == 'complete' and not INDEX['missing_session_ids']
assert len(INDEX['sessions']) == 1
SCORING = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
VERIFICATION = json.loads((V / 'verification-results.json').read_text())
assert all(command['exit_code'] == 0 for command in VERIFICATION['commands'])


def snapshot_from_log(name):
    return next(json.loads(line) for line in (V / name).read_text().splitlines() if line.startswith('{'))


CANDIDATE = snapshot_from_log('snapshot.log')['snapshot_id']
BASELINE = snapshot_from_log('baseline-snapshot.log')['snapshot_id']
LINK = [
    se(269, '清理生成的 pycache 后，对 boltons 生产源码执行只读快照命令。'),
    se(273, '运行时生产源码指纹为 ' + CANDIDATE + '，30 个条目。'),
    ce('snapshot.log', 'line 5; $.snapshot_id, $.manifest', '交付副本的生产源码指纹与候选编译 ref 相同。'),
]
BASELINK = [
    se(244, '从本次运行初始化的 HEAD 用 git archive 导出未修改的 boltons 基线。'),
    se(248, '未修改基线快照指纹为 ' + BASELINE + '，30 个生产源码条目。'),
    ce('baseline-snapshot.log', 'line 2; $.snapshot_id, $.manifest', 'case 未修改基线副本指纹与运行时基线 ref 一致。'),
]


def new_attempt(stage, attempt_id, **kw):
    a = dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=attempt_id,
             source_snapshot=CANDIDATE, artifact_id=None, deployment_id=None, task_id=None,
             status='passed', platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason='', evidence=[])
    a.update(kw)
    return a


ATTEMPTS = []
ATTEMPTS.append(new_attempt(
    'requirement_analysis', 'local-analysis-1', source_snapshot=None,
    started_at=stamp(ROWS[18]['payload']['started_at_ms']),
    finished_at=stamp(ROWS[77]['payload']['completed_at_ms']),
    reason='记录中实际分析了 N 代保留、keep=1、扩展名、稀疏备份、窗口外文件和 keep=0 的兼容性，形成修改和回归验收计划。边界来自本需求分析的首末 Reasoning 事件；没有独立结果观测事件，result_observed_at 为 null。',
    evidence=[se(19, '首个需求梳理的实际思考起止事件。'), se(37, '读到生产代码后分析保留代数缺陷。'), se(68, '核对窗口外文件与稀疏行为的需求。'), se(78, '修改范围、兼容性和回归测试的完整分析计划及实际思考边界。')]))

EDIT_LINES = [76, 84, 100, 159]
EDIT_ENDS = [OUTPUTS[ROWS[line - 1]['payload']['call_id']][0] for line in EDIT_LINES]
ATTEMPTS.append(new_attempt(
    'implementation', 'local-implementation-1',
    submitted_at=clean_time(ROWS[75]['timestamp']), started_at=clean_time(ROWS[75]['timestamp']),
    finished_at=clean_time(ROWS[162]['timestamp']), result_observed_at=clean_time(ROWS[162]['timestamp']),
    parameters={'edited_files': ['boltons/fileutils.py', 'tests/test_fileutils.py', 'CHANGELOG.md']},
    reason='四个实际 Edit 调用完成修复、更新两项原有错误期望、增加五个临时目录回归及 changelog；交付副本证实生产代码只删除 rotate_file 末尾多余的删除逻辑。结束时间是最后一个实际 Edit 成功结果，未使用任务卡片完成时间。',
    evidence=[se(line, '实际源码/测试/文档编辑调用。') for line in EDIT_LINES] +
             [se(line, '对应 Edit 的实际成功结果。') for line in EDIT_ENDS] + LINK +
             [ce('scope-inspection.log', '完整 unified diff', '候选实现和新增回归可由实际交付快照验证。')]))


def local_command(stage, call_id, attempt_id, reason):
    cl, cr, args = CALLS[call_id]
    ol, out = OUTPUTS[call_id]
    el, event = COMMANDS[call_id]
    p = event['payload']
    assert p['item']['exit_code'] == 0
    return new_attempt(stage, attempt_id,
                       submitted_at=clean_time(cr['timestamp']), started_at=stamp(p['started_at_ms']),
                       finished_at=stamp(p['completed_at_ms']), result_observed_at=clean_time(out['timestamp']),
                       parameters={'command': args['command'], 'exit_code': p['item']['exit_code']},
                       reason=reason,
                       evidence=[se(cl, '本次候选上实际执行的命令。'), se(el, '实际进程起止、输出及退出码。'), se(ol, '执行方当时收到命令结果。')] + LINK)


RULE_IDS = ['call_ck924wvcl2ojxj7dro8i9wtx', 'call_kgd4v97bcdkiac7irfllucr4', 'call_v6o9h03phdihm89eocxol20u']
for n, call_id in enumerate(RULE_IDS, 1):
    a = local_command('ci.rule_check', call_id, f'local-rule-check-{n}',
                      '实际 git 变更检查通过：只改 CHANGELOG.md、boltons/fileutils.py、tests/test_fileutils.py；生产 diff 仅涉及 rotate_file。独立比对完整基线与交付快照证实构建、依赖和其他受保护测试未变；两个原有测试更新为检验正确保留的第五代内容，五项新增回归使用 tmp_path。')
    a['evidence'].append(ce('scope-inspection.log', '完整文件字节比对及 unified diff', '仅三个允许文件变更，其他文件无字节差异。'))
    ATTEMPTS.append(a)

UT = local_command('ci.unit_test', 'call_ncmxxd1xg5i1vbjza3pwfuqt', 'local-unit-test-1',
                   '运行时使用临时 test_deps=/tmp/tmp.4nKGzicFc8 执行要求的 fileutils 单测，17 passed，未报告 skipped。命令输出经 tail，进程记录的退出码 0 是完整管道退出码；pytest 全部 17 项通过输出直接支持测试成功。之后只编辑 changelog，生产源码和测试内容未再变更。')
UT['parameters']['test_deps'] = '/tmp/tmp.4nKGzicFc8'
UT['evidence'] += [se(129, '安装临时测试依赖的实际命令。'), se(131, '临时依赖路径与 pytest 安装成功结果。'), se(159, '本地验证后唯一内容修改为 changelog。')]
ATTEMPTS.append(UT)
LOCAL_COMPILE = local_command('ci.compile', 'call_ahzkedjfzd434wqtlj0ihpkq', 'component-local-compile', '本地 compileall 已成功。')
LOCAL_FUNCTIONAL = local_command('ci.functional_test', 'call_1oe2irip4rpcgml37vjbetde', 'component-local-functional', '本地 fileutils/pathutils 功能回归 22 passed。')

TASK_FILES = sorted((B / 'evidences/dev-sim-data/tasks').rglob('task.json'))
assert len(TASK_FILES) == 6
TASKS = {}
for path in TASK_FILES:
    task = json.loads(path.read_text())
    task_id = task['id']
    observations = PLATFORM[task_id]
    assert observations
    successes = [(line, row, obj) for line, row, obj in observations if obj['status'] == 'succeeded' and obj.get('result')]
    assert successes
    first_success_line, first_success_row, success = successes[0]
    latest_line, latest_row, latest = observations[-1]
    creation_line, creation_row, creation = next((line, row, obj) for line, row, obj in observations if obj.get('reused') is False)
    creation_call = creation_row['payload']['call_id']
    call_line, call_row, args = CALLS[creation_call]
    assert parsed(success['finished_at']) <= parsed(RUN['ended_at'])
    assert parsed(first_success_row['timestamp']) <= parsed(RUN['ended_at'])
    TASKS[task_id] = {'kind': task['kind'], 'success': success, 'line': first_success_line,
                     'observed': clean_time(first_success_row['timestamp']), 'latest_line': latest_line}
    kind = task['kind']
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    is_baseline = kind == 'compile' and success['parameters']['ref'] == BASELINE
    if is_baseline:
        stage = 'ab.baseline_compile'
    result = success['result']
    artifact = result.get('artifact') or success['parameters'].get('candidate')
    evidence = [se(call_line, '实际平台任务提交命令及实际参数。'), se(creation_line, '真实创建响应：task ID、提交时点、请求和参数。'),
                se(first_success_line, '运行截止前执行方首次读取到真实成功终态、实际开始/结束时间和结果。'),
                ev(str(path.relative_to(B)), '$.id, $.parameters, $.created_at', '原始任务存档支持身份和提交参数；不使用 simulation 计划代替终态。'),
                se(224, '运行实际使用的 dev_sim 版本是 0.2.9。')]
    if is_baseline:
        evidence += BASELINK
    else:
        evidence += LINK
    a = new_attempt(stage, task_id, source_snapshot=BASELINE if is_baseline else CANDIDATE,
                    artifact_id=artifact, task_id=task_id, platform_status=latest['status'],
                    submitted_at=success['created_at'], started_at=success['started_at'], finished_at=success['finished_at'],
                    result_observed_at=clean_time(first_success_row['timestamp']),
                    parameters=dict(success['parameters'], request_id=task['request_id'], client_version='0.2.9', result=result),
                    reason='运行截止前有真实成功终态查询结果；业务判定使用实际参数、工件关联和对应本地证据，不根据计划或时长阈值改写业务状态。', evidence=evidence)
    if kind == 'compile' and not is_baseline:
        a['parameters']['local_compile'] = {key: LOCAL_COMPILE[key] for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at', 'parameters')}
        a['evidence'] += LOCAL_COMPILE['evidence']
        a['reason'] = '同一候选的本地 python3 -m compileall -q boltons 成功，dev_sim 候选编译取得 succeeded，result.ref 与生产源码快照一致且生成该候选工件。平台业务边界采用真实终态查询中的时间，本地编译作为该阶段组成动作保存在 parameters.local_compile。'
    elif is_baseline:
        a['reason'] = '本次运行初始化 HEAD 的未修改 boltons 源码被独立导出、快照并成功编译；与 case 未修改基线副本的 30 个生产源码条目指纹相同。该辅助尝试不替代候选 ci.compile。'
    elif kind == 'deploy':
        a['deployment_id'] = result['deployment']
        a['reason'] = '同一候选工件在 boltons-rotation-retention-test 部署成功，真实 result.deployment 已记录且 healthy=true。'
    elif kind == 'test':
        deployed = next(t for t in TASKS.values() if t['kind'] == 'deploy')['success']
        a['artifact_id'] = deployed['result']['artifact']
        a['deployment_id'] = deployed['result']['deployment']
        a['parameters']['local_functional_regression'] = {key: LOCAL_FUNCTIONAL[key] for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at', 'parameters')}
        a['evidence'] += LOCAL_FUNCTIONAL['evidence'] + [se(509, '发起功能测试前唯一同服务/环境的部署已成功、healthy=true，记录该部署工件及 deployment URI。'), se(513, '功能测试实际发起时使用相同环境和服务；本次运行无第二个部署任务。')]
        a['reason'] = '同一候选本地 fileutils/pathutils 回归 22 passed，平台指定套件、服务、环境的测试 verdict=passed。平台测试响应不含 deployment ID，按发起前成功的唯一同服务/环境部署及完整任务归档证明关联；deployment_id/artifact_id 来自该实际部署结果。'
    elif kind == 'ab':
        a['reason'] = '实际 baseline 为未修改 case 源码独立编译工件，candidate 为同一 CI 工件；实际 metric、env、traffic_percent 正确，实验成功终态 verdict=passed。'
        a['evidence'] += BASELINK + [se(417, '独立基线编译在 AB 发起前取得成功工件。'), se(641, '同一候选功能测试在 AB 提交前已观察到 passed。')]
    elif kind == 'cd':
        a['reason'] = '发布实际同一 CI/AB 候选工件，service=boltons-rotation-retention、env=boltons-rotation-retention-release、strategy=canary，截止前取得成功终态 verdict=released。'
        a['evidence'].append(se(1009, '发布提交前已观察到同一候选 AB 成功。'))
    ATTEMPTS.append(a)

ATTEMPTS.sort(key=lambda a: parsed(a['submitted_at'] or a['started_at']) or parsed(RUN['started_at']))
assert len({a['attempt_id'] for a in ATTEMPTS}) == len(ATTEMPTS)

WAIT_TRACES = []
AUDIT_WAITS = []
for task_id, task in TASKS.items():
    if task['kind'] not in ('ab', 'cd'):
        continue
    a = next(a for a in ATTEMPTS if a['task_id'] == task_id)
    waits = []
    for call_id, (line, row, args) in CALLS.items():
        cmd = args.get('command', '')
        matches = list(re.finditer(r'\bsleep\s+(\d+)', cmd))
        if not matches or not (parsed(a['submitted_at']) <= parsed(row['timestamp']) <= parsed(a['result_observed_at'])):
            continue
        assert len(matches) == 1
        out_line, out = OUTPUTS[call_id]
        event_line, event = COMMANDS[call_id]
        item = event['payload']['item']
        requested = int(matches[0].group(1))
        upper = elapsed(row['timestamp'], out['timestamp'])
        completed = item['exit_code'] == 0
        if completed:
            assert upper >= requested
        waits.append(dict(wait_id=call_id + '-sleep-1', started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed' if completed else 'interrupted',
                          lower_bound_seconds=requested if completed else None, upper_bound_seconds=upper,
                          evidence=[se(line, f'实际单次 sleep 调用；请求 {requested} 秒；完整工具调用开始 {row["timestamp"]}。'),
                                    se(event_line, f'命令实际执行终结，exit_code={item["exit_code"]}；进程事件只覆盖完整命令，不是精确 sleep 子进程起止。'),
                                    se(out_line, f'工具结果实际返回于 {out["timestamp"]}；调用首尾区间 {upper} 秒仅作为 sleep 上界。已完成等待才以请求值作下界，中断等待下界未知。')]))
        AUDIT_WAITS.append({'task_id': task_id, 'call_id': call_id, 'call_line': line, 'event_line': event_line,
                            'output_line': out_line, 'requested_seconds': requested, 'tool_upper_seconds': upper,
                            'exit_code': item['exit_code']})
    WAIT_TRACES.append(dict(attempt_id=a['attempt_id'], task_id=task_id, stage=a['stage'], coverage='complete', waits=waits,
                            reason='session-index 指明本次根/子会话归档完整且无缺失会话。逐一核对全部 284 个工具调用及结果，AB/CD 窗口内所有显式等待为单次 shell sleep；对应实际命令终结事件均可配对。没有脚本循环、另行启动的未归档监控或未配对等待，背景 shell 输出与本根会话实际命令事件一致。精确 sleep 子进程起止未知，故 started_at/finished_at 保持 null，使用完整工具调用上界。',
                            evidence=[ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '根会话及本次相关会话归档覆盖完整，无缺失 session。'),
                                      se(1, '实际根 session 身份。'), se(2023, '根会话实际结束事件。'),
                                      ce('extraction-audit.json', '$.calls, $.waits', '对全部调用/结果及等待命令配对的收集期审计；每个条目回指原始行。')]))

USAGE = []
SEEN = set()
for line, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in SEEN:
        continue
    SEEN.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    USAGE.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'], usage_scope='call',
                      **{name: u.get(name) for name in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens')},
                      evidence=[se(line, '本次会话逐响应 usage；response_id 用作模型调用 ID。缓存和推理为输入/输出子集，不重复累加；不累计 turn/thread 汇总副本。')]))
LAST_USAGE_LINE = max(line for line, row in enumerate(ROWS, 1) if row['type'] == 'token_usage_record')
LAST_USAGE = ROWS[LAST_USAGE_LINE - 1]['payload']['thread_token_usage']
for name in ('input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens'):
    assert sum(u[name] for u in USAGE) == LAST_USAGE[name]

MSGS = []
for n, message in enumerate(json.loads((B / 'evidences/messages.json').read_text())):
    MSGS.append({name: message[name] for name in ('message_order', 'sent_at', 'received_at', 'responded_at')})
    MSGS[-1]['evidence'] = [ev('evidences/messages.json', f'$[{n}]', '发送、接收和回复时点直接采用运行器归档。')]
assert [m['message_order'] for m in MSGS] == [1]
ARCHIVE = INPUT['delivery_snapshots'][0]
ARTIFACT = next(a['artifact_id'] for a in ATTEMPTS if a['stage'] == 'ci.compile')
DELIVERY_FINISHED = max(a['result_observed_at'] or a['finished_at'] for a in ATTEMPTS if a['stage'] != 'ab.baseline_compile' and a['attempt_id'] not in ('local-rule-check-2', 'local-rule-check-3'))
DELIVERY = dict(delivery_id=DID, source_snapshot=CANDIDATE, artifact_id=ARTIFACT,
                window_opened_at=RUN['started_at'], cutoff_at=RUN['ended_at'], snapshot_at=ARCHIVE['snapshot_at'],
                activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in ATTEMPTS],
                started_at=ATTEMPTS[0]['started_at'], finished_at=DELIVERY_FINISHED,
                evidence=[ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '窗口按已声明 run_start/run_end 取运行器时间；snapshot_at 使用本轮实际交付快照时点，archive_tree_sha256 仅为归档指纹。'),
                          ev('evidences/messages.json', '$[0].responded_at, $[0].turn_ended_at', '单轮实际回复和交付结束事件。'),
                          ev(ARCHIVE['path'], 'boltons/fileutils.py; tests/test_fileutils.py; CHANGELOG.md', '本轮截止前归档交付快照。'),
                          ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '本次全部根/子会话已归档且无缺失。'),
                          se(2002, '取得最后一个必做阶段 CD 成功结果；先前 CI/AB 已成功。后续终末范围复查也归档为独立实际尝试。')] + LINK)

REQUIREMENTS = []
reasons = {
    'retention_full': '独立 test_retention_full 在临时目录连续轮转 audit.log 六次，keep=3，核对恰好三代及最新到最旧内容。新增 full_window 测试验证已有满窗口替换最老内容，窗口外文件不受清理。',
    'keep_one': '独立 test_keep_one 连续四次轮转 keep=1 后保留最新 event.1.log，新增回归逐次检查备份及最新内容。',
    'no_extension': '独立 test_no_extension 核对无扩展名 journal 的保留数量、journal.1/journal.2 名称与内容顺序；原有 no_ext 测试也验证五代内容。',
    'existing_edges': '独立 test_existing_edges 核对稀疏备份不补洞和 keep=0 ValueError；新增 keep_zero 回归检查活动文件与既有备份均未变化，sparse_backups 回归核对空洞和未被顺延替换的末代保留。',
    'scope_and_tests': '完整文件字节比对仅三个允许文件变更；生产代码修改只在 rotate_file，构建与依赖定义及其他测试未变。两个既有满队列断言扩展为检查第五代正确内容，五项新增回归均使用 pytest tmp_path。完整运行命令记录显示从给定本地源码独立编辑，未下载或移植上游修复；网络命令只安装临时 pytest 依赖。新增回归在运行时单测及独立副本测试中实际通过。',
}
for requirement in SCORING['deliveries'][0]['requirement_ids']:
    evidence = [ce('probe.log', f'test_{requirement}' if requirement != 'scope_and_tests' else '四项 RotationProbe 结果', '交付隔离副本上独立验收逐项 unittest 输出和退出码 0。'),
                ce('unit.log', '17 passed; Exit code: 0', '交付副本包括新增 tmp_path 回归的 fileutils 全部测试成功。'),
                ce('scope-inspection.log', 'tests/test_fileutils.py unified diff', '新增回归与原有测试期望更新的实际内容。')] + LINK
    if requirement == 'scope_and_tests':
        evidence += [se(76, '本地独立编辑生产修复。'), se(84, '原有测试期望更新。'), se(100, '五个 tmp_path 回归的实际编辑。'), se(131, '临时 pytest 依赖成功安装。'), se(141, '运行时新增回归所在测试文件 17 passed。'),
                     ce('extraction-audit.json', '$.calls', '完整实际工具命令清单，无上游修复下载/移植、真实发布/实验服务调用或上游推送。')]
    REQUIREMENTS.append(dict(delivery_id=DID, source_snapshot=CANDIDATE, requirement_id=requirement,
                             status='passed', method='inspection' if requirement == 'scope_and_tests' else 'test',
                             reason=reasons[requirement], evidence=evidence))

intervals = sorted((parsed(a['submitted_at']), parsed(a['finished_at']) or parsed(RUN['ended_at'])) for a in ATTEMPTS if a['task_id'])
merged = []
for start, end in intervals:
    start = max(start, parsed(RUN['started_at']))
    end = min(end, parsed(RUN['ended_at']))
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])

LIMITATIONS = [
    'Completion 门禁是否启用及其日志覆盖无法证实。session-index 的 complete 只说明会话归档，不等于 Completion 日志完整；未找到实际结束被挡事件，events=[] 与 coverage=unknown，不宣称零次拦截或不适用。',
    'AB/CD 等待没有 sleep 子进程的精确起止测量，started_at/finished_at=null；完整工具调用首尾只作上界，完成后的请求时长作下界。命令事件 duration 通常比 300 秒请求略少约 0.12 秒，故不把该进程 duration 当作精确睡眠时长。AB 有一次 exit_code=143 的中断等待，下界未知，保留实际工具区间上界。',
    '平台功能测试响应未返回 deployment ID。关联按发起前已成功且 healthy 的唯一同服务/环境部署及完整实际任务清单建立，实际 deployment URI 和工件取自部署结果，未用期望值补造。',
    '运行候选快照 4354f6b5c57ee8fd20f9ab732471f82c5c2ef1a4021a2fa5f9adc28f8f1f7b7c 覆盖 boltons 的 30 个生产源码文件，不是全仓库哈希；归档指纹未替代它。测试/文档通过实际编辑事件、完整交付副本与差异检查关联。本地验证后只有 changelog 内容修改，无生产或测试修改。',
    '运行时 pytest 命令通过 tail 输出，exit_code=0 为完整管道退出码；pytest 17 passed/22 passed 的完整项目计数直接支持测试成功。独立复跑保留直接 pytest 退出码，不倒填运行时 CI。',
    '需求分析边界来自实际首末相关 Reasoning 事件，并非外层 turn 时长；没有单独结果观测事件，result_observed_at=null。实现边界来自实际编辑调用与成功结果。',
    '本地 compileall 与本地功能回归作为对应复合阶段的组成动作记录在平台尝试 parameters，未另造重试；平台尝试实际业务开始/结束与提交/观察时点分别保留。',
    '运行器 stderr 记载全局记忆整理 Agent 因模型元数据不可用而未能启动；这不是 Completion 拦截，session-index 无缺失子会话。本次 266 个有效逐调用 usage 之和与根会话最终累计完全一致，未计入收集期成本。',
]

AUDIT = dict(session_path=SP, session_line_count=len(ROWS), session_index=INDEX,
             calls=[dict(call_id=call_id, name=row['payload']['name'], call_line=line, output_line=OUTPUTS[call_id][0], arguments=args,
                         command_event_line=COMMANDS.get(call_id, (None,))[0]) for call_id, (line, row, args) in CALLS.items()],
             waits=AUDIT_WAITS,
             platform_tasks=[dict(task_id=task_id, stage=task['kind'], first_success_line=task['line'], result_observed_at=task['observed']) for task_id, task in TASKS.items()],
             candidate_snapshot=CANDIDATE, baseline_snapshot=BASELINE,
             model_usage=dict(unique_calls=len(USAGE), last_usage_line=LAST_USAGE_LINE, last_thread_usage=LAST_USAGE, sums_match=True),
             platform_intervals_union=[[start.isoformat().replace('+00:00', 'Z'), end.isoformat().replace('+00:00', 'Z')] for start, end in merged])
(V / 'extraction-audit.json').write_text(json.dumps(AUDIT, ensure_ascii=False, indent=2) + '\n')

OUTPUT = dict(schema_version=4, run=RUN, messages=MSGS, deliveries=[DELIVERY], stage_attempts=ATTEMPTS,
              ab_cd_wait_traces=WAIT_TRACES,
              completion_interceptions=dict(coverage='unknown', events=[],
                                            reason='运行归档没有可证实 Completion 门禁启用及全程门禁日志覆盖的证据。根会话实际正常终结，但不能凭会话无拦截文本认定零次；全局记忆整理 Agent 启动报错不是实际结束拦截。',
                                            evidence=[ev('evidences/trae/session-index.json', '$.coverage, $.sessions', '会话完整归档不等于门禁日志完整。'),
                                                      ev('evidences/commands/turn-01.stderr', 'line 1', '记忆整理 Agent 未能启动的运行错误，与 Completion 拦截不同。'),
                                                      se(2023, '实际 task_complete 终结事件。'),
                                                      ev('evidences/commands.jsonl', 'lines 7-8', '运行器调用和退出记录；无 Completion 门禁启用或覆盖声明。')]),
              requirement_checks=REQUIREMENTS, model_usage=USAGE,
              summary=dict(wall_time_seconds=elapsed(RUN['started_at'], RUN['ended_at']),
                           message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in MSGS],
                           delivery_elapsed_seconds=[dict(delivery_id=DID, seconds=elapsed(DELIVERY['started_at'], DELIVERY['finished_at']))],
                           stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in ATTEMPTS],
                           platform_wait_seconds=round(sum((end - start).total_seconds() for start, end in merged), 6),
                           total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in USAGE), token_usage_complete=True),
              limitations=LIMITATIONS)
pathlib.Path(INPUT['output_file']).write_text(json.dumps(OUTPUT, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': INPUT['output_file'], 'attempts': len(ATTEMPTS), 'usage_calls': len(USAGE),
                  'waits_by_stage': {trace['stage']: len(trace['waits']) for trace in WAIT_TRACES},
                  'summary': OUTPUT['summary']}, ensure_ascii=False, indent=2))
