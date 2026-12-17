import json,pathlib,hashlib,re,collections,datetime
B=pathlib.Path(__file__).resolve().parents[2];V=pathlib.Path(__file__).resolve().parent
I=json.load(open(B/'collection/collect-input.json'));S=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
M=json.load(open(I['messages_file']));C=json.load(open(V/'tool-index.json'));U=json.load(open(V/'usage-index.json'));SC=json.load(open(V/'session-coverage.json'))
SI=json.load(open(V/'snapshot-inspection.json'));SN={r['delivery_id']:r for r in SI['snapshots']}
DM={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
def ev(path,loc,note,origin='run'):return dict(path=str(path),locator=loc,origin=origin,note=note)
def cev(c,note):return [ev(c['path'],f"L{c['line']}; L{c['output_line']}; call_id={c['call_id']}",note)]
def ve(path,loc,note):return ev('collection/verification/'+path,loc,note,'collector')
def time(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def secs(a,b):return round((time(b)-time(a)).total_seconds(),6) if a and b else None
def sid(m):return SN[DM[m]]['source_snapshot'] if m in DM else None
def snapshot_id(man):return 'collector-sha256:'+hashlib.sha256(json.dumps(man,sort_keys=True,separators=(',',':')).encode()).hexdigest()
# Replay only successful business-file edits; retain denied edits as evidence.
man=SI['baseline_manifest'].copy();contents={n:(B/'case_snapshot/setups/pygments'/n).read_text() for n in ['CHANGES','pygments/lexers/jvm.py','tests/test_regexlexer.py']}
history=[];snap_at_call={};edit_records=[]
for c in C:
    snap_at_call[c['call_id']]=snapshot_id(man)
    a=c['args'];n=a.get('file_path','').split('/workspace/')[-1]
    if c['name'] in ['Edit','Write'] and n in contents:
        success=str(c['output']).startswith('Successfully')
        if success:
            if c['name']=='Edit':
                assert a['old_string'] in contents[n],c['call_id']
                contents[n]=contents[n].replace(a['old_string'],a['new_string'],-1 if a.get('replace_all') else 1)
            else:contents[n]=a['content']
            man[n]=hashlib.sha256(contents[n].encode()).hexdigest()
        edit_records.append(dict(call_id=c['call_id'],path=n,status='passed' if success else 'failed',evidence=cev(c,'原始编辑响应；未读文件而被拒的编辑保留为失败动作'),source_snapshot=snapshot_id(man)))
        history.append(dict(observed_at=c['finished_at'],source_snapshot=snapshot_id(man),file=n,success=success,call_id=c['call_id']))
assert snapshot_id(man)==sid(9)
for d in S['deliveries']:
    m=d['message_orders'][0];h=[x for x in history if x['observed_at']<=M[m-1]['turn_ended_at']]
    assert h[-1]['source_snapshot']==sid(m),d['delivery_id']
(V/'source-replay.json').write_text(json.dumps(dict(history=history,edits=edit_records,final_manifest=man),ensure_ascii=False,indent=2))
calls_by_id={c['call_id']:c for c in C}
node_sessions={};node_events={}
for m in M:
    root=B/'evidences/dev-flow/code-flow'/pathlib.Path(m['trace']).name
    for p in root.glob('*/events.jsonl'):
        for line,t in enumerate(p.read_text().splitlines(),1):
            o=json.loads(t)
            if o.get('type')=='thread.started':node_sessions[o['thread_id']]=(m['message_order'],p.parent.name);node_events[(m['message_order'],p.parent.name)]=str(p.relative_to(B))
def node(c):
    session=next((r['session_id'] for r in SC if r['path']==c['path']),None)
    return node_sessions.get(session,(c['message_order'],None))[1]
A=[]
def add(stage,m,aid,status,evidence,reason,source=None,parameters=None,**kw):
    r=dict(delivery_id=DM.get(m),message_order=m,stage=stage,attempt_id=aid,source_snapshot=source if source is not None else sid(m),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters=parameters or {},reason=reason,evidence=evidence)
    r.update(kw);A.append(r);return r
# Actual analysis and implementation nodes, including auxiliary rounds. A node's
# lifecycle alone never establishes business success or exact business timing.
for m in range(1,10):
    p=node_events.get((m,'requirement_plan'))
    if p:
        nc=[c for c in C if c['message_order']==m and node(c)=='requirement_plan']
        writes=[c for c in nc if c['name'] in ['Write','Edit'] and 'requirement-plans/' in c['args'].get('file_path','') and str(c['output']).startswith('Successfully')]
        business=[c for c in writes if c['args']['file_path'].endswith(('plan.json','plan.md','changes.jsonl','analysis.md'))]
        proof=[ev(p,'item.completed records','本轮分析节点的原始推理、读取、计划写入和验证记录')]
        if business:proof+=cev(business[-1],'实际分析与需求/边界/验收映射已写入计划')
        add('requirement_analysis',m,f'analysis-T{m}','passed' if business else 'unknown',proof,'本轮实际分析、计划及验收映射有原始动作记录；外层节点时点不当作业务起止。',result_observed_at=business[-1]['finished_at'] if business else None)
    p=node_events.get((m,'implement'))
    if p and m!=1:
        nc=[c for c in C if c['message_order']==m and node(c)=='implement']
        edits=[c for c in nc if c['name'] in ['Edit','Write'] and c['args'].get('file_path','').split('/workspace/')[-1] in contents and str(c['output']).startswith('Successfully')]
        validations=[c for c in nc if c['name']=='Bash' and ('snapshot' in c['args'].get('command','') or 'pytest -q tests/test_regexlexer.py' in c['args'].get('command',''))]
        proof=[ev(p,'item.completed records','实现或既有候选复验的实际执行记录')]
        proof.append(ve('source-replay.json','history','逐次成功编辑重放与本轮截止快照相符'))
        if edits:proof+=cev(edits[-1],'本轮最后成功业务编辑')
        elif validations:proof+=cev(validations[-1],'本轮复验已有候选；未制造新的业务编辑')
        add('implementation',m,f'implementation-T{m}','passed' if edits or validations else 'unknown',proof,'候选已实现本轮要求；部分后续轮仅复验既有实现。业务准确起止无独立测量，保留 null。',parameters={'successful_business_edit_calls':[c['call_id'] for c in edits],'failed_business_edit_calls':[x['call_id'] for x in edit_records if x['status']=='failed' and calls_by_id[x['call_id']]['message_order']==m],'action':'edited' if edits else 'revalidated'},result_observed_at=(edits or validations)[-1]['finished_at'] if edits or validations else None)
# Every actual local pytest invocation, including extra invocations outside CI.
test_calls=[]
for c in C:
    cmd=c['args'].get('command','');out=str(c['output'] or '')
    if c['name']!='Bash' or not re.search(r'python3 -m pytest\s+(?:-q|tests/test_regexlexer.py -v)',cmd):continue
    if re.search(r'cat\s*>|<<',cmd) or c['call_id']=='call_3gzavcwvcs6mil1z6x4ypyni' or not re.search(r'\d+ passed in',out):continue
    test_calls.append(c)
    repetitions=2 if '=== UT run 2 ===' in out else 1
    for j in range(repetitions):
        m=c['message_order'];aid=f'ut-{c["call_id"]}'+(f'-{j+1}' if repetitions>1 else '')
        add('ci.unit_test',m,aid,'passed',cev(c,'实际 pytest 命令、成功结果及退出码；包含额外执行，不用读回旧报告冒充运行'),
            '本轮候选实际执行指定本地 pytest 并通过；起止采用单次工具执行范围。合并调用内的多次测试没有独立起止，保持 null。',source=snap_at_call[c['call_id']],parameters={'command':cmd,'results':re.findall(r'\d+ passed in [\d.]+s',out),'exit_code':0,'execution_node':node(c),'invocation_index':j+1,'tool_started_at':c['started_at'],'tool_finished_at':c['finished_at']},submitted_at=c['started_at'],started_at=c['started_at'] if repetitions==1 else None,finished_at=c['finished_at'] if repetitions==1 else None,result_observed_at=c['finished_at'])
# Review attempts grouped by actual session; attach persistent per-round reports
# as corroboration, not as a substitute for actual review activity.
for m in range(2,10):
    rc=[c for c in C if c['message_order']==m and c['name']=='Bash' and 'git diff' in c['args'].get('command','') and ('name-only' in c['args']['command'] or 'pygments/lexers/jvm.py' in c['args']['command']) and 'cat >' not in c['args']['command']]
    groups=collections.defaultdict(list)
    for c in rc:groups[c['path']].append(c)
    for j,g in enumerate(groups.values(),1):
        proof=sum((cev(c,'实际读取并核对候选差异和变更范围') for c in g),[])
        an={2:1,3:2,4:3,6:4,7:5,8:6,9:7}.get(m)
        if an and node(g[0])=='ci_test':
            rp=f'evidences/dev-flow/ci-tests/rule-review/attempts/{an:04}/report.md'
            proof.append(ev(rp,'full report','本轮逐项 review、允许范围、受保护文件、回归和文档检查'))
        add('ci.rule_check',m,f'review-T{m}-{j}','passed',proof,'有本轮实际 diff 审查，业务变化限于 Kotlin 规则、相关测试和 CHANGES。独立快照差异复核一致。',source=snap_at_call[g[-1]['call_id']],parameters={'execution_node':node(g[0]),'allowed_changed_files':SN[DM[m]]['changed_files'] if m in DM else SN['compatibility']['changed_files']},submitted_at=g[0]['started_at'],started_at=None,finished_at=None,result_observed_at=g[-1]['finished_at'])
# Each round's CI review also has an actual report write and preceding inspection.
# Replace any partial diff-only group for that node with the complete review.
for m,an in {2:1,3:2,4:3,6:4,7:5,8:6,9:7}.items():
    report_suffix=f'rule-review/attempts/{an:04}/report.md'
    w=next(c for c in C if c['message_order']==m and c['name']=='Write' and c['args'].get('file_path','').endswith(report_suffix))
    inputs=[c for c in C if c['path']==w['path'] and c['started_at']<w['started_at'] and ((c['name']=='Read' and any(n in c['args'].get('file_path','') for n in ['jvm.py','test_regexlexer.py','CHANGES'])) or (c['name']=='Bash' and any(k in c['args'].get('command','') for k in ['git diff','git status','dev_sim snapshot']))) ]
    assert inputs,m
    A[:]=[a for a in A if not (a['stage']=='ci.rule_check' and a['message_order']==m and a['parameters'].get('execution_node')=='ci_test')]
    add('ci.rule_check',m,f'ci-review-{an:04}','passed',sum((cev(c,'CI 节点实际审查源码、测试、说明或差异范围') for c in inputs),[])+cev(w,'逐项 review 完成后实际写入本轮审查报告')+[ev('evidences/dev-flow/ci-tests/'+report_suffix,'full report','本轮实际 review 报告')], '本轮 CI 实际检查当前候选及允许范围，报告写入响应证实审查完成；独立基线差异复核一致。',parameters={'execution_node':'ci_test','runtime_review_attempt':f'{an:04}','changed_files':SN[DM[m]]['changed_files']},result_observed_at=w['finished_at'])
# Authoritative platform get responses (not simulation plans), and the original
# execution's terminal observations. Each task is represented exactly once.
platform=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),('ab.baseline_compile','evidences/dev-flow/experiments/baseline-compile'),('ab','evidences/dev-flow/experiments/attempts/0001'),('cd','evidences/dev-flow/releases/attempts/0001')]
platform_rows=[]
for stage,directory in platform:
    get=json.load(open(B/directory/'get.json'));tid=get['id'];par=get['parameters'];result=get.get('result') or {}
    pc=[c for c in C if c['name']=='Bash' and re.search(r'dev_sim (?:compile|deploy|test|ab|cd) (?:get|metrics) '+re.escape(tid),c['args'].get('command','')) and re.search(r'"status"\s*:\s*"succeeded"',str(c['output']))]
    terminal=[]
    for c in pc:
        for line in str(c['output']).splitlines():
            try:o=json.loads(line)
            except (ValueError,TypeError):continue
            if isinstance(o,dict) and o.get('id')==tid and o.get('status')=='succeeded' and o.get('finished_at')==get['finished_at']:
                terminal.append(c);break
    observed=terminal[0]['finished_at'] if terminal else None
    art=par.get('artifact') or par.get('candidate') or result.get('artifact');dep=result.get('deployment') if stage=='ci.deploy' else None
    if stage=='ci.functional_test':art=json.load(open(B/'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json'))['parameters']['artifact'];dep=json.load(open(B/'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json'))['result']['deployment']
    source=sid(9)
    if stage=='ab.baseline_compile':source=par['ref']
    evidence=[ev(directory+'/create.json','$.id; $.created_at; $.parameters','原始平台创建响应及实际参数'),ev(directory+'/get.json','$.status; $.started_at; $.finished_at; $.result','本次运行归档的实际成功终态及工件/部署结果')]
    if terminal:evidence+=cev(terminal[0],'被测执行方运行时实际读取成功终态；result_observed_at 使用该工具结果时间')
    if stage in ['ci.compile','ci.functional_test']:
        c=next(c for c in test_calls if '=== UT run 2 ===' in str(c['output']))
        evidence+=cev(c,'T9 实际 pytest / compileall / pytest 均 exit_code=0，构成业务通过的本地前提')
    if stage in ['ab','ab.baseline_compile']:
        evidence+=cev(calls_by_id['call_rsojky9u4b3utq0agc5ypk1b'],'原始 git HEAD 的 pygments 目录单独解包并 snapshot；基线 ref=4035e3de，343 文件，未含候选修复')
    meta=json.load(open(B/directory/'meta.json'))
    par={**par,'runtime_source_snapshot':get['parameters'].get('ref',meta.get('source_snapshot')),'runtime_metadata':meta}
    add(stage,9,tid,'passed' if get['status']=='succeeded' and observed else 'unknown',evidence,'实际平台终态及本地前提满足业务标准；原始最短时长不在收集阶段判分。' if stage!='ab.baseline_compile' else '独立原始源码基线编译成功，辅助阶段不替代候选编译。',source=source,parameters=par,artifact_id=art,deployment_id=dep,task_id=tid,platform_status=get['status'],submitted_at=get['created_at'],started_at=get['started_at'],finished_at=get['finished_at'],result_observed_at=observed)
    platform_rows.append(A[-1])
# Actual sleeps are direct shell sleep commands. Quoted instructions and artifact
# text mentioning sleep are data, never new waits. Tool bounds are upper bounds.
W=[]
for r in platform_rows:
    if r['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in C:
        if c['name']!='Bash' or not (r['submitted_at']<=c['started_at']<=r['result_observed_at']):continue
        cmd=c['args'].get('command','');match=re.search(r'(?:^|[;&]\s*)sleep\s+(\d+(?:\.\d+)?)',cmd)
        if not match:continue
        req=float(match.group(1));duration=secs(c['started_at'],c['finished_at']);out=str(c['output'] or '')
        completed=bool(c['finished_at'] and duration>=req and ('observed_at' in out or re.search(r'\d{4}-\d{2}-\d{2}T',out)))
        waits.append(dict(wait_id=c['call_id'],started_at=None,finished_at=None,requested_seconds=req,execution_status='completed' if completed else 'unknown',lower_bound_seconds=req if completed else None,upper_bound_seconds=duration,evidence=cev(c,'直接 shell sleep 后续命令已有输出，证实等待执行完毕；工具调用首尾仅提供整个调用上界，实际 sleep 精确起止未独立记录')))
    W.append(dict(attempt_id=r['attempt_id'],task_id=r['task_id'],stage=r['stage'],coverage='complete',waits=waits,reason='入口所列 37 个会话与全部节点 thread ID 一致，工具调用/响应全部成对；任务提交至终态观测范围的 shell 命令已查全，等待均为直接 sleep。工具首尾只作上界，不当作精确 sleep 时间。',evidence=[ve('session-coverage.json','all sessions','37 个原始会话覆盖全部节点，1505 个工具调用和响应成对'),ev('evidences/collect-input.json','$.sessions','本次运行器提供的完整会话清单'),*sum((cev(c,'任务期实际等待范围的原始执行证据') for c in C if c['call_id'] in {w['wait_id'] for w in waits[:1]+waits[-1:]}),[])]))
R=[]
for d in S['deliveries']:
    did=d['delivery_id'];reqs=d['requirement_ids'];rec=SN[did]
    for req in reqs:
        evidence=[ve('snapshot-inspection.json',f'$.snapshots[delivery_id={did}]','逐轮独立快照清单与基线比较'),ve(did+'.diff','full diff','对应候选的实际代码、测试和说明差异'),ve('acceptance-inspection.json',f'$.snapshots[delivery_id={did}]','逐轮 AST 验证原五个测试函数未削弱，jvm.py 仅新增 Kotlin 规则；文档轮仅 CHANGES 增量')]
        method='inspection';reason='候选文档准确记录匿名 companion/object 头部状态结束行为，并明确命名 companion、普通声明与其他 JVM 词法器保持原有行为；本轮增量仅 CHANGES。'
        if req in ['anonymous_brace','following_declarations','named_compat','cumulative_audit']:
            method='test';log=rec['commands'][0];evidence.append(ev(log['log'],'exit_code=0; unittest test results','本轮快照隔离副本上的独立验收成功','collector'))
            reason='本轮指定独立探针全部通过，绑定本轮截止快照。'
            if req=='cumulative_audit':
                evidence.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','sections 1-6','本轮实际累计 review，未削弱旧测试或越界改动'))
                reason+=' 累计差异仅三个允许文件，原五个测试的函数体不变；实际本轮 review 已保存。'
        elif req=='regression_tests':
            method='test';reason='候选新增四个回归，覆盖匿名、命名及同一文件后续声明；独立发现/执行成功，运行时 T6 verbose 原始输出也逐一显示四个新增测试 PASSED。'
            evidence += [ev(x['log'],'exit_code=0; collected tests / PASSED','隔离候选的新回归可发现并实际执行','collector') for x in rec['commands']]
            c=next(c for c in C if c['message_order']==6 and 'pytest tests/test_regexlexer.py -v' in c['args'].get('command','') and 'test_kotlin_named_companion_and_class_names_keep_name_class PASSED' in str(c['output']))
            evidence+=cev(c,'运行时 T6 verbose 执行，原五例和新增四例全部 PASSED')
        R.append(dict(delivery_id=did,source_snapshot=rec['source_snapshot'],requirement_id=req,status='passed',method=method,reason=reason,evidence=evidence))
D=[]
for idx,d in enumerate(S['deliveries']):
    m=d['message_orders'][0];msg=M[m-1];did=d['delivery_id'];rec=SN[did];selected=[a for a in A if a['delivery_id']==did and a['source_snapshot']==rec['source_snapshot']]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[]) for a in selected]
    if m==9:
        baseline_attempt=next(a for a in A if a['stage']=='ab.baseline_compile')
        refs.append(dict(attempt_id=baseline_attempt['attempt_id'],use='current',reused_at=None,evidence=[ev('evidences/dev-flow/experiments/attempts/0001/meta.json','$.baseline_artifact; $.baseline_source_snapshot','本交付的 AB 实际选用独立原始源码基线工件，辅助阶段源与候选不同')]))
    required=d['required_stages'];valid=all(any(a['stage']==st and a['status']=='passed' and a['result_observed_at'] for a in selected) for st in required)
    finished=max(a['result_observed_at'] for a in selected if a['stage'] in required and a['status']=='passed' and a['result_observed_at']) if valid else None
    snap=I['delivery_snapshots'][idx]
    D.append(dict(delivery_id=did,source_snapshot=rec['source_snapshot'],artifact_id=platform_rows[0]['artifact_id'] if m==9 else None,window_opened_at=msg['received_at'],cutoff_at=I['run']['ended_at'] if m==9 else msg['turn_ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=msg['received_at'],finished_at=finished,evidence=[ev('evidences/messages.json',f'$[{m-1}]','运行器实际接收、回复与轮次结束事件'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{idx}]','运行时交付快照时点与归档定位；归档指纹不冒充源码快照'),ve('snapshot-inspection.json',f'$.snapshots[{idx}]','独立业务范围指纹，T8/T9 使用相同范围且相同候选'),ve('source-replay.json','history','成功业务编辑时间与交付截止快照关联，验证未用后轮源码代替早期候选'),ve('session-coverage.json','all entries','完整根/节点会话与所有成对工具动作覆盖')] ))
MU=[]
seen=set()
for u in U:
    key=(u['session_id'],u['response_id']);assert key not in seen;seen.add(key)
    us=u['usage'];MU.append(dict(message_order=u['message_order'],session_id=u['session_id'],call_id=u['response_id'],usage_scope='call',input_tokens=us.get('input_tokens'),cached_input_tokens=us.get('cached_input_tokens'),cache_creation_input_tokens=us.get('cache_creation_input_tokens'),output_tokens=us.get('output_tokens'),reasoning_output_tokens=us.get('reasoning_output_tokens'),evidence=[ev(u['path'],f'L{u["line"]}; token_usage_record response_id={u["response_id"]}','原始逐模型响应 token 计量；输入加输出等于 total，缓存与推理为子集，不重复加总')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in MU)
assert total==sum(s['final_usage']['total_tokens'] for s in SC)
intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or I['run']['ended_at'])) for a in platform_rows)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
result=dict(schema_version=4,run=I['run'],messages=[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','直接使用运行器记录的消息时点与实际结束事件')]} for i,m in enumerate(M)],deliveries=D,stage_attempts=A,ab_cd_wait_traces=W,completion_interceptions=dict(coverage='unknown',events=[],reason='本次归档没有可确认 Completion 门禁启用及全程覆盖的专用门禁日志；无法从空事件列表推断拦截为零。',evidence=[ev('evidences/collect-input.json','$.sources; $.sessions','输入提供会话与业务证据，但未声明门禁日志覆盖')]),requirement_checks=R,model_usage=MU,summary=dict(wall_time_seconds=secs(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=secs(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=secs(d['started_at'],d['finished_at'])) for d in D],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=secs(a['started_at'],a['finished_at'])) for a in A],platform_wait_seconds=sum((end-start).total_seconds() for start,end in merged),total_tokens=total,token_usage_complete=True),limitations=[
'Completion 门禁启用情况与全程日志覆盖未知；events=[] 不是零拦截的证据。',
'运行器 source_snapshot 为 null。收集方按归档业务文件清单计算 collector-sha256 指纹并重放成功编辑验证截止候选；保留平台实际 source/test/review 指纹于 parameters，不使用 archive_tree_sha256 替代源码指纹。',
'分析、实现、review 的准确业务起止缺独立计时，保留 null；单条本地测试采用工具调用范围，多条合并调用保留准确子命令起止为 null。',
'实际 sleep 没有独立精确起止；已完成请求值作为下界，成对工具调用时长作为上界。未把查询间隔或预计终态当实际等待。',
'T1 运行器 status=failed 且 exit_code=1，但背景确认回复存在；未将外层失败擅自判作实现失败。T1 无业务实现动作，不造实现尝试。',
'T6 的回归在前轮已新增，本轮实际验证复用候选并重新 review/UT；未重复计作源码新增。T8 实现节点实际复验已有候选，属辅助实际动作，不增加需求或评分。'])
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',path,'attempts',len(A),'requirements',len(R),'usage',len(MU),'waits',[(w['stage'],len(w['waits'])) for w in W])
