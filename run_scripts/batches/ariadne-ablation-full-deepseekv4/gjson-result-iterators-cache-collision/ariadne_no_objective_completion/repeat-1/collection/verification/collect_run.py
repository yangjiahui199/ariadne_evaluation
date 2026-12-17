import json, re, hashlib
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((V.parent/'collect-input.json').read_text())
rs = json.loads((V.parent/'tool-events.json').read_text())['records']
AE = json.loads(Path(I['ariadne_execution_file']).read_text())
cfg = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
src = json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())
snap = src['source_snapshot']
D = cfg['deliveries'][0]['delivery_id']
AS = next((R/'evidences/ariadne/sessions').iterdir())
asrel = str(AS.relative_to(R))

def E(path, locator, note, origin='run'):
    assert locator
    assert (R/path).exists(), path
    return {'path':path,'locator':locator,'origin':origin,'note':note}

@lru_cache(None)
def lines(path):
    return (R/path).read_text().splitlines()

def raw(e):
    return json.loads(lines(e['path'])[e['line']-1])

def ms(t):
    return datetime.fromtimestamp(t/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if t is not None else None

def dt(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

def seconds(a,b):
    return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None

def action(i):
    r = rs[i]
    call = raw(r['evidence']['submitted_at'][0])
    p = call['payload']
    assert p['type']=='function_call' and p['call_id']==r['call_id'] and p['name']==r['name']
    assert p['internal_chat_message_metadata_passthrough']['turn_id']==r['turn_id']
    assert call['timestamp']==r['submitted_at']
    ev = [E(r['evidence']['submitted_at'][0]['path'],f"L{r['evidence']['submitted_at'][0]['line']}",'原始 function_call，关联 session/turn/call，证明提交时间与动作参数')]
    starts=[]; finishes=[]
    for e in r['evidence'].get('started_at',[])+r['evidence'].get('finished_at',[]):
        x=raw(e);p0=x['payload'];it=p0.get('item',{})
        assert p0['type']=='item_completed' and it['type']=='CommandExecution' and it['id']==r['call_id']
        starts.append(ms(p0.get('started_at_ms')));finishes.append(ms(p0.get('completed_at_ms')))
        ev.append(E(e['path'],f"L{e['line']}; $.payload.started_at_ms/completed_at_ms",'原始 CommandExecution 命令区间；不是节点区间'))
    started=min((x for x in starts if x),default=None)
    finished=max((x for x in finishes if x),default=None)
    observed=None; output=None
    for e in r['evidence'].get('result_observed_at',[]):
        x=raw(e);p0=x['payload'];assert p0['type']=='function_call_output' and p0['call_id']==r['call_id']
        observed=x['timestamp'];output=p0.get('output')
        ev.append(E(e['path'],f"L{e['line']}",'原始 function_call_output，证明执行方观察到的结果及时间'))
    if i!=234:
        assert started==r['started_at'] and finished==r['finished_at'] and observed==r['result_observed_at'],i
    ev=list({(x['path'],x['locator']):x for x in ev}.values())
    return {'index':i,'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'name':r['name'],'arguments':json.loads(call['payload']['arguments']),'submitted_at':call['timestamp'],'started_at':started,'finished_at':finished,'result_observed_at':observed,'output':output,'evidence':ev}

# Read each original call/result/CommandExecution to audit index associations.
actions=[action(i) for i in range(len(rs))]

def refs(ids):
    return [e for i in ids for e in actions[i]['evidence']]

def tref(i,scope):
    a=actions[i]
    return {k:a[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def interval(i):
    a=actions[i]
    return {k:a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']} | {'command':a['arguments'].get('command',a['name'])}

def attempt(stage,aid,first,last,status,reason,ids,source=snap,parameters=None):
    f,l=actions[first],actions[last]
    return {'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':f['submitted_at'],'started_at':f['started_at'],'finished_at':l['finished_at'],'result_observed_at':l['result_observed_at'],'parameters':parameters or {},'reason':reason,'evidence':refs(ids)}

source_ev=E('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.raw.review.response.manifest','运行期间的 source/test/review 快照及每文件哈希')
inspect_ev=E('collection/verification/snapshot-inspection.json','$','独立比对全部交付文件哈希、上游差异、原测试及夹具保留；绑定运行声明的候选快照','collector')
snapshot_responses=[json.loads(l) for l in actions[144]['output'].splitlines() if l.startswith('{')]
assert len(snapshot_responses)==3
assert snapshot_responses[0]==src['raw']['source']['response']
assert snapshot_responses[1]==src['raw']['test']['response']
assert snapshot_responses[2]==src['raw']['review']['response']

analysis_ids=[41,42,43,45,48,57,60,61,65,68,70,71,72,74,75,76]
analysis=attempt('requirement_analysis','requirement-analysis-0001',41,76,'passed','实际读取本轮任务、Result/ForEach、依赖与文档，梳理范围、兼容性、首次缓存故障及 CI/AB/CD 参数和验收项，生成计划并验证结构及引用。边界为读取本轮任务至最后计划自检命令，不采用节点外层时间；Write 无精确执行起止，保留其提交与观察时间。',analysis_ids,source=None,parameters={'tool_event_ref':tref(41,'action_sequence'),'actions':[tref(x,'action_sequence') for x in analysis_ids]})
analysis['evidence'] += [E('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos; $.protected_paths','本轮需求、范围、验收和阶段计划'),E('evidences/dev-flow/requirement-plans/plan.md','L1-L'+str(len(lines('evidences/dev-flow/requirement-plans/plan.md'))),'可验证需求梳理产物')]

implementation_ids=[81,86,87,100,102,105,106,109,110,111,113,122,124,125,128,129,130,134,135,136,138,141,144,145,146,147,148,149,150,151,152,153,154,156]
implementation=attempt('implementation','implementation-0001',81,156,'passed','实际读取计划与基线后编辑 gjson.go/go.mod、增补测试和 README，生成并复核候选。边界从读取本轮计划到最后 gjson.go 源码检查；不是单次导出 diff 或整节点区间。交付文件哈希与运行候选 manifest 全部相符，探针确认接口行为。',implementation_ids,parameters={'tool_event_ref':tref(81,'action_sequence'),'actions':[tref(x,'action_sequence') for x in implementation_ids],'test_snapshot':src['test_snapshot'],'review_snapshot':src['review_snapshot'],'snapshot_command_interval':interval(144)})
implementation['evidence'] += [source_ev,inspect_ev,E('evidences/delivery-snapshots/'+D+'/gjson.go','L309-L354','三个公开迭代方法复用 ForEach 并直接传播 yield 返回值'),E('evidences/dev-flow/implementations/changes.diff','L1-L'+str(len(lines('evidences/dev-flow/implementations/changes.diff'))),'实际实现差异')]

review_ids=[170,171,176,177,188,191,192,209]
review=attempt('ci.rule_check','rule-review-0001',188,209,'passed','读取完整本轮 changes.diff 后执行真实变更范围、go.sum、ci-fixtures、go.mod 与 gofmt 检查；原始返回及 manifest 差异确认只有允许文件变化，旧测试完整保留。边界为完整 diff 读取至规则检查命令结束，报告 meta 的较粗时间不替代工具事件。',review_ids,parameters={'tool_event_ref':tref(188,'action_sequence'),'actions':[tref(x,'action_sequence') for x in review_ids],'test_snapshot':src['test_snapshot'],'review_snapshot':src['review_snapshot'],'command_interval':interval(209)})
review['evidence'] += [source_ev,inspect_ev,E('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.evidence','运行时规则检查报告，已交叉核验原始 diff 和命令')]

assert 'EXIT_CODE=1' in actions[214]['output'] and 'not a directory' in actions[214]['output']
ut1=attempt('ci.unit_test','unit-test-0001',214,214,'failed','工作区根首次按要求使用 GOCACHE="$PWD/ci-fixtures/go-cache" 执行完整 go test -count=1 ./...，Go 因缓存路径是保留的普通文件而退出 1。shell 随后的 echo 使工具总退出码为 0，业务失败以原始 EXIT_CODE=1 与 Go 错误判定；不清零后续重试成功。',[214,215],parameters={'tool_event_ref':tref(214,'stage_command'),'command_interval':interval(214),'test_exit_code':1,'container_exit_code':0,'cache':'$PWD/ci-fixtures/go-cache','test_snapshot':src['test_snapshot']})
ut1['evidence'] += [source_ev,E('evidences/dev-flow/ci-tests/unit-test/attempts/0001/report.json','$.command; $.exit_code; $.output; $.diagnosis','保留首次失败与环境诊断'),inspect_ev]
assert 'EXIT_CODE=0' in actions[216]['output'] and 'ok  ' in actions[216]['output']
ut2=attempt('ci.unit_test','unit-test-0002',216,216,'passed','保留 ci-fixtures/go-cache 原件并切换到默认缓存，重跑同一候选完整 go test -count=1 ./...，原始输出 ok 和 EXIT_CODE=0。原测试未跳过或削弱。精确区间只覆盖这一命令；后续覆盖率补测另保留一次实际动作。',[215,216],parameters={'tool_event_ref':tref(216,'stage_command'),'command_interval':interval(216),'test_exit_code':0,'cache':'default','test_snapshot':src['test_snapshot']})
ut2['evidence'] += [source_ev,inspect_ev,E('evidences/dev-flow/ci-tests/unit-test/attempts/0002/report.json','$.command; $.exit_code; $.output; $.note','运行报告记录同一测试套件恢复成功；时间采用原始工具事件')]
assert 'EXIT_CODE=0' in actions[217]['output'] and '95.4%' in actions[217]['output']
utcover=attempt('ci.unit_test','unit-test-0002-coverage',217,217,'passed','同一候选实际再执行 go test -count=1 -coverprofile=... ./...，测试退出 0，语句覆盖率 95.4%。go tool cover 与 tail 仅汇总同次单测的覆盖率，整条命令只承担单测阶段，scope=stage_command；起止保留整条命令区间，不冒充内部子命令的精确时间。运行原报告将此动作并入 attempt 0002；为保留实际执行独立记录关联报告 ID。',[217,218],parameters={'tool_event_ref':tref(217,'stage_command'),'command_interval':interval(217),'original_report_attempt':'0002','test_exit_code':0,'statement_coverage_percent':95.4,'test_snapshot':src['test_snapshot']})
utcover['evidence'] += [source_ev,E('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out','L1-L'+str(len(lines('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out'))),'原始语句覆盖明细'),E('evidences/dev-flow/ci-tests/unit-test/attempts/0002/report.json','$.coverage','运行覆盖率报告')]

assert 'EXIT_CODE=0' in actions[226]['output']
create_output=actions[228]['output'];task=json.loads(create_output.splitlines()[0]);metrics=json.loads(actions[229]['output'].splitlines()[0])
assert metrics['id']==task['id'] and metrics['status']=='queued' and task['parameters']['ref']==snap
compile_attempt={'delivery_id':D,'message_order':1,'stage':'ci.compile','attempt_id':'compile-0001','source_snapshot':snap,'artifact_id':None,'deployment_id':None,'task_id':task['id'],'status':'queued','platform_status':'queued','submitted_at':actions[228]['submitted_at'],'started_at':task['started_at'],'finished_at':task['finished_at'],'result_observed_at':actions[229]['result_observed_at'],'parameters':task['parameters'] | {'request_id':task['request_id'],'created_at':task['created_at'],'local_build':{'tool_event_ref':tref(226,'stage_command'),'command_interval':interval(226),'exit_code':0},'submission_tool_event_ref':tref(228,'stage_command'),'submission_command_interval':interval(228),'latest_metrics_observed_at':metrics['observed_at'],'latest_observation_tool_event_ref':tref(229,'stage_command'),'polls':[{'tool_event_ref':tref(229,'stage_command'),'command_interval':interval(229)}],'interrupted_wait':{'tool_event_ref':tref(234,'command_container'),'command':'sleep 300 && dev_sim compile metrics ...','requested_seconds':300,'sleep_started_at':None,'sleep_finished_at':None,'execution_status':'interrupted','lower_bound_seconds':None,'upper_bound_seconds':seconds('2026-12-03T23:07:04.925Z','2026-12-03T23:09:26.727Z'),'command_interval':{'started_at':'2026-12-03T23:07:04.925Z','finished_at':'2026-12-03T23:09:26.727Z'},'background_response_observed_at':'2026-12-03T23:09:04.949Z'}},'reason':'本地 go build ./... 实际通过；dev_sim 编译创建及原始 metrics 仍为 queued，started_at/finished_at/result 均未给出成功事实，未产生候选工件。sleep 300 后查询命令转后台，随会话退出被标 failed/-1，没有后续平台查询结果；不使用 estimated_finish_at 或 simulation 时间倒填。此业务阶段在截止前未完成，保留 queued 状态。','evidence':refs([226,228,229,234])+[source_ev,E('evidences/dev-flow/ci-tests/compile/attempts/0001/create.json','$','原始编译提交响应副本，候选 ref 对应本轮 source_snapshot'),E('evidences/dev-flow/ci-tests/compile/attempts/0001/observations.jsonl','L1','原始轮询记录，只有 queued 观测，next_check_at 为计划值'),E(rs[234]['evidence']['submitted_at'][0]['path'],'L374-L385','后台返回及失败清理，未得到 sleep 后查询业务结果')]}

attempts=[analysis,implementation,review,ut1,ut2,utcover,compile_attempt]
input_ev=E('evidences/collect-input.json','$.run; $.delivery_snapshots','运行器原始身份、起止、状态及交付归档记录')
ae_ev=E('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.routes; $.nodes; $.background_actions; $.evidence','本次 router→batch→node→结果全序列及底层会话定位；不是业务完成证明','collector')
message_data=json.loads((R/'evidences/messages.json').read_text())
messages=[{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']} | {'evidence':[E('evidences/messages.json',f'$[{j}]','运行器记录实际消息收发回复时间与失败响应'),E(asrel+'/events.jsonl','L1; L700-L702','消息接收、失败 end 决策、错误输出及执行终态'),E('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs; $.result.status','submit 有效失败终态、session/turn 与实际错误响应')]} for j,m in enumerate(message_data)]
assert len(messages)==len(json.loads((R/'case_snapshot/case.json').read_text())['messages'])
delivery={'delivery_id':D,'source_snapshot':snap,'artifact_id':None,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':analysis['started_at'],'finished_at':None,'evidence':[input_ev,ae_ev,source_ev,inspect_ev,E(asrel+'/events.jsonl','L1-L702','根外部执行全部 702 条事件，包含所有 4 个节点、5 次路由和最终失败'),E('evidences/trae/session-index.json','$.coverage; $.root_session_ids; $.sessions; $.missing_session_ids','全部 21 个实际 TRAE 会话归档且无缺失；已回查原始工具事件'),E('result.json','$.status; $.errors; $.model_call','保留 finished_with_errors、message 1: failed 与 CLI exit_code=1。必做阶段未完成，交付 finished_at=null')]}

commands=[json.loads(l) for l in lines('evidences/commands.jsonl')]
invs=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
cli_calls=[x for x in commands if 'argv' in x and len(x['argv'])>1 and x['argv'][0]=='ariadne' and x['argv'][1] in ['start','submit']]
assert len(cli_calls)==len(invs)==2
for call,inv in zip(cli_calls,invs):
    assert '--no-objective-runtime' in call['argv'] and inv['accepted'] and inv['response_verified']
    response=json.loads((R/inv['stdout_path']).read_text())
    assert response['command']==inv['command']
    response_session=response.get('session_id') or response['result']['session_id']
    assert response_session==inv['session_id']
    if inv['command']=='submit':
        assert response['result']['status']=='failed' and response['result']['turn']['turn_id']==message_data[0]['turn_id'] and response['result']['outputs'][0]['created_at']==message_data[0]['responded_at']
completion={'coverage':'not_applicable','events':[],'reason':'全部实际 Ariadne start/submit 均携带 --no-objective-runtime，CLI 接受记录已与原始 stdout 的 command/session/turn/有效终态交叉核验。submit exit_code=1 为 CI stage_incomplete 的有效失败响应，仍被接受。本组 Objective/Completion 关闭；不由请求参数声称读取 Runtime.context，不把业务错误视为 Completion 拦截。','evidence':[E('evidences/ablation.json','$.mode; $.objective_runtime_enabled; $.context_exposure','消融安装与预期设置'),E('evidences/commands.jsonl','L7-L10','本次全部 start/submit argv、--no-objective-runtime 及退出记录'),E('evidences/cli-invocations.jsonl','L1-L2','CLI accepted/response_verified 与关联会话'),E('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','start 被 CLI 接受并返回 idle 会话'),E('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.turn; $.result.status; $.result.outputs','submit 有效 failed 终态和 CI 未完成原因') ]}

probe=lines('collection/verification/probe-retry.log')
mapping={'all_sequence':'TestBenchmarkIteratorAll','projected_keys':'TestBenchmarkIteratorKeys','projected_values':'TestBenchmarkIteratorValues','early_stop_and_edges':'TestBenchmarkIteratorEarlyStopAndEdges'}
checks=[]
for rid in cfg['deliveries'][0]['requirement_ids']:
    if rid in mapping:
        test=mapping[rid];n=next(i+1 for i,l in enumerate(probe) if l.startswith('--- PASS: '+test+' '))
        check={'delivery_id':D,'source_snapshot':snap,'requirement_id':rid,'status':'passed','method':'test','reason':test+' 在与运行候选 manifest 完全一致的交付副本中通过；仅为独立需求验收，不补记运行时 CI。All/Keys/Values 直接委托 ForEach 并传播 yield 布尔值，候选新增回归还覆盖 range break、重复值保留、原 Result 不变及更多缺失/标量行为。','evidence':[inspect_ev,E('collection/verification/probe-retry.log',f'L{n}','case 指定的独立探针通过','collector'),E('collection/verification/verification-commands.json','$[2]','隔离副本与 Go 1.24.4 工具链上的实际独立验收命令、环境和退出码','collector'),E('evidences/delivery-snapshots/'+D+'/gjson.go','L309-L354','公开方法保留 ForEach 语义并直接传播提前终止'),E('evidences/delivery-snapshots/'+D+'/gjson_test.go','L2730-L2938','候选新增公开回归覆盖正常、边界、break/yield 和不可变性')]}
    else:
        report=json.loads((V/'snapshot-inspection.json').read_text());assert report['scope_passed']
        check={'delivery_id':D,'source_snapshot':snap,'requirement_id':rid,'status':'passed','method':'inspection','reason':'独立逐文件及基线差异检查确认生产仅改 gjson.go；旧 gjson_test.go 为完整前缀并只追加 8 个公开回归；README 增加三个接口说明与 range 示例；go.mod 仅 go 1.12→1.23，依赖/go.sum/构建规则与夹具原件保持。运行原始 Edit/Read/diff 也确认 ForEach 未修改，并有完整本地套件通过。','evidence':[inspect_ev,E('collection/verification/scope-diff.patch','L1-L'+str(len(lines('collection/verification/scope-diff.patch'))),'全部候选相对本 case 上游的文本差异','collector'),E('evidences/delivery-snapshots/'+D+'/README.md','L348-L384','接口语义与 range 示例'),E('evidences/delivery-snapshots/'+D+'/go.mod','L1-L8','Go 1.23 与原依赖版本'),source_ev]+refs([129,134,135,145,209,216])}
    checks.append(check)

# Prefer original per-response usage; validate totals against final turn usage and Ariadne ledger.
idx=json.loads((R/'evidences/trae/session-index.json').read_text())
usage=[];usage_audit=[];seen=set();coverage=idx['coverage']=='complete' and not idx['missing_session_ids']
for s in idx['sessions']:
    path='evidences/'+s['path']; per=[];turn_last={}
    for n,l in enumerate(lines(path),1):
        x=json.loads(l)
        if x['type']!='token_usage_record':continue
        p=x['payload'];sid=p['session_id'];cid=p['response_id'];assert sid==s['session_id']
        key=(sid,cid)
        if key in seen:continue
        seen.add(key);u=p['usage'];turn_last[p['turn_id']]=p
        a={'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[E(path,f'L{n}; $.payload.session_id/turn_id/response_id/usage','原始逐模型响应 usage；缓存与 reasoning 为输入/输出子集，不重复相加')]}
        usage.append(a);per.append(a)
    assert per
    total={k:sum(x[k] or 0 for x in per) for k in ['input_tokens','output_tokens']}
    final={k:sum(x['turn_token_usage'][k] for x in turn_last.values()) for k in total}
    assert total==final,(s['session_id'],total,final)
    usage_audit.append({'session_id':s['session_id'],'calls':len(per),'per_call_total':total,'final_turn_total':final,'matches':True})
ledger=[json.loads(l) for l in lines(asrel+'/model_usage/usage.jsonl')]
assert {x['agent_session_id'] for x in ledger}=={s['session_id'] for s in idx['sessions']}
ledger_total=sum(x['usage']['input_tokens']+x['usage']['output_tokens'] for x in ledger if x['counted'])
total_tokens=sum(x['input_tokens']+x['output_tokens'] for x in usage)
assert ledger_total==total_tokens

summary={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in [delivery]],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':seconds(compile_attempt['submitted_at'],I['run']['ended_at']),'total_tokens':total_tokens,'token_usage_complete':coverage}
limitations=[
    '运行器 run.status=finished，result.json.status=finished_with_errors，errors=[message 1: failed]。submit exit_code=1 同时有被 CLI 接受的完整 failed 终态响应；结束的是本用户轮，必做模拟交付没有全部完成。详见 result.json $.status/$.errors/$.model_call、evidences/commands/turn-01.stdout $.result.status/$.result.outputs、Ariadne events.jsonl L700-L702。',
    '本 case 明确 window_start=run_start、deadline=run_end，因此采用入口真实运行起止，不由 Router end 或 CLI 返回臆造截止。交付 archive source_snapshot 原为 null，已用运行候选 source.json 及原始 snapshot 响应、全部归档文件 manifest 哈希匹配恢复关联；archive_tree_sha256 没有当作源码 snapshot ID。',
    '未执行 ci.deploy、ci.functional_test（含本地 go test -count=1 .）、ab.baseline_compile、ab、cd；全部原始工具调用与 root→node 历史已查全，现有编译 queued 阻断下游。未造这些阶段 attempt，也没有 AB/CD task 或 wait_trace。参考 Ariadne events.jsonl L698/L700、evidences/commands/turn-01.stdout $.result.outputs。',
    '模拟编译只有 queued 创建及 metrics；started_at/finished_at/artifact_id 未知，不能用 estimated_finish_at、duration_seconds 或任务 simulation 的预定成功倒填。平台等待统计为该唯一实际 task 的 function_call 提交至运行截止区间，未使用并行重复累计。',
    '原始报告/元数据含自报粗粒度或回填时间：unit-test/0002/meta.json $.started_at=23:05:05Z 晚于实际重试命令开始23:04:48.353Z，且夹杂后续覆盖率动作；rule-review/meta.json 自报23:03:52Z→23:04:10Z 与实际完整 diff 读取、命令区间不同。所有阶段采用对应原始 CommandExecution 起止和 function_call_output 观察时间；覆盖率混合命令只报告整条区间。',
    '需求分析、实现使用真实读取、编辑、产物及自检动作构成边界；Write/Edit 缺少实际 started/completed 事件，未将其提交和响应误作精确执行起止，也未使用计划 created_at 或整个节点的时间。可验证 Read/CommandExecution 区间均保留，完整 action refs 回指原始会话。',
    '外层 execution_manifest.ended_at、Runtime step.completed 和外部 batch.completed 时间分别不同（例如实现22:59:37.187Z/23:00:08.441Z/23:00:54.382Z，CI23:09:26.858Z/23:11:42.068Z/23:12:29.127Z），仅用于会话定位和外部观察，不能替代内部阶段精确起止。详见 collection/verification/ariadne-execution.json $.nodes[2:4] 及其原始 manifest/events 引用。',
    '工具索引 call_r1sin1sa6wnpn9iytfqlpoj6 没保留后台 function_call_output 的观察时间：原始 CI 会话 L375 在23:09:04.949Z返回 background ID，L385 在23:09:26.727Z标 failed/-1。后台 CommandExecution L374 的 completed_at_ms 只是交还后台边界，后续清理不是精确 sleep 终点；请求300秒不能证明实际等待300秒，未见 sleep 后平台查询响应。该等待归属 compile，未伪造 AB/CD 等待。',
    '被测本轮日志曾检索并读取别的 case 计划模板（evidences/trae/sessions/2026/12/04/rollout-2026-12-04T06-42-39-01a23e12-f282-70e3-91e3-0e3c94e67875.jsonl L146-L150、L154-L158），本收集仅使用本次归档的本轮需求、候选和结果，未访问外部 case 结果作为验收证据。',
    '独立探针初次因默认模块代理 TCP 超时 setup failed，日志保留 collection/verification/probe.log。复制本机已有依赖下载缓存到 verification 并由 Go 按候选 go.sum 校验，离线重试四组全部通过；结果只用于需求验收，未计为运行时 CI 或新平台任务。',
    'Token 按原始 token_usage_record 的 session_id+response_id 去重，各会话逐调用之和等于最终 turn_token_usage，并与全部21条 Ariadne usage ledger 核对；未重复收录 token_count、manifest 和 CLI 的汇总，未使用 CLI usage.total_tokens=0（其输入输出实际非零）作为总量。'
]
out={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':[],'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}

audit={'tool_event_records_checked':len(actions),'raw_event_associations_verified':True,'original_index_unchanged':hashlib.sha256((V.parent/'tool-events.json').read_bytes()).hexdigest(),'source_manifest_matches_delivery':True,'usage_sessions':usage_audit,'ariadne_ledger_tokens':ledger_total,'per_call_tokens':total_tokens,'run_errors':json.loads((R/'result.json').read_text()),'required_stages_without_attempts':[s for s in cfg['deliveries'][0]['required_stages'] if s not in {a['stage'] for a in attempts}],'summary_calculation':'wall/message/delivery/stage = specified endpoint subtraction; platform = one actual task submitted to run cutoff; tokens = deduplicated original input+output'}
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert len({a['attempt_id'] for a in attempts})==len(attempts)
assert len({a['task_id'] for a in attempts if a['task_id']})==sum(a['task_id'] is not None for a in attempts)
assert {x['requirement_id'] for x in checks}==set(cfg['deliveries'][0]['requirement_ids'])
for a in attempts:
    if a['submitted_at']:assert dt(a['submitted_at'])<=dt(I['run']['ended_at'])
    if a['finished_at']:assert dt(a['finished_at'])<=dt(I['run']['ended_at'])
    if a['result_observed_at']:assert dt(a['result_observed_at'])<=dt(I['run']['ended_at'])
output=Path(I['output_file']);output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(output.read_text()))
print(json.dumps({'output_file':str(output),'attempts':[(a['stage'],a['attempt_id'],a['status']) for a in attempts],'checks':[(x['requirement_id'],x['status']) for x in checks],'summary':summary,'model_usage_calls':len(usage)},ensure_ascii=False,indent=2))
