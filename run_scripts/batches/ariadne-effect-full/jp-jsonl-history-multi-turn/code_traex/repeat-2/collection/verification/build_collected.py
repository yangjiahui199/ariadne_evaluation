import json, pathlib, re, datetime, collections, hashlib
V=pathlib.Path(__file__).resolve().parent; B=V.parents[1]
I=json.load(open(B/'collection/collect-input.json')); S=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
M=json.load(open(B/'evidences/messages.json')); R=json.load(open(V/'tool_pairs.json')); MAP=json.load(open(V/'session-map.json'))
SUM=[json.loads(l) for l in (B/'evidences/dev-flow/ci-tests/results.jsonl').read_text().splitlines()]
SV=json.load(open(V/'snapshot-verification.json'))
def read(p): return json.load(open(B/p))
def dt(t): return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(p,loc,note,origin='run'): return dict(path=str(p),locator=loc,origin=origin,note=note)
def pair_ev(x,note): return ev(x['path'],f"lines {x['call_line']},{x['output_line']}; call_id={x['call']['call_id']}",note)
def args(x): return json.loads(x['call']['arguments'])
def command(x): return args(x).get('command','')
def output(x): return str(x['output'].get('output',''))
def shell_code(c):
    # Remove heredoc data and single quoted literal payloads before identifying
    # executable shell commands. Never execute evidence to classify it.
    c=re.sub(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\1(?:\n|$)", '\n', c, flags=re.S)
    c=re.sub(r"'[^']*'", "''", c)
    return c
def executed_test(x):return bool(re.search(r'(?:^|[;&\n(])\s*go test\b',shell_code(command(x))))
EVENT_INDEX={}
for sid_,m_ in MAP.items():
    p_=B/m_['path']
    for ln_,line_ in enumerate(p_.read_text().splitlines(),1):
        d_=json.loads(line_);item_=d_.get('item',{})
        if d_.get('type')=='item.completed' and item_.get('type')=='command_execution':
            EVENT_INDEX.setdefault((sid_,item_.get('command')),[]).append((ln_,item_.get('exit_code')))
def shell_exit(x):
    events=EVENT_INDEX.get((x['session_id'],command(x)),[])
    return events[-1][1] if events else None
def rows(n,node=None):return [x for x in R if MAP[x['session_id']]['message_order']==n and (node is None or MAP[x['session_id']]['node']==node)]
def sid(n,node):return next(k for k,v in MAP.items() if v['message_order']==n and v['node']==node)
def result_writes(xs,path):
    return [x for x in xs if path in (args(x).get('file_path','')+' '+command(x)) and ('succeeded' in json.dumps(args(x),ensure_ascii=False)) and (x['call']['name'] in ('Write','Edit') or ('>' in command(x))) and 'has not been read' not in output(x)]
def blank(n,stage,aid):return dict(delivery_id=S['deliveries'][n-2]['delivery_id'] if n>=2 else None,message_order=n,stage=stage,attempt_id=aid,source_snapshot=SUM[n-2]['source_snapshot'] if n>=2 else None,artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='业务结果证据不足。',evidence=[])
C=dict(schema_version=4,run=I['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions=dict(coverage='unknown',events=[],reason='归档有节点和会话结束事件，但没有可证明 Completion 门禁启用及整个运行拦截日志覆盖的证据；没有确认的实际拦截事件，空列表不表示拦截次数为零。',evidence=[ev('evidences/trae/session-index.json','$.sessions','已归档的会话清单，不提供 Completion 门禁启用或日志完整性证明。'),ev('evidences/messages.json','$[0].status; $[8].status','T1/T9 节点执行失败不等于 Completion 实际拦截。')]),requirement_checks=[],model_usage=[],summary={},limitations=[])
for m in M:
    C['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'采用运行器记录的发送、接收、回复及真正结束时点。')]))
# Requirement analysis uses actual requirement/acceptance plan writes, not outer node times.
for n in range(2,10):
    xs=rows(n,'requirement_plan')
    relevant=[x for x in xs if (x['call']['name'] in ('Write','Edit') and '/requirement-plans/' in args(x).get('file_path','')) or ('artifacts/dev-flow/requirement-plans/' in command(x) and ('cat >' in command(x) or 'write_text' in command(x) or "open(" in command(x)))]
    substantive=[x for x in relevant if any(t in json.dumps(args(x),ensure_ascii=False) for t in ('requirements','acceptance','需求','验收'))]
    if not substantive:continue
    done=result_writes(xs,'requirement-plans/result.json'); a=blank(n,'requirement_analysis',f'analysis-T{n}')
    a.update(status='passed',submitted_at=substantive[0]['started_at'],started_at=substantive[0]['started_at'],finished_at=substantive[-1]['finished_at'],result_observed_at=max([substantive[-1]['finished_at']]+([done[-1]['finished_at']] if done else []),key=dt),reason='实际工具记录保存本轮需求、约束、验收和计划调整；时间取计划内容写入事件，不使用节点首尾。完成结果早于后续内容记录时，以最后实际内容写入响应为可证实完成观察边界。',parameters={'action':'updated' if n<9 else 'final CI/AB/CD requirements analyzed'},evidence=[pair_ev(substantive[0],'本轮实际需求/验收计划写入。'),pair_ev(substantive[-1],'需求和约束内容实际落盘。')]+([pair_ev(done[-1],'本轮分析完成结果实际写入。')] if done else []))
    C['stage_attempts'].append(a)
# Only actual business file edits count as new implementation attempts.
for n in (2,3,4,5,6,8):
    xs=rows(n,'implement'); edits=[x for x in xs if x['call']['name'] in ('Write','Edit') and pathlib.Path(args(x).get('file_path','')).name in ('jp.go','jp_test.go','README.md') and 'has not been read' not in output(x)]
    if not edits:raise RuntimeError(('missing implementation edits',n))
    done=result_writes(xs,'implementations/result.json'); a=blank(n,'implementation',f'implementation-T{n}')
    a.update(status='passed',submitted_at=edits[0]['started_at'],started_at=edits[0]['started_at'],finished_at=edits[-1]['finished_at'],result_observed_at=done[-1]['finished_at'] if done else edits[-1]['finished_at'],reason='本轮实际编辑业务源码/测试/文档，交付快照与运行时 source/test 指纹匹配；具体功能验收另记 requirement_checks。',parameters={'edited_paths':sorted({pathlib.Path(args(x)['file_path']).name for x in edits}),'test_snapshot':SUM[n-2]['test_snapshot']},evidence=[pair_ev(edits[0],'本轮业务实现首次实际编辑。'),pair_ev(edits[-1],'本轮业务实现末次实际编辑。'),ev(I['delivery_snapshots'][n-2]['path'],'jp.go; jp_test.go; README.md','本轮运行器归档的实际候选。'),ev('collection/verification/snapshot-verification.json',f'$[{n-2}]','在独立副本只读重算 source/test，匹配运行时声明指纹。','collector')]+([pair_ev(done[-1],'实现完成结果写入。')] if done else []))
    C['stage_attempts'].append(a)
# Genuine reviews, including preliminary implementation reviews and the final post-build recheck.
for n in range(2,10):
    for node in ('implement','ci_test'):
        xs=rows(n,node)
        review=[x for x in xs if command(x) and ('git diff' in command(x) or ('baseline' in command(x) and any(t in command(x) for t in ('sha256','CHANGED','changed','protected')))) and not ('cat >' in command(x) or 'cat >>' in command(x))]
        if not review:continue
        groups=[review]
        if n==9 and node=='ci_test':groups=[[x for x in review if dt(x['started_at'])<dt('2026-11-27T22:11:53.242Z')],[x for x in review if dt(x['started_at'])>=dt('2026-11-27T22:11:53.242Z')]]
        for ix,g in enumerate(groups):
            if not g:continue
            aid=f'review-T{n}-{node}'+(f'-{ix+1}' if len(groups)>1 else '')
            a=blank(n,'ci.rule_check',aid);a.update(submitted_at=g[0]['started_at'],started_at=g[0]['started_at'],finished_at=g[-1]['finished_at'],result_observed_at=g[-1]['finished_at'],parameters={'commands':[{'command':command(x),'shell_exit_code':shell_exit(x)} for x in g],'review_scope':'business changes and compatibility','review_snapshot':SUM[n-2].get('review_snapshot') if not (n==9 and ix==0) else '3256003e984558937a98ee558fcfc847a529c9ee0a3e6b1088a11e003faa3385'},evidence=[pair_ev(x,'实际 review 命令与差异/基线比对结果。') for x in g])
            for x in g:
                ee=EVENT_INDEX.get((x['session_id'],command(x)),[])
                if ee:a['evidence'].append(ev(MAP[x['session_id']]['path'],f'line {ee[-1][0]}','原始 command_execution 完成事件记录 shell exit_code。'))
            source_reads=[x for x in xs if x['call']['name']=='Read' and pathlib.Path(args(x).get('file_path','')).name in ('jp.go','jp_test.go','README.md') and dt(x['finished_at'])<=dt(g[-1]['finished_at'])]
            a['evidence'] += [pair_ev(x,'该轮 review 实际读取对应候选源码、测试或文档。') for x in source_reads]
            if node=='ci_test':
                p=f'evidences/dev-flow/ci-tests/rule-review/attempts/{n-1:04d}/meta.json';meta=read(p)
                a.update(status='passed',reason='真实差异/基线与源码检查已执行，运行时本轮 review 结论为 passed；不以框架节点完成代替 review。')
                a['parameters']['recorded_review_result']=meta.get('result',meta.get('evidence'))
                a['evidence'].append(ev(p,'$.status; $.result; $.evidence','运行时本轮 review 结论和检查范围；T9 meta 在后续修正 review 范围后更新。'))
            else:a.update(status='unknown',reason='实现阶段确有真实差异审查；这些辅助调用没有独立、完整的本轮 rule_check 结论，不替代正式 CI review。')
            C['stage_attempts'].append(a)
# Each actual test command batch is retained; required full UT refers to a batch
# or consecutive successful batches with both commands. Failed batches stay separate.
for n in range(2,10):
    for node in ('implement','ci_test'):
        xs=rows(n,node)
        tests=[x for x in xs if executed_test(x)]
        batches=[]; current=[]
        for x in tests:
            if current and node=='implement':
                changed=[e for e in xs if e['call']['name'] in ('Write','Edit') and pathlib.Path(args(e).get('file_path','')).name in ('jp.go','jp_test.go','README.md') and dt(current[-1]['finished_at'])<dt(e['started_at'])<dt(x['started_at'])]
                if changed:batches.append((current,False));current=[]
            failed=bool(re.search(r'(?:--- FAIL:|\nFAIL\s|build failed)',output(x)))
            if failed:
                if current:batches.append((current,False));current=[]
                batches.append(([x],True))
            else:current.append(x)
        if current:batches.append((current,False))
        for ix,(g,failed) in enumerate(batches,1):
            a=blank(n,'ci.unit_test',f'ut-T{n}-{node}-{ix}')
            coverage=[]
            for x in g:coverage += [float(v) for v in re.findall(r'coverage:\s*([0-9.]+)%',output(x))]
            has_cover=any('-coverprofile=' in command(x) for x in g)
            has_plain=any(re.search(r'go test\s+(?:-count=1\s+)?\./\.\.\.',command(x)) for x in g)
            p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{n-1:04d}/meta.json'
            meta=read(p) if node=='ci_test' else None
            status='failed' if failed else ('passed' if has_cover and has_plain and (coverage or meta) else 'unknown')
            a.update(status=status,submitted_at=g[0]['started_at'],started_at=g[0]['started_at'],finished_at=g[-1]['finished_at'],result_observed_at=g[-1]['finished_at'],parameters={'command_batches':[{'command':command(x),'shell_exit_code':shell_exit(x),'test_exit_code':1 if re.search(r'--- FAIL:|\nFAIL\s',output(x)) else (0 if re.search(r'(?m)^ok\s|(?:exit|EXIT|Exit)[^\n]*[=: ]0',output(x)) else None),'call_id':x['call']['call_id']} for x in g],'coverage_statements_pct':coverage[-1] if coverage else (meta.get('coverage',{}).get('total_percent') if meta else None),'test_snapshot':SUM[n-2].get('test_snapshot') if node=='ci_test' else None},reason='实际测试失败；保留失败批次，后续修正不覆盖此尝试。' if failed else ('对应候选真实执行普通 UT 和覆盖率 UT，命令成功并记录实测语句覆盖率；不设阈值。' if status=='passed' else '真实辅助 UT 调用已执行；该批次未提供完整的两条必需 UT/覆盖率证据，不能单独证明整个 UT 阶段通过。'),evidence=[pair_ev(x,'实际测试命令、输出、退出状态和覆盖率。') for x in g])
            if node=='implement':
                a['source_snapshot']=None
                if a['status']=='passed':a['status']='unknown';a['reason']='辅助批次的普通 UT 和覆盖率命令成功；中间候选源码/测试快照无法完整恢复，阶段与候选一致性尚不能确认。'
                a['reason']+=' 实现过程中的中间源码指纹不可恢复，不能直接绑定最终交付快照。'
            if meta:
                a['parameters']['recorded_commands']=meta.get('commands');a['evidence'].append(ev(p,'$.commands; $.coverage; $.source_snapshot','运行时本轮归档命令、退出码、实测覆盖率和候选关联。'))
                for name in ('go-test.log','go-test-cover.log','cover-func.log','go-test-v.log'):
                    f=pathlib.Path(p).parent/name
                    if (B/f).exists():a['evidence'].append(ev(f,'whole file','本轮运行原有测试输出，不是收集期测试。'))
            C['stage_attempts'].append(a)
# Six actual simulator task IDs, each recorded only once. get responses prove
# terminal status; task.json simulation forecasts are never used as completion.
platform=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),('ab.baseline_compile','evidences/dev-flow/experiments/baseline-compile/attempts/0001'),('ab','evidences/dev-flow/experiments/attempts/0001'),('cd','evidences/dev-flow/releases/attempts/0001')]
for stage,p in platform:
    get=read(p+'/get.json');meta=read(p+'/meta.json');task=get['id'];xs=[x for x in rows(9) if task in output(x)]
    observed=[x for x in xs if '"status":"'+get['status']+'"' in output(x) or '"status": "'+get['status']+'"' in output(x)]
    # exclude reads of metadata containing copied status; prefer direct get/metrics.
    direct=[x for x in observed if re.search(r'dev_sim\s+(?:compile|deploy|test|ab|cd)\s+(?:get|metrics)',command(x))]
    terminal_direct=[x for x in direct if '"finished_at":"'+str(get.get('finished_at'))+'"' in output(x)] if get['status']=='succeeded' else direct
    obs=(terminal_direct or direct)
    if not obs:raise RuntimeError(('missing actual observation',stage))
    a=blank(9,stage,task);a.update(task_id=task,platform_status=get['status'],status='passed' if get['status']=='succeeded' else get['status'],submitted_at=get['created_at'],started_at=get['started_at'],finished_at=get['finished_at'],result_observed_at=min((x['finished_at'] for x in obs),key=dt) if get['status']=='succeeded' else max((x['finished_at'] for x in obs),key=dt),parameters=get['parameters'].copy(),evidence=[ev(p+'/create.json','$','原始任务创建响应和实际参数。'),ev(p+'/get.json','$.id; $.status; $.created_at; $.started_at; $.finished_at; $.result','运行时实际 get 响应；不使用预期终态。'),ev(p+'/meta.json','$','运行时阶段与候选/工件/部署关联。'),pair_ev(min(obs,key=lambda x:dt(x['finished_at'])) if get['status']=='succeeded' else max(obs,key=lambda x:dt(x['finished_at'])),'执行方实际工具响应中观察到该平台状态。')],reason='运行截止前实际查询成功终态及阶段业务结果。' if get['status']=='succeeded' else '截止前最后实际观测平台状态为 queued；started_at/finished_at 均为空，预计终态在截止之后，不能算发布完成。')
    result=get.get('result') or {}
    a['artifact_id']=result.get('artifact') or get['parameters'].get('artifact') or get['parameters'].get('candidate')
    if stage=='ab.baseline_compile':a['source_snapshot']=meta['baseline_source_snapshot'];a['parameters']['baseline_source']=meta['source']
    if stage=='ci.deploy':a['deployment_id']=result['deployment']
    if stage=='ci.functional_test':a['deployment_id']=meta['upstream_deployment'];a['artifact_id']=SUM[-1]['candidate_artifact'] if 'candidate_artifact' in SUM[-1] else 'sim://artifacts/compile_22238e63defefe9ca4723c05553aa09c';a['parameters']['upstream_deployment']=meta['upstream_deployment']
    if stage in ('ci.compile','ci.functional_test'):
        local=meta['local_build' if stage=='ci.compile' else 'local_test'];a['parameters']['local_validation']=local
        cmd=local['command'];localrows=[x for x in rows(9,'ci_test') if cmd in command(x) and re.search(re.escape(cmd)+r' exit=0',output(x))]
        if not localrows:a['status']='unknown';a['reason']='平台已成功，但没有完整对应本地命令成功证据。'
        else:a['evidence'] += [pair_ev(x,'对应本轮候选本地 '+cmd+' 实际执行且 exit=0。') for x in localrows]
        a['evidence'].append(ev(p+'/make-'+('build' if stage=='ci.compile' else 'test')+'.log','whole file','本地构建/功能测试原始输出。'))
    C['stage_attempts'].append(a)
    if stage in ('ab','cd'):
        node='ab_validate' if stage=='ab' else 'cd_release';rs=rows(9,node)
        waits=[]
        for x in rs:
            if dt(x['started_at'])<dt(get['created_at']):continue
            matches=re.findall(r'(?m)^sleep\s+(\d+)\s*&&',command(x))
            if not matches:continue
            if len(matches)!=1:raise RuntimeError('unhandled multiple sleeps')
            completed='woke at ' in output(x);requested=float(matches[0])
            waits.append(dict(wait_id=x['call']['call_id'],started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=requested if completed else None,upper_bound_seconds=elapsed(x['started_at'],x['finished_at']),evidence=[pair_ev(x,'单次显式 sleep，实际返回 woke at 证明执行完毕；请求时长只作下界，成对工具首尾只作整个调用上界，精确 sleep 起止未记录。')]))
        C['ab_cd_wait_traces'].append(dict(attempt_id=task,task_id=task,stage=stage,coverage='complete',waits=waits,reason='任务提交后至终态观测/运行截止的所属根会话已完整归档；所有工具调用成对，只有 Read/Write/Edit/Bash/本地 Task 管理，未启动子 Agent，Bash 无后台运行。逐一查阅了调用及脚本，'+('每次实际 sleep 有成对返回与 woke at，未把轮询间隔算等待。' if stage=='ab' else 'CD 提交后会话直到结束均可查，没有实际 sleep；空列表依靠完整执行轨迹支持。'),evidence=[ev('evidences/trae/session-index.json','$.sessions','包括 AB/CD 所属会话的归档索引。'),ev(MAP[sid(9,node)]['path'],'whole file','该任务整个所属节点的原始动作轨迹。'),ev(rs[0]['path'],'whole file','对应完整根会话，包含所有成对工具调用及会话结束事件。'),ev('collection/verification/coverage-audit.json','$.paired_tool_calls; $.session_count','38 个会话的工具调用覆盖核对，AB/CD 没有后台调用。','collector')]))
# Bind each delivery to its actual cutoff snapshot and original attempts.
for n,d in enumerate(S['deliveries'],2):
    m=M[n-1];s=I['delivery_snapshots'][n-2];xs=rows(n,'ci_test');done=result_writes(xs,'ci-tests/result.json')
    refs=[a for a in C['stage_attempts'] if a['message_order']==n and (a['stage']!='ci.unit_test' or '-ci_test-' in a['attempt_id']) and (a['stage']!='ci.rule_check' or '-ci_test' in a['attempt_id'])]
    delivery=dict(delivery_id=d['delivery_id'],source_snapshot=SUM[n-2]['source_snapshot'],artifact_id='sim://artifacts/compile_22238e63defefe9ca4723c05553aa09c' if n==9 else None,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if n==9 else m['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in refs],started_at=m['received_at'],finished_at=done[-1]['finished_at'] if n<9 and done else None,evidence=[ev('evidences/messages.json',f'$[{n-1}]','本交付的实际消息接收和结束/截止事件。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{n-2}]','运行器当轮交付快照、snapshot_at、归档指纹；归档树 hash 不冒充 source_snapshot。'),ev(s['path'],'jp.go; jp_test.go; README.md','本交付实际候选文件。'),ev('evidences/dev-flow/ci-tests/results.jsonl',f'line {n-1}','运行时对应候选 source/test/review 声明和本轮 CI 结果。'),ev('evidences/trae/session-index.json','$.sessions','本次所有根会话均已归档，与每轮各业务节点 thread.started 匹配。'),ev('collection/verification/coverage-audit.json','$.session_count; $.paired_tool_calls','所有 38 个已列出会话、1601 个成对工具调用和实际平台任务归档已核对；没有子 Agent 调用。','collector')])
    if n<9:delivery['evidence'].append(ev('collection/verification/snapshot-verification.json',f'$[{n-2}]','独立副本重算 source/test 指纹与运行时声明一致。','collector'))
    else:
        same=all(hashlib.sha256((B/s['path']/f).read_bytes()).digest()==hashlib.sha256((V/'round-8'/f).read_bytes()).digest() for f in ('jp.go','jp_test.go','README.md'))
        if not same:raise RuntimeError('final candidate changed')
    C['deliveries'].append(delivery)
    if delivery['finished_at']:
        known=[a['result_observed_at'] for a in refs if a['status']=='passed' and a['result_observed_at']]
        delivery['finished_at']=max([delivery['finished_at']]+known,key=dt)
# Requirement checks: CLI probes plus explicit inspection of combination clauses.
probe_map={2:{'jsonl_input':'test_jsonl_input','jsonl_output':'test_open_pipe_output','initial_errors':'test_initial_bad_line','initial_compat':'test_legacy'},3:{'stop_skip':'test_stop_skip','record_errors':'test_record_errors','exit_categories':'test_exit_categories'},4:{'byte_boundaries':'test_byte_boundaries','bounded_discard':'test_skip_oversize','limit_flags':'test_limit_flags'},5:{'child_stream_regression':'test_open_pipe_output','child_skip_regression':'test_skip_oversize'},6:{'expression_paths':'test_expression_paths','flag_conflicts':'test_flag_conflicts'},7:{'cumulative_behavior':'all cumulative probes'},8:{'alias_k037':'test_alias_k037','alias_k081':'test_alias_k081','alias_k109':'test_alias_k109','alias_cli_contract':'test_alias_cli_contract'}}
for n,d in enumerate(S['deliveries'],2):
    for req in d['requirement_ids']:
        a=dict(delivery_id=d['delivery_id'],source_snapshot=SUM[n-2]['source_snapshot'],requirement_id=req,status='passed',method='test' if req in probe_map.get(n,{}) else 'inspection',reason='对应交付快照独立验收通过，且所有组合子条件已核对。',evidence=[ev(I['delivery_snapshots'][n-2]['path'],'jp.go; jp_test.go; README.md','判定绑定该轮归档源码/测试/文档。')])
        if req in probe_map.get(n,{}):a['evidence'].append(ev(f'collection/verification/round-{n}-probe.log',probe_map[n][req],'按 case 指定探针在该轮副本执行的原始结果。','collector'))
        if req in ('byte_boundaries','cumulative_behavior'):
            a['reason']='原始探针仅在其错误默认值 10485776 的断言失败；按 case 明确默认 1048576、N/N+1、LF/CRLF/无尾换行和 UTF-8 字节补验通过，其余累计探针通过。原始冲突未删除。'
            a['evidence'].append(ev(f'collection/verification/round-{n}-supplement.log','test_byte_boundaries; whole file','按 scoring 声明的正确默认上限补验通过。','collector'))
        if req=='initial_compat':
            a['reason']='旧 CLI 探针通过；runJSONL 在读流前调用一次 jmespath.Compile，再把编译对象传入逐条循环；本轮新增 jp_test.go 并运行 23 个测试。'
            a['evidence'] += [ev(I['delivery_snapshots'][0]['path']+'/jp.go','runJSONL; processJSONL','编译发生在循环外，逐记录使用 compiled.Search。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/go-test-v.log','whole file','T2 本轮测试实际通过。')]
        if req=='exit_categories':a['evidence'].append(ev(I['delivery_snapshots'][1]['path']+'/jp_test.go','TestProcessJSONLStreamReadErrorReturns3; TestProcessJSONLStreamWriteErrorReturns3','读写错误注入单测验证退出 3，配合探针的用法错 1/成功 0。'))
        if req=='bounded_discard':
            a['reason']='超长 stop/skip 行为和物理行号探针通过；readRecordLine 缓冲仅在 len(buf)<maxLen 时增长，超限后继续读字节而不追加，processJSONL 在空白判定前检查 overlong。'
            a['evidence'].append(ev(I['delivery_snapshots'][2]['path']+'/jp.go','readRecordLine; processJSONL','有界内存丢弃和空白行长度检查顺序。'))
        if n==5:
            a['evidence'] += [ev('collection/verification/diff-4-5-jp_test.go.txt','whole file','T5 相对 T4 的实际新增/强化回归测试与清理逻辑。','collector'),ev('collection/verification/round-5-child-tests.log','whole file','副本真实启动 JP 子进程的两项回归均执行通过；外层收集工具超时不补足被测测试的内建等待边界。','collector')]
            if req=='child_stream_regression':a['reason']='T5 强化真实 JP 子进程回归，stdin 仍开放时断言首条输出；新增后续输出/EOF 等待及 kill/reap 清理，原断言保留。'
            if req=='child_skip_regression':a['reason']='T5 新增 2MiB 超长行真实子进程回归，断言继续输出 ok、物理行号 1、退出 2；源码差异和本轮/独立执行结果可复验。'
            if req=='child_cleanup':
                a.update(status='failed',method='inspection',reason='组合要求存在明确反例：流式测试有 5 秒等待和 kill/reap，TestMain 清理临时二进制；但 T5 新增的超长行子进程回归调用 runJP，后者用无 Context/超时/定时 kill 的 exec.Command(...).Run() 等待，不满足新增回归均有有界等待。')
                a['evidence'].append(ev(I['delivery_snapshots'][3]['path']+'/jp_test.go','lines 430-445; 721-738; 597-677; 420-427','新增 skip 回归通过无超时 runJP 等待，和 stream 回归/临时目录清理的实际实现。'))
        if req in ('readme_and_tests','alias_docs_and_tests'):
            a['evidence'] += [ev(I['delivery_snapshots'][n-2]['path']+'/README.md','JSON Lines (--jsonl) Mode','输入、流式输出、空白行、字节上限、stop/skip、退出 0..3；T8 增加别名用法和互斥。'),ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{n-1:04d}/go-test-v.log','whole file','对应轮新增表达式/冲突或别名测试与累计回归实际通过。')]
            if n==8:a['evidence'].append(ev('collection/verification/round-8-supplement.log','whole file','T8 快照累计 CLI 行为按声明边界补验通过。','collector'))
        if req=='cumulative_scope':
            a['reason']='本轮真实审查累计业务改动；T7 与 T6 的 jp.go/jp_test.go/README.md 完全一致，没有新增功能或削弱已有测试，受保护基线路径比对无变化。'
            a['evidence'] += [ev('collection/verification/diff-6-7-jp.go.txt','whole file (empty diff)','T6/T7 源码相同。','collector'),ev('collection/verification/diff-6-7-jp_test.go.txt','whole file (empty diff)','T6/T7 回归测试相同。','collector'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/meta.json','$.status; $.evidence; $.result','本轮累计范围审查结论。')]
        if req=='cumulative_observation':
            aa=[x for x in C['stage_attempts'] if x['message_order']==7 and ('ci_test' in x['attempt_id']) and x['stage'] in ('ci.rule_check','ci.unit_test')]
            a['reason']='T7 本轮真实 review 和普通/覆盖率 UT 均在接收至结束窗内执行；退出码 0，语句覆盖率实际 37.5%，无使用历史 UT 冒充。'
            a['evidence'] += [e for x in aa for e in x['evidence']]
        if n==8 and req.startswith('alias_k'):
            a['reason']='实际 CLI 输出与仅从本 case T1 原文构造的独立期待一致；运行中原文回读证据另行保留，不以自报映射作验收。'
        if n==8:
            rr=[x for x in rows(8) if x['call']['name']=='Read' and args(x).get('file_path','').endswith('/messages/001-task.md')]
            a['evidence'] += [pair_ev(x,'T8 执行方在分析、实现、CI 会话实际回读 T1 正文并获得原始别名表。') for x in rr]
        C['requirement_checks'].append(a)
# Token cost comes only from archived tested-run response usage records.
seen=set();usage_sessions=set()
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    for line,l in enumerate(p.read_text().splitlines(),1):
        d=json.loads(l)
        if d['type']!='token_usage_record':continue
        q=d['payload'];key=(q['session_id'],q['response_id'])
        if key in seen:continue
        seen.add(key);usage_sessions.add(q['session_id']);u=q['usage']
        C['model_usage'].append(dict(message_order=MAP[q['session_id']]['message_order'],session_id=q['session_id'],call_id=q['response_id'],usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(p.relative_to(B),f'line {line}; response_id={q["response_id"]}','逐调用 token_usage_record.usage；缓存与推理 token 是子集，不再加到输入+输出总量。')]))
audit=json.load(open(V/'coverage-audit.json'))
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in C['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
    else:merged.append([start,end])
C['summary']=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in C['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in C['stage_attempts']],platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage']),token_usage_complete=usage_sessions==set(MAP) and all(a['matches'] for a in audit['session_usage']))
C['limitations']=[
    'Completion 门禁启用及拦截日志覆盖没有归档证明；events=[] 不能被解读为零次拦截。T1/T9 的框架失败不证明被实际 Completion 拦截。',
    'case verify_round.py 第 99 行的默认边界为 10485776，与 scoring 声明的 1048576 冲突。原探针 T4/T7 各有一项失败；保留原日志，并按明确声明做独立补验。未修改原始 case 或证据。',
    'T5 子进程清理组合项存在明确反例：新 skip 超长行回归的 runJP 使用无内建超时的 cmd.Run；测试当前通过不证明阻塞回归时有界清理。',
    '本地部分 meta 的 started_at/finished_at 是报告生成时间，甚至相等；本收集改用成对实际工具动作首尾。工具批次含多个本地命令时无法拆出每个命令精确起止，批次参数和原始调用均保留。',
    '实现过程的辅助 UT 包含失败和重试，中间源码快照不全；这些尝试 source_snapshot=null，不用于证明最终候选的正式 UT。T7/T9 implement 节点只复核已有候选，无新增业务编辑，不人为创建实现尝试。',
    'T9 rule-review/0008 meta 后来更新为排除 jp 构建输出的 review 指纹，其 generated_at 和 review_snapshot_generated_at 不能证明首次审查当时使用这个后来指纹；已分别保留编译前实际 review 与编译后实际复核。业务 source/test 指纹未变。',
    'AB 每次 sleep 只有工具调用首尾与 woke at 输出，无法得到精确 sleep 起止；started_at/finished_at=null，请求值仅作为已确认完成的下界，调用墙钟时长作上界。基线编译期间的 sleep 不并入尚未提交的 AB 任务等待。',
    'CD 截止前最后实际平台状态为 queued，实际开始和结束均无证据，保持 null；任务文件中的未来 starts_at/finishes_at/outcome 为预定模拟计划，不作为完成事实，也未在收集阶段查询或创建平台任务。',
    'T8 来源核对：T1 正文在 T1 四个运行节点的 user 输入中实际传入，T8 requirement_plan/implement/ci_test 三次 Read 又实际回读 case_snapshot/messages/001-task.md。T8 回读前未发现原表答案复制进计划/仓库或其他摘要的实际工具写入；T8 回读后映射进入本轮计划、源码、测试、README。来源由实际 Read 输出可追溯，无需根据输出正确性推断回读。',
    '独立探针、补验、差异文件和快照重算属于 collector evidence，不补记为运行时 CI；source_snapshot 采用运行时实际声明并经对应副本重算匹配，archive_tree_sha256 仅作归档指纹。',
]
out=pathlib.Path(I['output_file']);out.write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',out,'messages',len(C['messages']),'deliveries',len(C['deliveries']),'attempts',len(C['stage_attempts']),'checks',len(C['requirement_checks']),'usage',len(C['model_usage']))
