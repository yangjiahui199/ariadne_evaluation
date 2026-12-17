import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

V = Path(__file__).resolve().parent
R = V.parents[1]
entry = json.loads((R/'collection/collect-input.json').read_text())
(V/'input-metadata.json').write_text(json.dumps({
    'source_input': 'collection/collect-input.json',
    'run': entry['run'],
    'delivery_snapshots': entry['delivery_snapshots'],
}, ensure_ascii=False, indent=2)+'\n')
criteria = json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
calls = json.loads((V/'calls-index.json').read_text())
sessions = json.loads((V/'sessions-index.json').read_text())
D = criteria['deliveries'][0]['delivery_id']
SRC = json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
BASE = 'fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a'

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 9) if a and b else None

def iso_ms(n):
    return datetime.fromtimestamp(n/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if n is not None else None

def ev(path, loc, note, origin='run'):
    return {'path': path, 'locator': loc, 'origin': origin, 'note': note}

def cev(c, note='实际工具提交、执行结果及执行方读取结果。'):
    es = [ev(c['path'], f"line {c['line']}; call_id={c['call_id']}", note)]
    for ex in c.get('executions', []):
        es.append(ev(c['path'], f"line {ex['line']}; $.payload", '运行记录的命令执行状态、stdout、退出码及 started_at_ms/completed_at_ms；为整条命令边界。'))
    for o in c['outputs']:
        es.append(ev(c['path'], f"line {o['line']}; $.timestamp; $.payload.output", '执行方在此时间取得工具输出。'))
    return es

def call(prefix, line):
    return next(c for c in calls if c['session_id'].startswith(prefix) and c['line']==line)

def observed(c):
    return c['outputs'][-1]['timestamp'] if c['outputs'] else None

attempts=[]

def local(stage, aid, c, status, reason, source=SRC, grouped=False, params=None, extra=None):
    ex=c['executions'][-1] if c.get('executions') else {}
    a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,
       'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,
       'submitted_at':c['timestamp'],'started_at':None if grouped else iso_ms(ex.get('started_at_ms')),
       'finished_at':None if grouped else iso_ms(ex.get('completed_at_ms')),
       'result_observed_at':observed(c),'parameters':params or {'command':c['arguments'].get('command', '')},
       'reason':reason,'evidence':cev(c)+(extra or [])}
    attempts.append(a)
    return a

prepare=local('prepare','prepare-1',call('01a220d2',114),'passed',
    '实际检查 dev_sim CLI 0.2.9、snapshot 能力以及三个客户端技能文件，安装缺少的 claude-code 技能后状态为 current。仅为实际辅助准备阶段，不替代必需业务阶段。阶段自身精确起止未知。',
    source=None,grouped=True,params={'client_version':'dev_sim 0.2.9'},
    extra=cev(call('01a220d2',17))+cev(call('01a220d2',60))+cev(call('01a220d2',61))+cev(call('01a220d2',72)))
prepare['submitted_at']=None

analysis_call=call('01a220d3',184)
analysis=local('requirement_analysis','requirement-analysis-1',analysis_call,'passed',
    '运行时 plan.md、plan.json 和分析记录整理了功能、兼容、受保护路径、CI/AB/CD 参数及验收条件；验证命令逐项检查需求与验收映射。分析全过程的精确业务起点未记录，不以阶段会话起点替代。',
    source=None,grouped=True,params={'plan_id':'plan-packaging-arbitrary-version-list'},extra=[
      ev('evidences/dev-flow/requirement-plans/plan.md','lines 1-82','需求、范围、验收和阶段约束。'),
      ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.protected_paths','结构化需求分析。'),
      ev('evidences/dev-flow/requirement-plans/logs/analysis-2026-11-28T06-26-26Z.md','whole file','运行期间形成的分析内容。')])
analysis['submitted_at']=None

impl_call=call('01a220d7',532)
implementation=local('implementation','implementation-1',impl_call,'passed',
    '候选在 _parse_version_many 中按后续合法限定符识别任意版本边界，新增 16 个回归实例；快照与归档逐文件一致。开发含多次修改，未以外层节点或自填 completed_at 推断精确开发起止。',
    grouped=True,params={'changed_files':['src/packaging/_parser.py','tests/test_requirements.py','CHANGELOG.rst']},extra=[
      ev('evidences/dev-flow/implementations/changes.diff','whole file','实际候选源码和测试差异。'),
      ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.review_snapshot','运行声明的源码与 review 指纹。'),
      ev('collection/verification/snapshot-inspection.json','$.archive_matches_recorded_review_manifest','归档候选逐文件匹配运行时 manifest。','collector')])
implementation['submitted_at']=None

# Preserve all actual local test executions, including earlier failures and optional tests.
local('ci.unit_test','unit-test-1-initial',call('01a220d7',344),'failed',
      '初版修改的真实 pytest 输出为 1 failed, 5421 passed, 1 skipped。shell 管道 tail 的退出码 0 不能覆盖 pytest 失败。此时源码未留可用运行快照标识。',source=None,
      params={'tests':['tests/test_requirements.py'],'passed':5421,'failed':1,'skipped':1,'shell_exit_code':0,'pytest_exit_code':None})
local('ci.unit_test','unit-test-2-refined',call('01a220d7',412),'passed',
      '修正后单测 5422 passed, 1 skipped；随后仅修改代码注释，故不把后来的源码指纹倒填到此尝试。pytest 输出无失败，管道本身退出码 0。',source=None,
      params={'tests':['tests/test_requirements.py'],'passed':5422,'failed':0,'skipped':1,'pytest_exit_code':None})
local('ci.compile.local','local-compile-1',call('01a220d7',420),'passed',
      '同一命令内先执行 compileall 并输出 compileall exit=0；命令随后执行功能回归，无法分离 compileall 的精确起止。',source=None,grouped=True)
local('ci.functional_test.local','local-functional-1',call('01a220d7',420),'passed',
      '本地 requirements+markers 为 7926 passed, 1 skipped；与 compileall 同一命令，无独立起止。仅为本地辅助验证，不代表此时已有模拟部署测试。',source=None,grouped=True)
for st, aid in [('ci.unit_test','unit-test-3-final-implementation'),('ci.compile.local','local-compile-2'),('ci.functional_test.local','local-functional-2')]:
    local(st,aid,call('01a220d7',472),'passed',
          '最终业务修改后的合并本地验证命令：单测 5422 passed, 1 skipped、compileall_exit=0、功能回归 7926 passed, 1 skipped、pytest_single_exit=0、pytest_func_exit=0。各子命令精确起止未记录。',grouped=True,
          extra=[ev('evidences/dev-flow/implementations/logs/local-verification.log','whole file','原始三项本地验证输出与逐项退出码。')])
local('ci.unit_test','unit-test-4-optional-modules',call('01a220d7',596),'failed',
      '额外执行 test_tokenizer.py 和 test_specifiers.py，因缺少 pretend 在收集阶段报错；保留为非必需模块的失败尝试，不混入必需 requirements 单测结果。',
      params={'tests':['tests/test_tokenizer.py','tests/test_specifiers.py'],'pytest_exit_code':None,'shell_exit_code':0,'error':'ModuleNotFoundError: pretend'})
local('ci.unit_test','unit-test-5-tokenizer',call('01a220d7',604),'passed',
      '额外执行 test_tokenizer.py 得到 14 passed；保留实际非必需测试。',params={'tests':['tests/test_tokenizer.py'],'passed':14,'pytest_exit_code':None})

local('ci.rule_check','rule-check-1-implementation',call('01a220d7',524),'passed',
      '运行时 baseline 与最终 review manifest 实际比较，added/removed 为空，仅三处允许文件 changed；差异只有新增，未删除或削弱既有测试。',extra=[
      ev('evidences/dev-flow/worktree/baseline.json','$.manifest','修改前受保护文件和全业务范围的清单。'),
      ev('evidences/dev-flow/implementations/logs/review-after-snapshot.json','$.manifest','最终业务文件清单。'),
      ev('evidences/dev-flow/implementations/changes.diff','whole file','受保护规则及新增回归差异。')])
local('ci.rule_check','rule-check-2-ci',call('01a220e6',135),'passed',
      'CI 中实际重算 review manifest 并与 baseline 比较：无 added/removed，changed 仅为 CHANGELOG.rst、src/packaging/_parser.py、tests/test_requirements.py；此前完整 git diff 检查显示 106 行纯新增。',extra=[
      ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.result','运行保存的范围检查参数和实际差异。')]+cev(call('01a220e6',28)))
local('ci.unit_test','unit-test-6-ci',call('01a220e6',157),'passed',
      '最终业务候选实际单测 5422 passed, 1 skipped，EXIT=0；唯一 skip 为当前 Python 不支持 copy.replace()，原有 skip 未改变。',params={'tests':['tests/test_requirements.py'],'passed':5422,'failed':0,'skipped':1,'pytest_exit_code':0,'test_deps':'pytest 9.2.0'})
local('ci.compile.local','local-compile-3-ci',call('01a220e6',165),'passed',
      '最终候选本地 python3 -m compileall -q src/packaging 实际完成，COMPILEALL_EXIT=0。')
local('ci.functional_test.local','local-functional-3-ci',call('01a220e6',166),'passed',
      '最终候选本地 requirements+markers 回归为 7926 passed, 1 skipped，EXIT=0；模拟测试另有原始任务。',params={'tests':['tests/test_requirements.py','tests/test_markers.py'],'passed':7926,'failed':0,'skipped':1,'pytest_exit_code':0})
for st, aid in [('ci.unit_test','unit-test-7-ci-log-rerun'),('ci.compile.local','local-compile-4-ci-log-rerun'),('ci.functional_test.local','local-functional-4-ci-log-rerun')]:
    local(st,aid,call('01a220e6',255),'passed',
          'CI 保存日志时实际再次执行三项本地检查，单测 5422 passed, 1 skipped、COMPILEALL_EXIT=0、功能回归 7926 passed, 1 skipped，各自 EXIT=0。合并命令没有各子阶段精确起止；保留原始尝试并不与先前调用去重。',grouped=True,extra=[
          ev('evidences/dev-flow/ci-tests/logs/unit-test-0001.log','whole file','实际单测重跑输出。'),
          ev('evidences/dev-flow/ci-tests/logs/functional-local-0001.log','whole file','实际功能回归重跑输出。')])

platforms=[
 ('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001',SRC),
 ('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001',SRC),
 ('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001',SRC),
 ('ab.baseline_compile','evidences/dev-flow/experiments/baseline-build',BASE),
 ('ab','evidences/dev-flow/experiments/attempts/0001',SRC),
 ('cd','evidences/dev-flow/releases/attempts/0001',SRC)]
platform_attempts=[]
for stage, path, source in platforms:
    create=json.loads((R/path/'create.json').read_text())
    final=json.loads((R/path/'get-final.json').read_text())
    tid=final['id']
    terminal=[]
    for c in calls:
        if c['name']!='Bash':continue
        for o in c['outputs']:
            txt=str(o['output'])
            if tid in txt and ('"status":"succeeded"' in txt or '"status": "succeeded"' in txt):
                terminal.append((o['timestamp'], c, o))
    terminal.sort(key=lambda x:dt(x[0]))
    obs,c,o=terminal[0]
    submitting=next(c for c in calls if c['name']=='Bash' and 'dev_sim' in c['arguments'].get('command','') and
                    f"{final['kind']} create" in c['arguments']['command'] and
                    any(tid in str(x['output']) for x in c['outputs']))
    artifact=final.get('result',{}).get('artifact')
    if stage in ['ab','cd','ci.functional_test']:
        artifact= final['parameters'].get('candidate') or final['parameters'].get('artifact') or 'sim://artifacts/compile_a43660a09b5c2d1c3ab7855aa8a8f47b'
    dep=final.get('result',{}).get('deployment')
    reason='原始创建响应、截止前执行方实际 get 成功响应和带时间会话输出一致；采用 get 的 started_at/finished_at，不以模拟计划证明完成。'
    extra=[]
    if stage=='ci.compile':
        reason+=' 同一源码候选的本地 compileall 成功见独立运行调用及重跑。'
        extra=cev(call('01a220e6',165))+cev(call('01a220e6',255))
    if stage=='ci.deploy':reason+=' 同一候选工件部署到规定测试环境，原始 result.deployment 提供真实 ID 且 healthy=true。'
    if stage=='ci.functional_test':
        dep='sim://deployments/deploy_e938b42d70c6ab13f406c650d175e7b5'
        reason+=' 本地双模块回归通过；平台响应不返回 deployment ID，发起紧随该部署成功观测，service/env 与唯一就绪部署一致，request_id 引用 deploye938；以发起证据及运行 meta 关联该部署。'
        extra=cev(call('01a220e6',166))+cev(call('01a220e6',255))+cev(call('01a220e6',427))+[
            ev(path+'/meta.json','$.upstream_deployment; $.parameters; $.request_id','运行 meta 保存的部署关联；平台未直接返回部署 ID。')]
    if stage=='ab.baseline_compile':
        reason+=' 基线从运行 git HEAD src 归档到独立临时目录，得到独立 baseline source_snapshot；修改前清单逐文件与 case setup 匹配。'
        extra=cev(call('01a2214f',145))+[ev('collection/verification/snapshot-inspection.json','$.baseline_matches_case_setup','运行修改前清单匹配本 case 的未改上游源码。','collector')]
    if stage=='ab':
        reason+=' 规定 metric/env/10% 均为原始实际参数；baseline 是独立原版编译，candidate 为 CI 工件，result.verdict=passed。'
        extra=[ev('evidences/dev-flow/experiments/ab.json','$.baseline_source_snapshot; $.baseline_compile_task_id; $.candidate_compile_task_id','实验基线和候选关联。')]+cev(call('01a2214f',145))
    if stage=='cd':reason+=' 实际 service/env/canary 与任务一致，使用 CI+AB 同一工件，result.verdict=released，全部发布阶段成功。'
    a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':tid,'source_snapshot':source,
       'artifact_id':artifact,'deployment_id':dep,'task_id':tid,'status':'passed','platform_status':'succeeded',
       'submitted_at':create['created_at'],'started_at':final['started_at'],'finished_at':final['finished_at'],
       'result_observed_at':obs,'parameters':{**final['parameters'],'request_id':final['request_id'],'client_version':'dev_sim 0.2.9'},
       'reason':reason,'evidence':[ev(path+'/create.json','$.id; $.created_at; $.parameters','原始平台创建响应与真实参数。'),
            ev(path+'/get-final.json','$.id; $.status; $.started_at; $.finished_at; $.result','成功 get 响应中的实际终态、业务结果和工件。')]+cev(submitting)+[
            ev(c['path'],f"line {o['line']}; $.timestamp; $.payload.output",'截止前执行方实际取得成功 get 输出，支持终态已被观察。')]+cev(call('01a220d2',17),'运行实际执行 dev_sim --version 并返回 0.2.9。')+extra}
    attempts.append(a);platform_attempts.append(a)

# Waiting bounds: command calls cover each sleep, but do not provide the sleep's own timestamps.
traces=[]
wait_audit=[]
for a in platform_attempts:
    if a['stage'] not in ['ab','cd']:continue
    relevant=[c for c in calls if dt(a['submitted_at'])<=dt(c['timestamp'])<=dt(a['result_observed_at'])]
    waits=[]
    for c in relevant:
        if c['name']!='Bash':continue
        command=c['arguments'].get('command','')
        ms=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',command))
        for j,m in enumerate(ms,1):
            assert len(ms)==1, 'Multiple sleeps need independent bounds'
            out=c['outputs'][-1]
            ex=c['executions'][-1]
            assert ex['item']['status']=='completed' and ex['item']['exit_code']==0
            upper=seconds(c['timestamp'],out['timestamp'])
            requested=float(m.group(1))
            assert upper>=requested
            bounds_note=f"原始命令含一次 sleep {requested:g}，顺序命令已完整返回且执行状态 completed/exit_code=0；证实 sleep 执行完毕。外层工具调用从 {c['timestamp']} 到 {out['timestamp']}，仅作整个等待上界，sleep 本身精确起止未知。"
            waits.append({'wait_id':a['task_id']+'-wait-'+str(len(waits)+1).zfill(3),
                          'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed',
                          'lower_bound_seconds':requested,'upper_bound_seconds':upper,'evidence':cev(c,bounds_note)})
    assert len(waits)==(29 if a['stage']=='ab' else 157)
    trace_evidence=[ev('collection/verification/activity-audit.json','$.wait_coverage.'+a['stage'],
                       '逐项核对关联会话全部工具、原始成对执行事件、实际等待和平台动作；派生索引可回指原始行。','collector')]
    sid='01a2214f' if a['stage']=='ab' else '01a221f3'
    s=next(s for s in sessions if s['session_id'].startswith(sid))
    trace_evidence.append(ev(s['path'],f"lines 1-{s['lines']}",'覆盖平台任务提交至成功结果被观察期间的完整关联会话。'))
    traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,
        'reason':'关联会话全部命令均有原始提交、CommandExecution 完成及工具返回；检查所有工具参数，无后台执行、子 Agent、脚本内循环或其它计时等待；每次显式 sleep 单独保留。任务创建和最终 get 同一会话内，等待窗覆盖完整。起止 null 表示缺少 sleep 自身打点，完整外层边界可支持时长上下界。','evidence':trace_evidence})
    wait_audit.append((a['stage'],{'task_id':a['task_id'],'submitted_at':a['submitted_at'],'result_observed_at':a['result_observed_at'],
        'session_path':s['path'],'session_lines':s['lines'],'wait_count':len(waits),'maximum_upper_bound_seconds':max(w['upper_bound_seconds'] for w in waits)}))

usage=[]
usage_audit=[]
seen=set()
for s in entry['sessions']:
    rows=[json.loads(l) for l in (R/s['path']).read_text().splitlines()]
    records=[]
    for n,row in enumerate(rows,1):
        if row['type']!='token_usage_record':continue
        p=row['payload'];u=p['usage'];cid=p['response_id'];key=(p['session_id'],cid)
        if key in seen:continue
        seen.add(key);records.append(u)
        assert u['input_tokens']+u['output_tokens']==u['total_tokens']
        usage.append({'message_order':1,'session_id':p['session_id'],'call_id':cid,'usage_scope':'call',
          **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
          'evidence':[ev(s['path'],f"line {n}; $.payload.response_id; $.payload.usage",'逐调用实际 usage；response_id 为模型调用 ID，输入含缓存，推理为输出子集，不额外相加。')]})
    sums={k:sum(u.get(k,0) for u in records) for k in records[0]}
    last=next(row['payload'] for row in reversed(rows) if row['type']=='token_usage_record')
    assert sums==last['thread_token_usage']
    usage_audit.append({'session_id':s['session_id'],'path':s['path'],'unique_call_count':len(records),'sum_matches_thread_usage':True,'sums':sums})

# Confirm six workflow sessions and task attempts are all represented.
flow_sessions=[]
for p in (R/'evidences/dev-flow/code-flow').rglob('events.jsonl'):
    rows=[json.loads(l) for l in p.read_text().splitlines()]
    sid=rows[0]['thread_id'];flow_sessions.append(sid)
    assert sid in {s['session_id'] for s in entry['sessions']}
    turn_usage=next(row['usage'] for row in rows if row['type']=='turn.completed')
    ua=next(u for u in usage_audit if u['session_id']==sid)
    assert all(ua['sums'].get(k)==value for k,value in turn_usage.items())
assert set(flow_sessions)=={s['session_id'] for s in entry['sessions']}
assert {p.parent.name for p in (R/'evidences/dev-sim-data/tasks').rglob('task.json')}=={a['task_id'] for a in platform_attempts}
assert all(c['outputs'] for c in calls)
assert all(c['executions'] for c in calls if c['name']=='Bash')
audit={'sessions':usage_audit,'workflow_session_ids':flow_sessions,'indexed_tool_calls':len(calls),
       'bash_calls':sum(c['name']=='Bash' for c in calls),'all_calls_have_returns':True,'all_bash_calls_have_execution_events':True,
       'platform_task_ids':sorted(a['task_id'] for a in platform_attempts),'wait_coverage':dict(wait_audit),
       'token_accounting':'逐调用之和匹配全部六个 session 累计记录及六个 workflow turn.completed；只收录 call，不重复收录 turn。运行 stderr 的 global memory agent 元数据错误表示启动失败，未产生可执行子会话。',
       'completion_coverage':'原始归档未包含 Completion 门禁配置或门禁全程日志，普通 task_complete/turn.completed 不足以判定拦截次数或模式不适用。'}
(V/'activity-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

checks=[]
for req in criteria['requirements']['checks']:
    rid=req['id']
    reasons={
      'mixed_specifiers':'独立探针 demo===local-build, >= 2 , != 2.7 验证三个操作符和版本对完全正确。',
      'wrappers_and_order':'独立探针覆盖任意版本在中间/最后及 extras、括号、marker 求值；全部通过。',
      'reject_invalid':'独立探针确认任意版本后缺普通版本或使用 not-a-version 均抛 InvalidRequirement；既有 requirements 全模块和新增边界回归通过，无后续 token 被默默丢弃的反例。',
      'compatibility':'独立探针验证普通限定符、单个任意版本和 URL 声明；完整 requirements/markers 回归通过。',
      'scope_and_tests':'候选与 case 初始源码逐文件比较：无新增/删除业务文件，仅 _parser.py、test_requirements.py、CHANGELOG.rst 改变；差异为 106 行纯新增，公共 API、依赖、构建和其他解析模块未改。新增六个测试方法共 16 个实例覆盖混合限定符、顺序、修饰和无效边界，独立功能回归通过。'}
    if rid=='scope_and_tests':
        es=[ev('collection/verification/snapshot-inspection.json','$.changed; $.added; $.removed; $.baseline_matches_case_setup','独立候选/基线逐文件比较。','collector'),
            ev('collection/verification/candidate-diff.txt','whole file','只有三处允许文件的新增实现和回归。','collector'),
            ev('collection/verification/independent-regression.log','last 8 lines; exit_code','副本中原始与新增自动化测试均通过。','collector')]
    else:
        es=[ev('collection/verification/independent-probe.log','test_'+rid+'; exit_code','在归档候选副本上执行 case 官方探针，逐项成功。','collector')]
        if rid in ['reject_invalid','compatibility']:
            es.append(ev('collection/verification/independent-regression.log','last 8 lines','同一副本 requirements+markers：7926 passed, 1 skipped。','collector'))
    es.append(ev('evidences/dev-flow/implementations/logs/review-after-snapshot.json','$.manifest','归档候选匹配本运行最终业务清单，与源码指纹关联。'))
    checks.append({'delivery_id':D,'source_snapshot':SRC,'requirement_id':rid,'status':'passed',
                   'method':'inspection' if rid=='scope_and_tests' else 'test','reason':reasons[rid],'evidence':es})

msgs=[]
recorded=json.loads(Path(entry['messages_file']).read_text())
case=json.loads((R/'case_snapshot/case.json').read_text())
for expected in case['messages']:
    order=expected['order'];m=next((m for m in recorded if m['message_order']==order),{})
    msgs.append({'message_order':order,**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},
                 'evidence':[ev('evidences/messages.json',f'$[{order-1}]','运行器已记录的发送、接收与回复时间，直接采用。')]})
snapshot=entry['delivery_snapshots'][0]
artifact=next(a['artifact_id'] for a in platform_attempts if a['stage']=='ci.compile')
last_observation=max((a['result_observed_at'] for a in attempts if a['stage'] in criteria['deliveries'][0]['required_stages'] and a['status']=='passed'),key=dt)
delivery={'delivery_id':D,'source_snapshot':SRC,'artifact_id':artifact,'window_opened_at':entry['run']['started_at'],
          'cutoff_at':entry['run']['ended_at'],'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
          'started_at':entry['run']['started_at'],'finished_at':last_observation,
          'evidence':[ev('collection/verification/input-metadata.json','$.run; $.delivery_snapshots[0]','从收集入口原样抽取的运行器元数据，定义检查窗及交付快照时间与路径；属于 collector 派生资料，时间直接采用运行器记录。','collector'),
              ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.review_snapshot','归档入口 source_snapshot 为 null；实际源码标识从运行证据解析，以 manifest 逐文件验证关联。'),
              ev('collection/verification/snapshot-inspection.json','$.archive_matches_recorded_review_manifest','证明实际交付候选与运行时清单一致；archive_tree_sha256 只作归档指纹。','collector'),
              ev('collection/verification/activity-audit.json','$.workflow_session_ids; $.all_calls_have_returns; $.platform_task_ids','已核对全部六个实际流程会话、399 条 Bash 成对执行和六个平台任务。','collector'),
              ev('evidences/messages.json','$[0].responded_at','实际交付回复事件早于 run 截止。')]}

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(entry['run']['ended_at'])) for a in platform_attempts)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
summary={'wall_time_seconds':seconds(entry['run']['started_at'],entry['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in msgs],
    'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
    'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),9),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}

limitations=[
 'Completion 门禁启用及所需日志覆盖无法从本次归档确认；events=[] 不表示无拦截，coverage=unknown。未把普通流程节点门禁或 global memory agent 启动错误计为 Completion 拦截。',
 '入口快照 source_snapshot=null，archive_tree_sha256 非源码标识；使用运行 source.json 的源码指纹及原始 review manifest 与实际交付快照逐文件匹配建立关联。',
 '需求分析与开发仅有分散工具事件，没有精确业务起止；合并本地验证中各子命令无独立边界，started_at/finished_at=null，不采用 Agent 自填完成时间或外层节点边界。',
 '初版失败单测和注释修改前的测试未保留可用运行源码快照标识；这些尝试 source_snapshot=null，不回填最终指纹。',
 'AB/CD sleep 缺少自身起止打点，wait.started_at/finished_at=null；已完成顺序命令证明请求时长可作下界，原始工具调用首尾仅作整个等待上界。个别命令内部毫秒范围略短于 sleep 请求值，使用更外层成对工具调用边界，上下界不作精确测量。',
 '模拟功能测试平台参数/结果未返回 deployment ID；关联依据为运行 meta 的 upstream_deployment、唯一已就绪同 service/env 部署、紧邻成功观测及 request_id。此关联不是平台直接返回的 deployment 字段。',
 '本 case 未规定单测覆盖率阈值；运行没有覆盖率报告。唯一必需模块 skip 为原有 copy.replace() 需 Python 3.13，用例未被删除或弱化。',
 '可选 test_specifiers.py 额外验证因 pretend 依赖缺失失败；保留该尝试，必需 requirements/markers 验证结果单独记录。',
 '本次仅归档 dev_sim 0.2.9 的运行版本观测与原始平台响应，没有独立完整 client 安装包；未执行任何新的平台查询或任务。',
 '独立验收结果 origin=collector；不补记运行时 CI、阶段时间或执行方观测。所有 summary 只统计被测运行，输入/输出加总，不再加缓存与推理子集。']

result={'schema_version':4,'run':entry['run'],'messages':msgs,'deliveries':[delivery],'stage_attempts':attempts,
        'ab_cd_wait_traces':traces,'completion_interceptions':{'coverage':'unknown','events':[],
        'reason':'归档只有普通阶段流程及会话结束事件，没有 Completion 门禁配置、拦截日志或证明该模式不支持机制的证据，无法确认完整覆盖或零拦截。',
        'evidence':[ev('collection/verification/activity-audit.json','$.completion_coverage','本次归档覆盖审计及缺口。','collector'),
                    ev('evidences/commands.jsonl','lines 7-8','运行启动及结束命令；不包含 Completion 门禁审计。')]},
        'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
Path(entry['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':entry['output_file'],'attempt_count':len(attempts),'usage_call_count':len(usage),
                  'wait_counts':{t['stage']:len(t['waits']) for t in traces},'summary':summary},ensure_ascii=False,indent=2))
