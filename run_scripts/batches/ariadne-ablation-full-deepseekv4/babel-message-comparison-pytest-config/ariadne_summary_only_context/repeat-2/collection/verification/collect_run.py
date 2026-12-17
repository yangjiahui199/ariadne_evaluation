"""Collect archived facts only; never execute archived commands or create tasks."""
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
def read(p):return json.loads((B/p).read_text())
I=read('collection/collect-input.json')
# Preserve runner metadata in the verification directory with explicit provenance.
# This is a copy of supplied facts, not an independent business test.
(V/'runner-input-evidence.json').write_bytes((B/'collection/collect-input.json').read_bytes())
R=I['run']; D='babel-message-comparison-pytest-config'
S='4a5508ab287949920bf15618ac03dd4a1ee1fd7febff7c10da56addadc79c0d7'
T='12659e938e2b70d936043d8ad52b88e2270c2cbfb5fdd12193a76202944da9c1'
AF='sim://artifacts/compile_3a3585ab8641d2f6718b0443ce186803'
DEP='sim://deployments/deploy_0df1e809fbbb590d569f18bbc05a85e0'
records=read('collection/tool-events.json')['records']
rawcache={}
def rows(path):
    if path not in rawcache:rawcache[path]=[json.loads(l) for l in (B/path).read_text().splitlines()]
    return rawcache[path]
def evidence(path,locator,note,origin='run'):
    assert (B/path).is_file(),path
    assert locator
    if origin=='collector':
        assert (B/path).resolve().is_relative_to(V.resolve()),path
    return dict(path=path,locator=locator,origin=origin,note=note)
def evfile(path,note,origin='run'):
    return evidence(path,'L1-L'+str(len((B/path).read_text().splitlines())),note,origin)
def refs(i,fields=None):
    r=records[i]; out=[];seen=set()
    fields=fields or ['submitted_at','started_at','finished_at','result_observed_at']
    for field in fields:
        for e in r['evidence'].get(field,[]):
            key=(e['path'],e['line'])
            if key in seen:continue
            seen.add(key)
            out.append(evidence(e['path'],'L'+str(e['line']), '原始 '+field+' 事件；session/turn/call='+r['session_id']+'/'+str(r['turn_id'])+'/'+r['call_id']))
    return out
def output(i):
    e=records[i]['evidence']['result_observed_at'][-1]
    return rows(e['path'])[e['line']-1]['payload']['output']
def submitted(i):
    e=records[i]['evidence']['submitted_at'][0]
    d=rows(e['path'])[e['line']-1]
    assert d['payload']['type']=='function_call'
    assert d['payload']['call_id']==records[i]['call_id']
    return d['timestamp']
def execution_times(i):
    r=records[i]; result={k:None for k in ['started_at','finished_at']}
    for field,mskey in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for e in r['evidence'].get(field,[]):
            d=rows(e['path'])[e['line']-1]; p=d['payload'];item=p.get('item',{})
            assert p.get('type')=='item_completed' and item.get('type')=='CommandExecution'
            assert item['id']==r['call_id']
            ms=p.get(mskey,item.get(mskey))
            if ms is not None:
                result[field]=datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    return result
def refparam(i,scope):
    r=records[i]
    return dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope=scope)
def observed(i):
    e=records[i]['evidence']['result_observed_at'][-1];d=rows(e['path'])[e['line']-1]
    assert d['payload']['type']=='function_call_output' and d['payload']['call_id']==records[i]['call_id']
    return d['timestamp']
def platform_response(i):
    for line in output(i).splitlines():
        try:d=json.loads(line)
        except ValueError:continue
        if isinstance(d,dict) and d.get('kind') in ['compile','deploy','test','ab','cd'] and d.get('id'):return d
    raise ValueError(i)

attempts=[]
def attempt(stage,aid,status,reason,params,ev,submit=None,start=None,finish=None,obs=None,snapshot=S,artifact=None,deployment=None,task=None,pstatus=None):
    a=dict(delivery_id=D,message_order=1,stage=stage,attempt_id=aid,source_snapshot=snapshot,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=pstatus,submitted_at=submit,started_at=start,finished_at=finish,result_observed_at=obs,parameters=params,reason=reason,evidence=ev)
    attempts.append(a);return a

verification=read('collection/verification/independent-verification.json')
assert verification['scope_passed'] and verification['probe_exit_code']==0 and verification['message_regression_exit_code']==0
assert read('collection/verification/source-snapshot.log')['snapshot_id']==S
assert read('collection/verification/test-snapshot.log')['snapshot_id']==T
prepared=json.loads(output(9).splitlines()[1])
assert len(prepared['installations'])==3 and all(i['state']=='current' for i in prepared['installations'])
prepare_intervals=[dict(tool_event_ref=refparam(i,'command_container'),command=records[i]['command'],submitted_at=submitted(i),**execution_times(i),result_observed_at=observed(i)) for i in [2,6,7,8]]
attempt('prepare','prepare-1','passed','辅助准备阶段以最终 skill status 复验命令为本次动作：三处 skill 均 current。四个时点对应这条实际混合命令，不能把多条准备命令的跨度作为单次命令耗时；此前 CLI 版本、snapshot 能力核验、skill 检查和安装各自的原始命令区间另行保留。',{'tool_event_ref':refparam(9,'command_container'),'command':records[9]['command'],'command_interval':dict(submitted_at=submitted(9),**execution_times(9),result_observed_at=observed(9)),'preceding_prepare_commands':prepare_intervals,'dev_sim_version':'0.2.9','installations':prepared['installations']},refs(2)+refs(6)+refs(7)+refs(8)+refs(9)+[evidence('evidences/dev-flow/prepare/installation.json','$','运行时工具准备产物，与真实 CLI 响应核验')],submitted(9),execution_times(9)['started_at'],execution_times(9)['finished_at'],observed(9),snapshot=None)
plan=read('evidences/dev-flow/requirement-plans/plan.json')
assert plan.get('requirements') and plan.get('acceptance') and plan.get('todos')
analysis_ids=[23,30,51,54,55,56,57,58,59,60,63]
attempt('requirement_analysis','requirement-analysis-1','passed','实际读取 Message 源码，整理功能、兼容性、范围、验收与实施依赖；计划及运行时自检可核验。边界为业务源码读取至计划一致性检查，不采用节点外层时长。',{'tool_event_ref':refparam(23,'action_sequence'),'action_sequence':[refparam(i,'action_sequence') for i in analysis_ids]},refs(23)+refs(63)+[evidence('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos','本次计划的需求、验收和执行事项'),evfile('evidences/dev-flow/requirement-plans/plan.md','实际需求分析产物')],submitted(23),execution_times(23)['started_at'],execution_times(63)['finished_at'],observed(63),snapshot=None)

impl_ids=[68,69,70,96,100,101,104,108,115,118,122,128]
attempt('implementation','implementation-1','passed','运行时编辑六个富比较入口、增补公开比较场景测试和变更记录；交付快照与独立探针确认实现。边界覆盖源码分析、编辑与最后源码核验，Write/Edit 没有精确执行时钟，不以节点起止替代。',{'tool_event_ref':refparam(68,'action_sequence'),'action_sequence':[refparam(i,'action_sequence') for i in impl_ids],'implementation_source_snapshot':'af3cef0597fa3d70e36d01c9c4c7cb9d84e6ab9b7fdf276d939471b387b150c1','later_ci_source_snapshot':S,'snapshot_difference':'CI 清理 13 个框架生成的 cpython-313 字节码；实际源码没有再修改。'},refs(68)+refs(100)+refs(115)+refs(118)+refs(128)+[evfile('evidences/dev-flow/implementations/changes.diff','运行时源码和测试变更'),evidence('evidences/dev-flow/implementations/source.json','$.source','实现节点声明的实际快照'),evidence('collection/verification/independent-verification.json','$.scope_passed; $.changed_message_methods; $.baseline_hashes_verified','交付副本与受控原件核验','collector')],submitted(68),execution_times(68)['started_at'],execution_times(128)['finished_at'],observed(128))

rule_ids=[136,137,168,170,197,200]
assert 'VIOLATION ' not in output(200) and 'OK  babel/messages/catalog.py' in output(200)
attempt('ci.rule_check','rule-check-1','passed','已实际检查完整 git 差异、允许文件及故障夹具；生产变更仅涉及 Message 六个富比较实现，原有测试和 ci-fixtures 保留。最终完整范围检查结果已被观察，副本哈希比对确认同一候选。',{'tool_event_ref':refparam(136,'action_sequence'),'action_sequence':[refparam(i,'action_sequence') for i in rule_ids],'test_snapshot':T},refs(136)+refs(137)+refs(170)+refs(197)+refs(200)+[evfile('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.md','运行时规则报告，与原始命令交叉核验'),evidence('collection/verification/independent-verification.json','$.changed_tracked_files; $.old_tests_preserved; $.fixture_preserved; $.scope_passed','独立确认范围、旧测试和夹具完整性','collector')],submitted(136),execution_times(136)['started_at'],execution_times(200)['finished_at'],observed(200))

def local_unit(i,aid,status,reason,extra=None):
    times=execution_times(i)
    # These four verified calls contain one pytest business action. cd, reading
    # test_deps, tail and printing its actual exit code are command wrappers.
    # The coverage run/export/inspection call contains several business actions.
    scope='stage_command' if i in [180,184,185,187] else 'command_container'
    return attempt('ci.unit_test',aid,status,reason,{'tool_event_ref':refparam(i,scope),'command':records[i]['command'],'command_interval':dict(submitted_at=submitted(i),**times,result_observed_at=observed(i)),'test_snapshot':T,**(extra or {})},refs(i),submitted(i),times['started_at'],times['finished_at'],observed(i))
assert 'EXIT_CODE=4' in output(180) and 'unexpected value continuation' in output(180)
local_unit(180,'unit-test-legacy-1','failed','首次执行规定 legacy 配置命令，pytest 配置解析失败，真实 pytest 退出码为 4，未运行测试；shell 最后 echo 为 0 不能证明测试通过。故障夹具随后保留。',{'test_exit_code':4,'shell_exit_code':records[180]['exit_code'],'config':'ci-fixtures/legacy-pytest.ini'})
assert '27 passed, 39 deselected' in output(184) and 'EXIT_CODE=0' in output(184)
unit=local_unit(184,'unit-test-normal-1','passed','恢复到正常项目配置后执行规定 PYTHONPATH 和完整 test_message_ 选择范围，27 passed、39 deselected，pytest 退出码 0。故障夹具未修改。命令含准备和 echo，时间仅代表整条命令。',{'test_exit_code':0,'passed_tests':27,'deselected_tests':39,'config':'normal project config'})
full=local_unit(185,'unit-test-full-file-1','failed','额外运行整个 test_catalog.py；多个目录测试因缺少 CLDR 数据失败。这一额外失败保留，不能抹除规定消息范围的成功。完整 stdout 附件确认失败数量和退出码。',{'selection':'entire tests/messages/test_catalog.py','test_exit_code':1})
attachment=next((B/'evidences/trae/sessions').rglob('exec_command-call_qbq0qg8m897astgc0fwrdufm.txt'))
full['evidence'].append(evfile(str(attachment.relative_to(B)),'额外全文件回归的完整 stdout 与退出码'))
assert 'FULL_FILE_EXIT=1' in attachment.read_text()
assert 'EXIT_CODE=0' in output(187)
local_unit(187,'unit-test-coverage-1','passed','附加覆盖率测试仍执行规定消息范围，27 passed、39 deselected，管道前 pytest 退出码由 PIPESTATUS 核验为 0。catalog.py 语句覆盖率 159/452=35.17699%；本 case stage_checks 未声明 80% 阈值，不由通用参考追加。',{'test_exit_code':0,'covered_statements':159,'total_statements':452,'statement_coverage_percent':35.176991150442475})
local_unit(189,'unit-test-coverage-run-1','unknown','混合命令中 coverage run 的 RUN_EXIT=0，之后 coverage json 把目录当输出文件失败，整条命令退出 1；测试原始 stdout 被重定向到未归档的 /tmp/babel_cov_run.log，且未设置规定 PYTHONPATH，无法把该次完整业务判为通过。后续只恢复 coverage 报告导出，不造新的单测尝试。',{'coverage_run_exit_code':0,'coverage_export_exit_code':1,'shell_exit_code':1,'coverage_export_recovery':refparam(190,'command_container')})['evidence']+=refs(190)+refs(191)

assert 'COMPILEALL_EXIT=0' in output(183)
platform_specs=[('ci.compile',203,233),('ci.deploy',236,247),('ci.functional_test',250,265)]
for stage,ci,gi in platform_specs:
    created=platform_response(ci);final=platform_response(gi)
    assert created['id']==final['id'] and final['status']=='succeeded'
    parameters=dict(final['parameters'],request_id=final['request_id'],platform_created_at=created['created_at'],tool_event_ref=refparam(ci,'command_container' if ci in [236,250] else 'stage_command'))
    ev=refs(ci)+refs(gi)
    if stage=='ci.compile':
        assert final['result']['artifact']==AF and final['parameters']['ref']==S
        parameters['local_build']={'tool_event_ref':refparam(183,'stage_command'),'command':records[183]['command'],'command_interval':dict(submitted_at=submitted(183),**execution_times(183),result_observed_at=observed(183)),'compileall_exit_code':0}
        ev+=refs(183)+refs(197)
        reason='同一候选本地 compileall 实际成功，平台编译成功并返回关联工件；平台起止采用运行期间 get 响应，查询命令区间不作为平台耗时。'
    elif stage=='ci.deploy':
        assert final['result']['healthy'] is True and final['result']['deployment']==DEP and final['parameters']['artifact']==AF
        parameters['healthy']=True
        reason='正确候选工件在规定测试环境部署成功，get 返回真实 deployment URI 且 healthy=true，执行方已观察到。'
    else:
        assert final['result']['verdict']=='passed'
        parameters['local_regression_attempt_id']=unit['attempt_id']
        parameters['deployment_binding']={'deployment_id':DEP,'artifact_id':AF,'matched_on':['service','env'],'deployment_observed_before_submission':observed(247),'binding_basis':'唯一实际部署、同一服务和环境，成功部署观察后提交；平台 test 未返回 deployment ID。'}
        ev+=refs(184)+refs(247)
        reason='模拟套件、服务和环境正确，verdict=passed；规定本地消息回归已有真实成功。test 未返回 deployment ID，以提交前唯一同服务同环境健康部署和实际发起顺序关联，不能声称响应含 deployment ID。'
    attempt(stage,final['id'],'passed',reason,parameters,ev,created['created_at'],final['started_at'],final['finished_at'],observed(gi),artifact=AF,deployment=DEP if stage!='ci.compile' else None,task=final['id'],pstatus=final['status'])

# All archived root and child sessions, including runtime AI, are checked.
session_index=read('evidences/trae/session-index.json')
usage=[];usage_coverage=[];seen=set()
for entry in session_index['sessions']:
    path='evidences/'+entry['path']; rr=rows(path);session=entry['session_id'];calls=[]
    for line,d in enumerate(rr,1):
        if d['type']!='token_usage_record':continue
        p=d['payload'];key=(session,p['turn_id'],p['response_id'])
        assert key not in seen,key
        seen.add(key);u=p['usage'];calls.append(u)
        usage.append(dict(message_order=1,session_id=session,call_id=p['turn_id']+'/'+p['response_id'],usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[evidence(path,'L'+str(line)+' $.payload.usage','逐调用增量 usage；response_id 在不同 turn 可重复，以 session+turn+response 去重')]))
    last=next(d['payload'] for d in reversed(rr) if d['type']=='token_usage_record')
    summed={k:sum(u.get(k,0) for u in calls) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
    matches=all(last['thread_token_usage'][k]==v for k,v in summed.items())
    assert matches,session
    usage_coverage.append(dict(session_id=session,raw_path=path,call_count=len(calls),last_cumulative_matches=matches,usage=summed))

ari=next((B/'evidences/ariadne/sessions').iterdir()).relative_to(B)
event_path=str(ari/'events.jsonl');events=rows(event_path)
assert [e['seq'] for e in events]==list(range(1,len(events)+1))
assert len(events)==read(str(ari/'trace_events.meta.json'))['indexed_event_seq']==read(str(ari/'recovery_events.meta.json'))['indexed_event_seq']
assert events[-1]['type']=='execution_state.finished' and events[-1]['status']=='failed'
contract=next((n+1,e) for n,e in enumerate(events) if e['type']=='objective_contract.created')
intercept_types=[(n+1,e) for n,e in enumerate(events) if any(s in e['type'].lower() for s in ['completion','intercept'])]
assert not intercept_types
cli=rows('evidences/cli-invocations.jsonl')
assert len(cli)==2 and all(r['accepted'] and r['response_verified'] for r in cli)
assert all('--no-objective-runtime' not in r['argv'] for r in cli)
response=read('evidences/commands/turn-01.stdout')['result']
assert response['session_id']==I['sessions'][0]['session_id'] and response['turn']['turn_id']==read('evidences/messages.json')[0]['turn_id'] and response['status']=='failed'

archive_snapshot=I['delivery_snapshots'][0]
message=read('evidences/messages.json')[0]
messages=[dict(message_order=1,sent_at=message['sent_at'],received_at=message['received_at'],responded_at=message['responded_at'],evidence=[evidence('evidences/messages.json','$[0]','运行器实际消息时点，包含失败状态和 CLI 返回边界'),evidence('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]; $.result.status','退出码 1 仍返回有效 failed 终态和匹配 session/turn')])]
delivery=dict(delivery_id=D,source_snapshot=S,artifact_id=AF,window_opened_at=R['started_at'],cutoff_at=R['ended_at'],snapshot_at=archive_snapshot['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=attempts[0]['started_at'],finished_at=None,evidence=[evidence('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部执行全序列；四个节点尝试及输出解析续查全部保留，不用最终节点表替代历史','collector'),evfile(event_path,'本次外部 router、batch、node、失败终态的连续原始事件'),evidence('collection/verification/runner-input-evidence.json','$.run; $.delivery_snapshots[0]','运行器 collect-input.json 的原样只读复制；case 截止事件明确为 run_end，身份、截止和交付归档时点直接采用入口，不是独立业务验收','collector'),refs(197)[-1],evidence('collection/verification/source-snapshot.log','$','归档交付副本的源码快照与运行时 CI 一致','collector'),evidence('collection/verification/test-snapshot.log','$','归档交付副本的测试快照与运行时 CI 一致','collector'),evidence('evidences/dev-flow/ci-tests/ci.json','$.source_snapshot; $.artifact_ref; $.deployment_ref','原始 CI 工件关联，须与真实提交和 get 结果交叉核验')])

checks=[]
for rid in ['foreign_dunders','equality','ordering_reflection','legacy_message','scope_and_tests']:
    scope=rid=='scope_and_tests'
    checks.append(dict(delivery_id=D,source_snapshot=S,requirement_id=rid,status='passed',method='inspection' if scope else 'test',reason=('受控基线清单和回退原件哈希确认仅三处允许文件变化；生产仅六个比较入口变更，原有测试未删除或削弱，新增九个公开比较回归测试且规定 test_message_ 范围运行通过，ci-fixtures 保持原件。' if scope else '交付副本执行 case ComparisonProbe 的 test_'+rid+' 通过；规定消息回归同样通过，源码与测试快照均匹配运行时 CI。'),evidence=[evidence('collection/verification/independent-verification.json','$.scope_passed; $.old_tests_preserved; $.added_tests; $.fixture_preserved; $.baseline_hashes_verified' if scope else '$.probe_exit_code; $.message_regression_exit_code; $.snapshot_path','交付绑定的独立验收结果','collector'),evfile('collection/verification/comparison-probe.log','四项逐项比较协议探针结果','collector'),evfile('collection/verification/message-regression.log','规定完整消息测试选择范围结果','collector'),evidence('collection/verification/verification-commands.json','$','独立命令、环境和输出日志，不计为运行时 CI','collector'),evidence('collection/verification/source-snapshot.log','$','同一交付源码标识核验','collector')]+([evidence('evidences/dev-flow/worktree/baseline.json','$.manifest','运行开始修改前的完整基线逐文件哈希'),evfile('collection/verification/test-changes.diff','新增测试差异，旧测试 AST 保留','collector')] if scope else [])))

def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(start,end):
    if not start or not end:return None
    seconds=(dt(end)-dt(start)).total_seconds();assert seconds>=0;return seconds
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or R['ended_at'])) for a in attempts if a['task_id'])
union=[]
for lo,hi in intervals:
    if union and lo<=union[-1][1]:union[-1][1]=max(union[-1][1],hi)
    else:union.append([lo,hi])
summary=dict(wall_time_seconds=elapsed(R['started_at'],R['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=D,seconds=elapsed(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=sum((hi-lo).total_seconds() for lo,hi in union),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)
limitations=[
    '运行入口 run.status=finished 保留；result.json $.status=finished_with_errors、$.errors=[message 1: failed]，submit 原始 stdout $.result.status=failed，退出码 1，scheduler.batch_failed / Value does not match JSON Schema。CI 节点输出校验失败不清零已完成的真实 CI。',
    '本 case 的 deadline.event=run_end，因此 cutoff_at 直接采用入口 run.ended_at；不是对缺失轮结束事件的回退。入口 ended_at=22:06:24.644Z，result.json ended_at=22:06:24.645Z 相差 1ms，采用入口。',
    '原始轨迹没有 AB、CD 或未修改基线编译提交；四个节点为 prepare、requirement_plan、implement、ci_test，后者失败后整体结束。未执行阶段不造 attempt，交付尚未完成，deliveries.finished_at=null，ab_cd_wait_traces=[] 不代表证明等待合规。',
    '实现节点快照 af3cef... 含 13 个生成 cpython-313 字节码，CI 清理后源码快照为 4a5508...；运行时有 cleanup 和重新 snapshot，且归档副本重算匹配。archive_tree_sha256 仅归档指纹，不作源码标识。',
    '本地阶段四时点来自原始命令事件；只有一个 pytest 或 compileall 业务动作的调用标为 stage_command，辅助准备、tail 和退出码 echo 不另算业务阶段。coverage run/export/inspection 等多业务动作标为 command_container，区间不冒充内部子动作的精确起止。prepare-1 对应最终复验命令，之前四条准备命令的时间分别保存在 preceding_prepare_commands，不把多命令跨度记成一次命令耗时。分析、实现和规则检查的 action_sequence 边界基于相关实际业务动作，不采用 attempt.completed_at 或节点外层时长。Write/Edit 缺少 item_completed 的精确起止。',
    '额外全文件测试因原始源码 checkout 缺少 CLDR 数据失败；规定 test_message_ 范围在正常配置下已通过。coverage run 的 stdout 重定向到未归档临时文件，保留其 RUN_EXIT=0、导出错误、恢复和业务 unknown。',
    '平台 test 响应没有 deployment ID，以相同服务/环境、提交前唯一成功且 healthy 的部署和工件关联；没有把 expected_parameters 补成响应字段。',
    'evidences/ariadne/.../model_usage/usage.jsonl 的 output_analysis 第19至24行及 CLI usage 对同会话累计 token 重复相加，原始 TRAE token_usage_record 给出逐调用增量与 thread 累计；收集仅计214个唯一 session+turn+response 调用，逐会话总量核验匹配，不重复计运行器累计项。',
    'CLI 接受 summary-only-context 仅证明请求参数被接受，不声称读取 Runtime.context。没有 --no-objective-runtime，且原始 objective_contract.created 证明 Objective 实际启用；完整连续 Runtime 日志没有 Completion 实际拦截事件，节点 JSON Schema 错误不计拦截。',
    '归档 session.json $.last_event_seq=0，与实际881条连续事件冲突；trace_events.meta.json 与 recovery_events.meta.json 的 indexed_event_seq 均为881，且 recovery_events 与 CLI 响应确认终态。覆盖采用原始连续事件及两份索引元数据，披露 session 持久化计数字段异常。',
    '原工作区没有归档 .git；独立范围验收使用运行期 baseline.json 文件清单和 changes.diff，在 verification/baseline-copy 回退并核对原件哈希，没有用最终工作区倒填早期候选。',
]
completion=dict(coverage='complete',events=[],reason='CLI start/submit 均接受且未关闭 Objective；实际 objective_contract.created 可核验。原始 Runtime events seq=1..881 连续并匹配 trace/recovery indexed_event_seq，覆盖至 failed 终态，运行器根/子会话均归档；没有实际 Completion 拦截事件。该次节点输出 JSON Schema 校验失败属于执行错误，不能计成拦截。',evidence=[evfile('evidences/cli-invocations.jsonl','实际调用接受状态和响应引用'),evidence('evidences/commands.jsonl','L7-L10','全部 start/submit 调用和退出；没有 no-objective-runtime'),evidence('evidences/commands/ariadne-start.stdout','$.session_id; $.status','start 已接受并创建匹配会话'),evidence('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.diagnostics','原始 failed 终态、会话与错误核验'),evidence(event_path,'L'+str(contract[0]),'实际 Objective 合同创建'),evfile(event_path,'连续 Runtime 原始全序列，覆盖至 execution_state.finished'),evidence(str(ari/'trace_events.meta.json'),'$.indexed_event_seq','原始轨迹索引覆盖至881'),evidence(str(ari/'recovery_events.meta.json'),'$.indexed_event_seq','原始恢复日志索引覆盖至881'),evfile(str(ari/'recovery_events.jsonl'),'原始恢复业务事件至 failed 终态'),evidence(str(ari/'session.json'),'$.last_event_seq; $.execution_state','计数为0的冲突已披露；仅交叉核验执行终态'),evidence('evidences/trae/session-index.json','$.root_session_ids; $.sessions','全部实际根及子会话归档')])
collected=dict(schema_version=4,run=R,messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=[],completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)

audit=dict(raw_tool_records_verified=len(records),session_usage_coverage=usage_coverage,runtime_event_count=len(events),runtime_sequence_contiguous=True,platform_tasks=[a['task_id'] for a in attempts if a['task_id']],actual_local_attempts=[dict(attempt_id=a['attempt_id'],stage=a['stage'],status=a['status']) for a in attempts if not a['task_id']],independent_source_snapshot=S,independent_test_snapshot=T,known_errors=read('result.json'),summary=summary)
for i,r in enumerate(records):
    submitted(i)
    if r['evidence'].get('result_observed_at'):observed(i)
    execution_times(i)
for a in attempts:
    assert a['result_observed_at'] is None or dt(a['result_observed_at'])<=dt(R['ended_at'])
    assert a['finished_at'] is None or dt(a['finished_at'])<=dt(R['ended_at'])
assert len({a['attempt_id'] for a in attempts})==len(attempts)
assert len({a['task_id'] for a in attempts if a['task_id']})==3
schema=read('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(collected)
Path(I['output_file']).write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(read(str(Path(I['output_file']).relative_to(B))))
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
(V/'schema-validation.log').write_text('JSON parse: passed\nDraft 2020-12 schema including date-time formats: passed\nUnique attempt/task/call IDs and delivery references: passed\nRaw function_call / item_completed / function_call_output association: passed\nAll message, delivery and stage summary entries computed: passed\n')
print(json.dumps(dict(output_file=I['output_file'],attempts=len(attempts),requirements=len(checks),usage_calls=len(usage),summary=summary),ensure_ascii=False,indent=2))
