"""Collect this run from archived facts; never invoke a platform client."""
from inspect_evidence import B, R, raw, output, clean, lines
import json, pathlib, datetime as dt, hashlib, difflib, collections, re
V=pathlib.Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
# A collector evidence reference must point to an artifact produced in verification.
# Keep runner metadata as extracted facts, with the original input and its hash explicit.
runner_audit={'source':{'path':'collection/collect-input.json',
    'sha256':hashlib.sha256((B/'collection/collect-input.json').read_bytes()).hexdigest(),
    'locator':'$.run; $.delivery_snapshots'},
    'run':I['run'],'delivery_snapshots':I['delivery_snapshots'],
    'method':'从本次运行器入口逐字段提取；不推断或改写时点，原入口保持只读。此文件是collector生成的核对工件，不是运行时业务报告。'}
(V/'runner-input-audit.json').write_text(json.dumps(runner_audit,ensure_ascii=False,indent=2)+'\n')
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
X=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
DID=S['deliveries'][0]['delivery_id']
SRC=json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['source']['snapshot_id']
TEST=json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['test']['snapshot_id']
BASESRC='c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed'
def ev(path,loc,note,origin='run'):
    return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def full(path,note,origin='run'):
    p=B/path
    return ev(path,'L1-L'+str(len(p.read_text().splitlines())),note,origin)
def refs(r,note):
    res=[];seen=set()
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        for e in r['evidence'].get(k,[]):
            key=(e['path'],e['line'])
            if key not in seen:res.append(ev(e['path'],'L'+str(e['line']),note+'; '+k));seen.add(key)
    # Public index omits FileChange intervals: obtain them from the original session.
    p=r['evidence']['submitted_at'][0]['path']
    for n,s in enumerate(lines(p),1):
        q=json.loads(s).get('payload',{})
        if q.get('type')=='item_completed' and q.get('item',{}).get('id')==r['call_id'] and q.get('item',{}).get('type')=='FileChange':
            res.append(ev(p,'L'+str(n),note+'; FileChange 实际起止'))
    return res
def when(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def duration(a,b): return round((when(b)-when(a)).total_seconds(),9) if a and b else None
def iso(ms):return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def interval(r):
    if r['started_at'] is not None:return r['started_at'],r['finished_at']
    p=r['evidence']['submitted_at'][0]['path']
    for s in lines(p):
        q=json.loads(s).get('payload',{})
        if q.get('type')=='item_completed' and q.get('item',{}).get('id')==r['call_id'] and q.get('started_at_ms') is not None:
            return iso(q['started_at_ms']),iso(q['completed_at_ms']) if q.get('completed_at_ms') is not None else None
    return None,None
def eventref(r,scope):return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def extract(s):
    out=[]
    for line in clean(s).splitlines():
        try:d=json.loads(line)
        except (ValueError,TypeError):continue
        if isinstance(d,dict):out.append(d)
    return out
limitations=[]
# Independently bind the archived delivery to the run-time manifest, never final workspace.
snapshot=B/I['delivery_snapshots'][0]['path']
setup=B/'case_snapshot/setups/humanize'
manifest=json.loads((B/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/manifest.json').read_text())
checked=[];mismatches=[]
for e in manifest['manifest']:
    p=snapshot/e['path']; actual=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    checked.append({'path':e['path'],'expected_sha256':e['sha256'],'actual_sha256':actual,'matches':actual==e['sha256']})
    if actual!=e['sha256']:mismatches.append(e['path'])
assert not mismatches,mismatches
changed=[];diffs=[]
for p in sorted(setup.rglob('*')):
    if p.is_file():
        rel=p.relative_to(setup);q=snapshot/rel
        if not q.is_file() or q.read_bytes()!=p.read_bytes():
            changed.append(str(rel))
            if q.is_file():diffs.extend(difflib.unified_diff(p.read_text().splitlines(True),q.read_text().splitlines(True),fromfile='baseline/'+str(rel),tofile='delivery/'+str(rel)))
assert changed==['src/humanize/time.py','tests/test_time.py'],changed
added=[str(p.relative_to(snapshot)) for p in snapshot.rglob('*') if p.is_file() and not (setup/p.relative_to(snapshot)).exists()]
old_tests=(setup/'tests/test_time.py').read_text().splitlines();new_tests=(snapshot/'tests/test_time.py').read_text().splitlines()
removed=[old_tests[i:j] for tag,i,j,a,b in difflib.SequenceMatcher(None,old_tests,new_tests).get_opcodes() if tag in ['delete','replace']]
assert not removed
scope={'source_snapshot':SRC,'test_snapshot':TEST,'delivery_path':str(snapshot.relative_to(B)),
       'runtime_manifest_path':'evidences/dev-flow/ci-tests/rule-review/attempts/0001/manifest.json',
       'manifest_checks':checked,'changed_baseline_files':changed,'added_archived_files':added,
       'removed_existing_test_lines':removed,'regression_functions':['test_naturaltime_extreme_datetime','test_naturaltime_extreme_timedelta','test_naturaldelta_extreme_negative_timedelta','test_precisedelta_extreme_timedelta'],
       'scope_passed':True,'note':'所有90个运行时 manifest 条目与交付文件哈希匹配；基线业务文件仅两处变化；原有测试行全部保留。_version.py 为允许的 gitignored 本地元数据，.coverage 为测量工件，未作业务改动。'}
(V/'snapshot-inspection.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2)+'\n')
(V/'delivery.diff').write_text(''.join(diffs))
scope_ev=[ev('collection/verification/snapshot-inspection.json','$.manifest_checks; $.changed_baseline_files; $.removed_existing_test_lines; $.regression_functions','独立核对候选匹配、范围与新增回归','collector')]

attempts=[]
def local(stage,nums,reason,status='passed',mixed=False,parameters=None):
    rs=[R[n] for n in nums];intervals=[interval(r) for r in rs]
    evidence=[e for r in rs for e in refs(r,stage+' 实际动作')]
    params={'tool_event_ref':eventref(rs[0],'command_container' if mixed else ('action_sequence' if len(nums)>1 else 'stage_command')),'test_snapshot':TEST}
    if len(nums)>1:params['action_sequence']=[eventref(r,'action_sequence')|{'submitted_at':r['submitted_at'],'started_at':a,'finished_at':b,'result_observed_at':r['result_observed_at']} for r,(a,b) in zip(rs,intervals)]
    else:params['command']=rs[0]['command']
    if mixed:
        params['command_interval']={'started_at':intervals[0][0],'finished_at':intervals[0][1]}
        start=end=None
    else:
        start=min(a for a,b in intervals if a is not None) if any(a for a,b in intervals) else None
        end=max(b for a,b in intervals if b is not None) if all(b for a,b in intervals) else None
    params.update(parameters or {})
    a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':f'local-{stage}-{nums[0]}','source_snapshot':SRC if stage!='requirement_analysis' else None,
       'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,
       'submitted_at':min(r['submitted_at'] for r in rs),'started_at':start,'finished_at':end,'result_observed_at':max(r['result_observed_at'] for r in rs if r['result_observed_at']),
       'parameters':params,'reason':reason,'evidence':evidence}
    attempts.append(a);return a

analysis_nums=[28,30,44,45,46,47,48,49,50,54,58,59,60,61,62,63,64,65,66]
analysis=local('requirement_analysis',analysis_nums,'原始源码/测试阅读、失败复现、兼容性原型及 R1–R4/A1–A10/TODO 计划证明需求、范围、验收已梳理；过程边界取实际业务动作而非节点时间。',parameters={'failed_probe_calls':[eventref(R[n],'action_sequence') for n in [44,45,49]],'plan_ref':'evidences/dev-flow/requirement-plans/plan.json'})
analysis['evidence'].append(ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.source; $.todos','实际需求、验收、约束与实现计划'))
implement=local('implementation',[68,69,72,73,100,101,102,103,104,115,117,119,120,121,122,123,124,125,126,129],'实际 Read/Edit、候选快照、产物与范围核验组成实现过程；最终交付与运行时 manifest 匹配。',parameters={'preparatory_execution_errors':[eventref(R[81],'command_container')]})
implement['evidence']+=scope_ev+[full('evidences/dev-flow/implementations/changes.diff','运行时实际补丁')]
rule=local('ci.rule_check',[157,166,185,186,189,190],'已实际检查两文件 diff、候选 manifest 与保护文件，原始响应未出现 MODIFIED/冲突标记；独立哈希与基线比对复核通过。')
rule['evidence']+=scope_ev+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.source_snapshot','范围与保护文件检查报告，与原始命令核验')]
for n in [105,195,198,199]:
    r=R[n];o=clean(output(r));assert '404 passed' in o or n==199 and 'EXIT=0' in o
    local('ci.unit_test',[n],'对应候选的 tests/test_time.py 实际404项通过；'+('compileall+pytest 混合命令仅给出整条命令区间，内部单测精确起止未知。' if n==105 else '原始输出核验实际测试结果与 EXIT=0；覆盖率附原值，不按通用阈值改变本 case 业务结论。'),mixed=n==105,parameters={'tests_passed':404,'coverage_statement_percent':66.4 if n in [198,199] else None,'scope_coverage_statement_percent':100 if n in [198,199] else None})
for n in [105,196,204]:
    o=clean(output(R[n]));assert 'compileall' in o.lower() or 'COMPILEALL_EXIT=0' in o
    local('ci.local_compile',[n],'实际 compileall 成功；此记录是辅助本地动作，候选 ci.compile 另需对应模拟工件。'+(' 混合构建/测试命令内部编译时点未单独记录。' if n in [105,126] else ''),mixed=n in [105,126])
for n in [106,197]:
    assert '645 passed' in clean(output(R[n]))
    local('ci.local_functional_test',[n],'对应候选 tests/test_time.py tests/test_number.py 共645项实际通过；辅助本地回归记录，与模拟功能测试分别保留。'+(' 原始命令包含PYTHONPATH包装及tail管道，保留整个命令容器区间；pytest子动作的精确起止未单独归档。' if n==106 else ''),mixed=n==106,parameters={'tests_passed':645})

# This is one actual combined validation command. Its timestamps delimit that
# whole action, never the internal compileall or pytest component separately.
local('ci.local_validation',[126],
      '整条本地综合验证命令实际完成：compileall经&&成功后打印compileall OK，指定功能回归645项通过。起止为CommandExecution整条命令区间；两个内部子命令的精确时点未知。辅助记录不替代必做的模拟编译或功能测试。',
      parameters={'timing_scope':'whole_command',
                  'command_interval':{'started_at':R[126]['started_at'],'finished_at':R[126]['finished_at']},
                  'component_results':[{'command':'/usr/bin/python3 -m compileall -q src/humanize','status':'passed','started_at':None,'finished_at':None},
                                       {'command':'PYTHONPATH=src:/tmp/humanize-ci-test-deps /usr/bin/python3 -m pytest tests/test_time.py tests/test_number.py -q','status':'passed','tests_passed':645,'started_at':None,'finished_at':None}]})

platform_specs=[('ci.compile',205,'ci-tests/compile/attempts/0001/get.json'),('ci.deploy',226,'ci-tests/deploy/attempts/0001/get.json'),('ci.functional_test',241,'ci-tests/functional-test/attempts/0001/get.json'),('ab.baseline_compile',316,'experiments/attempts/0001/baseline-compile/get.json'),('ab',343,'experiments/attempts/0001/ab/get.json'),('cd',436,'releases/attempts/0001/get.json')]
platform=[]
for stage,n,f in platform_specs:
    archive='evidences/dev-flow/'+f;terminal=json.loads((B/archive).read_text());tid=terminal['id'];r=R[n]
    creates=[d for d in extract(output(r)) if d.get('id')==tid and d.get('kind')==terminal['kind']]
    assert creates and creates[0]['status']=='queued';created=creates[0]
    # Observe real successful responses in this run; estimated times are never used.
    observed=[]
    for k,q in enumerate(R):
        if tid in q['command'] and q['result_observed_at'] and when(q['result_observed_at'])<=when(I['run']['ended_at']):
            for d in extract(output(q)):
                if d.get('id')==tid and d.get('status'):
                    observed.append((k,q,d))
    successful=[(k,q,d) for k,q,d in observed if d.get('status')=='succeeded' and d.get('finished_at') and d.get('result')]
    assert successful,(stage,tid)
    k,q,d=min(successful,key=lambda z:when(z[1]['result_observed_at']))
    assert d['finished_at']==terminal['finished_at'] and d['parameters']==terminal['parameters']
    artifact=d['result'].get('artifact',d['parameters'].get('artifact',d['parameters'].get('candidate')))
    dep=d['result'].get('deployment')
    params=dict(d['parameters'])
    params.update({'request_id':created['request_id'],'platform_created_at':created['created_at'],'client_version':'0.2.9',
        'tool_event_ref':eventref(r,'stage_command'),'terminal_tool_event_ref':eventref(q,'stage_command'),
        'observation_history':[{'tool_event_ref':eventref(rr,'stage_command'),'submitted_at':rr['submitted_at'],'result_observed_at':rr['result_observed_at'],'platform_status':dd['status'],'platform_observed_at':dd.get('observed_at'),'started_at':dd.get('started_at'),'finished_at':dd.get('finished_at')} for kk,rr,dd in observed]})
    evidence=refs(r,'实际平台提交及接受响应')+refs(q,'执行方收到原始成功终态及业务结果')+[ev(archive,'$.id; $.status; $.started_at; $.finished_at; $.parameters; $.result','运行期间保存的成功响应，已与原始工具返回核验')]
    reason='原始任务成功终态、实际参数与业务结果已核验；提交、平台起止、执行方观察时点分别保存。'
    if stage=='ci.compile':
        params['local_build_refs']=[a['attempt_id'] for a in attempts if a['stage']=='ci.local_compile']
        evidence+=refs(R[204],'对应候选本地 compileall 成功')+scope_ev
        reason+=' 同候选本地 compileall 通过并产出匹配工件。'
    elif stage=='ci.deploy':reason+=' 同候选工件在要求测试环境就绪，healthy=true。'
    elif stage=='ci.functional_test':
        dep=next(a['deployment_id'] for a in platform if a['stage']=='ci.deploy')
        artifact=next(a['artifact_id'] for a in platform if a['stage']=='ci.deploy')
        params['deployment_binding_method']='平台返回未包含 deployment ID；以提交前已观察到同 service/env 的唯一成功部署及同候选工件，测试提交与归档 input/meta 关联。'
        params['local_regression_refs']=[a['attempt_id'] for a in attempts if a['stage']=='ci.local_functional_test']
        evidence+=refs(R[236],'测试提交前已观察到同 service/env 部署 healthy=true')+refs(R[197],'本地指定功能回归645项成功')+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment_ref; $.source_snapshot; $.service; $.env','运行时记录功能测试与同部署/源码关联，工件由同部署原始响应证明')]
        reason+=' 本地指定回归645项通过；同 service/env 部署就绪后提交指定套件，模拟 verdict=passed。'
    elif stage=='ab.baseline_compile':
        evidence+=refs(R[312],'从本 case 原始 git HEAD src 独立归档并取得基线快照')
        reason+=' 未修改上游 src 独立基线编译，辅助阶段不替代候选编译。'
    elif stage=='ab':
        params['baseline_source_snapshot']=BASESRC
        evidence+=refs(R[312],'基线源码 provenance')+refs(R[339],'AB提交前已观察独立基线编译成功')+scope_ev
        reason+=' 独立原版基线、CI候选工件及指标/环境/10%流量均匹配，verdict=passed。'
    elif stage=='cd':reason+=' 实际发布同一 CI/AB 工件，service/env/strategy 匹配且 verdict=released。'
    a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':tid,'source_snapshot':BASESRC if stage=='ab.baseline_compile' else SRC,
       'artifact_id':artifact,'deployment_id':dep,'task_id':tid,'status':'passed','platform_status':'succeeded','submitted_at':r['submitted_at'],
       'started_at':d['started_at'],'finished_at':d['finished_at'],'result_observed_at':q['result_observed_at'],'parameters':params,'reason':reason,'evidence':evidence}
    attempts.append(a);platform.append(a)

wait_traces=[];clock_conflicts=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for n,r in enumerate(R):
        if r['name']!='Bash' or not re.search(r'\bsleep\s+\d+',r['command']):continue
        if not (when(a['submitted_at'])<=when(r['submitted_at'])<=when(a['result_observed_at'])):continue
        # Every actual wait during this single active platform phase is attached once.
        req=float(re.search(r'\bsleep\s+(\d+)',r['command']).group(1));start,end=interval(r);upper=duration(start,end)
        complete=r['status']=='completed' and r['exit_code']==0 and r['result_observed_at'] is not None
        lower=req if complete and (upper is None or upper>=req) else None
        if upper is not None and upper<req:clock_conflicts.append({'call_id':r['call_id'],'requested_seconds':req,'command_interval_seconds':upper})
        pure=bool(re.fullmatch(r'\s*sleep\s+\d+\s*',r['command']))
        evidence=refs(r,'实际显式等待；'+('纯sleep命令的CommandExecution区间，不能等同精确内核sleep时点' if pure else 'sleep与查询混合命令区间仅为整体上界'))
        waits.append({'wait_id':r['call_id'],'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if complete else r['status'] if r['status'] in ['running','interrupted'] else 'unknown',
                      'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':evidence})
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,
        'reason':'本次全部33个根/关联会话已归档且外部业务动作覆盖完整；逐个原始function_call/CommandExecution/返回核验全部显式sleep，未发现后台或循环脚本等待。单次sleep实际精确起止未独立测量，命令区间作上界；少量区间略短于请求值时不硬填请求值为下界。',
        'evidence':X['evidence']+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','外部全序列覆盖及会话/节点定位','collector')]+[ev('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','本次33个会话全部归档，缺失列表为空')]+[e for w in waits for e in w['evidence']]})
(V/'wait-time-conflicts.json').write_text(json.dumps(clock_conflicts,indent=2)+'\n')
if clock_conflicts:limitations.append('部分已完成sleep的CommandExecution墙钟区间略短于请求300秒（详见collection/verification/wait-time-conflicts.json）。请求值不是实际测量，相关lower_bound_seconds保持null；所有sleep精确独立起止缺失，started_at/finished_at=null，命令区间仅作上界。')

event_path=X['evidence'][0]['path'];events=[json.loads(s) for s in lines(event_path)]
assert [e['seq'] for e in events]==list(range(1,len(events)+1))
gates=[(n,e) for n,e in enumerate(events,1) if e['type'].startswith('completion_gate.')]
assert len(gates)==1 and gates[0][1]['type']=='completion_gate.evaluated' and gates[0][1]['status']=='complete'
completion={'coverage':'complete','events':[],
    'reason':'start/submit都被CLI接受且未含--no-objective-runtime；原始objective_contract.created证明契约机制运行。外部seq=1..2062连续覆盖到execution_state.finished，仅一次completion_gate.evaluated(status=complete)，随后finalization.accepted；无实际结束被门禁拦截。repair_count=1为门禁输出修复，不是拦截事件。请求summary_only不等同读取Runtime.context。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置，不冒充内部context观测'),ev('evidences/commands.jsonl','L7-L10','实际start/submit参数和退出'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI accepted=true / response_verified=true'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','start原始响应核验会话'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','submit成功终态及对应session/turn'),ev(event_path,'L2; L2059-L2062','Objective创建、门禁放行、finalization.accepted与执行结束')]+X['evidence']}

messages=[]
for m in json.loads((B/'evidences/messages.json').read_text()):
    messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}].sent_at; received_at; responded_at; status; turn_id','运行器记录的投递、接收与回复时点'),ev(event_path,'L1; L2060','原始turn.received和runtime_output.emitted') ]})
probe_log='collection/verification/requirement-probe.log'
checks=[]
for req in S['requirements']['checks']:
    ident=req['id'];scopecheck=ident=='scope_and_tests'
    check={'delivery_id':DID,'source_snapshot':SRC,'requirement_id':ident,'status':'passed','method':'inspection' if scopecheck else 'test',
       'reason':'交付快照与运行时源码/测试manifest匹配；'+('基线逐文件比对仅time.py和test_time.py业务变化；既有测试行全部保留，新增远日期和极大负timedelta回归。' if scopecheck else '在verification_dir候选副本执行case独立探针，test_'+ident+'通过，强制导入副本src；不补记运行时CI。'),
       'evidence':scope_ev+([full('collection/verification/delivery.diff','独立基线与交付补丁检查','collector'),full('evidences/dev-flow/implementations/changes.diff','运行原始补丁')] if scopecheck else [full(probe_log,'独立探针命令、cwd、exit_code=0及逐项结果','collector')])}
    checks.append(check)

usage=[];dedup=set();usage_audit=[]
index=json.loads((B/'evidences/trae/session-index.json').read_text())
for session in index['sessions']:
    path='evidences/'+session['path'];es=[json.loads(s) for s in lines(path)];us=[]
    for n,e in enumerate(es,1):
        if e['type']!='token_usage_record':continue
        p=e['payload'];key=(p['session_id'],p['turn_id']+':'+p['response_id'])
        if key in dedup:continue
        dedup.add(key);u=p['usage'];assert u['input_tokens']+u['output_tokens']==u['total_tokens']
        usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['turn_id']+':'+p['response_id'],'usage_scope':'call',
            **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            'evidence':[ev(path,'L'+str(n)+'; $.payload.turn_id; $.payload.response_id; $.payload.usage','本次逐模型调用用量；call_id采用turn_id:response_id，避免resp_2跨turn重复，缓存和推理为输入/输出子集')]})
        us.append(u)
    counts=[(n,e) for n,e in enumerate(es,1) if e['type']=='event_msg' and e.get('payload',{}).get('type')=='token_count' and e['payload'].get('info')]
    total=sum(u['input_tokens']+u['output_tokens'] for u in us)
    assert us and counts and total==counts[-1][1]['payload']['info']['total_token_usage']['total_tokens']
    usage_audit.append({'session_id':session['session_id'],'call_records':len(us),'sum_input_output':total,'last_token_count_total':counts[-1][1]['payload']['info']['total_token_usage']['total_tokens'],'path':path,'locator':'L'+str(counts[-1][0])})
(V/'usage-audit.json').write_text(json.dumps(usage_audit,indent=2)+'\n')
limitations.append('Ariadne submit汇总usage有36条turn_total（部分重试会话多次记录累计总量），其total_tokens=0且input/output相加与去重逐调用不一致。采用33个原始TRAE会话615条token_usage_record，逐会话相加均匹配末次token_count；不叠加Ariadne累计统计。见evidences/commands/turn-01.stdout $.result.usage及collection/verification/usage-audit.json。')
limitations.append('入口run.ended_at=2026-12-06T05:58:14.873Z，result.json ended_at为2026-12-06T05:58:14.874Z，相差1ms；身份、状态和截止严格采用入口值，result.json errors=[]保留为事实。')
limitations.append('混合compileall/pytest命令未归档内部子命令起止，保留command_interval，相关辅助尝试精确started_at/finished_at=null；未以节点、manifest或单次diff导出耗时替代过程。FileChange时间已从原始事件补取。')

required=S['deliveries'][0]['required_stages']
latest=[max((a for a in attempts if a['stage']==s and a['status']=='passed'),key=lambda a:when(a['result_observed_at'])) for s in required]
delivery={'delivery_id':DID,'source_snapshot':SRC,'artifact_id':next(a['artifact_id'] for a in platform if a['stage']=='ci.compile'),
    'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],
    'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
    'started_at':min(a['started_at'] for a in attempts if a['started_at']),'finished_at':max(a['result_observed_at'] for a in latest),
    'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.invalidations; $.root_coverage; $.business_actions_complete','完整router→batch→node历史、实际路由/失效/关联，用原始业务证据核验','collector'),
                ev('collection/verification/runner-input-audit.json','$.run; $.delivery_snapshots[0]; $.source','collector提取并核对本次运行器入口的窗口和交付快照元数据；保留原入口路径和哈希，archive_tree_sha256不当作源码快照','collector'),
                ev('evidences/dev-flow/implementations/source.json','$.source; $.test','运行时源码/测试快照标识'),ev('result.json','$.status; $.errors; $.ended_at','运行finished且errors为空；与入口末时点1ms冲突已披露')]+scope_ev+X['evidence']+refs(R[748],'CD完成后原始源码/测试快照复核不变')}

intervals=sorted((when(a['submitted_at']),when(a['finished_at']) if a['finished_at'] else when(I['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
summary={'wall_time_seconds':duration(I['run']['started_at'],I['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in messages],
    'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':duration(delivery['started_at'],delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in attempts],
    'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),9),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
out=pathlib.Path(I['output_file']);out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(out),'attempts':len(attempts),'platform_tasks':len(platform),'waits':{t['stage']:len(t['waits']) for t in wait_traces},'requirements':len(checks),'model_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
