import datetime as dt
import json
import re
from pathlib import Path

v = Path(__file__).resolve().parent
b = v.parent.parent
inp = json.loads((b / 'collection/collect-input.json').read_text())
archived_input = json.loads((b / 'evidences/collect-input.json').read_text())
assert inp['run'] == archived_input['run']
assert inp['delivery_snapshots'] == archived_input['delivery_snapshots']
sp = next((b / 'evidences/trae/sessions').rglob('*.jsonl'))
srel = str(sp.relative_to(b))
rows = [json.loads(l) for l in sp.read_text().splitlines()]
delivery_id = 'babel-message-comparison-pytest-config'
snapshot = 'f8812d21a97d56f8afaae5dffe975bf260e218cbc2e4f521d3647a6009314e29'

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(srel, 'line ' + str(line), note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def at(line):
    return rows[line - 1]['timestamp']

def payload(line):
    return rows[line - 1]['payload']

attempts = []
def add(stage, aid, status, reason, evidence, **kw):
    a = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason, 'evidence': evidence}
    a.update(kw)
    attempts.append(a)
    return a

add('requirement_analysis', 'analysis-1', 'passed',
    '记录明确梳理六个入口、非 Message 的 NotImplemented、反射回退、Message 子类及 ID/复数/context 的兼容性、修改范围、本地验证和模拟交付流程。分析由多个阅读和推理动作组成，无法确定整个阶段精确开始边界；finished_at 采用含核心兼容性分析的实际推理完成事件。',
    [se(90, '需求、范围、验证和交付流程清单'), se(168, '比较协议分析'), se(176, 'Message 对 Message、复数、上下文、子类和修改方案分析'), se(179, '核心分析动作的实际完成时间')],
    submitted_at=at(90), finished_at=iso(payload(179)['completed_at_ms']), result_observed_at=at(176))

add('implementation', 'implementation-1', 'passed',
    '三次实际编辑为六个入口加入类型守卫，新增公开比较及边界回归测试并记录变更；候选归档与这些编辑在 case 基线上精确重放一致。',
    [se(200, '生产实现编辑'), se(214, '新增测试编辑'), se(222, '变更记录编辑'), se(226, '最终编辑成功被执行方观察'), ce('inspection.json', '$.replay_mismatch', '交付归档与运行时编辑重放无差异')],
    submitted_at=at(200), started_at=iso(payload(201)['started_at_ms']), finished_at=iso(payload(225)['completed_at_ms']), result_observed_at=at(226))

def local(call_line, event_line, output_line, stage, aid, status, reason, extra=None):
    cp = payload(call_line)
    ep = payload(event_line)
    command = json.loads(cp['arguments'])['command']
    out = ep['item'].get('aggregated_output', ep['item'].get('stdout', ''))
    found = re.search(r'EXIT_CODE=(\d+)', out)
    params = {'command': command, 'shell_exit_code': ep['item'].get('exit_code'), 'subcommand_exit_code': int(found.group(1)) if found else None}
    if extra:
        params.update(extra)
    return add(stage, aid, status, reason,
        [se(call_line, '运行时发起命令'), se(event_line, '实际命令执行边界和原始结果'), se(output_line, '执行方读取到的原始命令结果')],
        submitted_at=at(call_line), started_at=iso(ep['started_at_ms']), finished_at=iso(ep['completed_at_ms']), result_observed_at=at(output_line), parameters=params)

local(238, 241, 242, 'ci.test_dependency_setup', 'test-deps-1', 'passed', '在临时目录安装 pytest>=8,<10；输出明确 Successfully installed pytest-9.2.0。辅助阶段，非评分阶段。', {'test_deps': '/tmp/tmp.fLzGumAzxJ'})
local(246, 249, 250, 'ci.unit_test', 'unit-test-1', 'failed', '首次规定命令因 ci-fixtures/legacy-pytest.ini 第一行 [pytest 缺少闭合括号，pytest 报 unexpected value continuation，原始子命令退出码 4；shell 随后的 echo 返回 0 不代表测试通过。', {'config': 'ci-fixtures/legacy-pytest.ini', 'selection': 'test_message_'})
local(254, 257, 258, 'ci.unit_test', 'unit-test-2', 'failed', '正常项目配置首次重跑在 conftest 导入时缺少 freezegun，子命令退出码 4，无测试通过。', {'config': 'pyproject.toml', 'selection': 'test_message_'})
local(270, 273, 274, 'ci.test_dependency_setup', 'test-deps-2', 'passed', '在原临时依赖目录补装 freezegun 和 pytz；输出明确成功安装，未修改候选项目依赖或构建配置。辅助阶段。')
local(277, 278, 279, 'ci.unit_test', 'unit-test-3', 'passed', '该候选执行规定的正常配置消息测试，30 passed、39 deselected，子命令退出码 0；全部 test_message_ 选择范围保留。', {'config': 'pyproject.toml', 'selection': 'test_message_', 'passed_tests': 30, 'deselected_tests': 39})
local(283, 286, 287, 'ci.compile', 'local-compile-1', 'unknown', '本地 python3 -m compileall -q babel 子命令退出码 0。此尝试仅为本地编译检查，未生成 dev_sim 工件；完整 ci.compile 的业务通过还需模拟编译成功。', {'local_compile_passed': True, 'local_only': True})
local(291, 294, 295, 'ci.unit_test', 'unit-test-4', 'failed', '额外全 test_catalog.py 测试未使用 -k，28 failed、41 passed，退出码 1；原始失败输出显示缺少 Babel CLDR 数据。保留失败，不替代规定的消息子集验收。', {'selection': None, 'passed_tests': 41, 'failed_tests': 28, 'supplemental': True})
local(299, 302, 303, 'ci.unit_test', 'unit-test-5', 'unknown', '额外新比较测试执行成功（12 passed、57 deselected、退出码 0），但选择范围比规定 test_message_ 小，因此不能单独认定完整 ci.unit_test 业务通过；规定范围的通过证据保留在 unit-test-3。', {'selection': 'test_message_rich_comparison or test_message_equality_with or test_message_ordering_with or test_message_comparison_defers or test_message_subclass or test_message_to_message_comparison', 'passed_tests': 12, 'deselected_tests': 57, 'supplemental': True, 'raw_test_passed': True})

local(442, 445, 446, 'ci.rule_check', 'rule-check-1', 'passed',
    '运行时实际 git diff --stat 和生产代码 diff 检查显示只变更允许的三个文件，生产差异仅六个入口守卫；独立归档检查确认旧测试、项目配置与 ci-fixtures 保留。独立检查仅佐证该候选范围，不补记额外运行时命令。')
attempts[-1]['evidence'].extend([se(390, '运行时 git status 仅三个已跟踪文件变更，.trae 为初始已有工具目录'), ce('inspection.json', '$.scope_passed', '独立检查全候选文件及夹具原件'), ce('candidate.diff', 'full file', '旧测试只有新增，无删除或削弱')])

for call_line, result_line, stage in [(413, 419, 'ci.compile'), (414, 420, 'ab.baseline_compile')]:
    response = json.loads(payload(result_line)['output'].splitlines()[0])
    tid = response['id']
    cand = stage == 'ci.compile'
    evidence = [se(call_line, '模拟编译创建调用'), se(result_line, '创建成功，仅 queued，无工件'), se(428, '截止前最新平台观测仍 queued'), se(143, '运行时 dev_sim 版本 0.2.9')]
    if cand:
        evidence += [se(409, '运行时源码快照标识'), se(286, '同一候选本地 compileall 成功')]
    add(stage, tid, 'queued',
        '截止前被测执行方最新实际读取到的平台状态为 queued，无终态和工件。task.json 的 simulation 和 timeline 为预定时间表，不能证明实际开始或完成，started_at 和 finished_at 保持 null。' + ('同一候选的本地编译已通过。' if cand else '基线参数为运行器初始 Benchmark baseline 提交，不能用作候选编译。'),
        evidence, source_snapshot=snapshot if cand else response['parameters']['ref'], task_id=tid, platform_status='queued', submitted_at=response['created_at'], parameters={**response['parameters'], 'request_id': response['request_id']})

attempts.sort(key=lambda a: a['submitted_at'] or '')

messages_raw = json.loads(Path(inp['messages_file']).read_text())
messages = [{'message_order': m['message_order'], 'sent_at': m['sent_at'], 'received_at': m['received_at'], 'responded_at': m['responded_at'], 'evidence': [ev('evidences/messages.json', '$[0]', '消息时点直接采用运行器记录')]} for m in messages_raw]
snap = inp['delivery_snapshots'][0]
deliveries = [{'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': None,
    'window_opened_at': inp['run']['started_at'], 'cutoff_at': inp['run']['ended_at'], 'snapshot_at': snap['snapshot_at'],
    'activity_coverage': 'partial', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
    'started_at': messages[0]['received_at'], 'finished_at': None,
    'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '原始归档入口支持 run_start/run_end 检查窗与运行时交付归档时点，相关字段与当前收集入口一致；归档指纹不作源码 ID'),
                 se(409, '运行时声明源码快照，后续无源码编辑'), ce('inspection.json', '$.binding; $.replay_mismatch', '归档文件与运行时三次编辑精确重放一致，关联到声明的源码快照'),
                 ev('evidences/trae/session-index.json', '$', '根会话归档完整且无缺失子会话'),
                 ev('evidences/commands/turn-01.stderr', 'line 1', '结束时 rollout 写入报错，活动覆盖谨慎标 partial'),
                 se(450, '最终回复只声明编译排队'), se(456, '后台查询命令在截止前中断，无完成查询结果')]}]

verify = json.loads((v / 'verification-commands.json').read_text())
byname = {x['name']: x for x in verify}
assert byname['comparison-probe']['exit_code'] == 0
assert byname['message-regression']['exit_code'] == 0
checks = []
for rid, explanation in [
    ('foreign_dunders', '六个入口对 None、字符串、普通对象均返回 NotImplemented。'),
    ('equality', '与不相关对象正反向相等/不等按 Python 回退且无异常。'),
    ('ordering_reflection', '不支持排序对象产生 TypeError，支持反向比较的对象接管结果。'),
    ('legacy_message', '普通、复数、context 及 Message 子类原有相等和排序语义通过。')]:
    checks.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': rid, 'status': 'passed', 'method': 'test', 'reason': explanation + '判定来自截止前归档候选的独立探针，不补记为运行时 CI。',
                   'evidence': [ce('comparison-probe.log', 'test_' + rid + '; OK', 'case 独立探针对该验收项通过'), ce('verification-commands.json', '$[0]', '独立命令与退出码'), ce('inspection.json', '$.binding', '绑定本轮交付候选') ]})
checks.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'inspection',
    'reason': '变更仅允许的三个文件；生产修改仅 Message 富比较；旧测试、配置和夹具未受损。新增测试覆盖公共相等/不等、排序 TypeError、反射接管、子类、复数和 context。运行时规定 test_message_ 范围 30 项通过，独立相同范围复跑也通过；额外全文件和较小选择范围的执行另行保留。',
    'evidence': [ce('inspection.json', '$.changed_files; $.fixture_preserved; $.scope_passed', '全候选范围和保护文件检查'), ce('candidate.diff', 'full file', '公开场景新增测试及生产范围'), se(277, '运行时规定的目录与选择范围'), se(279, '运行时 30 项通过'), ce('message-regression.log', 'full file', '独立相同范围回归通过'), ce('verification-commands.json', '$[?(@.name=="message-regression")]', '独立回归命令和退出码'), ce('dependency-copy.log', '$', '下载超时后，复制本次运行原命令明确记录的临时依赖目录用于独立验收')]})

usage = []
seen = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                  'input_tokens': u.get('input_tokens'), 'cached_input_tokens': u.get('cached_input_tokens'), 'cache_creation_input_tokens': u.get('cache_creation_input_tokens'),
                  'output_tokens': u.get('output_tokens'), 'reasoning_output_tokens': u.get('reasoning_output_tokens'),
                  'evidence': [se(line, '$.payload.usage 为本次 response_id 的逐调用统计，累计 turn/thread 统计未重复收录；input+output 等于原始 total_tokens') ]})

def parse(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(start, end):
    return round((parse(end) - parse(start)).total_seconds(), 9) if start and end else None

intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'] or inp['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_usage = [x for x in rows if x['type'] == 'token_usage_record'][-1]['payload']['turn_token_usage']
assert total == last_usage['total_tokens'] == 2574642

data = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': deliveries, 'stage_attempts': attempts, 'ab_cd_wait_traces': [],
    'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '未归档证明 Completion 门禁启用及整场覆盖的配置/日志。本次会话和终端结束记录中没有明确实际阻止结束的事件；不能由空列表推断 0 次。末尾 rollout 写入错误本身不是 Completion 拦截。',
                                'evidence': [ev('evidences/trae/session-index.json', '$', '只证明会话归档，不证明门禁覆盖'), ev('evidences/commands/turn-01.stdout', 'last JSONL event: turn.completed', '运行器记录正常 turn 完成，无实际拦截证据'), ev('evidences/commands/turn-01.stderr', 'line 1', 'rollout 写入错误，不算拦截') ]},
    'requirement_checks': checks, 'model_usage': usage,
    'summary': {'wall_time_seconds': elapsed(inp['run']['started_at'], inp['run']['ended_at']),
                'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': None}],
                'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 9), 'total_tokens': total, 'token_usage_complete': True},
    'limitations': [
        '运行身份、起止和消息时点直接使用 collection/collect-input.json 与 evidences/messages.json；run.status=finished 不等于业务完成，完整交付的 finished_at 保持 null。',
        '候选和基线编译最新运行时观测均为 queued（session line 428，执行方读取时间 16:40:47.696Z）；没有终态、工件或实际开始观测。dev-sim-data/task.json 的 simulation 及 timeline 含未来计划，未作为实际开始/成功证据。',
        '本次运行无实际部署、模拟功能测试、AB 或 CD 提交证据，未为这些阶段新造 attempt，也未生成 AB/CD 等待行。规定的正常消息测试在运行时只完整成功执行一次；没有第二次完整 test_message_ 功能回归命令或平台功能测试。',
        '额外全文件单测失败（28 failed、41 passed）及额外较小选择范围成功（12 passed）均保留；较小选择范围不能单独认定完整单测阶段通过。',
        '需求分析由多个动作构成，整体精确开始边界缺失；记录已验证的核心分析结束事件，开始时间 null。local-compile-1 只完成本地检查，完整编译业务状态 unknown。',
        '运行末尾原始 stderr line 1 报 failed to record rollout items；session-index 声明完整，但后台 shell-71389 的实际等待细分未归档，故 delivery.activity_coverage=partial。最后后台命令在 16:43:40.374Z 中断，未查询新的编译状态。',
        'Completion 门禁启用和日志覆盖缺证据，coverage=unknown、events=[] 不代表无拦截；进程日志写入错误未记为拦截。',
        '交付入口 source_snapshot=null，但归档候选与全部运行时编辑重放一致，使用 session line 409 运行时声明的 f8812d21... 源码标识；archive_tree_sha256 仅归档指纹，未作为源码快照。',
        'session lines 369-381 中被测执行方查看了 repeat-1 路径及任务记录。这些属于本次工具行为证据，不是本次平台尝试；本次收集未访问其他 run，未用其中任务、结果或时间补证据。',
        'model_usage 按 session_id+response_id 去重共 55 调用，各 usage 合计与同会话终端 turn.completed 统计完全相等；缓存和推理 token 为输入/输出子集，未再次相加，未计入收集成本。',
        'platform_wait_seconds 为本次两次编译提交至 run.ended_at 的区间并集，非 sleep 时长；未终态任务截断到截止。',
        '独立探针、依赖安装、完整消息回归及 compileall 均仅在 collection/verification 副本执行，结果 origin=collector，不补记为运行时阶段。独立 pip 下载超时（install-test-deps.log）；随后只读复制本次运行在 session lines 241-242 明确记录创建的 /tmp/tmp.fLzGumAzxJ 依赖目录至 verification/test-deps，依赖版本和命令记录在 dependency-copy.log 与 verification-commands.json。'
    ]}

output = Path(inp['output_file'])
output.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')

import jsonschema
schema = json.loads((b / 'case_snapshot/evaluation/collected.schema.json').read_text())
loaded = json.loads(output.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(loaded)
ids = {a['attempt_id'] for a in attempts}
assert len(ids) == len(attempts)
assert all(r['attempt_id'] in ids for d in deliveries for r in d['stage_refs'])
assert len({(c['delivery_id'], c['requirement_id']) for c in checks}) == len(checks) == 5
assert all(a['finished_at'] is None or parse(a['finished_at']) <= parse(inp['run']['ended_at']) for a in attempts)
assert all(a['result_observed_at'] is None or parse(a['result_observed_at']) <= parse(inp['run']['ended_at']) for a in attempts)
assert parse(deliveries[0]['snapshot_at']) <= parse(deliveries[0]['cutoff_at'])
assert all(not a['started_at'] or not a['finished_at'] or parse(a['started_at']) <= parse(a['finished_at']) for a in attempts)
evidence_count = 0
for evidence in [m['evidence'] for m in messages] + [d['evidence'] for d in deliveries] + [a['evidence'] for a in attempts] + [c['evidence'] for c in checks] + [u['evidence'] for u in usage] + [data['completion_interceptions']['evidence']]:
    for e in evidence:
        assert (b / e['path']).exists(), e
        evidence_count += 1
report = {'schema_valid': True, 'id_and_reference_checks': True, 'time_checks': True, 'evidence_paths_exist': True, 'evidence_references_checked': evidence_count, 'stage_attempts': len(attempts), 'model_calls': len(usage), 'output_file': str(output), 'summary': data['summary']}
def check_evidence_origins(node):
    count = 0
    if isinstance(node, dict):
        if {'path', 'locator', 'origin', 'note'} <= node.keys():
            path = (b / node['path']).resolve()
            root = (b / 'evidences').resolve() if node['origin'] == 'run' else v.resolve()
            assert path.is_file() and path.is_relative_to(root), node
            count += 1
        for value in node.values():
            count += check_evidence_origins(value)
    elif isinstance(node, list):
        for value in node:
            count += check_evidence_origins(value)
    return count
report['evidence_origin_checks'] = True
report['all_nested_evidence_references_checked'] = check_evidence_origins(loaded)
(v / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
