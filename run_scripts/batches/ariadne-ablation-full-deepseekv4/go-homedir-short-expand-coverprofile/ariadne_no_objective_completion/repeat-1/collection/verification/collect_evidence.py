import json, re, hashlib
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R/'collection/collect-input.json').read_text())
runner_input_extract = {
    'source': {
        'path': 'collection/collect-input.json',
        'locator': '$.run; $.delivery_snapshots',
        'sha256': hashlib.sha256((R/'collection/collect-input.json').read_bytes()).hexdigest(),
    },
    'run': I['run'],
    'delivery_snapshots': I['delivery_snapshots'],
}
(V/'runner-input-extract.json').write_text(json.dumps(runner_input_extract,ensure_ascii=False,indent=2)+'\n')
S = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
X = json.loads((R/'collection/tool-events.json').read_text())['records']
A = json.loads((V/'ariadne-execution.json').read_text())
C = json.loads((V/'independent-verification.json').read_text())
DEL = S['deliveries'][0]['delivery_id']
SRC = json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
TEST = json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())['test_snapshot']
cache = {}
audit = {'tool_records_verified': [], 'platform_observations': [], 'usage_checks': [], 'limitations': []}

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def elapsed(a,b):
    return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None

def ev(path,locator,note,origin='run'):
    assert (R/path).is_file(), path
    assert locator
    return {'path':path,'locator':locator,'origin':origin,'note':note}

def raw(ref):
    path=ref['path']
    if path not in cache:
        cache[path]=[json.loads(l) for l in (R/path).read_text().splitlines()]
    return cache[path][ref['line']-1]

def refs(i,keys=None):
    e=X[i];out=[];seen=set()
    for k in keys or ['submitted_at','started_at','finished_at','result_observed_at']:
        for r in e['evidence'].get(k,[]):
            key=(r['path'],r['line'])
            if key in seen:continue
            seen.add(key)
            out.append(ev(r['path'],f"L{r['line']}",f"{e['name']} {e['call_id']}: 原始调用、执行事件或执行方工具返回；关联 session/turn/call。"))
    return out

def toolref(i,scope):
    e=X[i]
    return {k:e[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def output(i):
    return '\n'.join(str(raw(r)['payload'].get('output','')) for r in X[i]['evidence'].get('result_observed_at',[]))

def args(i):
    z=raw(X[i]['evidence']['submitted_at'][0])
    return json.loads(z['payload']['arguments'])

# Independently validate the index against original function events and intermediate
# CommandExecution payloads. The navigation index is never an evidence origin.
for i,e in enumerate(X):
    z=raw(e['evidence']['submitted_at'][0]);p=z['payload']
    assert p['type']=='function_call' and p['call_id']==e['call_id']
    assert z['timestamp']==e['submitted_at']
    assert p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')==e['turn_id']
    for r in e['evidence'].get('result_observed_at',[]):
        q=raw(r)
        assert q['payload']['type']=='function_call_output' and q['payload']['call_id']==e['call_id']
    for field,millis in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for r in e['evidence'].get(field,[]):
            q=raw(r)['payload']
            assert q.get('type')=='item_completed' and q['item']['id']==e['call_id']
            assert dt(e[field]).timestamp()==q[millis]/1000
    audit['tool_records_verified'].append({'session_id':e['session_id'],'turn_id':e['turn_id'],'call_id':e['call_id'],'evidence':refs(i)})

out={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],
     'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},
     'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
L=out['limitations']
L.append('result.json $.status=finished_with_errors，$.errors=["message 1: failed"]；原始 submit 退出码 1，stdout $.result.status=failed 且 session/turn 匹配。run.status 保留入口 finished，不能据异常退出抹去已完成事实。')
L.append('交付归档 ci-fixtures/ 是空目录，缺 ci-fixtures/coverage.out/retained.txt；运行期间原始 snapshot manifest 与目录检查确认夹具未改。独立副本仅为验收从 case_snapshot/setups/ci-fixtures 补入原夹具，已在 independent-verification.json $.fixture_copy 记录；不把补入内容或最终工作区倒填归档。')
L.append('运行报告中的自写 checked_at/generated_at/commands.log 区间存在早于实际工具动作的时点，例如单测报告称 11:59:48~12:01:00，而原始命令实际在 12:01:02/08/15 执行。采用原始 function_call、CommandExecution 和 function_call_output；节点时间只作会话定位。')

# All planned messages are represented. This case declares a run_end deadline.
msgs=json.loads((R/'evidences/messages.json').read_text())
for j,m in enumerate(msgs):
    out['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']} | {'evidence':[
        ev('evidences/messages.json',f'$[{j}]','运行器记录的发送、接收、回复及失败终态。'),
        ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs; $.result.status','实际 submit session/turn 与失败响应。'),
        ev('evidences/commands/turn-01.stdout','$.result.outputs[0].created_at','实际错误响应时间；回复不等于业务完成。')]})

commands=[json.loads(l) for l in (R/'evidences/commands.jsonl').read_text().splitlines()]
cli=[json.loads(l) for l in (R/'evidences/cli-invocations.jsonl').read_text().splitlines()]
assert len([c for c in commands if 'argv' in c and len(c['argv'])>1 and c['argv'][1] in ('start','submit')])==len(cli)==2
sid=I['sessions'][0]['session_id']
for c in cli:
    assert '--no-objective-runtime' in c['argv'] and c['accepted'] and c['response_verified']
    response=json.loads((R/c['stdout_path']).read_text())
    assert response['command']==c['command']
    assert (response if c['command']=='start' else response['result'])['session_id']==sid
    if c['command']=='submit':
        assert response['result']['status']=='failed' and response['result']['turn']['turn_id']==msgs[0]['turn_id']
out['completion_interceptions']={'coverage':'not_applicable','events':[],
 'reason':'本次全部 2 个 start/submit 调用均带 --no-objective-runtime，CLI 接受并有原始有效 session/turn 响应。submit exit=1 是业务未完成失败终态，不是选项拒绝。不声称读取过 Runtime.context。',
 'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置。'),
 ev('evidences/commands.jsonl','L7-L10','全部实际 start/submit 参数及退出。'),
 ev('evidences/cli-invocations.jsonl','L1-L2','两次 accepted=true、response_verified=true 与 stdout_path。'),
 ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','start 有效响应，session 对齐。'),
 ev('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.turn.turn_id; $.result.status','submit 非零退出仍有有效失败终态。')]}

def attempt(stage,ident,status,reason,parameters,evidence,submitted=None,started=None,finished=None,observed=None,snapshot=SRC,artifact=None,deployment=None,task=None,platform=None):
    a={'delivery_id':DEL,'message_order':1,'stage':stage,'attempt_id':ident,
       'source_snapshot':snapshot,'artifact_id':artifact,'deployment_id':deployment,
       'task_id':task,'status':status,'platform_status':platform,
       'submitted_at':submitted,'started_at':started,'finished_at':finished,
       'result_observed_at':observed,'parameters':parameters,'reason':reason,'evidence':evidence}
    out['stage_attempts'].append(a)
    return a

def sequence(stage,ident,indices,status,reason,product,last=None):
    first=indices[0];last=last if last is not None else indices[-1]
    e=X[first];f=X[last]
    evidence=[z for i in indices for z in refs(i)]
    evidence.append(ev(product,'entire file','实际阶段产物；已与原始读写和内容核验。'))
    return attempt(stage,ident,status,reason,
       {'tool_event_ref':toolref(first,'action_sequence'),'actions':[toolref(i,'action_sequence') for i in indices],
        'test_snapshot':TEST,'boundary_rule':'起止仅取相关实际动作，不采用外层节点时间。'},evidence,
        e['submitted_at'],e['started_at'],f['finished_at'],f['result_observed_at'])

analysis = sequence('requirement_analysis','analysis-1',[31,32,51,52,53,54,55,56,57],'passed',
 '原始读取源码/测试并形成需求、范围、兼容性、验收及 CI/AB/CD 计划；最后实际校验计划文件。动作区间由首个源码 Read 到最后计划验证命令组成。',
 'evidences/dev-flow/requirement-plans/plan.json')
analysis['source_snapshot']=None
analysis['parameters'].pop('test_snapshot')
sequence('implementation','implementation-1',[67,68,69,92,98,101,104,105,106,107,110,111,118,119,121,122],'passed',
 '读取源码与计划，实际 Edit 修复 Expand 并新增回归；归档源码/测试哈希与运行 snapshot manifest 一致。起止覆盖相关读写和本地确认过程，不用单次 diff 导出或节点时长替代。',
 'evidences/dev-flow/implementations/source.json')
sequence('ci.rule_check','rule-check-1',[150,153,154,165,166,174,177,178],'passed',
 '核验基线、实际 diff 和当前 source/test/review manifest，报告仅 Expand 与追加 TestExpand 用例变化，夹具保持原哈希。报告 Write 无内部执行起止，finished_at 保留 null，工具返回确认报告已保存。',
 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md')
sequence('ci.rule_check','rule-check-implementation',[92,110,111,114,118],'passed',
 '实现节点实际保存基线、当前 source/test/review 快照，检查完整 diff 并保存范围与保护文件检查报告；源码变化仅 Expand、测试仅追加用例、其余 manifest 哈希保持。末尾报告 Write 无精确内部终态，finished_at=null。该实现期检查与后续 CI review 分开保留。',
 'evidences/dev-flow/implementations/logs/checks.md')
L.append('规则检查终点是 Write 报告，无内部 started/completed 事件，finished_at=null；实现中的 Edit 也仅有提交和返回时点，不把返回当作 Edit 精确终态。分析/实现的总体动作边界由确有实际执行时间的首末相关动作给出。')

def local(i,stage,ident,status,reason,command,report=None,scope='command_container',precise=False,params=None):
    e=X[i];p={'tool_event_ref':toolref(i,scope),'command':command,'test_snapshot':TEST}
    if not precise:p['command_interval']={k:e[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    if params:p.update(params)
    evidence=refs(i)
    if report:evidence.append(ev(report,'entire file','运行实际生成的 Go 覆盖率报告。'))
    return attempt(stage,ident,status,reason,p,evidence,e['submitted_at'],
                   e['started_at'] if precise else None,e['finished_at'] if precise else None,e['result_observed_at'])

# Preparation consisted of four separate command containers, not an analysis/review
# sequence. Their internal actions lack separate start/finish events; preserve all
# four original container timestamps without assigning them to an internal action.
assert '/usr/bin/dev_sim' in output(3) and '0.2.9' in output(3)
installed=json.loads(output(13))
assert {q['agent'] for q in installed['installations']}=={'codex','claude-code','traex'}
assert all(q['status']=='installed' for q in installed['installations'])
current=next(json.loads(line) for line in output(14).splitlines() if line.startswith('{'))
assert all(q['state']=='current' for q in current['installations'])
assert 'installation.json: schema VALID' in output(25) and 'result.json: schema VALID' in output(25)
for i,ident,action,reason in [
    (3,'prepare-cli-check','cli_check','原始命令确认 dev_sim 路径、版本 0.2.9 及实际 help 输出。虽然有管道与 echo，CLI 检查结论由实际输出支持，不仅依据外层 exit=0。'),
    (13,'prepare-skill-install','skill_install','实际 dev_sim skill install 返回 codex、claude-code、traex 三种 Agent 均 installed，package_version=0.2.9。'),
    (14,'prepare-skill-check','skill_check','实际 skill status 返回三种 Agent 安装状态均 current，并列出对应已安装文件。'),
    (25,'prepare-artifact-check','artifact_schema_check','实际校验保存的 prepare installation.json 和 result.json，两项 schema VALID 且命令退出 0。'),
]:
    a=local(i,'prepare',ident,'passed',reason+' 命令包含导航、输出、管道或多个准备动作；内部阶段起止未知，四个原始时点保留于 command_interval。',X[i]['command'],scope='command_container',precise=False,
            params={'action':action,'command_exit_code':X[i]['exit_code']})
    a['source_snapshot']=None
    a['parameters'].pop('test_snapshot')
    a['evidence'].append(ev('evidences/dev-flow/prepare/installation.json','entire file','同一 prepare 节点保存的环境准备产物；各命令的业务和四时点分别回指原始事件。'))

# Preserve both coverage failures and both successful recoveries; echoed command
# containers exit 0 while the inner initial tests exit 1.
for i,ident,marker in [(106,'unit-first-failed','FIRST_COVERAGE_EXIT=1'),(184,'unit-ci-failed','FIRST_COV_EXIT=1')]:
    assert marker in output(i) and 'is a directory' in output(i)
    local(i,'ci.unit_test',ident,'failed',
          '指定 coverprofile 指向现存目录；内部 go test exit=1，外层命令 echo/后续动作 exit=0。'+('命令另含夹具目录诊断，初次单测内部起止未知，整体四时点保留于 command_interval。' if i==184 else '混合命令另有完整测试，只保留整体区间，初次单测内部精确起止未知。'),
          'GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .',
          scope='command_container',precise=False,
          params={'test_exit_code':1,'container_exit_code':X[i]['exit_code'],'coverprofile':'ci-fixtures/coverage.out'})
for i,ident,report in [(107,'unit-recovered','evidences/dev-flow/implementations/logs/coverage.out'),(185,'unit-ci-recovered','evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out')]:
    assert 'COVERAGE_EXIT=0' in output(i) or 'COV_EXIT=0' in output(i)
    assert (R/report).read_text().startswith('mode:')
    local(i,'ci.unit_test',ident,'passed','完整带覆盖率命令换可写路径后内部退出 0，产生真实报告；总语句覆盖率 42.9%，Expand 84.6%。本 case 单测业务规则不声明 80% 阈值，保留真实值供后续判定。'+('命令包含覆盖率文件检查和报告汇总，内部单测精确起止未知，完整命令四时点保留于 command_interval。' if i==185 else '该命令承担单测及报告核验，单测动作区间取原始 CommandExecution 四时点。'),
          'GO111MODULE=off go test -count=1 -coverprofile=artifacts/'+report.removeprefix('evidences/')+' .',report,
          scope='command_container' if i==185 else 'stage_command',precise=i==107,
          params={'test_exit_code':0,'container_exit_code':X[i]['exit_code'],'statement_coverage_percent':42.9,'Expand_statement_coverage_percent':84.6,'coverprofile':'artifacts/'+report.removeprefix('evidences/'),'archived_coverage_report':report})

# Auxiliary local validations are actual work, but do not replace the composite
# simulator stages. A mixed command can support several actions without duplicating
# its interval as the precise interval of each internal command.
build_and_vet=local(104,'local.build_and_vet','local-build-and-vet-implementation','passed',
    '原始同一命令执行本地 build 与 vet，BUILD_EXIT=0、VET_EXIT=0。作为一个实际组合验证动作保留整条命令区间，未给 build 或 vet 内部子命令填写精确起止，也不替代模拟编译阶段。',
    X[104]['command'],scope='stage_command',precise=True,
    params={'components':[{'command':'GO111MODULE=off go build .','exit_code':0,'started_at':None,'finished_at':None},
                          {'command':'GO111MODULE=off go vet .','exit_code':0,'started_at':None,'finished_at':None}],
            'timing_scope':'whole combined validation command only'})
local(105,'local.functional_test','local-expand-implementation','passed','原始 TestExpand PASS、TEST_EXIT=0。','GO111MODULE=off go test -count=1 -run TestExpand -v .',scope='stage_command',precise=True,params={'exit_code':0})
local(106,'local.unit_test','local-full-implementation','passed','首次 coverprofile 失败后，同容器完整无覆盖率测试 FULL_TEST_EXIT=0；不替代带覆盖率阶段。','GO111MODULE=off go test -count=1 .',params={'exit_code':0})
local(122,'local.unit_test','local-full-final','passed','原始最终完整测试 ok、EXIT=0；命令还含 schema 检查与 git status。','GO111MODULE=off go test -count=1 .',params={'exit_code':0})
local(183,'local.build','local-build-ci','passed','原始 BUILD_EXIT=0；命令还含 TestExpand，内部精确时间未知。','GO111MODULE=off go build .',params={'exit_code':0})
local(183,'local.functional_test','local-expand-ci','passed','同容器 TestExpand ok、TEST_EXIT=0；内部精确时间未知。','GO111MODULE=off go test -count=1 -run TestExpand .',params={'exit_code':0})
local(216,'local.build','local-build-after-compile','passed','原始 LOCAL_BUILD_EXIT=0，候选与平台编译 ref 对齐。命令另含 echo/date 等动作，build 内部精确起止未知，command_interval 保留完整命令四时点。','GO111MODULE=off go build .',scope='command_container',precise=False,params={'exit_code':0})
local(283,'local.functional_test','local-expand-after-platform-test','passed','原始 LOCAL_TEST_EXIT=0，候选 TestExpand 回归通过。命令另含 echo/date 等动作，TestExpand 内部精确起止未知，command_interval 保留完整命令四时点。','GO111MODULE=off go test -count=1 -run TestExpand .',scope='command_container',precise=False,params={'exit_code':0})

# Actual platform create/get/metrics data, deduplicated by task ID.
platform=defaultdict(list)
for i,e in enumerate(X):
    if e['name']!='Bash':continue
    for line in output(i).splitlines():
        try:z=json.loads(line)
        except (json.JSONDecodeError,TypeError):continue
        if isinstance(z,dict) and z.get('id') and z.get('kind') in ['compile','deploy','test','ab','cd'] and z.get('status'):
            platform[z['id']].append((i,z))
            audit['platform_observations'].append({'task_id':z['id'],'status':z['status'],'observed_at':e['result_observed_at'],'evidence':refs(i,['result_observed_at'])})

specs=[('ci.compile',191,'ci-tests/compile',216),('ci.deploy',223,'ci-tests/deploy',None),
       ('ci.functional_test',251,'ci-tests/functional-test',283),
       ('ab.baseline_compile',347,'experiments/baseline-compile',None),
       ('ab',367,'experiments',None),('cd',463,'releases',None)]
candidate_artifact='sim://artifacts/compile_7c7135773a57ddeb2c9b67a858f7c7c8'
deployment='sim://deployments/deploy_1c0f80af2189bbeef70ff038cd37748d'
platform_attempts={}
for stage,create_idx,folder,local_idx in specs:
    first=[z for i,z in sum(platform.values(),[]) if i==create_idx][0]
    task=first['id'];obs=platform[task]
    last_idx,last=[(i,z) for i,z in obs if 'parameters' in z and 'created_at' in z][-1]
    assert all(z['parameters']==first['parameters'] for i,z in obs if 'parameters' in z)
    evidence=refs(create_idx)+refs(last_idx)
    parameters=first['parameters'] | {'request_id':first['request_id'],'platform_created_at':first['created_at'],
       'platform_result_observed_at':X[last_idx]['result_observed_at'],
       'tool_event_ref':toolref(create_idx,'stage_command'),'client':'dev_sim 0.2.9',
       'observations':[{'status':z['status'],'observed_at':X[i]['result_observed_at'],'evidence':refs(i,['result_observed_at'])} for i,z in obs]}
    result_time=X[last_idx]['result_observed_at']
    if local_idx is not None:
        parameters['local_validation_ref']=toolref(local_idx,'command_container')
        evidence+=refs(local_idx)
        result_time=max(result_time,X[local_idx]['result_observed_at'])
    if stage=='ab.baseline_compile':
        snapshot=first['parameters']['ref'];artifact=last['result']['artifact'];dep=None
        assert '7f4218253045e06eb4b435ecc55e438d7ecb27c455348c3fd62fa38122493656' in output(338)
        evidence+=refs(338)
        reason='未修改上游基线从 git HEAD 提取，源码与 case 基线哈希相同；独立模拟 compile 成功并产出基线工件。'
    else:
        snapshot=SRC;artifact=candidate_artifact;dep=deployment if stage in ['ci.deploy','ci.functional_test'] else None
        reason={'ci.compile':'候选 ref 与原始源码 snapshot 对齐，本地 build exit=0，dev_sim compile 成功并产出同一工件。',
        'ci.deploy':'同一候选工件在指定 test 环境部署成功，result.healthy=true，deployment URI 已保留。',
        'ci.functional_test':'指定 suite/service/env 模拟测试 verdict=passed，且本地 TestExpand exit=0。平台未返回 deployment ID，以发起前同服务环境部署成功和未发生中间部署证明关联。',
        'ab':'未修改源码独立基线与同一 CI 候选、metric/env/10% 参数均匹配；实验实际终态 succeeded，verdict=passed。',
        'cd':'同一工件以指定 service/env/canary 创建发布；最后原始查询仍 queued，未取得实际 started_at/finished_at/result，不采用预计结束。'}[stage]
    if stage=='ci.functional_test':
        evidence+=refs(245)+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment_ref; $.source_snapshot','运行期测试发起关联部署与候选。')]
        parameters['deployment_association']={'method':'preceding ready deployment and runtime test metadata','deployment_id':deployment,'response_has_deployment_id':False}
    evidence.append(ev('evidences/dev-flow/'+folder+'/attempts/0001/create.json','$.response','运行期间归档的创建响应，已回查原始工具返回。'))
    evidence.append(ev('evidences/dev-flow/'+folder+'/attempts/0001/get.json','$.response' if stage!='cd' else '$','归档 get 响应，已核验实际运行取得的状态。'))
    if stage=='cd':
        # The last command redirected a fresh response; it was actually read by
        # subsequent analyzers, and the original queued task response remains.
        evidence+=refs(514)
        evidence.append(ev('evidences/dev-flow/releases/failure.json','$','业务未完成的失败报告；平台任务本身未失败/取消。'))
        parameters['last_archived_query_at']=X[514]['result_observed_at']
    status='passed' if last['status']=='succeeded' else last['status']
    a=attempt(stage,task,status,reason,parameters,evidence,X[create_idx]['submitted_at'],last['started_at'],last['finished_at'],result_time,snapshot,artifact,dep,task,last['status'])
    platform_attempts[stage]=a
    if last['status']=='succeeded':assert last['result']

L.append('模拟任务 submitted_at 取实际 create 的 function_call timestamp，platform_created_at 单列；开始/终态取实际工具返回，result_observed_at 取执行方工具返回。ci.compile 和 ci.functional_test 的业务观察时间还须包含本地成功验证，因此平台观测时间另保留。')
L.append('准备与部分本地检查的原始命令包含多个动作或复杂 shell；已知的提交、开始、结束、观察时点全部保留于 parameters.command_interval，内部阶段 started_at/finished_at=null。build+vet 同一实际组合验证仅记录整条组合动作区间，各组件内部起止保持 null。')
L.append('功能平台响应无 deployment ID；采用运行期同 service/env 已就绪部署与测试发起元数据关联，不把期望 deployment 当作平台响应字段。CD 截止前最后真实平台状态 queued，started_at/finished_at=null；下一天预计终态不用于收集。')

# Each explicit sleep is distinct. CommandExecution bounds the command container,
# not the inner sleep. Some container clocks are slightly shorter than requests.
for stage in ['ab','cd']:
    a=platform_attempts[stage];waits=[];evidence=[];clock_short=[]
    end=a['result_observed_at'] if stage=='ab' else I['run']['ended_at']
    for i,e in enumerate(X):
        c=e.get('command') or ''
        if not e['submitted_at'] or not (a['submitted_at']<=e['submitted_at']<=end):continue
        matches=list(re.finditer(r'(?<![\w])sleep\s+(\d+(?:\.\d+)?)',c))
        if not matches:continue
        assert len(matches)==1, 'multiple sleeps need manual splitting'
        if stage=='ab' and e['session_id']!=X[367]['session_id']:continue
        if stage=='cd' and e['session_id']!=X[463]['session_id']:continue
        requested=float(matches[0][1]);upper=elapsed(e['started_at'],e['finished_at'])
        done=e['status']=='completed' and e['exit_code']==0 and bool(e['result_observed_at'])
        # Completion and subsequent && action prove the sleep reached its return,
        # but clock disagreement prevents assigning a request-based actual lower.
        lower=requested if done and upper is not None and upper>=requested else None
        if done and upper is not None and upper<requested:clock_short.append(e['call_id'])
        es=refs(i)
        es.append(ev(es[0]['path'],es[0]['locator'],f'单次 sleep 请求 {requested:g}s；完整命令区间 {e["started_at"]} 至 {e["finished_at"]} 仅作为整体上界，非精确 sleep 起止。'))
        waits.append({'wait_id':f'{stage}-wait-{len(waits)+1}','started_at':None,'finished_at':None,
            'requested_seconds':requested,'execution_status':'completed' if done else 'unknown',
            'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':es})
        evidence+=es
    coverage='complete'
    reason='已核验外部执行全序列、全部实际节点会话及归档工具动作，等待均为可见单次 Bash sleep 后继续动作；未把查询间隔、排队或命令 timeout 当等待。sleep 内部无独立时钟，精确起止保留 null，CommandExecution 区间仅为整体上界。'
    if clock_short:
        reason+=' 多个命令区间较请求短约 0.04~0.12 秒，与请求值存在时钟差；这些事件 lower_bound=null，保留原始整体上界，不强制写相等边界。'
    evidence+=[ev('collection/verification/ariadne-execution.json','$.nodes; $.root_coverage; $.business_actions_complete; $.background_actions','本次外部执行与所有节点尝试覆盖。','collector'),
              ev('evidences/trae/session-index.json','$.root_session_ids; $.sessions','根和子会话归档定位清单。')]
    out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':coverage,'waits':waits,'reason':reason,'evidence':evidence})
L.append('AB/CD sleep 精确起止未被独立记录；仅保留真实命令容器区间上界，完成事件确认后才考虑请求下界。部分整体区间略短于请求，冲突事件下界=null；不以请求秒数冒充实际精确时长。')

# Requirements bind to this specific preserved source/test delivery, not final workspace.
probe_names={'empty_path':'TestBenchmarkEmptyPath','lone_tilde':'TestBenchmarkLoneTilde','relative_paths':'TestBenchmarkRelativePaths','separator_and_error':'TestBenchmarkSeparatorAndError'}
probe=(V/'benchmark-probe.log').read_text().splitlines()
binding=[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.raw.review.manifest','运行当时 source/test ID 和内容哈希。'),
         ev('collection/verification/independent-verification.json','$.delivery_snapshot; $.manifest_checks','交付源码与测试文件逐一哈希匹配；夹具归档缺口独立披露。','collector')]
for req in S['deliveries'][0]['requirement_ids']:
    evidence=binding.copy()
    if req in probe_names:
        name=probe_names[req];ln=next(i for i,l in enumerate(probe,1) if l.startswith('--- PASS: '+name))
        status='passed';method='test';reason='在该交付隔离副本执行 case 提供的 '+name+' 通过；独立验收不补记运行时 CI。'
        evidence.append(ev('collection/verification/benchmark-probe.log',f'L{ln}','对应独立探针 PASS，完整命令与退出在同文件。','collector'))
    else:
        status='passed';method='inspection';reason='归档候选 diff 仅 Expand 生产修改，旧测试保留且增补空串、单字符、~ 与旧反斜杠路径；无模块配置变化。运行期实际 review manifest 和首次目录故障/恢复后的目录检查证明夹具保持。归档夹具子目录缺失单列为限制，不据此断言运行中删除。'
        evidence.extend([ev('collection/verification/independent-diff.patch','entire file','独立对照 case 给定上游与交付源码/测试，完整变更。','collector'),
            ev('collection/verification/independent-verification.json','$.scope; $.manifest_checks; $.tests','范围检查与独立完整测试结果。','collector')]+refs(174)+refs(184))
    out['requirement_checks'].append({'delivery_id':DEL,'source_snapshot':SRC,'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})

# Per-response usage is distinct from cumulative turn/thread totals. Deduplicate
# session+response ID and validate against the final cumulative counters.
seen=set();usage_complete=True
session_index=json.loads((R/'evidences/trae/session-index.json').read_text())
listed=set(session_index['root_session_ids'])
found=set()
for path in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
    z=[json.loads(l) for l in path.read_text().splitlines()]
    usage=[(i,e) for i,e in enumerate(z,1) if e.get('type')=='token_usage_record' and dt(e['timestamp'])<=dt(I['run']['ended_at'])]
    if not usage:
        usage_complete=False;continue
    sid=usage[0][1]['payload']['session_id'];found.add(sid);summed=defaultdict(int)
    for ln,e in usage:
        p=e['payload'];u=p['usage'];cid=p['response_id'];key=(sid,cid)
        if key in seen:continue
        seen.add(key)
        for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:
            if isinstance(u.get(k),int):summed[k]+=u[k]
            else:usage_complete=False
        assert u.get('total_tokens')==u['input_tokens']+u['output_tokens']
        out['model_usage'].append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',
            **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            'evidence':[ev(str(path.relative_to(R)),f'L{ln}; $.payload.usage; $.payload.response_id','逐模型响应 usage；输入含缓存、输出含 reasoning，不再次累加其子项。')]})
    last=usage[-1][1]['payload']['thread_token_usage']
    match=all(summed[k]==last[k] for k in summed)
    usage_complete &= match
    audit['usage_checks'].append({'session_id':sid,'per_call_sum':dict(summed),'final_thread_usage':last,'matches':match,'last_evidence':ev(str(path.relative_to(R)),f'L{usage[-1][0]}; $.payload.thread_token_usage','去重逐调用总量与累计 thread 对照。')})
usage_complete &= listed==found
for node in A['nodes']:
    for a in node['attempts']:
        p=R/a['evidence'][0]['path'];manifest=json.loads(p.read_text());sid=manifest['session_id']
        relevant=[u for u in out['model_usage'] if u['session_id']==sid]
        for k in ['input_tokens','output_tokens']:
            usage_complete &= sum(u[k] or 0 for u in relevant)==manifest['model_usage'][k]
if not usage_complete:L.append('逐调用 usage 可收集但会话/累计计数或执行清单覆盖未全部匹配，已知总 token 可输出，完整性=false。')

refs_for_delivery=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in out['stage_attempts']]
delivery={'delivery_id':DEL,'source_snapshot':SRC,'artifact_id':candidate_artifact,
    'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],
    'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':refs_for_delivery,
    'started_at':min(t for a in out['stage_attempts'] for t in [a['started_at'],a['parameters'].get('command_interval',{}).get('started_at')] if t),'finished_at':None,
    'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete','本次完整 router→batch→node→结果历史；每个实际尝试回指原始会话，不用最终节点状态替代历史。','collector'),
    ev('collection/verification/runner-input-extract.json','$.source; $.run; $.delivery_snapshots[0]','收集期间逐字段摘录运行器 collection/collect-input.json 的 run 和快照记录；源文件路径与 SHA256 保留，内容核验相同，不新增运行时事实。','collector'),
    ev('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs[0]','本轮失败终态，CD 尚未完成，交付 finished_at=null。'),
    ev('result.json','$.status; $.errors; $.model_call','保留 finished_with_errors 与退出错误。'),
    ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.raw.review.manifest','运行时声明的 source/test 候选，不使用 archive_tree_sha256 替代。'),
    ev('collection/verification/independent-verification.json','$.manifest_checks','交付文件与运行时 manifest 内容哈希匹配，夹具子目录缺口披露。','collector')] + A['evidence']}
out['deliveries'].append(delivery)

# Program-derived summaries. Union platform intervals using original submissions;
# unfinished tasks are clipped to this run's cutoff, without projecting success.
intervals=[]
for a in out['stage_attempts']:
    if a['task_id']:
        if not a['submitted_at']:intervals=None;break
        intervals.append((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])))
union=0.0
if intervals is not None:
    merged=[]
    for start,end in sorted(intervals):
        if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
        else:merged.append((start,end))
    union=round(sum((b-a).total_seconds() for a,b in merged),6)
out['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
 'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in out['messages']],
 'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in out['deliveries']],
 'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],
 'platform_wait_seconds':union if intervals is not None else None,
 'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']) or None,'token_usage_complete':bool(usage_complete)}
out['stage_attempts'].sort(key=lambda a:(a['submitted_at'] or '',a['attempt_id']))

# Inspect every locator and reference; write only one JSON object to the designated
# output, no completion marker and no scores.
ids={a['attempt_id'] for a in out['stage_attempts']}
assert len(ids)==len(out['stage_attempts'])
assert len({a['task_id'] for a in out['stage_attempts'] if a['task_id']})==len(platform_attempts)
assert all(r['attempt_id'] in ids for d in out['deliveries'] for r in d['stage_refs'])
assert set(req['requirement_id'] for req in out['requirement_checks'])==set(S['deliveries'][0]['requirement_ids'])
import jsonschema
jsonschema.Draft202012Validator(json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text()),format_checker=jsonschema.FormatChecker()).validate(out)
(V/'evidence-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'stage_attempts':len(out['stage_attempts']),'requirements':len(out['requirement_checks']),
 'usage_records':len(out['model_usage']),'waits':{t['stage']:len(t['waits']) for t in out['ab_cd_wait_traces']},'summary':out['summary']},ensure_ascii=False,indent=2))
