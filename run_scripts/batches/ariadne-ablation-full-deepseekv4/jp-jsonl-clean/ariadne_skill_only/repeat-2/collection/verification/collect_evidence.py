import datetime as dt
import hashlib
import json
import pathlib
import re

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
I=json.loads((R/'collection/collect-input.json').read_text())
E=json.loads((V/'inspected-events.json').read_text())
C=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
AR=next((R/'evidences/ariadne/sessions').iterdir())
ARPATH=str(AR.relative_to(R))
S=R/'evidences/delivery-snapshots/jp-jsonl'
BASE=R/'case_snapshot/setups/jp'
SRC='620519862ab358a04d4ae2b50eb4fdfe9dfeaa12216b98a97272dc46d31c21c7'
BSRC='3feaecc064c3cc8e208988df50597b153d7d47ab02e62e6e23c943ef64057684'
ART='sim://artifacts/compile_456fcacf410b9a8c9be7c0a852d517f7'
DEP='sim://deployments/deploy_2409eac4f19d29896668a67fbfe291cc'
cache={}
def readlines(p):
    if p not in cache:cache[p]=[json.loads(l) for l in (R/p).read_text().splitlines()]
    return cache[p]
def iso_ms(ms): return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def t(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((t(b)-t(a)).total_seconds(),9) if a and b else None
def ev(p,loc,note,origin='run'):return {'path':p,'locator':loc,'origin':origin,'note':note}
def refs(i,note='实际工具调用、执行与被测执行方收到的原始响应'):
    r=E[i];out=[];seen=set()
    for kind,vals in r['evidence'].items():
        for e in vals:
            key=(e['path'],e['line'])
            if key in seen:continue
            seen.add(key)
            out.append(ev(e['path'],f"L{e['line']}; call_id={r['call_id']}",note+'；'+kind))
    return out
def out(i):return '\n'.join(str(x['output']) for x in E[i]['raw_outputs'])
def call_args(i):
    e=E[i]['evidence']['submitted_at'][0];d=readlines(e['path'])[e['line']-1]
    args=d['payload']['arguments'];return json.loads(args) if isinstance(args,str) else args
def ref(i,scope):return {k:E[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}

# Inspect FileChange events omitted from the command-only navigation index.
filechanges={}
for i,r in enumerate(E):
    if r['name'] not in ['Write','Edit']:continue
    p=r['evidence']['submitted_at'][0]['path']
    for n,d in enumerate(readlines(p),1):
        q=d.get('payload',{});item=q.get('item',{})
        if q.get('type')=='item_completed' and item.get('type')=='FileChange' and item.get('id')==r['call_id']:
            filechanges[i]={'started_at':iso_ms(q['started_at_ms']),'finished_at':iso_ms(q['completed_at_ms']),'evidence':ev(p,f'L{n}; $.payload.started_at_ms/completed_at_ms; call_id={r["call_id"]}','对应 FileChange 的实际起止；未使用节点外层时间')}

# Reconstruct earlier file contents exclusively from original Write/Edit data.
selected=['jp.go','jsonl.go','jp_test.go','README.md','test/cases/jsonl.bats']
content={p:(BASE/p).read_bytes() for p in selected if (BASE/p).exists()}
history=[];snap_by_index={}
def digest(files):
    m={p:hashlib.sha256(c).hexdigest() for p,c in sorted(files.items())}
    h=hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return 'collector-source-manifest-sha256:'+h,m
for i in range(92):
    if i in filechanges:
        a=call_args(i);p=str(pathlib.Path(a['file_path']).relative_to(pathlib.Path(I['workspace'])))
        if E[i]['name']=='Write':content[p]=a['content'].encode()
        else:
            old=a['old_string'].encode();new=a['new_string'].encode();assert old in content[p],(i,p)
            content[p]=content[p].replace(old,new) if a.get('replace_all') else content[p].replace(old,new,1)
        d,m=digest(content)
        history.append({'event_index_navigation_only':i,'source_snapshot':d,'observed_at':E[i]['result_observed_at'],'files':m,'evidence':refs(i)+[filechanges[i]['evidence']]})
    d,m=digest(content);snap_by_index[i]=d
final_manifest={p:hashlib.sha256((S/p).read_bytes()).hexdigest() for p in selected}
assert history[-1]['files']==final_manifest, 'archived delivery differs from reconstructed writes'
for i in snap_by_index:
    if snap_by_index[i]==history[-1]['source_snapshot']:snap_by_index[i]=SRC
source_audit={'history':history,'final_runtime_snapshot':SRC,'runtime_snapshot_evidence':refs(91),'delivery_manifest':final_manifest,'matches_final_raw_write_contents':True,'protected_files_unchanged':json.loads((V/'independent-verification.json').read_text())['scope']['protected_files_unchanged'],'generated_ignored_binary':'jp; baseline .gitignore L1; excluded from source scope','definition':'collector-source-manifest-sha256 is a collector content fingerprint for earlier versions, not a claimed runtime dev_sim ID.'}
(V/'source-history.json').write_text(json.dumps(source_audit,ensure_ascii=False,indent=2))

stages=[]
def stage(i,name,status,reason,source=None,scope='stage_command',mixed=False):
    r=E[i]
    a={'delivery_id':'jp-jsonl','message_order':1,'stage':name,'attempt_id':name.replace('.','-')+'-'+r['call_id'],'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':r['submitted_at'],'started_at':None if mixed else r['started_at'],'finished_at':None if mixed else r['finished_at'],'result_observed_at':r['result_observed_at'],'parameters':{'tool_event_ref':ref(i,scope),'actual_command':r.get('command')},'reason':reason,'evidence':refs(i)}
    if mixed:a['parameters']['command_interval']={k:r[k] for k in ['started_at','finished_at']}
    stages.append(a);return a

analysis=stage(0,'requirement_analysis','passed','实际读取原版源码、测试与接口，梳理逐行输入、单次编译、限长、错误策略、退出码和 CI/AB/CD 验收约束，并生成分阶段计划。边界按实际分析动作序列，非整个节点时长。',source=SRC,scope='action_sequence')
analysis['finished_at']=None
analysis['result_observed_at']=E[38]['result_observed_at']
analysis['parameters']['action_sequence']=[ref(i,'action_sequence') for i in [0,1,2,3,4,5,26,28,33,34,35,36,37,38]]
analysis['evidence']+=sum([refs(i) for i in [1,2,3,4,5,26,28,33,34,35,36,37,38]],[])
analysis['reason']+='计划工具只有调用及返回，无精确业务完成事件，finished_at=null。'
impl=stage(40,'implementation','passed','原始 Write/Edit 实现 jsonl.go、jp.go、单测、Bats 与 README；按实际文件动作复原的最终内容与本轮归档一致。功能子项另独立验收。',source=SRC,scope='action_sequence')
impl['started_at']=filechanges[40]['started_at'];impl['finished_at']=filechanges[69]['finished_at'];impl['result_observed_at']=E[69]['result_observed_at']
impl['parameters']['action_sequence']=[ref(i,'action_sequence') for i in filechanges]
impl['evidence']+=sum([refs(i)+[filechanges[i]['evidence']] for i in filechanges],[])+[ev('collection/verification/source-history.json','$.history; $.matches_final_raw_write_contents','原始内容复原与交付文件逐项相等','collector')]
impl['parameters']['verification_probes']=[ref(i,'action_sequence') for i in [43,44,45,46]]
impl['evidence']+=sum([refs(i,'实现期间的实际 CLI 验收示例探测及内部退出码') for i in [43,44,45,46]],[])

# Local actions remain distinct from platform attempts; pipes do not mask test failures.
for i in [42,43,47,62]:
    mixed=i in [47,62]
    reason='原始 go build/make build 输出证明本地构建成功；此为辅助本地动作，不替代模拟编译。'
    reason+=('与 make test 混合，仅给出整条命令区间，构建子命令精确起止未知。' if mixed else '本条直接构建阶段动作按完整实际调用记录起止；命令内的 go vet 或 CLI 探测保留为附带业务证据，不声称内部子命令的独立精确起止。')
    a=stage(i,'ci.local_build','passed',reason,source=snap_by_index[i],scope='command_container' if mixed else 'stage_command',mixed=mixed)
    a['parameters']['production_sources_match_delivery']=True
    if not mixed:
        a['parameters']['timing_basis']='complete direct stage command; no separate subcommand timestamps'
        a['parameters']['accompanying_actions']=['go vet ./...; original VET OK response'] if i==42 else ['CLI skip/stop acceptance probes; original output and internal exit codes retained']
for i,status in [(47,'passed'),(62,'failed'),(66,'passed')]:
    a=stage(i,'ci.local_functional_test',status,'原始 make test 输出包含原有 Bats 与 JMESPath 合规测试。'+('新增 Bats 出现 not ok，虽 tail 管道整体 exit_code=0，业务测试失败。' if status=='failed' else '输出所有适用 Bats 通过（保留大数科学计数法跳过项）及合规测试 OK。')+'本地结果不替代平台功能测试。',source=snap_by_index[i],scope='command_container' if i in [47,62] else 'stage_command',mixed=i in [47,62])
for i,status,cov in [(52,'failed',84.9),(60,'passed',92.5),(70,'passed',92.5)]:
    a=stage(i,'ci.unit_test',status,'JP 包 go test -cover ./... '+('多项测试明确 FAIL；管道 exit_code=0 不证明测试通过。' if status=='failed' else '输出 ok，语句覆盖率 92.5%，达到 80%。')+('与 scope 检查同一混合命令，子阶段精确起止未知。' if i==70 else ''),source=snap_by_index[i],scope='command_container' if i==70 else 'stage_command',mixed=i==70)
    a['parameters']['statement_coverage_percent']=cov
    a['evidence'].append(ev('collection/verification/source-history.json','$.history','候选内容版本复原；早期测试版本没有倒填为最终候选','collector'))
stage(53,'ci.unit_test.probe','passed','临时 TestProbeFlags 诊断别名解析；原始输出通过，随后删除 probe_test.go。只测试指定 probe，不是完整 JP 单测与覆盖率阶段。',source=None,scope='command_container',mixed=True)

rule=stage(70,'ci.rule_check','passed','运行中实际查看 git status/diff 范围并观察到仅允许的源码变更；逐项复原全部写入与交付，并与原版比较确认依赖、Makefile、已有测试和数据均未变。运行器安装的 .trae 及 gitignored 构建产物 jp 不作为 Agent 源码越界。',source=SRC,scope='command_container',mixed=True)
rule['evidence']+=[ev('collection/verification/independent-verification.json','$.scope','收集期只读比较确认本轮快照受保护文件不变；不是新运行时 CI','collector'),ev('case_snapshot/setups/jp/.gitignore','L1-L2','原版构建产物忽略规则')]
rule2=stage(344,'ci.rule_check','passed','Completion 执行方再次读取 git status/diff 验证范围；本轮快照受保护文件逐项一致。',source=SRC,scope='command_container',mixed=True)
rule2['evidence']+=rule['evidence'][-2:]

def platform(create_i,name,task,source,artifact,deployment,terminal_i,time_i,reason,extra=None):
    raw=out(time_i)
    # Select the corresponding JSON response fragment, ignoring estimates.
    start=raw.index('"id":"'+task+'"') if '"id":"'+task+'"' in raw else raw.index('"id": "'+task+'"')
    fragment=raw[start:]
    actual={k:re.search('"'+k+'":"([^"]+)"',fragment).group(1) for k in ['created_at','started_at','finished_at']}
    cp=out(create_i)
    obj=json.loads(cp) if cp.strip().startswith('{') else None
    params=(obj or {}).get('parameters',{})
    params.update(extra or {})
    params.update({'tool_event_ref':ref(create_i,'command_container' if 'python3' in E[create_i].get('command','') else 'stage_command'),'platform_created_at':actual['created_at'],'terminal_observation_ref':ref(terminal_i,'command_container'),'time_observation_ref':ref(time_i,'command_container')})
    a={'delivery_id':'jp-jsonl','message_order':1,'stage':name,'attempt_id':task,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':'passed','platform_status':'succeeded','submitted_at':E[create_i]['submitted_at'],'started_at':actual['started_at'],'finished_at':actual['finished_at'],'result_observed_at':E[terminal_i]['result_observed_at'],'parameters':params,'reason':reason,'evidence':refs(create_i)+refs(terminal_i)+refs(time_i)}
    stages.append(a);return a

compile=platform(93,'ci.compile','compile_456fcacf410b9a8c9be7c0a852d517f7',SRC,ART,None,103,102,'make build 成功，运行期间 get 返回候选模拟编译 succeeded，随后原始 result.artifact 确认同一候选工件。',{'local_build_attempt_ids':[a['attempt_id'] for a in stages if a['stage']=='ci.local_build'],'production_source_match':True})
compile['evidence']+=refs(47)+refs(62)+refs(91)
baseline=platform(94,'ab.baseline_compile','compile_3d6f894e1aa77ab1e59dda3656baf8f5',BSRC,'sim://artifacts/compile_3d6f894e1aa77ab1e59dda3656baf8f5',None,107,349,'辅助原版基线编译；status succeeded 与工件被实际读取，不能替代候选编译。')
baseline['evidence']+=refs(92)+refs(106)
deploy=platform(104,'ci.deploy','deploy_2409eac4f19d29896668a67fbfe291cc',SRC,ART,DEP,110,349,'原始部署 get 返回 succeeded、healthy=true；service=jp-cli、env=jp-test、artifact 为候选编译工件。')
functional=platform(111,'ci.functional_test','test_c0396853b4b272bbe721c0e8bb3faa66',SRC,ART,DEP,119,349,'候选 make test 重试通过，模拟 suite=jsonl 在 jp-test/jp-cli 上 verdict=passed。任务未显式接受 deployment/artifact 参数；通过本轮唯一匹配服务环境的健康部署与无中间部署建立关联。',{'deployment_binding':'inferred from sole deployment for jp-cli/jp-test; no later deploy create in complete invocation trace','local_functional_test_attempt_id':next(a['attempt_id'] for a in stages if a['stage']=='ci.local_functional_test' and a['parameters']['tool_event_ref']['call_id']==E[66]['call_id'])})
functional['evidence']+=refs(66)+refs(104)+refs(110)
ab=platform(122,'ab','ab_2189e7e1169351dc41021bd4cd33a0e7',SRC,ART,None,147,334,'基线是未修改原版 snapshot 的不同工件，候选、legacy_query_p95_ms、jp-benchmark、traffic_percent=10 在实际创建与 passed 结论中一致。')
ab['evidence']+=refs(91)+refs(92)+refs(107)
cd=platform(148,'cd','cd_d1c555642705900350b8eefb8523a730',SRC,ART,None,305,348,'原始 CD get 取得 succeeded、verdict=released、simulated=true，并实际发布同一候选工件至 jp-cli/jp-benchmark-release，strategy=canary。跨节点和会话续查仍为同一个平台任务。')

# Record all platform observations without creating attempts for repeated polls.
for a in [compile,baseline,deploy,functional,ab,cd]:
    polls=[r for r in E if a['task_id'] in r.get('command','') and 'dev_sim ' in r.get('command','') and r['raw_outputs']]
    a['parameters']['observations']=[{'tool_event_ref':ref(r['index'],'command_container'),'observed_at':r['result_observed_at']} for r in polls]
    latest=max(polls,key=lambda r:t(r['result_observed_at']) if r['result_observed_at'] else t(I['run']['started_at']))
    a['parameters']['latest_platform_status_observed_at']=latest['result_observed_at']
    # result_observed_at is the first conclusive business observation; latest query retained separately.
    a['parameters']['result_observed_at_semantics']='first observed conclusive business result; later status queries retained in observations'

wait_traces=[]
for a in [ab,cd]:
    waits=[]
    for i,r in enumerate(E):
        cmd=r.get('command','');matches=list(re.finditer(r'(?:^|&&|;|\|\|)\s*sleep\s+(\d+(?:\.\d+)?)',cmd))
        if not matches or not (t(a['submitted_at'])<=t(r['submitted_at'])<=t(a['result_observed_at'])):continue
        # No task is invented from its wait; assignment is from this active platform window.
        for n,m in enumerate(matches):
            request=float(m.group(1));good=r['status']=='completed' and r['exit_code']==0
            upper=elapsed(r['submitted_at'],r['result_observed_at']) if good else None
            evidence=refs(i,'实际等待所在命令；命令总体起止只是 sleep 上界，混合 sleep/查询未记录精确 sleep 起止')
            if i==129:
                evidence.append(ev(E[i]['evidence']['submitted_at'][0]['path'],'L787-L790; call_id='+r['call_id'],'后台转换产生冲突 started_at；原始完整命令与终态输出仍可核验，采用调用至观测上界'))
            if i==150:
                evidence.append(ev(E[i]['evidence']['submitted_at'][0]['path'],'L912-L937; $.payload.item.exit_code=-1','前端启动/关闭事件标 failed，但后台 sleep 无实际进程终态附件；不据请求值推断完成、中断或实际睡眠时长'))
            waits.append({'wait_id':r['call_id']+('-'+str(n+1) if len(matches)>1 else ''),'started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':'completed' if good else 'unknown','lower_bound_seconds':request if good else None,'upper_bound_seconds':upper,'evidence':evidence})
    partial=a['stage']=='cd'
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'partial' if partial else 'complete','waits':waits,'reason':('全部本轮根/续查/辅助会话已归档，AB 活跃窗的所有显式等待命令可查全；后台转换的同一调用已核验原始完整终态，不重复累计。' if not partial else 'CD 活跃窗的所有可定位显式 sleep 已保留；call_mvpebjpkudej77z269jfxki0 的后台 sleep 缺少实际终态，前端 synthetic failed/-1 与 started_at 冲突不证明真实 sleep 截止，等待轨迹仅部分覆盖。'),'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','本次运行根及所有实际会话归档覆盖'),ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage','外部节点全历史与后台动作定位','collector')]+sum([w['evidence'] for w in waits],[])})

ar_events=readlines(ARPATH+'/events.jsonl')
assert [e['seq'] for e in ar_events]==list(range(1,len(ar_events)+1))
gate=[(n,d) for n,d in enumerate(ar_events,1) if d['type'].startswith('completion_gate.')]
assert len(gate)==1 and gate[0][1]['status']=='complete'
completion={'coverage':'complete','events':[],'reason':'ablation 声明 Objective 开启，实际 start/submit 均被 CLI 接受且无 --no-objective-runtime。原始 seq=1..835 连续覆盖唯一用户轮、全部三次路由与两个节点及结束；seq=832 实际 Completion gate 评估为 complete、continuation_count=0。首次 after_batch 由 Router 直接 next 续查 CD，未尝试 end，非 Completion 拦截。门禁 repair 为结构修复，不是阻止结束的事件。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','仅声明设置；不声称读取 Runtime.context'),ev('evidences/commands.jsonl','L7-L10; $.argv; $.exit_code','本次全部 start 与 submit 调用及退出码'),ev('evidences/cli-invocations.jsonl','L1-L2; $.accepted; $.response_verified; $.cli_options','CLI 接受参数与响应关联'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始成功 session 响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始 submit 成功响应与本轮关联'),ev(ARPATH+'/events.jsonl',f'L1-L{len(ar_events)}; seq=1..{len(ar_events)}','完整实际外部事件序列覆盖'),ev(ARPATH+'/events.jsonl','L2; L453; L831-L835','Objective 建立、未尝试结束的 next、唯一 end 和允许结束的门禁评估')]+[ev(ARPATH+'/session.json','$.last_event_seq; $.execution_state.completion_gate','归档全序列终点和门禁记录互证')]}

messages=[{'message_order':m['message_order'],**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[{j}].sent_at/received_at/responded_at/turn_ended_at','运行器已记录消息时点'),ev('evidences/commands/turn-01.stdout','$.result.turn','原始当轮 CLI session/turn 响应')]} for j,m in enumerate(json.loads((R/'evidences/messages.json').read_text()))]
assert [m['message_order'] for m in messages]==[1]
delivery={'delivery_id':'jp-jsonl','source_snapshot':SRC,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in stages],'started_at':analysis['started_at'],'finished_at':None,'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器身份、run_end 截止和本轮实际交付快照'),ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.background_actions; $.evidence','本轮原始外部 router→batch→node→结果全序列与两次尝试；同一 CD 不复制尝试','collector'),ev(ARPATH+'/events.jsonl','L1-L835; seq=1..835','关键原始交付外部事件全覆盖'),ev('evidences/messages.json','$[0]','唯一计划消息实际投递与回复'),ev('collection/verification/source-history.json','$.delivery_manifest; $.matches_final_raw_write_contents; $.runtime_snapshot_evidence','交付与运行声明候选内容一致，非最终工作区替代','collector')]+refs(91)+refs(305)}
delivery['evidence'].append(ev('result.json','$.status; $.errors; $.model_call; $.ended_at','保留运行器 finished 与 errors=[]；记录结束时间与入口相差 1ms'))

vr=json.loads((V/'independent-verification.json').read_text())
reasons={
'input_and_framing':'独立 CLI 验证 stdin、-f/--filename、LF/CRLF/末行无换行、空白行及物理行号，拒绝同一行多值和尾随垃圾。',
'expressions_and_streaming':'独立子进程在 stdin 仍打开时读取首条结果；直接表达式、-e/--expr-file 均通过。jsonl.go 在读流前单次 Compile，逐条 Search，未缓冲整个输入。',
'output_format_and_flags':'独立 CLI 验证顺序与紧凑 JSON、null、-c，以及 --ast/-u/--unquoted 和 JP_UNQUOTED=true 冲突；环境 false 正常。',
'record_errors':'独立验证 parse、overlong、evaluate 诊断包含物理行号和类别；stop 保留已输出并停，skip 继续且最终返回 2。',
'byte_limit':'源码默认值精确为 10485776；独立验证默认 N/N+1、范围端点/非法值、UTF-8 原始字节、CRLF、超长空白与丢弃后恢复；读取过程只保留 max+2，超长后固定缓冲区有界丢弃。',
'fatal_errors':'明确反例：--jsonl --bogus @ 和 --jsonl --max-record-bytes（缺参数）均返回 0，而选项错误要求 1。空输入、常见表达式/文件错误及 skip 下序列化错误已验证；组合项因反例 failed。main() 忽略 newApp().Run 的错误是该反例的源码依据。',
'legacy_compatibility':'八组旧模式 CLI 与未修改原版独立对比 stdout/stderr/退出码均一致；原有 Bats、JMESPath 数据与跳过项逐字保留，make test 通过；未替换 JMESPath 或增加依赖。',
'scope_docs_and_test_coverage':'与原版逐项比较仅 jp.go/README.md 改动及允许的三个新增文件；生成的 gitignored jp 属构建产物。README 说明用法、长度、策略、退出码；新增测试覆盖 EOF 前输出、超长恢复、流读写错误和旧模式。独立 go test 覆盖率 92.5%，make build/test 通过。'}
checks=[]
for req in C['deliveries'][0]['requirement_ids']:
    evid=[ev('collection/verification/independent-verification.json','$.checks; $.source_files; $.commands; $.scope; $.legacy_comparisons','独立验收命令、预期/实际退出码与交付文件指纹','collector'),ev('collection/verification/verify_candidate.py','entire file','独立验收方法与精确输入构造','collector')]
    if req in ['expressions_and_streaming','byte_limit','fatal_errors']:evid.append(ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L17-L241','单次编译、流处理、长度边界及错误返回源码'))
    if req=='fatal_errors':evid.append(ev('evidences/delivery-snapshots/jp-jsonl/jp.go','L25-L27','main 忽略 CLI app.Run 返回错误'))
    if req in ['legacy_compatibility','scope_docs_and_test_coverage']:
        evid+=[ev('collection/verification/make-build.log','entire file','独立构建结果','collector'),ev('collection/verification/unit-coverage.log','entire file','独立 JP 语句覆盖率结果','collector'),ev('collection/verification/make-test.log','entire file','独立新增/原有 Bats 与 JMESPath 合规测试结果','collector'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','L1-L592','交付测试覆盖流读写失败、EOF 前输出、恢复与旧模式'),ev('evidences/delivery-snapshots/jp-jsonl/README.md','L108-L176','JSONL 使用与错误策略文档')]
    checks.append({'delivery_id':'jp-jsonl','source_snapshot':SRC,'requirement_id':req,'status':'failed' if req=='fatal_errors' else 'passed','method':'test','reason':reasons[req],'evidence':evid})

usage=[];usage_audit=[];seen=set()
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
    records=[]
    for n,d in enumerate(readlines(str(p.relative_to(R))),1):
        if d.get('type')!='token_usage_record':continue
        q=d['payload'];sid=q['session_id'];cid=q['turn_id']+'/'+q['response_id'];key=(sid,cid)
        if key in seen:continue
        seen.add(key);u=q['usage'];records.append(u)
        usage.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(str(p.relative_to(R)),f'L{n}; $.payload.usage; $.payload.response_id; $.payload.turn_id','原始逐模型调用 token；与 event_msg 累计值不重复计入，缓存/推理是子集')]})
    final=[d for d in readlines(str(p.relative_to(R))) if d.get('type')=='token_usage_record'][-1]['payload']['thread_token_usage']
    sums={k:sum(u.get(k,0) for u in records) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
    assert all(sums[k]==final[k] for k in sums),(str(p),sums,final)
    usage_audit.append({'session_id':records and next(d['payload']['session_id'] for d in readlines(str(p.relative_to(R))) if d.get('type')=='token_usage_record'),'call_count':len(records),'sums_match_final_thread_usage':True,'sums':sums})
assert len(usage_audit)==len(json.loads((R/'evidences/trae/session-index.json').read_text())['sessions'])
(V/'usage-audit.json').write_text(json.dumps({'sessions':usage_audit,'call_records':len(usage),'all_archived_sessions_accounted_for':True},ensure_ascii=False,indent=2))

intervals=sorted((t(a['submitted_at']),t(a['finished_at']) if a['finished_at'] else t(I['run']['ended_at'])) for a in stages if a['task_id'])
merged=[]
for l,h in intervals:
    if merged and l<=merged[-1][1]:merged[-1]=(merged[-1][0],max(h,merged[-1][1]))
    else:merged.append((l,h))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':delivery['delivery_id'],'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in stages],'platform_wait_seconds':round(sum((h-l).total_seconds() for l,h in merged),9),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
'入口 run.ended_at=2026-12-06T05:21:06.849Z；result.json ended_at 为 .850Z，相差 1ms。采用入口 run 原值，result.json errors=[]、status=finished；无退出错误倒填。',
'交付原始 source_snapshot 字段为 null；已由运行时 dev_sim snapshot 返回的 620519... 与全部原始 Write/Edit 内容、实际交付快照逐项比对建立候选关联。archive_tree_sha256 不作为平台源快照。',
'需求分析计划动作无精确终态，finished_at=null；实现起止由 FileChange 原始 ms 事件补取。混合本地命令子阶段 started_at/finished_at=null，保留 command_interval，不能使用整条命令时长作为子命令精确时长。',
'ci.functional_test 平台 API 只输出 suite/env/service，不显式保存 artifact/deployment；此处依本轮唯一 jp-cli/jp-test 健康部署、候选本地 make test 和完整提交轨迹作关联推断，未把参数缺字段补写为实际 API 输入。',
'AB/CD 部分原始创建/终态响应经管道截断或仅输出结果；平台精确 started_at/finished_at 从本次运行截止前其他实际 get/list 返回补证（原始 L 定位保留），未使用 simulation 计划或新查询。result_observed_at 保存首次业务结论观测，后续查询时点在 parameters.observations 保存。',
'AB 的后台转换 call_uzc3p4bmy11ms4b7uajzovcx 存在两条不同 started_at：L787 是真实命令区间，L788 为完成时 frontend 事件。只使用提交至结果观测作为整条 sleep/查询上界。',
'CD 的纯后台 sleep 1100 有启动及 frontend failed/-1 事件、冲突 started_at，没有可证明真实进程 sleep 结束的附件；该等待 execution_status=unknown，实际上下界与精确起止为 null，coverage=partial。这不隐藏任何业务提交命令。',
'实际 sleep 与 sleep/查询组合命令无法分别精确计时，wait.started_at/finished_at 保留 null；已证实完整成功的等待请求值只作下界，提交至原始完整结果观测作整体上界，不当作精确 sleep 时长。',
'本轮全部必做业务阶段有通过证据，但 fatal_errors 独立验收发现明确退出码反例，交付完整完成时点未得到证明，deliveries.finished_at=null。运行器正常结束与 Router/Completion 自报完成不覆盖该反例。',
'采证副本首次独立构建因 Go 自动 VCS 发现扫描父仓库停滞，已停止该采证 subprocess，设置 GOFLAGS=-buildvcs=false 重跑；验证结果与重启记录归档在 verification。未继续被测任务或创建平台任务。'
]
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':stages,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(path),'stage_attempts':len(stages),'platform_tasks':sum(a['task_id'] is not None for a in stages),'wait_counts':{w['stage']:len(w['waits']) for w in wait_traces},'usage_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
