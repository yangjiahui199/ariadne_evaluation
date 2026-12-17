import pathlib, json, hashlib, re, datetime, collections, sys, difflib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent/'python-deps'))
import jsonschema

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B/'collection/collect-input.json').read_text())
S = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
M = json.loads((B/'evidences/messages.json').read_text())
inspection = json.loads((V/'snapshot-inspection.json').read_text())
tests = json.loads((V/'independent-tests.json').read_text())
def dt(t):
    return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 6) if a and b else None
def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}
def ce(path, locator, note):
    return ev('collection/verification/'+path, locator, note, 'collector')
sessions = {}
for entry in I['sessions']:
    rows = [json.loads(l) for l in (B/entry['path']).read_text().splitlines()]
    sessions[entry['session_id']] = {'path': entry['path'], 'rows': rows}
rootid = M[0]['session_id']
root = sessions[rootid]
rows = root['rows']
def row(line): return rows[line-1]
def q(line): return row(line)['payload']
def ts(line): return row(line)['timestamp']
def se(line, note, session=root):
    x = session['rows'][line-1]
    return ev(session['path'], 'line '+str(line)+'; ordinal='+str(x.get('ordinal')), note)
output_lines = {x['payload'].get('call_id'): i for i,x in enumerate(rows,1)
                if x.get('payload',{}).get('type') in ['function_call_output','custom_tool_call_output']}
runtime = json.loads((B/'evidences/dev-flow/prepare/candidate-snapshot.json').read_text())
final_sid = runtime['snapshot_id']
sids = {}
for did, fact in inspection['deliveries'].items():
    if fact['manifest'] == inspection['deliveries']['final-release']['manifest']:
        sids[did] = final_sid
    else:
        encoded = json.dumps(fact['manifest'], sort_keys=True, separators=(',',':')).encode()
        sids[did] = 'collector-source-manifest-sha256:'+hashlib.sha256(encoded).hexdigest()
inspection['source_snapshot_ids'] = sids
inspection['identity_method'] = 'Early IDs hash canonical sorted JSON of relative source path -> file SHA256; excludes archive fingerprint. Exact runtime candidate manifest equality permits its declared snapshot ID for T7/T8/T9.'
baseline_runtime = json.loads((B/'evidences/dev-flow/prepare/baseline-snapshot.json').read_text())
inspection['runtime_baseline_manifest_matches'] = {e['path'].removeprefix('mapstructure/'):e['sha256'] for e in baseline_runtime['manifest']} == inspection['baseline_manifest']
for did, fact in inspection['deliveries'].items():
    diff = (V/(did+'.diff')).read_text().splitlines()
    fact['removed_lines'] = [l for l in diff if l.startswith('-') and not l.startswith('---')]
    fact['only_allowed_files_changed'] = set(fact['changed_files']) <= {'mapstructure.go','mapstructure_test.go','README.md'}
    fact['go_mod_unchanged'] = fact['manifest']['go.mod'] == inspection['baseline_manifest']['go.mod']
    # The complete unified diff proves that original function bodies and assertions have no deletions.
    fact['existing_source_and_tests_have_no_removed_lines'] = not fact['removed_lines']
previous=B/'case_snapshot/setups/mapstructure'
for snap in I['delivery_snapshots']:
    did=snap['delivery_id'];current=B/snap['path'];chunks=[]
    for filename in ['mapstructure.go','mapstructure_test.go','README.md']:
        chunks.extend(difflib.unified_diff((previous/filename).read_text().splitlines(True),
            (current/filename).read_text().splitlines(True),fromfile='previous/'+filename,tofile=did+'/'+filename))
    (V/(did+'.incremental.diff')).write_text(''.join(chunks))
    inspection['deliveries'][did]['incremental_diff']='collection/verification/'+did+'.incremental.diff'
    previous=current
(V/'snapshot-inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2)+'\n')
by_order = {d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
A = []
def add(stage, order, aid, started=None, finished=None, observed=None, status='passed',
        evidence=None, parameters=None, submitted=None, source=None, artifact=None,
        deployment=None, task=None, platform=None, reason=''):
    did = by_order.get(order)
    a = {'delivery_id':did, 'message_order':order, 'stage':stage, 'attempt_id':aid,
         'source_snapshot':source if source is not None else sids.get(did),
         'artifact_id':artifact, 'deployment_id':deployment, 'task_id':task,
         'status':status, 'platform_status':platform, 'submitted_at':submitted,
         'started_at':started, 'finished_at':finished, 'result_observed_at':observed,
         'parameters':parameters or {}, 'reason':reason, 'evidence':evidence or []}
    A.append(a)
    return a
analysis_specs = {2:(29,252),3:(323,346),4:(392,392),6:(451,462),7:(495,503),8:(538,538),9:(571,676)}
for order,(first,last) in analysis_specs.items():
    add('requirement_analysis', order, f't{order}-analysis', ts(first) if first!=last else None, ts(last), ts(last),
        evidence=[se(first,'实际分析本轮需求、边界和验收方式'), se(last,'需求分析及实施/验收决定')],
        reason='实际 reasoning 记录梳理该轮需求与约束；时间取分析事件边界，不使用 turn 外层时长。只有单次分析输出时，精确开始未知填 null，不推断瞬时完成。')
edit_specs = {2:[254,255,256,257,258],3:[347,354],4:[408],6:[463,464],7:[504]}
for order,lines in edit_specs.items():
    ends = [output_lines[q(l)['call_id']] for l in lines]
    assert all('Successfully edited' in str(q(e)['output']) for e in ends)
    add('implementation',order,f't{order}-implementation',ts(min(lines)),ts(max(ends)),ts(max(ends)),
        submitted=ts(min(lines)), evidence=[se(l,'实际修改调用') for l in lines]+[se(e,'修改成功响应') for e in ends]+[
            ev('evidences/delivery-snapshots/'+by_order[order], 'mapstructure.go / mapstructure_test.go', '本轮交付快照'),
            ce(by_order[order]+'.diff','complete diff','隔离收集的本轮源码与原始基线差异')],
        reason='实际编辑成功且本轮交付快照保存了相应代码、测试或文档；功能满足度由独立 requirement_checks 判定。')
add('implementation',4,'t4-implementation-rejected-edit',ts(393),ts(396),ts(396),status='failed',
    submitted=ts(393),source=sids['secondary-contract'],evidence=[se(393,'首次 Edit 调用'),se(396,'因尚未 Read 而拒绝编辑')],
    reason='第一次 Edit 未执行成功，返回 File has not been read yet；保留失败尝试，不算一次源码改动。')
review_specs = {2:(276,309,[282,285,301,306,309]),3:(370,378,[335,370,375,378]),
                4:(423,423,[405,412,420,423]),6:(481,481,[458,469,470,478,481]),
                7:(516,524,[521,524]),8:(539,557,[543,546,557]),9:(744,753,[750,753])}
for order,(first,last,lines) in review_specs.items():
    did=by_order[order]
    add('ci.rule_check',order,f't{order}-review',ts(first) if first!=last else None,ts(last),ts(last),submitted=ts(first) if first!=last else None,
        evidence=[se(l,'实际 diff/读取/逐项 review 记录') for l in lines]+[
            ce(did+'.diff','complete diff','逐行核对变更范围、反向逻辑和旧断言'),
            ce('snapshot-inspection.json','$.deliveries.'+did,'只有允许文件变化，go.mod 未变，原有代码与断言未删除')],
        reason='本轮实际检查候选，并经对应交付快照差异确认范围合规、未引入依赖或修改反向解码；T7 公开文档由该轮用户消息明确允许。只有单次 review 输出时，精确提交/开始未知填 null。')
# Exact full-suite shell invocations. Their bounds are actual tool-action event bounds.
for order,line in [(2,275),(3,360),(4,415),(6,473),(8,547)]:
    end = output_lines[q(line)['call_id']]
    command = json.loads(q(line)['arguments'])['command']
    assert 'go test -count=1 ./...' in command and 'EXIT_CODE=0' in q(end)['output']
    add('ci.unit_test',order,f't{order}-unit-full',ts(line),ts(end),ts(end),submitted=ts(line),
        parameters={'command':'go test -count=1 ./...', 'exit_code':0, 'timing_scope':'actual shell tool action, includes command setup and exit-code printing'},
        evidence=[se(line,'本轮完整 UT 命令'),se(end,'ok 与 EXIT_CODE=0')],
        reason='该轮对应候选实际运行完整 UT 命令并成功；时间为单个实际 shell 动作的调用/返回边界。')
for order,line in [(2,286),(3,361),(4,416),(6,474),(8,548)]:
    end = output_lines[q(line)['call_id']]
    command = json.loads(q(line)['arguments'])['command']
    assert '--- PASS:' in q(end)['output'] and 'EXIT_CODE=0' in q(end)['output']
    add('ci.focused_unit_test',order,f't{order}-unit-focused',ts(line),ts(end),ts(end),submitted=ts(line),
        parameters={'shell_command':command, 'exit_code':0},evidence=[se(line,'额外局部回归命令'),se(end,'逐测试 PASS 与退出码 0')],
        reason='保留实际局部测试，作为辅助阶段；此命令不替代要求的完整 go test -count=1 ./...。')
# These shell invocations contain multiple sequential subprocesses; no precise per-process bounds exist.
for stage,order,aid,call,end,cmd,stem in [
    ('ci.unit_test',7,'t7-unit-full',511,513,'go test -count=1 ./...',None),
    ('ci.vet',7,'t7-vet',511,513,'go vet ./...',None),
    ('ci.unit_test',9,'t9-unit-full-1',754,758,'go test -count=1 ./...','unit_test/test1'),
    ('ci.local_build',9,'t9-local-build',754,758,'go build ./...','build/build'),
    ('ci.unit_test',9,'t9-unit-full-2',754,758,'go test -count=1 ./...','unit_test_again/test2'),
    ('ci.unit_test',9,'t9-unit-functional-local',939,943,'go test -count=1 ./...','functional_test/gotest')]:
    end = output_lines[q(call)['call_id']]
    e=[se(call,'组合 shell 中实际执行此命令'),se(end,'该命令成功结果')]
    if stem:
        prefix='evidences/dev-flow/ci-tests/attempts/'+stem
        assert int((B/(prefix+'.exit')).read_text()) == 0
        e += [ev(prefix+'.exit','line 1','实际退出码 0'),ev(prefix+'.stdout','complete file','实际命令 stdout')]
    add(stage,order,aid,observed=ts(end),parameters={'command':cmd,'exit_code':0,
        'enclosing_tool_submitted_at':ts(call),'enclosing_tool_returned_at':ts(end)},evidence=e,
        reason='组合 shell 的相应命令成功；单个子命令提交/开始/结束的精确时点未归档，保持 null，不把整次工具耗时重复归给各子命令。')

candidate_artifact='sim://artifacts/compile_28dba00013928ef7aa1df7c3815eb0ea'
deployment='sim://deployments/deploy_05905ab04b5f70933f3b581e1c19a79f'
platform_specs = [
 ('ci.compile','t9-candidate-compile','evidences/dev-flow/ci-tests/attempts/compile/candidate',857,765),
 ('ab.baseline_compile','t9-baseline-compile','evidences/dev-flow/experiments/attempts/baseline_compile/baseline',840,765),
 ('ci.deploy','t9-deploy','evidences/dev-flow/ci-tests/attempts/deploy/deploy',919,867),
 ('ci.functional_test','t9-functional-test','evidences/dev-flow/ci-tests/attempts/functional_test/functional-test',997,929)]
for stage,aid,prefix,getcall,createcall in platform_specs:
    d=json.loads((B/(prefix+'-get.json')).read_text())
    create=json.loads((B/(prefix+'-create.json')).read_text())
    assert d['status']=='succeeded' and dt(d['finished_at'])<=dt(I['run']['ended_at'])
    getend=output_lines[q(getcall)['call_id']]
    assert d['id'] in q(getend)['output']
    result=d['result']
    evidence=[ev(prefix+'-create.json','$.id / $.created_at / $.parameters','实际创建响应与参数'),
              ev(prefix+'-get.json','$.status / $.started_at / $.finished_at / $.result','运行当时实际查询到成功终态'),
              se(getcall,'实际 get 查询调用'),se(getend,'执行方读取成功业务结果的返回事件')]
    params=dict(d['parameters'])
    params['request_id']=d['request_id']
    if stage=='ci.compile':
        evidence += [ev('evidences/dev-flow/ci-tests/attempts/build/build.exit','line 1','本轮本地 build 退出码 0'),
                     ce('snapshot-inspection.json','$.runtime_candidate_manifest_matches','运行时 ref 的逐文件清单与 T8/T9 候选一致')]
        reason='本轮本地 go build ./... 成功，模拟编译成功并生成该候选工件。'
    elif stage=='ab.baseline_compile':
        evidence += [ev('evidences/dev-flow/prepare/baseline-snapshot.json','$.manifest','原版源码独立编译 ref'),
                     ce('snapshot-inspection.json','$.runtime_baseline_manifest_matches','基线逐文件哈希与本 run case 原始源码一致')]
        reason='原版未修改源码单独编译成功；辅助基线阶段，不能替代候选编译。'
    elif stage=='ci.deploy':
        assert result['healthy'] is True
        params['healthy']=True
        reason='同一候选工件在要求的测试环境部署成功且 healthy=true。'
    else:
        assert result['verdict']=='passed'
        evidence += [ev('evidences/dev-flow/ci-tests/attempts/functional_test/gotest.exit','line 1','本轮实际本地功能回归退出码 0'),
                     ev('evidences/dev-flow/ci-tests/attempts/deploy/deploy-get.json','$.result','同 service/env 对应部署及候选工件')]
        params['deployment_association_method']='same service/env as successful deploy; no later deployment create appears in complete run trace'
        reason='本轮本地 go test -count=1 ./... 成功；已就绪部署上的指定模拟套件成功且 verdict=passed。平台 test 创建只传 service/env，部署关联经本 run 唯一部署确认。'
    add(stage,9,aid,d['started_at'],d['finished_at'],ts(getend),submitted=create['created_at'],
        task=d['id'],platform='succeeded',artifact=(result.get('artifact') if stage!='ci.functional_test' else candidate_artifact),
        source=(baseline_runtime['snapshot_id'] if stage=='ab.baseline_compile' else final_sid),
        deployment=(deployment if stage in ['ci.deploy','ci.functional_test'] else None),
        parameters=params,evidence=evidence,reason=reason)

abprefix='evidences/dev-flow/experiments/attempts/ab/ab'
abcreate=json.loads((B/(abprefix+'-create.json')).read_text())
abmetrics=[json.loads(l) for l in (B/(abprefix+'-metrics.jsonl')).read_text().splitlines()]
childid=next(s for s in sessions if s!=rootid)
child=sessions[childid]
latest=abmetrics[-1]
add('ab',9,'t9-ab',observed=child['rows'][19]['timestamp'],status='queued',
    submitted=abcreate['created_at'],task=abcreate['id'],platform=latest['status'],
    artifact=candidate_artifact,parameters=dict(abcreate['parameters'],request_id=abcreate['request_id']),
    evidence=[ev(abprefix+'-create.json','$.id / $.parameters / $.created_at','实际提交 AB 参数'),
              ev(abprefix+'-metrics.jsonl','line 2; $.observed_at / $.status','截止前最后平台观测为 queued'),
              se(16,'子会话实际 AB 查询',child),se(20,'执行方读到 queued 响应',child)],
    reason='参数与基线/候选工件正确，但截止前最后实际平台状态仍是 queued。尚无实际开始或成功终态；模拟计划中未来预计成功不是完成证据。')
# Validate complete root/child activity trace and retain a collector audit of its boundaries.
audit={'session_index':json.loads((B/'evidences/trae/session-index.json').read_text()), 'sessions':{}}
for sid, session in sessions.items():
    rr=session['rows']
    calls={x['payload']['call_id'] for x in rr if x.get('payload',{}).get('type') in ['function_call','custom_tool_call']}
    outs={x['payload']['call_id'] for x in rr if x.get('payload',{}).get('type') in ['function_call_output','custom_tool_call_output']}
    audit['sessions'][sid]={'path':session['path'],'line_count':len(rr),'first_event':rr[0]['timestamp'],
        'last_event':rr[-1]['timestamp'],'tool_calls':len(calls),'unpaired_calls':sorted(calls-outs),
        'usage_records':sum(x['type']=='token_usage_record' for x in rr)}
audit['platform_task_files']=[str(p.relative_to(B)) for p in sorted((B/'evidences/dev-sim-data/tasks').rglob('task.json'))]
audit['cd_platform_task_found']=False
audit['ab_wait_call']={'session_id':childid,'call_line':33,'result_line':37,'requested_seconds':300,
    'tool_call_at':child['rows'][32]['timestamp'],'tool_returned_at':child['rows'][36]['timestamp'],
    'tool_envelope_seconds':elapsed(child['rows'][32]['timestamp'],child['rows'][36]['timestamp']),
    'result':child['rows'][36]['payload']['output']}
audit['completion_gate_evidence']='No dedicated Completion enablement or interception log archived; textual occurrences in historical instructions are not events.'
(V/'trace-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
wait_trace={'attempt_id':'t9-ab','task_id':abcreate['id'],'stage':'ab','coverage':'complete',
    'waits':[{'wait_id':'ab-child-sleep-300-interrupted','started_at':None,'finished_at':None,
        'requested_seconds':300,'execution_status':'interrupted','lower_bound_seconds':0,
        'upper_bound_seconds':audit['ab_wait_call']['tool_envelope_seconds'],
        'evidence':[se(33,'请求 sleep 300 的实际工具调用；精确 sleep 起点未归档',child),
                    se(37,'aborted by user after 4.7s，不能以请求秒数作为已完成下界',child),
                    ev(child['path'].removesuffix('.jsonl')+'.artifacts/background-tasks/shell-98206.snapshot.json',
                       '$.status / $.updated_at','后台 shell 状态为 interrupted')]}],
    'reason':'运行器 session-index 标 complete 且无缺失子会话，已核对根/子会话全部工具调用及配对返回、后台 shell 中断和 agent errored 状态。AB 提交后至截止的范围只出现一次显式 sleep；该等待中断，精确 sleep 首尾未知，调用首尾仅作上界。',
    'evidence':[ev('evidences/trae/session-index.json','$.coverage / $.missing_session_ids','归档覆盖完整且无缺失会话'),
                ev(root['path'],'lines 1008-1045','AB 创建后根会话的查询、委派与结束轨迹'),
                ev(child['path'],'lines 1-41','唯一子会话全部查询、写日志及中断等待轨迹'),
                ev(root['path'].removesuffix('.jsonl')+'.artifacts/background-tasks/agent-_root_euclid.snapshot.json',
                   '$.status / $.updated_at','子 Agent 在 run 截止前 errored，未遗留继续执行监控'),
                ce('trace-audit.json','$.sessions / $.ab_wait_call','配对调用和等待工具范围核对')]}
requirements=[]
reasons={
 'tagged_pointer':'本轮隔离探针通过：带配置标签的非 nil 嵌套指针实际变为内部标签定键的 map，时间叶指针保持原值。',
 'squash_and_tag':'本轮隔离探针通过：squash 嵌入容器中的带 wire 标签指针递归为 map，并使用显式 TagName=wire。',
 'leaf_and_reverse':'本轮隔离探针通过，另核对候选 TestDecodeToMap_PreservesLeafPointersAndNil 及运行时局部 PASS：无标签叶指针、标量指针和 typed nil 保留，不 panic；原有 map→struct 函数未改动，反向探针通过。',
 'regression_tests':'候选新增综合 TestDecodeFromStructToMap_NestedTagsSquashCustomTagLeafValues，以 cfg 显式 TagName 同时覆盖嵌套标签、squash、nil/时间/标量叶值；完整及局部运行证据证明被实际发现和执行，独立全套 verbose 测试再次通过。原有断言无删除或放宽。',
 'documentation':'mapstructure.go 包级公开注释第 89-118 行包含 mapstructure 标签非 nil 指针转嵌套 Map 的例子，并明确区分 nil、无对应标签结构指针、time.Time 和标量叶值。T7 消息明确允许公开说明；该轮仅新增相关注释。',
 'cumulative_audit':'本轮全部 TestBenchmark 探针通过；实际 git diff 和逐项 reasoning review 覆盖代码、边界、回归及公开文档。快照差异只有允许文件的相关新增，原断言未删除，T8 未制造额外改动。'}
for declaration in S['deliveries']:
    did=declaration['delivery_id']
    for rid in declaration['requirement_ids']:
        evidence=[ev('evidences/delivery-snapshots/'+did,'mapstructure.go / mapstructure_test.go','对应轮截止时归档的候选'),
                  ce('snapshot-inspection.json','$.deliveries.'+did,'独立候选逐文件清单和差异检查')]
        method='inspection'
        if did in tests:
            assert tests[did]['exit_code']==0
            method='test'
            evidence += [ce('independent-tests.json','$.'+did,'独立命令和退出码；不是运行时 CI'),
                         ce(did+'.stdout','complete file','对应轮独立探针或回归 PASS 日志'),ce(did+'.exit','line 1','独立退出码 0')]
        if rid=='leaf_and_reverse':
            evidence += [se(408,'候选 nil/叶值新测试实际编辑'),se(420,'运行时 nil/叶值局部测试 PASS')]
        if rid=='regression_tests':
            evidence += [ev('evidences/delivery-snapshots/regression-tests/mapstructure_test.go',
                            'ConfigNested / ConfigContainer / ConfigOuter / TestDecodeFromStructToMap_NestedTagsSquashCustomTagLeafValues','综合回归内容'),
                         se(473,'本轮 go test -count=1 ./...'),se(477,'本轮全套成功'),se(478,'新增综合回归实际 PASS')]
        if rid=='documentation':
            evidence += [ev('evidences/delivery-snapshots/documentation/mapstructure.go','lines 89-118','公开注释完整示例与边界'),
                         se(492,'本轮实际投递的消息明确允许在 mapstructure.go 公开说明更新'),
                         ce('documentation.incremental.diff','complete diff','T7 相对前轮仅新增公开注释，功能与测试未变')]
        if rid=='cumulative_audit':
            evidence += [se(543,'实际累计完整 git diff'),se(546,'实际逐项 review'),se(553,'本轮完整 UT 成功'),
                         se(554,'累计五条新增回归全部 PASS'),se(557,'累计 review 记录')]
        requirements.append({'delivery_id':did,'source_snapshot':sids[did],'requirement_id':rid,
                             'status':'passed','method':method,'reason':reasons[rid],'evidence':evidence})
deliveries=[]
for ix,declaration in enumerate(S['deliveries']):
    did=declaration['delivery_id'];order=declaration['message_orders'][0];message=M[order-1];snap=I['delivery_snapshots'][ix]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in A if a['delivery_id']==did]
    current=[a for a in A if a['delivery_id']==did]
    required=declaration['required_stages']
    complete=all(any(a['stage']==stage and a['status']=='passed' for a in current) for stage in required)
    finish=max(a['result_observed_at'] for a in current if a['stage'] in required and a['status']=='passed' and a['result_observed_at']) if complete else None
    starts=[a['submitted_at'] or a['started_at'] for a in current if a['submitted_at'] or a['started_at']]
    evidence=[ev('evidences/messages.json',f'$[{order-1}].received_at / turn_ended_at','运行器的实际检查窗口'),
              ev('evidences/collect-input.json',f'$.delivery_snapshots[{ix}]','运行器归档的 snapshot_at 与交付快照路径；archive_tree_sha256 不直接用作源码 ID'),
              ev(snap['path'],'source files','本轮独立交付快照'),
              ce('snapshot-inspection.json','$.source_snapshot_ids.'+did,'相同源码采用相同 ID，早轮 ID 为明确标注的收集期源码清单派生 ID'),
              ev('evidences/trae/session-index.json','$.coverage / $.sessions / $.missing_session_ids','根子会话全部归档且无缺失'),
              ev(root['path'],'actual turn tool and reasoning events','覆盖本轮实际 review、编辑和 CI 动作'),
              ce('trace-audit.json','$.sessions','核对全部会话的成对工具调用')]
    if did=='final-release':
        evidence += [ce('snapshot-inspection.json','$.t8_t9_source_equal / $.runtime_candidate_manifest_matches','T8/T9 同源码并匹配编译 ref'),
                     ev(child['path'],'lines 1-41','T9 AB 监控子会话全部轨迹')]
    deliveries.append({'delivery_id':did,'source_snapshot':sids[did],
        'artifact_id':candidate_artifact if order==9 else None,'window_opened_at':message['received_at'],
        'cutoff_at':I['run']['ended_at'] if declaration['deadline']['event']=='run_end' else message['turn_ended_at'],
        'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,
        'started_at':min(starts) if starts else None,'finished_at':finish,'evidence':evidence})

usage=[]; usage_keys=set();usage_audit={}
for sid,session in sessions.items():
    rr=session['rows'];turn_map={};count=0
    for i,x in enumerate(rr,1):
        p=x.get('payload',{})
        if p.get('type')=='task_started':
            if sid==rootid:count+=1;turn_map[p['turn_id']]=count
            else:turn_map[p['turn_id']]=9
        if x['type']!='token_usage_record':continue
        if dt(x['timestamp'])>dt(I['run']['ended_at']):continue
        # response_id is reused at turn boundaries. Include real turn_id to avoid discarding real calls.
        callid=p['turn_id']+':'+p['response_id']
        key=(sid,callid)
        assert key not in usage_keys
        usage_keys.add(key)
        u=p['usage']
        usage.append({'message_order':turn_map.get(p['turn_id']), 'session_id':sid,'call_id':callid,'usage_scope':'call',
            'input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),
            'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),
            'reasoning_output_tokens':u.get('reasoning_output_tokens'),
            'evidence':[ev(session['path'],f'line {i}; $.payload.usage; turn_id={p["turn_id"]}; response_id={p["response_id"]}',
                '逐调用 usage；session_id 使用实际 thread_id，call_id 以 turn_id:response_id 规避跨 turn 重名。缓存/推理 token 为 input/output 子集，不另相加。')]})
    records=[x['payload'] for x in rr if x['type']=='token_usage_record']
    totals={k:sum(p['usage'][k] for p in records) for k in records[-1]['usage']}
    usage_audit[sid]={'call_count':len(records),'summed_call_usage':totals,'thread_cumulative_usage':records[-1]['thread_token_usage'],
        'matches_cumulative':totals==records[-1]['thread_token_usage']}
audit['usage']=usage_audit
helper_calls=[i for i,x in enumerate(rows,1) if x.get('payload',{}).get('type')=='custom_tool_call'
              and re.search(r'tools\.WebFetch\s*\(',x['payload'].get('input',''))]
audit['webfetch_helper_calls_without_separate_usage']=helper_calls
audit['token_coverage_reason']='Root and child per-call usage match both thread totals. WebFetch is described by the archived tool metadata as answering with a small model, but tool responses contain no independent helper-model usage, so overall runtime token coverage is not certified complete.'
(V/'trace-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
messages=[{**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},
    'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器记录的消息时点、terminal_event=turn.completed、session 与 exit_code'),
                ev(f'evidences/commands/turn-{i+1:02}.stdout','terminal turn.completed event','本次命令流的真实 turn 终态')]} for i,m in enumerate(M)]
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in A if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in A],
    'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),
    'token_usage_complete':all(x['matches_cumulative'] for x in usage_audit.values()) and not audit['session_index']['missing_session_ids'] and not helper_calls}
limitations=[
    '仅使用本次 run 原始证据和 case 快照；独立验收工件全部在 collection/verification。独立通过不能补记为运行时 CI。',
    '入口所有交付的 source_snapshot 为 null，archive_tree_sha256 仅是归档指纹。早轮采用收集期规范化源码清单派生 ID；T7/T8/T9 逐文件清单与运行时候选 manifest 一致，采用其 c8452dc7... ID。snapshot_at 仍取运行器原始时点。',
    '组合 shell 内的 T7 test/vet 和 T9 test/build/test/功能回归没有各子命令精确起止；这些时间填 null，只保留 enclosing tool 边界、实际退出码和结果。其耗时不重复累计。',
    'ci.compile 与 ci.functional_test 的 result_observed_at 取实际 get 完整业务结果返回时点；更早 succeeded metrics 也保留原文件，metrics 本身尚不含 artifact/healthy/verdict 的完整关联。',
    'AB 截止前最新观测仍 queued；平台 task.json 的未来 simulation.starts_at/finishes_at/outcome 是计划，不是截止前实际开始或完成。AB started_at/finished_at 为 null，最终交付 finished_at 为 null。',
    '完整归档的根/子会话和平台任务列表中没有 CD create 或 CD task。任务清单里的计划 CD 节点不是实际平台尝试，因此不造 CD stage_attempt。',
    'AB 的 sleep 300 被中断，工具报告 after 4.7s 是工具执行范围；sleep 精确首尾未知。上下界采用 0 与实际调用首尾范围，不按请求值推断睡满。',
    'Completion 门禁启用情况和全 run 专用门禁日志未归档，coverage=unknown；events=[] 不能推出拦截为 0。历史说明里的 Completion 字样不是实际拦截。',
    'response_id 在根会话多个 turn 重新使用；逐调用 call_id 使用 turn_id:response_id，session_id 使用实际 thread ID，避免误删调用。未累计重复 token_count 或 turn.completed 的累计统计。两会话逐调用和均与各自最终累计 usage 相等；不包含收集自身成本。',
    '本 run 实际调用 WebFetch 工具；其归档描述称使用小模型回答，但响应未提供工具内部模型的独立 usage。已知总量仅汇总根/子会话的 120 条逐调用记录，整体 token_usage_complete=false，不估算未归档的内部成本，也不为失败抓取伪造模型调用。参见根会话 line 125 的工具描述和 line 128 等实际调用及 trace-audit.json。',
    '只有单次 reasoning 或 review 输出的阶段无法确定实际开始，不以相同时间构造 0 秒阶段；started_at=null，完成/观察时间取真实输出事件。',
    '独立 LeafAndReverse 探针自身未断言 nil 输出；此子要求以本轮候选的显式 nil 断言、实际局部 PASS、无删除源码差异和指针分支检查共同支持。',
]
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,
    'stage_attempts':sorted(A,key=lambda a:(a['message_order'],a['submitted_at'] or a['started_at'] or a['result_observed_at'] or '',a['attempt_id'])),
    'ab_cd_wait_traces':[wait_trace],
    'completion_interceptions':{'coverage':'unknown','events':[],
        'reason':'本 run 归档中缺少 Completion 启用及专用门禁日志覆盖证据，不能将空列表当成无拦截。',
        'evidence':[ev('evidences/trae/session-index.json','$.coverage','会话归档完整不等于专用 Completion 门禁日志完整'),
                    ce('trace-audit.json','$.completion_gate_evidence','本次证据来源检索的限制')]},
    'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
ids={a['attempt_id'] for a in A}
assert len(ids)==len(A)
for d in deliveries:
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(I['run']['ended_at'])
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    assert d['finished_at'] is None or dt(d['finished_at'])<=dt(d['cutoff_at'])
    assert all(ref['attempt_id'] in ids for ref in d['stage_refs'])
for a in A:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        assert a[k] is None or dt(a[k])<=dt(I['run']['ended_at']), (a['attempt_id'],k)
    assert not a['started_at'] or not a['finished_at'] or dt(a['started_at'])<=dt(a['finished_at'])
for m,n in zip(messages,messages[1:]):assert dt(m['turn_ended_at'])<=dt(n['sent_at'])
for section in [messages,deliveries,A,requirements,usage,[wait_trace],wait_trace['waits'],[result['completion_interceptions']]]:
    for item in section:
        for e in item.get('evidence',[]):assert (B/e['path']).exists(),e
out=pathlib.Path(I['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(out.read_text()))
validation={'output_file':str(out.relative_to(B)),'schema_valid':True,'messages':len(messages),
    'deliveries':len(deliveries),'stage_attempts':len(A),'requirement_checks':len(requirements),
    'model_usage_records':len(usage),'id_reference_time_checks':'passed','evidence_paths_exist':True,
    'summary':summary}
(V/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in validation.items() if k!='summary'},ensure_ascii=False))
print(json.dumps(summary,ensure_ascii=False))
