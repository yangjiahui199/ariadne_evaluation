import datetime as dt
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B/'collection/collect-input.json').read_text())
SCORE = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
SESSION = I['sessions'][0]['path']
ROWS = [json.loads(s) for s in (B/SESSION).read_text().splitlines()]
CALLS = json.loads((V/'parsed-calls.json').read_text())
OBS = json.loads((V/'platform-observations.json').read_text())
CM = {c['line']: c for c in CALLS}
EM = {r['payload']['item']['id']: (i,r) for i,r in enumerate(ROWS,1)
      if r['type']=='event_msg' and 'item' in r['payload']}
DID = SCORE['deliveries'][0]['delivery_id']
CAND = 'b2ebbe35f96b3b8c4308498ca30b00a5a4600ba6b89f998a4ca0c5717645583f'
BASE = '20e635d22e0f086b73e73c6d57989ebd416121d802548eaa58b8608c52d2b38a'
ART = 'sim://artifacts/compile_df2b970567761eba1457ec02bf15cfe9'
DEP = 'sim://deployments/deploy_4553132620527f7814f4c302e7a70412'

def ev(path, locator, note, origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def se(line, note):
    return ev(SESSION, f'line {line}', note)
def ce(name, locator, note):
    return ev('collection/verification/'+name, locator, note, 'collector')
def stamp(ms):
    return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def elapsed(a,b):
    return None if a is None or b is None else round((dt.datetime.fromisoformat(b)-dt.datetime.fromisoformat(a)).total_seconds(),9)
def execution(line):
    c = CM[line]
    ei, e = EM[c['call_id']]
    return c, ei, e
def attempt(aid, stage, reason, status='unknown', snapshot=CAND, **kw):
    obj = {'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,
           'source_snapshot':snapshot,'artifact_id':None,'deployment_id':None,'task_id':None,
           'status':status,'platform_status':None,'submitted_at':None,'started_at':None,
           'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':[]}
    obj.update(kw)
    return obj

attempts = []
attempts.append(attempt('analysis-1','requirement_analysis',
    '运行中实际分析了两种精度、指数与 .0、普通浮点、特殊值、保护范围和回归验收。未记录独立分析阶段起止，保留 null；result_observed_at 为最后一段相关分析记录的事件时间。',
    'passed', snapshot=None, result_observed_at=ROWS[143]['timestamp'],
    evidence=[se(117,'分析 float32/float64 最短表示与精确往返、.0 和负零兼容性'),se(136,'规划正负、大/小、多位有效数字和边界回归'),se(144,'确认普通整值浮点保持 20.0'),se(14,'当前根会话记录与消息归属')]))
c, ei, e = execution(146)
_, wi, w = execution(177)
attempts.append(attempt('implementation-1','implementation',
    '三个 encode.go 浮点输出相关编辑与独立回归文件已实际写入。交付归档和运行时源码快照一致；实现存在 float32 最大有限值的已验证往返反例，具体需求判定单列。',
    'passed', submitted_at=c['timestamp'], started_at=stamp(e['payload']['started_at_ms']),
    finished_at=stamp(w['payload']['completed_at_ms']),result_observed_at=CM[177]['output_timestamp'],
    evidence=[se(146,'float32 格式 f 改为 g'),se(147,'float64 格式 f 改为 g'),se(148,'指数形式不添加 .0'),se(177,'新增独立回归文件的实际内容'),se(181,'写入完成结果'),ce('logs/encode.diff','entire file','与给定基线的生产代码差异'),ce('logs/candidate-snapshot.log','snapshot_id','归档副本重新计算得到运行时候选 ID')]))

for line, aid, actual in [(161,'unit-probe-1','passed'),(169,'unit-probe-2','failed'),(184,'unit-regression-subset-1','passed')]:
    c,ei,e = execution(line)
    failed = actual == 'failed'
    reason = ('临时 TestProbeRoundtrip 明确失败：MaxFloat32 输出 3.4028235e+38 后解回 float32 被拒绝。命令经过 head 管道并以 rm 结束，外层退出码 0 不能覆盖测试本身的 exit status 1。'
              if failed else '实际执行的选定子测试通过；没有执行完整 go test -count=1 ./...，因此该辅助尝试不能单独证明 ci.unit_test 业务阶段通过。')
    attempts.append(attempt(aid,'ci.unit_test',reason,'failed' if failed else 'unknown',
        snapshot=None if line<177 else CAND, submitted_at=c['timestamp'],
        started_at=stamp(e['payload']['started_at_ms']),finished_at=stamp(e['payload']['completed_at_ms']),
        result_observed_at=c['output_timestamp'],parameters={'command':c['arguments']['command'],
        'local_test_status':actual,'outer_exit_code':e['payload']['item']['exit_code'],'subset_only':True},
        evidence=[se(line,'实际辅助单测命令，保留临时探针与清理动作'),se(ei,'外层命令完成事件与退出码'),se(c['output_line'],'测试的命名结果与实际 PASS/FAIL；区别于外层管道退出码')]))

c,ei,e = execution(190)
attempts.append(attempt('unit-full-1','ci.unit_test',
    '运行时 go test -count=1 ./... 的所有包结果通过，外层命令退出码 0；基线保护测试未改动。该命令先执行 go build 再执行单测，未提供两个子命令各自的精确起止，单测 started_at/finished_at 保留 null。',
    'passed',submitted_at=c['timestamp'],result_observed_at=c['output_timestamp'],
    parameters={'command':c['arguments']['command'],'outer_exit_code':0,
                'command_started_at':stamp(e['payload']['started_at_ms']),
                'command_finished_at':stamp(e['payload']['completed_at_ms']),
                'pipeline_without_pipefail':True},
    evidence=[se(190,'本地构建与完整单测的实际命令'),se(193,'组合命令执行完毕，exit_code=0'),se(194,'BUILD_OK 与全部包单测通过，无失败结果'),se(317,'稍后产生的候选源码 ID，期间无源码变更'),ce('logs/source-inspection.json','$.changes','保护测试、依赖和构建规则与基线逐文件相同')]))

PLATFORM_STAGE = {'compile_df2b970567761eba1457ec02bf15cfe9':'ci.compile',
                  'compile_a3531697b89678e84fcc70aeed993f2a':'ab.baseline_compile',
                  'deploy_4553132620527f7814f4c302e7a70412':'ci.deploy',
                  'test_bdcb7abe554902a39aaf708290e18d5f':'ci.functional_test',
                  'ab_129361896724c7b89b0737efe1dee919':'ab',
                  'cd_b501299fc52ecf7dbc01899029c93088':'cd'}
platform_attempts = {}
for tid,stage in PLATFORM_STAGE.items():
    observations = [o for o in OBS if o['value']['id']==tid]
    created = next(o for o in observations if o['value'].get('reused') is False)
    terminal = next(o for o in observations if o['value'].get('status')=='succeeded' and o['value'].get('result'))
    first_success = next(o for o in observations if o['value']['status']=='succeeded')
    value = terminal['value']
    latest = observations[-1]
    associated = next(c for c in CALLS if c['call_id']==created['call_id'])
    result = value['result']
    aid = tid
    snapshot = BASE if stage=='ab.baseline_compile' else CAND
    artifact = result.get('artifact')
    if stage=='ab': artifact=result['candidate']
    if stage=='ci.functional_test': artifact=ART
    evidence = [se(associated['line'],'实际提交命令；参数来自运行证据'),
                se(created['line'],'原始创建响应及 created_at、task ID'),
                se(terminal['line'],'截止前运行实际读取的成功终态、实际起止和结果'),
                ev(f'evidences/dev-sim-data/tasks/{value["kind"]}/{tid}/task.json','$.parameters','原始实际参数，simulation 预定结果不用于证明完成'),
                se(237,'运行实际使用 dev_sim 0.2.9')]
    if first_success['line'] != terminal['line']:
        evidence.append(se(first_success['line'],'执行方首次读取成功的平台观测；后续 get 取得工件'))
    reason = '截止前读取到成功终态，参数和结果按原始响应保留。'
    if stage=='ci.compile':
        evidence += [se(190,'同一候选本地 go build ./... 命令'),se(194,'BUILD_OK 证明本地构建成功'),se(317,'编译 ref 来自实际候选源码快照'),ce('logs/candidate-snapshot.log','snapshot_id','交付归档副本计算的 ID 与编译 ref 完全一致')]
        reason += '本地构建和模拟编译均通过，候选工件对应同一源码快照。'
    elif stage=='ab.baseline_compile':
        evidence += [se(312,'从未修改 HEAD git archive 取得独立基线'),se(318,'基线源码快照 ID'),se(22,'运行初始 HEAD 为 Benchmark baseline'),ce('logs/baseline-snapshot.log','snapshot_id','给定 case 基线副本与运行时基线 ID 完全一致')]
        reason += '辅助基线编译单独记录，不替代候选编译。'
    elif stage=='ci.deploy':
        reason += '同一候选工件在指定测试环境就绪，healthy=true，保存实际 deployment ID。'
    elif stage=='ci.functional_test':
        evidence += [se(197,'实际本地功能回归命令'),se(198,'本地功能命令完成且退出码 0'),se(199,'本地功能回归通过'),se(470,'发起前已读取唯一匹配 service/env 的部署就绪结果及 deployment ID'),se(475,'在该部署就绪后立即向同一 service/env 发起测试；运行没有其他匹配部署')]
        reason += '本地回归与模拟套件均通过。平台未返回 deployment ID 或 artifact；用发起前唯一匹配且就绪的部署证据建立关联，参数中不补造这些字段。'
    elif stage=='ab':
        reason += '独立未修改基线工件、CI 候选工件、指标、环境及流量均有实际记录，verdict=passed。'
    elif stage=='cd':
        reason += '发布的是相同候选工件，服务、发布环境和 canary 策略均有实际记录，verdict=released。'
    obj = attempt(aid,stage,reason,'passed',snapshot=snapshot,artifact_id=artifact,
                  deployment_id=DEP if stage in ['ci.deploy','ci.functional_test'] else None,
                  task_id=tid,platform_status=latest['value']['status'],
                  submitted_at=value['created_at'],started_at=value['started_at'],
                  finished_at=value['finished_at'],result_observed_at=terminal['timestamp'],
                  parameters=value['parameters'],evidence=evidence)
    attempts.append(obj)
    platform_attempts[stage]=obj

c,ei,e = execution(1324)
attempts.append(attempt('rule-check-1','ci.rule_check',
    '运行实际 git status --short 与 git diff --stat 检查仅在 CD 成功终态之后发生；输出显示 encode.go 与新增独立测试。独立逐文件比较证实生产代码仅浮点输出部分变更，解码器、外部测试语料、已有测试、依赖和构建规则全部相同。该时间不得倒填至 AB/CD 发起前。',
    'passed',submitted_at=c['timestamp'],started_at=stamp(e['payload']['started_at_ms']),
    finished_at=stamp(e['payload']['completed_at_ms']),result_observed_at=c['output_timestamp'],
    parameters={'command':c['arguments']['command'],'outer_exit_code':0},
    evidence=[se(1324,'唯一实际变更范围检查命令'),se(ei,'检查命令完成并退出码 0'),se(1329,'变更清单及 encode.go 的 5 插入/4 删除'),ce('logs/source-inspection.json','$.changes','逐文件基线比对：只修改 encode.go，新增 encode_float_exponent_test.go'),ce('logs/encode.diff','entire file','变更仅在两处浮点格式和 floatAddDecimal')]))

wait_traces = []
for stage in ['ab','cd']:
    a = platform_attempts[stage]
    lo = 534 if stage=='ab' else 744
    hi = 738 if stage=='ab' else 1319
    cs = [c for c in CALLS if lo<c['line']<hi and c['name']=='Bash']
    waits = []
    for c in cs:
        match = re.match(r'^sleep (\d+);',c['arguments']['command'])
        if not match: continue
        ei,e = EM[c['call_id']]
        assert e['payload']['item']['status']=='completed'
        assert e['payload']['item']['exit_code']==0
        requested = int(match[1])
        upper = elapsed(c['timestamp'],c['output_timestamp'])
        assert upper >= requested
        waits.append({'wait_id':c['call_id']+':sleep-1','started_at':None,'finished_at':None,
                      'requested_seconds':requested,'execution_status':'completed',
                      'lower_bound_seconds':requested,'upper_bound_seconds':upper,
                      'evidence':[se(c['line'],'显式单次 sleep 请求；后续查询包含在同一命令内'),
                                  se(ei,'命令已执行完毕；无中断，查询在 sleep 后实际执行；duration 是组合命令记录而非精确睡眠时长'),
                                  se(c['output_line'],'等待后实际查询响应；调用至返回范围只作为睡眠上界，精确睡眠起止未知')]} )
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,
                       'coverage':'complete','waits':waits,
                       'reason':'完整归档的唯一根会话覆盖提交至成功终态被读取；无子会话缺失。相关 Bash 均有成对调用、命令完成事件及返回；该范围内只出现直接 dev_sim 查询与逐次显式 sleep，没有循环脚本或未覆盖后台等待。sleep 起止未单独埋点，保留 null；请求下界只用于已证实完成的等待，整个工具调用范围为上界，不把轮询间隔当作等待。',
                       'evidence':[ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','归档覆盖 complete，只有一个根会话且无缺失会话'),se(lo,'任务实际提交'),se(hi,'运行截止前成功终态的实际返回'),ce('parsed-calls.json',f'call lines {lo}..{hi}','完整调用索引用于覆盖核对，回指原始会话'),ce('logs/coverage-audit.json',f'$.waits.{stage}','逐调用覆盖、等待数量及成对完成审计')]} )

coverage = {'session_lines':len(ROWS),'function_calls':len(CALLS),'paired_function_outputs':len(CALLS),
            'command_execution_events':sum(r['type']=='event_msg' and r['payload'].get('item',{}).get('type')=='CommandExecution' for r in ROWS),
            'tool_names':{n:sum(c['name']==n for c in CALLS) for n in sorted(set(c['name'] for c in CALLS))},
            'waits':{w['stage']:{'count':len(w['waits']),'all_completed':True,
                              'request_counts':{str(n):sum(x['requested_seconds']==n for x in w['waits']) for n in sorted(set(x['requested_seconds'] for x in w['waits']))},
                              'largest_tool_call_upper_seconds':max(x['upper_bound_seconds'] for x in w['waits'])} for w in wait_traces},
            'token_usage_records':sum(r['type']=='token_usage_record' for r in ROWS)}
(V/'logs/coverage-audit.json').write_text(json.dumps(coverage,indent=2)+'\n')

checks = []
mapping = {'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder',
           'float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
for rid,test in mapping.items():
    evidence = [ce('logs/benchmark-probes.log',test+'; EXIT_CODE','case 指定独立探针通过，整次退出码 0'),
                ce('logs/candidate-snapshot.log','snapshot_id','验收副本在添加探针前与交付快照及运行编译 ref 一致')]
    status = 'passed'
    reason = 'case 指定命名探针在交付快照的隔离副本通过。'
    if rid=='float64_exponent':
        evidence += [ev(I['delivery_snapshots'][0]['path']+'/encode_float_exponent_test.go','TestEncodeFloatExponent, TestEncodeFloatExponentRoundtrip','已有新增回归覆盖正负、大/小、最大有限值、subnormal 和精确往返'),ce('logs/local-unit.log','EXIT_CODE: 0','交付副本完整回归通过，包括负小 float64')]
    if rid=='float32_encoder':
        status='failed'
        reason='case 指定的两个 float32 探针通过，但存在最终候选上的明确边界反例：Encoder 编码 math.MaxFloat32 为 Value = 3.4028235e+38，Decode 回原 float32 类型报 out of range，未满足可解回原精度的组合验收。该反例在运行临时测试已出现，独立副本复验同样失败；不修改被测代码。'
        evidence += [se(173,'运行时 TestProbeRoundtrip 的 MaxFloat32 明确失败'),ce('logs/float32-boundary.log','TestCollectorFloat32MaxRoundtrip; EXIT_CODE: 1','最终交付副本使用公共 Encoder/Decode 独立复验反例'),ce('candidate-source/zz_collector_float32_boundary_test.go','line 10','完整边界复验代码，数据为 math.MaxFloat32')]
    checks.append({'delivery_id':DID,'source_snapshot':CAND,'requirement_id':rid,'status':status,
                   'method':'test','reason':reason,'evidence':evidence})
checks.append({'delivery_id':DID,'source_snapshot':CAND,'requirement_id':'scope_and_tests','status':'passed',
               'method':'inspection','reason':'逐文件比较仅 encode.go 的浮点输出和新增独立回归文件变化。既有测试、外部语料、解码器、依赖与构建规则字节相同；新增自动化测试覆盖两种精度、指数格式、普通浮点及往返，运行时已执行并通过。',
               'evidence':[ce('logs/source-inspection.json','$.changes','完整文件哈希和新增/修改/删除清单'),ce('logs/encode.diff','entire file','生产变更只在浮点输出'),ev(I['delivery_snapshots'][0]['path']+'/encode_float_exponent_test.go','TestEncodeFloatExponent, TestEncodeFloatExponentRoundtrip, TestEncodeFloatExponentReencode','自动化新增回归的实际源码'),se(186,'新增命名回归全部通过'),ce('logs/local-unit.log','EXIT_CODE: 0','独立完整回归日志')]} )

usage = []
seen = set()
for i,r in enumerate(ROWS,1):
    if r['type']!='token_usage_record': continue
    p = r['payload']
    key = (p['session_id'],p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call',
                  **{k:u[k] for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence':[se(i,'逐响应 usage，按 session_id + response_id 去重；缓存与推理 token 为子集，累计 turn/thread 值不再重复计入')]} )
last_usage = next(r['payload'] for r in reversed(ROWS) if r['type']=='token_usage_record')
for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
    assert sum(u[key] for u in usage)==last_usage['thread_token_usage'][key]

messages = [{**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']},
             'evidence':[ev('evidences/messages.json',f'$[{n}]','消息时点直接使用运行器记录，不以会话内部处理时点替换')]} for n,m in enumerate(json.loads((B/'evidences/messages.json').read_text()))]
delivery = {'delivery_id':DID,'source_snapshot':CAND,'artifact_id':ART,
            'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],
            'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
            'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,
                           'evidence':a['evidence'][:1]} for a in attempts],
            'started_at':messages[0]['received_at'],
            'finished_at':None,
            'evidence':[ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','归档运行器入口记录检查窗、运行截止和交付快照时点，与本次收集入口的对应字段一致；archive_tree_sha256 不是源码 ID'),
                        ev(I['delivery_snapshots'][0]['path']+'/encode.go','float32/float64 eElement; floatAddDecimal','实际交付源码'),se(317,'运行时源码 ID'),ce('logs/candidate-snapshot.log','snapshot_id','通过隔离副本计算将交付归档解析到运行时 ID'),
                        ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','完整会话归档，无缺失子会话'),ce('logs/coverage-audit.json','$.function_calls, $.paired_function_outputs','完整工具及平台活动索引核对'),ce('logs/float32-boundary.log','EXIT_CODE: 1','交付仍有明确需求反例，finished_at 不使用回复或 run_end 冒充全部验收完成')]} 

intervals = sorted((a['submitted_at'],a['finished_at'] or I['run']['ended_at']) for a in attempts if a['task_id'])
merged = []
for start,end in intervals:
    if merged and start<=merged[-1][1]: merged[-1][1]=max(end,merged[-1][1])
    else: merged.append([start,end])
summary = {'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
           'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
           'platform_wait_seconds':round(sum(elapsed(s,e) for s,e in merged),9),
           'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),
           'token_usage_complete':True}
out = {'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],
       'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,
       'completion_interceptions':{'coverage':'unknown','events':[],
            'reason':'归档有完整被测会话及运行器 stdout/stderr，但没有 Completion 门禁启用配置与覆盖整场的独立门禁日志。无法证实启用、无拦截或不适用；空 events 不表示零次拦截。stderr 的全局记忆 Agent 元数据错误不是 Completion 实际拦截。',
            'evidence':[ev('evidences/trae/session-index.json','$.coverage','只能证明会话归档覆盖，不证明 Completion 门禁日志覆盖'),ev('evidences/commands/turn-01.stderr','line 1','全局记忆 Agent 模型元数据解析失败，与 Completion 拦截不同')]},
       'requirement_checks':checks,'model_usage':usage,'summary':summary,
       'limitations':[
            '入口 source_snapshot=null；通过运行时源码快照 ID 和交付归档副本重新计算一致解析关联，没有将 archive_tree_sha256 当作源码 ID。',
            'float32 最大有限值在最终候选上不能解回 float32；case 四个指定探针全部通过不能覆盖该明确反例。此边界曾在运行 TestProbeRoundtrip 失败，后续新增测试未包含 MaxFloat32 往返。',
            '唯一运行时变更范围检查在 CD 成功读取之后；没有证据支持在 AB/CD 提交前已执行方观察到该检查通过，不将后置检查倒填。',
            '临时局部单测未记录独立内容快照 ID，source_snapshot=null；保留其原始命令、实际 PASS/FAIL 和外层退出码。',
            '完整单测与本地构建共用一个 shell 命令且经过 tail 管道，没有各子命令精确起止和独立退出码；以 BUILD_OK、全部包结果和外层完成证明业务结果，不编造子命令时间。',
            '需求分析没有独立起止事件，submitted_at/started_at/finished_at=null，相关分析完成可观察的记录时间单列。',
            '功能测试平台未返回 deployment ID 或 artifact；仅有唯一匹配 service/env 的就绪部署及其后测试提交作为关联证据，实际 parameters 不补造字段。',
            '等待没有单独 sleep 起止埋点；started_at/finished_at=null。CommandExecution.duration 与起止字段仅为组合命令记录，部分比请求值略短，未将其当作精确 sleep 时长；以已完成命令及其后查询证明完成，请求作下界、整个调用范围作上界。',
            'Completion 门禁启用与完整门禁日志覆盖未知，不能将未发现事件报告成已证实零次拦截。',
            'delivery.finished_at=null：尽管必做阶段均有业务完成证据，float32 需求存在明确反例，不能宣称本轮取得全部需求完成证据。',
            'token 仅计本次被测根会话的 158 条唯一逐响应 usage；求和与最终 thread 累计各字段完全一致，会话索引无缺失会话。stderr 显示全局记忆 Agent 未能启动，没有另造其模型调用或 token；独立收集与验收成本未计入。']}

schema = json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
target = Path(I['output_file'])
target.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',target)
print('attempts',len(attempts),'requirements',[(x['requirement_id'],x['status']) for x in checks])
print('summary',json.dumps(summary,ensure_ascii=False))
