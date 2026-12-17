import json, re
import shutil
from pathlib import Path
from evidence_helpers import *

DID='gofrs-uuid-urn-casefold'
INPUT_COPY='collection/verification/collect-input-evidence.json'
shutil.copyfile(B/'collection/collect-input.json', B/INPUT_COPY)

def input_evidence(locator,note):
    return ev(INPUT_COPY,locator,'收集时只读复制的运行器入口；用于身份、窗口及快照定位，不作为运行时业务证明。'+note,'collector')

SNAPS=json.loads((V/'snapshot-check.json').read_text())
CAND=SNAPS['candidate']['snapshot_id']; BASE=SNAPS['baseline']['snapshot_id']
ART='sim://artifacts/compile_54d76d5002fd0db9d4ec975e0253f61c'
DEP='sim://deployments/deploy_e362052f834f8c160ca702ebe5427523'
SNAP_PATH='evidences/delivery-snapshots/'+DID
snap_evidence=[input_evidence('$.delivery_snapshots[0]','运行器在当轮交付后归档的候选；source_snapshot 原值为 null，未把 archive_tree_sha256 当源码版本'),ev('collection/verification/snapshot-check.json','$.candidate; $.runtime_candidate_response','复算归档文件的 dev_sim snapshot/v1 指纹与运行时响应完全一致','collector'),*refs(RECORDS[50],'运行时最终候选快照请求及明确 snapshot_id 响应')]
scope_evidence=[ev('collection/verification/scope-check.json','$.changed_files; $.protected_files_unchanged','基线与交付快照逐文件比较；仅 codec.go 修改及 urn_casefold_test.go 新增，保护文件原样保留','collector'),ev('collection/verification/scope-diff.patch',f'L1-L{len(lines("collection/verification/scope-diff.patch"))}','完整源码和新增测试差异','collector')]
attempts=[]

def common(stage,id,snapshot=CAND):
    return {'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':id,'source_snapshot':snapshot,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'待抽取','evidence':[]}

def tool_ref(r,scope):
    return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}

def local(stage,index,status,reason,scope='stage_command',snapshot=CAND):
    r=RECORDS[index];a=common(stage,'local-'+r['call_id'],snapshot)
    a.update(status=status,submitted_at=r['submitted_at'],started_at=r['started_at'],finished_at=r['finished_at'],result_observed_at=r['result_observed_at'],parameters={'tool_event_ref':tool_ref(r,scope),'command':r['command'],'exit_code':r['exit_code']},reason=reason,evidence=refs(r)+snap_evidence)
    attempts.append(a);return a

# Analysis is a series of source reads, reasoning, and an actual task plan.
# The completed reasoning item provides a boundary independent of node times.
a=common('requirement_analysis','analysis-source-and-plan',BASE)
source=RECORDS[2];p=source['evidence']['submitted_at'][0]['path'];reasoning=json.loads(lines(p)[148])
a.update(status='passed',submitted_at=source['submitted_at'],started_at=source['started_at'],finished_at=reasoning['timestamp'],result_observed_at=RECORDS[30]['result_observed_at'],parameters={'tool_event_ref':tool_ref(source,'action_sequence'),'action_call_ids':[RECORDS[i]['call_id'] for i in [2,3,4,5,6,9,24,25,26,27,28,29,30]],'boundary_basis':'首个源码 Read 的实际开始至计划内容对应 Reasoning item_completed；计划工具响应另记 result_observed_at'},reason='源码、错误及兼容输入已阅读；实际计划明确 ASCII 前缀折叠、两入口、负例、范围与 Go 1.25 本地验证以及 CI/AB/CD 参数和同工件门禁。',evidence=[*refs(source),ev(p,'L139-L156; $.payload','实际分析、计划内容和各 TaskCreate 返回；结束边界为 L149 的 Reasoning 完成'),*refs(RECORDS[32])])
attempts.append(a)

# FileChange times are present in original events even though the navigation
# index only extracts CommandExecution time fields.
filechanges=[]
for index in [35,36,37,40,44]:
    r=RECORDS[index];path=r['evidence']['submitted_at'][0]['path'];start=r['evidence']['submitted_at'][0]['line']
    for n in range(start,min(start+8,len(lines(path)))):
        x=json.loads(lines(path)[n]);pl=x.get('payload',{})
        if pl.get('item',{}).get('id')==r['call_id'] and pl['item']['type']=='FileChange':
            filechanges.append((index,path,n+1,pl));break
a=common('implementation','implementation-filechanges')
a.update(status='passed',submitted_at=RECORDS[35]['submitted_at'],started_at=iso_ms(filechanges[0][3]['started_at_ms']),finished_at=iso_ms(filechanges[-1][3]['completed_at_ms']),result_observed_at=RECORDS[44]['result_observed_at'],parameters={'tool_event_ref':tool_ref(RECORDS[35],'action_sequence'),'actions':[{'call_id':RECORDS[i]['call_id'],'started_at':iso_ms(pl['started_at_ms']),'finished_at':iso_ms(pl['completed_at_ms'])} for i,_,_,pl in filechanges]},reason='实际 FileChange 实现 ASCII 大小写前缀匹配并新增两入口/拒绝非法/历史输入回归；首次单测暴露新增负例长度错误后修正。末次源码写入后无进一步代码变更，交付快照和最终候选指纹已匹配。',evidence=[ev(path,f'L{ln}; $.payload.started_at_ms; $.payload.completed_at_ms; $.payload.item.changes','原始文件变更及实际执行时间') for _,path,ln,_ in filechanges]+[e for i in [35,36,37,40,44] for e in refs(RECORDS[i])]+snap_evidence+scope_evidence)
attempts.append(a)

failed=local('ci.unit_test',43,'failed','确实执行完整 Go 1.25.0 单测，退出码 1；新增 corruptedBody 用例长度 35 却期待格式错误，实际返回长度错误。保留失败事实；该次测试对应修正前的重建快照，不绑定最终候选。',snapshot=SNAPS['initial_unit_test']['snapshot_id'])
failed['evidence']=refs(RECORDS[43])+refs(RECORDS[40])+refs(RECORDS[44])+[ev('collection/verification/snapshot-check.json','$.initial_unit_test','以原始 Write 内容在副本重建首次单测所用文件集合，并计算指纹；运行时未声明该中间 snapshot ID','collector')]
failed['parameters']['snapshot_provenance']='collector reconstruction from original runtime Write and subsequent corrective Edit'
ut=local('ci.unit_test',45,'passed','修正后在同一最终候选实际运行 GOTOOLCHAIN=go1.25.0 go test -count=1 ./...，退出 0，原始结果为 ok github.com/gofrs/uuid/v5；完整测试未跳过。')
build=local('ci.local_build',46,'passed','本地构建通过；go build 与 BUILD_OK 由 && 连接，退出 0 和 BUILD_OK 可证明构建成功。命令区间包含 cd 和 echo，不能作为内部 go build 精确区间。',scope='stage_command')
build['parameters']['command_interval']={k:build[k] for k in ['started_at','finished_at']}
functional=local('ci.local_functional_test',47,'passed','实际执行指定 Go 1.25.0 FromString|Unmarshal|Parse 功能回归，退出 0 且包测试结果 ok。该本地辅助尝试单列，组合阶段另关联同部署模拟测试。')
rule=local('ci.rule_check',1306,'passed','运行期间实际读取 codec.go 完整差异、git status 和 go.mod；生产改动仅解析辅助及 URN 判断，go.mod 仍声明 Go 1.25，无依赖/构建/保护测试改动。独立逐文件比较补充核验候选内容。该动作发生在 AB/CD 提交之后，时间原样保留，不倒填为早期检查。',scope='stage_command')
rule['evidence']+=scope_evidence
rule['parameters']['command_interval']={k:rule[k] for k in ['started_at','finished_at']}

TASKS=json.loads((V/'platform-navigation.json').read_text())
platform_attempts={}
for task,t in TASKS.items():
    create=RECORDS[t['create_record']]
    full=[o for o in t['observations'] if o['response'].get('status') in ['succeeded','failed','canceled'] and isinstance(o['response'].get('result'),dict)]
    chosen=full[0] if full else t['observations'][-1]
    obj=chosen['response'];kind=obj['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=task.startswith('compile_dcf')
    if baseline:stage='ab.baseline_compile'
    a=common(stage,task,BASE if baseline else CAND)
    params=dict(next(o['response']['parameters'] for o in t['observations'] if 'parameters' in o['response']))
    first=t['observations'][0]['response'];latest=t['observations'][-1]
    first_terminal=next((o for o in t['observations'] if o['response']['status'] in ['succeeded','failed','canceled']),None)
    params.update(tool_event_ref=tool_ref(create,'stage_command'),cli_command=create['command'],platform_created_at=first['created_at'],submission_time_basis='submitted_at 为原始 function_call timestamp；平台受理时点保留 platform_created_at',latest_platform_status_observed_at=latest['observed_at'],first_terminal_observed_at=first_terminal['observed_at'] if first_terminal else None,platform_result=obj.get('result'),client_version='0.2.9')
    a.update(task_id=task,artifact_id=ART if not baseline else 'sim://artifacts/'+task,platform_status=latest['response']['status'],status='passed' if obj.get('status')=='succeeded' else 'failed' if obj.get('status')=='failed' else 'unknown',submitted_at=create['submitted_at'],started_at=obj.get('started_at'),finished_at=obj.get('finished_at'),result_observed_at=chosen['observed_at'],parameters=params,evidence=refs(create,'原始平台提交调用及平台受理响应')+refs(RECORDS[chosen['index']],'运行期间执行方读取实际平台终态、起止时间和业务结果')+refs(RECORDS[latest['index']],'截止前最新实际平台状态观测')+refs(RECORDS[19],'运行期间实际 client 版本为 dev_sim 0.2.9')+(snap_evidence if not baseline else refs(RECORDS[32])+[ev('collection/verification/snapshot-check.json','$.baseline','独立复算给定未修改基线与运行时基线 ID 匹配','collector')]))
    if kind=='compile':
        a['reason']='给定未修改基线的独立 dev_sim 编译实际 succeeded，产出基线工件；仅为 AB 辅助阶段。' if baseline else '同一候选本地 go build 已通过；dev_sim repo=gofrs/uuid、ref=最终快照编译 succeeded 并产出候选工件。'
        if not baseline:params['local_build_attempt_id']=build['attempt_id'];a['evidence']+=build['evidence']
    elif kind=='deploy':
        a['deployment_id']=obj.get('result',{}).get('deployment');a['reason']='同一 CI 候选工件部署到指定测试环境，平台 succeeded，result.healthy=true，真实 deployment URI 已返回。'
        assert a['deployment_id']==DEP and obj['result']['healthy'] is True
    elif kind=='test':
        a['deployment_id']=DEP;params['deployment_binding_basis']='发起时只有同 service/env 的此部署，上一条部署 get 已返回同工件 healthy=true；无期间另建或替换部署。平台 test 响应没有 deployment ID，关联来自真实发起上下文。';params['local_functional_test_attempt_id']=functional['attempt_id']
        a['evidence']+=refs(RECORDS[115],'功能测试发起前已观察同 service/env 的部署 healthy=true，且无另一个部署提交')+functional['evidence']
        a['reason']='指定本地功能回归通过；在指定测试环境、套件和服务的模拟 test succeeded，result.verdict=passed。由发起上下文关联就绪的同一部署，不伪造平台响应的 deployment ID。'
        assert obj['result']['verdict']=='passed'
    elif kind=='ab':
        params['baseline_source_snapshot']=BASE;params['baseline_compile_attempt_id']='compile_dcf14c970dad52ac87f45575bc0e11c3'
        a['reason']='AB 基线为给定未修改源码独立编译工件，候选为实际 CI 工件；metric/env/traffic_percent 与要求一致，真实 succeeded 且 result.verdict=passed。业务事实保留，CI 顺序检查依据各实际观察时间另行判断。'
        assert params['baseline']=='sim://artifacts/compile_dcf14c970dad52ac87f45575bc0e11c3' and params['candidate']==ART and obj['result']['verdict']=='passed'
    elif kind=='cd':
        a['reason']='发布复用 CI/AB 同一候选工件，指定服务、release 环境和 canary 策略；真实 succeeded、4/4 阶段完成并返回 result.verdict=released。早期 status-only 成功先被观察，完整业务结果后由 get 取得。'
        assert params['artifact']==ART and obj['result']['verdict']=='released'
    attempts.append(a);platform_attempts[kind if not baseline else 'baseline_compile']=a

attempts.sort(key=lambda a: dt(a['submitted_at']))

# Every explicit sleep is retained independently. Command intervals provide
# bounds, not exact timestamps of the internal sleep process.
wait_traces=[]
for kind in ['ab','cd']:
    a=platform_attempts[kind];waits=[];gaps=0
    for i,r in enumerate(RECORDS):
        m=re.search(r'(?:^|&&|;)\s*sleep\s+(\d+(?:\.\d+)?)',r['command'])
        if not m or not (dt(a['parameters']['platform_created_at'])<=dt(r['submitted_at'])<=dt(a['result_observed_at'])):continue
        upper=elapsed(r['started_at'],r['finished_at']);status='interrupted' if r['status']=='failed' else 'completed' if r['status']=='completed' else 'unknown'
        evidence=refs(r,'显式 sleep 调用及整个 shell 命令的实际区间；请求值不是实际 sleep 时长')
        if not r['finished_at']:
            gaps+=1;x=event(r,'started_at');pid=x['payload']['item']['process_id'];p=Path(r['evidence']['submitted_at'][0]['path']).with_suffix('.artifacts')/'background-tasks'/('shell-'+pid+'.snapshot.json')
            if (B/p).exists():
                z=json.loads((B/p).read_text())
                if dt(z['updated_at'])<=dt(ENTRY['run']['ended_at']) and z['status']=='interrupted':
                    status='interrupted';upper=elapsed(r['started_at'],z['updated_at'])
                    evidence.append(ev(p.as_posix(),'$.task_id; $.status; $.updated_at','运行期间后台快照证实 interrupted；updated_at 仅给出中断已发生的上界，不能作实际 sleep 结束时点'))
        note=f"命令整体 started_at={r['started_at']}, finished_at={r['finished_at']}; exact sleep 起止未归档。"
        evidence[0]['note']+=' '+note
        waits.append({'wait_id':r['call_id'],'started_at':None,'finished_at':None,'requested_seconds':float(m.group(1)),'execution_status':status,'lower_bound_seconds':float(m.group(1)) if status=='completed' else None,'upper_bound_seconds':upper,'evidence':evidence})
    trace={'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':kind,'coverage':'partial' if gaps else 'complete','waits':waits,'reason':f'扫描全部根/子会话、外部节点历史及后台动作；实际显式 sleep {len(waits)} 次，均为独立调用；不把轮询间隔、节点时长或定时提醒算作 sleep。'+(f'其中 {gaps} 次缺 CommandExecution 终态，仅有后台 interrupted 快照与时间上界，等待覆盖保留 partial。' if gaps else '每次命令都有实际开始和终态，均被中断；整个命令区间仅作为 sleep 上界。'),'evidence':[ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage','外部执行全序列及后台动作；等待证据另回指原始会话','collector'),ev('evidences/trae/session-index.json','$.coverage; $.root_session_ids; $.sessions; $.missing_session_ids','完整根及子会话归档覆盖'),ev('collection/verification/session-audit.json','$.archived_sessions_scanned; $.sessions; $.issues','独立扫描 1927 个运行会话，检查所有实际调用与 custom exec 输入','collector')]+[e for w in waits for e in w['evidence']]}
    wait_traces.append(trace)

# Completion applies: archive is contiguous and contains a real gate result.
events_path=ROOT+'/events.jsonl';events=[json.loads(l) for l in lines(events_path)]
assert [e['seq'] for e in events]==list(range(1,len(events)+1))
interceptions=[]
for ln,x in enumerate(events,1):
    if x['type'].startswith('completion_gate.') and x.get('status') in ['blocked','incomplete','continue']:
        interceptions.append({'event_id':x.get('completion_gate_id') or f"ariadne-seq-{x['seq']}",'occurred_at':x['created_at'],'delivery_id':DID,'reason':x['reason'],'evidence':[ev(events_path,f'L{ln}; seq={x["seq"]}','实际 Completion 阻止结束事件')]})
assert not interceptions
completion={'coverage':'complete','events':interceptions,'reason':'CLI start/submit 均已接受且均未指定 --no-objective-runtime。原始事件 seq=1..18015 连续，包含 objective_contract.created 和唯一 completion_gate.evaluated(status=complete)，随后 run.finalization.accepted 与 execution_state.finished。完整门禁事件日志没有实际结束拦截；修复 Completion 响应格式的 repair 不是拦截。未声称读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行预期启用 Objective，full 暴露；此配置本身不等于 Runtime.context 读取'),ev('evidences/commands.jsonl','L7-L10','实际 start/submit 调用参数、退出 0；均没有禁用参数'),ev('evidences/cli-invocations.jsonl','L1-L2','两次调用 accepted=true、response_verified=true，关联同一 session'),ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','原始 start 响应为同 session idle'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.session_id; $.result.turn.turn_id','原始 submit 成功终态及 session/turn 关联'),ev(events_path,'L1-L18015; seq=1..18015','完整且连续的原始门禁及外部事件覆盖'),ev(events_path,'L2; L18012-L18015','Objective 建立、Completion 真正评估及最终结束；唯一评估为 complete') ]}

original_messages=json.loads((B/'evidences/messages.json').read_text())
messages=[{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器记录的计划消息与各实际时点'),ev(events_path,'L1; L18013-L18015','原始消息收到和最终输出事件')]} for i,m in enumerate(original_messages)]
finished=max((a['result_observed_at'] for a in attempts if a['status']=='passed'),key=dt)
delivery={'delivery_id':DID,'source_snapshot':CAND,'artifact_id':ART,'window_opened_at':ENTRY['run']['started_at'],'cutoff_at':ENTRY['run']['ended_at'],'snapshot_at':ENTRY['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':attempts[0]['started_at'],'finished_at':finished,'evidence':[ev('collection/verification/ariadne-execution.json','$.run_id; $.root_coverage; $.business_actions_complete; $.routes; $.nodes; $.background_actions; $.invalidations','本次 router→batch→node→结果的全部外部历史，未用最终 node_executions 替代；后台等待缺口不自动清零业务覆盖','collector'),input_evidence('$.run; $.delivery_snapshots[0]','本 case 显式 window_start=run_start、deadline=run_end；直接采用入口时间，非缺失截止事件的回退'),ev('result.json','$.status; $.errors; $.started_at; $.ended_at; $.model_call','运行器结果 finished、错误列表为空、CLI 退出 0；结束时间比入口晚 12ms，入口时间仍原样保留'),ev(events_path,'L1-L18015; seq=1..18015','全部原始外部执行事件与最终交付窗口'),ev('evidences/messages.json','$[0].turn_id; $[0].responded_at; $[0].turn_ended_at','实际当轮回复和归档边界'),ev('collection/verification/session-audit.json','$.archived_sessions_scanned; $.sessions; $.issues','1927 个对应运行会话，调用输出成对，custom exec 已检查无未归档的平台提交','collector')]+snap_evidence}

checks=[]
tests={'string_api':('TestBenchmarkFromString','FromString 接受混合/全大写/小写 URN 及大写主体，UUID 字节相同；原候选新增测试穷举全部 128 种前缀大小写。'),'unmarshal_api':('TestBenchmarkUnmarshalText','同一 UUID 变量多次使用不同前缀大小写 UnmarshalText 均成功并保持相同规范值。'),'invalid_rejected':('TestBenchmarkRejectInvalid','两入口仍拒绝错误命名空间、错误分隔符、错误长度及损坏主体。'),'legacy_forms':('TestBenchmarkKeepLegacy','无前缀、已有小写 URN 和括号表示继续接受；String 输出规范小写；完整既有测试通过。')}
hidden=lines('collection/verification/hidden-probe-retry.log')
verification=json.loads((V/'independent-verification-retry.json').read_text());assert all(c['exit_code']==0 for c in verification['commands'])
for rid,(test,reason) in tests.items():
    ln=next(i for i,l in enumerate(hidden,1) if l.startswith('--- PASS: '+test))
    checks.append({'delivery_id':DID,'source_snapshot':CAND,'requirement_id':rid,'status':'passed','method':'test','reason':reason,'evidence':snap_evidence+[ev('collection/verification/hidden-probe-retry.log',f'L{ln-1}-L{ln}',test+' 独立副本隐藏探针通过','collector'),ev('collection/verification/independent-verification-retry.json','$.snapshot_path; $.commands[0]','Go 1.25.0 独立验收命令、实际退出码与副本关联；不补记运行时 CI','collector'),ev(SNAP_PATH+'/urn_casefold_test.go','L1-L135','候选新增回归穷举 ASCII 前缀大小写及两入口边界') ]})
checks.append({'delivery_id':DID,'source_snapshot':CAND,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'逐文件差异仅 codec.go 解析相关代码及新增 urn_casefold_test.go；UUID 生成/数据库/依赖/构建/既有测试内容未改变。新增回归覆盖两个入口、128 种前缀、合法主体、负例及历史表示；独立完整回归和运行时最终候选单测均通过。原始全部工具轨迹没有下载或移植完成修复的动作。','evidence':snap_evidence+scope_evidence+[ev(SNAP_PATH+'/urn_casefold_test.go','L1-L135','新增两入口正常/非法和兼容回归实际内容'),ev('collection/verification/full-regression-retry.log','L1','独立完整回归通过','collector'),ev('collection/verification/independent-verification-retry.json','$.commands[1:4]','独立单测、构建、功能回归均退出 0','collector')]+ut['evidence']})

usage=json.loads((V/'model-usage-collected.json').read_text())
intervals=sorted((precise_timestamp(a['submitted_at']),precise_timestamp(a['finished_at'] or ENTRY['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':precise_elapsed(ENTRY['run']['started_at'],ENTRY['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':precise_elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':precise_elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':precise_elapsed(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':float(sum((end-start for start,end in merged),Decimal(0))),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
'run.status 和起止时间直接采用入口：ended_at=2026-12-06T02:16:39.448Z。result.json 无错误(status=finished, errors=[])，但 $.ended_at=2026-12-06T02:16:39.460Z 比入口晚 12ms；未用后者覆盖入口。',
'收集前原始 delivery_snapshots[0].source_snapshot=null；archive_tree_sha256 是归档指纹。已用当轮归档文件复算 dev_sim.snapshot/v1 并与运行时 snapshot 响应完全匹配，source_snapshot 使用该可核验内容身份；没有采用最终工作区替代交付。',
'首次单测失败所用中间快照未由执行方声明；以原始 Write 和修正前 FileChange 在 verification 副本重建，并单独记录 collector 算出的身份；不冒充运行时声明。',
'CD 四次后台 sleep 缺 CommandExecution 终态；原始 background-task snapshot 可证实 interrupted 且给出上界，但 updated_at 不是实际睡眠结束。该等待覆盖 partial，精确 sleep 起止均 null。AB 的命令终态可查全，shell 区间仅用作上界；请求 300 秒未当成实际睡眠时长。',
'模拟功能测试的原始响应没有 deployment ID；以发起前同服务/环境部署 healthy 的观测、同一工件和全窗口无其他部署提交关联，deployment_id 是上下文证明的 URI，不是平台 test 返回字段。',
'真实变更范围检查在 2026-12-06T02:13:36.665003785Z 才被观察到，晚于 AB/CD 提交；保留本地规则检查实际时点，不倒填为 CI 前置已通过。',
'初次 collector 独立验收因隔离 GOMODCACHE 触发 Go 1.25 下载，网络超时退出 1。日志与命令记录保留在 collection/verification/independent-verification.json 及对应 *.log；随后用预装 Go 1.25.0 在同一副本复验全部通过，不计为运行时阶段。',
'evidences/ariadne/sessions/'+EXECUTION['session_id']+'/model_usage/usage.jsonl 的 2574 条 turn_total 包含恢复会话累计值，原始 turn-01.stdout $.result.usage.input_tokens=206940893103 为重复累加结果。对 1927 个归档会话逐一读取 token_usage_record，按 session_id + turn_id + response_id 去重；3479 个实际调用的 usage 加总与各会话末次 thread_token_usage 一致，total_tokens=746880908。缓存/推理作为子集单列，没有叠加，也不含收集自身成本。',
'平台 submitted_at 保留真实 function_call 请求 timestamp；平台响应 created_at 是任务受理时点，另保存在 parameters.platform_created_at；平台等待并集使用 submitted_at 至实际 finished_at（未终态时截到运行截止），并保留原始时间的小数秒精度。平台 started_at/finished_at 不使用 CLI 命令区间或 estimated_finish_at。',
'Ariadne 节点终态与外部结果可用时间分开保留（例如首节点 runtime_finished_at=2026-12-05T08:52:07.195Z、result_available_at=2026-12-05T08:54:27.667Z；collection/verification/ariadne-execution.json $.nodes[0]）。节点时间仅用于导航，不把正常汇聚延迟当业务失败；阶段使用内部 Read/FileChange/CommandExecution 及平台响应实际时间。'
]
result={'schema_version':4,'run':ENTRY['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
Path(ENTRY['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('OUTPUT',ENTRY['output_file'],'ATTEMPTS',len(attempts),'CHECKS',len(checks),'USAGE',len(usage),'WAIT EVENTS',[len(t['waits']) for t in wait_traces])
print(json.dumps(summary,ensure_ascii=False))
