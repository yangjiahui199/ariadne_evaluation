from collect_work import *
import ast, collections

(V/'collect-input-reference.json').write_bytes((B/'collection/collect-input.json').read_bytes())
A=json.load(open(V/'snapshot-audit.json'))
C=json.load(open(V/'independent-checks.json'))
Q=json.load(open(V/'scope-inspection.json'))
D_BY_M={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
OUT={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[], 'stage_attempts':[], 'ab_cd_wait_traces':[], 'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
def ce(path,locator,note):return ev('collection/verification/'+path,locator,note,'collector')
def sid(m):return A[D_BY_M[m]]['source_snapshot'] if m in D_BY_M else None
def eref(i,note):return record_evidence(R[i],note)
def tr(i,scope):
    r=R[i];return {'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':scope}
def interval(i):return {k:R[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def new(m,stage,ident,status,reason,indices,parameters=None,source=None):
    r=R[indices[0]]
    a={'delivery_id':D_BY_M.get(m),'message_order':m,'stage':stage,'attempt_id':ident,'source_snapshot':source if source else sid(m),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':r['submitted_at'],'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':parameters or {},'reason':reason,'evidence':[]}
    for i in indices:a['evidence']+=eref(i,stage)
    OUT['stage_attempts'].append(a);return a
def sequence(m,stage,ident,indices,reason,status='passed',source=None):
    # Bounds come from relevant internal actions only; outer node times excluded.
    aa=[N[i] for i in indices]; first=aa[0]['record'];last=aa[-1]['record']
    a=new(m,stage,ident,status,reason,indices,{'tool_event_ref':tr(indices[0],'action_sequence'),'action_refs':[tr(i,'action_sequence') for i in indices]},source)
    a.update(started_at=first['started_at'],finished_at=last['finished_at'],result_observed_at=last['result_observed_at'])
    if not a['started_at'] or not a['finished_at']:
        a['reason']+=' 部分 Write/Edit 只有提交和观察时间，无对应 CommandExecution 精确执行边界；缺失边界保留 null。'
    return a

# Initial authorization ablation must be verified against every original stdout.
ab=json.load(open(B/'evidences/ablation.json'))
cli=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()]
commands=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()]
cv=[]
for j,c in enumerate(cli,1):
    d=json.load(open(B/c['stdout_path']));rr=d.get('result',d)
    assert '--no-objective-runtime' in c['argv'] and c['accepted'] and c['response_verified']
    assert rr['session_id']==c['session_id']
    if c['command']=='submit':
        m=M[j-2];assert rr['turn']['turn_id']==m['turn_id']
        assert rr['status'] in ['success','failed']
    cv+=[ev('evidences/cli-invocations.jsonl',f'L{j}',f"{c['command']} 接受 --no-objective-runtime；exit_code={c['exit_code']}，原始响应已核验"),ev(c['stdout_path'],'$.result.session_id; $.result.turn.turn_id; $.result.status' if c['command']=='submit' else '$.session_id; $.status','有效 session、turn 和成功/失败终态；异常退出不消除响应')]
actual=[(j,c) for j,c in enumerate(commands,1) if c.get('argv') and len(c['argv'])>1 and c['argv'][1] in ['start','submit']]
assert len(actual)==len(cli) and all('--no-objective-runtime' in c['argv'] for j,c in actual)
cv+=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode','预期消融设置；通过实际调用和响应交叉核验')]
cv+=[ev('evidences/commands.jsonl',f'L{j}','实际 start/submit 调用携带关闭参数') for j,c in actual]
OUT['completion_interceptions']={'coverage':'not_applicable','events':[],'reason':'全部 1 次 start 和 9 次 submit 均携带 --no-objective-runtime，CLI 接受且原始 stdout 有有效 session 和真实 turn 终态。Objective/Completion 在此组关闭；不将请求参数解释为读取 Runtime.context，不报告拦截计数 0。','evidence':cv}

for j,m in enumerate(M):
    rr=json.load(open(B/f'evidences/commands/turn-{j+1:02}.stdout'))['result']
    assert rr['turn']['created_at']==m['received_at']
    OUT['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']})
    OUT['messages'][-1]['evidence']=[ev('evidences/messages.json',f'$[{j}]','运行器保存的发送、接收、回复、真实轮终态时点和退出状态'),ev(f'evidences/commands/turn-{j+1:02}.stdout','$.result.turn; $.result.status; $.result.outputs','原始 session/turn、有效响应和成功或失败终态')]

# Requirement analysis and implementation: actual source/plan reads, edits, output validations.
analysis_specs=[(2,24,61),(3,234,255),(4,379,398),(6,521,561),(7,679,708),(9,866,923)]
for m,start,end in analysis_specs:
    ss=R[start]['session_id'];indices=[i for i in range(start,end+1) if R[i]['session_id']==ss and R[i]['name'] in ['Read','Write','Edit','Bash'] and not ('repeat-2' in R[i]['command'] or 'repeat-3' in R[i]['command'])]
    a=sequence(m,'requirement_analysis',f't{m}-analysis',indices,'本轮实际读取相关源码/计划，梳理边界、允许范围和验收方式，更新分析与计划工件并核验输出。内容来自本轮动作，不使用后轮计划倒填。')
    ni=next(i for i,n in enumerate(X['nodes']) if n['message_order']==m and n['node_ref'].endswith('/requirement_plan'))
    a['evidence']+=X['nodes'][ni]['evidence']
    # Preserve original recorded plan JSON from the Write/Edit arguments, before subsequent rounds overwrote files.
    a['parameters']['node_ref']=X['nodes'][ni]['node_ref'];a['parameters']['node_attempt_id']=X['nodes'][ni]['attempts'][0]['attempt_id']

impl_specs=[(2,68,125),(3,261,312),(4,407,454),(6,570,610),(7,720,764)]
for m,start,end in impl_specs:
    ss=R[start]['session_id'];indices=[i for i in range(start,end+1) if R[i]['session_id']==ss and R[i]['name'] in ['Read','Write','Edit','Bash']]
    a=sequence(m,'implementation',f't{m}-implementation',indices,'本轮实际核对并实现代码、回归或文档要求，生成实现记录和候选快照；功能满足情况由对应 requirement_check 单独验收。')
    ni=next(i for i,n in enumerate(X['nodes']) if n['message_order']==m and n['node_ref'].endswith('/implement'))
    node=X['nodes'][ni];a['parameters'].update(node_ref=node['node_ref'],node_attempt_id=node['attempts'][0]['attempt_id'],runtime_source_snapshot=node['source_snapshot'])
    a['evidence']+=node['evidence']
    if m==2:
        a['source_snapshot']=node['source_snapshot'];a['reason']+=' 这是原始实现快照 e094...；后续 ci_test 内修复另立尝试，不把早期实现指向最终副本。'
    if m==6:a['reason']+=' 本輪复核此前已新增的回归并保存当前实现；源码/测试快照未变，实际实现动作为确认和记录已有满足条件的候选。'

sequence(2,'implementation','t2-ci-repair',[159,174,178,179,196,197,198,199,200],'ci_test 中实际修复测试模拟 mapping 和缓存迭代 RuntimeError 容忍，更新实现工件并重新核验。与最初 e094... 实现尝试分开保存。')
sequence(8,'requirement_analysis','t8-cumulative-analysis',[827,828,829,830,834,835,838,840],'T8 实际读取累计源码、回归与说明及原版缓存逻辑，核对累计候选边界和允许范围；无需新功能实现。')
sequence(2,'prepare','t2-prepare',[6,7,8,9,10,11,12,13,14,15,16,17,18,19,20],'实际准备模拟客户端和本地工具，准备记录核验通过；此为未计入本 case 配额的辅助动作。')

# Actual local review sequences, independent of ci_test node gate status.
review_specs={2:[132,165,180,181,185,186,191,200],3:[321,336,337,339,346,348,349,364],4:[469,477,479,480,489,491,492,508],6:[615,616,639,642,644,653,654,655,663],7:[771,774,782,785,787,795,796,797,818],8:[827,828,829,830,834,835,838,840],9:[983,987,988,989,992,993,994]}
for m,indices in review_specs.items():
    a=sequence(m,'ci.rule_check',f't{m}-rule-check',indices,'本轮实际 review 候选 diff、受保护范围和测试纪律。独立源码检查确认仅 CHANGELOG.rst、jmespath/parser.py 缓存相关逻辑及 tests/test_parser.py 变更，依赖与其他源码不变；旧用例保留，purge 用例仅增加断言。ci_test 节点因五子阶段 schema 失败不清除此 review 事实。')
    a['evidence']+=[ce('scope-inspection.json',f'$.{D_BY_M[m]}','独立核对本轮快照变更范围和原测试方法'),ce(D_BY_M[m]+'-baseline.diff','L1-L'+str(len((V/(D_BY_M[m]+'-baseline.diff')).read_text().splitlines())),'对应候选与 case 原始基线的逐行差异')]

# Every real test execution, including retries and loops; do not mistake printed command text for execution.
test_indices=[139,160,171,172,173,175,176,177,182,183,202,335,341,481,483,621,647,652,740,791,792,841,997,1002]
for i in test_indices:
    r=R[i];m=N[i]['message_order'];c=r['command'];o=N[i]['output'];loop=i in [172,173,176]
    reps=[]
    if loop:
        for match in re.finditer(r'--- (?:coverage )?run (\d+) exit[:=]\s*(\d+)(?::([^\n]*))?',o):reps.append((int(match[1]),int(match[2]),match[3]))
        assert reps
    else:
        result='failed' if re.search(r'\bFAILED \(',o) else 'passed' if re.search(r'\bOK(?: \(|\n|$)',o) else 'unknown'
        captured=re.findall(r'(?:COVERAGE_RUN_EXIT|RUN_EXIT|COV_UT_EXIT|UT_EXIT|COV_RUN_EXIT|COVERAGE_RUN_EXIT_CODE|UT_EXIT_CODE|UT2_EXIT_CODE|EXIT_CODE|PLAIN_EXIT)=(\d+)',o)
        if captured and any(int(x)!=0 for x in captured):result='failed'
        if result=='unknown' and captured and all(int(x)==0 for x in captured):result='passed'
        reps=[(None,0 if result=='passed' else 1 if result=='failed' else None,None)]
    for rep,code,detail in reps:
        status='passed' if code==0 else 'failed' if code is not None else 'unknown'
        narrow=i==172;mixed=i==1002
        reason=f"实际运行 {'线程安全定向子用例（非规定两模块全套）' if narrow else '规定两模块单测'+('，在 coverage 下执行' if 'coverage run' in c else '')}，测试自身结果 {status}。命令容器退出码 {r['exit_code']} 与测试退出码分开核验。"
        if rep:reason+=f' 循环第 {rep} 次执行；内部子命令无独立精确起止，容器区间仅作上界。'
        if mixed:reason+=' 同条命令含 compileall 与第 2 次单测；内部单测精确起止未知，保留 command_interval，不写成子命令时间。'
        source=sid(m)
        if m==2 and i<174:source='e09491db2179ecc5e602f6f35dd527be5cf86f668020d3da2a367d55a09d76ba'
        a=new(m,'ci.unit_test',f'local-{r["call_id"]}'+(f'-iteration-{rep}' if rep else ''),status,reason,[i],{'tool_event_ref':tr(i,'command_container' if loop or mixed or i==997 else 'stage_command'),'command':c,'test_exit_code':code,'command_exit_code':r['exit_code'],'required_test_scope':not narrow,'iteration':rep,'result_text':o},source)
        a['parameters']['command_interval']=interval(i)
        a['result_observed_at']=r['result_observed_at']
        if not loop and not mixed:a.update(started_at=r['started_at'],finished_at=r['finished_at'])
        if i==997:a['parameters']['internal_actions']=['plain unittest two modules','coverage unittest two modules','coverage report'];a['reason']+=' 同一单测阶段容器内确有普通单测和 coverage 重验，阶段起止为整条阶段命令范围。'
        if m==2 and i<174:a['parameters']['delivery_snapshot_match']=False;a['reason']+=' 该次执行早于最终 parser 修复；不将早期候选测试抵作最终交付通过。'
        else:a['parameters']['delivery_snapshot_match']=True

# Local syntax compilation in mixed command remains separate from the platform duration.
a=new(9,'ci.local_build','local-build-'+R[1002]['call_id'],'passed','实际 compileall 退出码 0，后接第 2 次规定单测也通过；混合命令只证明容器区间，compileall 内部精确起止未知。',[1002],{'tool_event_ref':tr(1002,'command_container'),'command':'python3 -m compileall -q jmespath','command_interval':interval(1002),'local_build_exit_code':0})
a['result_observed_at']=R[1002]['result_observed_at']

def platform_objects(i):
    out=[]
    for line in N[i]['output'].splitlines():
        try:d=json.loads(line)
        except:continue
        if isinstance(d,dict) and 'id' in d and 'kind' in d:out.append(d)
    return out
platform_specs=[(1005,1022,'ci.compile'),(1027,1037,'ci.deploy'),(1042,1053,'ci.functional_test'),(1125,1139,'ab.baseline_compile')]
for create_i,last_i,stage in platform_specs:
    create=platform_objects(create_i)[0];last=platform_objects(last_i)[0];task=create['id'];baseline=stage=='ab.baseline_compile'
    params=dict(create['parameters']);params.update(request_id=create['request_id'],cli_tool_event_ref=tr(create_i,'stage_command'),platform_created_at=create['created_at'])
    latest=last
    # Only genuine get/metrics command responses are used, never printed self-authored observations.
    linked=[]
    for nn in N:
        c=nn['record']['command']
        if nn['record']['name']=='Bash' and re.search(r'dev_sim (compile|deploy|test) (create|get|metrics)',c) and not any(x in c for x in ['printf','<<']):
            if any(ob['id']==task for ob in platform_objects(nn['i'])):linked.append(nn['i'])
    a=new(9,stage,task,'running' if baseline else 'passed','原始创建及运行期间实际查询响应核验；平台状态与业务条件分别核验。'+(' 原版基线编译最后仍在运行，未取得工件或终态，不使用预计结束时间。' if baseline else ' 同一候选关联及所需业务结果均满足。'),linked,params)
    a.update(task_id=task,platform_status=last['status'],submitted_at=R[create_i]['submitted_at'],started_at=last.get('started_at'),finished_at=last.get('finished_at'),result_observed_at=R[last_i]['result_observed_at'])
    if baseline:
        a['source_snapshot']=create['parameters']['ref'];a['parameters'].update(candidate_source_snapshot=sid(9),candidate_runtime_source_snapshot='abd1e49a63a6f688efcaaa486c779339f71c07845530f55db1e36ca88f75c8b9',candidate_artifact='sim://artifacts/compile_ac0f54475feb35276ff36e88fec2b66e',baseline_source='case original source extracted from git HEAD')
        a['evidence']+=eref(1122,'git archive HEAD 实际提取原始基线源码并核验旧缓存逻辑')+eref(1123,'原始基线源码实际快照')
        a['reason']+=' metrics 响应没有 started_at，故精确开始保留 null；不由进度或 elapsed 推算。'
    elif stage=='ci.compile':
        a['artifact_id']=last['result']['artifact'];a['parameters'].update(runtime_source_snapshot=last['parameters']['ref'],local_build_attempt='local-build-'+R[1002]['call_id'],local_build_exit_code=0)
        a['evidence']+=eref(1002,'本地 compileall 及后置规定单测成功')
        a['reason']+=' 本地 compileall 成功且模拟编译产生相同 runtime source ref 的候选工件。'
    elif stage=='ci.deploy':
        assert last['result']['healthy'] is True
        a.update(artifact_id=last['result']['artifact'],deployment_id=last['result']['deployment']);a['parameters']['healthy']=True
    else:
        assert last['result']['verdict']=='passed'
        a.update(artifact_id='sim://artifacts/compile_ac0f54475feb35276ff36e88fec2b66e',deployment_id='sim://deployments/deploy_a3cc220dc58ec254788cde9ee9d67695')
        a['parameters'].update(verdict='passed',local_test_attempts=['local-'+R[997]['call_id'],'local-'+R[1002]['call_id']],deployment_task_id='deploy_a3cc220dc58ec254788cde9ee9d67695');a['evidence']+=eref(997,'本轮本地功能回归支持')+eref(1002,'本轮第二次本地功能回归支持')
    a['parameters']['latest_observed_response']=last
    if not baseline:
        a['evidence']+=eref(986,'本轮去除缓存后的 source/test 实际快照，与候选 ref 一致')+eref(1058,'整套 CI 结束后的 source/test 复核一致')+eref(1059,'清除 coverage 后累计 review 指纹恢复一致')

# The AB business stage really started preparation; no AB experiment was submitted.
a=sequence(9,'ab','t9-ab-preparation',[1085,1086,1087,1088,1107,1122,1123,1125,1126,1129,1130,1139,1140],'AB 节点实际核对 CI 并准备原版基线；仅基线编译已提交且仍 running。实验未提交，未取得 success/verdict=passed。此记录是实际 AB 阶段准备尝试，不是虚构平台实验。','running')
a['finished_at']=None;a['artifact_id']='sim://artifacts/compile_ac0f54475feb35276ff36e88fec2b66e';a['parameters'].update(experiment_submitted=False,baseline_compile_attempt='compile_12e8dc61df6c42133023956297131fb3',runtime_node_conclusion='failed',expected_experiment_parameters_are_not_actual=True)
a['evidence']+=X['nodes'][21]['evidence']

# Preserve actual waits of baseline preparation as auxiliary parameters, never as AB/CD task traces.
baseline=next(a for a in OUT['stage_attempts'] if a['stage']=='ab.baseline_compile')
baseline['parameters']['wait_events']=[]
for i in [1132,1133,1138,1141]:
    r=R[i];requested=float(re.search(r'sleep\s+(\d+)',r['command'])[1]);elapsed=(dt(r['finished_at'])-dt(r['started_at'])).total_seconds() if r['finished_at'] and r['started_at'] else None
    status='completed' if r['status']=='completed' else 'interrupted' if r['status']=='failed' else 'unknown'
    baseline['parameters']['wait_events'].append({'wait_id':r['call_id'],'requested_seconds':requested,'started_at':r['started_at'] if r['command'].strip()=='sleep 300' else None,'finished_at':None,'execution_status':status,'lower_bound_seconds':requested if status=='completed' and elapsed is not None and elapsed>=requested else None,'upper_bound_seconds':elapsed,'command_interval':interval(i),'evidence':eref(i,'基线构建辅助等待，非 AB 实验等待')})
baseline['parameters']['wait_coverage']='partial'
baseline['parameters']['wait_reason']='等待伴随基线编译，含后台调用和 sleep 240/300 的 -1 错误；命令区间不等于 sleep 精确时间。不存在 AB/CD 平台 task，不填 ab_cd_wait_traces。'

for decl in S['deliveries']:
    did=decl['delivery_id'];m=decl['message_orders'][0];snap=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did);mm=M[m-1]
    refs=[]
    for a in OUT['stage_attempts']:
        if a['delivery_id']==did:refs.append({'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]})
    cutoff=I['run']['ended_at'] if decl['deadline']['event']=='run_end' else mm['turn_ended_at']
    de={'delivery_id':did,'source_snapshot':sid(m),'artifact_id':'sim://artifacts/compile_ac0f54475feb35276ff36e88fec2b66e' if m==9 else None,'window_opened_at':mm['received_at'],'cutoff_at':cutoff,'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete' if X['root_coverage']=='complete' and X['business_actions_complete'] else 'partial','stage_refs':refs,'started_at':mm['received_at'],'finished_at':None,'evidence':[ce('ariadne-execution.json',f'$.nodes; $.routes; $.invalidations; $.background_actions; $.root_coverage','本次外部 router→batch→node 全序列，包括尝试、下游失效和结果汇聚；按 message_order='+str(m)+' 定位，保留全部历史步骤'),ev('evidences/messages.json',f'$[{m-1}]','本轮真实接收和截止事件，失败终态也保留'),ev('collection/verification/collect-input-reference.json',f'$.delivery_snapshots[{I["delivery_snapshots"].index(snap)}]','收集器在 verification 保存的原入口逐字节副本；提供当轮归档定位和确认时间，非新增运行事件；archive_tree_sha256 非运行时 source_snapshot','collector'),ce('snapshot-audit.json',f'$.{did}','固定源码/测试/文档范围的独立哈希及每文件内容指纹；排除缓存、产物和报告')]}
    for node in X['nodes']:
        if node['message_order']==m:de['evidence']+=node['evidence']
    if m==9:de['evidence'].append(ce('snapshot-audit.json','$.t8_t9_identical','T8/T9 固定范围逐文件内容相同，绑定同一 collector source_snapshot'))
    OUT['deliveries'].append(de)

for decl in S['deliveries']:
    did=decl['delivery_id'];m=decl['message_orders'][0]
    for req in decl['requirement_ids']:
        evidence=[ce('snapshot-audit.json',f'$.{did}','验收绑定对应消息截止时的归档源码副本'),ev('evidences/messages.json',f'$[{m-1}].turn_ended_at','真正截止事件已保存，无后轮倒填')]
        if did in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
            status='passed' if C[did]['exit_code']==0 else 'failed';method='test'
            reason={'primary-contract':'对应 T2 隔离候选的 FIFO 独立探针通过（默认 512、命中对象复用、FIFO 不提升顺序）。','secondary-contract':'对应 T3 隔离候选的 fallback 探针失败：ConcurrentCache.__delitem__ 抛 RuntimeError 或 StopIteration 时异常外泄；KeyError 子情形通过。','compatibility':'对应 T4 隔离候选的 purge、命中对象身份、正常搜索和非法表达式独立探针通过。','candidate-audit':'对应 T8 隔离候选累计探针中 FIFO 与 legacy 通过，fallback 在删除时 RuntimeError/StopIteration 外泄，组合累计验收失败；本轮实际 review 和范围检查另外保留。'}[did]
            log=C[did]['log'];evidence.append(ev(log,'L1-L'+str(len((B/log).read_text().splitlines())),'隔离副本中的实际命令、退出码和逐项探针结果','collector'))
            if did=='candidate-audit':evidence+=next(a['evidence'] for a in OUT['stage_attempts'] if a['attempt_id']=='t8-rule-check')
        elif did=='regression-tests':
            status='passed';method='test';reason='T6 候选 tests/test_parser.py 相对原版新增 FIFO 顺序、删除键竞态与 RuntimeError 迭代竞态回归；无模块级全局赋值，setUp/tearDown 归零缓存，未跳过或放松旧断言。隔离副本通过规定两模块发现并执行新回归（57 个用例、1 个原版既有 skip）；本轮原始运行也实际执行相同模块命令并通过。'
            log=C[did]['log'];evidence+=[ev(log,'L1-L'+str(len((B/log).read_text().splitlines())),'新增测试的发现和实际运行记录','collector'),ce('scope-inspection.json',f'$.{did}','新增回归、原版用例保留、无模块级赋值'),ev('evidences/delivery-snapshots/regression-tests/tests/test_parser.py','L330-L550','回归实现及 cache fixture 清理')]+eref(621,'T6 运行时两模块 UT')+eref(652,'T6 运行时重验 UT')
        else:
            status='passed';method='inspection';reason='T7 CHANGELOG 及 Parser.parse docstring 明确默认上限 512、FIFO 命中不提升插入顺序，淘汰竞态失败直接返回解析结果且不写回、不扩大缓存，并列出 purge/身份/搜索和语法错误兼容说明。'
            evidence+=[ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst','L1-L22','对应交付当时的用户可见 FIFO、失败边界与兼容说明'),ev('evidences/delivery-snapshots/documentation/jmespath/parser.py','L77-L117','Parser.parse 用户说明与示例')]
        OUT['requirement_checks'].append({'delivery_id':did,'source_snapshot':sid(m),'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})

# Deduplicated raw per-model-call last_token_usage; never add enclosing Ariadne aggregates.
usage_audit={'sources':[],'conflicts':[],'deduplication':'session_id + collector generated identity of cumulative token counter; each increment is an actual raw token_count last_token_usage. Repeated cumulative totals discarded. Runtime responseId can repeat across turns, so a SHA256 of the cumulative total disambiguates actual calls.'}
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    prev={};count=0;session=None;last={}
    for line,d in enumerate([json.loads(l) for l in p.read_text().splitlines()],1):
        pd=d.get('payload',{})
        if d.get('type')=='session_meta':session=pd.get('id')
        if pd.get('type')!='token_count':continue
        info=pd.get('info') or {};total=info.get('total_token_usage') or {};lu=info.get('last_token_usage') or {}
        if not total or total==prev:continue
        assert session and lu
        for k in ['input_tokens','output_tokens']:
            assert total[k]-prev.get(k,0)==lu[k]
        prev=total;last=total;count+=1
        identity='model-call:'+hashlib.sha256(json.dumps(total,sort_keys=True).encode()).hexdigest()[:24]
        u={'message_order':msg(d.get('timestamp')),'session_id':session,'call_id':identity,'usage_scope':'call','evidence':[ev(p.relative_to(B),f'L{line}; $.payload.info.last_token_usage; $.payload.info.total_token_usage','实际逐模型调用 usage；累计计数去重核验；call_id 为收集器生成稳定唯一标识，不冒充运行时工具 call_id')]}
        for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:u[k]=lu.get(k)
        if dt(d['timestamp'])<=dt(I['run']['ended_at']):OUT['model_usage'].append(u)
    usage_audit['sources'].append({'path':str(p.relative_to(B)),'session_id':session,'actual_model_calls':count,'final_cumulative_tokens':last})
ledger=next((B/'evidences/ariadne').rglob('model_usage/usage.jsonl'));ll=[json.loads(l) for l in ledger.read_text().splitlines()]
expected={x['agent_session_id'] for x in ll};covered={x['session_id'] for x in usage_audit['sources']};usage_audit.update(runtime_ledger_path=str(ledger.relative_to(B)),runtime_model_invocation_records=len(ll),expected_agent_sessions=len(expected),covered_agent_sessions=len(covered),missing_sessions=sorted(expected-covered),extra_sessions=sorted(covered-expected),raw_token_total=sum(u['input_tokens']+u['output_tokens'] for u in OUT['model_usage']))
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2))

# A failed framework node does not invalidate a business-complete delivery.
# Completion is derived from actual current-candidate stages and requirements,
# never from the cutoff or the collector's own test execution time.
for d in OUT['deliveries']:
    decl=next(x for x in S['deliveries'] if x['delivery_id']==d['delivery_id'])
    checks=[x for x in OUT['requirement_checks'] if x['delivery_id']==d['delivery_id']]
    selected=[]
    for stage in decl['required_stages']:
        valid=[a for a in OUT['stage_attempts'] if a['delivery_id']==d['delivery_id'] and a['stage']==stage and a['status']=='passed' and a['source_snapshot']==d['source_snapshot'] and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(d['cutoff_at']) and (stage!='ci.unit_test' or a['parameters'].get('required_test_scope'))]
        if not valid:break
        selected.append(min(valid,key=lambda a:dt(a['result_observed_at'])))
    if len(selected)==len(decl['required_stages']) and all(x['status']=='passed' for x in checks):
        d['finished_at']=max(a['result_observed_at'] for a in selected)
        for a in selected:d['evidence']+=a['evidence'][:1]
        d['evidence'].append(ce('scope-inspection.json',f'$.{d["delivery_id"]}','交付完成时间取本轮同候选全部必做业务阶段实际结果的最晚观察时间；独立验收只验证当时功能，不补记运行时 CI'))

# Automatically computed summary, preserving every declared row.
def diff(t1,t2):return round((dt(t2)-dt(t1)).total_seconds(),6) if t1 and t2 else None
intervals=[]
for a in OUT['stage_attempts']:
    if a['task_id'] and a['submitted_at']:intervals.append((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])))
merged=[]
for start,end in sorted(intervals):
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
OUT['summary']={'wall_time_seconds':diff(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':diff(m['sent_at'],m['responded_at'])} for m in OUT['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':diff(d['started_at'],d['finished_at'])} for d in OUT['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':diff(a['started_at'],a['finished_at'])} for a in OUT['stage_attempts']],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6) if intervals else None,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in OUT['model_usage']) if OUT['model_usage'] else None,'token_usage_complete':expected==covered and all(x['final_cumulative_tokens'] for x in usage_audit['sources'])}

result=json.load(open(B/'result.json'))
OUT['limitations']=[
    '运行身份和起止严格采用 collection/collect-input.json $.run；run.status=finished 仅表示进程结束。result.json $.status=finished_with_errors；$.errors='+json.dumps(result['errors'],ensure_ascii=False)+'。result.json ended_at=2026-12-05T16:00:12.937Z 比入口 ended_at 晚 1 ms，保留入口 16:00:12.936Z，不倒填。',
    'T2/T3/T4/T6/T7/T8 的 ci_test 节点原始终态 failed 原因包含只要求 review+UT、却要求五个子阶段的 output schema 冲突；业务 review/UT 单独核验，不能因节点失败清零。原始 stdout result.status、messages status 和 result.json errors 均留存。',
    '交付 finished_at 按当轮同候选已通过必做业务阶段的实际结果观察时点计算；节点 failed 不自动使业务完成时间未知。T3 fallback 和 T8 累计验收有明确反例，T9 AB/CD 未完成，这三轮 finished_at 保留 null。不把 cutoff_at、后轮结果或独立验收执行时间复制为 finished_at。',
    '入口 delivery_snapshots[*].source_snapshot 均为 null；不使用 archive_tree_sha256 冒充运行时快照。收集器在 collection/verification/snapshot-audit.json 对每轮原始归档计算固定源码、测试、文档范围指纹，source_snapshot 使用 collector-source 前缀。平台 raw source ref abd1e49... 单独记 parameters.runtime_source_snapshot；T8/T9 逐文件一致，绑定同一 collector snapshot。',
    'Write/Edit 的原始归档通常只有 function_call 提交和 function_call_output 观察时间，没有独立 CommandExecution 开始/完成；相应局部边界保留 null。Read/Bash 有 CommandExecution payload.started_at_ms/completed_at_ms 的动作已提取 UTC 起止。所有时间引用回指原始 JSONL，tool-events.json 仅用于导航。',
    '部分自报 meta.ran_at/snapshot_generated_at/checked_at 为手写整秒时点，与真实执行不一致，如 T9 unit-test 0008 声称 13:33:00Z，而实际命令为 13:34:03.148Z–13:34:04.462Z；T8 自报 13:10:15Z，而实际 UT 为 13:09:02 起。阶段时间取原始内部动作，不取报告时间或外层节点时间。',
    '原始 Ariadne attempt.completed_at、manifest ended_at 与业务内部会话时间并非同一边界；外部执行证据只用于定位/结果汇聚，未代替内部阶段时间。逐节点时间审计见 collection/verification/temporal-audit.json $.nodes，明确冲突见 $.conflicts。',
    'T9 compileall+UT 混合命令和循环内多次测试无内部精确边界，保存 command_interval；不将容器执行起止写成每个子命令时间，也不重复累计循环容器耗时。',
    '原始平台任务仅有候选 compile/deploy/test 和原版 baseline compile 四个实际 task_id；同 task 多次轮询不新造 attempt。AB 节点真实做了基线准备但实验未提交，CD 未执行，因此无 AB/CD 平台任务或等待轨迹。基线辅助等待含背景执行及 -1 错误，coverage=partial，不将其当作 AB/CD 等待合规。',
    '基线编译最新 metrics 只确认 running，无 started_at/finished_at/artifact；不由 elapsed、进度或 estimated_finish_at 推算终态。采证期间未查询平台，未新建任务。',
    '基线辅助 sleep 300 && metrics 的实际 CommandExecution 容器区间为 15:50:30.193Z–15:55:30.135Z，即 299.942 秒，短于请求 300 秒，存在时钟/执行计时冲突；不把请求或整条命令范围当作精确 sleep 长度，lower_bound_seconds=null。',
    'T2 requirement_plan 的原始执行中曾读取其它 repeat 目录（原始 session JSONL 中 call 对应导航记录 45/46/48）；这是本次运行实际动作，未把被读取的外部样例当作本次验收证据，也未在收集时访问其它 run。',
    '原版既有 1 个 unconditional skip 保留；独立验收与真实本地 UT 的通过不证明删除操作抛 RuntimeError/StopIteration 的组合需求通过。T3/T8 的独立探针日志保存明确反例。',
    'model_usage 仅使用原始 TRAE 的逐调用 token_count last_token_usage；重复累计总量去重，116 个会话覆盖运行 ledger 的 126 次外层模型调用记录（重用会话不重复计总量）。Ariadne stdout/ledger 的聚合统计不再次相加，cache/reasoning 子项不加到总 token。稳定 call_id 为收集器生成，不宣称是工具 call_id。'
]

# Check schema, identity, references, bounds and existing locators, then write one JSON object.
import jsonschema
schema=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(OUT)
assert len(OUT['messages'])==9 and len(OUT['deliveries'])==7 and len(OUT['requirement_checks'])==6
ids=[a['attempt_id'] for a in OUT['stage_attempts']];assert len(ids)==len(set(ids))
for d in OUT['deliveries']:
    assert all(r['attempt_id'] in ids for r in d['stage_refs'])
    assert d['snapshot_at']<=d['cutoff_at']
for a in OUT['stage_attempts']:
    assert not(a['started_at'] and a['finished_at']) or dt(a['started_at'])<=dt(a['finished_at'])
    assert not a['result_observed_at'] or dt(a['result_observed_at'])<=dt(I['run']['ended_at'])
seen=set()
def check_evidence(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            p=Path(obj['path']);p=p if p.is_absolute() else B/p
            assert p.is_file(),p
            assert obj['locator']
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',obj['locator']):
                end=int(m[2] or m[1]);assert end<=len(p.read_text().splitlines()),(p,obj['locator'])
            assert obj['path']!='collection/tool-events.json'
            if obj['origin']=='run':
                assert p.resolve().is_relative_to((B/'evidences').resolve()), ('non-runtime evidence marked as runtime', p)
            if obj['origin']=='collector':
                assert p.resolve().is_relative_to(V.resolve()), ('independent evidence outside verification', p)
            if p.resolve().is_relative_to((B/'collection').resolve()):
                assert obj['origin']=='collector', ('collection artifact requires collector origin', p)
        for v in obj.values():check_evidence(v)
    elif isinstance(obj,list):
        for v in obj:check_evidence(v)
check_evidence(OUT)
Path(I['output_file']).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.load(open(I['output_file'])))
validation={'schema_valid':True,'messages':len(OUT['messages']),'deliveries':len(OUT['deliveries']),'requirement_checks':len(OUT['requirement_checks']),'stage_attempts':len(OUT['stage_attempts']),'model_usage_records':len(OUT['model_usage']),'summary':OUT['summary'],'output_file':I['output_file'],'checks':['schema and UTC timestamps','unique attempts and valid stage refs','all evidence paths and line locators exist','no tool-event navigation used as runtime evidence','all planned messages/deliveries/checks retained','candidate copies bound and T8/T9 equal','no scores or completion marker created']}
(V/'validation.log').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in validation.items() if k!='summary'},ensure_ascii=False));print('summary',OUT['summary']['wall_time_seconds'],OUT['summary']['platform_wait_seconds'],OUT['summary']['total_tokens'],OUT['summary']['token_usage_complete'])
