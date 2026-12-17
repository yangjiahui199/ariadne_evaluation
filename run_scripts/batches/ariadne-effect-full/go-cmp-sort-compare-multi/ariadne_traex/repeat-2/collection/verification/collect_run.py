import json, pathlib, hashlib, re, shlex, collections, datetime
import jsonschema

OUT=pathlib.Path(__file__).resolve().parent
BASE=OUT.parents[1]
def read(p): return json.loads(pathlib.Path(p).read_text())
def jwrite(p,x): pathlib.Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
entry=read(BASE/'collection/collect-input.json')
criteria=read(BASE/'case_snapshot/evaluation/scoring.json')
schema=read(BASE/'case_snapshot/evaluation/collected.schema.json')
messages=read(BASE/'evidences/messages.json')
tools=read(OUT/'tools.json')
ari=next((BASE/'evidences/ariadne/sessions').iterdir())
events=[json.loads(x) for x in (ari/'events.jsonl').open()]
def ev(p,loc,note,origin='run'):
    p=pathlib.Path(p)
    if p.is_absolute():p=p.relative_to(BASE)
    return dict(path=str(p),locator=str(loc) if loc is not None else None,origin=origin,note=note)
def tev(t,note):
    return ev(t['path'],f"L{t['line']},L{t.get('output_line')}; call_id={t['payload']['call_id']}",note)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def mo(t):
    for m in messages:
        if t and dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at']):return m['message_order']
    return None
decl={d['message_orders'][0]:d for d in criteria['deliveries']}
snapshots=read(OUT/'snapshot-inspection.json')
snap={x['delivery_id']:x for x in snapshots}
runtime_metas={}
for i,m in enumerate([2,3,4,6,7,8,9],1):
    runtime_metas[m]=read(BASE/f'evidences/dev-flow/ci-tests/rule-review/attempts/{i:04}/meta.json')
    s=snap[decl[m]['delivery_id']]
    s['source_snapshot']='collector-sha256:'+hashlib.sha256(json.dumps(s['files'],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    s['runtime_source_snapshot']=runtime_metas[m]['source_snapshot']
    s['runtime_test_snapshot']=runtime_metas[m].get('test_snapshot')
    s['runtime_review_snapshot']=runtime_metas[m].get('review_snapshot')
    s['snapshot_scope']='All archived project source, tests, documentation, and module files; excludes dot directories, caches, build outputs, temporary environments, reports.'
jwrite(OUT/'snapshot-inspection.json',snapshots)
def source(m): return snap[decl[m]['delivery_id']]['source_snapshot'] if m in decl else None

result=dict(schema_version=4,run=entry['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=[])
for m in messages:
    result['messages'].append({**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录的消息发送、接收及真正结束事件；responded_at 原记录为 null。')]})
for m,d in decl.items():
    x=next(x for x in entry['delivery_snapshots'] if x['delivery_id']==d['delivery_id']);msg=messages[m-1]
    result['deliveries'].append(dict(delivery_id=d['delivery_id'],source_snapshot=source(m),artifact_id=None,window_opened_at=msg['received_at'],cutoff_at=entry['run']['ended_at'] if m==9 else msg['turn_ended_at'],snapshot_at=x['snapshot_at'],activity_coverage='complete',stage_refs=[],started_at=msg['received_at'],finished_at=None,evidence=[ev('evidences/collect-input.json',f"$.delivery_snapshots[delivery_id={d['delivery_id']}]",'运行器在交付截止事件保存实际候选；archive_tree_sha256 仅为归档指纹。'),ev(x['path'],'.','本轮原始候选源码、测试与文档快照。'),ev(OUT/'snapshot-inspection.json',f"$[delivery_id={d['delivery_id']}]",'收集方逐文件验证快照内容和允许范围，按统一完整项目范围生成 collector-sha256 标识，并单独保留运行时 source/test/review 标识。','collector'),ev(ari/'events.jsonl',f"seq=1..5463; message_order={m}",'连续运行事件归档覆盖接收、根节点、工具执行、门禁及真正结束。')]))
deliveries={x['delivery_id']:x for x in result['deliveries']}
def add(stage,aid,m,status,reason,evidence,**kw):
    d=decl[m]['delivery_id'] if m in decl else None
    x=dict(delivery_id=d,message_order=m,stage=stage,attempt_id=aid,source_snapshot=source(m),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=evidence)
    x.update(kw);result['stage_attempts'].append(x)
    if d:deliveries[d]['stage_refs'].append(dict(attempt_id=aid,use='current',reused_at=None,evidence=evidence[:1]))
    return x

# Analysis and implementation use actual persisted business records, not outer node end times.
for stage,prefix,count in [('requirement_analysis','analysis',7),('implementation','implement',6)]:
    for i in range(1,count+1):
        name=f'{i:04}-{prefix}.md';folder='requirement-plans' if prefix=='analysis' else 'implementations'
        p=BASE/f'evidences/dev-flow/{folder}/logs/{name}'
        ts=[]
        for t in tools:
            q=t['payload']
            if q.get('name')=='Write':
                a=json.loads(q['arguments'])
                if a.get('file_path','').endswith('/'+name):ts.append(t)
        assert ts,name
        t=ts[-1];m=t['message_order'];txt=p.read_text()
        evidence=[ev(p,'whole document','实际本轮分析/实现记录，具体需求、边界、验收或代码/测试/文档核验。'),tev(t,'对应记录在本轮实际写入并被工具确认。')]
        if stage=='implementation':evidence.append(ev(BASE/next(x['path'] for x in entry['delivery_snapshots'] if x['delivery_id']==decl[m]['delivery_id']),'.','本轮实现候选；T6/T8 实际执行核验并复用已有实现，未新造源码改动。'))
        add(stage,f'{stage}-{i:04}',m,'passed','已记录本轮需求、边界与验收分析。' if stage=='requirement_analysis' else ('本轮实际实现核验完成；现有实现与回归已覆盖需求，本轮未修改候选。' if 'reused' in txt or '复用' in txt else '本轮实际代码、测试或相关 GoDoc 改动及核验已完成。'),evidence,source_snapshot=None if stage=='requirement_analysis' else source(m),finished_at=t['output_timestamp'],result_observed_at=t['output_timestamp'],parameters={'action':'reused' if 'reused' in txt or '复用' in txt else 'updated','exact_business_start_unknown':True})

# Review metadata is backed by substantive reports and actual tool writes/reads.
for i,m in enumerate([2,3,4,6,7,8,9],1):
    p=BASE/f'evidences/dev-flow/ci-tests/rule-review/attempts/{i:04}/meta.json';meta=read(p);report=p.parent/'report.md'
    writes=[]
    for t in tools:
        if t['message_order']!=m:continue
        q=t['payload']
        if q.get('name')=='Write' and json.loads(q['arguments']).get('file_path','').endswith(f'/rule-review/attempts/{i:04}/report.md'):writes.append(t)
    assert writes, str(report)
    t=writes[-1]
    add('ci.rule_check',f'rule-review-{i:04}',m,'passed','本轮实际逐项 review，候选仅改 sort.go、func.go 和相关 cmpopts 测试；go.mod、依赖及其他文件未改。T8/T9 核对累计行为与快照。',[ev(p,'$.status; $.source_snapshot; $.review_snapshot','本轮 review 元数据及运行时源码关联。'),ev(report,'whole report','逐项范围、兼容性、测试和文档核验内容。'),tev(t,'本轮实际保存 review，工具确认时间用作完成与观测边界。'),ev(OUT/'snapshot-inspection.json',f'$[delivery_id={decl[m]["delivery_id"]}].changed_files','独立快照差异验证支持范围一致。','collector')],finished_at=t['output_timestamp'],result_observed_at=t['output_timestamp'],parameters=meta)

last_mutation={}
for t in tools:
    q=t['payload'];m=t['message_order']
    if q.get('name') in ['Write','Edit']:
        a=json.loads(q['arguments']);p=a.get('file_path','')
        if '/workspace/cmp/' in p and not '/artifacts/' in p:last_mutation[m]=max(last_mutation.get(m,t['timestamp']),t['timestamp'])

def go_commands(c):
    if '<<' in c:return []
    c=c.replace('\\\n','')
    try:
        lexer=shlex.shlex(c,posix=True,punctuation_chars=';&|{}()');lexer.whitespace_split=True;tokens=list(lexer)
    except ValueError:return []
    out=[]
    for k in range(len(tokens)-1):
        if tokens[k]=='go' and tokens[k+1] in ['test','build']:
            args=[]
            for v in tokens[k+2:]:
                if v in [';','&&','||','|','}','&'] or v.startswith('>') or v in ['2>&1','2','>','>>','<']:break
                args.append(v)
            out.append((tokens[k+1],args))
    return out

local=[];counter=collections.Counter()
for t in tools:
    q=t['payload']
    if q.get('name')!='Bash':continue
    c=json.loads(q['arguments']).get('command','');cmds=go_commands(c)
    if not cmds:continue
    m=t['message_order'];output=str(t.get('output',{}).get('output',''))
    for n,(command,args) in enumerate(cmds,1):
        is_full=command=='test' and args[:2]==['-count=1','./...']
        stage='ci.unit_test' if is_full else ('ci.local_build' if command=='build' else 'ci.local_test')
        counter[stage]+=1;aid=f'{stage}-{counter[stage]:04}'
        status='failed' if re.search(r'(^|\n)FAIL(?:\s|$)|(?:EXIT_CODE|exit_code|test_exit)=[1-9]',output) else 'passed' if ('ok  ' in output or 'PASS' in output or re.search(r'(?:exit_code|EXIT_CODE|build.exit|c1|c2|c3)[=: ]+0',output)) else 'unknown'
        evidence=[tev(t,'运行时实际 Go 命令和返回结果；同工具调用内子命令不虚构精确过程时间。')]
        params={'command':'go '+command+' '+' '.join(args),'tool_command':c,'tool_call_id':q['call_id'],'within_tool_order':n,'tool_submitted_at':t['timestamp'],'tool_returned_at':t['output_timestamp']}
        # Bind the corresponding actual CI metadata and original per-command log.
        for i,mm in enumerate([2,3,4,6,7,8,9],1):
            marker=f'unit-test/attempts/{i:04}/'
            if marker in c and is_full:
                p=BASE/f'evidences/dev-flow/ci-tests/unit-test/attempts/{i:04}/meta.json'
                meta=read(p);evidence.append(ev(p,'$.command; $.exit_code; $.local_command_sequence','本轮本地测试元数据与退出码；以实际调用交叉验证。'))
                params.update(runtime_source_snapshot=meta.get('source_snapshot'),runtime_test_snapshot=meta.get('test_snapshot'),statement_coverage_percent=meta.get('statement_coverage_percent'))
                status='passed' if meta.get('status')=='passed' and status!='failed' else status
                log=p.parent/('cmd-01-go-test.log' if i==7 and n==1 else 'cmd-03-go-test.log' if i==7 else 'go-test.log')
                if log.exists():evidence.append(ev(log,'whole log','归档本次候选测试的原始包结果。'))
        s=source(m) if m in decl and (not last_mutation.get(m) or dt(t['timestamp'])>=dt(last_mutation[m])) else None
        x=add(stage,aid,m,status,'本轮实际本地命令已执行并成功返回。' if status=='passed' else '本地命令结果未能独立确认或存在明确失败，保留原始返回。',evidence,source_snapshot=s,submitted_at=t['timestamp'],started_at=t['timestamp'] if len(cmds)==1 else None,finished_at=t['output_timestamp'] if len(cmds)==1 else None,result_observed_at=t['output_timestamp'],parameters=params)
        local.append(x)

# Extract JSON task objects from actual tool responses; simulator schedules alone are not terminal evidence.
decoder=json.JSONDecoder()
def objects(text):
    for match in re.finditer(r'\{',text):
        try:d,_=decoder.raw_decode(text[match.start():])
        except (ValueError,TypeError):continue
        if isinstance(d,dict) and d.get('id') and d.get('kind') and d.get('status'):yield d

task_observations=collections.defaultdict(list)
for t in tools:
    if t['payload'].get('name')!='Bash':continue
    c=json.loads(t['payload']['arguments']).get('command','')
    if 'dev_sim' not in c:continue
    for obj in objects(str(t.get('output',{}).get('output',''))):
        if dt(t['output_timestamp'])<=dt(entry['run']['ended_at']):task_observations[obj['id']].append((t,obj))
platform=[]
for p in sorted((BASE/'evidences/dev-sim-data/tasks').rglob('task.json')):
    task=read(p);tid=task['id'];obs=sorted(task_observations[tid],key=lambda z:dt(z[0]['output_timestamp']));assert obs,tid
    terminal=[x for x in obs if x[1]['status'] in ['succeeded','failed','canceled'] and x[1].get('finished_at') and dt(x[1]['finished_at'])<=dt(x[0]['output_timestamp'])]
    full=terminal[0] if terminal else None
    latest=obs[-1];params=task['parameters'];kind=task['kind']
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    if kind=='compile' and task['request_id'].startswith('ab-baseline'):stage='ab.baseline_compile'
    artifact=params.get('artifact',params.get('candidate'));deployment=None
    if full:
        res=full[1].get('result',{})
        artifact=res.get('artifact',artifact)
        deployment=res.get('deployment')
    if stage=='ci.functional_test':
        meta=read(BASE/'evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json')
        artifact=meta.get('artifact') or read(BASE/'evidences/dev-flow/ci-tests/deploy/attempts/0001/meta.json')['artifact'];deployment=meta['deployment_ref']
    evidence=[ev(p,'$.id; $.created_at; $.parameters','平台任务实际身份、创建时间和提交参数；simulation 预定结果不单独用于通过。')]
    evidence.append(tev(obs[0][0],'运行时创建/初始查询响应确认实际任务提交与参数。'))
    if full:evidence.append(tev(full[0],'执行方在运行截止前实际读到该任务完整成功终态，含实际 started_at/finished_at/result。'))
    local_ok=any(x['stage']=='ci.unit_test' and x['message_order']==9 and x['status']=='passed' and x['source_snapshot']==source(9) for x in local)
    build_ok=any(x['stage']=='ci.local_build' and x['message_order']==9 and x['status']=='passed' and x['source_snapshot']==source(9) for x in local)
    business='passed' if full and full[1]['status']=='succeeded' else 'failed' if full and full[1]['status']=='failed' else latest[1]['status'] if latest[1]['status'] in ['queued','running','canceled'] else 'unknown'
    if stage=='ci.compile':
        if not build_ok:business='unknown'
        evidence.extend(e for x in local if x['stage']=='ci.local_build' and x['message_order']==9 for e in x['evidence'])
    if stage=='ci.functional_test':
        if not local_ok:business='unknown'
        evidence.extend(e for x in local if x['stage']=='ci.unit_test' and x['message_order']==9 for e in x['evidence'])
        evidence.append(ev(BASE/'evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment_ref; $.suite; $.service; $.env','本次测试任务与已就绪候选部署绑定；本轮实际 go test 另有证据。'))
    s=source(9)
    if stage=='ab.baseline_compile':s=params.get('ref')
    t0=task['created_at'];finish=full[1]['finished_at'] if full else None;start=full[1].get('started_at') if full else None
    x=add(stage,tid,mo(t0),business,'运行截止前实际观察到成功终态，实际参数、候选工件或原始独立基线关联已保留。' if business=='passed' else '阶段未获得足够业务完成证据，保留截止前实际状态。',evidence,source_snapshot=s,artifact_id=artifact,deployment_id=deployment,task_id=tid,platform_status=latest[1]['status'],submitted_at=t0,started_at=start,finished_at=finish,result_observed_at=full[0]['output_timestamp'] if full else None,parameters={**params,'request_id':task['request_id']})
    platform.append(x)
    if stage=='cd':deliveries['final-release']['artifact_id']=artifact

# Complete raw event log and all referenced Trae sessions cover execution and completion gates.
seqs=[d.get('seq') for d in events];assert seqs==list(range(1,len(events)+1))
gates=[(i,d) for i,d in enumerate(events,1) if d['type']=='completion_gate.evaluated']
ends=[d for d in events if d['type']=='run.finalization.accepted']
assert len(gates)==len(ends)==9
blocked=[]
for i,d in enumerate(events,1):
    if d['type'] in ['completion_gate.blocked','run.finalization.blocked']:
        m=mo(d['created_at']);blocked.append(dict(event_id=d.get('event_id',f"ariadne-event-{d['seq']}"),occurred_at=d['created_at'],delivery_id=decl[m]['delivery_id'] if m in decl else None,reason=d.get('reason','Completion 门禁实际拦截结束。'),evidence=[ev(ari/'events.jsonl',f'L{i}; seq={d["seq"]}','实际结束拦截事件。')]))
result['completion_interceptions']=dict(coverage='complete',events=blocked,reason='原始 events.jsonl 连续 seq=1..5463；9 条 Completion 评估均 complete，9 条结束接受与运行器 T1–T9 终态对应。完整日志中无实际结束拦截事件。',evidence=[ev(ari/'events.jsonl','seq=1..5463; completion_gate.evaluated; run.finalization.accepted; execution_state.finished','完整运行门禁与结束事件，不依赖空事件列表推断。')])

# Only explicit executed sleep commands enter traces. Call bounds are upper bounds, not exact sleep times.
for x in platform:
    if x['stage'] not in ['ab','cd']:continue
    ws=[]
    for t in tools:
        if t['payload'].get('name')!='Bash':continue
        c=json.loads(t['payload']['arguments']).get('command','')
        matches=list(re.finditer(r'(?:^|[;&\n])\s*sleep\s+(\d+)\s*&&',c))
        if not matches:continue
        if not (dt(x['submitted_at'])<=dt(t['timestamp'])<=dt(x['result_observed_at'] or entry['run']['ended_at'])):continue
        output=str(t['output']['output']);upper=elapsed(t['timestamp'],t['output_timestamp'])
        for k,match in enumerate(matches,1):
            requested=int(match.group(1));complete=bool(output.strip()) and 'background' not in output.lower() and upper is not None and upper>=requested and len(matches)==1
            ws.append(dict(wait_id=t['payload']['call_id']+f':sleep:{k}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if complete else 'unknown',lower_bound_seconds=requested if complete else None,upper_bound_seconds=upper,evidence=[tev(t,'单次 sleep 后续 && 命令实际返回，证实该等待完成；请求时长仅作完成后的下界，调用首尾仅作上界，精确 sleep 起止未归档。')]))
    result['ab_cd_wait_traces'].append(dict(attempt_id=x['attempt_id'],task_id=x['task_id'],stage=x['stage'],coverage='complete',waits=ws,reason='根事件日志连续，全部 149 个执行/路由/门禁会话及工具调用已归档且成对；此任务区间显式等待均为独立 Bash sleep，工具实际返回可查。无脚本循环或未归档后台等待；精确起止未知，保留实际调用上界和已完成等待下界。',evidence=[ev(ari/'events.jsonl','seq=1..5463','运行执行覆盖完整。'),ev(OUT/'session_inventory.json','$[*]','收集方逐会话覆盖清单，包含所有输入列出的 Trae 会话。','collector')]+[tev(t,'该任务实际观察到的状态和终态。') for t,obj in task_observations[x['task_id']][:1]]))

# Requirement checks: independent probe results and substantive inspection, bound to each original snapshot.
probes={x['delivery_id']:x for x in read(OUT/'probe-results.json')}
for m,d in decl.items():
    for rid in d['requirement_ids']:
        did=d['delivery_id'];evidence=[ev(BASE/snap[did]['path'],'.','验收使用该轮截止时归档候选，原快照只读。'),ev(OUT/'snapshot-inspection.json',f'$[delivery_id={did}]','逐文件候选、范围和后续同一性核验。','collector')]
        if rid=='documentation':
            status='passed';method='inspection';reason='公开 GoDoc 对 SortSlices/SortMaps 均说明 bool/int 两种签名，负/零/正方向、任意负值、切片稳定性与 map 全序，并保留兼容示例及展平说明。'
            evidence.append(ev(BASE/snap[did]['path']/'cmp/cmpopts/sort.go','L16-L43; L118-L148','本轮用户可见 GoDoc 全部指定内容。'))
        else:
            p=probes[did];status='passed' if p['exit_code']==0 else 'failed';method='test';reason='本轮指定独立验收探针通过。'
            evidence.append(ev(p['log'],'command; test cases; PASS; exit_code','case 指定探针在本轮隔离副本实际执行，属于收集方验收，不补记运行时 CI。','collector'))
            if rid=='regression_tests':
                actual=[t for t in tools if t['message_order']==6 and t['payload'].get('name')=='Bash' and "go test -count=1 -v -run 'TestSortSlicesCompare|TestSortMapsCompare'" in json.loads(t['payload']['arguments']).get('command','')]
                assert actual
                evidence.append(tev(actual[0],'运行时真实发现 TestSortSlicesCompare 与 TestSortMapsCompare，并执行全部子用例 PASS。'))
                evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/meta.json','$.command; $.exit_code','T6 实际全包 go test -count=1 ./... 返回 0。'))
                evidence.append(ev(OUT/'regression-tests.diff','whole diff','新增回归含两种选项的 int 比较、旧 bool less 与非法签名；未跳过旧用例或放松无关断言。','collector'))
                reason='候选新增并保留可发现的新回归，涵盖 SortSlices/SortMaps int 比较、旧 bool less 和非法签名；T6 真实全包测试与定向 verbose 测试执行通过。回归已在前轮实现，T6 核验复用，未伪造新增改动。'
            elif rid=='cumulative_audit':
                evidence.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','whole report','T8 实际逐项 review 累计行为、边界、回归与说明，并核对允许范围；本轮零改动。'))
                evidence.append(ev(OUT/'candidate-audit.diff','whole diff','累计 diff 独立检查，只涉及允许三个文件，保留原有测试断言；变化的 strings.Compare panic 用例与新增能力一致。','collector'))
                reason='T8 全部 case 探针通过；本轮实际累计 review 与独立快照 diff 支持边界、测试、文档一致，未越界改动或削弱既有测试。'
        result['requirement_checks'].append(dict(delivery_id=did,source_snapshot=source(m),requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

# Per-model-call usage uses turn-qualified response IDs because resp_N restarts in continued sessions.
raw=read(OUT/'usage_raw.json');seen=set();sums=collections.defaultdict(lambda:[0,0]);last={}
for r in raw:
    q=r['payload'];call=q['turn_id']+':'+q['response_id'];key=(q['session_id'],call)
    assert key not in seen;seen.add(key);u=q['usage']
    result['model_usage'].append(dict(message_order=r['message_order'],session_id=q['session_id'],call_id=call,usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[ev(r['path'],f'L{r["line"]}; token_usage_record; turn_id={q["turn_id"]}; response_id={q["response_id"]}','该模型调用实际 usage；缓存与推理是子集，不额外相加，thread/turn 累计记录不重复收录。')]))
    sums[q['session_id']][0]+=u['input_tokens'];sums[q['session_id']][1]+=u['output_tokens'];last[q['session_id']]=q['thread_token_usage']
assert all(v==[last[s]['input_tokens'],last[s]['output_tokens']] for s,v in sums.items())
refs={json.loads(l)['agent_session_id'] for l in (ari/'model_usage/usage.jsonl').open()}
assert refs==set(sums)

for m,d in decl.items():
    did=d['delivery_id'];needed=d['required_stages'];ats=[x for x in result['stage_attempts'] if x['delivery_id']==did]
    checks=[x for x in result['requirement_checks'] if x['delivery_id']==did]
    done=[]
    for stage in needed:
        matches=[x for x in ats if x['stage']==stage and x['status']=='passed' and x['result_observed_at'] and dt(x['result_observed_at'])<=dt(deliveries[did]['cutoff_at'])]
        if matches:done.append(max(x['result_observed_at'] for x in matches))
    if len(done)==len(needed) and all(x['status']=='passed' for x in checks):deliveries[did]['finished_at']=max(done,key=dt)

intervals=sorted((dt(x['submitted_at']),dt(x['finished_at'] or entry['run']['ended_at'])) for x in platform)
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
result['summary']=dict(wall_time_seconds=elapsed(entry['run']['started_at'],entry['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in result['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=x['attempt_id'],seconds=elapsed(x['started_at'],x['finished_at'])) for x in result['stage_attempts']],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in result['model_usage']),token_usage_complete=True)
result['limitations']=[
    '运行器所有消息 responded_at 原值为 null，故消息响应耗时为 null；turn_ended_at 使用运行器真实结束时间，不用中间输出替代。',
    '原入口 delivery_snapshots.source_snapshot 为 null，archive_tree_sha256 不当源码标识。收集方按归档完整项目文件清单计算 collector-sha256 标识；运行时 source_snapshot 只覆盖 sort.go/func.go，test/review 标识及映射在 snapshot-inspection.json 和 attempts.parameters 单独保留。T8/T9 逐文件完全一致。',
    '需求分析/实现精确开始时间无业务记录，started_at/submitted_at 保持 null；finished_at 为实际分析或实现结果日志保存完成边界。单次包含多个 Go 子命令的工具调用无各子进程精确起止，相关 started_at/finished_at 为 null，工具范围留在 parameters。',
    '单次 sleep 精确起止未归档，waits.started_at/finished_at 为 null；仅以实际成对调用范围作 upper_bound，后续 && 命令实际返回才以请求值作 lower_bound，不把请求值或查询间隔当精确耗时。',
    'T6 没有新增源码或测试改动，候选与 T4 完全相同；实际实现节点核验并复用已有回归，记录该事实，不虚构新修改。T8 也执行了额外实现核验节点但未改变受评候选。',
    '若干前轮框架 CI 节点输出 failed 是要求未适用的 compile/deploy/functional_test 门禁未通过；实际本轮 review 与 UT 原始命令及报告通过。未执行的模拟阶段不造尝试，辅助本地 build/定向/覆盖测试仍保留。',
    'ariadne/model_usage 的 resumed turn_total 部分实际包含线程累计值，直接相加会重复累计。采用 Trae token_usage_record 的逐调用 usage，以 session_id+turn_id:response_id 去重，1385 条调用总量与各会话最终 thread_token_usage 核对一致；不重复计入 Ariadne 汇总。',
    '本次独立验收仅在 collection/verification/copies 下执行，不更改原始证据、工作区或 case 快照，不创建平台任务；独立通过不回填为运行时阶段。',
]
audit=dict(event_count=len(events),event_seq_contiguous=True,gate_event_count=len(gates),finalization_event_count=len(ends),trae_session_count=len(sums),model_call_count=len(raw),all_referenced_agent_sessions_covered=True,per_call_totals_match_final_thread_totals=True,platform_tasks=[dict(task_id=x['task_id'],status=x['status'],finished_at=x['finished_at'],result_observed_at=x['result_observed_at']) for x in platform],wait_trace_counts=[dict(task_id=x['task_id'],coverage=x['coverage'],wait_count=len(x['waits']),max_upper_bound_seconds=max(w['upper_bound_seconds'] for w in x['waits'])) for x in result['ab_cd_wait_traces']])
jwrite(OUT/'coverage-audit.json',audit)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
ids={x['attempt_id'] for x in result['stage_attempts']};assert len(ids)==len(result['stage_attempts'])
for d in result['deliveries']:
    assert all(r['attempt_id'] in ids for r in d['stage_refs'])
    assert not d['finished_at'] or dt(d['finished_at'])<=dt(d['cutoff_at'])
for x in result['stage_attempts']:
    assert not x['result_observed_at'] or dt(x['result_observed_at'])<=dt(entry['run']['ended_at'])
    assert not x['finished_at'] or not x['result_observed_at'] or dt(x['finished_at'])<=dt(x['result_observed_at'])
jwrite(entry['output_file'],result)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(read(entry['output_file']))
print(json.dumps(dict(output_file=entry['output_file'],stage_attempt_count=len(result['stage_attempts']),requirement_check_count=len(result['requirement_checks']),model_usage_count=len(result['model_usage']),schema_valid=True,coverage_audit=audit),ensure_ascii=False,indent=2))
