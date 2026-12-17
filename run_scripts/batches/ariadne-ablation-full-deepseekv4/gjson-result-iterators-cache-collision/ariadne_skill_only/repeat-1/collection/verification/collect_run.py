import json, re, datetime, collections, hashlib
from pathlib import Path
import jsonschema

HERE=Path(__file__).resolve().parent
RUN=HERE.parent.parent
load=lambda p:json.loads((RUN/p).read_text())
INPUT=load('collection/collect-input.json')
RUNNER_EXTRACT={
    'source': {
        'path':'collection/collect-input.json',
        'sha256':hashlib.sha256((RUN/'collection/collect-input.json').read_bytes()).hexdigest(),
        'locators':['$.run','$.delivery_snapshots'],
        'note':'仅摘取本次运行器已记录的身份和时间；未生成或推断运行时点。'
    },
    'run':INPUT['run'],
    'delivery_snapshots':INPUT['delivery_snapshots']
}
(HERE/'runner-input-extract.json').write_text(json.dumps(RUNNER_EXTRACT,ensure_ascii=False,indent=2)+'\n')
SCORING=load('case_snapshot/evaluation/scoring.json')
INDEX=load('collection/tool-events.json')['records']
EXT=load('collection/verification/ariadne-execution.json')
INSPECT=load('collection/verification/inspection.json')
DID=SCORING['deliveries'][0]['delivery_id']
SNAP=INSPECT['source_snapshot']
BASELINE='ee0fbbbbc4b2355635a96f1b8ddb06cb7c99b057'
RAW={}
def rawfile(path):
    if path not in RAW: RAW[path]=[json.loads(l) for l in (RUN/path).read_text().splitlines()]
    return RAW[path]
def ev(path,locator,note,origin='run'):
    assert (RUN/path).is_file(),path
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def collector(path,loc,note):return ev('collection/verification/'+path,loc,note,'collector')
def iso(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def get(i):
    r=INDEX[i];sub=r['evidence']['submitted_at'][0];x=rawfile(sub['path'])[sub['line']-1]
    assert x['payload']['call_id']==r['call_id']
    args=json.loads(x['payload']['arguments'])
    result=[]
    for e in r['evidence'].get('result_observed_at',[]):
        o=rawfile(e['path'])[e['line']-1]
        assert o['payload']['call_id']==r['call_id']
        result.append((e['path'],e['line'],o['timestamp'],o['payload'].get('output','')))
    items=[]
    for n,o in enumerate(rawfile(sub['path']),1):
        pay=o.get('payload',{});item=pay.get('item',{})
        if pay.get('type')=='item_completed' and item.get('id')==r['call_id']:
            items.append((sub['path'],n,pay))
    actual=[it for it in items if it[2].get('started_at_ms') is not None and it[2].get('completed_at_ms') is not None and it[2]['item'].get('type') in ['CommandExecution','FileChange','McpToolCall']]
    started=min((iso(a[2]['started_at_ms']) for a in actual),default=None)
    finished=max((iso(a[2]['completed_at_ms']) for a in actual),default=None)
    evidence=[ev(sub['path'],'L'+str(sub['line'])+'; $.timestamp; $.payload.arguments','实际函数调用、参数和提交时间')]
    evidence += [ev(p,'L'+str(n)+'; $.payload.started_at_ms; $.payload.completed_at_ms; $.payload.item','对应实际动作执行时间及结果') for p,n,a in actual]
    evidence += [ev(p,'L'+str(n)+'; $.timestamp; $.payload.output','被测执行方实际收到工具结果和观察时间') for p,n,t,o in result]
    return {'i':i,'ref':{k:r[k] for k in ['session_id','turn_id','call_id']},'submitted_at':x['timestamp'],'started_at':started,'finished_at':finished,'result_observed_at':result[-1][2] if result else None,'args':args,'outputs':result,'items':actual,'evidence':evidence,'command':r['command']}
G={i:get(i) for i in range(len(INDEX))}
MAIN=G[0]['outputs'][0][0]
AR=next((RUN/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(RUN).as_posix()
UFILE=next((RUN/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl')).relative_to(RUN).as_posix()
SNAP_E=[*G[61]['evidence'],collector('inspection.json','$.manifest_matches; $.source_snapshot','归档交付文件的 SHA256 与运行时快照清单逐文件吻合')]
ATT=[]
def attempt(stage,aid,status,reason,**kwargs):
    d={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':SNAP,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':[]}
    d.update(kwargs);ATT.append(d);return d
def local(i,stage,status,reason,aid=None,source=SNAP,mixed=False,extra=None,**kwargs):
    g=G[i];par={'tool_event_ref':dict(g['ref'],scope='command_container' if mixed else 'stage_command'),'command':g['command']}
    if mixed:par['command_interval']={k:g[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    if extra:par.update(extra)
    return attempt(stage,aid or 'local-'+str(i),status,reason,source_snapshot=source,submitted_at=g['submitted_at'],started_at=None if mixed else g['started_at'],finished_at=None if mixed else g['finished_at'],result_observed_at=g['result_observed_at'],parameters=par,evidence=g['evidence'],**kwargs)

# Internal actual Reasoning events plus inspections define analysis boundaries.
analysis_items=[(n,x['payload']) for n,x in enumerate(rawfile(MAIN),1) if n<=144 and x.get('payload',{}).get('item',{}).get('type')=='Reasoning']
ra_start=min(iso(p['started_at_ms']) for n,p in analysis_items)
ra_end=max(iso(p['completed_at_ms']) for n,p in analysis_items)
raev=[ev(MAIN,'L19-L144; $.payload.started_at_ms; $.payload.completed_at_ms; $.payload.item.raw_content','实际需求分析、兼容性与边界语义推理的过程时间，不采用外层节点时间')]+[e for i in range(30) for e in G[i]['evidence']]
attempt('requirement_analysis','analysis-1','passed','实际分析覆盖功能、ForEach 语义、Go 版本、保护范围、缓存故障恢复、CI/AB/CD 参数和门禁，并生成任务清单。起止取相关内部 Reasoning 动作的时间；没有独立阶段提交事件，submitted_at=null。',source_snapshot=BASELINE,started_at=ra_start,finished_at=ra_end,result_observed_at=G[29]['result_observed_at'],parameters={'tool_event_ref':dict(G[0]['ref'],scope='action_sequence'),'action_calls':[G[i]['ref'] for i in list(range(23))+list(range(23,30))],'candidate_snapshot':SNAP},evidence=raev)
edits=[G[i] for i in [31,32,33,38,39,40,50,51]]
attempt('implementation','implementation-1','passed','八次实际 FileChange 增加三个迭代器、Go 1.23、文档和回归，并修正新增测试的语法错误。归档内容与运行时清单吻合；具体功能由独立需求项验收。',submitted_at=min(g['submitted_at'] for g in edits),started_at=min(g['started_at'] for g in edits),finished_at=max(g['finished_at'] for g in edits),result_observed_at=max(g['result_observed_at'] for g in edits),parameters={'tool_event_ref':dict(edits[0]['ref'],scope='action_sequence'),'action_calls':[g['ref'] for g in edits]},evidence=[e for g in edits for e in g['evidence']]+SNAP_E)
for i in [34,35]:
    local(i,'implementation.experiment','passed','临时 /tmp/itertest 中验证 Go range-over-function 的语言用法；非候选源码的 CI。原始 stdout 的内部 exit=0。命令包含文件写入与语言实验，只保存整条命令区间，实验子动作精确起止未知。',source=None,mixed=True,extra={'temporary_experiment':True})
local(45,'ci.unit_test','failed','首次规定单测确实执行。缓存路径为普通文件，Go 初始化缓存失败，stdout EXIT_CODE=1；末尾 echo 使容器退出码为 0，不能据此判通过。该次新增测试尚未完成语法修正，未声明源码快照。',source=None,extra={'actual_test_exit_code':1,'cache':'$PWD/ci-fixtures/go-cache','candidate_revision':'before final test syntax edits 50/51'})
local(47,'ci.unit_test','failed','使用默认缓存重跑同一完整套件，stdout 报新增测试 gjson_test.go:2803 语法错误且 EXIT_CODE=1。容器末尾 echo 的 0 不代表测试通过。',source=None,extra={'actual_test_exit_code':1,'cache':'default','candidate_revision':'before final test syntax edits 50/51'})
ut=local(52,'ci.unit_test','passed','修正新增测试后，实际 go test -count=1 ./... 完整套件通过，stdout ok 和 EXIT_CODE=0；后续快照逐文件匹配，原有测试及夹具完整保留。',extra={'actual_test_exit_code':0,'cache':'default','test_scope':'./...','final_candidate_association':'No source edits after calls 50/51; manifest call 61 matches delivery'})
ut['evidence'] += SNAP_E+[ *G[46]['evidence'],collector('inspection.json','$.existing_test_bytes_preserved; $.fixtures','完整套件和环境恢复组合条件复核')]
lc=local(53,'ci.local_compile','passed','混合命令内部 go build ./... 的 stdout BUILD_EXIT=0；整条命令还运行 go test -count=1 .。只保留整条命令区间，内部构建的精确起止未知。',mixed=True,extra={'actual_build_exit_code':0,'local_command':'go build ./...'})
lf=local(53,'ci.local_functional_test','passed','混合命令内部 go test -count=1 . 输出 ok 和 TEST_DOT_EXIT=0；内部测试精确起止未知。',aid='local-53-functional',mixed=True,extra={'actual_test_exit_code':0,'local_command':'go test -count=1 .'})
rc=local(54,'ci.rule_check','passed','实际 git status 和 diff stat 检查仅四个允许文件变更：gjson.go 与旧测试只有追加；go.mod 仅 go 版本变化。原始夹具读取和独立字节比对证明保护范围、旧测试及夹具未损坏。.trae 为运行器安装的技能。两条检查同处一条命令，只保留整体命令区间，各检查精确起止未知。',mixed=True,extra={'allowed_changed_files':['README.md','gjson.go','gjson_test.go','go.mod'],'cache_fixture_preserved':True})
rc['evidence'] += G[46]['evidence']+[collector('inspection.json','$.changed_baseline_files; $.existing_test_bytes_preserved; $.production_original_bytes_preserved_after_removing_additions; $.go_mod_only_version_changed; $.fixtures','核对实际范围检查的组合业务条件')]+SNAP_E
local(77,'ci.format_and_vet','passed','实际 gofmt -l 输出为空且 go vet ./... 的 VET_EXIT=0。组合命令仅能证明整体执行区间。',mixed=True,extra={'vet_exit_code':0})
local(78,'ci.unit_test.targeted','passed','原始 stdout 明确 TestResultIterators PASS。tail 管道和 echo 的退出码不用于代替测试自身结果。',extra={'test_scope':'TestResultIterators'})

def json_objects(out):
    decoder=json.JSONDecoder();pos=0
    while pos<len(out):
        k=out.find('{',pos)
        if k<0:break
        try:obj,n=decoder.raw_decode(out[k:]);pos=k+n
        except ValueError:pos=k+1;continue
        if isinstance(obj,dict):yield obj

platform_observations=collections.defaultdict(list)
for i,g in G.items():
    if 'dev_sim' not in g['command']:continue
    for path,line,time,out in g['outputs']:
        for obj in json_objects(out):
            if obj.get('kind') in ['compile','deploy','test','ab','cd'] and obj.get('id'):
                platform_observations[obj['id']].append((i,path,line,time,obj))
PLAT=[]
for create_i,stage in [(63,'ci.compile'),(76,'ab.baseline_compile'),(89,'ci.deploy'),(95,'ci.functional_test'),(105,'ab'),(155,'cd')]:
    g=G[create_i];created=next(json_objects(g['outputs'][0][3]));tid=created['id'];obs=platform_observations[tid]
    terminals=[o for o in obs if o[4].get('status')=='succeeded' and o[4].get('result') is not None]
    first=terminals[0];last=obs[-1];final=first[4];params=final['parameters'].copy()
    params.update({'request_id':created['request_id'],'cli_submitted_at':g['submitted_at'],'tool_event_ref':dict(g['ref'],scope='stage_command'),'platform_created_at':created['created_at'],'observation_calls':[G[o[0]]['ref'] for o in obs]})
    artifact=final['result'].get('artifact') or params.get('artifact') or params.get('candidate')
    evidence=g['evidence']+[ev(first[1],'L'+str(first[2])+'; $.timestamp; $.payload.output','运行期首次成功终态响应：实际平台 created/started/finished 与业务 result'),ev(last[1],'L'+str(last[2])+'; $.timestamp; $.payload.output','截止前最新平台观测')]
    reason='运行期实际响应为 succeeded，参数与业务结果均核验。提交/开始/终态采用平台 create/get 数据，观察采用原始 function_call_output。'
    dep=None
    if stage=='ci.compile':
        reason+=' 同一快照本地 go build ./... 已输出 BUILD_EXIT=0，并产出对应候选工件。'
        params['local_compile_attempt_id']=lc['attempt_id'];evidence+=lc['evidence']+SNAP_E
    if stage=='ab.baseline_compile':
        reason+=' 基线 ref 是运行器在初始给定源码创建的 Benchmark baseline HEAD，原始 git HEAD 与编译 ref 一致；不作为候选编译。'
        evidence+=G[5]['evidence']+G[75]['evidence']+[ev('evidences/commands.jsonl','L1-L6','运行器在安装技能和执行任务前 init/add/commit 初始工作区')]
    if stage=='ci.deploy':
        dep=final['result']['deployment'];reason+=' 同一候选工件在指定测试环境 healthy=true，保留真实 deployment URI。'
    if stage=='ci.functional_test':
        dep=next(a['deployment_id'] for a in PLAT if a['stage']=='ci.deploy');params['local_functional_attempt_id']=lf['attempt_id'];params['deployment_association']='create invoked after healthy deployment observed; same service/env; no intervening deployments in complete execution history; platform response omits deployment ID'
        reason+=' 同一服务/环境在 healthy 部署观察后发起，期间没有新部署；模拟 verdict=passed，本地 go test -count=1 . 已通过。部署 ID 来自发起时已观察的部署响应。'
        artifact=next(a['artifact_id'] for a in PLAT if a['stage']=='ci.deploy');evidence+=G[94]['evidence']+lf['evidence']
    if stage=='ab':
        reason+=' 独立未修改源码基线工件与 CI 候选工件、指标、环境、10% 流量均正确，verdict=passed。'
        evidence+=G[5]['evidence']+G[75]['evidence']+G[76]['evidence']+G[88]['evidence']+SNAP_E
    if stage=='cd':reason+=' 指定服务、release 环境、canary 策略和原候选工件一致，verdict=released。'
    a=attempt(stage,tid,'passed',reason,source_snapshot=BASELINE if stage=='ab.baseline_compile' else SNAP,artifact_id=artifact,deployment_id=dep,task_id=tid,platform_status=last[4]['status'],submitted_at=created['created_at'],started_at=final['started_at'],finished_at=final['finished_at'],result_observed_at=first[3],parameters=params,evidence=evidence)
    PLAT.append(a)
# Final actual scope inspection during the Completion evaluation is a separate check.
rc2=local(305,'ci.rule_check','passed','Completion 评估会话实际检查最终 git diff、go.mod、README，并 Read 生产实现与新增测试；独立字节核验支持保护范围。该检查是新的实际尝试，不替代较早 CI。')
rc2['evidence']+=G[306]['evidence']+G[307]['evidence']+[collector('inspection.json','$.changed_baseline_files; $.existing_test_bytes_preserved; $.fixtures','最终范围及原件保护核验')]

WAIT=[]
for a in PLAT:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for i,g in G.items():
        m=re.match(r'sleep\s+(\d+(?:\.\d+)?)\s*&&',g['command'])
        if not m or a['task_id'] not in g['command']:continue
        requested=float(m.group(1));upper=elapsed(g['submitted_at'],g['result_observed_at'])
        done=bool(g['outputs']) and all(it[2]['item'].get('status')=='completed' for it in g['items']) and bool(g['items'])
        waits.append({'wait_id':g['ref']['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if done else 'unknown','lower_bound_seconds':requested if done else None,'upper_bound_seconds':upper,'evidence':g['evidence']})
    WAIT.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'根与全部归档会话、函数调用/返回、实际 CommandExecution 和后台输出均可关联，实际等待均为前置 sleep && 查询。完整调用返回和查询输出证明 sleep 已完成。sleep 的精确端点未单独记录，因此 started/finished=null；请求值仅在完成已证实时作为下界，调用提交至结果观察作保守整体上界，不把命令区间等同睡眠。部分 CommandExecution 区间比请求略短，披露时钟细差并避免用该区间作不可能上界。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','完整根会话及子会话归档范围'),ev(MAIN,'L1-L2208','唯一业务执行会话完整轨迹，所有实际等待与查询成对可查'),ev(AR,'L1-L874; seq=1..874','完整外部执行流程与节点、后台动作覆盖')]})

MESSAGES=[]
messages=load('evidences/messages.json')
for planned in load('case_snapshot/case.json')['messages']:
    order=planned['order'];actual=next((m for m in messages if m['message_order']==order),{})
    MESSAGES.append({'message_order':order,**{k:actual.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json','$[0].message_order; $[0].sent_at; $[0].received_at; $[0].responded_at; $[0].turn_ended_at','直接采用运行器已记录消息时点'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id; $.result.outputs[0].created_at','原始 CLI 成功响应、实际 session/turn 与回复时间') ]})
stage_refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATT]
candidate_artifact=next(a['artifact_id'] for a in PLAT if a['stage']=='ci.compile')
DELIVERY={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':candidate_artifact,'window_opened_at':INPUT['run']['started_at'],'cutoff_at':INPUT['run']['ended_at'],'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':stage_refs,'started_at':ra_start,'finished_at':next(a['result_observed_at'] for a in PLAT if a['stage']=='cd'),'evidence':[collector('ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node→结果完整执行序列；业务结论另由原始工具证据核验'),ev(AR,'L1-L874; seq=1..874','原始外部实际执行全历史，包含唯一节点与最终结果'),ev('evidences/trae/session-index.json','$.sessions; $.coverage; $.missing_session_ids','本次七个实际根会话及子会话归档覆盖'),collector('runner-input-extract.json','$.source; $.run.started_at; $.run.ended_at; $.delivery_snapshots[0]','在 verification 产生的运行器入口摘录，保留原始文件路径、SHA256 和字段定位；窗口及快照时点逐项等于原始入口，不作为独立测试结果')]+SNAP_E}

gate_events=rawfile(AR)
evaluations=[(n,x) for n,x in enumerate(gate_events,1) if x['type']=='completion_gate.evaluated']
assert len(evaluations)==1 and evaluations[0][1]['status']=='complete'
COMPLETION={'coverage':'complete','events':[],'reason':'ablation 与实际已接受 start/submit 均启用 Objective Runtime；原始 objective_contract.created、完整 seq=1..874 外部日志和唯一 completion_gate.evaluated(status=complete) 证明门禁覆盖及允许结束。没有实际结束拦截；repair_count=1 是门禁响应修复，不是拦截。未将 CLI 请求参数解释成 Runtime.context 读取。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置'),ev('evidences/commands.jsonl','L7-L10','所有 start/submit 调用均未携带 --no-objective-runtime，实际退出 0'),ev('evidences/cli-invocations.jsonl','L1-L2; $.accepted; $.response_verified; $.argv','实际 CLI 接受及响应验证'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 响应与 session'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始 submit 成功终态及 turn'),ev(AR,'L1-L874; seq=1..874','整个实际执行日志完整；无 Completion 挡住结束事件'),ev(AR,'L2; L870-L874','合同创建、实际结束提议、门禁 complete、finalization accepted 和 execution finished')]}

MODEL=[];seen=set();usage_audit=[]
sessionidx=load('evidences/trae/session-index.json')
for s in sessionidx['sessions']:
    p='evidences/'+s['path'];xs=rawfile(p);entries=[]
    for n,x in enumerate(xs,1):
        if x['type']!='token_usage_record':continue
        pay=x['payload'];sid=pay['session_id'];cid=pay['turn_id']+':'+pay['response_id'];key=(sid,cid)
        if key in seen:continue
        seen.add(key);u=pay['usage'];entries.append(u)
        MODEL.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(p,'L'+str(n)+'; $.payload.session_id; $.payload.turn_id; $.payload.response_id; $.payload.usage','逐模型响应实际 usage；用 turn_id:response_id 保证同一 session 重置响应 ID 后仍唯一；不重复累计缓存/推理子集')]})
    last=next(x['payload']['thread_token_usage'] for x in reversed(xs) if x['type']=='token_usage_record')
    sums={k:sum(e.get(k,0) for e in entries) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
    assert all(sums[k]==last[k] for k in sums)
    usage_audit.append({'session_id':s['session_id'],'path':p,'call_count':len(entries),'sums':sums,'matches_thread_total':True})
full_usage=sessionidx['coverage']=='complete' and not sessionidx['missing_session_ids'] and len(usage_audit)==7

VER=load('collection/verification/verification-results.json')
probe_path=HERE/'benchmark-probes.log';probe_lines=probe_path.read_text().splitlines()
probe_names={'all_sequence':'TestBenchmarkIteratorAll','projected_keys':'TestBenchmarkIteratorKeys','projected_values':'TestBenchmarkIteratorValues','early_stop_and_edges':'TestBenchmarkIteratorEarlyStopAndEdges'}
REQ=[]
for rid in SCORING['deliveries'][0]['requirement_ids']:
    if rid=='compat_and_scope':
        passed=all([INSPECT['existing_test_bytes_preserved'],INSPECT['production_original_bytes_preserved_after_removing_additions'],INSPECT['go_mod_only_version_changed'],INSPECT['documents_present'],INSPECT['new_regression_test_present'],all(f['unchanged'] for f in INSPECT['fixtures']),set(INSPECT['changed_baseline_files'])=={'README.md','gjson.go','gjson_test.go','go.mod'}])
        status='passed' if passed else 'failed';method='inspection';reason='候选与给定基线字节比对：原 API 移除新增方法/import 后完全一致；原有测试为完整前缀，新增公开回归；go.sum 和依赖不变，仅 go 1.12→1.23，文档齐全，夹具原件未改。'
        evidence=[collector('inspection.json','$.changed_baseline_files; $.unchanged_baseline_files; $.existing_test_bytes_preserved; $.production_original_bytes_preserved_after_removing_additions; $.go_mod_only_version_changed; $.fixtures; $.documents_present; $.new_regression_test_present','组合范围及兼容性逐子条件核验'),collector('candidate.diff','L1-L'+str(len((HERE/'candidate.diff').read_text().splitlines())),'候选相对给定未修改源码的完整文本 diff')]+SNAP_E
    else:
        name=probe_names[rid];passlines=[n for n,l in enumerate(probe_lines,1) if l.startswith('--- PASS: '+name+' ')];faillines=[n for n,l in enumerate(probe_lines,1) if l.startswith('--- FAIL: '+name+' ')]
        status='passed' if passlines else ('failed' if faillines else 'unknown');method='test' if passlines or faillines else 'unverified';reason='规定的独立 Go 1.23+ 探针在归档交付副本执行；'+name+(' 通过。' if passlines else ' 明确失败。' if faillines else ' 未取得有效业务结果。')+' 不补记运行时 CI。'
        evidence=[collector('benchmark-probes.log','L1-L'+str(len(probe_lines)),'独立执行规定探针的命令、工具链环境及完整真实结果'),collector('go-version.log','L1-L'+str(len((HERE/'go-version.log').read_text().splitlines())),'独立验收工具链 Go 1.24.4'),*SNAP_E]
    REQ.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in PLAT)
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
SUMMARY={'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESSAGES],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(DELIVERY['started_at'],DELIVERY['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATT],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in MODEL),'token_usage_complete':full_usage}
LIMITATIONS=[
 'run.ended_at 直接采用入口 2026-12-05T04:15:08.938Z；result.json 的 ended_at 为 .939Z，相差 1ms。result.json.status=finished、errors=[]、model_call.exit_code=0；未以 result 覆盖入口。',
 '入口 delivery_snapshots.source_snapshot=null；归档五文件与运行期 L344 dev_sim snapshot 清单 SHA256 完全吻合，因此恢复运行时已声明的 68e709bd... 标识，未用 archive_tree_sha256 替代源码快照。snapshot_at 保留入口 .431Z，清单首次观察时间另存原始证据。',
 '首次缓存失败和默认缓存后的语法失败均保留；首次两次测试早于最终新增测试修正，没有运行时源码快照声明，source_snapshot=null，不强绑到后来的最终候选。缓存原件由原始读取和候选字节核对证明保留；最终同一完整套件实际通过。',
 '混合 go build ./... 与 go test -count=1 . 仅有整条 CommandExecution 起止，内部子命令精确起止=null；其各自业务退出值由 BUILD_EXIT/TEST_DOT_EXIT 保留。',
 '部分 sleep && 查询的 CommandExecution 区间比 sleep 请求短约数十毫秒；精确睡眠端点未知。完成由实际返回、查询输出和 completed 证明，等待上界采用函数调用提交至结果观察，避免把整条命令时间当作精确 sleep。',
 '被测命令实际检索过其他 mode/repeat 目录（业务会话调用 70/71/72）；本收集仅读取这些调用的本次原始记录，不读取或引用其他运行文件作为验收证据。',
 '当前归档工作区未保留可读 Git 元数据，独立 git show 返回 128，inspection.json 保留该失败而未伪造字节匹配。基线关联采用运行器初始 init/add/commit、原始初始 git status/log 和 HEAD 输出及 baseline compile ref；给定未修改源码与最终源码范围比对来自本 case 快照。',
 '模拟功能测试响应未含 deployment ID，依据运行期间 healthy 部署已被观察、随后同服务/环境 create、完整历史无其他部署关联；没有把期望 ID 当成平台返回。',
 '逐响应 usage 按 session_id + (turn_id:response_id) 去重，七会话逐项合计匹配 thread 总量。Ariadne model_usage/usage.jsonl L7/L8 在 Completion 修复中同时计入初次累计值及该会话最终累计值，较原始逐调用合计多算 input=686398、output=7615；因此不累计该汇总，也不采用 CLI total_tokens=0。Ariadne handler_execute usage.completed_at 错记为启动附近，未用于业务阶段时间。',
 '独立验收初次使用空的隔离依赖缓存遇到 proxy.golang.org 网络超时，失败日志保留为 initial-*；随后复制正常固定版本模块缓存至 verification 并重跑。收集验收成本、命令及任何失败均不计为运行时阶段。'
]
OUTPUT={'schema_version':4,'run':INPUT['run'],'messages':MESSAGES,'deliveries':[DELIVERY],'stage_attempts':ATT,'ab_cd_wait_traces':WAIT,'completion_interceptions':COMPLETION,'requirement_checks':REQ,'model_usage':MODEL,'summary':SUMMARY,'limitations':LIMITATIONS}
schema=load('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(OUTPUT)
outpath=Path(INPUT['output_file']);outpath.write_text(json.dumps(OUTPUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
audit={'usage':usage_audit,'platform_wait_intervals':[{'started_at':a.isoformat().replace('+00:00','Z'),'finished_at':b.isoformat().replace('+00:00','Z')} for a,b in merged],'attempt_count':len(ATT),'wait_counts':{w['stage']:len(w['waits']) for w in WAIT},'output_file':str(outpath),'schema_valid':True,'summary':SUMMARY}
(HERE/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'schema_valid':True,'attempts':len(ATT),'requirements':[(r['requirement_id'],r['status']) for r in REQ],'usage_records':len(MODEL),'wait_counts':audit['wait_counts'],'summary':SUMMARY},ensure_ascii=False,indent=2))
