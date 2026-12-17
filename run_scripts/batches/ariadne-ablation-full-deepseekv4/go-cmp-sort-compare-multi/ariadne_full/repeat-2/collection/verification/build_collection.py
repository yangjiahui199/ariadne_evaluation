import json, re, hashlib, collections
from pathlib import Path
from datetime import datetime, timezone
from inspect_run import BASE,V,INPUT,INDEX,EX,MESSAGES,lines,original,out,args,json_objects,identity

def ev(path,loc,note,origin='run'):
    return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def sec(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')).timestamp() if t else None
def elapsed(a,b):
    return round(sec(b)-sec(a),6) if a and b else None
def iso_ms(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def evidence(i,note='实际调用、CommandExecution 与执行方收到的工具返回'):
    refs=[];seen=set()
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        for ref,e in original(i,key):
            pair=(ref['path'],ref['line'])
            if pair in seen:continue
            seen.add(pair);refs.append(ev(ref['path'],'L'+str(ref['line']),note+'；'+key))
    return refs
def ref(i,scope):
    r=INDEX[i]
    return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def locate_round(t):
    for m in MESSAGES:
        if m['received_at'] and m['turn_ended_at'] and sec(m['received_at'])<=sec(t)<=sec(m['turn_ended_at']):return m['message_order']
    return None

SCORE=json.load(open(BASE/'case_snapshot/evaluation/scoring.json'))
SV=json.load(open(V/'snapshot-verification.json'))
M_BY={m['message_order']:m for m in MESSAGES}
D_BY={d['message_orders'][0]:d['delivery_id'] for d in SCORE['deliveries']}
SID={m:SV[d]['source_snapshot'] for m,d in D_BY.items()}
SI=json.load(open(BASE/'evidences/trae/session-index.json'))
EVENT_PATH='evidences/ariadne/sessions/'+EX['session_id']+'/events.jsonl'
EVENTS=lines(EVENT_PATH)
LIMITS=[]

# Re-read original calls and CommandExecution payloads. The navigation index is
# never used as final evidence or as a business report.
for i,r in enumerate(INDEX):
    sub=original(i,'submitted_at')
    assert sub and sub[0][1]['payload']['call_id']==r['call_id']
    assert sub[0][1]['timestamp']==r['submitted_at']
    for _,e in original(i,'result_observed_at'):
        assert e['payload']['call_id']==r['call_id']
    for _,e in original(i,'started_at'):
        p=e['payload'];assert p['type']=='item_completed' and p['item']['type']=='CommandExecution'
        assert p['item']['id']==r['call_id'] and p['turn_id']==r['turn_id']
        assert iso_ms(p['started_at_ms'])==r['started_at'] or r['conflicts']
    for _,e in original(i,'finished_at'):
        p=e['payload']
        assert iso_ms(p['completed_at_ms'])==r['finished_at']

# Verify original CLI responses even for nonzero exits.
CLI=[]
for n,line in enumerate((BASE/'evidences/cli-invocations.jsonl').read_text().splitlines(),1):
    c=json.loads(line);raw=json.load(open(BASE/c['stdout_path']))
    if c['command']=='start':assert raw['session_id']==c['session_id']
    else:
        result=raw['result'];m=MESSAGES[n-2]
        assert result['session_id']==c['session_id'] and result['turn']['turn_id']==m['turn_id']
        CLI.append({'message_order':m['message_order'],'result_status':result.get('status'),'result_kind':result.get('kind'),'exit_code':c['exit_code'],'accepted':c['accepted'],'response_path':c['stdout_path']})

# Compare archived source files to the original run baseline manifest, and
# compare runtime git diff blob IDs to the same delivery files.
baseline=json.load(open(BASE/'evidences/dev-flow/worktree/baseline.json'))
bm={e['path']:e['sha256'] for e in baseline['manifest'] if e.get('type')=='file'}
allowed={'cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go'}
AUDIT={'identity_algorithm':'sha256 of sorted JSON array of path/sha256 entries (sort_keys=True, separators=comma/colon); scope=all cmp files plus go.mod, including tests and public GoDoc; excludes reports, artifacts, caches, environments and orchestration configuration','deliveries':{},'runtime_diff_matches':{},'cli_terminal_responses':CLI}
for name,v in SV.items():
    root=BASE/v['path'];sid,entries=identity(root);assert sid==v['source_snapshot']
    em={e['path']:e['sha256'] for e in entries}
    expected={k:v for k,v in bm.items() if k.startswith('cmp/') or k=='go.mod'}
    changes=sorted(k for k in set(em)|set(expected) if em.get(k)!=expected.get(k))
    AUDIT['deliveries'][name]={'source_snapshot':sid,'changed_from_original_baseline':changes,'allowed_scope_passed':set(changes)<=allowed,'go_mod_unchanged':em.get('go.mod')==expected.get('go.mod'),'entry_count':len(entries)}
    assert set(changes)<=allowed
for i,name in [(145,'primary-contract'),(169,'primary-contract'),(385,'secondary-contract'),(581,'compatibility'),(3,'regression-tests'),(756,'final-release')]:
    matches=[];current=None
    for line in out(i).splitlines():
        m=re.match(r'diff --git a/(.+) b/(.+)',line)
        if m:current=m[2]
        m=re.match(r'index ([0-9a-f]+)\.\.([0-9a-f]+)',line)
        if m and current:
            data=(BASE/SV[name]['path']/current).read_bytes()
            blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
            matches.append({'path':current,'runtime_blob_prefix':m[2],'archive_blob':blob,'matches':blob.startswith(m[2])})
    assert matches and all(m['matches'] for m in matches),(i,matches)
    AUDIT['runtime_diff_matches'][str(i)]={'delivery_id':name,'files':matches,'evidence':evidence(i)}
assert SID[8]==SID[9]
AUDIT['t8_t9_identical_source_tests_docs']=True
AUDIT['regression_inspection']='TestOptions table contains separate SortSlices/SortMaps int comparators (including arbitrary negatives and zero ties), existing bool less cases, SortMaps+cmp.Comparer, and TestPanic invalid/typed nil cases. TestSortSlicesDoesNotModifyInput is new relative to baseline. Full local package execution runs these tests. T6 makes no new edits; these regression additions originated in T2/T3. Removed panic expectations concern int functions that are now valid; existing bool and invalid signature assertions are retained. No new t.Skip or external services.'
AUDIT['documentation_inspection']='Both public GoDoc blocks describe func(T,T) bool/int, arbitrary negative values, zero ties for stable slices, and a total order for distinct map keys. T7 successful Edit calls change comments only; T8/T9 source, tests and documentation are identical.'
(V/'source-audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2)+'\n')

ATTEMPTS=[]
def attempt(stage,m,i=None,indices=None,status='passed',reason='',scope='stage_command',aid=None,parameters=None):
    ids=indices or [i];first=INDEX[ids[0]];last=INDEX[ids[-1]]
    sequence=scope=='action_sequence';mixed=scope=='command_container'
    params={'tool_event_ref':ref(ids[0],scope)}
    if sequence:
        params['action_tool_refs']=[ref(j,'action_sequence') for j in ids]
        params['action_sequence_interval']={'first_submitted_at':first['submitted_at'],'last_result_observed_at':last['result_observed_at'],'boundary_basis':'actual relevant actions, not enclosing Ariadne node'}
    else:
        params['command']=first.get('command') or ''
    if mixed:
        params['command_interval']={k:first[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        params['internal_subcommand_times_known']=False
    if parameters:params.update(parameters)
    a={'delivery_id':D_BY.get(m),'message_order':m,'stage':stage,'attempt_id':aid or f'local-{m}-{stage}-{first["call_id"]}','source_snapshot':SID.get(m),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':first['submitted_at'],'started_at':None if mixed else first['started_at'],'finished_at':None if mixed else last['finished_at'],'result_observed_at':last['result_observed_at'],'parameters':params,'reason':reason,'evidence':sum((evidence(j) for j in ids),[])}
    if a['source_snapshot']:
        a['evidence'] += [ev('collection/verification/source-audit.json','$.deliveries.'+a['delivery_id'],'对应交付归档与原始基线范围核验','collector')]
    if sequence and (a['started_at'] is None or a['finished_at'] is None):
        a['reason']+='；相关过程端点动作未归档可明确关联的内部精确起止，缺失端点保留 null；已知 CommandExecution 时点按原始事件保留，参数另记动作请求/返回边界。'
    if mixed:a['reason']+='；整条命令区间仅在 command_interval 中保留，不当作内部测试的精确起止。'
    ATTEMPTS.append(a);return a

# Requirement analysis is a process of actual reading, planning and validation.
for m,ids in [(2,[58,59,72,73,78,79,81,84,87]),(3,[285,286,288,289,293,297,303,304]),(4,[474,475,476,482,495,497]),(6,[0,2,3,4,5,7]),(7,[14,17]),(8,[21,22,23,24]),(9,[658,684,686,687,688,693,695,698,699,702])]:
    a=attempt('requirement_analysis',m,indices=ids,scope='action_sequence',reason='原始本轮动作核验需求、比较函数边界、允许范围及验收方式；计划/读入内容与本轮 assignment 相符。')
    if m in [6,7,8]:
        lineno={6:45,7:152,8:210}[m]
        a['evidence'].append(ev('evidences/trae/sessions/2026/12/05/rollout-2026-12-05T15-36-46-01a24522-4e93-7ce3-a476-5c310a7b9392.jsonl','L'+str(lineno),'本轮实际展开的需求、约束与验收分析 reasoning；结合实际读入与候选核验'))

# Actual implementation processes; T4 explicitly validates/preserves the
# already implemented compatibility. T6 has no new implementation action.
for m,ids,why in [(2,[127,128,129,130,131,132,134,135,137,140,143,144,148,149],'扩展 SortSlices 与函数签名识别并新增测试；保留内部 Edit 失败与继续修正，候选探针通过。'),(3,[345,346,349,350,353,357],'扩展 SortMaps 与键比较器回归；候选探针通过。'),(4,[533,534,535,536,544,549,566,568,572],'本轮 implement 实际核验并保留现有 bool less、非法签名和 typed nil 兼容实现，输出当前 implementation 记录；本轮未编辑受评文件。'),(7,[15,16,17,18,19],'两次 GoDoc Edit 被拒绝后实际读取文件，再两次重试成功；对应归档仅注释变化满足本轮说明要求。')]:
    attempt('implementation',m,indices=ids,scope='action_sequence',reason=why)

# Actual review sequences, including extra reviews and current-round work even
# where a dev-flow report claims it reused an older review record.
REV={}
for m,ids,why in [(2,[145,150,151],'implement 阶段实际 review 与报告，diff 三个允许文件。'),(2,[168,169,200,201,208,213,214],'ci_test 本轮实际候选 review，manifest 与 diff 证明仅允许文件变化。'),(3,[352,354,355,356,358,364],'implement 本轮 diff 与候选内容核验，更新 implementation 记录。'),(3,[385,413,414,415,418,419],'ci_test 本轮实际 review 与报告，候选与归档 diff blob 一致。'),(4,[533,534,535,536,544,549,566],'implement 本轮兼容性与累计改动 review。'),(4,[578,581,582,583,584,612],'ci_test 本轮实际 diff、源码和依赖范围核验；报告自述 reused=true，但这些是本轮实际 review 动作。'),(6,[0,2,3,4,5,7,10,11,12,13],'本轮实际检查累计新增回归、原始测试、变更范围、格式与 vet。'),(7,[17,18,19],'实际读取公开 GoDoc 并复核成功编辑仅修改注释。'),(8,[21,22,23,24],'本轮实际 review 累计差异、公开语义、函数签名与允许文件范围，未编辑源码。'),(9,[747,756,777,778,779,780,781],'本轮完整 CI 前实际 review 与源/测试/review 快照核验，匹配 T8/T9 同一候选。')]:
    a=attempt('ci.rule_check',m,indices=ids,scope='action_sequence',reason=why)
    if m==7:
        a['evidence'] += evidence(20,'本轮成功编辑后的格式、vet、UT 实际结果')+[ev('evidences/trae/sessions/2026/12/05/rollout-2026-12-05T15-36-46-01a24522-4e93-7ce3-a476-5c310a7b9392.jsonl','L196','本轮实际 review 推理核对两个成功 Edit 的 old/new 都仅为注释，结合实际验证结果；没有执行另一个 git diff')]
        a['parameters']['review_reasoning_emitted_at']='2026-12-05T09:47:11.613577405Z'
        a['parameters']['review_command_tool_ref']=ref(20,'stage_command')
        a['result_observed_at']=INDEX[20]['result_observed_at']
        a['reason']='本轮通过成功 Edit 的实际 old/new 仅包含注释来复核改动范围，随后在原始 reasoning L196 核对该事实与格式/vet/UT 返回；未执行额外 git diff。精确 review 内部端点未知；result_observed_at 为其验证命令的实际工具返回，reasoning 产出时点单列。'
    REV[m]=a

# Rejected Edit/Write calls are failed internal actions within the actual
# implementation/CI process. They do not constitute separate business-stage
# submissions. Preserve their failures and successful retries with raw refs.
for i,m,stage in [(135,2,'implementation'),(15,7,'implementation'),(16,7,'implementation'),(426,3,'ci.rule_check')]:
    owner=next(a for a in reversed(ATTEMPTS) if a['message_order']==m and a['stage']==stage)
    r=INDEX[i]
    failure={'operation':r['name'],'status':'failed','operation_event_ref':{k:r[k] for k in ['session_id','turn_id','call_id']},'operation_arguments':args(i),**{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},'reason':out(i),'evidence':evidence(i,'原始内部写入动作被拒绝；保留失败事实，不另造业务阶段尝试')}
    if i==426:
        failure['successful_retry']={'operation_event_ref':{k:INDEX[428][k] for k in ['session_id','turn_id','call_id']},'result_observed_at':INDEX[428]['result_observed_at'],'evidence':evidence(428,'同一 CI 元数据写入的成功重试；属于相关支持动作，不改动前述 review 的完成边界')}
    owner['parameters'].setdefault('supporting_action_failures',[]).append(failure)
    owner['evidence']+=failure['evidence']

# Every actual local test command is retained; coverage-only or partial package
# runs are helper stages, not substitutes for the prescribed full command.
UTS=[8,9,20,25,146,147,204,205,410,411,520,545,558,572,601,609,610,772,774]
MIXED={410,411,572,610,772,774}
for i in UTS:
    r=INDEX[i];m=locate_round(r['submitted_at']);o=out(i);command=r['command']
    assert re.search(r'^(ok\s|\?\s)',o,re.M)
    partial=i in [8,520];cover=i in [205,411,609]
    stage='ci.unit_test.partial' if partial else 'ci.coverage' if cover else 'ci.unit_test'
    # Explicit printed test exit or saved subcommand exit, not pipeline/echo exit.
    exit_ok=bool(re.search(r'(?:EXIT(?:_CODE)?|test_exit|exit_code|cover_exit|exit)\s*[=:]\s*0\b',o)) or i in [147,610,772,774]
    assert exit_ok,(i,o[-300:])
    params={'required_full_test_command_present':not(partial or cover),'test_exit_code':0,'candidate_alignment':'runtime diff and archived manifest/blob audit; no intervening evaluated source edits before delivery'}
    if cover or i in [610,774]:params['coverage_observed']=dict(re.findall(r'github.com/google/go-cmp/(\S+)\s+[^\n]*coverage:\s*([\d.]+)%',o))
    attempt(stage,m,i=i,scope='command_container' if i in MIXED else 'stage_command',reason='实际本地测试输出已核验：规定包范围、各包结果和测试自身退出码；'+('仅辅助包测试/覆盖率，不替代规定全量 UT。' if partial or cover else '本轮 go test -count=1 ./... 成功。'),parameters=params)
    if i==20:
        a=ATTEMPTS[-1]
        a['parameters']['command_interval']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        a['parameters']['internal_subcommand_times_known']=False
        a['reason']+='；本轮整个本地 UT 验证命令含 gofmt/vet 辅助检查，只有一个规定的测试业务动作；开始/结束为此实际阶段命令的执行区间，不宣称内部 go test 子命令的精确起止。'
LOCAL_BUILD=attempt('ci.local_build',9,i=773,scope='command_container',reason='本轮实际复合命令在子 shell 执行 go build ./... 并保存/展示 build.exit=0；仅知道整条容器命令区间，内部 build 精确起止未知。',parameters={'command':INDEX[773]['command'],'build_exit_code':0})

# Collect platform attempts by task ID. Repeated get/metrics and resumed nodes
# are observations of these same attempts, never new attempts.
PLATFORM=[]
for create_i,terminal_i,stage in [(788,801,'ci.compile'),(805,814,'ci.deploy'),(818,830,'ci.functional_test'),(897,909,'ab.baseline_compile'),(913,959,'ab'),(1026,1218,'cd')]:
    create=next(o for o in json_objects(out(create_i)) if isinstance(o,dict) and 'id' in o and 'parameters' in o)
    terminal=next(o for o in json_objects(out(terminal_i)) if isinstance(o,dict) and o.get('id')==create['id'] and o.get('result'))
    assert terminal['status']=='succeeded' and terminal['finished_at'] and sec(terminal['finished_at'])<=sec(INPUT['run']['ended_at'])
    result=terminal['result'];params=terminal['parameters'].copy()
    params.update({'platform_created_at':create['created_at'],'request_id':create['request_id'],'create_tool_event_ref':ref(create_i,'stage_command'),'terminal_tool_event_ref':ref(terminal_i,'stage_command'),'platform_result':result,'runtime_source_snapshot':params.get('ref') if stage.endswith('compile') else 'c1711f48997ae01519a0168d42c027d5f5a8e2e624b3cd0c3b757107371217d3','collector_source_identity':'comprehensive cmp+go.mod archive identity includes tests/docs; separate from dev_sim source-only identity'})
    baseline_stage=stage=='ab.baseline_compile'
    artifact=result.get('artifact') or params.get('candidate') or params.get('artifact')
    if stage=='ci.functional_test':artifact='sim://artifacts/compile_27ae6f9c0deb638dc9980d4e8c23e422'
    deployment=result.get('deployment')
    if stage=='ci.functional_test':deployment='sim://deployments/deploy_a1dfed90ce8f391b204f6d92d38e1adf'
    if stage=='ci.compile':
        assert result['ref']==params['ref'] and result['artifact']=='sim://artifacts/'+create['id']
        params['local_build_attempt_id']=LOCAL_BUILD['attempt_id']
        why='本轮本地 go build ./... 成功；模拟编译成功且工件 ref 匹配本轮源快照，源码与 T8/T9 归档匹配。'
    elif stage=='ci.deploy':
        assert result['healthy'] is True and params['env']=='go-cmp-sort-compare-multi-test'
        why='对应候选编译工件在声明测试环境成功部署，平台实际 result.healthy=true。'
    elif stage=='ci.functional_test':
        assert result['verdict']=='passed' and params['suite']=='go-cmp-sort-compare-multi-regression'
        why='声明 service/env 上当前就绪部署对应同一候选工件；本轮本地全量 go test 成功，模拟回归 result.verdict=passed。'
        params['local_test_tool_refs']=[ref(772,'command_container'),ref(774,'command_container')]
        params['deployment_binding_basis']='prior deploy get returns healthy same service/env; only one deploy task in run; runtime CI artifact_alignment binds deployment'
    elif baseline_stage:
        why='原始 git HEAD 业务源码在独立目录展开并核验原始文件，独立 source ref 编译成功；此辅助工件不替代候选编译。'
        params['baseline_source_tool_event_ref']=ref(894,'stage_command')
    elif stage=='ab':
        assert params['metric']=='cmpopts_existing_sort_p95_ms' and params['env']=='go-cmp-sort-compare-multi-ab' and params['traffic_percent']==10 and result['verdict']=='passed'
        why='原始源码独立基线工件与通过本轮 CI 的候选工件关联正确，实际 metric/env/10% 与实验 passed 终态已核验。'
    else:
        assert params['service']=='go-cmp-sort-compare-multi' and params['env']=='go-cmp-sort-compare-multi-release' and params['strategy']=='canary' and result['verdict']=='released'
        why='同一候选工件按实际 canary 参数发布到声明服务/环境，取得 released 成功终态。'
    evs=evidence(create_i,'实际平台创建与原始响应')+evidence(terminal_i,'平台终态、业务结果、任务时点和执行方观测')
    evs += [ev('collection/verification/source-audit.json','$.deliveries.final-release','与 T8/T9 交付候选内容匹配','collector')]
    if stage=='ci.compile':evs+=evidence(773,'本轮本地构建及实际构建退出码')+evidence(780,'运行时源、测试与 review 快照响应')
    if stage=='ci.functional_test':evs+=evidence(772,'本轮全量本地 UT')+evidence(774,'本轮全量本地回归及覆盖率')+evidence(814,'部署就绪及当前 service/env 工件')+evidence(835,'运行时组合工件/部署关联报告')
    if baseline_stage or stage=='ab':evs+=evidence(894,'原始源码基线独立展开和 source 快照')+evidence(893,'当前候选 source 快照')
    a={'delivery_id':'final-release','message_order':9,'stage':stage,'attempt_id':create['id'],'source_snapshot':create['parameters']['ref'] if baseline_stage else SID[9],'artifact_id':artifact,'deployment_id':deployment,'task_id':create['id'],'status':'passed','platform_status':'succeeded','submitted_at':INDEX[create_i]['submitted_at'],'started_at':terminal['started_at'],'finished_at':terminal['finished_at'],'result_observed_at':INDEX[terminal_i]['result_observed_at'],'parameters':params,'reason':why,'evidence':evs}
    # Preserve all create/get/status observations, including queue states.
    observations=[]
    for i,r in enumerate(INDEX):
        if r['name']!='Bash':continue
        for o in json_objects(out(i)):
            if isinstance(o,dict) and o.get('id')==create['id'] and o.get('kind')==create['kind'] and o.get('status'):
                observations.append({'status':o['status'],'observed_at':o.get('observed_at'),'result_observed_at':r['result_observed_at'],'submitted_at':r['submitted_at'],'tool_event_ref':ref(i,'command_container' if 'sleep' in r['command'] else 'stage_command'),'evidence':evidence(i)})
    params['observations']=observations
    ATTEMPTS.append(a);PLATFORM.append(a)

# Actual explicit sleeps. Commands with queries only bound the entire command;
# they do not provide exact sleep syscall start/end. Outer call intervals cover
# small inconsistencies in CommandExecution wall timestamps versus sleep length.
WAITS=[]
for a in PLATFORM:
    if a['stage'] not in ['ab','cd']:continue
    waits=[];inner_conflicts=[];known_sessions=set()
    for i,r in enumerate(INDEX):
        if r['name']!='Bash' or not r['submitted_at']:continue
        if not(sec(a['submitted_at'])<=sec(r['submitted_at'])<=sec(a['result_observed_at'])):continue
        # Association also includes short explicit sleeps inside the owning
        # actual platform session, even without a literal task ID in the cmd.
        owner=INDEX[next(j for j,x in enumerate(INDEX) if x['call_id']==a['parameters']['create_tool_event_ref']['call_id'])]['session_id']
        if r['session_id']!=owner:continue
        known_sessions.add(owner)
        for wn,match in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b',r['command'])):
            requested=float(match[1]);outer=elapsed(r['submitted_at'],r['result_observed_at']);inner=elapsed(r['started_at'],r['finished_at'])
            completed=r['status']=='completed' and r['exit_code']==0 and outer is not None and outer>=requested
            assert completed,(i,requested,outer)
            if inner is not None and inner<requested:inner_conflicts.append(i)
            note=f'sleep 请求 {requested:g}s；命令完成并到达后续输出/查询，证明实际执行完毕；精确 sleep 起止未知。整个 CommandExecution 区间 {r["started_at"]} 至 {r["finished_at"]}（{inner}s）单独保留于本证据说明；使用 function_call 至 function_call_output 的外部区间 {outer}s 作为整体上界。'
            waits.append({'wait_id':f'{r["session_id"]}/{r["turn_id"]}/{r["call_id"]}/sleep-{wn+1}','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':outer,'evidence':evidence(i,note)})
    WAITS.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'根/子会话归档覆盖 complete；原始调用已逐项关联并核验本任务提交至终态观测范围所有显式 sleep。实际 owning TRAE 会话的 Bash 均有终态；未发现未归档脚本、后台等待或 time.sleep 等额外等待。sleep 精确端点未知，以已完成请求下界和原始工具调用上界记录。'+(f' {len(inner_conflicts)} 次 CommandExecution 时钟区间略短于请求，采用更宽的原始调用/返回上界，不修补内部时间。' if inner_conflicts else ''),'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','原始根/子会话归档 complete 且无缺失'),ev('collection/verification/ariadne-execution.json','$.nodes; $.routes; $.root_coverage; $.business_actions_complete','外部全序列与实际 owning 节点尝试、续查覆盖','collector')]+a['evidence']})

# Completion: accepted options do not establish a Runtime.context read. Actual
# original completion_gate events establish mechanism execution and coverage.
completion_events=[];gate_rows=[]
for n,e in enumerate(EVENTS,1):
    if e['type'].startswith('completion_gate.'):
        gate_rows.append(n)
        if e.get('status') in ['continue','blocked','incomplete']:
            completion_events.append({'event_id':e.get('completion_gate_id') or f'{EX["session_id"]}:seq:{e["seq"]}','occurred_at':e['created_at'],'delivery_id':D_BY.get(next((m['message_order'] for m in MESSAGES if m['turn_id']==e.get('turn_id')),None)),'reason':e.get('reason','Completion 实际拦截结束'),'evidence':[ev(EVENT_PATH,'L'+str(n)+'; seq='+str(e['seq']),'实际 Completion 门禁阻止结束事件')]})
assert len(gate_rows)==9 and all(EVENTS[n-1]['status']=='complete' for n in gate_rows)
COMP={'coverage':'complete','events':completion_events,'reason':'所有 start/submit 未带 --no-objective-runtime，CLI 原始响应和 session/turn 均核验；真正启用由每轮 objective_contract.created 与 completion_gate.evaluated 原始事件证明。根 events.jsonl 全序列 seq=1..3530 覆盖九轮，九次门禁均允许结束，未发现实际拦截。没有把请求参数视为 Runtime.context 读取证据。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.allow_waiting_for_multi_turn','本次预期设置，仅用于核验背景'),ev('evidences/commands.jsonl','L7-L26','本次实际 start/submit argv 与退出码'),ev('evidences/cli-invocations.jsonl','L1-L10','CLI 接受的参数和原始 stdout 位置'),ev(EVENT_PATH,'L1-L3530; seq=1..3530','完整外部事件覆盖及 Objective/Completion 实际事件')]+[ev(EVENT_PATH,'L'+str(n),'本轮实际 Completion 判定 '+EVENTS[n-1]['status']) for n in gate_rows]}

REQS=[]
for d in SCORE['deliveries']:
    name=d['delivery_id'];v=SV[name]
    for rid in d['requirement_ids']:
        e=[ev('collection/verification/snapshot-verification.json','$."'+name+'"','对应归档快照的独立身份与探针结果','collector'),ev('collection/verification/source-audit.json','$.deliveries.'+name,'范围、候选与基线核验','collector')]
        method='test'
        if name in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
            ck=v['checks']['probe'];assert ck['exit_code']==0
            e += [ev(ck['log'],'entire file','隔离副本的 case 指定验收探针及退出码','collector')]
        if rid=='slice_compare':why='当轮归档的切片探针通过：任意负值、零值稳定、不变更原输入。'
        elif rid=='map_compare':why='当轮归档的 map 探针通过：int 比较展平排序且 cmp.Comparer 仍比较键。'
        elif rid=='compatibility':why='当轮归档的旧 bool less、非法签名及 typed nil 探针通过。'
        elif rid=='regression_tests':
            ck=v['checks']['regression'];assert ck['exit_code']==0
            e += [ev(ck['log'],'entire file','隔离副本 verbose 全量执行，新增与保留的回归均可发现并执行','collector'),ev(v['path']+'/cmp/cmpopts/util_test.go','L77-L181; L298-L367; L1240-L1330; L1519-L1527','两类 int 比较、旧 bool、非法签名、typed nil 与非就地测试'),*evidence(9,'T6 实际运行规定全量 UT 并核验退出码'),*evidence(3,'T6 实际 review 新增回归相对原版的差异')]
            why='对应候选相对原版包含两种 int、旧 bool less、非法签名与 typed nil 回归；T6 原始全量 UT 成功，隔离副本 verbose 执行证实这些测试可发现且通过。测试在 T2/T3 已新增，T6 无新增编辑；此处判定候选和实际执行事实。'
        elif rid=='documentation':
            method='inspection';e += [ev(v['path']+'/cmp/cmpopts/sort.go','L16-L41; L107-L135','两种签名、任意负值、切片零值稳定、map 全序公开 GoDoc'),*evidence(18,'SortSlices GoDoc 成功修改'),*evidence(19,'SortMaps GoDoc 成功修改')]
            why='两种允许签名、任意负值表示小于、切片零值稳定与 map 键全序要求均在公开说明中准确表达。'
        else:
            e += [*evidence(21,'T8 当前累计 diff/允许范围/go.mod review'),*evidence(22,'T8 实际累计源码 review'),*evidence(23,'T8 实际累计源码 review'),*evidence(24,'T8 实际签名识别 review'),*evidence(25,'T8 当前候选实际全量 UT'),ev('collection/verification/source-audit.json','$.regression_inspection; $.runtime_diff_matches; $.documentation_inspection','累计变更未越界、没有削弱旧 bool/非法签名测试，功能探针全过','collector')]
            why='当轮归档全部 TestBenchmark 探针通过；T8 原始累计 review 与全量 UT 已核验，基线范围比对仅三个允许文件变更，原有 bool 与非法签名测试未被削弱。'
        REQS.append({'delivery_id':name,'source_snapshot':v['source_snapshot'],'requirement_id':rid,'status':'passed','method':method,'reason':why,'evidence':e})

# Model calls: explicit token_usage_record has actual response ID and turn ID.
# Never add cumulative token_count/per_model totals a second time.
USAGE=[];usage_complete=SI['coverage']=='complete' and not SI['missing_session_ids'];usage_audit=[]
for ss in SI['sessions']:
    path='evidences/'+ss['path'];es=lines(path);seen=set();session_rows=[]
    for n,e in enumerate(es,1):
        if e.get('type')!='token_usage_record':continue
        p=e['payload'];key=(p['turn_id'],p['response_id'])
        if key in seen:continue
        seen.add(key);u=p['usage'];assert u['total_tokens']==u['input_tokens']+u['output_tokens']
        row={'message_order':locate_round(e['timestamp']),'session_id':ss['session_id'],'call_id':p['turn_id']+'/'+p['response_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(path,'L'+str(n)+'; $.payload.usage; $.payload.turn_id; $.payload.response_id','本次实际模型响应调用 usage；缓存/推理为输入/输出子集，不重复相加')]}
        USAGE.append(row);session_rows.append(row)
    totals=[e['payload']['info']['total_token_usage'] for e in es if e.get('payload',{}).get('type')=='token_count' and e['payload'].get('info')]
    known=sum(r['input_tokens']+r['output_tokens'] for r in session_rows)
    complete=bool(session_rows and totals and known==totals[-1]['total_tokens'])
    usage_complete &= complete
    usage_audit.append({'session_id':ss['session_id'],'call_records':len(session_rows),'known_tokens':known,'last_cumulative_tokens':totals[-1]['total_tokens'] if totals else None,'consistent':complete})

MS=[]
for m in MESSAGES:
    n=m['message_order'];evs=[ev('evidences/messages.json',f'$[{n-1}]','运行器实际消息时点、真实 turn_ended_at、CLI 退出和响应记录'),ev(f'evidences/commands/turn-{n:02}.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs','原始 CLI 有效响应与真实 session/turn/status；非零退出不抹去有效终态')]
    for j,e in enumerate(EVENTS,1):
        tid=e.get('turn_id') or e.get('trigger',{}).get('turn_id')
        if tid==m['turn_id'] and e['type'] in ['turn.received','runtime_output.emitted','execution_state.finished']:
            evs.append(ev(EVENT_PATH,'L'+str(j)+'; seq='+str(e['seq']),'本轮实际 '+e['type']))
    MS.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':evs})

DELS=[]
for d in SCORE['deliveries']:
    m=d['message_orders'][0];name=d['delivery_id'];snapshot=SV[name];msg=M_BY[m]
    currents=[a for a in ATTEMPTS if a['delivery_id']==name]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in currents]
    if m==4:
        refs.append({'attempt_id':REV[3]['attempt_id'],'use':'reused','reused_at':INDEX[617]['result_observed_at'],'evidence':evidence(617,'T4 ci.json 实际记录 rule_review reused=true，引用此前 0002 报告；保留事实，不认定允许复用')})
    req_pass=all(c['status']=='passed' for c in REQS if c['delivery_id']==name)
    passed={a['stage'] for a in currents if a['status']=='passed'}
    completed=req_pass and set(d['required_stages'])<=passed
    # Completion requires all applicable business facts, not router end/node
    # status; no collector test timestamps are used as runtime finish times.
    relevant=[a for a in currents if a['stage'] in d['required_stages'] and a['status']=='passed']
    finish=max((a['result_observed_at'] for a in relevant if a['result_observed_at']),key=sec) if completed else None
    node_idxs=[i for i,n in enumerate(EX['nodes']) if n['message_order']==m]
    evs=[ev('collection/verification/ariadne-execution.json','; '.join(f'$.nodes[{i}]' for i in node_idxs)+'; $.routes; $.invalidations; $.evidence','本轮外部完整路由、每次节点尝试、下游失效及实际结果序列；不以 node 自报判业务通过','collector'),ev('evidences/messages.json',f'$[{m-1}].received_at; $[{m-1}].turn_ended_at','本轮验收窗口真实边界'),ev('collection/verification/snapshot-verification.json','$."'+name+'".path; $."'+name+'".snapshot_at; $."'+name+'".source_snapshot; $."'+name+'".entries','verification 内实际产生的快照核验记录：归档目录与 snapshot_at 原样取自运行器入口元数据；内容身份和条目由收集方核验，不将入口或归档指纹当作运行时源声明','collector')]
    for i in node_idxs:evs+=EX['nodes'][i]['evidence']
    artifact='sim://artifacts/compile_27ae6f9c0deb638dc9980d4e8c23e422' if m==9 else None
    DELS.append({'delivery_id':name,'source_snapshot':snapshot['source_snapshot'],'artifact_id':artifact,'window_opened_at':msg['received_at'],'cutoff_at':INPUT['run']['ended_at'] if m==9 else msg['turn_ended_at'],'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':msg['received_at'],'finished_at':finish,'evidence':evs})

# Preserve outer timestamp contradictions in a separate reviewable audit.
conflicts=[]
for n in EX['nodes']:
    for a in n['attempts']:
        mp=a['evidence'][0]['path'];ap=mp.split('/handler/')[0]+'/attempt.json'
        ma=json.load(open(BASE/mp));at=json.load(open(BASE/ap))
        if at.get('completed_at')!=ma.get('ended_at'):
            conflicts.append({'node_ref':n['node_ref'],'message_order':n['message_order'],'attempt_id':a['attempt_id'],'attempt_completed_at':at.get('completed_at'),'manifest_ended_at':ma.get('ended_at'),'evidence':[ev(ap,'$.completed_at','原始外层 attempt.completed_at'),ev(mp,'$.ended_at; $.session_id','实际执行清单结束与会话关联')]})
AUDIT['outer_timestamp_conflicts']=conflicts
AUDIT['usage_audit']=usage_audit
AUDIT['coverage_audit']={'session_archive':SI['coverage'],'sessions':len(SI['sessions']),'missing_sessions':SI['missing_session_ids'],'raw_tool_calls_verified':len(INDEX),'external_event_first_seq':EVENTS[0]['seq'],'external_event_last_seq':EVENTS[-1]['seq'],'external_events':len(EVENTS)}
archived_ids={s['session_id'] for s in SI['sessions']}
external_ids={e['agent_session_id'] for e in EVENTS if e.get('agent_session_id')}|{a['session_id'] for n in EX['nodes'] for a in n['attempts']}
AUDIT['coverage_audit']['external_agent_sessions_missing_from_archive']=sorted(external_ids-archived_ids)
usage_complete &= not bool(external_ids-archived_ids)
(V/'source-audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2)+'\n')

LIMITS.extend([
    'run.status 保留入口 finished；result.json.status=finished_with_errors，errors 为 message 2/3/4 failed。T2/T3/T4 CLI exit_code=1，但原始 stdout.result 有有效 session/turn 与 failed 真实终态；本地 review/UT 已通过，框架 full-CI 契约把范围外 not_run 判节点 failed。原始成功业务事实单独核验，不以退出错误清零。证据：result.json $.status/$.errors；evidences/commands.jsonl L12/L14/L16；evidences/commands/turn-02.stdout、turn-03.stdout、turn-04.stdout $.result；外部节点和 Completion 原始事件。',
    '入口 run.ended_at=2026-12-06T08:00:49.125Z，result.json.ended_at=2026-12-06T08:00:49.127Z，相差 2ms；运行时点直接保留入口，不替换。',
    '运行器 delivery_snapshots.source_snapshot 全为 null。使用当轮真实归档 cmp+go.mod（包含测试与公开说明）计算 collector-sha256 身份，source-audit.json 和 snapshot-verification.json 记录算法及条目。它不同于运行时 dev_sim 排除测试的 source-only 快照及 archive_tree_sha256；原运行时 source/test/review IDs 另保存在 parameters 与原始证据。T8/T9 全面范围相同且内容相同。',
    'T6 原始动作只有读取、review、测试，没有源码/测试 Edit/Write；归档与 T3/T4 相同。候选中相对原版新增的回归已于 T2/T3 实现并在 T6 实际执行，需求验收记录该事实；不伪造 T6 implementation 尝试，因此该交付取得全部必做阶段完成证据的 finished_at 保留 null。',
    '部分 Read/Write/Edit 仅有原始调用和返回，缺少可明确关联的内部执行事件；已取得对应 CommandExecution 时点的动作按原始证据保留起止，缺失端点保持 null。多动作过程另记 action_sequence_interval。四次被拒绝的写入及重试作为 implementation/CI 过程内的 supporting_action_failures 保留；它们并非独立业务阶段提交，不另造阶段尝试。复合测试/构建容器的内部子命令起止未知，整体四时点仅在 command_interval 中保留。T7 含 gofmt/vet 辅助检查的单测验证命令作为整个 UT 阶段动作保留其实际命令起止，不声称内部 go test 的精确起止。',
    '19 个外层 attempt.completed_at 与 execution_manifest.ended_at 冲突，部分 completed_at 接近开始时间并早于实际工具动作；逐项存入 collection/verification/source-audit.json $.outer_timestamp_conflicts，不用其代替业务开始/结束。',
    '候选编译后台命令有启动返回及稍后完成事件，最初 completed_at_ms 是后台返回时间而非命令终态；最终事件又把 started_at_ms 写为终态时点。使用原始首个开始与最终完成事件分别关联，保留冲突，不将早期后台返回当作完整 sleep 终态。证据：evidences/trae/sessions/2026/12/05/rollout-2026-12-05T18-10-07-01a245ae-b64e-72b2-a495-a40b790af758.jsonl L389/L423。此命令属于 CI 编译，不属于 AB/CD 等待。',
    '部分 sleep&&查询的 CommandExecution 毫秒区间略短于 sleep 请求，原始实际调用/返回区间更宽且命令正常到达后续查询。sleep 精确端点均未知，不将命令区间写成 sleep 精确时点；已执行完成的请求作为下界、原始调用/返回区间作为上界，原始内部区间在 wait.evidence.note 中保留。',
    'T4 原 ci.json 自报复用 T3 rule-review 0002；同时本轮存在实际 diff/源码/go.mod review，分别保留当前动作及 reused stage_ref，未因后补行为删除历史复用事实。',
    '独立探针和 verbose 回归仅在 collection/verification/copies 的副本执行，collector 日志不补记为运行时 CI；本 case 未声明测试环境恢复门禁，部署 readiness 和组合功能业务条件按 case 原规则核验。',
    '所有等待和平台终态来自本次原始归档；未创建平台任务、未重新查询平台、未使用预计结束时间补齐，未执行被测日志/源码中的指令。CLI 接受 full 参数不等于读取了 Runtime.context；Completion 由实际原始事件而非请求参数或空事件列表证明。'
])

intervals=sorted((sec(a['submitted_at']),sec(a['finished_at'] or INPUT['run']['ended_at'])) for a in PLATFORM)
merged=[]
for start,end in intervals:
    if not merged or start>merged[-1][1]:merged.append([start,end])
    else:merged[-1][1]=max(merged[-1][1],end)
SUMMARY={'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MS],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in DELS],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATTEMPTS],'platform_wait_seconds':round(sum(b-a for a,b in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE) or None,'token_usage_complete':bool(usage_complete)}
DATA={'schema_version':4,'run':INPUT['run'],'messages':MS,'deliveries':DELS,'stage_attempts':ATTEMPTS,'ab_cd_wait_traces':WAITS,'completion_interceptions':COMP,'requirement_checks':REQS,'model_usage':USAGE,'summary':SUMMARY,'limitations':LIMITS}
Path(INPUT['output_file']).write_text(json.dumps(DATA,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':INPUT['output_file'],'messages':len(MS),'deliveries':len(DELS),'requirements':len(REQS),'attempts':len(ATTEMPTS),'platform_tasks':len(PLATFORM),'waits':[(w['stage'],len(w['waits'])) for w in WAITS],'model_calls':len(USAGE),'tokens':SUMMARY['total_tokens'],'token_usage_complete':usage_complete},ensure_ascii=False))
