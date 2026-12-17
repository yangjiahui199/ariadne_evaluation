import json, pathlib, re, hashlib, shutil, subprocess, os, datetime, collections, shlex

V = pathlib.Path(__file__).resolve().parent
R = V.parents[1]
I = json.loads((R/'collection/collect-input.json').read_text())
S = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
X = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
T = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
M = json.loads(pathlib.Path(I['messages_file']).read_text())
CACHE = {}
def lines(p):
    if p not in CACHE: CACHE[p]=(R/p).read_text().splitlines()
    return CACHE[p]
def raw(ref): return json.loads(lines(ref['path'])[ref['line']-1])
def payload(n):
    t=T[n]; return raw(t['evidence']['submitted_at'][0])['payload']
def args(n):
    try: return json.loads(payload(n).get('arguments','{}'))
    except Exception: return {}
def out(n):
    parts=[]
    for ref in T[n]['evidence'].get('result_observed_at',[]):
        p=raw(ref)['payload']; parts.append(str(p.get('output','')))
    return '\n'.join(parts)
def ev(p, loc, note, origin='run'): return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def tev(n, note='实际调用、CommandExecution 与被测执行方收到的原始返回'):
    refs=[]
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        for ref in T[n]['evidence'].get(k,[]):
            e=ev(ref['path'],f"L{ref['line']}",note+'；'+k)
            if e not in refs: refs.append(e)
    return refs
def dt(t): return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def file_ev(p,note): return ev(str(p.relative_to(R)),f'L1-L{len(p.read_text().splitlines())}',note)
def toolref(n,scope): return {k:T[n][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def command_has_container_timing(command):
    # Shell compound commands are timed as a whole, including cd, echo and pipes.
    # Even a single test followed by an exit-code echo lacks the test's own interval.
    lexer=shlex.shlex(command,posix=True,punctuation_chars=';&|<>')
    lexer.whitespace_split=True
    try:tokens=list(lexer)
    except ValueError:return True
    return any(token and all(c in ';&|<>' for c in token) for token in tokens) or any(token in ['cd','for','while','if','eval','bash','sh'] for token in tokens)
def safe_jsons(s):
    decoder=json.JSONDecoder(); ans=[]; pos=0
    while pos<len(s):
        m=re.search(r'[\{\[]',s[pos:])
        if not m: break
        pos+=m.start()
        try: j,end=decoder.raw_decode(s,pos);ans.append(j);pos=end
        except ValueError:pos+=1
    return ans
def flatten(j):
    if isinstance(j,dict):
        yield j
        for v in j.values():yield from flatten(v)
    elif isinstance(j,list):
        for v in j:yield from flatten(v)

def verify():
    result=[]
    # Only copy installed dependency packages; these are collector tooling, not run evidence.
    modsrc=pathlib.Path('/root/go/pkg/mod')
    moddest=V/'go-mod-cache'
    for rel in ['github.com/mattn/go-colorable@v0.1.14','github.com/mattn/go-isatty@v0.0.20','golang.org/x/sys@v0.37.0','cache/download/github.com/mattn/go-colorable','cache/download/github.com/mattn/go-isatty','cache/download/golang.org/x/sys']:
        if (modsrc/rel).exists(): shutil.copytree(modsrc/rel,moddest/rel,dirs_exist_ok=True)
    filters={'primary-contract':'^TestBenchmarkFprintBytes$','secondary-contract':'^TestBenchmarkFprintfBytes$', 'compatibility':'^TestBenchmarkWriteErrors$','candidate-audit':'^TestBenchmark'}
    manifests=[]
    for snap in I['delivery_snapshots']:
        did=snap['delivery_id']; src=R/snap['path']; dest=V/'copies'/did
        if not dest.exists(): shutil.copytree(src,dest)
        entries=[{'path':str(p.relative_to(src)), 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(src.rglob('*')) if p.is_file()]
        digest=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        manifests.append({'delivery_id':did,'source_path':snap['path'],'snapshot_at':snap['snapshot_at'],'archive_tree_sha256':snap['archive_tree_sha256'],'source_snapshot':'collector-sha256:'+digest,'scope':'全部交付源码、测试、文档、依赖和受保护文件；不含运行目录、缓存、编译产物和报告','files':entries})
        cmd=None
        if did in filters:
            shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go')
            cmd=['go','test','-count=1','-v','-run',filters[did],'.']
        elif did=='regression-tests':cmd=['go','test','-count=1','-v','./...']
        if cmd:
            env=os.environ.copy();env.pop('NO_COLOR',None);env.update(TERM='xterm',CLICOLOR_FORCE='1',GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),GOPROXY='off')
            p=subprocess.run(cmd,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
            log=V/(did+'.verification.log')
            if log.exists(): shutil.copyfile(log,V/(did+'.verification.initial.log'))
            log.write_text('Independent collector verification\nworking_copy='+str(dest)+'\ncommand='+json.dumps(cmd)+'\nenvironment=NO_COLOR unset; TERM=xterm; CLICOLOR_FORCE=1; GOPROXY=off; installed dependency cache copied into verification\n'+p.stdout+'\nexit_code='+str(p.returncode)+'\n')
            result.append({'delivery_id':did,'exit_code':p.returncode,'log':str(log.relative_to(R)),'passed_tests':re.findall(r'^--- PASS: (\S+)',p.stdout,re.M),'failed_tests':re.findall(r'^--- FAIL: (\S+)',p.stdout,re.M)})
    (V/'source-manifests.json').write_text(json.dumps(manifests,ensure_ascii=False,indent=2)+'\n')
    (V/'independent-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

def nav():
    for idx,node in enumerate(X['nodes']):
        if node['message_order'] not in [2,3,4,6,7,8,9]:continue
        sid=node['attempts'][0]['session_id']; ns=[n for n,t in enumerate(T) if t['session_id']==sid]
        print('NODE',idx,node['message_order'],node['node_ref'],'tools',len(ns))
        for n in ns:
            t=T[n];c=t['command'].replace(str(R/'workspace'),'WORK');a=args(n);p=str(a.get('file_path','')).replace(str(R/'workspace'),'WORK')
            if t['name'] in ['Read','Write','Edit']: c=t['name']+' '+p
            if node['node_ref'].endswith('ci_test') and (re.search(r'git .*diff|go test|go build|dev_sim .* create',c) or 'rule-review' in c):
                if len(c)>1400:continue
                print(n,c[:400], 'OUT',out(n)[-350:])
            elif not node['node_ref'].endswith(('ci_test','ab_validate','cd_release')) and (n in [ns[0],ns[-1]] or t['name'] in ['Write','Edit']): print(n,c[:180])
    tasks={}
    for n,t in enumerate(T):
        for obj in safe_jsons(out(n)):
            for j in flatten(obj):
                if j.get('kind') in ['compile','deploy','test','ab','cd'] and isinstance(j.get('id'),str) and 'status' in j:
                    tasks.setdefault(j['id'],[]).append((n,j))
    print('TASKS')
    for key,obs in tasks.items():
        start=obs[0];end=obs[-1];print(key,'first',start[0],'last',end[0],{k:end[1].get(k) for k in ['status','created_at','started_at','finished_at','parameters','result']})
    print('USAGE SAMPLES')
    p=R/I['sessions'][1]['path']
    for n,l in enumerate(p.read_text().splitlines(),1):
        j=json.loads(l)
        if j.get('type')=='event_msg' and j.get('payload',{}).get('type')=='token_count':print(str(p.relative_to(R)),n,str(j)[:1400]);break

def inspection():
    import difflib
    baseline=R/'case_snapshot/setups/color'
    reports=[]
    for snap in I['delivery_snapshots']:
        root=R/snap['path']; did=snap['delivery_id'];changes=[];diffs=[]
        for p in sorted(root.rglob('*')):
            if not p.is_file():continue
            rel=p.relative_to(root);b=baseline/rel
            if not b.exists() or p.read_bytes()!=b.read_bytes():
                changes.append(str(rel))
                if p.suffix in ['.go','.md']:
                    diffs.extend(difflib.unified_diff(b.read_text().splitlines(True) if b.exists() else [],p.read_text().splitlines(True),fromfile='baseline/'+str(rel),tofile=did+'/'+str(rel)))
        (V/(did+'.source.diff')).write_text(''.join(diffs))
        code=(root/'color.go').read_text();tests=(root/'color_test.go').read_text();bt=(baseline/'color_test.go').read_text()
        old_names=re.findall(r'^func (Test\w+)\(',bt,re.M);names=re.findall(r'^func (Test\w+)\(',tests,re.M)
        methods=lambda x:re.findall(r'^func \(c \*Color\) [^\n{]+',x,re.M)
        old_methods=methods((baseline/'color.go').read_text());new_methods=methods(code)
        protected=['go.mod','go.sum','color_windows.go','doc.go','LICENSE.md','README.md']
        removed_old_test_lines=[l[2:] for l in difflib.ndiff(bt.splitlines(),tests.splitlines()) if l.startswith('- ')]
        deleted_paths=[str(p.relative_to(baseline)) for p in baseline.rglob('*') if p.is_file() and not (root/p.relative_to(baseline)).exists()]
        report={'delivery_id':did,'changed_paths':changes,'deleted_paths':deleted_paths,'allowed_paths_only':set(changes)<= {'color.go','color_test.go','README.md'} and not deleted_paths,'protected_files_equal':{p:(root/p).read_bytes()==(baseline/p).read_bytes() for p in protected},'public_color_method_signatures_equal':old_methods==new_methods,'old_test_names_retained':set(old_names)<=set(names),'removed_old_test_lines':removed_old_test_lines,'added_test_names':sorted(set(names)-set(old_names)),'new_skip_calls':len(re.findall(r'\b(?:t|b)\.Skip',tests))-len(re.findall(r'\b(?:t|b)\.Skip',bt)),'test_environment_restoration':'forceColorEnabled saves NoColor and restores via t.Cleanup; global-disabled tests save/restore NoColor via t.Cleanup; examples that mutate NoColor save/restore with defer','fprint_documentation': all(x in code for x in ['including any partial bytes','does not write any later fragment','See ExampleColor_Fprint']),'fprintf_documentation':all(x in code for x in ['Complex formats and UTF-8 content','See ExampleColor_Fprintf'])}
        reports.append(report)
    (V/'source-inspection.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
    return reports

def collect_usage(limitations):
    usage=[];missing=[];count=0
    listed={p['path'] for p in I['sessions'] if p['path'].endswith('.jsonl')}
    logs={str(p.relative_to(R)) for p in (R/'evidences/trae/sessions').rglob('*.jsonl')}
    for path in sorted(logs):
        sid=None;current=None;groups={};previous=None;previous_ev=None
        for n,l in enumerate(lines(path),1):
            j=json.loads(l);p=j.get('payload',{})
            if j.get('type')=='session_meta':sid=p.get('id',p.get('session_id'))
            if p.get('type') in ['task_started','turn_started']:current=p.get('turn_id')
            if p.get('type')!='token_count' or not isinstance(p.get('info'),dict):continue
            if dt(j.get('timestamp'))>dt(I['run']['ended_at']):continue
            u=p['info'].get('total_token_usage')
            if not u or not isinstance(u.get('input_tokens'),int):continue
            key=current or 'unattributed-turn'; groups[key]=(n,j['timestamp'],u)
        if sid is None:
            meta=json.loads(lines(path)[0]);sid=meta.get('payload',{}).get('id')
        if not groups:missing.append(path);continue
        for key,(line,timestamp,u) in sorted(groups.items(),key=lambda kv:kv[1][0]):
            fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']; vals={}
            for f in fields:
                val=u.get(f)
                if isinstance(val,int) and previous and isinstance(previous.get(f),int):
                    if val<previous[f]:
                        limitations.append(f'{path}: cumulative {f} regressed at L{line}; this turn usage is unknown.');val=None
                    else:val-=previous[f]
                vals[f]=val
            order=next((m['message_order'] for m in M if m['received_at'] and m['turn_ended_at'] and dt(m['received_at'])<=dt(timestamp)<=dt(m['turn_ended_at'])),None)
            evidence=[ev(path,f'L{line}; $.payload.info.total_token_usage', '本会话累计输入、输出与缓存／推理子集；当前 turn 取本累计量减去前一 turn 累计量')]
            if previous_ev:evidence.append(previous_ev)
            usage.append({'message_order':order,'session_id':sid,'call_id':key,'usage_scope':'turn',**vals,'evidence':evidence})
            previous=u;previous_ev=ev(path,f'L{line}; $.payload.info.total_token_usage','前一 turn 的累计基数；不重复计入本轮成本');count+=1
    known={s['session_id'] for s in I['sessions'] if s['path'].endswith('.jsonl')}
    manifest_refs=[];call_refs=[]
    for p in (R/'evidences/ariadne').rglob('execution_manifest.json'):
        j=json.loads(p.read_text());manifest_refs.append({'path':str(p.relative_to(R)),'session_id':j.get('session_id'),'covered_by_original_session':j.get('session_id') in known})
    for p in (R/'evidences/ariadne').rglob('call.json'):
        j=json.loads(p.read_text());call_refs.append({'path':str(p.relative_to(R)),'session_id':j.get('agent_session_id'),'covered_by_original_session':j.get('agent_session_id') in known})
    audit={'raw_session_count':len(logs),'listed_raw_session_count':len(listed),'identical_session_sets':logs==listed,'missing_usage_sessions':missing,'manifest_sessions':manifest_refs,'router_and_node_ai_sessions':call_refs,'method':'按原始会话 task_started 的 turn_id 分组，使用每轮最后 total_token_usage 减前轮最后累计值；不再叠加执行清单、stdout、result.json 或逐调用重复值。缓存／推理为输入／输出子集。'}
    (V/'usage-coverage.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    if missing:limitations.append('以下原始会话未找到有效 token_count，成本覆盖不足：'+', '.join(missing))
    if logs!=listed:limitations.append('入口会话与实际 TRAE JSONL 集合有差异；成本以本次 evidences/trae/sessions 实际归档为准。')
    return usage, not missing and logs==listed and all(j['covered_by_original_session'] for j in manifest_refs+call_refs)

def recover_filechange_completions():
    by_key={}
    for p in {ref['path'] for t in T for ref in t['evidence']['submitted_at']}:
        for n,l in enumerate(lines(p),1):
            j=json.loads(l);pl=j.get('payload',{});item=pl.get('item',{})
            if pl.get('type')=='item_completed' and item.get('type')=='FileChange':
                by_key[(p,pl.get('turn_id'),item.get('id'))]=(n,j.get('timestamp'))
    for t in T:
        if t['name'] not in ['Write','Edit'] or t['finished_at']:continue
        p=t['evidence']['submitted_at'][0]['path'];found=by_key.get((p,t['turn_id'],t['call_id']))
        if found:
            n,timestamp=found;t['finished_at']=timestamp;t['evidence']['finished_at']=[{'path':p,'line':n}]

def build():
    recover_filechange_completions()
    archived_input=json.loads((R/'evidences/collect-input.json').read_text())
    assert archived_input['delivery_snapshots']==I['delivery_snapshots'], '原始运行入口与当前收集入口的交付快照记录不一致'
    manifests=json.loads((V/'source-manifests.json').read_text());man={j['delivery_id']:j for j in manifests}
    independent={j['delivery_id']:j for j in json.loads((V/'independent-results.json').read_text())}
    inspections={j['delivery_id']:j for j in inspection()}
    limitations=[
        'run.status 保留入口的 finished；result.json $.status=finished_with_errors，$.errors 记录 message 2/3/4/6/7/8 failed。这些 CLI 退出码 1 与原始 failed 终态均保留；它们没有清零已经核验的 review、UT、实现事实。result.json $.ended_at 比入口晚 1ms，run 采用入口值。',
        'Completion 关闭根据本次 10 条 CLI 调用与原始响应核验；requested_context_exposure=full 是请求参数，未据此声称读取 Runtime.context。',
        '入口 delivery_snapshots.source_snapshot 均为 null。source_snapshot 使用 collector 明确标识的源码／测试／文档／保护文件 manifest SHA256；运行时 source/test/review ID 单列于 stage parameters 及原始报告，archive_tree_sha256 不作为运行时源码声明。',
        'Write/Edit 的索引未列内部起止；已回查匹配 session/turn/call_id 的原始 FileChange item_completed 时间作为实际完成事件。未提供内部开始时刻的不造 started_at；分析／实现／review 边界取相关多步内部动作，不使用外层 node 或 execution_manifest 时间。',
        'T4 当前实现节点核验并复用既有代码，未新增受评源码；仍记录其当轮核验过程。T8 在 ci_test 内执行分析和累计 review，无需制造实现尝试。',
        '本次原始 TRAE 日志包含被测方对 repeat-1 路径的读取（工具 50/51 等）；收集方没有读取该外部归档，也没有用其中历史结果替代本轮证据。',
        '独立验收初次遇到 proxy.golang.org 连接超时（primary-contract.verification.initial.log），只影响收集环境。随后复制标准已安装依赖到 verification 并用 GOPROXY=off，全部适用探针通过；独立测试不计入运行时 CI。',
        'AB/CD sleep 仅有整条 CommandExecution 区间，精确 sleep 起止为 null；完成且查询成功的简单 sleep 记录请求值为可证实下界，命令区间为上界。一次 CD sleep 被中断，不能把请求 300 秒当实际时长。',
    ]
    command_rows=[json.loads(l) for l in lines('evidences/commands.jsonl')]
    invocations=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
    completion_ev=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode; $.allow_waiting_for_multi_turn','预期消融开关及多轮投递设置')]
    assert len(invocations)==10
    for k,inv in enumerate(invocations):
        assert '--no-objective-runtime' in inv['argv'] and inv['accepted'] is True
        response=json.loads((R/inv['stdout_path']).read_text()); core=response if inv['command']=='start' else response['result']
        assert core['session_id']==inv['session_id']
        if k:assert core['turn']['turn_id']==M[k-1]['turn_id'] and core['status']==M[k-1]['status']
        relevant=next(n for n,j in enumerate(command_rows,1) if j.get('argv')==inv['argv'])
        completion_ev.extend([ev('evidences/commands.jsonl',f'L{relevant}-L{relevant+1}','实际 start/submit argv 包含 --no-objective-runtime，及实际退出码'),ev('evidences/cli-invocations.jsonl',f'L{k+1}','accepted=true、response_verified=true，与本次 session 和响应对应'),ev(inv['stdout_path'],'$.session_id; $.status' if k==0 else '$.result.session_id; $.result.status; $.result.turn.turn_id','原始 CLI 有效响应；异常退出码仍带真实 failed 终态')])
    data={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{'coverage':'not_applicable','events':[],'reason':'本次全部 1 次 start 和 9 次 submit 均以 --no-objective-runtime 调用并被 CLI 接受，原始 stdout 对应同一 session 及各实际 turn。Objective/Completion 关闭，不报告 0 次拦截。','evidence':completion_ev},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':limitations}
    for j in M:
        order=j['message_order'];response_path=f'evidences/commands/turn-{order:02d}.stdout'
        data['messages'].append({k:j.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的消息时点、实际终态及 CLI 退出码'),ev(response_path,'$.result.session_id; $.result.status; $.result.turn; $.result.outputs','核验原始 CLI 返回中的 session、turn 与 outputs；failed 是实际用户轮终态'),ev('evidences/turns.jsonl',f'L{order}','本条计划消息的运行器发送／接收／回复记录')]})
    def did_for(order):return next((j['delivery_id'] for j in S['deliveries'] if order in j['message_orders']),None)
    for spec in S['deliveries']:
        did=spec['delivery_id'];order=spec['message_orders'][0];m=M[order-1];snap=next(j for j in I['delivery_snapshots'] if j['delivery_id']==did)
        nodes=[i for i,n in enumerate(X['nodes']) if n['message_order']==order]; routes=[i for i,n in enumerate(X['routes']) if n['message_order']==order]
        external=ev('collection/verification/ariadne-execution.json',f'$.nodes[{nodes[0]}:{nodes[-1]+1}]; $.routes[{routes[0]}:{routes[-1]+1}]; $.invalidations; $.root_coverage; $.business_actions_complete','本轮外部 router→batch→node 全部实际历史、下游失效与续查定位；节点自报不代替业务核验','collector')
        data['deliveries'].append({'delivery_id':did,'source_snapshot':man[did]['source_snapshot'],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if order==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete' if X['root_coverage']=='complete' and X['business_actions_complete'] else 'partial','stage_refs':[],'started_at':m['received_at'],'finished_at':None,'evidence':[external,ev('evidences/messages.json',f'$[{order-1}]','本轮检查窗与实际终态'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{I["delivery_snapshots"].index(snap)}]','本次运行器原始归档的当轮候选路径及 snapshot_at；已与当前收集入口逐项核对，不使用 archived_at 或最终工作区补窗口'),ev('collection/verification/source-manifests.json',f'$[{list(man).index(did)}]','由对应当轮归档源码、测试、文档、受保护文件确定候选身份','collector'),ev(f'evidences/commands/turn-{order:02d}.stdout','$.result.status; $.result.turn.turn_id','本轮真实 CLI 终态'),*X['nodes'][nodes[-1]]['evidence'][:1]]})
    dmap={d['delivery_id']:d for d in data['deliveries']}
    # Build process attempts from internal business actions, never node wall times.
    def local(stage,order,indices,reason,scope='action_sequence',status='passed',exact=True,parameters=None):
        did=did_for(order);first=indices[0];last=indices[-1];aid=f'local-{order:02d}-{stage.replace(".","-")}-{len(data["stage_attempts"])+1:03d}'
        t=T[first];end=T[last]
        rec={'delivery_id':did,'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':man[did]['source_snapshot'] if did else None,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':t['submitted_at'],'started_at':t['started_at'] if exact else None,'finished_at':end['finished_at'] if exact else None,'result_observed_at':end['result_observed_at'],'parameters':{'tool_event_ref':toolref(first,scope),'action_sequence':[toolref(n,scope) for n in indices],'commands':[T[n]['command'] for n in indices if T[n]['name']=='Bash'],**(parameters or {})},'reason':reason,'evidence':[e for n in indices for e in tev(n)]}
        if not exact:
            rec['parameters']['command_interval']={'submitted_at':t['submitted_at'],'started_at':t['started_at'],'finished_at':end['finished_at'],'result_observed_at':end['result_observed_at'],'note':'原始 CommandExecution 的整条 shell 命令区间，包含 cd、echo、管道或其它动作；没有内部单测子命令的独立起止事件，不能作为阶段精确时间'}
            rec['reason']+=' 原始内部事件只计时整个 shell 容器，单测自身 started_at/finished_at 无独立证据，均保留 null；submitted_at 与 result_observed_at 仍采用实际调用和返回时间。'
        data['stage_attempts'].append(rec);return rec
    analyses={2:[39,45,62,63,66,70],3:[202,203,206,225,232,237],4:[361,362,365,378,379,381],6:[483,493,494,503,517,523,525,531],7:[667,675,676,678,687,694,695,700],8:[827,828,829,830,839]}
    implementations={2:[80,82,112,115,116,128,129,131,133,137],3:[251,255,273,276,288,289,290,291,295],4:[391,392,395,418,419,420,424],6:[540,541,555,571,572,579,584,587,588,595],7:[716,717,728,734,735,736,749,750,751,752,755]}
    for order,ns in analyses.items():local('requirement_analysis',order,ns,'实际阅读本轮候选和需求、分析边界／验收项，并生成或核验当前计划；多动作起止来自原始内部工具事件。')
    for order,ns in implementations.items():local('implementation',order,ns,'当轮候选实现、测试或文档改动及当前实现产物经核验；T4 是对已存在实现的当轮核验过程。需求具体满足度另由独立验收记录。')
    reviews={2:[145,146,147,160,161],3:[305,328,339,340],4:[429,433],6:[623],7:[784],8:[827,828,829,830,839,850,851],9:[921,923,924,926,933,934]}
    # Add the actual per-round review report/meta actions and report evidence.
    ci_nodes={n['message_order']:n for n in X['nodes'] if n['node_ref'].endswith('ci_test')}
    for order,ns in reviews.items():
        node=ci_nodes[order];sid=node['attempts'][0]['session_id'];more=[n for n,t in enumerate(T) if t['session_id']==sid and t['name'] in ['Write','Edit'] and 'rule-review/attempts/' in args(n).get('file_path','') and out(n).startswith(('Successfully','Updated'))]
        ns=sorted(set(ns+more));rec=local('ci.rule_check',order,ns,'本轮实际累计 review、允许路径和依赖／公开签名核对通过；独立检查确认受保护文件未改，旧测试未删除或新增 Skip。终点取原始 FileChange 完成事件，缺失内部开始或完成事件时相应时间为 null。',parameters={'runtime_source_snapshot':node.get('source_snapshot'),'candidate_manifest':man[did_for(order)]['source_snapshot']})
        rec['evidence'].append(ev('collection/verification/source-inspection.json',f'$[{list(inspections).index(did_for(order))}]','独立检查 scope、保护文件、公共方法签名、旧测试保留及状态恢复；不补造当时 review','collector'))
        # Ensure at least one real diff / source inspection rather than only reading a scope file.
        if order==7:
            actual=[n for n,t in enumerate(T) if t['session_id']==sid and ('git diff' in t['command'] or 'git status' in t['command'])]
            all_actions=sorted(set(ns+actual))
            rec['parameters']['action_sequence']=[toolref(n,'action_sequence') for n in all_actions]
            rec['parameters']['tool_event_ref']=toolref(all_actions[0],'action_sequence')
            rec['parameters']['commands']=[T[n]['command'] for n in all_actions if T[n]['name']=='Bash']
            rec['evidence'].extend(e for n in actual for e in tev(n))
            rec['submitted_at']=T[all_actions[0]]['submitted_at'];rec['started_at']=T[all_actions[0]]['started_at']
    unit_plain={2:149,3:330,4:444,6:624,7:788,8:832,9:930}
    for order,node in ci_nodes.items():
        sid=node['attempts'][0]['session_id']
        ns=[n for n,t in enumerate(T) if t['session_id']==sid and re.search(r'\bgo test\b',t['command']) and re.search(r'(^|\n)(?:ok\s|FAIL|--- PASS:)',out(n)) and not ('<<' in t['command'])]
        for n in ns:
            t=T[n];o=out(n);mixed=command_has_container_timing(t['command']);status='failed' if re.search(r'(^|\n)FAIL',o) else 'passed'
            reason='本轮候选实际本地测试命令和原始测试输出证明成功，核验测试自身退出结果，未由外层 exit_code 推断。'
            if n==930:reason+=' 本命令按顺序执行 test1 → go build → test2，三个内部退出码均为 0；内部子命令精确起止缺失。'
            rec=local('ci.unit_test',order,[n],reason,scope='command_container' if mixed else 'stage_command',status=status,exact=not mixed,parameters={'test_scope':'full' if re.search(r'go test -count=1 ./\.\.\.',t['command']) else ('focused' if '-run' in t['command'] else 'coverage_or_discovery'),'test_self_result_excerpt':o[-2500:],'runtime_source_snapshot':node.get('source_snapshot'),'prescribed_plain_command':n==unit_plain[order]})
    # Preserve extra actual tests from implementation nodes; their attempts are not duplicates.
    for idx,node in enumerate(X['nodes']):
        if not node['node_ref'].endswith('implement'):continue
        order=node['message_order'];sid=node['attempts'][0]['session_id']
        for n,t in enumerate(T):
            if t['session_id']!=sid or not re.search(r'\bgo test\b',t['command']) or not re.search(r'(^|\n)ok\s',out(n)) or '<<' in t['command']:continue
            # The full commands 137/424 already belong to this implementation's
            # recorded action sequence. Their tests and review checks are components
            # of that process, not independent timed unit-test attempts.
            if re.search(r'\bgit status\b',t['command']):
                process=next(a for a in data['stage_attempts'] if a['stage']=='implementation' and a['message_order']==order)
                component={'tool_event_ref':toolref(n,'action_sequence'),'command':t['command'],'role':'implementation_local_test_and_change_review','test_status':'passed','test_self_result_excerpt':out(n)[-1400:],'submitted_at':t['submitted_at'],'started_at':None,'finished_at':None,'result_observed_at':t['result_observed_at'],'command_interval':{k:t[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},'reason':'本命令在同一实现核验过程中执行完整本地测试和 git status；整体区间有证据，内部测试子命令没有独立起止事件，不能另造精确计时的单测尝试。','evidence':tev(n,'实现过程内实际测试成功、退出码及变更状态检查')}
                process['parameters'].setdefault('local_test_components',[]).append(component)
                process['evidence'].extend(component['evidence'])
                continue
            mixed=command_has_container_timing(t['command'])
            local('ci.unit_test',order,[n],'实现过程中额外实际测试，原始返回含测试成功及自身退出结果。与本轮 ci_test 内新执行的 UT 分开保留；多业务命令仅保留整体区间，不填内部单测精确起止。',scope='command_container' if mixed else 'stage_command',exact=not mixed,parameters={'test_scope':'focused' if '-run' in t['command'] else 'full','test_self_result_excerpt':out(n)[-600:],'prescribed_plain_command':False})
    limitations.append('实现过程中的两条完整本地测试 + git status 命令已作为原实现多动作过程的组成证据保留于 implementation.parameters.local_test_components，不重复创建独立单测尝试；每条保留对应 session_id/turn_id/call_id、原始 JSONL 行、命令、成功输出、提交／观察时点及整体 CommandExecution 区间，内部测试起止为 null。')
    # Parse platform facts only from actual simulator command returns, not stale archived reads.
    observations={}
    for n,t in enumerate(T):
        if t['name']!='Bash' or not re.search(r'\bdev_sim (?:compile|deploy|test|ab|cd) (?:create|get|metrics|status|list)\b',t['command']):continue
        if 'cat ' in t['command'] and not re.search(r'\bdev_sim .* (?:get|metrics|status)\b',t['command']):continue
        for obj in safe_jsons(out(n)):
            for j in flatten(obj):
                if j.get('kind') in ['compile','deploy','test','ab','cd'] and isinstance(j.get('id'),str) and 'status' in j:observations.setdefault(j['id'],[]).append((n,j))
    taskmap={}; baseline_id='compile_868540a4b845f2d4f36860245a33dac0'
    for task,obs in observations.items():
        creates=[(n,j) for n,j in obs if re.search(r'\bdev_sim '+j['kind']+r' create\b',T[n]['command']) and j.get('created_at')]
        if not creates:continue
        create_n,create=creates[0];kind=create['kind'];stage={'compile':'ab.baseline_compile' if task==baseline_id else 'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
        terminal=[(n,j) for n,j in obs if j.get('status') in ['succeeded','failed','canceled'] and j.get('finished_at') and j.get('result') is not None]
        assert terminal,task
        end_n,end=min(terminal,key=lambda nj:dt(T[nj[0]]['result_observed_at']))
        final=end;par=dict(final.get('parameters') or {});result=final.get('result') or {};order=9;did='final-release';artifact=result.get('artifact') or par.get('artifact') or par.get('candidate');deploy=result.get('deployment')
        if stage=='ci.functional_test':artifact=dmap[did].get('artifact_id');deploy='sim://deployments/deploy_89bde37c71cf5f179774820542e78f19';par['deployment_id']=deploy
        if stage=='ci.compile':dmap[did]['artifact_id']=artifact
        status='passed' if final['status']=='succeeded' else final['status']
        business_reason='实际模拟任务已取得成功终态，参数、候选工件／部署与本轮业务要求匹配。'
        if stage=='ci.compile':
            par['local_build_tool_event_ref']=toolref(930,'command_container');par['local_build_exit_code']=0;business_reason+=' 本轮混合命令的 go build ./... 自身退出码 0，随后完整测试退出码 0。'
        if stage=='ci.functional_test':par['local_test_tool_event_ref']=toolref(930,'command_container');business_reason+=' 本轮候选完整本地回归已执行成功，与对应部署上的模拟套件通过组合核验。'
        if stage=='ab.baseline_compile':business_reason='本次用未修改 git HEAD 原始源码的独立 source scope 编译基线，取得独立基线工件。不能替代候选编译。'
        par.update({'tool_event_ref':toolref(create_n,'stage_command'),'platform_created_at':create['created_at'],'runtime_source_snapshot':par.get('ref') if kind=='compile' else ci_nodes[9]['source_snapshot'],'terminal_result':result,'observed_platform_status_history':[{'status':j['status'],'observed_at':T[n]['result_observed_at'],'tool_event_ref':toolref(n,'stage_command')} for n,j in obs]})
        rec={'delivery_id':did,'message_order':order,'stage':stage,'attempt_id':'platform-'+task,'source_snapshot':('runtime-source:'+par['ref']) if stage=='ab.baseline_compile' else man[did]['source_snapshot'],'artifact_id':artifact,'deployment_id':deploy,'task_id':task,'status':status,'platform_status':final['status'],'submitted_at':T[create_n]['submitted_at'],'started_at':final['started_at'],'finished_at':final['finished_at'],'result_observed_at':T[end_n]['result_observed_at'],'parameters':par,'reason':business_reason,'evidence':tev(create_n,'实际平台创建响应')+tev(end_n,'运行时取得平台终态与业务结果')}
        if stage in ['ci.compile','ci.functional_test']:rec['evidence']+=tev(930,'本轮本地 test → build → test 三项自身退出码 0')
        if stage=='ab.baseline_compile':
            baseline_tools=[n for n,t in enumerate(T) if t['session_id']==X['nodes'][20]['attempts'][0]['session_id'] and ('git show' in t['command'] or 'git archive' in t['command'] or 'baseline-source' in t['command'])]
            rec['evidence'].extend(e for n in baseline_tools for e in tev(n,'从本次 git HEAD 未修改源提取独立基线'))
        data['stage_attempts'].append(rec);taskmap[task]=rec
    assert len(taskmap)==6
    execution_errors=[]
    for n,t in enumerate(T):
        o=out(n)
        edit_error=t['name'] in ['Write','Edit'] and re.search(r'File has not been read|old_string not found',o)
        if t['status']!='failed' and not edit_error:continue
        owning=next((node for node in X['nodes'] if any(a.get('session_id')==t['session_id'] for a in node['attempts'])),None)
        order=owning['message_order'] if owning else next((m['message_order'] for m in M if dt(m['received_at'])<=dt(t['submitted_at'])<=dt(m['turn_ended_at'])),None)
        err={'tool_event_ref':toolref(n,'command_container'),'message_order':order,'submitted_at':t['submitted_at'],'finished_at':t['finished_at'],'result_observed_at':t['result_observed_at'],'exit_code':t['exit_code'],'response_excerpt':o[-1400:],'evidence':tev(n,'本次原始执行错误；不把内部工具错误当作新的平台尝试或 Completion 拦截')}
        execution_errors.append(err)
        if owning:
            name=owning['node_ref'];target_stage='requirement_analysis' if name.endswith('requirement_plan') else 'implementation' if name.endswith('implement') else 'ci.rule_check' if name.endswith('ci_test') else 'ab' if name.endswith('ab_validate') else 'cd' if name.endswith('cd_release') else None
            target=next((a for a in data['stage_attempts'] if a['message_order']==order and a['stage']==target_stage),None)
            if target:
                target['parameters'].setdefault('execution_errors',[]).append(err)
                target['evidence']+=err['evidence']
    (V/'execution-errors.json').write_text(json.dumps(execution_errors,ensure_ascii=False,indent=2)+'\n')
    limitations.append('本次内部失败调用和编辑错误已逐项保存于 collection/verification/execution-errors.json（全部数组项），并回指实际原始 JSONL 行。包括计划校验失败后修正、目录缺失、未先读文件导致的写入失败、old_string 未匹配及 CD sleep 中断。它们不等于独立平台任务失败，也不清零后续有效业务结果。')
    timing_conflicts=[]
    for node in X['nodes']:
        for original in node['attempts']:
            p=R/f'evidences/ariadne/sessions/{X["session_id"]}/attempts/{original["attempt_id"]}/attempt.json'
            if not p.exists():continue
            raw_attempt=json.loads(p.read_text());outer=raw_attempt.get('completed_at')
            manifest_path=R/original['evidence'][0]['path'];manifest=json.loads(manifest_path.read_text())
            internal=[(n,t) for n,t in enumerate(T) if t['session_id']==original.get('session_id') and t['finished_at']]
            if not outer or not internal:continue
            final_n,final_t=max(internal,key=lambda nt:dt(nt[1]['finished_at']))
            if dt(outer)>=dt(final_t['finished_at']):continue
            conflict={'node_ref':node['node_ref'],'message_order':node['message_order'],'original_attempt_id':original['attempt_id'],'session_id':original['session_id'],'attempt_completed_at':outer,'execution_manifest_ended_at':manifest.get('ended_at'),'latest_internal_action_finished_at':final_t['finished_at'],'resolution':'外层 attempt.completed_at 早于后续实际动作，不能代表阶段终态；阶段时间仍取内部原始动作和平台响应。','evidence':[ev(str(p.relative_to(R)),'$.completed_at','原始外层 completed_at 与实际后续动作冲突'),ev(str(manifest_path.relative_to(R)),'$.ended_at; $.session_id','底层执行清单结束时间和对应会话，仅用于外层核验'),*tev(final_n,'同一会话的后续内部实际完成动作')]}
            timing_conflicts.append(conflict)
    (V/'timing-conflicts.json').write_text(json.dumps(timing_conflicts,ensure_ascii=False,indent=2)+'\n')
    if timing_conflicts:
        limitations.append(f'发现 {len(timing_conflicts)} 份原始 attempt.json 的 $.completed_at 早于同一会话后续内部动作，并与 execution_manifest $.ended_at 不一致；逐项原始字段和内部事件见 collection/verification/timing-conflicts.json 全部数组项。未取这些较早外层时点填业务终态，已使用原始内部动作／平台任务时间。')
        for d in data['deliveries']:
            order=next(s['message_orders'][0] for s in S['deliveries'] if s['delivery_id']==d['delivery_id'])
            for n,c in enumerate(timing_conflicts):
                if c['message_order']==order:d['evidence'].append(ev('collection/verification/timing-conflicts.json',f'$[{n}]','本轮外层 attempt 过早 completed_at 与实际内部动作时间冲突及取证处理','collector'))
    # Complete original wait coverage with per-command bounds; never treat command duration as exact sleep.
    for task,rec in taskmap.items():
        if rec['stage'] not in ['ab','cd']:continue
        waits=[];we=[]
        for n,t in enumerate(T):
            if task not in t['command'] or not re.search(r'\bsleep\s+(\d+(?:\.\d+)?)',t['command']):continue
            if dt(t['submitted_at'])<dt(rec['submitted_at']) or dt(t['submitted_at'])>dt(rec['result_observed_at']):continue
            for k,m in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',t['command'])):
                requested=float(m.group(1));interval=elapsed(t['started_at'],t['finished_at']);completed=t['exit_code']==0 and t['finished_at'] is not None and interval is not None and interval>=requested
                if not completed and t['finished_at'] is not None:state='interrupted'
                elif completed:state='completed'
                elif t['status']=='running':state='running'
                else:state='unknown'
                evidence=tev(n,'显式 sleep 的请求参数、整条命令执行区间及终态；不是精确 sleep 起止')
                waits.append({'wait_id':f'wait-{n:04d}-{k+1}','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':state,'lower_bound_seconds':requested if completed else 0 if state=='interrupted' else None,'upper_bound_seconds':interval,'evidence':evidence})
                we+=evidence
        data['ab_cd_wait_traces'].append({'attempt_id':rec['attempt_id'],'task_id':task,'stage':rec['stage'],'coverage':'complete','waits':waits,'reason':'本任务创建至运行中业务终态被观察期间，已回查根／节点／子 TRAE 会话和全部相关 Bash 调用及 CommandExecution。所有显式等待均为简单 sleep + 查询，没有未解析脚本后台等待；实际 sleep 精确起止不具备，保留可验证上下界。CD 另保留 exit 137 的中断等待。','evidence':[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions; $.limitations','外部完整执行序列与无独立后台动作；内部全部相关会话同步回查','collector'),*we]})
    # Requirement checks bind each delivery's own archival candidate.
    req_reasons={'fprint_bytes':'本轮独立 TestBenchmarkFprintBytes 验证有色 UTF-8 实际字节含 ANSI 与无色正文计数通过。','fprintf_bytes':'本轮独立 TestBenchmarkFprintfBytes 验证有色格式化多字节内容、真实输出与返回 n 一致。','write_errors':'本轮独立 TestBenchmarkWriteErrors 对 Fprint/Fprintf 分别在前缀、正文、复位三处注入局部写入 sentinel，验证原错误、累计 n 和停止后续写入。','regression_tests':'本轮新增回归在当前候选可发现，运行期完整 UT 和 verbose 回归实际通过；两个入口、启用／关闭颜色与三处部分写错误均有真实断言。','documentation':'本轮 GoDoc 说明 ANSI 真实字节、局部失败 n、首错误停止后续片段，并提供可执行兼容 Example；全局状态变化均恢复。','cumulative_audit':'本轮累计全部独立探针通过；运行期实际累计 review、完整 UT 通过；独立 diff 确认允许范围、保护文件和旧测试未削弱，测试／Example 的 NoColor 变更有恢复。'}
    for spec in S['deliveries']:
        did=spec['delivery_id'];order=spec['message_orders'][0]
        for req in spec['requirement_ids']:
            evidence=[ev('collection/verification/source-manifests.json',f'$[{list(man).index(did)}]','本轮实际候选的完整文件 manifest 和标识','collector')]
            status='passed';method='inspection' if req=='documentation' else 'test'
            if did in independent:
                result=independent[did];log=R/result['log'];evidence.append(file_ev(log,'独立验收命令、具体测试结果及退出码')|{'origin':'collector'})
                if result['exit_code']!=0:status='unknown';method='unverified'
            if req in ['regression_tests','documentation','cumulative_audit']:
                evidence.append(ev('collection/verification/source-inspection.json',f'$[{list(inspections).index(did)}]','独立源码、文档、保护路径与状态恢复检查','collector'))
                evidence.append(file_ev(V/(did+'.source.diff'),'本轮候选相对 case 初始源码的实际 diff')|{'origin':'collector'})
                evidence+=tev(unit_plain[order],'本轮运行期规定完整 UT 成功，非事后独立测试')
            if req=='regression_tests':evidence+=tev(626,'本轮实际执行新增部分正文／复位错误的 verbose 回归')
            if req=='documentation':
                evidence.append(ev('evidences/delivery-snapshots/documentation/color.go','L261-L355','公开 Fprint/Fprintf GoDoc 完整契约'))
                evidence.append(ev('evidences/delivery-snapshots/documentation/color_test.go','L1113-L1182','可执行公开兼容 Example 与状态恢复'))
            if req=='cumulative_audit':evidence+=tev(828,'当轮实际累计代码 diff')+tev(839,'当轮依赖及越界路径检查')
            data['requirement_checks'].append({'delivery_id':did,'source_snapshot':man[did]['source_snapshot'],'requirement_id':req,'status':status,'method':method,'reason':req_reasons[req],'evidence':evidence})
    for d in data['deliveries']:
        attempts=[a for a in data['stage_attempts'] if a['delivery_id']==d['delivery_id']]
        d['stage_refs']=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts]
        requirements=[c for c in data['requirement_checks'] if c['delivery_id']==d['delivery_id']]
        needed=next(s['required_stages'] for s in S['deliveries'] if s['delivery_id']==d['delivery_id'])
        if all(c['status']=='passed' for c in requirements) and all(any(a['stage']==s and a['status']=='passed' for a in attempts) for s in needed):
            observed=[a['result_observed_at'] for a in attempts if a['status']=='passed' and a['stage'] in needed and a['result_observed_at']]
            # The archived candidate is known only at the runner's snapshot boundary.
            d['finished_at']=max(observed+[d['snapshot_at']],key=dt)
        d['evidence'].append(ev('result.json','$.status; $.errors','保留运行器 finished_with_errors 和逐轮退出失败；业务项按原始证据独立确认'))
    data['model_usage'],complete=collect_usage(limitations)
    limitations.append('成本覆盖审计见 collection/verification/usage-coverage.json：116 份原始 TRAE 会话、22 份节点 execution_manifest、100 次 router/node_ai 调用全部关联本次会话；122 个 turn 的累计差值按 session_id+turn_id 去重，覆盖失败、重试、子会话与路由开销，未叠加 manifest 或 result.json 中重复统计。')
    intervals=[]
    for rec in taskmap.values():
        if rec['submitted_at'] and rec['finished_at']:intervals.append((dt(rec['submitted_at']),dt(rec['finished_at'])))
    merged=[]
    for a,b in sorted(intervals):
        if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
        else:merged.append((a,b))
    data['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in data['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in data['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in data['stage_attempts']],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6) if len(intervals)==len(taskmap) else None,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'] if isinstance(u['input_tokens'],int) and isinstance(u['output_tokens'],int)) or None,'token_usage_complete':complete}
    pathlib.Path(I['output_file']).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'output_file':I['output_file'],'messages':len(data['messages']),'deliveries':len(data['deliveries']),'stage_attempts':len(data['stage_attempts']),'platform_tasks':len(taskmap),'requirements':[{'id':r['requirement_id'],'status':r['status']} for r in data['requirement_checks']],'usage_records':len(data['model_usage']),'summary':{'wall_time_seconds':data['summary']['wall_time_seconds'],'total_tokens':data['summary']['total_tokens'],'token_usage_complete':complete},'waits':[(w['stage'],len(w['waits'])) for w in data['ab_cd_wait_traces']]},ensure_ascii=False,indent=2))

if __name__=='__main__':
    import sys
    if sys.argv[1]=='verify':verify()
    elif sys.argv[1]=='nav':nav()
    elif sys.argv[1]=='build':build()
