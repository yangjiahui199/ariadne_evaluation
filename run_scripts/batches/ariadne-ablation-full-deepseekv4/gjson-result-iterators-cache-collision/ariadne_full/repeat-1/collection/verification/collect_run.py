import json, pathlib, re, hashlib, difflib, collections, datetime

V = pathlib.Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = pathlib.Path(I['run_dir'])
T = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
X = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
S = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
DID = S['deliveries'][0]['delivery_id']
SNAP = 'efce6dc8a0216bdbeb11dcc785fef696ad8ab9843eb29d5dda066f88064733af'
BASE = 'd0b4d22abca78a8890c4630a26db5a3a57787bd6e92a4c8654edcacf53d22549'
SP = 'evidences/delivery-snapshots/' + DID
AR = next((R / 'evidences/ariadne/sessions').iterdir()).relative_to(R).as_posix()
lines = {}

def readlines(p):
    if p not in lines: lines[p] = (R / p).read_text().splitlines()
    return lines[p]

def raw(p, n): return json.loads(readlines(p)[n-1])
def ev(p, loc, note, origin='run'): return {'path':p, 'locator':loc, 'origin':origin, 'note':note}
def full(p, note, origin='run'):
    return ev(p, f'L1-L{len(readlines(p))}', note, origin)
def dt(s): return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
def elapsed(a, b): return round((dt(b)-dt(a)).total_seconds(), 9) if a and b else None
def refs(n):
    x=T[n]; out=[]; seen=set()
    for k, rs in x['evidence'].items():
        for r in rs:
            key=(r['path'], r['line'])
            if key in seen: continue
            seen.add(key)
            out.append(ev(r['path'], f"L{r['line']}", '原始工具调用、CommandExecution 实际时间或返回；关联 '+x['session_id']+' / '+x['turn_id']+' / '+x['call_id']))
    return out
def payload(n):
    r=T[n]['evidence']['submitted_at'][0]
    return raw(r['path'], r['line'])['payload']
def args(n):
    a=payload(n).get('arguments', {})
    return json.loads(a) if isinstance(a,str) else a
def output(n):
    return '\n'.join(str(raw(o['path'],o['line'])['payload'].get('output','')) for o in T[n]['observations'])
def tref(n, scope='stage_command'):
    return {k:T[n][k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}
def interval(n):
    return {k:T[n][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}

# Recheck every indexed call against the original archive, including intermediate execution events.
audit={'calls':[], 'snapshots':{}, 'usage':{}, 'coverage':{}}
for n,x in enumerate(T):
    p=payload(n)
    assert p['call_id']==x['call_id']
    r=x['evidence']['submitted_at'][0]
    assert raw(r['path'],r['line'])['timestamp']==x['submitted_at']
    for o in x['observations']:
        j=raw(o['path'],o['line']); assert j['payload']['call_id']==x['call_id']; assert j['timestamp']==o['timestamp']
    for key, field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for rr in x['evidence'].get(key,[]):
            original=raw(rr['path'],rr['line'])['payload']
            if original.get('type')=='item_completed' and field in original:
                assert original['item']['id']==x['call_id']
                original_time=datetime.datetime.fromtimestamp(original[field]/1000,datetime.timezone.utc)
                assert abs((original_time-dt(x[key])).total_seconds())<0.000001
    audit['calls'].append({'ordinal':n,'tool_event_ref':tref(n),'interval':interval(n),'evidence':refs(n)})

# Reconstruct only business file changes as data; never execute archived commands.
initial={p.relative_to(R/'case_snapshot/setups/gjson').as_posix():p.read_bytes() for p in (R/'case_snapshot/setups/gjson').rglob('*') if p.is_file()}
initial['ci-fixtures/go-cache']=(R/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()
reconstructed=dict(initial); edits=[]
for n,x in enumerate(T):
    if x['name'] not in ['Edit','Write']: continue
    a=args(n); p=a.get('file_path',''); prefix=I['workspace']+'/'
    if not p.startswith(prefix): continue
    rel=p[len(prefix):]
    if rel not in ['gjson.go','go.mod','README.md','iter_test.go']: continue
    if x['name']=='Write': reconstructed[rel]=a['content'].encode()
    else:
        old=a['old_string'].encode(); new=a['new_string'].encode(); data=reconstructed[rel]
        assert old in data, (n,rel)
        reconstructed[rel]=data.replace(old,new) if a.get('replace_all') else data.replace(old,new,1)
    edits.append({'file':rel, 'evidence':refs(n)})
candidate={p.relative_to(R/SP).as_posix():p.read_bytes() for p in (R/SP).rglob('*') if p.is_file()}
assert candidate==reconstructed, 'Archived delivery differs from reconstructed actual edits'
changed=sorted(k for k in set(initial)|set(candidate) if initial.get(k)!=candidate.get(k))
assert changed==['README.md','gjson.go','go.mod','iter_test.go']
for k in ['go.sum','gjson_test.go','ci-fixtures/go-cache','.github/workflows/go.yml']:
    if k in initial: assert candidate[k]==initial[k]
assert candidate['go.mod'].replace(b'go 1.23',b'go 1.12')==initial['go.mod']
delta=''.join(difflib.unified_diff(initial['gjson.go'].decode().splitlines(True),candidate['gjson.go'].decode().splitlines(True)))
assert all(not l.startswith('-') or l.startswith('---') for l in delta.splitlines())
assert all(b'func (t Result) '+m+b'()' in candidate['gjson.go'] for m in [b'All',b'Keys',b'Values'])
manifest=json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())['raw']['manifest']
for k,b in initial.items():
    ms=[e for e in manifest if e['path']==k]
    assert len(ms)==1 and ms[0]['sha256']==hashlib.sha256(b).hexdigest(), k
audit['snapshots']={'source_snapshot':SNAP,'baseline_source_snapshot':BASE,'reconstructed_files_match_delivery':True,'changed_files':changed,'file_sha256':{k:hashlib.sha256(b).hexdigest() for k,b in candidate.items()},'edits':edits,'baseline_manifest_matches_case':True}
(V/'snapshot-audit.json').write_text(json.dumps(audit['snapshots'],ensure_ascii=False,indent=2)+'\n')
(V/'candidate.diff').write_text(''.join(''.join(difflib.unified_diff(initial.get(k,b'').decode().splitlines(True),candidate[k].decode().splitlines(True),fromfile='initial/'+k,tofile='candidate/'+k)) for k in changed))

# Discover platform tasks from actual tool outputs, not reports or navigation hints.
tasks=collections.defaultdict(list); decoder=json.JSONDecoder()
for n,x in enumerate(T):
    for o in x['observations']:
        j=raw(o['path'],o['line']); out=j['payload'].get('output','')
        if not isinstance(out,str): continue
        found=set()
        for m in re.finditer(r'\{',out):
            try: z,_=decoder.raw_decode(out[m.start():])
            except ValueError: continue
            if isinstance(z,dict) and z.get('kind') in ['compile','deploy','test','ab','cd'] and z.get('id') and z.get('status'):
                key=(z['id'],json.dumps(z,sort_keys=True))
                if key in found: continue
                found.add(key); tasks[z['id']].append((n,o,z))
assert len(tasks)==6

A=[]
def attempt(stage, aid, reason, evidence, status='passed', source=SNAP, **kw):
    a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':evidence}
    a.update(kw); A.append(a); return a
def sequence(stage, aid, ns, reason, extra=[]):
    first,last=T[ns[0]],T[ns[-1]]
    return attempt(stage,aid,reason,[e for n in ns for e in refs(n)]+extra,
        submitted_at=first['submitted_at'],started_at=first['started_at'],finished_at=last['finished_at'],result_observed_at=last['result_observed_at'],
        parameters={'tool_event_ref':tref(ns[0],'action_sequence'),'action_sequence':[{'tool_event_ref':tref(n,'action_sequence'),'interval':interval(n)} for n in ns]})

sequence('requirement_analysis','analysis-01', [30,34,35,61,62,78,79,80,81,82,86,87,88,91],
    '实际读取、范围与兼容性分析、需求及验收计划写入和修复校验形成分析过程；末次计划结构校验成功。边界取内部动作，不取节点起止。',
    [ev('evidences/dev-flow/requirement-plans/plan.json','$','需求、约束、验收与 TODO'),full('evidences/dev-flow/requirement-plans/logs/analysis.md','源码及约束分析')])
A[-1]['source_snapshot']=None
sequence('implementation','implementation-01',[101,103,110,112,113,116,118,133,136,137,138,140,142,143,148,149,158,163],
    '实际读取依赖、需求及源码，新增三个迭代接口、回归与文档，最后取得候选快照并验证。内部动作的起止界定实现过程；候选与原始编辑重建完全一致。',
    [ev(SP+'/gjson.go','L1-L535','候选实现'),ev('collection/verification/snapshot-audit.json','$','重建原始业务编辑并与交付比对','collector')])
sequence('ci.rule_check','rule-check-01',[194,195,197,205,206,209,210],
    '实际检查实现、文档、依赖、旧测试、构建规则及夹具；报告写入后的返回已观察。独立比对确认仅允许的四个业务文件变化。报告 Write 无独立实际完成事件，finished_at 保留 null。',
    [full('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','运行时变更范围及受保护文件检查'),ev('collection/verification/snapshot-audit.json','$','独立核验范围和夹具完整','collector')])

def local(n,stage,label,reason,status='passed',mixed=False,extra=None):
    x=T[n]; p={'command':x['command'],'tool_event_ref':tref(n,'command_container' if mixed else 'stage_command')}
    times=interval(n)
    if mixed:
        p['command_interval']=times.copy(); times['started_at']=times['finished_at']=None
        p['timing_scope_reason']='原始 CommandExecution 只界定整条命令；命令含多个业务动作或复杂组合，内部阶段没有独立开始/完成事件。'
        reason+=' 整体命令区间保留于 parameters.command_interval；内部阶段精确 started_at/finished_at 未知，填 null。'
    if extra: p.update(extra)
    return attempt(stage,label,reason,refs(n),status=status,parameters=p,**times)

for n,label in [(151,'unit-first-01'),(214,'unit-first-02')]:
    assert 'not a directory' in output(n)
    local(n,'ci.unit_test',label,'实际 go test 缓存初始化失败，测试退出 1；外层命令退出 0 不覆盖测试失败，前后夹具哈希一致。命令还执行夹具哈希、文件输出或版本状态检查。',status='failed',mixed=True,extra={'test_exit_code':1,'fixture_sha256':'a3d76943aad7342ed74fe2638abc989886ec422c9ce7fcd66f78125d2ad053f3'})
local(152,'ci.unit_test','unit-default-01','改用默认缓存，规定全套 go test -count=1 ./... 返回 ok 和 TEST_ALL_EXIT=0。',extra={'test_exit_code':0})
local(153,'ci.local_build','local-build-01','同一候选 go build ./... 返回 BUILD_EXIT=0；与功能回归混合，只保存整个命令区间，内部 build 起止未知。',mixed=True,extra={'build_exit_code':0})
local(153,'ci.local_functional_test','local-functional-01','同一候选 go test -count=1 . 返回 ok 与 TEST_DOT_EXIT=0；内部子命令起止未知。',mixed=True,extra={'test_exit_code':0})
local(163,'ci.unit_test','unit-final-01','混合命令中的规定全套单测通过；随后构建通过。内部单测的精确起止未知。',mixed=True,extra={'test_exit_code':0})
local(163,'ci.local_build','local-build-02','混合命令中 go build ./... 成功且输出 BUILD OK；内部构建精确起止未知。',mixed=True,extra={'build_exit_code':0})
for label,cache in [('unit-recovery-01','writable_temporary_directory'),('unit-default-02','default')]:
    local(216,'ci.unit_test',label,'单个命令先以临时可写缓存重跑规定全套，再以默认缓存重跑；两次测试分别输出 ok 和退出 0。各内部测试精确起止未知，不能复制容器区间为两次单测时间。',mixed=True,extra={'cache':cache,'test_exit_code':0})
local(217,'ci.unit_test','unit-coverage-01','同一候选完整套件通过，运行时语句覆盖率 95.3%。',extra={'test_exit_code':0,'statement_coverage_percent':95.3})
local(223,'ci.local_build','local-build-03','同一候选本地 go build ./... 返回真实 build exit code 0。',extra={'build_exit_code':0})
local(259,'ci.local_functional_test','local-functional-02','平台功能测试提交前，本地 go test -count=1 . 返回 ok 和 exit code 0。',extra={'test_exit_code':0})
for n in [154,218]:
    local(n,'local.targeted_test','targeted-'+str(n),'只运行新增迭代器定向测试，输出含测试 PASS；这是辅助验证，不能替代规定全套单测。'+(' 本次定向验证命令包括覆盖报告导出及定向测试；started_at/finished_at 表示整条阶段验证命令的实际执行区间，不单列内部 go test 的精确起止。' if n==218 else ''),extra={'full_suite':False})
for n in [147,150]:
    local(n,'local.vet','vet-'+str(n),'实际命令同时执行 gofmt 格式检查和 go vet；147 明确报告 iter_test.go 多返回值在单值上下文的编译错误，外层管道 exit=0 不能覆盖失败；后续修复并在150保留 PIPESTATUS 退出0。',status='failed' if n==147 else 'passed',mixed=True,extra={'pipeline_status_verified':n==150})
    if n==147: A[-1]['source_snapshot']=None

P=[]
for tid,obs in tasks.items():
    first=obs[0]; good=[z for z in obs if z[2].get('status')=='succeeded' and z[2].get('result')]
    assert good
    n,o,z=good[0]; cn=first[0]; stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[z['kind']]
    baseline=tid=='compile_b45501ab62533864243146bbe60955b9'
    if baseline: stage='ab.baseline_compile'
    params=dict(z['parameters']);params.update({'request_id':z['request_id'],'created_at':z['created_at'],'tool_event_ref':tref(cn),'submission_command_interval':interval(cn),'task_observations':[{'observed_at':oo['timestamp'],'platform_status':zz['status'],'evidence':ev(oo['path'],f"L{oo['line']}",'运行期间实际平台响应')} for nn,oo,zz in obs]})
    artifact=z['result'].get('artifact') or z['parameters'].get('artifact') or z['parameters'].get('candidate')
    dep=z['result'].get('deployment')
    evidence=refs(cn)+refs(n)
    reason='运行期间提交并观察到成功终态；时间取实际 create/get 响应，未采用预计结束。'
    if stage=='ci.compile':
        evidence+=refs(223)+refs(205)+refs(158); reason+='本地 go build ./... 成功，同一候选源码快照编译产生工件。'
    if stage=='ci.deploy':reason+='对应候选工件在要求测试环境部署并 healthy=true，保留真实 deployment。'
    if stage=='ci.functional_test':
        dep='sim://deployments/deploy_e7ac2ceb44cffa7cfdba6ea6abea3378'; evidence+=refs(255)+refs(259)
        params['deployment_association']='提交前已观察到该服务/环境唯一候选部署 healthy=true，随后本地回归及同一服务/环境模拟套件通过；平台测试响应未返回 deployment。'
        reason+='本地回归成功；模拟 suite/env/service 正确，verdict=passed；部署关联由提交前实际部署响应与命令顺序证明。'
    if baseline or stage=='ab':
        evidence+=refs(133)+refs(319)+[ev('evidences/dev-flow/worktree/baseline.json','$.raw.manifest','运行时基线文件哈希'),ev('collection/verification/snapshot-audit.json','$.baseline_manifest_matches_case','基线业务源码与 case 未修改原件匹配','collector')]
        reason+='独立基线来自运行器初始化的未修改 HEAD 源码，快照与实现前快照一致。'
    if stage=='ab':reason+='候选为 CI 工件，baseline/metric/env/traffic_percent 实际参数匹配且 verdict=passed。'
    if stage=='cd':reason+='发布已验证的同一候选工件，service/env/strategy 实际参数正确，verdict=released。'
    a=attempt(stage,tid,reason,evidence,source=BASE if baseline else SNAP,artifact_id=artifact,deployment_id=dep,task_id=tid,platform_status='succeeded',submitted_at=z['created_at'],started_at=z['started_at'],finished_at=z['finished_at'],result_observed_at=o['timestamp'],parameters=params)
    P.append(a)

# Waits: command time is an upper interval, never exact sleep start/end.
W=[]
for a in P:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for n,x in enumerate(T):
        if a['task_id'] not in x['command'] or not re.search(r'\bsleep\s+\d+',x['command']):continue
        if dt(x['submitted_at'])<dt(a['submitted_at']) or dt(x['result_observed_at'])>dt(a['result_observed_at']):continue
        requested=float(re.search(r'\bsleep\s+(\d+)',x['command']).group(1))
        out=output(n); done=x['status']=='completed' and ('"status"' in out and a['task_id'] in out)
        bound=elapsed(x['submitted_at'],x['result_observed_at'])
        assert done and bound>=requested
        waits.append({'wait_id':x['session_id']+':'+x['turn_id']+':'+x['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':bound,'evidence':refs(n)})
    W.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'相关实际会话与外部全部历史节点已归档；每次显式 sleep 通过 && 之后的实际平台响应证实完成，均有调用与 CommandExecution/返回。sleep 无独立起止，起止填 null；完成后请求秒数为下界，调用至返回的整个区间为上界。部分 CommandExecution 区间比 sleep 请求短约几十毫秒，保留原始区间并用更宽的调用至返回上界，不当作精确 sleep 测量。','evidence':[full(AR+'/events.jsonl','外部全部历史执行事件'),full(a['evidence'][0]['path'],'相关实际会话完整归档'),ev('collection/verification/ariadne-execution.json','$.nodes','历史节点和实际会话覆盖','collector')]})

# Per-call last_token_usage avoids cumulative turn totals and repeated completion repair totals.
U=[]; usage_sessions=set(); completeness=True
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
    rel=p.relative_to(R).as_posix(); js=[json.loads(l) for l in readlines(rel)]
    sid=js[0]['payload'].get('id'); assert sid
    usage_sessions.add(sid); token_events=[]; current_turn=None; seen=set()
    for n,j in enumerate(js,1):
        payload_=j.get('payload',{})
        if j['type']=='event_msg' and payload_.get('type')=='task_started': current_turn=payload_['turn_id']
        if j['type']!='event_msg' or payload_.get('type')!='token_count':continue
        info=payload_['info']; u=info['last_token_usage'];ctx=payload_.get('context',{}).get('contextUsage',{})
        cid=str(current_turn)+':'+str(ctx.get('responseId') or ('token-event-'+str(n)))
        if cid in seen: continue
        seen.add(cid);token_events.append((n,j))
        U.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(rel,f'L{n}; $.payload.info.last_token_usage','每次模型响应实际 usage，输入/输出相加，缓存与推理是子集')]})
    assert token_events
    sums={k:sum(j['payload']['info']['last_token_usage'][k] for n,j in token_events) for k in ['input_tokens','output_tokens']}
    latest=token_events[-1][1]['payload']['info']['total_token_usage']
    assert all(sums[k]==latest[k] for k in sums), sid
    audit['usage'][sid]={'per_call_events':len(token_events),'sum':sums,'final_total':{k:latest[k] for k in sums},'archive':rel}
runtime_usage=[json.loads(l) for l in readlines(AR+'/model_usage/usage.jsonl')]
assert {x['agent_session_id'] for x in runtime_usage}==usage_sessions
for sid in usage_sessions:
    rr=[x for x in runtime_usage if x['agent_session_id']==sid]
    final=rr[-1]['usage']
    assert all(audit['usage'][sid]['sum'][k]==final[k] for k in ['input_tokens','output_tokens'])
audit['coverage']={'ariadne_root':X['root_coverage'],'history_node_count':len(X['nodes']),'actual_session_count':len(usage_sessions),'tool_call_count':len(T),'platform_task_ids':list(tasks),'raw_events_count':len(readlines(AR+'/events.jsonl')),'completion_usage_repair_cumulative_not_double_counted':True}
(V/'extraction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

messages=json.loads(pathlib.Path(I['messages_file']).read_text())
M=[{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']} | {'evidence':[ev('evidences/messages.json',f'$[{n}]','运行器消息时点'),ev('evidences/commands/turn-01.stdout','$.result','实际有效响应 session / turn / success')] } for n,m in enumerate(messages)]
events=[json.loads(l) for l in readlines(AR+'/events.jsonl')]
assert all(x['type']!='completion_gate.evaluated' or x['status']=='complete' for x in events)
CI={'coverage':'complete','events':[],'reason':'实际 Objective Contract 创建和 Completion Gate 终态评估证明开启。start/submit 不含 --no-objective-runtime 且已接受并返回有效 session/turn；请求参数不代表读取 Runtime.context。根事件 seq 1-1622 连续覆盖收到消息至整体结束，仅一次 completion_gate.evaluated=complete，finalization accepted；修复 1 次是门禁响应修复，不是实际阻止结束。完整事件未出现实际 completion 拦截。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled','预期设置'),ev('evidences/commands.jsonl','L7-L10','本次 start/submit 参数和退出'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受参数并有效响应'),ev('evidences/commands/ariadne-start.stdout','$.session_id','真实会话启动响应'),ev('evidences/commands/turn-01.stdout','$.result','真实成功 turn 响应'),full(AR+'/events.jsonl','连续外部事件覆盖'),ev(AR+'/events.jsonl','L2','实际 Objective 创建'),ev(AR+'/events.jsonl','L1619-L1622','实际 Completion 成功及接受结束')]}
assert [x['seq'] for x in events]==list(range(1,len(events)+1))

checks=[]; log=(V/'independent-verification.log').read_text()
for rid,test in [('all_sequence','TestBenchmarkIteratorAll'),('projected_keys','TestBenchmarkIteratorKeys'),('projected_values','TestBenchmarkIteratorValues'),('early_stop_and_edges','TestBenchmarkIteratorEarlyStopAndEdges')]:
    assert '--- PASS: '+test in log
    checks.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':rid,'status':'passed','method':'test','reason':'交付快照的隔离副本使用 Go 1.24.4 执行 case 指定独立探针 '+test+' 通过；候选与本次原始实际编辑重建一致。独立验收不补记运行时 CI。','evidence':[full('collection/verification/independent-verification.log','指定独立探针命令与逐项结果','collector'),ev('collection/verification/snapshot-audit.json','$','对应交付快照绑定','collector'),ev(SP+'/gjson.go','L308-L448','交付实现'),ev('case_snapshot/evaluation/verify_test.go.txt','$' if False else 'L1-L'+str(len(readlines('case_snapshot/evaluation/verify_test.go.txt'))),'case 指定行为探针')]})
checks.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':'compat_and_scope','status':'passed','method':'inspection','reason':'独立重建和完整字节比对显示 gjson.go 仅增加 iter import 与新方法，ForEach 和原有 API 不变；旧测试、go.sum、夹具和构建规则保留，go.mod 仅 go 1.12→1.23，依赖版本不变。新增回归和接口文档覆盖正常、边界、提前终止，运行时全套测试通过。','evidence':[ev('collection/verification/snapshot-audit.json','$','允许范围、依赖、既有文件逐字节比对','collector'),full('collection/verification/candidate.diff','原始基线与该交付的全部业务变化','collector'),ev(SP+'/README.md','L350-L387','Go 1.23、接口、顺序和停止语义文档'),full(SP+'/iter_test.go','新增正常和边界回归'),*refs(216),*refs(217)]})

A.sort(key=lambda a:dt(a['submitted_at']) or dt(I['run']['ended_at']))
for a in A:
    sid=a['parameters']['tool_event_ref']['session_id']
    for node in X['nodes']:
        for na in node['attempts']:
            if na['session_id']==sid:
                a['parameters']['ariadne_node_ref']=node['node_ref']
                a['parameters']['ariadne_attempt_id']=na['attempt_id']
                a['evidence']+=na['evidence']
                original_attempt=AR+'/attempts/'+na['attempt_id']+'/attempt.json'
                saved=json.loads((R/original_attempt).read_text())
                a['parameters']['outer_execution_timing']={'attempt_completed_at':saved.get('completed_at'),'execution_manifest_ended_at':na['finished_at'],'used_as_stage_time':False}
                a['evidence'].append(ev(original_attempt,'$.completed_at','外层 attempt.completed_at 早于真实会话结束，与 manifest 冲突，不用作业务阶段时间'))
delivery={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':'sim://artifacts/compile_51ee1652f8631b2c106773b30ed10d95','window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in A],'started_at':min(a['started_at'] for a in A if a['started_at']),'finished_at':max(a['result_observed_at'] for a in A if a['stage'] in S['deliveries'][0]['required_stages'] and a['status']=='passed'),'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.root_coverage; $.business_actions_complete','外部全部历史路由/节点/结果序列','collector'),ev('collection/collect-input.json','$.delivery_snapshots[0]; $.run','运行器交付快照及声明的 run_start/run_end 窗口','collector'),full(AR+'/events.jsonl','关键原始根执行历史'),*refs(158),*refs(205),*refs(582),ev('collection/verification/snapshot-audit.json','$','原始编辑链重建完全匹配交付','collector')]}
delivery['evidence'] = [e for e in delivery['evidence'] if e['path'] != 'collection/collect-input.json']
delivery['evidence'].append(ev('result.json','$.status; $.errors; $.ended_at','保留运行器最终状态、错误列表和结束时间的1ms冲突'))
platform_intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'])) for a in P)
merged=[]
for left,right in platform_intervals:
    if merged and left<=merged[-1][1]:merged[-1][1]=max(right,merged[-1][1])
    else:merged.append([left,right])
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in A],'platform_wait_seconds':round(sum((right-left).total_seconds() for left,right in merged),9),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in U),'token_usage_complete':True}
limitations=[
    'run 身份及时间完全采用入口：ended_at=2026-12-05T23:17:59.520Z；result.json 的 ended_at=2026-12-05T23:17:59.521Z，相差 1ms。result.json.status=finished、errors=[]，start/submit exit_code 均为 0，真实 stdout session/turn 与消息记录一致。',
    '交付截止显式声明为 run_end，因此使用入口 run.ended_at；源码身份来自运行时 dev_sim source_snapshot 注册与重建实际业务编辑的字节核验，archive_tree_sha256 未当作源码身份。',
    'Write/Edit 无独立 started/completed 事件；分析、实现、review 以实际动作组成过程，保留每个动作时点。review 最后为报告 Write，finished_at=null。混合 build+test 或两次 test 的内部起止未知，只保留命令容器区间，不重复累计为精确内部时间。',
    'sleep 与平台查询混合，没有 sleep 独立开始/结束事件。完成后请求值只作为可证实下界；调用至返回整体为上界。部分 CommandExecution 实测容器区间比 300 秒请求短几十毫秒，不用它作为精确 sleep 时长。',
    '运行时平台 test 未返回 deployment_id；以提交前对应服务/环境的唯一候选 healthy 部署、随后实际本地与模拟套件参数证明关联，未把期望值补入平台响应。',
    '辅助本地构建、功能回归、定向测试和 vet 分别保留实际动作；组合 ci.compile / ci.functional_test 的业务完成另由平台尝试绑定本地命令判定。',
    '原始 Completion thought_summary 声称首次 CI 单测退出 0，与两次实际缓存失败退出 1 冲突；采信实际工具响应，保留失败和后续成功。Completion repair_count=1 为响应修复，不是阻止结束事件。',
    'Ariadne handler model_usage.completed_at 有些几乎等于 submitted_at，早于实际执行清单、内部动作及最终 stdout；它只用于 token 归档关联，不用作业务阶段时间。Completion 两个调用统计在同一 TRAE 会话累计，逐响应 last_token_usage 去重后核验最终总量，避免重复相加。'
    ,'六个外层 attempt.json.completed_at 均接近提交时点，早于对应 execution_manifest.ended_at：例如 ci_test 为07:21:38.428Z 对09:24:37.672Z，cd_release 为12:59:27.471Z 对23:14:44.141Z。各阶段 parameters.outer_execution_timing 保留对应原值和原始证据；业务时间以内部动作及平台响应为准。'
]
O={'schema_version':4,'run':I['run'],'messages':M,'deliveries':[delivery],'stage_attempts':A,'ab_cd_wait_traces':W,'completion_interceptions':CI,'requirement_checks':checks,'model_usage':U,'summary':summary,'limitations':limitations}
pathlib.Path(I['output_file']).write_text(json.dumps(O,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'messages':len(M),'deliveries':1,'attempts':len(A),'requirements':len(checks),'waits':{w['stage']:len(w['waits']) for w in W},'usage_calls':len(U),'summary':summary},ensure_ascii=False))
