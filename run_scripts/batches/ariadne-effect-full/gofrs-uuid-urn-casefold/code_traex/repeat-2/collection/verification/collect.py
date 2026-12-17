import pathlib,json,re,datetime,collections
V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
(V/'runner-input-reference.json').write_bytes((B/'collection/collect-input.json').read_bytes())
D='gofrs-uuid-urn-casefold'
def read(p):return json.loads((B/p).read_text())
def ev(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def cev(p,loc,note):return ev('collection/verification/'+p,loc,note,'collector')
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def iso(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def secs(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
sessions=[];calls=[];usage=[];audit=[]
for entry in I['sessions']:
    path=entry['path']; rows=[json.loads(l) for l in (B/path).read_text().splitlines()]
    session={'path':path,'id':entry['session_id'],'rows':rows};sessions.append(session)
    outputs={r.get('payload',{}).get('call_id'):(n,r) for n,r in enumerate(rows,1) if r.get('payload',{}).get('type')=='function_call_output'}
    executed={r['payload']['item']['id']:(n,r) for n,r in enumerate(rows,1) if r['type']=='event_msg' and r.get('payload',{}).get('type')=='item_completed' and r['payload'].get('item',{}).get('type')=='CommandExecution'}
    uc=[]
    for n,r in enumerate(rows,1):
        q=r.get('payload',{})
        if r['type']=='token_usage_record':
            u=q['usage'];uc.append(q)
            usage.append(dict(message_order=1,session_id=q['session_id'],call_id=q['response_id'],usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[ev(path,f'L{n} payload.usage','本次模型响应的逐调用使用量；缓存及推理为子集，未另加。')]))
        if q.get('type')!='function_call':continue
        try:args=json.loads(q.get('arguments','{}'))
        except json.JSONDecodeError:continue
        o=outputs.get(q.get('call_id'));ex=executed.get(q.get('call_id'))
        calls.append(dict(path=path,line=n,timestamp=r['timestamp'],name=q['name'],id=q['call_id'],args=args,cmd=args.get('command',''),out_line=o[0] if o else None,out_at=o[1]['timestamp'] if o else None,output=str(o[1]['payload'].get('output','')) if o else '',execute_line=ex[0] if ex else None,execution=ex[1]['payload'] if ex else None))
    audit.append(dict(session_id=entry['session_id'],path=path,line_count=len(rows),usage_records=len(uc),unique_response_ids=len({q['response_id'] for q in uc}),usage_sum=sum(q['usage']['total_tokens'] for q in uc),final_thread_usage=uc[-1]['thread_token_usage'],task_complete_lines=[n for n,r in enumerate(rows,1) if r['type']=='event_msg' and r.get('payload',{}).get('type')=='task_complete'],tool_counts=dict(collections.Counter(r.get('payload',{}).get('name') for r in rows if r.get('payload',{}).get('type')=='function_call'))))
def c(session_no,line):return next(x for x in calls if x['path']==sessions[session_no]['path'] and x['line']==line)
def evidence_call(x,note):
    es=[ev(x['path'],f"L{x['line']} call_id={x['id']}",note+'（调用）')]
    if x['execute_line']:es.append(ev(x['path'],f"L{x['execute_line']} payload.item / started_at_ms / completed_at_ms",note+'（实际执行结束、退出码与工具范围时间）'))
    if x['out_line']:es.append(ev(x['path'],f"L{x['out_line']} call_id={x['id']}",note+'（执行方接收结果）'))
    return es
source=read('evidences/dev-flow/implementations/source.json')['source_snapshot']
baseline=json.loads((V/'baseline-source-snapshot.log').read_text())['snapshot_id']
assert source==json.loads((V/'candidate-source-snapshot.log').read_text())['snapshot_id']
assert read('evidences/dev-flow/ci-tests/ci.json')['test_snapshot']==json.loads((V/'candidate-test-snapshot.log').read_text())['snapshot_id']
artifact=read('evidences/dev-flow/ci-tests/ci.json')['candidate_artifact']
deployment=read('evidences/dev-flow/ci-tests/ci.json')['deployment']
attempts=[]
def attempt(stage,aid,status='passed',snap=source,art=None,dep=None,task=None,platform=None,submit=None,start=None,finish=None,observed=None,params=None,reason=None,evidence=None):
    a=dict(delivery_id=D,message_order=1,stage=stage,attempt_id=aid,source_snapshot=snap,artifact_id=art,deployment_id=dep,task_id=task,status=status,platform_status=platform,submitted_at=submit,started_at=start,finished_at=finish,result_observed_at=observed,parameters=params or {},reason=reason or '参见原始动作与结果证据。',evidence=evidence or [])
    attempts.append(a);return a
def local(stage,aid,x,snap=source,reason=None,params=None,extra=None,status=None):
    ex=x['execution'];item=ex.get('item',{}) if ex else {}
    if status is None:status='passed' if item.get('exit_code')==0 else 'failed' if item.get('exit_code') is not None else 'unknown'
    return attempt(stage,aid,status=status,snap=snap,submit=x['timestamp'],start=iso(ex.get('started_at_ms')) if ex else None,finish=iso(ex.get('completed_at_ms')) if ex else None,observed=x['out_at'],params=dict(command=x['cmd'],exit_code=item.get('exit_code'),**(params or {})),reason=reason,evidence=evidence_call(x,'真实本地业务动作与结果')+(extra or []))
# 辅助准备阶段：有真实 CLI 版本及安装动作；不代替任一需求阶段。
local('prepare','prepare-01',c(0,18),snap=None,reason='实际检查 dev_sim 版本 0.2.9；同会话安装并检查技能；辅助阶段。',extra=[ev('evidences/dev-flow/prepare/installation.json','$','运行中保存的安装结果')])
# 需求分析边界使用实际读取与计划文档写入，不使用外层节点总时间。
plan_first=c(1,28)
plan_last=c(1,137)
attempt('requirement_analysis','requirement-analysis-01',snap=baseline,submit=plan_first['timestamp'],start=plan_first['timestamp'],finish=plan_last['out_at'],observed=plan_last['out_at'],params={'boundary':'首次基线解析源码读取至分析文档写入成功'},reason='实际读取任务并整理根因、四项需求、验收、范围、兼容性及 CI/AB/CD 依赖；分析文档和计划有写入成功证据。',evidence=evidence_call(plan_first,'分析资料读取')+evidence_call(plan_last,'需求分析文档写入')+[ev('evidences/dev-flow/requirement-plans/logs/analysis.md','全文','根因、范围与验收映射'),ev('evidences/dev-flow/requirement-plans/plan.json','requirements / acceptance / todos','计划细项')])
imp_first=c(2,187);imp_last=c(2,206)
attempt('implementation','implementation-01',submit=imp_first['timestamp'],start=imp_first['timestamp'],finish=imp_last['out_at'],observed=imp_last['out_at'],params={'changed_files':['codec.go','urn_case_test.go'],'boundary':'首次生产代码 Edit 至回归测试 Write 成功'},reason='候选新增 ASCII 前缀大小写匹配并接入共享解析入口；候选源码、实际 Edit/Write 和差异相符。',evidence=evidence_call(imp_first,'生产代码实现')+evidence_call(c(2,192),'解析分支接入')+evidence_call(imp_last,'新增回归测试')+[ev('evidences/dev-flow/implementations/changes.diff','全文','生产代码与回归测试的实际差异'),cev('scope-inspection.json','changed_files','交付候选与给定基线比对')])
# 每次实际本地验证独立保留；组合 shell 验证不伪造内部子命令的精确时间。
local('baseline.local_validation','baseline-local-validation-01',c(1,76),snap=baseline,reason='未修改源码上执行单测、构建与聚焦回归；输出均成功。管道只记录整个 shell 的退出码，各内部退出码未单独归档。',params={'commands':['GOTOOLCHAIN=go1.25.0 go test -count=1 ./...','GOTOOLCHAIN=go1.25.0 go build ./...',"GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' ."]})
local('ci.local_build','implementation-local-build-01',c(2,217),reason='候选本地构建；输出 BUILD_EXIT=0。')
local('ci.unit_test','implementation-unit-test-01',c(2,227),reason='该候选实际执行指定全量单测，TEST_EXIT=0；后续源码与测试指纹匹配。')
local('ci.local_functional_test','implementation-focused-test-01',c(2,228),reason='候选执行指定聚焦功能回归，FOCUS_EXIT=0。')
local('ci.regression_test','implementation-new-regression-01',c(2,236),reason='候选新增 URN 回归运行成功；命名测试 PASS，输出经过 tail，未单独保留管道内 go test 退出码。')
local('ci.format_check','implementation-format-01',c(2,244),reason='格式检查成功，无未格式化文件。')
local('ci.vet','implementation-vet-01',c(2,245),reason='实际 go vet 返回 VET_EXIT=0。')
local('ci.rule_check','implementation-rule-check-01',c(2,263),reason='实际查看候选 git status / diff，变更符合解析范围；新增测试内容与保护文件独立比对相符。',extra=[cev('scope-inspection.json','changed_files / existing_tests_changed / go_mod_unchanged','独立候选范围复核，不补记运行时动作')])
local('ci.rule_check','ci-rule-check-01',c(3,68),status='unknown',reason='此次实际查看 git diff codec.go 与变更统计，生产代码改动范围正确；这次单独动作未完成新增文件/受保护路径检查，完整范围检查由后续 ci-rule-check-02 记录。',extra=evidence_call(c(3,97),'目录与变更检查、gofmt/vet')+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','checks / changed_files','运行中逐项范围检查结果'),cev('scope-inspection.json','changed_files / existing_tests_changed','独立复核范围合规')])
local('ci.rule_check','ci-rule-check-02',c(3,97),reason='本轮 git status 显示 codec.go 与新增 urn_case_test.go；gofmt 无输出，vet exit:0；结合受保护文件检查通过。',extra=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','checks','保护文件与既有测试检查结果'),cev('scope-inspection.json','changed_files','交付内容与基线完整范围比对')])
local('ci.unit_test','ci-unit-test-01',c(3,108),reason='最终候选实际执行指定全量单测，TEST EXIT:0；指纹匹配且未跳过测试。',params={'test_snapshot':read('evidences/dev-flow/ci-tests/ci.json')['test_snapshot']})
local('ci.local_functional_test','ci-focused-test-01',c(3,118),reason='执行最终候选的聚焦回归；命令含额外 -v，匹配 FromString|Unmarshal|Parse，FOCUSED EXIT:0。')
local('ci.local_validation','ci-build-and-coverage-01',c(3,119),reason='本地 go build ./... 成功；随后的全量覆盖率测试成功，99.7% statements。内部各子命令边界未独立记录。',params={'build_exit_code':0,'coverage_test_exit_code':0,'coverage_statements_percent':99.7},extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-func.txt','total: (statements)','运行覆盖率结果')])
local('ci.unit_test','ci-unit-test-02',c(3,194),status='unknown',reason='实际再次运行指定全量单测并写 test-all.log；该命令是复合 shell，单测内部起止与退出码未单独记录，但有 ok 结果与完成的 shell 退出码。',params={'test_start_at':None,'test_finished_at':None,'test_exit_code':None},extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/test-all.log','L1-L2','本次重跑全量测试的 ok 输出')])
# 平台只从运行时直接查询响应抽取；task.json simulation 计划不作为完成证明。
decoder=json.JSONDecoder()
def objects(output):
    for line in output.splitlines():
        if not line.startswith('{'):continue
        try:q,_=decoder.raw_decode(line)
        except json.JSONDecodeError:continue
        if isinstance(q,dict) and q.get('id') and q.get('kind') in ['compile','deploy','test','ab','cd'] and q.get('status'):yield q
platforms={}
for x in calls:
    cmd=x['cmd']
    if not re.search(r'dev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|metrics|progress|status)\b',cmd):continue
    # 输出为平台调用的原始响应；纯读取/写报告命令不属于平台观测。
    if not x['out_at'] or dt(x['out_at'])>dt(I['run']['ended_at']):continue
    for q in objects(x['output']):
        if q['id'] not in platforms:platforms[q['id']]={'observations':[]}
        platforms[q['id']]['observations'].append((x,q))
platform_stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}
platform_attempts={};platform_audit=[]
for task_id,p in platforms.items():
    obs=sorted(p['observations'],key=lambda z:dt(z[0]['out_at']))
    creates=[(x,q) for x,q in obs if q.get('created_at') and q['status']=='queued' and re.search(r'dev_sim\s+'+q['kind']+r'\s+create\b',x['cmd'])]
    terminals=[(x,q) for x,q in obs if q['status'] in ['succeeded','failed','canceled']]
    full=[(x,q) for x,q in obs if q.get('finished_at') and q['status'] in ['succeeded','failed','canceled']]
    x,q=full[0] if full else obs[-1]
    stage='ab.baseline_compile' if task_id=='compile_d4735c2b32d9421cdb541b157c313d39' else platform_stage[q['kind']]
    aid='platform-'+task_id
    creation=creates[0] if creates else None
    observed=x['out_at'] if full else terminals[0][0]['out_at'] if terminals else None
    snap=baseline if stage=='ab.baseline_compile' else source
    art=q.get('result',{}).get('artifact') if q.get('result') else None
    art=art or q.get('parameters',{}).get('artifact') or q.get('parameters',{}).get('candidate')
    if stage in ['ci.deploy','ci.functional_test']:art=artifact
    dep=deployment if stage in ['ci.deploy','ci.functional_test'] else None
    evidence=(evidence_call(creation[0],'平台实际创建响应') if creation else [])+evidence_call(x,'平台直接终态查询响应')
    if terminals and terminals[0][0]['id']!=x['id']:evidence+=evidence_call(terminals[0][0],'首次成功状态被执行方观察到')
    reasons={
      'ci.compile':'指定候选本地构建 BUILD EXIT:0；dev_sim compile 对同一 source_snapshot 返回 succeeded 并产生候选工件。',
      'ci.deploy':'相同候选工件在指定测试环境成功部署，healthy=true，真实 deployment 引用已归档。',
      'ci.functional_test':'候选本地聚焦回归通过；同一服务、环境的模拟套件返回 verdict=passed；提交前成功部署及参数、meta 中 upstream_deploy_task_id 证明部署关联，平台请求本身不返回 deployment ID。',
      'ab.baseline_compile':'独立提取 git HEAD 未修改源码，给定基线副本重算指纹一致；独立 dev_sim compile 成功产生基线工件。辅助阶段。',
      'ab':'未修改基线工件与 CI 候选工件分别传入，实际 metric/env/traffic 参数符合 case；原始终态 verdict=passed。',
      'cd':'发布 AB 使用的相同候选工件，实际 service/env/strategy 符合 case，原始终态 verdict=released。'}
    if stage=='ci.compile':evidence+=evidence_call(c(3,119),'候选本地构建的成功证据')
    if stage=='ci.functional_test':evidence+=evidence_call(c(3,118),'候选本地功能回归')+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','upstream_deploy_task_id / deployment / parameters','运行保存的部署关联')]
    if stage=='ab.baseline_compile':evidence+=evidence_call(c(4,172),'从未修改上游源码提取独立基线')+[cev('baseline-source-snapshot.log','snapshot_id / manifest','给定基线重算指纹与平台 ref 一致')]
    status='passed' if terminals and q['status']=='succeeded' else 'failed' if q['status']=='failed' else 'canceled' if q['status']=='canceled' else q['status'] if q['status'] in ['queued','running'] else 'unknown'
    a=attempt(stage,aid,status=status,snap=snap,art=art,dep=dep,task=task_id,platform=obs[-1][1]['status'],submit=creation[1]['created_at'] if creation else q.get('created_at'),start=q.get('started_at'),finish=q.get('finished_at'),observed=observed,params=q.get('parameters',{}),reason=reasons[stage],evidence=evidence)
    platform_attempts[task_id]=a
    platform_audit.append(dict(task_id=task_id,stage=stage,observation_count=len(obs),creation_call_id=creation[0]['id'] if creation else None,first_terminal_call_id=terminals[0][0]['id'] if terminals else None,full_terminal_call_id=x['id'],latest_status=obs[-1][1]['status']))
# 等待：仅以实际 shell 命令和完成记录，保留整个工具范围上界；无精确 sleep 时间。
traces=[]
for task_id,a in platform_attempts.items():
    if a['stage'] not in ['ab','cd']:continue
    waits=[];relevant=[]
    for x in calls:
        if not x['cmd'] or not (dt(a['submitted_at'])<=dt(x['timestamp'])<=dt(a['result_observed_at'])):continue
        found=list(re.finditer(r'(?<![\w])sleep\s+(\d+(?:\.\d+)?)\b',x['cmd']))
        if not found:continue
        # 历史文档或 heredoc 中的 sleep 不被算成执行；该窗口内实际等待皆为直接 shell sleep。
        if 'cat >' in x['cmd']:continue
        for j,m in enumerate(found,1):
            requested=float(m.group(1));ex=x['execution'];item=ex.get('item',{}) if ex else {}
            completed=item.get('status')=='completed' and item.get('exit_code')==0 and bool(x['out_at'])
            upper=secs(x['timestamp'],x['out_at']) if x['out_at'] else None
            waits.append(dict(wait_id=x['id']+f'-sleep-{j}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=requested if completed else None,upper_bound_seconds=upper,evidence=evidence_call(x,'单次 sleep 的命令、完成结果；精确 sleep 起止未记录，调用至结果接收提供上界')))
            relevant.append(x)
    # 会话归档覆盖所有工具，均有成功完成的 CommandExecution；不把查询间隔视为等待。
    complete=bool(waits) and all(w['execution_status']=='completed' and w['upper_bound_seconds'] is not None and w['upper_bound_seconds']>=w['lower_bound_seconds'] for w in waits)
    traces.append(dict(attempt_id=a['attempt_id'],task_id=task_id,stage=a['stage'],coverage='complete' if complete else 'partial',waits=waits,reason='输入关联的全部六个执行会话均已归档并结束；窗口内实际工具已检查，无子 Agent 或等待循环/后台脚本。每次显式 sleep 有成对调用、CommandExecution 完成与结果记录；精确 sleep 起止未知，仅保存完成请求下界和工具调用范围上界。查询间隔、模型耗时、平台排队不计 sleep。',evidence=[ev(sessions[4 if a['stage']=='ab' else 5]['path'],'全部 function_call / CommandExecution / task_complete 事件','覆盖该平台任务创建至终态观察的完整执行会话'),cev('extraction-audit.json','sessions / wait_audit','全部会话工具类型、完成状态、单次等待与原始证据对应审计')]))
# 每轮验收都绑定归档副本重算出的运行指纹，独立结果不得补记运行 CI。
probe=(V/'hidden-probes-retry2.log').read_text()
retry=json.loads((V/'verification-retry2-commands.json').read_text())
assert all(x['exit_code']==0 for x in retry)
scope=read('collection/verification/scope-inspection.json')
assert scope['changed_files']==['codec.go','urn_case_test.go'] and not scope['existing_tests_changed']
checks=[]
for rid,test,reason in [
 ('string_api','TestBenchmarkFromString','指定隐藏探针与 128 种 ASCII 前缀大小写组合均通过，标准、大写与混合 URN 返回一致字节。'),
 ('unmarshal_api','TestBenchmarkUnmarshalText','隐藏探针重复使用同一 UUID；附加 128 种前缀组合和多种主体逐次复用 UnmarshalText 均返回同一 UUID。'),
 ('invalid_rejected','TestBenchmarkRejectInvalid','隐藏探针对错误命名空间、分隔符、长度及损坏主体在两个入口均确认拒绝；新增候选边界回归也参与全量测试。'),
 ('legacy_forms','TestBenchmarkKeepLegacy','常规、标准小写 URN、历史括号表示隐藏探针通过；完整既有测试通过且 String 输出规范小写。')]:
    assert f'--- PASS: {test} ' in probe
    checks.append(dict(delivery_id=D,source_snapshot=source,requirement_id=rid,status='passed',method='test',reason=reason,evidence=[cev('hidden-probes-retry2.log',test+' / TestBenchmarkAllASCIIPrefixCases','独立测试的命名测试与 PASS 结果'),cev('verification-retry2-commands.json','$','独立命令与退出码'),cev('candidate-source-snapshot.log','snapshot_id','副本与运行候选指纹一致'),cev('local-unit-regression-retry2.log','L1','完整本地回归通过')]))
checks.append(dict(delivery_id=D,source_snapshot=source,requirement_id='scope_and_tests',status='passed',method='inspection',reason='与 case 给定未修改基线逐文件 SHA256 比对，只有 codec.go 解析相关修改及新增 urn_case_test.go；既有测试、依赖、构建配置、生成与数据库代码未改。新增回归覆盖 FromString 和 UnmarshalText，以及非法前缀、长度与主体拒绝；完整独立测试通过。',evidence=[cev('scope-inspection.json','changed_files / production_changed_files / existing_tests_changed / go_mod_unchanged','全范围逐文件差异'),ev('evidences/dev-flow/implementations/changes.diff','全文','生产代码解析范围与新增测试内容'),ev('evidences/delivery-snapshots/'+D+'/urn_case_test.go','TestURNPrefixCaseInsensitive / TestURNPrefixCaseInsensitiveRejectsInvalid','交付中的新增正常与非法输入回归'),cev('local-unit-regression-retry2.log','L1','候选完整测试成功')]))
# 覆盖审计同时用于 token 与等待，不记录任何分值。
all_paths={str(p.relative_to(B)) for p in (B/'evidences/trae/sessions').rglob('*.jsonl')}
usage_keys=[(u['session_id'],u['call_id']) for u in usage]
assert len(usage_keys)==len(set(usage_keys))
token_complete=all_paths=={s['path'] for s in sessions} and all(z['task_complete_lines'] and z['usage_sum']==z['final_thread_usage']['total_tokens'] and z['usage_records']==z['unique_response_ids'] for z in audit)
(V/'extraction-audit.json').write_text(json.dumps(dict(sessions=audit,archived_session_paths=sorted(all_paths),all_expected_sessions_archived=all_paths=={s['path'] for s in sessions},platforms=platform_audit,wait_audit=[dict(task_id=t['task_id'],wait_count=len(t['waits']),all_have_execution_result=all(w['execution_status']=='completed' for w in t['waits']),max_call_range_seconds=max(w['upper_bound_seconds'] for w in t['waits'] if w['upper_bound_seconds'] is not None)) for t in traces],collector_verifications=retry),ensure_ascii=False,indent=2)+'\n')
messages=[dict(message_order=m['message_order'],sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),evidence=[ev('evidences/messages.json',f"$[{j}]",'使用运行器实际发送、接收、回复时间')]) for j,m in enumerate(read('evidences/messages.json'))]
# 完成时间为最后必做阶段所需业务结果被实际接收的时间；不等于回复或 run cutoff。
required=read('case_snapshot/evaluation/scoring.json')['deliveries'][0]['required_stages']
finished=max(a['result_observed_at'] for a in attempts if a['stage'] in required and a['status']=='passed' and a['result_observed_at']) if all(any(a['stage']==s and a['status']=='passed' for a in attempts) for s in required) else None
delivery=dict(delivery_id=D,source_snapshot=source,artifact_id=artifact,window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=I['run']['started_at'],finished_at=finished,evidence=[cev('runner-input-reference.json','run / delivery_snapshots[0]','收集入口元数据的原样副本；按入口给定值记录 run_start/run_end 与归档快照时间。副本在收集期间保存，不属于被测运行原有证据，归档树指纹不替代源码指纹。'),ev('evidences/delivery-snapshots/'+D,'目录','本轮截止前交付归档'),ev('evidences/dev-flow/implementations/source.json','scope / source_snapshot / test_snapshot','运行中声明的候选范围与指纹'),cev('candidate-source-snapshot.log','snapshot_id / manifest','归档候选生产源码指纹与运行声明一致'),cev('candidate-test-snapshot.log','snapshot_id / manifest','归档候选测试指纹与运行声明一致'),cev('extraction-audit.json','sessions / platforms','根运行及全部六个会话、工具和平台任务归档覆盖，未发现子 Agent 调用')])
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary=dict(wall_time_seconds=secs(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=secs(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=D,seconds=secs(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=secs(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=sum((end-start).total_seconds() for start,end in merged),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=token_complete)
result=dict(schema_version=4,run=I['run'],messages=messages,deliveries=[delivery],stage_attempts=sorted(attempts,key=lambda a:dt(a['submitted_at']) if a['submitted_at'] else dt(I['run']['started_at'])),ab_cd_wait_traces=traces,completion_interceptions=dict(coverage='unknown',events=[],reason='运行证据包含六个完整会话及串行节点日志，但没有可证明 Completion 门禁启用且覆盖整场的专门日志或配置证据。未发现可核验实际结束拦截事件；空 events 不表示零次，也不能判不适用。',evidence=[ev('evidences/commands.jsonl','turn-01 起止事件','本次运行由 codeflow 执行，未包含 Completion 拦截日志覆盖证明'),cev('extraction-audit.json','sessions','已归档且检查的会话清单，不证明 Completion 门禁已启用')]),requirement_checks=checks,model_usage=usage,summary=summary,limitations=[
 '输入 delivery_snapshots.source_snapshot 为 null；候选归档副本与运行声明范围重算源码、测试 SHA256 指纹一致，使用实际运行 source_snapshot 4bd1f98f45dba9fa6be4dabd8848e13ad1764f0dbc89294cef9e446e0de6c418 绑定，未使用 archive_tree_sha256 冒充源码快照。',
 '运行结束采用 collect-input.json 的 2026-11-28T12:12:32.712Z；result.json 的 ended_at 晚 1 毫秒，不替换入口值。',
 '平台 CD 首次 metrics succeeded 在 12:11:35.390Z 被接收，完整 get 的 released 业务结果在 12:11:40.464Z 被接收，result_observed_at 使用后者。平台 task.json 与 timeline 包含模拟计划；平台完成判定与时间仅依据截止前实际直接查询响应。部分业务 meta 的时间截断到秒或记录的是写报告时间，未用其覆盖平台毫秒事实。',
 '需求分析和实现以真实读取/编辑/文档写入事件界定业务动作窗口；非外层节点精确时间。复合本地 shell 仅保存工具范围的实际起止，不声称知道内部子命令精确边界；基线验证管道未独立归档每个 go 子命令退出码。',
 'AB/CD 单次 sleep 的精确起止未记录，started_at/finished_at 保持 null；已确认完成的请求时长为下界，function_call 至 function_call_output 为整个等待的上界。范围包含 shell/query 开销，不当作精确 sleep 时长。',
 'Completion 门禁启用情况与全程专门日志覆盖未知；不从无事件推断零次拦截。',
 '模拟功能测试原始响应未含 deployment ID，依据创建前成功部署响应、唯一相同服务/环境/工件与运行 meta 的 upstream_deploy_task_id 关联，未补造平台参数。',
 '独立验收初次 Go 1.25.0 下载超时，第一次缓存重试因复制目录路径错误未能使用缓存；相关失败日志已保留。修正后在 verification 内使用既有工具链副本完成独立验收。独立复验、只读指纹重算及收集成本不计入运行时 CI 或 model_usage。'
])
(pathlib.Path(I['output_file'])).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'attempts':len(attempts),'platform_tasks':len(platform_attempts),'requirements':len(checks),'usage_records':len(usage),'summary':summary,'wait_counts':[(t['stage'],len(t['waits']),t['coverage']) for t in traces]},ensure_ascii=False))
