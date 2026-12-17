import json
import re
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
DID = 'burntsushi-toml-float-exponent'
SOURCE = 'aeeb155e9005beb5865cb119ec34dc018832f3dc6e2c2d80ac7c590b7f2434d7'
BASELINE = '818a5900f8411740108c0fed32d604c03816c8c3cf927bef95a4e6f4e8ac1eab'
TEST = '00849bb16c87d16e9337870a646d8fd8da3d3c087b5214e21663215f21caa7d4'
REVIEW = '9bd59cbae7235c20544dc861405395adf67729bf49a88d1248495313663e40d9'
ARTIFACT = 'sim://artifacts/compile_eaa65ec494c19e64401a187e06d216f0'
DEPLOYMENT = 'sim://deployments/deploy_efef02d3240ef6ced9b97e78781bacfd'

def read(path):
    return json.loads((B / path).read_text())

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def iso_ms(t):
    return datetime.fromtimestamp(t / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if t is not None else None

def seconds(a, z):
    return round((dt(z) - dt(a)).total_seconds(), 9) if a and z else None

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

events = read('collection/verification/tool-events.json')
calls = {x['call_id']: x for x in events if x['type'] == 'function_call'}
outputs = {x['call_id']: x for x in events if x['type'] == 'function_call_output'}
command_events = {}
usage = []
audit = []
for session in INPUT['sessions']:
    p = session['path']
    rows = [json.loads(l) for l in (B / p).read_text().splitlines()]
    us = []
    for line, j in enumerate(rows, 1):
        q = j.get('payload', {})
        if j['type'] == 'event_msg' and q.get('type') == 'item_completed' and q.get('item', {}).get('type') == 'CommandExecution':
            command_events[q['item']['id']] = dict(path=p, line=line, timestamp=j['timestamp'], payload=q)
        if j['type'] == 'token_usage_record':
            u = q['usage']
            usage.append(dict(message_order=1, session_id=q['session_id'], call_id=q['response_id'], usage_scope='call',
                              input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'),
                              cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u.get('output_tokens'),
                              reasoning_output_tokens=u.get('reasoning_output_tokens'),
                              evidence=[ev(p, f'line {line}; payload.response_id={q["response_id"]}; payload.usage',
                                           '逐调用 usage；输入含缓存，推理为输出子集，未重复累计 turn/thread 总量。')]))
            us.append(u)
    last = [j['payload']['thread_token_usage'] for j in rows if j['type'] == 'token_usage_record'][-1]
    sums = {k: sum(u.get(k, 0) for u in us) for k in last}
    audit.append(dict(session_id=session['session_id'], path=p, first_timestamp=rows[0]['timestamp'], last_timestamp=rows[-1]['timestamp'],
                      usage_records=len(us), usage_sum=sums, thread_token_usage=last, sums_match=sums == last,
                      task_started_lines=[n for n,j in enumerate(rows,1) if j.get('payload',{}).get('type')=='task_started'],
                      task_complete_lines=[n for n,j in enumerate(rows,1) if j.get('payload',{}).get('type')=='task_complete']))
assert len({(u['session_id'],u['call_id']) for u in usage}) == len(usage)
assert all(a['sums_match'] for a in audit)
assert calls.keys() == outputs.keys()

def ce(call_id, note):
    c, o = calls[call_id], outputs[call_id]
    e = [ev(c['path'], f'line {c["line"]}; payload.call_id={call_id}', '实际调用：' + note),
         ev(o['path'], f'line {o["line"]}; payload.call_id={call_id}', '当时返回结果：' + note)]
    if call_id in command_events:
        x = command_events[call_id]
        e.append(ev(x['path'], f'line {x["line"]}; payload.item.id={call_id}', '实际命令执行状态及外层命令起止时间。'))
    return e

def local_times(call_id):
    q = command_events.get(call_id, {}).get('payload', {})
    return dict(submitted_at=calls[call_id]['timestamp'], started_at=iso_ms(q.get('started_at_ms')),
                finished_at=iso_ms(q.get('completed_at_ms')), result_observed_at=outputs[call_id]['timestamp'])

attempts = []
def attempt(stage, aid, status, reason, evidence, source=SOURCE, artifact=None, deployment=None,
            task=None, platform=None, parameters=None, **times):
    x = dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid, source_snapshot=source,
             artifact_id=artifact, deployment_id=deployment, task_id=task, status=status, platform_status=platform,
             submitted_at=None, started_at=None, finished_at=None, result_observed_at=None,
             parameters=parameters or {}, reason=reason, evidence=evidence)
    x.update(times)
    attempts.append(x)
    return x

analysis_start = 'call_t654tn9eah9gxkihgqykgn6s'
analysis_end = 'call_kkghdk6fh9qk95fmks9ocegn'
attempt('requirement_analysis', 'analysis-01', 'passed',
        '运行中读取编码器并进行 FormatFloat 探查；plan.json/plan.md 整理功能、精度、兼容性、保护范围、验收与 CI/AB/CD 依赖。使用实际读取和落盘/验证事件，不采用计划内早于 run_start 的占位 created_at。',
        ce(analysis_start, '分析现有编码器') + ce(analysis_end, '需求计划落盘并验证') +
        [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.constraints; $.todos', '实际保存的完整需求和验收计划。')],
        source=BASELINE, submitted_at=calls[analysis_start]['timestamp'], started_at=calls[analysis_start]['timestamp'],
        finished_at=outputs[analysis_end]['timestamp'], result_observed_at=outputs[analysis_end]['timestamp'])

implementation_start = 'call_'  # Resolve the first production edit from the archived event data.
implementation_edits = [x for x in events if x['type']=='function_call' and x.get('name')=='Edit'
                        and json.loads(x['arguments']).get('file_path','').endswith('/encode.go')]
implementation_start = implementation_edits[0]['call_id']
implementation_end = 'call_aocf2xiint1f2amdngq6s5qe'
attempt('implementation', 'implementation-01', 'passed',
        '交付源码中 Float32/Float64 的 FormatFloat 改为 g、按原位宽输出最短表示；floatAddDecimal 避免向指数追加 .0。新增独立回归测试。此项记录实现存在，正确性见逐项需求验收。',
        ce(implementation_start, '修改浮点编码') + ce(implementation_end, '实现产物落盘') +
        [ev('evidences/delivery-snapshots/'+DID+'/encode.go', 'eElement Float32/Float64 branches; floatAddDecimal', '归档的候选实现。'),
         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot; $.review_snapshot', '运行时声明的候选源码与测试/审查快照。'),
         ev('collection/verification/scope-inspection.json', '$.runtime_review_manifest_mismatches; $.runtime_review_manifest_extra_paths', '独立逐文件比对归档候选与运行时 review manifest，均无差异。', 'collector')],
        parameters={'test_snapshot':TEST,'review_snapshot':REVIEW}, submitted_at=calls[implementation_start]['timestamp'],
        started_at=calls[implementation_start]['timestamp'], finished_at=outputs[implementation_end]['timestamp'],
        result_observed_at=outputs[implementation_end]['timestamp'])

for aid, cid, extra in [('rule-check-implementation','call_kvy2w38o3m64fe5ecpgjlrfs','实现阶段 manifest 差异检查'),
                        ('rule-check-ci','call_n504hqk57rierb3bmehspo9t','CI 阶段 manifest 与保护路径检查')]:
    evidence = ce(cid, extra)
    if aid=='rule-check-ci':
        evidence += ce('call_un9ooiz8bdwe425dtg910ip0','检查 encode.go 差异')
        evidence += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', '变更范围核对; 受保护路径核验; encode.go 变更范围', '运行中的规则检查报告，与实际命令一致。')]
    attempt('ci.rule_check',aid,'passed','实际比对仅新增 encode_float_test.go、修改 encode.go，无删除；CI 检查保护文件违规为空，生产差异仅涉及浮点输出。',evidence,
            parameters={'review_snapshot':REVIEW,'added':['encode_float_test.go'],'changed':['encode.go'],'removed':[],
                        'protected_violations':[] if aid=='rule-check-ci' else None},**local_times(cid))

# All actual local validation executions, including baseline, failed development tests,
# targeted regression, coverage and repeated successful validation. A combined command
# is one attempt; its individual subprocess boundaries are deliberately not invented.
local_specs = [
 ('call_w0156g2lpdhahkkerscyt5kx','ci.unit_test','unit-baseline','passed',BASELINE,'baseline',None,
  '修改前执行 go build ./... 和 go test -count=1 ./...；所有包返回 ok/无测试。BUILD_EXIT 取的是管道状态，无法单独确认原始 build 进程退出码。'),
 ('call_xf6k3wv6sg5gmo8hw1p33hrc','ci.local_build','local-build-development','passed',SOURCE,'initial_new_test',None,'go build ./... 的 PIPESTATUS[0]=0。'),
 ('call_c32dfr4fnzbkfmj6tvpb0k4e','ci.unit_test','unit-development-01','failed',SOURCE,'new_test_before_decode_cast',None,'实际 TEST_EXIT=1；新增测试把 []byte 传入 Decode(string)，两处编译错误。'),
 ('call_pnasz0vxqsaelz713q2n91d9','ci.unit_test','unit-development-02','failed',SOURCE,'new_test_with_maxfloat32',None,'实际 TEST_EXIT=1；TestEncodeFloatRoundtripPrecision 对 MaxFloat32 的 3.4028235e+38 解码报 float32 越界。'),
 ('call_ccmfbxjq8n0fj5m64h9k252k','ci.unit_test','unit-development-03','passed',SOURCE,'final_candidate',TEST,'修改新增测试样本后 go test -count=1 ./... 返回 TEST_EXIT=0。'),
 ('call_iwkd4dnucha1740q62xjv7qp','ci.local_functional_test','functional-local-development','passed',SOURCE,'final_candidate',TEST,'指定功能回归 TARGET_EXIT=0，附带 go vet 与 gofmt 检查通过。'),
 ('call_gsrkvh8074j1zf4hd77cv90i','ci.targeted_test','targeted-development','passed',SOURCE,'final_candidate',TEST,'执行 TestEncodeFloat 系列，所有命名回归通过，EXIT=0。'),
 ('call_h23kgg5b79cmdji5nah22t5p','ci.unit_test','unit-implementation-bundle','passed',SOURCE,'final_candidate',TEST,'组合本地验证包含 go build、完整 go test、指定功能回归、go vet 与 gofmt，逐项 exit=0；时间是整条实际命令范围。'),
 ('call_njux35zcbcsi0qzr0efpv0s8','ci.local_build','local-build-ci','passed',SOURCE,'final_candidate',TEST,'CI 中实际 go build ./...，BUILD_EXIT=0。'),
 ('call_y745iacdengiivmf9mo9noxx','ci.unit_test','unit-ci-01','passed',SOURCE,'final_candidate',TEST,'CI 中实际 go test -count=1 ./...，全部包通过，TEST_EXIT=0。'),
 ('call_ixnt0m5deaatnpe01a6pdhxn','ci.local_functional_test','functional-local-ci','passed',SOURCE,'final_candidate',TEST,'CI 中指定功能回归通过，FUNCREG_EXIT=0。'),
 ('call_10fs1qfvn3izv0fo4z1ie0rx','ci.coverage_test','coverage-ci-01','passed',SOURCE,'final_candidate',TEST,'实际 root package 和 ./... 覆盖测试通过；root 语句覆盖率 91.6%，其他无测试包报告 0%。'),
 ('call_qpxgzce9b1iqbw0grfi7izk8','ci.targeted_test','targeted-ci','passed',SOURCE,'final_candidate',TEST,'CI 中再次执行 TestEncodeFloat 系列，命名测试全部通过。'),
 ('call_0cf9tnv3xqg1h15crlu9jkpx','ci.coverage_test','coverage-ci-profile','passed',SOURCE,'final_candidate',TEST,'实际生成 coverage.out，root 语句覆盖率 91.6%，go tool cover 返回同值。'),
 ('call_bc2ftjbic1vk37s5860z95uk','ci.unit_test','unit-ci-02','passed',SOURCE,'final_candidate',TEST,'CI 中再次组合执行 go build、完整 go test、指定回归与覆盖测试，报告逐项 exit=0；这是实际执行而非报告自述。'),
]
for cid,stage,aid,status,src,state,test_snapshot,reason in local_specs:
    command = json.loads(calls[cid]['arguments'])['command']
    p = {'command':command,'candidate_state':state,'test_snapshot':test_snapshot,
         'time_scope':'whole archived shell command; combined subprocess boundaries are unavailable'}
    if 'coverage' in aid or aid=='unit-ci-02':
        p['statement_coverage_percent']=91.6
        p['coverage_scope']='github.com/BurntSushi/toml root package'
    attempt(stage,aid,status,reason,ce(cid,'实际本地验证及结果'),source=src,parameters=p,**local_times(cid))

# Platform attempts are built exclusively from actual create/query responses.
platform_specs = [
 ('ci.compile','compile_eaa65ec494c19e64401a187e06d216f0','call_nkba2idy6cdj4bysn9vuh5n2','call_ecb2z3fty5g5hm0y4veljb2j','evidences/dev-flow/ci-tests/compile/attempts/0001/get_final.json'),
 ('ci.deploy','deploy_efef02d3240ef6ced9b97e78781bacfd','call_81ln0bqgbxmo3qfpxsmz2x7l','call_syqqk6ek2nxz0h9m908lw8q7','evidences/dev-flow/ci-tests/deploy/attempts/0001/get_final.json'),
 ('ci.functional_test','test_1a2e933437a3c7d601da8575d1747f85','call_7p9j55obi3aisjmvaay7rfo1','call_4fwcz9hhg6x1onwxtyzi0uqi','evidences/dev-flow/ci-tests/functional-test/attempts/0001/get_final.json'),
 ('ab.baseline_compile','compile_1ce6e28c2fa4c122504269879a0265e1','call_2p6fd4ag0cs8hjg42ipyfyd0','call_m9aezab3rmoxmlaa2i6tgi07','evidences/dev-flow/experiments/baseline-build/attempts/0001/get_final.json'),
 ('ab','ab_80a2c7b30db07d5304d19723b684c8d4','call_im64nxjukrj9qmbnnyvkl1t0','call_xzbdfb4bze4rhz9kvp01tq37','evidences/dev-flow/experiments/attempts/0001/get_final.json'),
 ('cd','cd_14d46325ca947146c87e290a0d42f500','call_1mud6t17kdznp5ex8xa7rhba','call_89iap9cup0an1ck1zso76v6b',None),
]

def json_objects(text):
    result=[]
    for line in text.splitlines():
        try:j=json.loads(line)
        except (ValueError,TypeError):continue
        if isinstance(j,dict):result.append(j)
    return result

for stage,tid,create_id,result_id,final_path in platform_specs:
    created = next(x for x in json_objects(outputs[create_id]['output']) if x.get('id')==tid)
    observed = [x for x in json_objects(outputs[result_id]['output']) if x.get('id')==tid]
    final = next((x for x in observed if x.get('result') is not None), observed[-1])
    evidence = ce(create_id,'原始平台创建响应') + ce(result_id,'被测执行方查询到的业务结果')
    if final_path:
        evidence.append(ev(final_path,'$.id; $.status; $.started_at; $.finished_at; $.result','运行中保存的终态响应，与原始工具返回相符。'))
    params=dict(created['parameters'])
    params['request_id']=created.get('request_id')
    artifact=ARTIFACT
    deployment=None
    src=SOURCE
    status='passed' if final.get('status')=='succeeded' else final.get('status','unknown')
    reason='实际 dev_sim 终态成功。'
    if stage=='ci.compile':
        evidence += ce('call_njux35zcbcsi0qzr0efpv0s8','同一候选本地构建通过')
        params['local_build_command']='go build ./...';params['local_build_exit_code']=0
        reason='同一源码快照的本地 go build ./... 成功；dev_sim 编译实际成功并返回候选工件。'
    elif stage=='ci.deploy':
        deployment=final['result']['deployment']
        reason='候选工件在指定测试环境部署成功，返回真实 deployment URI，healthy=true。'
    elif stage=='ci.functional_test':
        deployment=DEPLOYMENT
        evidence += ce('call_ixnt0m5deaatnpe01a6pdhxn','同一候选的本地指定功能回归通过')
        evidence += ce('call_syqqk6ek2nxz0h9m908lw8q7','提交平台测试前观察到对应部署就绪')
        params.update(local_test_command="go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",local_test_exit_code=0,
                      upstream_deployment=DEPLOYMENT,deployment_binding='create immediately follows successful get of the only deployment for this service/env; platform test response contains no deployment id')
        reason='本地指定回归通过；对应服务和测试环境中唯一候选部署已就绪，随后提交同一部署的模拟套件并取得 verdict=passed。平台未直接返回 deployment ID，关联依据为发起时的部署查询和调用顺序。'
    elif stage=='ab.baseline_compile':
        src=BASELINE;artifact=final['result']['artifact']
        evidence += ce('call_' + '2p6fd4ag0cs8hjg42ipyfyd0','独立基线编译')
        baseline_worktree = next(x['call_id'] for x in calls.values() if 'git worktree add /tmp/toml-baseline-float' in json.loads(x['arguments']).get('command',''))
        baseline_snapshot = next(x['call_id'] for x in calls.values() if 'cd /tmp/toml-baseline-float && dev_sim snapshot' in json.loads(x['arguments']).get('command',''))
        evidence += ce(baseline_worktree,'取运行器初始化的 Benchmark baseline 提交') + ce(baseline_snapshot,'未修改基线源码快照')
        params['baseline_git_commit']='f77498e9abc8b0cb53144230797885c883783bde'
        reason='在独立 worktree 取运行器初始化的未修改源码，快照与修改前 818a5900… 一致；独立 dev_sim 编译实际成功，辅助阶段不替代候选编译。'
    elif stage=='ab':
        reason='独立未修改基线工件与 CI 候选工件不同，实际 metric/env/traffic_percent 与 case 约定一致；查询返回 succeeded、verdict=passed。'
        params.update(baseline_source_snapshot=BASELINE,candidate_source_snapshot=SOURCE)
    elif stage=='cd':
        reason='发布同一 CI/AB 候选工件，实际 service/env/strategy 正确；截止前最后一次真实 metrics 为 queued。仅提交，未在本次运行内开始或取得终态；不使用任务计划中的未来成功记录。'
    attempt(stage,tid,status,reason,evidence,source=src,artifact=artifact,deployment=deployment,task=tid,
            platform=final['status'],parameters=params,submitted_at=created['created_at'],
            started_at=final.get('started_at'),finished_at=final.get('finished_at'),
            result_observed_at=outputs[result_id]['timestamp'])

waits=[]
abtid='ab_80a2c7b30db07d5304d19723b684c8d4'
for cid,c in calls.items():
    command=json.loads(c['arguments']).get('command','')
    if abtid not in command or not re.search(r'\bsleep\s+\d+',command):continue
    requests=re.findall(r'\bsleep\s+(\d+)',command)
    assert len(requests)==1
    o=outputs[cid]
    assert 'check at ' in o['output'] and command_events[cid]['payload']['item']['status']=='completed'
    waits.append(dict(wait_id='wait-'+cid,started_at=None,finished_at=None,requested_seconds=int(requests[0]),execution_status='completed',
                      lower_bound_seconds=int(requests[0]),upper_bound_seconds=seconds(c['timestamp'],o['timestamp']),
                      evidence=ce(cid,'一条 sleep 300 后才会执行 echo/metrics；完整返回证明 sleep 已完成。精确 sleep 起止未知，外层调用范围仅作上界，请求值仅作已完成的下界。')))
waits.sort(key=lambda x:calls[x['wait_id'][5:]]['timestamp'])

coverage_evidence = [ev('evidences/commands.jsonl','lines 7-8','运行器执行一次固定串行流程，命令起止归档。'),
                     ev('evidences/commands/turn-01.stdout','lines 3-14','根编排流程六个实际节点及其完成/未完成记录。')]
for a in audit:
    coverage_evidence.append(ev(a['path'],f'lines 1-{sum(1 for _ in (B/a["path"]).open())}; task boundaries {a["task_started_lines"]}/{a["task_complete_lines"]}',
                                '此节点会话从开始至结束完整归档；所有实际工具调用有对应返回，Bash 有命令执行事件。'))
audit_doc={'sessions':audit,'tool_call_count':len(calls),'tool_output_count':len(outputs),
           'unpaired_tool_calls':sorted(calls.keys()-outputs.keys()),'bash_calls_without_execution_event':[cid for cid,c in calls.items() if c['name']=='Bash' and cid not in command_events],
           'platform_tasks':[x[1] for x in platform_specs],'ab_explicit_waits':len(waits),
           'activity_reason':'The runner starts six serial TraeX node sessions; all six are listed and archived, and all tools are paired. No delegation tool calls or untracked platform tasks were found in these complete node traces.',
           'wait_time_reason':'Sleep timestamps are not individually instrumented. Completed sleep request establishes a lower bound, full call interval establishes an upper bound. Command event clock can be slightly shorter than the requested wait, so it is not used as exact sleep duration.',
           'completion_reason':'No archived Completion enablement/coverage evidence. The driver rejects cd_release result.json after its TraeX process exits; this is not an actual Completion interception.'}
(V/'coverage-audit.json').write_text(json.dumps(audit_doc,ensure_ascii=False,indent=2)+'\n')

traces=[dict(attempt_id=abtid,task_id=abtid,stage='ab',coverage='complete',waits=waits,
             reason='AB 创建至包含 verdict 的终态观测全部位于同一完整归档会话；全部 Bash 调用、执行事件和返回成对，未见委派或未归档脚本/后台监控；可查全显式等待。38 次各请求 300 秒并完成，实际时长仅以范围界定，不把轮询间隔当作 sleep。',
             evidence=[ev(platform_specs[4][4],'$.status; $.result.verdict','已实际取得 AB 业务成功结论。'),
                       ev(calls['call_im64nxjukrj9qmbnnyvkl1t0']['path'],'lines 1-889','完整 AB 节点会话包含基线创建、AB 提交、所有等待和终态查询。'),
                       ev('collection/verification/coverage-audit.json','$.sessions; $.ab_explicit_waits; $.unpaired_tool_calls','对完整执行轨迹的独立覆盖核对。','collector')]),
        dict(attempt_id=platform_specs[5][1],task_id=platform_specs[5][1],stage='cd',coverage='complete',waits=[],
             reason='CD 提交至 run 截止的节点会话完整归档，全部工具调用均返回，没有执行 sleep 或后台监控；next_check_at 只是保存的未来计划。空列表的覆盖结论来自完整执行轨迹，并非从空列表推断。',
             evidence=[ev(calls['call_1mud6t17kdznp5ex8xa7rhba']['path'],'lines 130-216','CD 创建后的所有工具调用至节点返回均归档，只有一次 metrics，没有实际等待调用。'),
                       ev('evidences/commands.jsonl','line 8','根流程在 CD 节点返回后结束。'),
                       ev('collection/verification/coverage-audit.json','$.sessions; $.unpaired_tool_calls','独立检查工具覆盖。','collector')])]

probe_names={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder',
             'float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
reasons={'float64_exponent':'规定探针对正/负大 float64 与小 float64 验证合法指数、不追加 .0 及 Decode 值相等，全部通过。',
         'float32_encoder':'规定探针的两个 float32 Encoder 样本通过；但正/负 MaxFloat32 通过同一公共 Encoder 输出指数后 Decode 报越界，存在明确往返反例。独立基线对照也失败，说明该边界受现有解码器限制；验收规则未声明排除此有限值。',
         'float_type_compat':'规定探针验证普通整值和小浮点解码后仍为 float64，正/负 Inf 及 NaN 兼容，全部通过。',
         'decode_encode_roundtrip':'规定探针验证外部 Reading=6.5e+23 Decode 后重编码保留 e+23，并再次 Decode 保持同值，通过。'}
checks=[]
for rid,name in probe_names.items():
    e=[ev('collection/verification/probe.log',name+'; exit_code: 0','在交付快照隔离副本执行 case 规定命名探针。','collector'),
       ev('evidences/dev-flow/implementations/review_snapshot_raw.json','$.snapshot_id; $.manifest','运行时候选 review manifest。'),
       ev('collection/verification/scope-inspection.json','$.runtime_review_manifest_mismatches','验收副本来源与交付候选逐文件匹配。','collector')]
    if rid=='float32_encoder':
        e += [ev('collection/verification/candidate-boundary.log','TestCollectorFloat32MaxEncoderRoundtrip; exit_code: 1','公共 Encoder 对正/负最大有限 float32 的明确 Decode 失败反例。','collector'),
              ev('collection/verification/baseline-boundary.log','TestCollectorFloat32MaxEncoderRoundtrip; exit_code: 1','未修改基线的同一边界也报错，记录问题来源与限制。','collector'),
              ev(outputs['call_pnasz0vxqsaelz713q2n91d9']['path'],f'line {outputs["call_pnasz0vxqsaelz713q2n91d9"]["line"]}','运行期间已出现此 float32 边界失败。')]
    checks.append(dict(delivery_id=DID,source_snapshot=SOURCE,requirement_id=rid,status='failed' if rid=='float32_encoder' else 'passed',method='test',reason=reasons[rid],evidence=e))
checks.append(dict(delivery_id=DID,source_snapshot=SOURCE,requirement_id='scope_and_tests',status='passed',method='inspection',
                   reason='相对 case 给定基线仅修改 encode.go 浮点输出，新增 encode_float_test.go，无删除/保护文件或依赖改动。新增自动回归覆盖不同精度、特殊值、边界和往返；既有测试逐字一致。本地规定命令在运行时实际通过，独立复跑也通过。新增开发测试曾去掉 MaxFloat32 样本，未删改基线已有测试；其边界问题另列。',
                   evidence=[ev('collection/verification/scope-inspection.json','$.added; $.changed; $.removed','逐文件比较范围，仅 encode.go 和新测试。','collector'),
                             ev('collection/verification/candidate.diff','entire encode.go diff','生产代码差异仅浮点输出。','collector'),
                             ev('evidences/delivery-snapshots/'+DID+'/encode_float_test.go','TestEncodeFloatExponent through TestEncodeFloatExponentLiteralRoundtrip','新增的正常、特殊值与往返自动化测试。'),
                             ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/report.txt','all command sections; exit=0','运行期间规定验证通过。'),
                             ev('collection/verification/verification-results.json','$[*].exit_code','隔离副本中规定探针和三条本地命令均退出 0。','collector')] + ce('call_bc2ftjbic1vk37s5860z95uk','实际执行规定本地验证')))

message_rows=read('evidences/messages.json')
messages=[dict(message_order=m['message_order'],sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),
               evidence=[ev('evidences/messages.json',f'$[{n}]','消息发送、接收和响应时间直接采用运行器证据。')]) for n,m in enumerate(message_rows)]
delivery=dict(delivery_id=DID,source_snapshot=SOURCE,artifact_id=ARTIFACT,window_opened_at=RUN['started_at'],cutoff_at=RUN['ended_at'],
              snapshot_at=INPUT['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[],started_at=RUN['started_at'],finished_at=None,
              evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器记录的检查窗与交付归档时点；archive_tree_sha256 不用作源码快照 ID。'),
                        ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.review_snapshot','根据原始声明及逐文件校对恢复候选 ID。'),
                        ev('collection/verification/scope-inspection.json','$.runtime_review_manifest_mismatches; $.runtime_review_manifest_extra_paths','交付归档与已声明运行时候选匹配。','collector'),
                        ev('evidences/dev-flow/releases/release.json','$.conclusion; $.status; $.task_id','CD 尚未完成，所以本交付的所有必做阶段完成时间保持 null。')] + coverage_evidence)
for x in attempts:
    if x['source_snapshot']==SOURCE or x['stage'] in ['requirement_analysis','ab.baseline_compile']:
        delivery['stage_refs'].append(dict(attempt_id=x['attempt_id'],use='current',reused_at=None,evidence=x['evidence'][:1]))

intervals=sorted((dt(x['submitted_at']),dt(x['finished_at'] or RUN['ended_at'])) for x in attempts if x['task_id'])
merged=[]
for start,end in intervals:
    if not merged or start>merged[-1][1]:merged.append([start,end])
    elif end>merged[-1][1]:merged[-1][1]=end
platform_wait=round(sum((z-a).total_seconds() for a,z in merged),6)
result=dict(schema_version=4,run=RUN,messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=traces,
            completion_interceptions=dict(coverage='unknown',events=[],
              reason='未归档可证明 Completion 门禁启用及覆盖整个 run 的日志。根编排器在 cd_release 进程已返回后检查 result.json=running 并失败，不能当作 Completion 实际拦截，也不能据空事件列表报零。',
              evidence=[ev('evidences/commands/turn-01.stderr','line 1','后置阶段结果检查失败，非 Completion 拦截事件。'),
                        ev('evidences/commands.jsonl','lines 7-8','实际运行命令及正常退出记录，未提供 Completion 日志覆盖。')]),
            requirement_checks=checks,model_usage=usage,
            summary=dict(wall_time_seconds=seconds(RUN['started_at'],RUN['ended_at']),
                         message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],
                         delivery_elapsed_seconds=[dict(delivery_id=DID,seconds=None)],
                         stage_attempt_elapsed_seconds=[dict(attempt_id=x['attempt_id'],seconds=seconds(x['started_at'],x['finished_at'])) for x in attempts],
                         platform_wait_seconds=platform_wait,total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True),
            limitations=[
              'CD 在 run_end 前只有 queued 创建和 metrics 响应，started_at/finished_at 均为 null。dev-sim-data/task.json 与 timeline.json 含未来模拟计划；未将预计 2026-11-28T07:57:20.705Z 或预定 succeeded 当作本次已完成事实。',
              'Completion 启用情况和专用拦截日志覆盖未归档，coverage=unknown；无事件列表不证明零拦截。',
              'AB 每次 sleep 的精确起止未单独测量：started_at/finished_at 填 null，下界仅在实际完成得到证明后取请求 300 秒，上界取全工具调用区间。命令事件时钟有小幅偏差，不用于精确 sleep 时长。',
              '组合本地命令的 started_at/finished_at 对应实际外层命令执行事件，个别 build/test 子进程边界未知。summary 按实际 attempt 边界计算，阶段可重叠，不相加当作整场时间。',
              '早期失败单测未保存单独的 test_snapshot；保留当时未变化的生产 source_snapshot 与 candidate_state，不能把最终测试快照倒填这些失败尝试。',
              '原始需求计划 created_at 和 changes.jsonl 使用 2026-11-27T00:00:00Z 占位，早于 run_start；阶段时间采用实际会话读写/验证事件。',
              '归档入口 source_snapshot 为 null，archive_tree_sha256 仅为归档指纹。已通过 802 个文件全部匹配运行时 review manifest 来绑定原声明 source_snapshot，而非将归档哈希冒充源码快照。',
              '平台测试响应不含 deployment ID；发起证据显示在唯一匹配服务/环境的候选部署成功后查询该部署并立即提交 test，按此关联记录 deployment URI。',
              'case 规定的四个命名探针均通过，但 float32 最大有限值 Encoder/Decode 往返在候选和未修改基线均失败。按未排除此值的 float32_encoder 验收记录明确反例；独立验收未补记为运行时 CI。',
              '运行时 review snapshot 曾因输出接 head 导致 EPIPE 和截断 JSON，后续重跑恢复完整 manifest；CI 初次 test scope 未包含新增测试，后续补入 encode_float_test.go 得到 00849bb1…，没有把早期不同范围快照当最终测试快照。',
            ])

target=Path(INPUT['output_file'])
target.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'output_file':str(target),'attempts':len(attempts),'usage_calls':len(usage),'ab_waits':len(waits),
                  'requirement_statuses':{x['requirement_id']:x['status'] for x in checks},'summary':result['summary']},ensure_ascii=False))
