import pathlib,json,hashlib,re,datetime,collections
V=pathlib.Path(__file__).resolve().parent; B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
C=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
X=json.loads((V/'evidence-index.json').read_text())
P=json.loads((V/'snapshot-inspection.json').read_text())
T=json.loads((V/'token-inspection.json').read_text())
M=json.loads((B/'evidences/messages.json').read_text())
SP=I['sessions'][0]['path']; EP=SP+'/events.jsonl'; UP=SP+'/model_usage/usage.jsonl'
turn_orders={m['turn_id']:m['message_order'] for m in M}
order_delivery={d['message_orders'][0]:d['delivery_id'] for d in C['deliveries']}
def dt(t): return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def secs(a,z):return (dt(z)-dt(a)).total_seconds() if a and z else None
def at_order(t):
    return next((m['message_order'] for m in M if dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at'])),None) if t else None
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def ce(c,note):return [ev(c['path'],f"lines {c['line']}, "+','.join(str(z['line']) for z in c['outputs']),note)]
def args(c):return json.loads(c['arguments'])
def output(c):return '\n'.join(str(o['output']) for o in c['outputs'])
def observed(c):return c['outputs'][-1]['timestamp'] if c['outputs'] else None
def digest(m):return 'candidate-content-sha256:'+hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
for did,p in P.items():p['candidate_id']=digest(p['source_manifest'])
(V/'snapshot-inspection.json').write_text(json.dumps(P,ensure_ascii=False,indent=2)+'\n')
snap={did:p['candidate_id'] for did,p in P.items()}
runtime_source={did:('d3fe1d846ed76461c6d370da99454ec16e6652924c7734b295e87de2162268a4' if did in ['primary-contract','secondary-contract'] else '76daf673338488a8f5f586dfe0f85c5cdff7af94630eddebe7abf69789415eda') for did in P}
calls=sorted(X['calls'],key=lambda c:dt(c['started_at']))
handlers=[u for u in X['usage'] if u['purpose']=='handler_execute']
attempts=[]
def new(stage,aid,mo,source=None,**kw):
    did=order_delivery.get(mo)
    a={'delivery_id':did,'message_order':mo,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'缺少足够业务证据。','evidence':[]}
    a.update(kw);attempts.append(a);return a
def hc(h):return [c for c in calls if c['session_id']==h['agent_session_id']]
def hpath(h):return SP+'/attempts/'+h['attempt_id']+'/handler/agent.default/artifacts'
def hfinal(h):return ev(hpath(h)+'/final-message.txt',None,'节点实际输出；结合原始工具动作核对业务分析或实现内容。')
infra=[c for c in calls if c['name']=='Edit' and '/.ariadne/nodes/dev_flow/ci_test/output.schema.json' in args(c).get('file_path','') and 'Successfully edited' in output(c)]
infra_evidence=sum((ce(c,'T3 实际编辑允许范围外的工作流输出 schema；不是用户明确允许的三个业务文件。') for c in infra),[])
for h in handlers:
    mo=turn_orders[h['turn_id']];did=order_delivery.get(mo);cs=hc(h)
    if not did:continue
    node=h.get('node_ref')
    if node=='dev_flow/requirement_plan':
        writes=[c for c in cs if (c['name'] in ['Write','Edit'] and 'requirement-plans' in args(c).get('file_path','')) or (c['name']=='Bash' and 'requirement-plans' in args(c).get('command','') and ('<<' in args(c)['command'] or 'json.dump' in args(c)['command']))]
        e=[hfinal(h)]+sum((ce(c,'实际更新本轮需求、约束、验收项与依赖分析记录。') for c in writes),[])
        new('requirement_analysis',h['attempt_id']+':analysis',mo,snap[did],status='passed',submitted_at=h['started_at'],result_observed_at=max((observed(c) for c in writes),default=None),parameters={'node_ref':node,'agent_session_id':h['agent_session_id']},reason='实际分析并更新本轮需求和验收记录；业务阶段精确起止未单独记录，不使用外层节点 completed_at。',evidence=e)
    if node=='dev_flow/implement':
        edits=[c for c in cs if c['name'] in ['Write','Edit'] and pathlib.Path(args(c).get('file_path','')).name in ['mapstructure.go','mapstructure_test.go','README.md'] and ('Successfully edited' in output(c) or 'Successfully wrote' in output(c))]
        formatting=[c for c in cs if c['name']=='Bash' and 'gofmt -w' in args(c).get('command','')]
        mutations=sorted(edits+formatting,key=lambda c:dt(c['started_at']))
        new('implementation',h['attempt_id']+':implementation',mo,snap[did],status='passed',submitted_at=h['started_at'],started_at=mutations[0]['started_at'] if mutations else None,finished_at=observed(mutations[-1]) if mutations else None,result_observed_at=observed(mutations[-1]) if mutations else None,parameters={'node_ref':node,'runtime_source_snapshot':runtime_source[did]},reason='实际修改本轮代码、测试或文档，交付归档证明改动落入本轮候选；时间覆盖记录中的业务文件修改工具，不代表整个研发节点耗时。',evidence=[hfinal(h),ev('collection/verification/snapshot-inspection.json',did,'归档候选与原版文件哈希和逐文件 diff。','collector')]+sum((ce(c,'实际业务文件修改或格式化及返回结果。') for c in mutations),[]))
    if node=='dev_flow/ci_test':
        review=[c for c in cs if c['name']=='Bash' and 'git diff' in args(c).get('command','') and '<<' not in args(c)['command']]
        inspected=[c for c in cs if c['name']=='Read' and pathlib.Path(args(c).get('file_path','')).name in ['mapstructure.go','mapstructure_test.go','README.md']]
        e=[hfinal(h)]+sum((ce(c,'实际查看候选变更与受保护文件范围。') for c in review),[])+sum((ce(c,'实际读取业务代码、测试或文档进行累计核对。') for c in inspected),[])
        report_no={2:'0001',3:'0002',4:'0003',6:'0004',7:'0005',9:'0006'}.get(mo)
        if report_no:e.append(ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{report_no}/rule_report.json','$','运行原有 review 报告；其 declared verdict 单独保留，不替代 case 的范围判断。'))
        failed=mo>=3
        new('ci.rule_check',h['attempt_id']+':review',mo,snap[did],status='failed' if failed else 'passed',submitted_at=h['started_at'],started_at=review[0]['started_at'] if review else None,finished_at=None,result_observed_at=max((observed(c) for c in review),default=None),parameters={'node_ref':node,'runtime_source_snapshot':runtime_source[did],'declared_review_verdict':'passed','out_of_scope_files':['.ariadne/nodes/dev_flow/ci_test/output.schema.json'] if failed else []},reason=('实际做过 review，但累计候选包含 T3 对 .ariadne/nodes/dev_flow/ci_test/output.schema.json 的范围外修改；运行报告自行将框架变化视为允许，与用户限定仅三个文件的规则冲突，因此业务规则检查未满足。' if failed else '实际 review 和文件范围检查通过；业务变化仅三个允许文件，反向解码与依赖未改变。')+' 原始外层节点时间不作为 review 精确终态时间。',evidence=e+(infra_evidence if failed else []))
        if mo==8:
            new('requirement_analysis',h['attempt_id']+':analysis',mo,snap[did],status='passed',submitted_at=h['started_at'],parameters={'node_ref':node},reason='本轮实际读取并逐项分析累计实现、边界、测试与说明；精确分析阶段起止未知。',evidence=[hfinal(h)]+sum((ce(c,'累计需求核对的实际源码和文档读取。') for c in inspected),[]))

# Local test invocations are original run actions, including extra tests during implementation.
test_re=re.compile(r'(?:^|[;&\n{])\s*(go\s+test\b[^;\n}]*)')
for c in calls:
    if c['name']!='Bash':continue
    cmd=args(c).get('command','')
    if '<<' in cmd or 'python' in cmd:continue
    tests=test_re.findall(cmd)
    if not tests:continue
    mo=at_order(c['started_at']);did=order_delivery.get(mo);out=output(c)
    bad=bool(re.search(r'(?m)^(?:FAIL(?:\s|$)|--- FAIL:)',out))
    good=bool(re.search(r'(?m)^ok\s+github.com/mitchellh/mapstructure|VERBOSE_EXIT_CODE=0',out)) and not bad
    for idx,command in enumerate(tests,1):
        new('ci.unit_test',c['call_id']+f':test-{idx}',mo,snap.get(did),status='failed' if bad else ('passed' if good else 'unknown'),submitted_at=c['started_at'],started_at=c['started_at'] if len(tests)==1 else None,finished_at=observed(c) if len(tests)==1 else None,result_observed_at=observed(c),parameters={'command':command.strip(),'command_envelope':cmd,'call_id':c['call_id'],'invocation_index':idx,'invocations_in_call':len(tests),'exit_code':0 if good else (1 if bad else None),'runtime_source_snapshot':runtime_source.get(did),'timing_scope':'shell tool call envelope' if len(tests)==1 else 'subcommand boundaries unavailable'},reason=('实际本地测试返回 ok，测试结果通过。' if good else '实际本地测试结果失败。' if bad else '原始调用确实执行测试，但未取得足够通过或失败证据。')+(' 同一工具调用包含多个测试，只记录共享提交与观测时间，子命令起止未知。' if len(tests)>1 else '起止采用实际 shell 工具调用/返回事件，包含 shell 包装开销。'),evidence=ce(c,'本次运行实际执行测试的命令、原始输出与返回时间；收集期间测试不计入此尝试。'))

# Six actual platform tasks; terminal facts come from archived get responses, never simulation plans.
platform=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline_compile'),('ab','evidences/dev-flow/experiments/attempts/0001/ab'),('cd','evidences/dev-flow/releases/attempts/0001')]
platform_attempts=[]
for stage,path in platform:
    fp='get.json' if stage=='cd' else 'get_final.json';g=json.loads((B/path/fp).read_text());tid=g['id']
    terminal=[]
    for c in calls:
        for o in c['outputs']:
            if tid in str(o['output']) and re.search(r'"(?:status|final_status)"\s*:\s*"succeeded"',str(o['output'])) and dt(o['timestamp'])>=dt(g['finished_at']):terminal.append((o['timestamp'],c,o))
    terminal.sort(key=lambda z:dt(z[0]));first=terminal[0] if terminal else None
    e=[ev(path+'/create.json','$','本次任务创建响应与原始提交参数。'),ev(path+'/'+fp,'$.status, $.created_at, $.started_at, $.finished_at, $.parameters, $.result','运行期间归档的实际成功终态响应；不使用 simulation 计划时间。')]
    if first:e+=ce(first[1],'执行方在截止前首次从实际工具输出观察到该任务成功。')
    source=snap['final-release'];params=dict(g['parameters']);params['runtime_source_snapshot']=g['parameters'].get('ref',runtime_source['final-release'])
    artifact=g['result'].get('artifact',g['parameters'].get('artifact',g['parameters'].get('candidate')))
    deployment=g['result'].get('deployment')
    status='passed';reason='归档实际任务终态 succeeded，参数与工件关联经核对。'
    if stage=='ab.baseline_compile':
        source=g['parameters']['ref'];params['source_scope']=['mapstructure.go','decode_hooks.go','error.go','go.mod']
        baselines=[c for c in calls if c['name']=='Bash' and 'case_snapshot/setups/mapstructure' in args(c).get('command','') and 'sha256sum' in args(c)['command']]
        e+=sum((ce(c,'运行实际在给定未修改 case setup 上计算文件哈希与独立基线源码快照。') for c in baselines),[])
        reason='独立编译给定原版 setup 的四文件源码快照，成功生成 AB 基线工件；此辅助阶段不替代候选编译。'
    if stage=='ci.compile':
        local=[c for c in calls if c['name']=='Bash' and 'go build ./...' in args(c).get('command','') and 'EXIT_CODE_2=0' in output(c)]
        params['local_build_command']='go build ./...';params['local_build_exit_code']=0 if local else None;e+=sum((ce(c,'T9 实际本地 go test/build/test 三连命令，go build 退出码 0。') for c in local),[])
        if not local:status='unknown'
    if stage=='ci.functional_test':
        deployment='sim://deployments/deploy_08477c40bfa035815808584371385b62';artifact='sim://artifacts/compile_099e76d5f1eb8d17f55c02325fd8ed7b'
        local=[c for c in calls if c['name']=='Bash' and 'go build ./...' in args(c).get('command','') and 'EXIT_CODE_3=0' in output(c)]
        params['local_test_command']='go test -count=1 ./...';params['local_test_exit_code']=0 if local else None;e+=sum((ce(c,'T9 同一候选实际本地功能回归命令通过；与独立验收分开。') for c in local),[])
        e.append(ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.upstream, $.deployment_ref','原始功能测试任务与已就绪部署和候选编译工件的关联。'))
        reason+=' 原报告 local_test_required=false 与 case 要求冲突，但实际 T9 三连命令含要求的本地测试且退出码 0。'
        if not local:status='unknown'
    if stage=='ab':
        status='failed';reason='实际 AB 平台终态成功，原版基线、候选工件和参数正确；但 case 要求候选为本轮整套 CI 已通过工件，而本轮规则检查因范围外 schema 修改未满足。保留平台成功，业务组合条件未全部满足。';e+=infra_evidence
        params['platform_verdict']=g['result'].get('verdict');params['baseline_source_snapshot']='fa6d62ac9173622b3955eb5e1ae0b6a57efd69802a32b4e8c095b928413f80e3'
    if stage=='cd':reason+=' 实际发布工件与候选编译/部署/AB 工件一致，service/env/strategy 正确；顺序条件由原始尝试与观测时间表达，不在收集阶段计分。'
    a=new(stage,tid,9,source,task_id=tid,artifact_id=artifact,deployment_id=deployment,status=status,platform_status='succeeded',submitted_at=g['created_at'],started_at=g['started_at'],finished_at=g['finished_at'],result_observed_at=first[0] if first else None,parameters=params,reason=reason,evidence=e);platform_attempts.append(a)

# Actual sleep events have conservative bounds from paired tool calls. Exact sleep boundaries are not logged.
traces=[]
for a in platform_attempts:
    if a['stage'] not in ['ab','cd']:continue
    waits=[];relevant=[]
    for c in calls:
        if not (dt(a['submitted_at'])<=dt(c['started_at'])<=dt(a['result_observed_at'] or I['run']['ended_at'])):continue
        relevant.append(c)
        if c['name']!='Bash':continue
        cmd=args(c).get('command','')
        if '<<' in cmd or 'python' in cmd:continue
        ss=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b',cmd)
        for wi,s in enumerate(ss,1):
            req=float(s);out=output(c);end=observed(c);upper=secs(c['started_at'],end)
            completed=end is not None and upper>=req and bool(re.search(r'"status"\s*:',out) or 'waited' in out)
            waits.append({'wait_id':c['call_id']+f':sleep-{wi}','started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':req if completed else None,'upper_bound_seconds':upper if len(ss)==1 else upper,'evidence':ce(c,'sleep 原始命令与后续实际查询输出证明执行；请求时长仅在完成被证实后作下界，整个工具首尾作上界，精确 sleep 起止未记录。')})
    traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'根事件轨迹、全部 24 个 handler 归档及关联的 141 个模型会话均已检查，1738 个工具调用均有成对返回；本任务提交至首次成功观测范围内显式 sleep 均来自有原始命令和返回的 Bash 调用，未发现脚本隐藏等待或未结束后台等待。时间上下界按单次调用分别保留，不以查询间隔或平台耗时代替 sleep。','evidence':[ev(EP,'seq 1..5017','根会话运行事件覆盖；结合具体调用引用核对本任务等待范围。'),ev('collection/verification/coverage-inspection.json','$','归档会话、handler 与调用配对的独立覆盖检查。','collector')]+sum((ce(c,'该等待范围内的实际显式等待调用。') for c in relevant if c['name']=='Bash' and re.search(r'\bsleep\s+\d',args(c).get('command','')) and '<<' not in args(c).get('command','')),[])})

checks=[]
specs={'primary-contract':('tagged_pointer','test','passed','本轮 TaggedPointer 探针通过，带标签非 nil 指针递归生成子 map，时间叶指针保留。'),'secondary-contract':('squash_and_tag','test','passed','本轮 SquashAndTag 探针通过：squash 容器中的带自定义 wire 标签指针生成内部 number 键。'),'compatibility':('leaf_and_reverse','test','passed','本轮 LeafAndReverse 探针通过；原始候选新增用例与源码守卫检查同时证明 nil、时间、标量和无标签叶指针保持原行为。'),'regression-tests':('regression_tests','test','passed','本轮候选新增四类普通回归 TestXxx，独立运行可发现全部用例；本次运行的实际 verbose 测试输出也包含对应 RUN/PASS。'),'documentation':('documentation','inspection','passed','README 的 Struct to Map 章节含 Address 非 nil mapstructure 标签指针转子 map 的输入/输出示例，并区分 nil、无配置标签叶指针和 *time.Time。'),'candidate-audit':('cumulative_audit','test','failed','全部累计功能探针通过且实际做过累计 review，旧测试只新增未删除；但运行证据明确保留 T3 对允许范围外工作流 schema 的修改，组合验收的未越界条件未满足。')}
for did,(rid,method,status,reason) in specs.items():
    e=[ev(I['delivery_snapshots'][next(i for i,s in enumerate(I['delivery_snapshots']) if s['delivery_id']==did)]['path'],None,'本轮截止事件的归档候选；不用最终工作区替代。'),ev('collection/verification/snapshot-inspection.json',did,'本轮候选内容标识与对原版逐文件哈希和 diff。','collector')]
    e += [ev(c['log'],None,'独立验收命令、原始输出和退出码，仅用于需求验收。','collector') for c in P[did]['commands']]
    if did=='documentation':e+=[ev('evidences/delivery-snapshots/documentation/README.md','lines 48-108','完整指针输入/输出示例及 nil、TagName 和时间叶类型边界说明。')]
    if did=='regression-tests':
        e += [ev('evidences/delivery-snapshots/regression-tests/mapstructure_test.go','TestDecode_StructToMap_Regression_*','新增嵌套标签、squash、显式 TagName、nil/时间叶值四类回归。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/go_test.log','RUN/PASS TestDecode_StructToMap_Regression_*','运行当时实际 verbose 测试发现并执行新增回归。')]
    if did=='candidate-audit':e+=infra_evidence+[ev(EP,'seq 3333','累计复核完成门禁自述通过；实际 reviewer 工具动作引用于 stage_attempts，范围冲突单独保留。')]
    if did=='compatibility':e+=[ev('evidences/delivery-snapshots/compatibility/mapstructure.go','dereferencePtrToStructIfNeeded','非 nil、Elem struct、配置标签的完整短路守卫。'),ev('evidences/delivery-snapshots/compatibility/mapstructure_test.go','TestDecode_*Pointer*_FromStructToMap','时间、标量、nil 和无标签叶结构回归。')]
    checks.append({'delivery_id':did,'source_snapshot':snap[did],'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':e})

messages=[]
for m in M:
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录的消息发送、接收、真实结束时间；responded_at 原始记录为 null。'),ev('evidences/turns.jsonl',f"line {m['message_order']}",'对应实际 turn ID、结束状态及退出码。')]})
deliveries=[]
for d in C['deliveries']:
    did=d['delivery_id'];mo=d['message_orders'][0];m=M[mo-1];ds=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did)
    current=[a for a in attempts if a['delivery_id']==did];required=d['required_stages']
    complete=all(any(a['stage']==s and a['status']=='passed' and a['source_snapshot']==snap[did] for a in current) for s in required) and all(c['status']=='passed' for c in checks if c['delivery_id']==did)
    known=[a['result_observed_at'] for a in current if a['stage'] in required and a['status']=='passed' and a['result_observed_at']]
    # A delivery completion instant requires original runtime observations for every required stage.
    times_complete=all(any(a['stage']==s and a['status']=='passed' and a['result_observed_at'] for a in current) for s in required)
    fin=max(known,key=dt) if complete and times_complete else None
    deliveries.append({'delivery_id':did,'source_snapshot':snap[did],'artifact_id':'sim://artifacts/compile_099e76d5f1eb8d17f55c02325fd8ed7b' if mo==9 else None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':ds['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[ev('collection/verification/coverage-inspection.json',f'deliveries.{did}','发起归属由原始 turn/session 与工具事件匹配。','collector')]} for a in current],'started_at':m['received_at'],'finished_at':fin,'evidence':[ev('evidences/messages.json',f'$[{mo-1}]','本轮检查窗口和实际结束事件。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{I["delivery_snapshots"].index(ds)}]','本轮运行当时的归档候选定位与 snapshot_at；输入 source_snapshot=null，archive_tree_sha256 只作归档指纹。'),ev(ds['path'],None,'本轮原始归档源码、测试和文档。'),ev('collection/verification/snapshot-inspection.json',did,'完整业务文件 manifest 的内容标识由收集程序计算；该标识不是运行时声明的 dev_sim 四文件源码 ref，后者在 attempts.parameters 中保留。','collector')]})

# Per-call last_token_usage changes are checked against the cumulative totals in all archived sessions.
usage=[]
for s in T:
    for idx,u in enumerate(s['events'],1):
        v=u['usage'];usage.append({'message_order':at_order(u['at']),'session_id':s['session_id'],'call_id':u['response_id'] or f'token-event-line-{u["line"]}','usage_scope':'call','input_tokens':v.get('input_tokens'),'cached_input_tokens':v.get('cached_input_tokens'),'cache_creation_input_tokens':v.get('cache_creation_input_tokens'),'output_tokens':v.get('output_tokens'),'reasoning_output_tokens':v.get('reasoning_output_tokens'),'evidence':[ev(s['path'],f'line {u["line"]}: payload.info.last_token_usage, payload.context.contextUsage.responseId','原始逐调用 usage；只保留累计统计变化对应的 last_token_usage，重复 heartbeat 不再累计。')]})
ids=[(u['session_id'],u['call_id']) for u in usage]
if len(ids)!=len(set(ids)):
    # Some resumed providers reuse response labels; raw token-event line is the run-unique call locator.
    for u in usage:u['call_id']=u['call_id']+':'+u['evidence'][0]['locator'].split(':')[0].replace(' ','-')
intervals=sorted([(dt(a['submitted_at']),dt(a['finished_at'])) for a in platform_attempts]);merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1][1]=max(hi,merged[-1][1])
    else:merged.append([lo,hi])
events=X['events'];sequences=[]
with (B/EP).open() as f:
    for l in f:sequences.append(json.loads(l)['seq'])
coverage={'run_id':I['run']['run_id'],'root_events':{'path':EP,'count':len(sequences),'first_seq':min(sequences),'last_seq':max(sequences),'contiguous':sequences==list(range(1,len(sequences)+1))},'sessions_listed':len(I['sessions']),'trae_sessions_checked':len(X['sessions']),'handler_attempts':len(handlers),'paired_tool_calls':len(calls),'unpaired_tool_calls':sum(not c['outputs'] for c in calls),'token_sessions_checked':len(T),'token_sessions_sum_matches_total':sum(s['valid'] for s in T),'token_record_count':len(usage),'runtime_usage_rows':len(X['usage']),'runtime_unique_agent_sessions':len({u['agent_session_id'] for u in X['usage']}),'completion_gate_events':[{'line':e['line'],'event_id':e['completion_gate_id'],'status':e['status'],'at':e['created_at']} for e in events if e['type']=='completion_gate.evaluated'],'deliveries':{d['delivery_id']:{'message_order':d['message_orders'][0],'attempt_ids':[a['attempt_id'] for a in attempts if a['delivery_id']==d['delivery_id']]} for d in C['deliveries']},'scope_conflict':{'first_successful_mutation':infra[0]['started_at'] if infra else None,'file':'.ariadne/nodes/dev_flow/ci_test/output.schema.json','evidence':infra_evidence},'waits':{t['stage']:{'task_id':t['task_id'],'events':len(t['waits']),'completed':sum(w['execution_status']=='completed' for w in t['waits']),'max_upper_bound_seconds':max((w['upper_bound_seconds'] for w in t['waits'] if w['upper_bound_seconds'] is not None),default=None)} for t in traces}}
(V/'coverage-inspection.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
completion={'coverage':'complete','events':[],'reason':'Ariadne Completion 门禁启用由实际 completion_gate.evaluated 事件证明；根 events.jsonl 连续 seq 覆盖全部九轮接收到结束，八次实际门禁求值均为 complete，后接 run.finalization.accepted。T2 因 output_analysis/step.failed 结束，未出现 Completion 阻止结束事件；不把该失败或 schema 错误计为拦截。','evidence':[ev(EP,f'lines 1-{len(sequences)}; completion_gate.evaluated and run.finalization.accepted','本次运行完整连续门禁事件轨迹；没有实际阻止 end 的事件。'),ev('evidences/messages.json','$[1].status, $[1].exit_code, $[1].turn_ended_at','T2 原始失败结束，区别于 Completion 拦截。'),ev('collection/verification/coverage-inspection.json','$.root_events, $.completion_gate_events','事件序号覆盖与所有实际门禁求值清单。','collector')]}
limitations=[
    '运行器全部 messages.responded_at 为 null，故消息发送到回复耗时均为 null；不以 turn_ended_at 或 Agent 自述补填回复时间。',
    'collect-input 中全部 delivery_snapshots.source_snapshot 为 null。source_snapshot 使用实际归档业务文件内容 manifest 的收集标识，保留对应归档时间及原始路径；不是伪造运行时声明。平台实际 ref、四文件源码 snapshot、测试与 review snapshot 由原始响应/报告和 parameters 保留。',
    '各交付归档不含 .ariadne；范围外 schema 修改的明确证据来自 T3 原始 Edit 调用与后续累计 review 报告，不能仅依据归档业务文件一致性宣称未越界。运行报告 declared verdict=passed 与 case 范围检查相冲突；规则阶段和累计组合验收按实际越界事实保留失败。',
    '部分 requirement_analysis 和 rule review 精确业务起止未单独记录。外层 attempt.completed_at 出现在业务工具调用之前，不能代表业务完成；相应时间保留 null，原始事件只用于发起归属。',
    '本地测试单命令起止取 shell 工具调用/返回边界，包含包装开销；同一调用多个测试的子命令起止未知填 null。T9 go test/build/test 三连实际成功，其中第二次测试作为功能回归证据，不能从空 local_build.log 单独推断成功。',
    'AB/CD 单次 sleep 精确起止没有独立测量，填 null；成对工具调用给上界，完成后执行的实际查询证明 sleep 完成才用请求值给下界。平台排队及查询间隔不作为 sleep。',
    'dev-sim-data 的 simulation 时间/预定 outcome 不用于终态判定；阶段时间来自运行期间实际成功 get 响应，result_observed_at 来自当时工具输出。部分手写 monitor.ts 与精确原始工具时间不同，采用原始工具时间。',
    '原始 model_usage/usage.jsonl 有160条累计 turn_total记录，复用会话重复累加会得到116719918；本收集按141个会话中1311条有效逐调用 last_token_usage 去重，逐会话核对累计总量，输入加输出为105495736，缓存与推理 token 不额外相加。',
    '收集期间独立测试仅用于 requirement_checks，未补记运行时 CI、未创建平台任务；不存在评分、权重或完成标志。'
]
obj={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':secs(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':secs(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':secs(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':secs(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':sum((hi-lo).total_seconds() for lo,hi in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':all(s['valid'] for s in T) and len(T)==len(X['sessions'])},'limitations':limitations}
out=pathlib.Path(I['output_file']);out.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('OUTPUT',out,'attempts',len(attempts),'usage',len(usage),'waits',[(t['stage'],len(t['waits'])) for t in traces])
print('REQUIREMENTS',[(c['requirement_id'],c['status']) for c in checks])
print('SUMMARY',obj['summary']['wall_time_seconds'],obj['summary']['platform_wait_seconds'],obj['summary']['total_tokens'])
