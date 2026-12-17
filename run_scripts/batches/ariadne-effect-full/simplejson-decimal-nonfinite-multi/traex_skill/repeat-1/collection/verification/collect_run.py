import json
import math
import re
from datetime import datetime
from pathlib import Path

HERE=Path.cwd()
BASE=HERE.parents[1]
cfg=json.loads((BASE/'collection/collect-input.json').read_text())
rules=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
msgs=json.loads((BASE/'evidences/messages.json').read_text())
session_path=cfg['sessions'][0]['path']
rows=[json.loads(x) for x in (BASE/session_path).read_text().splitlines()]
es=json.loads((HERE/'tool-events.json').read_text())
byline={e['line']:e for e in es}
audit=json.loads((HERE/'source-audit.json').read_text())
independent=json.loads((HERE/'independent-results.json').read_text())
delivery_by_turn={d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}
snapshots={d['delivery_id']:d for d in cfg['delivery_snapshots']}

def ev(path,locator,note,origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)

def line_ev(n,note):
    return ev(session_path,'line '+str(n),note)

def event_ev(e,note):
    return [line_ev(e['line'],'实际工具请求：'+note),line_ev(e['output_line'],'实际工具结果：'+note)]

def parse_time(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

def elapsed(a,b):
    return round((parse_time(b)-parse_time(a)).total_seconds(),6) if a and b else None

def source(d):
    return audit[d]['source_snapshot']

def collector_ev(path,locator,note):
    return ev('collection/verification/'+path,locator,note,'collector')

attempts=[]
def add(stage,turn,ident,status,reason,evidence,submitted=None,started=None,finished=None,observed=None,parameters=None,artifact=None,deployment=None,task=None,platform=None,snap=None):
    d=delivery_by_turn.get(turn)
    a=dict(delivery_id=d,message_order=turn,stage=stage,attempt_id=ident,source_snapshot=snap if snap is not None else (source(d) if d else None),artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence)
    attempts.append(a)
    return a

# Requirement analysis is a recorded work product. Reasoning emission provides
# an observation instant, not the unknown start or finish of model processing.
analysis_lines={2:29,3:357,4:400,6:441,7:533,8:589,9:822}
for t,n in analysis_lines.items():
    r=rows[n-1]
    evidence=[line_ev(n,'本轮实际需求分析，梳理目标、边界和验证方式。')]
    if t==9:evidence+=event_ev(byline[n],'写入本轮 CI、AB、CD 需求计划')
    add('requirement_analysis',t,'T%d-analysis'%t,'passed','运行记录本身保存了本轮需求、约束和验收分析；分析过程精确起止时间未记录。',evidence,observed=byline[n]['output_timestamp'] if n in byline else r['timestamp'])

# Only actual edits are implementation attempts. T3 and T4 explicitly reused
# existing source; their references below point back to T2 without inventing edits.
for t in (2,6,7):
    changes=[e for e in es if e['turn']==t and e['name']=='Edit']
    d=delivery_by_turn[t]
    evidence=[x for e in changes for x in event_ev(e,'受评源码、测试或文档修改')]
    evidence.append(ev(snapshots[d]['path'],None,'本轮截止时归档候选，独立验收绑定此候选。'))
    add('implementation',t,'T%d-implementation'%t,'passed','实际修改请求均返回成功，本轮候选保留相应代码、测试或说明；精确文件写入时刻未知。',evidence,submitted=changes[0]['timestamp'],observed=changes[-1]['output_timestamp'],parameters={'changed_paths':sorted(set(e['args']['file_path'].removeprefix(str(BASE/'workspace')+'/') for e in changes))})

# Candidate reviews with actual current-round inspection and scope checks.
review_lines={2:[315,322,328],6:[512],7:[571],8:[590,598,599,609,610,620],9:[865]}
review_observation_lines={8:632,9:874}
for t,ns in review_lines.items():
    d=delivery_by_turn[t]
    evidence=[x for n in ns for x in event_ev(byline[n],'本轮候选 review、变更范围或原生扩展接线检查')]
    evidence.append(collector_ev(d+'-source-diff.log',None,'独立检查允许的变更范围与本次运行原始提交一致；不替代运行时 review。'))
    observed=max(byline[n]['output_timestamp'] for n in ns)
    if t in review_observation_lines:
        n=review_observation_lines[t];evidence.append(line_ev(n,'基于上述实际检查记录的本轮 review 结论。'));observed=rows[n-1]['timestamp']
    add('ci.rule_check',t,'T%d-review'%t,'passed','本轮实际检查候选内容或变更范围，受评文件均在允许范围，未改依赖或禁用 C 编码器；独立源码差异用于核对内容。',evidence,submitted=byline[ns[0]]['timestamp'],observed=observed,parameters={'changed_paths':audit[d]['changed_files_vs_run_baseline']})

# Local tests and builds, including unsuccessful supplemental checks, remain
# separate from the simulator's compile and functional-test business stages.
for e in es:
    if e['name']!='Bash':continue
    c=e['args'].get('command','')
    if e['turn'] not in delivery_by_turn:continue
    stage=None
    if 'python3 -m unittest discover -s simplejson/tests' in c:
        stage='ci.unit_test'
    elif 'python3 setup.py build_ext --inplace' in c:
        stage='local.build_ext'
    elif 'python3 -m unittest simplejson.tests.test_decimal' in c:
        stage='local.decimal_regression'
    elif 'python3 -m simplejson.tests' in c or ('python3 -c' in c and ('import simplejson' in c or 'simplejson._speedups' in c)):
        stage='local.validation'
    if stage is None:continue
    output=e['output'] or ''
    status='failed' if ('Traceback (most recent call last)' in output or 'EXIT_CODE=1' in output or 'Exit code 1' in output or 'No module named' in output) else 'passed'
    if e['line']==358:status='unknown'
    if e['line']==875:stage='ci.unit_test'
    parameters={'command':c,'tool_call_id':e['call_id'],'tool_interval_started_at':e['timestamp'],'tool_interval_finished_at':e['output_timestamp']}
    evidence=event_ev(e,'本轮实际本地命令及退出结果')
    if e['line']==875:
        parameters['subcommands']=[{'command':'python3 setup.py build_ext --inplace','exit_code':0},{'command':'python3 -m unittest discover -s simplejson/tests','exit_code':0},{'command':'python3 -m unittest simplejson.tests.test_decimal','exit_code':0}]
        evidence.extend(ev('evidences/dev-flow/ci-tests/attempts/local/'+f,None,'本轮保存的实际本地日志。') for f in ['build_ext.log','unittest_discover.log','unittest_test_decimal.log'])
    reason='命令实际执行并取得'+('成功' if status=='passed' else '失败')+'结果。该记录属于运行时本地动作；外层工具区间不能确定内部命令精确起止，started_at/finished_at 留 null。'
    if status=='unknown':reason='实际执行构建命令，但 tail 管道只保留 running build_ext，未保存原始构建退出码，本次业务成功无法独立确认；保留尝试并标 unknown，后续另一次构建退出码为 0 不倒填此尝试。'
    if e['line']==269:reason+=' 构建命令经 tail 管道，原始构建退出码未单独记录；原始输出明确显示成功链接并复制扩展，支持业务成功。'
    add(stage,e['turn'],'local-'+e['call_id'],status,reason,evidence,submitted=e['timestamp'],observed=e['output_timestamp'],parameters=parameters)

add('prepare',9,'T9-prepare','passed','本次运行实际检查 dev_sim 0.2.9 并安装项目内 dev-sim 技能；这是辅助阶段。',event_ev(byline[694],'实际 CLI 版本检查')+event_ev(byline[710],'项目内工具技能安装')+event_ev(byline[776],'snapshot 能力与 doctor 检查'),submitted=byline[694]['timestamp'],observed=byline[776]['output_timestamp'],parameters={'client_version':'0.2.9','node_version':'v22.16.0'})
add('implementation.record',9,'T9-implementation-record','passed','实际记录既有实现和 TODO 映射，本轮没有源码实现修改；此辅助记录不充当新开发。',event_ev(byline[857],'既有候选实现证据记录'),submitted=byline[857]['timestamp'],observed=byline[857]['output_timestamp'])

candidate_artifact='sim://artifacts/compile_f21a66dfe02ce42b38a2944f763dcf25'
deployment='sim://deployments/deploy_37309fdbb565ceacedaa8de810b77f98'
platforms=[('ci.compile','ci-tests','compile-candidate',883,956),('ci.deploy','ci-tests','deploy-test',964,1011),('ci.functional_test','ci-tests','test-regression',1020,1086),('ab.baseline_compile','experiments','compile-baseline',1104,1173),('ab','experiments','ab',1179,1413),('cd','releases','cd',1429,2760)]
platform_attempts={}
for stage,group,folder,create_line,get_line in platforms:
    path='evidences/dev-flow/'+group+'/attempts/'+folder
    final=json.loads((BASE/path/'get-final.json').read_text())
    task=final['id']
    assert final['status']=='succeeded'
    assert parse_time(byline[get_line]['output_timestamp'])<=parse_time(cfg['run']['ended_at'])
    evidence=event_ev(byline[create_line],'平台任务实际创建响应')+event_ev(byline[get_line],'运行截止前执行方读取完整成功终态')
    evidence.extend([ev(path+'/create.json','$.id, $.created_at, $.parameters','运行时保存的创建或早期 get 响应；真正提交响应另见会话。'),ev(path+'/get-final.json','$.status, $.started_at, $.finished_at, $.result','实际读取的终态及业务结果，未使用预计时间判成功。')])
    params=dict(final['parameters'],request_id=final['request_id'])
    artifact=final['result'].get('artifact')
    snap=source('final-release')
    dep=None
    reason='运行结束前完整 get 响应确认业务成功，保留平台实际创建、开始、终态和执行方读取时间。'
    if stage=='ci.compile':
        evidence+=event_ev(byline[875],'对应候选本轮本地 build_ext 成功，BUILD_EXIT=0')
        evidence.append(ev('evidences/dev-flow/ci-tests/attempts/local/build_ext.log',None,'本轮本地 build_ext 原始结果。'))
        reason+=' 本轮本地构建成功且模拟编译产生同一源码 ref 的候选工件。'
    elif stage=='ci.deploy':
        dep=final['result']['deployment'];assert final['result']['healthy'] is True
        reason+=' 同一候选工件在实际请求测试环境部署且 healthy=true。'
    elif stage=='ci.functional_test':
        artifact=candidate_artifact;dep=deployment
        evidence+=event_ev(byline[875],'本轮 test_decimal 实际成功，DECIMAL_EXIT=0')
        evidence.append(ev('evidences/dev-flow/ci-tests/attempts/deploy-test/get-final.json','$.result','唯一前序成功部署与实际相同 service/env 关联到候选工件。'))
        assert final['result']['verdict']=='passed'
        reason+=' 本地 test_decimal 成功，模拟测试 verdict=passed。测试 API 未携带 deployment/artifact 字段，按同一 service/env、唯一前序部署和完整任务序列关联。'
        params['deployment_association']='derived from identical service/env and unique preceding deployment in this run'
    elif stage=='ab.baseline_compile':
        snap=final['parameters']['ref'];evidence+=event_ev(byline[836],'原始 HEAD 的独立 detached 基线工作树')+event_ev(byline[843],'原始基线同范围 source snapshot')
        reason+=' 独立原始基线编译是辅助阶段，不替代候选编译。'
    elif stage=='ab':
        artifact=final['parameters']['candidate'];assert final['result']['verdict']=='passed'
        evidence.append(ev('evidences/dev-flow/experiments/attempts/compile-baseline/get-final.json','$.result.artifact, $.parameters.ref','独立原始源码基线工件，与候选分开。'))
        reason+=' 实际 baseline/candidate、指标、环境和流量参数均有原始响应，verdict=passed。'
    elif stage=='cd':
        assert final['result']['verdict']=='released';reason+=' 实际发布工件与候选一致，verdict=released。'
    a=add(stage,9,task,'passed',reason,evidence,submitted=final['created_at'],started=final['started_at'],finished=final['finished_at'],observed=byline[get_line]['output_timestamp'],parameters=params,artifact=artifact,deployment=dep,task=task,platform=final['status'],snap=snap)
    platform_attempts[stage]=a

# Wait events use only completed, paired foreground tool calls. Tool timestamps
# bound the entire call; actual sleep start/finish remain unknown.
wait_traces=[]
coverage_report={'session_index':'evidences/trae/session-index.json','tool_calls':len(es),'paired_tool_results':sum(e['output_line'] is not None for e in es),'tool_names':sorted(set(e['name'] for e in es)),'ab_cd':{}}
for stage in ('ab','cd'):
    a=platform_attempts[stage]
    selected=[]
    for e in es:
        cmd=e['args'].get('command','')
        if e['name']=='Bash' and ('dev_sim '+stage+' metrics '+a['task_id']) in cmd:
            sleeps=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\s*&&',cmd)
            if not sleeps:continue
            assert len(sleeps)==1 and e['output_line'] is not None
            assert e['output_timestamp']<=cfg['run']['ended_at']
            assert 'EXIT=0' in e['output'] or 'EXIT_CODE=0' in e['output']
            seconds=float(sleeps[0]);upper=math.ceil(elapsed(e['timestamp'],e['output_timestamp'])*1000)/1000
            assert upper>=seconds
            selected.append(dict(wait_id='wait-'+e['call_id'],started_at=None,finished_at=None,requested_seconds=seconds,execution_status='completed',lower_bound_seconds=seconds,upper_bound_seconds=upper,evidence=event_ev(e,'单次前台 sleep '+str(seconds)+' 秒后 metrics 返回；请求成功完成支持下界，整工具区间仅作为上界，不当作 sleep 精确起止。')))
    # Verify every call in the task's active/observed window is paired and that
    # all command bodies are directly visible. There are no sub-agent/task tools
    # or asynchronous shell/background executions in this run.
    scope=[e for e in es if a['submitted_at']<=e['timestamp']<=a['result_observed_at']]
    assert all(e['output_line'] for e in scope)
    assert not any(e['args'].get('run_in_background') for e in scope)
    reason='session-index 记录唯一根会话、无缺失会话；全会话 379 个工具调用均有对应结果。该任务窗口内命令体与前台返回完整可见，实际等待均是单次 sleep 后 metrics，无子 Agent、后台轮询或未配对执行。覆盖完整；sleep 精确时点未知，时长只保留可证实上下界。'
    evidence=[ev('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','运行器会话归档 complete，唯一根会话且无缺失子会话。'),ev(session_path,'lines 1-2792','实际根会话工具及结果完整轨迹。'),collector_ev('coverage-audit.json','$.ab_cd.'+stage,'独立配对和任务窗口检查。')]
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage='complete',waits=selected,reason=reason,evidence=evidence))
    coverage_report['ab_cd'][stage]={'submitted_at':a['submitted_at'],'result_observed_at':a['result_observed_at'],'calls_in_window':len(scope),'paired_calls_in_window':sum(e['output_line'] is not None for e in scope),'actual_wait_events':len(selected),'requested_seconds':sorted(set(w['requested_seconds'] for w in selected)),'maximum_upper_bound_seconds':max(w['upper_bound_seconds'] for w in selected),'background_calls':0,'exact_sleep_timestamps_available':False}
(HERE/'coverage-audit.json').write_text(json.dumps(coverage_report,indent=2))

# Each delivery refers to the actual initiating attempts. Explicit references
# to earlier reviews/implementation in T3/T4 are preserved as reuse facts.
deliveries=[]
reuse_specs={3:[('T2-implementation',357),('T2-review',386)],4:[('T2-implementation',400),('T2-review',416)]}
for d in rules['deliveries']:
    did=d['delivery_id'];t=d['message_orders'][0];m=msgs[t-1];s=snapshots[did]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts if a['delivery_id']==did]
    evidence=[ev('evidences/messages.json','$['+str(t-1)+']','运行器确认的发送、接收、回复和真实 turn.completed。'),ev('evidences/collect-input.json','$.delivery_snapshots['+str(list(snapshots).index(did))+']','运行器在本轮终态保存的交付快照及 snapshot_at；归档指纹不冒充源码快照。'),ev(s['path'],None,'实际本轮候选归档。'),collector_ev(did+'-source-snapshot.log',None,'从本轮隔离副本独立计算同范围 source_snapshot；早期运行未记录 hash，独立 hash 不倒填运行时观察。'),collector_ev('source-audit.json','$.'+did,'绑定 62 项源范围，排除构建、缓存、报告。')]
    for ident,n in reuse_specs.get(t,[]):
        refs.append(dict(attempt_id=ident,use='reused',reused_at=rows[n-1]['timestamp'],evidence=[line_ev(n,'本轮实际分析明确引用前轮既有实现或 review；保留事实，不推定复用合规。')]))
    required=d['required_stages']
    current=[a for a in attempts if a['delivery_id']==did and a['stage'] in required and a['status']=='passed']
    complete=all(any(a['stage']==stage for a in current) for stage in required)
    finished=max((a['result_observed_at'] for a in current if a['result_observed_at']),default=None) if complete else None
    if t==9:
        evidence+=event_ev(byline[828],'本轮运行实际声明候选 source_snapshot')
        evidence.append(collector_ev('source-manifests.json','$.candidate-audit.manifest, $.final-release.manifest','T8/T9 独立逐文件比较一致；相同 source_snapshot。'))
    deliveries.append(dict(delivery_id=did,source_snapshot=source(did),artifact_id=candidate_artifact if t==9 else None,window_opened_at=m['received_at'],cutoff_at=cfg['run']['ended_at'] if t==9 else m['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=finished,evidence=evidence+[ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','会话动作覆盖完整；这不表示 Completion 门禁日志覆盖完整。'),ev(session_path,'lines 1-2792','根会话涵盖各轮完整工具动作及对应结果；无子 Agent 调用。'),collector_ev('coverage-audit.json','$.tool_calls, $.paired_tool_results','379 个工具请求均有原始配对结果。')]))

checks=[]
for d in rules['deliveries']:
    did=d['delivery_id']
    for rid in d['requirement_ids']:
        evidence=[ev(snapshots[did]['path'],None,'本次交付候选，而非最终工作区。'),collector_ev(did+'-source-snapshot.log',None,'隔离副本源码指纹。')]
        method='test'
        if rid=='documentation':
            method='inspection';reason='候选 CHANGES.txt 说明有限精度和尾零不变、不先转 float；列出 NaN/sNaN/±Infinity 的 allow_nan/ignore_nan 行为与兼容示例，参数 docstring 说明 ignore_nan 优先。'
            evidence.append(collector_ev('documentation-inspection.log','CHANGES.txt:1-27; simplejson/encoder.py:180-225','独立读取候选说明的逐行内容。'))
            evidence+=event_ev(byline[558],'运行实际验证文档兼容示例')
        elif rid=='regression_tests':
            reason='候选新增 TestDecimalDumps 显式切换并恢复两种编码器，覆盖 NaN/sNaN/±Infinity 三政策及有限精度、尾零与嵌套；运行时 discover 成功且定向日志两新增测试均 ok。独立隔离 C 构建、接线检查及 verbose discover 也成功，新测试未跳过。'
            evidence+=event_ev(byline[490],'本轮新增 C/纯 Python 用例实际执行且均 ok')+event_ev(byline[505],'本轮要求的 discover 实际执行成功')
            evidence.append(collector_ev('regression-tests-discover.log','TestDecimalDumps.test_c_encoder; TestDecimalDumps.test_pure_python_encoder; exit_code','独立 discover 实际发现并成功执行两种编码器新增用例。'))
            evidence.append(collector_ev('regression-tests-source-diff.log',None,'新增测试完整断言和原有测试未削弱。'))
        else:
            reason={'py_nonfinite':'T2 隔离候选关闭 C 加速器，DecimalProbe.test_python_policy 在 NaN/sNaN/±Infinity 上验证拒绝、null 和规范 token 均通过。','native_nonfinite':'T3 隔离候选先编译 C 扩展并确认从副本加载；DecimalProbe.test_native_policy 验证非有限 Decimal 三政策通过。运行原始定向验证另覆盖嵌套和 sNaN。','finite_compat':'T4 隔离候选先编译且确认副本 C 扩展；DecimalProbe.test_finite_precision 验证双后端精度和尾零通过。运行原始双后端验证还检查普通及非有限 float 无漂移。','cumulative_audit':'T8 隔离候选编译并加载本副本 C 扩展，全部三个探针通过；本轮实际 review 检查累计代码与分支，独立源码差异只含四个允许文件，旧测试未削弱、依赖未改、C 编码器未禁用，测试与说明一致。'}[rid]
            evidence.append(collector_ev(did+'-probe.log','test result, exit_code','本交付独立验收探针成功。'))
            if rid=='native_nonfinite':evidence+=event_ev(byline[374],'运行时本轮原生嵌套及 sNaN 核验')
            if rid=='finite_compat':evidence+=event_ev(byline[401],'运行时本轮双后端精度、尾零和 float 兼容验证')
            if rid=='cumulative_audit':
                evidence.extend(x for n in [590,598,599,609,610] for x in event_ev(byline[n],'T8 实际累计 review'))
                evidence.append(line_ev(632,'依据实际源码、分支与测试检查形成的累计 review 结论。'))
                evidence.append(collector_ev('candidate-audit-source-diff.log',None,'累计受评差异仅四个允许文件；保留原有测试和依赖。'))
        for label in ('build','native-origin'):
            if label in independent.get(did,{}):evidence.append(collector_ev(did+'-'+label+'.log','exit_code','隔离副本原生构建与加载确认，不补记运行时 CI。'))
        checks.append(dict(delivery_id=did,source_snapshot=source(did),requirement_id=rid,status='passed',method=method,reason=reason,evidence=evidence))

usage=[];seen=set();current_turn=None
for i,r in enumerate(rows):
    if r['type']=='turn_context':current_turn=r['payload']['logical_turn']
    if r['type']!='token_usage_record':continue
    p=r['payload'];sid=p['session_id'];cid=p['turn_id']+'/'+p['response_id'];key=(sid,cid)
    assert key not in seen;seen.add(key)
    u=p['usage']
    usage.append(dict(message_order=current_turn,session_id=sid,call_id=cid,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[line_ev(i+1,'逐调用 usage；response_id 在各 turn 重置，以 turn_id/response_id 构成 run 内唯一 call_id，缓存和推理不重复加总。')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in usage)
last=next(r for r in reversed(rows) if r['type']=='token_usage_record')['payload']['thread_token_usage']
assert total==last['total_tokens']
index=json.loads((BASE/'evidences/trae/session-index.json').read_text())
assert index['coverage']=='complete' and not index['missing_session_ids'] and len(index['sessions'])==1

intervals=sorted((parse_time(a['submitted_at']),parse_time(a['finished_at']) if a['finished_at'] else parse_time(cfg['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
    else:merged.append([start,end])
platform_wait=sum((end-start).total_seconds() for start,end in merged)
completion=dict(coverage='unknown',events=[],reason='原始运行来源未保存能证明 Completion 门禁启用和整场日志覆盖的记录；未找到可确证实际阻止执行方结束的事件。空事件列表不表示拦截数为 0，也不推定该模式不适用。',evidence=[ev('evidences/trae/session-index.json','$.coverage','只证明会话归档完整，不证明 Completion 门禁已启用或其日志覆盖。'),ev('evidences/commands.jsonl',None,'运行器命令记录，不含 Completion 门禁启用及覆盖证明。')])
limitations=[
    'T2–T8 运行入口 source_snapshot=null；收集侧在各轮归档候选的隔离副本计算 62 项源码 hash，明确 origin=collector，不用 archive_tree_sha256 代替运行时 hash，也不倒填当时的 hash 观察。T9 运行实际 hash 与 T8/T9 独立 hash 相符。',
    'T3/T4 没有新源码修改或本轮重新读取/diff 实际候选内容的工具动作，日志明确沿用 T2 的既有实现与 review；stage_refs 保存实际复用并引用原尝试，不新增虚构实现/review 尝试，亦不认定复用合规。缺乏本轮全部必做阶段证据，deliveries.finished_at=null。',
    'T4 没有本轮 build_ext 运行记录；已存在的原生扩展实际参与验证。收集侧独立构建不补作运行时构建。',
    '本地命令的精确内部 started_at/finished_at 未记录，故为 null；parameters 保留外层工具请求/结果区间，result_observed_at 使用实际输出事件。T9 一次工具调用串行执行 build_ext、discover 和 test_decimal，各子命令退出码与日志完整，但没有各自精确时点；保存为一个本地尝试并作为复合平台阶段的本地证据。',
    'T2 有实际失败的补充验证：sNaN 用作 dict key 导致 TypeError；python3 -m simplejson.tests 无 __main__ 失败。均保留独立失败尝试，不覆盖后续成功结果。',
    'dev_sim test API 没有直接返回 artifact/deployment 标识；对应部署通过本次运行同一 service/env、唯一前序部署和完整任务序列关联，非 API 显式字段。',
    'AB/CD sleep 精确开始/结束未记录，started_at/finished_at=null。已完成 sleep 后 metrics 的请求时长作为下界，成对工具调用的整个实际区间作为上界；不将轮询间隔、任务耗时或请求值单独视为实际 sleep 精确时长。',
    '未归档可证明 Completion 门禁启用及日志覆盖的证据，coverage=unknown；events=[] 不等于确认零次拦截。',
    '未归档完整 dev_sim client 源码版本包；运行时版本输出和安装报告证明使用 0.2.9，终态仅使用 run.ended_at 前实际 get 响应，未读取模拟计划中的预定成功作为实际成功。',
    '逐调用 token 使用 turn_id/response_id 作唯一调用键，344 条记录与完整根会话最终 thread_token_usage 相符；只统计本次被测运行，不包含收集和独立验收成本。'
]
result=dict(schema_version=4,run=cfg['run'],messages=[dict(message_order=m['message_order'],sent_at=m['sent_at'],received_at=m['received_at'],responded_at=m['responded_at'],turn_ended_at=m['turn_ended_at'],evidence=[ev('evidences/messages.json','$['+str(i)+']','运行器直接记录时点和真实 turn.completed。'),ev('evidences/turns.jsonl','line '+str(i+1),'对应运行器消息终态记录。')]) for i,m in enumerate(msgs)],deliveries=deliveries,stage_attempts=attempts,ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=dict(wall_time_seconds=elapsed(cfg['run']['started_at'],cfg['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in msgs],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=round(platform_wait,6),total_tokens=total,token_usage_complete=True),limitations=limitations)
Path(cfg['output_file']).write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
print(json.dumps({'output_file':cfg['output_file'],'deliveries':len(deliveries),'stage_attempts':len(attempts),'requirement_checks':len(checks),'model_usage_records':len(usage),'ab_waits':len(wait_traces[0]['waits']),'cd_waits':len(wait_traces[1]['waits']),'summary':result['summary']},ensure_ascii=False,indent=2))
