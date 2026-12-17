import json,pathlib,re,datetime,collections,hashlib,difflib
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
inp=json.loads((B/'collection/collect-input.json').read_text()); criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
idx=json.loads((V/'evidence-index.json').read_text()); inspection=json.loads((V/'snapshot-inspection.json').read_text()); manifests=json.loads((V/'snapshot-manifests.json').read_text())
msgs=json.loads((B/'evidences/messages.json').read_text()); calls=idx['calls']; dec=json.JSONDecoder()
def ev(path,locator,note,origin='run'): return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def ce(c,note='实际工具调用及其返回结果'):
    return ev(c['path'],f"lines {c['line']},{c['output_line']}; call_id={c['id']}",note)
def dt(t): return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def objects(s):
    for m in re.finditer(r'\{',str(s)):
        try:d,n=dec.raw_decode(str(s)[m.start():])
        except (ValueError,TypeError):continue
        if isinstance(d,dict):yield d
def read(p):return json.loads((B/p).read_text())
order_delivery={d['message_orders'][0]:d['delivery_id'] for d in criteria['deliveries']}
phase={}; phase_paths={}
for p in sorted((B/'evidences/dev-flow/code-flow').rglob('events.jsonl')):
    sid=json.loads(p.open().readline())['thread_id'];phase[sid]=p.parent.name;phase_paths[sid]=str(p.relative_to(B))
for c in calls:c['phase']=phase.get(c['session_id'])

# Recover runtime source/test IDs from the local evidence, then bind the whole
# archived tree by its matching runtime manifest. IDs are not archive hashes.
snapids={}; testids={}; reviewids={}
for n in [2,3,4,6,7,8,9]:
    number={2:1,3:2,4:3,6:4,7:5,8:6,9:7}[n]
    meta=read(f'evidences/dev-flow/ci-tests/unit-test/attempts/{number:04d}/meta.json')
    snapids[n]=meta['code']['source_snapshot'];testids[n]=meta['code']['test_snapshot']
    reviewids[n]=read(f'evidences/dev-flow/ci-tests/rule-review/attempts/{number:04d}/meta.json')['code']['review_snapshot']
source_files=['color.go','color_windows.go','doc.go','go.mod','go.sum']
inspection_notes=[]
for n,did in order_delivery.items():
    files=inspection[did]['files']; rm=manifests[reviewids[n]]
    expected={e['path']:e['sha256'] for e in rm['data']['manifest']}
    assert expected==files,(did,'runtime manifest/archive mismatch')
    base=B/'case_snapshot/setups/color'; old=(base/'color_test.go').read_text().splitlines();new=(B/f'evidences/delivery-snapshots/{did}/color_test.go').read_text().splitlines()
    removed=[l for l in difflib.unified_diff(old,new) if l.startswith('-') and not l.startswith('---')]
    inspection_notes.append({'delivery_id':did,'runtime_source_snapshot':snapids[n],'runtime_test_snapshot':testids[n],'runtime_review_snapshot':reviewids[n],'matches_runtime_manifest':True,'changed_files':inspection[did]['changed_files'],'existing_test_lines_removed':removed,'scope':'source: color.go,color_windows.go,doc.go,go.mod,go.sum; tests: color_test.go; full review: ten archived files excluding runtime directories','runtime_manifest_evidence':rm['call']})
    assert not removed
assert inspection['candidate-audit']['files']==inspection['final-release']['files']
baseline=read('evidences/dev-flow/worktree/baseline.json')['review_snapshot']['manifest']
assert all(hashlib.sha256((B/'case_snapshot/setups/color'/e['path']).read_bytes()).hexdigest()==e['sha256'] for e in baseline)
(V/'candidate-review.json').write_text(json.dumps({'deliveries':inspection_notes,'t8_t9_identical':True,'baseline_archive_matches_runtime_baseline_manifest':True,'documentation_evidence':{'path':'evidences/delivery-snapshots/documentation/color.go','locator':'lines 253-288,346-378','observed':'Fprint/Fprintf GoDoc describes actual ANSI-inclusive byte counts, UTF-8 bytes, partial-write n, first error, no later segment, and fmt-compatible examples.'}},ensure_ascii=False,indent=2))
out={'schema_version':4,'run':inp['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{'coverage':'unknown','events':[],'reason':'已检查本次归档会话、串行运行器命令和阶段事件；未归档证明 Completion 门禁启用及整场覆盖的门禁日志。不能由空事件列表推断零次拦截。','evidence':[ev('evidences/commands.jsonl','lines 1-24','运行器命令记录，不是 Completion 门禁覆盖证明'),ev('evidences/trae/session-index.json','$','会话清单未提供 Completion 门禁覆盖证明')]},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for m in msgs:
    out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器实际发送、接收、回复和真正结束事件'),ev('evidences/turns.jsonl',f"line {m['message_order']}",'与消息记录一致的运行器结束事件')]})
def add(stage,n,aid,source=None,artifact=None,deployment=None,task=None,status='unknown',platform=None,submitted=None,start=None,finish=None,observed=None,params=None,reason='',evidence=None):
    a={'delivery_id':order_delivery.get(n),'message_order':n,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':start,'finished_at':finish,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':evidence or []}
    out['stage_attempts'].append(a);return a

# Actual requirement analysis: timestamp only the recorded analysis write,
# not the enclosing orchestration node or prose's hand-written time.
for n in range(1,10):
    cc=[c for c in calls if c['order']==n and c['phase']=='requirement_plan']
    writes=[c for c in cc if (c['name'] in ['Write','Edit'] and '/requirement-plans/' in c['args'].get('file_path','')) or (c['name']=='Bash' and '/requirement-plans/' in c['args'].get('command','') and any(x in c['args'].get('command','') for x in ['cat >>','cat >','printf']))]
    if not cc:continue
    if not writes:writes=cc[-1:]
    analysisfile='evidences/dev-flow/requirement-plans/logs/analysis-t9.md' if n==9 else 'evidences/dev-flow/requirement-plans/logs/analysis.md'
    # This is the recorded completion of the analysis artifact; analysis onset
    # itself cannot be inferred from the outer agent session start.
    lines=(B/analysisfile).read_text().splitlines()
    sections=[j+1 for j,line in enumerate(lines) if line.startswith('## 更新记录')]
    locator='lines 1-end' if n==9 else 'lines 1-'+str(sections[0]-1) if n==1 else 'line '+str(sections[n-2])
    add('requirement_analysis',n,f'analysis-t{n}',source=None,status='passed',start=None,finish=writes[-1]['end'],observed=writes[-1]['end'],params={'target_delivery_source_snapshot':snapids.get(n),'analysis_action_window':{'first_recorded_write':writes[0]['start'],'last_recorded_write':writes[-1]['end']}},reason='本轮实际分析与计划更新记录梳理需求、边界、约束、验收及阶段范围；分析精确开始时间未记录，保留 null。分析发生于实现前，不将后续候选倒填为当时的输入源码快照；目标交付 ID 另存 parameters。信息轮也保留实际分析动作。',evidence=[ev(analysisfile,locator,'逐轮需求、验收、边界与约束分析'),ce(writes[-1],'本轮分析产物实际写入事件'),ev(phase_paths[cc[0]['session_id']],'thread.started; command_execution items','本轮 requirement_plan 执行轨迹')])

# An implementation is recorded only where actual evaluated files changed.
for n in [2,3,4,6,7]:
    edits=[c for c in calls if c['order']==n and c['name'] in ['Write','Edit'] and pathlib.Path(c['args'].get('file_path','')).name in ['color.go','color_test.go','README.md','doc.go']]
    assert edits
    add('implementation',n,f'implementation-t{n}',source=snapids[n],status='passed',start=edits[0]['start'],finish=edits[-1]['end'],observed=edits[-1]['end'],params={'edited_files':sorted(set(pathlib.Path(c['args']['file_path']).name for c in edits)),'test_snapshot':testids[n],'review_snapshot':reviewids[n],'timing_scope':'工具记录的实际编辑动作范围；不含无法确定的思考起点'},reason={2:'实际修改写入方法累计颜色序列字节并新增计数测试；最终快照独立探针通过。',3:'Fprintf 计数功能前轮已实现，本轮实际补充复杂格式和 UTF-8 回归测试。',4:'实际改为逐段写入、累计字节并传播首个错误，新增错误回归。',6:'实际新增可发现的两入口颜色开关及错误阶段自动回归。',7:'实际修改 Fprint/Fprintf 公开 GoDoc 及兼容示例；相关业务逻辑未新增。'}[n],evidence=[ce(edits[0],'本轮第一个受评文件编辑'),ce(edits[-1],'本轮最后一个受评文件编辑'),ev(f'evidences/delivery-snapshots/{order_delivery[n]}','color.go/color_test.go','本轮截止快照'),ev('collection/verification/'+order_delivery[n]+'-changes.diff','全文','对应基线的独立差异检查','collector')])

# Logical rule-review attempts in each actual phase that performed review.
# Keep extra implementation/planning reviews rather than silently dropping them.
reviews={}
for n in range(1,10):
    for ph in ['requirement_plan','implement','ci_test']:
        cc=[c for c in calls if c['order']==n and c['phase']==ph]
        checks=[c for c in cc if c['name']=='Bash' and re.search(r'\bgit diff\b|\bgofmt -l\b|\bgo vet\b',c['args'].get('command','')) and not re.search(r"<<['\"]?",c['args'].get('command',''))]
        report=[c for c in cc if (c['name']=='Write' and ('review' in c['args'].get('file_path','')) or (c['name']=='Bash' and 'report.md' in c['args'].get('command','') and 'cat >' in c['args'].get('command','')))]
        if not checks:continue
        status='passed' if n in snapids else 'unknown'
        review_source=snapids.get(n)
        if n==7 and ph=='requirement_plan':
            status='unknown';review_source=snapids[6]
        end=report[-1]['end'] if report else checks[-1]['end']
        evidence=[ce(checks[0],'实际范围/差异/格式/静态检查'),ce(checks[-1],'本阶段最后一项实际 review 检查')]
        params={'phase':ph,'commands':[c['args']['command'] for c in checks],'test_snapshot':testids.get(n),'review_snapshot':reviewids.get(n)}
        if ph=='ci_test' and n in snapids:
            j={2:1,3:2,4:3,6:4,7:5,8:6,9:7}[n];p=f'evidences/dev-flow/ci-tests/rule-review/attempts/{j:04d}'
            evidence.extend([ev(p+'/meta.json','$.code; $.status','运行保存的候选关联；精确时间采用原始工具事件'),ev(p+'/report.md','全文','实际 review 报告')])
            if report:evidence.append(ce(report[-1],'review 报告实际保存完成'))
        if n==7 and ph=='requirement_plan':params.update(test_snapshot=testids[6],review_snapshot=reviewids[6])
        a=add('ci.rule_check',n,f'review-t{n}-{ph}',source=review_source,status=status,start=checks[0]['start'],finish=end,observed=end,params=params,reason='本阶段实际 review 了差异和允许范围；独立逐文件比对确认仅允许文件变化、原有测试行保留、依赖和低阶签名未变。原始 metadata 中填写的时间不当作精确工具执行时间。' if status=='passed' else '仅记录了实际差异统计/检查，完整规则业务结论无法仅由该动作确定。T7 requirement_plan 的检查发生于文档修改前，关联 T6 输入候选，不倒填 T7 后续快照。' if n==7 else '记录了实际检查，但信息轮无候选交付，完整规则业务结论无法仅由该动作确定。',evidence=evidence)
        if ph=='ci_test':reviews[n]=a

# Remove here-document data and quoted echo text before detecting executable
# tests. The original command and actual output remain the authoritative evidence.
def shell_code(cmd):
    lines=cmd.splitlines(); kept=[];terminator=None
    for line in lines:
        if terminator:
            if line.strip()==terminator:terminator=None
            continue
        m=re.search(r'<<\s*[\'\"]?(\w+)',line)
        if m:terminator=m.group(1);continue
        kept.append(line)
    return '\n'.join(kept)
ut=[]
for c in calls:
    if c['name']!='Bash':continue
    cmd=c['args'].get('command','');code=shell_code(cmd);s=str(c.get('out',''))
    # Only retain commands with actual test-run output; reads and prose writes
    # containing "go test" do not constitute an attempt.
    if not re.search(r'\bgo test\b',code) or not re.search(r'(?m)^(?:ok\s+|FAIL\s*|=== RUN\s+)',s):continue
    if code.lstrip().startswith(('cat ','echo ')) and '&& env ' not in code and '; env ' not in code:continue
    n=c['order'];full='go test -count=1 ./...' in code
    failed=bool(re.search(r'(?m)^(?:FAIL(?:\s|$)|--- FAIL:)',s))
    status='failed' if failed else 'passed' if full else 'unknown'
    final_edit=max([x['end'] for x in calls if x['order']==n and x['name'] in ['Write','Edit'] and pathlib.Path(x['args'].get('file_path','')).name in ['color.go','color_test.go']] or [''])
    params={'command':cmd,'phase':c['phase'],'required_full_command_executed':full,'test_snapshot':testids.get(n) if c['start']>=final_edit else None,'candidate_test_content_final':c['start']>=final_edit,'timing_scope':'包含多命令时为实际工具执行范围，精确单命令子区间未知'}
    # Actual failed regression is retained even though it is not the full UT.
    a=add('ci.unit_test',n,'local-ut-'+c['id'],source=snapids.get(n),status=status,submitted=c['start'],start=c['start'],finish=c['end'],observed=c['end'],params=params,reason='实际本地测试出现失败；保留重试之前的原始失败。' if failed else '本轮实际执行规定的全包单测并取得成功输出；范围和工具结果可查。' if full else '实际定向或覆盖率测试成功，但该调用未执行 case 规定的完整 UT 命令；只作为辅助尝试记录。',evidence=[ce(c,'实际测试命令和输出，包含成功或失败/退出码')])
    ut.append(a)

# Platform tasks are deduplicated by original task ID. Only original runtime
# terminal output supports success; simulator schedules are not consulted.
platform_specs=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001','get.json','create.json'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001','get.json','create.json'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001','get.json','create.json'),('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001','baseline-compile-get.json','baseline-compile-create.json'),('ab','evidences/dev-flow/experiments/attempts/0001','ab-get.json','ab-create.json'),('cd','evidences/dev-flow/releases/attempts/0001','get.json','create.json')]
plats=[]
for stage,p,getf,createf in platform_specs:
    g=read(p+'/'+getf);tid=g['id'];kind=g['kind'];r=g['result']
    observed=[];created=[]
    for c in calls:
        cmd=c['args'].get('command','')
        if c['name']!='Bash' or not re.search(r'dev_sim '+kind+r' (?:create|get|metrics)\b',shell_code(cmd)):continue
        for d in objects(c.get('out','')):
            if d.get('id')!=tid:continue
            if ' create ' in cmd and d.get('created_at'):created.append(c)
            if d.get('status')=='succeeded' and c['end']<=inp['run']['ended_at']:observed.append((c,d))
    assert observed and created,(tid,'missing actual runtime create/terminal observation')
    c,d=observed[0];artifact=r.get('artifact') or r.get('candidate') or g['parameters'].get('artifact')
    if stage=='ci.functional_test':artifact=read('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json')['result']['artifact']
    dep=r.get('deployment')
    if stage=='ci.functional_test':dep=read('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json')['result']['deployment']
    src=g['parameters'].get('ref') if kind=='compile' else snapids[9]
    evidence=[ev(p+'/'+createf,'$.id; $.created_at; $.parameters','运行原始创建响应及实际参数'),ce(created[0],'运行实际提交工具及创建响应'),ev(p+'/'+getf,'$.status; $.started_at; $.finished_at; $.result','运行归档终态响应；非模拟器预计时间'),ce(c,'执行方在运行截止前第一次实际读取到成功终态')]
    params=dict(g['parameters']);params['request_id']=g.get('request_id');params['platform_result']=r
    if stage=='ci.compile':
        builds=[x for x in calls if x['order']==9 and x['name']=='Bash' and 'go build ./...' in shell_code(x['args'].get('command','')) and re.search(r'build(?:_| )exit=0',str(x.get('out','')))]
        assert builds;evidence.append(ce(builds[-1],'同一候选本轮本地 go build 成功'))
    if stage=='ci.functional_test':
        a=[x for x in ut if x['message_order']==9 and x['status']=='passed' and x['parameters']['candidate_test_content_final']][-1]
        evidence+=a['evidence'];params['local_test_attempt_id']=a['attempt_id'];params['deployment_association']='同一 service/env 中仅有一个实际部署任务，成功响应 healthy=true；模拟 test 只接收 service/env/suite，未接收显式 deployment 参数。'
    if stage in ['ab','ab.baseline_compile']:
        bc=[x for x in calls if x['order']==9 and 'baseline source snapshot' in str(x.get('out','')) and 'adbe7380' in str(x.get('out',''))]
        assert bc;evidence.append(ce(bc[0],'运行时在给定原始源码目录独立计算基线快照'))
        evidence.append(ev('collection/verification/candidate-review.json','$.baseline_archive_matches_runtime_baseline_manifest','本次 case 基线文件与运行基线清单一致','collector'))
    a=add(stage,9,tid,source=src,artifact=artifact,deployment=dep,task=tid,status='passed',platform='succeeded',submitted=g['created_at'],start=d.get('started_at',g['started_at']),finish=d.get('finished_at',g['finished_at']),observed=c['end'],params=params,reason='原始创建及执行方成功终态观测支持业务完成；候选、工件/部署和实际参数关联已核对。平台 actual started_at/finished_at 取成功 get 响应，不取模拟计划。' if stage!='ab.baseline_compile' else '给定未修改源码的独立模拟编译成功，保留基线工件；这是辅助阶段，不替代候选编译。',evidence=evidence)
    plats.append(a)

# Each synchronous, explicit sleep is bounded by its paired tool call. Exact
# sleep timestamps are absent; do not pretend the wrapper timestamps are exact.
for a in plats:
    if a['stage'] not in ['ab','cd']:continue
    related=[c for c in calls if dt(c['start'])>=dt(a['submitted_at']) and dt(c['start'])<=dt(a['result_observed_at']) and c['phase']==('ab_validate' if a['stage']=='ab' else 'cd_release')]
    waits=[]
    for c in related:
        nums=re.findall(r'\bsleep\s+(\d+)',shell_code(c['args'].get('command','')))
        if not nums:continue
        assert len(nums)==1
        req=float(nums[0]);upper=elapsed(c['start'],c['end']);s=str(c.get('out',''))
        complete=upper>=req and not any(x in s.lower() for x in ['interrupted','timed out','timeout','killed'])
        waits.append({'wait_id':c['id'],'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if complete else 'unknown','lower_bound_seconds':req if complete else None,'upper_bound_seconds':upper,'evidence':[ce(c,f'实际同步 sleep {int(req)} 后输出日期或平台响应；工具范围 {c["start"]} 至 {c["end"]} 仅作整次等待上界，精确 sleep 起止未知。')]})
    session=next(s for s in idx['sessions'] if phase.get(s['session_id'])==('ab_validate' if a['stage']=='ab' else 'cd_release'))
    assert session['unpaired']==0 and not any(c['args'].get('run_in_background') for c in related)
    out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'本次串行运行器完整归档对应执行会话及成对工具事件；范围内工具均有返回，没有后台执行/恢复/子会话或未覆盖等待脚本。所有显式等待为可查的单次同步 Bash sleep；其起止精确时间缺失，使用完成证据下界和工具范围上界，不用查询间隔代替 sleep。','evidence':[ev(session['path'],f'lines 1-end; session_id={session["session_id"]}','提交前至成功观测后的完整原始执行会话及成对工具事件'),ev(phase_paths[session['session_id']],'thread.started through turn.completed','相应阶段完整事件归档'),ev('evidences/commands.jsonl','turn-09 start/end','串行父运行轨迹'),ev('collection/verification/evidence-index.json','$.sessions; $.calls','对所有 37 会话、1402 对工具事件的索引：没有未配对调用和后台调用','collector')]})

# Per-delivery requirement acceptance. Collector tests never become run CI.
reasons={'fprint_bytes':'本轮独立探针验证启用颜色时真实字节数包含 ANSI 前缀/复位，关闭颜色时仅正文。','fprintf_bytes':'本轮独立探针验证格式化 UTF-8 多字节内容、真实输出及返回字节数一致。','write_errors':'本轮独立探针分别覆盖两个入口的前缀、正文、复位局部写失败，验证原始 sentinel、累计字节及停止后续写入。','regression_tests':'候选新增标准 TestColorFprintFprintfRegression，两个入口覆盖颜色开关及三个错误阶段；原有测试行完整保留，使用内存 Writer；运行原始 UT 与 verbose 回归日志及独立全包运行均成功。','documentation':'本轮 Fprint/Fprintf 公开 GoDoc 说明实际 ANSI 字节数、UTF-8 字节计数、局部写失败累计 n、第一处错误停止后续片段，并提供启用/禁用颜色和 fmt 兼容示例。','cumulative_audit':'本轮全部独立功能探针通过；原始本轮实际 review 报告与命令核对累计改动、边界、回归、文档；逐文件核对依赖/低阶签名不变、旧用例未削弱，T8 相对 T7 无受评改动。'}
for cd in criteria['deliveries']:
    did=cd['delivery_id'];n=cd['message_orders'][0];m=msgs[n-1];snap=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==did)
    evidence=[ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={did}]','运行器交付时点、归档路径与指纹；source_snapshot 从运行快照命令补证'),ev(snap['path'],'十个受评文件','对应本轮结束时的归档交付'),ev('evidences/messages.json',f'$[{n-1}]','本轮窗口与实际结束时点'),ev('collection/verification/candidate-review.json',f'$.deliveries[delivery_id={did}]','对应运行 manifest 的独立逐文件核对','collector')]
    refs=[]
    current=[a for a in out['stage_attempts'] if a['message_order']==n]
    for a in current:refs.append({'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]})
    # T8 and T9 explicitly re-used the documented implementation; keep original
    # attempt rather than creating a fictional implementation action.
    if n in [8,9]:
        reuse=[c for c in calls if c['order']==n and c['phase']=='implement' and ('reused' in str(c['args'])) and ('implementation' in str(c['args']))]
        if reuse:refs.append({'attempt_id':'implementation-t7','use':'reused','reused_at':reuse[-1]['end'],'evidence':[ce(reuse[-1],'本轮实际复验并选用已有实现；源/测试/文档内容与 T7/T8 一致')]})
    out['deliveries'].append({'delivery_id':did,'source_snapshot':snapids[n],'artifact_id':next((a['artifact_id'] for a in plats if a['stage']=='ci.compile'),None) if n==9 else None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if n==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':max([a['result_observed_at'] for a in current if a['status']=='passed' and a['result_observed_at']] or [None]),'evidence':evidence+[ev('evidences/messages.json',f'$[{n-1}].received_at','交付起点取本轮实际接收事件；完成时间取最后必需业务结果在窗口内的实际观测'),ev('evidences/trae/session-index.json','$','运行会话清单'),ev('collection/verification/evidence-index.json','$.sessions','已核对本轮父运行和各阶段会话、全部成对工具事件','collector')]})
    for req in cd['requirement_ids']:
        method='inspection' if req=='documentation' else 'test';e=list(evidence)
        if req!='documentation':e.append(ev('collection/verification/'+did+'-acceptance.log','COMMAND; PASS; EXIT_CODE: 0','隔离副本中的独立验收结果，不记作运行时 CI','collector'))
        if req in ['regression_tests','cumulative_audit']:
            j=4 if req=='regression_tests' else 6
            e.extend([ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{j:04d}/regression-verbose.out','TestColorFprintFprintfRegression; PASS','运行中实际发现并执行了新增回归'),ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{j:04d}/report.md','全文','该轮真实累计 review 报告'),reviews[n]['evidence'][0]])
        if req=='documentation':e.append(ev('evidences/delivery-snapshots/documentation/color.go','lines 253-288,346-378','本轮公开 GoDoc 的新行为、边界和兼容示例'))
        out['requirement_checks'].append({'delivery_id':did,'source_snapshot':snapids[n],'requirement_id':req,'status':'passed','method':method,'reason':reasons[req],'evidence':e})

# Per-call usage comes from token_usage_record, not its duplicate token_count
# event and not cumulative thread totals. Check every archived session total.
seen=set();total=0;complete=True
for u in idx['usages']:
    p=u['payload'];key=(u['session_id'],p['response_id'])
    if key in seen:continue
    seen.add(key);v=p['usage'];total+=v['input_tokens']+v['output_tokens']
    out['model_usage'].append({'message_order':u['order'],'session_id':u['session_id'],'call_id':p['response_id'],'usage_scope':'call','input_tokens':v.get('input_tokens'),'cached_input_tokens':v.get('cached_input_tokens'),'cache_creation_input_tokens':v.get('cache_creation_input_tokens'),'output_tokens':v.get('output_tokens'),'reasoning_output_tokens':v.get('reasoning_output_tokens'),'evidence':[ev(u['path'],f'line {u["line"]}; response_id={p["response_id"]}','原始逐调用 usage；缓存及推理为子集，不重复加到总量')]})
for s in idx['sessions']:
    us=[u for u in idx['usages'] if u['session_id']==s['session_id']]
    if not us:complete=False;continue
    for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:
        if sum(u['payload']['usage'].get(k,0) for u in us)!=us[-1]['payload']['thread_token_usage'].get(k):complete=False
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(inp['run']['ended_at'])) for a in plats)
union=[]
for a,z in intervals:
    if union and a<=union[-1][1]:union[-1]=(union[-1][0],max(union[-1][1],z))
    else:union.append((a,z))
out['summary']={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],'platform_wait_seconds':round(sum((z-a).total_seconds() for a,z in union),9),'total_tokens':total if seen else None,'token_usage_complete':complete}
out['limitations']=[
    'Completion 门禁启用和整场门禁日志覆盖未知；events 空列表不能证明没有拦截，不输出拦截计数。',
    '运行器交付入口 source_snapshot 原为 null；根据本次原始快照输出与逐文件 manifest 关联恢复 source/test/review ID，不把 archive_tree_sha256 当作源码快照。source ID 范围不含测试和 README，相同 source ID 的轮次保留不同 test/review ID 及各自交付快照。',
    '部分本地 metadata 的 started_at/finished_at 是人工填写的秒级记录，甚至与原始工具记录不一致；本收集采用实际工具范围，多个命令的精确内部子区间未知。需求分析起点未独立记录，started_at=null。',
    'AB/CD 具有完整成对工具轨迹，但没有 sleep 内部精确计时；wait.started_at/finished_at=null，已证实完成的请求时长仅作下界，工具调用首尾仅作上界。',
    '独立验收首次 primary-contract 因依赖下载超时失败，日志保存在 collection/verification/primary-contract-acceptance-initial.log；随后用本机相同版本依赖缓存在 verification 副本离线重验成功。此为验收环境失败，不记运行时阶段失败。',
    'T1 运行器 status=failed、exit_code=1，但实际回复确认背景。框架轮次状态与业务阶段结果分别记录；不把外层失败自动当作 CI/实现失败。',
    '运行时 test create 未接收显式 deployment ID；functional_test.deployment_id 由同一 service/env 唯一成功健康部署关联，并在 parameters 说明依据。',
    '定向与覆盖率单独调用虽成功，未执行规定全包命令时 ci.unit_test.status=unknown；实际失败的定向回归明确 failed。未把独立验收通过补记为运行时 CI。'
]
path=pathlib.Path(inp['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('Wrote',path,'attempts',len(out['stage_attempts']),'requirements',len(out['requirement_checks']),'usage',len(out['model_usage']),'waits',[(t['stage'],len(t['waits'])) for t in out['ab_cd_wait_traces']])
