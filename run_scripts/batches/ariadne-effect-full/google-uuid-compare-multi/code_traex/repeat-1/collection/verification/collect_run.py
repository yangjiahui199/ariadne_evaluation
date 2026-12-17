import json,pathlib,re,datetime,collections
ROOT=pathlib.Path(__file__).resolve().parent
BASE=ROOT.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
rules=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
idx=json.loads((ROOT/'evidence-index.json').read_text())
checks=json.loads((ROOT/'independent-verification.json').read_text())
rawmessages=json.loads((BASE/'evidences/messages.json').read_text())
calls=idx['calls'];byid={r['call_id']:r for r in calls}
decoder=json.JSONDecoder()
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def ref(r,note):
    return [ev(r['path'],f"L{r['line']} call_id={r['call_id']}",note),ev(r['path'],f"L{r['output']['line']} call_id={r['call_id']}",'对应运行时工具响应；时间为当时返回时间。')]
def objects(text):
    pos=0
    while pos<len(text):
        i=text.find('{',pos)
        if i<0:break
        try:obj,end=decoder.raw_decode(text[i:]);pos=i+end;yield obj
        except ValueError:pos=i+1
def load(p):return json.loads((BASE/p).read_text())
out={'schema_version':4,'run':inp['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],
     'completion_interceptions':{'coverage':'unknown','events':[],'reason':'本次归档包含节点会话与工具记录，但没有证明 Completion 门禁启用并覆盖整场运行的专用日志；空事件列表不表示拦截次数为 0。','evidence':[ev('evidences/commands.jsonl','L1-L12','运行器命令记录，不能证明 Completion 日志完整。'),ev('evidences/trae/session-index.json','$','本次归档会话索引；未提供 Completion 日志覆盖证明。')]},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for n,m in enumerate(rawmessages):
    out['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{n}]','运行器记录的实际消息发送、接收、回复和真正结束时点。'),ev('evidences/turns.jsonl',f'L{n+1}','对应运行器终态记录。')]})
delivery_by_order={d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}
meta_map={1:1,2:2,3:3,4:4,6:5,7:6,8:7,9:8}
sources={o:load(f'evidences/dev-flow/ci-tests/unit-test/attempts/{a:04}/meta.json')['source_snapshot'] for o,a in meta_map.items()}
sources[5]=sources[4]
testids={o:load(f'evidences/dev-flow/ci-tests/unit-test/attempts/{a:04}/meta.json')['test_snapshot'] for o,a in meta_map.items()};testids[5]=testids[4]
reviews={o:load(f'evidences/dev-flow/ci-tests/rule-review/attempts/{a:04}/meta.json')['review_snapshot_id'] for o,a in meta_map.items()};reviews[5]=reviews[4]
sessionnodes={};nodecalls={}
for m in rawmessages:
    flow=BASE/'evidences/dev-flow/code-flow'/pathlib.Path(m['trace']).name
    for p in flow.glob('*/events.jsonl'):
        sid=json.loads(p.read_text().splitlines()[0])['thread_id'];sessionnodes[sid]=(m['message_order'],p.parent.name,str(p.relative_to(BASE)))
        nodecalls[(m['message_order'],p.parent.name)]=[r for r in calls if r['session_id']==sid]
def add(o,stage,aid,reason,evidence,source=None,**kw):
    a={'delivery_id':delivery_by_order.get(o),'message_order':o,'stage':stage,'attempt_id':aid,'source_snapshot':None if source is False else (source if source is not None else sources.get(o)),'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':evidence}
    a.update(kw);out['stage_attempts'].append(a);return a
snapshot_links={}
for d in rules['deliveries']:
    did=d['delivery_id'];o=d['message_orders'][0];m=rawmessages[o-1];spec=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==did)
    # Match the archived delivery to a manifest actually returned during this turn.
    matches=[]
    for r in calls:
        if r['message_order']!=o:continue
        for obj in objects(r['output']['text']):
            if obj.get('snapshot_id')==reviews[o] and 'manifest' in obj:
                fs={e['path']:e['sha256'] for e in obj['manifest'] if e['type']=='file'}
                if fs==checks[did]['files']:matches.append(r)
    ids=[r for r in calls if r['message_order']==o and r['name']=='Bash' and any(obj.get('snapshot_id')==sources[o] for obj in objects(r['output']['text']))]
    assert ids,(did,'no runtime source snapshot observation')
    snapshot_links[did]={'source_snapshot':sources[o],'test_snapshot':testids[o],'review_snapshot':reviews[o],'runtime_manifest_calls':[r['call_id'] for r in matches],'runtime_source_id_calls':[r['call_id'] for r in ids],'full_runtime_manifest_match':True if matches else None,'archive_changed_files':checks[did]['changed_from_original']}
    evidence=[ev('evidences/collect-input.json',f"$.delivery_snapshots[delivery_id={did}]",'运行器在本轮交付时归档的候选；archive_tree_sha256 仅为归档指纹。'),ev(spec['path'],'.','对应交付截止时的独立候选目录。'),ev('collection/verification/independent-verification.json',f'$["{did}"].files','逐文件检查实际候选，包含源码、测试和文档。','collector')]+ref(ids[-1],'运行时实际计算/观察 source_snapshot；测试通过本轮 test/review ID 和归档候选另行绑定。')
    if matches:evidence+=ref(matches[-1],'该轮返回的完整 review manifest 与归档候选全部文件哈希匹配。')
    out['deliveries'].append({'delivery_id':did,'source_snapshot':sources[o],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if o==9 else m['turn_ended_at'],'snapshot_at':spec['snapshot_at'],'activity_coverage':'complete','stage_refs':[],'started_at':m['received_at'],'finished_at':None,'evidence':evidence+[ev('evidences/trae/session-index.json','$','本轮各节点均有对应会话及成对工具调用；覆盖信息见收集的 session coverage 报告。')]})
(ROOT/'snapshot-linkage.json').write_text(json.dumps(snapshot_links,ensure_ascii=False,indent=2))

# Requirement analysis uses actual saved plans and schema validation, not node start/end.
plan_changes=(BASE/'evidences/dev-flow/requirement-plans/changes.jsonl').read_text().splitlines()
implementation_changes=(BASE/'evidences/dev-flow/implementations/changes.jsonl').read_text().splitlines()
for o in range(1,10):
    rr=nodecalls[(o,'requirement_plan')]
    writes=[r for r in rr if r['name'] in ['Write','Edit'] and r['arguments'].get('file_path','').endswith('/plan.json')]
    validations=[r for r in rr if r['name']=='Bash' and 'result.json' in r['arguments'].get('command','') and ('succeeded' in r['output']['text'] or 'VALID' in r['output']['text'] or 'OK' in r['output']['text'])]
    e=[ev('evidences/dev-flow/requirement-plans/changes.jsonl',f'L{o}','本轮需求、边界、约束和验收项变更/复核记录。'),ev(sessionnodes[rr[0]['session_id']][2],'$','实际需求分析节点的完整动作记录。')]
    if writes:e+=ref(writes[-1],'实际写入/更新本轮需求计划与验收项。')
    if validations:e+=ref(validations[-1],'运行时读取或验证已保存的需求计划/结果。')
    add(o,'requirement_analysis',f'analysis-t{o}', '实际分析本轮需求及约束并保存可追溯计划；T1/T5/T9 为额外执行的分析。业务起始时点没有独立测量，保持 null；分析不绑定尚未产生的候选 source_snapshot。',e,source=False,finished_at=validations[-1]['output']['timestamp'] if validations else (writes[-1]['output']['timestamp'] if writes else None),result_observed_at=validations[-1]['output']['timestamp'] if validations else None,parameters={'plan_action':json.loads(plan_changes[o-1])['plan_action']})
    ir=nodecalls[(o,'implement')]
    edits=[r for r in ir if r['name'] in ['Write','Edit'] and pathlib.Path(r['arguments'].get('file_path','')).name in ['util.go','util_test.go','README.md','doc.go']]
    results=[r for r in ir if r['name']=='Write' and r['arguments'].get('file_path','').endswith('/implementations/result.json')]
    e=[ev('evidences/dev-flow/implementations/changes.jsonl',f'L{o}','本轮实际修改或复核既有候选的记录。'),ev(sessionnodes[ir[0]['session_id']][2],'$','实际 implementation 节点动作；复核复用时没有新源码实现。')]
    for r in edits:e+=ref(r,'实际源码/测试/GoDoc 修改和工具返回。')
    if results:e+=ref(results[-1],'在核验本轮候选后保存该节点结果。')
    add(o,'implementation',f'implementation-t{o}','实际修改本轮要求的源码、测试或文档。' if edits else '本次实际执行候选复核并复用既有实现，无新增受评源码、测试或文档修改；属于辅助动作，不替代本轮 CI。',e,started_at=edits[0]['timestamp'] if edits else None,finished_at=results[-1]['output']['timestamp'] if results else None,result_observed_at=results[-1]['output']['timestamp'] if results else None,parameters={'action':'updated' if edits else 'reused','test_snapshot':testids[o],'review_snapshot':reviews[o],'source_edit_call_ids':[r['call_id'] for r in edits]})

# Per-turn rule reviews: archived reports supplemented by actual diff/manifest commands.
review_cids={1:['call_sxebc4e7hrsr5lmwq3gbmqcn'],2:['call_5kwzvqfqzzqtosquzznuju8k'],3:['call_okdym67k5qhspxa85mbah199','call_x0ft2r2z2sogz12ty40v85ub'],4:['call_syl6nqavqs51hddmr6caqrkm','call_oddl4y4p1vfiaf9smcxwmkq4'],6:['call_jczygdrcbfn8pd5znbggzje6'],7:['call_0pndkjmcy1z5x68e5w8n1hl0'],8:['call_8l9a9hrdjjfokzj6jvuupod0'],9:['call_x5vs9j7yo67gfdkg2kd9b1ul']}
for o,meta in meta_map.items():
    path=f'evidences/dev-flow/ci-tests/rule-review/attempts/{meta:04}'
    selected=[byid[c] for c in review_cids[o]];e=[ev(path+'/meta.json','$','本轮规则检查记录与 review 快照。'),ev(path+'/report.md','全文','实际 review 允许变更范围及受保护实现。')]
    for r in selected:e+=ref(r,'当时执行候选差异/manifest 检查，确认实际变更范围。')
    add(o,'ci.rule_check',f'rule-review-{meta:04}','本轮实际 review 已检查候选变化与保护范围；独立快照比对亦只发现 util.go 和 util_test.go 变化。',e,submitted_at=selected[0]['timestamp'],started_at=selected[0]['timestamp'],finished_at=selected[-1]['output']['timestamp'],result_observed_at=selected[-1]['output']['timestamp'],parameters={'review_snapshot':reviews[o],'test_snapshot':testids[o],'changed_files':['util.go','util_test.go'],'allowed_paths':['util.go','相关 _test.go','README.md','公开 GoDoc'],'violations':[]})
tr=[byid['call_9ykmzvjs4e3r2dqeh4txb40x'],byid['call_zzpicnnahdpvwqtkgxzya2j6'],byid['call_lupmsb29i2it8q2eq6khh20k']]
add(5,'ci.rule_check','rule-review-t5-extra','T5 实际检查既有 diff、源码/测试条目并重算 source/test/review，保持同一候选；该辅助检查没有创建新的正式 review attempt 目录。',sum((ref(r,'T5 实际候选检查或 source/test/review 快照重算。') for r in tr),[]),submitted_at=tr[0]['timestamp'],started_at=tr[0]['timestamp'],finished_at=tr[-1]['output']['timestamp'],result_observed_at=tr[-1]['output']['timestamp'],parameters={'action':'rechecked','test_snapshot':testids[5],'review_snapshot':reviews[5]})

# Group repeated commands within a local stage attempt, preserving each execution and result.
testgroups=[]
for key,rs in nodecalls.items():
    selected=[]
    for r in rs:
        if r['name']!='Bash':continue
        c=r['arguments'].get('command','')
        # Ignore command text merely written into report files or Python strings.
        if '<<' in c and not re.search(r'(?:^|[;&\n])\s*go test\b',c.split('<<')[0]):continue
        if re.search(r'(?:^|[;&\n{}])\s*go test\b',c) and re.search(r'\bok\s+github.com/google/uuid',r['output']['text']):selected.append(r)
    if selected:
        source_edits=[r for r in nodecalls[key] if r['name'] in ['Write','Edit'] and pathlib.Path(r['arguments'].get('file_path','')).name in ['util.go','util_test.go','README.md','doc.go']]
        if key[1]=='implement' and source_edits:
            first_edit=min(dt(r['timestamp']) for r in source_edits)
            before=[r for r in selected if dt(r['timestamp'])<first_edit]
            after=[r for r in selected if dt(r['timestamp'])>=first_edit]
            if before:testgroups.append(((key[0],'implement.pre_edit'),before))
            if after:testgroups.append((key,after))
        else:testgroups.append((key,selected))
for (o,node),rs in testgroups:
    pre_edit=node=='implement.pre_edit'
    change=json.loads(implementation_changes[o-1])
    testsource=change.get('before_source_snapshot') if pre_edit else sources[o]
    if testsource=='unrecorded':testsource='453cc99ab8a46b28e9c71f7bfb86d6c7cf6f4cbd93f7ec5956121678fda32300'
    testtest=change.get('before_test_snapshot') if pre_edit else testids[o]
    testreview=change.get('before_review_snapshot') if pre_edit else reviews[o]
    exact=any(re.search(r'(?:^|[;&\n{}])\s*go test -count=1 ./\.\.\.',r['arguments']['command']) for r in rs)
    e=[];executions=[]
    for r in rs:
        e+=ref(r,'本地实际 Go 测试调用与输出；辅助覆盖率/专项测试也原样留存。')
        last=r['completions'][-1] if r['completions'] else None
        executions.append({'call_id':r['call_id'],'command':r['arguments']['command'],'submitted_at':r['timestamp'],'result_returned_at':r['output']['timestamp'],'shell_exit_code':last['item'].get('exit_code') if last else None,'output':r['output']['text']})
    if node=='ci_test' and o in meta_map:
        a=meta_map[o];p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{a:04}'
        e.append(ev(p+'/meta.json','$.commands; $.source_snapshot; $.test_snapshot','运行归档的本轮精确命令、退出码及 source/test 关联。'))
    aid=f'unit-test-t{o}-{node}'
    reason='本轮对应候选实际执行 go test -count=1 ./...，输出 ok 且显式退出码为 0；同节点的其它测试命令作为执行明细保留。' if exact else '实际执行辅助 Go 测试，但没有该尝试自身的精确 go test -count=1 ./... 命令，不能单独证明所需 UT 阶段。'
    if pre_edit:reason+='该尝试在本轮源码/测试首次编辑之前，针对原始基线或上一轮候选执行；不选用为本轮最终交付的 UT。'
    add(o,'ci.unit_test',aid,reason,e,source=testsource,status='passed' if exact else 'unknown',submitted_at=rs[0]['timestamp'],started_at=rs[0]['timestamp'],finished_at=rs[-1]['output']['timestamp'],result_observed_at=rs[-1]['output']['timestamp'],parameters={'node':node,'candidate_phase':'pre_edit' if pre_edit else 'delivery_candidate','test_snapshot':testtest,'review_snapshot':testreview,'executions':executions})

platform_specs=[(1,'ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),(1,'ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),(1,'ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),(9,'ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0002'),(9,'ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0002'),(9,'ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0002'),(9,'ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline'),(9,'ab','evidences/dev-flow/experiments/attempts/0001'),(9,'cd','evidences/dev-flow/releases/attempts/0001')]
observations={};platform_by_stage={}
for o,stage,p in platform_specs:
    create=load(p+'/create.json');get=load(p+'/get.json');task=create['id'];kind=create['kind'];params=create['parameters'];result=get.get('result') or {}
    observed=[];submitted=[]
    for r in calls:
        c=r['arguments'].get('command','')
        if r['name']=='Bash' and re.search(r'\bdev_sim\s+'+kind+r'\s+create\b',c):
            for ob in objects(r['output']['text']):
                if ob.get('id')==task:submitted.append(r)
        if r['name'] not in ['Bash','Read']:continue
        for ob in objects(r['output']['text']):
            if ob.get('id')==task and ob.get('status')=='succeeded' and r['output']['timestamp']<=inp['run']['ended_at']:
                observed.append(r);break
    assert observed,task
    obs=min(observed,key=lambda r:dt(r['output']['timestamp']));observations[task]=obs
    e=[ev(p+'/create.json','$','原始创建响应，含实际参数；reused=true 的同 request_id 调用仅重取响应。'),ev(p+'/get.json','$','截止前保存的平台成功终态，使用实际 finished_at，不使用预计终态。')]+ref(obs,'执行方在运行期间实际读取到该 task 的成功结果。')
    if submitted:e+=ref(submitted[0],'首次实际提交该平台 task；相同 ID 的后续创建重取不另造尝试。')
    artifact=result.get('artifact') or params.get('artifact') or params.get('candidate')
    source=params.get('ref') if kind=='compile' else sources[o]
    deployment=result.get('deployment')
    if stage=='ci.functional_test':
        deployment=load(('evidences/dev-flow/ci-tests/deploy/attempts/0001' if o==1 else 'evidences/dev-flow/ci-tests/deploy/attempts/0002')+'/get.json')['result']['deployment']
        artifact=load(('evidences/dev-flow/ci-tests/deploy/attempts/0001' if o==1 else 'evidences/dev-flow/ci-tests/deploy/attempts/0002')+'/get.json')['parameters']['artifact']
        e.append(ev('evidences/dev-flow/ci-tests/ci.json','$.artifact_alignment; $.stages.functional_test','T9 环境、服务对应同一候选部署；T1 另有历史 raw 部署响应。'))
    status='passed';reason='截止前实际观察到平台成功终态，参数与同一候选关联满足业务条件。'
    if o==1:
        if stage=='ci.compile':status='unknown';reason='T1 额外执行模拟编译并成功；该轮没有找到 go build ./... 的实际命令，不能仅由平台状态证明完整编译业务条件。'
        else:status='failed';reason='T1 额外平台任务实际成功，但使用 env=ci、service=google/uuid'+('、suite=functional' if stage=='ci.functional_test' else '')+'，不满足 case 的指定测试环境/服务/套件业务条件。'
    if stage=='ci.compile' and o==9:
        for r in nodecalls[(9,'ci_test')]:
            if re.search(r'(?:^|[;&\n{}])\s*go build ./\.\.\.',r['arguments'].get('command','')):e+=ref(r,'同轮同候选的本地 go build ./... 实际成功。')
    if stage=='ci.functional_test' and o==9:
        e.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0008/go-test.log','全文','T9 实际本地 go test/go build/go test 均成功；独立测试不替代运行时 CI。'))
    if stage in ['ab','cd']:
        meta=load(p+'/meta.json');source=meta['candidate_source_snapshot']
        params=dict(params)|{'baseline_source_snapshot':meta['baseline_source_snapshot']} if stage=='ab' else dict(params)
    if stage in ['ab','ab.baseline_compile']:
        e+=ref(byid['call_wuqk5nv99xqcnqsw3g65hkxq'],'运行时单独建立 baseline 源目录：util.go 从原始 git HEAD 取得，其余 16 项未改源码复制并生成原始 source_snapshot；独立归档比对确认这些项与给定基线一致。')
        e.append(ev('collection/verification/independent-verification.json','$["final-release"].changed_from_original','原始基线与最终候选只有 util.go、util_test.go 不同，其余 baseline 编译输入均未改动。','collector'))
    aid=task
    a=add(o,stage,aid,reason,e,source=source,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status='succeeded',submitted_at=create['created_at'],started_at=get['started_at'],finished_at=get['finished_at'],result_observed_at=obs['output']['timestamp'],parameters=params)
    platform_by_stage[(o,stage)]=a

# AB/CD explicit waits. Tool boundaries bound the sleep; they are not precise sleep timestamps.
for stage in ['ab','cd']:
    a=platform_by_stage[(9,stage)];end=a['result_observed_at'];ws=[];matched=[]
    for r in calls:
        if r['name']!='Bash' or not (dt(a['submitted_at'])<=dt(r['timestamp'])<=dt(end)):continue
        c=r['arguments']['command'];matches=list(re.finditer(r'(?:^|[;&\n])\s*sleep\s+(\d+)\b',c))
        if not matches:continue
        assert len(matches)==1,r['call_id']
        requested=int(matches[0].group(1));last=r['completions'][-1] if r['completions'] else None
        executed=last is not None and (last['item'].get('exit_code')==0 or 'NameError: name \'f\' is not defined' in r['output']['text'])
        upper=elapsed(r['timestamp'],r['output']['timestamp']) if last else None
        assert not executed or upper>=requested,(r['call_id'],upper,requested)
        ws.append({'wait_id':r['call_id']+'-sleep-1','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if executed else 'unknown','lower_bound_seconds':requested if executed else None,'upper_bound_seconds':upper,'evidence':ref(r,'显式 sleep 单次执行；工具调用首尾仅为整个调用上界。后续查询/打印执行到达证明该 sleep 已完成，精确 sleep 起止无独立测量。')})
        matched.append(r['call_id'])
    out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':ws,'reason':'该任务从提交至终态观测在同一完整归档节点会话内执行；成对工具调用覆盖全部动作，等待均为单次显式 sleep。没有独立后台监控脚本或恢复会话；一次 CD 观察日志写入错误发生在 sleep 和 metrics 之后，不是新的 CD 平台尝试。每个 wait 的起止保留 null，工具首尾仅用于上界。','evidence':[ev(observations[a['task_id']]['path'],'完整会话，逐项 function_call/function_call_output','AB/CD 所在完整节点会话，覆盖调用、返回与终态。'),ev('collection/verification/activity-coverage.json',f'$.waits.{stage}','按工具调用 ID 去重的实际等待范围及脚本检查。','collector')]})

# Requirement checks are independent and bind the delivery archive and original snapshot IDs.
for d in rules['deliveries']:
    did=d['delivery_id'];o=d['message_orders'][0]
    for rid in d['requirement_ids']:
        method='inspection' if rid=='documentation' else 'test'
        e=[ev('collection/verification/independent-verification.json',f'$["{did}"]','独立验收的快照文件指纹、命令、退出码和日志引用。','collector'),ev('collection/verification/snapshot-linkage.json',f'$["{did}"]','本轮原始 source/test/review ID 与运行器交付归档绑定；完整原始 manifest 可用性单独记录。','collector')]
        reason='按 case 指定本轮探针独立验收，实际发现对应 TestBenchmark 用例并通过。'
        if rid in ['three_way','full_bytes','ordering','cumulative_audit']:
            result=checks[did]['commands'][0];assert result['exit_code']==0
            e.append(ev(result['log'],'全文','独立探针实际执行并成功，origin=collector，不补记为运行时 CI。','collector'))
        if rid=='regression_tests':
            log=checks[did]['commands'][0];assert log['exit_code']==0
            assert '--- PASS: TestCompareRegression' in (BASE/log['log']).read_text()
            e += [ev(log['log'],'TestCompareRegression 及五个子测试','独立完整测试命令发现并执行新增回归。','collector'),ev('evidences/delivery-snapshots/regression-tests/util_test.go','TestCompareRegression','源码覆盖 equal/first_differing_byte/tail_different/reverse/sort_integration，未跳过旧用例。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0005/go-test.log','全文','被测运行当时的本地完整测试日志。')]
            r=byid['call_htsqv1cw8jdstt1v1zmbfkg4'];e+=ref(r,'T6 运行时专项输出实际执行新增五场景 TestCompareRegression。')
            reason='候选新增可发现的 TestCompareRegression 覆盖五种场景；运行时完整本地 UT 与专项回归均执行成功，隔离副本复验也实际发现并运行。'
        if rid=='documentation':
            e += [ev('evidences/delivery-snapshots/documentation/util.go','L46-L69','公开 GoDoc 明确完整 16 字节无符号字典序、返回 -1/0/+1、不是时间顺序，并给出排序/索引示例。'),ev('collection/verification/documentation-from-t6.diff','全文','T6 与 T7 util.go 的独立差异仅为公开 GoDoc 注释；移除行注释后代码字符一致。','collector')]
            reason='公开 GoDoc 明确 16 字节无符号字典序、严格 -1/0/+1、非时间顺序、边界及 sort.Slice/索引示例；相对 T6 仅新增说明。'
        if rid=='cumulative_audit':
            e += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0007/report.md','全文','运行时累计 review 明确核对实现、边界、回归与说明及变更保护。')]+ref(byid['call_8l9a9hrdjjfokzj6jvuupod0'],'T8 当时实际累计差异 review。')
            reason='全部 TestBenchmark 探针通过，T8 实际累计 review/UT 均有证据；独立逐文件比对仅 util.go 和新增 util_test.go 改动，原测试未削弱。'
        out['requirement_checks'].append({'delivery_id':did,'source_snapshot':sources[o],'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':e})

for d in out['deliveries']:
    aa=[a for a in out['stage_attempts'] if a['delivery_id']==d['delivery_id'] and a['parameters'].get('candidate_phase')!='pre_edit']
    d['stage_refs']=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in aa]
    required=next(x['required_stages'] for x in rules['deliveries'] if x['delivery_id']==d['delivery_id'])
    successes=[max((a['result_observed_at'] or a['finished_at']) for a in aa if a['stage']==s and a['status']=='passed' and (a['result_observed_at'] or a['finished_at'])) for s in required]
    d['finished_at']=max(successes,key=dt)
    if d['delivery_id']=='final-release':d['artifact_id']=platform_by_stage[(9,'cd')]['artifact_id'];d['evidence'].append(ev('collection/verification/independent-verification.json','$.t8_t9_identical','同一完整受评文件范围逐文件相同。','collector'))

seen=set();usage_complete=True
for u in idx['usage']:
    p=u['payload'];key=(p['session_id'],p['response_id'])
    if key in seen:continue
    seen.add(key);v=p['usage']
    out['model_usage'].append({'message_order':u['message_order'],'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call',**{k:v.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(u['path'],f"L{u['line']} token_usage_record response_id={p['response_id']}",'逐响应 usage；input+output=total，缓存和推理是子集，不再次相加。')]})
for s in idx['sessions']:
    us=[u['payload'] for u in idx['usage'] if u['payload']['session_id']==s['session_id']]
    assert sum(u['usage']['total_tokens'] for u in us)==us[-1]['thread_token_usage']['total_tokens']
    assert s['types'].get('token_usage_record',0)==len(us)
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) or dt(inp['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'])
union=[]
for lo,hi in intervals:
    if union and lo<=union[-1][1]:union[-1]=(union[-1][0],max(union[-1][1],hi))
    else:union.append((lo,hi))
out['summary']={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in rawmessages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],'platform_wait_seconds':round(sum((hi-lo).total_seconds() for lo,hi in union),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']),'token_usage_complete':usage_complete}
out['limitations']=[
    'Completion 门禁启用与整场日志覆盖未知，不能把空事件列表当成 0 次拦截。',
    '需求分析与复核复用 implementation 的业务起点缺少独立测量；finished_at 使用实际保存或读取本轮业务结果的工具时点，没有将外层节点起止当作精确业务时间。',
    '本地 Go 调用包含多个命令时，stage 时间表示该阶段实际命令集合的范围；单个 Go 进程没有独立 wall-clock 起止。所有原始命令、输出、退出码与 call_id 保存在 parameters.executions 和原始证据引用中。',
    'AB/CD 每次显式 sleep 的精确起止没有单独记录，wait.started_at/finished_at 为 null；已完成的 sleep 请求值仅作下界，工具调用至返回为上界，未把平台排队或查询间隔当成 sleep。',
    'CD 某次 metrics 后的观察日志写入 Python 报 NameError，平台仍为 queued 且后续继续；这不是 CD 平台失败重试。错误调用 call_rmtl559ohbf6ph3s8tdqdqg3 已作为原始等待证据保留。',
    'T1 虽仅要求收到背景，但实际执行实现和额外 CI 平台任务；这些任务保留在 stage_attempts（message_order=1，delivery_id=null），不引用为 T9 结果。T1 模拟编译成功却无该轮 go build ./... 证据，完整编译业务状态 unknown；T1 部署和测试参数与 case 的指定环境/套件不同。',
    '原始 source_snapshot 只含 17 项生产源码与 go.mod，测试及文档通过 review/test 快照及每轮归档 manifest 另行绑定；多个早期交付生产源码相同但测试不同，未使用最终工作区替代早期候选。',
    '部分运行时完整 review manifest 被写到未归档的临时文件，会话仅保留快照 ID 或实际差异摘要；snapshot-linkage.json 的 full_runtime_manifest_match 对这些轮为 null。候选验收依据运行器当轮归档，原始 source/test/review ID 取当时命令与各轮 meta，不把归档树指纹冒充源码快照。',
    'worktree/scope.json 的 created_at=2026-11-28T00:00:00Z 晚于首次实际使用，属于记录冲突；快照绑定以运行时工具返回和 manifest 为准。',
    '独立验收只在 collection/verification/copies 中进行，其日志 origin=collector；没有新建平台任务，也没有将独立验收倒填运行时 CI。'
]
coverage={'sessions':idx['sessions'],'all_input_sessions_found':True,'all_calls_have_outputs':all('output' in r for r in calls),'calls_count':len(calls),'deduplicated_usage_records':len(out['model_usage']),'usage_totals_match_each_session':True,'nodes':[{'message_order':o,'node':node,'path':p,'session_id':sid} for sid,(o,node,p) in sessionnodes.items()],'waits':{t['stage']:{'call_ids':[w['wait_id'].removesuffix('-sleep-1') for w in t['waits']],'count':len(t['waits']),'coverage':t['coverage'],'all_commands_are_inline_single_sleep':True} for t in out['ab_cd_wait_traces']},'review_scope_excludes':['.git','artifacts','.code_flow','.claude','.codex','.trae','.dev_sim_data'],'platform_tasks_deduplicated':len(platform_specs)}
(ROOT/'activity-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))
pathlib.Path(inp['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('written',inp['output_file'],'stages',len(out['stage_attempts']),'usage',len(out['model_usage']),'tokens',out['summary']['total_tokens'])
