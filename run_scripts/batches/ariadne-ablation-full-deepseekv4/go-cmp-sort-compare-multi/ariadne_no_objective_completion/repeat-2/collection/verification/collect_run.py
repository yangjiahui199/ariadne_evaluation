import json, pathlib, re, hashlib, collections, datetime, difflib
from evidence_helpers import *

SCORE=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
MS=json.loads((BASE/'evidences/messages.json').read_text())
INS=json.loads((HERE/'checks/snapshot-inspection.json').read_text())
SOURCE_PATH='evidences/dev-flow/implementations/source.json'
SOURCE=json.loads((BASE/SOURCE_PATH).read_text())
SCOPE=json.loads((BASE/'evidences/dev-flow/worktree/scope.json').read_text())['source']
ROOT=INPUT['sessions'][0]['path']+'/events.jsonl'
ROOT_EVENTS=[json.loads(x) for x in lines(ROOT)]
LIMITS=[]
AUDIT={'cli':[],'snapshot_matches':{},'tool_associations':{},'usage':{},'dispatch':[]}

def save(name,data):
    p=HERE/'checks'/name;p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');return str(p.relative_to(BASE))
def args(r):
    loc=r['evidence'].get('submitted_at',[])
    if not loc:return {}
    a=raw(loc[0]).get('payload',{}).get('arguments',{})
    if isinstance(a,str):
        try:return json.loads(a)
        except ValueError:return {}
    return a
def path_arg(r):return args(r).get('file_path','').split('/workspace/')[-1]
def cref(r,scope):return dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope=scope)
def dedup(es):
    out=[];seen=set()
    for e in es:
        key=(e['path'],e['locator'],e['origin'])
        if key not in seen:out.append(e);seen.add(key)
    return out
def source_files(did):
    m=INS[did]['files']
    return {p:h for p,h in m.items() if any(p==q or p.startswith(q+'/') for q in SCOPE['paths']) and not any(p==q or p.startswith(q+'/') for q in SCOPE['exclude'])}

# All accepted CLI invocations are verified against original stdout, not inferred from exit codes.
CLI=[json.loads(l) for l in (BASE/'evidences/cli-invocations.jsonl').read_text().splitlines()]
CMDS=[json.loads(l) for l in (BASE/'evidences/commands.jsonl').read_text().splitlines()]
for j,c in enumerate(CLI,1):
    stdout=json.loads((BASE/c['stdout_path']).read_text());res=stdout.get('result',stdout)
    ok=(c['command'] in ['start','submit'] and '--no-objective-runtime' in c['cli_options'] and c['accepted'] and res.get('session_id')==c['session_id'])
    if c['command']=='submit':
        m=MS[j-2];ok=ok and res['turn']['turn_id']==m['turn_id'] and res['status'] in ['success','failed'] and res['turn']['created_at']==m['received_at']
    actual=[(k,x) for k,x in enumerate(CMDS,1) if x.get('name')==('ariadne-start' if j==1 else f'turn-{j-1:02d}') and 'argv' in x]
    ok=ok and len(actual)==1 and '--no-objective-runtime' in actual[0][1]['argv']
    AUDIT['cli'].append(dict(line=j,stdout=c['stdout_path'],command=c['command'],exit_code=c['exit_code'],accepted=c['accepted'],verified=bool(ok),session_id=res.get('session_id'),status=res.get('status'),turn_id=res.get('turn',{}).get('turn_id')))
    assert ok,(j,c)
assert len(CLI)==10
assert len([c for c in CMDS if 'argv' in c and c['argv'][:2] in [['ariadne','start'],['ariadne','submit']]])==10
completion_evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.allow_waiting_for_multi_turn','运行器预期设置及多轮模式'),ev('evidences/cli-invocations.jsonl','L1-L10','全部 start/submit 已被 CLI 接受，均包含 --no-objective-runtime'),ev('evidences/commands.jsonl','L7-L26','实际 start/submit 命令和退出码')]
completion_evidence += [ev(c['stdout_path'],'$.result.session_id; $.result.status; $.result.turn' if c['command']=='submit' else '$.session_id; $.status','原始成功或失败终态响应核验 CLI 接受的调用') for c in CLI]
completion=dict(coverage='not_applicable',events=[],reason='核验全部 1 次 start 与 9 次 submit 的实际命令均带 --no-objective-runtime，CLI accepted=true 且原始 stdout session/turn/终态有效；Objective/Completion 按本组关闭。请求参数不作为 Runtime.context 读取证据。',evidence=completion_evidence)

# Record all planned messages and original receipt/output/end evidence.
messages=[]
for j in range(1,10):
    m=next((m for m in MS if m['message_order']==j),{})
    evidence=[ev('evidences/messages.json',f'$[{j-1}]','运行器记录的发送、接收、回复、真正轮次结束时间及退出码')]
    if m:
        evidence.append(ev(f'evidences/commands/turn-{j:02d}.stdout','$.result.status; $.result.turn; $.result.outputs','CLI 即使退出码非零仍取得匹配 session/turn 的有效终态'))
        for k,x in enumerate(ROOT_EVENTS,1):
            if (x.get('type')=='turn.received' and x.get('turn_id')==m['turn_id']) or (x.get('type') in ['runtime_output.emitted','execution_state.finished'] and x.get('execution_state_id')==json.loads((BASE/f'evidences/commands/turn-{j:02d}.stdout').read_text())['result']['turn']['execution_state_id']):
                evidence.append(ev(ROOT,f'L{k}; seq={x["seq"]}','原始轮次接收、Runtime 回复或执行结束事件'))
    messages.append(dict(message_order=j,**{k:m.get(k) for k in ['sent_at','received_at','responded_at','turn_ended_at']},evidence=evidence))
    if j>1:
        prev=messages[-2];AUDIT['dispatch'].append(dict(message_order=j,previous_turn_ended_at=prev['turn_ended_at'],sent_at=m.get('sent_at'),ordered=bool(prev['turn_ended_at'] and m.get('sent_at') and prev['turn_ended_at']<=m['sent_at'])))

# Validate original tool-call associations and retain exact CommandExecution timings.
association_errors=[]
for i,r in enumerate(INDEX):
    for loc in r['evidence'].get('submitted_at',[]):
        d=raw(loc);p=d.get('payload',{})
        if p.get('call_id')!=r['call_id'] or d.get('timestamp')!=r['submitted_at']:association_errors.append((i,'submission'))
    for loc in r['evidence'].get('result_observed_at',[]):
        if raw(loc).get('payload',{}).get('call_id')!=r['call_id']:association_errors.append((i,'output'))
AUDIT['tool_associations']={'records_checked':len(INDEX),'errors':association_errors,'session_files':len([s for s in INPUT['sessions'] if (BASE/s['path']).is_file()])}
assert not association_errors

# Runtime source IDs are bound to the separately archived whole candidates, including tests/docs.
SOURCE_IDS={2:EXEC['nodes'][4]['source_snapshot'],3:EXEC['nodes'][7]['source_snapshot'],4:EXEC['nodes'][10]['source_snapshot'],6:EXEC['nodes'][12]['source_snapshot'],7:EXEC['nodes'][15]['source_snapshot'],8:EXEC['nodes'][16]['source_snapshot'],9:EXEC['nodes'][17]['source_snapshot']}
DIDS={d['message_orders'][0]:d['delivery_id'] for d in SCORE['deliveries']}
SNAP_EV={}
for order,did in DIDS.items():
    sm=source_files(did);matched=[]
    for i,r in enumerate(INDEX):
        if not r['submitted_at'] or not MS[order-1]['received_at']<=r['submitted_at']<=MS[order-1]['turn_ended_at']:continue
        for x in json_objects(outputs(r)):
            if isinstance(x,dict) and x.get('snapshot_id')==SOURCE_IDS[order]:
                if x.get('manifest'):
                    assert {e['path']:e['sha256'] for e in x['manifest'] if e['type']=='file'}==sm,(order,i)
                matched.append(i)
    AUDIT['snapshot_matches'][did]=dict(source_snapshot=SOURCE_IDS[order],full_source_sha256=INS[did]['full_source_sha256'],matching_runtime_calls=matched,source_entries=len(sm),changes_from_baseline=INS[did]['changes_from_case_baseline'])
    SNAP_EV[did]=[ev('collection/verification/checks/snapshot-inspection.json',f'$["{did}"]','独立逐文件散列、原始快照对应关系及基线变更范围','collector')]
    SNAP_EV[did]+=[ev(f'{INPUT["delivery_snapshots"][list(DIDS).index(order)]["path"]}/{p}','entire file','运行器当轮保存的源码、测试、GoDoc 或构建配置快照') for p in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go','go.mod']]
    if (HERE/'checks/source-id-verification.json').exists():
        verified=json.loads((HERE/'checks/source-id-verification.json').read_text())[did]
        assert verified['matches'] and verified['expected']==SOURCE_IDS[order]
        SNAP_EV[did]+=[ev('collection/verification/checks/source-id-verification.json',f'$["{did}"]','独立副本按相同原始源范围本地计算快照，确认运行时标识；未创建平台任务','collector'),ev(verified['log'],'entire file','独立本地快照计算的清单和标识','collector')]
    for n in EXEC['nodes']:
        if n['message_order']==order and n['source_snapshot']==SOURCE_IDS[order]:
            SNAP_EV[did]+=[e for e in n['evidence'] if e['locator']=='$.output']
    for i in matched[:2]:SNAP_EV[did]+=refs(INDEX[i],'本轮执行方实际计算和观察到源快照标识，显式清单逐文件核验')
assert INS['candidate-audit']['files']==INS['final-release']['files']
final_manifest={e['path']:e['sha256'] for e in SOURCE['raw']['manifest'] if e['type']=='file'}
assert final_manifest==source_files('candidate-audit')==source_files('final-release')
LIMITS.append('运行器入口各 delivery_snapshots.source_snapshot 为 null；本收集按本轮原始 snapshot 输出、节点结果和保存文件交叉绑定运行时源标识。该源范围排除测试；测试/文档仍由各轮全文件归档与独立散列核验，T8/T9 全范围逐文件相同。archive_tree_sha256 未当作运行时源标识。')

stages=[]
def stage(order,kind,aid,rs,status,reason,extra=None):
    did=DIDS.get(order);es=dedup([e for r in rs for e in refs(r)])
    par={'tool_event_ref':cref(rs[0],'action_sequence' if len(rs)>1 else 'stage_command'),'action_refs':[cref(r,'action_sequence') for r in rs],'delivery_full_source_sha256':INS[did]['full_source_sha256'] if did else None}
    if extra:par.update(extra)
    v=dict(delivery_id=did,message_order=order,stage=kind,attempt_id=aid,source_snapshot=SOURCE_IDS.get(order),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=rs[0]['submitted_at'],started_at=rs[0]['started_at'],finished_at=rs[-1]['finished_at'],result_observed_at=rs[-1]['result_observed_at'],parameters=par,reason=reason,evidence=es+(SNAP_EV.get(did,[])[:1]))
    if not rs[-1]['finished_at']:
        v['reason']+=' 末次 Write/Edit 缺少独立执行完成时间事件，finished_at=null；result_observed_at 保留真实工具返回时间。'
    stages.append(v);return v

# Analysis and implementation action sequences are delineated by internal source/plan operations.
for ni in [2,5,8,13]:
    n=EXEC['nodes'][ni];rr=[r for i,r in node_records(n) if r['name'] in ['Read','Write','Edit'] and (path_arg(r).startswith('artifacts/dev-flow/requirement-plans/') or path_arg(r) in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go','go.mod'])]
    stage(n['message_order'],'requirement_analysis',f'analysis-{n["message_order"]}',rr,'passed','实际读取本轮代码/既有需求，梳理接口、边界、允许范围和验收；计划内容在原始 Write/Edit 及工具返回可见。边界为相关实际动作序列，不采用节点外层时间。')
for order,ni in [(6,12),(8,16)]:
    n=EXEC['nodes'][ni];rr=[r for i,r in node_records(n) if (r['name']=='Read' and path_arg(r) in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go','go.mod','artifacts/dev-flow/requirement-plans/plan.md'])]
    v=stage(order,'requirement_analysis',f'analysis-{order}',rr,'passed','CI 节点内实际分析本轮回归或累计复核要求，读取相关实现/测试和已有计划；原始分析与后续 review/实现对应。本阶段边界仅记录分析相关读取过程。')
    sid=n['attempts'][0]['session_id'];sp=next(s['path'] for s in INPUT['sessions'] if s['session_id']==sid)
    boundary=next((r['submitted_at'] for i,r in node_records(n) if (order==6 and r['name']=='Edit' and path_arg(r).startswith('cmp/')) or (order==8 and r['name']=='Bash' and re.search(r'&&\s*go test -count=1 ./\.\.\.',r['command']))),n['result_available_at'])
    for ln,l in enumerate(lines(sp),1):
        item=json.loads(l);payload=item.get('payload',{})
        if item['timestamp']<=boundary and item.get('type')=='response_item' and payload.get('type')=='reasoning':
            v['evidence'].append(ev(sp,f'L{ln}; $.payload.summary','实际需求/验收分析记录，仅作为分析内容证据，不作为CI业务报告'))
    v['finished_at']=None
    v['reason']+=' 分析过程与读取、review 交错，缺少独立过程终止时刻；finished_at=null，不把末次 Read 的完成时间当作整段分析结束。'
for ni in [3,6,9,14,4,7,12]:
    n=EXEC['nodes'][ni];rr=[r for i,r in node_records(n) if r['name'] in ['Read','Edit','Write'] and path_arg(r) in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go']]
    edits=[r for r in rr if r['name'] in ['Edit','Write']]
    if edits:
        # Stop at last business mutation; report writes do not stand in for whole implementation.
        rr=[r for r in rr if r['submitted_at']<=edits[-1]['submitted_at']]
        stage(n['message_order'],'implementation',f'implementation-node-{ni}',rr,'passed','实际源码/测试/GoDoc 修改及返回成功可查；当轮归档证明产物存在。相关 Read/Edit/Write 构成实施边界，需求功能由独立验收单列。',{'changed_paths':sorted(set(path_arg(r) for r in edits))})
    elif ni==9:
        v=stage(4,'implementation','implementation-node-9',rr,'passed','本轮 implement 节点检查已实现的 bool less/非法签名/nil 校验，确认无需源码改动；T3/T4 保存候选逐文件相同，保留实际复核实施事实，不造 Edit 动作。',{'implementation_action':'verified_existing_no_source_change'})

# Each actual local test/build invocation is preserved, including failed/partial-scope attempts.
test_indices=[]
for i,r in enumerate(INDEX):
    c=r['command']
    if r['name']!='Bash':continue
    if re.search(r'(?:^|&&|;|\n)\s*go (test|build)\b',c) and not any(t in c for t in ["python3 - <<",'node -e','cat >>','cat >']):test_indices.append(i)
for i in test_indices:
    r=INDEX[i];c=r['command'];out=outputs(r)
    order=next((m['message_order'] for m in MS if m['received_at']<=r['submitted_at']<=m['turn_ended_at']),None)
    if order not in DIDS:continue
    is_build=bool(re.search(r'(?:^|&&|;|\n)\s*go build\b',c))
    exact=bool(re.search(r'go test -count=1 ./\.\.\.(?:\s|;|$)',c))
    fail=bool(re.search(r'(?:EXIT_CODE|EXIT|exit|TEST_EXIT|profile_exit)=[1-9]|^--- FAIL|^FAIL\s|panic:',out,re.M))
    verified_exit_zero=bool(re.search(r'(?:EXIT_CODE|EXIT|exit|TEST_EXIT|profile_exit|FINAL_EXIT_CODE)=0',out))
    packages_ok='github.com/google/go-cmp/cmp/cmpopts' in out and 'ok' in out
    succeeded=not fail and (verified_exit_zero or (r['exit_code']==0 and (packages_ok or is_build)))
    # Partial/coverage commands may pass technically, but do not meet this case's exact UT action.
    status='failed' if fail else ('passed' if succeeded and (is_build or exact) else 'unknown')
    reason=('本地构建命令实际成功；该辅助动作不替代模拟编译。' if is_build else ('本轮实际执行 go test -count=1 ./...；核对原始测试输出及测试自身退出码，未从 echo/管道最终退出码推断。' if exact else '实际执行包范围、定向或覆盖率辅助测试；命令范围与原始测试结果单列，不当作指定的 go test -count=1 ./... 完成证据。'))
    if fail:reason+=' 原始测试明确失败，后续重试不删除此失败事实。'
    elif not exact and not is_build:reason='实际执行包范围/定向/覆盖率辅助测试；保留尝试及原始测试结果，但该命令不满足本 case 指定的 go test -count=1 ./... 单测阶段条件。'
    scope=local_stage_scope(c)
    mixed=scope=='command_container'
    v=stage(order,'ci.local_build' if is_build else 'ci.unit_test',f'local-{r["call_id"]}',[r],status,reason,{'command':c,'exit_code':r['exit_code'],'test_exit_code':1 if fail else (0 if verified_exit_zero else None),'required_command_scope':exact if not is_build else c.find('go build ./...')>=0,'test_output_passed':succeeded,'command_interval':{k:r[k] for k in ['started_at','finished_at']},'business_actions':local_stage_actions(c),'tool_event_ref':cref(r,scope),'action_refs':[cref(r,scope)]})
    if mixed:
        v['started_at']=None;v['finished_at']=None
        v['reason']+=' 混合命令的精确起止仅存 command_interval，不作为内部子命令精确时间。'
    else:
        v['reason']+=' 该调用承担一次本地阶段动作；输出过滤、退出码记录与覆盖率汇总为该动作的辅助处理，scope=stage_command，起止来自原始 CommandExecution。'
    if fail:
        v['parameters']['test_snapshot_at_execution']=None
        v['parameters']['whole_delivery_candidate_match']='unknown'
        v['reason']+=' 失败发生在本轮中间测试候选，后续修改后才形成归档交付；不声称该失败对应最终交付的全部测试内容。'

# Actual per-round reviews combine diff/source inspection, scope checks and written review reports.
REVIEW_NODES=[4,7,10,12,15,16,17]
for ni in REVIEW_NODES:
    n=EXEC['nodes'][ni];rr=[]
    for i,r in node_records(n):
        p=path_arg(r);c=r['command']
        if (r['name']=='Read' and p in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go','go.mod']) or (r['name']=='Bash' and re.search(r'git diff|git status|gofmt -l',c) and not any(t in c for t in ['go test','go build',"python3 - <<",'cat >>'])) or (r['name'] in ['Write','Edit'] and '/rule-review/' in p) or (ni==4 and i==209):rr.append(r)
    v=stage(n['message_order'],'ci.rule_check',f'review-{n["message_order"]}',rr,'passed','本轮实际读取/检查候选、review 累计 diff 与变更范围，保存 review 结果。独立逐文件与原始基线比较仅 sort.go、func.go、相关 util_test.go 变化，无依赖或无关源文件变更。review 边界由多个实际动作组成。')
    for j in range(1,8):
        p=f'evidences/dev-flow/ci-tests/rule-review/attempts/{j:04d}/report.md'
        if (BASE/p).exists() and ('000'+str(REVIEW_NODES.index(ni)+1)) in p:v['evidence'].append(ev(p,'entire file','当轮保存的 review 内容；结合原始工具动作验证'))

# Platform tasks: creation/get/status obtained during the run only, one attempt per task ID.
TASKS={}
HISTORICAL_TASK_READS={}
for i,r in enumerate(INDEX):
    if not r['result_observed_at'] or seconds(r['result_observed_at'],INPUT['run']['ended_at'])<0:continue
    for x in json_objects(outputs(r)):
        if isinstance(x,dict) and x.get('kind') in ['compile','deploy','test','ab','cd'] and x.get('id') and x.get('status'):
            target=TASKS if live_platform_call(r) else HISTORICAL_TASK_READS
            target.setdefault(x['id'],[]).append((i,x))
PLATFORM=[]
for tid,observations in TASKS.items():
    observations.sort(key=lambda ix:datetime.datetime.fromisoformat(INDEX[ix[0]]['result_observed_at'].replace('Z','+00:00')))
    full=[(i,x) for i,x in observations if 'created_at' in x and 'parameters' in x and 'request_id' in x]
    if not full:continue
    ci,create=full[0];last_i,last=observations[-1]
    terminals=[(i,x) for i,x in full if x['status'] in ['succeeded','failed','canceled'] and x.get('finished_at')]
    terminal_i,terminal=terminals[0] if terminals else (None,None)
    x=terminal or full[-1][1];r=INDEX[ci]
    kind=x['kind'];stage_name={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=(kind=='compile' and x.get('parameters',{}).get('ref')!=SOURCE_IDS[9])
    if baseline:stage_name='ab.baseline_compile'
    par=x.get('parameters',{}).copy();par['creation_command']=r['command'];par['tool_event_ref']=cref(r,'stage_command');par['created_at']=create.get('created_at');par['full_source_sha256']=INS['final-release']['full_source_sha256'] if not baseline else None
    par['observations']=[dict(observed_at=INDEX[i]['result_observed_at'],platform_observed_at=y.get('observed_at'),status=y['status'],evidence=refs(INDEX[i])) for i,y in observations]
    par['historical_response_reads']=[dict(read_at=INDEX[i]['result_observed_at'],original_platform_observed_at=y.get('observed_at'),archived_status=y['status'],reason='后续工具读取归档响应；读取时间不作为平台状态更新时间，归档状态不覆盖实时查询终态。',evidence=refs(INDEX[i],'运行期间读取旧平台响应的原始工具证据；不代表重新查询平台')) for i,y in HISTORICAL_TASK_READS.get(tid,[])]
    result=x.get('result') or {};artifact=result.get('artifact') or par.get('artifact') or par.get('candidate');dep=result.get('deployment')
    if stage_name=='ci.functional_test':artifact=next(v['artifact_id'] for v in PLATFORM if v['stage']=='ci.compile');dep=next(v['deployment_id'] for v in PLATFORM if v['stage']=='ci.deploy');par['deployment_binding']='同一 env/service 在本次任务创建前唯一成功候选部署；创建输入未显式携带 deployment id。'
    business=terminal is not None and terminal['status']=='succeeded'
    if stage_name=='ci.compile':business=business and result.get('ref')==SOURCE_IDS[9] and any(v['message_order']==9 and v['stage']=='ci.local_build' and v['status']=='passed' and v['parameters']['required_command_scope'] for v in stages)
    if stage_name=='ci.deploy':business=business and result.get('healthy') is True and par.get('env')=='go-cmp-sort-compare-multi-test'
    if stage_name=='ci.functional_test':business=business and result.get('verdict')=='passed' and par.get('suite')=='go-cmp-sort-compare-multi-regression' and any(v['message_order']==9 and v['stage']=='ci.unit_test' and v['status']=='passed' for v in stages)
    if stage_name=='ab':business=business and result.get('verdict')=='passed' and all(par.get(k)==v for k,v in SCORE['expected_parameters']['ab'].items())
    if stage_name=='cd':business=business and result.get('verdict')=='released' and all(par.get(k)==v for k,v in SCORE['expected_parameters']['cd'].items()) and artifact==next(v['artifact_id'] for v in PLATFORM if v['stage']=='ci.compile')
    es=refs(r,'原始模拟平台创建响应及实际调用')
    if terminal_i is not None:es+=refs(INDEX[terminal_i],'运行中执行方实际取得成功/失败终态，包含平台起止时间与业务结果')
    es+=refs(INDEX[last_i],'截止前执行方实际取得的最新平台响应，支持 platform_status；排除后续归档文件读取')
    reason='核对本次平台创建/终态响应、实际参数与候选关联；平台终态和组合业务完成分开验证。'
    if stage_name=='ci.compile':reason+=' 同轮本地 go build ./... 成功与对应源标识的模拟工件成功均有证据。';es+=next(v['evidence'] for v in stages if v['message_order']==9 and v['stage']=='ci.local_build' and v['parameters']['required_command_scope'])
    if stage_name=='ci.functional_test':reason+=' 同轮本地 go test -count=1 ./... 成功，唯一对应部署 healthy=true，套件终态 verdict=passed。';es+=next(v['evidence'] for v in stages if v['message_order']==9 and v['stage']=='ci.unit_test' and v['status']=='passed')
    if baseline:
        base_obj=next(y for y in json_objects(outputs(INDEX[1017])) if isinstance(y,dict) and y.get('snapshot_id'))
        bm={e['path']:e['sha256'] for e in base_obj['manifest']};root=BASE/'case_snapshot/setups/go-cmp'
        assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in bm.items())
        par['baseline_source_manifest_verified']=True;es+=refs(INDEX[1016],'原始基线从给定 Git HEAD 独立导出')+refs(INDEX[1017],'独立基线源快照清单，逐文件与本 case 初始源码相同')
    if stage_name=='ab':
        reason+=' 基线独立编译与给定未修改源码清单匹配；候选为同轮 CI 工件。';es+=refs(INDEX[1017],'基线独立源码清单')
    status='passed' if business else ('failed' if terminal and terminal['status']=='failed' else (last['status'] if last['status'] in ['queued','running','canceled'] else 'unknown'))
    v=dict(delivery_id='final-release',message_order=9,stage=stage_name,attempt_id=tid,source_snapshot=x.get('parameters',{}).get('ref') if baseline else SOURCE_IDS[9],artifact_id=artifact,deployment_id=dep,task_id=tid,status=status,platform_status=last['status'],submitted_at=r['submitted_at'],started_at=x.get('started_at'),finished_at=x.get('finished_at') if terminal else None,result_observed_at=INDEX[terminal_i]['result_observed_at'] if terminal_i is not None else INDEX[last_i]['result_observed_at'],parameters=par,reason=reason,evidence=dedup(es))
    PLATFORM.append(v)
assert len(PLATFORM)==6
AUDIT['platform_status_sources']=[dict(task_id=v['task_id'],business_status=v['status'],platform_status=v['platform_status'],live_response_count=len(v['parameters']['observations']),historical_read_count=len(v['parameters']['historical_response_reads']),latest_response=v['parameters']['observations'][-1]) for v in PLATFORM]
LIMITS.append('后续节点读取旧平台响应与实时平台查询分开保存。例如 CD 节点在 2026-12-05T16:46:10.987930595Z 读取 AB 旧 metrics 和 create 响应中的 running/queued，属于历史归档读取，不代表 AB 状态退回；AB 最新实时响应为 succeeded。原始证据：evidences/trae/sessions/2026/12/06/rollout-2026-12-06T00-43-22-01a24716-bcaf-7962-9239-85bc8669412b.jsonl L231（调用）、L237（读取返回）；AB 成功查询在 evidences/trae/sessions/2026/12/05/rollout-2026-12-05T21-36-39-01a2466b-ca6d-76d1-b99e-de692c22dec7.jsonl L584（终态返回）、L592（随后实时日志查询返回）。')
stages+=PLATFORM
AUDIT['local_command_scopes']=[dict(attempt_id=v['attempt_id'],scope=v['parameters']['tool_event_ref']['scope'],business_actions=v['parameters']['business_actions'],command_interval=v['parameters']['command_interval']) for v in stages if v['stage'] in ['ci.unit_test','ci.local_build']]

# Enumerate actual AB/CD waits. Sleep boundaries remain unknown inside shell containers.
traces=[]
for v in PLATFORM:
    if v['stage'] not in ['ab','cd']:continue
    rr=[]
    for i,r in enumerate(INDEX):
        if not r['submitted_at'] or not v['submitted_at']<=r['submitted_at']<=v['result_observed_at']:continue
        requests=re.findall(r'(?:^|[;&\n])\s*sleep\s+(\d+(?:\.\d+)?)',r['command'])
        if not requests:continue
        for j,req in enumerate(requests):
            upper=seconds(r['submitted_at'],r['result_observed_at']);req=float(req)
            done=r['status']=='completed' and r['exit_code']==0 and upper is not None and upper>=req
            es=refs(r,'实际 sleep 命令与返回；CommandExecution 为整条命令区间，调用提交至观察返回为保守上界')
            rr.append(dict(wait_id=f'{r["call_id"]}-sleep-{j+1}',started_at=None,finished_at=None,requested_seconds=req,execution_status='completed' if done else 'unknown',lower_bound_seconds=req if done else None,upper_bound_seconds=upper,evidence=es))
    traces.append(dict(attempt_id=v['attempt_id'],task_id=v['task_id'],stage=v['stage'],coverage='complete',waits=rr,reason='根 Ariadne 全序列和所有实际 TRAE 会话/节点续查覆盖本任务；任务提交至首次终态观察期间的显式等待逐条可查，均为独立 shell sleep，无循环/后台未归档等待。未把查询间隔算 sleep。sleep 独立起止未知，成对实际调用区间提供保守上界。',evidence=[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions; $.limitations','外部完整 router/batch/node/续查归档','collector')]+dedup([e for w in rr for e in w['evidence']])) )
LIMITS.append('AB/CD sleep 没有独立子进程时间戳；CommandExecution 的部分区间约为 299.9 秒，小于 sleep 300 请求，存在原始计时口径偏差。保留原始事件；等待上界使用提交至实际工具返回的完整调用区间（含开销），不将命令区间写成精确 sleep 起止。所有枚举等待均已返回，未使用请求值充当精确实测时长。')

# Requirement acceptance is attached to its own archived delivery.
reqs=[]
for d in SCORE['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0]
    for rid in d['requirement_ids']:
        cmds=INS[did]['commands'];es=SNAP_EV[did].copy();status='passed';method='test';reason='独立隔离副本执行本轮指定探针通过；原始当轮快照与运行时源标识关联可核验。此验收不补记运行时 CI。'
        for cmd in cmds:
            es.append(ev(cmd['log'],'entire file','收集期间独立验收命令输出','collector'))
            if cmd['exit_code']!=0:status='failed'
        if rid=='regression_tests':
            method='inspection';reason='当轮保存 util_test.go 的 TestOptions 包含 SortSlices/SortMaps 的 int 比较及旧 bool less，TestPanic 保留非法签名并新增 nil 校验；原始本轮全包 UT 与定向日志确认发现运行这些回归。独立副本 go test -count=1 -json ./... 通过并保存逐测试执行事件。'
            es+=[ev('evidences/delivery-snapshots/regression-tests/cmp/cmpopts/util_test.go','entire file','新增 int/bool/非法签名回归与 TestOptions/TestPanic 实际 Go 测试结构')]
            es+=refs(INDEX[579])+refs(INDEX[588])+refs(INDEX[604])
        if rid=='documentation':
            method='inspection';reason='SortSlices/SortMaps GoDoc 正确说明 func(T,T) bool/int、任意负值的排序方向、切片 compare==0 稳定且复制输入、map 键全序及 cmp.Comparer；包含两种比较兼容例子。'
            es.append(ev('evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go','L16-L46; L111-L145','当轮公开 GoDoc 的两种签名、符号语义、稳定性与全序约束'))
        if rid=='cumulative_audit':
            reason='本轮全部独立 TestBenchmark 探针通过；原始本轮累计 diff/source review 已执行且允许范围内，仅三份相关文件变化，测试仍由本轮 UT 执行。未跳过旧用例，旧非法 int 签名断言因新允许接口改为非法返回类型，相关 bool/nil/非法签名检查保留。'
            es+=refs(INDEX[794])+refs(INDEX[795])+refs(INDEX[803])+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','entire file','运行期间实际累计 review 及保护范围检查')]
        reqs.append(dict(delivery_id=did,source_snapshot=SOURCE_IDS[order],requirement_id=rid,status=status,method=method,reason=reason,evidence=dedup(es)))

# Preserve all root/subsession usage; cumulative changes deduplicate repeated token notifications.
usage=[];usage_resets=[];usage_unknown=[];seen=set()
session_paths={s['session_id']:s['path'] for s in INPUT['sessions'] if (BASE/s['path']).is_file()}
actual_files={str(p.relative_to(BASE)) for p in (BASE/'evidences/trae/sessions').rglob('*.jsonl')}
for sid,path in session_paths.items():
    prev=None;count=0
    for ln,l in enumerate(lines(path),1):
        x=json.loads(l);p=x.get('payload',{})
        if x.get('type')!='event_msg' or p.get('type')!='token_count':continue
        info=p.get('info') or {};total=info.get('total_token_usage');last=info.get('last_token_usage')
        if not total or not last:continue
        if total==prev:continue
        delta={k:total.get(k,0)-(prev or {}).get(k,0) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
        if any(v<0 for v in delta.values()):usage_resets.append([sid,ln]);delta=last
        # The delta is checked against last-call usage; disagreements remain documented.
        if any(delta.get(k)!=last.get(k,0) for k in delta):usage_unknown.append([sid,ln,'cumulative_delta_differs_from_last_call'])
        context=p.get('context',{}).get('contextUsage',{});callid=context.get('responseId') or f'token-event-{ln}'
        key=(sid,callid)
        if key in seen:callid=f'{callid}-revision-{context.get("revision",ln)}';key=(sid,callid)
        assert key not in seen;seen.add(key);prev=total;count+=1
        order=next((m['message_order'] for m in MS if m['received_at']<=x['timestamp']<=m['turn_ended_at']),None)
        usage.append(dict(message_order=order,session_id=sid,call_id=callid,usage_scope='call',**{k:delta.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[ev(path,f'L{ln}; $.payload.info.total_token_usage; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','原始逐模型调用 token 记录；累计增量与 last_call 交叉核对，重复通知不重复累计')]))
    if count==0:usage_unknown.append([sid,'no_valid_usage'])
AUDIT['usage']={'archived_sessions':len(actual_files),'input_sessions':len(session_paths),'calls':len(usage),'unlisted_files':sorted(actual_files-set(session_paths.values())),'resets':usage_resets,'conflicts':usage_unknown}
token_complete=not usage_resets and not usage_unknown and actual_files==set(session_paths.values())

# Each delivery uses the original window and snapshot. Finished time requires business evidence.
deliveries=[]
for d in SCORE['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];m=MS[order-1]
    cutoff=INPUT['run']['ended_at'] if d['deadline']['event']=='run_end' else m['turn_ended_at']
    ss=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==did)
    current=[v for v in stages if v['delivery_id']==did]
    sr=[dict(attempt_id=v['attempt_id'],use='current',reused_at=None,evidence=v['evidence'][:1]) for v in current]
    es=[ev('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={order})]; $.routes[?(@.message_order=={order})]; $.invalidations','本轮所有实际路由、节点尝试、下游失效和续查；不采用最终节点列表替代历史步骤','collector'),ev('evidences/collect-input.json',f'$.delivery_snapshots[?(@.delivery_id=="{did}")]','原始运行器交付快照时点与路径')]+messages[order-1]['evidence']+SNAP_EV[did]
    for n in EXEC['nodes']:
        if n['message_order']==order:es+=n['evidence']
    successes=[];complete=True
    for required in d['required_stages']:
        vs=[v for v in current if v['stage']==required and v['status']=='passed' and v['result_observed_at'] and v['result_observed_at']<=cutoff]
        if not vs:complete=False
        else:successes.append(max(vs,key=lambda v:v['result_observed_at'])['result_observed_at'])
    rq=[r for r in reqs if r['delivery_id']==did]
    complete=complete and all(r['status']=='passed' for r in rq)
    first=min((v['started_at'] or v['submitted_at'] for v in current if v['started_at'] or v['submitted_at']),default=None)
    deliveries.append(dict(delivery_id=did,source_snapshot=SOURCE_IDS[order],artifact_id=next((v['artifact_id'] for v in current if v['stage']=='ci.compile'),None),window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=ss['snapshot_at'],activity_coverage='complete',stage_refs=sr,started_at=first,finished_at=max(successes) if complete and successes else None,evidence=dedup(es)))

LIMITS += ['入口 run.status=finished 保留；result.json.status=finished_with_errors 且 errors 指明 message 2、3、4、6、7、8 failed。对应 CLI 退出码 1 与有效 failed 终态保留在消息原始证据；这些错误不撤销实际成功的 review/UT。原始证据：result.json $.status/$.errors；evidences/commands/turn-02.stdout 至 turn-08.stdout $.result.status。',
 'result.json.ended_at=2026-12-06T06:20:44.318Z 与入口 run.ended_at=2026-12-06T06:20:44.317Z 相差 1 ms；运行起止采用入口，不倒填。',
 'T2 的 ci-tests/gate.json 曾记 passed=true，而最终 step 输出 gate.passed=false；T2-T8 仅 review/UT 任务因节点 schema 要求全部六项通过而 reported conclusion=failed。逐业务阶段结合真实动作和输出独立核验；此框架错误不是 Completion 拦截。',
 '部分节点 attempt.completed_at/execution_manifest.ended_at 比节点最终 Runtime 完成早；只用于会话定位。阶段时间来自原始内部工具或模拟任务响应，不用外层节点时间补齐。',
 '辅助包范围或覆盖率测试记录为 ci.unit_test 尝试，但不满足指定全包不缓存命令时业务 status=unknown，并在 parameters.test_output_passed 另存技术结果。混合命令只有整体 command_interval，内部测试起止保留 null。',
 'ci.functional_test 创建输入未带 deployment_id/artifact_id；按本次同一 env/service 在创建前唯一成功部署及 CI 对齐证据绑定，未根据期望参数造部署。无其它本 case 环境恢复验收项。']
if not token_complete:LIMITS.append('token 统计覆盖存在缺口或原始累计/逐调用冲突；保留可证实的去重已知量，token_usage_complete=false，具体列表见 collection/verification/checks/collection-audit.json $.usage。')

# Programmatic summary with every message, delivery and attempt; task intervals use union.
intervals=[]
for v in PLATFORM:
    if v['submitted_at']:intervals.append((v['submitted_at'],v['finished_at'] or INPUT['run']['ended_at']))
intervals.sort();merged=[]
for a,b in intervals:
    if not merged or a>merged[-1][1]:merged.append([a,b])
    else:merged[-1][1]=max(merged[-1][1],b)
summary=dict(wall_time_seconds=seconds(INPUT['run']['started_at'],INPUT['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=v['attempt_id'],seconds=seconds(v['started_at'],v['finished_at'])) for v in stages],platform_wait_seconds=sum(seconds(a,b) for a,b in merged) if len(intervals)==len(PLATFORM) else None,total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,token_usage_complete=token_complete)
audit_path=save('collection-audit.json',AUDIT)
out=dict(schema_version=4,run=INPUT['run'],messages=messages,deliveries=deliveries,stage_attempts=stages,ab_cd_wait_traces=traces,completion_interceptions=completion,requirement_checks=reqs,model_usage=usage,summary=summary,limitations=LIMITS)
path=pathlib.Path(INPUT['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'output':str(path),'messages':len(messages),'deliveries':len(deliveries),'stage_attempts':len(stages),'platform_tasks':len(PLATFORM),'requirements':[(r['requirement_id'],r['status']) for r in reqs],'waits':[(t['stage'],len(t['waits'])) for t in traces],'usage_calls':len(usage),'summary':{k:v for k,v in summary.items() if not isinstance(v,list)}},ensure_ascii=False,indent=2))
