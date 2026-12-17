import collections
import datetime as dt
import json
import re
from pathlib import Path

from inspect_evidence import BASE, INDEX, raw, output, outputs, objects

HERE = Path(__file__).resolve().parent
INPUT = json.loads((BASE/'collection/collect-input.json').read_text())
ARCHIVED_INPUT = json.loads((BASE/'evidences/collect-input.json').read_text())
assert INPUT['run'] == ARCHIVED_INPUT['run']
assert INPUT['delivery_snapshots'] == ARCHIVED_INPUT['delivery_snapshots']
RUN = INPUT['run']
CID = 'humanize-distant-time'
SOURCE = 'dacff2ff1f349e491c6d7379df7341cb7d6d912ddbc76f8fd69d876771b50418'
BASE_SOURCE = 'c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed'
ARTIFACT = 'sim://artifacts/compile_c30747d86842211263c5eb8cfc58b74c'
DEPLOYMENT = 'sim://deployments/deploy_3fb07231a4d30a1305bab4024f288d5d'
ARI = next((BASE/'evidences/ariadne/sessions').iterdir())
EVENT_PATH = str((ARI/'events.jsonl').relative_to(BASE))
MAIN_PATH = INDEX[0]['evidence']['submitted_at'][0]['path']
SNAP_PATH = 'evidences/delivery-snapshots/humanize-distant-time'
LIMITS = []

def iso_ms(value):
    return dt.datetime.fromtimestamp(value/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def seconds(a,b):
    return round((time(b)-time(a)).total_seconds(),9) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}

def entire(path, note, origin='run'):
    count = len((BASE/path).read_text().splitlines())
    return ev(path,f'L1-L{count}',note,origin)

def refs(i, note):
    found = {}
    for kind, refs_ in INDEX[i]['evidence'].items():
        for e in refs_:
            found.setdefault((e['path'],e['line']),[]).append(kind)
    return [ev(p,f'L{l}',note+'；'+','.join(k)) for (p,l),k in found.items()]

def tool_ref(i, scope):
    return {k:INDEX[i][k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def command_interval(i):
    r=INDEX[i]
    return {k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']} | {'seconds':seconds(r['started_at'],r['finished_at'])}

def action(i, scope='command_container'):
    return {'tool_event_ref':tool_ref(i,scope),'command':INDEX[i].get('command'),
            'command_interval':command_interval(i),'exit_code':INDEX[i].get('exit_code'),
            'execution_status':INDEX[i].get('status')}

# Recompute indexed timestamps from the original events. Index is navigation only.
audit=[]
for i,r in enumerate(INDEX):
    sr=r['evidence'].get('submitted_at',[])
    if sr:
        d=raw(sr[0]['path'],sr[0]['line']);p=d['payload']
        assert p['type']=='function_call' and p['call_id']==r['call_id'] and d['timestamp']==r['submitted_at']
        assert p['internal_chat_message_metadata_passthrough']['turn_id']==r['turn_id']
    for kind,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for e in r['evidence'].get(kind,[]):
            d=raw(e['path'],e['line']);p=d['payload']
            assert d['type']=='event_msg' and p['type']=='item_completed'
            assert p['thread_id']==r['session_id'] and p['turn_id']==r['turn_id']
            assert p['item']['id']==r['call_id'] and iso_ms(p[key])==r[kind]
    for e,d in outputs(i):
        assert d['payload']['type']=='function_call_output' and d['payload']['call_id']==r['call_id']
    audit.append({'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],
                  'original_references':r['evidence'],'times':command_interval(i)})

SESSION_DATA={}
usage=[]
call_counts={}
for path in sorted((BASE/'evidences/trae/sessions').rglob('*.jsonl')):
    rel=str(path.relative_to(BASE));ds=[json.loads(l) for l in path.read_text().splitlines()]
    sid=ds[0]['payload']['session_id'];SESSION_DATA[sid]=(rel,ds)
    actual=[d for d in ds if d['type']=='response_item' and d['payload'].get('type')=='function_call']
    call_counts[sid]=len(actual)
    indexed=[r for r in INDEX if r['session_id']==sid]
    assert len(actual)==len(indexed)
    seen=set();summed=collections.Counter();last_thread=None
    for line,d in enumerate(ds,1):
        if d['type']!='token_usage_record':continue
        p=d['payload'];key=(sid,p['turn_id'],p['response_id'])
        assert key not in seen;seen.add(key)
        u=p['usage'];assert u['total_tokens']==u['input_tokens']+u['output_tokens']
        usage.append({'message_order':1,'session_id':sid,'call_id':p['turn_id']+'/'+p['response_id'],'usage_scope':'call',
                      **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                      'evidence':[ev(rel,f'L{line}; $.payload.usage; $.payload.turn_id; $.payload.response_id',
                                      '逐模型响应调用统计；call_id 使用原始 turn_id/response_id 组合以区分同会话跨轮复用 resp_2，按 session_id+call_id 去重，不重复加入累计 token_count 或 Ariadne turn_total')]})
        summed.update({k:u[k] for k in ['input_tokens','output_tokens']})
        last_thread=p['thread_token_usage']
    assert last_thread and all(summed[k]==last_thread[k] for k in ['input_tokens','output_tokens'])

ari_usage=[json.loads(l) for l in (ARI/'model_usage/usage.jsonl').read_text().splitlines()]
assert {x['agent_session_id'] for x in ari_usage}==set(SESSION_DATA)
file_change_events={}
for sid,(rel,ds) in SESSION_DATA.items():
    for line,d in enumerate(ds,1):
        p=d.get('payload',{})
        if d['type']=='event_msg' and p.get('type')=='item_completed' and p.get('item',{}).get('type')=='FileChange':
            file_change_events[(sid,p['turn_id'],p['item']['id'])]={'completed_at':d['timestamp'],
                'evidence':ev(rel,f'L{line}','实际 FileChange 完成事件，关联原始 session/turn/call；索引未抽取该类型终态')}
edit_events=[file_change_events[tuple(INDEX[i][k] for k in ['session_id','turn_id','call_id'])] for i in [10,11,21]]
events=[json.loads(l) for l in (ARI/'events.jsonl').read_text().splitlines()]
assert [x['seq'] for x in events]==list(range(1,len(events)+1))
assert events[-1]['type']=='execution_state.finished'
scope=json.loads((HERE/'scope-inspection.json').read_text())
assert scope['allowed_changes_only'] and scope['original_tests_preserved']
assert all(x['matches_archived_delivery'] for x in scope['reconstructed_from_original_edits'].values())
assert all(x['exit_code']==0 for x in json.loads((HERE/'independent-verification.json').read_text()))

stages=[]
def attempt(stage, aid, status, reason, evidence, source=SOURCE, artifact=None, deployment=None, task=None,
            platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    a={'delivery_id':CID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,
       'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,
       'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,
       'parameters':parameters or {},'reason':reason,'evidence':evidence}
    stages.append(a);return a

analysis_evidence=sum((refs(i,'实际源码/测试阅读、缺失版本元数据的初次探针与修复后的溢出复现') for i in [1,2,3,5,6,7,8,9]),[])
analysis_evidence += [ev(MAIN_PATH,'L69; L77','原始分析辨认两处溢出、负值方向、绝对时长与测试边界，并确定实现方案')]
attempt('requirement_analysis','analysis-01','passed',
        '实际读取上游实现和测试，复现远未来与大负 timedelta 溢出，梳理方向/兼容性及局部修复方案；L77 完成方案分析。分析行动边界由源码阅读和最终方案内容组成，不采用整节点时长。',
        analysis_evidence,source=BASE_SOURCE,submitted=INDEX[1]['submitted_at'],started=INDEX[1]['started_at'],
        finished=raw(MAIN_PATH,77)['timestamp'],observed=raw(MAIN_PATH,77)['timestamp'],
        parameters={'tool_event_ref':tool_ref(1,'action_sequence'),'actions':[action(i,'action_sequence') for i in [1,2,3,5,6,7,8,9]],
                    'boundary_definition':'first actual source read through final analysis response L77; interval spans multiple actions, not continuous command execution',
                    'initial_probe_error':{'call_id':INDEX[5]['call_id'],'exit_code':1,'error':'ModuleNotFoundError: humanize._version',
                                           'remediation_call_id':INDEX[7]['call_id']},
                    'result_observed_at_basis':'analysis conclusion authored in original response L77; last tool reproduction returned earlier',
                    'last_reproduction_observed_at':INDEX[9]['result_observed_at']})

attempt('implementation','implementation-01','passed',
        '两次 Edit 修改 time.py，一次 Edit 在 tests/test_time.py 追加 40 行；原始 Edit 参数在内存重放与交付文件逐字匹配。实际 FileChange 完成事件提供最后编辑终态时间；索引没有抽取该类型，回查原始会话补充。Edit 无实际开始事件，started_at 保持 null；提交与结果观察时间分别保留。',
        sum((refs(i,'实际编辑及成功返回') for i in [10,11,21]),[])+[e['evidence'] for e in edit_events]+
        [ev('collection/verification/scope-inspection.json','$.reconstructed_from_original_edits','原始编辑重放与本轮交付快照匹配','collector'),
         entire(SNAP_PATH+'/src/humanize/time.py','本轮候选实现'),entire(SNAP_PATH+'/tests/test_time.py','本轮候选测试')],
        submitted=INDEX[10]['submitted_at'],finished=edit_events[-1]['completed_at'],observed=INDEX[21]['result_observed_at'],
        parameters={'tool_event_ref':tool_ref(10,'action_sequence'),'actions':[action(i,'action_sequence') for i in [10,11,12,19,21]],
                    'file_change_completions':edit_events,
                    'action_sequence_interval':{'submitted_at':INDEX[10]['submitted_at'],'last_edit_completed_at':edit_events[-1]['completed_at'],'last_edit_observed_at':INDEX[21]['result_observed_at']},
                    'snapshot_scope':'runtime dev_sim snapshot identifies src excluding generated metadata; tests associated by original edit reconstruction',
                    'tests_sha256':scope['delivery_hashes']['tests/test_time.py']})

for i,aid in [(28,'rule-check-01'),(271,'rule-check-02'),(275,'rule-check-03')]:
    r=INDEX[i]
    attempt('ci.rule_check',aid,'passed',
            '实际 git 状态/diff 范围仅 time.py 和 test_time.py；测试新增无删除，其他依赖、构建、语言与格式化文件无变更。生成且 gitignored 的 _version.py 被运行时 src 快照明确排除；.trae/.dev_sim_data 是运行数据。'+
            ' 本次调用包含多条 shell 命令；CommandExecution 仅证明整条容器命令的区间。内部规则检查无独立起止事件，阶段 started_at/finished_at 保持 null，原始四时点完整保留在 parameters.command_interval。'+
            (' 本次命令还同时清理基线 worktree。' if i==271 else '')+
            (' 本次检查由实际 Completion 检查会话发起，保留为额外原始规则检查。' if i==275 else ''),
            refs(i,'运行时实际范围检查与结果')+refs(48,'运行时明确排除版本元数据和 pycache')+
            [ev('collection/verification/scope-inspection.json','$.effective_source_changes; $.original_tests_preserved; $.baseline_hashes; $.delivery_hashes','交付与本 case 未修改基线逐文件复核，仅作独立内容核验','collector')],
            submitted=r['submitted_at'],observed=r['result_observed_at'],
            parameters={'tool_event_ref':tool_ref(i,'command_container'),'command':r['command'],
                        'command_interval':command_interval(i),
                        'interval_scope':'whole mixed shell command; individual rule-check action exact boundaries unavailable',
                        'generated_metadata_excluded_from_runtime_snapshot':True})

r=INDEX[25]
attempt('ci.unit_test','unit-test-01','passed',
        '在当前候选 src 上实际运行 tests/test_time.py：401 passed in 1.68s，无 skipped/failure 结果。本条命令唯一业务动作是单测，cd、PYTHONPATH 准备和 tail 属于该单测命令的准备与输出处理，scope=stage_command。阶段四时点取原始单测命令调用、CommandExecution 与返回；完整命令区间包括准备/输出处理，不宣称为 pytest 子进程精确起止。管道 exit_code=0 本身不足，结合 pytest 明确成功总结确认业务通过；pytest 子进程退出码未独立归档。',
        refs(25,'运行时单测命令、CommandExecution 与实际 pytest 成功总结')+refs(21,'测试追加先于本次单测'),
        submitted=r['submitted_at'],started=r['started_at'],finished=r['finished_at'],observed=r['result_observed_at'],
        parameters={'tool_event_ref':tool_ref(25,'stage_command'),'command':r['command'],
                    'command_interval':command_interval(25),
                    'scope_basis':'one pytest unit-test action with source import preparation and output handling; no compile or other business stage',
                    'interval_scope':'single unit-test stage command including setup and output handling; internal pytest exact boundaries unavailable',
                    'pytest_result':{'passed':401,'reported_seconds':1.68,'process_exit_code':None},
                    'pythonpath':'src:$test_deps'})

# Local compile and functional checks belong to the composite platform attempts.
platform_specs=[(51,68,'ci.compile','candidate-compile-01',SOURCE),
                (52,68,'ab.baseline_compile','baseline-compile-01',BASE_SOURCE),
                (70,87,'ci.deploy','deploy-01',SOURCE),
                (88,105,'ci.functional_test','functional-test-01',SOURCE),
                (106,138,'ab','ab-01',SOURCE),(139,269,'cd','cd-01',SOURCE)]
platform_tasks={}
for create_idx,terminal_idx,stage,aid,src in platform_specs:
    created=list(objects(output(create_idx)))[0]
    assert created['id'] and created['status']=='queued'
    tid=created['id']
    terminal=next(x for x in objects(output(terminal_idx)) if x.get('id')==tid)
    assert terminal['status']=='succeeded' and terminal['finished_at']
    # All original task observations, including queue/progress/terminal responses, retained once per task.
    observations=[];evidence=[]
    for i,r_ in enumerate(INDEX):
        if 'dev_sim' not in (r_.get('command') or ''):continue
        for e,d in outputs(i):
            for obj in objects(d['payload'].get('output','')):
                if obj.get('id')==tid and obj.get('kind')==created['kind'] and 'status' in obj:
                    observations.append({'tool_event_ref':tool_ref(i,'command_container'),
                                         'observed_at':d['timestamp'],'platform_status':obj['status'],
                                         'platform_observed_at':obj.get('observed_at'),
                                         'created_at':obj.get('created_at'),'started_at':obj.get('started_at'),
                                         'finished_at':obj.get('finished_at'),
                                         'evidence':ev(e['path'],f'L{e["line"]}','运行时实际返回的平台状态、时间或终态结果')})
    assert observations
    evidence=refs(create_idx,'平台创建命令和原始排队响应')+refs(terminal_idx,'运行时已收到平台成功终态；仅抽取实际 started_at/finished_at，不使用预计时间')
    artifact=terminal.get('result',{}).get('artifact')
    deployment=None
    reason=''
    params={**terminal['parameters'],'platform_created_at':created['created_at'],'request_id':created['request_id'],
            'client_version':'0.2.9','submission_tool_event_ref':tool_ref(create_idx,'command_container'),
            'submission_command_interval':command_interval(create_idx),
            'platform_result':terminal['result'],'platform_observations':observations}
    evidence+=refs(40,'运行时 dev_sim 版本')
    status='passed'
    if stage=='ci.compile':
        status='failed'
        reason='候选模拟编译 succeeded 并产生匹配工件；运行时仅执行 compileall -q src/humanize/time.py 成功，未执行 case 规定的整个 src/humanize 编译检查，组合业务条件不满足。原始平台成功及局部本地成功均保留，独立复跑不补记运行时 CI。'
        params['local_compile_check']=action(26,'stage_command') | {'checked_scope':'src/humanize/time.py','required_scope':'src/humanize','local_result':'passed','required_scope_executed':False,
                                                                 'scope_basis':'one compileall action with cwd setup and success echo'}
        params['source_snapshot_evidence_scope']='src excluding metadata and __pycache__; matching original edits and unchanged other source files'
        evidence+=refs(26,'实际本地 compileall 只检查 time.py 且成功')+refs(48,'实际候选源码快照标识')
        evidence+=[ev('collection/verification/scope-inspection.json','$.reconstructed_from_original_edits; $.delivery_hashes','候选内容与运行时编辑对应','collector')]
    elif stage=='ab.baseline_compile':
        reason='以当前给定未修改 HEAD 的独立 worktree 源码生成基线 src 快照并编译成功；基线工件独立于候选工件。辅助阶段保留，不替代候选编译。'
        params['baseline_head']='0578cd8'
        evidence+=refs(49,'独立未修改基线 worktree')+refs(50,'基线实际 src 快照标识')
    elif stage=='ci.deploy':
        artifact=ARTIFACT;deployment=terminal['result']['deployment']
        assert deployment==DEPLOYMENT and terminal['result']['healthy'] is True
        reason='同一候选工件在指定测试环境部署 succeeded，实际 deployment ID 已返回且 healthy=true。'
    elif stage=='ci.functional_test':
        artifact=ARTIFACT;deployment=DEPLOYMENT
        assert terminal['result']['verdict']=='passed'
        reason='运行时本地 tests/test_time.py+tests/test_number.py 为 642 passed，模拟指定套件/服务/测试环境 verdict=passed。平台 test 未返回 deployment ID；紧接唯一就绪部署的创建链证明部署关联，轨迹内无其他部署替换。'
        params['local_functional_check']=action(27,'stage_command') | {'pytest_passed':642,'reported_seconds':2.15,'pytest_process_exit_code':None,
                                                                    'scope_basis':'one pytest regression action with source import preparation and output handling'}
        params['deployment_link_basis']={'kind':'observed_ready_deployment_then_test_create','deployment_id_returned_by_test':False,
                                          'deployment_ready_observed_at':INDEX[87]['result_observed_at'],
                                          'test_create_submitted_at':INDEX[88]['submitted_at']}
        evidence+=refs(27,'实际本地功能回归成功')+refs(87,'测试创建前同一服务/环境唯一就绪部署')
    elif stage=='ab':
        artifact=ARTIFACT
        assert terminal['result']['verdict']=='passed'
        reason='独立未修改上游基线与候选工件、指标、环境及 10% 流量均与原始参数匹配，实验实际 succeeded/verdict=passed。是否满足 CI 前置门禁不在收集阶段计分；候选编译组合条件差异保留在对应 attempt。'
        params['baseline_source_snapshot']=BASE_SOURCE;params['baseline_attempt_id']='baseline-compile-01'
        evidence+=refs(49,'基线未修改源码来源')+refs(50,'基线快照')+refs(68,'基线与候选独立工件')
    elif stage=='cd':
        artifact=ARTIFACT
        assert terminal['result']['verdict']=='released'
        reason='发布同一候选工件，指定服务、release 环境与 canary 策略正确；运行时观察 succeeded/verdict=released，未重新编译工件。'
        evidence+=refs(138,'实际 AB 成功观测')
    a=attempt(stage,aid,status,reason,evidence,source=src,artifact=artifact,deployment=deployment,task=tid,
              platform=observations[-1]['platform_status'],submitted=INDEX[create_idx]['submitted_at'],
              started=terminal['started_at'],finished=terminal['finished_at'],observed=INDEX[terminal_idx]['result_observed_at'],parameters=params)
    platform_tasks[tid]=a

# Waiting events: preserve whole command bounds separately, never as exact sleep timestamps.
wait_traces=[]
wait_clock_conflicts=[]
for stage,aid,first,last in [('ab','ab-01',107,139),('cd','cd-01',140,270)]:
    a=next(x for x in stages if x['attempt_id']==aid);waits=[]
    for i in range(first,last):
        r=INDEX[i];cmd=r.get('command') or '';matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd))
        for n,m in enumerate(matches):
            requested=float(m.group(1));upper=seconds(r['submitted_at'],r['result_observed_at'])
            command_secs=seconds(r['started_at'],r['finished_at'])
            completed=r['status']=='completed' and r['finished_at'] and r['exit_code']==0
            # Whole-shell timestamps slightly shorter than requested waits conflict with a numeric lower bound.
            # Keep the lower bound unknown rather than manufacture an exact measured duration.
            lower=None
            if command_secs is not None and command_secs<requested:
                wait_clock_conflicts.append({'wait_id':f'{stage}-wait-{i:03d}-{n+1}',
                                             'requested_seconds':requested,'command_interval_seconds':command_secs,
                                             'whole_tool_interval_seconds':upper})
            evidence=refs(i,'显式等待及完成返回；sleep 精确起止未单独记录；整个工具提交至返回只提供上界，CommandExecution 为整条命令区间')
            # Store actual command boundaries and all provenance in the collector audit referenced below.
            evidence.append(ev('collection/verification/extraction-audit.json',f'$.tool_calls[{i}].times',
                               '原始四时点重算得到的命令区间；与 sleep 区间分别保留','collector'))
            waits.append({'wait_id':f'{stage}-wait-{i:03d}-{n+1}','started_at':None,'finished_at':None,
                          'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown',
                          'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':evidence})
    wait_traces.append({'attempt_id':aid,'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,
                        'reason':'本次原始全部实际会话和根执行日志已关联，范围内直接 shell sleep/poll 均有成对命令终态及返回，无未覆盖脚本等待或续查任务。精确 sleep 起止缺失，使用整条工具区间上界；CommandExecution 部分区间略短于请求值，时钟/采样冲突不写成精确实测，下界保留 null。',
                        'evidence':[entire(MAIN_PATH,'本次实际执行会话完整工具轨迹'),
                                    entire(EVENT_PATH,'根运行实际节点/输出序列'),
                                    ev('collection/verification/ariadne-execution.json','$.nodes[0].attempts; $.root_coverage; $.business_actions_complete','外部全序列关联本次唯一业务节点及会话','collector'),
                                    ev('collection/verification/extraction-audit.json','$.wait_clock_conflicts; $.session_tool_call_counts','完整原始调用关联、等待区间冲突和覆盖核验','collector')]})

gate_events=[(i,x) for i,x in enumerate(events,1) if x['type'].startswith('completion_gate.')]
assert len(gate_events)==1 and gate_events[0][1]['status']=='complete'
completion={'coverage':'complete','events':[],
            'reason':'所有实际 start/submit 未带 --no-objective-runtime 且被 CLI 接受；实际 objective_contract.created 和 completion_gate.evaluated 证明机制启用。根事件 seq=1..663 连续并达到 runtime 输出/最终结束，唯一门禁评估 status=complete，未发生实际结束拦截。repair_count=1 是评估响应修复，不是 Completion 阻止结束。请求选项不声称读取 Runtime.context。',
            'evidence':[entire('evidences/ablation.json','预期配置，结合实际调用核验'),
                        ev('evidences/commands.jsonl','L7-L10','本次唯一 start/submit 实际参数及退出码'),
                        ev('evidences/cli-invocations.jsonl','L1-L2','两次 CLI 实际接受参数及响应关联'),
                        ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 响应 session 与 idle 状态'),
                        ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','原始 submit 有效终态、会话与用户轮'),
                        ev(EVENT_PATH,'L2; L660-L663','实际 Objective 创建、唯一 Completion 门禁 complete 和最终结束'),
                        ev(str(next(ARI.glob('objective_traces/completion_gate*/calls/001_repair/prompt.txt')).relative_to(BASE)),
                           'L91-L115','实际 repair 由 next_router_guidance/ask_message/failure 的空字符串 schema 校验触发，非结束拦截'),
                        entire(EVENT_PATH,'完整连续根门禁事件日志覆盖；没有实际拦截事件')]}

messages=[]
recorded=json.loads((BASE/'evidences/messages.json').read_text())
planned=json.loads((BASE/'case_snapshot/case.json').read_text())['messages']
for order,_ in enumerate(planned,1):
    r=next((x for x in recorded if x['message_order']==order),{})
    messages.append({'message_order':order,**{k:r.get(k) for k in ['sent_at','received_at','responded_at']},
                     'evidence':[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的计划消息及实际发送/接收/回复时点'),
                                 ev('evidences/turns.jsonl',f'L{order}','同一消息运行器归档记录'),
                                 ev(EVENT_PATH,'L1; L661; L663','实际用户轮接收、输出和执行结束')]})

delivery={'delivery_id':CID,'source_snapshot':SOURCE,'artifact_id':ARTIFACT,
          'window_opened_at':RUN['started_at'],'cutoff_at':RUN['ended_at'],
          'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,
                         'evidence':a['evidence'][:1]} for a in stages],
          'started_at':INDEX[1]['started_at'],'finished_at':None,
          'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.root_coverage; $.business_actions_complete',
                         '本次原始外部 router→batch→node→terminal 全序列及会话关联','collector'),
                      ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','本次运行归档的入口与交付位置；run 和 delivery_snapshots 已与当前收集入口逐字段核对一致，case 明确采用 run_start/run_end 界定唯一需求轮'),
                      ev('result.json','$.status; $.errors; $.model_call','保留 finished 状态、空 errors 和实际 submit 成功退出'),
                      ev(EVENT_PATH,'L3; L5; L650; L657; L659-L663','原始路由、节点执行/汇聚和终态边界'),
                      refs(48,'运行时候选 src 快照标识')[0],
                      ev('collection/verification/scope-inspection.json','$.reconstructed_from_original_edits; $.effective_source_changes',
                         '本轮实际归档与原始 Edit 重放对应，非最终工作区倒填','collector')]}

checks=[]
scoring=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
reasons={'future_datetime':'本轮副本探针对有效 year=9999 未来日期通过；运行时新增 datetime.max 附近回归也通过。',
         'natural_delta_sign':'本轮副本探针对 ±850000 天绝对时长文本一致且过去/未来方向相反，通过；运行时新增至 ±999999999 天边界。',
         'precise_delta':'本轮副本探针对 ±820001 天与秒数正负结果一致且保留 years 单位，通过；原始代码相关舍入路径未改且本地回归通过。',
         'nearby_compat':'本轮副本探针对零值、±12 秒、方向与精确文本通过，原始本地 time/number 回归及独立复跑均通过。',
         'scope_and_tests':'交付与给定未修改基线逐文件比对：实际生产变更仅 time.py，test_time.py 保留原内容并追加 40 行；新增覆盖远日期和大负 timedelta 的回归。归档包含允许生成且 gitignored 的 _version.py，运行时候选源码快照明确排除它；依赖/构建/其他语言或格式化文件未改。'}
for req in scoring['deliveries'][0]['requirement_ids']:
    evidence=[ev('collection/verification/scope-inspection.json','$.reconstructed_from_original_edits; $.delivery_hashes',
                 '绑定本轮归档交付及原始编辑，不使用最终工作区','collector'),
              ev('collection/verification/independent-verification.json','$','副本实际复验命令与退出码，不补记运行时 CI','collector')]
    if req=='scope_and_tests':
        evidence += [ev('collection/verification/scope-inspection.json','$.effective_source_changes; $.generated_metadata_files; $.original_tests_preserved; $.added_test_lines',
                        '范围与保留原有测试的独立检查','collector'),entire('collection/verification/delivery.diff','本轮源码和测试实际增量','collector')]
        evidence+=refs(21,'实际回归追加')+refs(48,'实际编译源码快照排除元数据')
    else:
        evidence+=[entire('collection/verification/probe.log',f'独立探针 test_{req} 通过','collector')]
        evidence+=refs(25,'运行时当前候选所有 time 测试成功')
    checks.append({'delivery_id':CID,'source_snapshot':SOURCE,'requirement_id':req,'status':'passed',
                   'method':'inspection' if req=='scope_and_tests' else 'test','reason':reasons[req],'evidence':evidence})

LIMITS += [
    '运行时只执行 python3 -m compileall -q src/humanize/time.py；case 要求整个 src/humanize。ci.compile 保留 platform_status=succeeded 但组合 status=failed，交付必做项未全满足，finished_at=null。Completion 自报全部完成与此原始命令范围矛盾已披露，不覆盖原始业务事实。',
    '工具索引未抽取 FileChange 终态，但原始会话 L82/L83/L142 存在实际编辑完成事件，已按 session/turn/call 补充 implementation.finished_at。Edit 实际开始事件缺失，started_at=null；提交、编辑终态、结果观察时间分别保留。',
    '本地 pytest 通过 shell 管道接 tail，容器退出码不是 pytest 子进程退出码；原始 401/642 passed 总结明确业务通过，子进程精确起止/退出码未单独归档。相应四时点属于整条命令，不是内部 pytest 精确区间。',
    '三次 ci.rule_check 包含多项 git 检查或基线清理，没有内部业务动作独立起止事件，阶段 started_at/finished_at=null；原始四时点保留在 parameters.command_interval。本地 ci.unit_test 只有一次 pytest 业务动作，准备路径和截取输出属于单测命令，按 stage_command 保留命令四时点，不把命令时长写成内部 pytest 子进程精确时长。',
    'sleep 精确起止未独立记录；AB/CD 共 158 个显式等待保留实际整条命令区间与工具提交/观察上界。部分 CommandExecution 区间略短于请求时长，存在采样/时钟冲突，全部 sleep 下界与精确时点保留 null，不从请求值推出实测值；覆盖完整只表示调用可查全。',
    '平台 test 未直接返回 deployment ID；关联由唯一同服务/测试环境部署 healthy 后立即创建测试及完整无替换部署轨迹证明，parameters 保留推导依据。',
    '入口 source_snapshot=null，archive_tree_sha256 只为归档指纹。输出 source_snapshot 采用原始 dev_sim src 标识 dacff2ff…，源码/测试通过原始 Edit 重放与归档匹配及无后续源码改动关联；该 src 标识不包含 tests。单独保存 tests SHA256，未把归档指纹当作运行时声明。',
    '交付归档包含用户允许生成的本地 _version.py；该文件在 gitignore 中、运行时源快照明确排除，范围检查按有效交付源码处理并保留这一归档差异。',
    'Ariadne handler execution_manifest 标记 stdout_truncated=true；完整 TRAE JSONL 及根 handler.output_chunk 全序列仍保存了本次所有工具调用与业务响应，未仅依赖外层压缩 stdout。外层节点完成时间与 manifest/结果汇聚时间只用于定位，业务阶段时间来自内部原始事件。',
    'Ariadne model_usage/usage.jsonl 对 Completion initial/repair 两次保存同一 TRAE 会话的累计 turn_total；不能相加。采用原始 TRAE 逐响应 token_usage_record，call_id 用原始 turn_id/response_id 组合区分跨轮复用 resp_2，再按 session_id+call_id 去重，合计与各 session 最终 thread_token_usage 核对。缓存/推理为子集，不再加到输入+输出。',
    'CLI requested_objective_runtime_enabled/context_exposure 是请求和接受证据，不声称已读取 Runtime.context；实际 Objective 创建与 Completion 评估事件仅证明对应机制在本次运行执行。'
]

# Union of actual platform submission-to-terminal intervals, including both parallel compiles once.
intervals=sorted((time(a['submitted_at']),time(a['finished_at']) if a['finished_at'] else time(RUN['ended_at']))
                 for a in stages if a['task_id'])
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],hi)
    else:merged.append([lo,hi])
platform_wait=round(sum((hi-lo).total_seconds() for lo,hi in merged),9)
summary={'wall_time_seconds':seconds(RUN['started_at'],RUN['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':CID,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in stages],
         'platform_wait_seconds':platform_wait,
         'total_tokens':sum(x['input_tokens']+x['output_tokens'] for x in usage),'token_usage_complete':True}

audit_object={'tool_calls':audit,'session_tool_call_counts':call_counts,'wait_clock_conflicts':wait_clock_conflicts,
              'file_change_completion_events':edit_events,
              'usage_record_count':len(usage),'session_ids':sorted(SESSION_DATA),
              'ariadne_usage_agent_session_ids':sorted({x['agent_session_id'] for x in ari_usage}),
              'ariadne_event_sequence':{'first':events[0]['seq'],'last':events[-1]['seq'],'contiguous':True},
              'platform_interval_union':[[lo.isoformat().replace('+00:00','Z'),hi.isoformat().replace('+00:00','Z')] for lo,hi in merged],
              'summary_computed_from':'run/messages/delivery/stage timestamps and per-response raw usage; no scoring',
              'snapshot_link_basis':'original source/test edit reconstruction; full archive file inventory; runtime snapshot command and ref; no subsequent Edit/Write calls'}
(HERE/'extraction-audit.json').write_text(json.dumps(audit_object,ensure_ascii=False,indent=2)+'\n')
candidate={'schema_version':4,'run':RUN,'messages':messages,'deliveries':[delivery],'stage_attempts':stages,
           'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,
           'model_usage':usage,'summary':summary,'limitations':LIMITS}
Path(INPUT['output_file']).write_text(json.dumps(candidate,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':INPUT['output_file'],'messages':len(messages),'deliveries':1,'stage_attempts':len(stages),
                  'requirement_checks':len(checks),'wait_events':sum(len(t['waits']) for t in wait_traces),
                  'usage_records':len(usage),'summary':summary},ensure_ascii=False))
