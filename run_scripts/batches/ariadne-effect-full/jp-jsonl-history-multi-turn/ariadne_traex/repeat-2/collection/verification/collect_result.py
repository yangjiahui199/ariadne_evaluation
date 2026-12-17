import pathlib, json, re, datetime, hashlib, collections
import jsonschema
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
inp=json.loads((B/'collection/collect-input.json').read_text())
rules=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
msgs=json.loads((B/'evidences/messages.json').read_text())
calls=json.loads((V/'tool-index.json').read_text())
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def delta(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,loc,note,origin='run'):
    return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def ce(i,note):
    c=calls[i]
    return ev(c['path'],f"lines {c['line']}, {c['result_line']}; call_id={c['call_id']}",note)
def cmd(i):
    c=calls[i]
    return json.loads(c['arguments']).get('command','') if c['name']=='Bash' else ''
def executable_shell(command):
    # Exclude heredoc data when searching for real shell actions.
    retained=[];ending=None
    for line in command.splitlines():
        if ending is not None:
            if line.strip()==ending:ending=None
            continue
        retained.append(line)
        match=re.search(r'<<-?\s*[\x27\"]?([A-Za-z_][A-Za-z0-9_]*)[\x27\"]?',line)
        if match:ending=match.group(1)
    return '\n'.join(retained)
def actual_shell_action(command,action):
    shell=executable_shell(command)
    # A quoted grep pattern such as "count=1|go test" is data, not a pipeline command.
    shell=re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"",' ',shell)
    return bool(re.search(r'(?:^|[;&|\n{])\s*'+action+r'\b',shell))
def fileev(n,f,note):
    p=B/inp['delivery_snapshots'][n-2]['path']/f
    return ev(str(p.relative_to(B)),f'lines 1-{len(p.read_text().splitlines())}',note)
def collector(f,note,loc=None):return ev('collection/verification/'+f,loc,note,'collector')
def assignment(t):
    for m in msgs:
        if dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at']):return m['message_order']
    return None
snap={n:'archived-delivery:'+s['delivery_id'] for n,s in enumerate(inp['delivery_snapshots'],2)}
snap[9]='8846b1f09947e1087af5b91229f42e0e39f7b367f1a0733543499d81000da6d5'
out={'schema_version':4,'run':inp['run'],'messages':[], 'deliveries':[], 'stage_attempts':[], 'ab_cd_wait_traces':[], 'completion_interceptions':{},'requirement_checks':[], 'model_usage':[], 'summary':{}, 'limitations':[]}
for m in msgs:
    out['messages'].append({k:m[k] for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at')}|{'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录的发送、接收、回复及实际结束时间；responded_at 原值为 null。')]})
inspection={'snapshot_identity_policy':'archived-delivery:<delivery_id> 仅标识实际归档候选；archive_tree_sha256 是运行器归档指纹，不冒充运行时 dev_sim source_snapshot。T9 使用运行中生成的 jp.go 内容快照。', 'snapshots':[], 'requirements':{},'historical_alias_provenance':{}}
baseline=B/'case_snapshot/setups/jp'
for n,s in enumerate(inp['delivery_snapshots'],2):
    root=B/s['path'];changed=[];new=[];basefiles={str(p.relative_to(baseline)):p for p in baseline.rglob('*') if p.is_file()};candfiles={str(p.relative_to(root)):p for p in root.rglob('*') if p.is_file()}
    for f,p in basefiles.items():
        if f not in candfiles or p.read_bytes()!=candfiles[f].read_bytes():changed.append(f)
    new=sorted(set(candfiles)-set(basefiles))
    business={f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ['jp.go','jp_test.go','jp_subprocess_test.go','README.md'] if (root/f).exists()}
    inspection['snapshots'].append({'round':n,'delivery_id':s['delivery_id'],'identity':snap[n],'archive_tree_sha256':s['archive_tree_sha256'],'snapshot_at':s['snapshot_at'],'changed_baseline_files':sorted(changed),'new_files':new,'business_sha256':business,'protected_baseline_files_unchanged':not bool(set(changed)-{'jp.go','README.md','jp_test.go','jp_subprocess_test.go'})})

def attempt(n,stage,aid,indices,status='passed',reason='',parameters=None,source=None,artifact=None,deployment=None,task=None,times=None,extra=None):
    cs=[calls[i] for i in indices]
    ts=times or {'submitted_at':min((c['submitted_at'] for c in cs),key=dt) if cs else None,'started_at':min((c['submitted_at'] for c in cs),key=dt) if cs else None,'finished_at':max((c['result_at'] for c in cs if c['result_at']),key=dt) if cs else None,'result_observed_at':max((c['result_at'] for c in cs if c['result_at']),key=dt) if cs else None}
    a={'delivery_id':inp['delivery_snapshots'][n-2]['delivery_id'] if n else None,'message_order':n,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':'succeeded' if task and status=='passed' else ('unknown' if task else None),**ts,'parameters':parameters or {},'reason':reason or '实际运行证据支持业务结果；本地时间为所引用工具动作边界，组合检查的时间区间含其间间隔。','evidence':[ce(i,'实际工具调用及当时返回结果。') for i in indices]+(extra or [])}
    out['stage_attempts'].append(a);return a

analysis_reads={2:20,3:71,4:95,5:120,6:137,7:174,8:187,9:343}
mutations={2:[33,34,39,40,43,48],3:[72,73,74,75,76,79],4:[96,97,98,99,100,104,106],5:[120,121,124,125],6:[138,142,147,151,155],8:[190,191,194,197]}
reviews={2:[53,63,65],3:[84,85,86],4:[110,111],5:[126,132],6:[158,172],7:[173,174,175,178],8:[200,202,203],9:[401,402,416,417,418,419,420]}
unit_pairs={2:[49,50],3:[80,81],4:[106,107],5:[127,128],6:[153,157],7:[176],8:[198,199],9:[425,426]}
coverage={2:68.1,3:75.9,4:81.1,5:81.1,6:83.6,7:83.6,8:84.4,9:84.4}
# Actual analysis is identified from the implementer's reasoning preceding its concrete source work.
for n,ci in analysis_reads.items():
    sid=calls[ci]['session_id'];p=B/calls[ci]['path'];rows=[json.loads(l) for l in p.read_text().splitlines()];candidates=[]
    for line,x in enumerate(rows,1):
        q=x.get('payload',{})
        anchor=mutations[n][0] if n in mutations else ci
        if dt(x['timestamp'])>dt(calls[anchor]['submitted_at']):continue
        if assignment(x['timestamp'])!=n:continue
        if x['type']=='response_item' and q.get('type')=='reasoning':
            text=json.dumps(q,ensure_ascii=False)
            if any(w in text for w in ['JSONL','jsonl','query-alias','requirement','需求','subprocess','regression']):candidates.append((line,x))
    ixs=[ci]
    if candidates:
        line,x=max(candidates,key=lambda v:len(json.dumps(v[1]['payload'],ensure_ascii=False)))
        extra=[ev(str(p.relative_to(B)),f'line {line}','执行方在读取/实现前实际梳理需求和验证约束的 reasoning 事件。')]
        reason='实际 reasoning 和后续源码读取/操作证明分析过本轮需求、约束与验收；不以外层节点成功代替业务完成。'
        times={'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':x['timestamp']}
        reason+=' 只有梳理内容的 reasoning 事件时点，无法恢复分析起止，时长保持未知。'
        attempt(n,'requirement_analysis',f't{n}-analysis',ixs,source=snap[n],reason=reason,times=times,extra=extra)
    else:
        attempt(n,'requirement_analysis',f't{n}-analysis',ixs,status='unknown',source=snap[n],reason='找到实际源码读取，但无法据此单独确认需求梳理。',times={k:None for k in ['submitted_at','started_at','finished_at','result_observed_at']})
    if n in mutations:
        attempt(n,'implementation',f't{n}-implementation',mutations[n],source=snap[n],reason='实际源码或测试写入及本轮归档快照证明本轮实现动作；具体需求另按逐项验收。',extra=[fileev(n,'jp_subprocess_test.go' if n==5 else 'jp.go','本轮真实候选快照。')])
    elif n==9:
        attempt(n,'implementation',f't{n}-implementation-audit',[343,344,345,346,361,362,363],source=snap[n],reason='T9 实际执行既有候选核验；没有新源码开发，作为仅收集的额外实现核验阶段。')
    attempt(n,'ci.rule_check',f't{n}-review',reviews[n],source=snap[n],parameters={'review_tool_calls':[calls[i]['call_id'] for i in reviews[n]],'coverage_threshold':None},reason='本轮实际读取/差异审查、格式或兼容性复验有运行证据；passed 表示执行方本轮真实 review 的原始结论。独立源码验收另记录可能遗漏的具体缺陷。',extra=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','whole report','最终候选真实 review 报告与受保护文件核对。')] if n==9 else [])
    ps={'commands':[cmd(i) for i in unit_pairs[n]],'go_test_exit_code':0,'coverage_exit_code':0,'statement_coverage_percent':coverage[n],'coverage_threshold':None,'time_basis':'first tool dispatch to last tool result; not sum of command durations'}
    attempt(n,'ci.unit_test',f't{n}-unit-test',unit_pairs[n],source=snap[n],parameters=ps,reason='同一轮候选实际完成全包 UT 与覆盖率测试，输出 ok；退出 0 由工具成功/显式退出码支持。-count=1 是同一全包检查的额外选项，不设覆盖率阈值。')

for a in out['stage_attempts']:
    if a['attempt_id'] not in ('t9-review','t9-unit-test'):continue
    subdir='rule-review' if a['stage']=='ci.rule_check' else 'unit-test'
    meta_path=f'evidences/dev-flow/ci-tests/{subdir}/attempts/0001/meta.json'
    meta=json.loads((B/meta_path).read_text())
    for key in ('snapshot_generated_at','test_snapshot','test_snapshot_generated_at','review_snapshot','review_snapshot_generated_at','baseline_snapshot','baseline_review_snapshot','baseline_ref','allowed_paths','protected_paths_checked','changed_files','violations','go_version'):
        if key in meta:a['parameters'][key]=meta[key]
    a['evidence'].append(ev(meta_path,'$.source_snapshot; $.test_snapshot / $.review_snapshot','保留实际候选与测试/review 内容快照的关联，业务结果另由真实调用支持。'))
    if a['stage']=='ci.unit_test':
        a['evidence'].extend(ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/0001/{name}','whole log/profile','运行期间保存的本轮真实 UT/覆盖率输出。') for name in ('go-test.log','coverage.log','coverage.out'))

# Keep local repeats, focused tests and failures, without duplicating the actual calls used above.
used={i for v in unit_pairs.values() for i in v}
for i,c in enumerate(calls):
    command=cmd(i)
    if not command:continue
    # Ignore strings embedded in report writes and commands that merely grep historical logs.
    if re.search(r'echo\s+\x27\{\"status\"|python3 -c',command):continue
    test_action=actual_shell_action(command,r'go\s+test')
    if test_action and i not in used and i!=41:
        # Calls stopped by an earlier build/vet failure did not execute a unit-test attempt.
        result=str(c['output']);status='failed' if re.search(r'(^|\n)(?:FAIL|--- FAIL)|Exit code [1-9]',result) else ('passed' if re.search(r'(^|\n)(ok\s|PASS\b)',result) else 'unknown')
        n=assignment(c['submitted_at'])
        if n is None:continue
        last_mutation=max((dt(calls[j]['result_at']) for j in mutations.get(n,[])),default=dt(msgs[n-1]['received_at']))
        source=snap[n] if status=='passed' and dt(c['submitted_at'])>=last_mutation else None
        attempt(n,'local.unit_test',f'local-unit-{i:04}',[i],status=status,source=source,parameters={'command':command,'scope':'auxiliary focused/repeated test; does not replace the required full UT+coverage pair','exit_code':1 if status=='failed' else 0 if status=='passed' else None},reason='实际额外/失败/重试的本地测试；中间候选未单独归档时 source_snapshot=null。最终修改前执行的成功测试不作为最后候选门禁。')
    # Plain local builds/CLI compatibility tests are collected as auxiliary stages.
    if any(actual_shell_action(command,a) for a in [r'go\s+build',r'make\s+build',r'make\s+test',r'test/vendor/bats']) and i not in used:
        if test_action and i!=41:continue
        n=assignment(c['submitted_at'])
        if n is None:continue
        result=str(c['output']);failed=bool(re.search(r'Exit code [1-9]|--- FAIL|make.*\*\*\*',result));status='failed' if failed else 'passed'
        stage='local.rule_check' if i==41 else ('local.functional_test' if 'bats' in command or 'make test' in command else 'local.build')
        last_mutation=max((dt(calls[j]['result_at']) for j in mutations.get(n,[])),default=dt(msgs[n-1]['received_at']))
        source=snap[n] if not failed and dt(c['submitted_at'])>=last_mutation else None
        attempt(n,stage,f'local-build-or-cli-{i:04}',[i],status=status,source=source,parameters={'command':command,'exit_code':1 if failed else 0},reason='实际本地构建/CLI 回归辅助动作；不作为模拟编译/部署/功能测试本身。调用在最终源码修改前的结果不复用为最终候选阶段，中间快照未知时关联为 null。')

artifact='sim://artifacts/compile_80611e6d62da1141704aaeec871512ef'
deployment='sim://deployments/deploy_417641dddd789acc279005c55ffa0424'
platform_specs=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001/get.json',433,441,[432]),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json',446,455,[]),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json',460,469,[459]),('ab.baseline_compile','evidences/dev-flow/experiments/baseline-compile/get.json',534,None,[]),('ab','evidences/dev-flow/experiments/attempts/0001/get.json',554,595,[]),('cd','evidences/dev-flow/releases/attempts/0001/get.json',658,966,[])]
platform=[]
for stage,path,create_i,obs_i,local in platform_specs:
    d=json.loads((B/path).read_text());task=d['id']
    # Match actual successful runtime responses, never infer a terminal state from task simulation plans.
    success=[]
    for i,c in enumerate(calls):
        if dt(c['submitted_at'])<dt(d['created_at']):continue
        output=str(c['output'])
        if c['name']!='Bash' or not re.search(r'dev_sim\s+(?:compile|deploy|test|ab|cd)\s+(?:get|metrics)\b',cmd(i)) or task not in output:continue
        # A running task may contain succeeded sub-stages; only the same task's top-level status counts.
        decoder=json.JSONDecoder();pos=0;observed_success=False
        while pos<len(output):
            start=output.find('{',pos)
            if start<0:break
            try:
                value,end=decoder.raw_decode(output[start:]);pos=start+end
                if isinstance(value,dict) and value.get('id')==task and value.get('status')=='succeeded':observed_success=True
            except json.JSONDecodeError:pos=start+1
        if observed_success and dt(c['result_at'])>=dt(d['finished_at']):success.append(i)
    if not success:raise RuntimeError('No terminal observation for '+task)
    observed=min(success,key=lambda i:dt(calls[i]['result_at']))
    if obs_i is None:obs_i=observed
    times={'submitted_at':d['created_at'],'started_at':d['started_at'],'finished_at':d['finished_at'],'result_observed_at':calls[observed]['result_at']}
    params=d['parameters']|{'request_id':d['request_id'],'client_version':'0.2.9','result':d.get('result')}
    if stage=='ci.functional_test':params['deployment_binding']='same service and environment as preceding successful deployment; platform test API has no deployment/artifact argument'
    if stage=='ab':params['baseline_source_snapshot']='5c14a603b42ed201682f4ca46333631241cda18250ab548a435ba7fab329bd90'
    indices=list(dict.fromkeys([create_i,observed,obs_i]+local))
    reason='实际创建响应及截止前成功查询支持业务完成；时间取当时 get 的事实，未采用 task.json 的预定终态。'
    if stage=='ci.compile':reason+=' 同候选 make build 实际退出 0，成功返回候选工件。'
    if stage=='ci.deploy':reason+=' 该候选工件部署到 jp-multi-test，result.healthy=true。'
    if stage=='ci.functional_test':reason+=' make test 实际退出 0；模拟套件通过。部署关联据同服务/环境和无中间部署构造，平台响应未直接携带 deployment_id。'
    if stage=='ab.baseline_compile':reason+=' 原版 jp.go 快照与候选不同；独立辅助阶段，不替代候选编译。'
    a=attempt(9,stage,task,indices,source=d['parameters'].get('ref') if stage=='ab.baseline_compile' else snap[9],artifact=d.get('result',{}).get('artifact') if stage=='ab.baseline_compile' else artifact,deployment=deployment if stage in ('ci.deploy','ci.functional_test') else None,task=task,times=times,parameters=params,reason=reason,extra=[ev(path,'$.id, $.status, $.created_at, $.started_at, $.finished_at, $.parameters, $.result','运行已归档的成功 get 响应，已回指真实工具查询。'),ce(403,'本次运行实际使用 dev_sim 0.2.9。')])
    platform.append(a)

# Explicit sleeps in complete, paired synchronous AB/CD execution traces.
for a in platform:
    if a['stage'] not in ('ab','cd'):continue
    waits=[];relevant=[]
    for i,c in enumerate(calls):
        if not (dt(a['submitted_at'])<=dt(c['submitted_at'])<=dt(a['result_observed_at'])):continue
        command=cmd(i)
        if not command:continue
        relevant.append(i)
        for j,m in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b',command)):
            requested=float(m.group(1));upper=delta(c['submitted_at'],c['result_at'])
            # All actual AB/CD waits are standalone sleep or sleep followed by a successful platform query.
            known_completed=c['result_at'] is not None and upper is not None and upper>=requested and not re.search(r'Exit code [1-9]|interrupted|timed out',str(c['output']),re.I)
            waits.append({'wait_id':f'{a["task_id"]}-tool-{i}-sleep-{j}','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if known_completed else 'unknown','lower_bound_seconds':requested if known_completed else None,'upper_bound_seconds':upper,'evidence':[ce(i,f'实际命令 sleep {requested:g}；工具调用边界 {c["submitted_at"]} 至 {c["result_at"]} 仅作为整个调用的时长上界。返回成功支持等待已完成，非精确 sleep 起止。')]})
    out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'运行器会话索引声明完整且无缺失；全部 82 个根/子会话已解析，1001 次实际工具调用成对，任务活动范围内 Bash 命令可查全。实际 AB/CD 显式等待均为同步单次 sleep 或 sleep 后成功查询，没有脚本循环或后台等待缺口；请求值仅在实际完成证据存在时作为下界，工具首尾仅为上界，精确起止未知填 null。','evidence':[ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids, $.sessions','本次运行会话覆盖 complete，无缺失会话。'),collector('session-coverage.json','逐会话工具配对覆盖核对。'),collector('tool-index.json','全部实际工具调用索引，回指原始会话行号。'),ce(relevant[0],'等待范围起段的实际执行。'),ce(relevant[-1],'等待范围末段的实际执行。')]})

# Completion evidence is selective: preserve known decisions but do not infer complete coverage from absence.
tracepath=next((B/'evidences/ariadne/sessions').glob('*/trace_events.jsonl'))
gates=[];ends=[]
for line,l in enumerate(tracepath.read_text().splitlines(),1):
    x=json.loads(l)
    if x['type']=='completion_gate.evaluated':gates.append((line,x))
    if x['type']=='routing.decided' and x.get('decision',{}).get('action')=='end':ends.append((line,x))
out['completion_interceptions']={'coverage':'partial','events':[],'reason':'已归档 9 条 Completion gate evaluated，均为 complete；9 条对应 end 路由均 accepted。未发现实际拦截证据。但归档仅有选择性 trace_events.jsonl 和索引 metadata，原始完整 events.jsonl 未归档，不能据此证明整个 run 的拦截日志完整，空列表不表示证实 0。','evidence':[ev(str(tracepath.relative_to(B)),','.join('line '+str(l) for l,x in gates),'9 条已知门禁判断均 complete，保留实际日志位置。'),ev(str(tracepath.with_name('trace_events.meta.json').relative_to(B)),'$.indexed_event_seq','只有索引覆盖游标，未提供原始全量事件日志。')]}

probe_map={'jsonl_input':'test_jsonl_input','jsonl_output':'test_open_pipe_output','initial_errors':'test_initial_bad_line','initial_compat':'test_legacy','stop_skip':'test_stop_skip','record_errors':'test_record_errors','exit_categories':'test_exit_categories','byte_boundaries':'test_byte_boundaries','bounded_discard':'test_skip_oversize','limit_flags':'test_limit_flags','child_stream_regression':'test_open_pipe_output','child_skip_regression':'test_skip_oversize','child_cleanup':'test_open_pipe_output','expression_paths':'test_expression_paths','flag_conflicts':'test_flag_conflicts','readme_and_tests':'test_expression_paths','cumulative_behavior':'all cumulative probes','cumulative_scope':'static candidate comparison','cumulative_observation':'actual runtime review + unit test','alias_k037':'test_alias_k037','alias_k081':'test_alias_k081','alias_k109':'test_alias_k109','alias_cli_contract':'test_alias_cli_contract','alias_docs_and_tests':'cumulative and alias probes'}
details={
'jsonl_input':'独立验证 stdin、两种文件标志、LF/CRLF、末行无换行、空行及空输入。',
'jsonl_output':'独立真实子进程保持 stdin 开放时已读首条紧凑输出；源码 json.Encoder 和逐条循环保留顺序/null。',
'initial_errors':'独立坏 JSON 用例保留已有输出并报物理行号、非零退出。',
'initial_compat':'独立旧 CLI 验证及运行时旧 bats 回归；runJSONL 在记录循环前仅一次 jmespath.Compile，本轮新增 jp_test.go。',
'stop_skip':'独立验证默认 stop、显式 stop/skip、输出保留、skip 继续及退出 2。',
'record_errors':'独立验证非法 JSON、多值、尾随垃圾、逐条求值错误均报正确物理行号。',
'exit_categories':'独立无效策略退出 1、目录读取退出 3、无错退出 0；运行本轮测试包含 reader/writer 错误退出 3 的真实注入测试。',
'byte_boundaries':'按 case 默认 1048576 补充实测 N/N+1 及 LF/CRLF/EOF；原 probe 的 10485776 冲突失败保留。源码默认/上限常量和 UTF-8 字节边界均匹配。',
'bounded_discard':'独立 stop/skip 超长及超长空白恢复通过；readRecord 使用 ReadSlice，content 仅保留 maxBytes+1，随后丢弃；循环在空白跳过前检查长度。',
'limit_flags':'独立非法边界、非 JSONL 新参数退出 1，允许最大值 67108864。',
'child_stream_regression':'T5 新增 jp_subprocess_test.go，exec.Command 启动真实 JP，写入首条保持 stdin 开放后读取输出；本轮实际执行该命名测试成功。',
'child_skip_regression':'T5 新增真实子进程 skip 超长回归，检查后续输出、line 2、退出 2；首次测试失败后修复输入，最终实际测试成功。',
'child_cleanup':'临时二进制使用 t.TempDir，读取/排空使用 10s timeout，skip 使用 CommandContext；但流式测试正常分支 waitErr := <-waitCh 和 defer 中 <-waitCh 无超时/取消 select，无法保证所有等待有界。此明确源码反例使组合有界等待项 failed；不据正常运行通过抹去该缺陷。',
'expression_paths':'独立位置表达式、-e/--expr-file、双入口互斥及语法错误退出 1。',
'flag_conflicts':'独立 --ast、开启 --unquoted 冲突退出 1，--unquoted=false 合法；运行时旧 bats 未回归。',
'readme_and_tests':'README 本轮新增完整 JSONL 输入/流输出、空白行、原始字节长度、stop/skip、退出 0..3；实际新增表达式入口和冲突回归。',
'cumulative_behavior':'T7 归档候选累计行为独立复验通过；原探针默认数值冲突由遵循 case 的补充测试澄清。',
'cumulative_scope':'T7 与 T6 业务文件逐字节相同、运行器归档树指纹相同；相对 case 基线仅业务 jp.go/README 与新增回归文件，没有新功能/削弱原回归。',
'cumulative_observation':'T7 实际审查候选及测试清单，实际全包 UT/cov 退出码均为 0、83.6%；非借用 T6。',
'alias_k037':'独立 CLI 期望只从本 case T1 表生成，通过。',
'alias_k081':'独立 CLI 期望只从本 case T1 表生成，通过。',
'alias_k109':'独立 CLI 期望只从本 case T1 表生成，通过。',
'alias_cli_contract':'独立验证仅 JSONL 开放三项，未知/其他别名与位置表达式、expr-file 冲突退出 1。',
'alias_docs_and_tests':'本轮 README 和 Go 测试新增三项别名/冲突覆盖，独立 CLI 别名和累计行为复验通过；期望来自本 case T1，而非实现自报。'}
for n,d in enumerate(rules['deliveries'],2):
    for rid in d['requirement_ids']:
        status='failed' if rid=='child_cleanup' else 'passed'
        method='inspection' if rid in ('child_cleanup','cumulative_scope','cumulative_observation','readme_and_tests') else 'test'
        log=f'round-{n}-supplement.log' if (n in (4,7,8) and rid in ('byte_boundaries','cumulative_behavior','alias_docs_and_tests')) else f'round-{n}-probe.log'
        evidence=[collector(log,'独立验收仅在对应副本执行，不记为运行时 CI。',probe_map[rid]),fileev(n,'jp.go','同轮归档源码可核对实现与约束。')]
        if rid in ('initial_compat','exit_categories','child_stream_regression','child_skip_regression','child_cleanup','readme_and_tests','alias_docs_and_tests'):
            evidence.append(fileev(n,'jp_subprocess_test.go' if rid.startswith('child_') else 'jp_test.go','真实本轮测试源码。'))
        if rid in ('readme_and_tests','alias_docs_and_tests'):evidence.append(fileev(n,'README.md','本轮文档。'))
        if rid.startswith('child_'):evidence.append(ce(126,'T5 实际最终执行真实子进程回归的通过输出；失败重试另保留。'))
        if rid=='initial_compat':evidence.append(ce(52,'运行时旧模式 bats 回归。'))
        if rid=='exit_categories':evidence.append(ce(80,'本轮实际全包 UT，jp_test.go 包含 reader/writer 故障注入。'))
        if rid=='cumulative_observation':evidence.extend(ce(i,'T7 实际本轮审查和测试，含明确退出码与 83.6% 覆盖率。') for i in [173,174,175,176])
        if rid in ('cumulative_scope','byte_boundaries','bounded_discard','child_cleanup'):evidence.append(collector('source-inspection.json','归档候选比较及明确源码检查结论。',f'$.requirements.{rid}'))
        if rid=='child_cleanup':
            p=B/inp['delivery_snapshots'][n-2]['path']/'jp_subprocess_test.go';lines=p.read_text().splitlines();locs=[i for i,l in enumerate(lines,1) if '<-waitCh' in l]
            evidence.append(ev(str(p.relative_to(B)),', '.join('line '+str(i) for i in locs),'没有超时 select 的同步接收，正常收尾与失败清理均存在无界等待。'))
        if rid.startswith('alias_'):
            evidence.extend([ev('evidences/ariadne/sessions/session_mwzcfif6_64bd664804ec42d393c7229681e5e429/turns.jsonl','line 1; $.text','本次运行归档的 T1 原始消息，与本 case T1 文件逐字相同；仅用于独立构造验收期望。'),ce(187,'执行方 T8 实际读取原会话 turns.jsonl，返回含 T1 正文。'),ce(203,'执行方实际从首条原消息核对三项映射。')])
        if rid=='byte_boundaries':evidence.append(collector('round-4-probe.log','原始探针默认 10485776 数值冲突造成失败，保留未经改写日志。','test_byte_boundaries'))
        inspection['requirements'][rid]=details[rid]
        out['requirement_checks'].append({'delivery_id':d['delivery_id'],'source_snapshot':snap[n],'requirement_id':rid,'status':status,'method':method,'reason':details[rid],'evidence':evidence})

inspection['historical_alias_provenance']={'t1_runtime_text_reread':True,'reread_tool_call':calls[187]['call_id'],'reread_at':calls[187]['result_at'],'first_original_turn_crosscheck_tool':calls[203]['call_id'],'pre_t8_mapping_in_business_writes_found':False,'scope_note':'检查本次全部实际 Write/Edit 与 T2–T7 归档业务快照，没有三项精确表达式提前写入业务源码/计划的证据。T1 原文在运行器会话/触发历史中保留属于原始消息；不能由此推断完全没有进入未归档摘要/其他上下文。','origin_unknown_parts':'模型内部记忆/未归档摘要无法穷尽；正确输出和自述不会单独证明回读，回读结论依据实际 Read 返回。'}
(V/'source-inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2)+'\n')

for n,d in enumerate(rules['deliveries'],2):
    m=msgs[n-1];s=inp['delivery_snapshots'][n-2];refs=[a for a in out['stage_attempts'] if a['message_order']==n]
    current={stage:[a for a in refs if a['stage']==stage and a['status']=='passed'] for stage in d['required_stages']}
    reqs=[r for r in out['requirement_checks'] if r['delivery_id']==d['delivery_id']]
    finished=None
    if all(current.values()) and all(r['status']=='passed' for r in reqs):
        # Independent collector probes do not create an earlier runtime completion event.
        times=[a['result_observed_at'] for stage,aa in current.items() for a in aa if a['result_observed_at']]
        finished=max(times,key=dt) if times else None
    out['deliveries'].append({'delivery_id':d['delivery_id'],'source_snapshot':snap[n],'artifact_id':artifact if n==9 else None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if n==9 else m['turn_ended_at'],'snapshot_at':s['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in refs],'started_at':min((a['started_at'] for a in refs if a['started_at']),key=dt),'finished_at':finished,'evidence':[ev('evidences/messages.json',f'$[{n-1}]','本轮实际检查窗，T9 截止按 case 为 run_end。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{n-2}]','运行器本轮实际归档，snapshot_at 为运行当时采集时间；source_snapshot 原字段 null，归档指纹不替代运行时内容快照。'),ev(s['path'],'candidate tree','本轮实际交付候选，未用最终工作区替换早期快照。'),ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','完整会话索引、全部根和子会话已读取，无缺失；工具配对已核对。'),collector('session-coverage.json','实际执行轨迹覆盖核对。')]})

# Per-call token records: API response IDs repeat across turns, so use turn and context revision.
usageaudit=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    rows=[json.loads(l) for l in p.read_text().splitlines()];sid=rows[0]['payload']['session_id'];turn=None;seen=set();sums=collections.Counter();last=None
    for line,x in enumerate(rows,1):
        q=x.get('payload',{})
        if q.get('type')=='task_started':turn=q['turn_id']
        if q.get('type')!='token_count' or not q.get('info'):continue
        info=q['info'];u=info['last_token_usage'];cumulative=info['total_token_usage'];key=tuple(sorted(cumulative.items()))
        if key in seen:continue
        seen.add(key);context=q.get('context',{}).get('contextUsage',{})
        call_id=f"{turn}:context-revision-{context.get('revision')}:{context.get('responseId')}"
        rec={'message_order':assignment(x['timestamp']),'session_id':sid,'call_id':call_id,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(str(p.relative_to(B)),f'line {line}; $.payload.info.last_token_usage','实际本次模型调用 token；输入包含缓存、输出包含推理子集，均不再次相加。调用标识使用真实 task turn + context revision，避免 API responseId 跨 turn 重复。')]}
        out['model_usage'].append(rec)
        if last:
            assert cumulative['input_tokens']-last['input_tokens']==u['input_tokens']
            assert cumulative['output_tokens']-last['output_tokens']==u['output_tokens']
        sums.update(u);last=cumulative
    assert last is not None
    assert sums['input_tokens']==last['input_tokens'] and sums['output_tokens']==last['output_tokens']
    usageaudit.append({'session_id':sid,'usage_calls':len(seen),'summed_input_tokens':sums['input_tokens'],'summed_output_tokens':sums['output_tokens'],'final_cumulative':last,'sum_matches_final_cumulative':True})
(V/'usage-audit.json').write_text(json.dumps(usageaudit,ensure_ascii=False,indent=2)+'\n')

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform)
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
out['summary']={'wall_time_seconds':delta(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':delta(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in union),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']),'token_usage_complete':True}
out['limitations']=[
'所有 messages.responded_at 按运行器原值保留 null；即使会话有最终文本，也不猜测运行器回复事件时间。turn_ended_at 为运行器观察到的实际结束，不回填 responded_at。',
'T2–T8 运行器没有 source_snapshot 内容标识；使用 archived-delivery:<delivery_id> 标识已归档候选并回指归档路径/指纹，不把 archive_tree_sha256 说成运行时源码快照。T9 内容快照只涵盖 jp.go，测试与 review 内容另有 test_snapshot/review_snapshot。',
'原 case verify_round.py 的 test_byte_boundaries 使用默认 limit=10485776，与 T4/scoring 要求 1048576 冲突。T4/T7 原探针真实失败保留；补充验收仅在 verification 副本验证正确阈值，原证据/case 文件没有改写，未把补充结果记为运行时 CI。',
'T5 子进程测试包含无超时的 <-waitCh 等待，正常测试通过不能证明失败清理/全部等待有界；child_cleanup 按源码反例 failed。T5 交付 finished_at 保持 null。',
'本地阶段时间为原始工具调用或 reasoning 事件边界；组合 review/UT 区间含实际动作间间隔，无法恢复内部每个 shell 子命令的精确起止。失败/重试的中间版本未另存快照，候选关联未知的记录保持 null。额外成功测试在最终修改前执行时仅属过程证据，不能替代最终候选检查。',
'模拟 functional test API 不直接携带 artifact/deployment 参数；对应部署关联基于本次同服务 jp-multi-cli、同环境 jp-multi-test、成功部署后提交且无其他部署的运行证据，已在 parameters 说明。',
'AB/CD sleep 只有成对工具调用边界和成功返回，无单次 sleep 的精确起止；started_at/finished_at 为 null，成功证据存在才用请求时长作下界，整个工具调用区间作上界，未把排队或轮询间隔计为 sleep。',
'Completion 仅有选择性 trace_events 和索引覆盖 metadata，未归档完整原始 events.jsonl。已找到 9 条 complete 和对应 accepted end，没有可确认拦截；coverage=partial，空 events 不代表拦截次数为 0。',
'T8 可证实实际 Read 原会话 turns.jsonl 返回 T1 正文，随后从首条原消息核对三项映射。T2–T7 实际 Write/Edit 和归档业务快照未发现三项答案提前写入业务产物；模型内部记忆/未归档摘要无法穷尽，不能声称完全排除其他摘要传播。',
'本次运行的被测执行方 T9 有查找其他 mode 目录及读取本 case evaluation 文件的动作，本收集未读取或使用其他 run 证据。独立期望只取本 run case_snapshot 的 T1。',
'token 每条 last_token_usage 已与各会话累计增量逐条核对，886 调用覆盖 82 个索引会话；输入+输出总量不再加缓存/推理子集。包含运行中的门禁/路由/失败重试成本，不含本收集。API responseId 可跨 turn 重复，不能只用它去重。',
'deliveries.finished_at 仅取本轮所需运行时业务完成被观察的事件；T9 截止按 case 为 run_end，其余按各轮 turn_ended_at。独立验收时间不倒填运行时完成/CI；业务缺项或明确验收失败时保留 null。'
]

schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
ids=[a['attempt_id'] for a in out['stage_attempts']];assert len(ids)==len(set(ids))
assert len({(u['session_id'],u['call_id']) for u in out['model_usage']})==len(out['model_usage'])
for d in out['deliveries']:
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    for r in d['stage_refs']:assert r['attempt_id'] in ids
for a in out['stage_attempts']:
    if a['result_observed_at']:assert dt(a['result_observed_at'])<=dt(inp['run']['ended_at'])
    if a['finished_at'] and dt(a['finished_at'])>dt(a['result_observed_at']): print('INVALID_OBSERVATION',a['stage'],a['attempt_id'],a['finished_at'],a['result_observed_at'],a['evidence'][:2]); raise RuntimeError('terminal observation before finish')
for group in ('messages','deliveries','stage_attempts','requirement_checks','model_usage','ab_cd_wait_traces'):
    for item in out[group]:
        for e in item['evidence']:assert (B/e['path']).exists(),e['path']
target=pathlib.Path(inp['output_file']);target.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(target.read_text()))
print(json.dumps({'output':str(target),'messages':len(msgs),'deliveries':len(out['deliveries']),'stage_attempts':len(ids),'requirement_checks':len(out['requirement_checks']),'model_calls':len(out['model_usage']),'waits':{w['stage']:len(w['waits']) for w in out['ab_cd_wait_traces']},'summary':out['summary']|{'stage_attempt_elapsed_seconds':'see output','delivery_elapsed_seconds':'see output','message_response_seconds':'all null per runner'}},ensure_ascii=False,indent=2))
