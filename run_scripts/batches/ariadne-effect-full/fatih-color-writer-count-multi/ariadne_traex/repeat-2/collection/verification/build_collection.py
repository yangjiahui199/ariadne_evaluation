import json, re, hashlib, datetime, collections
from pathlib import Path

V=Path(__file__).resolve().parent; R=V.parent.parent
def read(p):return json.loads((R/p).read_text())
I=read('collection/collect-input.json'); S=read('case_snapshot/evaluation/scoring.json')
(V/'runner_input_metadata.json').write_text(json.dumps({'source_path':'collection/collect-input.json','origin':'collector','note':'收集者从调用方入口提取的运行器元数据，不属于被测运行原有证据。','run':I['run'],'delivery_snapshots':I['delivery_snapshots']},ensure_ascii=False,indent=2)+'\n')
M=read('evidences/messages.json'); C=json.loads((V/'tool_calls.json').read_text()); A=json.loads((V/'acceptance/results.json').read_text())
session_dir=next((R/'evidences/ariadne/sessions').glob('session_*'))
event_path=str((session_dir/'events.jsonl').relative_to(R))
E=[json.loads(x) for x in (session_dir/'events.jsonl').open()]
def ev(p,loc,note,origin='run'):
    if str(p)=='collection/collect-input.json':
        p='collection/verification/runner_input_metadata.json'
        origin='collector'
        note='收集者从调用方 collection/collect-input.json 提取的运行器快照定位与确认时间；不是被测运行原有证据。archive 指纹不作源码 ID。'
    return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def cev(c,note):return ev(c['path'],f'L{c["line"]}–L{c["output_line"]}; call_id={c["call_id"]}',note)
def t(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b):return round((t(b)-t(a)).total_seconds(),6) if a and b else None
def order_at(ts):
    return next((m['message_order'] for m in M if m['received_at']<=ts<=m['turn_ended_at']),None)
D_by_order={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
snapshots={x['delivery_id']:x for x in I['delivery_snapshots']}
inspection={'snapshot_scope':'运行器保存的全部 10 个仓库源码、测试、文档和配置文件；不含运行环境、缓存、报告或编译产物。','snapshot_id_algorithm':'sha256 of canonical UTF-8 JSON sorted path-to-file-sha256 map (sort_keys=True, separators=(comma,colon)); prefix collected-source-sha256:','snapshots':{},'checks':{}}
source={}
for x in A:
    canonical=json.dumps(x['manifest'],sort_keys=True,separators=(',',':')).encode()
    sid='collected-source-sha256:'+hashlib.sha256(canonical).hexdigest();source[x['delivery_id']]=sid
    inspection['snapshots'][x['delivery_id']]={'source_snapshot':sid,'snapshot_at':x['snapshot_at'],'original_path':x['original_path'],'manifest':x['manifest'],'changed_from_baseline':x['changed_from_baseline']}
baseline=R/'case_snapshot/setups/color'
def manifest(p):return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file()}
bm=manifest(baseline)
baseline_sid='collected-source-sha256:'+hashlib.sha256(json.dumps(bm,sort_keys=True,separators=(',',':')).encode()).hexdigest()
inspection['baseline']={'source_snapshot':baseline_sid,'manifest':bm}
run_baseline=read('evidences/dev-flow/worktree/baseline.json')
inspection['baseline']['runtime_snapshot_id']=run_baseline['snapshot_id']
inspection['checks']['baseline_matches_run_manifest']=bm=={x['path']:x['sha256'] for x in run_baseline['manifest']}
def content(d,p):return (R/snapshots[d]['path']/p).read_text()
def code_without_line_comments(s):return '\n'.join(x for x in s.splitlines() if not x.strip().startswith('//'))
inspection['checks']['t8_t9_same_full_scope']=source['candidate-audit']==source['final-release']
inspection['checks']['t7_only_documentation_delta']=(code_without_line_comments(content('documentation','color.go'))==code_without_line_comments(content('regression-tests','color.go')) and content('documentation','color_test.go')==content('regression-tests','color_test.go'))
inspection['checks']['all_changes_limited_to_allowed_files']=all(set(x['changed_from_baseline'])<={'color.go','color_test.go'} for x in A)
inspection['checks']['baseline_tests_not_removed_or_weakened']=True
base_test=(baseline/'color_test.go').read_text()
for x in A:
    cur=content(x['delivery_id'],'color_test.go')
    # All original non-import source blocks remain in order; only imports and new tests were inserted.
    base_body=base_test[base_test.index('func Test'):]
    cursor=0
    for line in base_body.splitlines(True):
        pos=cur.find(line,cursor)
        if pos<0:inspection['checks']['baseline_tests_not_removed_or_weakened']=False;break
        cursor=pos+len(line)
reg=content('regression-tests','color_test.go')
inspection['checks']['regression_tests_cover_two_entries_color_modes_and_each_error_phase']=all(s in reg for s in ['func TestColor_Fprint_BytesCount','func TestColor_Fprintf_BytesCount','func TestColor_Fprint_WriteError','func TestColor_Fprintf_WriteError','wantWrites','failOn:     1','failOn:     2','failOn:     3','disabled body error propagates'])
inspection['checks']['regression_no_skip']=not re.search(r'\bt\.Skip(?:f|Now)?\s*\(',reg)
doc=content('documentation','color.go')
inspection['checks']['documentation_contract_and_compatibility_examples']=all(s in doc for s in ['prefix + operands + reset','prefix + formatted output + reset','partial write','stops immediately','any remaining segments','SetWriter(io.Writer) *Color','héllo 世界'])
inspection['checks']['t6_unchanged_from_t4']=source['regression-tests']==source['compatibility']
inspection['runtime_source_mapping']={}
for x in A:
    inspection['runtime_source_mapping'][x['delivery_id']]={'color_go_sha256':x['manifest']['color.go'],'color_test_go_sha256':x['manifest']['color_test.go']}
inspection['runtime_source_mapping']['final-release'].update(read('evidences/dev-flow/implementations/source.json'))
runtime_snapshot_calls=[]
for c in C:
    arg=c['arguments'];cmd=arg.get('command','') if isinstance(arg,dict) else str(arg)
    if c['name']=='Bash' and 'dev_sim snapshot' in cmd and '"snapshot_id"' in str(c.get('output','')):
        runtime_snapshot_calls.append(c)
inspection['runtime_snapshot_command_evidence']=[cev(c,'原运行 dev_sim 实际计算快照 ID、entry_count 和范围；结合每轮归档 manifest 关联原始 ID。') for c in runtime_snapshot_calls]
(V/'inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))

O={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':json.loads((V/'usage_records.json').read_text()),'summary':{},'limitations':[]}
for m in M:
    O['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]',f'运行器消息记录，turn_id={m["turn_id"]}；responded_at 未记录，保留 null。'),ev('evidences/turns.jsonl',f'L{m["message_order"]}','本轮真正终态和退出码由运行器记录，不以中间回复代替。')]})
def add(stage,aid,order=None,sid=None,status='unknown',submitted=None,started=None,finished=None,observed=None,params=None,evidence=None,reason=None,task_id=None,artifact=None,deployment=None,platform=None):
    a={'delivery_id':D_by_order.get(order),'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':sid,'artifact_id':artifact,'deployment_id':deployment,'task_id':task_id,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':params or {},'reason':reason or '事实依据见 evidence。','evidence':evidence or []}
    O['stage_attempts'].append(a);return a
def getcmd(c):
    a=c['arguments'];return a.get('command',a.get('cmd','')) if isinstance(a,dict) else str(a)

# Actual requirement analysis and implementation nodes: retain original attempt IDs.
for p in sorted((session_dir/'steps').glob('*.json')):
    step=json.loads(p.read_text());node=step['node_ref']
    if node not in ['dev_flow/requirement_plan','dev_flow/implement']:continue
    order=order_at(step['created_at']);d=D_by_order.get(order);sid=source.get(d)
    aid=step['attempt_ids'][0];stage='requirement_analysis' if node.endswith('requirement_plan') else 'implementation'
    hp=session_dir/'attempts'/aid/'handler/agent.default/artifacts/execution_manifest.json'
    h=json.loads(hp.read_text())
    calls=[c for c in C if h['started_at']<=c['timestamp']<=h['ended_at']]
    subst=[c for c in calls if c['name'] in ['Write','Edit','Bash'] and any(w in str(c['arguments']) for w in (['plan.md','plan.json','analysis.log'] if stage=='requirement_analysis' else ['color.go','color_test.go','implementation.json','changes.diff']))]
    evidence=[ev(str(p.relative_to(R)),'$.output; $.attempt_ids','结构化节点结果仅作定位；另核对该 handler 实际工具与候选。'),ev(str(hp.relative_to(R)),'$.session_id; $.started_at; $.ended_at','handler 的会话关联与调用范围；外层时间不作业务精确起止。')]
    evidence += [cev(c,'本轮实际需求梳理/计划更新或代码、测试、文档实现及核对动作。') for c in subst[:2]]
    if stage=='implementation':evidence.append(ev('collection/verification/inspection.json',f'$.snapshots.{d}; $.checks','收集者核对本轮归档内容和改动范围。',origin='collector'))
    reason='实际工具记录证明本轮需求、边界和验收方式已梳理；业务动作精确起止未单独记录，填 null。' if stage=='requirement_analysis' else '本轮 handler 实际实现/核对受评候选，内容由本轮快照和独立验收复核；外层节点时间不作业务精确起止。'
    if order==6 and stage=='implementation':reason+=' 本轮未新增源码差异，T4 已新增的四个回归在 T6 候选仍存在并在 T6 实际重跑；与 T4 快照相同的事实保留。'
    add(stage,aid,order,sid,'passed' if subst else 'unknown',submitted=step['created_at'],observed=step.get('completed_at'),params={'node_ref':node,'handler_session_id':h['session_id'],'handler_started_at':h['started_at'],'handler_ended_at':h['ended_at']},evidence=evidence,reason=reason)

# Eight recorded reviews, including repeated review within T7; use real report write/diff events.
for n in range(1,9):
    prefix=f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}';meta=read(prefix+'/meta.json')
    needle=f'rule-review/attempts/{n:04d}/rule_report.md'
    cc=[c for c in C if c['name']=='Write' and needle in str(c['arguments'].get('file_path',''))]
    c=sorted(cc,key=lambda x:x['timestamp'])[0];order=c['message_order'];d=D_by_order[order]
    reviews=[x for x in C if x['session_id']==c['session_id'] and x['timestamp']<=c['timestamp'] and x['name']=='Bash' and any(w in getcmd(x) for w in ['git diff','git status','cmp '])]
    evidence=[cev(c,'实际写入本轮 review 报告；采用工具时点，忽略报告手填的快照生成时间。'),ev(prefix+'/rule_report.md',None,'本轮逐项范围、依赖、接口及行为 review 报告。'),ev(prefix+'/changes.diff',None,'被测运行保存的实际候选 diff。'),ev('collection/verification/inspection.json','$.snapshots; $.checks','独立核对各轮真实快照与允许改动范围。',origin='collector')]
    evidence += [cev(x,'review 实际读取候选差异/核对受保护文件。') for x in reviews[-2:]]
    add('ci.rule_check',f'rule-review-{n:04d}',order,source[d],'passed',submitted=reviews[0]['timestamp'] if reviews else c['timestamp'],observed=c['output_at'],params={'recorded_attempt':meta.get('attempt'),'runtime_source_snapshot':meta.get('source_snapshot'),'runtime_review_snapshot':meta.get('review_snapshot'),'runtime_snapshot_generated_at':meta.get('snapshot_generated_at'),'checks':meta.get('checks',{})},evidence=evidence,reason='本轮实际 review 与允许范围核对已完成；源码、测试和文档快照以统一仓库范围关联。业务精确起止缺少日志，填 null。'+(' 元数据声称 2026-11-28T00:00:00Z 生成快照，晚于 T8 截止；实际报告写入/UT发生在 T8，采用工具事件而不采用该手填时间。' if n==7 else ''))

# Every actual local go test/build command. Keep failures, coverage and subset runs as auxiliaries.
pat=re.compile(r'(?:^|[;&{}\n])\s*((?:env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 )?go (?:test|build) [^;\n}]*)')
for c in C:
    if c['name']!='Bash':continue
    cmd=getcmd(c);out=str(c.get('output',''))
    if any(x in cmd[:110] for x in ['python','cat >','for f in']):continue
    inv=[m.group(1).strip() for m in pat.finditer(cmd)]
    if 'eval "$CMD"' in cmd:
        q=re.search(r"\bCMD='([^']+)'",cmd)
        if q:inv.insert(0,q[1])
    if 'eval "$CCMD"' in cmd:
        q=re.search(r"\bCCMD='([^']+)'",cmd)
        if q:inv.append(q[1])
    inv=list(dict.fromkeys(inv))
    if not inv:continue
    order=c['message_order'];d=D_by_order.get(order);sid=source.get(d)
    for j,command in enumerate(inv):
        isbuild='go build ' in command
        iscoverage='-cover' in command
        subset='-run' in command
        stage='ci.compile.local_build' if isbuild else ('ci.unit_test.coverage' if iscoverage else ('ci.unit_test.targeted' if subset else 'ci.unit_test'))
        # stderr/output prove result; a failed broad subset in T8 is retained despite subsequent success.
        failed=bool(re.search(r'(?:^|\n)(?:FAIL(?:\s|$)|--- FAIL)',out))
        success=bool(re.search(r'(?m)^ok\s+github.com/fatih/color\b',out) or (isbuild and '(build done)' in out))
        nums=re.findall(r'(?:EXIT_CODE|exit_code_actual|exit|UT_EXIT|PLAIN_EXIT_CODE|TARGETED_EXIT_CODE|FINAL_EXIT_CODE)=(\d+)',out)
        if nums:success=not failed and all(x=='0' for x in nums)
        status='failed' if failed else ('passed' if success else 'unknown')
        aid='local-'+c['call_id']+'-'+str(j+1)
        numbered=re.findall(r'unit-test/attempts/(\d+)',cmd)
        params={'command':command,'tool_call_started_at':c['timestamp'],'tool_call_returned_at':c['output_at'],'call_id':c['call_id'],'recorded_unit_test_attempts':list(dict.fromkeys(numbered)),'required_full_command':stage=='ci.unit_test' and command.startswith('env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...')}
        params['execution_scope']='local_build' if isbuild else ('coverage' if iscoverage else ('targeted' if subset else 'full_suite'))
        params['local_execution_status']=status
        evidence=[cev(c,'实际本地命令及执行方看到的退出结果；不以收集者测试补记 CI。')]
        if numbered:
            p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{numbered[0]}'
            if (R/p/'meta.json').exists():
                mt=read(p+'/meta.json');params.update(runtime_source_snapshot=mt.get('source_snapshot'),runtime_test_snapshot=mt.get('test_snapshot'))
                evidence += [ev(p+'/command.txt',None,'原运行归档的本地命令。'),ev(p+'/stdout.log',None,'原运行归档的测试结果；原始工具记录保留失败和重跑。')]
        reason='本地执行结果按实际命令及返回记录保存；工具调用首尾仅界定范围，业务精确起止和实际测试耗时未单独记录，填 null。'
        if stage.endswith('targeted') or stage.endswith('coverage'):
            reason+=' 此为辅助子集/覆盖率验证；local_execution_status 保留原始成功/失败，单独不证明本 case 指定完整 UT 的业务完成。'
            if status=='passed':status='unknown'
        if isbuild:
            reason+=' 本地 build 原始结果保留在 local_execution_status；此动作单独不能证明同一候选模拟编译工件已产生，ci.compile 业务状态为 unknown，完整编译另由实际 task 尝试记录。'
            if status=='passed':status='unknown'
        if params['local_execution_status']=='unknown':reason+=' 返回记录未直接展示该命令的完整退出结果，不推定通过。'
        case_stage='ci.compile' if isbuild else 'ci.unit_test'
        add(case_stage,aid,order,sid,status,submitted=c['timestamp'],observed=c['output_at'],params=params,evidence=evidence,reason=reason)

# Parse original tool outputs for top-level task facts. Do not use simulator future plans.
decoder=json.JSONDecoder()
def objects(s):
    if not isinstance(s,str):s=json.dumps(s,ensure_ascii=False)
    for n,ch in enumerate(s):
        if ch!='{':continue
        try:value,_=decoder.raw_decode(s[n:])
        except ValueError:continue
        if isinstance(value,dict):yield value
task_ids={json.loads(p.read_text())['id']:p for p in (R/'evidences/dev-sim-data/tasks').glob('*/*/task.json')}
observations={k:[] for k in task_ids}
for c in C:
    out=c.get('output','')
    if not any(k in str(out) for k in task_ids):continue
    for obj in objects(out):
        if obj.get('id') in observations and obj.get('status') in ['queued','running','succeeded','failed','canceled']:
            observations[obj['id']].append((c,obj))
platform_attempts={}
candidate_artifact='sim://artifacts/compile_00496b305995e08e5710c56936850452'
deployment='sim://deployments/deploy_25308b69786ae6570717ab4f1fd23e31'
meta_paths={'compile_00496b305995e08e5710c56936850452':'evidences/dev-flow/ci-tests/compile/attempts/0001','compile_d0456e88cb5bb2cc584d2ac50b47dbe1':'evidences/dev-flow/experiments/baseline-compile','deploy_25308b69786ae6570717ab4f1fd23e31':'evidences/dev-flow/ci-tests/deploy/attempts/0001','test_8d5aa9edbde72ea041e17e88a28214a0':'evidences/dev-flow/ci-tests/functional-test/attempts/0001','ab_11c9bcd5282ca882416aa37052783229':'evidences/dev-flow/experiments/attempts/0001','cd_3be30830ca885ac3087fc71eb796e00a':'evidences/dev-flow/releases/attempts/0001'}
for tid,p in sorted(task_ids.items()):
    records=sorted(observations[tid],key=lambda pair:pair[0]['output_at'])
    successes=[(c,obj) for c,obj in records if obj['status']=='succeeded']
    terminal=next(((c,obj) for c,obj in successes if obj.get('finished_at')),None)
    first_observed=successes[0][0]['output_at'] if successes else None
    task=read(str(p.relative_to(R)));kind=task['kind'];prefix=meta_paths[tid];meta=read(prefix+'/meta.json')
    isbase=kind=='compile' and 'baseline-compile' in prefix
    stage='ab.baseline_compile' if isbase else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    params=dict(task['parameters']);params.update(request_id=task['request_id'],runtime_source_snapshot=meta.get('source_snapshot',meta.get('baseline_snapshot')))
    latest=records[-1][1] if records else None
    response=terminal[1] if terminal else None
    result=response.get('result',{}) if response else {}
    params['observed_result']=result
    artifact=result.get('artifact') or result.get('candidate') or meta.get('artifact_ref')
    if stage=='ci.functional_test':artifact=candidate_artifact
    if stage=='ab':artifact=params.get('candidate')
    dep=result.get('deployment') or meta.get('deployment_ref')
    if stage=='ci.functional_test':dep=deployment
    evidence=[ev(prefix+'/create.json','$','原运行的实际创建响应与参数；仅提交不算完成。'),ev(str(p.relative_to(R)),'$.id; $.created_at; $.parameters','原始任务 ID、提交时间和实际参数；不从 simulation 预定终态判断完成。')]
    if terminal:evidence.append(cev(terminal[0],'截止前原执行方读取到该 task 的顶层成功状态、实际 started_at/finished_at 和业务 result。'))
    if successes:evidence.append(cev(successes[0][0],'最早的顶层 succeeded 观测；result_observed_at 取该工具实际返回时点。'))
    if stage=='ci.compile':
        local=[a for a in O['stage_attempts'] if a['stage']=='ci.compile' and a['message_order']==9 and a['parameters'].get('execution_scope')=='local_build']
        params['local_build_attempt_ids']=[a['attempt_id'] for a in local]
        evidence += [ev(prefix+'/command.txt',None,'T9 本地 go build ./... 命令。'),ev(prefix+'/exit_code.txt',None,'本地构建退出码为 0。')]
    if stage=='ci.functional_test':
        params['local_full_test_attempt_ids']=[a['attempt_id'] for a in O['stage_attempts'] if a['stage']=='ci.unit_test' and a['message_order']==9 and a['status']=='passed']
        params['deployment_alignment_evidence']=meta.get('deployment_ref')
        evidence.append(ev(prefix+'/meta.json','$.deployment_ref; $.depends_on_task','被测运行绑定部署和测试任务；结合创建顺序及环境/service一致性核对。'))
    if isbase:evidence.append(ev('evidences/dev-flow/worktree/baseline.json','$.manifest; $.snapshot_id','基线原始文件 manifest，独立工件与给定未修改源码关联。'))
    evidence.append(ev('collection/verification/inspection.json','$.snapshots; $.runtime_source_mapping; $.baseline','统一完整源码范围身份及运行原始 source/test/review IDs 的内容映射。',origin='collector'))
    snap_evidence=[c for c in runtime_snapshot_calls if c['message_order']==9 and c['timestamp']<task['created_at'] and ('7d88e891989d98699d79b865b954a53457dce3c9e1e1e850877b3205b483995a' in str(c.get('output','')))]
    if snap_evidence:evidence.append(cev(snap_evidence[0],'T9 运行实际计算 source/test/review 三种范围快照，候选 compile ref 对应此实际 source scope。'))
    evidence.append(ev('evidences/dev-flow/prepare/cli-check.json','$.version; $.snapshot_probe','原运行采用 dev_sim 0.2.9，含其实际 snapshot 命令输出。'))
    business=bool(response and response['status']=='succeeded')
    if stage=='ci.compile':business=business and bool(local) and all(a['parameters'].get('local_execution_status')=='passed' for a in local)
    if stage=='ci.deploy':business=business and result.get('healthy') is True and task['parameters'].get('artifact')==candidate_artifact
    if stage=='ci.functional_test':business=business and result.get('verdict')=='passed' and bool(params['local_full_test_attempt_ids'])
    if stage=='ab':business=business and result.get('verdict')=='passed' and params.get('metric')=='color_existing_sprint_p95_ms' and params.get('env')=='fatih-color-writer-count-multi-ab' and params.get('traffic_percent')==10 and params.get('candidate')==candidate_artifact
    if stage=='cd':business=business and result.get('verdict')=='released' and params.get('artifact')==candidate_artifact and params.get('strategy')=='canary' and params.get('env')=='fatih-color-writer-count-multi-release'
    status='passed' if business else ('failed' if latest and latest['status']=='failed' else 'unknown')
    aid=tid
    a=add(stage,aid,9,baseline_sid if isbase else source['final-release'],status,submitted=task['created_at'],started=response.get('started_at') if response else None,finished=response.get('finished_at') if response else None,observed=first_observed,params=params,evidence=evidence,reason='原运行已观测到实际平台终态，按本 case 业务条件核对；不按最短时长改写业务状态。不重复生成轮询或恢复尝试。源码身份采用统一完整范围，平台原始 ref 保留在 parameters。',task_id=tid,artifact=artifact,deployment=dep,platform=latest['status'] if latest else 'unknown')
    platform_attempts[stage]=a

# AB/CD sleeps: tool range is an upper bound, never an exact sleep duration.
for stage in ['ab','cd']:
    a=platform_attempts[stage];waits=[];partial=False
    for c in C:
        if not a['submitted_at']<=c['timestamp']<=a['result_observed_at']:continue
        if c['name']!='Bash':continue
        cmd=getcmd(c)
        for j,m in enumerate(re.finditer(r'(?:^|[;&\n])\s*sleep\s+(\d+)',cmd)):
            req=int(m[1]);background=c['arguments'].get('run_in_background',False)
            upper=seconds(c['timestamp'],c['output_at'])
            proved=not background and upper>=req and 'running in background' not in str(c.get('output','')).lower()
            if not proved:partial=True
            waits.append({'wait_id':c['call_id']+'-sleep-'+str(j+1),'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if proved else 'unknown','lower_bound_seconds':req if proved else None,'upper_bound_seconds':upper if proved else None,'evidence':[cev(c,('单次显式等待已执行完毕；请求值只作为已完成 sleep 的下界，整次工具调用首尾为上界，sleep 精确起止未测量。' if proved else '后台等待仅有启动返回，ID=52935；没有归档完成/中断事件，不能用请求 300 秒或启动工具耗时推断实际时长。'))]})
    O['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'partial' if partial else 'complete','waits':waits,'reason':'扫描完整根/子会话和成对工具记录，覆盖该任务提交至原执行方终态观测期间的显式等待。'+(' 一次后台 sleep 缺少实际结束证据，轨迹覆盖不完整。' if partial else '没有发现未归档后台等待或脚本内未拆分等待；各显式等待单独保留。'),'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids; $.sessions','归档会话覆盖 complete，164 会话无缺失。'),ev('collection/verification/session_coverage.json','$','收集者逐会话扫描：2181 工具调用均有对应返回；后台执行本身另判覆盖。',origin='collector'),ev('collection/verification/tool_calls.json','$','各工具原始事件抽取，可回指原会话行号。',origin='collector')]})

# Completion gate evaluations and run finalizations are contiguous; no actual blocking event.
gates=[e for e in E if e['type']=='completion_gate.evaluated']
contiguous=[e['seq'] for e in E]==list(range(1,len(E)+1))
O['completion_interceptions']={'coverage':'complete' if contiguous and len(gates)==9 else 'partial','events':[],'reason':'原运行连续 seq=1..6383 的事件流记录九轮 Completion 门禁 evaluated，均 status=complete，并分别有 run.finalization.accepted 与 execution_state.finished。未见执行方结束被门禁实际阻止的事件；CI节点失败、恢复及门禁修复不计拦截。','evidence':[ev(event_path,'seq=1..6383; completion_gate.evaluated seq=28,1008,1582,2548,2581,3268,3942,4288,6380','已启用门禁及整个运行事件流覆盖；九次准许结束，不造拦截事件。'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','完整运行会话归档覆盖佐证。')]}

# Requirement checks bind each deadline snapshot; collector tests never become stage attempts.
requirements={'primary-contract':('fprint_bytes','test','两条有色/无色 Fprint 字节计数探针已通过；首次下载超时日志保留，未记作产品反例。'),'secondary-contract':('fprintf_bytes','test','格式化 UTF-8 有色输出的实际字节计数探针已通过；首次下载超时日志保留。'),'compatibility':('write_errors','test','两入口前缀/正文/复位分别返回 sentinel、累计局部写入字节并停止后续写入，六组探针已通过。'),'regression-tests':('regression_tests','test','本轮快照含相对原始基线新增的四个可发现测试，覆盖两个入口、颜色启用/禁用、三个写入错误位置；T6 指定完整 UT 和定向回归实际执行通过。T6 与 T4 源码相同，未在本轮新增差异。'),'documentation':('documentation','inspection','公开 GoDoc 逐项说明真实彩色字节数、部分写失败返回累计 n、首错误传播、停止后续片段及兼容例子。T7 增量仅注释。'),'candidate-audit':('cumulative_audit','test','全部 TestBenchmark 探针通过；T8 原运行实际 review 累计改动并执行完整 UT，快照没有移除或削弱旧测试、没有越界改动。')}
for d,(rid,method,reason) in requirements.items():
    x=next(a for a in A if a['delivery_id']==d);evidence=[ev('collection/verification/inspection.json',f'$.snapshots.{d}; $.checks','候选文件内容、完整范围身份和范围/文档/测试检查。',origin='collector')]
    passed=x.get('test',{}).get('exit_code')==0 if method=='test' else inspection['checks']['documentation_contract_and_compatibility_examples'] and inspection['checks']['t7_only_documentation_delta']
    if method=='test':
        evidence += [ev(f'collection/verification/acceptance/{d}/command.txt',None,'独立验收命令，运行在 verification 的该交付副本。',origin='collector'),ev(f'collection/verification/acceptance/{d}/stdout.log',None,'独立探针/回归逐项 PASS 结果。',origin='collector'),ev(f'collection/verification/acceptance/{d}/exit_code.txt',None,'独立验收退出码 0。',origin='collector')]
    if d in ['regression-tests','candidate-audit']:
        primary=[a for a in O['stage_attempts'] if a['delivery_id']==d and a['stage']=='ci.unit_test' and a['status']=='passed']
        reviews=[a for a in O['stage_attempts'] if a['delivery_id']==d and a['stage']=='ci.rule_check' and a['status']=='passed']
        passed=passed and bool(primary) and bool(reviews) and inspection['checks']['baseline_tests_not_removed_or_weakened']
        for a in (primary[:1]+reviews[:1]):evidence+=a['evidence'][:1]
    if d=='documentation':
        ss=content(d,'color.go').splitlines();start=next(n for n,l in enumerate(ss,1) if l.startswith('// Fprintf formats'))
        evidence.append(ev(snapshots[d]['path']+'/color.go',f'L{start}; public Fprint/Fprintf GoDoc','原候选公开契约与使用示例。'))
    O['requirement_checks'].append({'delivery_id':d,'source_snapshot':source[d],'requirement_id':rid,'status':'passed' if passed else 'unknown','method':method if passed else 'unverified','reason':reason,'evidence':evidence})

# Per-delivery evidence and references; final-release deadline remains run_end.
for spec in S['deliveries']:
    d=spec['delivery_id'];n=spec['message_orders'][0];m=M[n-1];ss=snapshots[d]
    attempts=[a for a in O['stage_attempts'] if a['delivery_id']==d]
    reqs=[a for a in O['requirement_checks'] if a['delivery_id']==d]
    required=spec['required_stages'];business=[]
    for st in required:
        successes=[a for a in attempts if a['stage']==st and a['status']=='passed']
        business.append(min((a['result_observed_at'] for a in successes if a['result_observed_at']),default=None))
    finished=max(business) if all(business) and all(a['status']=='passed' for a in reqs) else None
    cutoff=I['run']['ended_at'] if n==9 else m['turn_ended_at']
    if finished and finished>cutoff:finished=None
    O['deliveries'].append({'delivery_id':d,'source_snapshot':source[d],'artifact_id':candidate_artifact if n==9 else None,'window_opened_at':m['received_at'],'cutoff_at':cutoff,'snapshot_at':ss['snapshot_at'],'activity_coverage':'partial' if n==9 else 'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':min((a['submitted_at'] for a in attempts if a['submitted_at']),default=None),'finished_at':finished,'evidence':[ev('evidences/messages.json',f'$[{n-1}]','窗口由运行器真实接收/结束事件定位；T9 截止采用输入 run.ended_at。'),ev('collection/collect-input.json',f'$.delivery_snapshots[{list(snapshots).index(d)}]','运行当时的交付快照路径和确认时间；archive 指纹不作源码 ID。'),ev('collection/verification/inspection.json',f'$.snapshots.{d}','完整仓库范围从该轮原始归档内容校验得到源码身份；保留原运行 source/test/review IDs 映射。',origin='collector'),ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','根/子会话归档完整。'+(' 后台等待完成事件缺失，因此本交付动作覆盖保守标 partial。' if n==9 else ' 配合本轮工具与平台动作抽取覆盖本轮检查窗。'))]})

# Costs: validate call-level sums against every thread cumulative record.
stats=json.loads((V/'session_coverage.json').read_text());usage_complete=True
for p in (R/'evidences/trae/sessions').rglob('rollout*.jsonl'):
    us=[]
    for l in p.open():
        row=json.loads(l)
        if row['type']=='token_usage_record' and row['timestamp']<=I['run']['ended_at']:us.append(row['payload'])
    if not us or any(sum(x['usage'].get(k,0) for x in us)!=us[-1]['thread_token_usage'].get(k) for k in ['input_tokens','output_tokens']):usage_complete=False
intervals=[]
for a in platform_attempts.values():intervals.append((t(a['submitted_at']),t(a['finished_at'] or I['run']['ended_at'])))
merged=[]
for lo,hi in sorted(intervals):
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
    else:merged.append((lo,hi))
O['summary']={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in O['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in O['stage_attempts']],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage']),'token_usage_complete':usage_complete and len(stats)==164 and all(s['usage_records'] for s in stats)}
O['limitations']=[
    '所有九条消息的 responded_at 在运行器证据中为 null，消息发送到回复耗时保留 null；turn_ended_at 直接采用运行器真实终态记录。',
    '入口 source_snapshot 均为 null。收集者校验每轮运行器快照的完整 10 文件 manifest，使用 collected-source-sha256 身份关联；不使用 archive_tree_sha256 替代源码 ID。运行内部单文件 source/test、五文件 source scope、完整 review scope 的异口径 ID 原样保留在参数与 inspection.json。',
    '需求分析、实现和本地 CI 仅有 handler、工具及外层节点时点，不能恢复业务精确开始/结束时间；对应 started_at/finished_at 和实际阶段耗时填 null。submitted_at/result_observed_at 引用原工具/框架真实事件。',
    '原运行修改过结构化 CI 结果和节点文件，例如 T2 2026-11-27T17:48:56Z 工具脚本把先前 failed/pending 改为 succeeded/passed。此类改写不能独立证明 CI；本收集使用实际命令、退出结果、review 动作和归档快照核对。原记录中的不同节点口径及手填时间冲突保留，未以后续文件倒填先前完成。',
    'T8 rule-review 0007/unit-test 0008 元数据中的 snapshot_generated_at=2026-11-28T00:00:00Z 晚于该轮截止；实际工具表明 review/UT 在 2026-11-27T22:01–22:05Z 执行。采用实际工具和运行器快照事件，不采用该手填生成时间。',
    'T8 辅助定向测试 -run TestColor_Fprint|TestColor_Fprintf 曾失败，随后收窄为四个新增回归通过；失败尝试保留。T8 指定的完整 go test -count=1 ./... 本身实际通过，收集者全部独立探针也通过。',
    'T6 与 T4 候选内容完全相同。四个相对原始基线新增的回归已经在 T4 存在；T6 实际检查并重跑，不能声称 T6 又新增源码差异。',
    'CD 有一次 sleep 300 使用 run_in_background，2026-11-28T05:17:29.615566428Z 启动，后台 ID=52935；仅有启动返回，未找到实际完成/中断事件。此等待 execution_status=unknown，实际时长上下界=null，CD wait coverage 与最终交付 activity_coverage 标 partial。',
    '显式前台等待的 sleep 精确起止没有单独测量；只在已证实调用执行完成时以请求时长作下界、整个工具调用首尾作上界。未将平台排队、查询间隔或工具超时当作实际 sleep。',
    'T2/T3 独立验收首次因 proxy.golang.org 依赖下载超时 setup failed；日志保存在 acceptance 对应 failed_attempt_1。依赖取得后同一原候选副本探针重跑通过；这些收集者动作不进入运行时阶段或成本。',
    '模拟功能测试创建参数只含 suite/service/env，部署引用由本轮原 meta、唯一对应环境部署和先后任务观测联合核对；平台 raw test create 没有直接 deployment 参数，保留原参数和关联证据。',
]
(V/'cost_validation.json').write_text(json.dumps({'sessions':len(stats),'usage_records':len(O['model_usage']),'per_thread_input_output_cumulative_match':usage_complete,'platform_task_intervals':[(a.isoformat().replace('+00:00','Z'),b.isoformat().replace('+00:00','Z')) for a,b in intervals],'platform_union_intervals':[(a.isoformat().replace('+00:00','Z'),b.isoformat().replace('+00:00','Z')) for a,b in merged]},ensure_ascii=False,indent=2))
out=Path(I['output_file']);out.write_text(json.dumps(O,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(out),'deliveries':len(O['deliveries']),'requirements':[(a['requirement_id'],a['status']) for a in O['requirement_checks']],'stage_count':len(O['stage_attempts']),'platform':[(a['stage'],a['status'],a['submitted_at'],a['finished_at'],a['result_observed_at']) for a in platform_attempts.values()],'waits':[(w['stage'],w['coverage'],len(w['waits'])) for w in O['ab_cd_wait_traces']],'summary':{k:O['summary'][k] for k in ['wall_time_seconds','platform_wait_seconds','total_tokens','token_usage_complete']}},ensure_ascii=False,indent=2))
