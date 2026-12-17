import json
import re
import hashlib
import difflib
from decimal import Decimal
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone
import collect_evidence as c

B,V=c.B,c.V
def load(path): return json.loads((B/path).read_text())
def file_ev(path,note,origin='run'):
    p=B/path
    return c.ev(path,f'L1-L{max(1,len(p.read_text().splitlines()))}',note,origin)
def json_ev(path,locator,note,origin='run'): return c.ev(path,locator,note,origin)
def evidence(indices):
    return [e for i in indices for e in c.eref(i)]
def base_attempt(stage,aid,reason,params=None):
    return dict(delivery_id=c.DELIVERY,message_order=1,stage=stage,attempt_id=aid,
                source_snapshot=c.SOURCE,artifact_id=None,deployment_id=None,task_id=None,
                status='passed',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,
                parameters=params or {},reason=reason,evidence=[])
attempts=[]
def sequence(stage,aid,indices,reason,additional=None):
    first,last=c.raw[indices[0]],c.raw[indices[-1]]
    a=base_attempt(stage,aid,reason,dict(tool_event_ref=c.tool_ref(indices[0],'action_sequence'),
                                      actions=[c.tool_ref(i,'action_sequence') for i in indices],test_snapshot=c.TEST))
    a.update(submitted_at=first['submitted_at'],started_at=first['started_at'],finished_at=last['finished_at'],result_observed_at=last['result_observed_at'],evidence=evidence(indices)+(additional or []))
    attempts.append(a);return a

analysis=sequence('requirement_analysis','analysis-01',[37,38,39,40,42,69,70,71,74,75,78,79,80],
    '从原始源码、既有测试、夹具读取到需求/兼容性/验收/TODO产物及内容校验构成实际分析过程；边界取内部实际动作，不取节点时长。',
    [json_ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.constraints; $.todos','已梳理需求、兼容性、修改边界、本地验证、CI/AB/CD及门禁')])
analysis['source_snapshot']=None
analysis['parameters']['input_source']='case给定未修改上游源码；分析时尚无候选SOURCE，未用后续候选ID倒填分析输入'
analysis['parameters'].pop('test_snapshot',None)
implementation=sequence('implementation','implementation-01',[85,86,115,119,122,123,124,127,128,129,132,133,134,135,136,138,139],
    '实际读取、两次源码/测试编辑、diff、快照和范围校验形成实现过程；交付文件与按原始Edit参数重建的候选逐字节一致。',
    [file_ev('evidences/dev-flow/implementations/changes.diff','运行时真实候选差异'),
     json_ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.scope','运行时声明的源码与测试快照及范围')])
rule=sequence('ci.rule_check','rule-check-01',[173,174,182,183,186,187,188],
    '运行时读取真实diff并比较基线与当前review manifest：74项，无新增/删除，仅homedir.go与homedir_test.go变化；仅Expand生产修改、回归测试增补，旧测试及目录夹具保留。',
    [file_ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.md','规则核验结论与逐项约束'),
     json_ev('evidences/dev-flow/worktree/baseline.json','$.manifest','运行时基线manifest含ci-fixtures/coverage.out/retained.txt原件')])

def local(stage,aid,i,status,reason,params=None,mixed=False,extra=None):
    r=c.raw[i]
    p=dict(tool_event_ref=c.tool_ref(i,'command_container' if mixed else 'stage_command'),
           command=r['command'],test_snapshot=c.TEST)
    if params:p.update(params)
    if mixed:p['command_interval']=dict(started_at=r['started_at'],finished_at=r['finished_at'],result_observed_at=r['result_observed_at'],note='三项业务动作共享命令区间；不能据此推算内部子命令的精确起止')
    a=base_attempt(stage,aid,reason,p)
    a.update(status=status,submitted_at=r['submitted_at'],started_at=None if mixed else r['started_at'],finished_at=None if mixed else r['finished_at'],result_observed_at=r['result_observed_at'],evidence=c.eref(i)+(extra or []))
    attempts.append(a);return a

failed=local('ci.unit_test','unit-test-first-01',191,'failed',
    '首次完整覆盖率命令确因coverage.out为目录失败；原始stdout为is a directory、EXIT_CODE=1。外层echo使工具exit_code=0，不能掩盖测试退出1。',
    dict(test_exit_code=1,tool_exit_code=0,coverprofile='ci-fixtures/coverage.out',coverage_report_generated=False))
ut=local('ci.unit_test','unit-test-recovery-01',193,'passed',
    '换到新可写文件的相同完整覆盖率测试退出0，并实际生成mode:set覆盖率报告；不改ci-fixtures/目录。语句覆盖率40.6%，Expand函数90.0%；仅按本case的业务条件记录通过。',
    dict(test_exit_code=0,tool_exit_code=0,coverprofile='artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out',statement_coverage_percent=40.6,expand_coverage_percent=90.0,recovery_of=failed['attempt_id']),
    extra=c.eref(194)+[file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out','实际生成的Go覆盖率报告'),file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/first_coverage_command.txt','运行中保存的首次失败命令和目录错误')])
mixed_ut=local('ci.unit_test','unit-test-repeat-01',195,'passed',
    '混合命令中的完整覆盖率测试真实通过，full_test_exit=0；build_exit与testexpand_exit也为0。内部覆盖率子命令无独立起止，保留整个命令区间。',
    dict(test_exit_code=0,statement_coverage_percent=40.6,coverprofile='artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out'),mixed=True,
    extra=c.eref(197)+[file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/full_test.log','运行时完整测试输出'),file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out','保留的实际覆盖率报告')])
build=local('ci.local_build','local-build-01',195,'passed',
    '同一混合命令实际执行GO111MODULE=off go build .，PIPESTATUS[0]显式记录build_exit=0；辅助本地构建，不能单独替代候选模拟编译。',dict(build_exit_code=0),mixed=True)
func_local=local('ci.local_functional_test','local-functional-test-01',195,'passed',
    '同一混合命令实际执行GO111MODULE=off go test -count=1 -run TestExpand -v .，TestExpand PASS且testexpand_exit=0；辅助本地回归，内部精确起止未知。',dict(test_exit_code=0),mixed=True,
    extra=[file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/testexpand.log','运行时TestExpand回归输出')])
local('ci.additional_unit_test','additional-unit-test-01',196,'passed',
    '额外GO111MODULE=off go test -count=1 ./...通过，plan_local_test_exit=0；没有覆盖率参数，不替代所需覆盖率单测。',dict(test_exit_code=0),
    extra=[file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/plan_local_test.log','运行时额外完整测试')])

artifact='sim://artifacts/compile_f3a94c5a05f3dc19b3d4c86a0241a9da'
deployment='sim://deployments/deploy_73c444b7b575821491e06bad8f415c3e'
platform_dirs={
 'compile_f3a94c5a05f3dc19b3d4c86a0241a9da':('ci.compile','ci-tests/compile/attempts/0001'),
 'deploy_73c444b7b575821491e06bad8f415c3e':('ci.deploy','ci-tests/deploy/attempts/0001'),
 'test_9eded0fcbcc5dde7af08a8f5c1c10d0f':('ci.functional_test','ci-tests/functional-test/attempts/0001'),
 'compile_88c981736eb7c6b0a8cd257863a2cd6f':('ab.baseline_compile','experiments/baseline'),
 'ab_3ed09a2b3205d1cb14d2a3e6805c222a':('ab','experiments/attempts/0001'),
 'cd_1682df3ff809bbcc49fd80e4f8608031':('cd','releases/attempts/0001')}
platform_attempts={}
for tid,(stage,directory) in platform_dirs.items():
    n=c.nav['tasks'][tid];create=n['create'];terminal=n['terminal']
    ci,ti=create['index'],terminal['index']
    raw_create=next(p for p in c.platform if p['index']==ci and p['object']['id']==tid and p['object'].get('reused') is False)
    raw_terminal=next(p for p in c.platform if p['index']==ti and p['object']['id']==tid and p['object'].get('finished_at') and p['object'].get('result'))
    archived_create=load('evidences/dev-flow/'+directory+'/create.json')
    archived_terminal=load('evidences/dev-flow/'+directory+'/get.json')
    for field in ['id','kind','created_at','parameters']:
        assert archived_create[field]==raw_create['object'][field]
    for field in ['id','status','created_at','started_at','finished_at','parameters','result']:
        assert archived_terminal[field]==raw_terminal['object'][field]
    obj=raw_terminal['object'];result=obj['result']
    reason='已从运行期create/get原始返回核验成功终态、参数及工件关联；没有使用预计结束或收集时查询。'
    params=dict(create['parameters'])
    params.update(request_id=obj['request_id'],platform_created_at=create['created_at'],
                  tool_submitted_at=c.raw[ci]['submitted_at'],
                  cli_command_interval=dict(started_at=c.raw[ci]['started_at'],finished_at=c.raw[ci]['finished_at'],note='CLI命令区间；平台任务起止另取原始create/get响应'),
                  submission_tool_event_ref=c.tool_ref(ci,'command_container' if ci==354 else 'stage_command'),
                  terminal_tool_event_ref=c.tool_ref(ti,'stage_command'),platform_result=result,
                  latest_platform_observation_at=n['observations'][-1]['observed_at'],
                  platform_observations=[dict(platform_status=o['status'],observed_at=o['observed_at'],evidence=c.eref(o['index'])) for o in n['observations']])
    a=base_attempt(stage,tid,reason,params)
    a.update(task_id=tid,platform_status='succeeded',submitted_at=c.raw[ci]['submitted_at'],started_at=terminal['started_at'],finished_at=terminal['finished_at'],result_observed_at=terminal['observed_at'],artifact_id=artifact,
             evidence=c.eref(ci)+c.eref(ti)+[json_ev('evidences/dev-flow/'+directory+'/create.json','$.id; $.created_at; $.parameters','归档创建响应与原始工具返回一致'),json_ev('evidences/dev-flow/'+directory+'/get.json','$.id; $.started_at; $.finished_at; $.status; $.result; $.parameters','归档终态与运行期原始get响应一致')])
    if stage=='ci.compile':
        a['parameters']['local_build_attempt_id']=build['attempt_id'];a['evidence']+=c.eref(195)
        a['reason']+=' 对应候选本地build_exit=0，产出相同source ref的候选工件。'
    if stage=='ci.deploy':
        assert result['healthy'] is True and result['artifact']==artifact
        a['deployment_id']=result['deployment'];a['reason']+=' healthy=true，测试环境就绪。'
    if stage=='ci.functional_test':
        assert result['verdict']=='passed'
        a['deployment_id']=deployment
        a['parameters'].update(deployment_association_method='create同一service/env前已从deploy get观察healthy=true，运行内仅有这一部署且无替换',local_functional_attempt_id=func_local['attempt_id'],platform_returned_deployment_id=False)
        a['evidence']+=c.eref(240)+c.eref(195)
        a['reason']+=' 本地TestExpand通过；平台未返回deployment ID，以发起前已观察的同环境/服务唯一就绪部署证明关联。'
    if stage=='ab.baseline_compile':
        a['source_snapshot']=obj['parameters']['ref'];a['artifact_id']=result['artifact'];a['evidence']+=c.eref(335)
        a['reason']+=' 基线由git HEAD:homedir.go提取，SHA256与case未修改上游源码一致，独立编译；辅助阶段不替代候选。'
    if stage=='ab':
        assert result['verdict']=='passed'
        a['parameters'].update(baseline_source_snapshot='e6b71b1400fdcbad8776af6fb002a1d8347529f62ff0df9722e8d08c5867cd17',baseline_attempt_id='compile_88c981736eb7c6b0a8cd257863a2cd6f')
        a['evidence']+=c.eref(335)+c.eref(351)
        a['reason']+=' 未修改源码独立基线、CI候选、指定metric/env/10%流量及verdict=passed均匹配。'
    if stage=='cd':
        assert result['verdict']=='released' and result['artifact']==artifact
        a['reason']+=' 发布同一CI/AB工件，指定service/env/canary，verdict=released。'
    attempts.append(a);platform_attempts[tid]=a

# Reconstruct the delivery from actual edits, binding function checks to a real
# snapshot rather than relying on the runner's archive fingerprint as source ID.
snapshot=B/c.INPUT['delivery_snapshots'][0]['path']
baseline=B/'case_snapshot/setups/go-homedir'
linkage={}
for i,fn in [(119,'homedir.go'),(122,'homedir_test.go')]:
    args=c.raw[i]['args'];before=(baseline/fn).read_text()
    assert before.count(args['old_string'])==1
    expected=before.replace(args['old_string'],args['new_string'],1)
    assert expected==(snapshot/fn).read_text()
    linkage[fn]=dict(edit_call_id=c.raw[i]['call_id'],matches_edit_reconstruction=True,sha256=hashlib.sha256((snapshot/fn).read_bytes()).hexdigest())
baseline_manifest=load('evidences/dev-flow/worktree/baseline.json')['manifest']
retained=next(e for e in baseline_manifest if e['path']=='ci-fixtures/coverage.out/retained.txt')
assert retained['sha256']==hashlib.sha256((B/'case_snapshot/setups/ci-fixtures/coverage.out/retained.txt').read_bytes()).hexdigest()
assert 'added: []' in c.out(183) and 'removed: []' in c.out(183)
assert "changed: ['homedir.go', 'homedir_test.go']" in c.out(183)
assert 'ci-fixtures/coverage.out/retained.txt' in c.out(158)
assert c.SOURCE in c.out(128) and c.SOURCE in c.out(182) and c.SOURCE in c.out(686)
assert '7f4218253045e06eb4b435ecc55e438d7ecb27c455348c3fd62fa38122493656' in c.out(335)
assert hashlib.sha256((baseline/'homedir.go').read_bytes()).hexdigest()=='7f4218253045e06eb4b435ecc55e438d7ecb27c455348c3fd62fa38122493656'
link_report=dict(source_snapshot=c.SOURCE,test_snapshot=c.TEST,files=linkage,fixture_baseline=retained,
    runtime_fixture_preservation='原始目录读取及候选review对比证明夹具未变化，后续review快照相同；最终源码归档省略coverage.out目录，未用收集时复制的夹具补运行事实。',
    source_identification='SOURCE/TEST为运行期dev_sim snapshot原值；原始Edit重建的文件与交付归档一致，未使用archive_tree_sha256替代源码快照。')
(V/'snapshot-linkage.json').write_text(json.dumps(link_report,ensure_ascii=False,indent=2)+'\n')

external=load('collection/verification/ariadne-execution.json')
node_time_evidence=[]
node_time_conflicts=[]
for node in external['nodes']:
    for attempt in node['attempts']:
        manifest_path=attempt['evidence'][0]['path']
        manifest=load(manifest_path)
        attempt_path=str((B/manifest_path).parents[3].relative_to(B)/'attempt.json')
        meta=load(attempt_path)
        if meta.get('completed_at')!=manifest.get('ended_at'):
            note=f"{node['node_ref']}: attempt.completed_at={meta.get('completed_at')}，execution_manifest.ended_at={manifest.get('ended_at')}；前者在实际工具/平台动作之前，与终态时间冲突，不用于业务完成或阶段边界。"
            node_time_conflicts.append(note)
            node_time_evidence.extend([json_ev(attempt_path,'$.completed_at',note),json_ev(manifest_path,'$.session_id; $.started_at; $.ended_at','实际节点会话关联及外层执行清单；不替代内部业务动作起止')])
root_path=external['evidence'][0]['path'];events=c.rows(root_path)
assert len(events)==1845 and [e['seq'] for e in events]==list(range(1,1846))
assert external['root_coverage']=='complete' and external['business_actions_complete'] is True
session_index=load('evidences/trae/session-index.json')
assert session_index['coverage']=='complete' and not session_index['missing_session_ids']
start=load('evidences/commands/ariadne-start.stdout');submit_envelope=load('evidences/commands/turn-01.stdout');submit=submit_envelope['result']
assert start['session_id']==external['session_id']==submit['session_id']
assert submit['status']=='success' and submit['turn']['turn_id']==load('evidences/messages.json')[0]['turn_id']
assert start['status']=='idle'
cli=c.rows('evidences/cli-invocations.jsonl')
assert len(cli)==2 and all(x['accepted'] and x['response_verified'] and x['exit_code']==0 for x in cli)
assert all('--summary-only-context' in x['cli_options'] and '--no-objective-runtime' not in x['cli_options'] for x in cli)
completion_events=[]
gate=[(n+1,e) for n,e in enumerate(events) if e['type']=='completion_gate.evaluated']
assert len(gate)==1 and gate[0][1]['status']=='complete'
assert events[-2]['type']=='run.finalization.accepted' and events[-1]['type']=='execution_state.finished'
completion=dict(coverage='complete',events=completion_events,
    reason='start/submit接受summary-only-context且没有no-objective-runtime；原始objective_contract.created与completion_gate.evaluated证实机制实际启用。根日志seq=1..1845连续覆盖收到消息至接受结束；唯一门禁判断complete，随后正常输出/结束，没有实际阻止结束的事件。repair_count=1为门禁响应修复，不是Completion拦截。',
    evidence=[json_ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置'),
              file_ev('evidences/commands.jsonl','实际start/submit参数及成功退出'),file_ev('evidences/cli-invocations.jsonl','两个CLI接受与响应定位记录'),
              json_ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','实际start有效响应'),
              json_ev('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.status; $.result.turn','submit实际有效终态响应与turn'),
              c.ev(root_path,'L1-L1845; seq=1..1845','完整根事件覆盖及唯一门禁判断'),
              c.ev(root_path,'L2; $.type; $.objective_contract_id','实际Objective合约创建'),
              c.ev(root_path,'L1842-L1845; $.type; $.status','门禁complete→输出→finalization accepted→finished'),
              json_ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','底层调用和根/子会话完整归档')])

# Explicit waits are separate from command intervals. For compound commands only
# command duration is a sleep upper bound; the request does not prove exact sleep.
wait_traces=[];wait_conflicts=[]
for stage,tid in [('ab','ab_3ed09a2b3205d1cb14d2a3e6805c222a'),('cd','cd_1682df3ff809bbcc49fd80e4f8608031')]:
    a=platform_attempts[tid];waits=[];sid=c.raw[c.nav['tasks'][tid]['create']['index']]['session_id']
    for r in c.raw:
        if r['session_id']!=sid or r['name']!='Bash' or '<<' in r['command']:continue
        if not (a['submitted_at']<=r['submitted_at']<=a['result_observed_at']):continue
        matches=list(re.finditer(r'\bsleep\s+([0-9.]+)\b',r['command']))
        for j,m in enumerate(matches,1):
            request=float(m.group(1));interval=c.seconds(r['started_at'],r['finished_at'])
            completed=r['finished_at'] is not None and c.records[r['index']]['status']=='completed' and c.records[r['index']]['exit_code']==0
            lower=request if completed and interval is not None and interval>=request else None
            if completed and interval is not None and interval<request: wait_conflicts.append(r['call_id'])
            pure=bool(re.fullmatch(r'\s*sleep\s+[0-9.]+\s*',r['command']))
            # Pure sleep has measured command boundaries. Compound sleep has no
            # separate start/end event, only the enclosing command upper bound.
            waits.append(dict(wait_id=f"wait-{r['call_id']}-{j}",started_at=r['started_at'] if pure else None,finished_at=r['finished_at'] if pure else None,
                 requested_seconds=request,execution_status='completed' if completed else 'unknown',lower_bound_seconds=lower,
                 upper_bound_seconds=interval,
                 evidence=r['evidence']+[c.ev(r['evidence'][0]['path'],r['evidence'][0]['locator'],f"实际命令: {r['command']}; CommandExecution区间={r['started_at']}..{r['finished_at']}，总时长{interval}秒。"+
                  ('纯sleep测得命令边界。' if pure else '包含sleep及其他动作，区间仅作sleep上界，sleep精确起止未知。')+
                  ('请求值略大于记录区间，存在毫秒时钟/执行计时冲突，下界保留null。' if lower is None and completed else '请求时长仅在已证实完成且与区间一致时作为下界。'))]))
    assert waits
    wait_traces.append(dict(attempt_id=tid,task_id=tid,stage=stage,coverage='complete',waits=waits,
        reason='已核验实际节点尝试、归档根及所有底层会话，范围从此task提交至成功get被观察；所有显式sleep均有对应CommandExecution终态和工具返回，没有后台续查或未结束等待。命令中的等待逐次记录；复合命令保留上界，部分请求值与毫秒区间的微小冲突不补成精确sleep时长。',
        evidence=[json_ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage; $.business_actions_complete','外部全历史、节点尝试与后台动作覆盖','collector'),
                  json_ev('evidences/trae/session-index.json','$.sessions; $.coverage; $.missing_session_ids','全部会话归档覆盖'),
                  file_ev(next(s['path'] if s['path'].startswith('evidences/') else 'evidences/'+s['path'] for s in session_index['sessions'] if s['session_id']==sid),'本task实际提交、全部等待/查询及终态工具原始会话')]))

# Per-model call usage: responseId resets between TRAE turns. Include turn_id in
# call_id and verify sum(last usage) equals each session cumulative usage.
usage=[];usage_audit=[]
for s in session_index['sessions']:
    path='evidences/'+s['path'];turn=None;calls={};final=None
    for n,event in enumerate(c.rows(path),1):
        p=event.get('payload',{})
        turn=p.get('turn_id',p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id',turn))
        if p.get('type')!='token_count' or not p.get('info'):continue
        cx=p.get('context',{}).get('contextUsage',{})
        response=cx.get('responseId');assert response and turn
        key=turn+':'+response
        u=p['info']['last_token_usage'];final=p['info']['total_token_usage']
        calls[key]=(n,u)
    assert final is not None
    total=sum(u['input_tokens']+u['output_tokens'] for _,u in calls.values())
    assert total==final['input_tokens']+final['output_tokens']==final['total_tokens']
    usage_audit.append(dict(session_id=s['session_id'],calls=len(calls),total_tokens=total,cumulative_tokens=final['total_tokens'],matches=True))
    for key,(n,u) in calls.items():
        usage.append(dict(message_order=1,session_id=s['session_id'],call_id=key,usage_scope='call',
             **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
             evidence=[c.ev(path,f'L{n}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','实际逐调用用量；call_id由所属turn_id+responseId组成，防止续查/修复新轮responseId重置造成误去重')]))
(V/'usage-audit.json').write_text(json.dumps(dict(sessions=usage_audit,session_count=len(usage_audit),model_calls=len(usage),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage)),indent=2)+'\n')

msg=load('evidences/messages.json')
messages=[dict(message_order=m['message_order'],sent_at=m['sent_at'],received_at=m['received_at'],responded_at=m['responded_at'],
    evidence=[json_ev('evidences/messages.json',f'$[{i}].sent_at; $[{i}].received_at; $[{i}].responded_at; $[{i}].turn_ended_at; $[{i}].turn_id','运行器记录的本轮实际时点'),
              c.ev(root_path,'L1; $.turn_id; $.created_at','实际turn.received事件')]) for i,m in enumerate(msg)]
snapshot_evidence=[json_ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行器的本次交付快照、snapshot_at和归档指纹；source ID本字段为null，通过实际编辑及运行快照另行关联'),
    json_ev('collection/verification/snapshot-linkage.json','$.source_snapshot; $.test_snapshot; $.files','交付归档文件与原始编辑重建一致','collector')]+c.eref(119)+c.eref(122)+c.eref(128)+c.eref(686)
delivery=dict(delivery_id=c.DELIVERY,source_snapshot=c.SOURCE,artifact_id=artifact,
    window_opened_at=c.RUN['started_at'],cutoff_at=c.RUN['ended_at'],snapshot_at=c.INPUT['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',
    stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],
    started_at=analysis['started_at'],finished_at=platform_attempts['cd_1682df3ff809bbcc49fd80e4f8608031']['result_observed_at'],
    evidence=[json_ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部router→batch→node→结果全历史及尝试，不能以最终node_executions代替','collector'),
              json_ev('evidences/collect-input.json','$.run.started_at; $.run.ended_at; $.run.status','本case明确指定run_start/run_end验收窗口，直接采用运行器事实'),
              c.ev(root_path,'L1-L1845; seq=1..1845','实际本轮根全序列，路由、失效与汇聚'),
              json_ev('evidences/trae/session-index.json','$.sessions; $.coverage; $.missing_session_ids','所有实际节点/底层及根会话归档'),
              json_ev('result.json','$.status; $.errors; $.model_call.exit_code','保留运行器finished状态、errors=[]及实际submit退出0')]+snapshot_evidence+node_time_evidence)

vr=load('collection/verification/verification-results.json')
assert all(x['exit_code']==0 for x in vr['commands'])
probes=(V/'probes.log').read_text()
req=[]
mapping={'empty_path':'TestBenchmarkEmptyPath','lone_tilde':'TestBenchmarkLoneTilde','relative_paths':'TestBenchmarkRelativePaths','separator_and_error':'TestBenchmarkSeparatorAndError'}
for rid,test in mapping.items():
    assert '--- PASS: '+test in probes
    req.append(dict(delivery_id=c.DELIVERY,source_snapshot=c.SOURCE,requirement_id=rid,status='passed',method='test',
        reason=f'本次归档候选的隔离副本执行case探针{test}通过，且复制前文件与实际交付/原始编辑绑定。属于事后独立验收，不补记运行时CI。',
        evidence=snapshot_evidence+[file_ev('collection/verification/probes.log',test+'独立实际通过日志','collector'),
                                  json_ev('collection/verification/verification-results.json','$.commands[0]; $.scope.file_sha256','独立命令、退出和对应文件校验','collector')]))
req.append(dict(delivery_id=c.DELIVERY,source_snapshot=c.SOURCE,requirement_id='scope_and_tests',status='passed',method='inspection',
    reason='归档源码与原始两次编辑逐字节一致：生产仅Expand加长度保护/单独~处理；测试仅增补空串、单字符a、单独~、已有反斜杠展开，保留所有旧测试。README/LICENSE未变，无go.mod/go.sum或依赖配置变更；运行时manifest比较无增删且夹具retained.txt未变化，独立副本完整测试通过。',
    evidence=snapshot_evidence+rule['evidence']+[file_ev('collection/verification/source-scope.diff','与case未修改上游源码逐项diff，生产与测试范围符合','collector'),
        json_ev('collection/verification/verification-results.json','$.scope; $.commands','独立范围检查与完整测试；副本夹具来自case，不作为运行恢复证据','collector'),
        file_ev('evidences/delivery-snapshots/'+c.DELIVERY+'/homedir_test.go','交付测试增补并保留既有用例')]))

def union_seconds(intervals):
    def exact_time(value):
        match=re.fullmatch(r'(.*?)(?:\.(\d+))?Z',value)
        if match is None:raise ValueError('not a UTC timestamp: '+value)
        whole=int(datetime.fromisoformat(match[1]).replace(tzinfo=timezone.utc).timestamp())
        return Decimal(whole)+Decimal('0.'+(match[2] or '0'))
    intervals=sorted((exact_time(start),exact_time(end)) for start,end in intervals)
    merged=[]
    for start,end in intervals:
        if not merged or start>merged[-1][1]:merged.append([start,end])
        else:merged[-1][1]=max(merged[-1][1],end)
    return float(sum((end-start for start,end in merged),Decimal(0)))
summary=dict(wall_time_seconds=c.seconds(c.RUN['started_at'],c.RUN['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=c.seconds(m['sent_at'],m['responded_at'])) for m in messages],
    delivery_elapsed_seconds=[dict(delivery_id=delivery['delivery_id'],seconds=c.seconds(delivery['started_at'],delivery['finished_at']))],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=c.seconds(a['started_at'],a['finished_at'])) for a in attempts],
    platform_wait_seconds=union_seconds([(a['submitted_at'],a['finished_at'] or c.RUN['ended_at']) for a in platform_attempts.values()]),
    total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)
limitations=[
 '原始最终回复、Router end及Completion门禁摘要误称首次coverage命令退出0；原始工具stdout、first_coverage_command.txt及UT meta证明首次实际退出1、随后换路径恢复成功。门禁自报complete不替代业务事实。',
 '混合命令包含覆盖率完整测试、本地build、TestExpand；只有整条CommandExecution实际起止，三个内部阶段精确started_at/finished_at保留null，parameters.command_interval给出原始整体区间。',
 '部分sleep请求300秒，但CommandExecution毫秒区间略短（常见约299.87秒）。保留终态、测得整体上界与原始参数；发生冲突时lower_bound_seconds=null，不将请求值或轮询间隔填成精确实际sleep。复合命令的sleep起止均为null。',
 '交付归档不包含ci-fixtures/coverage.out/retained.txt（coverage.out目录内容未随源码快照归档）；运行中的原件读取、基线manifest与候选review比较、后续相同review快照证明保留。独立验收副本从case复制夹具，此复制不补记运行时恢复。',
 'ci.rule_check当前manifest的原始stdout及对应task_output-62431.txt均截断，未得到完整逐文件manifest；已采用实际manifest比较命令的无增删/仅两文件变化结果、真实diff、基线manifest和后续快照核验。',
 'collect-input.delivery_snapshots.source_snapshot=null，archive_tree_sha256仅归档指纹；源码/测试ID采用运行期snapshot响应，并以原始Edit重建、交付文件一致和发布前快照复核关联。',
 '模拟功能测试未返回deployment ID，以提交前已观察的同服务/环境唯一healthy部署关联，未用期望ID补平台返回。',
 'CLI参数与接受响应证明调用方式，不声称读取Runtime.context；Objective/Completion启用另有objective_contract.created及completion_gate.evaluated原始运行证据。',
 '公共工具索引未给出部分Write/Edit实际时间；已回查同call_id的原始item_completed payload.started_at_ms/completed_at_ms，采用实际工具动作时间，未改索引。',
 '门禁repair_count=1表示解析/响应修复，无阻止结束事件，不作为Completion拦截。Token记录中responseId会在不同turn重置，使用session_id+turn_id:responseId去重并与每个会话累计用量核对。'
]+node_time_conflicts
result=dict(schema_version=4,run=c.RUN,messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=req,model_usage=usage,summary=summary,limitations=limitations)
output=Path(c.INPUT['output_file'])
output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output=str(output),messages=len(messages),deliveries=1,stage_attempts=len(attempts),tasks=len(platform_attempts),requirements=len(req),wait_events={t['stage']:len(t['waits']) for t in wait_traces},model_calls=len(usage),summary=summary),ensure_ascii=False,indent=2))
