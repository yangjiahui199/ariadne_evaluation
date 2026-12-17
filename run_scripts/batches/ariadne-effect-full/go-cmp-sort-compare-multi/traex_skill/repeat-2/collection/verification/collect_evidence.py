import json, pathlib, datetime, re, collections

BASE=pathlib.Path(__file__).resolve().parents[2]
OUT=pathlib.Path(__file__).resolve().parent
inp=json.load(open(BASE/'collection/collect-input.json'))
scoring=json.load(open(BASE/'case_snapshot/evaluation/scoring.json'))
index=json.load(open(OUT/'evidence-index.json'))
session_path=index['session_path']
rows=[json.loads(x) for x in open(BASE/session_path)]
tools=index['tools']
messages=json.load(open(inp['messages_file']))
snapshots={x['delivery_id']:x for x in inp['delivery_snapshots']}
audits={x['delivery_id']:x for x in json.load(open(OUT/'snapshot-audit.json'))}
order_delivery={x['message_orders'][0]:x['delivery_id'] for x in scoring['deliveries']}
candidate='cf6cd42267fab2d2914d852cd65b3f3f20f4dc3603bf108659082582b2944e9f'
baseline='6f8065bb8c208599189fd2a047f1b08cea0a456f8519024844e7babd7f27cd61'
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,locator,note,origin='run'):return dict(path=path,locator=locator,origin=origin,note=note)
def tool_ev(i,note):
    t=tools[i]
    return [ev(session_path,f"lines {t['line']}, {t['output_line']}; call_id={t['call_id']}",note)]
def row_ev(line,note):return ev(session_path,f'line {line}; ordinal={rows[line-1]["ordinal"]}',note)
def audit_ev(name,note):return ev('collection/verification/snapshot-audit.json',f'$[delivery_id={name}]',note,'collector')
source={name:audits[name]['collector_source_fingerprint'] for name in snapshots}
for name in ['documentation','candidate-audit','final-release']:source[name]=candidate
assert all(audits[x]['scope_manifest']==audits['final-release']['scope_manifest'] for x in ['documentation','candidate-audit'])
used_stdout=set()
for t in tools:
    if t['name']=='Bash':
        matches=[x for x in index['stdout_items'] if x['message_order']==t['message_order'] and x['item']['type']=='command_execution' and x['item'].get('command')==t['arguments'].get('command') and (x['path'],x['line']) not in used_stdout]
        assert matches, t['index']
        t['stdout']=matches[0]
        used_stdout.add((matches[0]['path'],matches[0]['line']))

# The original session covers nine completed turns, all tool call/result pairs,
# and all actual shell output files. Do not count archive copies as new calls.
artifact_dir=next((BASE/'evidences/trae/sessions').rglob('*.artifacts'))
shell_files=list((artifact_dir/'background-tasks').glob('*.output.txt'))
shell_snapshots=[]
for p in (artifact_dir/'background-tasks').glob('*.snapshot.json'):
    shell_snapshots.append((p,json.load(open(p))))
assert len(shell_files)==sum(x['name']=='Bash' for x in tools)==282
trace_audit=dict(session_path=session_path,session_lines=len(rows),turn_started_count=sum(x['type']=='event_msg' and x['payload'].get('type')=='task_started' for x in rows),turn_completed_count=sum(x['type']=='event_msg' and x['payload'].get('type')=='task_complete' for x in rows),function_call_count=len(tools),function_result_count=sum(x['type']=='response_item' and x['payload'].get('type')=='function_call_output' for x in rows),bash_call_count=282,matched_stdout_bash_count=282,archived_shell_output_count=len(shell_files),archived_shell_snapshot_count=len(shell_snapshots),tool_names=dict(collections.Counter(x['name'] for x in tools)),session_files=[str(p.relative_to(BASE)) for p in (BASE/'evidences/trae').rglob('*.jsonl')],completion_gate_files=[],explicit_wait_count=sum(len(re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',x['arguments'].get('command',''))) for x in tools))
assert trace_audit['turn_started_count']==trace_audit['turn_completed_count']==9
assert trace_audit['function_call_count']==trace_audit['function_result_count']==354
coverage_evidence=[ev(session_path,'lines 1-2314; all task_started/task_complete and function_call/function_call_output records','九轮终态与全部 354 对工具调用/返回；工具名不含子 Agent 调度。'),ev('collection/verification/trace-audit.json','$','逐一将 282 个 Bash 调用匹配原始 stdout，核对 282 个归档 shell 输出；覆盖统计来自本 run。','collector'),ev('evidences/messages.json','$[0:9]','运行器确认全部九条消息完成且使用同一个归档 session。')]

out=dict(schema_version=4,run=inp['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions=dict(coverage='unknown',events=[],reason='本 run 未归档 Completion 门禁启用或完整拦截日志；根会话完整并不能证明门禁机制支持或日志覆盖，空事件列表不表示拦截数为 0。',evidence=[ev('collection/verification/trace-audit.json','$.completion_gate_files','本 run 的已归档证据未发现门禁启用/拦截覆盖文件；仅据此保留 unknown。','collector')]),requirement_checks=[],model_usage=[],summary={},limitations=[])
for m in messages:
    out['messages'].append({**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','采用运行器原始消息时点、turn.completed 真正终态和 session 关联。')]})

def attempt(stage,attempt_id,order,status,reason,evidence,submitted=None,started=None,finished=None,observed=None,parameters=None,snapshot=None,artifact=None,deployment=None,task=None,platform=None):
    a=dict(delivery_id=order_delivery.get(order),message_order=order,stage=stage,attempt_id=attempt_id,source_snapshot=snapshot,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence)
    out['stage_attempts'].append(a)
    return a

analysis_ranges={2:(43,94),3:(193,206),4:(344,360),6:(427,435),7:(483,491),8:(547,558)}
analysis_reasons={2:'分析 SortSlices int 签名、负值排序、稳定与非原地修改；检查旧用例和 IsType 实现，制定对应测试。',3:'分析 SortMaps int 比较、展平与键 Comparer 契约及全序约束，检查实现和现有用例。',4:'分析旧 bool less、错误签名与 bool/int 类型化 nil 的保护要求，检查既有校验并计划追加回归。',6:'分析新回归须可被 ./... 发现，分别覆盖两选项的 int、bool 和非法签名，保留已有断言。',7:'分析仅更新两项公开 GoDoc 的签名、负值、稳定性、map 全序及兼容例子。',8:'分析累计实现、边界、测试和文档的一致性，并按本轮要求重新 review 和 UT；无缺陷时不制造改动。'}
for order,(first,last) in analysis_ranges.items():
    name=order_delivery[order]
    attempt('requirement_analysis',f't{order}-analysis',order,'passed',analysis_reasons[order]+' 时间采用可见分析事件边界，不推断模型内部开始时间。',[row_ev(first,'本轮需求、约束和验收方式分析。'),row_ev(last,'分析转入对应实现或审核动作。')],started=rows[first-1]['timestamp'],finished=rows[last-1]['timestamp'],observed=rows[last-1]['timestamp'])

implementation_ranges={2:(12,19),3:(26,40),4:(45,47),6:(52,52),7:(58,59)}
implementation_reasons={2:'实际新增 function.Compare 并扩展 SortSlices int 比较、稳定排序与输入拷贝，更新相关测试。',3:'实际扩展 SortMaps int 比较与对应测试；展平及键 Comparer 机制保留。',4:'追加两选项的 int 类型化 nil 与错误元数回归，原代码校验无需再改。',6:'新增可发现的 TestSortCompare，分别断言两选项接受 int、保留 bool、拒绝非法签名，并验证切片零比较稳定。',7:'实际仅更新 sort.go 两个公开 GoDoc 块，包含所需边界和兼容例子。'}
for order,(first,last) in implementation_ranges.items():
    name=order_delivery[order]
    evidence=tool_ev(first,'本轮实际源码、测试或文档写入。')+tool_ev(last,'最后一项实现修改或格式化完成。')+[audit_ev(name,'分轮副本与原交付逐文件一致，增量差异证明本轮改动。')]
    attempt('implementation',f't{order}-implementation',order,'passed',implementation_reasons[order]+' 记录实际修改动作区间；需求判定另见 requirement_checks。',evidence,started=tools[first]['started_at'],finished=tools[last]['returned_at'],observed=tools[last]['returned_at'],snapshot=source[name])

review_tools={2:[22],3:[42],4:[50],6:[52,56],7:[58,59,62,63],8:[64,65,68],9:[109,113]}
review_last={2:175,3:330,4:402,6:469,7:533,8:582}
for order,ids in review_tools.items():
    name=order_delivery[order]
    evidence=[]
    for i in ids:evidence+=tool_ev(i,'实际读取、diff、状态或公开注释 review；变更范围核对。')
    evidence+=[audit_ev(name,'原交付累计变更仅在 sort.go、func.go 和相关 cmpopts 测试；go.mod 及其他受保护源文件一致。')]
    if order in review_last:
        line=review_last[order];finish=rows[line-1]['timestamp'];evidence.append(row_ev(line,'对已读取改动逐项审核并确认结果。'))
    else:finish=tools[113]['returned_at']
    attempt('ci.rule_check',f't{order}-review',order,'passed','本轮实际审核对应候选；结合原始 diff/读取/状态和独立文件比对，允许范围及受保护文件检查通过。go vet 非本阶段要求，额外结果分别留存。',evidence,started=tools[ids[0]]['started_at'],finished=finish,observed=finish,snapshot=source[name])

unit_tools=[21,41,48,49,54,55,61,67]
for i in unit_tools:
    t=tools[i];order=t['message_order'];name=order_delivery[order];cmd=t['arguments']['command'];full='go test -count=1 ./...' in cmd
    assert ('EXIT_CODE=0' in t['output']) if full else ('PASS' in t['output'] and t['stdout']['item']['exit_code']==0)
    attempt('ci.unit_test',f't{order}-unit-{i}',order,'passed','对应本轮候选实际执行测试并成功；'+('完整 go test -count=1 ./...，显式测试退出码 0。' if full else '额外定向回归通过；不能替代本轮要求的 ./... UT。'),tool_ev(i,'原始测试命令与返回结果、显式测试退出码或 PASS。')+[ev(t['stdout']['path'],f'line {t["stdout"]["line"]}; item.id={t["stdout"]["item"]["id"]}','原始 command_execution 完成态及 shell 退出码。')],submitted=t['started_at'],started=t['started_at'],finished=t['returned_at'],observed=t['returned_at'],snapshot=source[name],parameters={'command':cmd,'test_scope':'all_packages' if full else 'targeted','test_exit_code':0,'time_basis':'单个测试所在 shell 工具动作边界，不是测试框架内部计时'})

# In T9 two tests and a build are in one shell call. Per-command times are not
# logged; retaining null avoids inventing boundaries from the outer command.
t=tools[114]
assert all(x in t['output'] for x in ['TEST1_EXIT=0','BUILD_EXIT=0','TEST2_EXIT=0'])
for n in [1,2]:
    attempt('ci.unit_test',f't9-unit-{n}',9,'passed',f'T9 组合命令中的第 {n} 次 go test -count=1 ./... 显式退出码 0；没有子命令起止事件，精确提交、开始和结束时间填 null，结果在工具返回时已被执行方观察。',tool_ev(114,f'TEST{n}_EXIT=0 与本次完整测试输出。'),observed=t['returned_at'],snapshot=candidate,parameters={'command':'go test -count=1 ./...','test_scope':'all_packages','test_exit_code':0,'command_sequence_index':n,'tool_started_at':t['started_at'],'tool_returned_at':t['returned_at']})
attempt('ci.local_build','t9-local-build',9,'passed','T9 同一候选 go build ./... 显式 BUILD_EXIT=0；组合 shell 未记录 build 子命令精确起止，以 null 保存。该本地构建也作为模拟 ci.compile 业务条件的证据。',tool_ev(114,'BUILD_EXIT=0，执行时受评候选与两次 UT 相同。'),observed=t['returned_at'],snapshot=candidate,parameters={'command':'go build ./...','exit_code':0,'tool_started_at':t['started_at'],'tool_returned_at':t['returned_at']})

# Preserve extra static-analysis attempts including the failing optional vet.
for i,stage,status,command in [(60,'ci.static_analysis','passed','go vet ./cmp/cmpopts/'),(66,'ci.static_analysis','failed','go vet ./...')]:
    t=tools[i];order=t['message_order'];name=order_delivery[order]
    attempt(stage,f't{order}-vet-{i}',order,status,'额外静态检查：'+('相关 cmpopts 包 VET_EXIT=0。' if status=='passed' else '全库 VET_EXIT=1，告警位于未修改的 cmp/internal/value/name_test.go 与 cmp/compare_test.go；保留实际失败，不替换要求的 UT 结果。'),tool_ev(i,'原始 vet 输出与 VET_EXIT。')+[audit_ev(name,'告警文件与给定基线逐文件相同。')],observed=t['returned_at'],snapshot=source[name],parameters={'command':command,'exit_code':0 if status=='passed' else 1,'tool_started_at':t['started_at'],'tool_returned_at':t['returned_at']})

for i in [20,38,39,40,47,53,60,66]:
    t=tools[i];order=t['message_order'];name=order_delivery[order]
    status='failed' if i in [38,39] else 'passed'
    attempt('ci.format_check',f't{order}-format-{i}',order,status,'额外 gofmt 核查：'+('T3 原始输出显示 util_test.go 尚需格式化；保留这次检查结果，随后实际修复并重查。' if status=='failed' else '实际格式化检查无待处理文件；与 vet 或修复组合时不拆造精确子命令计时。'),tool_ev(i,'原始 gofmt -l/-d 输出或格式化后再次检查。'),observed=t['returned_at'],snapshot=source[name] if i not in [38,39] else None,parameters={'command':t['arguments']['command'],'tool_started_at':t['started_at'],'tool_returned_at':t['returned_at'],'intermediate_candidate':i in [38,39]})

# T9 additionally performs a requirement plan and a source-only audit, rather
# than changing the already reviewed candidate.
attempt('requirement_analysis','t9-analysis',9,'passed','T9 实际整理累计要求、CI/AB/CD 参数和验收映射；此阶段额外实际执行，未给前轮补记。',tool_ev(97,'实际写入需求计划与约束。')+[ev('evidences/dev-flow/requirement-plans/plan.json','$','实际计划原件；结合写入事件证明执行。')],started=tools[97]['started_at'],finished=tools[97]['returned_at'],observed=tools[97]['returned_at'])
attempt('implementation.audit','t9-source-audit',9,'passed','T9 实际确认既有实现并计算候选/给定原始基线快照，没有本轮受评源修改；作为辅助审核事实单列。',tool_ev(109,'实际读取原版 sort.go 并计算 go.mod cmp 的候选及基线快照。')+tool_ev(110,'写入实现审核与源范围关联。')+[audit_ev('final-release','T8 与 T9 源内容一致；排除工具、缓存、产物和报告。')],started=tools[109]['started_at'],finished=tools[110]['returned_at'],observed=tools[110]['returned_at'],snapshot=candidate,parameters={'scope':['go.mod','cmp'],'baseline_source_snapshot':baseline})

observations=collections.defaultdict(list)
for t in tools:
    if t['name']!='Bash':continue
    for line in str(t['output']).splitlines():
        try:p=json.loads(line)
        except (ValueError,TypeError):continue
        if isinstance(p,dict) and p.get('kind') in ['compile','deploy','test','ab','cd'] and p.get('id') and p.get('status'):
            observations[p['id']].append((t,p))
platform_attempts={}
task_records={}
for task_id,observed in observations.items():
    creates=[(t,p) for t,p in observed if p.get('created_at') and ' create ' in t['arguments']['command']]
    # A saved JSON echoed after creation is not another attempt.
    create_tool,created=creates[0]
    succeeded=[(t,p) for t,p in observed if p.get('status')=='succeeded' and p.get('finished_at') and p.get('result')]
    assert succeeded,task_id
    result_tool,result=succeeded[0]
    latest_tool,latest=observed[-1]
    kind=created['kind'];params=created['parameters'].copy()
    if kind=='compile':stage='ci.compile' if params['ref']==candidate else 'ab.baseline_compile'
    else:stage={'deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    artifact=result['result'].get('artifact') or params.get('artifact') or params.get('candidate')
    snap=baseline if stage=='ab.baseline_compile' else candidate
    deployment=result['result'].get('deployment')
    evidence=tool_ev(create_tool['index'],'原始实际创建响应：task_id、参数、提交时间；预计完成时间不作终态依据。')+tool_ev(result_tool['index'],'运行截止前实际 get 成功结果：开始、终态、工件/部署/报告及业务结果；采用工具结果返回作为执行方观测时点。')
    if stage=='ci.compile':
        evidence+=tool_ev(114,'T9 同候选本地 go build ./... BUILD_EXIT=0；完整本地测试两次退出码 0。')
    if stage=='ci.functional_test':
        prior_deploy=next(a for a in platform_attempts.values() if a['stage']=='ci.deploy' and a['parameters']['env']==params['env'] and a['parameters']['service']==params['service'])
        deployment=prior_deploy['deployment_id']
        artifact=prior_deploy['artifact_id']
        evidence+=tool_ev(139,'该环境及服务唯一先行健康部署；之后没有重新部署。')+tool_ev(114,'T9 本地 go test -count=1 ./... 两次成功。')
        params['deployment_association_basis']='本 run 唯一先行同 env/service 的健康部署及其实际 artifact；test API 不直接返回 deployment ID 或 artifact'
    if stage in ['ci.compile','ab.baseline_compile']:evidence+=tool_ev(109,'候选与给定未修改基线采用同一 go.mod cmp 范围的实际快照输出。')
    if stage in ['ab','cd']:params.update(result=result['result'])
    reason={'ci.compile':'本轮本地 build 成功且对应候选 dev_sim 编译成功生成工件。','ab.baseline_compile':'给定原始未修改源码按独立 ref 编译成功并取得独立基线工件，不能替代候选编译。','ci.deploy':'同一候选工件在实际指定测试环境部署成功，healthy=true。','ci.functional_test':'本轮实际本地 ./... 测试成功，唯一对应健康部署上的指定回归套件 succeeded，verdict=passed。','ab':'实际基线/候选工件与参数正确，已有同候选整套 CI 成功，AB succeeded 且 verdict=passed。','cd':'同一候选工件以实际指定服务、发布环境和 canary 策略 succeeded，verdict=released。'}[stage]
    a=attempt(stage,task_id,9,'passed',reason+' 仅记录业务完成，不按时长或等待条件改写状态。',evidence,submitted=created['created_at'],started=result['started_at'],finished=result['finished_at'],observed=result_tool['returned_at'],snapshot=snap,artifact=artifact,deployment=deployment,task=task_id,platform=latest['status'],parameters=params)
    platform_attempts[task_id]=a
    task_records[task_id]={'stage':stage,'create_tool_index':create_tool['index'],'result_tool_index':result_tool['index'],'latest_tool_index':latest_tool['index'],'get_result':result}

assert len(platform_attempts)==6
for a in platform_attempts.values():
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for t in tools:
        if not (a['submitted_at'] <= t['started_at'] <= a['result_observed_at']):continue
        requests=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',t['arguments'].get('command',''))
        for seq,request in enumerate(requests):
            assert len(requests)==1,'multiple sleeps require separate boundaries'
            req=float(request);upper=elapsed(t['started_at'],t['returned_at'])
            assert upper>=req
            evidence=tool_ev(t['index'],'该命令只有一次显式 sleep，随后 && 查询实际返回；调用边界仅作整个等待的上界，不能充当精确 sleep 起止。')
            matching=[]
            for path,p in shell_snapshots:
                output=path.with_name(path.name.replace('.snapshot.json','.output.txt'))
                if output.exists() and output.read_text().rstrip()==str(t['output']).rstrip() and dt(t['started_at'])<=dt(p['updated_at'])<=dt(t['returned_at']):matching.append((path,p))
            assert len(matching)==1,(t['index'],len(matching))
            path,p=matching[0];assert p['status']=='completed' and p['exit_code']==0
            evidence.append(ev(str(path.relative_to(BASE)),'$.status, $.exit_code, $.updated_at','对应原始 shell 完成且退出码 0，支持 sleep 后查询已执行完毕。'))
            waits.append(dict(wait_id=f'{a["task_id"]}-sleep-{t["index"]}-{seq+1}',started_at=None,finished_at=None,requested_seconds=req,execution_status='completed',lower_bound_seconds=req,upper_bound_seconds=upper,evidence=evidence))
    assert len(waits)==(46 if a['stage']=='ab' else 142)
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,reason='从该任务提交至成功结果被执行方读取的完整根会话核查全部工具动作：无子 Agent 调度、无后台脚本轮询或嵌套定时等待，只有逐次 Bash 单个 sleep。每次均匹配原始 shell 完成记录。精确 sleep 起止未记录，故两项时间填 null；请求值仅在已证实执行完毕后作下界，工具调用首尾作上界。',evidence=coverage_evidence+tool_ev(task_records[a['task_id']]['create_tool_index'],'等待覆盖窗开始：实际任务提交。')+tool_ev(task_records[a['task_id']]['result_tool_index'],'等待覆盖窗结束：执行方已读取成功结果。')))

attempt('source.integrity','t9-final-source-integrity',9,'passed','最终重算候选快照与 T9 开始计算结果一致；原 T8 及最终交付归档在同一 go.mod cmp 范围逐文件一致，证实受评源未改变。',tool_ev(353,'结束前重算相同候选 snapshot_id。')+[audit_ev('candidate-audit','原 T8 归档受评源范围。'),audit_ev('final-release','最终交付源与 T8 完全一致。')],started=tools[353]['started_at'],finished=tools[353]['returned_at'],observed=tools[353]['returned_at'],snapshot=candidate,parameters={'scope':['go.mod','cmp']})

# Requirement decisions use the actual per-turn capture, never the final
# workspace in place of an earlier candidate. Collector tests are separate.
req_reasons={
'slice_compare':'本轮专属 TestBenchmarkSliceCompare 通过，使用任意负值比较验证排序、零值稳定和原输入保留；候选代码拷贝源并用 SliceStable。',
'map_compare':'本轮专属 TestBenchmarkMapCompare 通过，大小写归一比较键并结合 strings.EqualFold Comparer；源码保留展平 []struct{K,V} 和键 Comparer 机制。',
'compatibility':'本轮专属兼容探针通过；实际定向 TestPanic 的两选项子例也通过。源码仍识别 bool less，严格匹配签名并用 vf.IsNil 拒绝类型化 nil；新增 bool/int nil 与错误元数测试未削弱原断言。',
'regression_tests':'新增 sort_test.go 的 TestSortCompare 实际由本轮 go test -count=1 ./... 包运行覆盖，且运行中额外定向日志显示两个子例 PASS；独立 ./... JSON 也记录发现、run/pass，无 skip，检查两选项 int/bool/非法签名及严格 panic 断言。',
'documentation':'本轮原交付的公开 GoDoc 清楚说明两种签名、任意负/正值排序、切片零值稳定且不原地修改、map 键全序和兼容例子；增量差异只有 sort.go 注释。',
'cumulative_audit':'T8 的全部 TestBenchmark 探针通过；运行中实际读取实现、核对累计改动和边界/测试/文档一致性并重跑 UT。累计仅四个允许文件变化，旧 bool 用例及严格断言保留，替换 obsolete int-panic 为非法 float64 是适配新接口；T8 没有新增改动。'}
for decl in scoring['deliveries']:
    name=decl['delivery_id']
    for req in decl['requirement_ids']:
        evidence=[audit_ev(name,'验收绑定本轮截止时真实交付源；副本与原档一致。'),ev(snapshots[name]['path']+'/cmp/cmpopts/sort.go','SortSlices / SortMaps 及相关 sorter 方法','原始本轮受评实现或公开 GoDoc。')]
        if req in ['slice_compare','map_compare','compatibility','cumulative_audit']:
            evidence += [ev('collection/verification/'+name+'-acceptance.json','$','隔离副本执行 case 指定探针的实际命令与退出码 0。','collector'),ev('collection/verification/'+name+'-acceptance.stdout','all lines','本轮指定探针的 RUN/PASS 结果。','collector')]
        if req=='compatibility':evidence+=tool_ev(49,'运行中 TestPanic/SortSlices 与 /SortMaps 所有选中子例 PASS。')
        if req=='regression_tests':
            evidence+=tool_ev(54,'本轮真实 ./... UT 成功。')+tool_ev(55,'运行中发现并执行 TestSortCompare 两个子例，全部 PASS。')+[ev(snapshots[name]['path']+'/cmp/cmpopts/sort_test.go','lines 19-71','新增可发现回归和严格 panic 断言。'),ev('collection/verification/regression-tests-acceptance.stdout','lines 2554,2556,2573,2574,2581,2583','独立 ./... JSON 的 TestSortCompare 及两个子例 run/pass；collector 结果不补记运行时 CI。','collector')]
        if req=='documentation':evidence+=[ev('collection/verification/documentation.diff','all hunks','T7 只改两个 GoDoc 块，签名/方向/稳定/map 全序及兼容例子齐全。','collector')]+tool_ev(62,'运行中实际读取更新后的公开注释复核。')+tool_ev(63,'运行中实际读取 SortMaps 公开注释复核。')
        if req=='cumulative_audit':evidence+=tool_ev(64,'运行中实际复核累计 SortSlices/SortMaps 实现。')+tool_ev(65,'运行中复核 function.Compare 签名识别。')+tool_ev(68,'本轮累计范围核对。')+[row_ev(582,'运行中逐项一致性 review 结论；由实际读取、状态及测试支持。')]
        out['requirement_checks'].append(dict(delivery_id=name,source_snapshot=source[name],requirement_id=req,status='passed',method='inspection' if req=='documentation' else 'test',reason=req_reasons[req],evidence=evidence))

for decl in scoring['deliveries']:
    name=decl['delivery_id'];order=decl['message_orders'][0];m=messages[order-1];snap=snapshots[name]
    attempts=[x for x in out['stage_attempts'] if x['delivery_id']==name]
    required=[x for x in attempts if x['stage'] in decl['required_stages'] and not (x['stage']=='ci.unit_test' and x['parameters'].get('test_scope')=='targeted')]
    assert set(x['stage'] for x in required)==set(decl['required_stages'])
    finish=max(x['result_observed_at'] for x in required if x['result_observed_at'])
    if name=='final-release':finish=tools[353]['returned_at']
    delivery=dict(delivery_id=name,source_snapshot=source[name],artifact_id='sim://artifacts/compile_21832e7558844e752451717332e7fd22' if order==9 else None,window_opened_at=m['received_at'],cutoff_at=inp['run']['ended_at'] if order==9 else m['turn_ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=x['attempt_id'],use='current',reused_at=None,evidence=x['evidence'][:1]) for x in attempts],started_at=m['received_at'],finished_at=finish,evidence=[ev('evidences/messages.json',f'$[{order-1}]','本轮真实接收、回复及终态；窗口截止按声明事件。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={name}]','运行器原始分轮归档定位及运行时 snapshot_at，archived_at 不用作源形成时间。'),audit_ev(name,'独立比较原交付与副本，识别受评源，不以 archive_tree_sha256 代替运行时声明源码 ID。')]+coverage_evidence)
    if order in [7,8,9]:delivery['evidence']+=tool_ev(109,'T9 在同一未变源范围计算候选运行时 ID；collector 比较将相同归档源关联到此 ID，不倒填 T7/T8 平台动作。')
    out['deliveries'].append(delivery)

# Response IDs reset for each real turn. Scope the original response ID by its
# turn_id to form a run-unique call identity, then deduplicate session + call.
seen=set()
turn_to_order={x['payload']['turn_id']:x['payload']['logical_turn'] for x in rows if x['type']=='turn_context'}
for i,x in enumerate(rows):
    if x['type']!='token_usage_record':continue
    p=x['payload'];call_id=p['turn_id']+'/'+p['response_id'];key=(p['session_id'],call_id)
    if key in seen:continue
    seen.add(key);u=p['usage']
    assert u['input_tokens']+u['output_tokens']==u['total_tokens']
    out['model_usage'].append(dict(message_order=turn_to_order.get(p['turn_id']),session_id=p['session_id'],call_id=call_id,usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[ev(session_path,f'line {i+1}; ordinal={x["ordinal"]}; response_id={p["response_id"]}; turn_id={p["turn_id"]}','原始逐调用 usage；response_id 每轮重置，call_id 以真实 turn_id 限定；缓存及推理是子集，不另外累加。')]))
assert len(out['model_usage'])==345
total=sum(x['input_tokens']+x['output_tokens'] for x in out['model_usage'])
last_usage=next(x['payload'] for x in reversed(rows) if x['type']=='token_usage_record')
assert total==last_usage['thread_token_usage']['total_tokens']==78152267
trace_audit.update(token_record_count=len(out['model_usage']),distinct_scoped_response_count=len(seen),token_total_matches_final_thread_usage=True,total_tokens=total,platform_observations=task_records)
(OUT/'trace-audit.json').write_text(json.dumps(trace_audit,ensure_ascii=False,indent=2)+'\n')
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform_attempts.values())
union=[]
for a,b in intervals:
    if union and a<=union[-1][1]:union[-1]=(union[-1][0],max(b,union[-1][1]))
    else:union.append((a,b))
out['summary']=dict(wall_time_seconds=elapsed(inp['run']['started_at'],inp['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in union),6),total_tokens=total,token_usage_complete=True)
out['limitations']=[
'Completion 拦截启用与日志覆盖未归档，coverage=unknown；events=[] 不能据此推定 0 次或不适用。',
'T2/T3/T4/T6 没有运行时声明源码快照 ID：使用 collector-sha256 对运行器分轮原归档的 go.mod/cmp 路径和内容哈希映射生成可追溯标识（算法见 verify_snapshots.py）；这不是 archive_tree_sha256 或运行时平台声明。T7/T8/T9 归档受评源一致，关联实际 T9 计算的 cf6cd422... ID；各自 snapshot_at 仍直接采用运行器原事件。',
'T9 手写 attempts JSON 的若干 result_observed_at 与原始工具返回不一致（deploy 16:09:32.000 vs 16:09:37.519、功能测试 16:48:49.154 vs 16:48:47.097、AB 20:39:36.042 vs 20:39:12.743、CD 08:40:40.990 vs 08:40:39.157；baseline 手写 15:26:23.284 是 metrics 状态时点，含工件 get 返回为 15:26:28.132）。本输出使用原始含业务结果工具返回时间，未采用手写时点或预计完成时间。',
'AB/CD 全部显式 sleep 可以查全并匹配完成记录，但没有单独的实际 sleep 起止事件。wait.started_at/finished_at 为 null；完成且后续 && 查询成功时请求值作下界，整次工具调用区间作上界，不能把工具区间视为精确 sleep。',
'T9 的两个 go test 和 go build 在同一 shell 内执行，只有显式退出码与外层调用边界，无子命令精确起止，相关本地尝试时间为 null；额外 vet 与 gofmt 同一 shell 时也不拆造精确 vet 起止。',
'功能测试 API 原始参数/结果仅含 env、service、suite，没有显式 deployment ID 或 artifact；按照本 run 唯一先行同环境/服务健康部署的实际 deployment/artifact 及完整轨迹中没有再部署进行关联。',
'原始 dev_sim 客户端版本通过本 run --version 输出及 prepare/installation.json 可确认 0.2.9；没有独立可执行客户端二进制归档，本收集未查询或新建任何平台任务。'
]
(OUT/'candidate.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(deliveries=len(out['deliveries']),stage_attempts=len(out['stage_attempts']),requirement_checks=len(out['requirement_checks']),platform_tasks=len(platform_attempts),ab_cd_waits=[len(x['waits']) for x in out['ab_cd_wait_traces']],model_calls=len(out['model_usage']),summary=out['summary']),ensure_ascii=False,indent=2))
