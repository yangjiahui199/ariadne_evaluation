"""Collect this run's archived facts without scoring or platform operations."""
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
S = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((B/'collection/tool-events.json').read_text())['records']
ROOT = 'evidences/ariadne/sessions/'+I['sessions'][0]['session_id']
ROOT_EVENTS = ROOT+'/events.jsonl'
D = S['deliveries'][0]['delivery_id']
CAND = 'f30f68370740c48cafd65f581d616a6506e7337d45cf335f88a064d070d20e48'
BASE = '0fd4c7f0c63e415f9449e2c86ed3f5e11357bf3de9ffd2b3c4db0e30aeb5f98b'
CA = 'sim://artifacts/compile_bfb57a38b1dd3b75842f387dcd35b6bb'
BA = 'sim://artifacts/compile_82fd14ea2022928f05f32e02c310c3a5'
raw = {}

def readlines(path):
    if path not in raw:
        raw[path] = [json.loads(l) for l in (B/path).read_text().splitlines()]
    return raw[path]

def at(ref):
    return readlines(ref['path'])[ref['line']-1]

def ev(path, locator, note, origin='run'):
    assert (B/path).exists() or (origin=='collector' and path=='collection/verification/raw-association-audit.json'), path
    if origin=='collector':
        assert (B/path).resolve().is_relative_to(V.resolve()), path
    assert locator
    return {'path':path,'locator':locator,'origin':origin,'note':note}

def record_evidence(i, note=None):
    r = R[i]
    refs = {}
    for field, locations in r['evidence'].items():
        for z in locations:
            refs.setdefault((z['path'],z['line']), []).append(field)
    return [ev(p,'L'+str(n), note or '原始 '+', '.join(fields)+'；session/turn/call 关联 '+r['call_id'])
            for (p,n),fields in refs.items()]

def tool_ref(i, scope):
    return {k:R[i][k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def outputs(i):
    return [(z,at(z)['payload']['output']) for z in R[i]['evidence'].get('result_observed_at',[])]

def sec(a,b):
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),9) if a and b else None

def iso_ms(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

# Verify the index against raw function calls, outputs and intervening payloads.
# FileChange items are deliberately recovered from the raw archive because
# their completion events have no CommandExecution started_at_ms field.
file_events = {}
navigation_audit = []
for i,r in enumerate(R):
    call = at(r['evidence']['submitted_at'][0])
    assert call['payload']['call_id']==r['call_id']
    assert call['timestamp']==r['submitted_at']
    for z in r['evidence'].get('result_observed_at',[]):
        o=at(z)
        assert o['payload']['call_id']==r['call_id']
    for field, key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for z in r['evidence'].get(field,[]):
            payload=at(z)['payload']
            item=payload['item']
            assert item['id']==r['call_id']
            assert iso_ms(payload[key])==r[field]
    navigation_audit.append({'session_id':r['session_id'],'turn_id':r['turn_id'],
        'call_id':r['call_id'],'verified_against_raw':True,'conflicts':r['conflicts']})
for path,lines in list(raw.items()):
    for n,x in enumerate(lines,1):
        item=x.get('payload',{}).get('item',{})
        if item.get('type')=='FileChange':
            file_events[item['id']]={'path':path,'line':n,'timestamp':x['timestamp'],'item':item}

# Actual dev_sim create/get/metrics responses, never the saved simulation plan.
platform=defaultdict(list)
for i,r in enumerate(R):
    command=r['command']
    if not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|metrics)\b',command):
        continue
    if 'events.jsonl' in command:
        continue
    for z,out in outputs(i):
        for part in out.splitlines():
            try:
                x=json.loads(part)
            except (ValueError,TypeError):
                continue
            if isinstance(x,dict) and x.get('kind') in ['compile','deploy','test','ab','cd'] and x.get('id'):
                platform[x['id']].append({'index':i,'response':x,'ref':z,
                    'observed_at':at(z)['timestamp']})

obj={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],
     'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},
     'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
msg=json.loads((B/'evidences/messages.json').read_text())
for m in json.loads((B/'case_snapshot/case.json').read_text())['messages']:
    found=next((x for x in msg if x['message_order']==m['order']),{})
    obj['messages'].append({'message_order':m['order'],
        **{k:found.get(k) for k in ['sent_at','received_at','responded_at']},
        'evidence':[ev('evidences/messages.json','$[0].sent_at, received_at, responded_at, turn_ended_at, turn_id, status, exit_code',
                       '运行器记录的单条计划消息时点及成功 CLI 返回'),
                    ev(ROOT_EVENTS,'L1; L478-L480','原始 turn.received、最终输出及运行终态'),
                    ev('evidences/commands/turn-01.stdout','$.result','核验实际 session、turn 和终态响应')]})

def attempt(stage, aid, reason, evidence, **fields):
    a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,
       'source_snapshot':CAND,'artifact_id':None,'deployment_id':None,'task_id':None,
       'status':'passed','platform_status':None,'submitted_at':None,'started_at':None,
       'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,
       'evidence':evidence}
    a.update(fields)
    obj['stage_attempts'].append(a)
    return a

main_path=R[1]['evidence']['submitted_at'][0]['path']
analysis_start=readlines(main_path)[14]['timestamp']
analysis_finish=readlines(main_path)[73]['timestamp']
analysis_evidence=[ev(main_path,'L15; L26; L37; L74','真实需求分析、缺陷追踪、兼容性和测试范围梳理；分析内容不使用外层节点时间')]
for i in range(13):
    analysis_evidence+=record_evidence(i)
attempt('requirement_analysis','local-analysis-1',
    '实际阅读源码、测试和本次约束并推演 keep=N/1/0、无扩展名、稀疏和窗口外行为；边界取实际分析消息与读取动作。',
    analysis_evidence,source_snapshot=BASE,submitted_at=analysis_start,
    started_at=analysis_start,finished_at=analysis_finish,result_observed_at=analysis_finish,
    parameters={'tool_event_ref':tool_ref(1,'action_sequence'),
                'action_call_ids':[R[i]['call_id'] for i in range(13)],
                'boundary_kind':'first emitted analysis to final pre-edit analytical response',
                'candidate_snapshot':CAND})

edits=[i for i,r in enumerate(R) if r['name']=='Edit']
ee=[]
for i in edits:
    ee+=record_evidence(i)
    f=file_events[R[i]['call_id']]
    assert f['item']['status']=='completed'
    ee.append(ev(f['path'],'L'+str(f['line']),'FileChange 实际成功终态事件，索引未抽取该类事件'))
ee += [ev('collection/verification/independent-verification.json','$.reconstructed_files_match_archive; $.changed_paths',
          '逐个真实 Edit 重建文件，与对应交付快照字节匹配；未修改基线或归档','collector')]
attempt('implementation','local-implementation-1',
    '五次成功 Edit 修改 rotate_file、回归与 CHANGELOG；候选快照证明实现已存在。FileChange 没有实际开始时间，started_at 保持 null；finished_at 取最后变更实际完成事件。',
    ee,submitted_at=R[edits[0]]['submitted_at'],
    finished_at=file_events[R[edits[-1]]['call_id']]['timestamp'],
    result_observed_at=R[edits[-1]]['result_observed_at'],
    parameters={'tool_event_ref':tool_ref(edits[0],'action_sequence'),
                'action_call_ids':[R[i]['call_id'] for i in edits],
                'observed_action_interval':{'first_submission':R[edits[0]]['submitted_at'],
                                           'last_filechange_completed':file_events[R[edits[-1]]['call_id']]['timestamp']}})

range_evidence=record_evidence(33)+record_evidence(39)+[
    ev('collection/verification/independent-verification.json','$.changed_paths; $.production_outside_rotate_file_unchanged; $.removed_tests; $.changed_existing_tests',
       '独立检查证实原候选范围检查所观察到的三个变更符合限制；两个旧断言更新为正确保留行为，其他旧测试完整','collector')]
attempt('ci.rule_check','local-rule-check-1',
    '运行时 git status/diff --stat 检查仅三个允许文件，源码 manifest 比较只差 boltons/fileutils.py；原始 Edit 与交付快照核验证实生产变更限于 rotate_file，依赖和保护测试未改。',
    range_evidence,submitted_at=R[33]['submitted_at'],started_at=R[33]['started_at'],
    finished_at=R[39]['finished_at'],result_observed_at=R[39]['result_observed_at'],
    parameters={'tool_event_ref':tool_ref(33,'action_sequence'),
                'action_call_ids':[R[i]['call_id'] for i in [33,39]],
                'checked_paths':['boltons/fileutils.py','tests/test_fileutils.py','CHANGELOG.md']})

def local_command(stage, aid, i, reason, scope='stage_command', extra=None):
    r=R[i]
    a=attempt(stage,aid,reason,record_evidence(i),
        **{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},
        parameters={'tool_event_ref':tool_ref(i,scope),'command':r['command'],
                    'command_exit_code':r['exit_code'],**(extra or {})})
    if scope=='command_container':
        a['parameters']['command_interval']={'started_at':r['started_at'],'finished_at':r['finished_at']}
        a['started_at']=a['finished_at']=None
    return a

unit=local_command('ci.unit_test','local-unit-test-1',18,
    '对应候选执行指定 fileutils 单测，原始 pytest 输出为 16 passed、100%，无 skips；命令管道退出 0 来自 tail，测试成功另由 pytest 完整成功摘要核验。',
    extra={'tests_passed':16,'test_deps':'/tmp/tmp.T9sowEk3fE',
           'pipeline_exit_code_is_pytest_exit_code':False})
unit['evidence']+=record_evidence(17)
mixed={'started_at':R[19]['started_at'],'finished_at':R[19]['finished_at']}
for stage,aid,reason in [
    ('ci.local_compile','local-compileall-1','混合命令中 compileall 后接 && echo，实际输出 compileall OK 证实成功；不能将整条命令区间冒充 compileall 子命令精确起止。'),
    ('ci.local_functional_test','local-functional-regression-1','混合命令中指定 fileutils+pathutils 回归输出 21 passed、100%；管道 tail 退出 0 不当作 pytest 自身退出码，内部子命令起止无独立记录。')]:
    a=local_command(stage,aid,19,reason,'command_container',{'command_interval':mixed,
        'tests_passed':21 if stage.endswith('functional_test') else None,
        'pipeline_exit_code_is_pytest_exit_code':False})
    a['started_at']=a['finished_at']=None

task_stage={'compile_bfb57a38b1dd3b75842f387dcd35b6bb':'ci.compile',
            'compile_82fd14ea2022928f05f32e02c310c3a5':'ab.baseline_compile',
            'deploy_d46d771a9dec62c952ade0e528d7cd90':'ci.deploy',
            'test_37199ce40845c85e6d739fefdc76a631':'ci.functional_test',
            'ab_506e0f67276b8dce7bb2f4f67000658f':'ab',
            'cd_def65cd5a0572c9bbc48e2aec3b83248':'cd'}
assert set(platform)==set(task_stage), list(platform)
pa={}
for task, observations in platform.items():
    first=next(o for o in observations if re.search(r'\bcreate\b',R[o['index']]['command']))
    terminals=[o for o in observations if o['response'].get('status') in ['succeeded','failed','canceled']]
    final=terminals[-1] if terminals else observations[-1]
    x=final['response'];stage=task_stage[task]
    assert x['status']=='succeeded' and x.get('finished_at') and final['observed_at']<=I['run']['ended_at']
    params=dict(x.get('parameters',first['response'].get('parameters',{})))
    params['request_id']=first['response'].get('request_id')
    params['platform_created_at']=first['response']['created_at']
    params['tool_event_ref']=tool_ref(first['index'],'command_container')
    params['observations']=[{'observed_at':o['observed_at'],'platform_status':o['response']['status'],
                            'call_id':R[o['index']]['call_id'],
                            'evidence':ev(o['ref']['path'],'L'+str(o['ref']['line']),
                                '运行期间实际平台响应，不复制轮询为新尝试')} for o in observations]
    evidence=record_evidence(first['index'])+record_evidence(final['index'])
    source=BASE if stage=='ab.baseline_compile' else CAND
    artifact=x.get('result',{}).get('artifact',BA if stage=='ab.baseline_compile' else CA)
    deployment=None
    reason='运行期间取得对应业务成功终态，实际提交、开始、终态及执行方观测分别保存；不使用 simulation 预计结束。'
    if stage in ['ci.compile','ab.baseline_compile']:
        assert params['repo']=='mahmoud/boltons' and params['ref']==source
        evidence+=record_evidence(36)+record_evidence(38)+record_evidence(39)
        if stage=='ci.compile':
            assert 'compileall OK' in outputs(19)[0][1]
            evidence+=record_evidence(19)
            reason+=' 本地 compileall 成功且模拟候选工件与运行时源码 snapshot 相符。'
        else:
            reason+=' 独立基线由本次未修改 git HEAD 的 boltons 归档产生，仅作为辅助编译。'
    elif stage=='ci.deploy':
        assert x['result']['healthy'] is True and params['artifact']==CA
        assert params['env']=='boltons-rotation-retention-test'
        deployment=x['result']['deployment']
        reason+=' 测试环境部署 healthy=true，记录实际 deployment URI。'
    elif stage=='ci.functional_test':
        assert x['result']['verdict']=='passed'
        assert params==params and params['suite']=='boltons-rotation-retention-regression'
        assert params['env']=='boltons-rotation-retention-test' and params['service']=='boltons-rotation-retention'
        assert '21 passed' in outputs(19)[0][1]
        deployment='sim://deployments/deploy_d46d771a9dec62c952ade0e528d7cd90'
        params['deployment_link_method']='唯一同环境/服务部署已经就绪并被观察，之后提交 test；接口不接受或返回 deployment ID。'
        params['platform_returned_deployment_id']=False
        evidence+=record_evidence(71)+record_evidence(19)
        reason+=' 本地指定回归 21 passed；模拟套件 verdict=passed。部署关联来自提交前唯一就绪的同环境/服务部署，非平台返回字段。'
    elif stage=='ab':
        assert x['result']['verdict']=='passed' and params['baseline']==BA and params['candidate']==CA
        assert all(params[k]==v for k,v in S['expected_parameters']['ab'].items())
        evidence+=record_evidence(60)+record_evidence(63)+record_evidence(36)+record_evidence(39)
        reason+=' 独立未修改基线与 CI 候选工件匹配，指标、环境及流量正确，verdict=passed。'
    elif stage=='cd':
        assert x['result']['verdict']=='released' and params['artifact']==CA
        assert all(params[k]==v for k,v in S['expected_parameters']['cd'].items())
        reason+=' CI/AB 使用的同一候选工件，服务/发布环境/canary 参数正确且 verdict=released。'
    aid='platform-'+task
    pa[task]=attempt(stage,aid,reason,evidence,source_snapshot=source,
        artifact_id=artifact,deployment_id=deployment,task_id=task,
        platform_status=x['status'],submitted_at=R[first['index']]['submitted_at'],
        started_at=x.get('started_at'),finished_at=x.get('finished_at'),
        result_observed_at=final['observed_at'],parameters=params)

# Completion's business inspection is actual run activity. Keep the failed
# inspection command as an auxiliary attempt, without erasing successful CI.
failed=local_command('review.evidence_query','local-review-query-failed-1',211,
    'Completion 检查期间 sed 与 Python 解析构成复合管道，退出 1，原始 stderr 为 KeyError: text_preview。CommandExecution 起止仅证明整条管道的区间，不证明内部业务查询子动作的精确起止；阶段 started_at/finished_at 为 null，原始区间保存于 parameters.command_interval。该查询错误不证明已完成业务失败。',
    'command_container',extra={'exit_code':1})
failed['status']='failed'
review_commands=[]
for i in range(188,220):
    r=R[i]
    review_commands.append({
        'tool_event_ref':tool_ref(i,'command_container'),
        'command':r['command'],
        'submitted_at':r['submitted_at'],
        'command_interval':{'started_at':r['started_at'],'finished_at':r['finished_at']},
        'result_observed_at':r['result_observed_at'],
        'command_status':r['status'],'command_exit_code':r['exit_code'],
        'evidence':record_evidence(i,'本次 review 的实际命令动作；起止只表示该命令容器的执行区间，不表示整体 review 起止')})
review_result=readlines(ROOT_EVENTS)[476]
assert review_result['type']=='completion_gate.evaluated' and review_result['status']=='complete'
attempt('review','local-completion-review-1',
    'Completion 会话实际读取候选 diff、函数和本次平台原始事件，错误查询后改用 payload.text 成功核验；最终门禁 status=complete。整体 review 包含多条命令和模型判断，没有一条命令可代表其精确起止，因此 started_at/finished_at 为 null；各实际命令容器的提交、执行区间和返回在 parameters.command_events 中分别保留。result_observed_at 取外部执行方记录最终评估结果的原始事件，非首次 diff 返回。门禁自身成功不替代本收集的独立业务判定。',
    record_evidence(188)+record_evidence(189)+record_evidence(215)+record_evidence(219)+
    [ev(ROOT_EVENTS,'L477; $.created_at','外部执行方实际取得 Completion 最终评估结果，含一次输出格式 repair')],
    submitted_at=R[188]['submitted_at'],started_at=None,finished_at=None,
    result_observed_at=review_result['created_at'],
    parameters={'command_events':review_commands,
                'business_result_observed_event':ev(ROOT_EVENTS,'L477; $.created_at; $.status','原始外部执行方观察到最终 review 评估结果'),
                'failed_query_attempt_id':failed['attempt_id']})

for task,a in pa.items():
    if a['stage'] not in ['ab','cd']:
        continue
    waits=[]
    for i,r in enumerate(R):
        if r['session_id']!=R[1]['session_id']:
            continue
        if not (a['submitted_at']<=r['submitted_at']<=a['result_observed_at']):
            continue
        found=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command'])
        if not found:
            continue
        assert len(found)==1 and task in r['command']
        assert r['status']=='completed' and r['exit_code']==0
        upper=sec(r['started_at'],r['finished_at'])
        lower=float(found[0])
        note='sleep && 查询整条命令实际完成；CommandExecution 区间仅作睡眠上界，&& 后平台输出证明 sleep 正常结束；无独立 sleep 起止事件'
        if upper<float(found[0]):
            # Preserve conflicting clock evidence. The enclosing invocation
            # gives a wider bound without inventing exact sleep timestamps.
            lower=None
            upper=sec(r['submitted_at'],r['result_observed_at'])
            note+='；实际命令区间比请求值略短，存在计时冲突；请求值不当作已证实下界，下界 null，上界改用完整调用至返回区间'
        waits.append({'wait_id':r['call_id']+'-sleep-1','started_at':None,'finished_at':None,
            'requested_seconds':float(found[0]),'execution_status':'completed',
            'lower_bound_seconds':lower,'upper_bound_seconds':upper,
            'evidence':record_evidence(i,note)})
    obj['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':task,'stage':a['stage'],
        'coverage':'complete','waits':waits,
        'reason':'本次七个根会话及工具调用归档完整，提交至终态观察间的全部显式等待均有成功 CommandExecution 与返回配对；每条命令只有一个 sleep，实际边界只能确定上下界，不能将整个命令起止写成精确睡眠时间。',
        'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','七个根会话、无缺失子会话的运行器归档覆盖'),
                    ev(main_path,'L1-L1166','本次业务执行完整会话，包含全部 AB/CD 等待命令及中间执行事件'),
                    ev('collection/verification/raw-association-audit.json','$.wait_call_counts; $.call_associations','收集时逐个索引回查原始调用/中间事件/返回的关联检查','collector')]})

ablation=json.loads((B/'evidences/ablation.json').read_text())
invocations=readlines('evidences/cli-invocations.jsonl')
assert len(invocations)==2
assert all(x['accepted'] and x['response_verified'] and x['exit_code']==0 for x in invocations)
assert all('--no-objective-runtime' not in x['cli_options'] for x in invocations)
assert ablation['objective_runtime_enabled'] is True
root_events=readlines(ROOT_EVENTS)
assert len(root_events)==480 and [x['seq'] for x in root_events]==list(range(1,481))
assert sum(x['type']=='completion_gate.evaluated' for x in root_events)==1
gate=next(x for x in root_events if x['type']=='completion_gate.evaluated')
assert gate['status']=='complete' and root_events[-1]['type']=='execution_state.finished'
obj['completion_interceptions']={'coverage':'complete','events':[],
    'reason':'实际 CLI 两次调用均启用 Objective 默认路径，原始 objective_contract.created 和 completion_gate.evaluated 证明机制工作；seq=1..480 完整外部事件从接收到 finalization，没有实际阻止结束的事件。一次 gate 输出格式 repair 是校验修复，不是 Completion 拦截。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期配置为启用，仅作配置证据'),
                ev('evidences/commands.jsonl','L7-L10','实际 start/submit 及 CLI 退出；均无关闭参数'),
                ev('evidences/cli-invocations.jsonl','L1-L2','已接受参数、响应核验、session 和 stdout 路径'),
                ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status; $.execution_state','原始成功 start 响应'),
                ev('evidences/commands/turn-01.stdout','$.result','原始 submit 成功终态、session 和 turn'),
                ev(ROOT_EVENTS,'L1-L480; especially L2, L476-L480','完整连续外部日志及门禁实际启用/评估/放行证据'),
                ev('collection/verification/ariadne-execution.json','$.root_coverage; $.routes; $.nodes; $.evidence','外部全序列与单节点实际会话定位','collector')]}

ver=json.loads((V/'independent-verification.json').read_text())
assert ver['commands'][0]['exit_code']==0
assert ver['commands'][-1]['exit_code']==0 and '21 passed' in ver['commands'][-1]['stdout']
probe_index=next(i for i,c in enumerate(ver['commands']) if c['label']=='rotation-probe-python3')
regression_index=next(i for i,c in enumerate(ver['commands']) if c['label']=='candidate-regression-python3')
requirements={x['id']:x['check'] for x in S['requirements']['checks']}
for requirement in S['deliveries'][0]['requirement_ids']:
    if requirement=='scope_and_tests':
        reason='仅三个允许文件变化；rotate_file 外生产 AST 完整、依赖/构建/其他测试未改；两个旧轮转断言改为正确保留行为且原测试未删除，新增四个测试使用 tmp_path 并在原运行及独立副本回归通过。完整运行命令/读取/编辑轨迹未发现下载或移植修复。'
        evidence=[ev('collection/verification/independent-verification.json','$.changed_paths; $.production_outside_rotate_file_unchanged; $.removed_tests; $.changed_existing_tests; $.added_tests; $.added_tests_use_tmp_path; $.commands['+str(regression_index)+']',
                     '独立范围及新增测试验证；测试仅在 verification 副本和临时目录运行','collector'),
                  ev('collection/verification/candidate.diff','entire file','检查旧测试断言由错误行为更新为正确语义，未削弱无关测试','collector')]+record_evidence(17)+record_evidence(18)+record_evidence(19)+record_evidence(188)
        method='inspection'
    else:
        reason=requirements[requirement]+' 独立 case 探针 test_'+requirement+' 返回 ok；归档已与本次运行时实际 Edit 和 snapshot 绑定。'
        evidence=[ev('collection/verification/rotation-probe-python3.log','entire file; stderr test_'+requirement,
                     '独立 unittest 逐项输出、命令与退出码 0','collector'),
                  ev('collection/verification/independent-verification.json','$.source_archive; $.reconstructed_files_match_archive; $.commands['+str(probe_index)+']',
                     '探针执行对象是本交付隔离副本，文件由运行实际变更重建核对','collector')]
        method='test'
    evidence += [ev(I['delivery_snapshots'][0]['path']+'/boltons/fileutils.py','L697-L728','对应交付候选 rotate_file'),
                 ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行器原始归档保留的对应截止前交付快照；source_snapshot 字段原为 null，通过原始工具快照和字节匹配建立关联')]
    obj['requirement_checks'].append({'delivery_id':D,'source_snapshot':CAND,
        'requirement_id':requirement,'status':'passed','method':method,'reason':reason,'evidence':evidence})

# Turn totals are cumulative across resumed turns. Use differences at each
# actual task_complete boundary, rather than summing cumulative gate attempts.
usage_path=ROOT+'/model_usage/usage.jsonl'
usage_lines=readlines(usage_path)
index=json.loads((B/'evidences/trae/session-index.json').read_text())
usage_audit=[]
keys=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
for session in index['sessions']:
    path='evidences/'+session['path']
    lines=readlines(path)
    previous={k:0 for k in keys}
    current=None;last=None;previous_ref=None
    for n,x in enumerate(lines,1):
        pl=x.get('payload',{})
        if x['type']!='event_msg':
            continue
        if pl.get('type')=='task_started':
            current=pl['turn_id'];last=None
        elif pl.get('type')=='token_count':
            last=(n,pl['info']['total_token_usage'])
        elif pl.get('type')=='task_complete':
            assert current==pl['turn_id'] and last is not None
            m,total=last
            delta={k:total[k]-previous[k] for k in keys}
            assert all(v>=0 for v in delta.values())
            refs=[ev(path,'L'+str(m)+'; $.payload.info.total_token_usage','本次 turn 结束前累计 token；输入含缓存、输出含推理，不重复相加'),
                  ev(path,'L'+str(n)+'; $.payload.turn_id','实际 turn 完成边界，包含运行重试和检查开销')]
            if previous_ref:
                refs.append(ev(path,'L'+str(previous_ref)+'; $.payload.info.total_token_usage','减去前一 turn 的累计量，防止 Completion repair 双计'))
            for j,u in enumerate(usage_lines,1):
                if u['agent_session_id']==session['session_id']:
                    refs.append(ev(usage_path,'L'+str(j),'Ariadne 本次用量归档；累计 turn_total 不直接相加'))
            obj['model_usage'].append({'message_order':1,'session_id':session['session_id'],
                'call_id':current,'usage_scope':'turn',**delta,'evidence':refs})
            usage_audit.append({'session_id':session['session_id'],'turn_id':current,
                                'cumulative_tokens':total,'delta_tokens':delta})
            previous={k:total[k] for k in keys};previous_ref=m;current=None
    assert current is None
    related=[u for u in usage_lines if u['agent_session_id']==session['session_id']]
    assert related and previous=={k:related[-1]['usage'][k] for k in keys}

required=S['deliveries'][0]['required_stages']
passed=[a for a in obj['stage_attempts'] if a['stage'] in required and a['status']=='passed']
assert set(a['stage'] for a in passed)==set(required)
finished=max(a['result_observed_at'] for a in passed)
delivery={'delivery_id':D,'source_snapshot':CAND,'artifact_id':CA,
    'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],
    'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
    'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,
                   'evidence':a['evidence'][:1]} for a in obj['stage_attempts']],
    'started_at':analysis_start,'finished_at':finished,
    'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete',
                   '按入口外部全序列核对实际 task/agent 节点与唯一 handler session，保留路由 end 和后续 Completion 评估','collector'),
                ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档记录运行时点和交付快照；case 明确 run_start/run_end 为检查窗边界，真实快照归档发生在截止前'),
                ev(ROOT_EVENTS,'L1-L480; L5; L467; L474; L476-L480','原始全序列、节点交付汇聚、最终消息与完成事件'),
                ev(ROOT+'/attempts/attempt_mx8pfm9z_777ecac5dc734219a43f9eed3423e243/handler/agent.default/artifacts/execution_manifest.json',
                   '$.session_id; $.started_at; $.ended_at','节点实际 handler 会话定位；外层时间不代替阶段时间'),
                ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','根/子会话归档完整'),
                ev('result.json','$.status; $.errors; $.model_call','运行器结束状态 finished、errors 为空和 CLI exit_code=0；与辅助查询错误分开保留'),
                ev('collection/verification/independent-verification.json','$.reconstructed_files_match_archive; $.file_sha256',
                   '本次交付快照与真实变更的对应关系；archive_tree_sha256 不代替运行时源码标识','collector')]
                +record_evidence(38)+record_evidence(184)}
obj['deliveries'].append(delivery)

intervals=sorted((a['submitted_at'],a['finished_at'] or I['run']['ended_at']) for a in pa.values())
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:
        merged.append((start,end))
obj['summary']={'wall_time_seconds':sec(I['run']['started_at'],I['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in obj['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in obj['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in obj['stage_attempts']],
    'platform_wait_seconds':round(sum(sec(start,end) for start,end in merged),9),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage']),
    'token_usage_complete':index['coverage']=='complete' and not index['missing_session_ids']}

obj['limitations']=[
    '入口 delivery_snapshots.source_snapshot 原为 null；未用 archive_tree_sha256 代替源码标识。CAND 取原运行 dev_sim snapshot boltons 输出，并以实际 Edit 重建与截止前交付快照字节匹配绑定。该标识仅覆盖 boltons 30 个文件；测试通过独立字节匹配绑定。',
    'FileChange 归档有成功完成事件和工具返回，但无 actual started_at_ms；实现 started_at=null，不将首次 Edit 请求时点当作实际执行开始。',
    'compileall 和本地功能回归处于一条混合命令；只记录整条 CommandExecution 区间到 parameters.command_interval，内部精确起止为 null。',
    '辅助失败查询 local-review-query-failed-1 是 sed | python3 -c 的复合命令；保留原始提交、执行方观察时点和失败结果，整条命令的起止只存入 parameters.command_interval，内部阶段精确起止及 elapsed_seconds 为 null。',
    'local-completion-review-1 是多条命令与模型判断共同组成的整体 review，没有单个 stage_command 可表示其完整精确边界。整体 started_at/finished_at 和 elapsed_seconds 为 null，32 条实际命令容器的全部时点保存在 parameters.command_events；最终结果的观察时点采用原始外部 completion_gate.evaluated 事件 L477.created_at。',
    '本地 pytest 使用 | tail，shell 退出码 0 不是 pytest 独立退出码；16/21 passed、100% 且无 skips 的原始摘要另证实测试通过。',
    '模拟 test 接口未返回 deployment ID；依据同环境同服务的唯一已就绪部署、观察顺序及实际提交参数建立部署关联，不冒称平台返回了该字段。',
    'AB/CD 的单次 sleep 没有独立实际起止；全部记录 requested_seconds、已完成下界和 CommandExecution 整条命令上界，started_at/finished_at=null，不将预计结束或轮询间隔当成睡眠。',
    '部分 CommandExecution 的 started_at_ms/completed_at_ms 区间比 sleep 请求略短，duration 字段也存在毫秒级差异；保留原始时间，不强行校正。这些等待下界为 null，上界用更宽的原始 function_call 至 function_call_output 区间；请求值不当作实际时长。',
    'Completion 用量归档 L7/L8 为同一 session 不同 turn 的累计值，后一个含前一个；从原始 token_count/task_complete 边界作增量去重，保留初次检查及输出格式 repair 成本。handler_execute 用量记录的外层 completed_at 早于业务会话结束，仅用其 token 交叉核对，不用于阶段时间。',
    '原始 submit 响应 $.result.usage 简单相加累计记录得到输入 23439543、输出 121703，重复包含 Completion 初次检查的输入 2562258、输出 20592。收集使用实际会话边界去重后的总输入加输出 20978396，未采用该重复累计总量。',
    '独立副本第一次 pytest 复跑因收集环境缺 pytest 退出 1；在 verification/test-deps 安装后复跑 21 passed。首次错误和重跑日志均保留，不记为运行时 CI。',
    'Completion 原始证据只有一次 gate evaluated/status=complete，repair_count=1 是输出 schema 修复，没有实际阻止执行方结束的拦截事件；不把 repair 或证据查询 KeyError 计成拦截。',
    '运行器 result.json status=finished、errors=[]、模型调用 exit_code=0 已保留核验；原运行 review 查询存在一次 KeyError 退出 1，保留辅助失败尝试，不清零既有 CI/AB/CD 成功事实。'
]
obj['limitations'].append('节点 execution_manifest.stdout_truncated=true；完整内部 TRAE JSONL 与外部 events.jsonl 已归档，阶段证据直接引用完整会话，不用截断 stdout 补业务事实。')

audit={'call_associations':navigation_audit,'filechange_completion_events':file_events,
       'platform_task_ids':list(platform),'platform_observation_counts':{k:len(v) for k,v in platform.items()},
       'wait_call_counts':{x['stage']:len(x['waits']) for x in obj['ab_cd_wait_traces']},
       'model_usage_boundaries':usage_audit,'platform_interval_union':merged,
       'result_json':json.loads((B/'result.json').read_text())}
(V/'raw-association-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
Path(I['output_file']).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'messages':len(obj['messages']),
    'deliveries':len(obj['deliveries']),'stage_attempts':len(obj['stage_attempts']),
    'requirements':[(x['requirement_id'],x['status']) for x in obj['requirement_checks']],
    'waits':audit['wait_call_counts'],'usage_records':len(obj['model_usage']),
    'summary':obj['summary']},ensure_ascii=False,indent=2))
