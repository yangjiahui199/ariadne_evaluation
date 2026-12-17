import json
import pathlib
import re
import hashlib
from datetime import datetime, timezone
from collections import Counter
import jsonschema

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
(V / 'runner-input-record.json').write_text(json.dumps({
    'source_path': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256((B / 'collection/collect-input.json').read_bytes()).hexdigest(),
    'method': '收集期间按原值记录运行器入口元数据；不作为运行时独立业务证据。',
    'run': I['run'], 'delivery_snapshots': I['delivery_snapshots']
}, ensure_ascii=False, indent=2) + '\n')
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((B / 'collection/tool-events.json').read_text())['records']
X = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
RAW = {}
for p in B.glob('evidences/trae/sessions/**/*.jsonl'):
    RAW[str(p.relative_to(B))] = [json.loads(l) for l in p.read_text().splitlines()]

def ev(p, loc, note, origin='run'):
    assert (B / p).exists(), p
    return {'path': p, 'locator': loc, 'origin': origin, 'note': note}

def raw(ref):
    return RAW[ref['path']][ref['line'] - 1]

def refs(idx, note):
    found = {}
    for field, arr in R[idx]['evidence'].items():
        for ref in arr:
            key = (ref['path'], ref['line'])
            found.setdefault(key, []).append(field)
    return [ev(p, 'L'+str(l), note+'；'+', '.join(fields)) for (p,l),fields in found.items()]

def outputs(idx):
    return [(raw(ref)['timestamp'], raw(ref)['payload'].get('output', ''), ref)
            for ref in R[idx]['evidence'].get('result_observed_at', [])]

def args(idx):
    return json.loads(raw(R[idx]['evidence']['submitted_at'][0])['payload']['arguments'])

def objects(text):
    result = []
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        pos = text.find('{', pos)
        if pos < 0:
            break
        try:
            item, end = decoder.raw_decode(text[pos:])
            result.append(item)
            pos += end
        except ValueError:
            pos += 1
    return result

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(a,b):
    return round((dt(b)-dt(a)).total_seconds(), 9) if a and b and dt(b)>=dt(a) else None

def tref(idx, scope):
    r=R[idx]
    return {k:r[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def interval(idx):
    return {k:R[idx][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}

source = json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())
SNAP = source['source_snapshot']
TEST = source['test_snapshot']
DID = S['deliveries'][0]['delivery_id']
ART = 'sim://artifacts/compile_d50087bf1a684bf7474614958489778d'
DEP = 'sim://deployments/deploy_81aa861ef599c422cc7c166f9a387717'
result = {'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],
          'stage_attempts':[],'ab_cd_wait_traces':[], 'completion_interceptions':{},
          'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}

# Audit the navigation index against actual calls and command execution payloads.
audit = {'raw_session_count':len(RAW),'raw_function_call_count':0,
         'indexed_call_count':len(R),'missing_index_calls':[], 'command_time_conflicts':[],
         'raw_evidence_checked':0, 'session_usage_checks':[]}
keys={(r['session_id'],r['call_id']) for r in R}
for path,events in RAW.items():
    sid=next(e['payload']['id'] for e in events if e['type']=='session_meta')
    for ln,e in enumerate(events,1):
        p=e.get('payload',{})
        if p.get('type')=='function_call':
            audit['raw_function_call_count']+=1
            if (sid,p['call_id']) not in keys:
                audit['missing_index_calls'].append({'path':path,'line':ln})
for r in R:
    sub=raw(r['evidence']['submitted_at'][0])
    assert sub['payload']['call_id']==r['call_id']
    assert sub['timestamp']==r['submitted_at']
    for ref in r['evidence'].get('result_observed_at',[]):
        assert raw(ref)['payload']['call_id']==r['call_id']
    for ref in r['evidence'].get('finished_at',[]):
        p=raw(ref)['payload']; item=p.get('item',{})
        if item.get('type')=='CommandExecution':
            assert item['id']==r['call_id']
            for key, mskey in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                if mskey in item and item[mskey] is not None:
                    actual=datetime.fromtimestamp(item[mskey]/1000, timezone.utc)
                    if abs((actual-dt(r[key])).total_seconds()) > 0.001:
                        audit['command_time_conflicts'].append({'call_id':r['call_id'],'key':key})
    audit['raw_evidence_checked']+=1
assert not audit['missing_index_calls'] and not audit['command_time_conflicts']

# All CLI start/submit calls must have accepted disable flags and valid responses.
commands=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()]
invocations=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()]
calls=[(ln,c) for ln,c in enumerate(commands,1) if 'argv' in c and c['argv'][:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(calls)==len(invocations)==2
completion_evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode','运行器消融设置')]
for ln,c in calls:
    assert '--no-objective-runtime' in c['argv']
    matches=[(n,a) for n,a in enumerate(invocations,1) if a['argv']==c['argv']]
    assert len(matches)==1
    n,a=matches[0]
    assert a['accepted'] and a['response_verified']
    response=json.loads((B/a['stdout_path']).read_text())
    assert response['command']==a['command']
    if a['command']=='start':
        assert response['session_id']==a['session_id'] and response['status']=='idle'
        locator='$.session_id; $.status'
    else:
        assert response['result']['session_id']==a['session_id']
        assert response['result']['status']=='success'
        locator='$.result.session_id; $.result.status; $.result.turn.turn_id; $.result.outputs[0].created_at'
    completion_evidence += [ev('evidences/commands.jsonl',f'L{ln}-L{ln+1}','实际调用参数和退出结果'),
        ev('evidences/cli-invocations.jsonl',f'L{n}','CLI 已接受关闭参数且响应已核验'),
        ev(a['stdout_path'],locator,'独立核验原始 stdout 会话及状态')]
result['completion_interceptions']={'coverage':'not_applicable','events':[],
    'reason':'全部两次实际 start/submit 调用均带 --no-objective-runtime，CLI accepted=true，原始 stdout 的 session/turn 和有效响应吻合。按本组消融约定 Objective/Completion 关闭；这证明 CLI 接受参数，不声称读取 Runtime.context；不生成拦截计数。',
    'evidence':completion_evidence}

messages=json.loads(pathlib.Path(I['messages_file']).read_text())
case=json.loads((B/'case_snapshot/case.json').read_text())
for n,m in enumerate(messages):
    result['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']} | {
        'evidence':[ev('evidences/messages.json',f'$[{n}].message_order; $[{n}].sent_at; $[{n}].received_at; $[{n}].responded_at; $[{n}].turn_ended_at','直接使用运行器记录消息时点'),
                    ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]','当轮接收和最终回复对应会话、turn') ]})

def attempt(stage, aid, evidence, reason, parameters=None, **values):
    item={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,
          'source_snapshot':SNAP,'artifact_id':None,'deployment_id':None,'task_id':None,
          'status':'passed','platform_status':None,'submitted_at':None,'started_at':None,
          'finished_at':None,'result_observed_at':None,'parameters':parameters or {},
          'reason':reason,'evidence':evidence}
    item.update(values)
    result['stage_attempts'].append(item)
    return item

def sequence(stage,aid,indices,end,artifact,reason):
    first=indices[0]
    evid=[]
    for idx in indices:
        evid+=refs(idx,'实际动作序列：'+stage)
    evid.append(ev(artifact,'$' if artifact.endswith('.json') else 'entire file','核验序列产物内容'))
    return attempt(stage,aid,evid,reason,
        {'tool_event_ref':tref(first,'action_sequence'),
         'action_sequence':[tref(i,'action_sequence') for i in indices],
         'test_snapshot':TEST,'boundary_basis':'首个实际业务读操作至最终产物核验命令；不使用外层节点起止'},
        submitted_at=R[first]['submitted_at'], started_at=R[first]['started_at'],
        finished_at=R[end]['finished_at'], result_observed_at=R[end]['result_observed_at'])

prepare=sequence('prepare','prepare-01',[1,8,12,13,14,16,17,18,19,20,21,24],24,
    'evidences/dev-flow/prepare/installation.json',
    '实际检查已可用的 dev_sim CLI、snapshot 能力和三处 skill，并保存安装核验产物；这是实际执行的辅助准备阶段。业务通过由原始版本、skill 状态和 snapshot 响应支持，非仅凭外层节点 succeeded。')
prepare['source_snapshot']=None
prepare['parameters'].pop('test_snapshot')
prepare['parameters'].pop('tool_event_ref')
prepare['parameters']['preparation_actions']=[
    {k:ref[k] for k in ['session_id','turn_id','call_id']}
    for ref in prepare['parameters'].pop('action_sequence')]
prepare['parameters']['boundary_basis']='首个实际 CLI 检查至准备产物核验；多步准备过程，不把其中一条命令等同于整个阶段。'
prepare['parameters']['auxiliary_stage']=True

sequence('requirement_analysis','analysis-01',[31,32,56,59,70,71,74,77],77,
    'evidences/dev-flow/requirement-plans/plan.json',
    '实际读取源码、测试、用户需求及夹具，梳理空串、单字符、单独 ~、既有分隔符、改动范围、失败恢复及 CI/AB/CD 参数与顺序；计划与分析记录可核验，末次命令检查计划产物。')
sequence('implementation','implementation-01',[90,91,118,119,121,124,128,132,133,135,139,151],151,
    'evidences/dev-flow/implementations/source.json',
    '实际源码读取、基线保存、两次 Edit、回归验证和快照复核构成实现过程；交付源码仅在 Expand 增加长度判断，新增测试保留既有用例。source_snapshot 和测试快照由原始响应及交付文件哈希匹配。')
rule_evidence=[]
for idx in [188,189,190,191,192,196,214,225,226]:
    rule_evidence+=refs(idx,'候选规则检查：范围、基线、内容与受保护夹具')
rule_evidence.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.json','$.diff; $.checks; $.source_snapshot; $.verdict','实际 review 报告；结合原始清单核验'))
attempt('ci.rule_check','rule-review-01',rule_evidence,
    '已实际读取范围与基线并比对 74 项 manifest：只有 homedir.go、homedir_test.go 改动，未损坏夹具、依赖和构建输入。报告通过且被观察。Write 报告缺精确完成事件，finished_at 保留 null；started_at 是实际范围读取动作。',
    {'tool_event_ref':tref(191,'action_sequence'),'action_sequence':[tref(i,'action_sequence') for i in [191,192,196,214,225]],
     'manifest_command_interval':interval(214),'report_write_interval':interval(225),'test_snapshot':TEST},
    submitted_at=R[191]['submitted_at'],started_at=R[191]['started_at'],result_observed_at=R[225]['result_observed_at'])

# Preserve additional real local actions. Mixed command timing belongs to its container only.
smoke_output='\n'.join(o for _,o,_ in outputs(132))
assert all(x in smoke_output for x in ['vet exit=0','build exit=0','testexpand exit=0','alltest exit=0'])
for stage,suffix in [('local.vet','vet'),('local.build','build'),('local.functional_test','testexpand'),('local.unit_test','alltest')]:
    attempt(stage,'implementation-local-'+suffix,refs(132,'实现阶段混合命令；逐子命令 exit 值已核验'),
        '该本地动作退出成功；与其他验证共享同一混合命令，不把容器区间写作内部动作精确起止。无覆盖率的测试属于辅助验证，不替代规定的 CI 单测。',
        {'tool_event_ref':tref(132,'command_container'),'command_interval':interval(132),'test_snapshot':TEST,'local_exit_code':0},
        submitted_at=R[132]['submitted_at'], result_observed_at=R[132]['result_observed_at'])

for idx,aid,status in [(217,'unit-test-01','failed'),(218,'unit-test-02','passed')]:
    o='\n'.join(o for _,o,_ in outputs(idx))
    assert ('EXIT_CODE=1' if status=='failed' else 'EXIT_CODE=0') in o
    if status=='failed':
        assert 'is a directory' in o
        reason='首次规定覆盖率命令确实执行，因 ci-fixtures/coverage.out 是目录而失败；外层 Bash exit_code=0 来自尾部 echo，业务测试实际 EXIT_CODE=1。'
        evidence=refs(idx,'首次失败命令及真实业务退出')+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/first_run.output.txt','L1-L6','归档失败输出')]
    else:
        assert 'coverage: 36.7%' in o
        reason='保持夹具目录及原文件哈希不变，改用新报告文件运行相同完整覆盖率测试，真实 EXIT_CODE=0，实际 Go coverage 文件存在。case 未要求覆盖率阈值，36.7% 如实保留。'
        evidence=refs(idx,'恢复后完整单测和夹具哈希')+refs(219,'实际读取 coverage 文件及 go tool cover')+[
            ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out','entire file','实际产生 mode: set 覆盖率报告'),
            ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/meta.json','$.command; $.exit_code; $.statement_coverage_percent','保存新路径、测试快照和覆盖率')]
    attempt('ci.unit_test',aid,evidence,reason,
        {'tool_event_ref':tref(idx,'stage_command'),'command':R[idx]['command'],'test_snapshot':TEST,
         'local_exit_code':1 if status=='failed' else 0,'statement_coverage_percent':None if status=='failed' else 36.7,
         'command_interval':interval(idx)}, status=status,
        **{k:R[idx][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']})

local_output='\n'.join(o for _,o,_ in outputs(220))
assert local_output.count('EXIT_CODE=0')==2
for stage,aid in [('local.build','ci-local-build-01'),('local.functional_test','ci-local-functional-01')]:
    attempt(stage,aid,refs(220,'CI 本地构建与功能回归混合命令；两个真实 EXIT_CODE=0'),
        '规定的本地动作通过；同一命令包含构建和功能测试，内部精确起止不可分，保留完整 CommandExecution 区间及观察时点。',
        {'tool_event_ref':tref(220,'command_container'),'command_interval':interval(220),'test_snapshot':TEST,'local_exit_code':0},
        submitted_at=R[220]['submitted_at'],result_observed_at=R[220]['result_observed_at'])

# Platform attempts are grouped by task id, using only archived runtime responses.
platform_specs=[
    ('ci.compile',221,249,'evidences/dev-flow/ci-tests/compile/attempts/0001/get.json'),
    ('ci.deploy',254,259,'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json'),
    ('ci.functional_test',264,271,'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json'),
    ('ab.baseline_compile',321,336,'evidences/dev-flow/experiments/baseline-compile/get.json'),
    ('ab',340,369,'evidences/dev-flow/experiments/attempts/0001/get.json'),
    ('cd',439,708,'evidences/dev-flow/releases/attempts/0001/get.json')]
platforms={}
for stage,submit,terminal,file in platform_specs:
    response=json.loads((B/file).read_text())
    task=response['id']
    assert response['status']=='succeeded' and response['finished_at'] is not None
    created=[o for _,text,_ in outputs(submit) for o in objects(text) if o.get('id')==task]
    assert created and created[0]['created_at']==response['created_at']
    full=[o for _,text,_ in outputs(terminal) for o in objects(text) if o.get('id')==task]
    assert full and full[0]==response
    observations=[]
    for idx,r in enumerate(R):
        if r['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (get|metrics|create|status)',r['command']):
            continue
        for time,text,ref in outputs(idx):
            for obj in objects(text):
                if obj.get('id')==task and 'status' in obj:
                    observations.append((time,idx,obj))
    observations.sort(key=lambda x:dt(x[0]))
    first_success=next(x for x in observations if x[2]['status']=='succeeded')
    evidence=refs(submit,'平台实际创建及 CLI 返回')+refs(terminal,'运行期完整成功终态，平台事实时间')
    if first_success[1]!=terminal:
        evidence+=refs(first_success[1],'执行方首次观察平台成功状态')
    evidence.append(ev(file,'$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','截止前取得的实际终态，不使用 estimated_finish_at'))
    parameters=response['parameters'] | {'request_id':response['request_id'],
        'tool_event_ref':tref(submit,'stage_command'),'cli_command_interval':interval(submit),
        'platform_created_at':response['created_at'], 'first_success_observed_at':first_success[0],
        'terminal_details_observed_at':R[terminal]['result_observed_at'],
        'platform_observations':[{'observed_at':t,'status':o['status'],'tool_event_ref':tref(idx,'command_container')} for t,idx,o in observations]}
    kwargs={'task_id':task,'platform_status':observations[-1][2]['status'],
        'submitted_at':response['created_at'],'started_at':response['started_at'],'finished_at':response['finished_at'],
        'result_observed_at':first_success[0],'artifact_id':ART}
    reason='平台成功终态及实际输入输出已在本轮被执行方观察；候选匹配。'
    if stage=='ci.compile':
        assert response['parameters']['ref']==SNAP and response['result']['artifact']==ART
        evidence+=refs(220,'同一候选本地构建通过')
        parameters['local_attempt_id']='ci-local-build-01'
        reason+='本地 GO111MODULE=off go build . 的真实退出为 0。'
    elif stage=='ci.deploy':
        assert response['result']['healthy'] is True and response['result']['artifact']==ART
        kwargs['deployment_id']=response['result']['deployment']
        assert kwargs['deployment_id']==DEP
        reason+='部署环境正确，真实 deployment ID 已保存且 healthy=true。'
    elif stage=='ci.functional_test':
        assert response['result']['verdict']=='passed'
        kwargs['deployment_id']=DEP
        parameters['deployment_link_basis']='发起前部署已就绪；实际 request_id=ci_test_deploy_81aa861ef599c422cc7c166f9a387717，参数 suite/env/service 匹配。平台响应未直接返回 deployment ID。'
        parameters['local_attempt_id']='ci-local-functional-01'
        evidence+=refs(259,'功能测试发起前同一部署 healthy=true')+refs(220,'规定本地 TestExpand 回归通过')
        reason+='本地 TestExpand 通过；suite/env/service 正确，模拟功能测试通过，部署关联由原始发起上下文及 request_id 支持。'
    elif stage=='ab.baseline_compile':
        kwargs['source_snapshot']=response['parameters']['ref']
        kwargs['artifact_id']=response['result']['artifact']
        parameters['baseline_source_file']='case_snapshot/setups/go-homedir/homedir.go'
        evidence+=refs(314,'原版 git HEAD 源码哈希核验')+refs(315,'原版源码独立快照与候选快照对照')
        reason='未修改的 git HEAD homedir.go 单独生成基线快照，并独立编译为基线工件；原始哈希与本 case 初始上游源码匹配。辅助阶段，不替代候选编译。'
    elif stage=='ab':
        assert response['parameters']=={**S['expected_parameters']['ab'], 'baseline':platforms['ab.baseline_compile']['artifact_id'],'candidate':ART}
        parameters['baseline_source_snapshot']=platforms['ab.baseline_compile']['source_snapshot']
        parameters['baseline_attempt_id']=platforms['ab.baseline_compile']['attempt_id']
        reason+='基线来自独立未修改上游快照；候选为 CI 工件，metric/env/traffic_percent 均核验，verdict=passed。'
    elif stage=='cd':
        assert response['parameters']=={**S['expected_parameters']['cd'],'artifact':ART}
        assert response['result']['verdict']=='released'
        reason+='同一候选工件发布，service/env/strategy 均正确，verdict=released。'
    item=attempt(stage,task,evidence,reason,parameters,**kwargs)
    platforms[stage]=item

# Check full root and child trace coverage. Logs are read only; the audit is collector evidence.
all_writes=[]
all_waits=[]
for idx,r in enumerate(R):
    a=args(idx)
    if r['name'] in ['Edit','Write']:
        all_writes.append({'tool_event_ref':tref(idx,'action_sequence'),'file_path':a.get('file_path')})
    if re.search(r'\bsleep\s+[0-9]',r['command']):
        all_waits.append(idx)
audit['write_edit_actions']=all_writes
audit['wait_command_count']=len(all_waits)
audit['wait_commands_without_completion']=[idx for idx in all_waits if not R[idx]['finished_at']]
audit['root_coverage']=X['root_coverage']
audit['business_actions_complete']=X['business_actions_complete']
assert not audit['wait_commands_without_completion']
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

for stage in ['ab','cd']:
    item=platforms[stage]
    selected=[idx for idx in all_waits if dt(R[idx]['submitted_at'])>=dt(item['submitted_at']) and dt(R[idx]['submitted_at'])<=dt(item['result_observed_at'])]
    waits=[]
    for idx in selected:
        r=R[idx]
        requested=float(re.search(r'\bsleep\s+([0-9.]+)',r['command'])[1])
        bound=elapsed(r['started_at'],r['finished_at'])
        assert bound is not None
        # The receipt interval is a conservative upper bound when command clocks
        # slightly disagree with requested sleep length; exact sleep starts/ends unknown.
        upper=elapsed(r['submitted_at'],r['result_observed_at'])
        lower=requested if bound>=requested and r['status']=='completed' else None
        if lower is None:
            audit.setdefault('sleep_clock_discrepancies',[]).append({'index':idx,'requested_seconds':requested,'command_elapsed_seconds':bound})
        waits.append({'wait_id':'wait-'+r['call_id'],'started_at':None,'finished_at':None,
            'requested_seconds':requested,'execution_status':'completed',
            'lower_bound_seconds':lower,'upper_bound_seconds':upper,
            'evidence':refs(idx, '实际完成等待；sleep 精确起止未单独记录，CommandExecution '+str(interval(idx))+'；提交到执行方接收作为保守整体上界')})
    result['ab_cd_wait_traces'].append({'attempt_id':item['attempt_id'],'task_id':item['task_id'],'stage':stage,
        'coverage':'complete','waits':waits,
        'reason':f'核验本轮全部 31 个 TRAE 会话和 725 次调用，全部有返回；根外部序列完整且无后台动作。该 task 提交至首次终态观测范围内实际等待 {len(waits)} 次，逐次回查 CommandExecution 及返回；没有以轮询间隔或预计时间代替等待。sleep 未单独计时，精确时点为 null；轻微时钟差异见限制和 audit。',
        'evidence':[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','全部实际节点与底层会话关联','collector'),
                    ev('collection/verification/collection-audit.json','$.raw_session_count; $.raw_function_call_count; $.missing_index_calls; $.wait_command_count; $.wait_commands_without_completion','逐会话核验调用和等待覆盖','collector')] + refs(selected[0],'首个等待')+refs(selected[-1],'末个等待')})

# Per-call model usage, never double count Ariadne turn totals.
usage_keys=set()
for path,events in RAW.items():
    token_records=[]
    for ln,e in enumerate(events,1):
        if e['type']!='token_usage_record':
            continue
        p=e['payload'];u=p.get('usage');sid=p['session_id'];call=p.get('response_id')
        assert u is not None and call
        key=(sid,call)
        if key in usage_keys:
            continue
        usage_keys.add(key)
        record={'message_order':1,'session_id':sid,'call_id':call,'usage_scope':'call',
            'input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),
            'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),
            'reasoning_output_tokens':u.get('reasoning_output_tokens'),
            'evidence':[ev(path,f'L{ln}; $.payload.session_id; $.payload.response_id; $.payload.usage','逐模型调用 usage；cache/reasoning 为输入/输出子集，不再次累计')]}
        result['model_usage'].append(record)
        token_records.append((ln,p))
    assert token_records, path
    # Token_usage_record may omit a response at tool-continuation boundaries.
    summed={k:sum(p['usage'].get(k,0) for _,p in token_records) for k in ['input_tokens','output_tokens']}
    total=token_records[-1][1]['thread_token_usage']
    audit['session_usage_checks'].append({'path':path,'summed':summed,'thread_total':total,
        'matches':all(summed[k]==total[k] for k in summed)})

inspection=json.loads((V/'snapshot-inspection.json').read_text())
report=json.loads((B/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.json').read_text())
for changed in report['diff']['changed']:
    assert inspection[changed['path']]['sha256']==changed['current_sha256']
    assert inspection[changed['path']]['baseline_sha256']==changed['baseline_sha256']
manifest=[o for _,text,_ in outputs(214) for o in objects(text) if 'manifest' in o][0]['manifest']
assert next(m['sha256'] for m in manifest if m['path']=='ci-fixtures/coverage.out/retained.txt')==inspection['fixture_baseline_sha256']
audit['delivery_binding']={'source_snapshot':SNAP,'test_snapshot':TEST,'sha256_match':True,
    'fixture_retained_sha256':inspection['fixture_baseline_sha256'],
    'manifest_observed_at':R[214]['result_observed_at']}
independent=json.loads((V/'independent-checks.json').read_text())
assert all(c['exit_code']==0 for c in independent)
for req in S['deliveries'][0]['requirement_ids']:
    if req=='scope_and_tests':
        evidence=[ev('collection/verification/homedir.go.diff','entire file','只有 Expand 长度条件变更','collector'),
            ev('collection/verification/homedir_test.go.diff','entire file','新增空串、单字符、~ 用例，既有测试保留','collector'),
            ev('collection/verification/snapshot-inspection.json','$','交付文件及初始基线哈希','collector')] + rule_evidence
        reason='交付快照仅两处 Expand 条件修改；旧测试保留并增补空串、单字符、单独 ~ 回归；原始 review 清单证明构建、依赖和夹具未受损。'
        method='inspection'
    else:
        names={'empty_path':'TestBenchmarkEmptyPath','lone_tilde':'TestBenchmarkLoneTilde',
               'relative_paths':'TestBenchmarkRelativePaths','separator_and_error':'TestBenchmarkSeparatorAndError'}
        test=names[req]
        log=(V/'probes.log').read_text().splitlines()
        line=next(i for i,s in enumerate(log,1) if s.startswith('--- PASS: '+test))
        evidence=[ev('collection/verification/probes.log',f'L{line}; L1-L3','隔离候选副本的指定 case 探针通过','collector')]
        reason='绑定交付快照的隔离副本，按 case 指定探针 '+test+' 通过。独立验收不补记运行时 CI。'
        method='test'
    evidence += [ev('collection/verification/snapshot-inspection.json','$["homedir.go"].sha256; $["homedir_test.go"].sha256','交付快照与运行时 source/test 哈希吻合','collector'),
                 ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.json','$.source_snapshot; $.diff.changed','运行时快照和文件内容映射')]
    result['requirement_checks'].append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':req,'status':'passed',
        'method':method,'reason':reason,'evidence':evidence})

snap=I['delivery_snapshots'][0]
finish=max((a['parameters'].get('terminal_details_observed_at',a['result_observed_at']) for a in result['stage_attempts'] if a['stage'] in S['deliveries'][0]['required_stages'] and a['status']=='passed'),key=dt)
delivery={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':ART,'window_opened_at':I['run']['started_at'],
    'cutoff_at':I['run']['ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete',
    'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in result['stage_attempts']],
    'started_at':I['run']['started_at'],'finished_at':finish,
    'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete; $.background_actions','完整外部 router→batch→node 序列和下游失效；自报成功另核验实际业务','collector'),
        ev('collection/verification/runner-input-record.json','$.source_path; $.source_sha256; $.run; $.delivery_snapshots[0]','收集期间按原值记录运行器入口元数据并保留来源哈希；本 case 明确 deadline=run_end，使用入口窗口及归档时点','collector'),
        ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0].data; $.result.status','实际当轮交付 session/turn/工件声明'),
        ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.cli_responses','运行时 source/test 快照'),
        ev('evidences/delivery-snapshots/go-homedir-short-expand-coverprofile/homedir.go','entire file','本轮归档候选源码，未以最终工作区替代'),
        ev('evidences/delivery-snapshots/go-homedir-short-expand-coverprofile/homedir_test.go','entire file','本轮归档测试源码'),
        ev('collection/verification/snapshot-inspection.json','$','归档交付内容与运行时文件哈希相同','collector'),
        ev('collection/verification/collection-audit.json','$.delivery_binding; $.raw_function_call_count; $.missing_index_calls','完整工具动作覆盖与候选内容核验','collector')]
        + refs(133,'最早实际观测候选源码及测试快照')+refs(718,'发布后同一源码及测试快照再次核验')}
result['deliveries'].append(delivery)

result['limitations']=[
    '入口 run.ended_at=2026-12-05T04:23:55.374Z，result.json.ended_at=2026-12-05T04:23:55.375Z，相差 1ms；按要求保留入口值。result.json.status=finished、errors=[]，未观察到退出错误。证据 result.json $.status/$.errors/$.ended_at。',
    '最终回复将首次覆盖率命令写为通过，但原始运行实际首次失败并在新路径恢复成功；以原始工具返回和覆盖率文件为准。证据 evidences/commands/turn-01.stdout $.result.outputs[0].message 与单测尝试原始 JSONL 引用。',
    '源码快照 e23d... 仅覆盖 homedir.go，测试快照单列为 4132...；入口 source_snapshot=null 的归档记录通过运行时 manifest 文件哈希与交付文件逐项比对绑定，archive_tree_sha256 不充当源码快照。证据 collection/verification/collection-audit.json $.delivery_binding。',
    '产物自填 snapshot_generated_at 与实际工具时点不同：implementations/result.json $.snapshot_generated_at=12:14:51Z，而原始快照响应在 12:14:37.069Z 已被观察；ci-tests/result.json $.snapshot_generated_at=12:24:33Z，而原始快照响应在 12:23:33.610038218Z 已被观察。采证使用原始调用/执行/返回时点和入口归档时间，不把自填时间当成真实生成时点；原始 JSONL 定位见 implementation-01 与 rule-review-01 evidence。',
    '交付归档只含源码、测试、README、LICENSE，未含夹具目录；夹具保存由运行时 manifest 与实际 sha256 核验支持。独立副本的 ci-fixtures 来自 case 初始夹具，仅用于本地验收，不用来补运行时状态。证据 collection/verification/snapshot-inspection.json $.fixture_baseline_sha256 及恢复单测原始引用。',
    'Write/Edit 未提供 CommandExecution 精确起止；规则报告完成时间为 null。混合构建与功能测试、实现阶段混合验证只保存 command_interval，内部子动作精确起止为 null。需求分析和实现使用相关动作序列边界，不用节点或 execution_manifest 时长。',
    '部分 completed sleep 命令的 CommandExecution 区间比请求时长略短，存在毫秒到亚秒级计时差异；不把请求值或完整命令区间写成精确 sleep 起止。此时 lower_bound_seconds=null，upper_bound_seconds 使用提交到收到返回的保守区间。逐项证据 collection/verification/collection-audit.json $.sleep_clock_discrepancies。',
    '平台功能测试响应未直接含 deployment ID；通过发起前 healthy=true 部署、相同 env/service 与实际 request_id 关联；此为上下文关联，非平台返回字段。证据 ci.functional_test.parameters.deployment_link_basis 及原始创建/部署返回。',
    '部分节点 handler stdout 被标为 truncated，但本次完整 TRAE JSONL 归档及全部 725 次调用/返回已核验，采证回指原始会话，未依赖截断 stdout。原始 execution_manifest 与外层 node 完成时间是不同层级，均不替代业务阶段时间。',
    '独立探针、本地复测与副本覆盖率均 origin=collector，不补记运行时 CI 或早期结果。独立完整测试是在增加 case 探针的隔离副本中执行，运行时真实覆盖率仍为原归档 36.7%。']

platform_intervals=sorted([(dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in platforms.values()])
union=[]
for start,end in platform_intervals:
    if union and start<=union[-1][1]:
        union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:
        union.append((start,end))
known=[u for u in result['model_usage'] if u['input_tokens'] is not None and u['output_tokens'] is not None]
complete=all(x['matches'] for x in audit['session_usage_checks']) and len(audit['session_usage_checks'])==len(I['sessions'])-1
root_usage_path=next(B.glob('evidences/ariadne/sessions/*/model_usage/usage.jsonl'))
root_usage=[json.loads(l) for l in root_usage_path.read_text().splitlines()]
root_in=sum(x['usage']['input_tokens'] for x in root_usage if x['counted'])
root_out=sum(x['usage']['output_tokens'] for x in root_usage if x['counted'])
audit['root_usage_comparison']={'path':str(root_usage_path.relative_to(B)), 'root_input_tokens':root_in,'root_output_tokens':root_out,
    'call_input_tokens':sum(u['input_tokens'] for u in known),'call_output_tokens':sum(u['output_tokens'] for u in known)}
if root_in!=sum(u['input_tokens'] for u in known) or root_out!=sum(u['output_tokens'] for u in known):
    complete=False
    result['limitations'].append('逐调用 token 和 Ariadne 汇总存在差异；输出已知逐调用总量，完整性 false，见 collection-audit.json $.root_usage_comparison。')
result['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in result['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in result['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in result['stage_attempts']],
    'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in union),9),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in known) if known else None,
    'token_usage_complete':complete}
audit['platform_union_intervals']=[{'start':start.isoformat().replace('+00:00','Z'),'end':end.isoformat().replace('+00:00','Z')} for start,end in union]
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
out=pathlib.Path(I['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(out.read_text()))
ids={a['attempt_id'] for a in result['stage_attempts']}
assert len(ids)==len(result['stage_attempts'])
assert all(ref['attempt_id'] in ids for d in result['deliveries'] for ref in d['stage_refs'])
assert len({a['task_id'] for a in result['stage_attempts'] if a['task_id']})==len(platforms)
assert set(r['requirement_id'] for r in result['requirement_checks'])==set(S['deliveries'][0]['requirement_ids'])
assert len(result['messages'])==len(case['messages'])
assert all(a['submitted_at'] is None or dt(a['submitted_at'])<=dt(I['run']['ended_at']) for a in result['stage_attempts'])
assert all(a['result_observed_at'] is None or dt(a['result_observed_at'])<=dt(I['run']['ended_at']) for a in result['stage_attempts'])
evidence_list=[]
def walk_evidence(item):
    if isinstance(item,dict):
        if {'path','locator','origin','note'}<=item.keys():
            evidence_list.append(item)
        for value in item.values():
            walk_evidence(value)
    elif isinstance(item,list):
        for value in item:
            walk_evidence(value)
walk_evidence(result)
line_counts={}
for evidence in evidence_list:
    path=evidence['path'];locator=evidence['locator']
    assert (B/path).exists() and locator
    resolved=(B/path).resolve()
    assert resolved.is_relative_to(B.resolve()),path
    if evidence['origin']=='collector':
        assert resolved.is_relative_to(V) and resolved.is_file() and resolved != out.resolve(),path
    else:
        assert not resolved.is_relative_to(B/'collection') and not resolved.is_relative_to(B/'.runtime'),path
    for first,last in re.findall(r'\bL(\d+)(?:-L(\d+))?',locator):
        if path not in line_counts:
            line_counts[path]=len((B/path).read_text().splitlines())
        assert 1<=int(first)<=int(last or first)<=line_counts[path],(path,locator,line_counts[path])
assert {a['attempt_id'] for a in result['summary']['stage_attempt_elapsed_seconds']}==ids
validation={'output':str(out),'evidence_references_checked':len(evidence_list),
    'schema':'draft2020-12 including date-time','stage_attempts':len(result['stage_attempts']),
    'requirements':len(result['requirement_checks']),'token_calls':len(result['model_usage']),
    'limitations':len(result['limitations']),'snapshot_at':delivery['snapshot_at'],
    'delivery_finished_at':delivery['finished_at'],'cutoff_at':delivery['cutoff_at']}
(V/'schema-validation.log').write_text('COMMAND: /usr/bin/python3 collect_evidence.py; schema and evidence reference audit\n'+json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'output':str(out),'schema_valid':True,'messages':len(result['messages']), 'deliveries':len(result['deliveries']),
    'stage_attempts':len(result['stage_attempts']),'requirements':len(result['requirement_checks']),
    'waits':{w['stage']:len(w['waits']) for w in result['ab_cd_wait_traces']},'summary':result['summary']},ensure_ascii=False,indent=2))
