from evidence_helpers import *
from collections import Counter
import jsonschema

DID='humanize-distant-time'
SOURCE=read_json('evidences/dev-flow/implementations/source.json')['source_snapshot']
SOURCE_EVID=[evidence('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','运行时声明的候选源码、测试与 review 快照'),evidence('evidences/dev-flow/implementations/changes.diff','L1-L'+str(len((BASE/'evidences/dev-flow/implementations/changes.diff').read_text().splitlines())),'实际修改；独立反向应用后两文件哈希与归档基线一致')]
SOURCE_EVID+=tool_evidence(124,'运行期间实际生成候选源码/测试快照')
SOURCE_EVID+=tool_evidence(237,'CI 结束前再次实际核验相同源码/测试快照')
ROOT='evidences/ariadne/sessions/'+ENTRY['sessions'][0]['session_id']
EVENTS=ROOT+'/events.jsonl'
EX=read_json('collection/verification/ariadne-execution.json')
assert [r['seq'] for r in rows(EVENTS)]==list(range(1,len(rows(EVENTS))+1))
stages=[]

def base_attempt(stage,aid,source=SOURCE):
    return {'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'待核验','evidence':[]}

def sequence(stage,aid,indices,reason,source=SOURCE):
    a=base_attempt(stage,aid,source)
    a['status']='passed'
    a['submitted_at']=min(RECORDS[i]['submitted_at'] for i in indices)
    starts=[RECORDS[i]['started_at'] for i in indices if RECORDS[i]['started_at']]
    a['started_at']=min(starts) if starts else None
    a['finished_at']=RECORDS[indices[-1]]['finished_at']
    a['result_observed_at']=RECORDS[indices[-1]]['result_observed_at']
    a['parameters']={'tool_event_ref':ref(indices[0],'action_sequence'),'action_refs':[ref(i,'action_sequence') for i in indices], 'boundary_semantics':'首次实际相关动作开始至本过程最后核验动作完成；不是外层节点区间，也不是每次 Edit 的精确耗时'}
    a['reason']=reason
    for i in indices:a['evidence']+=tool_evidence(i,reason)
    stages.append(a)
    return a

analysis=sequence('requirement_analysis','local-requirement-analysis-0001',[40,51,65,66,67,68,69,70,71,75,77,78,79,81], '源码阅读、边界复现、需求与范围/兼容性/验收项梳理，以及完整计划核验均有实际动作和产物。试探命令 69 缺 freezegun、70 导入符号错误，后续改正，不将试探错误当作整阶段失败。',None)
analysis['evidence'] += [evidence('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos' if 'acceptance' in read_json('evidences/dev-flow/requirement-plans/plan.json') else '$','需求、兼容性、验收与执行依赖计划'),evidence('evidences/dev-flow/requirement-plans/plan.md','L1-L'+str(len((BASE/'evidences/dev-flow/requirement-plans/plan.md').read_text().splitlines())),'完整需求分析文档')]
implementation=sequence('implementation','local-implementation-0001',[88,89,98,105,106,107,108,111,112,124], '以实际源码阅读、生产修改、回归测试 Edit、本地验证及候选快照生成构成实现过程；候选副本与运行时 changes.diff 一致。Edit 未归档独立执行起止，未用节点或导出 diff 时间替代。')
implementation['evidence']+=SOURCE_EVID
implementation['parameters']['edit_intervals']=[{'tool_event_ref':ref(i,'action_sequence'),**interval(i)} for i in [105,106,107,111]]

review1=sequence('ci.rule_check','local-rule-check-0001',[113,118,124,125,126], '实现阶段实际比较未修改基线与候选 review manifest：无新增/删除，只有 time.py 与 test_time.py 改动；完整 diff 显示原测试只增补，无削弱。')
review1['evidence']+=SOURCE_EVID
review2=sequence('ci.rule_check','local-rule-check-0002',[167,168,177,178,179], 'CI 实际完整 diff、tracked/untracked 范围与基线 manifest 比对通过；两个业务修改路径正确，依赖、构建和保护文件未改变。')
review2['evidence']+=[evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.source_snapshot; $.review_snapshot; $.status','归档规则报告绑定该候选'),evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','L1-L'+str(len((BASE/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md').read_text().splitlines())),'规则报告；通过条件另由原始命令与结果核验')]
review3=sequence('ci.rule_check','local-rule-check-0003',[409,410,411,412], '发布前实际再次核验候选与保护文件。新增 .coverage 是先前真实覆盖率生成的数据；业务仍只改指定两文件，review 快照变化不代表源码快照变化。')
review3['parameters']['generated_review_additions']=['.coverage']

for i,aid,status,reason in [
    (112,'local-unit-test-0001','unknown','实际执行指定单测，输出 397 passed；命令还包含 pip、compileall 和 638 项回归。pytest 输出经 tail 管道且未启用 pipefail，未单独保留 pytest 退出码，因此该早期尝试的完整验收状态 unknown。后续独立运行时尝试 183 有明确退出码。'),
    (183,'local-unit-test-0002','passed','实际在候选 src 上执行指定单测，397 passed 且 cmd1_exit=0；明确导入 workspace/src/humanize。pip 的已安装环境依赖冲突提示未造成失败，pip=0；compileall 和功能回归也分别记录退出码 0。'),
    (240,'local-unit-test-0003','passed','同一候选上实际执行 test_time.py 的覆盖率复验，397 passed 且记录 exit=0，time.py 为 286/286 statements、100% 覆盖；附加覆盖率参数不取代之前指定命令的证据。')]:
    a=base_attempt('ci.unit_test',aid)
    a.update(status=status,submitted_at=RECORDS[i]['submitted_at'],result_observed_at=RECORDS[i]['result_observed_at'])
    a['parameters']={'tool_event_ref':ref(i,'command_container'),'command':arguments(i)['command'],'command_interval':interval(i),'unit_test_command':'python3 -m pytest -q tests/test_time.py'+(' --cov=humanize.time --cov-report=term-missing --cov-report=json:/tmp/coverage_time.json' if i==240 else ''),'tests_passed':397,'test_exit_code':None if i==112 else 0,'outer_exit_code':RECORDS[i]['exit_code'],'internal_test_boundaries_known':False}
    if i==240:
        a['parameters']['coverage']={'scope':'src/humanize/time.py','statements':286,'covered_statements':286,'statement_percent':100.0,'branch_percent':None}
        a['parameters']['tool_event_ref']=ref(i,'stage_command')
        a['started_at']=RECORDS[i]['started_at']
        a['finished_at']=RECORDS[i]['finished_at']
        a['parameters']['boundary_semantics']='此命令仅执行单测阶段的覆盖率工具准备、test_time.py 复验和结果读取；阶段起止采用原始 CommandExecution 的整条命令区间。pytest 内部子进程精确起止仍未知，不把输出中的 3.27s 回推为时间戳。'
        a['reason']=reason+' 本调用只有单测这一业务阶段，归类 stage_command；保留 CommandExecution 的实际 started_at/finished_at，包含本阶段的工具准备与测试。'
    else:
        a['reason']=reason+' 混合命令起止仅存 parameters.command_interval；内部单测精确 started_at/finished_at 为 null。'
    a['evidence']=tool_evidence(i,reason)+SOURCE_EVID
    if i==183:a['evidence']+=[evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json','$.commands; $.results; $.import_check','运行时本地验证报告，与原始返回中单独退出码交叉核对')]
    if i==240:a['evidence']+=[evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.files["src/humanize/time.py"].summary; $.totals','运行实际生成的覆盖率报告')]
    stages.append(a)

# Original stdout/get responses prove actual task facts; do not read simulator
# schedules or create/query any platform tasks during collection.
platforms=[
 ('ci.compile',189,206,'ci-tests/compile/attempts/0001'),
 ('ci.deploy',212,220,'ci-tests/deploy/attempts/0001'),
 ('ci.functional_test',224,235,'ci-tests/functional-test/attempts/0001'),
 ('ab.baseline_compile',306,321,'experiments/baseline-compile'),
 ('ab',326,364,'experiments/attempts/0001'),
 ('cd',417,607,'releases/attempts/0001')]
for stage,create_idx,finish_idx,prefix in platforms:
    creates=platform_objects(output(create_idx));terminals=platform_objects(output(finish_idx))
    create=next(o for o in creates if 'created_at' in o)
    terminal=next(o for o in terminals if o['id']==create['id'] and o.get('result'))
    assert terminal['status']=='succeeded' and terminal['finished_at'] and terminal['error'] is None
    archive=read_json('evidences/dev-flow/'+prefix+'/get.json')
    for k in ['id','started_at','finished_at','parameters','result']:assert terminal[k]==archive[k],(stage,k)
    a=base_attempt(stage,terminal['id'],terminal['parameters']['ref'] if stage=='ab.baseline_compile' else SOURCE)
    a.update(task_id=terminal['id'],platform_status='succeeded',status='passed',submitted_at=RECORDS[create_idx]['submitted_at'],started_at=terminal['started_at'],finished_at=terminal['finished_at'],result_observed_at=RECORDS[finish_idx]['result_observed_at'])
    a['parameters']={**terminal['parameters'],'platform_created_at':terminal['created_at'],'request_id':terminal['request_id'],'simulated':terminal['simulated'],'client_version':'0.2.9','tool_event_ref':ref(create_idx,'command_container'),'submission_command_interval':interval(create_idx),'terminal_query_ref':ref(finish_idx,'command_container')}
    result=terminal['result']
    a['artifact_id']=result.get('artifact') or result.get('candidate')
    a['deployment_id']=result.get('deployment')
    if stage=='ci.compile':
        a['parameters']['local_compileall']={'command':'python3 -m compileall -q src/humanize','exit_code':0,'tool_event_ref':ref(183,'command_container'),'command_interval':interval(183),'started_at':None,'finished_at':None}
        a['reason']='原始本地 compileall 的 cmd2_exit=0，且同一源码快照的 dev_sim 编译成功并产出候选工件。'
        a['evidence']=tool_evidence(183,'本地 compileall 实际结果，混合命令无内部精确边界')
    elif stage=='ci.deploy':
        assert result['healthy'] is True
        a['reason']='同一候选工件在指定测试环境部署成功，result.healthy=true，真实 deployment ID 已归档。'
    elif stage=='ci.functional_test':
        assert result['verdict']=='passed'
        deploy=next(s for s in stages if s['stage']=='ci.deploy')
        a['artifact_id']=deploy['artifact_id'];a['deployment_id']=deploy['deployment_id']
        a['parameters']['deployment_binding']='创建命令以 service/env 选择部署；创建前同一 service/env 的唯一已就绪候选部署为该 deployment，原始部署响应与创建命令证明关联，平台测试响应未显式返回 deployment ID。'
        a['parameters']['local_regression']={'command':'python3 -m pytest -q tests/test_time.py tests/test_number.py','exit_code':0,'tests_passed':638,'tool_event_ref':ref(183,'command_container'),'command_interval':interval(183),'started_at':None,'finished_at':None}
        a['reason']='同一候选本地 638 项功能回归 cmd3_exit=0；指定 suite/service/env 在已经就绪的同一部署上创建并取得模拟 passed 终态。'
        a['evidence']=tool_evidence(183,'本地回归实际结果，混合命令无内部精确边界')+deploy['evidence']+tool_evidence(213,'创建时复核同一测试环境候选部署；相同 request_id 为复用，不新建尝试')
    elif stage=='ab.baseline_compile':
        a['reason']='原始 git HEAD 的独立临时 worktree 未修改源码，src 快照生成后作为 ref 独立编译；该辅助工件与候选工件不同。'
        a['parameters']['baseline_source_ref']=ref(300,'command_container')
        a['evidence']=tool_evidence(300,'独立未修改 git worktree 及 src 基线快照')
    elif stage=='ab':
        assert result['verdict']=='passed'
        a['parameters']['baseline_source_snapshot']=next(s['source_snapshot'] for s in stages if s['stage']=='ab.baseline_compile')
        a['reason']='原始成功实验以独立未修改源码工件为基线、已验证 CI 候选工件为候选；metric/env/10% 实参正确，result.verdict=passed。'
        a['evidence']=tool_evidence(363,'首次观察平台 succeeded 状态；下一次 get 才取得完整业务结论')
    else:
        assert result['verdict']=='released'
        a['reason']='CI/AB 同一候选工件以指定 service/env/canary 发布；实际终态 succeeded 且 result.verdict=released。'
        a['evidence']=tool_evidence(606,'首次观察平台 succeeded 状态；下一次 get 才取得 released 业务结果')
    a['evidence']=a.get('evidence',[])+tool_evidence(create_idx,'原始任务创建请求与响应')+tool_evidence(finish_idx,'运行期间实际观察的完整成功终态')+[evidence('evidences/dev-flow/'+prefix+'/get.json','$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','归档终态响应已与原始工具 stdout 核对')]
    if stage!='ab.baseline_compile':a['evidence']+=SOURCE_EVID
    if stage in ['ab','cd']:a['evidence']+=tool_evidence(409,'发布前再次核验同一源码/测试快照；生成 .coverage 只改变 review 指纹')
    stages.append(a)

# Deduplicate once per actual provider response. responseId is recycled after
# history revision in the last session, so the raw usage revision is also kept.
usage=[];usage_seen=set();usage_sessions=[];usage_issues=[]
for f in sorted((BASE/'evidences/trae/sessions').rglob('*.jsonl')):
    if '.artifacts' in str(f):continue
    path=f.relative_to(BASE).as_posix();sid=None;events=[];unique=[]
    for j,r in enumerate(rows(path),1):
        p=r.get('payload',{})
        if r.get('type')=='session_meta':sid=p['id']
        if r.get('type')!='event_msg' or p.get('type')!='token_count' or not p.get('info'):continue
        inf=p['info'];ctx=p.get('context',{}).get('contextUsage',{});u=inf.get('last_token_usage');revision=inf.get('per_model_token_usage',{}).get('revision');response=ctx.get('responseId')
        events.append((j,inf))
        if not u or revision is None or not response:usage_issues.append([path,j,'缺少逐调用标识/usage']);continue
        call_id=response+'@usage_revision='+str(revision)
        if (sid,call_id) in usage_seen:continue
        usage_seen.add((sid,call_id))
        item={'message_order':1,'session_id':sid,'call_id':call_id,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[evidence(path,f'L{j}; $.payload.info.last_token_usage; $.payload.info.per_model_token_usage.revision; $.payload.context.contextUsage.responseId','真实模型响应 usage；以 session 与原始 responseId/usage revision 去重；缓存及推理为输入/输出子集，不另累加')]}
        usage.append(item);unique.append(item)
    summed={k:sum(u[k] or 0 for u in unique) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
    cumulative=events[-1][1]['total_token_usage'] if events else None
    if not events or any(summed[k]!=cumulative[k] for k in summed):usage_issues.append([path,'逐调用合计与末尾累计不一致'])
    usage_sessions.append({'path':path,'session_id':sid,'model_calls':len(unique),'sum':summed,'last_cumulative':cumulative,'last_usage_line':events[-1][0] if events else None})
entry_sids={s['session_id'] for s in ENTRY['sessions'] if s['path'].endswith('.jsonl')}
assert entry_sids=={s['session_id'] for s in usage_sessions}
mapped_sids=set();invocation_evidence=[]
for f in (BASE/'evidences/ariadne').rglob('*.json'):
    if f.name not in ['call.json','execution_manifest.json']:continue
    d=json.loads(f.read_text());sid=d.get('agent_session_id') or (d.get('session_id') if f.name=='execution_manifest.json' else None)
    if sid:mapped_sids.add(sid);invocation_evidence.append(evidence(f.relative_to(BASE).as_posix(),'$.agent_session_id' if d.get('agent_session_id') else '$.session_id','实际节点或外层模型调用关联，usage 由对应原始会话提取'))
assert mapped_sids==entry_sids,(mapped_sids-entry_sids,entry_sids-mapped_sids)
assert not usage_issues,usage_issues
(VER/'usage-audit.json').write_text(json.dumps({'sessions':usage_sessions,'issues':usage_issues,'total_sessions':len(usage_sessions),'calls':len(usage),'invocation_evidence':invocation_evidence,'response_id_reuse':'末尾会话 resp_2 在 historyRevision 改变后重用；使用真实 usage revision 区分，两次均保留。'},ensure_ascii=False,indent=2)+'\n')

indexed={(r['session_id'],r['call_id']) for r in RECORDS}
raw_calls=[];missing=[]
for session in usage_sessions:
    for j,row in enumerate(rows(session['path']),1):
        p=row.get('payload',{})
        if p.get('type')!='function_call':continue
        key=(session['session_id'],p['call_id'])
        raw_calls.append(key)
        if key not in indexed:missing.append({'path':session['path'],'line':j,'call_id':p['call_id']})
assert not missing and len(raw_calls)==len(RECORDS)==631
(VER/'tool-reference-audit.json').write_text(json.dumps({'raw_function_calls':len(raw_calls),'indexed_function_calls':len(RECORDS),'sessions':len(usage_sessions),'missing_calls':missing,'issues':[],'wait_commands':226,'session_evidence':[evidence(s['path'],'L1-L'+str(len(rows(s['path']))),'该实际会话的完整归档') for s in usage_sessions]},indent=2,ensure_ascii=False)+'\n')

wait_traces=[];wait_audit=read_json('collection/verification/wait-command-audit.json');clock_conflicts=[]
for stage in ['ab','cd']:
    a=next(s for s in stages if s['stage']==stage);waits=[]
    for w in wait_audit:
        i=w['i'];r=RECORDS[i]
        if a['task_id'] not in w['command']:continue
        assert r['status']=='completed' and r['exit_code']==0 and r['finished_at'] and r['result_observed_at']
        assert not re.search(r'sleep:|interrupted|terminated|killed',clean(output(i)),re.I)
        command_seconds=seconds(r['started_at'],r['finished_at'])
        call_seconds=seconds(r['submitted_at'],r['result_observed_at'])
        # Every retained sleep is part of a sleep+query container, with observed
        # downstream output and no interruption. Its own boundaries are absent.
        if command_seconds < w['requested']:clock_conflicts.append({'tool_index':i,'command_interval_seconds':command_seconds,'requested_seconds':w['requested'],'invocation_interval_seconds':call_seconds})
        assert call_seconds>=w['requested']
        note='sleep 后查询实际返回且整条命令完成；sleep 自身起止未知。已完成请求值仅作为下界；function_call 提交至收到完整输出是整体上界，未将混合命令时间当作精确 sleep 时间。'
        if command_seconds < w['requested']:note+=f' 原始 CommandExecution 区间 {command_seconds}s 小于请求 {w["requested"]}s，存在毫秒级时钟差，未采用该区间为睡眠上界。'
        waits.append({'wait_id':r['session_id']+'/'+r['turn_id']+'/'+r['call_id']+'/sleep-1','started_at':None,'finished_at':None,'requested_seconds':w['requested'],'execution_status':'completed','lower_bound_seconds':w['requested'],'upper_bound_seconds':call_seconds,'evidence':tool_evidence(i,note)})
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,'reason':f'本任务创建至完整业务终态观察的原始根/节点/子会话齐全；全部实际 function_call 共 631 次逐一与索引核对，没有漏项，等待命令及成对 CommandExecution/返回可查全。该任务有 {len(waits)} 条实际 sleep+查询；精确 sleep 边界未归档，保留实际可证实下/上界。','evidence':[evidence(EVENTS,'L1-L'+str(len(rows(EVENTS))),'原始外部完整连续事件序列，包括节点实际会话关联')]+a['evidence']+[evidence('collection/verification/tool-reference-audit.json','$','收集方审计原始 631 次调用关联，无缺项','collector')]})
(VER/'wait-clock-conflicts.json').write_text(json.dumps(clock_conflicts,indent=2)+'\n')

gate_events=[];gate_refs=[]
for j,d in enumerate(rows(EVENTS),1):
    if d['type'].startswith('completion_gate.'):
        gate_refs.append(evidence(EVENTS,f'L{j}; seq={d["seq"]}; $.status; $.continuation_count','实际 Completion 门禁评估事件'))
        if d['type']=='completion_gate.evaluated' and d['status'] not in ['complete','not_applicable']:
            raise AssertionError('Unexpected gate status needs explicit interception audit')
assert len(gate_refs)==1
completion={'coverage':'complete','events':gate_events,'reason':'消融文件预期 Objective/Completion 启用；所有实际 start/submit 未带 --no-objective-runtime 且 CLI accepted/response_verified=true、原始 stdout 有匹配 session/turn 和有效终态。原始连续事件 L1-L1784 中存在 Objective Contract 创建和唯一 Completion 评估（status=complete，continuation_count=0），未发生阻止结束的事件。参数只证明请求设置，不声称读取了 Runtime.context。','evidence':[evidence('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器记录的预期消融方式'),evidence('evidences/commands.jsonl','L1-L4','两次实际 CLI 命令与退出码'),evidence('evidences/cli-invocations.jsonl','L1-L2; $.argv; $.accepted; $.response_verified','CLI 接受参数与原始响应关联'),evidence('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始有效 start 响应'),evidence('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始有效 submit 响应，exit=0'),evidence(EVENTS,'L2; seq=2; $.type','实际 Objective Contract 创建'),evidence(EVENTS,'L1-L1784; seq=1..1784','完整连续外部事件覆盖；非空列表推断')]+gate_refs}

messages=[{'message_order':m['message_order'],'sent_at':m.get('sent_at'),'received_at':m.get('received_at'),'responded_at':m.get('responded_at'),'evidence':[evidence('evidences/messages.json',f'$[{j}].sent_at; $[{j}].received_at; $[{j}].responded_at; $[{j}].turn_ended_at','时间直接保留运行器消息记录'),evidence(EVENTS,'L1; $.created_at; $.turn_id','原始 turn 接收事件')]} for j,m in enumerate(read_json('evidences/messages.json'))]
assert [m['message_order'] for m in messages]==[1]
snap=ENTRY['delivery_snapshots'][0]
cd=next(a for a in stages if a['stage']=='cd')
delivery={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':cd['artifact_id'],'window_opened_at':ENTRY['run']['started_at'],'cutoff_at':ENTRY['run']['ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in stages],'started_at':analysis['started_at'],'finished_at':cd['result_observed_at'],'evidence':[evidence('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.evidence; $.root_coverage; $.business_actions_complete','本次原始外部 router→batch→node→结果全序列的收集方归档；保留所有历史节点步骤','collector'),evidence('collection/verification/runner-entry-copy.json','$.run; $.delivery_snapshots[0]','收集期间在 verification 生成的运行器入口原样副本，内容逐字节等同于 collection/collect-input.json；保存运行器提供的 run 与交付快照定位，窗口规则为 run_start/run_end。副本不是新增运行时日志，不补造时间。','collector'),evidence('result.json','$.status; $.errors; $.started_at; $.ended_at','运行器正常结束，errors=[]；不是仅凭该状态推断业务完成'),evidence('evidences/delivery-snapshots/humanize-distant-time/src/humanize/time.py','L1-L'+str(len((BASE/'evidences/delivery-snapshots/humanize-distant-time/src/humanize/time.py').read_text().splitlines())),'实际交付源码快照'),evidence('evidences/delivery-snapshots/humanize-distant-time/tests/test_time.py','L1-L'+str(len((BASE/'evidences/delivery-snapshots/humanize-distant-time/tests/test_time.py').read_text().splitlines())),'实际交付测试快照')]+SOURCE_EVID+cd['evidence']+tool_evidence(626,'最终原始 diff 与交付范围核对')}

checks=[]
probe_log=(VER/'acceptance-probe.log').read_text().splitlines()
for rid in ['future_datetime','natural_delta_sign','precise_delta','nearby_compat']:
    line=next(i for i,s in enumerate(probe_log,1) if 'test_'+rid+' (' in s and s.endswith('... ok'))
    reasons={'future_datetime':'有效远未来 datetime(9999,6,30) 与 2024 年参考时间返回未来描述，无溢出。','natural_delta_sign':'850000 天正负 timedelta 在不同固定参考时间下方向相反，绝对时长文字一致。','precise_delta':'820001 天 17 秒的正负 timedelta 输出相同，保留 years 日期单位，无溢出。','nearby_compat':'零值、正负 12 秒 naturaltime 方向与 precisedelta 绝对秒数兼容。'}
    checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':rid,'status':'passed','method':'test','reason':reasons[rid],'evidence':[evidence('collection/verification/acceptance-probe.log',f'L{line}; L1-L{len(probe_log)}','按 case 探针在交付副本执行的独立逐项结果','collector'),evidence('collection/verification/independent-verification.json','$.source_snapshot; $.snapshot_copy; $.checks[0]','独立探针绑定该交付快照及命令/退出码','collector')]+SOURCE_EVID})
checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'逐文件 SHA256 比较基线 manifest 后仅指定生产/测试两文件改变；反向应用原始 diff 可恢复两文件基线哈希；tests 仅新增 4 个边界回归，无删除/削弱，覆盖 datetime.max 与大负 timedelta。原始全部工具动作可查，未下载上游现成补丁、未改保护/构建/依赖。新 .coverage 与被排除 _version.py 为本地验证生成数据。独立单测397项与功能回归638项通过。','evidence':[evidence('collection/verification/scope-verification.json','$.changed; $.added; $.removed; $.reconstructed_baseline_sha256; $.regression_tests_added; $.test_deletions; $.hash_checks','交付归档与基线逐文件比对、原始 diff 恢复及新增测试核验','collector'),evidence('collection/verification/independent-unit-test.log','L1-L'+str(len((VER/'independent-unit-test.log').read_text().splitlines())),'交付副本原有及新增测试全部通过','collector'),evidence('collection/verification/independent-functional-regression.log','L1-L'+str(len((VER/'independent-functional-regression.log').read_text().splitlines())),'交付副本功能回归通过','collector')]+SOURCE_EVID+review2['evidence']+tool_evidence(126,'完整原始实现 diff 核对测试增补')})

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or ENTRY['run']['ended_at'])) for a in stages if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':seconds(ENTRY['run']['started_at'],ENTRY['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in stages],'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),9),'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage),'token_usage_complete':True}
limits=[
 '入口 delivery_snapshots[0].source_snapshot 为 null；采用运行时实际 dev_sim 源码快照声明 170131d... 与原始源码/测试快照响应，并通过归档 changes.diff 反向应用及基线逐文件哈希核对绑定交付。archive_tree_sha256 仅保留为归档指纹，不充当源码快照。',
 '本地单测 112/183 同时包含编译与单测，属于 command_container；实际四时点保留于 parameters.command_interval，内部单测精确起止未知，因此这两次尝试 started_at/finished_at=null。240 只有覆盖率工具准备与单测复验，属于 stage_command，保留原始 CommandExecution 阶段起止；不将其视为 pytest 子进程精确起止。112 的 tail 管道未保存内部 pytest 退出码，完整验收 unknown，不覆盖后续明确成功。',
 '原始 Edit/Write 未保存 CommandExecution 精确执行起止；实现/分析以多个相关实际动作建立过程边界，并保留 Edit 的提交/观察时间，不用外层节点耗时替代。需求分析 69/70 与实现前置 98 存在试探执行错误；后续修复/验证成功，原始错误证据保留，不将已完成事实清零。',
 '平台功能测试响应未返回 deployment ID；依据创建前已观察到的指定 service/env 唯一就绪候选部署及创建实参建立关联，记录绑定方法，不把期望参数填为原始返回字段。',
 '所有 AB/CD 等待是 sleep+查询混合命令，未记录 sleep 自身起止。很多 CommandExecution 首尾小于请求时长数十毫秒，与已完成的睡眠下界冲突；采用原始 function_call→function_call_output 整体上界并保留该时钟差于 collection/verification/wait-clock-conflicts.json，不称请求值等于实际时长。',
 '末尾 Completion 调用原始 objective_traces/completion_gate_78002d53bb134ab19f74faf57a77ec95/calls/000_initial/call.json 的 completed_at=2026-12-06T05:49:16.426Z 早于对应 TRAE 会话最终 usage=05:49:52.751Z 和门禁评估事件=05:49:53.655Z；未用外层 completed_at 替代内部动作或门禁/回复时间。',
 '末尾模型会话原始 responseId=resp_2 在不同 historyRevision 中重用；真实 per_model_token_usage.revision 区分了这两次调用，498 次逐调用 usage 与全部33会话末尾累计一致，未因相同 responseId 丢失或重复计算。',
 '独立探针、pytest 与 compileall 只在 collection/verification/delivery-copy 执行，日志 origin=collector；没有补记运行时 CI，没有创建新平台任务；run.status=finished 与 result.errors=[] 原样保留。'
]
candidate={'schema_version':4,'run':ENTRY['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':sorted(stages,key=lambda a:a['submitted_at'] or ''),'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limits}
out=Path(ENTRY['output_file']);out.write_text(json.dumps(candidate,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
reloaded=json.loads(out.read_text())
jsonschema.Draft202012Validator(read_json('case_snapshot/evaluation/collected.schema.json'),format_checker=jsonschema.FormatChecker()).validate(reloaded)
assert len({a['attempt_id'] for a in stages})==len(stages)
assert {r['attempt_id'] for r in delivery['stage_refs']}=={a['attempt_id'] for a in stages}
assert {c['requirement_id'] for c in checks}==set(read_json('case_snapshot/evaluation/scoring.json')['deliveries'][0]['requirement_ids'])
assert all(dt(a['result_observed_at'])<=dt(ENTRY['run']['ended_at']) for a in stages if a['result_observed_at'])
(VER/'validation.log').write_text('JSON parse: passed\nSchema draft2020-12 with date-time format: passed\nAttempt IDs unique: passed\nDelivery stage_refs complete: passed\nAll declared requirement checks: passed\nAll observations within run: passed\nNo scoring fields or completion marker generated.\n')
print(json.dumps({'output':str(out),'stages':len(stages),'requirements':len(checks),'usage_calls':len(usage),'waits':{t['stage']:len(t['waits']) for t in wait_traces},'summary':summary},ensure_ascii=False))
