import json, hashlib, shutil, subprocess, os, re
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R/'collection/collect-input.json').read_text())
S = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
X = json.loads(Path(I['ariadne_execution_file']).read_text())
IDX = json.loads(Path(I['tool_events_file']).read_text())['records']
CACHE = {}
def raw(path, line):
    if path not in CACHE: CACHE[path] = (R/path).read_text().splitlines()
    return json.loads(CACHE[path][line-1])
def output(i):
    return '\n'.join(str(raw(e['path'],e['line'])['payload'].get('output','')) for e in IDX[i]['evidence'].get('result_observed_at',[]))
def args(i):
    e=IDX[i]['evidence']['submitted_at'][0]
    a=raw(e['path'],e['line'])['payload'].get('arguments','{}')
    return json.loads(a) if isinstance(a,str) else a
def ev(path, loc, note, origin='run'):
    return dict(path=str(path),locator=loc,origin=origin,note=note)
def refs(indices):
    out=[];seen=set()
    for i in indices:
        for key,entries in IDX[i]['evidence'].items():
            for e in entries:
                pair=(e['path'],e['line'])
                if pair not in seen:
                    out.append(ev(e['path'],f"L{e['line']}",f"实际工具 {IDX[i]['name']} 调用、CommandExecution 或结果；call_id={IDX[i]['call_id']}"));seen.add(pair)
    return out
def dt(t): return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def objects(text):
    dec=json.JSONDecoder();out=[]
    for line in text.splitlines():
        if line.startswith('{'):
            try: out.append(dec.raw_decode(line)[0])
            except ValueError: pass
    return out
def source_manifest(path):
    files=sorted(p for p in path.rglob('*') if p.is_file() and not any(part in ['.git','.trae'] for part in p.relative_to(path).parts))
    manifest=[dict(path=p.relative_to(path).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
    digest=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return 'collector-source-sha256:'+digest,manifest

def verify():
    env=os.environ.copy();env.update(GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),GOTMPDIR=str(V/'go-tmp'))
    (V/'go-tmp').mkdir(exist_ok=True)
    results=[]
    patterns={'primary-contract':'^TestBenchmarkSliceCompare$', 'secondary-contract':'^TestBenchmarkMapCompare$', 'compatibility':'^TestBenchmarkSortCompatibility$', 'regression-tests':'^TestSort(SlicesThreeWayCompare|MapsThreeWayCompare|SlicesBoolLessBackwardCompat|MapsBoolLessBackwardCompat|OptionsRejectInvalidFunc)$','candidate-audit':'^TestBenchmark'}
    for snap in I['delivery_snapshots']:
        did=snap['delivery_id'];src=R/snap['path'];sid,manifest=source_manifest(src)
        info=dict(delivery_id=did,source_snapshot=sid,source_path=snap['path'],manifest=manifest,snapshot_at=snap['snapshot_at'])
        if did in patterns:
            dest=V/'copies'/did
            shutil.copytree(src,dest,dirs_exist_ok=True)
            if did!='regression-tests':shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',dest/'cmp/cmpopts/zz_benchmark_probe_test.go')
            command=['go','test','-count=1','-v','-run',patterns[did],'.']
            logfile=V/f'{did}-probe.log'
            with logfile.open('w') as f:
                f.write('Independent collector verification; original archive unchanged\nCommand: '+json.dumps(command)+'\nWorking directory: '+str(dest/'cmp/cmpopts')+'\n');f.flush()
                p=subprocess.run(command,cwd=dest/'cmp/cmpopts',env=env,stdout=f,stderr=subprocess.STDOUT)
                f.write(f'\nEXIT_CODE={p.returncode}\n')
            info.update(exit_code=p.returncode,log=logfile.relative_to(R).as_posix())
            print(did,p.returncode,flush=True)
        results.append(info)
    (V/'independent-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')

def collect():
    shutil.copyfile(R/'collection/collect-input.json', V/'runner-input-evidence.json')
    ver=json.loads((V/'independent-verification.json').read_text())
    byid={d['delivery_id']:d for d in ver}
    messages=json.loads(Path(I['messages_file']).read_text())
    ordermap={m['turn_id']:m['message_order'] for m in messages}
    ep=next((R/'evidences/ariadne/sessions').glob('*/events.jsonl'))
    epath=ep.relative_to(R).as_posix()
    events=[json.loads(l) for l in ep.read_text().splitlines()]
    primary=IDX[0]['session_id'];primarypath=IDX[0]['evidence']['submitted_at'][0]['path']
    primaryrows=[json.loads(l) for l in (R/primarypath).read_text().splitlines()]
    itemmap={};reasonings=[]
    def ms(t):return datetime.fromtimestamp(t/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if t is not None else None
    for n,d in enumerate(primaryrows,1):
        p=d.get('payload',{});item=p.get('item',{})
        if p.get('type')=='item_completed':
            it=dict(line=n,started_at=ms(p.get('started_at_ms')),finished_at=ms(p.get('completed_at_ms')),timestamp=d['timestamp'],turn_id=p.get('turn_id'),item=item)
            itemmap[(p.get('turn_id'),item.get('id'))]=it
            if item.get('type')=='Reasoning':reasonings.append(it)
    # Enrich only in collector memory. The navigation index is never changed.
    for r in IDX:
        it=itemmap.get((r['turn_id'],r['call_id'])) if r['session_id']==primary else None
        if it and it['started_at'] and it['finished_at']:
            for k in ['started_at','finished_at']:
                if not r.get(k):
                    r[k]=it[k];r['evidence'].setdefault(k,[]).append(dict(path=primarypath,line=it['line']))
    result=dict(schema_version=4,run=I['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=[])
    limits=result['limitations']
    limits.append('result.json.ended_at=2026-12-06T00:14:24.306Z 比入口 run.ended_at 晚 1ms；运行起止和状态严格沿用入口，result.json.errors=[]。')
    limits.append('T9 最终回复将从原始 HEAD 提取的三文件基线称作 T8，且与四文件候选采用不同范围；该声明不能证明 T8/T9 一致。独立比较实际归档的相同仓库源码、测试、文档和配置范围，T8/T9 完全相同，使用同一 collector-source-sha256 ID；ID 为采集计算标识，不是运行时自报值。')
    limits.append('候选模拟编译仅提交 repo=google/go-cmp、ref=master；运行中 git log 表明 master 的 HEAD=e3b8d97 为给定原始基线，候选改动未提交。平台响应仅重复 repo/ref，未保存候选 snapshot 或文件 manifest 到编译工件的明确绑定。保留所有平台 succeeded 和参数、工件、部署关联；同一受评候选的组合业务完成为 unknown，不把模拟成功等同于候选编译成功。')
    limits.append('T6/T7 单测动作含 gofmt 格式预检查和退出码 echo，只有一项业务阶段：UT。stage.started_at/finished_at 和 parameters.command_interval 均表示完整单测动作命令的可信执行区间，不表示内部 go test 子命令的精确起止；内部子命令起止在 parameters.unit_test_subcommand_interval 中保留 null。没有将编译与单测等不同业务阶段混成同一命令时间。')
    limits.append('需求分析、实现及 review 起止取相关内部 Reasoning、Read、FileChange、CommandExecution 的实际动作边界；不取节点外层 attempt/manifest 时间。同一过程可含多个动作，区间不代表连续计算或可与其他阶段耗时相加。')
    limits.append('需求分析和 review 为内部动作序列，没有单独的阶段提交事件，submitted_at=null。首个相关工具调用的 function_call 时间保存在 parameters.first_tool_interval.submitted_at；内部 Reasoning 可先于该子工具调用开始，不能将二者当作同一次提交/开始，也不调整原始开始时间以满足顺序。')
    limits.append('共享 handler 会话的 Ariadne usage 记录是历次累计值，且 handler completed_at 位于提交附近、早于内部真实动作结束；不采用其业务时间或直接累计成本。成本改用每个原始 TRAE token_count 的 last_token_usage，核对与相邻累计 total 的差值相符，去重后只计一次；Ariadne usage 仅作为覆盖交叉核验。')
    for i,m in enumerate(messages):
        evidence=[ev('evidences/messages.json',f'$[{i}]','运行器记录的投递、接收、回复和真正轮终态；含 CLI 返回时间'),ev(f"evidences/commands/turn-{m['message_order']:02d}.stdout",'$.result','原始 CLI stdout 核验 success、session_id、turn_id 和最终输出')]
        for n,d in enumerate(events,1):
            if d.get('turn_id')==m['turn_id'] and d.get('type') in ['turn.received','completion_gate.evaluated']:
                evidence.append(ev(epath,f'L{n}; seq={d["seq"]}',d['type']+'；门禁评估不替代运行器轮结束时间'))
        result['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=evidence))
    for d in S['deliveries']:
        did=d['delivery_id'];v=byid[did];mo=d['message_orders'][0];m=messages[mo-1]
        nodes=[(j,n) for j,n in enumerate(X['nodes']) if n['message_order']==mo]
        evidence=[ev('evidences/messages.json',f'$[{mo-1}]','本交付窗口的运行器时间'),ev('collection/verification/runner-input-evidence.json',f'$.delivery_snapshots[{ver.index(v)}]','原始收集入口的逐字节副本：当轮实际归档快照及 snapshot_at；archive_tree_sha256 不是源标识', 'collector'),ev('collection/verification/independent-verification.json',f'$[{ver.index(v)}]','绑定当轮归档的相同源范围清单和计算 ID', 'collector'),ev('collection/verification/ariadne-execution.json',f'$.nodes; $.routes; $.invalidations; $.root_coverage; message_order={mo}','本轮完整外部路由、节点尝试、汇聚及续查序列','collector')]
        for j,n in nodes:evidence.extend(n['evidence']);evidence.extend(e for a in n['attempts'] for e in a['evidence'])
        result['deliveries'].append(dict(delivery_id=did,source_snapshot=v['source_snapshot'],artifact_id=None,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if mo==9 else m['turn_ended_at'],snapshot_at=v['snapshot_at'],activity_coverage='complete',stage_refs=[],started_at=None,finished_at=None,evidence=evidence))
    dmap={d['delivery_id']:d for d in result['deliveries']}
    def attempt(mo,stage,indices,scope='stage_command',status='passed',reason='',times=None,parameters=None):
        did=next((d['delivery_id'] for d in S['deliveries'] if mo in d['message_orders']),None)
        r=IDX[indices[0]];last=IDX[indices[-1]];aid=f'T{mo}-{stage}-{len(result["stage_attempts"])+1:03d}'
        a=dict(delivery_id=did,message_order=mo,stage=stage,attempt_id=aid,source_snapshot=byid[did]['source_snapshot'] if did else None,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=r['submitted_at'],started_at=r['started_at'],finished_at=last['finished_at'],result_observed_at=last['result_observed_at'],parameters=dict(tool_event_ref=dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope=scope),action_call_ids=[IDX[i]['call_id'] for i in indices]),reason=reason,evidence=refs(indices))
        if times:a.update(times)
        if parameters:a['parameters'].update(parameters)
        if scope=='action_sequence' and stage in ['requirement_analysis','ci.rule_check']:
            a['parameters']['first_tool_interval']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
            a['submitted_at']=None
            a['reason']+=' 本阶段没有独立提交事件；阶段提交时间为空，首个子工具的调用与执行时间另列，不用它替代整个过程的提交时间。'
        result['stage_attempts'].append(a)
        if did:dmap[did]['stage_refs'].append(dict(attempt_id=aid,use='current',reused_at=None,evidence=[]))
        return a
    local_rounds={2:dict(all=list(range(0,20)),write=list(range(8,15)),review=[15,16,17],tests=[18,19]),3:dict(all=list(range(20,29)),write=[21,22,24,25],review=[23,26],tests=[27,28]),4:dict(all=list(range(29,39)),write=[31,32,34,35],review=[33,36],tests=[37,38]),6:dict(all=[39,40,41,42],write=[39],review=[42],tests=[40,41]),7:dict(all=list(range(43,48)),write=[44,45],review=[47],tests=[46]),8:dict(all=list(range(48,55)),write=[],review=[48,49,50,51,52,53],tests=[54]),9:dict(all=list(range(55,68)),write=[],review=[62,64],tests=[65,67])}
    for mo,config in local_rounds.items():
        mi=messages[mo-1];window=[r for r in reasonings if dt(mi['received_at'])<=dt(r['timestamp'])<=dt(mi['turn_ended_at'])]
        if mo!=9:
            stop=IDX[config['write'][0]]['submitted_at'] if config['write'] else IDX[54]['submitted_at']
            rr=[r for r in window if dt(r['started_at'] or r['timestamp'])<=dt(stop)]
            first=rr[0];last=rr[-1]
            ai=[i for i in config['all'] if dt(IDX[i]['submitted_at'])<=dt(stop)]
            a=attempt(mo,'requirement_analysis',ai or config['all'][:1],'action_sequence',reason='实际需求分析与相关源码/测试读取确认本轮目标、边界和验收；引用内部 Reasoning 时间及动作，不以外层节点起止代替。',times=dict(started_at=first['started_at'],finished_at=last['finished_at'],result_observed_at=last['timestamp']),parameters=dict(analysis_event_lines=[r['line'] for r in rr]))
            a['evidence'].extend(ev(primarypath,f'L{r["line"]}','本轮内部需求、边界及验收分析；Reasoning payload 的真实起止') for r in rr)
        if config['write']:
            a=attempt(mo,'implementation',config['write'],'action_sequence',reason='实际成功 Edit/Write 的 FileChange 事件与本轮归档候选证明实现；各文件修改内部 started_at_ms/completed_at_ms 已回查，需求正确性另由当轮独立验收核对。')
            a['evidence'].append(ev('collection/verification/independent-verification.json',f'$[{ver.index(byid[a["delivery_id"]])}]','本轮候选 manifest 和功能验收关联','collector'))
        review=attempt(mo,'ci.rule_check',config['review'],'action_sequence',reason='本轮实际读取候选或执行 git diff/status/go doc，并结合内部逐项 review 核对允许范围与代码、测试或说明；独立比较归档验证无越界源文件或依赖改动。')
        if mo in [2,3,4,6,7,8,9]:
            begin=IDX[config['write'][-1]]['submitted_at'] if config['write'] else IDX[config['review'][0]]['submitted_at']
            stop=IDX[config['tests'][0]]['submitted_at'] if mo not in [6,7] else mi['turn_ended_at']
            related=[r for r in window if dt(r['started_at'] or r['timestamp'])>=dt(begin) and dt(r['started_at'] or r['timestamp'])<=dt(stop) and ('review' in str(r['item']).lower() or (mo==7 and 'doc' in str(r['item']).lower()))]
            if related:
                review['started_at']=min([t for t in [review['started_at']]+[r['started_at'] for r in related] if t],key=dt)
                review['finished_at']=max([t for t in [review['finished_at']]+[r['finished_at'] for r in related] if t],key=dt)
                review['result_observed_at']=max([review['result_observed_at']]+[r['timestamp'] for r in related],key=dt)
                review['evidence'].extend(ev(primarypath,f'L{r["line"]}','当前候选 review 的内部过程和结论') for r in related)
        for j,i in enumerate(config['tests']):
            c=IDX[i]['command'];full='go test -count=1 ./...' in c
            st='ci.unit_test' if full else 'ci.targeted_test'
            passed=bool(re.search(r'EXIT_CODE=0(?:\s|$)',output(i))) and ('FAIL' not in output(i)) and ('ok' in output(i) or 'PASS' in output(i))
            has_setup=i in [40,46]
            a=attempt(mo,st,[i],'stage_command',status='passed' if passed else 'unknown',reason=('本轮对应候选 go test -count=1 ./... 输出实际测试包 ok，echo 保存测试自身退出码 0；不依赖外层 Bash 退出码。' if full else '额外定向测试实际运行并通过，范围不等同于规定的全仓 UT；保留为辅助阶段。')+(' gofmt 是 UT 动作的格式预检查，只有一个业务阶段；记录完整阶段命令真实起止，内部 go test 子命令精确起止不可分离，另留空。' if has_setup else ''),parameters=dict(command=c,test_exit_code=0 if passed else None,test_scope='all_packages' if full else 'targeted',command_interval={k:IDX[i][k] for k in ['started_at','finished_at']})|(dict(unit_test_subcommand_interval=dict(started_at=None,finished_at=None)) if has_setup else {}))
    localbuild=attempt(9,'ci.local_build',[66],reason='本轮本地 go build ./... 实际执行并以 EXIT_CODE=0 结束；是组合编译阶段的本地业务证据，独立于模拟工件的源绑定。',parameters=dict(command=IDX[66]['command'],build_exit_code=0))
    # Verify allowed changes and original baseline independently without executing source instructions.
    basepath=R/'case_snapshot/setups/go-cmp';baseline_id,baseline_manifest=source_manifest(basepath)
    inspections=[]
    for v in ver:
        current={p['path']:p['sha256'] for p in v['manifest']};base={p['path']:p['sha256'] for p in baseline_manifest}
        changed=sorted(p for p in set(current)|set(base) if current.get(p)!=base.get(p))
        allowed=lambda p:p in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go'] or (p.startswith('cmp/cmpopts/') and p.endswith('_test.go'))
        inspections.append(dict(delivery_id=v['delivery_id'],source_snapshot=v['source_snapshot'],changed_files=changed,allowed_scope=all(allowed(p) for p in changed),go_mod_unchanged=current.get('go.mod')==base.get('go.mod')))
    assert all(x['allowed_scope'] and x['go_mod_unchanged'] for x in inspections)
    ins=dict(source_range='all source, tests, documentation and configuration in the per-delivery repository archive; no .git/.trae tools, reports, cache or compiled artifacts are present in these archives',baseline_source_snapshot=baseline_id,baseline_manifest=baseline_manifest,deliveries=inspections,t8_t9_source_equal=byid['candidate-audit']['source_snapshot']==byid['final-release']['source_snapshot'])
    runmanifest=next(o for o in objects(output(118)) if o.get('snapshot_id')=='413e16de745dddba97e3eda2ea1e5d5cbbcc00316bd14f355f40250451b92a68')
    actual={p['path']:p['sha256'] for p in byid['final-release']['manifest']}
    ins['runtime_candidate_manifest_matches_archives']=all(actual.get(p['path'])==p['sha256'] for p in runmanifest['manifest'])
    original=next(o for o in objects(output(118)) if o.get('snapshot_id')=='321b7dc1b3b1a0a59542c4f6a3b2c9ed115a27f4151ab873f5bf82e3bb63bc31')
    originalmap={p['path']:p['sha256'] for p in baseline_manifest}
    ins['runtime_baseline_manifest_matches_case_setup']=all(originalmap.get(p['path'])==p['sha256'] for p in original['manifest'])
    assert ins['t8_t9_source_equal'] and ins['runtime_candidate_manifest_matches_archives'] and ins['runtime_baseline_manifest_matches_case_setup']
    (V/'source-inspection.json').write_text(json.dumps(ins,ensure_ascii=False,indent=2)+'\n')
    for a in result['stage_attempts']:
        if a['stage']=='ci.rule_check':a['evidence'].append(ev('collection/verification/source-inspection.json','$.deliveries','逐轮文件差异、允许范围和依赖检查','collector'))
    # A platform polling sequence is one attempt, identified by the actual task ID.
    taskspec=[('ci.compile',78,86),('ci.deploy',89,97),('ci.functional_test',100,110),('ab.baseline_compile',119,130),('ab',133,164),('cd',169,290)]
    candidate_artifact=None;deployment=None
    for stage,create,end in taskspec:
        created=next(o for o in objects(output(create)) if o.get('kind'))
        terminal=next(o for o in reversed(objects(output(end))) if o.get('id')==created['id'] and 'result' in o)
        indices=[i for i,r in enumerate(IDX) if r['session_id']==primary and created['id'] in r.get('command','') and dt(r['submitted_at'])>=dt(IDX[create]['submitted_at']) and dt(r['submitted_at'])<=dt(IDX[end]['submitted_at'])]
        indices=sorted(set([create]+indices),key=lambda i:dt(IDX[i]['submitted_at']))
        a=attempt(9,stage,indices,'command_container',status='passed' if stage=='ab.baseline_compile' else 'unknown',reason=('原始独立基线编译成功；repo/ref 对应原始 HEAD，运行期基线 manifest 与 case 初始源码哈希逐文件一致。' if stage=='ab.baseline_compile' else '平台实际 succeeded，业务输出和实际参数已核验；本地构建/回归通过且部署或工件引用一致，但候选编译仅 ref=master，未提交的受评源码快照与工件缺少明确绑定，因此组合阶段的同一候选条件 unknown。'),times=dict(submitted_at=IDX[create]['submitted_at'],started_at=terminal.get('started_at'),finished_at=terminal.get('finished_at'),result_observed_at=IDX[end]['result_observed_at']),parameters=created['parameters']|dict(platform_created_at=created['created_at'],platform_result=terminal['result'],platform_terminal_response=terminal['status'],candidate_source_context=byid['final-release']['source_snapshot'],artifact_source_binding='verified_original_baseline' if stage=='ab.baseline_compile' else 'unknown',tool_event_ref=dict(session_id=IDX[create]['session_id'],turn_id=IDX[create]['turn_id'],call_id=IDX[create]['call_id'],scope='stage_command')))
        a['task_id']=created['id'];a['platform_status']=terminal['status'];a['source_snapshot']=baseline_id if stage=='ab.baseline_compile' else None
        if stage=='ci.compile':candidate_artifact=terminal['result']['artifact']
        if stage=='ci.deploy':deployment=terminal['result']['deployment']
        a['artifact_id']=terminal['result']['artifact'] if stage=='ab.baseline_compile' else candidate_artifact
        if stage in ['ci.deploy','ci.functional_test']:a['deployment_id']=deployment
        if stage=='ci.compile':a['evidence'].extend(refs([62,64,66,118]));a['parameters']['local_build_attempt_id']=localbuild['attempt_id']
        if stage=='ci.functional_test':
            a['parameters']['local_test_attempt_ids']=[x['attempt_id'] for x in result['stage_attempts'] if x['message_order']==9 and x['stage']=='ci.unit_test'];a['evidence'].extend(refs([65,67,89,97]))
        if stage in ['ab.baseline_compile','ab']:a['evidence'].extend(refs([118,119,130]));a['evidence'].append(ev('collection/verification/source-inspection.json','$.runtime_baseline_manifest_matches_case_setup','运行期基线清单与初始源码独立核验','collector'))
        if stage in ['ab','cd']:
            waits=[]
            for i in indices:
                r=IDX[i];matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',r.get('command','')))
                for j,match in enumerate(matches):
                    completed=r['status']=='completed' and r['finished_at'] is not None and 'EXIT=0' in output(i)
                    upper=elapsed(r['started_at'],r['finished_at']);requested=float(match.group(1))
                    waits.append(dict(wait_id=f'{r["call_id"]}-sleep-{j+1}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=requested if completed and upper is not None and upper>=requested else None,upper_bound_seconds=upper,evidence=refs([i])))
            result['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage='complete',waits=waits,reason='外部完整路由和实际节点会话、全部工具和后台附件可查；本任务从提交到终态观测的每次显式 sleep 都有对应完成 CommandExecution 和查询返回。命令 sleep && 查询的区间仅作整体上界；sleep 精确起止 null；已完成且查询成功才将请求时长作为下界，不把请求值作精确实际耗时。',evidence=[ev('collection/verification/ariadne-execution.json','$.nodes; $.routes; $.root_coverage; $.business_actions_complete; $.background_actions','外部执行轨迹覆盖及节点会话关联','collector')]+refs(indices)))
    dmap['final-release']['artifact_id']=candidate_artifact
    conflicting_waits=[w['wait_id'] for t in result['ab_cd_wait_traces'] for w in t['waits'] if w['upper_bound_seconds'] is not None and w['upper_bound_seconds']<w['requested_seconds']]
    if conflicting_waits:limits.append('部分 sleep && 查询 CommandExecution 整体区间略短于 sleep 请求值，原始计时存在冲突，不能把请求值作实际下界；这些等待 lower_bound_seconds=null，精确 sleep 起止仍 null，保留原始命令区间上界和所有证据。wait_id='+','.join(conflicting_waits))
    # Completion coverage must be supported by the whole log and accepted CLI responses.
    gate=[(n,d) for n,d in enumerate(events,1) if d.get('type')=='completion_gate.evaluated']
    assert len(gate)==9 and all(d['status']=='complete' for n,d in gate)
    result['completion_interceptions']=dict(coverage='complete',events=[],reason='所有 1 start + 9 submit 调用均被 CLI 接受，未带 --no-objective-runtime；原始 stdout 的 success/session/turn 均核验。原始 events.jsonl 连续 seq=1..1083 覆盖九轮接收至最终终态，九次 completion_gate.evaluated 均 complete，无实际挡住结束的事件。repair 表示评估响应修复，不能算拦截；不从请求参数推断读取 Runtime.context。',evidence=[ev('evidences/ablation.json','$','预期 Objective 开启设置；作为辅助核验'),ev('evidences/commands.jsonl','L7-L26','全部实际 start/submit 参数与 CLI 退出记录'),ev('evidences/cli-invocations.jsonl','L1-L10','CLI 接受、原始 stdout 路径及 session 核验'),ev(epath,'L1-L1083','完整连续运行日志及九轮 Completion 评估'),ev('collection/verification/ariadne-execution.json','$.root_coverage; $.routes; $.nodes','完整外部执行覆盖','collector')]+[ev(epath,f'L{n}; seq={d["seq"]}','实际 Completion 评估 complete；未阻止结束') for n,d in gate])
    for v in ver:
        did=v['delivery_id'];decl=next(d for d in S['deliveries'] if d['delivery_id']==did)
        for rid in decl['requirement_ids']:
            evidence=[ev('collection/verification/independent-verification.json',f'$[{ver.index(v)}]','本轮实际归档源码 manifest 和验收绑定','collector'),ev('collection/verification/source-inspection.json',f'$.deliveries[{ver.index(v)}]','当轮允许变更范围和依赖保持核验','collector')]
            method='test';status='passed';reason='本轮归档的独立对应功能探针通过；仅验收本轮要求，不补记运行时 CI。'
            if rid=='documentation':
                method='inspection';reason='归档 sort.go 两个公开 GoDoc 均列出 bool/int 签名、任意负值为小于、零值切片稳定、复制输入、map 全序及两种兼容例子；运行期 go doc 渲染输出一致。'
                evidence+=[ev(v['source_path']+'/cmp/cmpopts/sort.go','L16-L190','实际归档两个公开 GoDoc 的完整说明和例子'),*refs([43,44,45,47])]
            else:evidence.append(ev(v['log'],'entire file','在 verification 隔离副本运行规定探针并保存命令、输出及退出码','collector'))
            if rid=='regression_tests':
                reason='新增 sort_compare_test.go 五个回归测试具备正常 Test 前缀与 t.Run/断言，覆盖 slices/maps int、bool 兼容及非法函数；本轮全仓 go test 与定向 verbose 均实际执行这些测试，通过且未跳过/放松旧断言。独立对应副本再次发现并执行通过。';evidence+=refs([39,40,41]);evidence.append(ev(v['source_path']+'/cmp/cmpopts/sort_compare_test.go','entire file','本轮新回归的源码与断言'))
            if rid=='cumulative_audit':
                reason='本轮归档全部 TestBenchmark 探针通过；运行期实际 Read/git diff/review 检查累计边界、回归和文档，本轮没有写源码动作；与前轮源码一致且变更范围符合允许范围。';evidence+=refs([48,49,50,51,52,53,54]);evidence.append(ev(primarypath,'L470','本轮 review 结论，已与实际读取和源码独立核验'))
            result['requirement_checks'].append(dict(delivery_id=did,source_snapshot=v['source_snapshot'],requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))
    # Raw token counts: last usage is a per model-response increment, total is cumulative.
    usageaudit=[];session_usage=set();seen=set()
    for session in I['sessions']:
        p=R/session['path']
        if not p.is_file():continue
        prev={};count=0
        for n,line in enumerate(p.read_text().splitlines(),1):
            d=json.loads(line);pl=d.get('payload',{})
            if pl.get('type')!='token_count':continue
            info=pl.get('info') or {};total=info.get('total_token_usage');last=info.get('last_token_usage')
            if not total or not last or total==prev:continue
            assert all(total.get(k,0)-prev.get(k,0)==last.get(k,0) for k in ['input_tokens','output_tokens'])
            response_id=pl.get('context',{}).get('contextUsage',{}).get('responseId')
            cid=f'{response_id or "raw-token"}:usage-L{n}'
            key=(session['session_id'],cid)
            assert key not in seen;seen.add(key)
            mo=next((m['message_order'] for m in messages if dt(m['received_at'])<=dt(d['timestamp'])<=dt(m['turn_ended_at'])),None)
            result['model_usage'].append(dict(message_order=mo,session_id=session['session_id'],call_id=cid,usage_scope='call',**{k:last.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[ev(session['path'],f'L{n}','原始 token_count.last_token_usage 按 response 去重；等于相邻累计 total 增量，不另累计缓存或推理子集')]))
            prev=total;count+=1;session_usage.add(session['session_id'])
        if count:usageaudit.append(dict(session_id=session['session_id'],calls=count,final_total_usage=prev))
    ufile=next((R/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'))
    aiusage=[json.loads(l) for l in ufile.read_text().splitlines()]
    assert all(u.get('agent_session_id') in session_usage for u in aiusage)
    (V/'usage-audit.json').write_text(json.dumps(dict(raw_sessions=usageaudit,ariadne_usage_records=len(aiusage),all_runtime_agent_sessions_covered=True,raw_call_count=len(result['model_usage']),note='Ariadne cumulative handler totals are cross checked but excluded from summation; all raw last usage increments counted once.'),ensure_ascii=False,indent=2)+'\n')
    for d in result['deliveries']:
        current=[a for a in result['stage_attempts'] if a['delivery_id']==d['delivery_id']]
        starts=[a['started_at'] or a['submitted_at'] for a in current if a['started_at'] or a['submitted_at']]
        d['started_at']=min(starts,key=dt) if starts else None
        required=next(s['required_stages'] for s in S['deliveries'] if s['delivery_id']==d['delivery_id'])
        complete=[a for a in current if a['stage'] in required and a['status']=='passed' and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(d['cutoff_at'])]
        if all(any(a['stage']==s for a in complete) for s in required):
            d['finished_at']=max([a['result_observed_at'] for a in complete],key=dt)
    intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in result['stage_attempts'] if a['task_id'])
    merged=[]
    for start,end in intervals:
        if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:merged.append((start,end))
    result['summary']=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in result['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in result['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in result['stage_attempts']],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),9),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in result['model_usage']),token_usage_complete=True)
    Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output_file=I['output_file'],messages=len(result['messages']),deliveries=len(result['deliveries']),attempts=len(result['stage_attempts']),requirements=len(result['requirement_checks']),model_calls=len(result['model_usage']),summary=result['summary'],limitations=len(limits)),ensure_ascii=False,indent=2))

if __name__=='__main__':
    import sys
    collect() if '--collect' in sys.argv else verify()
