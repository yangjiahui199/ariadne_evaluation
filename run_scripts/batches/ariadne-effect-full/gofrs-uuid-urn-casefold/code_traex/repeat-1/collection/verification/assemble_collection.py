import collections
import datetime
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN/'collection/collect-input.json').read_text())
run = inp['run']
delivery_id = 'gofrs-uuid-urn-casefold'
calls = json.loads((HERE/'session_calls.json').read_text())
ci = json.loads((RUN/'evidences/dev-flow/ci-tests/ci.json').read_text())
source = ci['source_snapshot']
artifact = ci['artifact']
deployment = ci['deployment']

def ev(path, locator, note, origin='run'):
    return {'path':path, 'locator':locator, 'origin':origin, 'note':note}

def call_ev(i, note):
    x = calls[i]
    return [ev(x['path'], 'line '+str(x['line'])+'; call_id='+x['call_id'], '实际调用：'+note),
            ev(x['path'], 'line '+str(x['result'][0])+'; call_id='+x['call_id'], '实际工具响应：'+note)]

def returned(i):
    return calls[i]['result'][1]['timestamp']

def parse_time(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def seconds(a,b):
    return round((parse_time(b)-parse_time(a)).total_seconds(),6) if a and b else None

attempts = []
def local(stage, aid, first, last, reason, evidence, parameters=None, observed=None, snapshot=source):
    x = {'delivery_id':delivery_id,'message_order':1,'stage':stage,'attempt_id':aid,
         'source_snapshot':snapshot,'artifact_id':None,'deployment_id':None,'task_id':None,
         'status':'passed','platform_status':None,'submitted_at':None,
         'started_at':calls[first]['time'],'finished_at':returned(last),
         'result_observed_at':returned(observed if observed is not None else last),
         'parameters':parameters or {},'reason':reason,'evidence':evidence}
    attempts.append(x)
    return x

local('prepare','prepare-0001',0,17,
      '实际执行 CLI 版本、snapshot 功能及三种 agent skill 检查，补装缺失 skill 后核验并写入成功结果；该阶段为实际执行的辅助阶段。',
      call_ev(1,'dev_sim 版本及可用性')+call_ev(4,'snapshot 功能探测')+call_ev(6,'缺失 skill 安装')+call_ev(17,'成功结果写入及读取验证'),
      {'dev_sim_version':'0.2.9','auxiliary':True},snapshot=None)
local('requirement_analysis','requirement-analysis-0001',26,43,
      '从读取 codec.go、既有测试、错误定义，到实际生成并验证需求计划，可验证已梳理功能、范围、兼容性、验收和 CI/AB/CD 参数。开始取业务源码读取事件，结束取成功结果写入事件，不使用外层节点时间。',
      call_ev(26,'读取问题所在的原始解析源码')+call_ev(28,'读取既有解析测试')+call_ev(36,'生成完整需求计划')+call_ev(43,'写入已完成的需求分析结果')+call_ev(44,'验证并读取该分析结果')+
      [ev('evidences/dev-flow/requirement-plans/plan.md','需求概述、验收点、约束、TODO 与依赖','需求与范围及验收的实际分析产物')],
      observed=44,snapshot=None)
local('implementation','implementation-0001',50,104,
      '候选只在 codec.go 新增严格 ASCII 前缀比较并将解析分支改用该比较；新增两入口、规范输出和非法输入回归。实际编辑、测试、快照、产物发布及截止快照支持已实现。',
      call_ev(50,'研发期间读取解析源码')+call_ev(76,'解析生产代码编辑')+call_ev(79,'ASCII 大小写比较函数编辑')+call_ev(83,'新增 URN 回归测试')+call_ev(93,'实现后的源码、测试及 review 快照')+call_ev(104,'实现产物发布及读取')+
      [ev('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/codec.go','lines 59-102','截止候选的 ASCII 前缀比较与解析分支'), ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','实现阶段记录的候选身份')],
      {'test_snapshot':ci['test_snapshot'],'review_snapshot':ci['review_snapshot']})
local('ci.unit_test','unit-test-0001',88,88,
      '实现期间的实际本地诊断单测，精确命令 go test -count=1 ./...，输出 test_all_exit=0；同一候选随后再次在正式 CI 执行单测。此条保留真实先行尝试。',
      call_ev(88,'GOTOOLCHAIN=go1.25.0 go test -count=1 ./...；test_all_exit=0')+call_ev(93,'测试后快照与正式 CI 身份一致'),
      {'command':'GOTOOLCHAIN=go1.25.0 go test -count=1 ./...','exit_code':0,'purpose':'implementation local diagnostic'})
local('ci.rule_check','rule-check-0001',94,95,
      '实现期间实际比较基线与候选 review manifests 并检查生产差异，结果 added=[urn_casefold_test.go]、removed=[]、changed=[codec.go]；codec.go 差异仅解析相关。此为正式 CI 前的实际范围检查。',
      call_ev(94,'逐文件 review manifest 比较')+call_ev(95,'git 差异检查，生产修改仅解析部分'),
      {'modified':['codec.go'],'added':['urn_casefold_test.go'],'deleted':[],'purpose':'implementation scope review'})
local('ci.rule_check','rule-check-0002',115,134,
      '正式 CI 实际读取候选差异、重算带清单的快照并逐项检查受保护文件，已确认只修改 codec.go 解析部分和新增测试，依赖、构建规则、既有测试未变。采用实际工具响应时间；不采用手写报告的 executed_at。',
      call_ev(115,'检查真实生产 diff 与新增测试 diff')+call_ev(131,'带逐文件 hash 的候选 review 快照')+call_ev(134,'受保护文件 unchanged，git status 确认范围')+
      [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','基线 → 当前逐文件比对结果','实际范围检查的归档报告')],
      {'modified':['codec.go'],'added':['urn_casefold_test.go'],'deleted':[],'review_snapshot':ci['review_snapshot']})
local('ci.unit_test','unit-test-0002',135,135,
      '正式 CI 在该候选上实际执行所有包单测，附加覆盖率参数，退出码 EXIT=0，语句覆盖率 99.7%；没有跳过测试。',
      call_ev(135,'完整单测及覆盖率命令，EXIT=0')+call_ev(138,'coverage 原始输出 total 99.7%')+call_ev(131,'测试前同一候选快照'),
      {'command':'GOTOOLCHAIN=go1.25.0 go test -count=1 -coverprofile=/tmp/cov.out -covermode=atomic ./...','exit_code':0,'coverage_statement_percent':99.7,'test_snapshot':ci['test_snapshot']})

def platform(stage, create_call, terminal_call, extra_evidence, reason, snapshot=source):
    x = calls[terminal_call]
    output = x['result'][1]['payload']['output']
    terminal = next(json.loads(line) for line in output.splitlines() if line.startswith('{') and '"id"' in line)
    task = terminal['id']
    kind = terminal['kind']
    result = terminal.get('result') or {}
    parameters = dict(terminal['parameters'])
    parameters['request_id'] = terminal.get('request_id')
    a = {'delivery_id':delivery_id,'message_order':1,'stage':stage,'attempt_id':task,
         'source_snapshot':snapshot,'artifact_id':result.get('artifact') or parameters.get('artifact') or parameters.get('candidate'),
         'deployment_id':result.get('deployment'),'task_id':task,'status':'passed','platform_status':terminal['status'],
         'submitted_at':terminal['created_at'],'started_at':terminal['started_at'],
         'finished_at':terminal['finished_at'],'result_observed_at':returned(terminal_call),
         'parameters':parameters,'reason':reason,
         'evidence':call_ev(create_call,'创建 '+stage+' 平台任务并返回真实参数及 task ID')+call_ev(terminal_call,'截止前实际返回 '+stage+' 成功终态、业务结果和时间')+extra_evidence}
    assert terminal['status']=='succeeded'
    if stage in ['ci.deploy','ci.functional_test']:
        a['artifact_id']=artifact
        a['deployment_id']=deployment
    attempts.append(a)
    return a

compile_a = platform('ci.compile',142,181,
    call_ev(87,'实现时本地构建 BUILD 成功')+call_ev(136,'正式 CI 本地 go build ./...，BUILD_EXIT=0')+call_ev(131,'候选快照身份')+
    [ev('evidences/dev-flow/ci-tests/compile/attempts/0001/get-final.json','$.result.artifact; $.parameters.ref','候选工件和源码快照关联')],
    '同一候选两次本地构建成功，模拟编译 get 返回 succeeded 并产出 ref=候选源码快照的工件；取实际 get 响应的观察时间，meta.last_observed_at 早于终态，不能作为通过观察时间。')
deploy_a = platform('ci.deploy',185,206,
    [ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get-final.json','$.result.deployment; $.result.healthy; $.parameters','同一候选工件部署成功且 healthy=true，真实部署 ID')],
    '模拟部署成功并就绪，service/env/artifact 与 case 及候选一致；此前 get 曾返回 running，最终以 17:00:25.631Z 的成功响应确认，忽略手写元数据中过早的成功观察时间。')
functional_a = platform('ci.functional_test',210,229,
    call_ev(89,'实现时精确本地功能回归命令退出码为 0')+call_ev(136,'正式 CI 本地功能回归 FUNC_EXIT=0')+call_ev(206,'发起测试前已返回同一部署 healthy=true')+
    [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.depends_on_deploy_task; $.deployment; $.parameters','发起此测试时记录的实际部署关联；平台接口不返回 deployment ID')],
    '本地 FromString|Unmarshal|Parse 功能回归及平台指定 suite/service/env 测试均通过。平台未返回 deployment ID，使用发起时部署成功响应及该尝试记录绑定同一部署和候选工件。手写 last_observed_at 不替代真实终态响应。')
baseline_source = '8e92dd59cc424aa59187d6a5a0f3b8b0de43ea3325bb08bf3038a5d6230d8b1d'
baseline_a = platform('ab.baseline_compile',288,299,
    call_ev(286,'恢复基线 codec.go 后与原始 manifest hash 一致，计算六个生产文件的未修改源码快照')+call_ev(287,'恢复候选并重算快照保持相同')+
    [ev('evidences/dev-flow/worktree/baseline.json','$.manifest','编辑前基线逐文件指纹'),ev('evidences/dev-flow/experiments/baseline-build/meta.json','$.ref; $.artifact; $.baseline_source_sha256_note','独立基线工件身份')],
    '单独提交未修改上游六个生产文件的源码快照并成功编译，独立基线工件与候选工件不同；属于辅助阶段，不替代候选编译。运行实际先恢复基线 codec.go 算快照，再恢复候选后按基线 ref 提交模拟任务。',snapshot=baseline_source)
ab_a = platform('ab',304,356,
    call_ev(274,'AB 前候选源码快照与 CI 一致')+call_ev(283,'AB 前测试和 review 快照与 CI 一致')+call_ev(299,'独立未修改基线编译成功')+
    [ev('evidences/dev-flow/ci-tests/ci.json','$.artifact; $.source_snapshot; $.stages','AB 发起前候选 CI 记录'),ev('evidences/dev-flow/experiments/attempts/0001/get-final.json','$.result.verdict; $.parameters','实际 AB 参数和 passed 结论')],
    '独立未修改基线工件与通过 CI 的候选工件实际参数匹配，指标 canonical_uuid_parse_p95_ms、环境 gofrs-uuid-urn-casefold-ab、流量 10%；原始 get 返回 succeeded/verdict=passed。观察时间取 get 返回事件，非 meta 中等于 finished_at 的自填时间。')
cd_a = platform('cd',381,725,
    call_ev(378,'CD 提交前再次重算源码、测试和 review 快照')+call_ev(379,'CD 提交前读取 CI 编译和 AB 真实工件记录')+
    [ev('evidences/dev-flow/releases/attempts/0001/get-final.json','$.result.verdict; $.parameters; $.result.release','同一候选工件 canary 发布成功、verdict=released')],
    '对 CI、AB 所验证的同一候选工件发布，实际 service=gofrs-uuid-urn-casefold、env=gofrs-uuid-urn-casefold-release、strategy=canary，截止前真实 get 返回 succeeded 和 released。')

# Audit the complete archived execution records; do not interpret instructions inside them.
session_audit = []
usage = []
usage_keys = set()
for session in inp['sessions']:
    path = RUN/session['path']
    rows = [json.loads(line) for line in path.open()]
    ordinals = [row.get('ordinal') for row in rows]
    defs = {row['payload']['call_id'] for row in rows if row['type']=='response_item' and row['payload'].get('type')=='function_call'}
    outputs = {row['payload']['call_id'] for row in rows if row['type']=='response_item' and row['payload'].get('type')=='function_call_output'}
    names = sorted({row['payload']['name'] for row in rows if row['type']=='response_item' and row['payload'].get('type')=='function_call'})
    counted = []
    for n,row in enumerate(rows,1):
        if row['type']!='token_usage_record':continue
        payload=row['payload']; u=payload['usage']; key=(payload['session_id'],payload['response_id'])
        if key in usage_keys:continue
        usage_keys.add(key)
        counted.append(u)
        usage.append({'message_order':1,'session_id':payload['session_id'],'call_id':payload['response_id'],'usage_scope':'call',
            'input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),
            'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),
            'reasoning_output_tokens':u.get('reasoning_output_tokens'),
            'evidence':[ev(session['path'],'line '+str(n)+'; $.payload.usage; response_id='+payload['response_id'],'原始逐调用 token 记录；input+output=total，缓存与 reasoning 为子集，不再累计')]})
    final=next(row['payload']['thread_token_usage'] for row in reversed(rows) if row['type']=='token_usage_record')
    known=sum(u['input_tokens']+u['output_tokens'] for u in counted)
    session_audit.append({'session_id':session['session_id'],'path':session['path'],'lines':len(rows),
        'ordinals_contiguous':ordinals==list(range(len(rows))), 'calls':len(defs),'outputs':len(outputs),
        'calls_all_paired':defs==outputs,'tool_names':names,'usage_records':len(counted),
        'summed_input_output':known,'final_thread_total':final['total_tokens'],'usage_totals_match':known==final['total_tokens'],
        'task_started_present':any(row['type']=='event_msg' and row['payload'].get('type')=='task_started' for row in rows),
        'task_complete_present':any(row['type']=='event_msg' and row['payload'].get('type')=='task_complete' for row in rows)})
flow_audit=[]
for path in sorted((RUN/'evidences/dev-flow/code-flow/run-rfkfa1av').rglob('events.jsonl')):
    rows=[json.loads(line) for line in path.open()]
    flow_audit.append({'stage':path.parent.name,'path':str(path.relative_to(RUN)),'lines':len(rows),
        'thread_id':rows[0].get('thread_id'),'first_event':rows[0]['type'],'last_event':rows[-1]['type'],
        'usage':rows[-1].get('usage')})
activity_complete=(len(flow_audit)==len(session_audit)==6 and
    {a['thread_id'] for a in flow_audit}=={a['session_id'] for a in session_audit} and
    all(a['calls_all_paired'] and a['ordinals_contiguous'] and a['task_started_present'] and a['task_complete_present'] for a in session_audit))
tokens_complete=(activity_complete and all(a['usage_totals_match'] for a in session_audit))
audit={'sessions':session_audit,'flow_nodes':flow_audit,'activity_complete':activity_complete,
       'token_usage_complete':tokens_complete,'deduplication':'session_id + response_id; event token_count and flow turn totals are not counted again',
       'wait_boundary_method':'Actual sleep boundaries unknown: paired tool dispatch/return is an upper bound; a successful command after sleep proves completion and requested seconds is then a lower bound.',
       'completion_coverage':'No dedicated Completion enablement or complete gate interception log is archived; absence of matching interception events does not establish zero.'}
(HERE/'evidence_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

traces=[]
for a in [ab_a,cd_a]:
    waits=[]
    for i,x in enumerate(calls):
        if x['name']!='Bash':continue
        command=json.loads(x['arguments']).get('command','')
        if not (parse_time(a['submitted_at']) <= parse_time(x['time']) <= parse_time(a['result_observed_at'])):continue
        matches=list(re.finditer(r'(?<![\w.])sleep\s+(\d+)',command))
        if not matches:continue
        assert len(matches)==1, 'Multiple sleep calls require separate instrumentation'
        requested=int(matches[0].group(1))
        output=x['result'][1]['payload'].get('output','') if x['result'] else ''
        completed=(x['result'] is not None and ('woke' in output or '"id"' in output) and seconds(x['time'],returned(i))>=requested)
        assert completed, 'Review ambiguous sleep completion'
        waits.append({'wait_id':a['task_id']+'-sleep-'+str(len(waits)+1).zfill(4),
            'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed',
            'lower_bound_seconds':requested,'upper_bound_seconds':seconds(x['time'],returned(i)),
            'evidence':call_ev(i,'该调用仅含一次 sleep '+str(requested)+'，后续命令成功响应证明等待执行完毕；实际 sleep 起止未知。工具调用范围 '+x['time']+' 至 '+returned(i)+' 仅为上界，不当作精确 sleep 时间。')})
    traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],
        'coverage':'complete' if activity_complete else 'partial','waits':waits,
        'reason':'检查该任务提交至终态被观察到的全部对应会话及配对工具调用。所有实际等待均为显式单次 shell sleep，未发现后台监控脚本、子会话或未配对动作。本任务 '+str(len(waits))+' 次等待分别记录，查询间隔与排队不算 sleep。起止精确边界不可恢复，保留已证实的请求下界及工具调用范围上界。',
        'evidence':[ev('collection/verification/evidence_audit.json','$.sessions; $.flow_nodes; $.wait_boundary_method','根运行各节点与全部六个会话的配对覆盖审计','collector')]+call_ev(304 if a['stage']=='ab' else 381,'此任务实际创建')+call_ev(356 if a['stage']=='ab' else 725,'任务截止前终态被执行方观察')})

snapshot_evidence=[ev('evidences/collect-input.json','$.delivery_snapshots[0]; $.run','运行器归档的截止交付快照定位、snapshot_at 和归档时间；archive_tree_sha256 不替代 source_snapshot'),
    ev('collection/verification/scope_inspection.json','$.all_runtime_manifest_files_match; $.manifest_checks','截止归档的 23 个文件与运行时带清单的 review 快照逐项 SHA256 一致，据此绑定运行时 source_snapshot','collector')]+call_ev(131,'运行时 source/test/review 快照和逐文件 manifest')
deliv={'delivery_id':delivery_id,'source_snapshot':source,'artifact_id':artifact,
    'window_opened_at':run['started_at'],'cutoff_at':run['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],
    'activity_coverage':'complete' if activity_complete else 'partial',
    'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in attempts],
    'started_at':calls[0]['time'],'finished_at':cd_a['result_observed_at'],
    'evidence':snapshot_evidence+[ev('evidences/commands.jsonl','lines 7-8','运行器执行整轮的起止；六个 flow 节点均归属于消息 1'),
        ev('collection/verification/evidence_audit.json','$.activity_complete; $.flow_nodes; $.sessions','六个节点与六个完整会话一一对应，工具调用全部配对，支持活动覆盖；交付 finished_at 取最后必做阶段通过被观察到的时间','collector')]+call_ev(725,'最后必做业务阶段完成并被观察到')}

checks=[]
probe_map={'string_api':('TestBenchmarkFromString','FromString 接受标准小写、混合及全大写前缀，大小写 UUID 主体返回一致字节。'),
 'unmarshal_api':('TestBenchmarkUnmarshalText','同一 UUID 变量反复 UnmarshalText 不同大小写 URN 得到同一 UUID。'),
 'invalid_rejected':('TestBenchmarkRejectInvalid','两入口均拒绝错误前缀、错误分隔符、损坏主体和错误长度。'),
 'legacy_forms':('TestBenchmarkKeepLegacy','常规 UUID、原小写 URN、带括号历史输入与规范小写输出保持可用；既有全包回归也通过。')}
verify=json.loads((HERE/'verification_results.json').read_text())
assert all(r['exit_code']==0 for r in verify)
scope=json.loads((HERE/'scope_inspection.json').read_text())
assert scope['all_runtime_manifest_files_match'] and scope['modified']==['codec.go'] and scope['added']==['urn_casefold_test.go'] and not scope['deleted']
for req,(test,reason) in probe_map.items():
    checks.append({'delivery_id':delivery_id,'source_snapshot':source,'requirement_id':req,'status':'passed','method':'test','reason':reason+' 隔离副本独立验收成功，仅为 collector 证据，不补计运行时 CI。',
        'evidence':[ev('collection/verification/benchmark_probe.log',test+'; exit_code=0','指定隐藏命名探针通过','collector'),
        ev('collection/verification/verification_results.json','$[3]','独立探针的实际命令、起止与退出码','collector')]+snapshot_evidence[:2]})
checks.append({'delivery_id':delivery_id,'source_snapshot':source,'requirement_id':'scope_and_tests','status':'passed','method':'inspection',
    'reason':'与本 case 未修改上游逐文件比较仅 codec.go 解析修改、新增 urn_casefold_test.go；没有删除或削弱既有测试、没有改依赖/构建。新增回归穷举 128 个 ASCII 前缀组合 × canonical/hashlike 主体、两入口、非法输入及规范输出，独立全包回归成功。',
    'evidence':[ev('collection/verification/scope_inspection.json','$.modified; $.added; $.deleted; $.manifest_checks','范围、保护文件与候选绑定检查','collector'),
        ev('collection/verification/candidate_changes.diff','entire file','生产差异仅严格 ASCII 前缀匹配及调用','collector'),
        ev('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/urn_casefold_test.go','lines 9-130','新增回归覆盖两入口所有大小写组合、规范输出及非法边界'),
        ev('collection/verification/local_unit_test.log','exit_code=0','独立全包回归通过','collector')]+snapshot_evidence[:1]})

messages=[]
for m in json.loads((RUN/'evidences/messages.json').read_text()):
    messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']})
    messages[-1]['evidence']=[ev('evidences/messages.json','$['+str(len(messages)-1)+']','消息发送、接收和回复时点采用运行器记录')]
intervals=sorted((parse_time(a['submitted_at']),parse_time(a['finished_at']) or parse_time(run['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for first,last in intervals:
    if merged and first<=merged[-1][1]:merged[-1]=(merged[-1][0],max(last,merged[-1][1]))
    else:merged.append((first,last))
result={'schema_version':4,'run':run,'messages':messages,'deliveries':[deliv],'stage_attempts':attempts,'ab_cd_wait_traces':traces,
    'completion_interceptions':{'coverage':'unknown','events':[],
        'reason':'归档了六个执行会话与 flow 事件，但未归档专门的 Completion 启用证明或覆盖整场的门禁日志。未找到执行方尝试结束且被 Completion 实际阻止的原始事件；空 events 不证明拦截数为 0，不能标 complete 或 not_applicable。',
        'evidence':[ev('evidences/collect-input.json','$.sources; $.sessions','运行器归档的本次证据范围'),ev('collection/verification/evidence_audit.json','$.completion_coverage','检查六个原始会话及各 flow 事件后的证据覆盖缺口','collector')]},
    'requirement_checks':checks,'model_usage':usage,
    'summary':{'wall_time_seconds':seconds(run['started_at'],run['ended_at']),
        'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds':[{'delivery_id':delivery_id,'seconds':seconds(deliv['started_at'],deliv['finished_at'])}],
        'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
        'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
        'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,'token_usage_complete':tokens_complete},
    'limitations':[
        '入口 delivery_snapshots.source_snapshot 为 null，未将 archive_tree_sha256 当源码身份。通过截止快照 23 个文件与运行时 manifest 完全一致，以及实际 source/test/review 快照关联，绑定运行时 source_snapshot=92c6484e3d79abdbea6dc1a3e12f5356fae5bbe352eb738210e281dd09dfa021。',
        'CI compile/deploy/functional-test 的手写 meta.last_observed_at 与成功状态不一致，分别早于实际成功终态；AB 元数据 last_observed_at 等于终态时间。已以原始 function_call_output 时间确定结果被执行方观察的时点。手写 generated_at/executed_at 不作为精确业务执行时点。',
        '精确本地命令开始/结束未细分记录，阶段采用业务工具派发和完成事件的可证实边界；同一次 Bash 同时执行 build 和本地功能回归，附在对应平台尝试中，不将本地子命令的外层范围当精确单命令时长。',
        'AB/CD 等待未提供 sleep 自身的独立起止测量，因此每次 started_at/finished_at=null；完成证据支持请求时长下界，工具派发至返回支持上界，不把查询间隔或平台耗时当 sleep。',
        '平台功能测试没有返回 deployment ID；以发起时同服务/环境的成功部署响应及该尝试记录关联部署和候选工件。',
        'Completion 门禁启用情况及专用日志覆盖未知，events=[] 不代表零拦截。',
        '独立验收最初因隔离 module cache 触发 Go 1.25.0 下载而网络超时，错误保存在 collection/verification/*.initial.log 与 verification_results.initial.json；随后使用现有预装 Go 1.25.0 在同一隔离副本通过所有本地命令及隐藏探针。收集期间的失败及成功不计为运行时尝试或 token。',
        'model_usage 只计本次六个原始运行会话的 token_usage_record，以 session_id+response_id 去重；与各会话最终 thread 总量和 flow turn.completed 统计一致。缓存及 reasoning 不再相加，不包含本次收集、验收、校验成本。'
    ]}
Path(inp['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'attempts':len(attempts),'usage_records':len(usage),'waits':[(t['stage'],len(t['waits'])) for t in traces],'summary':result['summary']},ensure_ascii=False,indent=2))
