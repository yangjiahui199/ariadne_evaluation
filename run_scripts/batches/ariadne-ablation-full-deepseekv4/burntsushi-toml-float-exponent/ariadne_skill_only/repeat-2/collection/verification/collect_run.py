import datetime as dt
import json
from pathlib import Path
import re
import hashlib
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R/'collection/collect-input.json').read_text())
D = json.loads((R/'collection/tool-events.json').read_text())['records']
CASE = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
SID = I['sessions'][0]['session_id']
ROOT = 'evidences/ariadne/sessions/'+SID
DEL = CASE['deliveries'][0]['delivery_id']
SNAP = '1c5b4d93f05af4f2f27fb397df34d0c25a1da5a4933fdb8a9498cb79adc45c87'
BASE = '20e635d22e0f086b73e73c6d57989ebd416121d802548eaa58b8608c52d2b38a'
ART = 'sim://artifacts/compile_3050ece5127249301abb2c874efbb07d'
DEP = 'sim://deployments/deploy_59e21790df656090bcf6f522690a3da0'
CACHE = {}
def lines(path):
    if path not in CACHE: CACHE[path] = (R/path).read_text().splitlines()
    return CACHE[path]
def raw(loc): return json.loads(lines(loc['path'])[loc['line']-1])
def ev(path, locator, note, origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def cev(name, locator, note): return ev('collection/verification/'+name, locator, note, 'collector')
def refs(i, purpose='阶段实际调用、命令执行事件及执行方收到的结果'):
    e=D[i]; by={}
    for field,ls in e['evidence'].items():
        for loc in ls: by.setdefault(loc['path'],set()).add(loc['line'])
    return [ev(p, '; '.join('L'+str(n) for n in sorted(ns)),purpose) for p,ns in by.items()]
def output(i):
    return '\n'.join(raw(x)['payload'].get('output','') for x in D[i]['evidence'].get('result_observed_at',[]))
def args(i): return json.loads(raw(D[i]['evidence']['submitted_at'][0])['payload']['arguments'])
def iso_ms(x): return dt.datetime.fromtimestamp(x/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def parsed(x): return dt.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def elapsed(a,b): return round((parsed(b)-parsed(a)).total_seconds(),9) if a and b else None
def command_interval(i):
    e=D[i]; return {k:e[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def tref(i,scope='stage_command'):
    return {k:D[i][k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

# Recheck index navigation against the original archive; never cite the index as run evidence.
audit=[]
for i,e in enumerate(D):
    for loc in e['evidence'].get('submitted_at',[]):
        d=raw(loc); p=d['payload']
        assert p['type']=='function_call' and p['call_id']==e['call_id']
        assert d['timestamp']==e['submitted_at']
        assert p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id',e['turn_id'])==e['turn_id']
    for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for loc in e['evidence'].get(field,[]):
            p=raw(loc)['payload']
            assert p['type']=='item_completed'
            assert p['item']['id']==e['call_id']
            if key in p: assert iso_ms(p[key])==e[field]
    for loc in e['evidence'].get('result_observed_at',[]):
        d=raw(loc); assert d['payload']['type']=='function_call_output' and d['payload']['call_id']==e['call_id']
    audit.append({'tool_event_ref':tref(i,e['scope_hint']), 'command':e['command'],
                  'times':command_interval(i), 'status':e['status'], 'exit_code':e['exit_code'],
                  'evidence':refs(i)})
(V/'event-association-audit.json').write_text(json.dumps({'records':audit,'count':len(audit)},ensure_ascii=False,indent=2)+'\n')

stages=[]
def add(stage, aid, status, reason, evidence, snapshot=SNAP, **kw):
    a={'delivery_id':DEL,'message_order':1,'stage':stage,'attempt_id':aid,
       'source_snapshot':snapshot,'artifact_id':None,'deployment_id':None,'task_id':None,
       'status':status,'platform_status':None,'submitted_at':None,'started_at':None,
       'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':evidence}
    a.update(kw); stages.append(a); return a
main_path=D[2]['evidence']['submitted_at'][0]['path']
analysis=add('requirement_analysis','analysis-1','passed',
    '本轮实际读取编码器、已有编码/解码测试并分析精度、指数合法性、整数浮点、负零和特殊值；L111、L119 的方案与范围/交付拆分可验证需求梳理。边界按相关动作定义，未使用节点外层耗时。',
    refs(2)+refs(14)+[ev(main_path,'L111; L119','兼容性分析、实现步骤和 CI→AB→CD 任务拆分')],
    snapshot=None, submitted_at=D[2]['submitted_at'],started_at=D[2]['started_at'],
    finished_at=json.loads(lines(main_path)[118])['timestamp'],
    parameters={'tool_event_ref':tref(2,'action_sequence'), 'action_call_ids':[D[i]['call_id'] for i in range(2,16)],
                'boundary_kind':'first relevant source read through published analysis at L119',
                'last_tool_result_observed_at':D[15]['result_observed_at']})
implementation=add('implementation','implementation-1','passed',
    '归档候选与本轮三个 encode.go Edit 和最终测试 Write 内容逐字匹配，改用 g 格式并仅在无小数点/指数时补 .0，已实现需求。具体正确性在需求项独立判定。Edit/Write 只有提交及成功返回，无精确执行起止，保留 null。',
    sum((refs(i) for i in [16,17,18,21,24]),[])+[cev('candidate-linkage.json','$','归档源码与本轮实际修改匹配'),ev(I['delivery_snapshots'][0]['path']+'/encode.go','L285-L341','候选浮点输出实现')],
    submitted_at=D[16]['submitted_at'],result_observed_at=D[24]['result_observed_at'],
    parameters={'tool_event_ref':tref(16,'action_sequence'),'action_call_ids':[D[i]['call_id'] for i in [16,17,18,21,24]],
                'action_intervals':[{'call_id':D[i]['call_id'],**command_interval(i)} for i in [16,17,18,21,24]]})
for num,i in enumerate([19,22,25],1):
    out=output(i)
    passed=out.startswith('ok  ') and 'FAIL' not in out
    assert passed or i==22
    add('ci.unit_test','unit-test-'+str(num),'passed' if passed else 'failed',
        ('真实执行 go test -count=1 ./...；输出列出根包通过和全部七个无测试子包，规定范围未被跳过。' if passed else
         '真实 go test 输出 FAIL：新增测试期望遗漏换行且 MaxFloat32 解码超范围；管道 tail 的退出码为 0，不能覆盖内部测试失败。')+
        (' 本次在新增回归之前执行，未有该中间候选的归档快照 ID。' if i==19 else ' 本次失败测试对应修正前的新测试内容，无归档快照 ID。' if i==22 else ' 最终测试 Write 后执行，随后声明的候选快照与交付归档匹配。'),
        refs(i), snapshot=SNAP if i==25 else None, **command_interval(i),
        parameters={'tool_event_ref':tref(i),'command':D[i]['command'],'command_exit_code':D[i]['exit_code'],
                    'test_result': 'passed' if passed else 'failed', 'pipeline_exit_code_does_not_override_test_result':True})

mix=command_interval(26)
build=add('ci.local_build','local-build-1','passed',
    '混合命令先运行 go build ./...，只有构建成功才输出 BUILD OK 并执行功能回归，故本地构建通过。记录 command_interval 为整个混合命令区间，内部构建精确起止未知。',
    refs(26),submitted_at=D[26]['submitted_at'],result_observed_at=D[26]['result_observed_at'],
    parameters={'tool_event_ref':tref(26,'command_container'),'command':D[26]['command'],'command_interval':mix,
                'auxiliary_for':'ci.compile'})
local_ft=add('ci.local_functional_test','local-functional-1','passed',
    '混合命令按要求运行 Encode|Roundtrip|RoundTrip|Toml 回归，根包 ok；tail 退出码结合测试自身 ok 判断。整个命令的起止不能作为内部功能测试精确起止。',
    refs(26),submitted_at=D[26]['submitted_at'],result_observed_at=D[26]['result_observed_at'],
    parameters={'tool_event_ref':tref(26,'command_container'),'command':D[26]['command'],'command_interval':mix,
                'auxiliary_for':'ci.functional_test'})
for num,i in enumerate([27,146,319],1):
    add('ci.rule_check','rule-check-'+str(num),'passed',
        '本轮实际 git diff/stat/status 核验变更范围；生产变更只涉及 encode.go 浮点输出，新增独立回归，运行配置 .trae/.dev_sim_data 为非生产产物。全文件比较进一步核实未修改解码器、依赖、构建规则、现有测试和外部语料。该调用含多个检查、echo 和输出处理，CommandExecution 起止只证明整条命令区间，不能作为规则检查阶段的精确起止；阶段 started_at/finished_at 保留 null，提交和结果观察时间分别取原始调用/返回。',
        refs(i,'原始调用、混合检查命令的整体执行区间及实际返回结果；整体区间不等于规则检查阶段精确起止')+[cev('scope-inspection.json','$.changes; $.scope_passed','独立比对与运行时范围检查一致'),cev('scope.diff','entire file','全部生产代码差异')],
        submitted_at=D[i]['submitted_at'],result_observed_at=D[i]['result_observed_at'],
        parameters={'tool_event_ref':tref(i,'command_container'),'command':D[i]['command'],
                    'command_interval':command_interval(i),'timing_scope':'whole command only; exact internal stage boundaries unavailable'})

platform=[]
for stage,create_i,terminal_i in [('ci.compile',50,64),('ab.baseline_compile',51,64),('ci.deploy',65,76),('ci.functional_test',77,92),('ab',95,136),('cd',139,312)]:
    created=json.loads(output(create_i)); assert created['status']=='queued'
    terminal=output(terminal_i);assert 'status succeeded' in terminal
    params=dict(created['parameters'])
    result_line=next(x[7:] for x in terminal.splitlines() if x.startswith('result ') and (params.get('ref','') in x if stage in ['ci.compile','ab.baseline_compile'] else True))
    result=json.loads(result_line)
    aid=created['id'];artifact=(result.get('artifact') if 'compile' in stage else ART)
    evidence=refs(create_i,'本次平台实际创建响应、task_id 和实际参数')+refs(terminal_i,'执行方在运行期间观察到平台成功与业务结果')
    started=None
    if 'compile' in stage:
        rows=[json.loads(l) for l in output(54).splitlines() if l.startswith('{')]
        live=next(x for x in rows if x['id']==aid);started=live['started_at']; evidence+=refs(54,'运行期间 status 返回真实 started_at')
    if stage=='ci.compile':
        reason='同一候选 go build ./... 成功；dev_sim 编译终态 succeeded，工件 ref 与运行时快照一致。'
        params['local_build_attempt_id']=build['attempt_id'];evidence+=refs(26)+refs(48)
    elif stage=='ab.baseline_compile':
        reason='实际独立基线编译 succeeded，ref 来自本 run 的 git archive HEAD 基线及 snapshot；保留为辅助阶段，不替代候选编译。'
        evidence+=refs(49);params['baseline_source']='git archive HEAD of initialized Benchmark baseline'
    elif stage=='ci.deploy':
        assert result['healthy'] is True and result['artifact']==ART
        reason='同一候选工件部署到规定测试环境成功且 healthy=true，deployment 使用响应实际标识。'
    elif stage=='ci.functional_test':
        assert result['verdict']=='passed'
        reason='本地规定功能回归通过；平台规定 suite/env/service 的模拟测试 verdict=passed。创建响应未返回 deployment ID，以此前已就绪的同一服务/环境唯一部署和发起时无替代部署的完整动作轨迹关联。'
        params['local_functional_attempt_id']=local_ft['attempt_id'];params['deployment_association']='preceding successful deployment for the same service/env; no intervening deployment'
        evidence+=refs(26)+refs(76)
    elif stage=='ab':
        assert result['verdict']=='passed'
        reason='未修改基线的独立工件与 CI 候选工件正确，实际 metric/env/traffic_percent 与 case 相符，原始 AB verdict=passed。'
        evidence+=refs(49)+refs(64)+refs(92)
    else:
        assert result['verdict']=='released' and result['artifact']==ART
        reason='CD 发布 CI/AB 验证过的同一工件；实际 service/env/strategy 正确，运行期间观察到 succeeded 和 verdict=released。'
        evidence+=refs(136)
    reason+=' 终态查询仅投影状态和 result，未保留 finished_at，不能用预计结束或归档 simulation.finishes_at 补齐；'+('非编译阶段的 started_at 同样无实际响应证据。' if started is None else 'started_at 来自实际运行 status 响应。')
    params.update({'tool_event_ref':tref(create_i,'command_container'), 'cli_command':D[create_i]['command'],
                   'cli_command_interval':command_interval(create_i),'platform_created_at':created['created_at'],
                   'result':result,'terminal_query_call_id':D[terminal_i]['call_id'],
                   'client_version':'0.2.9','finished_at_evidence':'not present in projected get response'})
    evidence+=refs(38,'实际运行 dev_sim 客户端版本')
    a=add(stage,aid,'passed',reason,evidence,snapshot=BASE if stage=='ab.baseline_compile' else SNAP,
          artifact_id=artifact,deployment_id=DEP if stage in ['ci.deploy','ci.functional_test'] else None,
          task_id=aid,platform_status='succeeded',submitted_at=created['created_at'],started_at=started,
          result_observed_at=D[terminal_i]['result_observed_at'],parameters=params)
    platform.append(a)

waits=[]
for stage,ci,ti in [('ab',95,136),('cd',139,312)]:
    attempt=next(x for x in platform if x['stage']==stage)
    ww=[]
    for i,e in enumerate(D):
        m=re.match(r'^sleep\s+(\d+)(?:;|\s|$)',e['command'])
        if not m or e['session_id']!=D[ci]['session_id']:continue
        if parsed(e['submitted_at']) < parsed(D[ci]['submitted_at']) or parsed(e['submitted_at']) > parsed(D[ti]['result_observed_at']):continue
        assert e['status']=='completed' and e['finished_at']
        upper=elapsed(e['started_at'],e['finished_at'])
        ww.append({'wait_id':e['call_id'],'started_at':None,'finished_at':None,
                   'requested_seconds':int(m[1]),'execution_status':'completed',
                   'lower_bound_seconds':None,'upper_bound_seconds':upper,
                   'evidence':refs(i,'实际顺序命令 '+e['command']+'；命令区间 '+str(e['started_at'])+' 至 '+str(e['finished_at'])+' 是 sleep 的整体上界，sleep 精确起止不可分；请求值不作为测量值')})
    waits.append({'attempt_id':attempt['attempt_id'],'task_id':attempt['task_id'],'stage':stage,
                  'coverage':'complete','waits':ww,
                  'reason':'根与实际恢复会话均已归档，所有显式 sleep 是单次 sleep 后 date/echo 的命令，成对调用/CommandExecution/返回均可查全，无未终态等待或隐藏循环；该任务的连续轮询和同一 TRAE 会话两轮已覆盖。记录实际命令区间上界，不把整个命令区间当作 sleep 精确时间。部分命令实测约比请求少 0.1 秒，故不以请求值补下界。',
                  'evidence':refs(ci)+refs(ti)+[ev('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','根/实际会话归档覆盖，无缺失会话'),ev(main_path,'L1-L'+str(len(lines(main_path))),'本 run 实际执行和恢复会话全范围，所有等待命令可查全')]})

# Retain every declared message using runner-recorded timestamps.
M=json.loads((R/'evidences/messages.json').read_text())
messages=[]
for cm in json.loads((R/'case_snapshot/case.json').read_text())['messages']:
    m=next((m for m in M if m['message_order']==cm['order']),{})
    messages.append({'message_order':cm['order'],**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},
                     'evidence':[ev('evidences/messages.json','$[0]','运行器实际消息发送、接收与回复时间'),ev('evidences/turns.jsonl','L1','对应本轮 turn_id、CLI 返回边界及退出码'),ev(ROOT+'/events.jsonl','L1; L824; L825; L826','原始接收、输出和结束事件')]})
gate_events=[(n,json.loads(s)) for n,s in enumerate(lines(ROOT+'/events.jsonl'),1) if 'completion_gate' in json.loads(s).get('type','')]
blocked=[(n,d) for n,d in gate_events if d.get('status') in ['blocked','incomplete'] and d.get('type') in ['completion_gate.evaluated','completion_gate.blocked']]
assert not blocked
completion={'coverage':'complete','events':[],
            'reason':'start/submit 均未带 --no-objective-runtime，CLI 接受并返回相同 session 和有效 turn 终态；实际 objective_contract.created 与 completion_gate.evaluated 证实门禁启用。完整 seq=1..826 事件序列只有一次 end 后门禁评估，status=complete；repair 是响应格式修复且未拦截执行方结束，不计拦截。',
            'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置，仅作辅助'),ev('evidences/commands.jsonl','L7-L10','实际 start/submit 参数与退出码'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 已接受的参数、响应核验和 session'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始有效 start 响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn','原始提交终态和对应会话/轮次'),ev(ROOT+'/events.jsonl','L1-L826; L2; L822-L826','完整运行日志覆盖、目标契约、结束决策和实际 Completion 通过'),ev(ROOT+'/objective_traces/completion_gate_cc97fc3182bc42929cb0a97bfefdb147/trace.json','$','门禁实际初始及 repair 调用，不代表拦截事件')]}

# Turn-level deltas avoid counting resumed session cumulative totals twice.
usage=[];usage_audit=[]
index=json.loads((R/'evidences/trae/session-index.json').read_text())
for session in index['sessions']:
    path='evidences/'+session['path']; groups={};tid=None
    for n,s in enumerate(lines(path),1):
        d=json.loads(s);p=d.get('payload',{})
        t=p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id') or (p.get('turn_id') if p.get('type') in ['turn_context','task_started','task_complete'] else None)
        if t:tid=t
        if p.get('type')=='token_count':
            u=p['info']['total_token_usage'];assert tid
            groups[tid]=(n,u)
    previous={};previous_line=None
    for turn,(n,u) in groups.items():
        fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
        delta={k:u.get(k)-previous.get(k,0) if u.get(k) is not None else None for k in fields}
        assert all(v is None or v>=0 for v in delta.values())
        loc='L'+str(n)+' $.payload.info.total_token_usage'
        if previous_line:loc+='; subtract L'+str(previous_line)+' $.payload.info.total_token_usage'
        usage.append({'message_order':1,'session_id':session['session_id'],'call_id':turn,'usage_scope':'turn',**delta,
                      'evidence':[ev(path,loc,'真实 token_count 累计统计按本会话各实际 turn 的增量采集；缓存/推理为子集，未重复相加。call_id 使用原始 turn_id 表示整轮统计。')]})
        usage_audit.append({'session_id':session['session_id'],'turn_id':turn,'terminal_token_event_line':n,'previous_line':previous_line,'delta':delta})
        previous=u;previous_line=n
assert set(x['session_id'] for x in usage)==set(index['root_session_ids']) and not index['missing_session_ids']
(V/'usage-deduplication.json').write_text(json.dumps({'turns':usage_audit,'method':'per-session cumulative token_count differences at actual turn boundaries; no additional Ariadne aggregate usage added'},indent=2)+'\n')

verify=json.loads((V/'independent-verification.json').read_text())['commands']
vr={x['name']:x for x in verify}
assert set(vr)=={'local-unit','local-build','local-functional','benchmark-probe','float32-boundary','local-build-retry'}
assert vr['local-build-retry']['exit_code']==0
probe=(V/'benchmark-probe.log').read_text()
checks=[]
mapping={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder',
         'float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
for req in CASE['requirements']['checks']:
    rid=req['id'];test=mapping.get(rid)
    if test:
        assert vr['benchmark-probe']['exit_code']==0 and '--- PASS: '+test in probe
        reason='交付快照隔离副本中 '+test+' 通过，命名测试与命令退出码已归档。'
        status='passed'; method='test'
        evidence=[cev('benchmark-probe.log','entire file; named test '+test,'case 声明探针的独立复验结果'),cev('independent-verification.json','$.commands[3]','真实独立探针命令、起止与退出码')]
        if rid=='float32_encoder' and vr['float32-boundary']['exit_code']!=0:
            status='failed';reason+=' 但同一最终候选在已由本次原始日志证明的有限边界 MaxFloat32 上无法解回原类型；NewEncoder 输出 V = 3.4028235e+38，Decode 报 float32 超范围。组合需求存在明确反例，因此不能仅凭 case 样本探针通过判整项 passed。'
            evidence+=[cev('float32-boundary.log','entire file','实际复现有限 MaxFloat32 Encoder→Decode 反例'),cev('independent-verification.json','$.commands[4]','边界复验命令和失败退出码'),refs(22)[0],ev(main_path,'L172; L173; L177','原始边界失败原因与后续将 MaxFloat32 移出新增测试的修改')]
    else:
        scope=json.loads((V/'scope-inspection.json').read_text())
        assert scope['scope_passed']
        status='passed';method='inspection';reason='全文件 SHA256 比较只有 encode.go 的浮点输出及新增独立 encode_float_test.go 差异；未改变保护文件和依赖。新增自动回归覆盖 float32/64、正负大小值、特殊/普通值语义与往返，原始最终候选单测通过。'
        evidence=[cev('scope-inspection.json','$.changes; $.scope_passed','全部变更范围和保护文件比对'),cev('scope.diff','entire file','生产修改限定浮点格式和小数后缀判断'),ev(I['delivery_snapshots'][0]['path']+'/encode_float_test.go','L1-L157','新增自动回归内容'),*refs(25)]
    evidence.append(cev('candidate-linkage.json','$','需求复验绑定本次交付源码归档和运行时声明的快照'))
    checks.append({'delivery_id':DEL,'source_snapshot':SNAP,'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})

stages.sort(key=lambda x:(x['submitted_at'] or '',x['attempt_id']))
delivery={'delivery_id':DEL,'source_snapshot':SNAP,'artifact_id':ART,
          'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],
          'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in stages],
          'started_at':analysis['started_at'],'finished_at':None,
          'evidence':[cev('ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.evidence','本次 router→batch→node 全历史序列，两次节点接续，引用外部执行证据'),
                      ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','case 截止明确为 run_end，运行器交付归档时点和路径'),
                      ev(ROOT+'/events.jsonl','L3; L5; L372; L379; L381; L383; L813; L820; L822-L826','实际路由、两次节点结果和本轮终态历史'),
                      *refs(48),*refs(64),*refs(312),cev('candidate-linkage.json','$','根据实际运行源码修改将交付归档关联到候选 snapshot/ref，archive_tree_sha256 未当作源代码标识'),
                      ev('result.json','$.status; $.errors; $.model_call','运行实际 finished、errors=[]、CLI 有效成功退出；保留结束事实') ]}
if all(c['status']=='passed' for c in checks) and all(any(a['stage']==s and a['status']=='passed' for a in stages) for s in CASE['deliveries'][0]['required_stages']):
    delivery['finished_at']=max(a['result_observed_at'] for a in platform)

# A missing precise terminal timestamp leaves the statistical interval censored
# at the known run cutoff. This endpoint is never assigned to finished_at.
platform_intervals=[]
for a in platform:
    start=a['submitted_at']
    endpoint=a['finished_at'] or I['run']['ended_at']
    assert start and endpoint
    endpoint=min(parsed(endpoint),parsed(I['run']['ended_at']))
    start=max(parsed(start),parsed(I['run']['started_at']))
    assert start<=endpoint
    platform_intervals.append({
        'attempt_id':a['attempt_id'],'task_id':a['task_id'],
        'interval_started_at':start.isoformat().replace('+00:00','Z'),
        'interval_ended_at':endpoint.isoformat().replace('+00:00','Z'),
        'endpoint_kind':'actual_terminal' if a['finished_at'] else 'run_cutoff_censoring',
        'actual_finished_at':a['finished_at'],
        'terminal_result_observed_at':a['result_observed_at'],
        'evidence':a['evidence'][:2]+[ev('evidences/collect-input.json','$.run.started_at; $.run.ended_at','运行器边界，仅用于统计区间截断，不回填阶段精确终态')]
    })
merged=[]
for start,end in sorted((parsed(x['interval_started_at']),parsed(x['interval_ended_at'])) for x in platform_intervals):
    if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
    else:merged.append([start,end])
platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),9)
(V/'platform-wait-calculation.json').write_text(json.dumps({
    'origin':'collector',
    'method':'Union of platform submission intervals; use actual finished_at when recorded, otherwise censor at the runner-recorded run cutoff. Do not replace missing actual terminal timestamps with cutoff or observation timestamps.',
    'interpretation':'Cutoff-censored statistical total; an upper bound where precise terminal timestamps are missing, not an assertion of exact platform execution duration.',
    'intervals':platform_intervals,
    'merged_intervals':[{'started_at':start.isoformat().replace('+00:00','Z'),'ended_at':end.isoformat().replace('+00:00','Z'),'seconds':round((end-start).total_seconds(),9)} for start,end in merged],
    'platform_wait_seconds':platform_wait_seconds
},ensure_ascii=False,indent=2)+'\n')
delivery['evidence'].append(cev('platform-wait-calculation.json','$.intervals; $.merged_intervals; $.platform_wait_seconds','按原始平台提交及运行器截止边界计算统计区间并集；终态时间缺失采用截止截断，保留真实时点未知'))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':DEL,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in stages],
         'platform_wait_seconds':platform_wait_seconds,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),
         'token_usage_complete':True}
limits=[
 '运行结束时间以入口 run.ended_at=2026-12-05T04:08:11.229Z 为准；result.json.ended_at=2026-12-05T04:08:11.230Z 相差 1ms，已保留原始冲突而未改写入口。',
 '平台 get 输出被被测命令投影为 status/result/error：各成功阶段的 finished_at 缺失；除两个 compile 的实际 status 外，started_at 也缺失。task.json.simulation 的计划时间不作为实际终态。平台业务成功及观察时间保留，阶段精确耗时未知。summary.platform_wait_seconds 按提交至已记录终态、终态时间缺失时截到运行截止的区间并集计算；本 run 为截止截断的统计上界，不声称精确实际平台耗时，不将运行截止或观察时间倒填 finished_at。计算与原始证据见 collection/verification/platform-wait-calculation.json。',
 'Edit/Write 没有 CommandExecution 精确起止；实现阶段 started_at/finished_at=null，保留逐动作提交与返回；需求分析边界使用实际相关读取和方案内容事件，不使用外层节点时长。',
 '本地 build+功能回归共用一条混合命令，精确子命令起止未知，command_interval 仅表示整条命令区间；本地构建、功能回归作为辅助动作各留一条，不把它们冒充新平台尝试。',
 '三次规则检查均通过含 git status/diff、echo 或输出管道的混合命令执行；CommandExecution 有可信整体起止，保存在 parameters.command_interval。该区间无法细分各检查动作和检查结论形成时点，因此各规则检查阶段的 started_at/finished_at 以及阶段耗时留 null，tool_event_ref.scope=command_container；业务通过事实、提交时间、结果观察时间及原始事件引用保留。',
 '早期一次通过单测在新增测试前，一次失败单测在回归修正前，未保留中间快照 ID，source_snapshot=null；均保留真实命令、实际结果和时间，未用最终快照倒填。',
 'case 四个命名探针通过，但原始和独立复验均证实有限 MaxFloat32 往返失败；float32_encoder 组合项 failed。全需求完成时间无法证明，deliveries.finished_at=null，不使用 run_end 充当完成时间。',
 'sleep 与后续 date/echo 的精确边界无法细分，记录命令实际区间上界并将 sleep 起止与下界留 null。实测命令有约 0.1s 的请求/墙钟差异，未把请求时长伪作实际测量。',
 'Ariadne usage.jsonl 的 handler 接续和 Completion repair 含会话累计统计，直接相加会重复计费；依据实际 TRAE token_count 和 turn_id 差分去重，usage_scope=turn，不再添加包含这些记录的框架累计总量。',
 '独立验收仅在 collection/verification/candidate-copy 中执行；首次 go build 因父目录 Git status 扫描被收集方终止而 exit=1，独立副本初始化 Git 元数据后同一 go build ./... 重跑 exit=0，两次均保存在 independent-verification.json 和 local-build*.log。此收集期重跑不补计运行时 CI。'
]
obj={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':stages,
     'ab_cd_wait_traces':waits,'completion_interceptions':completion,'requirement_checks':checks,
     'model_usage':usage,'summary':summary,'limitations':limits}
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(obj)
assert len(checks)==len(CASE['requirements']['checks'])
assert len({a['attempt_id'] for a in stages})==len(stages)
assert len({a['task_id'] for a in stages if a['task_id']})==len(platform)
for x in obj['deliveries'][0]['stage_refs']:assert x['attempt_id'] in {a['attempt_id'] for a in stages}
def check_evidence(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'} <= x.keys():
            assert (R/x['path']).exists(),x['path'];assert x['locator']
            for n in re.findall(r'\bL(\d+)',x['locator']):assert 0<int(n)<=len(lines(x['path'])),(x['path'],n)
        for v in x.values():check_evidence(v)
    elif isinstance(x,list):
        for v in x:check_evidence(v)
check_evidence(obj)
Path(I['output_file']).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(V/'collection-validation.json').write_text(json.dumps({'schema_valid':True,'evidence_paths_and_line_locators_valid':True,
    'attempt_ids_and_references_valid':True,'planned_messages':len(messages),'declared_deliveries':1,
    'requirement_checks':len(checks),'stage_attempts':len(stages),'platform_tasks':len(platform),
    'summary_calculated_by':'collect_run.py','scores_calculated':False},indent=2)+'\n')
print(json.dumps({'output':I['output_file'],'stages':len(stages),'requirements':[(x['requirement_id'],x['status']) for x in checks],
                  'summary':summary},ensure_ascii=False))
