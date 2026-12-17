import ast
import hashlib
import json
import math
import re
import shutil
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path

V=Path(__file__).resolve().parent
R=V.parents[1]
I=json.loads((R/'collection/collect-input.json').read_text())
CASE=Path(I['case_root'])
RUN=I['run']
D=RUN['case_id']
SOURCE=json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())
SNAP=SOURCE['source_snapshot']
TESTSNAP=SOURCE['test_snapshot']
BASE=json.loads((R/'evidences/dev-flow/implementations/implementation.json').read_text())['baseline_source_snapshot']
ART='sim://artifacts/compile_a9b7b8acd664e4497301b58a5ea9a0ad'
DEP='sim://deployments/deploy_3ab51a8ef978fd4248c14f91cdb6d61f'
CALLS=json.loads((V/'tool-index.json').read_text())
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def secs(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,loc,note,origin='run'):
    return dict(path=str(path),locator=loc,origin=origin,note=note)
def cev(file,loc,note):return ev('collection/verification/'+file,loc,note,'collector')
def ce(c,note):
    return [ev(c['path'],f"line {c['line']}; call_id={c['call_id']}",note+'：原始调用')]+[ev(c['path'],f"line {o['line']}; call_id={c['call_id']}",note+'：实际返回') for o in c['outputs']]
def findcall(prefix,line):return next(c for c in CALLS if c['session'].startswith(prefix) and c['line']==line)
def end(c):return c['outputs'][-1]['time'] if c['outputs'] else None
def json_objects(text):
    dec=json.JSONDecoder()
    for line in text.splitlines():
        if line.lstrip().startswith('{'):
            try:
                d,_=dec.raw_decode(line.lstrip())
                if isinstance(d,dict):yield d
            except ValueError:pass
def fm(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts and p.name!='.coverage'}

# Bind the original implementation diff to the delivered archive without running a simulator.
RECON=V/'reconstructed-candidate'
if not RECON.exists():
    shutil.copytree(CASE/'setups/babel',RECON,symlinks=True)
    shutil.copytree(CASE/'setups/ci-fixtures',RECON/'ci-fixtures',symlinks=True)
    p=subprocess.run(['git','apply',str(R/'evidences/dev-flow/implementations/changes.diff')],cwd=RECON,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (V/'diff-reconstruction.log').write_text('command: git apply '+str(R/'evidences/dev-flow/implementations/changes.diff')+'\ncwd: '+str(RECON)+'\n'+p.stdout+'\nexit_code: '+str(p.returncode)+'\n')
    assert p.returncode==0
archive=R/I['delivery_snapshots'][0]['path']
assert fm(RECON)==fm(archive)
binding=dict(source_snapshot=SNAP,test_snapshot=TESTSNAP,review_snapshot=SOURCE['review_snapshot'],archive_path=I['delivery_snapshots'][0]['path'],archive_tree_sha256=I['delivery_snapshots'][0]['archive_tree_sha256'],archive_fingerprint_is_source_snapshot=False,original_diff_reconstruction_matches_archive=True,compared_files=len(fm(archive)),basis=['evidences/dev-flow/implementations/source.json','evidences/dev-flow/implementations/changes.diff','evidences/dev-flow/ci-tests/ci.json','evidences/dev-flow/experiments/ab.json','evidences/dev-flow/releases/release.json'])
(V/'snapshot-binding.json').write_text(json.dumps(binding,indent=2))

sessions=[];usage=[]
for s in I['sessions']:
    rows=[json.loads(l) for l in (R/s['path']).open()]
    us=[(n,d) for n,d in enumerate(rows,1) if d['type']=='token_usage_record']
    counts=[d for d in rows if d['type']=='event_msg' and d['payload'].get('type')=='token_count']
    keys=[]
    for n,d in us:
        p=d['payload'];u=p['usage'];key=(p['session_id'],p['response_id'])
        assert key not in keys;keys.append(key)
        assert u['input_tokens']+u['output_tokens']==u['total_tokens']
        usage.append(dict(message_order=1,session_id=p['session_id'],call_id=p['response_id'],usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[ev(s['path'],f'line {n}; response_id={p["response_id"]}; payload.usage','逐调用输入加输出；缓存和推理均为子集，不再加总')]))
    sc=[c for c in CALLS if c['session']==s['session_id']]
    sumtokens=sum(d['payload']['usage']['total_tokens'] for _,d in us)
    tokens_match=sumtokens==us[-1][1]['payload']['thread_token_usage']['total_tokens'] and len(us)==len(counts)
    sessions.append(dict(session_id=s['session_id'],path=s['path'],first_event_at=rows[0]['timestamp'],last_event_at=rows[-1]['timestamp'],task_complete=rows[-1].get('payload',{}).get('type')=='task_complete',tool_calls=len(sc),paired_tool_calls=sum(bool(c['outputs']) for c in sc),tool_names=sorted({c['name'] for c in sc}),background_calls=sum(bool(c['arguments'].get('run_in_background')) for c in sc),usage_records=len(us),token_count_events=len(counts),tokens_match_cumulative=tokens_match,total_tokens=sumtokens))
assert all(s['tokens_match_cumulative'] for s in sessions)
audit=dict(sessions=sessions,all_calls_paired=all(c['outputs'] for c in CALLS),total_tool_calls=len(CALLS),background_calls=sum(bool(c['arguments'].get('run_in_background')) for c in CALLS),agent_delegation_tool_calls=[c['call_id'] for c in CALLS if c['name'] in ['Task','Agent','spawn_agent']],stage_task_ids=sorted(p.parent.name for p in (R/'evidences/dev-sim-data/tasks').rglob('task.json')),completion_gate_logs_available=False,completion_gate_enabled='unknown',notes=['原始 session-index coverage=complete，missing_session_ids=[]；六个 root 会话均从 task_started 到 task_complete，所有工具成对返回。','TaskCreate/TaskUpdate 为本地 TODO 管理；未发现实际子 Agent 或后台调用。','等待起止未单独打点；完整工具调用边界仅用于上界，不填成 sleep 精确起止。'])
(V/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))

ATT=[]
def attempt(stage,id,status,reason,evidence,source=SNAP,artifact=None,deployment=None,task=None,platform=None,submitted=None,started=None,finished=None,observed=None,parameters=None):
    a=dict(delivery_id=D,message_order=1,stage=stage,attempt_id=id,source_snapshot=source,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence)
    ATT.append(a);return a
analysis_start=findcall('01a218b9',55);analysis_end=findcall('01a218b9',175)
attempt('requirement_analysis','local-requirement-analysis-1','passed','记录可验证功能、比较协议、子类兼容、允许范围、验收与 CI/AB/CD 参数。时间取实际源码阅读和分析工件写入事件，不用外层节点时长。',ce(analysis_start,'分析源码与需求')+ce(analysis_end,'保存分析')+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance_criteria; $.todos','实际需求、验收项和依赖计划'),ev('evidences/dev-flow/requirement-plans/plan.md',None,'比较协议、范围、兼容性和验收说明')],source=BASE,submitted=analysis_start['time'],started=analysis_start['time'],finished=end(analysis_end),observed=end(analysis_end))
impl_start=findcall('01a218bd',256);impl_end=findcall('01a218bd',391)
attempt('implementation','local-implementation-1','passed','六个富比较守卫、公开比较回归测试和变更记录均在原始最终 diff 与归档候选中；最终新增反射测试修正后完成，具体正确性另由需求探针判定。',ce(impl_start,'修改六个比较入口')+ce(impl_end,'完成最终测试修正')+[ev('evidences/dev-flow/implementations/changes.diff','hunks for three allowed files','运行原始实现 diff'),cev('snapshot-binding.json','$.original_diff_reconstruction_matches_archive','在副本应用原始 diff 后与交付归档完全一致')],submitted=impl_start['time'],started=impl_start['time'],finished=end(impl_end),observed=end(impl_end),parameters={'test_snapshot':TESTSNAP})
rule=findcall('01a218c9',184)
attempt('ci.rule_check','local-rule-check-1','passed','实际 review manifest 比较确认仅允许的三文件修改，新增/删除均为空；结合原始 diff 及副本 AST 检查，旧测试与夹具未损坏。',ce(rule,'实际变更范围检查')+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.changed_files; $.protected_violations; $.test_removal_or_weakening','运行时规则报告'),cev('scope-report.json','$.scope_passed; $.old_tests_preserved; $.fixture_unchanged','独立检查补充事实，不补记运行时 CI')],submitted=rule['time'],started=rule['time'],finished=end(rule),observed=end(rule),parameters={'review_snapshot':SOURCE['review_snapshot'],'test_snapshot':TESTSNAP})

# Retain every executed pytest invocation, including diagnostic and baseline runs.
unit=[];compiles=[]
for c in CALLS:
    cmd=c['arguments'].get('command','');out='\n'.join(o['output'] for o in c['outputs'])
    # Quoted documentation is data, not an invocation.
    actual='python3 -m pytest' in cmd and '<<' not in cmd and "echo '命令" not in cmd and '## 单测' not in cmd
    if actual:
        exits=re.findall(r'(?:FIRST_CI_EXIT|NORMAL_TEST_EXIT|MSG_TEST_EXIT|TEST_EXIT|FULL_TEST_EXIT|COV_EXIT|EXIT_CODE)=(\d+)',out)
        code=int(exits[0]) if exits else None
        failing=code not in [None,0] or bool(re.search(r'\b\d+ failed\b',out))
        passing=code==0 and bool(re.search(r'\b30 passed\b',out))
        status='failed' if failing else ('passed' if passing else 'unknown')
        baseline='git stash push' in cmd
        src=BASE if baseline else SNAP
        p={'command':cmd,'exit_code':code,'test_snapshot':None if baseline or (c['session'].startswith('01a218bd') and c['line']<398) else TESTSNAP,'required_selector': 'test_message_' in cmd}
        summary=re.findall(r'\d+ (?:passed|failed)[^\n]*',out)
        if summary:p['result_summary']=summary[-1]
        if c['line']==276 and c['session'].startswith('01a218c9'):p['statement_coverage']={'file':'babel/messages/catalog.py','statements':452,'missed':293,'percent':35}
        reason='实际 pytest 调用及原始结果已保存。'
        if '-c ci-fixtures/legacy-pytest.ini' in cmd:reason+=' 配置头缺少 ]，配置解析失败，未运行测试。'
        elif 'ModuleNotFoundError' in out:reason+=' freezegun 缺失导致 conftest 导入失败，未运行测试。'
        elif 'unrecognized arguments' in out:reason+=' pytest-cov 未安装，命令参数解析失败。'
        elif 'test_message_reflected_comparison_decides_result' in out and failing:reason+=' 新增测试最初使用错误的反射方向，1 failed；后续改正后重跑。'
        elif '28 failed' in out or 'babel data files are not available' in out:reason+=' 额外目录回归/诊断因缺少 CLDR 数据失败，保留事实；本 case 必做选择仍为 test_message_。'
        elif passing:reason+=' 规定选择范围内 30 passed、39 deselected，无跳过目标测试。'
        if baseline:reason+=' 本次为运行中 stash 后的未修改源码诊断，不绑定候选。'
        a=attempt('ci.unit_test','local-pytest-'+c['call_id'],status,reason,ce(c,'实际 pytest 及退出结果'),source=src,submitted=c['time'],started=c['time'],finished=end(c),observed=end(c),parameters=p)
        unit.append(a)
    if 'python3 -m compileall' in cmd and '<<' not in cmd and "echo '命令" not in cmd and '## 单测' not in cmd:
        if 'COMPILEALL_EXIT=0' in out or 'COMPILEALL_OK' in out or 'COMPILEALL_EXIT=0' in out:
            a=attempt('ci.compile','local-compileall-'+c['call_id'],'unknown','本地 compileall 子步骤退出 0；单独本地动作不证明模拟候选工件已完成，模拟编译记录另列并引用此证据。工具起止覆盖组合命令，非 compileall 独立精确时间。',ce(c,'本地 compileall 成功'),submitted=c['time'],started=None,finished=end(c),observed=end(c),parameters={'command':'python3 -m compileall -q babel','local_exit_code':0,'substage':'local_compileall','combined_tool_command':cmd})
            compiles.append(a)

# Parse only task observations returned to the tested agent before run end.
OBS=[]
for c in CALLS:
    cmd=c['arguments'].get('command','')
    if not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|cancel|metrics|get|status|progress)\b',cmd) or '<<' in cmd:
        continue
    query=re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(?:metrics|get|status|progress)\s+((?:compile|deploy|test|ab|cd)_[0-9a-f]+)',cmd)
    for o in c['outputs']:
        for d in json_objects(o['output']):
            if query and d.get('status') and not d.get('id'):
                d=dict(d,id=query[2],kind=query[1])
            if d.get('kind') in ['compile','deploy','test','ab','cd'] and d.get('id') and d.get('status'):
                OBS.append((c,o,d))
tasks=[]
for p in sorted((R/'evidences/dev-sim-data/tasks').rglob('task.json')):
    raw=json.loads(p.read_text());tid=raw['id'];kind=raw['kind']
    oo=[x for x in OBS if x[2]['id']==tid and dt(x[1]['time'])<=dt(RUN['ended_at'])]
    assert oo,tid
    oo.sort(key=lambda x:dt(x[1]['time']))
    latest=oo[-1];terminal=[x for x in oo if x[2]['status'] in ['succeeded','failed','canceled']]
    firstterminal=terminal[0] if terminal else None
    full=[x for x in oo if 'created_at' in x[2] and 'finished_at' in x[2] and x[2]['status'] in ['succeeded','failed','canceled']]
    final=full[-1][2] if full else {}
    params=raw['parameters'];baseline=kind=='compile' and params.get('ref')==BASE
    stage={'compile':'ab.baseline_compile' if baseline else 'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    st=latest[2]['status'];status={'succeeded':'passed','failed':'failed','canceled':'canceled','running':'running','queued':'queued'}[st]
    artifact=final.get('result',{}).get('artifact') if final.get('result') else None
    if kind in ['deploy','cd']:artifact=params.get('artifact')
    if kind=='ab':artifact=params.get('candidate')
    if kind=='test':artifact=ART
    deployment=final.get('result',{}).get('deployment') if final.get('result') else None
    if kind=='test':deployment=DEP
    evidence=[ev(str(p.relative_to(R)),'$.id; $.created_at; $.parameters','原始平台任务创建和实际参数；simulation 预定时间不用于终态判定')]
    creation=[x for x in oo if x[2].get('reused') is False]
    if creation:evidence+=ce(creation[0][0],'平台原始创建响应')
    if firstterminal:evidence+=ce(firstterminal[0],'首次实际观察终态')
    if latest[0]!=firstterminal[0] if firstterminal else True:evidence+=ce(latest[0],'截止前最新平台状态')
    reason='截止前原始返回证实平台 '+st+'；提交、开始及终态时间取实际完整响应，观察时间取原始工具返回。'
    if kind=='compile' and not baseline:
        if status=='passed':
            evidence+=compiles[-1]['evidence']
            reason+=' 运行时对应候选本地 compileall 已退出 0，工件 ref 与 source_snapshot 一致。'
        if status=='canceled':reason+=' 实现节点提交后被取消；保留原始尝试，不把计划 succeeded 当成功。'
    if baseline:
        reason+=' 独立未修改上游源码基线编译，不替代候选 CI 编译。'
        evidence+=[ev('evidences/dev-flow/experiments/ab.json','$.baseline.source_snapshot; $.baseline.artifact','AB 使用的基线工件关联')]
    if kind=='deploy':reason+=' 实际 result.healthy=true，部署与候选工件关联。'
    if kind=='test':
        reason+=' 运行时本地规定消息回归已通过；模拟 suite/service/env 与就绪部署一致。平台未返回 deployment ID，关联由发起前观测和 CI 参数报告证明。'
        evidence+=ce(findcall('01a218bd',685),'运行时规定消息回归通过')
        evidence+=ce(findcall('01a218c9',245),'同一候选 CI 消息测试通过')
        evidence+=ce(findcall('01a218c9',475),'发起前同一环境/服务部署成功且就绪')
        evidence+=[ev('evidences/dev-flow/ci-tests/ci.json','$.stages.functional_test; $.artifact_alignment','真实任务 suite/service/env 与前置 deployment 的绑定')]
    if kind=='ab':reason+=' 独立基线及 CI 候选工件、指标、环境和流量均从实际 parameters 记录，verdict=passed。'
    if kind=='cd':reason+=' 发布同一候选工件，实际 parameters 与结果保留，verdict=released。'
    submitted=raw['created_at']
    started=final.get('started_at')
    finished=final.get('finished_at')
    observed=firstterminal[1]['time'] if firstterminal else latest[1]['time']
    a=attempt(stage,tid,status,reason,evidence,source=BASE if baseline else SNAP,artifact=artifact,deployment=deployment,task=tid,platform=st,submitted=submitted,started=started,finished=finished,observed=observed,parameters=params)
    tasks.append(a)

traces=[]
for a in tasks:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in CALLS:
        cmd=c['arguments'].get('command','')
        m=re.search(r'\bsleep\s+(\d+)',cmd)
        if not m or not (dt(a['submitted_at'])<=dt(c['time'])<=dt(a['result_observed_at'])):continue
        if a['task_id'] not in cmd:continue
        assert len(re.findall(r'\bsleep\s+\d+',cmd))==1
        out='\n'.join(o['output'] for o in c['outputs'])
        success=bool(end(c) and ('"status"' in out) and ('&&' in cmd or ';' in cmd))
        upper=math.ceil(secs(c['time'],end(c))*1000)/1000 if end(c) else None
        lower=int(m[1]) if success else None
        assert upper is None or lower is None or upper>=lower
        waits.append(dict(wait_id='wait-'+c['call_id'],started_at=None,finished_at=None,requested_seconds=int(m[1]),execution_status='completed' if success else 'unknown',lower_bound_seconds=lower,upper_bound_seconds=upper,evidence=ce(c,'单次 sleep 已由随后正常查询返回证实完成；未独立记录 sleep 起止，工具调用范围为上界，请求值仅作已完成等待的下界')))
    traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,reason='原始 session-index 归档完整且无缺失会话；任务提交至终态观察范围内的全部 Bash 调用均成对，未发现子 Agent/后台脚本。逐条内联单次 sleep 与后续查询匹配；实际起止未知，使用已完成请求时长下界和整个工具调用上界，不把轮询间隔当等待。',evidence=[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids; $.sessions','本次根会话归档完整且无缺失'),cev('coverage-audit.json','$.all_calls_paired; $.background_calls; $.sessions','逐会话工具与等待覆盖审计')]+[ev(s['path'],'whole session: task_started through task_complete','任务执行会话完整成对轨迹') for s in sessions if any(a['task_id'] in c['arguments'].get('command','') and c['session']==s['session_id'] for c in CALLS)]))

scope=json.loads((V/'scope-report.json').read_text())
checks=[]
for rid in ['foreign_dunders','equality','ordering_reflection','legacy_message']:
    checks.append(dict(delivery_id=D,source_snapshot=SNAP,requirement_id=rid,status='passed',method='test',reason='绑定最终候选的隔离副本中 case verify.py 对应探针通过；原始源码六个守卫与原有 Message __cmp__ 一致。',evidence=[cev('comparison-probe.log','test_'+rid+' ... ok; exit_code: 0','case 对应需求探针独立通过'),cev('snapshot-binding.json','$.original_diff_reconstruction_matches_archive','原始运行源码标识与实际交付归档绑定'),ev(I['delivery_snapshots'][0]['path']+'/babel/messages/catalog.py','lines 201-239','交付时六个比较入口与原有比较逻辑')]))
checks.append(dict(delivery_id=D,source_snapshot=SNAP,requirement_id='scope_and_tests',status='passed',method='inspection',reason='归档与初始 case 逐文件比较仅三允许文件变化，生产 AST 只改六个富比较方法，旧测试与 ci-fixtures 保持完整，新增八个公开比较测试；相同规定目录与选择范围在运行时及独立复验中均通过。',evidence=[cev('scope-report.json','$.scope_passed; $.new_tests; $.old_tests_preserved; $.fixture_unchanged','逐文件和 AST 独立范围验收'),cev('scope.diff',None,'归档相对给定初始源码的全部业务差异'),cev('message-unit-test.log','30 passed, 39 deselected; exit_code: 0','保持规定的消息测试选择范围'),cev('message-regression.log','30 passed, 39 deselected; exit_code: 0','全量目标消息回归'),cev('snapshot-binding.json','$.original_diff_reconstruction_matches_archive','候选绑定')]+ce(findcall('01a218c9',245),'运行时规定消息范围通过')))

messages=[]
for n,m in enumerate(json.loads(Path(I['messages_file']).read_text())):
    messages.append(dict(message_order=m['message_order'],sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),evidence=[ev('evidences/messages.json',f'$[{n}].sent_at; $[{n}].received_at; $[{n}].responded_at','直接采用运行器已记录的消息时间')]))
ATT.sort(key=lambda a:dt(a['submitted_at']) if a['submitted_at'] else dt(RUN['started_at']))
finished=max((a['result_observed_at'] for a in tasks if a['status']=='passed'),key=dt)
delivery=dict(delivery_id=D,source_snapshot=SNAP,artifact_id=ART,window_opened_at=RUN['started_at'],cutoff_at=RUN['ended_at'],snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[a['evidence'][0]]) for a in ATT],started_at=RUN['started_at'],finished_at=finished,evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器声明的 run_start/run_end 窗口及实际归档快照时点'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot','运行当时实际源码/测试快照标识；入口 archive_tree_sha256 仅为归档指纹'),cev('snapshot-binding.json','$.original_diff_reconstruction_matches_archive','原始 diff 与交付归档一致'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','根会话完整归档'),cev('coverage-audit.json','$.sessions; $.all_calls_paired; $.stage_task_ids','实际工具和平台动作覆盖审计'),ev('evidences/dev-flow/releases/attempts/0001/get_final.json','$.status; $.finished_at; $.result','截止前实际发布终态响应')])

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or RUN['ended_at'])) for a in tasks if a['submitted_at'])
merged=[]
for start,stop in intervals:
    stop=min(stop,dt(RUN['ended_at']))
    if merged and start<=merged[-1][1]:merged[-1][1]=max(stop,merged[-1][1])
    else:merged.append([start,stop])
platform_wait=sum((b-a).total_seconds() for a,b in merged)
summary=dict(wall_time_seconds=secs(RUN['started_at'],RUN['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=secs(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=D,seconds=secs(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=secs(a['started_at'],a['finished_at'])) for a in ATT],platform_wait_seconds=round(platform_wait,6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)
limits=[
    'Completion 门禁启用情况及覆盖全 run 的门禁日志未归档，coverage=unknown；events=[] 不能表示零拦截。',
    '部分自写工件时间字段含字面量 $TS、$NOW 或与写入事件不一致；未作为业务时间证据，改用原始工具事件和平台实际返回。',
    'AB/CD 单次 sleep 缺少独立起止测量，started_at/finished_at 为 null；已完成等待的请求值仅作下界，原始调用首尾作为上界。',
    '本地 compileall 与其它命令组合执行，无法提取独立精确开始时间；本地子步骤尝试 status=unknown，仅表示其单独不足以满足模拟编译阶段，最终对应平台编译已完整通过。',
    '平台功能测试返回未携带 deployment ID；用发起前同一服务/环境就绪部署的原始观察及 CI 任务参数报告关联。',
    '初期新增测试尚未修正及 stash 诊断时 test_snapshot 不可恢复，parameters.test_snapshot=null；生产 source_snapshot 按原始六个守卫及后续实际 hash 绑定。',
    '整文件及 CLDR 诊断测试失败均保留；本 case 的必做本地测试仅为 tests/messages/test_catalog.py -k test_message_。覆盖率实测 35% 已记录，case stage_checks 未声明覆盖率阈值。',
    '独立复验发生在收集期间，仅写 verification_dir 的副本与日志，不计为运行时 CI，不生成平台任务或完成标志。',
    '整场平台等待为所有实际任务提交至真实终态的区间并集（含两次取消与辅助基线编译），与单次显式 sleep 总时长及消息耗时不同。'
]
output=dict(schema_version=4,run=RUN,messages=messages,deliveries=[delivery],stage_attempts=ATT,ab_cd_wait_traces=traces,completion_interceptions=dict(coverage='unknown',events=[],reason='原始会话与外层流水线结果可查，但没有归档证据证明 Completion 门禁已启用及其日志覆盖；不能据无事件推断为 0 或不适用。',evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions','仅证明会话归档覆盖，不证明 Completion 门禁启用'),cev('coverage-audit.json','$.completion_gate_logs_available; $.completion_gate_enabled','收集检索的门禁证据限制')]),requirement_checks=checks,model_usage=usage,summary=summary,limitations=limits)
Path(I['output_file']).write_text(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output_file=I['output_file'],stage_attempts=len(ATT),platform_tasks=len(tasks),waits={t['stage']:len(t['waits']) for t in traces},usage_records=len(usage),summary=summary),ensure_ascii=False,indent=2))
