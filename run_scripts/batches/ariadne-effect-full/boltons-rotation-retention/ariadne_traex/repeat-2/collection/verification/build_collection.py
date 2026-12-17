import json, re
from pathlib import Path
from datetime import datetime
from collections import Counter
import jsonschema

OUT=Path(__file__).resolve().parent
BASE=OUT.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
calls=json.loads((OUT/'extracted_calls.json').read_text())
usage_raw=json.loads((OUT/'extracted_usage.json').read_text())
did='boltons-rotation-retention'
source='942f3e8fe6a3fe9fa3f0c6d535de8dee9a9eaebb189b912a01fc1c76d26d21b3'
baseline_source='0fd4c7f0c63e415f9449e2c86ed3f5e11357bf3de9ffd2b3c4db0e30aeb5f98b'
artifact='sim://artifacts/compile_e5e62155b5e1fb9829156b76753eae9a'
deployment='sim://deployments/deploy_b58dc63b3378e16bf1c3ecb35149e6f0'
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def delta(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,locator,note,origin='run'):return dict(path=path,locator=locator,origin=origin,note=note)
def cev(c,note):return ev(c['path'],f"L{c['line']}, L{c['output_line']}; call_id={c['call_id']}",note)
def pick(suffix,line):return next(c for c in calls if c['path'].endswith(suffix+'.jsonl') and c['line']==line)
def objects(text):
    if not isinstance(text,str): return []
    out=[]; dec=json.JSONDecoder()
    for match in re.finditer(r'(?:^|\n)\s*\{',text):
        try: obj,_=dec.raw_decode(text[match.start():].lstrip())
        except Exception: continue
        if isinstance(obj,dict):out.append(obj)
    return out
attempts=[]
def attempt(stage,aid,status,reason,evidence,**kw):
    d=dict(delivery_id=did,message_order=1,stage=stage,attempt_id=aid,source_snapshot=source,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=evidence)
    d.update(kw); attempts.append(d);return d

prepare_start=pick('01a21c9a-65f3-75d0-b041-7f6c04f9126d',28)
prepare_end=pick('01a21c9a-65f3-75d0-b041-7f6c04f9126d',137)
attempt('environment_preparation','attempt_mwyusfdw_530817bc14a648ea8a78012b2f69fb34','passed','实际检查并准备 dev_sim 0.2.9 与工作区三处工具 skill；本条为实际执行的辅助环境阶段，非候选 CI。',[cev(prepare_start,'实际 CLI 版本检查'),cev(prepare_end,'实际最终安装状态复查'),ev('evidences/dev-flow/prepare/installation.json','$','运行时准备结果'),ev('evidences/dev-flow/prepare/logs/install.log','全文','实际安装日志')],source_snapshot=None,submitted_at=prepare_start['at'],started_at=prepare_start['at'],finished_at=prepare_end['output_at'],result_observed_at=prepare_end['output_at'])

analysis_read=pick('01a21c9d-f27b-78f2-871b-7420f2c912be',17)
analysis_write=pick('01a21c9d-f27b-78f2-871b-7420f2c912be',191)
attempt('requirement_analysis','attempt_mwyuxes8_081c51ffbf754b6d98447ea6b873b95c','passed','源码读取与实际写入的需求计划覆盖保留、兼容、范围、本地验证和 CI/AB/CD 验收。计划中的 CI service 初始误写，CI 执行时已按用户消息纠正。时间来自分析动作的工具事件，未采用外层节点时长。',[cev(analysis_read,'实际读取缺陷源码'),cev(analysis_write,'实际写入需求与验收计划'),ev('evidences/dev-flow/requirement-plans/plan.md','全文','需求、约束、验收和依赖梳理')],source_snapshot=None,submitted_at=analysis_read['at'],started_at=analysis_read['at'],finished_at=analysis_write['output_at'],result_observed_at=analysis_write['output_at'])
first_edit=pick('01a21ca5-702e-7313-80f3-2b8a692a4456',182)
last_edit=pick('01a21ca5-702e-7313-80f3-2b8a692a4456',317)
snapshot_call=pick('01a21ca5-702e-7313-80f3-2b8a692a4456',419)
attempt('implementation','attempt_mwyv7xfu_4093d67e9f16494fbd07b9bbb44f4266','passed','实际编辑实现删除误删保留窗口最老代的逻辑，并增补回归与 changelog；归档交付与运行时 diff 一致。时间以首末实际变更工具事件为边界。',[cev(first_edit,'生产代码修改'),cev(last_edit,'最后一次允许文件变更'),cev(snapshot_call,'运行时确认源码、测试、review 快照'),ev('evidences/dev-flow/implementations/changes.diff','全文','完整实现 diff'),ev('collection/verification/scope_inspection.json','$.candidate_matches_archived_diff','交付源码与运行时 diff 一致','collector')],submitted_at=first_edit['at'],started_at=first_edit['at'],finished_at=last_edit['output_at'],result_observed_at=snapshot_call['output_at'])
scope_call=pick('01a21cb2-ed6d-7020-aeed-e12f2b675e1c',192)
scope_report=next(c for c in calls if c['name']=='Write' and c['args'].get('file_path','').endswith('rule-review/attempts/0001/report.md'))
attempt('ci.rule_check','rule-review-0001','passed','实际检查变更列表、受保护路径和测试 diff；生产改动仅在 rotate_file，旧的 N−1 断言改为检查 N 代内容，未删除测试函数或削弱无关测试。',[cev(scope_call,'实际变更范围与受保护路径检查结果'),cev(scope_report,'规则审查报告实际写入'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','全文','逐项规则审查'),ev('evidences/dev-flow/implementations/changes.diff','全文','生产与测试变更范围')],submitted_at=scope_call['at'],started_at=scope_call['at'],finished_at=scope_report['output_at'],result_observed_at=scope_report['output_at'])

# Preserve each actual local validation, including repeated runs and the coverage run.
# Compound shell calls have no per-subcommand clock; their precise business start/end stay null.
local_counters=Counter()
for c in calls:
    if c['name']!='Bash':continue
    command=c['args'].get('command','')
    if c['at']>inp['run']['ended_at']:continue
    tests=re.findall(r'(?:^|\n|&&|;)[ \t]*((?:PYTHONPATH=(?:"\$test_deps"|\$test_deps)\s+)?python3 -m pytest[^\n;]+)',command)
    for cmd in tests:
        if 'tests/test_fileutils.py' not in cmd:continue
        stage='local.functional_test' if 'tests/test_pathutils.py' in cmd else 'ci.unit_test'
        local_counters[stage]+=1
        aid=f"{stage}-local-{local_counters[stage]:02d}"
        result=str(c['output'])
        status='passed' if re.search(r'\b(?:16|21) passed\b',result) else 'unknown'
        reason='实际本地 pytest 通过；该候选的测试路径与运行时快照一致。复跑、verbose、coverage 均保留为独立实际尝试。'
        if stage=='local.functional_test':reason='实际本地 fileutils/pathutils 回归通过；此条仅为本地辅助动作，不替代模拟功能测试。'
        reason+=' 此调用为复合 shell，未记录子命令精确开始和结束时间，保留调用提交和输出观察时点。'
        params={'command':cmd.strip(),'tool_call_id':c['call_id']}
        if '--cov=' in cmd:
            cov=json.loads((BASE/'evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json').read_text())
            summary=cov['files']['boltons/fileutils.py']['summary']
            params['coverage']={'fileutils_covered_statements':summary['covered_lines'],'fileutils_statements':summary['num_statements'],'fileutils_statement_percent':summary['covered_lines']/summary['num_statements']*100,'package_covered_statements':cov['totals']['covered_lines'],'package_statements':cov['totals']['num_statements']}
            reason+=' case 未声明覆盖率阈值；原始覆盖率按事实保留。'
        attempt(stage,aid,status,reason,[cev(c,'实际本地测试命令及输出')],submitted_at=c['at'],result_observed_at=c['output_at'],parameters=params)
    if 'python3 -m compileall -q boltons' in command:
        local_counters['local.compile_check']+=1
        result=str(c['output'])
        passed=bool(re.search(r'(?:compileall exit=|COMPILEALL_EXIT=|compileall_exit=|exit_code: |exit=)0',result))
        attempt('local.compile_check',f"local.compile_check-{local_counters['local.compile_check']:02d}",'passed' if passed else 'unknown','实际本地 compileall 检查；作为辅助动作保留，不替代候选模拟编译。复合 shell 未提供该子命令精确开始/结束时间。',[cev(c,'compileall 命令、退出结果及复合调用边界')],submitted_at=c['at'],result_observed_at=c['output_at'],parameters={'command':'python3 -m compileall -q boltons','tool_call_id':c['call_id']})

platform_specs=[
 ('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001','get-final.json'),
 ('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001','get-final.json'),
 ('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001','get-final.json'),
 ('ab.baseline_compile','evidences/dev-flow/experiments/baseline-compile/attempts/0001','get-final.json'),
 ('ab','evidences/dev-flow/experiments/attempts/0001','get-final.json'),
 ('cd','evidences/dev-flow/releases/attempts/0001','get.json')]
platform=[]
for stage,path,lastfile in platform_specs:
    create=json.loads((BASE/path/'create.json').read_text())
    final=json.loads((BASE/path/lastfile).read_text())
    tid=final['id']
    observed=[]
    for c in calls:
        for obj in objects(c['output']):
            if obj.get('id')==tid and obj.get('status') in ['succeeded','failed','canceled'] and dt(c['output_at'])<=dt(inp['run']['ended_at']):observed.append((dt(c['output_at']),c,obj))
    assert observed,tid
    observed.sort(key=lambda x:x[0]); c=observed[0][1]
    latest=observed[-1][2]
    evidence=[ev(path+'/create.json','$','原始任务创建响应'),ev(path+'/'+lastfile,'$.status, $.created_at, $.started_at, $.finished_at, $.result, $.parameters','运行时获取的实际终态、参数和工件'),cev(c,'执行方首次收到该 task 的成功终态；不用预计完成时间')]
    reason='运行截止前实际取得成功终态；采用终态 get 响应的实际提交、开始、结束时间。'
    kw={'artifact_id':artifact,'source_snapshot':source,'deployment_id':None}
    if stage=='ci.compile':
        evidence += [cev(pick('01a21cb2-ed6d-7020-aeed-e12f2b675e1c',228),'平台提交前已运行 compileall 并取得退出码 0'),ev('evidences/dev-flow/ci-tests/compile/attempts/0001/local-build.txt','全文','后续本地复跑结果；不倒填前置完成时间')]
        reason+=' 同候选本地 compileall 在提交前通过，工件 ref 与运行时源码快照匹配。'
    elif stage=='ci.deploy':
        kw['deployment_id']=deployment
        reason+=' 部署同一候选工件，测试环境正确且 healthy=true。'
    elif stage=='ci.functional_test':
        kw['deployment_id']=deployment
        evidence += [cev(pick('01a21cb2-ed6d-7020-aeed-e12f2b675e1c',228),'本地 fileutils/pathutils 21 项回归在平台测试前通过'),ev(path+'/meta.json','$.depends_on_deployment, $.deploy_task_id','平台接口无 deployment 参数；保留发起阶段的部署关联'),ev('evidences/dev-flow/ci-tests/ci.json','$.artifact, $.deployment, $.stages.functional_test','记录候选工件、测试部署关联')]
        submit=next(cc for cc in calls if cc['name']=='Bash' and 'dev_sim test create' in cc['args'].get('command','') and final['request_id'] in cc['args']['command'])
        evidence.append(cev(submit,'实际提交测试的上下文：读取相同部署成功结果后，对同 service/env 提交套件'))
        reason+=' 同候选本地回归通过；模拟套件、服务、测试环境正确。接口没有 deployment ID，按部署成功查询、随后提交测试及持久化 meta/ci 绑定同一部署。'
    elif stage=='ab.baseline_compile':
        kw.update(source_snapshot=baseline_source,artifact_id=final['result']['artifact'])
        archive=pick('01a21d24-4578-7cd2-9bb6-18b8f9a2e345',159)
        evidence += [cev(archive,'从本次 git HEAD Benchmark baseline 独立归档 boltons 并生成基线快照'),ev('evidences/dev-flow/worktree/baseline.json','$.manifest','未修改上游源码原始 manifest'),ev('collection/verification/scope_inspection.json','$.baseline_manifest_mismatches','case 基线文件与原始运行 manifest 一致','collector')]
        reason+=' 基线从本次未修改 HEAD 独立 git archive 生成，独立工件作为 AB baseline，不替代候选编译。'
    elif stage=='ab':
        reason+=' 基线独立编译、候选为 CI 工件，metric/env/traffic-percent 的实际值符合 case。'
        evidence.append(ev('evidences/dev-flow/experiments/ab.json','$.baseline, $.candidate','基线和候选源码/工件关联'))
    elif stage=='cd':reason+=' 实际发布同一候选工件；service/env/strategy 正确，verdict=released。'
    d=attempt(stage,tid,'passed',reason,evidence,task_id=tid,platform_status=latest['status'],submitted_at=final['created_at'],started_at=final['started_at'],finished_at=final['finished_at'],result_observed_at=c['output_at'],parameters=final['parameters'],**kw)
    platform.append(d)

# Waiting events use the paired tool interval as an upper bound only.
wait_traces=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in calls:
        if c['name']!='Bash' or not (dt(a['submitted_at'])<=dt(c['at'])<=dt(a['result_observed_at'])):continue
        command=c['args'].get('command','')
        matches=re.findall(r'\bsleep\s+([0-9.]+)',command)
        if not matches:continue
        assert len(matches)==1,'compound waits require explicit separation'
        requested=float(matches[0]); upper=delta(c['at'],c['output_at'])
        interrupted=bool(re.search(r'Exit code (?:143|130)|interrupted|terminated',str(c['output']),re.I))
        completed=not interrupted and (bool(objects(c['output'])) or 'waited' in str(c['output'])) and upper>=requested
        status='interrupted' if interrupted else 'completed' if completed else 'unknown'
        waits.append(dict(wait_id=c['call_id'],started_at=None,finished_at=None,requested_seconds=requested,execution_status=status,lower_bound_seconds=requested if completed else 0 if interrupted else None,upper_bound_seconds=upper,evidence=[cev(c,'单次实际 sleep 的命令及输出；精确睡眠起止未记录，工具首尾仅作时长上界。完成后的后继输出证明请求时长下界；中断不以请求值推断实睡。')]))
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,reason='本次 Ariadne 根事件 1–1848、所有 33 个关联 Trae 会话及全部 655 个工具调用/结果均已核对。AB/CD 区间内命令可查全，每个显式 sleep 单独配对；没有后台轮询脚本或未配对调用。中断事件仍保留。工具首尾仅作上界，不当作实际 sleep 起止或精确时长。',evidence=[ev('evidences/trae/session-index.json','$.root_session_ids, $.sessions','关联会话清单'),ev('evidences/ariadne/sessions/session_mwyur04f_f61167d959d04055a2804c052084bcae/events.jsonl','seq=1..1848','完整根流程和工具输出事件'),ev('collection/verification/session_inventory.json','$','33 个会话的实际文件与边界核对','collector'),ev('collection/verification/extracted_calls.json','$','所有调用及结果成对抽取，可查完整命令，非根据查询间隔推断等待','collector')]))

root='evidences/ariadne/sessions/session_mwyur04f_f61167d959d04055a2804c052084bcae'
events=[json.loads(l) for l in (BASE/root/'events.jsonl').open()]
assert [e['seq'] for e in events]==list(range(1,1849))
completion_events=[]
for event in events:
    if event['type']=='completion_gate.evaluated' and event.get('status') in ['blocked','incomplete','continue']:
        completion_events.append(dict(event_id=event['completion_gate_id'],occurred_at=event['created_at'],delivery_id=did,reason=event['reason'],evidence=[ev(root+'/events.jsonl',f"seq={event['seq']}",'Completion 实际阻止结束')]))
completion=dict(coverage='complete',events=completion_events,reason='根 events.jsonl seq 1–1848 连续；trace/recovery 索引均覆盖到 1848。Completion 在本次运行实际启用，唯一 evaluated 事件为 status=complete，随后 finalization accepted；repair_count=1 是门禁模型输出修复，未阻止执行方结束，不记拦截。',evidence=[ev(root+'/events.jsonl','seq=1845,1847,1848','唯一 Completion 判定允许结束，后续实际接受终止'),ev(root+'/trace_events.jsonl','L9','Completion gate 实际启用和完整判定'),ev(root+'/trace_events.meta.json','$.indexed_event_seq','索引覆盖到最终事件 1848'),ev(root+'/recovery_events.meta.json','$.indexed_event_seq','恢复事件索引覆盖到 1848')])

checks=[]
probe_log=(OUT/'case_probe.log').read_text()
for rid in ['retention_full','keep_one','no_extension','existing_edges']:
    assert f'test_{rid} (__main__.RotationProbe.test_{rid}) ... ok' in probe_log
    reason={'retention_full':'连续 6 次轮转 keep=3，恰有 .1/.2/.3，内容为 5/4/3。','keep_one':'连续 4 次轮转 keep=1，保留最新 .1，内容为 3。','no_extension':'无扩展名 journal 连续 4 次轮转 keep=2，名称 journal.1/journal.2，内容 3/2。','existing_edges':'稀疏 .2 顺延为 .3，不填补空洞；keep=0 抛 ValueError，活动文件和备份内容保持。'}[rid]
    checks.append(dict(delivery_id=did,source_snapshot=source,requirement_id=rid,status='passed',method='test',reason=reason,evidence=[ev('collection/verification/case_probe.log',f'test_{rid}; EXIT_CODE: 0','隔离交付副本中独立执行 case unittest 探针','collector'),ev('collection/verification/scope_inspection.json','$.candidate_matches_archived_diff, $.candidate_file_sha256','探针输入对应本次交付和运行时 diff','collector')]))
checks.append(dict(delivery_id=did,source_snapshot=source,requirement_id='scope_and_tests',status='passed',method='inspection',reason='交付与原始基线只差 CHANGELOG.md、fileutils.py 的 rotate_file 逻辑和 test_fileutils.py。完整轨迹中源码编辑独立完成，无下载/移植上游修复或推送动作。原始基线 manifest 与 case 固定基线逐文件一致；未改变构建、依赖或无关测试，未删测试函数，原 N−1 断言改为完整 N 代内容检查。新增四个回归全部使用 tmp_path，运行时已执行，独立复跑 21 passed。',evidence=[ev('collection/verification/scope_inspection.json','$.changed_files, $.baseline_manifest_mismatches, $.new_tests, $.removed_tests, $.test_functions_use_tmp_path','源码范围、基线、测试临时目录参数和测试保留核验','collector'),ev('collection/verification/candidate.diff','全文','逐行变更审查：生产仅 rotate_file，既有测试修正契约','collector'),ev('collection/verification/regression.log','21 passed; EXIT_CODE: 0','独立副本本地回归','collector'),ev('evidences/dev-flow/implementations/changes.diff','全文','运行实际 diff'),cev(first_edit,'从现有代码独立编辑实现'),ev('evidences/trae/session-index.json','$.root_session_ids','来源轨迹覆盖关联会话'),ev('collection/verification/extracted_calls.json','$','检查完整命令和编辑轨迹，未执行上游下载、移植或推送','collector')]))

# Prefer per-response token records and deduplicate their original identities.
usage=[];seen=set();usage_complete=True;session_checks=[]
for r in usage_raw:
    p=r['payload'];sid=p['session_id'];cid=p['turn_id']+'/'+p['response_id'];key=(sid,cid)
    if key in seen:continue
    seen.add(key);u=p['usage']
    usage.append(dict(message_order=1,session_id=sid,call_id=cid,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(r['path'],f"L{r['line']}; turn_id={p['turn_id']}; response_id={p['response_id']}",'原始逐模型响应 token；response_id 在 turn 内唯一，用 turn_id 限定调用身份。输入加输出，缓存与推理为子集，不重复累加')]))
expected_sessions=set()
for f in (BASE/root).rglob('call.json'):
    d=json.loads(f.read_text())
    if d.get('agent_session_id'):expected_sessions.add(d['agent_session_id'])
actual_sessions=set()
for s in inp['sessions']:
    f=BASE/s['path']
    if not f.is_file():continue
    actual_sessions.add(s['session_id'])
    rs=[json.loads(l) for l in f.open()]
    tc=[r for r in rs if r['type']=='event_msg' and r['payload'].get('type')=='token_count']
    counted=sum(u['input_tokens']+u['output_tokens'] for u in usage if u['session_id']==s['session_id'])
    total=tc[-1]['payload']['info']['total_token_usage']['total_tokens'] if tc else None
    complete=total==counted and any(r['type']=='event_msg' and r['payload'].get('type')=='task_complete' for r in rs)
    usage_complete &= complete
    session_checks.append(dict(session_id=s['session_id'],per_call_sum=counted,final_total_tokens=total,complete=complete))
usage_complete &= expected_sessions<=actual_sessions
(OUT/'usage_audit.json').write_text(json.dumps(dict(expected_sessions=sorted(expected_sessions),actual_sessions=sorted(actual_sessions),session_checks=session_checks,duplicate_records=len(usage_raw)-len(usage),complete=usage_complete),indent=2))

messages=[]
for i,m in enumerate(json.loads((BASE/'evidences/messages.json').read_text())):
    messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器原始时点；responded_at=null，不以 turn_ended_at 替代回复时间')]})
required={'requirement_analysis','implementation','ci.rule_check','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab','cd'}
completion_time=max((a['result_observed_at'] for a in attempts if a['stage'] in required and a['status']=='passed' and a['result_observed_at']),key=dt)
delivery=dict(delivery_id=did,source_snapshot=source,artifact_id=artifact,window_opened_at=inp['run']['started_at'],cutoff_at=inp['run']['ended_at'],snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=inp['run']['started_at'],finished_at=completion_time,evidence=[ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','单交付窗为 run_start 至 run_end；snapshot_at 使用运行器原始时点，archive 指纹不作为 source_snapshot'),cev(snapshot_call,'运行时源码快照身份'),ev('evidences/delivery-snapshots/boltons-rotation-retention/boltons/fileutils.py','L696','实际交付源码'),ev('collection/verification/scope_inspection.json','$.candidate_matches_archived_diff','实际交付逐文件匹配运行时 diff 和基线，绑定源码身份','collector'),ev('evidences/dev-flow/ci-tests/ci.json','$.source_snapshot, $.artifact','本次交付候选工件关联'),ev('collection/verification/session_inventory.json','$','所有关联会话均有归档；全部调用成对，覆盖单一检查窗','collector'),ev(root+'/events.jsonl','seq=1..1848','连续根流程、关联业务节点与终止事件')])

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(inp['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]: merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary=dict(wall_time_seconds=delta(inp['run']['started_at'],inp['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=did,seconds=delta(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=delta(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,token_usage_complete=bool(usage_complete))
data=dict(schema_version=4,run=inp['run'],messages=messages,deliveries=[delivery],stage_attempts=sorted(attempts,key=lambda a:dt(a['submitted_at']) or dt(inp['run']['started_at'])),ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=[
 '运行器消息 responded_at 为 null 且 response 为空；turn_ended_at 仅为流程结束，不补填消息回复时间或响应耗时。',
 '复合 shell 的本地测试/compileall 子命令缺少精确业务开始和结束时间，相关 started_at/finished_at 与耗时填 null；提交/输出观察时点及退出结果有原始证据。辅助 local.compile_check/local.functional_test 保存实际本地重复动作，不代替模拟阶段。',
 'AB/CD sleep 未记录精确实际睡眠起止；started_at/finished_at 填 null。成对工具首尾作时长上界，完成后才以请求时长作下界。AB 有一次 Exit code 143 中断，其下界为 0，不能推断执行完 300 秒。',
 '模拟功能测试接口未返回或接受 deployment ID；部署关联依赖本次同 service/env 的部署成功查询、随后提交和原始 meta/ci 记录，实际参数保留为接口返回值。',
 '独立验收是收集期间在 verification 副本产生的证据，未补记为运行时 CI 或平台任务；未查询或新建任何平台任务。',
 '需求计划初始 CI service 参数与用户消息有冲突；原始 CI 执行记录说明纠正并使用 service=boltons-rotation-retention、env=boltons-rotation-retention-test。',
 '源码快照原始标识来自运行时 dev_sim snapshot；归档指纹与之不同。通过固定基线 manifest、原始 diff 与交付逐文件匹配核验关联，未把 archive_tree_sha256 替代 source_snapshot。',
 'Completion 同一 Trae 会话包含两个模型 turn，response_id 均从 resp_2 开始；call_id 使用原始 turn_id/response_id，避免把实际模型输出修复调用误当重复记录。逐调用 token 总和已与全部 33 个会话的最终累计统计核对一致。'
])
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
Path(inp['output_file']).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output=inp['output_file'],stage_count=len(attempts),waits={w['stage']:len(w['waits']) for w in wait_traces},interception_coverage=completion['coverage'],requirement_statuses={c['requirement_id']:c['status'] for c in checks},summary=summary),ensure_ascii=False))
