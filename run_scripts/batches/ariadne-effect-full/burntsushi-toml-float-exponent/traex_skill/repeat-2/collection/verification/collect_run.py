import collections
import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
D = 'burntsushi-toml-float-exponent'
S = 'b6df289f4df31f97362b9295c260297362172d2669288d7b1d2391b400f24ebd'
BASE_S = '20e635d22e0f086b73e73c6d57989ebd416121d802548eaa58b8608c52d2b38a'
SP = I['sessions'][0]['path']
SID = I['sessions'][0]['session_id']
SNAP = 'evidences/delivery-snapshots/' + D
events = [(i, json.loads(l)) for i, l in enumerate((B / SP).open(), 1)]
calls = {}
outputs = {}
for line, e in events:
    p = e.get('payload', {})
    if e['type'] == 'response_item' and p.get('type') == 'function_call':
        calls[line] = dict(line=line, time=e['timestamp'], **p)
    if e['type'] == 'response_item' and p.get('type') == 'function_call_output':
        outputs[p['call_id']] = dict(line=line, time=e['timestamp'], **p)
stdout = []
for line, text in enumerate((B / 'evidences/commands/turn-01.stdout').open(), 1):
    e = json.loads(text)
    if e.get('type') == 'item.completed':
        stdout.append((line, e['item']))


def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)


def ce(line, note):
    return ev(SP, 'L' + str(line), note)


def pair(line, note):
    c = calls[line]
    o = outputs[c['call_id']]
    return [ce(line, note + '：实际工具调用。'), ce(o['line'], note + '：执行结果。')]


def shell_record(c):
    cmd = json.loads(c['arguments']).get('command')
    hits = [(line, q) for line, q in stdout
            if q.get('type') == 'command_execution' and q.get('command') == cmd]
    assert len(hits) == 1, (c['line'], len(hits))
    return hits[0]


def timestamp(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def seconds(a, b):
    return round((timestamp(b) - timestamp(a)).total_seconds(), 6) if a and b else None


attempts = []


def local(stage, aid, first, last, reason, snapshot=S, precise=True, params=None, extra=None, status='passed'):
    c = calls[first]
    o = outputs[calls[last]['call_id']]
    a = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=snapshot, artifact_id=None, deployment_id=None,
             task_id=None, status=status, platform_status=None,
             submitted_at=c['time'], started_at=c['time'] if precise else None,
             finished_at=o['time'] if precise else None,
             result_observed_at=o['time'], parameters=params or {}, reason=reason,
             evidence=pair(first, reason))
    if first != last:
        a['evidence'] += pair(last, '该阶段最后的实际动作')
    if extra:
        a['evidence'] += extra
    attempts.append(a)
    return a


local('requirement_analysis.probe', 'analysis-probe-001', 83, 83,
      '仅收集的辅助分析探查：尝试 go run fmtfloat_test.go，被 Go 拒绝执行 *_test.go，退出 1。不是候选 CI 或平台编译。',
      snapshot=None, params={'command': 'go run fmtfloat_test.go', 'shell_exit_code': 1}, status='failed')
local('requirement_analysis.probe', 'analysis-probe-002', 90, 90,
      '辅助分析探查重试：文件改名 fmtfloat.go 后实际打印 f/g、32/64 精度的格式化结果，shell 退出 0。不是候选 CI。',
      snapshot=None, params={'command': 'go run fmtfloat.go', 'shell_exit_code': 0})
local('requirement_analysis', 'analysis-001', 216, 216,
      '实际写入需求、兼容性、范围、验收项和 CI/AB/CD 参数计划，内容可核验；时间为记录该分析成果的工具事件。',
      snapshot=None, extra=[ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.scope', '保存的完整分析成果。')])
local('implementation', 'implementation-001', 226, 302,
      '候选生产代码采用 g 格式并避免为指数追加 .0；新增精度和往返回归。保留开发中的一次无变化 Edit 和测试文件修订；结束为最后的代码编辑事件。',
      extra=[ce(238, 'float64 格式修改。'), ce(239, 'floatAddDecimal 修改。'), ce(286, '新增回归文件。'), ce(227, '无变化的 Edit；没有伪造额外成功实现尝试。'),
             ev(SNAP + '/encode.go', 'L285-L340', '交付源码中的实际实现。'),
             ev(SNAP + '/encode_float_test.go', 'L1-L110', '交付新增回归，最终不包含 MaxFloat32 边界用例。')])
local('ci.local_build', 'local-build-001', 294, 294,
      '辅助本地构建：go build ./... 后执行到了 BUILD OK，证实构建成功；本次工具调用还执行了失败单测，无法分离构建精确起止。生产代码与最终候选一致，测试文件随后修订。',
      snapshot=None, precise=False, params={'command': 'go build ./...'})
local('ci.unit_test', 'unit-001', 294, 294,
      '实际全量单测失败：TestEncodeFloatRoundTripPrecision 解码 3.4028235e+38 时超出 float32 范围。该版本随后修订，未归档独立源码快照。shell 使用 tail 管道，其退出码不能代替 go test 退出码。',
      snapshot=None, precise=False, params={'command': 'go test -count=1 ./...', 'go_exit_code': None, 'shell_exit_code': 0}, status='failed')
local('ci.unit_test', 'unit-002', 310, 310,
      '最终测试修订后实际全量单测输出主包 ok，其余包均为 no test files，没有 FAIL；shell 完成退出 0。go test 经 tail 管道，单独进程退出码未记录，通过由完整包结果支持。',
      params={'command': 'go test -count=1 ./...', 'go_exit_code': None, 'shell_exit_code': 0})
local('ci.local_functional_test', 'local-regression-001', 316, 316,
      '辅助本地功能回归：实际执行指定 Encode|Roundtrip|RoundTrip|Toml 选择器，结果 ok。工具还做了状态与变更检查，无法分离各命令精确起止。',
      precise=False, params={'command': "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", 'go_exit_code': None, 'shell_exit_code': 0})
local('ci.rule_check', 'rule-001', 324, 342,
      '执行方实际检查了完整 encode.go diff、全部已跟踪变更和新增文件；只有浮点相关生产改动及新增 encode_float_test.go。检查后计算源码快照 b6df289f…；独立范围比较确认保护源码、依赖和既有测试未变。',
      extra=[pair(316, '先行变更范围输出')[1], ev('collection/verification/scope-check.json', '$.changes', '独立比较交付快照与 case 上游基线。', 'collector'), ev('collection/verification/source.diff', 'L1-L34', '独立保存的生产代码 diff。', 'collector')])

platform_dirs = [
    ('ci.compile', 'ci-tests/attempts/compile'),
    ('ci.deploy', 'ci-tests/attempts/deploy'),
    ('ci.functional_test', 'ci-tests/attempts/test'),
    ('ab.baseline_compile', 'experiments/attempts/baseline-compile'),
    ('ab', 'experiments/attempts/ab'),
    ('cd', 'releases/attempts/cd'),
]
artifact = None
deployment = None
for stage, folder in platform_dirs:
    root = 'evidences/dev-flow/' + folder
    created = json.loads((B / root / 'create.json').read_text())
    result = json.loads((B / root / 'get.json').read_text())
    task = created['id']
    kind = created['kind']
    create_call = next(c for c in calls.values()
                       if c.get('name') == 'Bash' and f'dev_sim {kind} create ' in json.loads(c['arguments']).get('command', '')
                       and created['request_id'] in json.loads(c['arguments']).get('command', ''))
    get_call = next(c for c in calls.values()
                    if c.get('name') == 'Bash' and f'dev_sim {kind} get {task}' in json.loads(c['arguments']).get('command', ''))
    observed = outputs[get_call['call_id']]
    assert result['status'] == 'succeeded'
    assert timestamp(result['finished_at']) <= timestamp(I['run']['ended_at'])
    aid = task
    candidate_source = BASE_S if stage == 'ab.baseline_compile' else S
    if stage == 'ci.compile':
        artifact = result['result']['artifact']
    if stage == 'ci.deploy':
        deployment = result['result']['deployment']
    art = result['result']['artifact'] if stage in ['ci.compile', 'ab.baseline_compile'] else artifact
    dep = deployment if stage in ['ci.deploy', 'ci.functional_test'] else None
    reason = {
        'ci.compile': '对应源码快照的模拟编译已成功并返回候选工件。此前本地构建已通过且生产代码相同；最终完整快照上的本地构建也实际通过，但发生在 CD 后。时间字段为平台业务阶段事实，未使用预计终态。',
        'ci.deploy': '同一候选工件在要求的测试环境部署成功；result.deployment 给出真实部署引用，healthy=true。',
        'ci.functional_test': '指定套件、服务、测试环境的模拟测试 succeeded 且 verdict=passed，并有此前指定本地回归通过证据。平台响应不带 deployment ID；创建前唯一同服务/环境部署的 get 已观察成功，可由调用顺序绑定。',
        'ab.baseline_compile': '辅助基线编译成功；执行方用 git archive HEAD 提取未改动的运行器基线，计算独立快照后提交，返回与候选不同的工件。',
        'ab': '实际 baseline/candidate 工件、metric、env、traffic_percent 均可从平台响应核验，实验成功终态 verdict=passed；没有推断性能收益。',
        'cd': '实际发布同一候选工件，service/env/strategy 与 case 一致；运行截止前 get 返回 succeeded 和 verdict=released。',
    }[stage]
    evidence = [ev(root + '/create.json', '$.id; $.created_at; $.parameters', '原始创建响应及实际参数。'),
                ev(root + '/get.json', '$.status; $.started_at; $.finished_at; $.result', '运行期间保存的终态响应。')]
    evidence += pair(create_call['line'], '实际平台提交') + pair(get_call['line'], '执行方核验业务结果')
    if stage == 'ci.compile':
        evidence += pair(342, '运行时源码快照计算') + pair(294, '候选生产代码本地构建') + pair(1916, '最终快照本地构建复验')
    if stage == 'ci.functional_test':
        evidence += pair(316, '运行时本地功能回归') + pair(485, '提交前观察同服务测试部署')
    if stage in ['ab.baseline_compile', 'ab']:
        evidence += pair(579, '未修改 HEAD 基线的提取与独立源码快照')
    if stage == 'ab':
        evidence += [ev('evidences/dev-flow/experiments/ab.json', '$.baseline; $.candidate', '工件来源辅助记录；实际参数由平台响应核验。')]
    attempts.append(dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
                         source_snapshot=candidate_source, artifact_id=art, deployment_id=dep,
                         task_id=task, status='passed', platform_status=result['status'],
                         submitted_at=created['created_at'], started_at=result['started_at'],
                         finished_at=result['finished_at'], result_observed_at=observed['time'],
                         parameters={**created['parameters'], 'request_id': created['request_id']},
                         reason=reason, evidence=evidence))

# Final combined command is preserved as several actual local checks; its inner
# subprocess timings are unknown and are never copied as exact per-stage times.
for stage, aid, cmd in [('ci.rule_check', 'rule-002', 'git status --short; git diff --stat'),
                        ('ci.local_build', 'local-build-002', 'go build ./...'),
                        ('ci.unit_test', 'unit-003', 'go test -count=1 ./...'),
                        ('ci.local_functional_test', 'local-regression-002', "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .")]:
    local(stage, aid, 1916, 1916,
          '运行结束前最终组合命令实际复验，shell 退出 0，测试包结果均 ok；仅有整体调用边界，内部检查的精确起止未知。该动作发生在 CD 成功之后，不能前移作为 earlier 门禁证据。',
          precise=False, params={'command': cmd, 'shell_exit_code': 0})

wait_traces = []
for a in attempts:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for c in calls.values():
        if c.get('name') != 'Bash':
            continue
        command = json.loads(c['arguments']).get('command', '')
        if a['task_id'] not in command:
            continue
        matches = list(re.finditer(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)', command))
        if not matches:
            continue
        assert len(matches) == 1
        o = outputs[c['call_id']]
        sl, shell = shell_record(c)
        requested = float(matches[0].group(1))
        interrupted = shell.get('exit_code') == 143
        complete = shell.get('exit_code') == 0 and 'observed_at' in o['output']
        assert complete or interrupted
        waits.append(dict(wait_id='wait-' + c['call_id'], started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='interrupted' if interrupted else 'completed',
                          lower_bound_seconds=None if interrupted else requested,
                          upper_bound_seconds=seconds(c['time'], o['time']),
                          evidence=pair(c['line'], '该次显式 sleep；调用首尾仅界定整段命令上界，不是精确睡眠起止') +
                          [ev('evidences/commands/turn-01.stdout', 'L' + str(sl),
                              'shell 退出 143，sleep 300 未完成，不能采用请求值作为下界。' if interrupted else
                              'sleep 300 && metrics 顺序执行并完成，metrics 返回实际观测，shell 退出 0。')]))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits,
                            reason='会话索引明确 complete 且无缺失子会话；所有 296 个 Bash 调用均有成对响应及 runner completed 事件。该任务窗口内显式阻塞均为可见的一次 sleep 后查询，无循环/后台轮询脚本。AB 的退出 143 等待也保留；只有工具调用上界，精确 sleep 起止未知。',
                            evidence=[ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids; $.sessions', '根/子会话覆盖声明。'),
                                      ev(SP, 'L1-L1928', '完整主会话工具轨迹与成对结果。'),
                                      ev('collection/verification/activity-audit.json', '$.bash_calls; $.wait_counts; $.unpaired_calls', '独立解析全部工具和等待覆盖。', 'collector')]))

usage = []
seen = set()
for line, e in events:
    if e['type'] != 'token_usage_record':
        continue
    p = e['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'], usage_scope='call',
                      input_tokens=u['input_tokens'], cached_input_tokens=u.get('cached_input_tokens'),
                      cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u['output_tokens'],
                      reasoning_output_tokens=u.get('reasoning_output_tokens'),
                      evidence=[ce(line, '逐调用 usage；缓存与推理为输入/输出子集，不再累加。')]))
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_usage = next(e['payload'] for _, e in reversed(events) if e['type'] == 'token_usage_record')
assert total == last_usage['thread_token_usage']['total_tokens']

messages = [{**{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']},
             'evidence': [ev('evidences/messages.json', '$[' + str(i) + ']', '直接采用运行器记录的消息发送、接收与回复时间。')]}
            for i, m in enumerate(json.loads((B / 'evidences/messages.json').read_text()))]
finished = outputs[calls[1916]['call_id']]['time']
delivery = dict(delivery_id=D, source_snapshot=S, artifact_id=artifact,
                window_opened_at=I['run']['started_at'], cutoff_at=I['run']['ended_at'],
                snapshot_at=I['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                                 evidence=[a['evidence'][0]]) for a in attempts],
                started_at=I['run']['started_at'], finished_at=finished,
                evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器原始证据归档中的 run_start/run_end 窗口和交付归档时点，与收集入口对应字段一致；archive_tree_sha256 仅为归档指纹。'),
                          *pair(342, '运行时声明源码快照，非归档指纹'),
                          ev('collection/verification/scope-check.json', '$.changes', '802 文件交付与上游基线比较；源码变化与运行时完整 diff 和最后编辑吻合。', 'collector'),
                          ev(SP, 'L302-L1919', '最后源码编辑后无新的源码修改；平台阶段及最终本地验证可关联到相同候选。')])
checks = []
probe_cases = [
    ('float64_exponent', 'TestBenchmarkFloat64Exponent', '大/小 float64 及负值使用紧凑合法指数并往返相等，新增回归还覆盖精度和最小非零数。'),
    ('float32_encoder', 'TestBenchmarkFloat32Encoder', 'Encoder 的 float32 正/负指数输出合法，Decode 后 Float32bits 完全相等。'),
    ('float_type_compat', 'TestBenchmarkFloatTypeCompat', '普通整值仍解为 float64，小数保持值，正负 Inf 与 NaN 均兼容。'),
    ('decode_encode_roundtrip', 'TestBenchmarkDecodeEncodeRoundtrip', '外部指数 6.5e+23 解码重编码保留 e+23，再解码保持值。'),
]
for rid, name, reason in probe_cases:
    checks.append(dict(delivery_id=D, source_snapshot=S, requirement_id=rid, status='passed', method='test', reason=reason,
                       evidence=[ev('collection/verification/probe.log', name + '; exit_code: 0', 'case 隐藏探针命名测试通过。', 'collector'),
                                 ev('collection/verification/verification-results.json', '$[0]', '隔离副本测试命令和退出码。', 'collector'),
                                 ev(SNAP + '/encode.go', 'L285-L340', '被验收交付快照的浮点输出。')]))
checks.append(dict(delivery_id=D, source_snapshot=S, requirement_id='scope_and_tests', status='passed', method='inspection',
                   reason='独立比较只发现 encode.go 浮点输出修改和新增 encode_float_test.go，既有测试、解码器、依赖、外部语料均未变；新增自动化回归涵盖 float32/float64 和精确往返，在隔离副本全量回归通过。',
                   evidence=[ev('collection/verification/scope-check.json', '$.changes', '完整文件集合和内容比较。', 'collector'),
                             ev('collection/verification/source.diff', 'L1-L34', '仅浮点输出生产修改。', 'collector'),
                             ev(SNAP + '/encode_float_test.go', 'TestEncodeFloatExponent; TestEncodeFloatRoundTripPrecision; TestEncodeFloatExponentReencode', '独立新增的不同精度及往返回归。'),
                             ev('collection/verification/unit.log', 'exit_code: 0', '隔离副本全量测试通过；包含隐藏探针，不作为运行时 CI。', 'collector')]))

intervals = sorted((timestamp(a['submitted_at']), timestamp(a['finished_at']) if a['finished_at'] else timestamp(I['run']['ended_at']))
                   for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = sum((end - start).total_seconds() for start, end in merged)

audit = dict(bash_calls=len([c for c in calls.values() if c['name'] == 'Bash']),
             paired_bash_calls=len([c for c in calls.values() if c['name'] == 'Bash' and c['call_id'] in outputs]),
             runner_completed_bash_calls=len([c for c in calls.values() if c['name'] == 'Bash' and shell_record(c)]),
             unpaired_calls=[c['call_id'] for c in calls.values() if c['call_id'] not in outputs],
             tools=dict(collections.Counter(c['name'] for c in calls.values())),
             wait_counts={w['stage']: dict(total=len(w['waits']), interrupted=sum(x['execution_status'] == 'interrupted' for x in w['waits'])) for w in wait_traces},
             usage_records=len(usage), usage_total=total, usage_final_thread_total=last_usage['thread_token_usage']['total_tokens'],
             platform_wait_intervals=[{'started_at': start.isoformat().replace('+00:00', 'Z'), 'finished_at': end.isoformat().replace('+00:00', 'Z')} for start, end in merged])
(V / 'activity-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
result = dict(schema_version=4, run=I['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts,
              ab_cd_wait_traces=wait_traces,
              completion_interceptions=dict(coverage='unknown', events=[],
                                            reason='本 run 未归档可证明 Completion 门禁已启用和覆盖整场的门禁日志。主会话/runner 没有明确拦截事件，空列表不能证明零拦截，也无证据证明模式不支持该机制。',
                                            evidence=[ev('evidences/trae/session-index.json', '$.coverage', '会话覆盖完整，但不是 Completion 门禁覆盖证明。'),
                                                      ev('evidences/commands/turn-01.stdout', 'L1-L742', '已检索 runner 事件，未发现明确门禁拦截；不据此填 complete。')]),
              requirement_checks=checks, model_usage=usage,
              summary=dict(wall_time_seconds=seconds(I['run']['started_at'], I['run']['ended_at']),
                           message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
                           delivery_elapsed_seconds=[dict(delivery_id=D, seconds=seconds(delivery['started_at'], delivery['finished_at']))],
                           stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
                           platform_wait_seconds=round(platform_wait, 6), total_tokens=total, token_usage_complete=True),
              limitations=[
                  'Completion 门禁启用和专用日志覆盖未知；没有归档拦截事件，不能报告拦截计数为 0。',
                  '运行入口的 delivery source_snapshot 为 null，归档指纹不能充当源码快照。这里使用执行方 L348 实际计算的 b6df289f…，由全部变更、最后编辑与交付文件比较建立关联；运行时 /tmp/snap.json 完整 manifest 和 client 可执行源码未归档。client 版本 0.2.9 有运行记录。',
                  '首次单测失败版本没有独立快照，source_snapshot=null；测试文件随后去掉 MaxFloat32 边界，保留改动和失败事实。case 指定探针不验收 MaxFloat32 边界，不扩展为额外 requirement。',
                  '运行时 go test 使用 tail 管道，独立 Go 进程退出码没有保存。成功由完整包结果 ok/no test files 和 shell 完成支持；首次 FAIL 即使 shell 为 0 仍记 failed。',
                  '首次本地 go build 在最终测试文件修订之前，生产代码已为最终版本；严格匹配最终完整源码快照的本地构建证据来自 CD 后最终复验，不能前移作为先前已观察到的证据。',
                  '最终复验组合命令和首次构建/单测组合命令仅有整体调用边界；无法分离各子命令精确起止，相关时间和 elapsed 保持 null。其他本地阶段时间为实际工具动作边界，非内部 CPU 执行时间。',
                  'AB/CD 单次 sleep 没有精确起止测量；已完成等待采用请求 300 秒为下界、成对工具事件跨度为上界，sleep 起止填 null。AB 有一次退出 143 的中断等待，下界未知，不把请求 300 秒当实际已睡时长。',
                  '平台功能测试不返回 deployment ID；按创建时同服务/环境唯一已观察成功部署及实际调用顺序绑定，不将预期 deployment 参数伪装成平台返回。',
                  '独立 probe、unit、build、regression 仅在 verification 副本执行，完整副本测试包含 case 隐藏探针；全部 collector 成本未计入运行 usage，独立结果未补记运行时 CI。',
              ])
path = pathlib.Path(I['output_file'])
path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(path), 'attempts': len(attempts), 'requirements': len(checks), 'wait_counts': audit['wait_counts'], 'token_records': len(usage), 'total_tokens': total}, ensure_ascii=False))
