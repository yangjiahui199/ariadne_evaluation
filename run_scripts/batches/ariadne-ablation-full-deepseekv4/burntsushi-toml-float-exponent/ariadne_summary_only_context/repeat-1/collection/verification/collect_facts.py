import json, datetime, pathlib, collections, re, hashlib
import jsonschema

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
inp=json.loads((V.parent/'collect-input.json').read_text())
# The entry is runner-supplied data outside verification. Archive only the
# relevant facts locally; do not classify the entry as runtime evidence.
runner_input_facts={
    'source':{'path':'collection/collect-input.json',
              'sha256':hashlib.sha256((V.parent/'collect-input.json').read_bytes()).hexdigest(),
              'fields':['$.run','$.delivery_snapshots']},
    'run':inp['run'],
    'delivery_snapshots':inp['delivery_snapshots'],
    'note':'由收集入口逐字段复制的运行器事实；非新运行结果，不补造截止事件或源码标识。'}
(V/'runner-input-facts.json').write_text(json.dumps(runner_input_facts,ensure_ascii=False,indent=2)+'\n')
rules=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
navigation=json.loads((V.parent/'tool-events.json').read_text())['records']
external=json.loads(pathlib.Path(inp['ariadne_execution_file']).read_text())
SID=external['session_id']
AP='evidences/ariadne/sessions/'+SID
DID=rules['deliveries'][0]['delivery_id']
source=json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())
SNAP=source['source_snapshot']
TEST_SNAP=source['test_snapshot']
ART='sim://artifacts/compile_5f616c1d0b2603a71a3a45805c4ea0bb'
DEP='sim://deployments/deploy_7544880a947fc132100383e69846ff87'
raw_cache={}
def raw(path):
    if path not in raw_cache:
        raw_cache[path]=[json.loads(l) for l in (B/path).read_text().splitlines()]
    return raw_cache[path]
def ev(path,locator,note,origin='run'):
    assert (B/path).exists(), path
    assert locator
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def full(path,note,origin='run'):
    n=len((B/path).read_text().splitlines())
    return ev(path,f'L1-L{n}' if n else 'entire file (empty)',note,origin)
def dt(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def iso(ms): return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def elapsed(a,z): return round((dt(z)-dt(a)).total_seconds(),6) if a and z else None

# The public index is navigation only. Every fact is re-read from the original
# session, including FileChange execution intervals absent from that index.
calls=[]
for r in navigation:
    c=dict(r); c['raw_evidence']=[]; c['arguments']={};c['outputs']=[]
    for kind,refs in r['evidence'].items():
        for ref in refs:
            p=raw(ref['path'])[ref['line']-1]
            c['raw_evidence'].append(ev(ref['path'],f"L{ref['line']}",f"{r['call_id']}: {kind} 的原始事件"))
            if kind=='submitted_at':
                assert p['payload']['type']=='function_call'
                assert p['payload']['call_id']==r['call_id']
                c['submitted_at']=p['timestamp']
                c['arguments']=json.loads(p['payload'].get('arguments','{}'))
            if kind=='result_observed_at':
                assert p['payload']['type']=='function_call_output'
                assert p['payload']['call_id']==r['call_id']
                c['outputs'].append(p['payload'].get('output',''))
                c['result_observed_at']=p['timestamp']
    # session+turn+call association; item times are actual execution times.
    path=r['evidence']['submitted_at'][0]['path']
    for ln,p in enumerate(raw(path),1):
        pl=p.get('payload',{}); item=pl.get('item',{})
        if p['type']=='event_msg' and pl.get('type')=='item_completed' and item.get('id')==r['call_id']:
            assert pl.get('turn_id')==r['turn_id']
            for key,field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                if pl.get(field) is not None:
                    c[key]=iso(pl[field])
                    c['raw_evidence'].append(ev(path,f'L{ln}; $.payload.{field}',f'{r["call_id"]}: {item.get("type")} 实际执行时点'))
    unique={}
    for e in c['raw_evidence']:unique[(e['path'],e['locator'])]=e
    c['raw_evidence']=list(unique.values())
    c['command']=c['arguments'].get('command',r['command'])
    calls.append(c)
def ce(i): return calls[i]['raw_evidence']
def tref(i,scope):
    c=calls[i]
    return {'session_id':c['session_id'],'turn_id':c['turn_id'],'call_id':c['call_id'],'scope':scope}
def interval(i):
    c=calls[i]
    return {k:c.get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}

# Verify the tested source versions from archived edits, without substituting a
# final workspace for the earlier commands. The final delivery is byte-exact.
candidate_dir=B/('evidences/delivery-snapshots/'+DID)
final_encode=(candidate_dir/'encode.go').read_text()
original_encode=final_encode
for i in [79,80]:
    args=calls[i]['arguments']
    assert original_encode.count(args['new_string'])==1
    original_encode=original_encode.replace(args['new_string'],args['old_string'],1)
baseline_manifest=json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']
original_hash=next(e['sha256'] for e in baseline_manifest if e['path']=='encode.go')
assert hashlib.sha256(original_encode.encode()).hexdigest()==original_hash
pre_test=calls[88]['arguments']['content']
edit=calls[90]['arguments']
assert pre_test.count(edit['old_string'])==1
post_test=pre_test.replace(edit['old_string'],edit['new_string'],1)
assert post_test==(candidate_dir/'encode_float_exponent_test.go').read_text()
verification=json.loads((V/'snapshot-verification.json').read_text())
verification['raw_edit_projection']={
    'encode_reverse_edits_match_original_baseline_sha256':original_hash,
    'final_encode_sha256':hashlib.sha256(final_encode.encode()).hexdigest(),
    'test_before_adjustment_sha256':hashlib.sha256(pre_test.encode()).hexdigest(),
    'test_after_adjustment_sha256':hashlib.sha256(post_test.encode()).hexdigest(),
    'test_write_plus_edit_matches_delivery':True,
    'raw_evidence':ce(79)+ce(80)+ce(88)+ce(90),
    'note':'原始 Write/Edit 的字节内容投影与专用交付快照匹配；89 测试使用调整前新增测试，91及后续使用调整后测试。未改变早期候选或运行时结果。'}
(V/'snapshot-verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2)+'\n')
attempts=[]
def stage(stage_id,attempt_id,status,reason,evidence,**kw):
    a={'delivery_id':DID,'message_order':1,'stage':stage_id,'attempt_id':attempt_id,
       'source_snapshot':SNAP,'artifact_id':None,'deployment_id':None,'task_id':None,
       'status':status,'platform_status':None,'submitted_at':None,'started_at':None,
       'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':evidence}
    a.update(kw);attempts.append(a);return a
def sequence(stage_id,aid,start,end,evidence,reason,indices,**kw):
    c,z=calls[start],calls[end]
    return stage(stage_id,aid,'passed',reason,evidence,
        submitted_at=c['submitted_at'],started_at=c['started_at'],finished_at=z['finished_at'],
        result_observed_at=z['result_observed_at'],parameters={
            'tool_event_ref':tref(start,'action_sequence'),
            'actions':[tref(i,'action_sequence') for i in indices],
            'boundary_basis':'首个相关实际动作至最后的业务产物/校验动作；不使用外层节点时间'},**kw)

prepare_operations=[
    (1,'cli_check','passed','原始响应给出 /usr/bin/dev_sim 与 0.2.9，CLI 探测通过。'),
    (7,'snapshot_check','passed','实际 snapshot 探测响应给出 sha256 snapshot_id 与 entry_count=0；本命令特意排除根目录，仅证明 CLI 支持，不是业务候选快照。'),
    (8,'skill_check','failed','CLI 查询成功，但原始响应明确三处 skill state=missing，安装就绪检查尚未通过；保留失败事实，不能用 shell exit0 改为通过。'),
    (10,'skill_install','passed','原始安装响应明确 codex/claude-code/traex 三处 status=installed，实际安装动作通过。'),
    (11,'skill_check','passed','原始安装后查询给出三处 state=current，文件可读性检查通过。'),
    (13,'report','passed','实际写入准备阶段报告文件，并逐一解析 JSON，返回各文件 OK。'),
    (14,'report_check','passed','实际校验 installation.json 和 result.json，原始返回两项 VALID。')]
for i,operation,status,reason in prepare_operations:
    c=calls[i]
    stage('environment_prepare.'+operation,'local-prepare-'+str(i),status,
        reason+' 本记录覆盖整条准备命令，四个时点均为该命令原始事实；不把其它准备命令或整个节点时间混入本动作。',
        ce(i),source_snapshot=None,**interval(i),parameters={
            'command':c['command'],'operation':operation,
            'tool_event_ref':tref(i,'command_container'),
            'command_interval':interval(i),'interval_scope':'whole_command',
            'shell_exit_code':c['exit_code'],
            'timing_basis':'阶段动作就是本条准备命令整体；非内部子命令精确区间，非跨命令 action_sequence'})
sequence('requirement_analysis','local-requirement-analysis',26,55,
    ce(26)+ce(33)+ce(35)+ce(48)+ce(49)+ce(53)+ce(55)+
    [full('evidences/dev-flow/requirement-plans/plan.json','需求、兼容性、受保护范围、本地验证与 CI/AB/CD TODO'),full('evidences/dev-flow/requirement-plans/logs/analysis.md','源码依据与需求梳理产物')],
    '从 encode.go、现有测试与模块读取到计划及分析产物、最后自检；业务需求和验收已梳理。产物内声明的 20:45:14 不替代真实写入/执行事件。',
    [26,33,35,36,48,49,50,53,54,55],source_snapshot=None)
sequence('implementation','local-implementation',60,131,
    ce(60)+ce(79)+ce(80)+ce(88)+ce(90)+ce(118)+ce(119)+ce(131)+
    [full('evidences/dev-flow/implementations/changes.diff','浮点编码改用 g 格式并避免指数尾追加 .0，新增独立回归'),full('evidences/dev-flow/implementations/source.json','运行时声明的源码、测试、review 快照'),ev('collection/verification/snapshot-verification.json','$.different_from_review; $.missing_from_candidate; $.extra_candidate_files','交付 802 文件与运行时 manifest 全部匹配','collector')],
    '存在实际源码 Edit、独立回归 Write/Edit 以及对应候选快照产物；从源码读取开始，到实现产物和快照关联的自检结束。实现阶段记录实现存在；MaxFloat32 的具体正确性反例在需求项另记。',
    [60,61,68,69,71,72,79,80,85,87,88,90,118,119,123,127,131])
sequence('ci.rule_check','local-rule-check',151,196,
    ce(151)+ce(153)+ce(154)+ce(179)+ce(180)+ce(182)+ce(183)+ce(195)+ce(196)+
    [full('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','实际 review 范围检查报告'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json','$.snapshot_id; $.manifest','候选文件清单'),ev('evidences/dev-flow/worktree/baseline.json','$.review_snapshot; $.manifest','本次给定源码基线清单')],
    '真实 git diff、候选源码/测试快照与 baseline/current manifest 比较均执行；只有 encode.go 内容变化、新增 encode_float_exponent_test.go，无删除，原测试语料、解码器与依赖构建输入未改变。正式检查以实际报告写入结束，不采报告自报 21:09:40。',
    [151,153,154,179,180,181,182,183,195,196])

# Local commands are separate from simulated composite phases. Mixed command
# intervals do not manufacture exact internal subcommand start/end times.
def local(i,stage_id,status,reason,mixed=False,cmd=None,**extra):
    c=calls[i];p={'command':cmd or c['command'],'tool_event_ref':tref(i,'command_container' if mixed else 'stage_command'),
        'test_snapshot':TEST_SNAP if i!=89 else None,'shell_exit_code':c['exit_code']}
    if mixed:p['command_interval']=interval(i)
    p.update(extra)
    evidence=ce(i)
    if i<=133:
        evidence+=ce(79)+ce(80)+ce(88)+(ce(90) if i!=89 else [])
        evidence.append(ev('collection/verification/snapshot-verification.json','$.raw_edit_projection','原始源码与新增测试实际 Write/Edit 内容投影，证明本次命令对应候选版本','collector'))
        p['test_file_sha256']=verification['raw_edit_projection']['test_before_adjustment_sha256' if i==89 else 'test_after_adjustment_sha256']
    return stage(stage_id,f'local-{stage_id.replace(".","-")}-{i}',status,reason,evidence,
        submitted_at=c['submitted_at'],started_at=None if mixed else c['started_at'],
        finished_at=None if mixed else c['finished_at'],result_observed_at=c['result_observed_at'],parameters=p)
for i,s in [(89,'failed'),(91,'passed'),(132,'unknown'),(177,'passed'),(261,'passed')]:
    mixed=i!=177
    reason={89:'原始 go test 输出明确 FAIL：MaxFloat32 编码后 Decode out of range；管道 tail 使外层退出 0，不能掩盖业务失败。此测试版本之后被 Edit 调整，test_snapshot 未知。',
            91:'修改新增测试后 go build 与全包 go test 混合执行；返回含根包 ok 和全部其它包 no test files。整个命令区间保留，内部 UT 精确起止未知。',
            132:'混合执行 build、全包单测和功能回归；全包单测仅 tail -5，根包结果和单测自身退出码未归档；不凭整条命令 exit 0 证明本次单测业务通过。',
            177:'实际执行规定 go test -count=1 ./...；根包 ok、其余包 no test files，明确输出 EXIT=0；命令仅包含这一业务动作。',
            261:'最终复核命令明确输出全包单测 EXIT=0，源码快照仍为同一候选；同时含 build/targeted/snapshot，内部精确区间不可拆分。'}[i]
    local(i,'ci.unit_test',s,reason,mixed,cmd='go test -count=1 ./...')
for i in [89,91,132,178,261]:
    local(i,'ci.local_build','passed','实际 go build ./... 通过；以 && 到达后续动作或明确 build EXIT=0/build ok 核验。辅助本地构建，不单独代替 dev_sim 候选编译；混合命令只保留整体区间。',True,cmd='go build ./...')
for i in [132,178,261]:
    local(i,'ci.local_functional_test','passed','规定 Encode|Roundtrip|RoundTrip|Toml 本地回归返回根包 ok 或明确 EXIT=0；独立保存本地动作，与对应平台功能测试组合核验。内部子命令时间未独立测量。',True,cmd="go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .")
local(92,'ci.local_validation','unknown',
    '本次辅助验证动作是整条命令：规定 targeted 回归与 go vet 连续执行。整体实际区间可确认；targeted 原始返回根包 ok，vet 返回为空且无自身退出码，故组合验证 unknown。内部两个子命令的精确时点未记录，不将本命令区间写为各子命令时间。',
    False,component_results={
        'functional_regression':{'command':"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",'status':'passed','started_at':None,'finished_at':None},
        'static_analysis':{'command':'go vet ./...','status':'unknown','started_at':None,'finished_at':None}},
    interval_scope='whole_command')
local(133,'ci.additional_test','passed','运行本次新增的六组具名单测，原始返回包含通过结论；这是实际附加回归，不代替规定全包 UT。',False)
local(185,'ci.coverage_test','passed','根包覆盖测试成功，PIPESTATUS[0] 明确为 0，statement coverage 91.6%。覆盖率范围为根包，不扩大为 ./... 覆盖率。',False,coverage_percent=91.6,coverage_scope='root package .')

def json_outputs(i):
    out=[]
    for block in calls[i]['outputs']:
        for line in block.splitlines():
            try:x=json.loads(line)
            except (ValueError,TypeError):continue
            if isinstance(x,dict) and 'kind' in x and 'id' in x:out.append(x)
    return out
platform=[]
for st,create_i,get_i in [('ci.compile',206,219),('ci.deploy',224,234),('ci.functional_test',239,250)]:
    create=json_outputs(create_i)[0];end=json_outputs(get_i)[0]
    assert create['id']==end['id'] and end['status']=='succeeded'
    assert end['created_at']==create['created_at']
    params=dict(end['parameters']);params.update({'request_id':create['request_id'],'client_version':'0.2.9',
        'platform_created_at':create['created_at'],'tool_event_ref':tref(create_i,'stage_command'),
        'terminal_observation_ref':tref(get_i,'command_container')})
    evidence=ce(create_i)+ce(get_i)+ce(179)+[full('evidences/dev-flow/prepare/cli-check.json','运行时使用 dev_sim 0.2.9')]
    if st=='ci.compile':
        assert params['repo']=='BurntSushi/toml' and params['ref']==SNAP and end['result']['artifact']==ART
        params['local_build_refs']=[tref(178,'command_container'),tref(261,'command_container')]
        evidence+=ce(178)+ce(261)
        reason='同一源码快照本地 go build ./... 明确通过，dev_sim compile 成功且产出对应候选工件；平台起止取实际 get 终态响应，不采用 simulation 计划或 CLI 命令区间。'
    elif st=='ci.deploy':
        assert params['artifact']==ART and params['env']=='burntsushi-toml-float-exponent-test'
        assert end['result']['deployment']==DEP and end['result']['healthy'] is True
        params['healthy']=True
        reason='同一候选工件部署至指定测试环境成功，get 原始响应给出 deployment 与 healthy=true；平台实际 started_at 来自原始响应，汇总 get.json 省略此字段。'
    else:
        assert params['suite']=='burntsushi-toml-float-exponent-regression' and params['env']=='burntsushi-toml-float-exponent-test'
        assert params['service']=='burntsushi-toml-float-exponent' and end['result']['verdict']=='passed'
        params['local_test_refs']=[tref(178,'command_container'),tref(261,'command_container')]
        params['deployment_association']='平台 create/get 不含 deployment ID；在同一会话已观察到对应工件唯一部署成功 healthy=true 后，按同一 service/env 发起 test；创建前无其它部署动作。'
        params['report']=end['result']['report'];evidence+=ce(234)+ce(178)+ce(261)
        reason='规定本地功能回归通过，指定 service/env 的模拟 regression 套件 verdict=passed；部署关联由发起上下文和完整会话证明，不从缺失字段臆造。实际平台起止取原始 get。'
    a=stage(st,create['id'],'passed',reason,evidence,artifact_id=ART,
        deployment_id=DEP if st!='ci.compile' else None,task_id=create['id'],platform_status='succeeded',
        submitted_at=calls[create_i]['submitted_at'],started_at=end['started_at'],finished_at=end['finished_at'],
        result_observed_at=calls[get_i]['result_observed_at'],parameters=params)
    platform.append(a)

attempts.sort(key=lambda a:a['submitted_at'] or '')
messages=[]
original_messages=json.loads(pathlib.Path(inp['messages_file']).read_text())
for planned in json.loads((B/'case_snapshot/case.json').read_text())['messages']:
    order=planned['order'];found=next((m for m in original_messages if m['message_order']==order),{})
    messages.append({'message_order':order,**{k:found.get(k) for k in ['sent_at','received_at','responded_at']},
        'evidence':[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的发送、接收、错误回复与 turn 终态时点'),
        ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs[0]','退出码 1 仍存在有效失败终态、匹配 session/turn；错误为 schema validation'),
        ev('result.json','$.status; $.errors; $.model_call','finished_with_errors 与 message 1 failed 原始运行器错误')]
    })
snap=inp['delivery_snapshots'][0]
delivery={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':ART,
    'window_opened_at':inp['run']['started_at'],'cutoff_at':inp['run']['ended_at'],
    'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete',
    'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in attempts],
    'started_at':attempts[0]['started_at'],'finished_at':None,
    'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete','本次 router→batch→node→结果全历史，4 个实际节点与下游失效；外层时间仅定位，非业务阶段时间','collector'),
        full(AP+'/events.jsonl','实际 1..824 全序列，直到明确失败终态'),
        ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','20 个根会话及子会话归档覆盖 complete，无缺失'),
        ev('collection/verification/runner-input-facts.json','$.source; $.run; $.delivery_snapshots[0]','收集目录内保存运行入口的原值及来源指纹；case 明确 deadline=run_end，采用运行器 run 边界与本次交付专用归档快照','collector'),
        ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.raw.review','运行时声明的快照与 candidate 关联'),
        ev('collection/verification/snapshot-verification.json','$','逐文件证明专用交付快照与运行时 review manifest 完全相同，可绑定声明源码快照','collector'),
        ev('evidences/commands/turn-01.stdout','$.result.status; $.result.diagnostics; $.result.outputs','当前用户轮已失败，必做 AB/CD 未执行，不能认为整个交付完成')]
}

completion_events=raw(AP+'/events.jsonl')
assert len(completion_events)==824 and [e['seq'] for e in completion_events]==list(range(1,825))
session=json.loads((B/(AP+'/session.json')).read_text())
assert session['execution_state']['objective_contract']['completion_policy']['requires_validation'] is True
assert session['execution_state']['completion_gate']=={'continuation_count':0,'evaluations':[]}
trace_lines=(B/(AP+'/trace_events.jsonl')).read_text().splitlines()
recovery_lines=(B/(AP+'/recovery_events.jsonl')).read_text().splitlines()
assert json.loads((B/(AP+'/trace_events.meta.json')).read_text())['indexed_event_seq']==824
assert json.loads((B/(AP+'/recovery_events.meta.json')).read_text())['indexed_event_seq']==824
completion={'coverage':'complete','events':[],
    'reason':'CLI start/submit 均接受 summary-only 参数，未带 --no-objective-runtime；原始 objective_contract 和 completion_policy.requires_validation=true 证明机制开启。events 连续 seq=1..824、trace/recovery 的 indexed_event_seq=824、完整会话归档及 execution_state.failed 证明覆盖直到退出；completion_gate evaluations=[]，全日志没有真实 Completion 阻止结束事件。该次退出是 CI output schema 错误而非 Completion 拦截。未声称参数证明读取 Runtime.context。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','本组预期设置；仅作为配置证据'),
        full('evidences/commands.jsonl','全部 start/submit 实际参数与退出码'),
        full('evidences/cli-invocations.jsonl','两次调用被 CLI 接受，匹配原始响应'),
        ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','有效 start session 响应'),
        ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','有效 submit 失败终态响应'),
        ev(AP+'/session.json','$.execution_state.objective_contract.completion_policy; $.execution_state.completion_gate','原始验证策略与空门禁评估历史'),
        full(AP+'/events.jsonl','连续完整运行事件，包含 Objective 创建及 failed 终态，无 Completion 拦截'),
        full(AP+'/trace_events.jsonl','门禁与控制事件完整追踪'),full(AP+'/recovery_events.jsonl','完整恢复事件归档'),
        ev(AP+'/trace_events.meta.json','$.indexed_event_seq','trace 已覆盖到 seq824'),ev(AP+'/recovery_events.meta.json','$.indexed_event_seq','recovery 已覆盖到 seq824'),
        ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','完整会话覆盖')]
}

probe_tests={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder',
             'float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
probe=(V/'benchmark-probe.log').read_text().splitlines()
req=[]
for rid in rules['deliveries'][0]['requirement_ids']:
    evidence=[ev('collection/verification/snapshot-verification.json','$','验收副本绑定对应交付快照及运行时源码标识','collector')]
    status='passed';method='test'
    if rid in probe_tests:
        test=probe_tests[rid];lines=[i for i,l in enumerate(probe,1) if test in l]
        assert any('--- PASS: '+test in l for l in probe)
        evidence.append(ev('collection/verification/benchmark-probe.log', '; '.join('L'+str(i) for i in lines)+'; L14','case 指定命名探针通过、整体退出码 0','collector'))
        reason='case 指定命名探针在对应交付快照隔离副本通过。'
        if rid=='float32_encoder':
            status='failed'
            reason='指定探针的两个普通指数样例通过，但正负 math.MaxFloat32 是明确反例：Encoder 输出 ±3.4028235e+38 后 Decode 报 out of range，无法回到原 float32。运行时也发现正 MaxFloat32 同样错误，之后只从新增往返测试移除该边界而未改生产实现；组合需求不能因较小样例通过而判整体通过。'
            evidence += [full('collection/verification/float32-boundary.log','独立 Encoder/Decode 正负最大有限 float32 边界明确失败','collector'),
                full('collection/verification/candidate-copy/zz_collector_boundary_test.go','独立边界探针内容','collector')]+ce(89)+ce(90)
    else:
        method='inspection'
        reason='逐文件基线比较只有 encode.go 浮点输出部分变化与新增独立 _test.go；原有测试、语料、解码器、依赖/构建规则均未改变，新增自动化测试包含不同精度、特殊值和往返。本项记录基线保护与自动化回归存在；新增测试在开发中移除 MaxFloat32 往返样例的事实保留，并在 float32_encoder 记录相应功能失败。'
        evidence += [full('evidences/dev-flow/implementations/changes.diff','实际修复仅浮点输出、新增六组回归'),
            full('evidences/delivery-snapshots/'+DID+'/encode_float_exponent_test.go','候选回归包括双精度、特殊值和往返；最大 float32 往返排除的注释也保留'),
            full('collection/verification/local-unit.log','副本原有及新增全包单测通过','collector'),ev('collection/verification/snapshot-verification.json','$.baseline_comparison','所有 baseline 受保护文件原样保留','collector')]+ce(183)+ce(90)
    req.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})

# Token totals are cumulative within each TRAE session, including resume turns.
# Use deltas at each actual task_completed boundary; no repeated snapshot sums.
usage=[];usage_audit=[];usage_keys=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
roots=json.loads((B/'evidences/trae/session-index.json').read_text())
assert roots['coverage']=='complete' and roots['missing_session_ids']==[]
ari_usage=raw(AP+'/model_usage/usage.jsonl')
assert {r['agent_session_id'] for r in ari_usage}=={s['session_id'] for s in roots['sessions']}
for ses in roots['sessions']:
    path='evidences/'+ses['path'];rows=raw(path);previous={k:0 for k in usage_keys};active=None;latest=None;start_ln=None;previous_token_ln=None
    count=0
    for ln,r in enumerate(rows,1):
        pl=r.get('payload',{})
        if r['type']=='event_msg' and pl.get('type')=='task_started':
            active=pl['turn_id'];start_ln=ln;latest=None
        elif r['type']=='event_msg' and pl.get('type')=='token_count':latest=(ln,pl['info']['total_token_usage'])
        elif r['type']=='event_msg' and pl.get('type')=='task_complete':
            assert active is not None and latest is not None
            token_ln,total=latest;delta={k:total.get(k,0)-previous[k] for k in usage_keys}
            assert all(v>=0 for v in delta.values())
            evidence=[ev(path,f'L{start_ln}; L{token_ln}; L{ln}; $.payload.info.total_token_usage','实际 TRAE turn 边界及累计 token；本记录取相对前一 turn 终点的增量，不再相加缓存/推理子集')]
            if previous_token_ln is not None:
                evidence.append(ev(path,f'L{previous_token_ln}; $.payload.info.total_token_usage','上一真实 turn 的累计终点，用于当前 turn 增量计算'))
            for i,a in enumerate(ari_usage,1):
                if a['agent_session_id']==ses['session_id'] and a['usage']=={k:total.get(k,0) for k in usage_keys}:
                    evidence.append(ev(AP+'/model_usage/usage.jsonl',f'L{i}','Ariadne 的对应累计 usage 声明；仅关联，非再次累计'))
            usage.append({'message_order':1,'session_id':ses['session_id'],'call_id':active,'usage_scope':'turn',
                          **delta,'evidence':evidence})
            usage_audit.append({'session_id':ses['session_id'],'turn_id':active,'cumulative':total,'counted_delta':delta,'evidence_line':token_ln})
            previous={k:total.get(k,0) for k in usage_keys};previous_token_ln=token_ln;active=None;count+=1
    assert active is None and count>0
(V/'token-usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')

platform_intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'])) for a in platform)
merged=[]
for a,z in platform_intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(z,merged[-1][1]))
    else:merged.append((a,z))
summary={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
    'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
    'platform_wait_seconds':round(sum((z-a).total_seconds() for a,z in merged),6),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
    '入口 run.status=finished 保留；result.json $.status=finished_with_errors、$.errors=[message 1: failed]，turn-01 退出码1并返回有效 failed 终态，CI 节点输出 Schema 错误。错误不取消已观察的本地 CI、模拟编译/部署/测试通过事实。',
    '本 case 明确 deadline=run_end，故 cutoff 使用入口 ended_at；交付缺 AB/CD 成功证据，finished_at=null。原始外部轨迹仅 prepare/requirement_plan/implement/ci_test 四节点，没有 AB、CD 或 AB baseline_compile 提交；不造相应 attempt 或等待 trace。',
    '混合本地命令只给整体 CommandExecution 区间，内部 build/UT/功能回归精确起止=null。单业务命令及多动作分析/实现/review 已按原始 CommandExecution、FileChange 毫秒时点取证；后者不在公共索引的时间字段内，直接回查原会话补足。',
    '本地失败 UT 被 tail 管道掩盖外层 exit0，但原始返回明确 FAIL；保留 failed。132 的全包测试仅 tail-5 未保存根包结果或自身退出码，记 unknown。92 的 targeted+vet 整体作为一个辅助验证动作记录，targeted passed、vet unknown，组合 unknown；整体起止保留，内部时点未知。',
    '准备阶段按实际命令分别保留 CLI/snapshot/skill 探测、安装、报告和校验；其 command_container 区间是各整条命令实际执行范围，不是内部子命令范围。安装前原始三处 skill missing 的就绪检查明确 failed，安装后 current 检查 passed。准备动作不使用只适用于分析、实现和 review 的 action_sequence。',
    '新增回归在运行中移除 MaxFloat32 往返样例（原会话 call_3t30lozjgmvatuj15rkteet2）；未修生产逻辑。指定四探针通过，但独立正负 MaxFloat32 反例及运行时失败证明 float32_encoder 组合需求 failed。原 baseline 测试文件和外部语料未修改。',
    '阶段归属只用本轮 assignment、底层真实会话与候选关联。节点/attempt/manifest 外层终态不同层级时间未用作本地业务时点；例如 implement handler 21:01:51.765 与 step 21:06:03.726 包含后续 output_analysis，CI handler 23:17:59.190 与 step 23:38:22.866 包含多次输出修复，不能写成业务阶段结束。定位引用见 collection/verification/ariadne-execution.json $.nodes[2].attempts、$.nodes[3].attempts。',
    '平台汇总 get.json 曾省略 deployment/test started_at；已从原始会话 get 返回补齐。各 platform submitted_at 使用 function_call 时间，created_at 单独保留 parameters；不能用 simulation.finishes_at 或预计完成时间替代 get 终态。',
    '平台 test create/get 没有 deployment ID；以同一会话已观察唯一同 service/env 候选部署 healthy=true 后的创建上下文关联 DEP，parameters 披露此间接证据来源。',
    '本地构建、targeted 回归辅助 attempt 与平台 composite attempt 分开；这些辅助类型不替代声明的阶段。收集独立验收日志只作 origin=collector，不补记运行时 CI。',
    '独立副本 go build 默认 VCS 检测扫描父级仓库而阻塞；收集方中断该 git 子进程，保留 exit1 日志，在 GOFLAGS=-buildvcs=false 下运行同一 go build ./... 成功。只关闭 VCS 元数据发现，未改构建输入；见 collection/verification/build-interruption.json $、verification-commands.json $、local-build-isolated.log 全文件。',
    'Ariadne 26 条 usage 中 repair 调用的 turn_total 为 session 累计值，直接相加会重计。已核验全部20会话及26真实 turn，在各 task_complete 取累计差额；缓存/推理为子集不重复相加。原 stdout usage.total_tokens=0 与输入输出统计冲突，未采用这个0。见原始各 token_count 与 collection/verification/token-usage-audit.json 全文件。',
    '消融请求参数不证明读取 Runtime.context；只核验 CLI 接受 summary_only 与原始 Objective/Completion 状态及完整控制日志。运行失败未发生真实结束拦截，events=[] 的 complete 覆盖依据并非空列表本身。'
]
result={'schema_version':4,'run':inp['run'],'messages':messages,'deliveries':[delivery],
    'stage_attempts':attempts,'ab_cd_wait_traces':[],'completion_interceptions':completion,
    'requirement_checks':req,'model_usage':usage,'summary':summary,'limitations':limitations}
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
assert len({a['attempt_id'] for a in attempts})==len(attempts)
assert len({a['task_id'] for a in attempts if a['task_id']})==len(platform)
for a in attempts:
    if a['finished_at'] and a['started_at']:assert dt(a['finished_at'])>=dt(a['started_at'])
    if a['result_observed_at'] and a['finished_at']:assert dt(a['result_observed_at'])>=dt(a['finished_at'])
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(a[k])<=dt(inp['run']['ended_at'])
assert set(r['requirement_id'] for r in req)==set(rules['deliveries'][0]['requirement_ids'])
out=pathlib.Path(inp['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
reparsed=json.loads(out.read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(reparsed)
(V/'collection-validation.log').write_text('Schema v4: PASS\nSingle JSON object: PASS\nUnique attempt/task IDs: PASS\nAll planned messages/deliveries/requirements: PASS\nRaw evidence paths and locators: PASS\nRuntime timestamps within run cutoff: PASS\nSummary computed by program: PASS\nNo scoring or completion marker produced.\n')
print(json.dumps({'output_file':str(out),'messages':len(messages),'deliveries':1,'stage_attempts':len(attempts),'platform_tasks':len(platform),'requirement_checks':[(r['requirement_id'],r['status']) for r in req],'model_usage':len(usage),'summary':summary},ensure_ascii=False,indent=2))
