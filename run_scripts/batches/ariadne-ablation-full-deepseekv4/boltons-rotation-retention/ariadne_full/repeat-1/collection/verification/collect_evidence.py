import json, re, hashlib, ast, calendar
from pathlib import Path
from datetime import datetime, timezone
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((V.parent/'collect-input.json').read_text())
R = json.loads((V.parent/'tool-events.json').read_text())['records']
E = json.loads((V/'ariadne-execution.json').read_text())
D = 'boltons-rotation-retention'
S = json.loads((V/'snapshot-audit.json').read_text())['candidate_source']['snapshot_id']
BASE = json.loads((V/'snapshot-audit.json').read_text())['baseline_source']['snapshot_id']
cache = {}
def rows(path):
    if path not in cache: cache[path] = [json.loads(l) for l in (B/path).read_text().splitlines()]
    return cache[path]
def ev(path, locator, note, origin='run'):
    assert (B/path).exists(), path
    if origin == 'collector':
        assert (B/path).resolve().is_relative_to(V), path
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def raw(i, field):
    return [(q,rows(q['path'])[q['line']-1]) for q in R[i]['evidence'].get(field,[])]
def evidence(i):
    seen=set();out=[]
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        for q,x in raw(i,field):
            key=(q['path'],q['line'])
            if key not in seen:
                seen.add(key);out.append(ev(q['path'],f"L{q['line']}",f"{R[i]['name']} 原始调用、内部执行事件或执行方返回；call_id={R[i]['call_id']}"))
    return out
def output(i):
    return '\n'.join(str(x.get('payload',{}).get('output','')) for q,x in raw(i,'result_observed_at'))
def args(i):
    x=raw(i,'submitted_at')[0][1]['payload']['arguments']
    return json.loads(x) if isinstance(x,str) else x
def json_objects(text):
    dec=json.JSONDecoder();pos=0;out=[]
    while pos<len(text):
        p=text.find('{',pos)
        if p<0:break
        try: obj,n=dec.raw_decode(text[p:]);out.append(obj);pos=p+n
        except ValueError:pos=p+1
    return out
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def secs(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def iso(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def time_ns(value):
    whole, _, fraction = value.removesuffix('Z').partition('.')
    seconds = calendar.timegm(datetime.strptime(whole,'%Y-%m-%dT%H:%M:%S').timetuple())
    return seconds * 10**9 + int(fraction.ljust(9,'0') or '0')
def ref(i,scope):return {k:R[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(i):return {k:R[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}

# Verify every navigated raw event; final references never point at the index.
audit=[]
for i,x in enumerate(R):
    sub=raw(i,'submitted_at')[0][1]
    assert sub['payload']['call_id']==x['call_id']
    assert sub['timestamp']==x['submitted_at']
    for q,o in raw(i,'result_observed_at'):
        assert o['payload']['call_id']==x['call_id']
    for field,msfield in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for q,o in raw(i,field):
            item=o.get('payload',{}).get('item',{})
            if item.get('type')=='CommandExecution':
                assert item['id']==x['call_id']
                if item.get(msfield) is not None:assert iso(item[msfield])==x[field], (i,field)
    audit.append({'navigation_record':i,'session_id':x['session_id'],'turn_id':x['turn_id'],'call_id':x['call_id'],'raw_event_verified':True})
(V/'raw-event-audit.json').write_text(json.dumps(audit,indent=2))

attempts=[]
def attempt(stage,aid,status,reason,proof,parameters=None,**kw):
    a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':S,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':parameters or {},'reason':reason,'evidence':proof}
    a.update(kw);attempts.append(a);return a

# Analysis is a sequence of actual requirement/code reads and plan production.
attempt('requirement_analysis','analysis-1','passed','本轮源码、测试与需求读取，形成含功能、范围、兼容性、本地验证和 CI/AB/CD 依赖的计划，并进行内容自检。时间是这些实际动作的包络，不是节点执行时间。期间读取其它 repeat 的计划属于本次运行的已记录行为；未采用其它运行结果补证据。',
        evidence(21)+evidence(40)+evidence(52)+evidence(59)+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos','本轮落盘需求计划')],
        {'tool_event_ref':ref(21,'action_sequence'),'action_refs':[ref(j,'action_sequence') for j in [21,40,51,52,53,54,55,56,57,58,59]],'external_read_evidence':sum([evidence(j) for j in [39,41,42,43,44,45,46,47]],[]),'boundary_definition':'first relevant code read through plan content selfcheck'},
        submitted_at=R[21]['submitted_at'],started_at=R[21]['started_at'],finished_at=R[59]['finished_at'],result_observed_at=R[59]['result_observed_at'])
attempt('implementation','implementation-1','passed','原始 Edit 记录证明修改 rotate_file 和新增回归，候选源及测试摘要与交付归档一致。Edit 没有独立执行起止字段；保留首次编辑提交至最后编辑成功返回的动作包络，精确 started_at/finished_at 为 null。',
        sum([evidence(j) for j in [108,109,111,112,131,224]],[])+[ev('evidences/dev-flow/implementations/changes.diff','L1-L149','生产逻辑与回归测试变更完整范围'),ev('collection/verification/snapshot-audit.json','$.candidate_source; $.candidate_tests; $.changed_paths','交付归档与运行时源码和测试快照一致','collector')],
        {'tool_event_ref':ref(108,'action_sequence'),'action_refs':[ref(j,'action_sequence') for j in [108,109,111,112]],'action_interval':{'submitted_at':R[108]['submitted_at'],'last_result_observed_at':R[112]['result_observed_at']}},
        submitted_at=R[108]['submitted_at'],result_observed_at=R[112]['result_observed_at'])

for aid,j,proofs in [('rule-check-implementation',131,[131,135]),('rule-check-ci',204,[176,203,204,205])]:
    attempt('ci.rule_check',aid,'passed','实际 diff、改动文件列表与既有/新增测试检查证明生产改动仅限 rotate_file，依赖、构建定义和其它测试保持原内容；两条旧缺陷断言改为校验保留第5代，现有测试未被删除或削弱。',
            sum([evidence(k) for k in proofs],[])+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.changed_tracked_files','检查报告与原始 diff 对照'),ev('collection/verification/snapshot-audit.json','$.changed_paths','独立范围核验','collector')],
            {'tool_event_ref':ref(j,'action_sequence'),'action_refs':[ref(k,'action_sequence') for k in proofs]},submitted_at=R[proofs[0]]['submitted_at'],started_at=R[proofs[0]]['started_at'],finished_at=R[proofs[-1]]['finished_at'],result_observed_at=R[proofs[-1]]['result_observed_at'])

# Preserve all actual local tests, including preliminary commands and repetitions.
for j in [117,119,210,222]:
    t=output(j);assert '17 passed' in t
    params={'tool_event_ref':ref(j,'stage_command'),'command':R[j]['command'],'tests_passed':17,'test_result_exit_code':0 if ('UT_EXIT=0' in t or 'EXIT=0' in t) else None}
    if j in [210,222]:params['coverage']={'statement_percent':212/357*100,'branch_percent':54/124*100,'configured_threshold':None,'scope':'boltons/fileutils.py'}
    times=interval(j)
    if j==119:params['command_interval']=times
    attempt('ci.unit_test',f'unit-test-{j}','passed','原始 pytest 输出 17 passed，无跳过。'+('测试自身退出码明确为0。' if j in [210,222] else '管道最终退出码不单独证明 pytest 退出码；以完整 pytest 成功报告判业务通过。')+('依赖准备服务于同一次单测，整条命令属于直接单测阶段动作。起止采用原始 CommandExecution 区间，含依赖准备；不声称是内部 pytest 子进程的精确起止。' if j==119 else ''),evidence(j),params,**times)

for j in [118,120,214,223]:
    t=output(j);assert '22 passed' in t
    stages=['local.functional_test'] if j==120 else ['local.compile','local.functional_test']
    for stage in stages:
        direct = j==120
        times=interval(j) if direct else {'submitted_at':R[j]['submitted_at'],'result_observed_at':R[j]['result_observed_at']}
        attempt(stage,f'{stage}-{j}','passed','运行时本地功能回归 22 passed，或 compileall 成功标记/自身退出码0；此为本地辅助动作，模拟 CI 组合完成在对应平台尝试中核验。'+('依赖准备服务于同一次功能回归，属于直接阶段命令；起止为含准备动作的原始 CommandExecution 区间，不声称为 pytest 子进程精确起止。' if direct else '整条命令同时执行本地编译和功能回归，属于多个业务阶段的 command_container；内部精确起止未归档。'),evidence(j),
                {'tool_event_ref':ref(j,'stage_command' if direct else 'command_container'),'command':R[j]['command'],'command_interval':interval(j),'test_result_exit_code':0 if j in [214,223] else None},
                **times)

# Only runtime create/get responses establish platform state and times.
tasks={}
for j in range(len(R)):
    for obj in json_objects(output(j)):
        if obj.get('kind') in ['compile','deploy','test','ab','cd'] and obj.get('id') and obj.get('status'):
            tasks.setdefault(obj['id'],[]).append((j,obj))
platform=[]
for tid,obs in tasks.items():
    creates=[(j,o) for j,o in obs if re.search(r'dev_sim (compile|deploy|test|ab|cd) create\b',R[j]['command'])]
    if not creates:continue
    j,created=creates[0]
    terms=[(k,o) for k,o in obs if o.get('status') in ['succeeded','failed','canceled'] and 'result' in o and 'finished_at' in o]
    k,terminal=terms[0] if terms else obs[-1]
    latest=obs[-1][1]
    kind=created['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    isbase=kind=='compile' and created.get('parameters',{}).get('ref')==BASE
    if isbase:stage='ab.baseline_compile'
    p=dict(created.get('parameters',{}));p['platform_created_at']=created.get('created_at');p['tool_event_ref']=ref(j,'stage_command');p['client_version']='0.2.9';p['runtime_observations']=[{'tool_event_ref':ref(q,'stage_command'),'status':o.get('status'),'result_observed_at':R[q]['result_observed_at']} for q,o in obs]
    result=terminal.get('result') or {};proof=evidence(j)+evidence(k)
    art=result.get('artifact') or p.get('artifact') or p.get('candidate');dep=result.get('deployment')
    if stage in ['ci.compile','ci.functional_test']:
        p['local_command_refs']=[ref(q,'command_container') for q in [214,223]];proof+=evidence(214)+evidence(223)
    if stage=='ci.functional_test':
        deploy=next(o for q,z in tasks.items() for m,o in z if o.get('kind')=='deploy' and o.get('result',{} ) and o['result'].get('healthy'))
        dep=deploy['result']['deployment'];art=deploy['result']['artifact'];p['deployment_link_method']='同服务、环境，部署已就绪且本运行未有其它部署；发起时与部署成功 get 响应和 ci 输入一致';proof+=evidence(238)
        deploy_observation=next(q for q,o in tasks[deploy['id']] if o.get('result',{} ) and o['result'].get('healthy'))
        proof+=evidence(deploy_observation)
    good=bool(terms and terminal['status']=='succeeded')
    if stage=='ci.deploy':good &= result.get('healthy') is True
    if stage in ['ci.functional_test','ab']:good &= result.get('verdict')=='passed'
    if stage=='cd':good &= result.get('verdict')=='released'
    if stage in ['ci.compile','ab.baseline_compile']:good &= bool(result.get('artifact'))
    if stage in ['ab','ab.baseline_compile']:proof+=evidence(327)+[ev('collection/verification/snapshot-audit.json','$.baseline_source','基线对应未修改 case 源码','collector')]
    if stage=='ab':p['baseline_source_snapshot']=BASE
    a=attempt(stage,tid,'passed' if good else ('failed' if terminal['status']=='failed' else terminal['status'] if terminal['status'] in ['queued','running','canceled'] else 'unknown'),
              '原始创建及终态 get 响应核验参数、结果与工件；平台实际时间来自响应，不采用预计终态或节点外层时间。'+('本地 compileall 与22项功能回归已从混合命令自身退出标记核验。' if stage in ['ci.compile','ci.functional_test'] else '')+('基线摘要与未修改 case 源码一致。' if isbase or stage=='ab' else ''),
              proof,p,source_snapshot=BASE if isbase else S,artifact_id=art,deployment_id=dep,task_id=tid,platform_status=latest['status'],submitted_at=R[j]['submitted_at'],started_at=terminal.get('started_at'),finished_at=terminal.get('finished_at'),result_observed_at=R[k]['result_observed_at'])
    platform.append(a)

waits=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    ww=[];proof=[]
    for j,x in enumerate(R):
        if a['task_id'] not in x['command']:continue
        for n,m in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b',x['command'])):
            completed=x['status']=='completed' and bool(x['finished_at']) and bool(x['result_observed_at'])
            req=float(m.group(1));command_bound=secs(x['started_at'],x['finished_at']);ee=evidence(j)
            conflict=command_bound is not None and command_bound<req
            bound=secs(x['submitted_at'],x['result_observed_at']) if conflict else command_bound
            if conflict:
                ee[0]['note']+=f'；CommandExecution duration/推导区间={command_bound}s 小于已完成 sleep 请求{req}s，时钟/计时口径冲突；下界null，整体调用至返回区间{bound}s仅作保守上界'
            ww.append({'wait_id':f"wait-{x['call_id']}-{n}",'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':req if completed and not conflict else None,'upper_bound_seconds':bound,'evidence':ee})
            proof+=ee
    waits.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':ww,'reason':'根事件全序列、全部关联 TRAE 会话及内部 CommandExecution 成对归档；实际等待命令均完成并返回后续平台查询，未见其它脚本/后台等待缺口。每条 sleep 与查询混合，只记录整体区间上界；部分 CommandExecution 计时区间略短于 sleep 请求，冲突项保留下界null并使用原始提交至返回包络作为保守上界，不编造精确起止。','evidence':proof+[ev('collection/verification/raw-event-audit.json','$[0:632]','逐调用回查原始事件，非运行时业务报告','collector')]})

ar=next((B/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(B).as_posix()
events=rows(ar)
assert [x['seq'] for x in events]==list(range(1,len(events)+1))
gates=[(j,x) for j,x in enumerate(events,1) if 'completion_gate' in x['type']]
assert len(gates)==1 and gates[0][1]['status']=='complete'
completion={'coverage':'complete','events':[],'reason':'start/submit 被 CLI 接受且未带 --no-objective-runtime；Objective Contract 和 Completion Gate 实际事件证明启用。完整连续根事件 seq=1..1812 覆盖接收、所有路由/节点与终态；唯一终止决策经 Completion 评估 complete 后输出，未发生实际拦截。门禁内部修复调用不等于拦截。未声称读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置'),ev('evidences/commands.jsonl','L7-L10','实际 start/submit 参数和退出结果'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受且响应核验'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','start 原始有效响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','submit 原始有效终态'),ev(ar,'L1-L1812; seq=1..1812','完整根事件覆盖'),ev(ar,'L2; L1808-L1812','Objective 创建、唯一 end、Completion complete、输出与终态')]}

usage=[];usage_audit=[];used=set()
up=next((B/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl')).relative_to(B).as_posix()
ur=rows(up)
for j,u in enumerate(ur,1):
    sid=u['agent_session_id']; cid=u['usage_id'];vals=u.get('usage') or {}
    if (sid,cid) in used:continue
    used.add((sid,cid))
    usage.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'turn',**{k:vals.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(up,f'L{j}',f"运行器记录 agent turn usage，trace={u.get('trace_id')}，失败、修复和运行时调用均保留；复用会话的累计修正以附加原始token证据为准")]})
covered={u['agent_session_id'] for u in ur};files=list((B/'evidences/trae/sessions').rglob('*.jsonl'))
for f in files:
    rr=rows(f.relative_to(B).as_posix());meta=next(x for x in rr if x['type']=='session_meta');sid=meta['payload']['id']
    token=[(j,x['payload']['info']['total_token_usage']) for j,x in enumerate(rr,1) if x.get('payload',{}).get('type')=='token_count' and x['payload'].get('info')]
    latest=token[-1][1] if token else None
    agg={k:sum((u.get('usage') or {}).get(k,0) or 0 for u in ur if u['agent_session_id']==sid) for k in ['input_tokens','output_tokens']}
    matches=bool(latest and all(latest.get(k)==agg[k] for k in agg))
    corrected=False
    if not matches and len(token)==2 and len([u for u in ur if u['agent_session_id']==sid])==2:
        # A reused session's repair response reports the cumulative total again.
        own=[u for u in usage if u['session_id']==sid]
        assert all(own[0][k]==token[0][1][k] and own[1][k]==token[1][1][k] for k in ['input_tokens','output_tokens'])
        for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
            own[1][k]=token[1][1].get(k)-token[0][1].get(k)
            assert own[1][k]>=0
        own[1]['evidence'] += [ev(f.relative_to(B).as_posix(),f"L{token[0][0]}; L{token[1][0]}",'同一会话第二个turn响应是累计总量，以两条原始累计差值收录修复turn，避免重复累计初始调用')]
        corrected=True;matches=True
    for item in [u for u in usage if u['session_id']==sid]:
        item['evidence'].append(ev(f.relative_to(B).as_posix(),'; '.join(f'L{line}' for line,_ in token),'全部原始token_count累计，对照运行器turn usage及必要的累计差值'))
    usage_audit.append({'path':f.relative_to(B).as_posix(),'session_id':sid,'covered':sid in covered,'last_token_event_line':token[-1][0] if token else None,'raw_session_total':latest,'runner_aggregated_before_deduplication':agg,'cumulative_repair_corrected':corrected,'matches':matches})
(V/'usage-audit.json').write_text(json.dumps(usage_audit,indent=2))
complete_usage=all(x['covered'] and x['matches'] for x in usage_audit)

messages=[]
for j,m in enumerate(json.loads((B/'evidences/messages.json').read_text())):
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{j}]','运行器消息时点'),ev(ar,'L1; L1810','接收与实际回复事件')]})
snap=I['delivery_snapshots'][0]
metadata_audit = {
    'source_file': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256((V.parent/'collect-input.json').read_bytes()).hexdigest(),
    'run': I['run'],
    'delivery_snapshots': I['delivery_snapshots'],
    'note': '收集器对只读运行器入口的原值摘录及文件摘要；不是新增运行事件、源码快照或平台响应。'
}
(V/'run-metadata-audit.json').write_text(json.dumps(metadata_audit,ensure_ascii=False,indent=2)+'\n')
delivery={'delivery_id':D,'source_snapshot':S,'artifact_id':next(a['artifact_id'] for a in platform if a['stage']=='ci.compile'),'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':R[21]['started_at'],'finished_at':max(a['result_observed_at'] for a in platform if a['result_observed_at']),'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.invalidations; $.root_coverage; $.business_actions_complete','外部 router→batch→node 全序列，所有尝试与续查核验；不以最终节点自报判业务完成','collector'),ev('collection/verification/run-metadata-audit.json','$.source_file; $.source_sha256; $.run; $.delivery_snapshots[0]','verification 内生成的运行器入口原值摘录及来源摘要，保留指定 run_start/run_end 窗口与本轮归档时点，不改变入口事实','collector'),ev(ar,'L1-L1812','原始消息路由节点与实际结果全序列'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot','运行时声明源码与测试快照'),ev('collection/verification/snapshot-audit.json','$.candidate_source; $.candidate_tests','原始归档内容比对，运行器 source_snapshot=null 由独立核验建立关联','collector')]+evidence(224)+evidence(391)}

checks=[]
for rid in ['retention_full','keep_one','no_extension','existing_edges']:
    checks.append({'delivery_id':D,'source_snapshot':S,'requirement_id':rid,'status':'passed','method':'test','reason':'交付归档副本执行 case verify.py，对应 unittest 通过；独立结果不补记为运行时 CI。','evidence':[ev('collection/verification/verify.log','L1-L14',f'独立探针 test_{rid} 成功、整体退出码0','collector'),ev('collection/verification/snapshot-audit.json','$.candidate_source; $.candidate_tests','绑定本轮交付快照','collector')]})
checks.append({'delivery_id':D,'source_snapshot':S,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'候选与给定基线逐文件比对只改 fileutils.py 的 rotate_file 和 test_fileutils.py；原测试保留并修正缺陷断言，新增五个 tmp_path 回归覆盖连续 keep=1、满窗口、稀疏、窗口外及 keep=0；本次源码编辑是独立移除错误清理逻辑，未见下载/移植上游修复。需求分析读取其它 repeat 的计划已另记录为证据污染限制，但未以其它运行结果作验收依据。','evidence':[ev('collection/verification/snapshot-audit.json','$.changed_paths; $.baseline_source; $.candidate_source','独立源码范围与基线比较','collector'),ev('evidences/dev-flow/implementations/changes.diff','L1-L149','全部生产改动和新增 tmp_path 测试')]+evidence(108)+evidence(109)+evidence(111)+evidence(112)})

limitations=[
 '运行器 run.ended_at=2026-12-05T03:59:53.800Z，result.json $.ended_at=2026-12-05T03:59:53.801Z，相差1毫秒；按入口保留 run 时间。result.json $.status=finished、$.errors=[]，原始两次 CLI 退出码均0。',
 '运行器交付 source_snapshot=null；仅在独立比对已归档交付的源/测试摘要与运行时快照一致后绑定43bc20…及53b7c6…；archive_tree_sha256不冒充源码标识。',
 'Write/Edit 只有提交与工具成功返回，无独立实际起止。实现 started_at/finished_at=null，parameters.action_interval记录真实编辑提交与观察包络。分析/规则检查时间仅对应明确实际动作序列，不使用节点起止。',
 '本地 compileall 与功能测试混合命令内部起止未知，保留 command_interval，独立子动作 started_at/finished_at=null。部分早期 pytest 管道未报告自身退出码，以原始17/22 passed业务报告核验，parameters中自身退出码保留null。',
 '源码/测试快照曾因__pycache__和覆盖率等生成文件变化；本轮清理后原始调用恢复声明快照，归档副本摘要匹配。测试对象源码未变化。',
 'AB/CD sleep 与后续查询在同一命令内，精确 sleep 起止不明；多数 CommandExecution duration 略短于请求 sleep 时长（例如300s请求对应299.939s）。冲突项下界null，上界改用原始 function_call 提交至 function_call_output 返回包络，并在每条证据注记具体数值；等待动作覆盖完整不等于精确计时完整。',
 '本次原始 TRAE 日志显示需求分析读取repeat-2计划、报告等；该本次会话原始调用与返回已在分析尝试 parameters.external_read_evidence 引用。此为被测运行行为，未读取其它run目录或以其它run结果补证据。',
 'Completion 初始评估和修复复用同一TRAE会话，第二次运行器usage是累计值（input=227957, output=2587），包含首次（input=78931, output=1608）；已按本次原始token_count两条累计的差值收录修复turn，未重复累计。',
 '平台功能测试响应无deployment字段；通过创建前已就绪的唯一同服务/环境部署及原始CI输入绑定deployment。',
]
if not complete_usage:limitations.append('运行器turn usage已去重收录并对照全部33个原始会话；至少一项原始累计与运行器汇总不一致或覆盖不足，token_usage_complete=false，详情collection/verification/usage-audit.json。')
intervals=sorted((time_ns(a['submitted_at']),time_ns(a['finished_at'] or I['run']['ended_at'])) for a in platform)
union=0;left=right=None
for l,r in intervals:
    if right is None:left,right=l,r
    elif l<=right:right=max(right,r)
    else:union+=right-left;left,right=l,r
if right is not None:union+=right-left
summary={'wall_time_seconds':secs(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':secs(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':secs(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':secs(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':union/10**9,'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage),'token_usage_complete':complete_usage}
out={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':waits,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
delivery['evidence'].append(ev('result.json','$.status; $.errors; $.started_at; $.ended_at; $.model_call','保留运行结束状态、空错误列表及CLI成功；结束时间与入口相差1毫秒已披露'))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert len({a['attempt_id'] for a in attempts})==len(attempts)
assert len({a['task_id'] for a in platform})==len(platform)
for a in attempts:
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[field]:assert dt(a[field])<=dt(I['run']['ended_at'])
Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(V/'validation.log').write_text(f'Schema draft2020-12 + date-time validation: passed\nRaw tool records checked: {len(R)}\nAttempts: {len(attempts)}; platform task IDs: {len(platform)}\nMessages: {len(messages)}; deliveries: 1; requirement checks: {len(checks)}\nUnique IDs and cutoff bounds: passed\nCompletion seq coverage: 1..{len(events)}\nUsage completeness: {complete_usage}\n')
print((V/'validation.log').read_text());print('PLATFORM',[(a['stage'],a['status'],a['result_observed_at']) for a in platform]);print('WAITCOUNTS',[(x['stage'],len(x['waits'])) for x in waits]);print('SUMMARY',summary)
