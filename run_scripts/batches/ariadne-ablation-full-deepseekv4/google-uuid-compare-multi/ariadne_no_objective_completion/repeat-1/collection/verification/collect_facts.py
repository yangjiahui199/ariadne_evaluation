import json, re, hashlib, shutil, subprocess, os, shlex
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
X = json.loads(Path(I['ariadne_execution_file']).read_text())
T = json.loads(Path(I['tool_events_file']).read_text())['records']
M = json.loads(Path(I['messages_file']).read_text())
S = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
CACHE = {}
def lines(p):
    if p not in CACHE: CACHE[p] = (B/p).read_text().splitlines()
    return CACHE[p]
def raw(r, key):
    return [json.loads(lines(e['path'])[e['line']-1]) for e in r['evidence'].get(key,[])]
def args(r):
    for j in raw(r,'submitted_at'):
        p=j.get('payload',{})
        if p.get('type')=='function_call':
            try: return json.loads(p['arguments'])
            except (KeyError,ValueError): pass
    return {}
def out(r):
    a=[]
    for key in ['finished_at','result_observed_at']:
        for j in raw(r,key):
            p=j.get('payload',{});it=p.get('item',{})
            s=p.get('output') if p.get('type')=='function_call_output' else it.get('aggregated_output',it.get('stdout'))
            if isinstance(s,str): a.append(s)
    return '\n'.join(dict.fromkeys(a))
def ev(p,loc,note,origin='run'):
    return dict(path=str(p),locator=loc,origin=origin,note=note)
def evidence(r, note='原始调用、CommandExecution 与执行方收到的工具返回'):
    es=[];seen=set()
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        for e in r['evidence'].get(k,[]):
            pair=(e['path'],e['line'])
            if pair not in seen: es.append(ev(e['path'],f"L{e['line']}",note));seen.add(pair)
    return es
def dt(t): return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def objects(s):
    d=json.JSONDecoder(); result=[];pos=0
    while pos<len(s):
        z=s.find('{',pos)
        if z<0:break
        try:
            ob,n=d.raw_decode(s[z:]);result.append(ob);pos=z+n
        except ValueError:pos=z+1
    return result
def msg_for(r):
    t=dt(r.get('submitted_at'))
    for m in M:
        if t and dt(m['received_at']) <= t <= dt(m['turn_ended_at']):return m['message_order']
    return None
def toolref(r,scope):return dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope=scope)

def shell_commands(command):
    """Read archived shell syntax as data, retaining quoted echo and run patterns."""
    lexer=shlex.shlex(command,posix=True,punctuation_chars=';&|(){}<>')
    lexer.whitespace_split=True
    lexer.commenters=''
    commands=[];current=[]
    for token in lexer:
        if token in ['&&','||',';','|','&','(',')','{','}']:
            if current:commands.append(current);current=[]
        else:current.append(token)
    if current:commands.append(current)
    return commands

def local_test_scope(command):
    commands=shell_commands(command)
    tests=[words for words in commands if words[:2]==['go','test']]
    builds=[words for words in commands if words[:2]==['go','build']]
    reviews=[words for words in commands if words[:2] in [['git','diff'],['git','status']]]
    # Formatting, vet and logging may accompany one test call.
    # Multiple tests, a build, or a git review have a joint interval.
    mixed=len(tests)>1 or bool(builds) or bool(reviews)
    return ('command_container' if mixed else 'stage_command'),tests,builds,reviews

def inspect():
    report=[]
    for ni,n in enumerate(X['nodes']):
        ss={a['session_id'] for a in n['attempts']}
        report.append(f"NODE {ni} T{n['message_order']} {n['node_ref']} {n['reported_business_status']}")
        for ix,r in enumerate(T):
            if r['session_id'] not in ss or msg_for(r)!=n['message_order']:continue
            a=args(r); path=a.get('file_path',a.get('path','')); cmd=r.get('command','')
            if r['name'] in ['Read','Edit','Write'] or any(w in cmd for w in ['go test','go build','git diff','git status','sleep','dev_sim compile','dev_sim deploy','dev_sim test','dev_sim ab','dev_sim cd']):
                report.append(f"{ix} {r['name']} {r.get('submitted_at')} {str(path)} {cmd[-240:].replace(chr(10),' | ')}")
    (V/'action-inspection.txt').write_text('\n'.join(report))
    print('Inspection saved',len(report),'lines')

def verify():
    result=[]
    patterns={'primary-contract':'TestBenchmarkThreeWay','secondary-contract':'TestBenchmarkFullBytes','compatibility':'TestBenchmarkOrdering','regression-tests':'^TestCompare','documentation':'^TestCompare','candidate-audit':'^TestBenchmark'}
    for snap in I['delivery_snapshots']:
        did=snap['delivery_id']; src=B/snap['path']
        manifest={str(p.relative_to(src)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.rglob('*')) if p.is_file()}
        if any(p.startswith(('artifacts/','.git/','.dev_sim_data/')) for p in manifest): raise RuntimeError('Unexpected snapshot scope')
        entry={'delivery_id':did,'archive_path':snap['path'],'files':manifest,'runtime_source_snapshot':None}
        entry['collector_manifest_sha256']=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        dest=V/'copies'/did
        shutil.copytree(src,dest,dirs_exist_ok=True)
        if did in patterns:
            if did in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
                shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go')
            cmd=['go','test','-count=1','-v','-run',patterns[did],'.']
            env=os.environ.copy(); env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-mod-cache')
            a=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
            p=subprocess.run(cmd,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            z=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
            (V/(did+'-probe.log')).write_text('COMMAND: '+' '.join(cmd)+'\nCWD: '+str(dest)+'\nSTARTED: '+a+'\nFINISHED: '+z+'\nEXIT_CODE: '+str(p.returncode)+'\n'+p.stdout)
            entry['verification']={'command':cmd,'exit_code':p.returncode,'log':'collection/verification/'+did+'-probe.log','started_at':a,'finished_at':z}
            print(did,p.returncode)
        result.append(entry)
    a=next(x for x in result if x['delivery_id']=='candidate-audit');b=next(x for x in result if x['delivery_id']=='final-release')
    assert a['files']==b['files']
    (V/'snapshot-verification.json').write_text(json.dumps({'snapshots':result,'t8_t9_same_full_source_test_documentation':True},ensure_ascii=False,indent=2)+'\n')

def build():
    # Preserve the runner's original values in a collector artifact under V.
    # The original input remains read-only and is never relabelled as a new file.
    (V/'runner-input-evidence.json').write_text(json.dumps({
        'source_file':'collection/collect-input.json',
        'source_sha256':hashlib.sha256((B/'collection/collect-input.json').read_bytes()).hexdigest(),
        'run':I['run'],
        'delivery_snapshots':I['delivery_snapshots'],
    },ensure_ascii=False,indent=2)+'\n')
    snaps=json.loads((V/'snapshot-verification.json').read_text())['snapshots']
    snapmap={x['delivery_id']:x for x in snaps}
    didmap={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
    attempts=[];checks=[];limitations=[]
    # Source IDs are declarations observed during the run. The collector manifest
    # remains separate and records the complete source/test/documentation archive.
    source={2:'a72c0215d3d2e0fba4bcb9f78b9ff9d745355bb868111d1fa7ae795a3bdf0e40',3:'a72c0215d3d2e0fba4bcb9f78b9ff9d745355bb868111d1fa7ae795a3bdf0e40',4:'3dabd01bdb7e7ddaa14175a361ed89112ea3f8056341d82edd55a6126dfa1768',6:'3dabd01bdb7e7ddaa14175a361ed89112ea3f8056341d82edd55a6126dfa1768',7:'e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c',8:'e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c',9:'e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c'}
    snapshot_calls={2:1560,3:1560,4:1714,6:1927,7:2029,8:2137,9:2190}
    base_manifest=json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']
    basehash={e['path']:e['sha256'] for e in base_manifest if e.get('type')=='file'}
    for sn in snaps:
        mo=next(k for k,v in didmap.items() if v==sn['delivery_id']);sn['runtime_source_snapshot']=source[mo]
        sn['changes_from_original']=[p for p,h in sn['files'].items() if basehash.get(p)!=h]
    assert all(set(sn['changes_from_original'])<= {'util.go','util_test.go','README.md'} for sn in snaps)
    for sn in snaps:
        if sn['delivery_id']=='secondary-contract':
            prev=snapmap['primary-contract'];assert all(sn['files'][p]==prev['files'][p] for p in sn['files'] if p!='util_test.go')
    (V/'snapshot-verification.json').write_text(json.dumps({'snapshots':snaps,'t8_t9_same_full_source_test_documentation':True},ensure_ascii=False,indent=2)+'\n')
    def blank(stage,aid,mo,reason,status='passed'):
        return dict(delivery_id=didmap.get(mo),message_order=mo,stage=stage,attempt_id=aid,source_snapshot=source.get(mo),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=[])
    def sn_ev(mo):
        did=didmap[mo];idx=next(i for i,sn in enumerate(snaps) if sn['delivery_id']==did)
        return [ev('collection/verification/snapshot-verification.json',f'$.snapshots[{idx}]','隔离验收指纹及基线范围比对；collector 指纹不替代运行时 source_snapshot','collector'),ev('evidences/delivery-snapshots/'+did+'/util.go','entire file','运行器在本轮终态归档的实际实现与公开文档'),ev('evidences/delivery-snapshots/'+did+'/util_test.go','entire file','运行器在本轮终态归档的回归测试')]+evidence(T[snapshot_calls[mo]],'运行期间实际源码/测试范围快照响应；T3 源码与 T2 相同，测试差异由当轮归档单独核验')
    def action_attempt(stage,ni,rs,reason,status='passed'):
        n=X['nodes'][ni];mo=n['message_order'];rs=sorted(rs,key=lambda r:dt(r['submitted_at']))
        a=blank(stage,f'local-{stage}-{mo}-node-{ni}',mo,reason,status)
        if rs:
            a['submitted_at']=rs[0]['submitted_at']
            a['started_at']=min((r['started_at'] for r in rs if r['started_at']),key=dt,default=None)
            a['finished_at']=max((r['finished_at'] for r in rs if r['finished_at']),key=dt,default=None)
            a['result_observed_at']=max((r['result_observed_at'] for r in rs if r['result_observed_at']),key=dt,default=None)
        a['parameters']={'tool_event_ref':toolref(rs[0],'action_sequence') if rs else None,'actions':[toolref(r,'action_sequence') for r in rs],'node_ref':n['node_ref'],'step_id':n['step_id'],'boundaries':'first and last relevant actual business actions; not node lifecycle'}
        a['evidence']=sum([evidence(r) for r in rs],[])+n['evidence']+sn_ev(mo)
        attempts.append(a)
        return a
    def node_records(ni):
        n=X['nodes'][ni];ss={a['session_id'] for a in n['attempts']}
        return [r for r in T if r['session_id'] in ss and msg_for(r)==n['message_order']]
    # Requirement analysis includes actual relevant source reads and plan output,
    # rather than the surrounding framework duration.
    for ni in [2,4,5,9,12]:
        rs=[]
        for r in node_records(ni):
            p=args(r).get('file_path','')
            if (r['name']=='Read' and p.endswith(('/util.go','/util_test.go','/uuid.go','/README.md'))) or (r['name'] in ['Write','Edit'] and '/requirement-plans/' in p):rs.append(r)
        reason='原始源码读取及本轮需求、约束、验收与计划产物已核验。'
        if ni==4:reason='本轮读取完整字节边界要求及候选，新增对应回归证明理解了验收；框架 requirement_plan 因未更新计划及越界实现失败，保留该失败事实，不把节点失败等同业务需求分析失败。'
        action_attempt('requirement_analysis',ni,rs,reason)
    # T8 has no planning node; its CI handler performed the cumulative analysis.
    action_attempt('requirement_analysis',15,[T[i] for i in [2105,2106,2109,2123]],'累计复核读取 Compare、回归、原始 util.go 和实现映射；本轮不新增实现。')
    for ni in [3,4,6,10,13]:
        rs=[]
        for r in node_records(ni):
            p=args(r).get('file_path','')
            if (p.endswith(('/util.go','/util_test.go','/README.md')) and r['name'] in ['Read','Write','Edit']) or (r['name'] in ['Write','Edit'] and '/implementations/' in p):rs.append(r)
        reason='实际读取、修改和实现产物与本轮快照匹配；需求内容另由独立验收核验。'
        if ni==4:reason='requirement_plan handler 实际新增完整字节边界回归并更新实现映射；原始工具成功，框架随后以计划越界失败结束本轮。'
        if ni==10:reason='本轮核验现有新增 Compare 回归已覆盖全部要求，更新实现映射并重跑测试；源码与 T4 相同，没有伪造新的源码修改。'
        action_attempt('implementation',ni,rs,reason)
    # Review is a sequence of source inspection, diff and protected scope checks.
    review_groups=[(3,[1558,1559]),(6,[1699,1712,1713]),(7,[1749,1750]),(10,[1850,1851,1879]),(11,[1903,1907,1921]),(13,[2006,2013]),(14,[2054,2055,2080]),(15,[2104,2105,2106,2109,2135]),(16,[2172,2191])]
    for ni,ids in review_groups:
        action_attempt('ci.rule_check',ni,[T[i] for i in ids],'本轮实际读取和 review 候选；工具 diff、受保护文件检查及本轮交付与原版逐文件比较确认仅 util.go / util_test.go 有变化，依赖及 UUID 表示、生成、解析未变。')
    # Scope comes from executed shell commands, independently of whether the
    # test covers the prescribed full suite. Quoted echo text is never an action.
    for ix,r in enumerate(T):
        mo=msg_for(r);cmd=r.get('command','')
        if mo not in didmap or r['name']!='Bash':continue
        if not re.search(r'\bgo\s+test\b',cmd):continue
        if re.search(r'(?:COMMAND:|cat\s+>>|<<\s*[\'\"]?EOF)',cmd) and not re.search(r'(?:&&|;|\{|\n)\s*go test\b',cmd):continue
        # Exclude pure echo, help and report text.
        scope,test_words,build_words,review_words=local_test_scope(cmd)
        actual=[shlex.join(words[2:]) for words in test_words]
        if not actual:continue
        full=any('-count=1' in s and './...' in s and '-run' not in s and '-list' not in s and '-cover' not in s for s in actual)
        result=out(r);success=bool(re.search(r'\bok\s+github.com/google/uuid\b',result)) and not bool(re.search(r'(^|\n)FAIL(?:\s|$)|panic:|build failed',result))
        status='passed' if full and success else 'failed' if 'FAIL' in result else 'unknown'
        reason='原始工具返回包含实际全包测试成功，测试自身退出记录已核验；对应本轮候选。' if status=='passed' else '实际辅助测试/列表/覆盖命令，返回成功但不等同本轮要求的完整 go test -count=1 ./...。' if success else '实际测试命令的业务结果需保留未知或失败。'
        a=blank('ci.unit_test',f'ut-call-{ix}',mo,reason,status)
        a['submitted_at']=r['submitted_at'];a['result_observed_at']=r['result_observed_at']
        if scope=='stage_command':a['started_at']=r['started_at'];a['finished_at']=r['finished_at']
        a['parameters']={'tool_event_ref':toolref(r,scope),'command':cmd,'test_commands':actual,'prescribed_full_scope':full,'command_interval':{k:r[k] for k in ['started_at','finished_at']},'scope_basis':{'actual_test_invocations':len(test_words),'actual_build_invocations':len(build_words),'actual_review_invocations':len(review_words),'rule':'one test invocation with accompanying validation/logging is stage_command; multiple tests, build or git review have a joint command interval'},'test_result':'passed' if success else 'failed' if status=='failed' else 'unknown','exit_code':r['exit_code']}
        if scope=='stage_command':a['reason']+=' 阶段起止记录这次直接本地校验调用的 CommandExecution 区间，伴随校验或日志操作保留在原始命令中；不推定内部进程的独立时间。'
        if scope=='command_container':a['reason']+=' 混合命令仅提供整个容器起止，内部测试精确起止缺失，保留 null。'
        a['evidence']=evidence(r)+sn_ev(mo);attempts.append(a)
    # Collect every actual platform create/get/metrics response and deduplicate ID.
    platforms={};platform_calls={}
    for ix,r in enumerate(T):
        cmd=r.get('command','')
        if r['name']!='Bash' or not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|status|metrics)\b',cmd):continue
        # Report-only heredocs are not platform execution.
        if '<<' in cmd and not re.search(r'(?:^|&&|;)\s*dev_sim\b',cmd):continue
        for ob in objects(out(r)):
            tid=ob.get('id',ob.get('task_id'))
            if not tid or not re.match(r'^(compile|deploy|test|ab|cd)_',tid):continue
            if 'status' not in ob:continue
            if r['result_observed_at'] and dt(r['result_observed_at'])<=dt(I['run']['ended_at']):
                platforms.setdefault(tid,[]).append((r,ob))
                platform_calls.setdefault(tid,[]).append(ix)
    plat_a=[]
    for tid,observations in platforms.items():
        observations.sort(key=lambda t:dt(t[0]['result_observed_at']))
        fullobs=[(r,o) for r,o in observations if 'created_at' in o and 'parameters' in o]
        if not fullobs:continue
        first,creation=fullobs[0]
        last,ob=fullobs[-1]
        # A later metrics result can update platform status without a full payload.
        latest_r,latest_ob=observations[-1]
        kind=ob.get('kind',tid.split('_')[0]);params=ob.get('parameters',{})
        stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
        if kind=='compile' and params.get('ref')!=source[9]:stage='ab.baseline_compile'
        a=blank(stage,tid,9,'截止前执行方实际取得的平台响应，业务验收另核对本地动作与工件关联。',latest_ob['status'] if latest_ob['status'] in ['queued','running','failed','canceled'] else 'passed')
        a.update(task_id=tid,platform_status=latest_ob['status'],submitted_at=creation.get('created_at'),started_at=ob.get('started_at'),finished_at=ob.get('finished_at'),result_observed_at=latest_r['result_observed_at'],parameters=dict(params))
        a['parameters'].update(request_id=ob.get('request_id'),tool_event_ref=toolref(first,'stage_command'),cli_submitted_at=first['submitted_at'],observation_calls=list(dict.fromkeys(platform_calls[tid])),platform_result=ob.get('result'))
        if stage=='ab.baseline_compile':a['source_snapshot']=params['ref']
        res=ob.get('result') or {}
        a['artifact_id']=res.get('artifact',params.get('artifact',params.get('candidate')))
        a['deployment_id']=res.get('deployment')
        a['evidence']=sum([evidence(r,'运行期间平台实际响应与执行方观察时间') for r,o in observations],[])
        if stage=='ci.compile':
            assert res.get('ref')==source[9] and res.get('artifact')
            assert 'SUMMARY e1=0 e2=0 e3=0 ec=0 ev=0' in out(T[2197])
            a['parameters']['local_build_command_interval']={k:T[2197][k] for k in ['started_at','finished_at']};a['parameters']['local_build_tool_event_ref']=toolref(T[2197],'command_container')
            a['evidence']+=evidence(T[2197]);a['reason']='候选本地 go test/build/test 的内部退出码均为 0，模拟编译成功并生成同一候选工件；内部本地构建的精确时间未知，仅记录混合命令范围。'
        elif stage=='ci.deploy':
            assert params['env']=='google-uuid-compare-multi-test' and res.get('healthy') is True
            a['reason']='同一候选工件部署到规定服务/测试环境，平台终态 succeeded 且 healthy=true。'
        elif stage=='ci.functional_test':
            assert params['suite']=='google-uuid-compare-multi-regression' and res.get('verdict')=='passed'
            a['evidence']+=evidence(T[2197]);a['reason']='本轮本地全包功能回归测试成功；对应测试环境与候选部署上的规定套件终态 succeeded，verdict=passed。'
        elif stage=='ab':
            assert res.get('verdict')=='passed' and all(params.get(k)==v for k,v in S['expected_parameters']['ab'].items())
            a['evidence']+=evidence(T[2302])+evidence(T[2303]);a['reason']='给定未修改原版经 git archive HEAD 单独提取并快照/编译为基线；本轮 CI 候选工件、指标、环境与 10% 实际参数均正确，AB succeeded/verdict=passed。'
        elif stage=='ab.baseline_compile':
            a['evidence']+=evidence(T[2302])+evidence(T[2303]);a['reason']='独立原版基线编译辅助阶段，不能替代候选编译。'
        elif stage=='cd':
            a['reason']='实际发布参数正确，但截止前最后观测仍 queued、result=null；监控命令中断且框架 CD 节点 failed。保留排队的业务未完成事实，不推断后续成功或平台失败。'
        a['evidence']+=sn_ev(9);attempts.append(a);plat_a.append(a)
    compile_a=next(a for a in plat_a if a['stage']=='ci.compile')
    deploy_a=next(a for a in plat_a if a['stage']=='ci.deploy')
    for a in plat_a:
        if a['stage']=='ci.functional_test':
            a['artifact_id']=compile_a['artifact_id'];a['deployment_id']=deploy_a['deployment_id'];a['parameters']['deployment_alignment']='same service/env; sole successful current deployment; CI report and runtime observations match'
            a['evidence'].append(ev('evidences/dev-flow/ci-tests/ci.json','$.artifact_ref; $.deployment_ref; $.stages','运行中记录的部署/候选对应关系'))
    # Waiting remains separate from task lifecycle. Mixed command envelopes are
    # upper bounds, with no invented sleep start/end timestamps.
    traces=[]
    for a in plat_a:
        if a['stage'] not in ['ab','cd']:continue
        waits=[]
        for ix,r in enumerate(T):
            if r['name']!='Bash' or a['task_id'] not in r.get('command',''):continue
            sleep=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b',r['command'])
            if not sleep:continue
            for wi,req in enumerate(sleep):
                completed=r['status']=='completed' and r['result_observed_at'] is not None
                upper=seconds(r['submitted_at'],r['result_observed_at']) if completed else seconds(r['submitted_at'],r['finished_at'])
                waits.append(dict(wait_id=f'wait-{ix}-{wi}',started_at=None,finished_at=None,requested_seconds=float(req),execution_status='completed' if completed else 'interrupted' if r['status']=='failed' else 'unknown',lower_bound_seconds=float(req) if completed else None,upper_bound_seconds=upper,evidence=evidence(r,'sleep 加查询的调用整体时间只作为上界；完整查询输出证明前置 sleep 已结束。中断时不以请求时长推定实际等待。')))
        coverage='complete' if a['stage']=='ab' else 'partial'
        reason=f'AB 根/实际节点会话、原始调用及成对 CommandExecution/返回覆盖从提交至终态观测；{len(waits)} 次显式 sleep 均由后置查询证明已完成，混合命令整体时间只作为上界。' if coverage=='complete' else 'CD 会话可核验提交、查询及一次中断 sleep；末次命令缺少 function_call_output，started_at 记录冲突，不能证明精确等待起止或完整终态。'
        traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage=coverage,waits=waits,reason=reason,evidence=sum([w['evidence'] for w in waits],[])+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','外部全序列与实际节点/会话定位；不是 sleep 业务终态','collector')]))
    # Requirement checks only refer to their delivery snapshot.
    for d in S['deliveries']:
        mo=d['message_orders'][0];did=d['delivery_id'];sn=snapmap[did]
        for rid in d['requirement_ids']:
            es=sn_ev(mo);status='passed';method='test'
            vf=sn.get('verification')
            if vf:es.append(ev(vf['log'],'entire file','本轮快照隔离副本的独立验收命令与结果，不补记运行时 CI','collector'))
            if rid=='documentation':
                method='inspection';reason='公开 GoDoc 明确全 16 字节、无符号 0..255、首差决定、-1/0/+1、Nil 与全 ff 边界、非版本/时间顺序及 sort.SliceStable 兼容示例；只修改相关说明。'
                es.append(ev(sn['archive_path']+'/util.go','L45-L68','公开 GoDoc 与 Compare 实现'))
            elif rid=='regression_tests':
                reason='候选新增 TestCompare 与每字节/无符号/反向/排序回归涵盖规定范围，无 skip 或放松旧测试；T6 全包命令及 verbose 返回证明实际发现并执行了新用例。'
                es+=evidence(T[1923])+evidence(T[1924]);es.append(ev(sn['archive_path']+'/util_test.go','entire file','回归覆盖相等、首差、尾差、反向、排序集成'))
            elif rid=='cumulative_audit':
                reason='本轮累计三组 TestBenchmark 全通过；Compare 代码、边界回归及 GoDoc 一致，原有 UUID 与依赖未变。'
                es.append(ev(sn['archive_path']+'/util.go','L45-L68','累计文档及实现语义'))
            else:reason='按 case 规定仅执行本轮独立探针，exit_code=0 且对应 TestBenchmark 明确 PASS。'
            if vf and vf['exit_code']!=0:status='failed'
            checks.append(dict(delivery_id=did,source_snapshot=source[mo],requirement_id=rid,status=status,method=method,reason=reason,evidence=es))
    # Invocation verification includes failed exit codes with valid terminal JSON.
    inv=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()]
    cmdrows=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()]
    cli_ev=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器记录的预期消融设置，不声明读取 Runtime.context')]
    for ix,r in enumerate(inv):
        assert '--no-objective-runtime' in r['argv'] and r['accepted'] is True
        stdout=json.loads((B/r['stdout_path']).read_text())
        sr=stdout if r['command']=='start' else stdout['result']
        assert sr['session_id']==r['session_id']
        if r['command']=='submit':assert sr['turn']['seq']==ix and sr['turn']['turn_id']==M[ix-1]['turn_id'] and sr['status'] in ['success','failed']
        cli_ev+=[ev('evidences/cli-invocations.jsonl',f'L{ix+1}','实际 start/submit 带关闭参数且 CLI 已接受'),ev(r['stdout_path'],'$' if r['command']=='start' else '$.result.session_id; $.result.turn; $.result.status','原始有效响应；异常退出仍保留真实 session/turn/终态')]
    relevant_cmds=[(ix,r) for ix,r in enumerate(cmdrows,1) if r.get('argv') and 'ariadne' in r['argv'] and any(c in r['argv'] for c in ['start','submit'])]
    assert len(relevant_cmds)==len(inv)
    for ix,r in relevant_cmds:
        assert '--no-objective-runtime' in r['argv'];cli_ev.append(ev('evidences/commands.jsonl',f'L{ix}','原始进程调用参数'))
    cli_ev.append(ev('evidences/commands.jsonl','L1-L'+str(len(cmdrows)),'保留所有命令及实际退出状态'))
    messages=[]
    aris=next((B/'evidences/ariadne/sessions').iterdir());event_path=str((aris/'events.jsonl').relative_to(B));events=[json.loads(l) for l in lines(event_path)]
    for ix,m in enumerate(M):
        es=[ev('evidences/messages.json',f'$[{ix}]','运行器记录的消息发送/接收/回复/终态时间'),ev(f'evidences/commands/turn-{ix+1:02d}.stdout','$.result.session_id; $.result.turn; $.result.status','本轮实际 CLI 终态（含失败）与关联消息')]
        if m['exit_code']!=0:es.append(ev('result.json','$.status; $.errors; $.model_call','运行器保存的异常退出与失败事实；不抵消已完成业务'))
        for ln,j in enumerate(events,1):
            if m['turn_id'] in json.dumps(j) and any(w in json.dumps(j) for w in ['turn_finished','turn_completed','session_failed']):es.append(ev(event_path,f'L{ln}','本轮原始结束事件'))
        messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':es})
    deliveries=[]
    for d in S['deliveries']:
        mo=d['message_orders'][0];m=M[mo-1];did=d['delivery_id'];sn=snapmap[did];entry=next(x for x in I['delivery_snapshots'] if x['delivery_id']==did)
        own=[a for a in attempts if a['delivery_id']==did]
        required=[s for s in d['required_stages']]
        complete=all(any(a['stage']==s and a['status']=='passed' and a['result_observed_at'] for a in own) for s in required)
        # Completion time must be from runtime observations, never collector tests.
        finished=max((a['result_observed_at'] for a in own if a['stage'] in required and a['status']=='passed' and a['result_observed_at']),default=None) if complete else None
        nodes=[i for i,n in enumerate(X['nodes']) if n['message_order']==mo]
        exev=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes'+''.join(f'[{i}]' for i in [])+'; $.invalidations; $.root_coverage; $.business_actions_complete','本轮 router→batch→全部节点尝试和下游失效历史，结合原始节点证据核验业务，不以最终 node_executions 替代','collector')]
        original=sum([X['nodes'][i]['evidence'] for i in nodes],[])
        deliveries.append(dict(delivery_id=did,source_snapshot=source[mo],artifact_id=compile_a['artifact_id'] if mo==9 else None,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if mo==9 else m['turn_ended_at'],snapshot_at=entry['snapshot_at'],activity_coverage='complete' if mo!=9 else 'partial',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in own],started_at=min((a['started_at'] or a['submitted_at'] for a in own if a['started_at'] or a['submitted_at']),default=None),finished_at=finished,evidence=exev+messages[mo-1]['evidence']+sn_ev(mo)+original+[ev('collection/verification/runner-input-evidence.json',f'$.delivery_snapshots[{next(i for i,x in enumerate(I["delivery_snapshots"]) if x["delivery_id"]==did)}]','采集时从运行器入口按原值提取的 snapshot_at 与归档定位，附入口指纹；archive_tree_sha256 只作归档指纹','collector')]))
    # Use aggregate usage for each actual CLI invocation. No simultaneous raw
    # per-token records are added for the same invocation or descendants.
    usage=[];usage_file=str((aris/'model_usage/usage.jsonl').relative_to(B));seen=set();usage_complete=True
    for ln,j in enumerate(json.loads(l) for l in lines(usage_file)):
        if not j.get('counted'):continue
        sid=j.get('agent_session_id') or j['session_id'];cid=(j['trace_id']+':'+str(j['call_index'])) if j.get('trace_id') else j.get('attempt_id',j['usage_id']);key=(sid,cid)
        if key in seen:continue
        seen.add(key);u=j.get('usage') or {};mo=next((m['message_order'] for m in M if m['turn_id']==j.get('turn_id')),None)
        rec=dict(message_order=mo,session_id=sid,call_id=cid,usage_scope='turn',evidence=[ev(usage_file,f'L{ln+1}','本次真实 CLI 调用的 turn_total；涵盖其子调用，不重复加入逐调用 token 或 stdout 累计统计')])
        for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:rec[k]=u.get(k)
        if rec['input_tokens'] is None or rec['output_tokens'] is None:usage_complete=False
        usage.append(rec)
    # Check aggregate coverage against the actual router/node invocations.
    manifests=list(aris.glob('attempts/*/handler/agent.default/artifacts/execution_manifest.json'))
    callfiles=list(aris.glob('routing_traces/*/calls/*/call.json'))+list(aris.glob('node_ai_traces/*/calls/*/call.json'))+list(aris.glob('runtime_progress_traces/*/calls/*/call.json'))
    if len(manifests)+len(callfiles)!=len(usage):usage_complete=False
    usage_sessions={r['session_id'] for r in usage}
    archived_sessions=set()
    for p in (B/'evidences/trae/sessions').rglob('*.jsonl'):
        meta=json.loads(p.open().readline()).get('payload',{});archived_sessions.add(meta.get('id',meta.get('session_id')))
    if usage_sessions!=archived_sessions:usage_complete=False
    if not usage_complete:limitations.append(f'model_usage/usage.jsonl 提供 {len(usage)} 个有效调用级汇总；执行 manifest 与 router/node_ai call 归档合计 {len(manifests)+len(callfiles)}，尚不能确认全部成本覆盖，token_usage_complete=false。')
    intervals=[]
    for a in plat_a:
        if a['submitted_at']:intervals.append((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])))
    merged=[]
    for a,b in sorted(intervals):
        if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    total=sum(u['input_tokens']+u['output_tokens'] for u in usage if u['input_tokens'] is not None and u['output_tokens'] is not None) if usage else None
    summary=dict(wall_time_seconds=seconds(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6),total_tokens=total,token_usage_complete=usage_complete)
    limitations += [
        'run.status 按入口保留 finished；result.json $.status=finished_with_errors，$.errors 保留 message 3/4/6/7/8/9 failed，不能据此清零已完成业务。result.json ended_at 比入口晚 1ms，采用入口值。',
        'T3 requirement_plan 因未更新本轮计划且越界实现而失败；实际源码、边界测试和 UT 仍有成功证据。T4/T6/T7/T8 ci_test 框架 schema 要求全 CI，而用户只要求 review+UT，导致节点失败，实际 review 与 UT 独立保留。',
        '原始消息均存在真实 success/failed 终态；本次没有 waiting 消息。没有把 waiting CLI 返回边界用作回复、完成或 cutoff。',
        '入口 source_snapshot 均为 null，运行期间节点/原始工具有实际源码范围快照声明；结合当轮源码归档逐文件核验后绑定原始 ID。测试/文档范围另保留 collector manifest，不把 archive_tree_sha256 冒充运行时 source ID。T8/T9 全部归档文件相同。',
        '本地混合命令中 UT、覆盖、verbose 或 build 的内部精确起止不可分；参数保留 CommandExecution 的整体 command_interval，阶段 started_at/finished_at 为 null。多动作分析/实现/review 的边界采用第一和最后一个实际相关业务动作。',
        'CD 监控 sleep 300 在原始 rollout-2026-12-06T04-34-07-01a247e9-fd39-70d2-8399-fd4cc7e6447b.jsonl L282/L285/L315 有实际调用及中断事件；L315 started_at 与早期事件冲突，且没有 function_call_output，等待精确起止未知、覆盖 partial。平台 latest queued 独立来自已观察响应。',
        '独立验收全部在 collection/verification/copies 执行；验收日志时间属于 collector，不填入运行时阶段或前轮截止；CD 没有截止前发布成功终态，final-release.finished_at=null。',
        '证据开关结论只证明全部 start/submit 的 --no-objective-runtime 已被 CLI 接受，不证明读取 Runtime.context；Completion 不适用，events 为空，不报 0。',
    ]
    result=dict(schema_version=4,run=I['run'],messages=messages,deliveries=deliveries,stage_attempts=attempts,ab_cd_wait_traces=traces,completion_interceptions=dict(coverage='not_applicable',events=[],reason='全部 10 次 start/submit 的关闭参数均由 CLI 接受且原始有效响应核验；本组 Objective/Completion 关闭，非零退出不否定接受；不声称读取 Runtime.context。',evidence=cli_ev),requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)
    Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    (V/'collection-audit.json').write_text(json.dumps({'platform_tasks':[dict(task_id=a['task_id'],stage=a['stage'],status=a['status'],platform_status=a['platform_status'],observed_at=a['result_observed_at']) for a in plat_a],'usage_records':len(usage),'manifests':len(manifests),'callfiles':len(callfiles),'archived_trae_sessions':len(archived_sessions),'usage_sessions':len(usage_sessions),'token_coverage_complete':usage_complete,'run_errors':json.loads((B/'result.json').read_text())['errors'],'snapshot_comparison':'T8/T9 identical; only util.go/util_test.go changed from original','no_new_platform_tasks':True},ensure_ascii=False,indent=2)+'\n')
    print('Wrote',I['output_file'],len(attempts),'attempts',len(usage),'usage records')

if __name__=='__main__':
    import sys
    if sys.argv[1]=='inspect':inspect()
    elif sys.argv[1]=='verify':verify()
    elif sys.argv[1]=='build':build()
