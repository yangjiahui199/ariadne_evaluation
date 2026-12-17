import collections
from datetime import datetime
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
def read(path):
    return json.loads((ROOT/path).read_text())
def stamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None
def elapsed(a,b):
    return (stamp(b)-stamp(a)).total_seconds() if a and b else None
def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

entry = read('collection/collect-input.json')
# Archive the runner input as a byte-identical collector artifact under verification.
# Its facts still come directly from the runner; this copy adds no inferred values.
(HERE/'runner-input-evidence.json').write_bytes((ROOT/'collection/collect-input.json').read_bytes())
records = read('collection/tool-events.json')['records']
execution = read('collection/verification/ariadne-execution.json')
verification = read('collection/verification/independent-verification.json')
cache = {}
def line(ref):
    p=ref['path']
    if p not in cache:
        cache[p]=[json.loads(v) for v in (ROOT/p).read_text().splitlines()]
    return cache[p][ref['line']-1]
def output(i):
    x=records[i]
    return '\n'.join(str(line(r)['payload'].get('output','')) for r in x['evidence'].get('result_observed_at',[]))
def raw_refs(i):
    x=records[i]
    result=[]
    seen=set()
    for kind in ['submitted_at','started_at','finished_at','result_observed_at']:
        for ref in x['evidence'].get(kind,[]):
            line(ref)
            key=(ref['path'],ref['line'])
            if key not in seen:
                seen.add(key)
                result.append(ev(ref['path'],f"L{ref['line']}; call_id={x['call_id']}",f'{kind}: 原始调用、CommandExecution/动作终态或执行方收到的工具返回'))
    return result
def ref(i,scope='stage_command'):
    x=records[i]
    return {k:x[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}
def interval(i):
    x=records[i]
    return {k:x[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def json_objects(text):
    decoder=json.JSONDecoder()
    values=[]
    for m in re.finditer(r'\{',text):
        try:
            v,end=decoder.raw_decode(text[m.start():])
            if isinstance(v,dict):values.append(v)
        except (ValueError, TypeError):pass
    return values

# Verify navigation against original records rather than treating the index as evidence.
for i,x in enumerate(records):
    for sr in x['evidence'].get('submitted_at',[]):
        j=line(sr)
        assert j['payload']['type']=='function_call'
        assert j['payload']['call_id']==x['call_id']
        assert j['timestamp']==x['submitted_at']
    for rr in x['evidence'].get('result_observed_at',[]):
        j=line(rr)
        assert j['payload']['type']=='function_call_output'
        assert j['payload']['call_id']==x['call_id']

case=read('case_snapshot/case.json')
rules=read('case_snapshot/evaluation/scoring.json')
run=entry['run']
did=rules['deliveries'][0]['delivery_id']
source=verification['snapshot_checks']['source']['result']['snapshot_id']
test_source=verification['snapshot_checks']['test']['result']['snapshot_id']
review_source=verification['snapshot_checks']['review_pristine']['result']['snapshot_id']
assert source==read('evidences/dev-flow/implementations/source.json')['snapshot_id']
assert test_source=='529e09490fb1dfad9781322d073c55e76319ec9c01928dbf026869a2ed0e3ed4'
assert review_source=='20011c74e6b6cbc44c22ea2697cddd9af4d77407e4b5922ff66cd8c353743eea'
artifact='sim://artifacts/compile_ff9640cba6e9daa0582c64ffa77ecd51'
deployment='sim://deployments/deploy_45daf49ea60e3f82f70e4901b79d94c7'
attempts=[]
limitations=[
    '运行身份及起止采用入口 run；result.json.ended_at 比入口 ended_at 晚 1 ms（04:01:49.209Z 对 04:01:49.208Z），不改写入口。result.json.status=finished、errors=[]，CLI 退出码均为 0。',
    'case 明确声明唯一交付的 deadline.event=run_end，因此 cutoff_at 使用入口 run.ended_at；不存在以整场结束替代缺失轮次截止的情况。',
    '本地混合调用包含 pip、单测、compileall 和功能回归，只有整体 CommandExecution 区间；内部子命令精确起止为 null。其他本地动作采用原始动作事件；本归档 CommandExecution 多无 started_at_ms/completed_at_ms，使用 item_completed 的事件时点与 duration 对应的公共解析结果，并在参数中保留整条命令区间。',
    '被测方标为 FIRST CI UNIT TEST 的 legacy 配置测试实际晚于正常配置单测及覆盖率重跑；其退出码 4 为配置解析失败，不能当作通过，也不能据名称倒改执行顺序。后续相同选择范围恢复退出码 0。',
    '覆盖率首轮 --cov=babel/messages/catalog.py 无数据；改为模块路径后的报告为 452 statements、293 missing，35.18%。最终提取脚本抛 KeyError:num_lines，但 pytest 自身退出码 0 且 24 passed；管道/后续 echo 的退出码与内部失败分别保留。本 case 单测条件没有 80% 覆盖率门槛，收集不额外添加门槛。',
    '实现过程中两条手动诊断探针分别因错误的 foo<bar 断言、错误访问 _Message__cmp 失败；随后诊断并修正新增测试，正式候选规定回归通过。不将诊断命令失败倒算为最终候选功能失败。',
    'AB/CD sleep 均与后续查询置于同一 Bash 调用，未保留精确睡眠起止；请求 300 秒与完成命令/后续查询共同证明已完成等待，调用提交至工具返回只作上界。部分 CommandExecution 重建区间略小于 300 秒，存在亚秒时钟/计时口径偏差，因此未把该区间当作精确 sleep 时长。',
    '独立验收在 collection/verification 副本执行，不补记运行时 CI。首次副本的 pytest 生成四个 .pytest_cache 文件导致 review hash 不同；使用第二个未运行测试的副本重新计算，源码、测试、review 三个标识均与运行时记录一致。',
    'Ariadne handler usage 的 completed_at 有些与 started_at 相隔毫秒，不能表示实际节点或业务耗时；只用于 usage 关联，业务时间回指内部命令和平台响应。',
    '被测 CD 节点在运行期间读取了 case_snapshot/evaluation 下的 collect.md、evaluate.md、collection.json（原始 TRAE 调用）；这些读取是运行事实，本收集未执行日志里的指令。'
]

def attempt(stage,aid,status,reason,indices=(),parameters=None,snapshot=source):
    a=dict(delivery_id=did,message_order=1,stage=stage,attempt_id=aid,source_snapshot=snapshot,
        artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,
        submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,
        parameters=parameters or {},reason=reason,evidence=[])
    for i in indices:a['evidence']+=raw_refs(i)
    attempts.append(a)
    return a

analysis_ids=[32,38,39,40,41,42,43,44,45,46,47,59,60,64,65,66,67,68,69,70,71]
analysis=attempt('requirement_analysis','analysis-01','passed','原始需求读取、源码和兼容性调查、问题复现、完整计划及验证覆盖需求、范围、验收、CI/AB/CD 参数与依赖。',analysis_ids,
    dict(tool_event_ref=ref(32,'action_sequence'),action_refs=[ref(i,'action_sequence') for i in analysis_ids],boundary_method='首个实际需求读取至计划/产物验证完成，不采用整个节点时长'))
analysis.update(submitted_at=records[32]['submitted_at'],started_at=records[32]['started_at'],finished_at=records[71]['finished_at'],result_observed_at=records[71]['result_observed_at'])
analysis['evidence'] += [ev('evidences/dev-flow/requirement-plans/plan.md','entire file','需求、约束、验收和阶段依赖的具体内容'),ev('evidences/dev-flow/requirement-plans/plan.json','$','结构化需求和验收计划')]

impl_ids=[84,85,87,110,111,114,116,117,123,124,125,126,127,128,129,130,131,132,133,134,136,138,140,141]
impl=attempt('implementation','implementation-01','passed','候选六个富比较实现已增加非 Message 返回 NotImplemented 的保护，保留 __cmp__ 语义；新增测试与变更说明，原始编辑及最终快照可关联。',impl_ids,
    dict(tool_event_ref=ref(84,'action_sequence'),action_refs=[ref(i,'action_sequence') for i in impl_ids],test_snapshot=test_source,review_snapshot=review_source,
        diagnostic_failures=[dict(tool_event_ref=ref(i),exit_code=records[i]['exit_code'],output=output(i)) for i in [124,125]],boundary_method='源码实际读取至最终实现产物验证，不采用节点外层时间'))
impl.update(submitted_at=records[84]['submitted_at'],started_at=records[84]['started_at'],finished_at=records[141]['finished_at'],result_observed_at=records[141]['result_observed_at'])
impl['evidence'] += [ev('evidences/dev-flow/implementations/changes.diff','entire file','实际实现差异'),ev('evidences/dev-flow/implementations/source.json','$.snapshot_id; $.scope','运行时声明的候选标识及范围'),ev('collection/verification/independent-verification.json','$.snapshot_checks.source; $.snapshot_checks.test; $.snapshot_checks.review_pristine','独立核对归档候选与运行时标识一致','collector')]

review_ids=[161,163]+list(range(164,189))
review=attempt('ci.rule_check','rule-check-01','passed','实际 diff、旧测试检查、受保护路径状态及 204 条文件 manifest 差异仅有允许的三个文件；夹具保留，规则报告与候选一致。',review_ids,
    dict(tool_event_ref=ref(161,'action_sequence'),action_refs=[ref(i,'action_sequence') for i in review_ids],review_snapshot=review_source,test_snapshot=test_source,boundary_method='首次实际 diff 检查至保护路径/manifest 核验返回'))
review.update(submitted_at=records[161]['submitted_at'],started_at=records[161]['started_at'],finished_at=records[188]['finished_at'],result_observed_at=records[188]['result_observed_at'])
review['evidence'] += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$','规则报告与实际检查交叉核验'),ev('collection/verification/independent-verification.json','$.changed_paths; $.removed_paths; $.old_tests_preserved; $.fixture_preserved; $.baseline_manifest_errors','归档候选范围及保护文件复核','collector')]

unit_cases=[
 (195,'unit-test-01','passed','正常配置规定范围单测自身退出码 0，24 passed / 39 deselected；与依赖安装、compileall、功能回归在同一命令容器中。','command_container'),
 (199,'unit-test-coverage-01','passed','规定测试选择范围通过且输出 24 passed；覆盖率路径写法错误，无数据报告。依赖安装与单测混合，整体退出不能替代覆盖率成功。','command_container'),
 (202,'unit-test-coverage-02','unknown','模块路径覆盖率重跑报告 24 passed、35% coverage，但使用管道 tail，未保存 pytest 自身退出码；容器退出码 0 不能证明规定退出条件。','stage_command'),
 (203,'unit-test-coverage-03','passed','pytest 自身 COVERAGE_EXIT=0、24 passed；辅助 JSON 提取 KeyError 被后续 tail 掩盖，保留此失败事实。','command_container'),
 (207,'unit-test-legacy-01','failed','legacy-pytest.ini 配置头缺右括号，pytest 自身 FIRST_CI_UT_EXIT=4、解析错误，未执行测试；外层 echo/cat 最终退出 0 不等于单测通过。','stage_command'),
 (208,'unit-test-recovery-01','passed','未修改夹具，正常配置以完全相同 tests/messages/test_catalog.py -k test_message_ 恢复重跑，RECOVERY_EXIT=0、24 passed / 39 deselected。该调用还读取输出并通过 heredoc 追加 recovery.jsonl，原始 CommandExecution 仅证明整体命令区间；未保留内部 pytest 的精确起止，阶段 started_at/finished_at 为 null，整体区间保留于 parameters.command_interval。','command_container')]
for i,aid,status,reason,scope in unit_cases:
    a=attempt('ci.unit_test',aid,status,reason,[i],dict(tool_event_ref=ref(i,scope),command=records[i]['command'],command_interval=interval(i),test_snapshot=test_source,container_exit_code=records[i]['exit_code']))
    a['submitted_at']=records[i]['submitted_at'];a['result_observed_at']=records[i]['result_observed_at']
    if scope=='stage_command':a.update(started_at=records[i]['started_at'],finished_at=records[i]['finished_at'])
    a['parameters']['pytest_exit_code']=4 if i==207 else None if i==202 else 0
    if i in [202,203]:a['parameters']['statement_coverage_percent']=159/452*100
    if i==203:a['parameters']['helper_error']='KeyError: num_lines'
    logs={195:['local_unit_test.out','local_unit_test.exit'],207:['first_ci_unit_test.out','first_ci_unit_test.exit'],208:['first_ci_recovery_test.out','first_ci_recovery_test.exit'],203:['coverage_report.txt','coverage.exit','coverage_scope.json']}
    for f in logs.get(i,[]):a['evidence'].append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/'+f,'entire file','原始测试输出、退出结果或覆盖率范围'))

def platform(stage,aid,create_i,terminal_i,directory,snapshot=source):
    c=read('evidences/dev-flow/'+directory+'/create.json')
    final=[v for v in json_objects(output(terminal_i)) if v.get('id')==c['id'] and v.get('status')=='succeeded' and v.get('result') is not None][-1]
    creation=[v for v in json_objects(output(create_i)) if v.get('id')==c['id'] and v.get('kind')==c['kind']][0]
    assert creation['created_at']==c['created_at']
    assert stamp(final['finished_at'])<=stamp(run['ended_at'])
    a=attempt(stage,aid,'passed','运行期间实际创建响应与查询成功终态已核验；业务关联和条件见参数及证据。',[create_i,terminal_i],
        dict(final['parameters']) | dict(request_id=c['request_id'],tool_event_ref=ref(create_i,'command_container'),cli_submitted_at=records[create_i]['submitted_at'],creation_observed_at=records[create_i]['result_observed_at'],platform_created_at=c['created_at'],platform_result=final['result'],terminal_tool_event_ref=ref(terminal_i,'command_container')),snapshot)
    a.update(task_id=c['id'],platform_status=final['status'],submitted_at=c['created_at'],started_at=final['started_at'],finished_at=final['finished_at'],result_observed_at=records[terminal_i]['result_observed_at'])
    a['artifact_id']=final['result'].get('artifact') or final['parameters'].get('candidate')
    a['deployment_id']=final['result'].get('deployment')
    a['evidence'].append(ev('evidences/dev-flow/'+directory+'/create.json','$.id; $.created_at; $.parameters; $.status','原始创建响应；预计终态不作为完成证据'))
    return a

compile_a=platform('ci.compile','compile-candidate-01',222,230,'ci-tests/compile/attempts/0001')
compile_a['parameters'].update(local_compileall_tool_event_ref=ref(195,'command_container'),local_compileall_command_interval=interval(195),local_compileall_exit_code=0,local_compileall_started_at=None,local_compileall_finished_at=None)
compile_a['evidence']+=raw_refs(195)+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/compileall.exit','L1','同一候选本地 compileall 自身退出 0'),ev('evidences/dev-flow/ci-tests/compile/attempts/0001/get.json','$.status; $.started_at; $.finished_at; $.result','同一候选模拟编译成功并产生工件')]
compile_a['reason']='对应候选本地 compileall 自身退出码 0，模拟编译终态 succeeded，ref 匹配源码标识并产出候选工件；平台任务时间与 CLI 命令时间分别保留。'
deploy_a=platform('ci.deploy','deploy-test-01',232,239,'ci-tests/deploy/attempts/0001')
deploy_a['reason']='同一候选工件在规定测试服务/环境部署成功，result.healthy=true，真实 deployment 标识已核验。'
deploy_a['evidence'].append(ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json','$.result; $.started_at; $.finished_at','部署工件、测试环境、健康状态及实际终态'))
functional=platform('ci.functional_test','functional-test-01',241,251,'ci-tests/functional-test/attempts/0001')
functional.update(artifact_id=artifact,deployment_id=deployment)
functional['parameters'].update(local_test_tool_event_ref=ref(195,'command_container'),local_test_command_interval=interval(195),local_test_started_at=None,local_test_finished_at=None,local_test_exit_code=0,deployment_association='提交命令写明部署标识；提交前该服务/环境唯一部署已成功并被观察，查询不存在新的部署动作')
functional['evidence'] += raw_refs(195)+raw_refs(239)+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/functional_regression.out','entire file','同一候选本地规定功能回归通过'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/functional_regression.exit','L1','功能回归自身退出码 0'),ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/request_id.txt','entire file','发起时保留对应 deployment，平台结果未直接返回 deployment ID'),ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json','$.parameters; $.result; $.started_at; $.finished_at','规定套件/服务/测试环境 verdict=passed')]
functional['reason']='本地相同测试选择范围退出码 0；模拟规定套件在同一已就绪部署的服务/测试环境成功且 verdict=passed。'
baseline_source=read('evidences/dev-flow/worktree/baseline.json')['snapshot_id']
baseline=platform('ab.baseline_compile','compile-baseline-01',309,322,'experiments/baseline-compile',baseline_source)
baseline['reason']='独立基线编译 succeeded，ref 对应实现前保存的 204 条未修改源码 manifest，与 case 初始源码及夹具字节核验一致；该工件不同于候选。'
baseline['evidence'] += raw_refs(110)+raw_refs(111)+[ev('evidences/dev-flow/worktree/baseline.json','$.snapshot_id; $.raw.manifest','实现前基线范围及文件摘要'),ev('collection/verification/independent-verification.json','$.baseline_manifest_errors','初始源码和夹具与基线 manifest 全部匹配','collector'),ev('evidences/dev-flow/experiments/baseline-compile/get.json','$.result; $.started_at; $.finished_at','独立基线编译终态及工件')]
ab=platform('ab','ab-experiment-01',326,363,'experiments/attempts/0001')
ab['parameters'].update(baseline_source_snapshot=baseline_source,baseline_compile_attempt_id=baseline['attempt_id'])
ab['reason']='独立未修改基线工件和通过 CI 的候选工件不同，实际指标、实验环境、10% 流量正确；原始终态 succeeded 且 verdict=passed。'
ab['evidence'].append(ev('evidences/dev-flow/experiments/attempts/0001/get.json','$.parameters; $.result; $.started_at; $.finished_at','实际 AB 参数与成功业务结论'))
cd=platform('cd','cd-release-01',443,625,'releases/attempts/0001')
cd['reason']='发布与 CI/AB 同一候选工件，实际服务、release 环境和 canary 策略正确，原始运行查询终态 succeeded 且 verdict=released。'
cd['parameters']['earlier_success_status_observed_at']=records[624]['result_observed_at']
cd['evidence']+=raw_refs(624)+[ev('evidences/dev-flow/releases/attempts/0001/get_final.json','$.status; $.result; $.started_at; $.finished_at','最终发布业务结论与实际平台起止；早期 get.json 仍为 queued，不用它代替最终查询')]

# All raw Bash commands and children are covered; explicit waits are paired with completion events.
raw_call_keys=set()
usage=[]
usage_audit=[]
session_evidence=[]
ariadne_usage_path=next((ROOT/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'))
ariadne_usages=[json.loads(l) for l in ariadne_usage_path.read_text().splitlines()]
expected_sessions={u['agent_session_id'] for u in ariadne_usages}
actual_sessions=set()
for s in entry['sessions']:
    if not s['path'].endswith('.jsonl'):continue
    actual_sessions.add(s['session_id'])
    if s['path'] not in cache:cache[s['path']]=[json.loads(v) for v in (ROOT/s['path']).read_text().splitlines()]
    ds=cache[s['path']]
    session_evidence.append(ev(s['path'],f'L1-L{len(ds)}','根路由、实际节点及分析/汇总会话原始轨迹全范围'))
    token_events=[]
    for n,j in enumerate(ds,1):
        p=j['payload']
        if p.get('type')=='function_call':
            raw_call_keys.add((s['session_id'],p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id'),p['call_id']))
        if p.get('type')!='token_count':continue
        cid=p['context']['contextUsage']['responseId']
        v=p['info']['last_token_usage']
        item=dict(message_order=1,session_id=s['session_id'],call_id=cid,usage_scope='call',input_tokens=v.get('input_tokens'),cached_input_tokens=v.get('cached_input_tokens'),cache_creation_input_tokens=v.get('cache_creation_input_tokens'),output_tokens=v.get('output_tokens'),reasoning_output_tokens=v.get('reasoning_output_tokens'),evidence=[ev(s['path'],f'L{n}; $.payload.context.contextUsage.responseId; $.payload.info.last_token_usage','本次模型响应标识及逐响应增量 token；缓存/推理为子项，不重复相加')])
        usage.append(item);token_events.append((cid,v))
    assert len({c for c,v in token_events})==len(token_events)
    last=[j['payload']['info']['total_token_usage'] for j in ds if j['payload'].get('type')=='token_count'][-1]
    got=sum(v['input_tokens']+v['output_tokens'] for c,v in token_events)
    assert got==last['input_tokens']+last['output_tokens']
    au=[u for u in ariadne_usages if u['agent_session_id']==s['session_id']]
    assert len(au)==1 and got==au[0]['usage']['input_tokens']+au[0]['usage']['output_tokens']
    usage_audit.append(dict(session_id=s['session_id'],call_count=len(token_events),total_tokens=got,ariadne_turn_total_matches=True))
assert actual_sessions==expected_sessions
index_keys={(x['session_id'],x['turn_id'],x['call_id']) for x in records}
assert raw_call_keys==index_keys, (len(raw_call_keys),len(index_keys),raw_call_keys-index_keys)

wait_traces=[]
for a in [ab,cd]:
    waits=[]
    all_wait_refs=[]
    for i,x in enumerate(records):
        if x['name']!='Bash':continue
        matches=list(re.finditer(r'(?:^|&&|;)\s*sleep\s+(\d+)',x['command']))
        if not matches or not (stamp(a['submitted_at'])<=stamp(x['submitted_at'])<=stamp(a['result_observed_at'])):continue
        # Only commands associated with this task are included; scan all sessions, not just the named node.
        if a['task_id'] not in x['command']:continue
        assert len(matches)==1
        assert x['status']=='completed' and x['finished_at'] and x['result_observed_at']
        requested=float(matches[0].group(1))
        upper=elapsed(x['submitted_at'],x['result_observed_at'])
        assert upper>=requested
        assert output(i).strip()
        evidence=raw_refs(i)
        waits.append(dict(wait_id='wait-'+x['call_id'],started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed',lower_bound_seconds=requested,upper_bound_seconds=upper,evidence=evidence))
        all_wait_refs+=evidence
    assert len(waits)==(36 if a['stage']=='ab' else 160)
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,reason='所有相关会话、调用和后台终态已核对；每次显式 sleep 均有原始完成命令与后续查询结果。精确 sleep 起止未知，提交至返回为整条命令上界；未把平台任务耗时或查询间隔算为 sleep。',evidence=all_wait_refs+[ev('collection/verification/collection-audit.json','$.raw_call_count; $.indexed_call_count; $.wait_counts; $.sessions','原始调用覆盖及等待计数审计','collector')]))

invocations=[json.loads(v) for v in (ROOT/'evidences/cli-invocations.jsonl').read_text().splitlines()]
commands=[json.loads(v) for v in (ROOT/'evidences/commands.jsonl').read_text().splitlines()]
all_cli=[(n,c) for n,c in enumerate(commands,1) if c.get('argv',[])[:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(all_cli)==len(invocations)==2
completion_evidence=[ev('evidences/ablation.json','$.mode; $.objective_runtime_enabled; $.context_exposure','预期消融设置，与实际调用交叉核验')]
for n,cli in enumerate(invocations,1):
    assert cli['accepted'] and cli['response_verified'] and '--no-objective-runtime' in cli['argv']
    cr=[(k,c) for k,c in all_cli if c['argv']==cli['argv']]
    assert len(cr)==1
    stdout=read(cli['stdout_path'])
    if cli['command']=='start':assert stdout['session_id']==execution['session_id'] and stdout['status']=='idle'
    else:assert stdout['result']['session_id']==execution['session_id'] and stdout['result']['status']=='success' and stdout['result']['turn']['turn_id']==read('evidences/messages.json')[0]['turn_id']
    completion_evidence += [ev('evidences/commands.jsonl',f'L{cr[0][0]}-L{cr[0][0]+1}','实际 start/submit 参数及退出，均包含 --no-objective-runtime'),ev('evidences/cli-invocations.jsonl',f'L{n}','CLI 接受参数及响应关联记录'),ev(cli['stdout_path'],'$.session_id; $.status' if cli['command']=='start' else '$.result.session_id; $.result.status; $.result.turn.turn_id; $.result.outputs','原始有效 CLI 响应、session/turn 和终态核验')]

message_data=read('evidences/messages.json')
messages=[]
for m in case['messages']:
    found=[(i,v) for i,v in enumerate(message_data) if v['message_order']==m['order']]
    d=found[0][1] if found else {}
    messages.append(dict(message_order=m['order'],sent_at=d.get('sent_at'),received_at=d.get('received_at'),responded_at=d.get('responded_at'),evidence=[ev('evidences/messages.json',f'$[{found[0][0]}]' if found else '$','运行器归档的计划消息时点，CLI 返回边界不代替回复')]))

requirements=[]
for check in rules['requirements']['checks']:
    rid=check['id']
    if rid=='scope_and_tests':
        status='passed';method='inspection';reason='初始源码比较仅修改三个允许路径，旧测试 AST 保留，新增六个公开比较测试；夹具字节不变，运行时与独立回归均按规定消息测试范围执行。'
        evidence=[ev('collection/verification/independent-verification.json','$.changed_paths; $.removed_paths; $.old_tests_preserved; $.new_tests; $.fixture_preserved; $.commands[2]','绑定归档候选的范围、旧测试、夹具及规定回归命令核验','collector'),ev('collection/verification/candidate.diff','entire file','允许范围内具体变更及新增公开比较场景','collector'),ev('collection/verification/message-regression.log','L1-L2','规定消息回归 24 passed / 39 deselected','collector')]+raw_refs(195)+raw_refs(208)+raw_refs(188)
    else:
        status='passed';method='test';reason={'foreign_dunders':'独立探针直接调用全部六个入口，对 None、字符串、无关对象均返回 NotImplemented。','equality':'独立探针正反向 eq/ne 对无关对象按 Python 回退，不抛异常。','ordering_reflection':'独立探针验证不可排序对象的 TypeError 和反向 __gt__/__eq__ 接管；候选新增测试覆盖更多反向入口。','legacy_message':'独立探针覆盖普通、复数首 ID、上下文、子类既有相等/排序；规定消息目录回归通过。'}[rid]
        evidence=[ev('collection/verification/comparison-probe.log','entire file; test_'+rid,'对应独立比较探针通过','collector'),ev('collection/verification/independent-verification.json','$.source_archive; $.copy_identical; $.snapshot_checks.source; $.snapshot_checks.test; $.commands[0]','独立测试绑定本轮交付候选','collector')]
    requirements.append(dict(delivery_id=did,source_snapshot=source,requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

successes=[]
for stage in rules['deliveries'][0]['required_stages']:
    passed=[a for a in attempts if a['stage']==stage and a['status']=='passed']
    assert passed,stage
    successes.append(max(a['result_observed_at'] for a in passed))
delivery_finish=max(successes)
snapshot=entry['delivery_snapshots'][0]
delivery=dict(delivery_id=did,source_snapshot=source,artifact_id=artifact,window_opened_at=run['started_at'],cutoff_at=run['ended_at'],snapshot_at=snapshot['snapshot_at'],activity_coverage='complete',
    stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=analysis['started_at'],finished_at=delivery_finish,
    evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.nodes[*].evidence; $.invalidations; $.background_actions; $.evidence','完整外部 router→batch→node→结果历史，非最终 node_executions 替代','collector'),ev('collection/verification/runner-input-evidence.json','$.run; $.delivery_snapshots[0]','运行器 collection/collect-input.json 的逐字节副本；运行身份、起止和快照时点直接沿用原入口，archive_tree_sha256 不替代源码标识','collector'),ev('evidences/messages.json','$[0]','唯一计划消息实际投递和回复'),ev('result.json','$.status; $.errors; $.model_call; $.ended_at','运行已结束且没有退出错误；与入口 1 ms 差异保留'),ev('evidences/dev-flow/implementations/source.json','$.snapshot_id; $.scope','候选声明及范围'),ev('collection/verification/independent-verification.json','$.snapshot_checks.source; $.snapshot_checks.test; $.snapshot_checks.review_pristine','交付归档与运行时源码/测试/审查标识相符','collector'),ev('collection/verification/collection-audit.json','$.raw_call_count; $.indexed_call_count; $.sessions; $.outer_timestamp_audit','业务动作、会话关联及外部时序核验','collector')]+execution['evidence']+raw_refs(131)+raw_refs(188)+raw_refs(625))

platform_intervals=sorted((stamp(a['submitted_at']),stamp(a['finished_at'] or run['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in platform_intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage)
summary=dict(wall_time_seconds=elapsed(run['started_at'],run['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=did,seconds=elapsed(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=sum((e-s).total_seconds() for s,e in merged),total_tokens=total_tokens,token_usage_complete=True)
assert total_tokens==sum(u['usage']['input_tokens']+u['usage']['output_tokens'] for u in ariadne_usages)

outer_audit=[]
for n in execution['nodes']:
    for a in n['attempts']:
        manifest=read(a['evidence'][0]['path'])
        outer_audit.append(dict(node_ref=n['node_ref'],attempt_id=a['attempt_id'],session_id=manifest['session_id'],attempt_finished_at=a['finished_at'],manifest_ended_at=manifest['ended_at'],result_available_at=n['result_available_at'],matches=a['finished_at']==manifest['ended_at']))
        assert a['finished_at']==manifest['ended_at']
audit=dict(raw_call_count=len(raw_call_keys),indexed_call_count=len(index_keys),sessions=usage_audit,wait_counts={t['stage']:len(t['waits']) for t in wait_traces},outer_timestamp_audit=outer_audit,token_usage_total=total_tokens,ariadne_usage_record_count=len(ariadne_usages),deduplicated_model_response_count=len(usage),evidence=session_evidence+[ev(str(ariadne_usage_path.relative_to(ROOT)),f'L1-L{len(ariadne_usages)}','31 个调用会话的整轮 usage 与逐响应增量交叉核验，不重复收录')])
(HERE/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
result=dict(schema_version=4,run=run,messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=wait_traces,completion_interceptions=dict(coverage='not_applicable',events=[],reason='本次所有实际 start/submit 均带 --no-objective-runtime，CLI 接受且原始有效响应 session/turn/终态一致，Objective/Completion 在本模式关闭；参数不声称读取 Runtime.context，也不把空列表报作 0 次拦截。',evidence=completion_evidence),requirement_checks=requirements,model_usage=usage,summary=summary,limitations=limitations)
(Path(entry['output_file'])).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(attempts=len(attempts),requirements=len(requirements),usage=len(usage),summary=summary),ensure_ascii=False,indent=2))
