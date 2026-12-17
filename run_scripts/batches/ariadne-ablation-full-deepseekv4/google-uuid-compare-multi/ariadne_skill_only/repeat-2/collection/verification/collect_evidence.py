from evidence_helpers import *
from collections import Counter
import sys
sys.path.insert(0,str(V/'vendor'))
import jsonschema

ACCEPTANCE = json.loads((V/'acceptance/results.json').read_text())
DELIVERY_BY_MESSAGE = {d['message_orders'][0]:d['delivery_id'] for d in SCORING['deliveries']}
RAW_PATH = RECORDS[0]['evidence']['submitted_at'][0]['path']
LIMITATIONS = []
STAGES = []
RAW_EVENTS = [json.loads(l) for l in (ARIADNE/'events.jsonl').read_text().splitlines()]
ARIADNE_PATH = str((ARIADNE/'events.jsonl').relative_to(B))
SOURCE = {d:x['source_snapshot'] for d,x in ACCEPTANCE.items()}

def collector_ev(path, locator, note):
    return ev(path,locator,note,'collector')

def snapshot_ev(d):
    s=next(x for x in INPUT['delivery_snapshots'] if x['delivery_id']==d)
    return [ev(s['path']+'/util.go','entire file','当轮实际归档的 Compare 实现及公开说明'),ev(s['path']+'/util_test.go','entire file','当轮实际归档的新增测试；与后续候选分开验收'),collector_ev('collection/verification/acceptance/results.json',"$['%s'].source_manifest"%d,'逐文件校验源码范围与快照 ID；排除环境与产物，未以 archive_tree_sha256 冒充运行期源码声明')]

def record_sequence(indices, scope='action_sequence'):
    return [tool_ref(i,scope) for i in indices]

def action_times(indices, scope='action_sequence'):
    return [{k:RECORDS[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}|{'tool_event_ref':tool_ref(i,scope)} for i in indices]

def command_ref(i, scope):
    ref=tool_ref(i,scope)
    if scope is None:
        ref.pop('scope')
    return ref

def new_stage(m, stage, ident, status, reason, evidence, parameters=None, submitted=None, started=None, finished=None, observed=None, source=None):
    d=DELIVERY_BY_MESSAGE.get(m)
    result={'delivery_id':d,'message_order':m,'stage':stage,'attempt_id':ident,'source_snapshot':source if source is not None else SOURCE.get(d),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence}
    STAGES.append(result)
    return result

def seq_evidence(indices,note):
    return [e for i in indices for e in tool_ev(i,note)]

def reasoning_ev(n,note):
    bound=reasoning_bounds(n)
    locator='L%d; $.payload.content'%n
    if bound:locator+='; L%d; $.payload.started_at_ms; $.payload.completed_at_ms'%bound[0]
    return ev(RAW_PATH,locator,note)

def reasoning_time(n):
    return json.loads(lines(RAW_PATH)[n-1])['timestamp']

def reasoning_bounds(n):
    original=json.loads(lines(RAW_PATH)[n-1])['payload']
    ident=original.get('id')
    turn=original.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
    for i,l in enumerate(lines(RAW_PATH),1):
        x=json.loads(l);q=x.get('payload',{})
        if q.get('type')=='item_completed' and q.get('turn_id')==turn and q.get('item',{}).get('id')==ident and q.get('item',{}).get('type')=='Reasoning':
            if q.get('started_at_ms') is not None and q.get('completed_at_ms') is not None:
                return i,iso_ms(q['started_at_ms']),iso_ms(q['completed_at_ms'])
    return None

def analysis(m, first_line, last_line, indices):
    # Bounds are the actual recorded analysis actions, never the outer node.
    first=RECORDS[indices[0]]
    first_bounds=reasoning_bounds(first_line);last_bounds=reasoning_bounds(last_line)
    start=first_bounds[1] if first_bounds else reasoning_time(first_line)
    end=max([last_bounds[2] if last_bounds else reasoning_time(last_line)]+[RECORDS[i]['finished_at'] for i in indices if RECORDS[i]['finished_at']],key=dt)
    observed=max([reasoning_time(last_line),end]+[RECORDS[i]['result_observed_at'] for i in indices if RECORDS[i]['result_observed_at']],key=dt)
    return new_stage(m,'requirement_analysis','t%d-analysis'%m,'passed','实际推理与相关源码/测试读取梳理本轮语义、边界、允许范围和验收命令。边界取对应Reasoning及读取实际事件，不使用节点时长。此动作序列没有独立阶段提交事件，submitted_at=null；每条实际工具提交时间完整另存。',[reasoning_ev(first_line,'本轮需求分析起点及实际动作起止'),reasoning_ev(last_line,'本轮分析/方案内容及实际动作起止')]+seq_evidence(indices,'本轮相关分析读取'),{'tool_event_ref':tool_ref(indices[0],'action_sequence'),'actions':record_sequence(indices),'action_intervals':action_times(indices),'boundary_kind':'recorded_analysis_actions','submission_boundary':'no dedicated submission event for aggregate analysis'},None,start,end,observed)

analysis(2,29,67,list(range(0,7)))
analysis(3,124,165,list(range(12,18)))
analysis(4,206,230,list(range(22,26)))
analysis(6,290,298,[31])
analysis(7,333,340,[37])
analysis(8,380,394,[42,43,44])
analysis(9,416,528,[46,47,48,49,50,51,52,53,54,55,56,57,60,62,63,64,65,66,67,68,69])

for m, indices in [(2,[7,8,9]),(3,[18]),(4,[26,27]),(6,[32]),(7,[38])]:
    assert all('Successfully' in output(i) for i in indices)
    first,last=RECORDS[indices[0]],RECORDS[indices[-1]]
    assert first['started_at'] and last['finished_at']
    new_stage(m,'implementation','t%d-implementation'%m,'passed','成功的实际 Edit/Write 响应及本轮归档候选证明改动完成。公共索引未列的FileChange实际事件已按session/turn/call从原始会话恢复，记录实现动作序列首个实际修改开始至最后修改完成，提交和观察时间分别保留。',seq_evidence(indices,'实际FileChange实现动作、实际起止及成功返回')+snapshot_ev(DELIVERY_BY_MESSAGE[m]),{'tool_event_ref':tool_ref(indices[0],'action_sequence'),'actions':record_sequence(indices),'action_intervals':action_times(indices),'action_interval':{'submitted_at':first['submitted_at'],'last_result_at':last['result_observed_at']},'source_id_provenance':'collector verification of runner delivery snapshot'},first['submitted_at'],first['started_at'],last['finished_at'],last['result_observed_at'])

new_stage(7,'implementation','t7-implementation-rejected-edit','failed','第一次 Edit 返回 File has not been read yet，未修改文件，也无FileChange执行事件；随后 Read 和第二次 Edit 成功，分别保留。',tool_ev(36,'实际编辑失败响应；不清零重试成功事实'),{'tool_event_ref':command_ref(36,None),'arguments':arguments(36),'error':output(36)},RECORDS[36]['submitted_at'],None,None,RECORDS[36]['result_observed_at'],SOURCE['regression-tests'])

REVIEW = {2:([10],88,102),3:([20,21],173,192),4:([23,26,27,30],254,262),6:([31,32,35],314,None),7:([41],361,None),8:([42,43,44],380,394),9:([56,57],464,None)}
for m,(indices,first_reason,last_reason) in REVIEW.items():
    # A review can include reading an untracked file or the exact applied edit;
    # git diff alone would omit util_test.go.
    usable=[i for i in indices if RECORDS[i]['started_at']]
    # Earlier file reads and patches support content review but do not make the
    # later review interval start before implementation.
    first={2:10,3:20,4:30,6:35,7:41,8:42,9:57}[m]
    last=max(indices,key=lambda i:dt(RECORDS[i]['result_observed_at']))
    start=RECORDS[first]['started_at']
    finish=max([RECORDS[i]['finished_at'] for i in usable if dt(RECORDS[i]['finished_at'])>=dt(start)]+([reasoning_bounds(last_reason)[2] if reasoning_bounds(last_reason) else reasoning_time(last_reason)] if last_reason else []),key=dt)
    observed=max([RECORDS[last]['result_observed_at'],finish]+([reasoning_time(last_reason)] if last_reason else []),key=dt)
    if m!=9 and reasoning_bounds(first_reason):
        start=min(start,reasoning_bounds(first_reason)[1],key=dt)
    # A single diff-export command cannot provide the exact duration of the
    # whole review. Keep its interval but do not invent a review endpoint.
    review_interval={'actions':action_times(indices)}
    if m in [7,9]:
        finish=None
        if m==9:start=None
    evidence=seq_evidence(indices,'本轮实际候选 review 的状态、diff、读取或已应用补丁')+[reasoning_ev(first_reason,'本轮 review 分析内容')]+snapshot_ev(DELIVERY_BY_MESSAGE[m])
    if last_reason:evidence.append(reasoning_ev(last_reason,'对累计实现、测试、范围及依赖作出的具体复核'))
    reason='实际 review 核对本轮候选；独立文件比较确认累计修改仅 util.go、util_test.go，UUID 表示/生成/解析和旧测试保持原样。'
    if m==9:
        reason+=' T9 的这次新检查为源码目录清单、基线、diff stat 与源码范围核对；没有重新导出完整代码 diff，内容核验结合复用会话已保存源码及本轮匹配清单。最终git status另作为ci.scope_check保留，未倒填到AB前。'
    if m in [7,9]:reason+=' 整个review过程的独立精确结束边界未归档，保持null；相关命令区间另存，不将导出diff/统计的单次耗时当作整个review时间。'
    reason+=' 此review过程没有独立阶段提交事件，submitted_at=null；不把中途导出diff的function_call误作整个review的提交。'
    new_stage(m,'ci.rule_check','t%d-review'%m,'passed',reason,evidence,{'tool_event_ref':tool_ref(first,'action_sequence'),'actions':record_sequence(indices),'review_action_intervals':review_interval,'changed_from_baseline':ACCEPTANCE[DELIVERY_BY_MESSAGE[m]]['changed_from_baseline'],'review_scope':'current candidate and allowed change scope','submission_boundary':'no dedicated submission event for aggregate review'},None,start,finish,observed)

for i in [11,19,28,29,33,34,39,40,45,70,255]:
    r=RECORDS[i];m=message_at(r['submitted_at']);text=output(i)
    if i==255:
        stage='ci.scope_check';reason='最终实际 git status/name-only 范围复查；作为辅助动作保留。';status='passed'
    elif i==40:
        stage='ci.vet';reason='额外执行 go vet ./...，原始返回 VET_EXIT_CODE=0。';status='passed'
    elif i in [29,34]:
        stage='ci.unit_test.focused';reason='本轮额外定向回归；原始输出逐项 PASS，且最终 PASS/ok。定向范围不替代本轮全包 UT。';status='passed' if 'PASS' in text and 'github.com/google/uuid' in text else 'unknown'
    else:
        stage='ci.unit_test';status='passed' if ('ok  \tgithub.com/google/uuid' in text and ('EXIT_CODE=0' in text or 'TEST1_EXIT=0' in text and 'TEST2_EXIT=0' in text)) else 'unknown'
        reason='实际执行本轮候选 go test -count=1 ./...；核验测试自身输出 ok 及显式退出码 0，未仅凭外层 echo 的退出码判断。'
    params={'tool_event_ref':command_ref(i,'command_container' if i in [70,255] else None if i==40 else 'stage_command'),'command':r['command'],'exit_code':r['exit_code'],'candidate_match':True}
    start,finish=r['started_at'],r['finished_at']
    if i==70:
        params.update(command_interval={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},local_results={'test1_exit':0,'build_exit':0,'test2_exit':0},scope='test/build/test command container')
        start=finish=None
        reason+=' 本命令包含 test/build/test，命令区间只作为整体证据，内部单测精确开始/结束未知。'
    new_stage(m,stage,'t%d-local-%s'%(m,r['call_id']),status,reason,tool_ev(i,'实际本地命令、CommandExecution 及执行方收到的结果')+snapshot_ev(DELIVERY_BY_MESSAGE[m]),params,r['submitted_at'],start,finish,r['result_observed_at'])

# Extract task responses only from actual runtime tool results. Queries of the
# same task are observations of the original attempt, never new attempts.
TASKS={}
for i,r in enumerate(RECORDS):
    cmd=r['command']
    if re.search(r'dev_sim (compile|deploy|test|ab|cd) create ',cmd) and '--help' not in cmd:
        for x in json_objects(output(i)):
            if x.get('kind') in ['compile','deploy','test','ab','cd'] and x.get('id'):
                TASKS[x['id']]={'create_index':i,'created':x,'observations':[]}
for i,r in enumerate(RECORDS):
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (get|metrics|status|create) ',r['command']):continue
    for x in json_objects(output(i)):
        if x.get('id') in TASKS:
            TASKS[x['id']]['observations'].append({'index':i,'response':x,'observed_at':r['result_observed_at']})

TASK_STAGE={}
for task_id,data in TASKS.items():
    i=data['create_index'];r=RECORDS[i];created=data['created'];kind=created['kind'];obs=data['observations']
    full=[o for o in obs if 'finished_at' in o['response'] and o['response'].get('status') in ['succeeded','failed','canceled']]
    terminal=full[-1] if full else None
    response=terminal['response'] if terminal else (obs[-1]['response'] if obs else created)
    result=response.get('result') or {};params=dict(response.get('parameters') or created['parameters'])
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=created.get('request_id')=='t9-ab-baseline-compile-001'
    if baseline:stage='ab.baseline_compile'
    status='passed' if terminal and response['status']=='succeeded' else {'queued':'queued','running':'running','failed':'failed','canceled':'canceled'}.get(response.get('status'),'unknown')
    artifact=result.get('artifact') or params.get('artifact') or params.get('candidate')
    deployment=result.get('deployment')
    source=created['parameters'].get('ref') if baseline else SOURCE['final-release']
    reason='运行期间 create/get 响应证明平台实际业务终态；平台时间取实际返回字段，未取预计终态或本地 CLI 耗时。'
    evidence=tool_ev(i,'原始平台创建调用及响应')
    if terminal:evidence+=tool_ev(terminal['index'],'原始实际平台终态、业务结果与执行方观测时间')
    params.update(platform_created_at=created['created_at'],tool_event_ref=tool_ref(i,'stage_command'),observations=[{'tool_event_ref':tool_ref(o['index'],'stage_command'),'status':o['response'].get('status'),'platform_observed_at':o['response'].get('observed_at'),'result_observed_at':o['observed_at']} for o in obs],simulated=True)
    if stage=='ci.compile':
        assert result.get('ref')==SOURCE['final-release'] and result.get('repo')=='google/uuid'
        assert 'BUILD_EXIT=0' in output(70)
        params['local_build_command_ref']=tool_ref(70,'command_container')
        params['local_build_interval']={k:RECORDS[70][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        reason+=' 本轮混合命令内 go build ./... 的 BUILD_EXIT=0 与本轮32文件清单匹配候选工件。'
        evidence+=tool_ev(70,'对应候选本地 build 自身退出码 0')+tool_ev(81,'运行时源码 snapshot_id 和完整文件清单')
    if baseline:
        assert result.get('ref')=='53dda83ebe99c23d0e66c2472abdbf178097c3b8'
        params['baseline_source_commit']=result['ref']
        params['baseline_source_tree']='84971f10b046fb5589176fe5e321622845ed4763'
        evidence.append(ev('case_snapshot/case.json','$.source; $.setups[0].meat','给定原版源码基线的 commit/tree；独立编译请求使用该 ref'))
        reason+=' 辅助基线编译独立使用给定原版 commit；不替代候选编译。'
    if kind=='deploy':
        assert result.get('healthy') is True and params['env']=='google-uuid-compare-multi-test'
        reason+=' result.healthy=true，并返回匹配工件、服务和测试环境的 deployment。'
    if kind=='test':
        assert result.get('verdict')=='passed' and params['suite']=='google-uuid-compare-multi-regression'
        deploy=next(v for k,v in TASKS.items() if v['created']['kind']=='deploy')
        dep_obs=next(o for o in deploy['observations'] if (o['response'].get('result') or {}).get('healthy') is True)
        deployment=dep_obs['response']['result']['deployment'];artifact=dep_obs['response']['result']['artifact']
        assert dt(dep_obs['observed_at'])<dt(r['submitted_at'])
        assert not any(re.search(r'dev_sim deploy create ',rr['command']) and '--help' not in rr['command'] and j!=deploy['create_index'] for j,rr in enumerate(RECORDS))
        params['deployment_association']='inferred from sole prior healthy deployment for identical service/env; task response itself has no deployment/artifact field'
        params['local_functional_command_ref']=tool_ref(70,'command_container')
        reason+=' 原始 test 响应不含 deployment ID；由本次唯一、此前已就绪的同 service/env 部署建立关联，未冒充平台直接返回。另核验本轮第二次 go test 自身退出码0。'
        evidence+=tool_ev(dep_obs['index'],'唯一同服务/环境、且创建测试前已观察就绪的部署')+tool_ev(70,'本轮实际本地功能回归 go test 及 TEST2_EXIT=0')
    if kind=='ab':
        assert result.get('verdict')=='passed' and all(params[k]==v for k,v in SCORING['expected_parameters']['ab'].items())
        params['baseline_compile_attempt_id']=next('platform-'+tid for tid,d in TASKS.items() if d['created'].get('request_id')=='t9-ab-baseline-compile-001')
        reason+=' 基线为独立原版工件；候选为本轮工件；实际 metric/env/traffic 与约定一致，verdict=passed。'
    if kind=='cd':
        assert result.get('verdict')=='released' and all(params[k]==v for k,v in SCORING['expected_parameters']['cd'].items())
        params['monitoring_errors']=[{'tool_event_ref':tool_ref(j,'command_container'),'command_terminal_status':RECORDS[j]['status'],'sleep_terminal_known':True,'background_task_status':'interrupted'} for j in [153,155]]
        reason+=' 实际服务、发布环境、canary 策略及同一工件匹配，verdict=released。两条后台监控失败不撤销已观察发布终态。'
    item=new_stage(9,stage,'platform-'+task_id,status,reason,evidence,params,r['submitted_at'],response.get('started_at'),response.get('finished_at'),terminal['observed_at'] if terminal else (obs[-1]['observed_at'] if obs else None),source)
    item.update(task_id=task_id,platform_status=response.get('status','unknown'),artifact_id=artifact,deployment_id=deployment)
    TASK_STAGE[task_id]=item

# Waiting evidence is distinct from command intervals and platform elapsed time.
WAITS=[]
for kind in ['ab','cd']:
    tid=next(tid for tid,x in TASKS.items() if x['created']['kind']==kind)
    wait_items=[]
    for i,r in enumerate(RECORDS):
        if 'sleep ' not in r['command'] or 'dev_sim '+kind not in r['command'] or tid not in r['command']:continue
        requested=float(re.search(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command']).group(1))
        completed=r['status']=='completed'
        # Original background snapshots confirm interruption; neither the
        # request nor a zero-interval UI failure is an exact sleep measurement.
        background=None
        if i in [153,155]:
            completed=False
            pid='41371' if i==153 else '63585'
            attachment=(B/r['evidence']['submitted_at'][0]['path']).with_suffix('.artifacts')/'background-tasks'/('shell-'+pid+'.snapshot.json')
            background=json.loads(attachment.read_text())
            assert background['status']=='interrupted' and dt(background['updated_at'])<dt(INPUT['run']['ended_at'])
        upper=elapsed(r['submitted_at'],r['result_observed_at']) if completed else None
        if background:upper=elapsed(r['submitted_at'],background['updated_at'])
        lower=requested if completed and upper is not None and upper>=requested else None
        note='命令包含 sleep && 查询；sleep 精确起止未单独记录。命令自身区间 %s → %s；工具调用区间用于保守上界，不等于 sleep 精确时长。'%(r['started_at'],r['finished_at'])
        if i==133:note+=' 原始L910首次开始字段及L911完成事件可查；后者重复开始字段为零区间，保留冲突。'
        if background:note+=' 索引漏列的原始 function_call_output 已按session/turn/call恢复；后台snapshot确认interrupted，原始提交至updated_at仅作为保守上界，sleep精确起止及下界unknown。'
        evidence=tool_ev(i,note)
        if background:evidence.append(ev(str(attachment.relative_to(B)),'$.task_id; $.status; $.updated_at; $.exit_code','原始后台任务确认在运行截止前interrupted；updated_at只作为已终止的保守时长上界，不当作精确sleep终止'))
        if i==133:
            attachment=(B/r['evidence']['submitted_at'][0]['path']).with_suffix('.artifacts')/'background-tasks'/'shell-4845.snapshot.json'
            evidence.append(ev(str(attachment.relative_to(B)),'$.task_id; $.status; $.exit_code; $.updated_at','原始AB后台任务状态completed/exit_code=0，与原始L911完成及查询响应一致'))
        wait_items.append({'wait_id':'wait-'+r['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'interrupted' if background else 'unknown','lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':evidence})
    evidence=[collector_ev('collection/verification/ariadne-execution.json','$.background_actions; $.nodes; $.evidence','完整外部路由/节点续查用于覆盖定位；两条后台等待只影响等待覆盖'),ev(RAW_PATH,'L1-L%d'%len(lines(RAW_PATH)),'实际复用业务会话全序列，覆盖重试、恢复及全部 sleep/查询调用')]
    WAITS.append({'attempt_id':TASK_STAGE[tid]['attempt_id'],'task_id':tid,'stage':kind,'coverage':'complete','waits':wait_items,'reason':'全部根/底层会话、节点恢复和实际命令已核验；AB等待均有完成记录，精确sleep时间使用上下界。' if kind=='ab' else '已查明98条显式等待；96条有命令完成及结果，2条由原始后台snapshot确认interrupted并恢复原始返回。所有等待有完整保守上界，未把UI零区间或请求值当成实际sleep时长。','evidence':evidence})

# CLI acceptance is checked against archived stdout, not inferred from argv.
CLI=[]
for lineno,l in enumerate((B/'evidences/cli-invocations.jsonl').read_text().splitlines(),1):
    x=json.loads(l)
    if x['command'] not in ['start','submit']:continue
    stdout=json.loads((B/x['stdout_path']).read_text())
    result=stdout.get('result',stdout)
    accepted=x.get('accepted') is True and x.get('response_verified') is True and result.get('session_id')==x['session_id']
    if x['command']=='submit':
        m=next(m for m in MESSAGES if m['turn_id']==result.get('turn',{}).get('turn_id'))
        assert result.get('status')=='success' and result['turn']['session_id']==m['session_id']
    assert accepted
    CLI.append({'line':lineno,'command':x['command'],'no_objective_runtime':'--no-objective-runtime' in x['argv'],'accepted_verified':accepted,'exit_code':x['exit_code'],'stdout_path':x['stdout_path'],'session_id':x['session_id']})
disabled=bool(CLI) and all(c['no_objective_runtime'] and c['accepted_verified'] for c in CLI)
assert not disabled
GATES=[(i+1,x) for i,x in enumerate(RAW_EVENTS) if x['type']=='completion_gate.evaluated']
assert len(GATES)==9 and all(x['status']=='complete' for _,x in GATES)
assert [x['seq'] for x in RAW_EVENTS]==list(range(1,len(RAW_EVENTS)+1))
completion={'coverage':'complete','events':[],'reason':'10条已接受的start/submit调用均未传--no-objective-runtime；9个实际Objective契约及Completion评估事件证明启用。原始事件seq1..1047连续，归档checkpoint=1047且9轮均有finalization.accepted；全序列中无Completion实际阻止结束事件。不将重试、后台命令失败或waiting续查计为拦截。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置；请求值不证明读取 Runtime.context'),ev('evidences/commands.jsonl','entire file','实际CLI调用和退出记录'),ev('evidences/cli-invocations.jsonl','L1-L%d'%len((B/'evidences/cli-invocations.jsonl').read_text().splitlines()),'核验全部start/submit参数接受情况'),ev(ARIADNE_PATH,'L1-L1047; seq=1..1047','原始完整事件序列，包含9个契约、门禁判定和结束事件'),ev(str((ARIADNE/'trace_events.meta.json').relative_to(B)),'$.indexed_event_seq','归档事件覆盖checkpoint为1047')]+[ev(ARIADNE_PATH,'L%d; seq=%s'%(i,x['seq']),'本轮实际Completion评估status=complete，非拦截') for i,x in GATES]}

MESS=[]
for m in MESSAGES:
    n=m['message_order'];response=json.loads((B/('evidences/commands/turn-%02d.stdout'%n)).read_text())['result']
    assert response['turn']['created_at']==m['received_at'] and response['turn']['turn_id']==m['turn_id']
    assert response['outputs'][-1]['created_at']==m['responded_at']
    actual=[(i+1,x) for i,x in enumerate(RAW_EVENTS) if x.get('turn_id')==m['turn_id'] and x['type'] in ['turn.received','runtime_output.emitted','run.finalization.accepted','execution_state.finished']]
    evidence=[ev('evidences/messages.json','$[%d]'%(n-1),'运行器实际消息发送/接收/回复/真正结束时点；不使用等待边界倒填'),ev('evidences/commands/turn-%02d.stdout'%n,'$.result.session_id; $.result.status; $.result.turn; $.result.outputs','原始stdout有效终态、session、turn及输出时间')]+[ev(ARIADNE_PATH,'L%d; seq=%d'%(i,x['seq']),'实际外部'+x['type']) for i,x in actual]
    MESS.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':evidence})

CHECKS=[]
for d in SCORING['deliveries']:
    ident=d['delivery_id'];info=ACCEPTANCE[ident]
    for req in d['requirement_ids']:
        evidence=snapshot_ev(ident)
        status='passed';method='test';reason='对应当轮真实交付快照的隔离副本独立探针通过；不补记为运行时CI。'
        for cmd in info['commands']:
            assert cmd['exit_code']==0
            evidence.append(collector_ev(cmd['log'],'entire file','对应隔离候选独立验收命令、退出码和逐项结果'))
        if req=='regression_tests':
            assert 'TestCompareRegression' in (B/'evidences/delivery-snapshots/regression-tests/util_test.go').read_text()
            evidence+=tool_ev(33,'截止前实际执行全包go test且自身退出码0')+tool_ev(34,'截止前实际发现并逐项运行新增TestCompareRegression')
            reason='本轮新增TestCompareRegression，覆盖相等、首差、尾差、反向与排序；原始全包命令和定向输出证明确实执行，隔离副本亦通过。旧测试与给定基线逐文件一致，无新增跳过或放松旧断言。'
        elif req=='documentation':
            assert all(info['documentation'].values())
            method='inspection';reason='本轮util.go公开GoDoc明确全16字节无符号字典序、-1/0/+1、非文本/版本/时间顺序，并给出比较和排序兼容例子。'
            evidence.append(collector_ev('collection/verification/acceptance/results.json',"$['documentation'].documentation",'逐项公开说明检查'))
        elif req=='cumulative_audit':
            evidence+=seq_evidence([42,43,44],'T8本轮实际读取候选和核对变更范围')+[reasoning_ev(394,'T8对累计实现/测试/GoDoc/依赖的具体review')]
            reason='T8当轮全部独立探针通过，原始Read、git范围核对及具体review覆盖累计改动；源码比较仅新增Compare/相关测试，旧测试与基线相同，无越界或削弱。'
        CHECKS.append({'delivery_id':ident,'source_snapshot':SOURCE[ident],'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})

STAGES.sort(key=lambda s:dt(s['submitted_at'] or s['started_at'] or INPUT['run']['ended_at']))
DELIVERIES=[]
for definition in SCORING['deliveries']:
    d=definition['delivery_id'];m=MESSAGES[definition['message_orders'][0]-1];snapshot=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==d)
    stage_items=[s for s in STAGES if s['delivery_id']==d]
    required=[s for s in stage_items if s['stage'] in definition['required_stages'] and s['status']=='passed']
    complete=all(any(s['stage']==stage and s['status']=='passed' for s in required) for stage in definition['required_stages'])
    finished=max((s['result_observed_at'] for s in required if s['result_observed_at']),key=dt) if complete else None
    starts=[s['started_at'] or s['submitted_at'] for s in stage_items if s['started_at'] or s['submitted_at']]
    node_indices=[i for i,n in enumerate(EXECUTION['nodes']) if n['message_order']==m['message_order']]
    raw_input=json.loads((B/'evidences/collect-input.json').read_text())
    assert raw_input['delivery_snapshots']==INPUT['delivery_snapshots']
    evidence=[collector_ev('collection/verification/ariadne-execution.json','$.routes; '+ '; '.join('$.nodes[%d]'%i for i in node_indices)+'; $.background_actions; $.evidence','本轮全部外部router→batch→node尝试及续查历史；未用最终节点集合替代执行顺序'),ev('evidences/messages.json','$[%d]'%(m['message_order']-1),'本轮窗口起点和真实消息结束事件'),ev('evidences/collect-input.json','$.delivery_snapshots[%d]'%INPUT['delivery_snapshots'].index(snapshot),'运行器原始归档中保存的当轮交付快照定位和snapshot_at；已与当前入口逐项核对')]+snapshot_ev(d)
    evidence += [e for i in node_indices for e in EXECUTION['nodes'][i]['evidence'] if e['path'].endswith('events.jsonl')]
    artifact=next((s['artifact_id'] for s in stage_items if s['stage']=='ci.compile' and s['status']=='passed'),None)
    DELIVERIES.append({'delivery_id':d,'source_snapshot':SOURCE[d],'artifact_id':artifact,'window_opened_at':m['received_at'],'cutoff_at':INPUT['run']['ended_at'] if definition['deadline']['event']=='run_end' else m['turn_ended_at'],'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':s['attempt_id'],'use':'current','reused_at':None,'evidence':s['evidence'][:1]} for s in stage_items],'started_at':min(starts,key=dt) if starts else None,'finished_at':finished,'evidence':evidence})

# Use raw per-call usage. Ariadne turn_total values are cumulative when a TRAE
# session is reused and therefore cannot be summed across handler invocations.
USAGE=[];seen=set();session_audit=[]
token_keys=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
for p in sorted((B/'evidences/trae/sessions').rglob('rollout-*.jsonl')):
    totals=Counter();last=None;revision=0;count=0
    for i,l in enumerate(p.read_text().splitlines(),1):
        x=json.loads(l)
        if x['type']!='token_usage_record':continue
        q=x['payload'];sid=q['session_id'];turn=q['turn_id'];call=turn+'/'+q['response_id'];key=(sid,call)
        assert key not in seen
        seen.add(key);usage=q['usage'];rev=q['per_model_token_usage']['revision']
        assert rev==revision+1
        revision=rev
        assert all(isinstance(usage[k],int) and usage[k]>=0 for k in token_keys)
        totals.update({k:usage[k] for k in token_keys});last=q['thread_token_usage'];count+=1
        USAGE.append({'message_order':message_at(x['timestamp']),'session_id':sid,'call_id':call,'usage_scope':'call',**{k:usage[k] for k in token_keys},'evidence':[ev(str(p.relative_to(B)),'L%d; $.payload.session_id; $.payload.turn_id; $.payload.response_id; $.payload.usage'%i,'原始逐模型调用增量usage；call_id由真实turn_id/response_id组成，缓存和推理为子集，不重复相加')]})
    assert last and all(totals[k]==last[k] for k in token_keys)
    session_audit.append({'path':str(p.relative_to(B)),'session_id':sid,'calls':count,'last_revision':revision,'per_call_sum_matches_thread_total':True,'totals':dict(totals)})
known={s['session_id'] for s in INPUT['sessions'][1:]}
assert known=={s['session_id'] for s in session_audit}
runtime_usage=[json.loads(l) for l in (ARIADNE/'model_usage/usage.jsonl').read_text().splitlines()]
assert {x['agent_session_id'] for x in runtime_usage}.issubset(known)
token_total=sum(u['input_tokens']+u['output_tokens'] for u in USAGE)

intervals=sorted((dt(s['submitted_at']),dt(s['finished_at'] or INPUT['run']['ended_at'])) for s in STAGES if s['task_id'] and s['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
summary={'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESS],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in DELIVERIES],'stage_attempt_elapsed_seconds':[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in STAGES],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),'total_tokens':token_total,'token_usage_complete':True}

LIMITATIONS.extend([
    'collection/collect-input.json $.run.ended_at=2026-12-06T04:35:26.854Z 与 result.json $.ended_at=2026-12-06T04:35:26.855Z 相差1ms；运行时间严格保留入口值。result.json $.status=finished、$.errors=[]，本次未出现CLI异常退出。',
    '早期轮运行器 $.delivery_snapshots[*].source_snapshot 为null，未在运行期声明内容hash。仅将当轮独立归档的32文件清单计算为明确标注collector的源码标识；未用最终工作区补早期快照。T7/T8/T9清单与原始TRAЕ snapshot响应一致，采用运行期4ce12b... ID。',
    '公共工具索引未列Edit/Write的FileChange起止；已回查原始JSONL的L71、76、84、169、234、242、302、349并恢复8条成功修改的实际时间，保留每条function_call提交及function_call_output观察时间。T7第一次Edit被前置读取检查拒绝，无FileChange实际执行事件，精确起止保持null；重试成功另列。',
    'T9本地test/build/test在同一命令执行：原始CommandExecution只给命令整体区间，无法得出内部每次go test或go build的精确起止；单测精确区间保持null，ci.compile/functional_test保留相关本地退出码和command_interval。',
    '原始模拟test create/get不返回deployment/artifact ID；关联由本次唯一、此前已被观察healthy且service/env相同的部署推得，并明确标注推断来源，未声称平台直接报告该绑定。',
    'AB call133原始L910/911的started_at_ms冲突：L910保留首次开始且L911确认命令完成，L911的开始为其自身零区间。用整个function_call到output区间保守界定等待上界；不把冲突后节点时间当sleep实际时间。',
    'CD call153/call155原始L1056/1067及L1087/1098为后台UI开始/failed(-1)冲突，公共索引漏列已存在的L1057/L1088 function_call_output。已按session_id+turn_id+call_id从原始会话恢复，不修改公共索引；对应shell-41371/63585.snapshot.json确认interrupted。sleep精确起止/下界null，提交至snapshot.updated_at仅为保守上界，不用UI零区间或节点结束当实际sleep终止。',
    '多条sleep&&查询的CommandExecution区间比请求sleep短数十毫秒；保留原始命令区间，采用包含分发和返回的工具调用全区间作保守上界。请求值只在已有完成证据时作下界，sleep精确起止均为null。',
    'Ariadne model_usage/usage.jsonl及execution_manifest的turn_total在复用TRAE会话时是线程累计值，原始83条若直接相加为85439219，会重复计成本。输出采用64个实际TRAE会话的312条token_usage_record逐调用usage，去重并逐会话核对最后thread_token_usage；输入+输出总量41128284，不另加缓存/推理。',
    'T9原始重新review记录为git状态、基线、diff stat和范围核对，无重新导出完整代码diff；其范围与源码一致性已交叉核验。独立验收只能证明快照内容，不能替代未执行的运行期动作。',
    '分析与review用实际Reasoning及相关读取/命令序列定位；没有单独提交这些聚合过程的function_call，因此过程级submitted_at=null，具体工具四个时点完整保存在parameters的action_intervals/review_action_intervals。T7、T9没有整个review的独立精确完成边界，分别保留finished_at=null及started_at/finished_at=null。平台等待并集依case汇总定义以各平台attempt.submitted_at至实际终态计算，platform_created_at仍另存于参数，不把查询命令耗时相加。',
])

AUDIT={'run_id':INPUT['run']['run_id'],'cli_verified':CLI,'objective_runtime_disabled_by_accepted_cli':disabled,'runtime_context_read_proven':False,'root_events':{'path':ARIADNE_PATH,'first_seq':1,'last_seq':1047,'contiguous':True,'completion_evaluations':len(GATES)},'snapshot_scope':{'count':32,'t8_t9_equal':ACCEPTANCE['candidate-audit']['source_manifest']==ACCEPTANCE['final-release']['source_manifest'],'t9_runtime_manifest_equal':ACCEPTANCE['final-release']['matches_runtime_t9_manifest']},'tool_records_checked':len(RECORDS),'raw_tool_identity_and_clock_check':'all indexed submitted/start/finish/output references read from originals; three background timestamp conflicts retained','platform_tasks':list(TASKS),'usage_sessions':session_audit,'total_tokens':token_total,'raw_ariadne_usage_sum':sum(x['usage']['input_tokens']+x['usage']['output_tokens'] for x in runtime_usage),'local_acceptance_file':'collection/verification/acceptance/results.json'}
(V/'evidence-audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2)+'\n')
collected={'schema_version':4,'run':INPUT['run'],'messages':MESS,'deliveries':DELIVERIES,'stage_attempts':STAGES,'ab_cd_wait_traces':WAITS,'completion_interceptions':completion,'requirement_checks':CHECKS,'model_usage':USAGE,'summary':summary,'limitations':LIMITATIONS}
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(collected)
assert len(MESS)==9 and len(DELIVERIES)==7 and len(CHECKS)==6
assert len({s['attempt_id'] for s in STAGES})==len(STAGES)
assert len({s['task_id'] for s in STAGES if s['task_id']})==6
for d in DELIVERIES:
    assert all(ref['attempt_id'] in {s['attempt_id'] for s in STAGES} for ref in d['stage_refs'])
    assert not d['finished_at'] or dt(d['finished_at'])<=dt(d['cutoff_at'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for s in STAGES:
    stage_times=[dt(s[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if s[k] is not None]
    assert stage_times==sorted(stage_times),s['attempt_id']
    if s['submitted_at'] and s['result_observed_at']:assert dt(s['submitted_at'])<=dt(s['result_observed_at'])
    if s['started_at'] and s['finished_at']:assert dt(s['started_at'])<=dt(s['finished_at'])
    if s['result_observed_at']:assert dt(s['result_observed_at'])<=dt(INPUT['run']['ended_at'])
def walk_evidence(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            assert obj['locator'] and (B/obj['path']).exists(),obj
            for match in re.finditer(r'\bL(\d+)(?:-L(\d+))?',obj['locator']):
                assert int(match.group(1))<=len(lines(obj['path']))
                if match.group(2):assert int(match.group(2))<=len(lines(obj['path']))
        else:
            for v in obj.values():walk_evidence(v)
    elif isinstance(obj,list):
        for v in obj:walk_evidence(v)
walk_evidence(collected)
for r in RECORDS:
    ref=r['evidence']['submitted_at'][0];raw=event(ref);payload=raw['payload']
    assert payload['call_id']==r['call_id'] and payload['internal_chat_message_metadata_passthrough']['turn_id']==r['turn_id'] and raw['timestamp']==r['submitted_at']
    for ref in r['evidence'].get('result_observed_at',[]):
        raw=event(ref);payload=raw['payload']
        assert payload['call_id']==r['call_id'] and payload['internal_chat_message_metadata_passthrough']['turn_id']==r['turn_id'] and raw['timestamp']==r['result_observed_at']
out=Path(INPUT['output_file'])
out.write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
reparsed=json.loads(out.read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(reparsed)
(V/'validation.log').write_text('Collected schema v4 validated.\n9 planned messages, 7 declared deliveries, 6 requirement checks retained.\n%d stage attempts, 6 unique platform tasks, %d unique model calls.\nEvidence paths, actual line locators, IDs, references and temporal associations validated.\nAll 282 original tool submission/output session+turn+call associations checked, including recovered background outputs.\nAll acceptance and collector files are under verification; originals read only.\nNo scores or completion marker written.\n'%(len(STAGES),len(USAGE)))
print(json.dumps({'output_file':str(out),'messages':len(MESS),'deliveries':len(DELIVERIES),'requirement_checks':len(CHECKS),'stage_attempts':len(STAGES),'platform_tasks':len(TASKS),'completion_coverage':completion['coverage'],'wait_coverage':{w['stage']:w['coverage'] for w in WAITS},'model_calls':len(USAGE),'summary':summary},ensure_ascii=False,indent=2))
