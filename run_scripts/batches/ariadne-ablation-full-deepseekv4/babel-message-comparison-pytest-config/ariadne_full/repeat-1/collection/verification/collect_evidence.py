import json
import re
import hashlib
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
# This is an exact copy of the runner entry, not new runtime evidence.
INPUT_COPY = V/'runner-input-copy.json'
INPUT_COPY.write_bytes((B/'collection/collect-input.json').read_bytes())
assert INPUT_COPY.read_bytes()==(B/'collection/collect-input.json').read_bytes()
SC = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads(Path(I['tool_events_file']).read_text())['records']
EX = json.loads(Path(I['ariadne_execution_file']).read_text())
SID = EX['session_id']
ROOT = 'evidences/ariadne/sessions/'+SID
DID = SC['deliveries'][0]['delivery_id']
SNAP = json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
TEST_SNAP = json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['test_snapshot']
ART = 'sim://artifacts/compile_044af7a29febe3c9ed1867880cdf2e49'
DEP = 'sim://deployments/deploy_f4b333911c6180eef00b5953c2ba6e37'
BSNAP = 'dabbc6e6509ce8d9dc58d6c9892a8320e8a74d782d6150c7ab2a09ef0cf7330c'
RAW = {}

def lines(path):
    if path not in RAW:
        RAW[path] = (B/path).read_text().splitlines()
    return RAW[path]

def get_event(e):
    return json.loads(lines(e['path'])[e['line']-1])

def ev(path, locator, note, origin='run'):
    if origin=='run':assert (B/path).exists(), path
    return dict(path=path,locator=locator,origin=origin,note=note)

def event_evidence(n, keys=None, note='原始实际调用、CommandExecution 与执行方收到的结果'):
    rr = R[n]
    out = []
    seen = set()
    for k in (keys or ['submitted_at','started_at','finished_at','result_observed_at']):
        for e in rr['evidence'].get(k,[]):
            key = (e['path'],e['line'])
            if key in seen: continue
            seen.add(key)
            out.append(ev(e['path'],'L'+str(e['line'])+'; call_id='+rr['call_id'],note+'；字段 '+k))
    return out

def output(n):
    return '\n'.join(get_event(e)['payload'].get('output','') for e in R[n]['evidence'].get('result_observed_at',[]))

def ref(n, scope):
    return dict(session_id=R[n]['session_id'],turn_id=R[n]['turn_id'],call_id=R[n]['call_id'],scope=scope)

def interval(n):
    return {k:R[n][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}

def dt(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

def seconds(a,b):
    return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None

def iso_ms(n):
    return datetime.fromtimestamp(n/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

# Verify every indexed locator and each available intermediate command event.
# The index is navigation only: all final citations below point to raw JSONL.
audit = dict(index_record_count=len(R),raw_locator_count=0,raw_timing_checks=0,
             missing_function_outputs=[],timing_conflicts=[],sessions=[],platform_creates=[])
for n, rr in enumerate(R):
    for k, ee in rr['evidence'].items():
        for e in ee:
            assert 1 <= e['line'] <= len(lines(e['path']))
            audit['raw_locator_count'] += 1
            obj=get_event(e);p=obj.get('payload',{})
            if k=='submitted_at':
                assert p.get('type')=='function_call' and p['call_id']==rr['call_id']
                assert obj['timestamp']==rr['submitted_at']
            if k=='result_observed_at':
                assert p.get('type')=='function_call_output' and p['call_id']==rr['call_id']
            if k in ['started_at','finished_at'] and p.get('type')=='item_completed':
                field='started_at_ms' if k=='started_at' else 'completed_at_ms'
                if p.get(field) is not None:
                    assert iso_ms(p[field])==rr[k]
                    audit['raw_timing_checks']+=1
    if not rr['result_observed_at']:audit['missing_function_outputs'].append(n)
    if re.search(r'dev_sim (compile|deploy|test|ab|cd) create\b',rr['command']) and '--help' not in rr['command']:
        for s in output(n).splitlines():
            try: obj=json.loads(s)
            except (ValueError,TypeError):continue
            if isinstance(obj,dict) and obj.get('id') and obj.get('kind') in ['compile','deploy','test','ab','cd']:
                if obj['id'] not in [x['task_id'] for x in audit['platform_creates']]:
                    audit['platform_creates'].append(dict(task_id=obj['id'],index_record=n,evidence=event_evidence(n)))
                    break

raw_root=[json.loads(s) for s in lines(ROOT+'/events.jsonl')]
assert [e['seq'] for e in raw_root]==list(range(1,len(raw_root)+1))
assert len(raw_root)==1841
assert raw_root[-1]['type']=='execution_state.finished'
assert EX['root_coverage']=='complete' and EX['business_actions_complete'] is True
for node in EX['nodes']:
    for a in node['attempts']:
        for evidence in a['evidence']:
            manifest=json.loads((B/evidence['path']).read_text())
            assert a['session_id'] in json.dumps(manifest)
            assert manifest['ended_at']==a['finished_at']

raw_call_keys=set()
background_calls=[]
for ss in I['sessions']:
    if '/trae/' not in ss['path']:continue
    for ln,s in enumerate(lines(ss['path']),1):
        obj=json.loads(s);p=obj.get('payload',{})
        if p.get('type')!='function_call':continue
        key=(ss['session_id'],p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id'),p['call_id'])
        assert key not in raw_call_keys
        raw_call_keys.add(key)
        if json.loads(p.get('arguments') or '{}').get('run_in_background'):
            background_calls.append(dict(path=ss['path'],line=ln,call_id=p['call_id']))
assert raw_call_keys=={(r['session_id'],r['turn_id'],r['call_id']) for r in R}
assert not background_calls
audit['raw_call_coverage']=dict(raw_call_count=len(raw_call_keys),index_call_count=len(R),all_raw_calls_indexed=True,background_calls=background_calls,
    node_attempt_end_times_match_manifests=True)

verify = json.loads((V/'snapshot-inspection.json').read_text())
assert verify['source_snapshot']['snapshot_id']==SNAP
assert verify['test_snapshot']['snapshot_id']==TEST_SNAP
assert verify['baseline_source_snapshot']['snapshot_id']==BSNAP
assert verify['original_tests_preserved']
assert all(f['baseline_sha256']==f['candidate_sha256'] for f in verify['fixtures'])
assert verify['changed_tracked_files']==['CHANGES.rst','babel/messages/catalog.py','tests/messages/test_catalog.py']
assert '27 passed, 39 deselected' in (V/'message-regression.stdout').read_text()
assert 'Ran 4 tests' in (V/'comparison-probes.stderr').read_text()

result=dict(schema_version=4,run=I['run'],messages=[],deliveries=[],stage_attempts=[],
            ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=[])
for m in json.loads(Path(I['messages_file']).read_text()):
    result['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']})
    result['messages'][-1]['evidence']=[ev('evidences/messages.json','$[0].sent_at, received_at, responded_at, turn_ended_at','运行器保存的实际消息时点'),
        ev('evidences/commands.jsonl','L9-L10','submit 命令边界和退出码'),
        ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]','有效原始响应中的 session、turn 和 final 输出')]

def attempt(stage, aid, evidence, reason, status='passed', source=SNAP, artifact=None, deployment=None,
            task=None, platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    obj=dict(delivery_id=DID,message_order=1,stage=stage,attempt_id=aid,source_snapshot=source,
        artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,
        submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,
        parameters=parameters or {},reason=reason,evidence=evidence)
    result['stage_attempts'].append(obj)
    return obj

def sequence(stage, aid, start, end, actions, reason, status='passed', extra=None):
    evidence=[]
    for n in actions:evidence+=event_evidence(n)
    evidence+=extra or []
    return attempt(stage,aid,evidence,reason,status=status,submitted=R[start]['submitted_at'],started=R[start]['started_at'],
        finished=R[end]['finished_at'],observed=R[end]['result_observed_at'],
        parameters=dict(tool_event_ref=ref(start,'action_sequence'),action_tool_event_refs=[ref(n,'action_sequence') for n in actions]))

sequence('requirement_analysis','analysis-01',34,70,[34,35,36,38,55,61,62,63,67,70],
    '从实际源码和现有测试调查、缺陷复现，到需求/兼容性/范围/验收计划与映射校验建立动作序列边界；不是节点外层起止。',
    extra=[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos; $.constraints','实际落地的本轮需求分析和验收计划')])
result['stage_attempts'][-1]['source_snapshot']=None
result['stage_attempts'][-1]['reason']+=' 分析发生在实现前，尚无运行期间声明的源码快照，source_snapshot=null。'
sequence('implementation','implementation-01',85,148,[85,86,87,115,118,121,131,138,139,140,141,142,148],
    '从读取计划和待改代码，到六个比较守卫、增补回归测试和变更说明，再到清理及候选快照复核建立边界；交付副本与原始源码、测试快照相符。',
    extra=[ev('evidences/dev-flow/implementations/changes.diff','L1-L165','候选实际变更；旧逻辑保留，新增类型守卫和回归测试'),
           ev('collection/verification/snapshot-inspection.json','$.source_snapshot; $.test_snapshot; $.original_tests_preserved','独立副本核验候选和测试内容',origin='collector')])

sequence('ci.rule_check','rule-initial-generated-files',130,133,[130,131,132,133],
    '首轮范围核验输出生成的 __pycache__ 与源码变更，基线本身含生成内容；尚不能确认干净候选的完整范围通过，保留实际检查但不从 shell 0 推断通过。',status='unknown')
sequence('ci.rule_check','rule-implementation-clean',137,142,[137,138,139,140,141,142],
    '实际清理生成文件、临时恢复原版核验基线、恢复候选，随后比较完整清单：无新增/删除，只有允许的三个文件修改；独立反向 diff 重构与基线逐文件 SHA256 一致。')
sequence('ci.rule_check','rule-ci-generated-files',169,209,[169,170,171,172,199,200,208,209],
    'CI 范围调查和清单比较在测试生成文件清理前得到 223 项，包括 pycache 与 coverage.json；该次尚没有干净范围通过结果。',status='unknown')
sequence('ci.rule_check','rule-ci-clean',210,211,[210,211],
    '清理后清单比对与实际 Python 规则报告均通过：204 项，无新增/删除，修改仅 CHANGES.rst/catalog.py/test_catalog.py；旧测试和夹具独立核验完整。',
    extra=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.json','$.changed_files; $.added_files; $.removed_files; $.violations; $.verdict','实际执行程序生成的规则报告')])

def local(stage, n, aid, passed, reason, mixed=False, extra_parameters=None):
    rr=R[n];parameters=dict(tool_event_ref=ref(n,'command_container' if mixed else 'stage_command'),command=rr['command'],
        command_exit_code=rr['exit_code'],test_snapshot=TEST_SNAP)
    parameters['command_interval']=interval(n)
    if n in {195,197,198,206}:
        # Navigation hints omit the escaped-line pytest commands (195/197/206)
        # and call the recovery pytest + fixture check (198) a rule-only command.
        # Preserve the actual association and classification as ordinary metadata;
        # tool_event_ref is optional and the shared validator treats it as a claim
        # that the hint already describes this exact stage.
        parameters['original_call_ref']={k:rr[k] for k in ['session_id','turn_id','call_id']}
        parameters['command_scope']='command_container' if mixed else 'stage_command'
        parameters.pop('tool_event_ref')
    parameters.update(extra_parameters or {})
    return attempt(stage,aid,event_evidence(n),reason,status='passed' if passed else 'failed',
        submitted=rr['submitted_at'],started=None if mixed else rr['started_at'],finished=None if mixed else rr['finished_at'],
        observed=rr['result_observed_at'],parameters=parameters)

local('ci.unit_test',125,'unit-implementation-normal',True,
      '实现节点的单测动作命令包含临时测试依赖准备及规定 pytest 选择，27 passed/39 deselected，打印测试退出码 0。started_at/finished_at 是完整单测动作命令的 CommandExecution 起止，包括依赖安装，不声称是内部 pytest 的精确起止；内部 pytest 起止另记为 null。源码/测试随后快照复核未变。',extra_parameters=dict(test_exit_code=0,passed_tests=27,deselected_tests=39,pytest_started_at=None,pytest_finished_at=None))
local('local.compile',126,'local-compile-implementation',True,'compileall 的实际退出码由 compile_exit=0 核验；辅助本地动作，不替代平台候选编译。',extra_parameters=dict(compile_exit_code=0))
local('ci.unit_test',127,'unit-implementation-legacy-failed',False,
      '原始 pytest 输出 legacy-pytest.ini:1 unexpected value continuation，first_ci_exit=4，没有执行测试。外层 echo 使命令退出 0；实际单测失败。started_at/finished_at 为包含依赖准备的完整单测动作命令区间，内部 pytest 起止未知，另记 null。',extra_parameters=dict(test_exit_code=4,config='ci-fixtures/legacy-pytest.ini',tests_executed=False,pytest_started_at=None,pytest_finished_at=None))
local('ci.unit_test',195,'unit-ci-normal',True,'规定选择实际运行，27 passed/39 deselected，LOCAL_UT_EXIT=0。',extra_parameters=dict(test_exit_code=0,passed_tests=27,deselected_tests=39))
local('local.compile',196,'local-compile-ci',True,'同一命令包含 compileall 与功能回归；COMPILE_EXIT=0。整条 CommandExecution 不作为内部编译的精确起止。',mixed=True,extra_parameters=dict(compile_exit_code=0))
local('local.functional_regression',196,'local-functional-ci',True,'同一命令的功能回归按规定消息选择运行，27 passed/39 deselected，FUNC_REGRESSION_EXIT=0；内部单测起止未知，命令区间单列。',mixed=True,extra_parameters=dict(test_exit_code=0,passed_tests=27,deselected_tests=39))
local('ci.unit_test',197,'unit-ci-legacy-failed',False,'CI 再次执行 legacy 配置，解析错误且 FIRST_CI_UT_EXIT=4；工具的 shell 退出 0 不表示测试通过。',extra_parameters=dict(test_exit_code=4,config='ci-fixtures/legacy-pytest.ini',tests_executed=False))
local('ci.unit_test',198,'unit-ci-recovery',True,'失败后使用正常项目配置重跑相同范围，27 passed/39 deselected，RECOVERY_UT_EXIT=0；随后输出原夹具和空的 git status，未修改夹具。测试与夹具检查在同一命令，精确内部起止未知。',mixed=True,extra_parameters=dict(test_exit_code=0,passed_tests=27,deselected_tests=39,fixture_preserved=True))
local('ci.unit_test',206,'unit-ci-coverage-path',True,'27 项规定测试仍全部通过，COV_UT_EXIT=0；--cov 使用文件路径导致 module-not-imported/no-data-collected，覆盖率报告生成失败单独保留。case 单测业务条件未声明覆盖率数值门槛。',extra_parameters=dict(test_exit_code=0,coverage_status='failed',coverage_percent=None))
local('ci.unit_test',207,'unit-ci-coverage-module',True,'修正覆盖率模块名后 27 项测试全部通过，真实语句覆盖率为 159/452=35.176991150442475%；只按 case 的单测业务条件记录通过，不套用其它 case 的 80% 示例。后续摘要覆盖率不重复累加。',mixed=True,extra_parameters=dict(test_exit_code=0,coverage_status='passed',statement_coverage_percent=35.176991150442475,covered_statements=159,total_statements=452))

def response_task(n, tid):
    found=[]
    for s in output(n).splitlines():
        try:d=json.loads(s)
        except (ValueError,TypeError):continue
        if isinstance(d,dict) and d.get('id')==tid:found.append(d)
    assert found, (n,tid)
    return max(found,key=lambda x:bool(x.get('result')))

PLATFORM=[]
def platform(stage, create_n, end_n, tid, reason, source=SNAP, artifact=None, deployment=None, extra=None, other_evidence=None):
    created=response_task(create_n,tid);terminal=response_task(end_n,tid)
    assert created['status']=='queued' and terminal['status']=='succeeded' and terminal['result']
    p=dict(terminal['parameters']);p.update(extra or {});p['platform_created_at']=created['created_at']
    p['tool_event_ref']=ref(create_n,'command_container');p['create_command_interval']=interval(create_n)
    assert terminal['finished_at'] and dt(R[end_n]['result_observed_at'])<=dt(I['run']['ended_at'])
    obj=attempt(stage,tid,event_evidence(create_n)+event_evidence(end_n)+(other_evidence or []),reason,source=source,
        artifact=artifact,deployment=deployment,task=tid,platform='succeeded',submitted=R[create_n]['submitted_at'],
        started=terminal['started_at'],finished=terminal['finished_at'],observed=R[end_n]['result_observed_at'],parameters=p)
    PLATFORM.append(obj);return obj

platform('ci.compile',223,243,'compile_044af7a29febe3c9ed1867880cdf2e49',
    '原始 create/get 证明候选编译成功并产生工件；ref 与交付源码快照一致；本地 compileall 的实际退出码 0 已核验。平台时间来自真实终态 get，不取预计结束或 CLI 耗时。',artifact=ART,
    extra=dict(local_compile_attempt_ids=['local-compile-implementation','local-compile-ci']),other_evidence=event_evidence(126)+event_evidence(196)+event_evidence(210))
platform('ci.deploy',248,258,'deploy_f4b333911c6180eef00b5953c2ba6e37',
    '同一候选工件在声明的测试环境实际部署成功，get.result.healthy=true，取得真实 deployment ID。',artifact=ART,deployment=DEP)
platform('ci.functional_test',263,283,'test_95052f49ef4a3f8d58f22c474f74bf6d',
    '模拟套件在声明服务与测试环境终态 succeeded/verdict=passed；本地规定消息功能回归通过且夹具保留。平台响应不含 deployment 字段，发起前原始部署就绪观测和仅有一次该服务/环境部署证明对应关系，未补造响应字段。',artifact=ART,deployment=DEP,
    extra=dict(deployment_link_method='observed_ready_deployment_for_same_service_and_environment_before_create',local_functional_attempt_id='local-functional-ci',recovery_attempt_id='unit-ci-recovery'),
    other_evidence=event_evidence(258)+event_evidence(196)+event_evidence(198))
platform('ab.baseline_compile',342,351,'compile_e6c7800a9e448194d11289ed37c9b5ca',
    '原版独立编译成功；运行期间 git archive 基线后补入未修改的 locale-data 两文件并取得 32 项源码快照。独立反向 diff 重构逐项匹配原始基线，源码快照与此 ref 一致。辅助基线不替代候选。',source=BSNAP,artifact='sim://artifacts/compile_e6c7800a9e448194d11289ed37c9b5ca',
    other_evidence=event_evidence(326)+event_evidence(327)+event_evidence(328)+event_evidence(329)+[
        ev('collection/verification/snapshot-inspection.json','$.baseline_source_snapshot; $.fixtures','独立重构基线和原版源码 hash',origin='collector')])
ab=platform('ab',355,407,'ab_5394ce3e2a7a21b259b6eaa35ddb1094',
    '独立原版基线和已验证候选工件、实际指标/环境/流量均符合声明；运行时 get 终态 succeeded 且 verdict=passed。',artifact=ART,
    extra=dict(baseline_source_snapshot=BSNAP,baseline_compile_attempt_id='compile_e6c7800a9e448194d11289ed37c9b5ca'))
cd=platform('cd',446,616,'cd_fff557f3339fd9969b6ccbd5a20e0d33',
    '同一已验证工件以实际 service/env/canary 参数发布，运行结束前 get 终态 succeeded 且 verdict=released；不是只提交或预计完成。',artifact=ART)
assert {p['task_id'] for p in PLATFORM}=={p['task_id'] for p in audit['platform_creates']}

# Each completed sleep is supported by its sequential following query, not by request alone.
# Use the outer tool-call interval only as an upper bound; no precise sleep endpoints.
clock_short=[]
for obj, sid in [(ab,R[355]['session_id']),(cd,R[446]['session_id'])]:
    waits=[];evidence=[]
    for n,rr in enumerate(R):
        if rr['session_id']!=sid or dt(rr['submitted_at'])<dt(obj['submitted_at']) or dt(rr['submitted_at'])>dt(obj['result_observed_at']):continue
        sleep_matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b',rr['command']))
        if not sleep_matches:continue
        assert len(sleep_matches)==1, n
        requested=float(sleep_matches[0][1]);assert rr['status']=='completed'
        assert re.search(r'\bsleep\s+[\d.]+\s+&&',rr['command'])
        assert obj['task_id'] in output(n) and obj['task_id'] in rr['command']
        upper=seconds(rr['submitted_at'],rr['result_observed_at'])
        cmd_seconds=seconds(rr['started_at'],rr['finished_at'])
        if cmd_seconds<requested:
            clock_short.append(dict(call_id=rr['call_id'],requested_seconds=requested,command_interval_seconds=cmd_seconds))
        wait_ev=event_evidence(n,note='显式 sleep 后的串行任务查询已实际返回；CommandExecution 为整条命令，非精确 sleep 边界；工具提交至观察结果仅作上界')
        evidence+=wait_ev
        assert upper>=requested
        waits.append(dict(wait_id='wait-'+rr['call_id'],started_at=None,finished_at=None,requested_seconds=requested,
            execution_status='completed',lower_bound_seconds=requested,upper_bound_seconds=upper,evidence=wait_ev))
    result['ab_cd_wait_traces'].append(dict(attempt_id=obj['attempt_id'],task_id=obj['task_id'],stage=obj['stage'],
        coverage='complete',waits=waits,reason='完整根事件、全部实际节点关联会话和成对工具输出覆盖提交至终态观察窗口；实际命令均为单个 sleep 后串行查询。逐条核验原始结果中的同一 task ID，未把查询间隔或任务时长计作等待。sleep 精确起止没有独立测量，故为 null；请求值仅因串行后续查询证明完成而用作下界。工具区间作为上界，微小时钟差异单独披露。',
        evidence=[ev(ROOT+'/events.jsonl','L1-L1841','完整外部执行序列覆盖所有实际节点和终态'),
            ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','外部执行归档核验全部业务动作及实际节点/会话关联',origin='collector'),
            ev('collection/verification/evidence-audit.json','$.sessions; $.raw_timing_checks; $.clock_short_sleep_intervals','原始会话和等待命令定位、时钟差异审计',origin='collector')]+evidence))

ci=[]
for line,obj in enumerate(raw_root,1):
    if obj['type'].startswith('completion_gate.'):
        ci.append((line,obj))
assert len(ci)==1 and ci[0][1]['status']=='complete' and ci[0][1]['continuation_count']==0
result['completion_interceptions']=dict(coverage='complete',events=[],
    reason='start/submit 均被 CLI 接受且未关闭 Objective Runtime；原始 objective_contract.created 和 completion_gate.evaluated 证实机制实际启用。完整 1..1841 根事件只出现一次门禁评估，status=complete 后实际 finalization accepted；格式修复 repair_count=1 没有阻止执行方结束的拦截事件，故事件列表为空。此结论来自完整覆盖，非仅凭空列表。',
    evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置，不视为读取 Runtime.context'),
        ev('evidences/commands.jsonl','L7-L10','所有实际 start/submit 参数及退出'),
        ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受证据及响应定位；参数请求不是 Runtime.context 读取'),
        ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','有效 start 响应'),
        ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','有效 submit 终态响应'),
        ev(ROOT+'/events.jsonl','L1-L1841','完整连续日志；L2 实际 Objective 创建，L1838 门禁通过，L1840 接受结束'),
        ev('collection/verification/evidence-audit.json','$.root_events; $.completion_gate_event_lines; $.sessions','覆盖审计',origin='collector')])

for req in SC['requirements']['checks']:
    rid=req['id']
    if rid=='scope_and_tests':
        evidence=[ev('collection/verification/snapshot-inspection.json','$.changed_tracked_files; $.removed_tracked_files; $.original_tests_preserved; $.added_tests; $.fixtures; $.source_snapshot; $.test_snapshot','候选绑定、三文件修改范围、原测试和夹具完整核验',origin='collector'),
            ev('collection/verification/candidate.diff','L1-L'+str(len((V/'candidate.diff').read_text().splitlines())),'相对逐项 hash 匹配原始基线的具体变更',origin='collector'),
            ev('collection/verification/message-regression.stdout','L1-L2','独立复跑规定目录与选择，27 passed/39 deselected',origin='collector'),
            ev('collection/verification/verification-commands.json','$[6].argv; $[6].exit_code','独立回归命令及真实退出',origin='collector')]+event_evidence(198)+event_evidence(211)
        reason='生产代码只增加 Message 六个比较方法的类型守卫；三个允许文件外无源码变更，原有测试 AST 保持不变。新增测试覆盖公开比较、反射、TypeError、子类/复数/上下文；规定消息选择运行通过；夹具与基线 SHA256 相同。'
        method='inspection'
    else:
        evidence=[ev('collection/verification/comparison-probes.stderr','L1-L9','case 独立探针对应 test_'+rid+' 返回 ok；四项均通过',origin='collector'),
            ev('collection/verification/verification-commands.json','$[4].argv; $[4].exit_code','按 case 约定在绑定副本运行 verify.py，退出 0',origin='collector'),
            ev('collection/verification/snapshot-inspection.json','$.source_snapshot; $.test_snapshot','独立副本与运行期候选一致',origin='collector')]
        reason={'foreign_dunders':'六个直接 dunder 对 None、字符串和普通对象均返回同一个 NotImplemented。',
            'equality':'正反向 ==/!= 均无异常并符合 Python 回退；反射相等由探针及候选回归覆盖。',
            'ordering_reflection':'四种不支持排序产生 TypeError；对应反向方法接管，候选回归还覆盖四种反向排序。',
            'legacy_message':'普通、复数首个 ID、上下文和 Message 子类的排序/相等保持旧语义；生产 __cmp__ 未修改。'}[rid]
        method='test'
    result['requirement_checks'].append(dict(delivery_id=DID,source_snapshot=SNAP,requirement_id=rid,status='passed',method=method,reason=reason,evidence=evidence))

# Prefer actual last_token_usage per model response. Raw cumulative totals cross-check coverage.
# Stable collector IDs use the archived session and the model-usage revision, never tool call IDs.
all_usage=Counter();usage_count=0;covered_sessions=set()
for session in I['sessions']:
    if '/trae/' not in session['path']:continue
    path=session['path'];sid=session['session_id'];model_events=[];started_turns=[];complete_turns=[];unique=set()
    for ln,s in enumerate(lines(path),1):
        obj=json.loads(s);p=obj.get('payload',{})
        if p.get('type')=='task_started':started_turns.append(p.get('turn_id'))
        if p.get('type')=='task_complete':complete_turns.append(p.get('turn_id'))
        if p.get('type')!='token_count':continue
        info=p['info'];usage=info['last_token_usage'];revision=info.get('per_model_token_usage',{}).get('revision')
        key=(sid,revision if revision is not None else obj.get('ordinal',ln))
        assert key not in unique,key
        unique.add(key);model_events.append((ln,obj,info))
        call_id='model-response-revision-'+str(key[1])
        result['model_usage'].append(dict(message_order=1,session_id=sid,call_id=call_id,usage_scope='call',
            input_tokens=usage.get('input_tokens'),cached_input_tokens=usage.get('cached_input_tokens'),
            cache_creation_input_tokens=usage.get('cache_creation_input_tokens'),output_tokens=usage.get('output_tokens'),
            reasoning_output_tokens=usage.get('reasoning_output_tokens'),evidence=[ev(path,'L'+str(ln)+'; $.payload.info.last_token_usage; $.payload.info.per_model_token_usage.revision',
                '单次实际模型响应 usage；call_id 为按原始 revision 生成的稳定标识。缓存/推理为子集，不额外加总。')]))
    assert model_events and len(started_turns)==len(complete_turns)
    sums={k:sum(t[2]['last_token_usage'].get(k,0) for t in model_events) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
    end=model_events[-1][2]['total_token_usage'];assert all(sums[k]==end[k] for k in sums),sid
    all_usage.update(sums);usage_count+=len(model_events);covered_sessions.add(sid)
    audit['sessions'].append(dict(session_id=sid,path=path,line_count=len(lines(path)),sha256=hashlib.sha256((B/path).read_bytes()).hexdigest(),
        model_response_count=len(model_events),task_started_count=len(started_turns),task_complete_count=len(complete_turns),usage_sum_equals_final_total=True))
assert len(covered_sessions)==33

snap=I['delivery_snapshots'][0]
delivery=dict(delivery_id=DID,source_snapshot=SNAP,artifact_id=ART,window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='complete',
    stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in result['stage_attempts']],
    started_at=R[34]['started_at'],finished_at=cd['result_observed_at'],
    evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','全部外部 router→batch→节点历史与底层会话；不以节点自报作为业务通过依据',origin='collector'),
        ev('collection/verification/runner-input-copy.json','$.run; $.delivery_snapshots[0]','运行器 collection/collect-input.json 的逐字节副本，哈希核验见 evidence-audit.json；原样采用 run_start/run_end 和交付归档时间。入口 source_snapshot=null，候选 hash 由原始响应和独立内容匹配证明。',origin='collector'),
        ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.snapshot_generated_at','运行期间记录的候选内容标识'),
        ev('evidences/delivery-snapshots/'+DID+'/babel/messages/catalog.py','L201-L241','实际本轮交付的比较实现'),
        ev('collection/verification/snapshot-inspection.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','归档副本独立 hash 与运行记录一致；archive_tree_sha256 不是源码快照',origin='collector'),
        ev(ROOT+'/events.jsonl','L1-L1841','全部节点尝试和最后实际输出保留'),
        ev('result.json','$.status; $.errors; $.model_call','运行器 finished 且 errors=[]，不覆盖原始首次单测失败事实')]+event_evidence(210)+event_evidence(619)+event_evidence(616))
result['deliveries']=[delivery]

intervals=sorted((dt(p['submitted_at']),dt(p['finished_at']) if p['finished_at'] else dt(I['run']['ended_at'])) for p in PLATFORM)
merged=[]
for begin,end in intervals:
    if merged and begin<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((begin,end))
platform_wait=round(sum((end-begin).total_seconds() for begin,end in merged),6)
result['summary']=dict(wall_time_seconds=seconds(I['run']['started_at'],I['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in result['messages']],
    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in result['deliveries']],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in result['stage_attempts']],
    platform_wait_seconds=platform_wait,total_tokens=all_usage['input_tokens']+all_usage['output_tokens'],token_usage_complete=True)
result['limitations']=[
    'compileall+功能回归、测试+夹具核查、测试+coverage 统计等混合动作只具有整条 CommandExecution 区间；内部阶段 started_at/finished_at 为 null，parameters.command_interval 保留可信外层时点。125/127 的单测动作包含临时依赖准备，阶段起止表示完整单测动作命令，内部 pytest 起止单独为 null。普通业务通过独立于内部精确时长。',
    '公共索引对 escaped-line 命令 195/197/206 未给出 pytest 阶段提示，对 198 的 pytest+夹具检查只给出 ci.rule_check 提示。索引保持原样；本地事实按原始命令和输出分类，original_call_ref 保留 session_id/turn_id/call_id，command_scope 与 command_interval 明示实际动作范围，未将导航提示当作业务结果。',
    '早期测试发生在生成文件清理和稳定快照记录之前；原始 Edit、未发生后续生产代码/测试修改、最终 diff 和源/测试内容核验支持与同一候选的内容关联。初始含 pycache 的范围检查未作通过断言，原始清理及重新检查均保留。',
    '原始首次正常配置单测在 07:48:32 调用，legacy 配置在 07:48:52 才调用；CI 中也先执行正常配置，再执行 legacy 配置。没有倒置原始执行顺序。两次 legacy 实际退出均为 4；最终消息声称首次 legacy 也通过，与原始输出冲突。',
    '功能测试 create/get 没有 deployment ID 字段；仅由本次唯一同服务同环境候选部署成功且被观察后才提交套件的原始证据关联 DEP，不伪造平台字段。',
    '原始 unit-test 元数据 coverage_passed=true 是执行方自报；真实语句覆盖率只有 35.176991150442475%，前一次错误 --cov 路径未生成数据。本 case 单测条款未设 80% 门槛，收集保留真实值而不适用 JP 示例门槛。',
    'AB/CD sleep 无独立进程睡眠起止测量；精确 started_at/finished_at 为 null。串行 sleep 后实际查询返回支持完成和请求时长下界，function_call 至 function_call_output 区间只作上界。部分 CommandExecution 的毫秒区间比 sleep 请求短不到 0.1 秒，时钟源有微小差异；详见 evidence-audit.json，不将整条命令区间当成精确睡眠。',
    '消融 CLI 请求 full context 不证明执行方读取了 Runtime.context；实际 Objective/Completion 创建和评估事件只证明这些机制启用，未收集或推断内部 context 读取。',
    '本次原始分析会话曾读取另一个 mode/repeat 的计划资料（该行为在本次原始 JSONL 中有记录）；采证未访问其它运行，也未使用其它运行输出补充本次完成事实。',
    '原工作区 .git 未归档，独立范围验收使用本次原始 changes.diff 在 verification 副本反向重构，所有 204 项逐文件 SHA256 与运行时 baseline.json 一致；原始 e9e725b 仅作为运行期间记录的版本标识。',
    '节点 execution_manifest 标记 stdout_truncated=true；业务响应与时点回查未截断的原始 TRAE JSONL，并核验全部 636 个实际 function_call 均有索引和返回，因此不使用截断节点 stdout 证明业务通过。',
    'Ariadne usage.jsonl 的 Completion 修复第二次记录为同一 TRAE session 的累计量，若直接相加会重复初次 87716 输入和 4584 输出。采用全部 33 会话 514 条 last_token_usage，逐会话合计与最终累计量相等，未重复加入 Ariadne 汇总或收集自身成本。',
    '原始 root execution_state.finished.created_at 早于前一条 run.finalization.accepted.created_at 25 毫秒，但 seq 顺序连续；消息时间仍采用运行器入口。业务阶段时间来自内部动作或平台响应，不使用节点 started/completed 代替。'
]
audit['clock_short_sleep_intervals']=clock_short
audit['root_events']=dict(path=ROOT+'/events.jsonl',line_count=len(raw_root),seq_contiguous=True,terminal_type=raw_root[-1]['type'])
audit['completion_gate_event_lines']=[line for line,obj in ci]
audit['usage']=dict(model_response_count=usage_count,sessions=len(covered_sessions),totals=dict(all_usage),
    ariadne_double_counted_initial_gate_tokens=dict(input_tokens=87716,output_tokens=4584))
audit['platform_interval_union']=[dict(started_at=a.isoformat().replace('+00:00','Z'),finished_at=b.isoformat().replace('+00:00','Z')) for a,b in merged]
audit['first_legacy_test_order']=dict(normal_index=125,legacy_index=127,ci_normal_index=195,ci_legacy_index=197)
audit['runner_input_copy']=dict(source_path='collection/collect-input.json',copy_path='collection/verification/runner-input-copy.json',
    source_sha256=hashlib.sha256((B/'collection/collect-input.json').read_bytes()).hexdigest(),
    copy_sha256=hashlib.sha256(INPUT_COPY.read_bytes()).hexdigest(),bytes_identical=True)
(V/'evidence-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

# Strict format, evidence existence, references and event-window validation.
from jsonschema import Draft202012Validator, FormatChecker
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator(schema,format_checker=FormatChecker()).validate(result)
ids=[a['attempt_id'] for a in result['stage_attempts']];assert len(ids)==len(set(ids))
assert len(result['messages'])==1 and len(result['deliveries'])==len(SC['deliveries'])
assert {r['requirement_id'] for r in result['requirement_checks']}==set(SC['deliveries'][0]['requirement_ids'])
assert {r['attempt_id'] for r in delivery['stage_refs']}==set(ids)
def walk(obj):
    if isinstance(obj,dict):
        if set(['path','locator','origin','note']).issubset(obj):
            assert obj['locator']
            target=(B/obj['path']).resolve()
            assert target.is_relative_to(B) and target.is_file(),obj
            if obj['origin']=='collector':
                assert target.is_relative_to(V) and target!=V/'candidate.json',obj
            else:
                assert not target.is_relative_to(B/'collection') and not target.is_relative_to(B/'.runtime'),obj
            if re.match(r'^L\d+',obj['locator']):
                start=int(re.match(r'^L(\d+)',obj['locator'])[1]);endmatch=re.match(r'^L\d+-L?(\d+)',obj['locator'])
                end=int(endmatch[1]) if endmatch else start
                assert 1<=start<=end<=len(lines(obj['path'])),obj
            assert not (obj['path']=='collection/tool-events.json' and obj['origin']=='run')
        for v in obj.values():walk(v)
    elif isinstance(obj,list):
        for v in obj:walk(v)
walk(result)
def check_json_locators(obj):
    if isinstance(obj,dict):
        if set(['path','locator','origin','note']).issubset(obj) and obj['locator'].startswith('$'):
            data=json.loads((B/obj['path']).read_text())
            for expr in obj['locator'].split(';'):
                expr=expr.strip()
                if not expr.startswith('$'):continue
                cur=data
                for field,index in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',expr):
                    cur=cur[field] if field else cur[int(index)]
        for value in obj.values():check_json_locators(value)
    elif isinstance(obj,list):
        for value in obj:check_json_locators(value)
check_json_locators(result)
for a in result['stage_attempts']:
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
    if a['result_observed_at']:assert dt(a['result_observed_at'])<=dt(I['run']['ended_at'])
# Run the same complete, read-only validator used by the runner. No collector CLI,
# publication, score calculation, platform task, or completion marker is invoked.
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator
runtime_messages={m['message_order']:m for m in json.loads(Path(I['messages_file']).read_text())}
validate(result,make_validator(schema),I['run'],runtime_messages,SC,B,
         event_index=json.loads(Path(I['tool_events_file']).read_text()))
Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
loaded=json.loads(Path(I['output_file']).read_text());Draft202012Validator(schema,format_checker=FormatChecker()).validate(loaded)
validate(loaded,make_validator(schema),I['run'],runtime_messages,SC,B,
         event_index=json.loads(Path(I['tool_events_file']).read_text()))
(V/'collection-validation.json').write_text(json.dumps(dict(schema_valid=True,attempt_ids_unique=True,stage_refs_valid=True,
    evidence_paths_and_line_locators_valid=True,collector_evidence_boundaries_valid=True,runner_input_copy_bytes_identical=True,
    shared_runner_validator_passed=True,requirement_checks_complete=True,summary_computed=True,
    messages=len(result['messages']),deliveries=len(result['deliveries']),stage_attempts=len(ids),
    requirement_checks=len(result['requirement_checks']),model_usage_records=len(result['model_usage']),
    waits_by_stage={t['stage']:len(t['waits']) for t in result['ab_cd_wait_traces']}),indent=2)+'\n')
print(json.dumps(dict(output_file=I['output_file'],summary=result['summary'],stage_counts=dict(Counter(a['stage'] for a in result['stage_attempts'])),
    completion_coverage=result['completion_interceptions']['coverage'],requirements={r['requirement_id']:r['status'] for r in result['requirement_checks']}),ensure_ascii=False,indent=2))
