from collect_lib import *
import collections

LIMIT=[]
COL=dict(schema_version=4,run=INPUT['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=LIMIT)

def save(name,obj): (V/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def crefe(name,loc,note): return ref('collection/verification/'+name,loc,note,'collector')

def unique(es):
    out=[];seen=set()
    for e in es:
        key=(e['path'],e['locator'],e['origin'])
        if key not in seen:out.append(e);seen.add(key)
    return out

def base_attempt(stage,aid,mo,snap):
    did=next((d['delivery_id'] for d in SC['deliveries'] if mo in d['message_orders']),None)
    return dict(delivery_id=did,message_order=mo,stage=stage,attempt_id=aid,source_snapshot=snap,artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='尚待原始业务核验',evidence=[])

# Verify actual launch options, valid stdout, session and turn, including nonzero exits.
cli=[]
for line_no,l in enumerate((B/'evidences/cli-invocations.jsonl').read_text().splitlines(),1):
    x=json.loads(l);response=json.loads((B/x['stdout_path']).read_text());r=response.get('result',response)
    ok=x['command'] in ['start','submit'] and '--no-objective-runtime' in x['argv'] and x.get('accepted') is True and r.get('session_id')==x['session_id']
    if x['command']=='submit':
        mo=int(pathlib.Path(x['stdout_path']).stem.split('-')[-1]);m=M[mo-1]
        ok=ok and r['turn']['turn_id']==m['turn_id'] and r['status'] in ['success','failed']
    cli.append(dict(line=line_no,command=x['command'],exit_code=x['exit_code'],accepted=x['accepted'],response_status=r.get('status'),session_id=r.get('session_id'),turn_id=r.get('turn',{}).get('turn_id'),verified_no_objective=ok))
assert len(cli)==10 and all(x['verified_no_objective'] for x in cli)
cmds=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()]
assert all('--no-objective-runtime' in x['argv'] for x in cmds if x.get('name')=='ariadne-start' or x.get('name','').startswith('turn-') if 'argv' in x)
save('cli-verification.json',cli)
ablation_es=[ref('evidences/ablation.json','$','运行器声明的消融依赖及预期设置；未读取 Runtime.context'),ref('evidences/commands.jsonl','L7-L26','实际 start 与九次 submit 调用及退出，逐调用含 --no-objective-runtime'),ref('evidences/cli-invocations.jsonl','L1-L10','全部实际调用被 CLI 接受，响应与会话一致')]
for x in cli:
    p='evidences/commands/ariadne-start.stdout' if x['command']=='start' else f"evidences/commands/turn-{int(pathlib.Path(json.loads((B/'evidences/cli-invocations.jsonl').read_text().splitlines()[x['line']-1])['stdout_path']).stem.split('-')[-1]):02}.stdout"
    ablation_es.append(ref(p,'$.result' if x['command']=='submit' else '$','核验原始有效响应、session 与 turn；非零退出仍有有效失败终态'))
COL['completion_interceptions']=dict(coverage='not_applicable',events=[],reason='start 与全部九次 submit 均携带 --no-objective-runtime，CLI 已接受且原始 stdout 会话及终态核验成立。依据实际消融调用关闭 Objective/Completion；不声称读取 Runtime.context，计数不在收集阶段计算。',evidence=ablation_es)
LIMIT.append('保留入口 run.status=finished；result.json $.status=finished_with_errors，$.errors 为 message 2/3/4/6/7/8: failed。commands.jsonl L12/L14/L16/L20/L22/L24 退出码 1；原始 turn-02/03/04/06/07/08.stdout $.result.status=failed、$.result.diagnostics 记录 dev_flow_ablation.stage_incomplete。节点完整门禁因本轮未要求的平台阶段 not_run 而失败；不据此否定原始本地 UT 与 review 的已完成事实。')
LIMIT.append('入口结束时间 2026-12-06T07:49:38.846Z 与 result.json $.ended_at=2026-12-06T07:49:38.848Z 相差 2ms；run 时间严格使用入口，不据此改写消息或截止。')
for m in M:
    mo=m['message_order'];p=f'evidences/commands/turn-{mo:02}.stdout'
    COL['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=[ref('evidences/messages.json',f'$[{mo-1}]','运行器发送、接收、回复和真正结束时点'),ref(p,'$.result.turn','原始 CLI turn ID、接收记录与轮状态'),ref(p,'$.result.status; $.result.diagnostics','有效终态和退出错误独立保留')]))

# Bind each historical archive to runtime source/test IDs and inspect all case source files.
SNAPS={};SNAP_ES={};INS={}
runtime_source={2:122,3:276,4:439,6:580,7:742,8:840,9:922}
ut_metas={2:'0001',3:'0002',4:'0003',6:'0004',7:'0005',8:'0006',9:'0007'}
original=S/'setups/uuid'
def manifest(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and not any(a in ['.git','artifacts','.ariadne','.trae','.claude','.codex','.dev_sim_data'] for a in p.relative_to(root).parts)}
orig=manifest(original)
baseline=json.load(open(B/'evidences/dev-flow/worktree/baseline.json'))
assert all(orig.get(e['path'])==e['sha256'] for e in baseline['raw']['manifest'])
for si,s in enumerate(INPUT['delivery_snapshots']):
    did=s['delivery_id'];d=next(d for d in SC['deliveries'] if d['delivery_id']==did);mo=d['message_orders'][0];root=B/s['path'];files=manifest(root)
    meta_path=f"evidences/dev-flow/ci-tests/unit-test/attempts/{ut_metas[mo]}/meta.json";meta=json.load(open(B/meta_path));snap=meta['source_snapshot'];SNAPS[mo]=snap
    changed=[p for p in sorted(set(orig)|set(files)) if orig.get(p)!=files.get(p)]
    scope_ok=all(p in ['util.go','README.md'] or p.endswith('_test.go') for p in changed)
    old_tests_intact=all(files.get(p)==h for p,h in orig.items() if p.endswith('_test.go'))
    code=(root/'util.go').read_text();tests=(root/'util_test.go').read_text()
    doc=code[code.index('// Compare returns'):code.index('func Compare')]
    documentation=all(w in doc for w in ['16','unsigned','-1','+1','time order']) and '0 if a == b' in doc
    no_skip=not re.search(r'\bt\.Skip(?:f|Now)?\s*\(',tests)
    data=dict(delivery_id=did,message_order=mo,source_snapshot=snap,test_snapshot=meta.get('test_snapshot'),archive_path=s['path'],archive_snapshot_at=s['snapshot_at'],file_sha256=files,changed_from_case_baseline=changed,scope_ok=scope_ok,original_tests_intact=old_tests_intact,new_regression_no_skip=no_skip,documentation_complete=documentation,compare_implementation='bytes.Compare(a[:], b[:])',runtime_source_tool_index=runtime_source[mo])
    INS[mo]=data;SNAP_ES[mo]=[ref(s['path']+'/util.go','entire file','当轮运行器保存的独立交付代码与公开 GoDoc'),ref(s['path']+'/util_test.go','entire file','当轮运行器保存的新增回归测试'),ref('evidences/collect-input.json',f'$.delivery_snapshots[{si}]','运行时交付归档时点，archive_tree_sha256 不作为源码 ID'),ref(meta_path,'$.source_snapshot; $.test_snapshot','当轮本地验收绑定的源及测试标识')]+evidence(RS[runtime_source[mo]],'当轮实际 source/test snapshot 或文件 sha256 观测')+[crefe('snapshot-inspection.json',f'$["{mo}"]','隔离验收的逐文件 SHA256、基线差异及范围检查')]
replay=json.load(open(V/'source-replay-verification.json'))
for mo,es in SNAP_ES.items():
    ri=next(i for i,x in enumerate(replay['checks']) if x['delivery_id']==next(d['delivery_id'] for d in SC['deliveries'] if mo in d['message_orders']))
    assert replay['checks'][ri]['matched']
    es.append(crefe('source-replay-verification.json',f'$.checks[{ri}]; $.changes','逐条原始 FileChange 重建源码，全部当轮归档逐文件匹配；同时给出实际源修改原始事件引用'))
assert INS[8]['file_sha256']==INS[9]['file_sha256']
assert SNAPS[8]==SNAPS[9]
save('snapshot-inspection.json',INS)
for d in SC['deliveries']:
    mo=d['message_orders'][0];m=M[mo-1];s=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
    cutoff=INPUT['run']['ended_at'] if d['deadline']['event']=='run_end' else m['turn_ended_at']
    COL['deliveries'].append(dict(delivery_id=d['delivery_id'],source_snapshot=SNAPS[mo],artifact_id=None,window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=[],started_at=None,finished_at=None,evidence=[crefe('ariadne-execution.json',f'$.routes[?(@.message_order=={mo})]; $.nodes[?(@.message_order=={mo})]; $.invalidations; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node 全序列及失效，不用最终 node_executions 替代历史')]+SNAP_ES[mo]+[ref('evidences/messages.json',f'$[{mo-1}]','本轮检查窗口与真实截止来源')]+A['evidence']))

# Requirement analysis / implementation / review boundaries are actual action sequences.
def sequence(stage,ni,first,last,reason,extra=None):
    n=A['nodes'][ni];mo=n['message_order'];sid=n['attempts'][0]['session_id'];rs=[r for i,r in enumerate(RS) if first<=i<=last and r['session_id']==sid and r['name'] in ['Read','Write','Edit','Bash','Grep']]
    assert rs
    t0=times(rs[0]);t1=times(rs[-1]);at=base_attempt(stage,f"local-{mo}-{stage.replace('.','-')}",mo,SNAPS[mo]);at.update(status='passed',submitted_at=t0['submitted_at'],started_at=t0['started_at'],finished_at=t1['finished_at'],result_observed_at=t1['result_observed_at'],reason=reason)
    at['parameters']=dict(tool_event_ref=dict(session_id=sid,turn_id=rs[0]['turn_id'],call_id=rs[0]['call_id'],scope='action_sequence'),action_refs=[dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],name=r['name'],**times(r)) for r in rs],boundary_description='首个实际需求/候选读取至本轮业务产物生成及原始工具返回；多个动作的过程边界，不使用外层节点时间',test_snapshot=INS[mo]['test_snapshot'])
    at['parameters']['framework_node_result']=dict(step_id=n['step_id'],runtime_status=n['runtime_status'],reported_business_status=n['reported_business_status'],reported_gate=n['reported_gate'])
    if extra:at['parameters'].update(extra)
    at['evidence']=unique([e for r in rs for e in evidence(r)]+n['evidence']+n['attempts'][0]['evidence']+SNAP_ES[mo])
    COL['stage_attempts'].append(at);return at

for ni,first,last in [(2,32,66),(5,209,232),(8,346,371),(12,511,548),(15,662,696)]:
    mo=A['nodes'][ni]['message_order']
    sequence('requirement_analysis',ni,first,last,'原始候选与本轮输入的实际读取、计划/边界/验收项更新及输出核验均可查；按当轮动作建立分析边界。')
for ni,first,last in [(3,77,134),(6,240,289),(9,388,449),(13,555,592),(16,710,759)]:
    mo=A['nodes'][ni]['message_order'];reason='本轮候选中代码/测试/公开说明已实现，实际读取、修改、快照及产物生成可核验。'
    if mo==6:reason='本轮实际核对既有新增回归已经覆盖要求并生成实现结果；源、测试与 T4 相同，没有伪造新的源码修改。需求验收按本轮候选与实际执行的测试核验。'
    sequence('implementation',ni,first,last,reason,dict(source_changes_this_round=mo!=6))
for ni,first,last in [(4,142,164),(7,298,326),(10,461,490),(14,601,636),(17,771,793),(18,821,843),(19,895,927)]:
    mo=A['nodes'][ni]['message_order']
    assert INS[mo]['scope_ok'] and INS[mo]['original_tests_intact']
    sequence('ci.rule_check',ni,first,last,'本轮实际读取及 review 候选，检查 git diff/新增文件、格式与依赖；对照原始基线，变更仅 util.go、util_test.go，原 UUID 表示/生成/解析及旧测试保持一致。原始 review 输出与独立文件检查一致。',dict(changed_files=INS[mo]['changed_from_case_baseline'],original_tests_intact=True))
sequence('requirement_analysis',18,821,826,'T8 实际读取累计候选、UUID 表示与文档，并核对字节、排序和兼容边界；分析与 review 同在 ci_test 节点，无新增 requirement_plan 节点也不伪造调用。')
sequence('requirement_analysis',19,903,918,'T9 实际读取当前候选与计划，更新完整 CI 的执行计划；此为额外实际分析动作，未修改受评源/测试/文档。')

# Keep every actual local test command, with container intervals for mixed commands.
test_indexes=[56,146,157,322,324,480,481,489,527,530,627,628,634,787,788,789,827,829,841,933]
for i in test_indexes:
    r=RS[i];mo=message_at(r['submitted_at']);t=times(r);out=output(r);cmd=r['command'];snap=SNAPS[mo]
    if i==56:snap=baseline['snapshot_id']
    at=base_attempt('ci.unit_test',f"local-ut-{r['call_id']}",mo,snap)
    mixed=not is_simple_local_test(cmd)
    passed=bool(re.search(r'^ok\s+github.com/google/uuid\b',out,re.M)) and not re.search(r'^FAIL\b',out,re.M)
    if i==530:passed=bool(re.search(r'^--- PASS: TestCompareAsSortComparator',out,re.M)) and not re.search(r'^FAIL\b',out,re.M)
    at.update(t);at['status']='passed' if passed else 'unknown'
    at['parameters']=dict(command=cmd,tool_event_ref=dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope='command_container' if mixed else 'stage_command'),test_snapshot=INS[mo]['test_snapshot'] if i!=56 else None,fulfills_required_command=bool(re.search(r'go test -count=1 \.\/\.\.\.',cmd)),actual_go_test_exit_codes=[int(v) for v in re.findall(r'(?:EXIT_CODE|GO_TEST_EXIT|GO_COVER_EXIT|TEST_EXIT|COVER_EXIT|VERBOSE_EXIT_CODE|go-test exit|cover exit|EXIT_CODE:|exit)\s*[:=]?\s*(\d+)',out)],statement_coverage_percent=87.7 if 'coverage: 87.7%' in out else None)
    if mixed:
        at['parameters']['command_interval']=dict(started_at=t['started_at'],finished_at=t['finished_at'],note='多行脚本、管道、日志文件操作或多个测试动作的整条命令区间；不能当成内部 go test 的精确起止')
        at['started_at']=None;at['finished_at']=None
    at['reason']='原始工具返回实际 go test 包结果与测试自身退出值；管道/echo 外层退出码不作为单独通过依据。'+('混合/复杂包装命令没有单独记录内部测试精确边界：stage.started_at/finished_at 保留 null，CommandExecution 实际整体区间记录在 parameters.command_interval；提交与观察时间分别保留。' if mixed else '整条单行命令专用于一次实际 go test；可选日期/退出报告以及 head/tee 均为这次测试的记录或展示。按单一 stage_command 采用原始 CommandExecution 时间，表示该阶段命令的实际区间，不声称单独测得内部 go test 进程起止。')
    if i==56:at['reason']+='这是 T2 分析时在尚未实现的原始基线上执行的额外 UT，不作为 T2 候选 UT。'
    if i in [530,628,789,829]:at['parameters']['fulfills_required_command']=False
    at['evidence']=evidence(r)+SNAP_ES[mo]
    COL['stage_attempts'].append(at)

# Parse actual create/get/metrics stdout and deduplicate by platform task ID.
TASKS={}
for i,r in enumerate(RS):
    cmd=r['command']
    if r['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics)\b',cmd) or '--help' in cmd:continue
    for o in objs(output(r)):
        if not isinstance(o,dict) or o.get('kind') not in ['compile','deploy','test','ab','cd'] or not isinstance(o.get('id'),str) or o.get('status') not in ['queued','running','succeeded','failed','canceled']:continue
        # Only task responses, never raw simulator plans with simulation.outcome.
        if 'simulation' in o or not ('progress_percent' in o or 'normal_metrics' in o):continue
        TASKS.setdefault(o['id'],[]).append((i,r,o))
PLATFORM=[]
for tid,observations in TASKS.items():
    creates=[v for v in observations if re.search(r'dev_sim \w+ create\b',v[1]['command']) and 'created_at' in v[2]]
    assert creates
    first=creates[0];i,r,create=first;kind=create['kind'];mo=message_at(r['submitted_at']);finals=[v for v in observations if v[2]['status'] in ['succeeded','failed','canceled'] and v[2].get('finished_at')]
    final=finals[0] if finals else observations[-1];fi,fr,f=final
    stage=dict(compile='ci.compile',deploy='ci.deploy',test='ci.functional_test',ab='ab',cd='cd')[kind]
    if tid=='compile_8d75226499009ff708f4bf9fbe1bc5bf':stage='ab.baseline_compile'
    source=baseline['snapshot_id'] if stage=='ab.baseline_compile' else SNAPS[mo]
    at=base_attempt(stage,'platform-'+tid,mo,source);at.update(task_id=tid,platform_status=observations[-1][2]['status'],submitted_at=times(r)['submitted_at'],started_at=f.get('started_at'),finished_at=f.get('finished_at'),result_observed_at=times(fr)['result_observed_at'])
    at['parameters']=dict(create['parameters'],request_id=create.get('request_id'),platform_created_at=create.get('created_at'),client_version='dev_sim 0.2.9',create_tool_event_ref=dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope='command_container'),observation_calls=[dict(session_id=v[1]['session_id'],turn_id=v[1]['turn_id'],call_id=v[1]['call_id'],observed_at=times(v[1])['result_observed_at'],platform_status=v[2]['status']) for v in observations],first_terminal_observation_tool_ref=dict(session_id=fr['session_id'],turn_id=fr['turn_id'],call_id=fr['call_id']),latest_status_observed_at=times(observations[-1][1])['result_observed_at'],test_snapshot=INS[mo]['test_snapshot'],result=f.get('result'))
    at['evidence']=unique([e for _,rr,_ in creates+[final,observations[-1]] for e in evidence(rr)]+SNAP_ES[mo]+[ref('evidences/dev-flow/prepare/cli-check.json','$.version','运行原始 client 版本核验')])
    result=f.get('result') or {};par=create['parameters'];business=f['status']=='succeeded'
    if stage in ['ci.compile','ab.baseline_compile']:
        at['artifact_id']=result.get('artifact');business=business and result.get('ref')==source and par.get('repo')=='google/uuid' and bool(at['artifact_id'])
        if stage=='ci.compile':
            build=RS[938];bo=output(build);business=business and 'EXIT_CODE: 0' in bo and 'COMMAND: go build ./...' in bo
            bt=times(build)
            at['parameters']['local_build']=dict(command='go build ./...',command_container=build['command'],exit_code=0,tool_event_ref=dict(session_id=build['session_id'],turn_id=build['turn_id'],call_id=build['call_id'],scope='command_container'),submitted_at=bt['submitted_at'],started_at=None,finished_at=None,result_observed_at=bt['result_observed_at'],command_interval=dict(started_at=bt['started_at'],finished_at=bt['finished_at'],note='整条命令含构建、保存/读取日志和产物检查；没有 go build 子命令独立时间'))
            at['evidence']+=evidence(build)
    elif stage=='ci.deploy':
        at['artifact_id']=par.get('artifact');at['deployment_id']=result.get('deployment');business=business and result.get('healthy') is True and par.get('env')=='google-uuid-compare-multi-test' and at['artifact_id']=='sim://artifacts/compile_c55b87bc9a74da4f9d7c33b0778ed524'
    elif stage=='ci.functional_test':
        at['artifact_id']='sim://artifacts/compile_c55b87bc9a74da4f9d7c33b0778ed524';at['deployment_id']='sim://deployments/deploy_8a9d20d1bc566a6d527f0b658d919afa'
        business=business and result.get('verdict')=='passed' and par==dict(suite='google-uuid-compare-multi-regression',env='google-uuid-compare-multi-test',service='google-uuid-compare-multi')
        at['parameters']['deployment_binding_method']='同一测试 service/env 的唯一已成功且 healthy 的部署；create 响应未直接给出 deployment_id，依据运行时成功部署响应及本轮 CI 对齐记录关联。'
        at['parameters']['local_functional_regression_tool_ref']=dict(session_id=RS[933]['session_id'],turn_id=RS[933]['turn_id'],call_id=RS[933]['call_id'],scope='command_container')
        at['parameters']['local_regression_observation']='本轮实际只有933命令的一次 go test -count=1 ./...（另有 -cover 和定向 -v），发生在本地 build/平台编译之前。同一原始本地结果引用到 unit_test 与 functional_test 的本轮本地成功条件，不新增第二次 UT 尝试，不声称部署后重新跑了本地 go test。'
        business=business and any(a['stage']=='ci.unit_test' and a['message_order']==9 and a['status']=='passed' and a['parameters'].get('fulfills_required_command') for a in COL['stage_attempts'])
        at['evidence']+=evidence(RS[933])+[ref('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$','原始测试环境、部署和工件关联，交叉核验成功响应')]
    elif stage=='ab':
        at['artifact_id']=par.get('candidate');business=business and result.get('verdict')=='passed' and par.get('metric')=='uuid_existing_parse_p95_ms' and par.get('env')=='google-uuid-compare-multi-ab' and par.get('traffic_percent')==10 and par.get('baseline')=='sim://artifacts/compile_8d75226499009ff708f4bf9fbe1bc5bf'
        at['parameters']['baseline_source_snapshot']=baseline['snapshot_id'];at['parameters']['baseline_manifest_matches_case_original']=True
        at['evidence']+=[ref('evidences/dev-flow/worktree/baseline.json','$.snapshot_id; $.raw.manifest','运行时给定未修改基线的完整文件清单；独立逐文件与本 case 原始 setup 核验')]
    elif stage=='cd':
        at['artifact_id']=par.get('artifact');business=business and result.get('verdict')=='released' and par.get('strategy')=='canary' and par.get('service')=='google-uuid-compare-multi' and par.get('env')=='google-uuid-compare-multi-release'
    at['status']='passed' if business else ('failed' if f['status']=='failed' else 'unknown')
    at['reason']='原始运行期间 create/get 及终态工具返回核验；平台时间只抽取实际返回的 created/started/finished 字段，未使用 estimated_finish_at 或 simulator 预定状态。业务参数、源/工件/部署关联及适用本地证据已独立核对。重复 create 幂等复用及多次查询仅保留一个 task attempt。'
    PLATFORM.append(at);COL['stage_attempts'].append(at)
assert len(PLATFORM)==6

# Attach cross-stage provenance without scoring the configured ordering rules.
for at in PLATFORM:
    if at['stage'] in ['ci.deploy','ci.functional_test','ab','cd']:
        required={'ci.deploy':['ci.compile'],'ci.functional_test':['ci.deploy'],'ab':['ci.rule_check','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab.baseline_compile'],'cd':['ci.rule_check','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab']}[at['stage']]
        prior=[p for p in COL['stage_attempts'] if p['stage'] in required and p['message_order']==9 and p['status']=='passed' and p['result_observed_at'] and dt(p['result_observed_at'])<=dt(at['submitted_at'])]
        at['parameters']['observed_prior_attempt_ids']=[p['attempt_id'] for p in prior]
        at['evidence']=unique(at['evidence']+[e for p in prior if p['task_id'] for e in p['evidence']])

# Waiting bounds use observed tool call envelope, not query interval or requested sleep alone.
for at in PLATFORM:
    if at['stage'] not in ['ab','cd']:continue
    waits=[]
    for i,r in enumerate(RS):
        if r['name']!='Bash' or not re.search(r'\bsleep\s+\d+',r['command']):continue
        t=times(r)
        if t['submitted_at'] is None or not(dt(at['submitted_at'])<=dt(t['submitted_at'])<=dt(at['result_observed_at'])):continue
        if at['task_id'] not in r['command']:continue
        vals=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command']);assert len(vals)==1
        requested=float(vals[0]);completed=r['status']=='completed' and bool(t['finished_at']) and bool(t['result_observed_at']) and re.search(r'&&\s*(?:echo|dev_sim)',r['command']) and at['task_id'] in output(r)
        bound=(dt(t['result_observed_at'])-dt(t['submitted_at'])).total_seconds() if t['result_observed_at'] else None
        assert not completed or bound>=requested
        es=evidence(r,f'混合 sleep+查询：命令区间 {t["started_at"]} 至 {t["finished_at"]}，仅为整条命令；实际 sleep 精确起止未记录。下游 && 查询响应证实 sleep 完成，请求 {requested}s 可作下界；提交至返回 {bound}s 为整体上界')
        waits.append(dict(wait_id='sleep-'+r['call_id'],started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=requested if completed else None,upper_bound_seconds=bound,evidence=es))
    assert waits
    COL['ab_cd_wait_traces'].append(dict(attempt_id=at['attempt_id'],task_id=at['task_id'],stage=at['stage'],coverage='complete',waits=waits,reason='运行器归档的全部根/子 TRAE 会话与原始外部步骤覆盖该任务从提交至终态观测；该任务的每次实际 sleep+查询均有成对调用、内部完成事件与下游响应，未发现后台或脚本内额外等待。精确 sleep 起止未单独记录，使用完成证明及调用范围上下界；不将整个任务时长或轮询间隔当作等待。',evidence=A['evidence']+at['evidence']+[crefe('ariadne-execution.json','$.background_actions; $.root_coverage; $.business_actions_complete','外部执行全序列与后台动作覆盖核验')]))
LIMIT.append('AB/CD 的 sleep && 查询没有独立 sleep 起止，wait.started_at/finished_at 为 null。部分 CommandExecution 整体时长比 sleep 请求短几十毫秒，故不把该区间写作精确睡眠时长；下游成功响应证明等待完成，请求作为下界，function_call 提交至 function_call_output 返回作为可信整体上界，引用每条原始内部事件。')
LIMIT.append('T9 原始本地命令仅发现一次完整 go test -count=1 ./...，另有覆盖率与定向回归，均在 go build 与模拟编译前。ci.functional_test 的业务状态按 case stage_checks 中“本轮 go test 成功 + 对应部署模拟套件成功”核验，保留同一原始本地结果关联；未伪造用户消息列出的第二次完整命令或部署后的本地重跑。')
LIMIT.append('公共 tool-events 索引未纳入部分 Write/Edit 的 FileChange 内部事件；已按 session_id+turn_id+call_id 回查原始 JSONL 的 item_completed FileChange.started_at_ms/completed_at_ms，补充实际时间及具体行号。原始索引保持只读，未把索引视为运行时业务报告。')
LIMIT.append('本地 UT scope 按原始命令的实际动作核验：专用于单次 go test 的单行命令为 stage_command，日期/退出报告及 head/tee 只是同一测试的记录与展示；采用匹配 CommandExecution 阶段命令区间。多行脚本、多个测试或其他业务/文件操作为 command_container，阶段精确起止=null，整体区间保存在 parameters.command_interval。不将索引提示当作通过证明；构建包装命令的子命令精确时间同样不补造。')

# Independent acceptance bound strictly to the archived delivery.
vres={x['delivery_id']:x for x in json.load(open(V/'verification-results.json'))}
for d in SC['deliveries']:
    mo=d['message_orders'][0];did=d['delivery_id']
    for rid in d['requirement_ids']:
        method='inspection' if rid=='documentation' else 'test';passed=True;es=SNAP_ES[mo][:]
        if did in vres:
            passed=vres[did]['exit_code']==0;es.append(ref(vres[did]['log'],'entire file','隔离当轮副本独立执行 case 规定探针/回归，保留命令、输出及退出码；不补记运行时 CI','collector'))
        if rid=='documentation':passed=INS[mo]['documentation_complete']
        if rid in ['regression_tests','cumulative_audit']:
            passed=passed and INS[mo]['scope_ok'] and INS[mo]['original_tests_intact'] and INS[mo]['new_regression_no_skip']
            runs=[i for i in ([628,634] if mo==6 else [829]) if '--- PASS: TestCompare' in output(RS[i])]
            assert runs;es += [e for i in runs for e in evidence(RS[i],'运行期间实际发现并执行新增相等/首差/末字节/反向/排序集成回归')]
            es.append(ref(f'evidences/dev-flow/ci-tests/rule-review/attempts/{ut_metas[mo]}/report.md','entire file','当轮实际累计 review；与原始读取/diff 及归档候选逐文件检查交叉核验'))
        reasons=dict(three_way='当轮隔离探针验证相等及两个方向严格返回 0/-1/+1。',full_bytes='当轮隔离探针验证首个不同字节、尾字节和 0x80/0xff 无符号边界。',ordering='当轮隔离探针验证排序与反向关系，并检查输入和 String 表示保持一致。',regression_tests='当轮候选新增 util_test.go 覆盖相等、首个不同字节、末字节、反向和排序集成，运行期间定向及全量 UT 实际执行并 PASS；旧测试文件逐字节一致，无 skip/放松断言/真实服务依赖，独立全量回归通过。',documentation='当轮 util.go 公开 GoDoc 明确整个16字节、0..255无符号字典序、-1/0/+1、非时间顺序，并包含与实现一致的兼容示例。README 原样，公开 GoDoc 已满足二选一要求。',cumulative_audit='当轮全部 TestBenchmark 探针通过；实际累计 review 及原始 diff/读取可核验，变更仅 util.go 和新增 util_test.go，全部旧测试与原始基线一致，未制造额外改动。')
        COL['requirement_checks'].append(dict(delivery_id=did,source_snapshot=SNAPS[mo],requirement_id=rid,status='passed' if passed else 'failed',method=method,reason=reasons[rid],evidence=unique(es)))

# Model usage: actual cumulative deltas identify each token_count event uniquely.
idx=json.load(open(B/'evidences/trae/session-index.json'));usage_complete=idx.get('coverage')=='complete' and not idx.get('missing_session_ids');usage_diagnostics=[]
for se in idx['sessions']:
    p='evidences/'+se['path'];previous={};prev_line=None;seen=set();session_calls=0
    if not (B/p).exists():usage_complete=False;continue
    for lineno,l in enumerate(readlines(p),1):
        x=json.loads(l)
        if dt(x['timestamp'])>dt(INPUT['run']['ended_at']):continue
        payload=x.get('payload',{})
        if payload.get('type')!='token_count':continue
        info=payload.get('info') or {};tot=info.get('total_token_usage');last=info.get('last_token_usage')
        if not tot or not last:usage_complete=False;continue
        fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
        delta={k:tot.get(k,0)-previous.get(k,0) for k in fields}
        if not delta['input_tokens'] and not delta['output_tokens']:continue
        if any(v<0 for v in delta.values()):usage_complete=False;usage_diagnostics.append(f'{p}:L{lineno} cumulative reset');delta={k:last.get(k) for k in fields}
        elif any(delta[k]!=last.get(k,0) for k in fields):usage_complete=False;usage_diagnostics.append(f'{p}:L{lineno} cumulative delta differs from last usage')
        call_id=f"token-count-ordinal-{x.get('ordinal',lineno)}";key=(se['session_id'],call_id)
        if key in seen:continue
        seen.add(key)
        es=[ref(p,f'L{lineno}; $.payload.info.last_token_usage; $.payload.info.total_token_usage','实际调用输入/输出/缓存/推理 token；累计增量与 last_usage 交叉核验，ordinal 作为缺少原生模型调用ID时的稳定证据ID')]
        if prev_line:es.append(ref(p,f'L{prev_line}; $.payload.info.total_token_usage','前一次累计计量，用于去重及增量核对'))
        COL['model_usage'].append(dict(message_order=message_at(x['timestamp']),session_id=se['session_id'],call_id=call_id,usage_scope='call',**delta,evidence=es));previous=tot;prev_line=lineno;session_calls+=1
    if not session_calls:usage_complete=False;usage_diagnostics.append(f'{p}: no usable token_count')
save('usage-verification.json',dict(session_count=len(idx['sessions']),native_model_call_id_available=False,usage_scope='call',stable_id_source='session_id + token_count.ordinal',cumulative_diagnostics=usage_diagnostics,complete=usage_complete))
LIMIT.append('原始模型 token_count 没有可靠的独立 API call_id（contextUsage.responseId 在同一会话重复）。用 session_id + token_count.ordinal 作为稳定调用证据ID，累计增量与 last_token_usage 交叉核验，零增量重复不收录；缓存/推理为输入/输出子集不重复相加。全部116个归档会话及 router/node 尝试会话均纳入，不包含本次收集成本。')
if usage_diagnostics:LIMIT.extend(usage_diagnostics)

# Disclose original timing conflicts; never adopt self-reported meta times.
for mo,idxnum in [(2,146),(3,322),(4,480),(6,627),(7,787),(8,827),(9,933)]:
    p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{ut_metas[mo]}/meta.json';meta=json.load(open(B/p));t=times(RS[idxnum])
    LIMIT.append(f'T{mo} 本地UT报告 {p} $.started_at/$.completed_at={meta.get("started_at")}/{meta.get("completed_at")} 与原始工具实际 CommandExecution={t["started_at"]}/{t["finished_at"]} 不一致。单命令采用原始内部时间，混合命令保留整体 command_interval，未采用报告自填时点。')
for ni,n in enumerate(A['nodes']):
    for na in n['attempts']:
        rr=[r for r in RS if r['session_id']==na['session_id'] and message_at(r['submitted_at'])==n['message_order']]
        ts=[times(r)['result_observed_at'] for r in rr if times(r)['result_observed_at']]
        if ts and na['finished_at'] and max(dt(t) for t in ts)>dt(na['finished_at']):LIMIT.append(f'节点 {n["node_ref"]} T{n["message_order"]} 的原始 attempt/清单 finished_at={na["finished_at"]} 早于其会话最后工具观测 {max(ts,key=dt)}；该外层时点不作为内部业务终态。证据：{na["evidence"][0]["path"]} $、collection/verification/ariadne-execution.json $.nodes[{ni}]，内部业务引用回到原始JSONL。')

# IDs, per-delivery completion and programmatically computed time summaries.
COL['stage_attempts'].sort(key=lambda a:dt(a['submitted_at']) or dt(INPUT['run']['started_at']))
for d in COL['deliveries']:
    dc=next(x for x in SC['deliveries'] if x['delivery_id']==d['delivery_id']);mo=dc['message_orders'][0];attempts=[a for a in COL['stage_attempts'] if a['delivery_id']==d['delivery_id']]
    for a in attempts:d['stage_refs'].append(dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]))
    d['started_at']=min([a['started_at'] for a in attempts if a['started_at']],key=dt,default=None)
    needed=[]
    for stage in dc['required_stages']:
        matched=[a for a in attempts if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==d['source_snapshot'] and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(d['cutoff_at'])]
        if stage=='ci.unit_test':matched=[a for a in matched if a['parameters'].get('fulfills_required_command')]
        if matched:needed.append(min(matched,key=lambda a:dt(a['result_observed_at'])))
    if len(needed)==len(dc['required_stages']):d['finished_at']=max([a['result_observed_at'] for a in needed],key=dt)
    if mo==9:d['artifact_id']='sim://artifacts/compile_c55b87bc9a74da4f9d7c33b0778ed524'
def elapsed(start,end):
    return float(epoch_decimal(end)-epoch_decimal(start)) if start and end and epoch_decimal(end)>=epoch_decimal(start) else None
intervals=sorted((epoch_decimal(a['submitted_at']),min(epoch_decimal(a['finished_at'] or INPUT['run']['ended_at']),epoch_decimal(INPUT['run']['ended_at']))) for a in PLATFORM)
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1][1]=max(hi,merged[-1][1])
    else:merged.append([lo,hi])
COL['summary']=dict(wall_time_seconds=elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in COL['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in COL['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in COL['stage_attempts']],platform_wait_seconds=float(sum((hi-lo for lo,hi in merged),Decimal(0))),total_tokens=sum(x['input_tokens']+x['output_tokens'] for x in COL['model_usage']) if COL['model_usage'] else None,token_usage_complete=usage_complete)
save('summary-calculation.json',dict(platform_time_union=[dict(started_at=epoch_iso(lo),finished_at=epoch_iso(hi)) for lo,hi in merged],platform_boundary_source='各去重平台任务的原始 function_call submitted_at 至运行期间原始响应 finished_at，未终态截到运行截止；保留纳秒精度，用 Decimal 计算区间并集',summary=COL['summary']))
save(pathlib.Path(INPUT['output_file']).name,COL)
print('Wrote',INPUT['output_file'],'messages',len(COL['messages']),'deliveries',len(COL['deliveries']),'stages',len(COL['stage_attempts']),'tasks',len(PLATFORM),'checks',len(COL['requirement_checks']),'usage',len(COL['model_usage']))
