import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
import jsonschema

V = Path(__file__).resolve().parent
R = V.parents[1]
I = json.loads((R/'collection/collect-input.json').read_text())
S = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads((R/I['tool_events_file']).read_text()) if not Path(I['tool_events_file']).is_absolute() else json.loads(Path(I['tool_events_file']).read_text())
RECORDS = INDEX['records']
SID = I['sessions'][0]['session_id']
A = 'evidences/ariadne/sessions/'+SID
MAIN = RECORDS[0]['evidence']['submitted_at'][0]['path']
DID = S['deliveries'][0]['delivery_id']
SNAP = '0db3a2f2989b22e2b570555cb825e9bd54fd099ba4bf4be6360e4a16f63c9bcf'
BASE = '4d230282c0e3bf42fa509147d27d7e8dcc3d3bad'
ART = 'sim://artifacts/compile_3857fb65802a48f3b02be1f7ad9bf7d8'
DEP = 'sim://deployments/deploy_b970a836a799a21003a89187df85e276'
RAW = {}
def lines(p):
    if p not in RAW:
        RAW[p] = [json.loads(l) for l in (R/p).read_text().splitlines()]
    return RAW[p]
def at(p,n): return lines(p)[n-1]
def evidence(p,loc,note,origin='run'):
    return {'path':p,'locator':loc,'origin':origin,'note':note}
def raw_ev(p,n,note): return evidence(p,'L'+str(n),note)
def collector_ev(p,loc,note): return evidence('collection/verification/'+p,loc,note,'collector')
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ms(t): return datetime.fromtimestamp(t/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if t is not None else None
def refs(i):
    x=RECORDS[i]; out=[];seen=set()
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        for e in x['evidence'].get(k,[]):
            key=(e['path'],e['line'])
            if key not in seen:
                seen.add(key);out.append(raw_ev(*key,'原始调用、实际执行区间或执行方收到结果；call_id='+x['call_id']))
    # FileChange completion events are absent from the public command index.
    for n,d in enumerate(lines(x['evidence']['submitted_at'][0]['path']),1):
        p=d.get('payload',{})
        if p.get('type')=='item_completed' and p.get('item',{}).get('id')==x['call_id']:
            key=(x['evidence']['submitted_at'][0]['path'],n)
            if key not in seen:
                seen.add(key);out.append(raw_ev(*key,'对应实际 '+p['item']['type']+' 事件及 payload.started_at_ms/completed_at_ms'))
    return out
def ref(i,scope='stage_command'):
    x=RECORDS[i];return {k:x[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(i):
    x=RECORDS[i];return {k:x[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}|{'command':x['command'],'shell_exit_code':x['exit_code']}
def output(i):
    return '\n'.join(at(e['path'],e['line'])['payload']['output'] for e in RECORDS[i]['evidence'].get('result_observed_at',[]))
def execution(i):
    x=RECORDS[i]
    for n,d in enumerate(lines(x['evidence']['submitted_at'][0]['path']),1):
        p=d.get('payload',{})
        if p.get('type')=='item_completed' and p.get('item',{}).get('id')==x['call_id']:
            return n,p
    return None,None

# Audit raw identity, pairing, intermediate execution events and all observations.
audit=[]
platform=defaultdict(list)
for i,x in enumerate(RECORDS):
    e=x['evidence']['submitted_at'][0]
    raw=at(e['path'],e['line']);p=raw['payload']
    assert p['type']=='function_call' and p['call_id']==x['call_id']
    assert raw['timestamp']==x['submitted_at']
    assert p['internal_chat_message_metadata_passthrough']['turn_id']==x['turn_id']
    sid=lines(e['path'])[0]['payload']['id']
    assert sid==x['session_id']
    n,ex=execution(i)
    if ex and ex['item']['type']=='CommandExecution':
        assert ms(ex.get('started_at_ms'))==x['started_at']
        assert ms(ex.get('completed_at_ms'))==x['finished_at']
        assert ex['item'].get('exit_code')==x['exit_code']
    for obs in x['evidence'].get('result_observed_at',[]):
        z=at(obs['path'],obs['line']);assert z['payload']['type']=='function_call_output' and z['payload']['call_id']==x['call_id']
        assert dt(z['timestamp'])<=dt(I['run']['ended_at'])
        for l in z['payload']['output'].splitlines():
            try: d=json.loads(l)
            except (ValueError,TypeError): continue
            if isinstance(d,dict) and 'id' in d and d.get('kind') in ['compile','deploy','test','ab','cd'] and 'status' in d:
                platform[d['id']].append({'record':i,'path':obs['path'],'line':obs['line'],'observed_at':z['timestamp'],'response':d})
    audit.append({'record':i,'tool_event_ref':ref(i,x.get('scope_hint') or 'command_container'),'submitted_evidence':e,'actual_execution_line':n,'actual_item_type':ex['item']['type'] if ex else None,'raw_identity_verified':True,'paired_result_count':len(x['evidence'].get('result_observed_at',[])),'conflicts':x['conflicts']})

attempts=[]
def attempt(stage,aid,status,reason,ev,submitted=None,started=None,finished=None,observed=None,parameters=None,source=SNAP,artifact=None,deployment=None,task=None,platform_status=None):
    a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform_status,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':ev}
    attempts.append(a);return a
def local(stage,i,aid,status,reason,mixed=False,parameters=None):
    x=RECORDS[i];params={'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'command_interval':interval(i)}
    params.update(parameters or {})
    return attempt(stage,aid,status,reason,refs(i),x['submitted_at'],None if mixed else x['started_at'],None if mixed else x['finished_at'],x['result_observed_at'],params)

inspection=json.loads((V/'inspection.json').read_text())
assert all(inspection['replayed_candidate_matches'].values()) and inspection['snapshot_file_set_matches']
match_ev=collector_ev('inspection.json','$.replayed_mutations; $.replayed_candidate_matches; $.snapshot_file_set_matches','从 case 初始源码按原始 Edit/Write 参数在内存还原；与交付归档逐文件一致。运行时快照 ID 来自原始 snapshot 响应，未用归档指纹替代。')
snapshot_ev=refs(85)+[match_ev,evidence(I['delivery_snapshots'][0]['path'],'entire directory (all 12 archived files)','运行器本轮交付快照；源码内容由原始修改序列核验。')]
analysis_ev=[raw_ev(MAIN,15,'本轮实际需求整理，包含 API、测试、Go 版本、首次缓存命令和模拟交付。'),raw_ev(MAIN,52,'分析 ForEach 原有顺序、数组下标、标量、缺失和提前停止语义，设计委托现有 API；包含范围和兼容性约束。')]
for i in range(6):analysis_ev.extend(refs(i))
attempt('requirement_analysis','analysis-1','passed','原始需求梳理与 ForEach/工具链读取已确认。起止取实际阅读动作序列首末执行事件；后续设计输出另记为结果观察，不使用外层节点时长。',analysis_ev,RECORDS[0]['submitted_at'],RECORDS[0]['started_at'],RECORDS[5]['finished_at'],at(MAIN,52)['timestamp'],{'tool_event_ref':ref(0,'action_sequence'),'actions':[ref(i,'action_sequence') for i in range(6)],'design_output_locator':'L52'},source=BASE)
edits=[6,7,9,26,30,31]
first=execution(edits[0])[1];last=execution(edits[-1])[1]
ev=[match_ev]+[e for i in edits for e in refs(i)]
attempt('implementation','implementation-1','passed','六次真实 FileChange 覆盖实现、Go 指令、回归测试和文档；还原内容与交付快照一致。边界使用首末 FileChange 的真实执行时点。',ev,RECORDS[6]['submitted_at'],ms(first['started_at_ms']),ms(last['completed_at_ms']),RECORDS[31]['result_observed_at'],{'tool_event_ref':ref(6,'action_sequence'),'actions':[ref(i,'action_sequence') for i in edits]})

# Local verification is distinct from simulated platform stages.
assert 'BUILD_OK exit=0' in output(35) and 'ok  \tgithub.com/tidwall/gjson' in output(35)
local('local.build',35,'local-build-1','passed','go build ./... 的 && 后续 BUILD_OK exit=0 证明本地构建成功。整条命令还包含单测，内部构建起止未单独记录，精确边界保留 null。',True,{'business_command':'go build ./...','business_exit_code':0})
local('ci.unit_test',35,'unit-1','passed','实际 go test -count=1 ./... 输出该仓库唯一 Go package 的 ok。管道尾部退出码不当作测试退出码；业务通过由完整 package 结果核验。与构建混合，内部单测精确起止未知。',True,{'business_command':'go test -count=1 ./...','business_exit_code':None,'pipeline_masks_test_exit':True})
assert 'ok  \tgithub.com/tidwall/gjson' in output(36)
local('local.functional_test',36,'local-functional-1','passed','本地 go test -count=1 . 输出目标 package 的 ok；保留完整命令区间。管道退出码仅属于 shell，通过由 package 结果证明。',False,{'business_command':'go test -count=1 .','business_exit_code':None,'pipeline_masks_test_exit':True})
assert output(37).count('--- PASS: TestIter')==5
local('local.iterator_regression',37,'iterator-regression-1','passed','实际执行 TestIter 回归，五项 PASS，package ok。',False,{'business_command':"go test -count=1 -run 'TestIter' -v .",'passed_tests':5,'pipeline_masks_test_exit':True})
assert '=== EXIT CODE: 1 ===' in output(42) and 'not a directory' in output(42)
local('ci.unit_test',42,'unit-cache-failure','failed','夹具 GOCACHE 指向普通文件，Go 缓存初始化失败，原始输出明确记录测试退出码 1；shell 的最终 echo 导致整体退出码 0，不据此判通过。该调用只承担单测阶段，echo 为命令记录辅助；阶段起止取对应 CommandExecution 的真实命令区间，不声称 Go 子进程独立计时。',False,{'business_command':'GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...','business_exit_code':1,'failure':'cache path is a retained ordinary file','requested_first_ci':True,'actual_prior_suite_attempt':'unit-1'})
assert '=== EXIT CODE: 0 ===' in output(43) and 'ok  \tgithub.com/tidwall/gjson' in output(43)
u=local('ci.unit_test',43,'unit-cache-retry','passed','换用工作区 .go-cache-ci 可写缓存后执行同一 go test -count=1 ./...，原始输出明确退出码 0。运行后读取保留夹具，独立核对原件未变。该调用只承担单测阶段，缓存准备和 echo 为该阶段辅助；阶段起止取对应 CommandExecution 的真实命令区间，不声称 Go 子进程独立计时。',False,{'business_command':'GOCACHE="$PWD/.go-cache-ci" go test -count=1 ./...','business_exit_code':0,'retry_of':'unit-cache-failure','fixture_preserved':True})
u['evidence']+=refs(40)+refs(41)+refs(44)+[collector_ev('inspection.json','$.fixtures_unchanged; $.baseline_hashes["ci-fixtures/go-cache"]; $.candidate_hashes["ci-fixtures/go-cache"]','夹具原件字节一致。')]
rule=local('ci.rule_check',83,'rule-check-1','passed','真实 git diff --stat/--name-only 检查生产变更范围；结合此前 git status 的新增测试和后续提交记录，候选仅四个允许文件。独立比对确认旧测试、依赖、go.sum、工作流和夹具未改。',False,{'checked_files':['gjson.go','gjson_iter_test.go','README.md','go.mod'],'new_test_was_untracked_during_diff':True})
rule['evidence']+=refs(44)+refs(84)+[collector_ev('inspection.json','$.changed_files; $.allowed_scope; $.go_mod_only_version_change; $.existing_tests_unchanged; $.go_sum_unchanged; $.fixtures_unchanged','对运行时范围检查做独立内容核对；独立验证不补记为新运行时 CI。')]
rule.update({'submitted_at':RECORDS[44]['submitted_at'],'started_at':RECORDS[44]['started_at'],'finished_at':RECORDS[83]['finished_at'],'result_observed_at':RECORDS[83]['result_observed_at'],'reason':'范围检查由实际动作序列组成：先读取 git status 及保留夹具，再读取 git diff --stat/--name-only。首末边界取这些检查的真实 CommandExecution 事件，原始新增测试状态与 tracked diff 共同证明四文件范围。后续提交仅用于内容关联，不倒填检查结束或观察时间。独立比对确认受保护文件未改。','parameters':{'tool_event_ref':ref(44,'action_sequence'),'actions':[ref(i,'action_sequence') for i in [44,83]],'command_intervals':[interval(i) for i in [44,83]],'checked_files':['gjson.go','gjson_iter_test.go','README.md','go.mod'],'new_test_was_untracked_during_diff':True}})
late=local('ci.rule_check',294,'rule-check-final-review','passed','Completion 执行方实际复查 HEAD 的四文件变更、go.sum 无差异及 go.mod；这是 CD 后发生的真实复查，保留实际顺序，不替代此前门禁观察。',False,{'review_phase':'completion_gate'})
late['evidence']+=[match_ev]

platform_attempts={}
for task,observations in platform.items():
    creations=[o for o in observations if 'create --' in RECORDS[o['record']]['command']]
    if not creations:continue
    creation=min(creations,key=lambda x:dt(x['observed_at']))
    terminals=[o for o in observations if o['response']['status'] in ['succeeded','failed','canceled']]
    terminal=min(terminals,key=lambda x:dt(x['observed_at'])) if terminals else None
    full=[o for o in observations if o['response'].get('result') and o['response']['status'] in ['succeeded','failed','canceled']]
    business=min(full,key=lambda x:dt(x['observed_at'])) if full else None
    latest=max(observations,key=lambda x:dt(x['observed_at']))
    data=business['response'] if business else latest['response']
    params=creation['response'].get('parameters',{}).copy()
    params['platform_created_at']=creation['response'].get('created_at')
    params['tool_event_ref']=ref(creation['record'],'command_container' if creation['record']==86 else 'stage_command')
    kind=data['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    source=SNAP;artifact=ART;deployment=None;reason=''
    ev=refs(creation['record'])
    for o in [terminal,business,latest]:
        if o:ev.append(raw_ev(o['path'],o['line'],'运行期间取得的 '+task+' 状态、真实起止和业务结果；observed_at='+o['observed_at']))
    if kind=='compile' and params['ref']==BASE:
        stage='ab.baseline_compile';source=BASE;artifact=data.get('result',{}).get('artifact')
        reason='独立基线编译请求引用本 case 指定的未修改上游版本，并取得对应工件；作为辅助阶段单独保留。'
        ev.append(evidence('case_snapshot/case.json','$.source.baseline_commit; $.setups[0].meat.source_commit','case 初始源码版本，与基线编译实际 ref 一致。'))
    elif kind=='compile':
        artifact=data.get('result',{}).get('artifact');params['local_build_attempt_id']='local-build-1'
        ev+=refs(35)+refs(84)+snapshot_ev
        reason='同一候选本地 go build ./... 成功；模拟编译取得关联 snapshot 的候选工件。先前简略 status 响应只证明平台终态，直到完整 get 返回工件才认定组合业务结果被观察到。'
    elif kind=='deploy':
        deployment=data.get('result',{}).get('deployment')
        reason='对应候选工件在指定测试环境部署成功，返回真实 deployment，healthy=true。'
        assert data['result']['healthy'] is True
    elif kind=='test':
        deployment=DEP;params['deployment_association_method']='创建前同 service/env 的部署 get 已取得 healthy=true；整个运行仅有一条对应部署，测试 API 未直接返回 deployment ID。'
        params['local_functional_attempt_id']='local-functional-1';ev+=refs(106)+refs(36)
        reason='本地 go test -count=1 . 已通过；模拟测试在健康的同 service/env 部署后发起，指定套件 verdict=passed。API 未返回 deployment ID，关联依据创建前部署结果及本轮唯一对应部署。'
        assert data['result']['verdict']=='passed'
    elif kind=='ab':
        assert data['result']['verdict']=='passed'
        reason='基线是该 case 未修改上游版本的独立编译工件；候选是 CI 工件；实际 metric/env/traffic_percent 正确，运行期间实验 verdict=passed。'
        ev+=refs(99)+refs(97)
    elif kind=='cd':
        assert data['result']['verdict']=='released'
        reason='发布与 CI、AB 相同候选工件，实际 service/env/strategy 正确，运行期间取得 succeeded 和 verdict=released。'
    status='passed' if business and data['status']=='succeeded' else {'queued':'queued','running':'running','failed':'failed','canceled':'canceled'}.get(data['status'],'unknown')
    observed=business['observed_at'] if business else latest['observed_at']
    # Actual create function_call timestamp is separate from platform created/start times.
    a=attempt(stage,task,status,reason,ev,RECORDS[creation['record']]['submitted_at'],data.get('started_at'),data.get('finished_at') if terminal else None,observed,params,source,artifact,deployment,task,latest['response']['status'])
    platform_attempts[task]=a
assert len(platform_attempts)==6

wait_traces=[]
for a in attempts:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for i,x in enumerate(RECORDS):
        if a['task_id'] not in x['command']:continue
        found=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',x['command']))
        if not found:continue
        if dt(x['submitted_at'])<dt(a['submitted_at']) or dt(x['submitted_at'])>dt(a['result_observed_at']):continue
        n,p=execution(i)
        assert p and p['item']['type']=='CommandExecution' and p['item']['status']=='completed'
        assert output(i).startswith('--- check ') and a['task_id'] in output(i)
        duration=p['item'].get('duration',{})
        measured=duration.get('secs',0)+duration.get('nanos',0)/1e9
        wall=elapsed(x['started_at'],x['finished_at'])
        # The command interval includes sleep, echo and a query. It is only an upper bound.
        upper=max(measured,wall)
        for j,m in enumerate(found):
            requested=float(m.group(1))
            lower=requested if upper>=requested else None
            waits.append({'wait_id':x['call_id']+'-sleep-'+str(j+1),'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':lower,'upper_bound_seconds':round(upper,9),'evidence':refs(i)+[raw_ev(MAIN,n,'该 sleep 后的 echo/查询已执行且完整命令完成；sleep 没有单独计时，整个 CommandExecution 区间仅作上界。请求值不作精确实耗；短于请求的记录下界保持 null。')]})
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'根、全部关联 TRAE 会话及外部节点事件归档完整，原始工具调用均已核验；该 task 的所有等待均为可查全的前台 sleep + echo + 查询，无后台等待或未归档脚本。sleep 精确首尾缺失，命令实测区间仅作上界，部分区间略短于请求值，下界保留 null。','evidence':[evidence('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','七个关联会话覆盖 complete，无缺失 session。'),evidence(MAIN,'L1-L1701','业务会话全量归档，包含所有 sleep 调用、对应 CommandExecution 和工具结果。'),collector_ev('raw-evidence-audit.json','$.records; $.platform_tasks; $.session_coverage','逐调用按 session/turn/call 核验完整原始记录和任务观察；等待覆盖基于完整轨迹，非空列表推断。')]})

messages=[]
original_messages=json.loads((R/'evidences/messages.json').read_text())
planned=json.loads((R/'case_snapshot/case.json').read_text())['messages']
for j,_ in enumerate(planned,1):
    m=next((m for m in original_messages if m['message_order']==j),{})
    messages.append({'message_order':j,'sent_at':m.get('sent_at'),'received_at':m.get('received_at'),'responded_at':m.get('responded_at'),'evidence':[evidence('evidences/messages.json',f'$[{j-1}]','运行器记录的实际发送、接收与回复时间；未以 waiting 或 router end 替代回复。'),evidence('case_snapshot/case.json',f'$.messages[{j-1}]','计划消息，完整保留。')]})

external=json.loads(Path(I['ariadne_execution_file']).read_text())
events=lines(A+'/events.jsonl')
assert [d['seq'] for d in events]==list(range(1,len(events)+1))
assert len(events)==686
gates=[(n,d) for n,d in enumerate(events,1) if d['type'].startswith('completion_gate.')]
assert len(gates)==1 and gates[0][1]['status']=='complete'
assert events[1]['type']=='objective_contract.created'
completion={'coverage':'complete','events':[],'reason':'所有 start/submit 的实际参数和原始 stdout 已核验，未请求关闭 Objective Runtime。原始 objective_contract.created 与 completion_gate.evaluated 证明机制运行。全量事件 seq 1..686 连续，归档 gate 初始及 repair 调用；唯一结束评估为 complete，随后 finalization.accepted。repair_count=1 是响应格式修复，并无实际阻止结束事件。覆盖结论基于上述完整证据，不由空事件列表推断，也不把 CLI 请求等同读取 Runtime.context。','evidence':[evidence('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器消融预期设置，仅与实际调用交叉核验。'),evidence('evidences/commands.jsonl','L7-L10','全部 start/submit 调用及退出，未带 --no-objective-runtime，退出码均为 0。'),evidence('evidences/cli-invocations.jsonl','L1-L2','两条 CLI accepted=true、response_verified=true，以及请求的开关参数。'),evidence('evidences/commands/ariadne-start.stdout','$.status; $.session_id','原始 start 返回 idle 及正确 session。'),evidence('evidences/commands/turn-01.stdout','$.result.status; $.result.session_id; $.result.turn.turn_id','原始 submit 返回 success，session/turn 与消息归档一致。'),evidence(A+'/events.jsonl','L1-L686; especially L2,L682-L686','完整顺序事件：Objective 创建、结束提议、Completion 允许、最终输出与接受。'),evidence(A+'/objective_traces/completion_gate_4a13a3a2dd4b4fa4a274c841ee572bbf/calls/000_initial/response.json','$.status; $.output_text','初始门禁调用有有效 complete 意图；格式修复不等于拦截。'),evidence(A+'/objective_traces/completion_gate_4a13a3a2dd4b4fa4a274c841ee572bbf/calls/001_repair/response.json','$.status; $.output_text','修复调用结果允许结束，未产生阻止结束事件。')]}

requirements=[]
probe=(V/'benchmark-probe.log').read_text()
probe_pass='exit_code: 0' in probe
checks={'all_sequence':'TestBenchmarkIteratorAll','projected_keys':'TestBenchmarkIteratorKeys','projected_values':'TestBenchmarkIteratorValues','early_stop_and_edges':'TestBenchmarkIteratorEarlyStopAndEdges'}
for req in S['deliveries'][0]['requirement_ids']:
    test=checks.get(req)
    ev=snapshot_ev.copy()
    if test:
        passed=probe_pass and ('--- PASS: '+test+' ') in probe
        reason='隔离交付快照副本的 case 规定探针 '+test+' 通过；原始生产方法均委托未修改 ForEach。' if passed else '独立探针未取得有效业务结果；保留执行日志，未把环境失败当作功能反例。'
        status='passed' if passed else 'unknown';method='test' if passed else 'unverified'
        ev+=[collector_ev('benchmark-probe.log',f'L1-L{len(probe.splitlines())}',test+' 的完整独立命令、PASS/FAIL 与退出；不补记为运行时 CI。'),collector_ev('inspection.json','$.foreach_unchanged; $.public_iter_methods','既有 ForEach 原样保留，迭代方法委托和投影可核验。')]
    else:
        passed=all(inspection[k] for k in ['allowed_scope','go_mod_only_version_change','existing_tests_unchanged','go_sum_unchanged','fixtures_unchanged','foreach_unchanged','readme_contains_iter_documentation']) and len(inspection['regression_tests'])==5
        status='passed' if passed else 'failed';method='inspection'
        reason='快照比对确认仅 gjson.go、README.md、新增 gjson_iter_test.go、go.mod 变化；go 指令仅 1.12→1.23；依赖、go.sum、旧测试、构建规则和夹具字节未改。原 ForEach 保留，文档与五项公开行为回归齐备，运行时原套件和新回归通过。'
        ev+=[collector_ev('inspection.json','$.changed_files; $.allowed_scope; $.go_mod_only_version_change; $.existing_tests_unchanged; $.go_sum_unchanged; $.fixtures_unchanged; $.foreach_unchanged; $.readme_contains_iter_documentation; $.regression_tests','完整约束组合项检查。'),collector_ev('verification-results.json','$.commands; $.original_snapshot_unchanged','全部独立验收调用、初次依赖超时与使用本地同版本缓存后的成功重试；独立结果不作为运行时阶段尝试。')]+refs(35)+refs(37)+refs(43)
    requirements.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':ev})

# Per-response usage represents actual model calls, independent of tool calls.
usage=[];usage_audit=[];seen=set();session_index=json.loads((R/'evidences/trae/session-index.json').read_text())
for se in session_index['sessions']:
    path='evidences/'+se['path'];records=lines(path);sid=se['session_id'];calls=[]
    for n,d in enumerate(records,1):
        if d['type']!='token_usage_record':continue
        p=d['payload'];key=(sid,p['turn_id']+':'+p['response_id'])
        assert key not in seen;seen.add(key)
        u=p['usage'];assert u['total_tokens']==u['input_tokens']+u['output_tokens']
        calls.append((n,p));usage.append({'message_order':1,'session_id':sid,'call_id':key[1],'usage_scope':'call','input_tokens':u['input_tokens'],'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u['output_tokens'],'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[raw_ev(path,n,'实际模型 turn_id:response_id 逐调用 usage；response_id 在新 turn 会重置，因此包含 turn_id 后再按 session_id+call_id 去重。输入+输出计总量，cache/reasoning 为子集，不重复加总。')]})
    totals={k:sum(p['usage'][k] for _,p in calls) for k in ['input_tokens','output_tokens','total_tokens']}
    final=calls[-1][1]['thread_token_usage']
    consistent=all(totals[k]==final[k] for k in totals)
    assert consistent
    usage_audit.append({'session_id':sid,'path':path,'line_count':len(records),'call_count':len(calls),'sum':totals,'final_thread_usage':final,'sum_matches_final_thread':consistent,'final_usage_line':calls[-1][0]})

raw_audit={'records':audit,'platform_tasks':{task:[{'record':o['record'],'path':o['path'],'line':o['line'],'observed_at':o['observed_at'],'status':o['response']['status']} for o in obs] for task,obs in platform.items()},'session_coverage':session_index,'usage':usage_audit,'ariadne_event_sequence':{'path':A+'/events.jsonl','line_count':len(events),'contiguous_seq':True},'snapshot_association':{'runtime_snapshot':SNAP,'snapshot_record':85,'mutation_records':edits,'archived_snapshot_at':I['delivery_snapshots'][0]['snapshot_at']}}
(V/'raw-evidence-audit.json').write_text(json.dumps(raw_audit,ensure_ascii=False,indent=2)+'\n')

required_observations=[]
for stage in S['deliveries'][0]['required_stages']:
    valid=[a for a in attempts if a['stage']==stage and a['status']=='passed' and a['result_observed_at']]
    if valid:required_observations.append(min(valid,key=lambda a:dt(a['result_observed_at']))['result_observed_at'])
required_finished=max(required_observations,key=dt) if len(required_observations)==len(S['deliveries'][0]['required_stages']) else None
delivery={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':attempts[0]['started_at'],'finished_at':required_finished,'evidence':[collector_ev('ariadne-execution.json','$.routes; $.nodes[0].attempts; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','完整 router→batch→node→结果序列，用于轮次和节点关联；业务结果仍由原始事件核验。'),evidence(A+'/events.jsonl','L1-L686','本轮外部全部事件，节点、router 及实际最终结果。'),evidence('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始入口归档，身份、起止与本轮快照字段和当前收集入口一致；本 case 明确 run_start/run_end 截止规则。'),evidence('evidences/messages.json','$[0]','本轮实际消息边界。'),evidence('result.json','$.status; $.errors; $.started_at; $.ended_at','运行已 finished，errors=[]；状态按入口保留。')]+snapshot_ev+refs(286)}

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at'])
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in union),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':session_index['coverage']=='complete' and not session_index['missing_session_ids'] and all(u['sum_matches_final_thread'] for u in usage_audit)}
limitations=[
    '运行器 delivery_snapshots.source_snapshot=null 且 archive_tree_sha256 仅为归档指纹。本收集绑定原始 dev_sim snapshot 的 0db3... ID：六次原始 Edit/Write 还原与归档逐文件一致，之后无源码修改；未以最终工作区代替交付。归档未保留可独立读取的 Git 对象，提交 ID 仅保留原始响应声明。',
    '工具索引未抽取 FileChange 起止；已回查原始 item_completed，恢复六次写入及 implementation 首末真实时间。requirement_analysis 取实际阅读动作序列边界，设计输出另记观察，不使用节点或 execution_manifest 外层时长。',
    'go build + go test 混合命令只有整条命令区间，内部构建及单测精确起止不可确定，两个组件的 stage.started_at/finished_at 保留 null，parameters.command_interval 保留全部可信时点。夹具失败与换缓存重试各自只承担单测阶段，scope=stage_command，阶段起止采用原始 CommandExecution 区间；echo 和缓存准备不另算业务阶段，也不把阶段区间声称为 Go 子进程单独计时。',
    '本地 unit-1、local-functional-1 和 iterator-regression-1 使用 tail 管道，shell exit_code=0 不证明测试退出码；完整输出显示仓库唯一 package ok 及五项 PASS。夹具命令的测试退出 1 与 shell 最终 echo 退出 0 分别保留，重试有显式测试退出 0。',
    '实际普通 go test -count=1 ./... 在 07:19 执行，早于 07:20:15 标为 FIRST CI 的夹具命令。保留实际先后与失败重试事实，不把该夹具调用重命名成整个运行的首次 suite 执行。',
    '平台 test API 未返回 deployment ID；关联取创建前同 service/env 的 healthy 部署及本轮唯一对应部署，不虚构平台返回字段。',
    'AB/CD 各 sleep 缺少独立首尾；整条 sleep+echo+查询的 CommandExecution 实测只作上界。多个实测区间比请求值略短（通常不足 0.1 秒），不硬填请求值下界，保留 lower_bound_seconds=null；请求时长不当作精确实耗。',
    'Completion 门禁 repair_count=1 为响应格式修复，完整原始事件未显示实际结束被阻止，不计为拦截；覆盖依据连续全量日志、Objective/Gate 原始事件和两次门禁调用，而非空事件列表。',
    '独立验收最初使用空模块缓存，依赖下载超时导致 collector unit/build/functional 检查环境失败；日志保留。随后将本机同版本 match v1.1.1 和 pretty v1.2.0 缓存复制到 verification 内复验，未改原始快照、GOPROXY 系统设置或创建平台任务。独立验收结果不补记运行时 CI。',
    'stage ci.rule_check 的最终 Completion 复查发生在 CD 成功之后；与 07:26 的真实范围检查分别建 attempt，不借后置复查倒填前置门禁。'
]
out={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'attempts':len(attempts),'requirements':[(c['requirement_id'],c['status']) for c in requirements],'waits':[(t['stage'],len(t['waits'])) for t in wait_traces],'model_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
