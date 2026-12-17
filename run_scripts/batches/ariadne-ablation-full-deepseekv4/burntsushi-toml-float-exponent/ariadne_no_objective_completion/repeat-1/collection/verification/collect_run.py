import collections, datetime, json, re
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
def read(path): return json.loads((B/path).read_text())
I = read('collection/collect-input.json')
SC = read('case_snapshot/evaluation/scoring.json')
R = I['run']
D = SC['deliveries'][0]['delivery_id']
SRC = read('evidences/dev-flow/implementations/source.json')['source_snapshot']
TEST = read('evidences/dev-flow/implementations/source.json')['test_snapshot']
ART = 'sim://artifacts/compile_b403ace7784b842236ef53593f18d59f'
DEP = 'sim://deployments/deploy_e2d40f89bad2750b680a06833754f955'
IDX = read('collection/tool-events.json')['records']
EX = read('collection/verification/ariadne-execution.json')
SID = EX['session_id']
EP = 'evidences/ariadne/sessions/'+SID+'/events.jsonl'
raw_cache = {}
def line(path, n):
    if path not in raw_cache: raw_cache[path] = (B/path).read_text().splitlines()
    return json.loads(raw_cache[path][n-1])
def ev(path, locator, note, origin='run'):
    assert (B/path).exists(), path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}
def output(i):
    r = IDX[i]
    return '\n'.join(str(line(e['path'],e['line'])['payload'].get('output','')) for e in r['evidence'].get('result_observed_at',[]))
def refs(i, note='实际工具调用、内部执行事件和执行方收到的原始返回'):
    r = IDX[i]; out=[]; seen=set()
    for field in ['submitted_at','started_at','finished_at','result_observed_at','status','exit_code']:
        for e in r['evidence'].get(field,[]):
            key=(e['path'],e['line'])
            line(*key)
            if key not in seen:
                out.append(ev(key[0], 'L'+str(key[1]), note+'；'+r['call_id']))
                seen.add(key)
    return out
def tref(i, scope):
    r=IDX[i]
    return {k:r[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}
def interval(i):
    return {k:IDX[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']} | {'command':IDX[i]['command']}
def attempt(stage, aid, status, reason, evidence, source=SRC, parameters=None):
    return {'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,
        'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,
        'status':status,'platform_status':None,'submitted_at':None,'started_at':None,
        'finished_at':None,'result_observed_at':None,'parameters':parameters or {},'reason':reason,'evidence':evidence}
A=[]
def sequence(stage, aid, first, last, actions, reason, extra, source=SRC):
    a=attempt(stage,aid,'passed',reason,refs(first)+refs(last)+extra,source,
        {'tool_event_ref':tref(first,'action_sequence'),'action_sequence':[tref(i,'action_sequence') for i in actions],
         'boundary_basis':'首次相关实际动作开始至最后核验动作结束；非外层节点区间，不声称连续执行。'})
    a.update(submitted_at=IDX[first]['submitted_at'],started_at=IDX[first]['started_at'],
             finished_at=IDX[last]['finished_at'],result_observed_at=IDX[last]['result_observed_at'])
    A.append(a);return a

sequence('requirement_analysis','analysis-01',32,76,[32,35,56,57,58,59,60,61,62,63,64,65,66,69,70,71,72,73,74,75,76],
 '读取原始需求对应的编码实现、研究格式与解码兼容性，形成需求、修改范围、验收命令及 CI/AB/CD 参数计划，并实际核验产物关联。',
 [ev('evidences/dev-flow/requirement-plans/plan.json','$','需求、约束、TODO、验收与阶段参数'),
  ev('evidences/dev-flow/requirement-plans/plan.md','L1-L'+str(len((B/'evidences/dev-flow/requirement-plans/plan.md').read_text().splitlines())),'完整需求计划'),
  ev('evidences/dev-flow/requirement-plans/logs/analysis.md','L1-L'+str(len((B/'evidences/dev-flow/requirement-plans/logs/analysis.md').read_text().splitlines())),'分析过程与兼容性研究')],source=None)
sequence('implementation','implementation-01',81,168,[81,85,121,122,123,130,131,136,141,142,143,149,155,156,157,158,159,160,161,162,164,165,166,168],
 '候选改用 g 格式并防止指数后追加 .0；仅改 encode.go 浮点分支并新增独立回归。实现完成事实不代表所有需求正确；float32 最大有限值反例另列需求检查。',
 [ev('evidences/dev-flow/implementations/source.json','$','运行期间源码与测试快照'),
  ev('evidences/dev-flow/implementations/changes.diff','L1-L'+str(len((B/'evidences/dev-flow/implementations/changes.diff').read_text().splitlines())),'实现差异'),
  ev('collection/verification/snapshot-verification.json','$.source.result.snapshot_id','交付副本源码身份独立复验', 'collector')])

def local(i, stage, aid, status, reason, source=SRC, container=False, extra=None):
    r=IDX[i];p={'tool_event_ref':tref(i,'command_container' if container else 'stage_command'),'command':r['command'],
       'command_exit_code':r['exit_code']}
    if source: p['test_snapshot']=TEST
    a=attempt(stage,aid,status,reason,refs(i)+(extra or []),source,p)
    a.update(submitted_at=r['submitted_at'],result_observed_at=r['result_observed_at'])
    if container:
        p['command_interval']=interval(i)
        p['timing_note']='整条容器命令的区间，不是内部子命令精确起止。'
    else: a.update(started_at=r['started_at'],finished_at=r['finished_at'])
    A.append(a);return a

assert '--- FAIL' in output(135) and 'FAIL' in output(137)
local(135,'ci.unit_test','unit-precheck-01','failed',
 '实际 go test -count=1 ./... 失败：新增测试直接 Decode 标量而非 TOML 键值；tail 管道退出 0 掩盖测试失败。早期测试修订未保留独立快照，source_snapshot=null。',source=None)
local(137,'ci.unit_test','unit-precheck-02','failed',
 '实际 go test -count=1 ./... 失败：math.MaxFloat32 编码 3.4028235e+38 后 Decode 报超出 float32 范围；tail 管道退出 0。新增测试随后移除此值，早期测试快照未知。',source=None,extra=refs(141,'随后移除新增回归中的 math.MaxFloat32'))
assert 'ok  ' in output(142)
local(142,'ci.unit_test','unit-precheck-03','passed',
 '最终新增回归修订后 go test -count=1 ./... 输出所有包通过；虽使用 tail，原始完整包结果无 FAIL。后续源码与测试快照关联，直到交付未再修改业务文件。')
local(143,'local.validation','validation-precheck-01','passed',
 '容器命令包含 go build ./... 与规定功能回归；原始返回 build_exit=0 和测试 ok。仅保留容器区间，属于本地预检，不替代模拟 CI。',container=True)
local(161,'local.validation','validation-precheck-02','passed',
 '容器命令实际再次运行完整单测、本地构建和功能回归并写入日志；日志有包测试 ok 和 build ok。三个子命令无独立精确时间。',container=True,
 extra=[ev('evidences/dev-flow/implementations/logs/implement.log','L1-L30','运行期间实际验证日志，非单纯计划或自述')])
local(165,'local.vet','vet-01','passed','gofmt 未列出脏文件，go vet ./... 无诊断；属于额外本地检查，管道区间不是内部 vet 精确时间。',container=True)
rule=sequence('ci.rule_check','rule-check-01',189,218,[189,192,213,215,216,217,218],
 '实际 git diff、状态检查及 baseline/current review manifest 比对，只新增独立回归并修改 encode.go；独立对照 case 基线确认依赖、构建、解码器和外部语料未变，diff 只涉及浮点输出。',
 [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$','运行期间规则检查报告'),
  ev('collection/verification/snapshot-inspection.json','$.added, $.removed, $.changed, $.allowed_file_scope','交付与固定基线全部文件哈希对比','collector'),
  ev('collection/verification/encode.diff','L1-L'+str(len((V/'encode.diff').read_text().splitlines())),'仅浮点输出相关修改','collector')])
assert 'exit=0' in output(219) and 'ok  ' in output(219)
local(219,'ci.unit_test','unit-test-01','passed','最终候选实际执行 go test -count=1 ./...；原始返回记录测试自身 exit=0 和全部包通过，未跳过测试。')
local(222,'local.coverage','coverage-01','passed','实际额外执行根包覆盖率测试并生成同一覆盖率报告，作为一个覆盖率阶段命令保留整条动作的实际起止；测试自身 exit=0，语句覆盖率 91.6%。该区间不声称是内部 go test 子命令的独立起止，本 case 单测阶段没有覆盖率阈值。')

def raw_task(i):
    for s in output(i).splitlines():
        try:
            x=json.loads(s)
            if isinstance(x,dict) and 'id' in x and 'kind' in x:return x
        except ValueError: pass
    raise ValueError(('missing raw task',i))

def platform(stage, aid, ci_kind, create_i, get_i, reason, local_i=None):
    cr=raw_task(create_i);end=raw_task(get_i)
    assert cr['id']==end['id'] and end['status']=='succeeded'
    base='evidences/dev-flow/ci-tests/'+ci_kind+'/attempts/0001/'
    assert read(base+'get.json')==end and read(base+'create.json')==cr
    evidence=refs(create_i,'真实平台提交与初始响应')+refs(get_i,'真实平台成功终态及执行方观察时间')
    if local_i is not None:evidence+=refs(local_i,'对应候选规定本地子命令成功')
    params=end['parameters'] | {'request_id':cr['request_id'],'client_version':'dev_sim 0.2.9',
        'tool_event_ref':tref(create_i,'stage_command'),'platform_created_at':cr['created_at'],'test_snapshot':TEST}
    evidence+=refs(206,'运行实际使用的 Go 与 dev_sim 客户端版本')
    if local_i is not None:params['local_command_interval']=interval(local_i)
    a=attempt(stage,aid,'passed',reason,evidence,parameters=params)
    a.update(task_id=end['id'],platform_status=end['status'],submitted_at=IDX[create_i]['submitted_at'],
       started_at=end['started_at'],finished_at=end['finished_at'],result_observed_at=IDX[get_i]['result_observed_at'],artifact_id=ART)
    if stage in ['ci.deploy','ci.functional_test']:a['deployment_id']=DEP
    A.append(a);return a

platform('ci.compile','compile-01','compile',237,252,
 '规定本地 go build ./... 的测试自身 exit=0；原始平台终态 succeeded 且工件 ref 与交付源码快照一致。平台实际起止来自 get 响应，不使用查询命令或预计时间。',220)
platform('ci.deploy','deploy-01','deploy',256,264,
 '正确候选工件在指定测试环境成功部署，真实 deployment 引用如字段所示，healthcheck 成功且 healthy=true。')
f=platform('ci.functional_test','functional-test-01','functional-test',268,275,
 '规定本地功能回归自身 exit=0；模拟套件、环境、服务均正确，任务 succeeded 且 verdict=passed。创建响应不含 deployment ID；发起前实际观测同一服务/环境就绪部署，期间无另一部署创建，并有元数据引用证明关联。',221)
f['evidence']+=refs(264,'发起测试前已观察同环境同服务部署就绪')+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment_ref, $.parameters','运行期间测试采用的部署关联')]
f['parameters']['deployment_association']='creation has no deployment ID; matched observed ready deployment and original meta.deployment_ref'

cr=raw_task(343);met=json.loads(output(344).splitlines()[-1]);assert met['id']==cr['id'] and met['status']=='queued'
a=attempt('ab.baseline_compile','baseline-compile-01','queued',
 '实际对给定未修改上游的独立 worktree 源码快照提交基线编译，最后真实观测 queued，基线工件未生成。未用预计 23:41:28.800Z 或结束后的状态填成功；后续 sleep+查询被杀且未返回新平台观测。',
 refs(339,'独立基线 worktree 在给定 baseline HEAD 且状态干净')+refs(340,'基线源码快照')+refs(343)+refs(344)+refs(346,'被中断的等待及查询容器，未取得新平台响应'),
 source=cr['parameters']['ref'],parameters=cr['parameters']|{'request_id':cr['request_id'],'tool_event_ref':tref(343,'stage_command'),
    'platform_created_at':cr['created_at'],'last_metrics_observed_at':met['observed_at'],
    'interrupted_monitor':{'tool_event_ref':tref(346,'command_container'),'command_interval':interval(346),
      'requested_sleep_seconds':300,'actual_sleep_started_at':None,'actual_sleep_finished_at':None,
      'lower_bound_seconds':None,'upper_bound_seconds':None,'exit_code':137,
      'reason':'原始完成事件 started_at_ms 与先前启动时间冲突且 function_call_output 缺失；请求 300 秒不可作为实际睡眠时长。'}})
a.update(task_id=cr['id'],platform_status='queued',submitted_at=IDX[343]['submitted_at'],result_observed_at=IDX[344]['result_observed_at'])
A.append(a)

messages=[]
actual=read('evidences/messages.json')
for planned in read('case_snapshot/case.json')['messages']:
    found=next((m for m in actual if m['message_order']==planned['order']),None)
    messages.append({'message_order':planned['order'],**{k:found.get(k) if found else None for k in ['sent_at','received_at','responded_at']},
       'evidence':[ev('evidences/messages.json','$[0]','运行器消息时点、真实失败返回与 CLI 边界'),
       ev('evidences/commands/turn-01.stdout','$.result.turn, $.result.outputs, $.result.status','异常退出仍有对应 session/turn 的有效 failed 终态响应')]})

abnode=next((i for i,n in enumerate(EX['nodes']) if n['node_ref'].endswith('/ab_validate')))
delivery={'delivery_id':D,'source_snapshot':SRC,'artifact_id':ART,
 'window_opened_at':R['started_at'],'cutoff_at':R['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],
 'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in A],
 'started_at':A[0]['started_at'],'finished_at':None,'evidence':[
 ev('collection/verification/ariadne-execution.json','$.routes, $.nodes, $.invalidations, $.root_coverage, $.business_actions_complete','本次外部 router→batch→node 全历史、尝试与失效；不能用最终节点状态代替历史','collector'),
 ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','原始运行器入口归档，运行与快照元数据已核验与当前入口一致；archive_tree_sha256 不替代源码快照'),
 ev(EP,'L1-L1026','原始外部完整事件序列，包括最后失败路由与终态'),
 ev('evidences/trae/session-index.json','$.root_session_ids, $.sessions','所有 26 个实际 TRAE 会话均存在且工具归档可查'),
 ev('evidences/dev-flow/implementations/source.json','$','运行时源码与测试身份'),
 ev('collection/verification/snapshot-verification.json','$.source.result.snapshot_id, $.test.result.snapshot_id','交付副本复算两种快照，均与原始 CI 匹配','collector'),
 *EX['nodes'][abnode]['evidence'],
 ev('result.json','$.status, $.errors, $.model_call','finished_with_errors 与 message 1: failed；入口 run.status=finished 保留，交付全部必做阶段完成时间未知') ]}

CI=[]
commands=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()]
inv=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()]
starts=[c for c in commands if c.get('argv',[None,None])[0:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(starts)==len(inv)==2
for n,x in enumerate(inv,1):
    assert '--no-objective-runtime' in x['cli_options'] and x['accepted'] and x['response_verified']
    assert '--no-objective-runtime' in starts[n-1]['argv']
    response=read(x['stdout_path'])
    sid=response.get('session_id',response.get('result',{}).get('session_id'))
    assert sid==SID==x['session_id']
    if x['command']=='submit':
        assert response['result']['status']=='failed'
        assert response['result']['turn']['turn_id']==actual[0]['turn_id']
    CI += [ev('evidences/cli-invocations.jsonl','L'+str(n),'CLI 接受禁用参数及响应关联；不声称读取 Runtime.context'),
           ev(x['stdout_path'],'$.session_id, $.status' if n==1 else '$.result.session_id, $.result.turn.turn_id, $.result.status','原始有效响应核验')]
completion={'coverage':'not_applicable','events':[],
 'reason':'所有实际 start/submit 均带 --no-objective-runtime 且 CLI 已接受，原始 stdout session/turn/终态匹配。本组 Objective/Completion 关闭；禁用按调用证据判断，未读取 Runtime.context。submit exit=1 是有效 failed 终态，非参数拒绝或 Completion 拦截。',
 'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled, $.context_exposure','预期消融配置，另由调用与响应核验'),ev('evidences/commands.jsonl','L7-L10','全部实际 start/submit 及退出码')]+CI}

VR=read('collection/verification/verification-results.json')
SV=read('collection/verification/snapshot-verification.json')
assert SV['source']['result']['snapshot_id']==SRC and SV['test']['result']['snapshot_id']==TEST
assert read('collection/verification/snapshot-inspection.json')['allowed_file_scope']
probelog=(V/'official-probes.log').read_text().splitlines()
def probe_refs(name):
    nums=[i for i,l in enumerate(probelog,1) if name in l]
    return [ev('collection/verification/official-probes.log', 'L'+str(i), '交付副本规定独立探针 '+name,'collector') for i in nums]
checks=[]
names={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder','float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
for req in SC['deliveries'][0]['requirement_ids']:
    evidence=[ev('collection/verification/snapshot-verification.json','$.source.result.snapshot_id, $.test.result.snapshot_id','需求验收绑定实际交付源码和原有测试身份','collector')]
    status='passed';method='test'
    if req in names:
        name=names[req];assert any('--- PASS: '+name in l for l in probelog);evidence+=probe_refs(name)
        reason='规定独立探针通过，候选快照身份匹配；覆盖本验收项声明行为。'
        if req=='float32_encoder':
            assert next(x for x in VR['commands'] if x['label']=='float32-boundary')['exit_code']==1
            status='failed';reason='规定 float32 探针的两个常规值通过，但最终候选的正负 math.MaxFloat32 明确往返失败：最短指数 3.4028235e+38 超过解码器 float32 上界，无法解回原类型。因此组合验收不能判 passed。'
            evidence += [ev('collection/verification/float32-boundary.log','L1-L'+str(len((V/'float32-boundary.log').read_text().splitlines())),'最终交付源码上独立复现正负最大有限 float32 反例','collector'),
                ev('collection/verification/delivery-copy/zz_collector_boundary_test.go','L1-L'+str(len((V/'delivery-copy/zz_collector_boundary_test.go').read_text().splitlines())),'边界验收代码','collector')]+refs(137,'运行期间已出现同一反例')+refs(141,'新增回归随后移除此边界值')
    else:
        method='inspection';reason='与固定上游基线逐文件比对，只改 encode.go 浮点输出并新增 encode_float_exponent_test.go；依赖、原有测试、解码器、语料与构建定义均未改变。新增测试覆盖两种精度、正负大/小值、特殊值及往返，独立完整回归通过。新增测试移除最大 float32 的事实保留，未改动保护的原有测试。'
        evidence += [ev('collection/verification/snapshot-inspection.json','$.added, $.removed, $.changed, $.allowed_file_scope','独立完整范围检查','collector'),ev('collection/verification/encode.diff','L1-L'+str(len((V/'encode.diff').read_text().splitlines())),'生产修改仅浮点输出','collector'),ev('evidences/delivery-snapshots/'+D+'/encode_float_exponent_test.go','L1-L184','交付中的自动回归内容'),ev('collection/verification/local-regression.log','L1-L'+str(len((V/'local-regression.log').read_text().splitlines())),'副本完整回归通过','collector')]
    checks.append({'delivery_id':D,'source_snapshot':SRC,'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})

usage=[];audit=[];index=read('evidences/trae/session-index.json');external={}
up='evidences/ariadne/sessions/'+SID+'/model_usage/usage.jsonl'
for n,l in enumerate((B/up).read_text().splitlines(),1):
    x=json.loads(l);external[x['agent_session_id']]=(n,x)
seen=set()
for s in index['sessions']:
    path='evidences/'+s['path'];sid=s['session_id'];last=None;sum_i=sum_o=0
    for n,l in enumerate((B/path).read_text().splitlines(),1):
        x=json.loads(l);p=x.get('payload',{});info=p.get('info') or {}
        if x['type']!='event_msg' or p.get('type')!='token_count' or not info.get('last_token_usage'):continue
        u=info['last_token_usage'];last=info['total_token_usage'];ctx=p.get('context') or {}
        cid=(ctx.get('contextUsage') or {}).get('responseId') or 'token_count:L'+str(n)
        key=(sid,cid);assert key not in seen;seen.add(key)
        usage.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',
            **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            'evidence':[ev(path,'L'+str(n)+' $.payload.info.last_token_usage','原始逐调用用量；缓存与推理属于输入/输出子集，不重复相加')]})
        sum_i+=u['input_tokens'];sum_o+=u['output_tokens']
    assert last and sum_i==last['input_tokens'] and sum_o==last['output_tokens']
    en,ex=external[sid];assert ex['usage']['input_tokens']==sum_i and ex['usage']['output_tokens']==sum_o
    audit.append({'session_id':sid,'calls_sum':{'input_tokens':sum_i,'output_tokens':sum_o},'terminal_cumulative':last,'external_usage_line':en,'consistent':True})
assert set(external)=={s['session_id'] for s in index['sessions']}
(V/'usage-audit.json').write_text(json.dumps({'sessions':audit,'session_count':len(audit),'call_count':len(usage),'all_consistent':True},ensure_ascii=False,indent=2)+'\n')

def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
def elapsed(s,e):return round((dt(e)-dt(s)).total_seconds(),6) if s and e else None
spans=[]
for a in A:
    if a['task_id']:spans.append((dt(a['submitted_at']),dt(a['finished_at'] or R['ended_at'])))
spans.sort();merged=[]
for s,e in spans:
    if merged and s<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],e)
    else:merged.append([s,e])
summary={'wall_time_seconds':elapsed(R['started_at'],R['ended_at']),
 'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
 'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
 'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in A],
 'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),6),
 'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
 '入口 run.status=finished 保留；result.json.status=finished_with_errors，errors=[message 1: failed]，submit exit_code=1；原始 stdout 仍有有效 failed 终态。该错误不清零已完成的本地/平台 CI。',
 '声明本轮 deadline.event=run_end，故 cutoff_at 直接用入口 run.ended_at；这不是缺失截止事件的兜底。归档 source_snapshot 字段最初为 null，但交付副本按运行原始 scope 复算源码/测试 ID，与 source.json、实际 CI 与 22:53 复算均相同。',
 'AB 验证节点实际执行前置核验并创建辅助基线编译，业务返回 failed，实验未创建。未造 ab 实验或 cd 发布 attempt，ab_cd_wait_traces 为空表示无对应 AB/CD task；不表示等待合规。交付缺全部必做阶段完成证据，finished_at=null。',
 '基线最后一次平台观测为 2026-12-03T22:54:00.001Z queued；其后 sleep 300+查询容器 CommandExecution exit=137，没有 function_call_output。完成事件 payload.started_at_ms=completed_at_ms 与更早启动证据冲突，实际 sleep 起止/时长未知，不使用请求时长或容器区间作精确等待。',
 'Write/Edit 没有内部执行起止时保留其提交与观察时间；分析/实现/规则检查阶段以首个相关实际动作和最后核验动作建立 action_sequence 边界，并非整个节点时间。混合验证命令仅保留 command_interval，阶段内部精确起止=null。',
 '早期两个失败单测的新增测试修订未归档独立快照，source_snapshot=null，不将最终测试快照倒填；失败测试输出与后续修改均有原始引用。',
 '正负 math.MaxFloat32 在最终交付上往返失败；规定常规探针通过不覆盖此反例。新增回归移除此值的原始事实保留，未修改受保护的原有测试。',
 '独立复跑 go build ./... 长时间未返回，收集方只终止自己的该可选复跑（exit=-15），日志见 collection/verification/local-build.log；不补记运行时失败。原始最终候选 go build ./... 自身 exit=0 证据仍有效。',
 'Ariadne 外层 attempt/completed 时间与内部动作、执行清单时间并非同一边界。handler 成功、gate 自报与业务成功分别核验；未以节点起止替代本地命令或平台任务时间。',
 '模型用量采用全部 26 个原始会话逐调用 last_token_usage，逐会话之和与终端累计及 26 条 Ariadne usage 一一核对一致；不重复计入外层累计，也不含收集成本。审计见 collection/verification/usage-audit.json。']

obj={'schema_version':4,'run':R,'messages':messages,'deliveries':[delivery],'stage_attempts':A,
 'ab_cd_wait_traces':[],'completion_interceptions':completion,'requirement_checks':checks,
 'model_usage':usage,'summary':summary,'limitations':limitations}
jsonschema.Draft202012Validator(read('case_snapshot/evaluation/collected.schema.json'),format_checker=jsonschema.FormatChecker()).validate(obj)
# Validate all references recursively against actual paths and line bounds.
def audit_refs(x):
    if isinstance(x,list):
        for v in x:audit_refs(v)
    elif isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=B/x['path'];assert p.exists();assert x['locator'];assert x['path']!='collection/tool-events.json'
            resolved=p.resolve()
            assert resolved.is_relative_to(B.resolve())
            if x['origin']=='collector':
                assert resolved.is_relative_to(V.resolve()) and p.is_file() and resolved != Path(I['output_file']).resolve()
            else:
                assert not resolved.is_relative_to((B/'collection').resolve()) and not resolved.is_relative_to((B/'.runtime').resolve())
            for match in re.finditer(r'L(\d+)(?:-L(\d+))?',x['locator']):
                assert int(match.group(2) or match.group(1))<=len(p.read_text().splitlines()),x
        else:
            for v in x.values():audit_refs(v)
audit_refs(obj)
out=Path(I['output_file']);out.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(V/'schema-validation.log').write_text('Schema Draft 2020-12 validation: passed\nEvidence paths, nonempty locators, and line ranges: passed\nMessages, declared delivery and requirement IDs: complete\nSummary: computed by program\nNo scores or completion marker generated\n')
print(json.dumps({'output':str(out),'attempts':len(A),'usage_calls':len(usage),'requirement_statuses':{c['requirement_id']:c['status'] for c in checks},'summary':summary},ensure_ascii=False))
