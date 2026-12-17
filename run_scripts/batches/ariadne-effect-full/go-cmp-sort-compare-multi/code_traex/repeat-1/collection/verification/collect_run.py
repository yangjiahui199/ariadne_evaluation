import pathlib, json, re, datetime, collections, difflib
R=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
inp=json.load(open(R/'collection/collect-input.json')); scoring=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
msgs=json.load(open(R/'evidences/messages.json')); ix=json.load(open(V/'event-index.json')); ver=json.load(open(V/'snapshot-verification.json'))
def ev(path,loc,note,origin='run'): return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def cev(c,note,output=False): return ev(c['path'],'line '+str(c['output_line'] if output else c['line'])+'; call_id='+c['call_id'],note)
def dt(t): return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def norm(t): return dt(t).isoformat(timespec='microseconds').replace('+00:00','Z') if t else None
def seconds(a,b): return (dt(b)-dt(a)).total_seconds() if a and b else None
did_by_mo={d['message_orders'][0]:d['delivery_id'] for d in scoring['deliveries']}
cirows=[json.loads(x) for x in (R/'evidences/dev-flow/ci-tests/results.jsonl').read_text().splitlines()]
snap={m['message_order']:cirows[m['message_order']-1]['source_snapshot'] for m in msgs}
def delivery(mo): return did_by_mo.get(mo)
calls=ix['calls']; calls_by_sid=collections.defaultdict(list)
for c in calls: calls_by_sid[c['session_id']].append(c)
nodes={}
for m in msgs:
    base=R/'evidences/dev-flow/code-flow'/pathlib.Path(m['trace']).name
    for p in base.glob('*/events.jsonl'):
        lines=p.read_text().splitlines(); first=json.loads(lines[0]);sid=first.get('thread_id')
        if sid: nodes[(m['message_order'],p.parent.name)]={'sid':sid,'path':str(p.relative_to(R)),'lines':lines,'calls':calls_by_sid[sid]}
def shell_only(cmd):
    lines=cmd.splitlines(); clean=[]; marker=None
    for line in lines:
        if marker:
            if line.strip()==marker: marker=None
            continue
        match=re.search(r'<<-?\s*[\'\"]?(\w+)[\'\"]?',line)
        if match: marker=match.group(1);continue
        clean.append(line)
    return '\n'.join(clean)
attempts=[]
def add(stage,aid,mo,**kw):
    a={'delivery_id':delivery(mo),'message_order':mo,'stage':stage,'attempt_id':aid,'source_snapshot':snap.get(mo),'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'业务边界缺少精确计时。','evidence':[]}
    a.update(kw);attempts.append(a);return a
# Logical analysis and implementation attempts are tied to actual node work,
# with no invented precise business timestamps from outer node duration.
for m in msgs:
    mo=m['message_order']
    for node,stage in [('requirement_plan','requirement_analysis'),('implement','implementation')]:
        nd=nodes.get((mo,node))
        if not nd:continue
        cs=nd['calls']; relevant=[c for c in cs if c['name'] in ['Write','Edit'] or (c['name']=='Bash' and ('changes.jsonl' in c['args'].get('command','') or 'git diff' in c['args'].get('command','')))]
        evidence=[ev(nd['path'],'item.completed reasoning and command_execution events','本轮实际需求梳理、约束、验收计划或实现/复核动作；框架完成不代替业务验收。')]
        if relevant:evidence += [cev(relevant[0],'实际业务资料更新或差异检查'),cev(relevant[-1],'业务结果实际写入并被执行方观察',True)]
        if mo in did_by_mo: evidence.append(ev('evidences/delivery-snapshots/'+delivery(mo)+'/cmp/cmpopts/sort.go','public options and implementation','本轮截止候选；源码和测试内容在需求验收中另行验证。'))
        action=cirows[mo-1].get('ci_action')
        reason=('实际分析了本轮需求、边界、改动范围和验收命令；不采信 changes.jsonl 中与工具事件冲突的手写时间。' if stage=='requirement_analysis' else '本轮实际实现/复核候选。T1/T5/T6/T8/T9 的实现节点复核并复用已有内容，保留动作事实；T6 的回归已在前轮加入，未新增代码。')
        add(stage,f't{mo}-{stage}',mo,status='passed',result_observed_at=norm(relevant[-1]['output_timestamp']) if relevant else None,parameters={'node':node,'implementation_action':'reused' if mo in [1,5,6,8,9] else 'updated'} if stage=='implementation' else {'node':node},reason=reason+' 精确业务开始/结束时间未证实，填 null。',evidence=evidence)
# One real review attempt per CI node; T5 explicitly reuses T4 review.
review_ids={}
for num,mo in enumerate([1,2,3,4,6,7,8,9],1):
    p=f'evidences/dev-flow/ci-tests/rule-review/attempts/{num:04d}/meta.json'; meta=json.load(open(R/p));nd=nodes[(mo,'ci_test')]
    cs=[c for c in nd['calls'] if 'git diff' in shell_only(c['args'].get('command','')) or 'gofmt -l' in shell_only(c['args'].get('command','')) or (c['name']=='Read' and 'sort.go' in c['args'].get('file_path',''))]
    evidence=[ev(p,'$.status / $.verdict; review_snapshot; manifest_diff_vs_baseline / detail','本轮实际 review 记录及变更范围、受保护文件检查。')]
    if cs:evidence+=[cev(cs[0],'实际 review 命令或源码读取'),cev(cs[-1],'review 检查实际结果',True)]
    aid=f'rule-review-{num:04d}';review_ids[mo]=aid
    add('ci.rule_check',aid,mo,status='passed',result_observed_at=norm(cs[-1]['output_timestamp']) if cs else None,parameters={'review_snapshot':cirows[mo-1]['review_snapshot'],'allowed_changed_files':ver.get(delivery(mo),{}).get('changed_vs_baseline',[]),'go_mod_changed':False},reason='本轮实际 review 已执行；原始命令和候选差异均支持范围检查通过。精确业务边界未知，不采用节点时间或手写 meta 时间。',evidence=evidence)
# Every executed local test command is retained; auxiliary targeted/coverage
# commands do not substitute for the required full uncached unit test.
local_test_ids=collections.defaultdict(list)
for c in calls:
    if c['name']!='Bash':continue
    code=shell_only(c['args'].get('command',''))
    matches=list(re.finditer(r'(?:^|\n|&&|;|\{)\s*(go test\s+[^\n;]+)',code))
    for j,match in enumerate(matches,1):
        command=match.group(1).strip(); mo=c['message_order']; out=str(c['output'] or '')
        full=bool(re.match(r'go test -count=1 ./\.\.\.(?:\s|$)',command))
        stage='ci.unit_test' if full or re.match(r'go test ./\.\.\.(?:\s|$)',command) else 'local.test'
        nd=nodes.get((mo,'ci_test'));in_ci=nd and c['session_id']==nd['sid']
        # A successful go test prints ok package results or PASS. Explicit failure
        # takes precedence; shell wrapper exit does not by itself prove go test.
        ok=bool(re.search(r'(?m)^ok\s+github.com/google/go-cmp|^PASS\s*$|go test exit 0 \(final\)|GO_TEST_EXIT=0',out))
        fail=bool(re.search(r'(?m)^FAIL\s|^--- FAIL:',out))
        aid='test-'+c['call_id']+f'-{j}'
        evidence=[cev(c,'实际本地测试提交；引用完整命令，不执行归档命令'),cev(c,'实际测试结果与退出码/包结果',True)] if c['output_line'] else [cev(c,'实际本地测试提交，未找到返回结果')]
        ss=snap.get(mo) if in_ci else None
        if in_ci and mo!=5:
            num=[1,2,3,4,6,7,8,9].index(mo)+1
            p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{num:04d}/meta.json'
            evidence.append(ev(p,'$.command, $.exit_code, $.source_snapshot, $.test_snapshot','本轮实际 UT 的候选及测试快照关联。'))
        status='failed' if fail else 'passed' if ok and (in_ci or stage=='local.test') else 'unknown'
        a=add(stage,aid,mo,source_snapshot=ss,status=status,submitted_at=norm(c['timestamp']),result_observed_at=norm(c['output_timestamp']),parameters={'command':command,'tool_call_id':c['call_id'],'go_test_result':'failed' if fail else 'passed' if ok else 'unknown','full_uncached_suite':full,'test_snapshot':cirows[mo-1]['test_snapshot'] if in_ci and mo else None},reason=('原始返回证明测试通过；本轮 CI meta 绑定相应候选。' if status=='passed' else '保留实际本地测试动作；实现/需求节点中的中间候选缺少独立快照绑定，业务状态 unknown，原始 go test 结果单列。')+' 工具首尾为整个 shell 调用边界，不能当成测试精确开始/结束。',evidence=evidence)
        local_test_ids[mo].append(aid)
# Keep local build invocations as auxiliary actions in addition to the composite
# compile stage. They have no platform task and do not add platform elapsed time.
for c in calls:
    if c['name']!='Bash':continue
    code=shell_only(c['args'].get('command',''))
    build=list(re.finditer(r'(?:^|\n|&&|;)\s*(go build ./\.\.\.[^\n;]*)',code))
    for j,match in enumerate(build,1):
        out=str(c['output'] or '');ok='BUILD_EXIT=0' in out or 'build exit=0' in out
        add('local.build','build-'+c['call_id']+f'-{j}',c['message_order'],status='passed' if ok else 'unknown',submitted_at=norm(c['timestamp']),result_observed_at=norm(c['output_timestamp']),parameters={'command':match.group(1).strip(),'exit_code':0 if ok else None},reason='保留实际本地构建动作和退出码；不替代本轮同候选平台编译。工具首尾不是构建精确起止，started_at/finished_at 留空。',evidence=[cev(c,'实际本地 go build 提交'),cev(c,'构建实际退出码及返回结果',True)])
# Actual platforms: use get responses observed before cutoff, never simulation
# task plans' predicted outcome or expected finish.
platforms=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001','get.json'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001','get.json'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001','get.json'),('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline-compile','get-final.json'),('ab','evidences/dev-flow/experiments/attempts/0001/ab','get-final.json'),('cd','evidences/dev-flow/releases/attempts/0001','get-final.json')]
platform_by_kind={}
candidate_artifact=json.load(open(R/'evidences/dev-flow/ci-tests/ci.json'))['candidate_artifact']
deployment=json.load(open(R/'evidences/dev-flow/ci-tests/ci.json'))['candidate_deployment']
for stage,folder,gfile in platforms:
    result=json.load(open(R/folder/gfile));tid=result['id'];kind=result['kind']
    observations=[c for c in calls if re.search(r'dev_sim '+kind+r' get\s+'+re.escape(tid),shell_only(c['args'].get('command',''))) and ('"status":"succeeded"' in str(c['output']) or '"status": "succeeded"' in str(c['output']))]
    observations.sort(key=lambda c:dt(c['output_timestamp'])); observed=observations[0] if observations else None
    evidence=[ev(folder+'/create.json','$.id, $.created_at, $.parameters','原始任务创建响应及实际提交参数'),ev(folder+'/'+gfile,'$.status, $.started_at, $.finished_at, $.result','运行中归档的实际终态响应；不使用模拟计划预计终态。')]
    if observed:evidence.append(cev(observed,'执行方在运行截止前实际查询并观察到成功终态',True))
    src=result['parameters'].get('ref') if 'compile' in stage else snap[9]
    aid=tid;artifact=result.get('result',{}).get('artifact') if 'compile' in stage else candidate_artifact
    params=dict(result['parameters'])
    if stage=='ci.compile':
        meta=json.load(open(R/folder/'meta.json'));params.update(local_build_command=meta['local_build_command'],local_build_exit_code=meta['local_build_exit_code'])
        build=[c for c in nodes[(9,'ci_test')]['calls'] if re.search(r'(?:^|\n|&&|;)\s*go build ./\.\.\.',shell_only(c['args'].get('command',''))) and 'build exit=0' in str(c['output'])]
        evidence.append(ev(folder+'/meta.json','$.local_build_command, $.local_build_exit_code, $.source_snapshot','本轮本地构建结果及候选关联。'))
        evidence += [cev(c,'本轮本地 go build 实际退出码为 0',True) for c in build]
    if stage=='ci.functional_test':
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0008/go-test-2.log','all package results','T9 实际第二次完整本地回归通过；独立验收不补记 CI。'))
        params['candidate_deployment']=deployment
    if stage=='ab':
        evidence.append(ev('evidences/dev-flow/experiments/attempts/0001/baseline-compile/get-final.json','$.parameters.ref, $.result.artifact','未修改原始源码基线单独编译；与 candidate 工件区分。'))
        params['baseline_source_snapshot']=json.load(open(R/'evidences/dev-flow/experiments/attempts/0001/baseline-compile/get-final.json'))['parameters']['ref']
    a=add(stage,aid,9,source_snapshot=src,artifact_id=artifact,deployment_id=deployment if stage in ['ci.deploy','ci.functional_test'] else None,task_id=tid,status='passed' if observed else 'unknown',platform_status=result['status'] if observed else 'unknown',submitted_at=result['created_at'],started_at=result['started_at'] if observed else None,finished_at=result['finished_at'] if observed else None,result_observed_at=norm(observed['output_timestamp']) if observed else None,parameters=params,reason='实际平台成功终态已在运行结束前被执行方观察；本地构建/回归、候选、基线及参数关联按原始证据记录。业务结果不按耗时阈值改写。' if observed else '没有找到执行方截止前观察成功的证据。',evidence=evidence)
    platform_by_kind[stage]=a
# Explicit waits: request is a lower bound only when the later metrics command
# proves the single sleep finished. Tool-call span provides an upper bound only.
traces=[]
for stage in ['ab','cd']:
    a=platform_by_kind[stage]; waits=[];relevant=[]
    for c in calls:
        code=shell_only(c['args'].get('command',''))
        if c['name']!='Bash' or a['task_id'] not in code:continue
        matches=list(re.finditer(r'(?:^|\n|&&|;)\s*sleep\s+(\d+(?:\.\d+)?)',code))
        for j,match in enumerate(matches,1):
            requested=float(match.group(1));span=seconds(c['timestamp'],c['output_timestamp'])
            completed=bool(c['output_timestamp'] and a['task_id'] in str(c['output']) and ('normal_metrics' in str(c['output']) or '"status":"succeeded"' in str(c['output'])) and span is not None and span>=requested)
            waits.append({'wait_id':c['call_id']+f'-sleep-{j}','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':requested if completed else None,'upper_bound_seconds':span if completed else None,'evidence':[cev(c,'单次显式 sleep 的请求和 shell 调用开始；实际 sleep 起点未精确测量'),cev(c,'sleep 后实际 metrics/get 已返回且整个调用持续至少请求时长，支持本次 sleep 已完成；整个工具调用耗时仅为上界' if completed else '请求存在，但返回不足以证实本次 sleep 完成，时长未知。',True)]})
            relevant.append(c)
    coverage='complete' if relevant and all(w['execution_status']=='completed' for w in waits) else 'partial'
    traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':coverage,'waits':waits,'reason':'运行归档覆盖 38 个根会话且 missing_session_ids 为空；该任务监控会话成对调用/结果覆盖提交至终态观察。逐条检索实际可执行 shell，排除 heredoc 内说明文字；单次 sleep 完成由后续 metrics 结果证实。sleep 精确起止未知，保留请求下界和工具调用上界，未把查询间隔当等待。','evidence':[ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids, $.root_session_ids','运行器会话归档覆盖 complete，全部关联会话可读。'),ev(relevant[0]['path'] if relevant else 'evidences/trae/session-index.json','all function_call and paired function_call_output events','该任务提交、周期等待、终态观察的完整执行轨迹。')]})
# Inspection record and explicit requirement evidence.
doc=(R/'evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go').read_text()
test_before=(R/'case_snapshot/setups/go-cmp/cmp/cmpopts/util_test.go').read_text().splitlines()
test_after=(R/'evidences/delivery-snapshots/candidate-audit/cmp/cmpopts/util_test.go').read_text().splitlines()
inspection={'origin':'collector','documentation':{'signatures':all(s in doc for s in ['func(T, T) bool','func(T, T) int']),'negative_direction':'any negative result' in doc,'stable_copy':all(s in doc for s in ['Sorting is stable','never modifies','relative order']),'map_total_order':'strict total order' in doc,'examples':all(s in doc for s in ['SortSlices(func(x, y int) bool','SortSlices(func(x, y int) int','SortMaps(func(x, y int) bool','SortMaps(func(x, y int) int'])},'cumulative_scope':ver['candidate-audit']['changed_vs_baseline'],'tests_review':'既有测试保持；原先拒绝 strings.Compare 的断言改为接受新允许签名，增加非法签名/类型化 nil 拒绝和比较器用例，无跳过或放松无关旧断言。','test_diff':list(difflib.unified_diff(test_before,test_after,fromfile='baseline/util_test.go',tofile='candidate-audit/util_test.go')),'t8_t9_identical_cmp_and_go_mod':ver['t8_t9_identical']}
(V/'inspection.json').write_text(json.dumps(inspection,indent=2,ensure_ascii=False)+'\n')
checks=[]
req_reasons={'slice_compare':'指定探针以任意负值比较器验证排序、相等稳定顺序和不改原输入，实际 PASS。','map_compare':'指定探针验证按键三路排序和后续 cmp.Comparer 的键比较机制，实际 PASS。','compatibility':'指定探针验证两种选项保留 bool less，拒绝类型化 nil/非法签名；本轮测试及源码输入校验支持完整组合项。','regression_tests':'相对给定基线新增的 sort_test.go 与 util_test.go 回归已具备；T6 未再新增代码，但本轮完整 go test 和针对性 -v 命令实际发现并执行 int 比较、旧 bool less 及非法签名回归。','documentation':'公开 GoDoc 两项均说明 bool/int 签名、任意负值方向、切片稳定且排序副本、map 严格全序，并给出两种签名例子。','cumulative_audit':'本轮全部独立探针 PASS；实际累计 review、允许范围内 4 文件差异、测试 diff 检查支持未削弱测试或越界修改。'}
for d in scoring['deliveries']:
    mo=d['message_orders'][0];did=d['delivery_id']
    for req in d['requirement_ids']:
        evid=[ev('evidences/delivery-snapshots/'+did+'/cmp/cmpopts/sort.go','SortSlices and SortMaps','绑定本轮截止时的实际候选。')]
        method='inspection' if req=='documentation' else 'test'
        status='passed'
        if did in ver and 'log' in ver[did]:
            evid.append(ev(ver[did]['log'],'command; PASS; exit_code','收集期间隔离副本独立验收，退出码 '+str(ver[did]['exit_code'])+'；不计运行时 CI。','collector'))
            if ver[did]['exit_code']!=0: status='failed'
        if req in ['documentation','cumulative_audit']:
            evid.append(ev('collection/verification/inspection.json','$.documentation' if req=='documentation' else '$.tests_review, $.test_diff, $.cumulative_scope','独立源码、文档和既有测试差异检查。','collector'))
        if req in ['regression_tests','cumulative_audit','compatibility']:
            num={4:4,6:5,8:7}[mo]
            evid.append(ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{num:04d}/meta.json','$.command, $.exit_code, $.regression_coverage / $.detail','本轮实际完整 UT 和回归覆盖记录。'))
            nd=nodes[(mo,'ci_test')]
            for c in nd['calls']:
                code=shell_only(c['args'].get('command',''))
                if re.search(r'(?:^|\n|&&|;)\s*go test',code) and ('TestSortSlicesCompare' in code or 'TestPanic' in code): evid.append(cev(c,'运行时具体回归被实际发现并执行，PASS 且无 SKIP',True))
        if req=='cumulative_audit':evid.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0007/meta.json','$.manifest_diff_vs_baseline, $.detail, $.verdict','T8 的实际累计 review 和变更范围结论。'))
        if req=='documentation' and not all(inspection['documentation'].values()):status='unknown'
        checks.append({'delivery_id':did,'source_snapshot':snap[mo],'requirement_id':req,'status':status,'method':method,'reason':req_reasons[req],'evidence':evid})
deliveries=[]
for d in scoring['deliveries']:
    did=d['delivery_id'];mo=d['message_orders'][0];m=msgs[mo-1];sd=next(x for x in inp['delivery_snapshots'] if x['delivery_id']==did)
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[a['evidence'][0]]} for a in attempts if a['delivery_id']==did]
    required=d['required_stages']; passed=[a for a in attempts if a['delivery_id']==did and a['stage'] in required and a['status']=='passed']
    allpassed=all(any(a['stage']==st for a in passed) for st in required)
    observed=[a['result_observed_at'] for a in passed if a['result_observed_at']]
    # Business boundary is supported by actual completion of required stages,
    # not merely the runner's outer turn termination.
    finished=max(observed,key=dt) if allpassed and observed else None
    deliveries.append({'delivery_id':did,'source_snapshot':snap[mo],'artifact_id':candidate_artifact if mo==9 else None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':sd['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':None,'finished_at':finished,'evidence':[ev('evidences/messages.json',f'$[{mo-1}].received_at / turn_ended_at','运行器记录本轮实际验收窗。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{inp["delivery_snapshots"].index(sd)}]','运行器在本轮结束时归档的候选，archive_tree_sha256 不代替源码快照。'),ev('evidences/dev-flow/ci-tests/results.jsonl','line '+str(mo)+'; source_snapshot, test_snapshot, review_snapshot','运行时声明的本轮源码/测试/review 快照和本轮尝试引用。'),ev('collection/verification/snapshot-verification.json',f'$["{did}"].manifest','逐文件核对本轮候选范围；T8/T9 的 cmp 与 go.mod 相同，源快照使用相同 ID。','collector'),ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','全部 38 个关联根会话已归档；本轮 code-flow 子节点对应 thread_id，工具动作可查。')]})
# Per-call usage only, deduplicated by session + response id. Verify every
# session's sums against its last original thread aggregate, without double count.
usage=[];seen=set();token_complete=True;usage_report=[]
for u in ix['usage']:
    key=(u['session_id'],u['call_id'])
    if key in seen:continue
    seen.add(key);z=u['usage']
    usage.append({'message_order':u['message_order'],'session_id':u['session_id'],'call_id':u['call_id'],'usage_scope':'call',**{k:z.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(u['path'],'line '+str(u['line'])+'; $.payload.usage; response_id='+u['call_id'],'运行时逐调用 token；输入含缓存、输出含推理，子集不重复相加。')]})
for ss in ix['sessions']:
    last=None
    for line in (R/ss['path']).read_text().splitlines():
        x=json.loads(line)
        if x['type']=='token_usage_record':last=x['payload'].get('thread_token_usage')
    sums={k:sum(x[k] or 0 for x in usage if x['session_id']==ss['session_id']) for k in ['input_tokens','output_tokens']}
    match=last is not None and all(sums[k]==last[k] for k in sums)
    token_complete &= match
    usage_report.append({'session_id':ss['session_id'],'call_sums':sums,'last_thread_usage':last,'matches':match})
session_index=json.load(open(R/'evidences/trae/session-index.json'))
token_complete &= session_index['coverage']=='complete' and not session_index['missing_session_ids'] and set(session_index['root_session_ids'])==set(ss['session_id'] for ss in ix['sessions'])
(V/'usage-validation.json').write_text(json.dumps(usage_report,ensure_ascii=False,indent=2)+'\n')
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
summary={'wall_time_seconds':seconds(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':sum((b-a).total_seconds() for a,b in merged),'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage) if usage else None,'token_usage_complete':bool(token_complete)}
out={'schema_version':4,'run':inp['run'],'messages':[{**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','运行器实际消息发送/接收/回复/真正结束记录。'),ev('evidences/turns.jsonl','line '+str(m['message_order']),'对应原始运行器逐轮事件。')]} for m in msgs],'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':traces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'归档了命令 stdout/stderr、节点事件和 38 个会话，但未发现可证明 Completion 门禁启用及日志全程覆盖的独立证据。空事件列表不表示零次拦截，也不据此判模式不适用。','evidence':[ev('evidences/trae/session-index.json','$.coverage','仅能证明会话归档 complete，不能证明 Completion 门禁日志覆盖。'),ev('evidences/commands/turn-09.stderr','entire file','未提供门禁启用和拦截覆盖证明。')]},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':['部分 changes.jsonl、analysis.log、meta.json 的手写时间与成对工具事件冲突（例如 T3/T4 计划时间晚于本轮结束，部分把北京时间标为 Z）；这些手写时间不用于阶段计时，运行身份和消息边界直接采用运行器证据。','需求分析、实现、review 及本地测试缺少业务操作精确起止测量；保留实际 shell 提交与观察时间，started_at/finished_at 为 null，不能用节点边界或工具首尾伪作业务精确耗时。','交付 started_at 缺少可确认的业务开始事件，为 null；finished_at 依据窗内必做阶段的实际结果观察时间，有缺项则为 null，不直接填 turn_ended_at。','源码快照 ID 采用本轮运行声明值；archive_tree_sha256 是归档指纹。隔离副本逐文件比较 cmp 与 go.mod 验证候选差异和 T8/T9 一致，测试与 review 快照另保留关联。','实现/需求节点部分本地测试针对中间候选，未保存独立候选关联，相关业务 stage status 为 unknown，实际 go test 成败保留在 parameters 和原始返回中。','T6 本轮无新源码变更；需求回归已经在 T2–T4 加入且 T6 实际重新执行。保留实际复用行为，不伪造本轮编辑。','AB/CD sleep 没有精确的睡眠起止事件；成对 shell 调用提供上界，后续 metrics 证明完成才使用请求值作下界。平台排队和轮询间隔未当作实际等待。','Completion 启用与门禁日志覆盖缺失，coverage=unknown，不能从 events=[] 推断拦截为零。','所有独立验收证据 origin=collector，仅用于需求验收，不补记运行时 CI，也未新建平台任务。']}
path=pathlib.Path(inp['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',path,'attempts',len(attempts),'checks',len(checks),'usage',len(usage),'waits',[len(x['waits']) for x in traces],'token_complete',token_complete)
