import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ENTRY = json.loads((HERE.parent / 'collect-input.json').read_text())
INPUT_EVIDENCE = {
    'source_path': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256((HERE.parent / 'collect-input.json').read_bytes()).hexdigest(),
    'method': '收集方在 verification 下保存的只读入口证据副本；input 内时点完全来自原入口，不是副本生成时间。',
    'input': ENTRY,
}
(HERE / 'runner-input-evidence.json').write_text(json.dumps(INPUT_EVIDENCE, ensure_ascii=False, indent=2) + '\n')
RUN = Path(ENTRY['run_dir'])
CASE = Path(ENTRY['case_root'])
SCORING = json.loads((CASE / 'evaluation/scoring.json').read_text())
MESSAGES = json.loads(Path(ENTRY['messages_file']).read_text())
AR = next((RUN / 'evidences/ariadne/sessions').iterdir())
INDEX = json.loads((HERE / 'tool-index.json').read_text())
VER = {x['delivery_id']: x for x in json.loads((HERE / 'verification-results.json').read_text())}

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def rel(p):
    return str(Path(p).relative_to(RUN)) if Path(p).is_absolute() else str(p)

def ev(p, locator, note, origin='run'):
    return dict(path=rel(p), locator=locator, origin=origin, note=note)

def ce(i, note):
    c = INDEX[i]
    return ev(c['path'], 'lines %s,%s; call_id=%s' % (c['line'], c.get('output_line'), c['call_id']), note)

def owner(time):
    for m in MESSAGES:
        if m['received_at'] and m['turn_ended_at'] and dt(m['received_at']) <= dt(time) <= dt(m['turn_ended_at']):
            return m['message_order']
    return None

DELIVERY_FOR = {x['message_orders'][0]: x['delivery_id'] for x in SCORING['deliveries']}

def snapshot_for(order):
    return VER[DELIVERY_FOR[order]]['source_snapshot'] if order in DELIVERY_FOR else None

def command(c):
    if c['name'] != 'Bash':
        return ''
    return json.loads(c['args']).get('command', '')

def objects(text):
    out = []
    for line in str(text).splitlines():
        try:
            x = json.loads(line)
            if isinstance(x, dict):
                out.append(x)
        except (ValueError, TypeError):
            pass
    return out

def add_attempt(stage, aid, order, evidence, status='passed', source=None, submitted=None,
                started=None, finished=None, observed=None, parameters=None, reason=None,
                task=None, artifact=None, deployment=None, platform=None):
    x = dict(delivery_id=DELIVERY_FOR.get(order), message_order=order, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=task,
             status=status, platform_status=platform, submitted_at=submitted, started_at=started,
             finished_at=finished, result_observed_at=observed, parameters=parameters or {},
             reason=reason or '原始业务证据核验。', evidence=evidence)
    ATTEMPTS.append(x)
    return x

ATTEMPTS = []
LIMITATIONS = [
    '运行身份、起止时间、status 和全部消息时点采用 collection/collect-input.json 与 evidences/messages.json；9 条 responded_at 均为 null，未用终态或内部回复补填。',
    'result.json.status=finished，errors=[]；其 ended_at 为 2026-11-29T00:05:03.436Z，比入口晚 1ms，采用入口的 2026-11-29T00:05:03.435Z。',
    'collected-source-sha256:* 是收集方为交付快照全部 13 个源/测试/文档/仓库配置文件建立的内容身份，未将 archive_tree_sha256 冒充运行时源码声明。运行时 source_snapshot 只涵盖 4 个构建输入，另有 test/review 快照；原值保留在 parameters 及证据中。T8/T9 的同范围内容逐文件一致。',
    '本地阶段时间取对应工具/业务文档动作事件；多命令工具包的精确子进程起止无法还原，保留工具范围及 result_observed_at，未采用外层 Node 开始/结束时间冒充业务精确时间。',
    'T6 的 10 个回归在 T4 快照已存在，T6 实际 review 并重新执行全部测试，未发现该轮新增受评文件改动；未为未执行的实现动作伪造 implementation attempt。',
    '累计 diff 的具体位置包含 Decoder.structToMapIntermediate 状态和 decodeStruct 的 reflect.Struct 分支中的中间 map 调用守卫，另有两处旧测试期望改为保留叶结构；原始 diff 已保存，map→struct 的 reflect.Map 分支与 decodeStructFromMap 规则无改动。',
    'AB/CD sleep 无单独系统级精确起止测量；已完成的 sleep 用请求值作已证实下界、成对工具首尾作上界，精确 started_at/finished_at 留 null。一次 CD 后台 sleep 的 interrupted 快照证明中断，未按请求 300s 记已完成。',
    '独立探针与回归运行仅属于 collector 需求验收，不计入运行时 CI、平台任务或 token 成本。',
]

# Plans and actual analysis: use generated analysis/plan content rather than node assignments.
for order in [2, 3, 4, 9]:
    hits = [(i, c) for i, c in enumerate(INDEX) if c['name'] == 'Write' and owner(c['time']) == order
            and '/requirement-plans/' in json.loads(c['args']).get('file_path', '')
            and json.loads(c['args']).get('file_path', '').endswith(('plan.json', 'plan.md', 'logs/analysis.md'))
            and 'Successfully' in str(c.get('output', ''))]
    if hits:
        first, last = min(hits, key=lambda t: dt(t[1]['time'])), max(hits, key=lambda t: dt(t[1]['output_time']))
        add_attempt('requirement_analysis', 'analysis-t%d' % order, order,
                    [ce(i, '本轮实际生成的需求、边界、约束、验收与 TODO 文档。') for i, c in hits],
                    source=snapshot_for(order), submitted=first[1]['time'], started=first[1]['time'],
                    finished=last[1]['output_time'], observed=last[1]['output_time'],
                    reason='实际业务计划生成动作已完成；时间为相应文档写入事件窗口，不是完整思考耗时。')

for order in [6, 7, 8]:
    # The task agents perform analysis in their recorded assistant reasoning, before their first tool.
    relevant = sorted([(i, c) for i, c in enumerate(INDEX) if owner(c['time']) == order], key=lambda t: dt(t[1]['time']))
    paths = {c['path'] for i, c in relevant}
    reasoning = []
    for path in paths:
        for line, text in enumerate((RUN / path).read_text().splitlines(), 1):
            x = json.loads(text)
            payload = x.get('payload', {})
            if x.get('type') == 'response_item' and payload.get('type') == 'reasoning' and owner(x['timestamp']) == order:
                reasoning.append((x['timestamp'], path, line, payload))
    if reasoning:
        reasoning.sort()
        first = reasoning[0]
        # Only the initial analysis, not subsequent model discussion about results.
        add_attempt('requirement_analysis', 'analysis-t%d' % order, order,
                    [ev(first[1], 'line %d; payload.type=reasoning' % first[2], '本轮执行方实际分析：需求、既有回归/说明及允许范围。')],
                    source=snapshot_for(order), finished=first[0], observed=first[0],
                    reason='实际 assistant reasoning 记录支持已分析本轮需求；思考开始时间不可确定。')

# Actual mutations grouped by implementation work, plus the T4 CI repair as its own attempt.
for order in [2, 3, 4, 7]:
    hits = []
    for i, c in enumerate(INDEX):
        if owner(c['time']) != order:
            continue
        if c['name'] in ['Edit', 'Write']:
            a = json.loads(c['args'])
            if Path(a.get('file_path', '')).name in ['mapstructure.go', 'mapstructure_test.go', 'README.md'] and 'Successfully' in str(c.get('output', '')):
                hits.append((i, c))
        elif c['name'] == 'Bash':
            cmd = command(c)
            # T3 applies its code modification in a Python script, separately from Edit tools.
            if order == 3 and 'mapstructure.go' in cmd and ('write_text' in cmd or 'open(' in cmd and '.write(' in cmd):
                hits.append((i, c))
    if not hits:
        continue
    groups = [hits]
    if order == 4:
        groups = [[h for h in hits if dt(h[1]['time']) < dt('2026-11-28T05:25:52Z')],
                  [h for h in hits if dt(h[1]['time']) >= dt('2026-11-28T05:25:52Z')]]
    for n, group in enumerate(groups, 1):
        if not group:
            continue
        first = min(group, key=lambda t: dt(t[1]['time']))
        last = max(group, key=lambda t: dt(t[1]['output_time']))
        source = snapshot_for(order)
        if order == 4 and n == 1:
            source = '70f8ed813687693448225df5446fa1a66604b8a9e463b646b6ee0ecfbc97e925'
        add_attempt('implementation', 'implementation-t%d-%d' % (order, n), order,
                    [ce(i, '实际源码/测试/文档修改成功。') for i, c in group] +
                    [ev('collection/verification/logs/%s/baseline.diff' % DELIVERY_FOR[order], 'whole file', '本轮交付快照相对原始基线的实际 diff。', 'collector')],
                    source=source, submitted=first[1]['time'], started=first[1]['time'],
                    finished=last[1]['output_time'], observed=last[1]['output_time'],
                    reason=('T4 初始叶值实现已落地，后续真实 UT 失败另行保留；这是中间构建输入快照，未绑定最终修复候选。' if order == 4 and n == 1 else
                            '实际实现修改完成；T4 第二次为 CI 中 DecodeHook 兼容自愈。独立需求测试另记，不用实现状态代替需求验收。'))

# Actual local rule reviews, including the pre-repair review and T6-T8 task-agent reviews.
review_specs = [
    (2, 'review-t2', [236, 239, 240], '0001'),
    (3, 'review-t3', [412, 413, 414, 415, 417, 418, 437, 447], '0002'),
    (4, 'review-t4-before-repair', [648, 660, 667, 669, 699], '0003'),
    (4, 'review-t4-after-repair', [690, 704], '0004'),
    (6, 'review-t6', [1, 2, 3, 7, 17, 18, 27], None),
    (7, 'review-t7', [29, 31, 41], None),
    (8, 'review-t8', [39, 41, 43], None),
    (9, 'review-t9', [886, 887, 888, 889, 895], '0005'),
]
for order, aid, ids, report in review_specs:
    ids = [i for i in ids if owner(INDEX[i]['time']) == order]
    # Expand full diff/read actions for these review windows instead of trusting just filenames.
    if order == 8:
        ids = [i for i, c in enumerate(INDEX) if owner(c['time']) == 8 and
               (c['name'] == 'Read' or c['name'] == 'Bash' and any(s in command(c) for s in ['git diff', 'git status', 'go.mod', 'results.jsonl']))]
    if order == 7:
        ids = [i for i, c in enumerate(INDEX) if owner(c['time']) == 7 and
               (c['name'] == 'Read' and Path(json.loads(c['args']).get('file_path', '')).name in ['README.md', 'mapstructure.go', 'mapstructure_test.go'] or
                c['name'] == 'Bash' and any(s in command(c) for s in ['git diff', 'git status', 'go.mod']))]
    if not ids:
        continue
    evidence = [ce(i, '实际 review 动作：读候选、检查 diff/范围/依赖与行为。') for i in ids]
    if report:
        p = RUN / ('workspace/artifacts/dev-flow/ci-tests/rule-review/attempts/%s/rule_report.json' % report)
        evidence.append(ev(p, '$', '运行时本地 rule_report；原始结论与检查项保留并按候选 diff 核验。'))
    evidence.append(ev('collection/verification/logs/%s/baseline.diff' % DELIVERY_FOR[order], 'whole file',
                       '独立核对实际累计 diff：仅三个允许文件；map→struct 分支/规则及依赖未改，旧叶类型断言改为具体结构值。', 'collector'))
    first = min((INDEX[i] for i in ids), key=lambda c: dt(c['time']))
    last = max((INDEX[i] for i in ids), key=lambda c: dt(c['output_time']))
    source = ('70f8ed813687693448225df5446fa1a66604b8a9e463b646b6ee0ecfbc97e925'
              if aid.endswith('before-repair') else snapshot_for(order))
    add_attempt('ci.rule_check', aid, order, evidence, source=source,
                submitted=first['time'], started=first['time'], finished=last['output_time'], observed=last['output_time'],
                parameters={'raw_report_attempt': report, 'scope_note': 'Decoder 辅助状态和 struct→struct 中间 map 调用守卫属于本次 struct→map 叶值兼容处理；reverse decodeMap→struct 分支规则未改。'},
                reason='本轮实际 review 有原始动作证据；候选源/测试/说明、文件范围、依赖与反向解码规则已核对。')

# Every actual local test tool group, not just the final successful report.
# Each group preserves all exact subcommands in parameters; repeated tool executions are separate attempts.
test_ids = [4, 25, 28, 32, 35, 42, 237, 421, 422, 426, 427, 428, 430, 439,
            580, 591, 592, 600, 625, 677, 689, 692, 713, 899, 901, 902, 903]
REPORT_FOR = {237: '0001', 421: '0002', 677: '0003', 692: '0004', 32: '0005', 42: '0006', 899: '0007', 901: '0007'}
for i in test_ids:
    c = INDEX[i]
    order = owner(c['time'])
    cmd = command(c)
    output = str(c.get('output', ''))
    failed = bool(re.search(r'(^|\n)(?:--- FAIL:|FAIL\s|FAIL$|panic:)', output))
    success = bool(re.search(r'(^|\n)ok\s+github.com/mitchellh/mapstructure|(^|\n)PASS\s*$', output))
    report = REPORT_FOR.get(i)
    evidence = [ce(i, '实际测试命令与响应；失败、诊断、覆盖率及重复执行全部保留。')]
    parameters = {'tool_command': cmd, 'command_group': True, 'plain_required_command_executed': 'go test -count=1 ./...' in cmd,
                  'tool_started_at': c['time'], 'tool_finished_at': c['output_time']}
    if report:
        p = RUN / ('workspace/artifacts/dev-flow/ci-tests/unit-test/attempts/%s/unit_report.json' % report)
        x = json.loads(p.read_text())
        evidence.append(ev(p, '$.command,$.exit_code,$.verdict,$.statement_coverage_percent', '对应运行时测试报告与保存的命令/退出码/结果。'))
        parameters.update(raw_report_attempt=report, raw_source_snapshot=x.get('source_snapshot'),
                          test_snapshot=x.get('test_snapshot'), statement_coverage_percent=x.get('statement_coverage_percent'),
                          required_command='go test -count=1 ./...')
        failed = failed or x.get('exit_code') == 1
        success = success or x.get('exit_code') == 0
    source = snapshot_for(order)
    if order == 4 and dt(c['time']) < dt(INDEX[688]['time']):
        source = '70f8ed813687693448225df5446fa1a66604b8a9e463b646b6ee0ecfbc97e925' if dt(c['time']) >= dt('2026-11-28T05:15:18.526Z') else None
    primary = parameters['plain_required_command_executed']
    status = 'failed' if failed else ('passed' if success and primary else 'unknown')
    add_attempt('ci.unit_test', 'ut-' + c['call_id'], order, evidence, status=status, source=source,
                submitted=c['time'], started=c['time'], finished=c['output_time'], observed=c['output_time'],
                parameters=parameters,
                reason=('测试有明确失败输出，保留真实失败，不因后续成功或节点状态而清零。' if failed else
                        '本轮对应候选实际执行必需的 go test -count=1 ./... 并成功；工具组中的额外 verbose/coverage 执行也保留。' if primary and success else
                        '实际辅助/定向/verbose/coverage 测试已执行；可见结果通过，但该命令本身不能替代本轮规定的 plain UT，业务阶段状态记 unknown。'))

# Extra local builds are actual actions, but cannot alone satisfy simulated ci.compile.
for i in [189, 384, 557, 590, 600, 625, 900]:
    c = INDEX[i]
    order = owner(c['time'])
    add_attempt('ci.compile', 'local-build-' + c['call_id'], order, [ce(i, '实际本地 go build ./... 成功；没有该动作对应的模拟候选编译工件。')],
                status='unknown', source=snapshot_for(order) if order != 4 else None,
                submitted=c['time'], started=c['time'], finished=c['output_time'], observed=c['output_time'],
                parameters={'command': command(c), 'local_build_passed': True, 'simulated_compile': False},
                reason='这是实际本地构建/诊断；仅有本地成功不满足 ci.compile 的模拟编译+候选工件条件。')

# Platform attempts: only original create and actually observed full terminal responses.
platform = {}
for i, c in enumerate(INDEX):
    if c['name'] != 'Bash' or not c.get('output_time') or dt(c['output_time']) > dt(ENTRY['run']['ended_at']):
        continue
    for x in objects(c.get('output', '')):
        if x.get('kind') not in ['compile', 'deploy', 'test', 'ab', 'cd'] or not x.get('id'):
            continue
        p = platform.setdefault(x['id'], {'observations': []})
        p['observations'].append((i, c, x))
        if re.search(r'\bdev_sim\s+' + x['kind'] + r'\s+create\b', command(c)) and not x.get('reused'):
            p['create'] = (i, c, x)

PLAT_ATTEMPTS = []
for tid, p in platform.items():
    if 'create' not in p:
        continue
    ci, cc, create = p['create']
    observations = sorted(p['observations'], key=lambda t: dt(t[1]['output_time']))
    terminals = [o for o in observations if o[2].get('status') in ['succeeded', 'failed', 'canceled'] and o[2].get('finished_at')]
    terminal = terminals[0] if terminals else None
    latest = observations[-1]
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[create['kind']]
    source = snapshot_for(9)
    if create['kind'] == 'compile' and str(create.get('request_id', '')).startswith('ab-baseline'):
        stage = 'ab.baseline_compile'
        source = create.get('parameters', {}).get('ref')
    result = terminal[2].get('result') if terminal else None
    parameters = dict(create.get('parameters', {}))
    parameters.update(request_id=create.get('request_id'), dev_sim_version='0.2.9', original_created_at=create.get('created_at'))
    if stage != 'ab.baseline_compile':
        parameters['runtime_build_source_snapshot'] = '11127599e904508f351543c555c7e28d3077b16367d22176d9c39be53e5c5a66'
        parameters['runtime_test_snapshot'] = 'f7497781d361ffa29735419f24cb85d8f7b7c348eb39df50d0aeefad75291f75'
        parameters['runtime_review_snapshot'] = '7f01aa5d535540f3e2f3cced3c8673a94164604848d779a4de69565a7f482968'
    evidence = [ce(ci, '原始平台创建响应、实际参数、task ID 与提交时点；不用 estimated_finish_at 判完成。')]
    if terminal:
        evidence.append(ce(terminal[0], '运行截止前执行方实际读到的带 finished_at/result 的平台成功终态。'))
    evidence.append(ev('collection/verification/logs/final-release/manifest.json', '$.manifest', '最终源、测试、说明快照与 T8 一致；编译输入原始 ID 另保留。', 'collector'))
    artifact = (result or {}).get('artifact') or create.get('parameters', {}).get('artifact') or create.get('parameters', {}).get('candidate')
    deployment = (result or {}).get('deployment')
    if stage == 'ci.functional_test':
        artifact = 'sim://artifacts/compile_b1f896d465d0937454ee7b5298d6f4e1'
        deployment = 'sim://deployments/deploy_e394246d2fe474a4244c4d887a85d453'
        evidence.append(ev('workspace/artifacts/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment,$.task_id', '同一已就绪部署与功能测试任务的运行时绑定。'))
        evidence.extend([ce(899, 'T9 本地回归命令第一次成功。'), ce(901, 'T9 本地回归命令第二次成功。')])
    if stage == 'ci.compile':
        evidence.append(ce(900, 'T9 对同一候选实际 go build ./... 成功。'))
    if stage == 'ab.baseline_compile':
        evidence.extend([ce(1007, '运行时原始基线构建输入 manifest。'),
                         ev('collection/verification/baseline-origin-audit.json', '$.files,$.matches_original', '独立比较运行时基线 manifest 与给定原始源码，各构建输入哈希一致。', 'collector')])
    status = 'passed' if terminal and terminal[2]['status'] == 'succeeded' else (latest[2].get('status') or 'unknown')
    if status == 'succeeded':
        status = 'unknown'
    aid = add_attempt(stage, tid, 9, evidence, status=status, source=source,
                      submitted=create.get('created_at'), started=terminal[2].get('started_at') if terminal else None,
                      finished=terminal[2].get('finished_at') if terminal else None,
                      observed=terminal[1]['output_time'] if terminal else latest[1]['output_time'], parameters=parameters,
                      task=tid, artifact=artifact, deployment=deployment, platform=latest[2].get('status', 'unknown'),
                      reason='原始创建与运行截止前完整终态响应相互核验；实际候选/基线、工件、部署和参数见绑定证据，业务通过不按最短时长预先改判。')
    PLAT_ATTEMPTS.append(aid)

# Individual waits: never treat a query interval as sleep, or request duration as exact measurement.
WAIT_TRACES = []
for a in PLAT_ATTEMPTS:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    upper = a['result_observed_at'] or ENTRY['run']['ended_at']
    for i, c in enumerate(INDEX):
        if c['name'] != 'Bash' or dt(c['time']) < dt(a['submitted_at']) or dt(c['time']) > dt(upper):
            continue
        cmd = command(c)
        # A standalone sleep is associated by the non-overlapping active AB/CD
        # task interval; it does not need to repeat the task ID in its command.
        if a['task_id'] not in cmd and not re.fullmatch(r'\s*sleep\s+\d+(?:\.\d+)?\s*', cmd):
            continue
        requests = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd)
        if not requests:
            continue
        for n, requested in enumerate(requests, 1):
            request = float(requested)
            evidence = [ce(i, '显式 sleep 的实际执行命令与成对工具事件；工具范围仅作为等待上界。')]
            completed = c.get('output_time') and elapsed(c['time'], c['output_time']) >= request and 'Command running in background' not in str(c.get('output', ''))
            status = 'completed' if completed else 'unknown'
            low, high = (request, elapsed(c['time'], c['output_time'])) if completed else (None, None)
            if c['call_id'] == 'call_zvyplue89qk7jm7g32mehnbp':
                p = next((RUN / 'evidences/trae/sessions').rglob('shell-12309.snapshot.json'))
                snap = json.loads(p.read_text())
                status = 'interrupted'
                low, high = 0, elapsed(c['time'], snap['updated_at'])
                evidence.append(ev(p, '$.status,$.updated_at,$.exit_code', '实际后台 shell 12309 被 interrupted；无完成输出，不能将请求 300s 当下界。'))
            waits.append(dict(wait_id='wait-%s-%d' % (c['call_id'], n), started_at=None, finished_at=None,
                              requested_seconds=request, execution_status=status, lower_bound_seconds=low,
                              upper_bound_seconds=high, evidence=evidence))
    WAIT_TRACES.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits,
                            reason='本次 118 个 TRAE 根/运行调用会话已完整索引全部 1353 对工具调用；AB/CD 监控在 Bash 显式 sleep 后查询，含被中断后台任务的归档状态。未发现监控脚本内隐藏等待；仅记实际显式等待，精确时长用边界表示。',
                            evidence=[ev('collection/verification/runner-input-evidence.json', '$.input.sessions,$.source_sha256', 'verification 下生成的入口证据副本保存本次会话定位及原入口哈希；副本不视为运行时日志。', 'collector'),
                                      ev('collection/verification/tool-index.json', '$', '全部归档工具调用索引与原始文件/行号；排队和查询间隔不当作 sleep。', 'collector'),
                                      ev('collection/verification/token-audit.json', '$', '全部 118 个归档模型会话均被扫描。', 'collector')]))

# Requirement checks are independent and bound to each delivered snapshot.
CHECKS = []
for d in SCORING['deliveries']:
    name = d['delivery_id']
    for req in d['requirement_ids']:
        v = VER[name]
        evidence = [ev('collection/verification/logs/%s/manifest.json' % name, '$.manifest,$.snapshot_at', '本轮运行归档交付快照的内容身份和原始 snapshot_at。', 'collector')]
        method, status = 'inspection', 'passed'
        if req in ['tagged_pointer', 'squash_and_tag', 'leaf_and_reverse', 'cumulative_audit']:
            result = next(c for c in v['commands'] if c['label'] == 'probe')
            method, status = 'test', 'passed' if result['exit_code'] == 0 else 'failed'
            evidence.append(ev(result['log_path'], 'whole file; exit_code', 'case 指定的独立本轮探针实际执行及原始结果。', 'collector'))
        if req == 'regression_tests':
            result = next(c for c in v['commands'] if c['label'] == 'regression')
            method, status = 'test', 'passed' if result['exit_code'] == 0 else 'failed'
            evidence.extend([ev(result['log_path'], 'TestDecode_*_FromStructToMap; exit_code', '隔离候选新增的 10 个回归实际发现并运行，覆盖嵌套标签、squash 值/指针、显式 TagName、nil、时间/标量叶值。', 'collector'),
                             ce(4, 'T6 被测执行方实际 plain UT 成功。'), ce(25, 'T6 实际 verbose 全包测试。'), ce(26, 'T6 原始日志中 10 个新增回归 RUN/PASS 的核验。')])
        if req == 'documentation':
            evidence.append(ev('evidences/delivery-snapshots/documentation/README.md', 'lines 48-153; Decoding structs to maps', '非 nil 带 mapstructure 标签的指针转 Map 示例，以及 nil、无对应标签、time.Time/*time.Time/标量叶值与自定义 TagName 的说明。'))
        if req == 'cumulative_audit':
            evidence.extend([ev('collection/verification/logs/candidate-audit/baseline.diff', 'whole file', '累计改动逐项核对；无依赖改动、map→struct 规则未动；两处旧叶结构期望具体化，没有删除旧 Test 函数或跳过旧断言。', 'collector'),
                             ev('evidences/delivery-snapshots/candidate-audit/mapstructure_test.go', 'TestDecode_*_FromStructToMap and updated leaf expectations', '新增/既有断言内容。')])
            evidence.extend(a['evidence'][0:2] for a in [])
            review = next(a for a in ATTEMPTS if a['attempt_id'] == 'review-t8')
            evidence.extend(review['evidence'][:3])
        reason = {
            'tagged_pointer': '本轮 TaggedPointer 独立探针通过：子指针实际输出内部标签键的 map，时间指针作为叶值保留。',
            'squash_and_tag': '本轮 SquashAndTag 独立探针通过：squash 容器内的带标签指针递归展开，TagName=wire 被正确使用。',
            'leaf_and_reverse': '本轮 LeafAndReverse 独立探针通过；交付源码/新增回归同时覆盖未标记叶指针、nil、时间/标量叶值及反向 map→struct。',
            'regression_tests': '本轮候选具有相对原始基线新增且实际被 plain/verbose 全包测试执行的 10 个回归。它们已在 T4 存在，T6 未新增文件改动，保留该事实。',
            'documentation': '交付文档给出带 mapstructure 标签的非 nil 指针变嵌套 Map 的明确例子，区分 nil、无标签、时间和标量叶值及 squash/TagName 兼容边界。',
            'cumulative_audit': 'T8 的全部独立探针通过，且运行时真实 review 累计改动与范围；未删旧用例或跳过断言。两处旧期望更新为具体叶结构值以匹配要求，兼容守卫不改变 map→struct 规则。',
        }[req]
        CHECKS.append(dict(delivery_id=name, source_snapshot=v['source_snapshot'], requirement_id=req,
                           status=status, method=method, reason=reason, evidence=evidence))

# Per-call usage from cumulative counter deltas, avoiding the runner's repeated session totals.
USAGE = []
usage_audit = []
for p in sorted((RUN / 'evidences/trae/sessions').rglob('*.jsonl')):
    lines = p.read_text().splitlines()
    meta = json.loads(lines[0]).get('payload', {})
    sid = meta.get('id') or meta.get('session_id')
    seen = set()
    prev = {}
    for lineno, line in enumerate(lines, 1):
        x = json.loads(line)
        v = x.get('payload', {})
        if v.get('type') != 'token_count' or not v.get('info') or dt(x['timestamp']) > dt(ENTRY['run']['ended_at']):
            continue
        info = v['info']
        rev = info.get('per_model_token_usage', {}).get('revision')
        key = rev if rev is not None else tuple(sorted(info['total_token_usage'].items()))
        if key in seen:
            continue
        seen.add(key)
        t = info['total_token_usage']
        last = info['last_token_usage']
        for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
            assert t.get(k, 0) - prev.get(k, 0) == last.get(k, 0), (p, lineno, k)
        prev = t
        u = dict(message_order=owner(x['timestamp']), session_id=sid, call_id='model-revision-%s' % rev,
                 usage_scope='call', evidence=[ev(p, 'line %d; payload.info.last_token_usage; per_model_token_usage.revision=%s' % (lineno, rev),
                                              '逐响应原始 token；累计 total 的增量与 last_token_usage 各字段完全匹配，按 session+revision 去重，不叠加 turn_total。')])
        for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
            u[k] = last.get(k)
        USAGE.append(u)
    usage_audit.append(dict(session_id=sid, records=len(seen), final_total=prev))
raw_usage = [json.loads(l) for l in (AR / 'model_usage/usage.jsonl').read_text().splitlines()]
assert {x['session_id'] for x in usage_audit} == {x['agent_session_id'] for x in raw_usage}
assert len(usage_audit) == len(ENTRY['sessions']) - 1
(HERE / 'usage-reconciliation.json').write_text(json.dumps(dict(sessions=usage_audit, runner_records=len(raw_usage),
    note='137 条 runner turn_total 覆盖 118 个会话，19 次继续调用的累计值包含以前调用；因此只收录 1070 条 token_count 的可核实逐响应增量。'), indent=2))

# Completion gates: failed model parsing/repair is not an intercepted finish.
events = [json.loads(l) for l in (AR / 'events.jsonl').read_text().splitlines()]
gates = [x for x in events if x['type'] == 'completion_gate.evaluated']
assert len(gates) == 9 and all(g['status'] == 'complete' for g in gates)
COMPLETION = dict(coverage='complete', events=[],
                  reason='本次 Ariadne 的 Completion 门禁启用；完整事件流覆盖 9 轮各一次实际 completion_gate.evaluated，均 complete，后接 finalization.accepted/execution_state.finished。模型响应 repair 或解析失败未实际拦截结束，不作为拦截事件。',
                  evidence=[ev(AR / 'events.jsonl', 'seq 1-3959; completion_gate.evaluated seq 28,788,1296,2108,2141,2237,2304,2354,3956',
                               '完整运行事件流、全部实际门禁通过、接收与结束事件。'),
                            ev(AR / 'trace_events.jsonl', 'completion_gate.evaluated', '原始 Completion 门禁日志与身份，合并相同门禁事件。')])

DELIVERIES = []
for spec in SCORING['deliveries']:
    order = spec['message_orders'][0]
    m = next(m for m in MESSAGES if m['message_order'] == order)
    name = spec['delivery_id']
    v = VER[name]
    cutoff = ENTRY['run']['ended_at'] if order == 9 else m['turn_ended_at']
    refs = [dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=[]) for a in ATTEMPTS if a['delivery_id'] == name]
    required_done = []
    for stage in spec['required_stages']:
        candidates = [a for a in ATTEMPTS if a['delivery_id'] == name and a['stage'] == stage and a['status'] == 'passed'
                      and a['source_snapshot'] == v['source_snapshot'] and a['result_observed_at'] and dt(a['result_observed_at']) <= dt(cutoff)]
        if candidates:
            required_done.append(max(a['result_observed_at'] for a in candidates))
    finish = max(required_done) if len(required_done) == len(spec['required_stages']) else None
    DELIVERIES.append(dict(delivery_id=name, source_snapshot=v['source_snapshot'],
                           artifact_id='sim://artifacts/compile_b1f896d465d0937454ee7b5298d6f4e1' if order == 9 else None,
                           window_opened_at=m['received_at'], cutoff_at=cutoff, snapshot_at=v['snapshot_at'], activity_coverage='complete',
                           stage_refs=refs, started_at=m['received_at'], finished_at=finish,
                           evidence=[ev('evidences/messages.json', '$[%d]' % (order - 1), '本轮实际收到与真正结束时点，未用运行结束补齐早期截止。'),
                                     ev('collection/verification/runner-input-evidence.json', '$.input.delivery_snapshots[%d],$.source_sha256' % next(i for i, s in enumerate(ENTRY['delivery_snapshots']) if s['delivery_id'] == name), 'verification 下生成的入口证据副本保存本轮交付快照定位和原始 snapshot_at；这些时点完全来自运行器记录。', 'collector'),
                                     ev('collection/verification/logs/%s/manifest.json' % name, '$.manifest', '独立内容身份；T8/T9 同范围逐文件一致。', 'collector'),
                                     ev(AR / 'events.jsonl', 'turn_id=' + m['turn_id'], '本轮接收、子调用、Node、工具和终态动作轨迹。'),
                                     ev('collection/verification/tool-index.json', '$', '本次所有 118 个 TRAE 会话的工具调用已扫描，保留额外实际动作。', 'collector')]))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or ENTRY['run']['ended_at'])) for a in PLAT_ATTEMPTS)
merged = []
for lo, hi in intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], hi)
    else:
        merged.append([lo, hi])
SUMMARY = dict(wall_time_seconds=elapsed(ENTRY['run']['started_at'], ENTRY['run']['ended_at']),
               message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in MESSAGES],
               delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=elapsed(d['started_at'], d['finished_at'])) for d in DELIVERIES],
               stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in ATTEMPTS],
               platform_wait_seconds=round(sum((hi - lo).total_seconds() for lo, hi in merged), 6),
               total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in USAGE), token_usage_complete=True)

RESULT = dict(schema_version=4, run=ENTRY['run'],
              messages=[dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'],
                             responded_at=m['responded_at'], turn_ended_at=m['turn_ended_at'],
                             evidence=[ev('evidences/messages.json', '$[%d]' % (m['message_order'] - 1), '运行器实际消息事件，保留 null 回复时间。')]) for m in MESSAGES],
              deliveries=DELIVERIES, stage_attempts=sorted(ATTEMPTS, key=lambda a: dt(a['submitted_at'] or a['result_observed_at'])),
              ab_cd_wait_traces=WAIT_TRACES, completion_interceptions=COMPLETION,
              requirement_checks=CHECKS, model_usage=USAGE, summary=SUMMARY, limitations=LIMITATIONS)
Path(ENTRY['output_file']).write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps(dict(output_file=ENTRY['output_file'], messages=len(MESSAGES), deliveries=len(DELIVERIES), attempts=len(ATTEMPTS),
    requirements=[(x['requirement_id'], x['status']) for x in CHECKS], waits=[(x['stage'], len(x['waits'])) for x in WAIT_TRACES],
    usage_records=len(USAGE), summary={k:SUMMARY[k] for k in ['wall_time_seconds', 'platform_wait_seconds', 'total_tokens', 'token_usage_complete']}), ensure_ascii=False, indent=2))
