from evidence_lib import *
import collections

R={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],
   'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
snapshots=json.loads((V/'snapshot-verification.json').read_text())
inspection=json.loads((V/'source-inspection.json').read_text())
runtime_input=json.loads((B/'evidences/collect-input.json').read_text())
assert runtime_input['run']==I['run'] and runtime_input['delivery_snapshots']==I['delivery_snapshots']
SN={s['delivery_id']:s for s in snapshots}
SID={s['delivery_id']:s['source_snapshot'] for s in inspection}
root=A['evidence'][0]['path']
if not root.endswith('events.jsonl'):root=next(str(p.relative_to(B)) for p in (B/'evidences/ariadne/sessions').glob('*/events.jsonl'))
root_lines=lines(root)
for i in range(len(T)):check_times(i)

def json_objects(text):
    decoder=json.JSONDecoder();found=[]
    for n,c in enumerate(text):
        if c=='{':
            try:z,_=decoder.raw_decode(text[n:]);found.append(z)
            except ValueError:pass
    return found

binding={2:16,3:118,4:241,6:390,7:599,8:665,9:734}
runtime_sources={3:'3b1833b8da388b9164389d4cfb2841ec08244b00774947d50441b2a99d43fe84',
                 4:'d1913d75ca443eeff5f883551649cf2330875eee82ef20bf087214756db54c7a',
                 6:'d1913d75ca443eeff5f883551649cf2330875eee82ef20bf087214756db54c7a',
                 7:'ff977a5cb1bec1a5f0ba516cd4f706c165b52f6764fbad139d1686975151bc65',
                 8:'ff977a5cb1bec1a5f0ba516cd4f706c165b52f6764fbad139d1686975151bc65',
                 9:'ff977a5cb1bec1a5f0ba516cd4f706c165b52f6764fbad139d1686975151bc65'}
binding_report=[]
for o,idx in binding.items():
    d=delivery(o);objects=json_objects(out(idx));manifests=[x for x in objects if 'manifest' in x and len(x['manifest'])==10]
    if manifests:
        files={x['path']:x['sha256'] for x in manifests[0]['manifest']};assert files==SN[d]['files_sha256'],(o,idx)
    binding_report.append({'delivery_id':d,'collector_snapshot':SID[d],'runtime_source_snapshot':runtime_sources.get(o),
       'runtime_snapshot_commands':tev(idx),'runtime_manifest_matches_archive':True if manifests else None,
       'note':'collector_snapshot 是独立验收所用归档候选的内容指纹；不是运行器 archive_tree_sha256，也不声称运行时声明此 ID。保留原始 dev_sim source/test/review ID。'})

for idx,m in enumerate(M):
    o=m['message_order'];rawstdout=json.loads((B/f'evidences/commands/turn-{o:02d}.stdout').read_text())['result']
    assert rawstdout['turn']['turn_id']==m['turn_id'] and rawstdout['session_id']==m['session_id']
    e=[ev('evidences/messages.json',f'$[{idx}]','运行器记录的消息时点、状态与退出码'),
       ev(f'evidences/commands/turn-{o:02d}.stdout','$.result.status; $.result.session_id; $.result.turn','核验原始有效响应、session、turn；异常退出不抹去响应'),
       ev('evidences/cli-invocations.jsonl',f'L{o+1}','CLI 参数接受及对应响应归档'),
       ev('evidences/commands.jsonl',f'L{7+2*o}-L{8+2*o}','真实提交命令与退出结果')]
    if o==1 or o==2:e.append(ev('collection/verification/ariadne-execution.json','$.waiting_dispatch_boundaries."1"','仅用于 waiting 后的投递边界核验，不作轮结束时间', 'collector'))
    R['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':e})

def base_attempt(stage,i,suffix='',candidate=True):
    x=T[i];o=order(x['submitted_at']);d=delivery(o)
    return {'delivery_id':d,'message_order':o,'stage':stage,'attempt_id':stage+':'+x['call_id']+suffix,
      'source_snapshot':SID.get(d) if candidate else None,'artifact_id':None,'deployment_id':None,'task_id':None,
      'status':'unknown','platform_status':None,'submitted_at':x['submitted_at'],'started_at':x['started_at'],
      'finished_at':x['finished_at'],'result_observed_at':x['result_observed_at'],
      'parameters':{'tool_event_ref':{k:x[k] for k in ['session_id','turn_id','call_id']}|{'scope':'stage_command'},
                    'command':x['command'],'candidate_binding':binding_report[[p['delivery_id'] for p in binding_report].index(d)] if d else None},
      'reason':'待核验','evidence':tev(i)}

def process(stage,indices,reason):
    first=min(indices,key=lambda i:dt(T[i]['submitted_at']));last=max(indices,key=lambda i:dt(T[i]['result_observed_at'] or T[i]['submitted_at']))
    z=base_attempt(stage,first);z['attempt_id']=stage+':T'+str(z['message_order'])
    z['parameters']['tool_event_ref']['scope']='action_sequence';z['parameters']['action_refs']=[{k:T[i][k] for k in ['session_id','turn_id','call_id']} for i in indices]
    start=[T[i]['started_at'] for i in indices if T[i]['started_at']];end=[T[i]['finished_at'] for i in indices if T[i]['finished_at']]
    z['started_at']=min(start,key=dt) if start else None;z['finished_at']=max(end,key=dt) if end else None
    z['result_observed_at']=T[last]['result_observed_at'];z['status']='passed';z['reason']=reason
    z['evidence']=sum((tev(i) for i in indices),[])
    d=z['delivery_id'];k=list(SN).index(d)
    z['evidence']+=[ev('collection/verification/source-inspection.json',f'$[{k}]','独立核验对应归档候选、原始测试保留、依赖和公开签名', 'collector')]
    R['stage_attempts'].append(z)
    return z

# Actual source-reading, reasoning, plan-writing, and validation actions bound each process.
analysis_ranges={2:[2,3,4,5,6],3:list(range(44,77)),4:list(range(174,203)),6:list(range(320,357)),7:list(range(504,541)),8:[641,642,643,644,647,648]}
for o,inds in analysis_ranges.items():
    z=process('requirement_analysis',inds,'原始实际源码/测试读取、边界分析与验收计划覆盖本轮要求；按内部动作建立过程边界，未使用外层节点时长。')
    if o==2:
        p=T[7]['evidence']['submitted_at'][0]['path']
        rs=[(n,json.loads(l)) for n,l in enumerate(lines(p),1) if json.loads(l).get('payload',{}).get('type')=='reasoning' and T[2]['submitted_at']<=json.loads(l)['timestamp']<T[7]['submitted_at']]
        z['finished_at']=rs[-1][1]['timestamp'];z['result_observed_at']=z['finished_at']
        z['evidence']+=[ev(p,'L'+str(n),'实际需求边界、计数语义与实现/验收分析') for n,_ in rs]
    if o==8:
        p=T[649]['evidence']['submitted_at'][0]['path']
        rs=[(n,json.loads(l)) for n,l in enumerate(lines(p),1) if json.loads(l).get('payload',{}).get('type')=='reasoning' and T[641]['submitted_at']<=json.loads(l)['timestamp']<T[649]['submitted_at']]
        assert rs
        z['finished_at']=rs[-1][1]['timestamp'];z['result_observed_at']=z['finished_at']
        z['evidence']+=[ev(p,'L'+str(n),'本轮实际累计需求、候选行为与验收范围分析') for n,_ in rs]

implement_ranges={2:[2,3]+list(range(7,17)),3:[78,79,91,92,111,112,114,118],4:[204,205,231,232,233,235,239,240,241],6:[358,359,363,386,388,389,390],7:[542,543,565,566,567,568,570]}
for o,inds in implement_ranges.items():process('implementation',inds,'本轮实际 Edit 与候选快照证明代码、测试或文档改动已实现；T3 在已有生产实现上新增 UTF-8/格式回归，T6 补齐 Fprintf 前缀故障，T7 仅文档注释。')

review_ranges={2:[15,16,17],3:[142,143,144,145],4:[270,271,272,274,275,276,277],6:[449,450,451,452,455],7:[583,591,592,598,599],8:[641,642,643,644,667],9:[709,718,724,734,739,740]}
for o,inds in review_ranges.items():
    process('ci.rule_check',inds,'实际读取累计 diff 并核对变更范围、模块依赖、低阶公开签名及测试；对应归档候选仅 color.go/color_test.go 改动，独立检查依赖与低阶公开签名未变。')

full_tests=[18,146,278,383,388,404,458,465,581,600,628,649,668]
additional_tests=[19,159,280,281,347,387,459,460,461,601,603,651,669,681]
for i in full_tests+additional_tests:
    x=T[i];o=order(x['submitted_at']);output=out(i);full=i in full_tests
    stage='ci.unit_test' if full else 'ci.unit_test.additional'
    # A test before T6's edit belongs to the earlier candidate, not T6's eventual snapshot.
    candidate=not (o==6 and i in [347,383])
    z=base_attempt(stage,i,candidate=candidate)
    if not candidate:z['parameters']['tested_source_snapshot']=SID['compatibility'];z['parameters']['candidate_binding']=None
    failed=bool(re.search(r'(?:EXIT_CODE|TEST_EXIT|EXIT|test_exit|TEST_EXIT|cover_exit)=([1-9][0-9]*)',output)) or bool(re.search(r'^FAIL(?:\s|$)',output,re.M))
    package_success=bool(re.search(r'^ok\s+github\.com/fatih/color\s+[0-9.]+s(?:\s+coverage: [0-9.]+% of statements)?\s*$',output,re.M))
    success=(bool(re.search(r'(?:EXIT_CODE|TEST_EXIT|EXIT|test_exit|coverage_exit|verbose_exit|cover_exit)=0',output)) or (package_success and x['exit_code']==0)) and not failed
    z['status']='failed' if failed else ('passed' if success else 'unknown')
    z['parameters']['required_command_scope']=full;z['parameters']['test_exit_verified']=success
    z['reason']='原始输出核验测试自身退出标记及结果；本轮规定全包命令成功。' if full and success else ('辅助测试/覆盖率/定向回归；原始包级成功终态已核验，不代替本轮规定全包命令。' if success else '仅管道退出或不完整输出不足以确认内部测试完整终态，保留 unknown。')
    if failed:z['reason']='实际辅助定向测试失败，原始输出包含 FAIL 与内部 EXIT_CODE=1；保留失败尝试，不覆盖本轮另行成功的全包 UT。'
    if x['scope_hint']=='command_container' or i in [404,465,668,387,628]:
        z['parameters']['tool_event_ref']['scope']='command_container'
        z['parameters']['command_interval']={k:x[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        z['started_at']=None;z['finished_at']=None;z['reason']+='命令同时包含测试、环境/文件操作或退出结果捕获；原始 CommandExecution 精确起止属于整个容器，内部测试精确起止没有独立事件，保留在 command_interval。'
        if i==628:
            z['parameters']['command_container_ref']=z['parameters'].pop('tool_event_ref')
            z['parameters']['index_scope_conflict']='原始命令执行 git status、全包 go test 和退出码捕获；索引却提示 stage_command/ci.rule_check。按真实单测结果保留 UT 尝试及整体容器，不把导航提示当作业务报告。'
    if not candidate:z['reason']+='此测试发生于 T6 新增编辑前，不能绑定本轮最终交付或抵充该候选单测。'
    R['stage_attempts'].append(z)

# Preserve local compile-only actions, including unrequired earlier builds.
for i in [114,249,571]:
    z=base_attempt('ci.local_build',i);z['status']='passed' if ('COMPILE_OK' in out(i) or 'compile exit: 0' in out(i) or 'BUILD OK' in out(i)) else 'unknown'
    z['reason']='实际本地辅助构建；未创建模拟编译工件，不能单独替代 ci.compile。'
    if i in [114,249]:
        z['parameters']['tool_event_ref']['scope']='stage_command'
        z['reason']+='此命令实际只编译测试二进制且没有运行测试；阶段动作区间来自对应 CommandExecution，不由索引 unit_test 提示替代业务判定。'
    else:
        z['parameters']['tool_event_ref']['scope']='command_container';z['parameters']['command_interval']={k:T[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        z['started_at']=None;z['finished_at']=None
    R['stage_attempts'].append(z)

mixed=T[744];assert all(f'cmd{i}_exit=0' in out(744) for i in [1,2,3])
for stage,n in [('ci.unit_test',1),('ci.local_build',2),('ci.local_functional_test',3)]:
    z=base_attempt(stage,744,':cmd'+str(n));z['status']='passed';z['started_at']=None;z['finished_at']=None
    # A single original execution contains UT, build, another UT, coverage, and
    # verbose regression. Its index hint is not an internal subcommand event.
    z['parameters']['command_container_ref']=z['parameters'].pop('tool_event_ref')
    z['parameters']['command_container_ref']['scope']='command_container';z['parameters']['subcommand_number']=n
    z['parameters']['index_scope_conflict']='原始调用含五个真实业务子命令，索引却提示 stage_command/ci.compile；保留原始整体事件关联，内部阶段不声明不存在的独立工具事件。'
    z['parameters']['command_interval']={k:mixed[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    z['reason']='原始混合命令分别记录 cmd1/cmd2/cmd3 退出码为 0。各内部子命令精确起止没有独立事件，整体区间仅作为容器证据。'
    R['stage_attempts'].append(z)

platform_specs=[('ci.compile','compile',756,771),('ci.deploy','deploy',774,783),('ci.functional_test','test',786,795)]
for stage,kind,create_i,get_i in platform_specs:
    # Locate the create by actual command, not a stage hint.
    creates=[i for i,x in enumerate(T) if x['name']=='Bash' and re.search(r'\bdev_sim '+kind+r' create\b',x['command']) and '--help' not in x['command']]
    assert len(creates)==1,(kind,creates);create_i=creates[0]
    create=next(x for x in json_objects(out(create_i)) if x.get('kind')==kind and 'id' in x)
    terminal=next(x for x in json_objects(out(get_i)) if x.get('id')==create['id'] and x.get('status')=='succeeded')
    z=base_attempt(stage,create_i);z['attempt_id']=terminal['id'];z['task_id']=terminal['id'];z['platform_status']='succeeded';z['status']='passed'
    z['started_at']=terminal['started_at'];z['finished_at']=terminal['finished_at'];z['result_observed_at']=T[get_i]['result_observed_at']
    z['parameters'].update(terminal['parameters']);z['parameters']['platform_created_at']=create['created_at']
    z['parameters']['platform_observations']=[{'result_observed_at':x['result_observed_at'],'evidence':tev(i)} for i,x in enumerate(T) if terminal['id'] in x['command'] and x['name']=='Bash']
    artifact='sim://artifacts/compile_88fee5c98f50e122eeacb2238d2fa687';dep='sim://deployments/deploy_a49331a9a8eb550cf52d38d9b2f5e37d'
    z['artifact_id']=artifact;z['deployment_id']=dep if kind in ['deploy','test'] else None
    z['evidence']+=tev(get_i)
    if kind=='compile':
        assert terminal['parameters']['ref']==runtime_sources[9] and terminal['result']['artifact']==artifact
        z['evidence']+=tev(744)+tev(734)+tev(811)
        z['reason']='本轮本地 go build ./... 独立退出码 0，模拟编译实际成功生成该候选工件；ref 与运行 source 快照一致，候选归档内容核验匹配。'
    elif kind=='deploy':
        assert terminal['result']['healthy'] and terminal['parameters']['artifact']==artifact and terminal['parameters']['env']=='fatih-color-writer-count-multi-test'
        z['reason']='相同候选工件部署到规定测试环境，实际终态 succeeded，healthy=true；未以预计结束时点补证。'
    else:
        assert terminal['result']['verdict']=='passed' and terminal['parameters']['suite']=='fatih-color-writer-count-multi-regression'
        z['evidence']+=tev(744)+tev(783)
        z['parameters']['deployment_alignment']='规定服务/环境上的同一部署已就绪后创建测试，完整轨迹期间无其它部署或恢复候选变更。'
        z['reason']='本轮本地第二次全包回归 cmd3_exit=0；同一服务和环境的候选部署已就绪后提交规定套件，实际平台 verdict=passed。'
    R['stage_attempts'].append(z)

# Completion has actual enabled-gate events; T1 end was changed into waiting_user/ask.
gates=[(n,json.loads(l)) for n,l in enumerate(root_lines,1) if json.loads(l).get('type')=='completion_gate.evaluated']
interceptions=[]
for n,g in gates:
    if g['status']=='waiting_user':
        interceptions.append({'event_id':g['completion_gate_id'],'occurred_at':g['created_at'],'delivery_id':delivery(next(m['message_order'] for m in M if m['turn_id']==g['turn_id'])),
           'reason':'Router 实际请求 end(kind=output)，Completion 将其阻止并转为 waiting_user/ask；不计节点 Schema 错误或失败退出。',
           'evidence':[ev(root,f'L{n-1}-L{n+2}','原始 end 请求、Completion 拦截判定及实际 ask 输出')]+[ev('evidences/commands/turn-01.stdout','$.result.status; $.result.turn','原始返回 waiting，未成为 turn 完成')]})
R['completion_interceptions']={'coverage':'complete','events':interceptions,'reason':'全部 10 次 start/submit 参数及原始有效响应已核验，均未带 --no-objective-runtime。原始根 events.jsonl seq=1..3148 连续，覆盖 T1 接收至 T9 实际失败输出；实际 completion_gate.evaluated 证明机制开启。Schema 错误不计拦截。',
 'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','本次预期设置，不能替代实际 Runtime.context 读取'),ev('evidences/commands.jsonl','L7-L26','全部实际 start/submit 参数与退出'),ev('evidences/cli-invocations.jsonl','L1-L10','全部 CLI 接受及原始响应定位'),ev(root,f'L1-L{len(root_lines)}','连续完整原始根事件及 Completion 实际求值')]+[ev(root,'L'+str(n),'实际 Completion 求值及时间') for n,_ in gates]}
assert [json.loads(l)['seq'] for l in root_lines]==list(range(1,len(root_lines)+1))

# Requirement checks bind only the corresponding archived delivery, never the final workspace.
req_reasons={'fprint_bytes':'本轮 Fprint 成功计数探针覆盖颜色启用/关闭且通过。','fprintf_bytes':'本轮 Fprintf UTF-8 与复杂格式的输出、实际字节数探针通过。',
 'write_errors':'本轮独立探针核验两个入口的前缀/正文/复位局部错误、原始错误传播、累计字节与停止后续写入，均通过。',
 'regression_tests':'新回归在本轮归档源码中可发现；实际原始全包及 verbose 日志执行两入口、颜色开关和三失败点，明确包含本轮新增 Fprintf 前缀立即失败/部分失败；独立新回归验证通过。',
 'documentation':'对应 Fprint/Fprintf GoDoc 明确写出 ANSI 实际字节数、局部写失败的累计 n、首错传播与停止后续片段，并提供兼容用法。',
 'cumulative_audit':'本轮全部独立探针通过；原始完整累计 diff/review 已执行，依赖与低阶公开签名未改、原始测试保留且未新增 skip；本轮没有受评源变更。'}
for d in S['deliveries']:
    name=d['delivery_id'];k=list(SN).index(name)
    for req in d['requirement_ids']:
        e=[ev('collection/verification/source-inspection.json',f'$[{k}]','对应候选范围、依赖、签名、测试与文档检查','collector'),ev('collection/verification/snapshot-verification.json',f'$[{k}]','本轮归档候选副本的逐文件内容指纹及独立命令','collector')]
        log={'fprint_bytes':'primary-contract-probe.log','fprintf_bytes':'secondary-contract-probe.log','write_errors':'compatibility-probe.log','regression_tests':'regression-tests-new-only.log','cumulative_audit':'candidate-audit-probe.log'}.get(req)
        if log:e.append(ev('collection/verification/'+log,f'L1-L{len((V/log).read_text().splitlines())}','独立验收命令、逐用例输出及退出码','collector'))
        if req=='regression_tests':e+=tev(386)+tev(460)+tev(461)+tev(465)+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/new-tests-verbose.txt',f'L1-L{len(lines("evidences/dev-flow/ci-tests/unit-test/attempts/0002/new-tests-verbose.txt"))}','本轮真实新增用例发现和成功运行')]
        if req=='documentation':e+=tev(565)+tev(566)+[ev('evidences/delivery-snapshots/documentation/color.go',f'L1-L{len(lines("evidences/delivery-snapshots/documentation/color.go"))}','本轮公开 GoDoc 原文')]
        if req=='cumulative_audit':e+=sum((tev(i) for i in review_ranges[8]),[])
        R['requirement_checks'].append({'delivery_id':name,'source_snapshot':SID[name],'requirement_id':req,'status':'passed','method':'inspection' if req=='documentation' else 'test','reason':req_reasons[req],'evidence':e})

for d in S['deliveries']:
    name=d['delivery_id'];o=d['message_orders'][0];m=M[o-1];k=list(SN).index(name);rawsnap=I['delivery_snapshots'][k]
    stages=[x for x in R['stage_attempts'] if x['delivery_id']==name]
    required=d['required_stages'];good=[x for x in stages if x['stage'] in required and x['status']=='passed' and x['source_snapshot']==SID[name]]
    complete=all(any(x['stage']==s for x in good) for s in required)
    finished=max((x['result_observed_at'] for x in good if x['result_observed_at']),key=dt) if complete else None
    node_indices=[j for j,n in enumerate(A['nodes']) if n['message_order']==o]
    route_indices=[j for j,n in enumerate(A['routes']) if n['message_order']==o]
    external_locator='; '.join([f'$.nodes[{j}]' for j in node_indices]+[f'$.routes[{j}]' for j in route_indices]+['$.invalidations','$.root_coverage','$.business_actions_complete'])
    evidence=[ev('collection/verification/ariadne-execution.json',external_locator,'实际外部全序列：全部节点历史、路由、失效及内部会话定位；不以最终 node_executions 代替','collector'),
      ev('evidences/collect-input.json',f'$.delivery_snapshots[{k}]; $.run','原始运行归档入口的本轮候选、snapshot_at 与 run；已核验与收集入口对应字段完全一致'),ev('evidences/messages.json',f'$[{o-1}]','真实接收与截止事件'),
      ev('collection/verification/source-inspection.json',f'$[{k}]','同一受评源码范围的内容指纹；T8/T9 内容一致','collector')]+tev(binding[o])
    root_refs=[n for n,l in enumerate(root_lines,1) if json.loads(l).get('turn_id')==m['turn_id'] and json.loads(l).get('type') in ['turn.received','completion_gate.evaluated','runtime_output.emitted']]
    evidence+=[ev(root,'L'+str(n),'原始本轮接收、Completion 或实际输出事件') for n in root_refs]
    if o==9:evidence+=[ev('result.json','$.status; $.errors; $.ended_at','原样保留 finished_with_errors、T3/T4/T7/T9 退出错误及入口时间冲突')]
    paths=sorted({r['path'] for x in T if order(x['submitted_at'])==o for refs in x['evidence'].values() for r in refs})
    evidence+=[ev(p,f'L1-L{len(lines(p))}','本轮内部实际根/子会话工具归档范围，核验候选动作与业务结果') for p in paths]
    starts=[x['started_at'] or x['submitted_at'] for x in stages if x['started_at'] or x['submitted_at']]
    R['deliveries'].append({'delivery_id':name,'source_snapshot':SID[name],'artifact_id':next((x['artifact_id'] for x in stages if x['artifact_id']),None),
      'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if d['deadline']['event']=='run_end' else m['turn_ended_at'],
      'snapshot_at':rawsnap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':x['evidence'][:1]} for x in stages],
      'started_at':min(starts,key=dt) if starts else None,'finished_at':finished,'evidence':evidence})

# Usage is incremental per real model response, not the cumulative turn/thread counter.
usage_seen={};usage_audit=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    us=[]
    for n,l in enumerate(p.read_text().splitlines(),1):
        e=json.loads(l)
        if e.get('type')!='token_usage_record':continue
        x=e['payload'];u=x['usage'];key=(x['session_id'],x['turn_id'],x['response_id']);assert key not in usage_seen
        usage_seen[key]=u;us.append(x)
        R['model_usage'].append({'message_order':order(e['timestamp']),'session_id':x['session_id'],'call_id':x['turn_id']+':'+x['response_id'],'usage_scope':'call',
            **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            'evidence':[ev(str(p.relative_to(B)),f'L{n}; $.payload.usage; $.payload.response_id','实际逐模型响应 usage；输入含缓存子集，推理是输出子集，均不再重复相加')]})
    assert us
    sums={k:sum(x['usage'][k] for x in us) for k in ['input_tokens','output_tokens']}
    assert all(sums[k]==us[-1]['thread_token_usage'][k] for k in sums)
    usage_audit.append({'path':str(p.relative_to(B)),'session_id':us[-1]['session_id'],'model_response_count':len(us),'summed_usage':sums,'matches_last_thread_totals':True})

R['stage_attempts'].sort(key=lambda x:dt(x['submitted_at']) if x['submitted_at'] else dt(I['run']['started_at']))
intervals=sorted((exact_seconds(x['submitted_at']),exact_seconds(x['finished_at'] or I['run']['ended_at'])) for x in R['stage_attempts'] if x['task_id'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
R['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
  'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in R['messages']],
  'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in R['deliveries']],
  'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':elapsed(x['started_at'],x['finished_at'])} for x in R['stage_attempts']],
  'platform_wait_seconds':float(sum((b-a for a,b in merged),Decimal(0))),
  'total_tokens':sum(x['input_tokens']+x['output_tokens'] for x in R['model_usage']),'token_usage_complete':True}
R['limitations']=[
 '保留入口 run.status=finished。result.json $.status=finished_with_errors，$.errors 为 message 3/4/7/9 failed；该文件 ended_at=2026-12-05T13:45:15.663Z 比入口多 1 ms，运行边界直接采用入口 13:45:15.662Z。',
 'T3/T4/T7/T9 CLI exit_code=1，但原始 stdout 有对应有效 session/turn failed 终态。T3/T7 节点五阶段 CI 门禁含本轮未要求阶段；T4/T9 节点输出 JSON Schema 错误。独立保留实际单测/review/平台成功，不由框架退出清零。',
 'T1 waiting 的 turn_ended_at=null；messages.json 原已记录的 responded_at 保留，未将 cli_returned_at/waiting_dispatch_boundaries 当回复或截止。T2 仅依据外部等待边界验证投递顺序。',
 '本次 --summary-only-context 参数已被 CLI 接受，实际 Completion 求值证明机制开启；参数不是 Runtime.context 内部读取证据，不声称读取其内部设置。',
 '原始 events.jsonl 及外部全序列证明 T9 只有 ci_test，未提交 AB、CD 或独立基线模拟编译；不造 attempt 或 wait trace。未要求的实际本地构建/附加测试仍保留。',
 '本次候选以 verification/source-inspection.json 的 10 个原始源/测试/文档文件形成 collector 内容指纹，单独保留实际 dev_sim source/test/review ID。运行器 archive_tree_sha256 未当作运行时声明。T8/T9 同一范围内容逐文件一致。',
 '混合命令内部 UT/build/回归缺精确子命令执行事件，started_at/finished_at=null，parameters.command_interval 保留已核验整体区间；Write/Edit 部分没有 CommandExecution 起止，过程按实际读写与验证动作建立边界。',
 '本地测试命令的 CommandExecution 常同时覆盖环境/文件动作或 echo 退出码，整体区间保留在 command_interval；不能当作内部 go test 精确区间。T9 call_08atst74pvt4cnu51jhmii82 同时执行 UT/build/再 UT/coverage/verbose，索引提示 stage_command/ci.compile 与实际业务范围不符，内部三个阶段保留 command_container_ref 和各自退出码，不修改索引。',
 '节点 attempt.completed_at、execution_manifest.ended_at、内部事件存在外层时间冲突/延迟，例如 T3 ci_test manifest 于07:39:59结束但原始同会话08:09仍有实际业务动作；阶段时点采用内部原始事件，不硬取外层较早结束。',
 '独立 regression-tests-probe.log 的较宽正则触发旧 TestColor_Fprintln_Newline 在隔离运行中的颜色环境断言失败；新增回归全部通过，另存更精确筛选 regression-tests-new-only.log 的 exit=0。此独立验证不补记运行时 CI。',
 'T6 额外定向命令 call_rx8pt849w39d4fb9i2qdae9f 实际触发旧 TestColor_Fprintln_Newline 的颜色断言失败，原始证据保存在对应 failed attempt；随后精确筛选与规定全包命令均成功。T6 编辑前单测绑定早期候选，未充作本轮最终候选测试。',
 'T9 功能测试原始平台响应仅含 suite/service/env，不直接返回 deployment ID；已按完整同一环境服务的实际部署顺序、无其它部署动作与候选快照绑定该就绪部署，保留关联依据。',
 '全部 121 个实际 TRAE 会话的581条逐响应 usage 已解析，与各会话最后 thread_token_usage 输入/输出累积一致；只计本次原始运行，不包含本次采证成本。']
audit={'run_id':I['run']['run_id'],'candidate_bindings':binding_report,'usage_coverage':usage_audit,
 'raw_tool_records_reconciled':len(T),'root_event_sequences_contiguous':True,'root_event_lines':len(root_lines),
 'platform_task_ids':[x['task_id'] for x in R['stage_attempts'] if x['task_id']],
 'platform_wait_calculation':{'interval_start_field':'stage_attempts.submitted_at','interval_end_field':'stage_attempts.finished_at or run.ended_at','precision':'Decimal arithmetic preserving original timestamp fractions',
    'task_intervals':[{'task_id':x['task_id'],'submitted_at':x['submitted_at'],'finished_at':x['finished_at'],'platform_created_at':x['parameters']['platform_created_at'],
        'seconds':elapsed(x['submitted_at'],x['finished_at'] or I['run']['ended_at']),'evidence':x['evidence']} for x in R['stage_attempts'] if x['task_id']],
    'union_seconds':R['summary']['platform_wait_seconds']},
 'run_result':{'path':'result.json','locator':'$.status; $.errors; $.ended_at','value':{k:json.loads((B/'result.json').read_text())[k] for k in ['status','errors','ended_at']}}}
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
jsonschema=__import__('jsonschema');schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(R)
output=pathlib.Path(I['output_file']);output.write_text(json.dumps(R,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('OUTPUT',output)
print('COUNTS',len(R['messages']),len(R['deliveries']),len(R['requirement_checks']),len(R['stage_attempts']),len(R['model_usage']))
print('PLATFORM',[(x['stage'],x['status'],x['task_id']) for x in R['stage_attempts'] if x['task_id']])
print('SUMMARY',R['summary']['wall_time_seconds'],R['summary']['platform_wait_seconds'],R['summary']['total_tokens'])
