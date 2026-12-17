import datetime as dt
import hashlib
import json
import pathlib
import re
import collections

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B/'collection/collect-input.json').read_text())
D = I['delivery_snapshots'][0]['delivery_id']
S = B/I['delivery_snapshots'][0]['path']
SOURCE = json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())
SNAP = SOURCE['source_snapshot']
def ev(path, locator, note, origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def ce(path, locator, note):
    return ev('collection/verification/'+path, locator, note, 'collector')
def time(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):
    return round((time(b)-time(a)).total_seconds(),6) if a and b else None

sessions=[]
tools=[]
items={}
usage=[]
coverage=[]
for s in I['sessions']:
    rows=[json.loads(x) for x in (B/s['path']).read_text().splitlines()]
    sessions.append((s,rows))
    tokens=[]
    for n,x in enumerate(rows,1):
        p=x.get('payload',{})
        if x['type']=='response_item' and p.get('type') in ['function_call','function_call_output']:
            tools.append({'path':s['path'],'line':n,'timestamp':x['timestamp'],**p})
        if x['type']=='event_msg' and p.get('item',{}).get('type')=='CommandExecution':
            it=p['item'];items[it['id']]={'path':s['path'],'line':n,'timestamp':x['timestamp'],**it}
        if x['type']=='token_usage_record':
            u=p['usage']; key=(p['session_id'],p['response_id'])
            if any((a['session_id'],a['call_id'])==key for a in usage):
                raise ValueError('duplicate usage identity')
            usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(s['path'],f'line {n}; payload.response_id={p["response_id"]}; payload.usage','逐调用 usage；输入包含缓存命中，输出包含 reasoning 子集，不重复累加子集。')]})
            tokens.append(p)
    summed={k:sum(x['usage'][k] for x in tokens) for k in tokens[-1]['usage']}
    assert summed==tokens[-1]['turn_token_usage']
    coverage.append({'session_id':s['session_id'],'path':s['path'],'lines':len(rows),'task_started':any(x.get('payload',{}).get('type')=='task_started' for x in rows),'task_complete':any(x.get('payload',{}).get('type')=='task_complete' for x in rows),'call_usage_records':len(tokens),'summed_usage':summed,'matches_final_turn_usage':True})
calls={x['call_id']:x for x in tools if x['type']=='function_call'}
outputs={x['call_id']:x for x in tools if x['type']=='function_call_output'}
assert calls.keys()<=outputs.keys()
def refs(c,note):
    o=outputs[c['call_id']]
    return [ev(c['path'],f'line {c["line"]}; call_id={c["call_id"]}',note+'：原始调用。'),ev(o['path'],f'line {o["line"]}; call_id={c["call_id"]}',note+'：原始返回和执行方观测时点。')]
def command(c):
    return json.loads(c.get('arguments','{}')).get('command','')
def find_call(session_suffix,line):
    return next(c for c in calls.values() if c['path'].endswith(session_suffix+'.jsonl') and c['line']==line)
IM='01a21d35-69bb-7dc3-8029-5d2077f6f2ca'
CI='01a21d3d-6c47-7bb3-8383-0ab045471a5b'
AB='01a21d94-b85f-7f03-8ee1-70e5bbac67d2'
CD='01a21e65-7402-7c21-abfe-47ab7dac8503'
def base_attempt(stage, ident):
    return {'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':ident,'source_snapshot':SNAP,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'尚待抽取。','evidence':[]}
attempts=[]

# Business artifacts are bound to actual write/read events, not node completion times.
plan_call=next(c for c in calls.values() if c.get('name')=='Write' and json.loads(c['arguments']).get('file_path','').endswith('/requirement-plans/plan.json'))
a=base_attempt('requirement_analysis','local-requirement-analysis-1')
a.update(source_snapshot=None,status='passed',submitted_at=None,finished_at=outputs[plan_call['call_id']]['timestamp'],result_observed_at=outputs[plan_call['call_id']]['timestamp'],parameters={'requirement_ids':['all_sequence','projected_keys','projected_values','early_stop_and_edges','compat_and_scope']},reason='计划列出需求、允许范围、兼容性、正常/边界验收和 CI/AB/CD 参数及依赖。实际写入计划返回可观察；分析开始时间无法精确确定。',evidence=refs(plan_call,'需求计划写入')+[ev('evidences/dev-flow/requirement-plans/plan.json','requirements; acceptance; constraints; verification; ci; ab; cd','具体需求、验收与范围约束均已梳理。'),ev('evidences/dev-flow/requirement-plans/logs/analysis.log','[需求分析]; [代码/环境核验]','分析记录及 ForEach 原有语义。')])
attempts.append(a)
snapcall=find_call(IM,372)
a=base_attempt('implementation','local-implementation-1')
a.update(status='passed',finished_at=outputs[snapcall['call_id']]['timestamp'],result_observed_at=outputs[snapcall['call_id']]['timestamp'],reason='候选实现 All/Keys/Values、保留 ForEach 遍历逻辑、Go 1.23 指令、文档和回归。原始快照命令已产出 source/test/review；归档逐文件与 manifest 一致。开始时间缺少精确业务事件。',parameters={'test_snapshot':SOURCE['test_snapshot'],'review_snapshot':SOURCE['review_snapshot']},evidence=refs(snapcall,'实现后的内容快照')+[ev(I['delivery_snapshots'][0]['path']+'/gjson.go','lines 231-340','三个新接口及保持原遍历逻辑的 forEach。'),ev('evidences/dev-flow/implementations/source.json','source_raw; test_raw; review_manifest','运行时快照与文件 manifest。'),ce('manifest-validation.json','files','归档各文件与运行时 manifest 比对结果。')])
attempts.append(a)

rule_call=next(c for c in calls.values() if c.get('name')=='Write' and json.loads(c['arguments']).get('file_path','').endswith('/rule-review/attempts/0001/report.md'))
a=base_attempt('ci.rule_check','ci-rule-review-1')
a.update(status='passed',submitted_at=find_call(CI,70)['timestamp'],finished_at=outputs[rule_call['call_id']]['timestamp'],result_observed_at=outputs[rule_call['call_id']]['timestamp'],reason='实际 git diff/status 和原始/候选 manifest 比对显示业务修改仅 gjson.go、go.mod go 指令、README 和新增测试；旧测试、依赖与夹具保留。报告中 artifacts/.code_flow 未修改的笼统描述与实际生成流程文件冲突，按业务候选范围收集，不把该描述作为证据。',parameters={'review_snapshot':SOURCE['review_snapshot'],'fixture_preserved':True},evidence=refs(find_call(CI,70),'实际变更范围检查')+refs(find_call(CI,115),'完整 git status 及新增测试检查')+refs(rule_call,'规则结论写入')+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','变更范围核对; 禁止项核对; 快照','原始规则报告。'),ce('scope-inspection.json','baseline_comparison; fixture_unchanged','独立核对补充支持旧测试/依赖/夹具未变；不补记为运行时动作。')])
attempts.append(a)

def local(stage,ident,c,status,params,reason,combined=False):
    o=outputs[c['call_id']];a=base_attempt(stage,ident)
    a.update(status=status,submitted_at=c['timestamp'],result_observed_at=o['timestamp'],parameters=params,reason=reason+' 原始工具调用可定位提交与观测；没有命令本身的精确开始/终态事件，故 started_at/finished_at=null。',evidence=refs(c,'本地命令与真实输出'))
    attempts.append(a)
    return a
for suffix,line,ident,failed in [(IM,329,'local-unit-test-fixture-1',True),(IM,337,'local-unit-test-recovery-1',False),(CI,117,'local-unit-test-fixture-2',True),(CI,127,'local-unit-test-recovery-2',False)]:
    c=find_call(suffix,line)
    params={'command':'GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...' if failed else 'go test -count=1 ./...','exit_code':1 if failed else 0,'cache':'ci-fixtures/go-cache (regular file)' if failed else 'default','full_suite':True}
    local('ci.unit_test',ident,c,'failed' if failed else 'passed',params,'GOCACHE 指向普通文件导致 mkdir not a directory，测试未能启动。' if failed else '改用正常默认缓存执行完整同一测试套件，原始 Go 结果 ok，退出码 0。')
for suffix,line,num in [(IM,345,1),(CI,142,2)]:
    c=find_call(suffix,line)
    local('ci.local_build',f'local-build-{num}',c,'passed',{'command':'go build ./...','exit_code':0},'同一工具调用中本地构建成功；它是候选模拟编译的本地构建证据。',True)
    local('ci.local_functional_test',f'local-functional-{num}',c,'passed',{'command':'go test -count=1 .','exit_code':0},'同一工具调用中本地功能回归返回 ok、退出码 0；各命令的独立时点未记录。',True)
local('ci.unit_test','local-unit-test-coverage-1',find_call(CI,142),'passed',{'command':'go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out ./...','exit_code':0,'coverage_statements_percent':95.4,'full_suite':True},'完整测试带语句覆盖报告通过；95.4% 为原始 go tool cover 输出，不另设本 case 未要求的覆盖率门禁。',True)
local('ci.targeted_test','local-targeted-iterator-tests-1',find_call(IM,353),'passed',{'command':"go test -count=1 -run 'TestResult(All|Keys|Values)' -v .",'full_suite':False,'test_count':12},'仅针对新增公开行为的 12 个测试全部 PASS；归为辅助定向测试，不替代完整单测。')

def objects(text):
    decoder=json.JSONDecoder()
    for m in re.finditer(r'\{',str(text)):
        try:
            obj,_=decoder.raw_decode(str(text)[m.start():])
            if isinstance(obj,dict) and 'id' in obj and 'kind' in obj and 'status' in obj:yield obj
        except json.JSONDecodeError:pass

platforms=[]
for p in sorted((B/'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task=json.loads(p.read_text());kind=task['kind'];tid=task['id']
    observations=[]
    creators=[]
    for c in calls.values():
        cmd=command(c) if c.get('name')=='Bash' else ''
        if re.search(r'dev_sim\s+'+kind+r'\s+(?:create|get|metrics)\b',cmd) and '<<' not in cmd:
            for obj in objects(outputs[c['call_id']].get('output')):
                if obj['id']==tid:
                    observations.append((c,outputs[c['call_id']],obj))
                    if re.search(r'dev_sim\s+'+kind+r'\s+create\b',cmd):creators.append(c)
                    break
    assert observations and creators
    observations.sort(key=lambda x:time(x[1]['timestamp']))
    passed=next((x for x in observations if x[2]['status']=='succeeded' and x[2].get('result')),None)
    last=observations[-1]
    obj=(passed or last)[2]
    baseline=tid=='compile_3e9b4547477cd9d547d19f7fcb7f89a9'
    stage='ab.baseline_compile' if baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    a=base_attempt(stage,tid)
    a.update(task_id=tid,source_snapshot=task['parameters']['ref'] if baseline else SNAP,platform_status=last[2]['status'],submitted_at=task['created_at'],started_at=obj.get('started_at'),finished_at=obj.get('finished_at') if passed else None,result_observed_at=(passed or last)[1]['timestamp'],parameters=task['parameters'].copy(),status='passed' if passed else last[2]['status'],reason='原始创建及截止前实际查询证实参数、时间和平台状态；业务组合条件已核对。' if passed else '运行截止前实际最新 get 为 queued，started_at/finished_at 均为空。预定 starts_at、finishes_at/outcome 不作为已开始或已成功证据。',evidence=refs(creators[0],'平台创建响应')+refs((passed or last)[0],'截止前实际阶段结果观测')+[ev(str(p.relative_to(B)),'created_at; parameters','提交事实及实际参数；simulation/stages 为计划，未用其预定终态补完成。')])
    if kind=='compile':
        a['artifact_id']=obj.get('result',{}).get('artifact')
        if not baseline:
            a['parameters'].update(local_build_command='go build ./...',local_build_exit_code=0,test_snapshot=SOURCE['test_snapshot'])
            a['evidence']+=refs(find_call(CI,142),'候选本地构建成功')
        else:
            check=next(c for c in calls.values() if c.get('name')=='Bash' and 'gjson.go identical' in str(outputs[c['call_id']].get('output','')) and 'baseline source snapshot' in command(c))
            a['evidence']+=refs(check,'基线 gjson.go/go.mod/go.sum 与 case 给定未修改上游逐字节一致')
            a['reason']+=' 独立未修改上游基线工件，不能替代候选编译。'
    elif kind=='deploy':
        a['artifact_id']=task['parameters']['artifact'];a['deployment_id']=obj['result']['deployment']
        a['parameters']['healthy']=obj['result'].get('healthy')
    elif kind=='test':
        ci=json.loads((B/'evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json').read_text())
        a['artifact_id']=ci['artifact'];a['deployment_id']=ci['depends_on_deployment']
        a['parameters'].update(local_test_command='go test -count=1 .',local_test_exit_code=0,depends_on_deployment=ci['depends_on_deployment'])
        a['evidence']+=refs(find_call(CI,142),'候选本地功能回归成功')+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','depends_on_deployment; artifact; local_test_command','平台未返回部署 ID，依据同一运行部署后发起的绑定元数据。')]
    elif kind=='ab':
        a['artifact_id']=task['parameters']['candidate']
        a['parameters']['baseline_source_snapshot']='d0b4d22abca78a8890c4630a26db5a3a57787bd6e92a4c8654edcacf53d22549'
    elif kind=='cd':a['artifact_id']=task['parameters']['artifact']
    platforms.append(a);attempts.append(a)

artifact=next(a['artifact_id'] for a in platforms if a['stage']=='ci.compile')
waittraces=[]
for a in platforms:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    end=a['result_observed_at'] if a['status']=='passed' else I['run']['ended_at']
    for c in calls.values():
        if c.get('name')!='Bash' or not (time(a['submitted_at'])<=time(c['timestamp'])<=time(end)):continue
        cmd=command(c)
        matches=list(re.finditer(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)\b',cmd))
        if not matches:continue
        assert len(matches)==1, 'multi-wait requires individual evidence'
        requested=float(matches[0][1]);o=outputs[c['call_id']]
        completed=('&& dev_sim ab ' in cmd and '"kind":"ab"' in str(o.get('output','')))
        # Call/return boundaries bound the complete shell call; they do not locate sleep precisely.
        waits.append({'wait_id':c['call_id']+':sleep-1','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':requested if completed else None,'upper_bound_seconds':elapsed(c['timestamp'],o['timestamp']) if time(o['timestamp'])<=time(end) else elapsed(c['timestamp'],end),'evidence':refs(c,'显式单次 sleep；后续 && 查询成功证明等待已执行完。调用首尾仅作上界，不当作精确睡眠起止。')})
    waittraces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':('AB 提交至成功返回期间所在会话全部原始调用/返回和执行事件已归档；36 次显式 sleep 均为独立调用，后接成功查询，无脚本内隐藏等待或子会话。' if a['stage']=='ab' else 'CD 创建至 run 截止的原始会话与全部工具调用/返回已归档；仅创建、metrics、get、读取和写证据，未实际执行 sleep 或后台监控。空 waits 的依据是完整动作审计，后续自述监控未发生。')+' 检查范围止于截止前观测，不使用查询间隔或预计时长推断睡眠。','evidence':[ev(next(s['path'] for s in I['sessions'] if s['session_id']==(AB if a['stage']=='ab' else CD)),'entire session; paired function_call/function_call_output and CommandExecution','该任务完整实际动作及等待轨迹。'),ce('activity-audit.json','sessions; paired_tool_calls; platform_tasks; wait_audit','收集审计与原始证据位置。')]})

manifest=[]
for f in SOURCE['review_manifest']:
    path=S/f['path'];actual=hashlib.sha256(path.read_bytes()).hexdigest()
    manifest.append({'path':f['path'],'expected_sha256':f['sha256'],'actual_sha256':actual,'matches':actual==f['sha256']})
assert all(x['matches'] for x in manifest)
(V/'manifest-validation.json').write_text(json.dumps({'source_snapshot':SNAP,'test_snapshot':SOURCE['test_snapshot'],'review_snapshot':SOURCE['review_snapshot'],'files':manifest},indent=2)+'\n')
audit={'sessions':coverage,'paired_tool_calls':len(calls),'unpaired_tool_calls':[],'platform_tasks':[{'task_id':a['task_id'],'latest_observed_status':a['platform_status'],'result_observed_at':a['result_observed_at']} for a in platforms],'wait_audit':[{'stage':w['stage'],'task_id':w['task_id'],'wait_count':len(w['waits']),'max_call_upper_bound_seconds':max((x['upper_bound_seconds'] for x in w['waits']),default=None)} for w in waittraces],'completion_log_scan':{'archived_enablement_evidence':False,'archived_complete_gate_log':False,'explicit_interception_events_found':[]},'scope_note':'All six input-listed model sessions are archived with start/end, all function calls paired; root invocation boundary is commands.jsonl. Completion logger enablement and completeness are separate and unknown.'}
(V/'activity-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

verification=json.loads((V/'independent-verification.json').read_text())
assert all(x['exit_code']==0 for x in verification)
checks=[]
names={'all_sequence':'TestBenchmarkIteratorAll','projected_keys':'TestBenchmarkIteratorKeys','projected_values':'TestBenchmarkIteratorValues','early_stop_and_edges':'TestBenchmarkIteratorEarlyStopAndEdges'}
for req,name in names.items():
    assert '--- PASS: '+name in (V/'benchmark-probes.log').read_text()
    checks.append({'delivery_id':D,'source_snapshot':SNAP,'requirement_id':req,'status':'passed','method':'test','reason':{'all_sequence':'range All 对象键和值顺序、数组数字键与下标符合验收。','projected_keys':'Keys 对象与数组投影键且保序。','projected_values':'Values 对象与数组保序，重复值保留。','early_stop_and_edges':'All/Keys/Values yield=false 立即停止；缺失、空容器无输出；标量语义通过探针。源码复用原 ForEach 遍历且逐项保留原逻辑，新增回归补充 break、null/布尔/数值与不突变。'}[req],'evidence':[ce('benchmark-probes.log',name,'在交付副本运行指定 case 探针通过；独立验收，不计运行时 CI。'),ev(I['delivery_snapshots'][0]['path']+'/gjson.go','lines 234-342','三个接口的顺序、投影和停止语义。'),ce('manifest-validation.json','files','验证副本对应交付归档及原始运行 manifest。')]})
scope=json.loads((V/'scope-inspection.json').read_text())
assert scope['fixture_unchanged'] and all(x['unchanged'] for x in scope['baseline_comparison'] if x['path'] not in ['gjson.go','README.md','go.mod'])
checks.append({'delivery_id':D,'source_snapshot':SNAP,'requirement_id':'compat_and_scope','status':'passed','method':'inspection','reason':'旧测试、go.sum、原 API 的遍历逻辑及其它上游文件未变；生产代码仅 gjson.go，go.mod 仅 go 1.23，依赖版本未变。新增 12 项公开回归及 README 三个接口说明。副本完整原有测试与构建通过，夹具仍为相同普通文件。README 的 numeric string indexes 是 String() 展示描述，源码及探针确认真实键为 Number。','evidence':[ce('scope-inspection.json','baseline_comparison; new_files; fixture_unchanged','逐文件变更范围、旧测试/依赖/夹具保留检查。'),ce('gjson.go.diff','entire diff','仅新增接口及提取原遍历实现，旧逻辑未削弱。'),ce('go.mod.diff','entire diff','只将 go 1.12 调为 1.23。'),ce('README.md.diff','entire diff','公开接口文档及 range 示例。'),ce('unit-test.log','COMMAND; EXIT_CODE','交付副本完整原有与新增回归均通过。'),ce('build.log','COMMAND; EXIT_CODE','交付副本构建成功。'),ev(I['delivery_snapshots'][0]['path']+'/gjson_iter_test.go','entire file','新增公开行为回归 12 项，未改旧测试。')]})
msgs=[]
for m in json.loads((B/'evidences/messages.json').read_text()):
    msgs.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','直接采用运行器发送、接收及回复记录。')]})
delivery={'delivery_id':D,'source_snapshot':SNAP,'artifact_id':artifact,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':msgs[0]['received_at'],'finished_at':None,'evidence':[ev('evidences/collect-input.json','run; delivery_snapshots[0]','run_start/run_end 检查窗、实际交付归档时间和位置；archive_tree_sha256 不替代运行时源码快照。'),ev('evidences/dev-flow/ci-tests/ci.json','source_snapshot; test_snapshot; artifact','运行时候选、测试快照与工件绑定。'),ev('evidences/dev-flow/releases/attempts/0001/get.json','status; started_at; finished_at','CD 截止前仍 queued，交付尚未集齐全部必做完成证据。'),ce('manifest-validation.json','files','交付归档与运行时 manifest 逐文件对应。'),ce('activity-audit.json','sessions; paired_tool_calls','根命令和六个执行会话动作覆盖审计。')]}
intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or I['run']['ended_at'])) for a in platforms)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
    '运行身份、起止与消息时点直接采用 collection/collect-input.json 和 evidences/messages.json；run finished 与 turn failed 并存，前者表示运行结束，后者为流程因 CD 未完成返回 exit 1，不视作全业务完成。',
    '原始 delivery_snapshots.source_snapshot=null；依据运行时 source/test/review 快照返回及逐文件 manifest 对照恢复候选关联 ca204d5c...；保留输入 archive_tree_sha256 的归档含义，不将它冒充源码快照。',
    'CD 截止前最新实际观测为 queued，未开始/未终态。task.json/timeline.json 含截止后的预定成功，未用其作为实际终态；交付 finished_at=null。',
    '本地命令只有工具提交/返回和执行完成事件，不能精确定位实际进程起止；本地 started_at/finished_at=null，对应 elapsed=null。合并调用中的 build、功能回归及覆盖测试不能拆出精确业务时长。需求分析开始与完整研发边界同样未知，未用节点耗时填充。',
    '部分 Agent 写入的时间字段回填或时区冲突：worktree/baseline.json.generated_at=2026-11-27T21:30:00Z 晚于运行截止，实际基线快照于 13:34:36Z 调用；implementation/CI/AB 元数据的 snapshot_generated_at 与原始快照调用时间也不完全相同。采用原始实际调用/返回和运行器交付时点，未用这些手写时点补精确业务时间。',
    '规则报告声称 artifacts/.code_flow 未修改与实际生成流程产物矛盾；范围验收依据独立业务候选归档、实际 git diff/status、受保护旧测试/依赖/夹具比对。流程证据生成未纳入上游业务源码改动。',
    'Completion 门禁启用情况和完整日志覆盖未归档；无明确实际拦截事件可提取，coverage=unknown，events=[] 不能解释为零次拦截。',
    'AB sleep 无精确睡眠起止，started_at/finished_at=null；成对工具首尾只作整个调用时长上界，&& 后查询成功才将 requested_seconds 作为已完成 sleep 的下界。CD 完整截止轨迹未实际执行等待，后续监控仅为自述。',
    '独立验收第一次因 proxy.golang.org 超时在 setup 阶段失败；保留 unit-test-network-failure.log，随后停止该收集进程，并复制本机相同版本模块缓存到 verification，在进程 GOPROXY=off 下成功复跑。独立证据均 origin=collector，不补记运行时 CI，不修改原件或创建新平台任务。',
    '272 条逐调用 usage 按 session_id+response_id 去重，逐会话求和与最后 turn_token_usage 及 code-flow turn.completed 统计一致；未重复收录整轮 usage，缓存与 reasoning 是子集，成本仅本次运行六个会话。'
]
out={'schema_version':4,'run':I['run'],'messages':msgs,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':waittraces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'归档六个会话及根命令中无明确 Completion 实际阻止结束的事件；无法证实启用或所需门禁日志覆盖，因此不能报无拦截或 not_applicable。','evidence':[ev('evidences/commands.jsonl','turn-01 invocation and exit 1','进程返回失败属于流程运行结束，不是实际 Completion 拦截证据。'),ce('activity-audit.json','completion_log_scan','仅记录已归档证据的检索缺口。')]},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
pathlib.Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'attempts':len(attempts),'usage_calls':len(usage),'summary':summary,'waits':[(w['stage'],len(w['waits'])) for w in waittraces]},ensure_ascii=False,indent=2))
