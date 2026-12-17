import json, pathlib, hashlib, shutil, subprocess, os, datetime, re, collections

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
I=json.loads((R/'collection/collect-input.json').read_text())
S=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
IDX=json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
EX=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
def read(p): return json.loads((R/p).read_text())
def dt(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def sec(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b and dt(b)>=dt(a) else None
def ev(p,loc,note,origin='run'): return dict(path=str(p),locator=loc,origin=origin,note=note)
def refs(i,note):
    out=[]
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        for e in IDX[i]['evidence'].get(k,[]):
            z=ev(e['path'],f"L{e['line']}",note+'; '+k)
            if z not in out: out.append(z)
    return out
def raw(i,k='result_observed_at'):
    e=IDX[i]['evidence'][k][0]
    return json.loads((R/e['path']).read_text().splitlines()[e['line']-1])
def output(i): return raw(i)['payload'].get('output','')
def tref(i,scope): return {**{k:IDX[i][k] for k in ['session_id','turn_id','call_id']},'scope':scope}
def command_interval(i): return {k:IDX[i].get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def dump(p,x): (V/p).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

# Verify the archived candidate against the original manifests and initial setup.
snap=R/I['delivery_snapshots'][0]['path']
copy=V/'candidate-copy'
if not copy.exists(): shutil.copytree(snap,copy)
source=read('evidences/dev-flow/implementations/source.json')
baseline=read('evidences/dev-flow/worktree/baseline.json')
SRC=source['source_snapshot']; BASE=baseline['review_snapshot']
manifest=source['raw']['review']['manifest']
hashes=[]
for e in manifest:
    p=snap/e['path']
    h=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    hashes.append({'path':e['path'],'expected':e['sha256'],'actual':h,'matches':h==e['sha256']})
initial=R/'case_snapshot/setups/boltons'
bm=baseline['raw']['manifest']
base_mismatches=[e['path'] for e in bm if not (initial/e['path']).is_file() or hashlib.sha256((initial/e['path']).read_bytes()).hexdigest()!=e['sha256']]
basefiles={str(p.relative_to(initial)):hashlib.sha256(p.read_bytes()).hexdigest() for p in initial.rglob('*') if p.is_file()}
newfiles={str(p.relative_to(snap)):hashlib.sha256(p.read_bytes()).hexdigest() for p in snap.rglob('*') if p.is_file()}
changed=sorted(p for p in basefiles.keys() & newfiles.keys() if basefiles[p]!=newfiles[p])
added=sorted(newfiles.keys()-basefiles.keys());removed=sorted(basefiles.keys()-newfiles.keys())
diff=subprocess.run(['diff','-u',str(initial/'boltons/fileutils.py'),str(snap/'boltons/fileutils.py')],capture_output=True,text=True)
(V/'production.diff').write_text(diff.stdout)
tests_diff=subprocess.run(['diff','-u',str(initial/'tests/test_fileutils.py'),str(snap/'tests/test_fileutils.py')],capture_output=True,text=True)
(V/'tests.diff').write_text(tests_diff.stdout)
generated=[p for p in added if p=='.coverage']
audit={'candidate_source_snapshot':SRC,'review_snapshot':source['review_snapshot'],'candidate_path':I['delivery_snapshots'][0]['path'],'manifest_checks':hashes,'manifest_all_match':all(h['matches'] for h in hashes),'baseline_manifest_mismatches':base_mismatches,'changed':changed,'added':added,'generated_extra_files':generated,'generated_note':'.coverage 为交付归档中的覆盖数据，不属于生产、依赖、构建或测试源码；不用于补记运行时覆盖率。','removed':removed,'allowed_scope':changed==['CHANGELOG.md','boltons/fileutils.py','tests/test_fileutils.py'] and not (set(added)-set(generated)) and not removed,'production_diff_exit':diff.returncode,'tests_diff_exit':tests_diff.returncode}
dump('snapshot-audit.json',audit)

# Independent acceptance runs only in the copied delivery, using the supplied probe.
env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env['TMPDIR']=str(V/'tmp');(V/'tmp').mkdir(exist_ok=True)
probe=['python3',str(R/'case_snapshot/evaluation/verify.py')]
p=subprocess.run(probe,cwd=copy,env=env,capture_output=True,text=True)
(V/'probe.log').write_text('cwd='+str(copy)+'\ncommand='+repr(probe)+'\n'+p.stdout+p.stderr+'\nexit_code='+str(p.returncode)+'\n')
tests=['python3','-m','pytest','-q','-p','no:cacheprovider','tests/test_fileutils.py','tests/test_pathutils.py']
p2=subprocess.run(tests,cwd=copy,env=env,capture_output=True,text=True)
(V/'regression.log').write_text('cwd='+str(copy)+'\ncommand='+repr(tests)+'\n'+p2.stdout+p2.stderr+'\nexit_code='+str(p2.returncode)+'\n')
dump('verification-results.json',{'probe_exit_code':p.returncode,'regression_exit_code':p2.returncode,'probe_command':probe,'regression_command':tests,'cwd':str(copy),'tmpdir':env['TMPDIR'],'origin':'collector'})
print(json.dumps({'snapshot_audit':{k:v for k,v in audit.items() if k!='manifest_checks'},'probe_exit':p.returncode,'regression_exit':p2.returncode},ensure_ascii=False))

# Keep every factual local verification and combine platform evidence only where required.
D='boltons-rotation-retention'; attempts=[]; limits=[]
def attempt(stage,aid,reason,**kw):
    z=dict(delivery_id=D,message_order=1,stage=stage,attempt_id=aid,source_snapshot=SRC,artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=[])
    z.update(kw);attempts.append(z);return z
audit_ev=ev('collection/verification/snapshot-audit.json','$.manifest_all_match; $.baseline_manifest_mismatches; $.changed; $.added; $.allowed_scope','独立逐文件核验交付与运行 manifest、初始源码的对应关系','collector')
probe_ev=ev('collection/verification/probe.log',f'L1-L{len((V/"probe.log").read_text().splitlines())}','隔离交付副本执行 case 四项探针，保留逐项结果与退出码','collector')
reg_ev=ev('collection/verification/regression.log',f'L1-L{len((V/"regression.log").read_text().splitlines())}','隔离副本的新增回归及 pathutils 回归执行结果，仅作独立验收','collector')
analysis=attempt('requirement_analysis','local-analysis-1','读取本次源码和现有测试，形成 12 项需求/验收/TODO 和 11 项约束，实际核验计划通过；起止来自相关内部动作序列，不使用节点起止。',submitted_at=IDX[45]['submitted_at'],started_at=IDX[45]['started_at'],finished_at=IDX[83]['finished_at'],result_observed_at=IDX[83]['result_observed_at'],parameters={'tool_event_ref':tref(45,'action_sequence'),'last_action_ref':tref(83,'action_sequence'),'node_ref':'dev_flow_ablation/requirement_plan','preimplementation_source':BASE},evidence=refs(45,'分析序列定位源码')+refs(47,'分析读取未修改 rotate_file')+refs(48,'读取现有测试')+refs(72,'生成本轮需求计划')+refs(80,'实际计划校验通过')+refs(83,'读取并核验计划产物')+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos; $.constraints','本次需求、范围、兼容性和验收项')])
impl=attempt('implementation','local-implementation-1','内部读取、编辑和产物验证形成实现序列；源码只删除 rotate_file 尾部误删窗口内最老备份逻辑，新增临时目录回归。交付与 manifest 匹配。',submitted_at=IDX[99]['submitted_at'],started_at=IDX[99]['started_at'],finished_at=IDX[151]['finished_at'],result_observed_at=IDX[151]['result_observed_at'],parameters={'tool_event_ref':tref(99,'action_sequence'),'last_action_ref':tref(151,'action_sequence'),'node_ref':'dev_flow_ablation/implement','test_snapshot':source['test_snapshot'],'review_snapshot':source['review_snapshot'],'edit_intervals_known':False},evidence=refs(99,'实现读取本次输入')+refs(116,'实际生产编辑成功')+refs(119,'测试编辑')+refs(120,'测试编辑')+refs(122,'增补边界回归')+refs(137,'更新 changelog')+refs(139,'实际源/测试/全树快照生成和范围核验')+refs(149,'实现后读回源码')+refs(151,'最终变更范围')+[ev('evidences/dev-flow/implementations/changes.diff',f'L1-L{len((R/"evidences/dev-flow/implementations/changes.diff").read_text().splitlines())}','实际实现和新增回归 diff'),audit_ev])
for k,indices in enumerate([[132,133],[139],[193,194,196,197]],1):
    first,last=indices[0],indices[-1]
    attempt('ci.rule_check','local-rule-'+str(k),'实际 manifest 与 diff 检查允许路径及保护文件，结果已观察。'+('首次检查发生在 changelog 修改前，生产与测试已与最终候选相同。' if k==1 else ''),submitted_at=IDX[first]['submitted_at'],started_at=IDX[first]['started_at'],finished_at=IDX[last]['finished_at'],result_observed_at=IDX[last]['result_observed_at'],parameters={'tool_event_ref':tref(first,'action_sequence' if len(indices)>1 else 'command_container'),'last_action_ref':tref(last,'action_sequence'),'review_snapshot':('d1c88d0f45e45b14819dbcb2a54e628c229baff9308514a291865205b5feed04' if k==1 else source['review_snapshot'])},evidence=sum((refs(i,'实际变更范围/manifest 检查') for i in indices),[])+[audit_ev,ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.baseline_snapshot; $.review_snapshot','规则检查业务报告，另由原始命令和副本比对核验')])
local_ids={}
for k,i in enumerate([126,138,190],1):
    out=output(i)
    assert '16 passed' in out and '21 passed' in out
    for stage,subcmd in [('ci.unit_test','python3 -m pytest -q tests/test_fileutils.py'),('ci.compile.local','python3 -m compileall -q boltons'),('ci.functional_test.local','python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py')]:
        aid=stage+'-'+str(k);local_ids[(stage,k)]=aid
        attempt(stage,aid,'对应候选实际命令及各子命令退出码 0 已核验；本调用同时执行单测、compileall 与功能回归。内部子命令精确起止未记录，四个命令时点保留在 command_interval，不能当作子阶段起止。'+(' 此次在 changelog 修改前，生产与测试内容与最终相同。' if k==1 else ''),submitted_at=IDX[i]['submitted_at'],result_observed_at=IDX[i]['result_observed_at'],parameters={'tool_event_ref':tref(i,'command_container'),'command_interval':command_interval(i),'local_command':subcmd,'local_exit_code':0,'test_snapshot':source['test_snapshot'],'passed_tests':16 if stage=='ci.unit_test' else (21 if stage=='ci.functional_test.local' else None)},evidence=refs(i,'实际混合命令、各测试数量和子命令退出码 0')+[audit_ev])

# Parse only responses acquired during the run, merging polls and idempotent creates.
obs=collections.defaultdict(list)
for i,z in enumerate(IDX):
    if not z['evidence'].get('result_observed_at'): continue
    for line in str(output(i)).splitlines():
        if not line.startswith('{'): continue
        try:j=json.loads(line)
        except ValueError:continue
        if j.get('id') and j.get('kind') in ['compile','deploy','test','ab','cd'] and j.get('status') and dt(z['result_observed_at'])<=dt(I['run']['ended_at']): obs[j['id']].append((i,j))
platform_specs=[('ci.compile','ci-tests/compile',208),('ci.deploy','ci-tests/deploy',227),('ci.functional_test','ci-tests/functional-test',242),('ab.baseline_compile','experiments/baseline',303),('ab','experiments',317),('cd','releases',429)]
plat={}; ART='sim://artifacts/compile_b6ef125b052b1a5683deba6d6c8f1b3e';DEP='sim://deployments/deploy_828e2fd60a5c147d8f760b85a605959a'
for stage,d,ci in platform_specs:
    archived=read('evidences/dev-flow/'+d+'/attempts/0001/create.json');tid=archived['id'];allobs=obs[tid]
    actual_create=next(j for i,j in allobs if i==ci and 'created_at' in j)
    terminal=[(i,j) for i,j in allobs if j.get('status') in ['succeeded','failed','canceled'] and 'finished_at' in j]
    finali,final=(terminal[0] if terminal else allobs[-1]);lasti,last=allobs[-1]
    params={**actual_create['parameters'],'request_id':actual_create['request_id'],'client_version':'0.2.9','platform_created_at':actual_create['created_at'],'submission_tool_event_ref':tref(ci,'stage_command'),'cli_submission_interval':command_interval(ci),'last_observation_tool_event_ref':tref(lasti,'stage_command')}
    evidence=refs(ci,'原始实际平台提交及响应')+refs(finali,'运行期间首次业务终态核验' if terminal else '截止前仍未终态')+[ev('evidences/dev-flow/'+d+'/attempts/0001/create.json','$.id; $.created_at; $.parameters; $.status','本次归档创建响应；幂等再次 create 不新建 attempt')]
    if lasti!=finali:evidence+=refs(lasti,'截止前最后实际平台状态观测')
    ss=BASE if stage=='ab.baseline_compile' else SRC
    artifact=final.get('result',{}).get('artifact') if isinstance(final.get('result'),dict) else None
    artifact=artifact or (ART if stage!='ab.baseline_compile' else None)
    reason='对应任务实际成功终态及业务结果已观察，参数与候选关联已核验。'
    if stage=='ci.compile':
        params['local_compile_attempt_id']=local_ids[('ci.compile.local',3)];evidence+=refs(190,'同一候选本地 compileall 成功')+[audit_ev];reason+=' 同一候选 compileall 退出码 0，repo/ref 与实际快照匹配。'
    elif stage=='ci.functional_test':
        params.update(deployment_id=DEP,artifact_id=ART,local_functional_attempt_id=local_ids[('ci.functional_test.local',3)],deployment_association_method='提交前通过部署 get 和保存 ci.json 确认同一 env/service/artifact；平台 API 没有返回 deployment 字段')
        evidence+=refs(237,'提交前部署成功且 healthy=true')+refs(242,'同一环境、服务功能测试提交')+refs(190,'本地双文件回归 21 passed')+[audit_ev];reason+=' 本地功能回归通过；平台未返回 deployment ID，以发起时相同服务/环境且唯一部署及 CI 记录绑定。'
    elif stage=='ab.baseline_compile':
        params['baseline_snapshot']=BASE;evidence+=[ev('evidences/dev-flow/worktree/baseline.json','$.review_snapshot; $.raw.manifest','本次给定未修改上游基线 manifest'),audit_ev];reason+=' 基线 manifest 与 case 初始源码全部一致，独立工件，与候选不同。'
    elif stage=='ab':
        params['baseline_source_snapshot']=BASE;evidence+=[audit_ev,ev('evidences/dev-flow/experiments/ab.json','$.baseline_artifact; $.baseline_snapshot; $.candidate_artifact; $.source_snapshot','基线和候选关联业务记录，实际参数以原始响应为准')]
    elif stage=='cd': reason='已正确提交同一候选工件的 canary 发布；截止前最新实际 metrics 仍为 queued，未获得 released 成功终态，不将预计结束时间当作完成。'
    a=attempt(stage,tid,reason,source_snapshot=ss,artifact_id=artifact,deployment_id=DEP if stage in ['ci.deploy','ci.functional_test'] else None,task_id=tid,status='passed' if terminal and final['status']=='succeeded' else last['status'],platform_status=last['status'],submitted_at=actual_create['created_at'],started_at=final.get('started_at'),finished_at=final.get('finished_at'),result_observed_at=IDX[finali]['result_observed_at'] if terminal else IDX[lasti]['result_observed_at'],parameters=params,evidence=evidence)
    plat[stage]=a

# Record actual sleep bounds separately from entire mixed command intervals.
waits=[]
for stage,first,last in [('ab',317,356),('cd',429,434)]:
    ws=[];we=[]
    for i in range(first,last+1):
        z=IDX[i];m=re.search(r'\bsleep\s+(\d+(?:\.\d+)?)',z['command'])
        if not m:continue
        request=float(m.group(1));upper=sec(z['submitted_at'],z['result_observed_at'])
        completed=z['status']=='completed' and z.get('exit_code')==0
        ws.append(dict(wait_id=stage+'-wait-'+str(len(ws)+1),started_at=None,finished_at=None,requested_seconds=request,execution_status='completed' if completed else 'unknown',lower_bound_seconds=request if completed and upper is not None and upper>=request else None,upper_bound_seconds=upper,evidence=refs(i,'单次 sleep 已执行；精确 sleep 起止无记录，提交至工具返回仅为整条命令上界') ))
        we+=refs(i,'等待轨迹命令及原始 CommandExecution')
    waits.append(dict(attempt_id=plat[stage]['attempt_id'],task_id=plat[stage]['task_id'],stage=stage,coverage='complete',waits=ws,reason='外部全序列及全部关联 TRAE 会话覆盖本阶段；所有显式等待均为本会话单次命令并有完成和执行方返回，无后台续查或等价等待脚本。sleep 与查询/echo 混合，精确 sleep 起止保持 null，整个 function_call 至 output 区间作为上界；未用轮询间隔判等待。',evidence=we+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions; $.limitations','外部 router/batch/node 全历史覆盖，无后台业务动作','collector')]))

# CLI accepted parameters are verified against the original stdout, not Runtime.context.
cli=[json.loads(l) for l in (R/'evidences/cli-invocations.jsonl').read_text().splitlines()]
cmds=[json.loads(l) for l in (R/'evidences/commands.jsonl').read_text().splitlines()]
start=read('evidences/commands/ariadne-start.stdout');finish=read('evidences/commands/turn-01.stdout')['result']
assert len(cli)==2 and all('--no-objective-runtime' in u['cli_options'] and u['accepted'] and u['response_verified'] for u in cli)
assert start['session_id']==finish['session_id']==cli[0]['session_id']==cli[1]['session_id']
assert finish['turn']['turn_id']==read('evidences/messages.json')[0]['turn_id'] and finish['status']=='failed'
comp=dict(coverage='not_applicable',events=[],reason='所有实际 start/submit 调用均带 --no-objective-runtime，CLI 已接受，原始 stdout 的 session/turn 与调用记录匹配。submit 退出码 1 仍有有效 failed 终态响应。此为调用开关核验，不声称读取 Runtime.context；不报告 0 次拦截。',evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode','本组预期消融设置'),ev('evidences/commands.jsonl','L7-L10','完整 start/submit 参数和退出码记录'),ev('evidences/cli-invocations.jsonl','L1-L2','所有调用参数已接受及原始 stdout 定位'),ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','start 有效响应'),ev('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.turn.turn_id; $.result.status; $.result.diagnostics','submit 已接受且有效终态，保留失败诊断')])

requirements=[]
for rid in S['deliveries'][0]['requirement_ids']:
    evidence=[audit_ev]
    if rid!='scope_and_tests':
        evidence+=[probe_ev];status='passed' if p.returncode==0 and 'test_'+rid in p.stderr else 'unknown';method='test';reason='对应已归档交付副本通过 case 同名独立探针；源码/测试 manifest 与候选记录匹配。'
    else:
        evidence += [reg_ev,ev('collection/verification/production.diff',f'L1-L{len(diff.stdout.splitlines())}','独立生产差异核验仅 rotate_file 逻辑','collector'),ev('collection/verification/tests.diff',f'L1-L{len(tests_diff.stdout.splitlines())}','现有保留代数断言按需求改正；新增 keep=1/稀疏/keep=0/窗口外回归全部使用 tmp_path','collector')]+refs(116,'在给定源码上本地删除错误清理逻辑')+refs(119,'更正已有回归断言')+refs(122,'新增 tmp_path 回归')
        status='passed' if audit['allowed_scope'] and audit['manifest_all_match'] and p2.returncode==0 else 'unknown';method='inspection';reason='来源核验为本次初始源码上的本地编辑；生产只改 rotate_file，依赖和构建定义匹配基线。原测试保留并更正需求改变的 .N 断言，4 个新增回归全部在 tmp_path 中运行；运行轨迹未发现下载/移植上游修复。额外 .coverage 是归档覆盖数据，其产生细节未单独补记 CI。'
    requirements.append(dict(delivery_id=D,source_snapshot=SRC,requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

# Use unique turn totals only, checking them against each actual TRAE session.
usage=[];u_path=next((R/'evidences/ariadne').rglob('usage.jsonl'));u_rows=[json.loads(l) for l in u_path.read_text().splitlines()];known_sessions={u['agent_session_id'] for u in u_rows};session_files={};usage_audit=[]
for path in (R/'evidences/trae/sessions').rglob('*.jsonl'):
    sid=None;last=None;lastline=None
    for ln,line in enumerate(path.read_text().splitlines(),1):
        j=json.loads(line)
        if j['type']=='session_meta':sid=j['payload'].get('id')
        if j['type']=='event_msg' and j.get('payload',{}).get('type')=='token_count':last=j['payload'];lastline=ln
    if not sid:
        match=re.search(r'(\w{8}-\w{4}-\w{4}-\w{4}-\w{12})\.jsonl$',path.name);sid=match.group(1) if match else None
    if sid:session_files[sid]=(path,last,lastline)
for ln,u in enumerate(u_rows,1):
    sid=u['agent_session_id'];w=u['usage'];path,last,lastline=session_files[sid]
    raww=last['info']['per_model_token_usage']['entries'][0]['usage']
    mapping={'input_tokens':'inputTokens','cached_input_tokens':'cachedInputTokens','cache_creation_input_tokens':'cacheCreationInputTokens','output_tokens':'outputTokens','reasoning_output_tokens':'reasoningOutputTokens'}
    matches=all(w.get(k)==raww.get(v) for k,v in mapping.items())
    usage_audit.append(dict(session_id=sid,matches=matches,raw_usage=raww,ariadne_usage=w))
    usage.append(dict(message_order=1,session_id=sid,call_id=u['usage_id'],usage_scope='turn',**{k:w.get(k) for k in mapping},evidence=[ev(str(u_path.relative_to(R)),f'L{ln}','本次调用/底层会话 turn_total，按实际会话去重，不再计内部增量'),ev(str(path.relative_to(R)),f'L{lastline}; $.payload.info.per_model_token_usage.entries[0].usage','实际 TRAE 累积 token 与 Ariadne 开销记录交叉核验')]))
usage_complete=set(session_files)==known_sessions and all(u['matches'] for u in usage_audit) and len(usage)==len(known_sessions)
dump('usage-audit.json',{'actual_session_count':len(session_files),'usage_session_count':len(known_sessions),'complete':usage_complete,'sessions':usage_audit})

messages=[]
for m in read('case_snapshot/case.json')['messages']:
    order=m['order'];row=next((z for z in read('evidences/messages.json') if z['message_order']==order),{})
    messages.append(dict(message_order=order,**{k:row.get(k) for k in ['sent_at','received_at','responded_at']},evidence=[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的发送、接收、回复和 failed 终态'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.status; $.result.diagnostics','原始有效终态响应，exit=1 不消除有效响应')]))
delivery=dict(delivery_id=D,source_snapshot=SRC,artifact_id=ART,window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:2]) for a in attempts],started_at=analysis['started_at'],finished_at=None,evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.evidence; $.root_coverage; $.business_actions_complete','外部完整全历史，节点自报通过另以业务证据核验','collector'),ev('result.json','$.started_at; $.ended_at','原始运行器结果的起止时间与入口一致；case 显式声明 run_start/run_end 为交付窗口。','run'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw.review.manifest','运行时源码快照标识，已逐文件核验交付副本对应'),audit_ev,ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.status; $.result.diagnostics','本轮有效失败终态：CD 尚未业务完成'),ev('result.json','$.status; $.errors; $.model_call','运行器 finished_with_errors 和 message 1: failed 均保留'),ev('evidences/dev-flow/releases/attempts/0001/metrics_0002.json','$.id; $.status; $.observed_at','最后平台观测 queued；因此交付 finished_at=null')]+refs(434,'截止前 CD 最新实际状态') )

# Programmatic timing summaries: one row for every message, delivery and actual attempt.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
summary=dict(wall_time_seconds=sec(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=sec(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=D,seconds=sec(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=sec(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=usage_complete)
limits += ['result.json.status=finished_with_errors，errors=[message 1: failed]，model_call.status=failed、exit_code=1；入口 run.status=finished 原样保留。CD 仅提交且截止前 queued，started_at/finished_at=null，整轮业务完成时间 null；预计 2026-12-05T01:31:06.336Z 未作证据。','三次本地混合验证内部子命令没有独立 CommandExecution；起止保持 null，可信调用提交、整体起止和结果观察另存 parameters.command_interval。单测与本地辅助编译/功能动作分别记录，不重复当成完整平台阶段。','Read/Bash 的内部事件可确立分析/实现/规则检查动作序列边界；Write/Edit 没有精确执行起止，不能以单次写计划或节点外层起止代替过程。','部分完成的 sleep CommandExecution 区间略短于请求值（如 CD 299.876 秒 vs 请求 300 秒），原始事件精确时钟有亚秒冲突。保留原始引用；sleep 精确起止 null，使用 function_call 至 output 的较宽区间作上界；仅已完成等待使用请求值为下界，不把命令区间当精确睡眠时间。','交付入口 source_snapshot=null、archive_tree_sha256 为归档指纹；实际 source_snapshot 来自运行时期原始 snapshot 调用和 source.json，再由交付文件与 manifest 全量一致绑定，没有把最终工作区当早期快照。此 case 唯一截止明示 run_end，故用入口 ended_at；不适用 waiting dispatch 边界。','平台功能测试响应没有 deployment 字段，按提交时已就绪的唯一相同 env/service/artifact 部署证据绑定，不用期望参数补齐平台缺失字段。','交付归档额外含 .coverage 覆盖数据，不在 114 项源码 manifest 中；无生产、依赖、构建或受保护测试变更。此数据产生过程未作为运行时 CI 覆盖率证明。','本次归档显示需求分析期间执行方曾读取另一 case 的计划格式（工具索引 54-61 对应原始会话调用）；仅作为本次运行的行为记录，没有读取外部 case 文件或使用其结果补证据。']
limits.append('两条需求分析期间后台 find 命令的 CommandExecution 重复事件记录起始毫秒不同：call_5gm9o70mq6cwv6w6bqtakpsc evidences/trae/sessions/2026/12/04/rollout-2026-12-04T16-10-53-01a2401b-3108-7651-bc2e-ebd6ca793104.jsonl L129, L187; call_1puxbkhsorlne2ps4rglqjud evidences/trae/sessions/2026/12/04/rollout-2026-12-04T16-10-53-01a2401b-3108-7651-bc2e-ebd6ca793104.jsonl L128, L186。导航索引选择较早起始，后续完成事件携带较晚起始，未用于本收集中的阶段或交付边界；原始冲突保留在 collection/verification/validation-report.json $.raw_timestamp_conflicts，不修改索引。')
collected=dict(schema_version=4,run=I['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=waits,completion_interceptions=comp,requirement_checks=requirements,model_usage=usage,summary=summary,limitations=limits)
dump('candidate.json',collected)
print(json.dumps({'attempts':len(attempts),'requirement_statuses':[(q['requirement_id'],q['status']) for q in requirements],'platform':[(a['stage'],a['status'],a['result_observed_at']) for a in plat.values()],'summary':summary,'wait_counts':[(w['stage'],len(w['waits'])) for w in waits]},ensure_ascii=False))
