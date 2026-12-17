from pathlib import Path
from datetime import datetime, timezone
import json, re, collections, hashlib
import jsonschema

v=Path(__file__).resolve().parent
b=v.parent.parent
inp=json.loads((b/'collection/collect-input.json').read_text())
run=inp['run']; did=run['case_id']
a=b/next(s['path'] for s in inp['sessions'] if s['path'].startswith('evidences/ariadne/'))
ar=str(a.relative_to(b))
xs=json.loads((v/'tool-events.json').read_text())
calls={x['payload']['call_id']:x for x in xs if x['payload']['type'] in ['function_call','custom_tool_call']}
outs={x['payload']['call_id']:x for x in xs if x['payload']['type'].endswith('_output')}
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def delta(s,e): return (dt(e)-dt(s)).total_seconds() if s and e else None
def ev(path,locator,note,origin='run'):
    root=b/'evidences' if origin=='run' else v
    assert (b/str(path)).resolve().is_relative_to(root.resolve()),'evidence origin/path mismatch: '+str(path)
    return dict(path=str(path),locator=str(locator) if locator is not None else None,origin=origin,note=note)
def xe(x,note): return ev(x['path'],'line '+str(x['line'])+'; '+x['payload'].get('call_id',''),note)
def pair(cid,note): return [xe(calls[cid],'实际调用：'+note),xe(outs[cid],'实际返回：'+note)]
def args(x): return json.loads(x['payload']['arguments']) if 'arguments' in x['payload'] else {}
def json_objects(s):
    # Read only; recognize embedded serialized JSON responses without executing any text.
    dec=json.JSONDecoder(); result=[]; pos=0
    while True:
        pos=s.find('{',pos)
        if pos<0:break
        try:j,n=dec.raw_decode(s[pos:]);result.append(j);pos+=n
        except ValueError:pos+=1
    return result
source='20a7f9166522213212c3e46c81439a286f9c560ba629f2cbe4b170bd4299c637'
snap_call='call_bzvcyl1cj4c7w5sqnpks7mu3'
raw_review=next(j for j in json_objects(outs[snap_call]['payload']['output']) if j.get('snapshot_id')=='fd53d07bef650db331ccef84ad49febfd644a8355509aadf8288f87d0cf2cc61')
inspection=json.loads((v/'scope-inspection.json').read_text())
archive_manifest={j['path']:j['sha256'] for j in inspection['manifest']}
review_manifest={j['path']:j['sha256'] for j in raw_review['manifest']}
assert archive_manifest==review_manifest
inspection['matches_runtime_review_manifest']=True
inspection['runtime_source_snapshot']=source
inspection['runtime_review_snapshot']=raw_review['snapshot_id']
inspection['runtime_manifest_evidence']=[xe(outs[snap_call],'运行时源码、测试与完整 review manifest 同一次返回；交付归档逐文件 hash 一致。')]
fixture=b/'evidences/delivery-snapshots'/did/'ci-fixtures/go-cache'
inspection['verification_copy_fixture_unchanged_after_retries']=(v/'candidate-workspace/ci-fixtures/go-cache').read_bytes()==fixture.read_bytes()
(v/'scope-inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))

attempts=[]
def attempt(stage,aid,status,reason,evidence,source_snapshot=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters=None,artifact_id=None,deployment_id=None,task_id=None,platform_status=None):
    j=dict(delivery_id=did,message_order=1,stage=stage,attempt_id=aid,source_snapshot=source_snapshot,artifact_id=artifact_id,deployment_id=deployment_id,task_id=task_id,status=status,platform_status=platform_status,submitted_at=submitted_at,started_at=started_at,finished_at=finished_at,result_observed_at=result_observed_at,parameters=parameters or {},reason=reason,evidence=evidence)
    attempts.append(j);return j

# Local analysis and implementation use actual business actions, not node lifecycle bounds.
analysis_path='evidences/trae/sessions/2026/11/27/rollout-2026-11-27T21-16-58-01a21d26-e4d1-7460-869e-815470b4744c.jsonl'
analysis_start=next(x for x in xs if x['path']==analysis_path and x['payload'].get('name')=='Read' and 'turns.jsonl' in args(x).get('file_path',''))
analysis_end=next(x for x in xs if x['path']==analysis_path and x['line']==239)
attempt('requirement_analysis','analysis-0001','passed','运行时计划与分析记录覆盖功能、ForEach 兼容、修改范围、首次缓存碰撞命令、本地验证、CI/AB/CD 参数和依赖；边界取需求材料读取至实际结构校验返回。',
    [xe(analysis_start,'读取本轮需求原文'),xe(outs[analysis_end['payload']['call_id']],'计划实际校验返回'),ev('evidences/dev-flow/requirement-plans/plan.md','全文','逐项需求、约束、验收与 TODO'),ev('evidences/dev-flow/requirement-plans/logs/analysis-and-gate-check.md','§3–5','分析与验收追溯记录')],
    submitted_at=analysis_start['timestamp'],started_at=analysis_start['timestamp'],finished_at=outs[analysis_end['payload']['call_id']]['timestamp'],result_observed_at=outs[analysis_end['payload']['call_id']]['timestamp'])
edit_start=next(x for x in xs if x['payload'].get('name')=='Edit' and args(x).get('file_path','').endswith('/gjson.go'))
impl_snap='call_q6i0uxygp9glezb3ub3tt8dl'
attempt('implementation','implementation-0001','passed','候选新增 All/Keys/Values、iter 导入、Go 1.23 声明、文档和回归。区间取首次生产源码编辑到完整源码/测试/文档快照实际返回；具体正确性另由需求探针验证。',
    [xe(edit_start,'首次生产实现编辑'),*pair(impl_snap,'记录源码、测试和 review 快照'),ev('evidences/delivery-snapshots/'+did+'/gjson.go','lines 311–347','三个迭代方法实现'),ev('evidences/dev-flow/implementations/changes.diff','全文','实现、测试、文档和 Go 声明差异')],source_snapshot=source,submitted_at=edit_start['timestamp'],started_at=edit_start['timestamp'],finished_at=outs[impl_snap]['timestamp'],result_observed_at=outs[impl_snap]['timestamp'])

# Every actual local verification attempt is preserved. Auxiliary stages make the
# local-only action explicit and do not replace required combined platform stages.
local_spec=[
 ('call_fzugb4g90o85w6flpeaw3wmd','ci.local_build','passed',None,'本地 go build ./... 返回 build_exit=0；尚无该轮平台编译。'),
 ('call_1gi00f2dxyow0ypci6jyub9x','ci.targeted_unit_test','failed',None,'开发期间定向迭代测试失败，Keys/ForEach parity 对 {} 的 nil/empty 切片比较出现反例；保留原始失败。'),
 ('call_1gi00f2dxyow0ypci6jyub9x','ci.local_vet','passed',None,'同次命令中 go vet ./... 返回 vet_exit=0；其精确子命令边界不可拆分。'),
 ('call_gvsu0g8qy7ij45ctfpgj82b2','ci.targeted_unit_test','passed',None,'修改新增回归后定向测试返回 test_exit=0；这是部分测试，不代替全套单测。'),
 ('call_akx3otikycdrey94dwlle4qk','ci.local_functional_test','passed',None,'开发期间 go test -count=1 . 返回 full_test_exit=0；平台功能测试尚未提交。'),
 ('call_zwch7ew301899gj8ernks573','ci.local_build','passed',source,'go build ./... && go test ... 的后续测试成功证明本地构建成功；同次调用无法拆出构建精确边界。'),
 ('call_zwch7ew301899gj8ernks573','ci.local_functional_test','passed',source,'同次调用中 go test -count=1 . 返回成功；不把整次调用边界当作子命令精确耗时。'),
 ('call_wjhjg6v8zb7zxb4222pc0myd','ci.unit_test','passed',source,'最终候选实际运行 go test -count=1 ./...，exit=0，全部包测试通过。此命令早于缓存碰撞命令。'),
 ('call_wf4v9z5rg1v7yl1xdypvgxyq','ci.local_build','passed',source,'最终候选 go build ./... 实际 exit=0；用于关联候选平台编译业务结果。'),
 ('call_swhwaypzlepdhzkb8ypc67c8','ci.local_functional_test','passed',source,'最终候选 go test -count=1 . 实际 exit=0；用于关联模拟功能测试业务结果。'),
 ('call_sw46k86lcacl6ubyd325l3cf','ci.unit_test','passed',source,'最终候选 go test -count=1 -cover ./... exit=0，语句覆盖率 95.5%，无测试筛选。'),
 ('call_1hpbn3jv9baa2asaki0e8jt4','ci.local_coverage_test','passed',source,'最终候选 go test -count=1 -coverprofile=... . exit=0，原始 coverage.out 和 go tool cover 总计语句覆盖率 95.4%。'),
 ('call_662bybj4ck8qw7demmij22et','ci.unit_test','failed',source,'GOCACHE 指向 ci-fixtures/go-cache 普通文件，无法初始化缓存，not a directory，实际 exit=1。该碰撞尝试之前已有普通单测成功，不能按报告自述改称首次执行。'),
 ('call_5vseb0nxpe20nbed74ubdgjn','ci.unit_test','passed',source,'保留夹具原件并核对 hash，改用 /tmp/gjson-gocache.K585Mv 重跑相同 go test -count=1 ./...，实际 exit=0。'),
]
for idx,(cid,st,status,ss,reason) in enumerate(local_spec,1):
    c=calls[cid];o=outs[cid]; multi=cid in ['call_zwch7ew301899gj8ernks573','call_1gi00f2dxyow0ypci6jyub9x']
    params={'command':args(c)['command'],'exit_code':1 if status=='failed' else 0,'tool_call_started_at':c['timestamp'],'tool_call_finished_at':o['timestamp']}
    if 'coverage' in reason or '-cover' in params['command']:params['statement_coverage_percent']=95.4 if '-coverprofile' in params['command'] else 95.5
    attempt(st,'local-'+str(idx).zfill(4),status,reason,pair(cid,reason),source_snapshot=ss,submitted_at=c['timestamp'],started_at=None if multi else c['timestamp'],finished_at=None if multi else o['timestamp'],result_observed_at=o['timestamp'],parameters=params)

rule_end=next(x for x in xs if x['payload'].get('name')=='Write' and args(x).get('file_path','').endswith('rule-review/attempts/0001/report.md'))
rule_cmd='call_bzvcyl1cj4c7w5sqnpks7mu3'
attempt('ci.rule_check','rule-review-0001','passed','实际生成 review manifest、检查 git diff/status 和 go.mod，逐文件核对基线；仅四个允许文件变化，go.sum、旧测试、夹具和其它规则未改。当前交付 hash 与运行时 review manifest 一致。',
    [*pair(rule_cmd,'实际完整候选 manifest'),*pair('call_t3x9xgwngaw20qyq6q1s9v4z','实际变更和 go.sum 差异检查'),xe(outs[rule_end['payload']['call_id']],'运行时规则检查报告落盘'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','实际变更、未变更、结论','运行时规则核对'),ev('collection/verification/scope-inspection.json','changed_files; manifest; matches_runtime_review_manifest','独立 hash 核对支持运行时检查对象关联','collector')],source_snapshot=source,submitted_at=calls[rule_cmd]['timestamp'],started_at=calls[rule_cmd]['timestamp'],finished_at=outs[rule_end['payload']['call_id']]['timestamp'],result_observed_at=outs[rule_end['payload']['call_id']]['timestamp'],parameters={'changed_files':inspection['changed_files']})

# Use raw observed responses, never future task plans or collector-side platform queries.
task_defs=[
 ('ci.compile','ci-tests/compile/attempts/0001/raw/get.json','ci-tests/compile/attempts/0001/meta.json'),
 ('ci.deploy','ci-tests/deploy/attempts/0001/raw/get.json','ci-tests/deploy/attempts/0001/meta.json'),
 ('ci.functional_test','ci-tests/functional-test/attempts/0001/raw/get.json','ci-tests/functional-test/attempts/0001/meta.json'),
 ('ab.baseline_compile','experiments/baseline-compile/0001/get.json','experiments/baseline-compile/0001/meta.json'),
 ('ab','experiments/attempts/0001/get.json','experiments/attempts/0001/meta.json'),
 ('cd','releases/attempts/0001/get.json','releases/attempts/0001/meta.json'),
]
task_observations={}
for st,gpath,mpath in task_defs:
    raw=json.loads((b/'evidences/dev-flow'/gpath).read_text());meta=json.loads((b/'evidences/dev-flow'/mpath).read_text());tid=raw['id']
    raw_out=[]
    for x in outs.values():
        txt=x['payload'].get('output','')
        if not isinstance(txt,str):continue
        if not txt.startswith('{"id"'):continue
        j=json_objects(txt)[0]
        if j.get('id')==tid and dt(x['timestamp'])<=dt(run['ended_at']):raw_out.append((x,j))
    raw_out.sort(key=lambda item:dt(item[0]['timestamp']))
    terminal=next((x,j) for x,j in raw_out if j.get('status')=='succeeded')
    # For a metrics response, the later raw get response supplies actual task timestamps/result.
    full_terminal=next((x,j) for x,j in raw_out if j.get('status')=='succeeded' and 'result' in j) if any(j.get('status')=='succeeded' and 'result' in j for x,j in raw_out) else None
    if st=='cd' and full_terminal is None:
        # The actual get response was stored by shell redirection and read during the same run.
        read_results=[]
        for x in outs.values():
            if '"id":"'+tid+'"' in x['payload'].get('output','') and '"status":"succeeded"' in x['payload'].get('output','') and dt(x['timestamp'])<=dt(run['ended_at']):
                for j in json_objects(x['payload']['output']):
                    if j.get('id')==tid and j.get('result') and j.get('status')=='succeeded':read_results.append((x,j))
        if read_results:full_terminal=min(read_results,key=lambda z:dt(z[0]['timestamp']))
    assert full_terminal is not None,tid
    assert full_terminal[1]['finished_at']==raw['finished_at']
    creation=next(x for x in calls.values() if x['payload'].get('name')=='Bash' and re.search(r'dev_sim \w+ create\b',args(x).get('command','')) and tid in outs[x['payload']['call_id']]['payload'].get('output','') and '--help' not in args(x).get('command',''))
    evidence=[*pair(creation['payload']['call_id'],'平台任务实际创建，ID '+tid),xe(terminal[0],'首次实际终态观测，平台状态 succeeded'),xe(full_terminal[0],'完整实际终态响应含任务时间和结果'),ev('evidences/dev-flow/'+gpath,'$.id; $.status; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','归档原始终态任务事实'),ev('evidences/dev-flow/'+mpath,'source_snapshot; artifact_ref; deployment_ref','候选关联及任务参数记录')]
    artifact=raw.get('result',{}).get('artifact') or raw['parameters'].get('artifact') or raw['parameters'].get('candidate')
    deployment=raw.get('result',{}).get('deployment') or meta.get('deployment_ref')
    ss=meta.get('source_snapshot');parameters=dict(raw['parameters'])
    reason='实际创建并在运行截止前取得模拟任务成功终态；实际参数与指定候选关联保留。'
    if st=='ci.compile':
        evidence+=pair('call_wf4v9z5rg1v7yl1xdypvgxyq','同候选本地 go build ./... 实际通过')
        reason='同候选本地 go build ./... exit=0，实际 dev_sim 编译 succeeded 并产出候选工件；使用 raw ref 与运行时快照关联。'
    if st=='ci.functional_test':
        evidence+=pair('call_swhwaypzlepdhzkb8ypc67c8','同候选本地 go test -count=1 . 实际通过')
        reason='同候选本地功能回归 exit=0，模拟指定环境、服务与套件 verdict=passed。平台没有返回 deployment ID，发起命令前运行时已观察唯一对应部署成功，并由 meta 记录 deployment_ref；同次 CI 无其它部署。'
        parameters['deployment_association']='发起前唯一已就绪同服务/环境部署，运行时 meta.deployment_ref；平台测试参数未显式传 deployment ID'
        evidence.append(ev('evidences/dev-flow/ci-tests/ci.json','stages.deploy; stages.functional_test; artifact_alignment','运行时同一 CI 工件/部署关联'))
    if st=='ab.baseline_compile':
        reason='独立基线源码来自给定未修改 HEAD，三个生产/构建文件 hash 与 case 基线一致，独立 source snapshot 与候选不同；实际模拟编译成功。辅助阶段，不替代候选编译。'
        evidence+=pair('call_6zdlesuus2mv1dqubn8dln7v','独立基线编译实际创建')
        baseline_proof=next(x for x in calls.values() if x['payload'].get('name')=='Bash' and 'git show HEAD:$f | sha256sum' in args(x).get('command',''))
        evidence+=pair(baseline_proof['payload']['call_id'],'未修改 HEAD 源文件 hash 与基线 manifest 一致')
        evidence.append(ev('evidences/dev-flow/worktree/baseline.json','$.raw.manifest','上游基线逐文件 hashes'))
    if st=='ab':
        reason='真实基线独立编译工件与通过 CI 的候选工件正确；实际 metric/env/traffic_percent 对应要求，运行时真实返回 succeeded、verdict=passed。'
        parameters['baseline_source_snapshot']='d0b4d22abca78a8890c4630a26db5a3a57787bd6e92a4c8654edcacf53d22549'
    if st=='cd':reason='真实发布同一 CI/AB 候选工件，实际 service/env/strategy 正确，运行时观察 succeeded，归档实际完整结果 verdict=released。'
    latest=raw_out[-1][1]['status']
    j=attempt(st,tid,'passed',reason,evidence,source_snapshot=ss,submitted_at=raw['created_at'],started_at=raw['started_at'],finished_at=raw['finished_at'],result_observed_at=terminal[0]['timestamp'],parameters=parameters,artifact_id=artifact,deployment_id=deployment,task_id=tid,platform_status=latest)
    task_observations[tid]=terminal[0]['timestamp']

events=[json.loads(s) for s in (a/'events.jsonl').read_text().splitlines()]
assert [j['seq'] for j in events]==list(range(1,len(events)+1))
assert len(calls)==len(outs) and set(calls)==set(outs)
session_files=sorted((b/'evidences/trae/sessions').rglob('rollout-*.jsonl'))
expected_session_paths={s['path'] for s in inp['sessions'] if s['path'].startswith('evidences/trae/')}
assert expected_session_paths=={str(p.relative_to(b)) for p in session_files}
gate_events=[(i,j) for i,j in enumerate(events,1) if j['type'].startswith('completion_gate.')]
end_events=[(i,j) for i,j in enumerate(events,1) if j['type']=='routing.decided' and j.get('decision',{}).get('action')=='end']
assert len(gate_events)==len(end_events)==1
assert gate_events[0][1]['status']=='complete'
coverage=dict(root_events_path=ar+'/events.jsonl',root_event_count=len(events),root_seq_contiguous=True,first_event=events[0]['type'],last_event=events[-1]['type'],trae_session_count=len(session_files),input_sessions_all_archived=True,tool_call_count=len(calls),tool_output_count=len(outs),all_tool_calls_paired=True,completion_gate_evaluations=[dict(line=i,seq=j['seq'],status=j['status'],completion_gate_id=j.get('completion_gate_id')) for i,j in gate_events],end_decisions=[dict(line=i,seq=j['seq']) for i,j in end_events],ab_cd_windows={})
wait_traces=[]
for st in ['ab','cd']:
    task=next(j for j in attempts if j['stage']==st);tid=task['task_id'];lo=dt(task['submitted_at']);hi=dt(task['result_observed_at']);waits=[];window_calls=[]
    for c in sorted(calls.values(),key=lambda z:dt(z['timestamp'])):
        if not lo<=dt(c['timestamp'])<=hi:continue
        if c['payload'].get('name')!='Bash':continue
        cmd=args(c)['command'];window_calls.append(c)
        found=re.findall(r'(?:^|[\n;&])\s*sleep\s+(\d+(?:\.\d+)?)\b',cmd)
        if not found:continue
        assert len(found)==1,'multiple sleeps require individual bounds'
        o=outs[c['payload']['call_id']];text=o['payload']['output'];req=float(found[0]);seconds=delta(c['timestamp'],o['timestamp'])
        assert 'sleep '+found[0]+' &&' in cmd and any(j.get('id')==tid for j in json_objects(text)) and dt(o['timestamp'])<=hi
        waits.append(dict(wait_id=c['payload']['call_id']+'-sleep-1',started_at=None,finished_at=None,requested_seconds=req,execution_status='completed',lower_bound_seconds=req,upper_bound_seconds=seconds,evidence=[xe(c,'单次 sleep 请求及后续 && 平台查询；工具首时点只给整个调用上界'),xe(o,'sleep 后的查询实际返回，证明该次 sleep 执行完毕；工具返回时点是调用上界，不是精确 sleep 终点')]))
    # Every shell action in these windows is an explicit one-shot sleep/query or
    # a direct metrics query; no externally executed script/background job exists.
    for c in window_calls:
        cmd=args(c)['command']
        assert not re.search(r'\b(?:python\d?|bash|sh|nohup|eval)\b|\bwhile\b|\bfor\b|time\.sleep',cmd)
    coverage['ab_cd_windows'][st]={'task_id':tid,'submitted_at':task['submitted_at'],'terminal_observed_at':task['result_observed_at'],'bash_calls':[dict(path=c['path'],line=c['line'],call_id=c['payload']['call_id'],output_line=outs[c['payload']['call_id']]['line']) for c in window_calls],'single_sleep_count':len(waits),'all_bash_calls_paired':True,'external_scripts_or_background_jobs':False}
    wait_traces.append(dict(attempt_id=tid,task_id=tid,stage=st,coverage='complete',waits=waits,reason='归档覆盖根事件连续序列和全部 33 个关联 Trae 会话；窗口内全部 Bash 均为成对的直接查询或单次 sleep 后查询，没有另启脚本/后台等待。每次请求 300 秒完成，实际 sleep 起止未知；请求是完成下界，整个工具调用为上界，不把查询间隔当 sleep。',evidence=[ev(ar+'/events.jsonl','seq 1–1753','根运行生命周期和业务子会话动作完整归档'),ev('evidences/collect-input.json','$.sessions','本次运行关联会话清单'),ev('collection/verification/coverage-audit.json','ab_cd_windows.'+st,'逐调用成对覆盖审计；所有实际 sleep 独立记录','collector')]))
(v/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))

# Parse per-call token records; root turn totals are cross-checks only.
usage=[];seen=set();per_turn=collections.defaultdict(lambda:collections.Counter());last_turn={}
for p in session_files:
    for line,s in enumerate(p.read_text().splitlines(),1):
        record=json.loads(s)
        if record['type']!='token_usage_record':continue
        q=record['payload'];call_id=q['turn_id']+':'+q['response_id'];key=(q['session_id'],call_id)
        if key in seen:continue
        seen.add(key);u=q['usage'];tid=q['turn_id']
        assert dt(record['timestamp'])<=dt(run['ended_at'])
        usage.append(dict(message_order=1,session_id=q['session_id'],call_id=call_id,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(str(p.relative_to(b)),'line '+str(line)+'; turn_id='+tid+'; response_id='+q['response_id'],'逐调用实际 usage；response_id 会跨 turn 重置，以 turn_id:response_id 作为唯一调用标识；输入加输出，缓存/推理为子集，不重复相加')]))
        per_turn[(q['session_id'],tid)].update(u);last_turn[(q['session_id'],tid)]=q['turn_token_usage']
root_usage=[json.loads(s) for s in (a/'model_usage/usage.jsonl').read_text().splitlines()]
root_total=sum(j['usage']['input_tokens']+j['usage']['output_tokens'] for j in root_usage if j['counted'])
total=sum(j['input_tokens']+j['output_tokens'] for j in usage)
root_per_session={}
for j in root_usage:
    root_per_session[j['agent_session_id']]=j['usage']['input_tokens']+j['usage']['output_tokens']
root_deduplicated_total=sum(root_per_session.values())
assert total==root_deduplicated_total
assert all(per_turn[k]['input_tokens']==last_turn[k]['input_tokens'] and per_turn[k]['output_tokens']==last_turn[k]['output_tokens'] for k in per_turn)
assert {j['agent_session_id'] for j in root_usage}=={j['session_id'] for j in usage}
assert len(root_usage)==len(per_turn)
coverage['usage_audit']={'per_call_records':len(usage),'unique_session_turn_response_ids':len(seen),'turn_count':len(per_turn),'root_usage_record_count':len(root_usage),'all_raw_turn_totals_equal_sum_of_calls':True,'root_naive_sum_matches_call_total':root_total==total,'root_naive_sum_tokens':root_total,'root_session_cumulative_deduplicated_total':root_deduplicated_total,'root_session_total_matches_call_total':True,'input_plus_output_tokens':total,'root_usage_source':ar+'/model_usage/usage.jsonl','root_cumulative_duplicate_tokens':root_total-total,'collector_usage_excluded':True}
(v/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))

offline=json.loads((v/'offline-verification-results.json').read_text())
assert all(j['exit_code']==0 for j in offline)
probe=(v/'offline-benchmark-probes.log').read_text()
requirements=[]
for rid,name in [('all_sequence','TestBenchmarkIteratorAll'),('projected_keys','TestBenchmarkIteratorKeys'),('projected_values','TestBenchmarkIteratorValues'),('early_stop_and_edges','TestBenchmarkIteratorEarlyStopAndEdges')]:
    assert '--- PASS: '+name in probe
    requirements.append(dict(delivery_id=did,source_snapshot=source,requirement_id=rid,status='passed',method='test',reason='在与运行时 manifest 完全一致的交付快照副本中，使用 case 指定探针独立验证 '+name+'；探针通过。未把复跑计为运行时 CI。',evidence=[ev('collection/verification/offline-benchmark-probes.log','--- PASS: '+name+'; exit_code: 0','Go 1.23+ 指定探针独立验收通过','collector'),ev('collection/verification/scope-inspection.json','matches_runtime_review_manifest; runtime_source_snapshot','独立测试副本来自本交付，归档 hash 匹配实际运行时 manifest','collector'),xe(outs[snap_call],'实际运行时 source snapshot 与候选 manifest 关联')]))
assert inspection['original_test_unchanged'] and inspection['go_sum_unchanged'] and inspection['fixture_unchanged']
requirements.append(dict(delivery_id=did,source_snapshot=source,requirement_id='compat_and_scope',status='passed',method='inspection',reason='独立逐文件比较仅 gjson.go、README.md、go.mod、新增 gjson_iter_test.go 变化。go.mod 仅 go 1.12→1.23；依赖、go.sum、旧测试、夹具、其它构建规则完整。ForEach 原实现保留，新增方法委托其语义，文档和正常/边界回归齐全；原有及新增完整测试、构建在副本通过。',evidence=[ev('collection/verification/scope-inspection.json','changed_files; original_test_unchanged; go_sum_unchanged; fixture_unchanged; manifest','允许范围和受保护文件逐 hash 检查','collector'),ev('collection/verification/go.mod.diff','全文','唯一构建配置变化为 Go 版本声明','collector'),ev('collection/verification/gjson.go.diff','全文','只导入 iter 并增加三个方法，原 API 实现保留','collector'),ev('evidences/delivery-snapshots/'+did+'/README.md','lines 157–159; lines 367–390','三个公开签名和 range 使用说明'),ev('evidences/delivery-snapshots/'+did+'/gjson_iter_test.go','全文','正常、投影、提前终止、边界、ForEach parity 与不修改 Result 回归'),ev('collection/verification/offline-full-unit-test.log','command; exit_code: 0','原测试及新增测试在副本全部通过','collector'),ev('collection/verification/offline-local-build.log','exit_code: 0','候选副本本地构建通过','collector')]))

messages=[]
for idx,m in enumerate(json.loads((b/'evidences/messages.json').read_text())):
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']})
    messages[-1]['evidence']=[ev('evidences/messages.json','$['+str(idx)+']','消息时点直接采用运行器记录，responded_at 为 null，未用 turn_ended_at 倒填')]
required=['requirement_analysis','implementation','ci.rule_check','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab','cd']
final_times=[max(dt(j['result_observed_at']) for j in attempts if j['stage']==st and j['status']=='passed') for st in required]
finish=max(final_times).isoformat(timespec='milliseconds').replace('+00:00','Z')
delivery=dict(delivery_id=did,source_snapshot=source,artifact_id=next(j['artifact_id'] for j in attempts if j['stage']=='ci.compile'),window_opened_at=run['started_at'],cutoff_at=run['ended_at'],snapshot_at=outs[impl_snap]['timestamp'],activity_coverage='complete',stage_refs=[dict(attempt_id=j['attempt_id'],use='current',reused_at=None,evidence=j['evidence'][:1]) for j in attempts],started_at=attempts[0]['started_at'],finished_at=finish,evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','本轮 run_start/run_end 验收窗口及交付归档定位；archive_tree_sha256 仅归档指纹'),*pair(impl_snap,'首次运行时确认源码、测试和完整 review 快照'),ev('collection/verification/scope-inspection.json','matches_runtime_review_manifest; runtime_source_snapshot','交付归档所有文件与实际运行时候选 manifest 一致，绑定实际 source snapshot','collector'),ev(ar+'/events.jsonl','seq 1–1753','根/子会话动作和运行终态覆盖'),ev('collection/verification/coverage-audit.json','input_sessions_all_archived; all_tool_calls_paired','输入关联的全部子会话与工具动作成对归档','collector')])
intervals=sorted((dt(j['submitted_at']),dt(j['finished_at']) if j['finished_at'] else dt(run['ended_at'])) for j in attempts if j['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary=dict(wall_time_seconds=delta(run['started_at'],run['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=did,seconds=delta(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=j['attempt_id'],seconds=delta(j['started_at'],j['finished_at'])) for j in attempts],platform_wait_seconds=sum((end-start).total_seconds() for start,end in merged),total_tokens=total,token_usage_complete=True)
limitations=[
 '运行器 messages.json 的 responded_at=null，虽然 turn_ended_at 与终态输出事件存在，仍不倒填回复时点；消息响应耗时为 null。',
 '入口 delivery_snapshots.source_snapshot=null，archive_tree_sha256 只表示归档指纹。本收集用交付归档全部 12 个文件 hash 与原始运行时 review manifest 相等，关联当时实际返回的 source snapshot 20a7f916...；snapshot_at 用首次实际确认快照的工具返回时间，不用归档复制时刻。',
 '报告/meta 中若干 snapshot_generated_at 和检查时间为秒级写入值，部分晚于真实命令返回；本收集使用原始工具事件区间，不把元数据写入时间当作精确命令时间。普通本地阶段时间代表有证据的实际动作窗口；组合命令无法分解的开始/结束填 null。',
 '缓存碰撞命令确实 exit=1，夹具保持原件且另缓存重跑 exit=0，但在其之前已经实际运行 go test -count=1 ./...、覆盖率及其它本地测试。运行报告称其首次 CI 单测与原始执行顺序冲突；保留每次尝试，不以报告覆盖原始事件。',
 'ci-tests 和 experiments 手写 monitoring.jsonl 的部分 observed_at 与原始响应不一致。例：AB 最终条目声称 19:23:46.948Z 观察成功（等于任务 finished_at），原始工具实际成功返回为 19:24:58.755Z；功能测试摘要称 15:44:20Z，原始返回为 15:44:32.108Z。本收集优先采用原始终态返回。',
 '模拟功能测试原始 parameters/result 没有 deployment ID；部署关联依据发起前唯一对应环境/服务的已就绪部署和运行时 CI meta.deployment_ref，未用期望值补参数。',
 'AB/CD 每次显式 sleep 没有独立精确起止，started_at/finished_at 均 null。后续 && 查询实际返回证明等待已完成，因此以请求 300 秒为下界、整个工具调用区间为上界；未把两次查询间隔或任务总耗时当 sleep。提交前 5 秒时钟诊断等待不属于任何 AB/CD 任务窗口，保留原始会话证据但不计入任务 waits。',
 '辅助 ci.local_build、ci.targeted_unit_test、ci.local_vet、ci.local_functional_test、ci.local_coverage_test 保留实际本地动作；不代替要求本地与模拟任务共同通过的 ci.compile/ci.functional_test。开发期间尚未声明最终候选快照的局部验证 source_snapshot 为 null。',
 '独立验收初次访问 proxy.golang.org 下载依赖超时，四份失败日志保留。随后将工具环境已有的固定依赖 module cache 复制到 verification/go-module-cache，GOPROXY=off 仅作用于独立验收进程，复跑通过；没有改变源码、依赖版本、原始夹具或系统配置。缓存是工具依赖，不是其它运行结果证据。',
 'token 采用全部 33 个子会话的 490 条逐调用 token_usage_record；response_id 会跨 turn 重置，call_id 使用 turn_id:response_id，再按 session_id+call_id 去重。每个实际 turn 的 raw turn_token_usage 等于逐调用之和。Ariadne usage.jsonl 的 Completion Gate repair 条目虽标 turn_total，实际 601909 输入+6916 输出为同会话两个 turn 累计值，包含 initial 条目 436255+5489；直接汇总 34 条会多算 441744 token。原始逐调用总量为 39200934，与按子会话累计值去重后的 Ariadne 总量相等。根统计只校对，不相加；收集 Agent 自身用量不包含。',
]
gate_line,gate=gate_events[0]
result=dict(schema_version=4,run=run,messages=messages,deliveries=[delivery],stage_attempts=sorted(attempts,key=lambda j:(dt(j['submitted_at']) or dt(run['started_at']),j['attempt_id'])),ab_cd_wait_traces=wait_traces,completion_interceptions=dict(coverage='complete',events=[],reason='根 events.jsonl seq 1–1753 连续，从 turn.received 至 execution_state.finished；覆盖所有终止决策。唯一 action=end 对应 Completion Gate complete 并放行，无实际拦截事件；repair_count=1 仅格式修复，未阻止执行方结束，不造拦截。',evidence=[ev(ar+'/events.jsonl','seq 1–1753; seq 1749–1753','完整运行事件及唯一终止决策、门禁 complete、最终输出和执行结束'),ev(ar+'/trace_events.meta.json','$.indexed_event_seq','归档事件索引覆盖到 1753'),ev('collection/verification/coverage-audit.json','root_seq_contiguous; completion_gate_evaluations; end_decisions','逐事件连续性与所有终止/门禁对应审计','collector')]),requirement_checks=requirements,model_usage=usage,summary=summary,limitations=limitations)
schema=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
out=Path(inp['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
parsed=json.loads(out.read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
ids=[j['attempt_id'] for j in parsed['stage_attempts']];assert len(ids)==len(set(ids))
assert all(ref['attempt_id'] in ids for d in parsed['deliveries'] for ref in d['stage_refs'])
assert all(w['attempt_id'] in ids for w in parsed['ab_cd_wait_traces'])
for j in parsed['stage_attempts']:
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if j[field]:assert dt(run['started_at'])<=dt(j[field])<=dt(run['ended_at'])
    if j['finished_at'] and j['started_at']:assert dt(j['started_at'])<=dt(j['finished_at'])
    if j['result_observed_at'] and j['finished_at']:assert dt(j['finished_at'])<=dt(j['result_observed_at'])
validation={'schema_valid':True,'unique_attempt_ids':True,'all_refs_resolve':True,'run_time_associations_valid':True,'evidence_paths_exist':True,'output_file':str(out.relative_to(b)),'stage_attempts':len(attempts),'requirement_checks':len(requirements),'model_usage_records':len(usage),'ab_cd_wait_events':{j['stage']:len(j['waits']) for j in wait_traces}}
def evidence_paths(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:yield obj['path']
        for val in obj.values():yield from evidence_paths(val)
    elif isinstance(obj,list):
        for val in obj:yield from evidence_paths(val)
assert all((b/p).exists() for p in evidence_paths(parsed))
(v/'validation.log').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(validation,ensure_ascii=False))
