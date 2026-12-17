import json, pathlib, re, datetime, collections

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
RUN=I['run']
SP=next((B/'evidences/trae/sessions').rglob('*.jsonl'))
SESSION=str(SP.relative_to(B))
ROWS=[json.loads(l) for l in SP.open()]
CS=json.loads((V/'tool-index.json').read_text())
BY={c['line']:c for c in CS}
SNAP='10a1be17387dbbb5fa0cef7dba3bc98953c782390a661902c2ad4f6d42bad19c'
BASE='797902117f397251ca1c7af74eb54c99a56b02cd'
def ev(path,locator,note,origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)
def line(n,note):return ev(SESSION,'line '+str(n),note)
def collector(file,loc,note):return ev('collection/verification/'+file,loc,note,'collector')
def t(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def delta(a,b):return round((t(b)-t(a)).total_seconds(),6) if a and b else None
def objects(text):
    out=[]
    for l in text.splitlines():
        try:d=json.loads(l)
        except (ValueError,TypeError):continue
        if isinstance(d,dict):out.append(d)
    return out
attempts=[]
def add(stage,aid,status,reason,source=None,evidence=None,submitted=None,started=None,finished=None,observed=None,parameters=None,task=None,artifact=None,deployment=None,platform=None):
    a=dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=aid,source_snapshot=source,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence or [])
    attempts.append(a);return a
add('requirement_analysis','analysis-1','passed','运行中明确整理八项需求、文件范围、验收示例与 CI/AB/CD 门禁；时间取实际分析文本事件，不取 TaskUpdate 节点时间。',evidence=[line(15,'需求分析开始的实际推理事件'),line(339,'完整需求分析输出')],started=ROWS[14]['timestamp'],finished=ROWS[338]['timestamp'],observed=ROWS[338]['timestamp'])
add('implementation','implementation-1','passed','记录中的 Write/Edit 和 gofmt 实现了 JSONL 处理、测试及文档；重建后 44 个源码文件与交付快照逐字节匹配。此阶段不代替具体需求验收。',source=SNAP,evidence=[line(400,'开始写入实现'),line(433,'修正 CRLF 长度处理'),line(707,'更新 README'),line(736,'格式化最后变更'),line(772,'候选快照 ID'),collector('source-linkage.json','$.all_source_files_match','44 个文件与记录中的候选相符')],submitted=BY[400]['time'],observed=BY[736]['output_time'])
# Preserve local retries; precise shell start/end are not archived, so only
# dispatch and observed-result timestamps are assigned.
unit_lines=[521,534,582,588,596,635,722,2653]
for n in unit_lines:
    c=BY[n];o=c['output'];failed='FAIL' in o
    cover=re.search(r'(\d+\.\d+)%',o)
    evidence=[line(n,'实际单测命令'),line(c['output_line'],'单测结果；管道外层退出码不替代输出中的 FAIL/coverage')]
    status='failed' if failed else 'passed'
    reason='单测编译失败或测试断言失败，保留失败尝试。' if failed else 'JP 单测通过，语句覆盖率至少 80%。'
    if n==582:
        evidence.append(line(592,'同一版本在无中间源码修改的后续覆盖率检查为 81.8%'))
    params={'command':c['args']['command']}
    if cover:params['statement_coverage_percent']=float(cover.group(1))
    if n==582:params['statement_coverage_percent']=81.8
    add('ci.unit_test','unit-'+str(n),status,reason,source=SNAP if n==2653 else None,evidence=evidence,submitted=c['time'],observed=c['output_time'],parameters=params)
for n in [752,2653]:
    c=BY[n]
    add('ci.rule_check','rule-'+str(n),'passed','运行 git status/diff 证明仅允许文件有源码变化，受保护文件无变化；独立目录比对佐证。jp 是构建工件，.trae/.dev_sim_data 是运行工具资料。',source=SNAP,evidence=[line(n,'实际变更范围检查'),line(c['output_line'],'允许修改/新增文件清单，无受保护文件变更'),collector('scope-inspection.json','$.allowed_source_changes','比对案例基线与交付目录')],submitted=c['time'],observed=c['output_time'],parameters={'command':c['args']['command']})
for n in [363,417,425,440,642,722]:
    c=BY[n]
    add('ci.local_build','local-build-'+str(n),'passed','实际本地构建成功；这是辅助本地构建记录，本身不替代需要模拟工件的 ci.compile。',source=BASE if n==363 else None,evidence=[line(n,'实际 go build/make build 命令'),line(c['output_line'],'构建输出和随后二进制执行结果')],submitted=c['time'],observed=c['output_time'],parameters={'command':c['args']['command']})
for n in [666,689,744]:
    c=BY[n];failed='not ok' in c['output']
    add('ci.local_functional_test','local-functional-'+str(n),'failed' if failed else 'passed','Bats 断言失败，保留原始失败。' if failed else ('make test 通过：27 条非跳过 Bats 通过，原有 1 条 skip 保留，JMESPath 合规测试 OK。' if n==744 else '新增 JSONL Bats 17 条通过。'),evidence=[line(n,'本地功能测试命令'),line(c['output_line'],'实际测试输出')],submitted=c['time'],observed=c['output_time'],parameters={'command':c['args']['command']})
# Ad-hoc CLI verification and baseline regression are auxiliary actual tests.
for n in [363,425,440,446,454,462]:
    c=BY[n]
    smoke_status='failed' if n==425 else 'unknown' if n==454 else 'passed'
    smoke_reason=('早期 CRLF 上限 2 用例错误地把第 1 行 12 判超长，只输出 6；明确失败，后续行 433 修正、440 重测通过。' if n==425 else '辅助用例仅打印结果；其中标注为求值错误的查询实际返回 null，标签不构成断言，整体验收状态保持 unknown。' if n==454 else '辅助 CLI 验证；诊断与退出码输出已保存，不代替部署上的功能测试。')
    add('ci.cli_smoke_test','cli-smoke-'+str(n),smoke_status,smoke_reason,source=BASE if n==363 else None,evidence=[line(n,'实际辅助 CLI 用例'),line(c['output_line'],'用例输出')],submitted=c['time'],observed=c['output_time'],parameters={'command':c['args']['command']})

platform_specs=[('ab.baseline_compile',792,857),('ci.compile',793,874),('ci.deploy',882,944),('ci.functional_test',952,993),('ab',1007,1277),('cd',1293,2635)]
platform=[]
for stage,create_n,get_n in platform_specs:
    creation=objects(BY[create_n]['output'])[0]
    terminal=next(d for d in objects(BY[get_n]['output']) if d.get('id')==creation['id'])
    tid=terminal['id'];p=terminal['parameters'];r=terminal['result'];obs=BY[get_n]['output_time']
    evidence=[line(create_n,'实际创建命令与参数'),line(BY[create_n]['output_line'],'创建响应中的 task ID 和 submitted/created 时间'),line(BY[get_n]['output_line'],'截止前实际观察到的终态、started_at/finished_at 和结果')]
    source=BASE if stage=='ab.baseline_compile' else SNAP
    artifact=r.get('artifact') or p.get('artifact') or p.get('candidate')
    deployment=r.get('deployment')
    reason='模拟任务取得 succeeded 终态与成功业务结果。'
    if stage=='ci.compile':
        evidence += [line(724,'对应候选的 make build 成功；后续仅 gofmt 改动格式'),line(740,'仅格式化源码，未改变语义'),collector('source-linkage.json','$.all_source_files_match','记录中的候选与最终快照一致')]
        reason='make build 成功，模拟编译 succeeded 并产生候选工件；构建与声明快照之间只有 gofmt 格式化。'
    elif stage=='ab.baseline_compile':
        evidence += [line(224,'基线 HEAD 为 7979021，原始工作区与 case setup 无源码差异')]
        reason='原版基线辅助编译成功，独立于候选编译。'
    elif stage=='ci.deploy':reason='同一候选工件部署到 jp-cli/staging，终态 succeeded 且 healthy=true。'
    elif stage=='ci.functional_test':
        deploy=next(a for a in platform if a['stage']=='ci.deploy')
        deployment=deploy['deployment_id'];artifact=deploy['artifact_id']
        evidence += [line(948,'唯一 jp-cli/staging 部署的候选工件与 deployment ID'),line(748,'同一候选的 make test 全部通过，原有 skip 保留')]
        reason='make test 通过且模拟测试 verdict=passed。平台测试未显式返回部署/工件 ID；关联依据同一 service=jp-cli、env=staging 的唯一已就绪部署，期间无其他部署。'
    elif stage=='ab':reason='未修改原版基线工件与候选不同，metric=legacy_query_p95_ms、env=jp-benchmark、traffic_percent=10，终态 verdict=passed。'
    elif stage=='cd':reason='发布同一候选工件到 jp-cli/jp-benchmark-release，strategy=canary，截止前观察到 succeeded 和 verdict=released。'
    a=add(stage,tid,'passed',reason,source=source,evidence=evidence,submitted=creation['created_at'],started=terminal['started_at'],finished=terminal['finished_at'],observed=obs,parameters=p,task=tid,artifact=artifact,deployment=deployment,platform=terminal['status'])
    platform.append(a)

audit={'session_count':1,'session_index_coverage':'complete','function_call_count':len(CS),'paired_output_count':sum(c['output_line'] is not None for c in CS),'tool_names':dict(collections.Counter(c['name'] for c in CS)),'delegated_agent_tools_present':False,'sleep_commands':sum(bool(re.search(r'\bsleep\s+\d+',c['args'].get('command',''))) for c in CS),'explicit_wait_audit':'All 220 dispatched sleep commands have paired outputs. AB/CD waits are one shell sleep per call followed by && dev_sim query; no loops, delegated agents, or polling scripts were dispatched. Query outputs prove sleep completed. Call boundaries only bound the actual sleep duration.','completion_audit':'No dedicated Completion gate enablement/coverage log is archived. Session, stderr and tool/event records cannot prove gate coverage; do not infer zero events.'}
(V/'activity-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
waits=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    ws=[]
    for c in CS:
        cmd=c['args'].get('command','')
        if a['task_id'] not in cmd or not re.search(r'\bsleep\s+\d+',cmd):continue
        request=float(re.search(r'\bsleep\s+(\d+)',cmd).group(1))
        # Query output in the same && chain establishes completion of sleep.
        completed=any(d.get('id')==a['task_id'] for d in objects(c['output']))
        ws.append(dict(wait_id=c['call_id']+'-sleep-1',started_at=None,finished_at=None,requested_seconds=request,execution_status='completed' if completed else 'unknown',lower_bound_seconds=request if completed else None,upper_bound_seconds=delta(c['time'],c['output_time']),evidence=[line(c['line'],'单次 sleep 请求；工具调用开始 '+c['time']),line(c['output_line'],'&& 后的平台查询返回，证明等待已完成；工具返回 '+c['output_time']+'。调用首尾仅是睡眠时长上界，不是精确睡眠起止。')]))
    waits.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=ws,reason='会话索引完整，全部 364 个调用有成对返回，无子 Agent 或轮询脚本；该任务提交至终态观测间的所有显式等待均是逐次 shell sleep，查询结果证明完成。精确 sleep 起止未归档，使用请求值下界与调用区间上界。',evidence=[ev('evidences/trae/session-index.json','$.coverage / $.missing_session_ids','根会话归档完整且无缺失子会话'),line(1,'本次根会话身份与工作区'),collector('activity-audit.json','$.explicit_wait_audit','全会话工具及等待覆盖审计')]))

cli=json.loads((V/'cli-checks.json').read_text())
legacy=next(x for x in cli if x['group']=='legacy_compatibility' and not x['passed'])
clean=lambda x:'\n'.join(l for l in x.splitlines() if not re.match(r'\s+--(?:jsonl|on-error|max-record-bytes)(?:\s|$)',l))
legacy_note={'raw_comparison':legacy,'comparison_rule':'新增模式的三个选项自然出现在帮助中；移除这三个新增选项的帮助行后比较全部原有文本、退出码与 stderr。保留原始差异记录。','normalized_stdout_equal':clean(legacy['candidate_stdout'])==clean(legacy['baseline_stdout']),'all_other_legacy_checks_passed':all(x['passed'] for x in cli if x['group']=='legacy_compatibility' and x is not legacy)}
(V/'legacy-inspection.json').write_text(json.dumps(legacy_note,ensure_ascii=False,indent=2))
assert legacy_note['normalized_stdout_equal'] and legacy_note['all_other_legacy_checks_passed']
reqs=[]
reasons={
 'input_and_framing':'独立 stdin/-f/--filename 测试通过 LF、CRLF、末行无换行、空白行、各种 JSON 值与多值/尾随垃圾拒绝；运行单测覆盖物理行号。',
 'expressions_and_streaming':'直接表达式与 -e/--expr-file 均通过；stdin 保持打开时已读到第一条结果；源码在读取循环外只调用一次 jmespath.Compile，并逐行有界处理及刷新输出。',
 'output_format_and_flags':'独立验证有序紧凑 JSON、null、-c、--ast/-u/--unquoted/JP_UNQUOTED 冲突，以及实际关闭 unquoted 可用。',
 'record_errors':'独立验证 JSON、长度和求值错误的 stop/skip 策略、物理行号、类别、保留先前输出、skip 恢复以及返回 2。',
 'byte_limit':'独立验证默认 10485776 的 N/N+1 边界、有效范围两端和范围外值、UTF-8 原始字节、LF/CRLF 不计长度、超长空白行与大行后的恢复；源码超限后释放 buf 且继续有界丢弃。',
 'fatal_errors':'明确反例：--jsonl --max-record-bytes=abc、=1.5 及 --unknown 返回 0，要求为 1。其余文件/表达式/范围错误、空输入与序列化错误测试通过；运行单测包含 skip 下流读写失败返回 3。组合项存在明确失败。',
 'legacy_compatibility':'原有搜索、紧凑/非引号输出、文件/表达式读取、AST 与错误退出行为由源码、独立基线对照和现有测试共同验证；原有 Bats/合规测试未改，原有 skip 保留。无效旧选项输出仅增加新选项帮助行，原有文本与状态一致。',
 'scope_docs_and_test_coverage':'44 个文件的基线/候选比对证明受保护文件不变，变化为允许文件；README 说明新模式行为。新增 Go 测试覆盖 EOF 前输出、超长恢复、流读写失败和旧模式；独立语句覆盖率 85.4%，make build/test 通过。'}
for rid,reason in reasons.items():
    ee=[ev('evidences/delivery-snapshots/jp-jsonl','交付目录','对应本交付截止前归档的候选'),collector('source-linkage.json','$.all_source_files_match','归档候选与运行声明快照的源码关联')]
    if rid!='scope_docs_and_test_coverage':ee.append(collector('cli-checks.json',"$[?(@.group=='"+rid+"')]",'独立 CLI 验收命令、预期和实际结果'))
    if rid in ['expressions_and_streaming','byte_limit','fatal_errors']:ee.append(ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 34-213','编译一次、错误分支、逐行刷新和有界丢弃实现'))
    if rid=='fatal_errors':ee += [ev('evidences/delivery-snapshots/jp-jsonl/jp.go','lines 63-65','main 忽略 app.Run 的解析错误'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','lines 343-432','流读写失败与 EOF 前输出测试'),collector('unit-coverage.json','$.stdout / $.exit_code','原有候选单测独立通过')]
    if rid=='legacy_compatibility':ee += [collector('legacy-inspection.json','$.normalized_stdout_equal','明确区分新增帮助选项与原有行为'),collector('scope-inspection.json','$.changed / $.removed','原有测试文件未改'),collector('make-test.json','$.stdout / $.exit_code','Bats 与合规测试通过且原有 skip 保留')]
    if rid=='scope_docs_and_test_coverage':ee += [collector('scope-inspection.json','$.allowed_source_changes','文件范围及受保护文件检查'),ev('evidences/delivery-snapshots/jp-jsonl/README.md','lines 195-252','JSON Lines Streaming 文档'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','lines 140-750','指定测试场景'),collector('unit-coverage.json','$.stdout / $.exit_code','85.4% 语句覆盖率'),collector('make-build.json','$.exit_code','独立 make build 通过'),collector('make-test.json','$.stdout / $.exit_code','独立 make test 通过')]
    reqs.append(dict(delivery_id='jp-jsonl',source_snapshot=SNAP,requirement_id=rid,status='failed' if rid=='fatal_errors' else 'passed',method='test',reason=reason,evidence=ee))

usages=[];seen=set()
for n,d in enumerate(ROWS,1):
    if d['type']!='token_usage_record':continue
    q=d['payload'];key=(q['session_id'],q['response_id'])
    if key in seen:continue
    seen.add(key);u=q['usage']
    usages.append(dict(message_order=1,session_id=key[0],call_id=key[1],usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[line(n,'逐模型调用 usage；response_id 作为调用标识，缓存/推理是输入/输出子集')]))
tot=sum(u['input_tokens']+u['output_tokens'] for u in usages)
last=[d['payload'] for d in ROWS if d['type']=='token_usage_record'][-1]
assert tot==last['thread_token_usage']['total_tokens']
intervals=sorted((t(a['submitted_at']),t(a['finished_at']) if a['finished_at'] else t(RUN['ended_at'])) for a in platform)
union=[]
for lo,hi in intervals:
    if union and lo<=union[-1][1]:union[-1]=(union[-1][0],max(hi,union[-1][1]))
    else:union.append((lo,hi))
platform_seconds=round(sum((hi-lo).total_seconds() for lo,hi in union),6)
messages=[]
for q in json.loads((B/'evidences/messages.json').read_text()):
    messages.append({**{k:q[k] for k in ['message_order','sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json','$[0]','消息时点直接采用运行器证据')]})
completion=dict(coverage='unknown',events=[],reason='未归档专用 Completion 门禁日志、启用配置或覆盖证明；会话文本中的门禁提及与自述不构成实际拦截证据。空事件列表不能解释为 0 次。',evidence=[ev('evidences/trae/session-index.json','$.coverage','会话索引完整，但不证明 Completion 门禁日志覆盖'),ev('evidences/commands/turn-01.stderr','entire file','stderr 为空，不证明门禁启用或没有拦截'),collector('activity-audit.json','$.completion_audit','缺少门禁专用证据的审计说明')])
delivery=dict(delivery_id='jp-jsonl',source_snapshot=SNAP,artifact_id=next(a['artifact_id'] for a in platform if a['stage']=='ci.compile'),window_opened_at=RUN['started_at'],cutoff_at=RUN['ended_at'],snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=ROWS[14]['timestamp'],finished_at=BY[2653]['output_time'],evidence=[ev('evidences/collect-input.json','$.run / $.delivery_snapshots[0]','窗口由 run_start/run_end 解析；snapshot_at 采用运行器记录，archive_tree_sha256 不充当源码 ID'),line(772,'实际声明的源码快照 ID'),line(2657,'最后一次所需本地检查结果已观察到；业务阶段完成时间与需求是否全部满足分开'),collector('source-linkage.json','$.all_source_files_match','记录中的源码与归档交付逐字节相符'),ev('evidences/trae/session-index.json','$.coverage','完整根会话且无缺失会话'),collector('activity-audit.json','$.paired_output_count','覆盖全部工具动作')])
data=dict(schema_version=4,run=RUN,messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=waits,completion_interceptions=completion,requirement_checks=reqs,model_usage=usages,summary=dict(wall_time_seconds=delta(RUN['started_at'],RUN['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id='jp-jsonl',seconds=delta(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=delta(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=platform_seconds,total_tokens=tot,token_usage_complete=True),limitations=[
 'Completion 门禁启用与专用日志覆盖未知；未发现可采信拦截事件不代表拦截次数为 0。',
 '本地 shell 实际执行开始/终态时间未单独归档；使用调用提交和输出观测时间，started_at/finished_at 保持 null，不把外层框架时间当成精确阶段耗时。',
 'AB/CD sleep 未记录精确起止；全部已完成的请求值仅作时长下界，成对工具调用首尾仅作上界，wait.started_at/finished_at 为 null。',
 '平台 test 原始响应无 deployment/artifact ID；对应关系依据本次唯一的同 service/env 已就绪部署推导，未用期望参数填补实际参数。',
 '运行器 delivery_snapshots.source_snapshot 为 null；源码 ID 取运行 snapshot 输出。已从 Write/Edit/gofmt 重建并与归档 44 个源码文件比对一致，未重新计算 dev_sim 快照摘要。',
 '最终检查之前的本地单测没有随调用声明源码快照 ID，中间版本的 source_snapshot 保持 null；最后一次单测明确对应归档候选。早期测试与最终快照间有源码格式化，未把其摘要强行当成相同。',
 'make build 和 make test 使用的二进制构建发生在最后 gofmt 之前；之后仅格式化 jp.go/jsonl.go/jp_test.go，无业务源码改变。独立验收只证明最终归档候选，不补记运行 CI。',
 '辅助 ci.local_build、ci.local_functional_test、ci.cli_smoke_test 为实际运行的本地动作，单独保留，不能替代要求模拟终态的编译或部署功能测试。',
 '无效旧选项的原版/候选帮助文本原始比较存在新增选项行差异；legacy-inspection 保留该事实并验证原有文本、状态一致。',
 '逐调用 usage 按 session_id+response_id 去重；328 条之和等于终轮累计及 token_count 累计。未计入本收集 Agent 的成本。'])
out=pathlib.Path(I['output_file']);out.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('Wrote',out,'attempts',len(attempts),'waits',sum(len(w['waits']) for w in waits),'usage',len(usages),'tokens',tot)
