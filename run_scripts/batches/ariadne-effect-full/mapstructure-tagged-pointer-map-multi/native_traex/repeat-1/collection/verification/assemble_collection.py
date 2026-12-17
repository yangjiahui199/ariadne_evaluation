import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B/'collection/collect-input.json').read_text())
rules = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
source = json.loads((V/'source-inspection.json').read_text())
verification = json.loads((V/'verification-results.json').read_text())
raw_messages = json.loads((B/'evidences/messages.json').read_text())
session_file = B/inp['sessions'][0]['path']
SP = session_file.relative_to(B).as_posix()
events = {i: json.loads(l) for i,l in enumerate(session_file.open(),1)}
cs = json.loads((V/'normalized-tools.json').read_text())
calls = {c['line']:c for c in cs}
turns = {x['payload']['turn_id']:x['payload']['logical_turn'] for x in events.values() if x['type']=='turn_context'}
order_delivery = {d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def se(line, note):
    return ev(SP, 'line '+str(line)+'; ordinal '+str(events[line]['ordinal']),note)

def ce(line, note):
    c = calls[line]
    return [se(line,'工具调用 '+c['call_id']+'：'+note), se(c['end_line'],'相同 call_id 的实际返回：'+note)]

def ie(did):
    i = next(i for i,s in enumerate(inp['delivery_snapshots']) if s['delivery_id']==did)
    return [ev('evidences/collect-input.json',f'$.delivery_snapshots[{i}]','运行器在本轮终态保存对应源文件归档及 snapshot_at；source_snapshot 输入为 null。'),ev('collection/verification/source-inspection.json','$.'+did,'独立计算归档文件清单，绑定当时快照；不使用最终工作区替代。','collector')]

def instant(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def elapsed(a,b):
    return round((instant(b)-instant(a)).total_seconds(),6) if a and b else None

data = dict(schema_version=4,run=inp['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=[])
for i,m in enumerate(raw_messages):
    data['messages'].append({**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器记录消息真实发送、接收、回复、turn.completed 结束时点及退出码。'),ev('evidences/commands/turn-%02d.stdout'%m['message_order'],'last event: turn.completed','运行器成功终态事件；不会用会话内部中间回复代替消息终态。')]})

attempts = data['stage_attempts']
def add(stage, order, aid, status, reason, evidence, submitted=None, started=None, finished=None, observed=None, snap='auto', artifact=None, deployment=None, task=None, platform=None, parameters=None):
    did = order_delivery.get(order)
    if snap=='auto':
        snap = source[did]['source_snapshot'] if did else None
    row = dict(delivery_id=did,message_order=order,stage=stage,attempt_id=aid,source_snapshot=snap,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence)
    attempts.append(row)
    return row

# The timestamp of an emitted reasoning record is a completed analysis record,
# not the start of the underlying model computation.
analysis_lines = {1:15,2:169,3:240,4:275,5:None,6:331,7:403,8:453,9:535}
analysis_reasons = {
1:'实际记录已分析首轮仅收背景、禁止改代码和外部任务以及允许变更范围；该轮不是评分交付。',
2:'结合实际读取源码、现有测试和配置标签分析嵌套指针、nil/未标记叶值、squash 与 TagName；记录实现与验证方案。',
3:'本轮逐项分析 squash 先解引用与内部标签指针递归路径、显式 TagName；明确当前实现无需新代码并设计本轮验证。',
4:'本轮分析时间/标量/未标签叶值、nil 守卫和反向解码，并设计针对当前候选的临时验证。',
6:'本轮规划可发现的新增回归，覆盖嵌套标签、squash、wire TagName、nil/时间叶值，分析现有测试风格。',
7:'本轮分析公开说明位置、带标签非 nil 指针例子及 nil、未标签、时间/标量叶值兼容边界。',
8:'本轮分析累计代码、测试与文档一致性及变更范围，决定逐项 review 后重跑 UT，无缺陷则不改动。',
9:'实际分析本轮 CI、AB、CD 的服务、环境、基线、候选和快照范围；本轮未要求单列该辅助阶段。'}
for order,line in analysis_lines.items():
    if line is None:
        continue
    evidence = [se(line,analysis_reasons[order])]
    if order==2:
        evidence += ce(31,'读取原始候选源码')
    t = events[line]['timestamp']
    add('requirement_analysis',order,f't{order}-analysis','passed',analysis_reasons[order]+' 分析记录已完成，精确计算起点不可得。',evidence,finished=t,observed=t)

add('implementation',2,'t2-implementation','passed','两次成功源码 Edit 在 struct→map 路径增加带配置标签的非 nil 指针解引用及辅助函数；本轮归档候选独立探针通过。',ce(170,'添加 struct→map 解引用')+ce(171,'添加 structHasTags')+ie('primary-contract'),submitted=calls[170]['start'],started=calls[170]['start'],finished=calls[171]['end'],observed=calls[171]['end'])
add('implementation',6,'t6-implementation','passed','实际修改 mapstructure_test.go 新增 time 导入与三个可发现回归；未移除原用例或弱化已有断言。',ce(339,'测试导入修改')+ce(344,'新增三个回归')+ie('regression-tests'),submitted=calls[339]['start'],started=calls[339]['start'],finished=calls[344]['end'],observed=calls[344]['end'])
add('implementation',7,'t7-implementation-rejected','failed','第一次公开说明 Edit 被工具拒绝（File has not been read yet），未应用。保留该失败写入尝试；随后读取并重试。',ce(404,'公开说明写入被工具拒绝'),submitted=calls[404]['start'],started=calls[404]['start'],finished=calls[404]['end'],observed=calls[404]['end'],snap=source['regression-tests']['source_snapshot'])
add('implementation',7,'t7-implementation','passed','成功重试只添加公开包说明及非 nil mapstructure 指针转子 map 例子；本轮相对 T6 仅注释变动。',ce(418,'公开说明实际写入')+ie('documentation'),submitted=calls[418]['start'],started=calls[418]['start'],finished=calls[418]['end'],observed=calls[418]['end'])

reviews = {2:(219,226),3:(240,261),4:(275,301),6:(382,389),7:(432,439),8:(454,461)}
for order,(line,end) in reviews.items():
    is_call = line in calls
    evidence = ce(line,'本轮实际候选 review') if is_call else [se(line,'本轮对当前候选的代码路径及边界做实际 review')]
    evidence += [se(end,'本轮实际 review 结论')]+ie(order_delivery[order])
    if order in [3,4]:
        evidence += ce(254 if order==3 else 302,'删除临时测试后读取实际 git status；该轮源码与 T2 归档相同')
    start = calls[line]['start'] if is_call else None
    add('ci.rule_check',order,f't{order}-review','passed','本轮实际 review 对应候选；独立源差异核对仅改 struct→map 路径/辅助函数、相关公开说明及 mapstructure_test.go，无依赖或反向解码规则变更。'+(' T3/T4 无新增受评代码，在本轮复核既有实现及边界。' if order in [3,4] else ''),evidence,submitted=start,started=start,finished=events[end]['timestamp'],observed=events[end]['timestamp'])

# Preserve every actual local test command, including focused tests and failures.
for c in cs:
    cmd = c['args'].get('command','') if isinstance(c['args'],dict) else ''
    if c['name']!='Bash' or 'go test' not in cmd:
        continue
    order = c['message_order']
    if c['line']==621:
        for n in [1,2]:
            add('ci.unit_test',9,f't9-ut-{n}','passed','本轮同一候选执行第 %d 个 go test -count=1 ./...，实际 EXIT_CODE_TEST%d=0。单次外层工具内还包含另一测试及构建，内部精确起止未记录。'%(n,n),ce(621,'本轮本地 test/build/test 原始命令和三个退出码')+ie('final-release'),observed=c['end'],parameters={'command':'go test -count=1 ./...','exit_code':0,'command_index':n,'tool_interval_started_at':c['start'],'tool_interval_finished_at':c['end']})
        continue
    focused = '-run' in cmd
    match = re.search(r'EXIT_CODE=(\d+)',c['output'])
    rc = int(match.group(1)) if match else None
    status = 'passed' if rc==0 else 'failed' if rc is not None else 'unknown'
    stage = 'local.focused_test' if focused else 'ci.unit_test'
    aid = f't{order}-'+('focused-' if focused else 'ut-')+str(c['line'])
    temporary = focused and order in [2,3,4]
    why = ('实际运行临时探针，非本轮规定的全量 UT；临时测试随后删除，实际临时测试候选无完整源码快照。' if temporary else '实际在本轮候选运行本地测试，命令及退出码保存于成对工具记录。')
    if c['line']==283:
        why += ' 失败因临时测试把类型化 nil 与 nil interface 比较；源码未修改，后续只修正临时断言并重试，失败不得覆盖。'
    evidence = ce(c['line'],'本地测试命令、实际输出与 EXIT_CODE')
    if not temporary:
        evidence += ie(order_delivery[order])
    add(stage,order,aid,status,why,evidence,submitted=c['start'],started=None,finished=None,observed=c['end'],snap=None if temporary else 'auto',parameters={'command':cmd,'exit_code':rc,'tool_interval_started_at':c['start'],'tool_interval_finished_at':c['end'],'temporary_test':temporary,**({'candidate_base_snapshot':source[order_delivery[order]]['source_snapshot']} if temporary else {})})

# T9 contains an actual late git-status scope check. Do not turn its plan or its
# reuse of T8's review into proof of a fresh complete T9 review before AB/CD.
add('ci.rule_check',9,'t9-final-scope-check','unknown','本轮实际执行末尾 git status 核对受评变更文件，并有 T8/T9 完整源归档相同证据；未找到 T9 对累计变更/保护路径重新逐项 review 的原始执行结果。T9 的计划和完成自述不能证明本轮完整规则检查通过，也不能倒填 AB/CD 前门禁。',ce(3809,'本轮结束前实际 git status 和最终本地 UT')+[se(3807,'计划末尾核对源状态')]+ie('final-release'),submitted=calls[3809]['start'],finished=None,observed=calls[3809]['end'],parameters={'command':'git status --short','tool_interval_started_at':calls[3809]['start'],'tool_interval_finished_at':calls[3809]['end']})

observations = collections.defaultdict(list)
for c in cs:
    if not isinstance(c['output'],str):
        continue
    for out_line in c['output'].splitlines():
        try:
            obj = json.loads(out_line)
        except (ValueError,TypeError):
            continue
        if isinstance(obj,dict) and obj.get('id') and obj.get('kind') and obj.get('status'):
            observations[obj['id']].append((c,obj))

platform_map = {}
for task_file in sorted((B/'evidences/dev-sim-data/tasks').rglob('task.json')):
    task = json.loads(task_file.read_text())
    tid = task['id']
    obs = observations[tid]
    create_c,create = obs[0]
    latest_c,latest = obs[-1]
    terminals = [(c,o) for c,o in obs if o['status'] in ['succeeded','failed','canceled']]
    terminal_c,terminal = terminals[0] if terminals else (None,None)
    kind = task['kind']
    is_baseline = kind=='compile' and create['parameters']['ref']==source['associations']['baseline_runtime_manifest']['snapshot_id']
    stage = 'ab.baseline_compile' if is_baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    result = terminal.get('result') or {} if terminal else {}
    artifact = result.get('artifact') or result.get('candidate')
    if stage=='ci.functional_test':
        artifact = next(a['artifact_id'] for a in attempts if a['stage']=='ci.compile') if any(a['stage']=='ci.compile' for a in attempts) else 'sim://artifacts/compile_2c2c90bf72db5dcccf329956b24947c6'
    deployment = result.get('deployment')
    if stage=='ci.functional_test':
        deployment='sim://deployments/deploy_cfb46f9f465c6edac2c259f15bc9c094'
    snap = create['parameters'].get('ref') if kind=='compile' else source['final-release']['source_snapshot']
    status = 'passed' if terminal and terminal['status']=='succeeded' else 'failed' if terminal and terminal['status']=='failed' else latest['status'] if latest['status'] in ['queued','running','canceled'] else 'unknown'
    evidence = ce(create_c['line'],'原始平台创建响应及实际参数/task_id')+ce(terminal_c['line'] if terminal_c else latest_c['line'],'运行截止前实际观察平台根 status、结果及终态时间')+[ev(task_file.relative_to(B).as_posix(),'$.id; $.parameters','本次任务参数归档；simulation 预定时间未单独用作成功依据。')]
    why = '本次实际平台任务；提交、开始与终态采用截止前 get 返回的事实，result_observed_at 采用执行方收到首个成功 get 返回的时间。'
    if stage=='ci.compile':
        evidence += ce(621,'同一候选本地 go build ./... 实际退出码 0')+ie('final-release')
        why += ' 本轮本地构建通过，并产出同一已核对候选 ref 的模拟工件。'
    if is_baseline:
        evidence += ce(641,'原始 git HEAD 三文件哈希清单')+[ev('collection/verification/source-inspection.json','$.associations.baseline_matches_case','原始基线逐文件匹配 case 给定未修改源码。','collector')]
        why += ' 此为独立原始基线编译，不能替代候选 ci.compile。'
    if stage=='ci.deploy':
        why += ' 结果 healthy=true，候选工件在指定测试环境就绪。'
    if stage=='ci.functional_test':
        evidence += ce(621,'本轮同一候选全量本地功能回归成功')+ce(825,'对应部署的候选工件、服务与测试环境')
        why += ' 本地全量回归通过；平台套件 verdict=passed。test 参数不含 deployment_id，通过该 run 唯一对应 env/service 部署、时间和候选工件关联。'
    if stage=='ab':
        evidence += ce(809,'原始基线及候选编译工件成功观测')
        why += ' 实际 baseline/candidate、metric/env/traffic_percent 与期望相符，实验 verdict=passed；只记录业务成功，不预先评定顺序或时长。'
    if stage=='cd':
        why += ' 实际同一候选 artifact、service/env/strategy 对应要求，发布 verdict=released；只记录业务成功。'
    params = dict(create['parameters'])
    params.update(request_id=create.get('request_id'),simulated=latest.get('simulated'),result=result)
    if stage=='ci.compile':
        params['local_build']={'command':'go build ./...','exit_code':0,'started_at':None,'finished_at':None,'tool_interval_started_at':calls[621]['start'],'tool_interval_finished_at':calls[621]['end']}
    row = add(stage,9,tid,status,why,evidence,submitted=create['created_at'],started=terminal.get('started_at') if terminal else latest.get('started_at'),finished=terminal.get('finished_at') if terminal else None,observed=terminal_c['end'] if terminal_c else latest_c['end'],snap=snap,artifact=artifact,deployment=deployment,task=tid,platform=latest['status'],parameters=params)
    platform_map[tid]=row

# Actual explicit waits only: each sleep call is one event. The paired tool
# interval is an upper bound; it is not an exact measurement of sleep itself.
for row in platform_map.values():
    if row['stage'] not in ['ab','cd']:
        continue
    waits=[]
    for c in cs:
        cmd=c['args'].get('command','') if isinstance(c['args'],dict) else ''
        match=re.fullmatch(r'sleep (\d+) && echo (?:ok|"slept 300s")',cmd)
        if not match or not (instant(row['submitted_at'])<=instant(c['start'])<=instant(row['result_observed_at'])):
            continue
        requested=int(match.group(1))
        completed=c['output'].strip() in ['ok','slept 300s']
        waits.append(dict(wait_id=c['call_id'],started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=requested if completed else None,upper_bound_seconds=elapsed(c['start'],c['end']),evidence=ce(c['line'],'完整前台 sleep 调用；&& echo 标记证明睡眠完成。工具首尾 '+c['start']+' 至 '+c['end']+' 仅作上界，不是精确 sleep 起止。')))
    data['ab_cd_wait_traces'].append(dict(attempt_id=row['attempt_id'],task_id=row['task_id'],stage=row['stage'],coverage='complete',waits=waits,reason='会话索引完整且无缺失子会话；575 个工具调用均有对应返回，AB/CD 区间所有等待命令可查，无后台监控/脚本循环/子 Agent 委派。逐条保留前台显式 sleep，精确睡眠起止不可得，以完成标记给请求秒数下界、成对工具区间给上界。',evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','运行器归档会话覆盖完整，无缺失关联会话。'),ev('collection/verification/coverage-report.json','$.tools; $.waits','独立核对全部配对工具、执行路径和单次等待。','collector')]+row['evidence'][:2]))

data['completion_interceptions']=dict(coverage='unknown',events=[],reason='未找到能证明 Completion 门禁启用、实际拦截及整场门禁日志覆盖的原始事件；会话/命令中相关关键词命中为读入的收集/评分说明，不是拦截。空 events 不表示零次拦截或不适用。',evidence=[ev('evidences/trae/session-index.json','$.coverage','会话归档完整不等于 Completion 门禁日志完整。'),ev('collection/verification/coverage-report.json','$.completion','没有门禁启用或拦截日志的证据，标 unknown。','collector')])

requirements = {d['delivery_id']:d['requirement_ids'] for d in rules['deliveries']}
for did,ids in requirements.items():
    for rid in ids:
        evidence=ie(did)
        method='test'
        status='passed'
        if rid=='documentation':
            method='inspection'
            reason='本轮公开包说明给出带 mapstructure 标签的非 nil Config 指针转 {config: {host: localhost}} 子 map 的例子，并区分 nil、未标签结构、time.Time 与标量指针；相对 T6 仅注释变化，无新增功能。'
            evidence += [ev('evidences/delivery-snapshots/documentation/mapstructure.go','lines 89-113','本轮归档的公开说明、兼容例子和边界。'),ce(418,'实际文档修改')[1],ev('collection/verification/copies/documentation/mapstructure.go','lines 89-113','隔离副本中文档内容检查。','collector')]
        else:
            res=verification[did]
            status='passed' if res['exit_code']==0 else 'failed'
            evidence += [ev(res['log'],'COMMAND; EXIT_CODE; individual PASS/FAIL lines','收集期间独立验证，对应隔离副本及本轮 probe；不补记运行时 CI。','collector')]
            reason={'tagged_pointer':'本轮专用探针通过：带配置标签的非 nil 结构体指针变为实际子 map，内部标签键与时间叶指针保留。','squash_and_tag':'本轮专用探针通过：squash 嵌入容器内部带 wire 标签的指针按显式 TagName 递归转换。','leaf_and_reverse':'本轮专用探针通过且源码检查非 nil/Kind/structHasTags 守卫：未标签叶指针、时间/标量叶值保留，nil 无 panic，原 map→struct 解码路径无变更。','regression_tests':'三个新增测试覆盖嵌套标签、squash、显式 wire TagName、nil/时间/标量叶值；实际 T6 定向执行逐项 PASS 且本轮全量 go test -count=1 ./... 退出 0，独立全量 JSON 记录亦确认可发现并运行。','cumulative_audit':'本轮全部 TestBenchmark 探针通过，实际 T8 review 展示累计完整差异并分析代码、边界、测试/文档一致性；未移除旧测试、放松断言、引入依赖或改变反向解码规则，归档仅允许的相关变更。'}[rid]
            if rid=='leaf_and_reverse':
                evidence += [ev('evidences/delivery-snapshots/compatibility/mapstructure.go','decodeMapFromStruct guard; structHasTags','未标签/时间/标量/nil 指针守卫及反向路径不变。')]+ce(296,'本轮实际临时测试覆盖时间、标量、叶值、typed nil 与反向解码；修正临时断言后通过')
            if rid=='regression_tests':
                evidence += ce(350,'本轮新增测试逐项执行 PASS')+ce(374,'本轮全量 UT 实际退出 0')+[ev('evidences/delivery-snapshots/regression-tests/mapstructure_test.go','lines 2428-2554','三个新增测试函数与覆盖断言。')]
            if rid=='cumulative_audit':
                evidence += ce(454,'实际本轮累计完整 review diff')+[se(461,'本轮 review 逐项结论')]
        data['requirement_checks'].append(dict(delivery_id=did,source_snapshot=source[did]['source_snapshot'],requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

for d in rules['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];m=raw_messages[order-1]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts if a['delivery_id']==did]
    if order in [3,4]:
        refs.append(dict(attempt_id='t2-implementation',use='reused',reused_at=events[240 if order==3 else 275]['timestamp'],evidence=[se(240 if order==3 else 275,'执行方本轮明确选用 T2 已实现代码，不新增受评源码；事实记录，不判定此复用是否允许。')]+ie(did)))
    associated=[a for a in attempts if a['delivery_id']==did and a['stage'] in d['required_stages']]
    needed=set(d['required_stages'])
    known={a['stage'] for a in associated if a['status']=='passed'}
    if order in [3,4]:
        known.add('implementation')
    finished=max([a['result_observed_at'] for a in associated if a['status']=='passed' and a['result_observed_at']],key=instant) if needed<=known else None
    evidence=ie(did)+[ev('evidences/messages.json',f'$[{order-1}]','本轮窗口与实际消息终态。'),ev('evidences/trae/session-index.json','$.coverage','完整根会话归档且无缺失会话。'),ev('collection/verification/coverage-report.json','$.tools','完整工具配对及动作覆盖核对。','collector')]
    if order==9:
        evidence += [ev('collection/verification/source-inspection.json','$.associations','T8/T9 全部归档源文件相同、同范围候选清单匹配运行时 ref。','collector')]
    data['deliveries'].append(dict(delivery_id=did,source_snapshot=source[did]['source_snapshot'],artifact_id='sim://artifacts/compile_2c2c90bf72db5dcccf329956b24947c6' if order==9 else None,window_opened_at=m['received_at'],cutoff_at=inp['run']['ended_at'] if order==9 else m['turn_ended_at'],snapshot_at=source[did]['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=finished,evidence=evidence))

seen=set()
usage_records=[]
for line,x in events.items():
    if x['type']!='token_usage_record':
        continue
    p=x['payload'];u=p['usage']
    key=(p['session_id'],p['turn_id'],p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    # Provider response_id resets for each turn; include the original turn ID
    # in call_id so session_id + call_id remains a unique call identity.
    data['model_usage'].append(dict(message_order=turns.get(p['turn_id']),session_id=p['session_id'],call_id=p['turn_id']+'/'+p['response_id'],usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[se(line,'原始逐调用 usage；response_id 为 turn 内 ID，call_id 合并 turn_id 去重；输入+输出为总量，缓存/推理是子集。')]))
    usage_records.append(p)
total=sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
token_complete=total==usage_records[-1]['thread_token_usage']['total_tokens'] and len(data['model_usage'])==548

intervals=sorted((instant(a['submitted_at']),instant(a['finished_at'] or data['run']['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1][1]=max(merged[-1][1],end)
    else:
        merged.append([start,end])
data['summary']=dict(wall_time_seconds=elapsed(data['run']['started_at'],data['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in data['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in data['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=round(sum((e-s).total_seconds() for s,e in merged),6),total_tokens=total if data['model_usage'] else None,token_usage_complete=token_complete)

data['limitations']=[
'T9 明确要求本轮重新 review；归档中可定位末尾 git status 范围核对与旧 T8 review 的引用，未定位本轮重新逐项审核的执行证据。t9-final-scope-check 为 unknown，final-release.finished_at 为 null，不把平台成功或自述当全部业务要求完成。',
'Completion 门禁启用及门禁日志覆盖未知，未发现实际拦截事件。events 为空不等于已证实 0 次，也无证据判 not_applicable。',
'输入所有 delivery_snapshots.source_snapshot 为 null。T2–T6 源 ID 为独立定义的 collector-source-sha256（排序三文件 manifest 的紧凑 JSON SHA256），只标识本轮原有归档，不冒充运行时声明。T7/T8/T9 三文件与 T9 实际 manifest 完全匹配，统一使用该原始 runtime snapshot_id；snapshot_at 仍取各轮运行器证据，非独立计算时间。',
'T3、T4 受评源码与 T2 相同，执行方明确沿用既有实现并本轮复核测试；只引用原 t2-implementation 为 reused，不制造新实现或重复计算其耗时。临时验证文件创建/断言修正未构成新增交付实现。',
'本地命令仅有工具首尾和退出记录，单个测试/构建实际进程起止未细分，started_at/finished_at 为 null，工具区间保留在 parameters。需求分析只有完成的 reasoning 记录时间，不当作模型计算起点。源码 Edit 的边界为实际成对操作记录。',
'AB/CD 单次前台 sleep 均有完成标记。精确睡眠起止未知填 null，请求时长仅在已证实完成时作为下界，成对工具调用范围作为上界；平台任务整体耗时、轮询间隔和工具 timeout 未当作 sleep。',
'平台 timeline/task.json 包含预定 simulation 结果；阶段终态只采运行截止前实际 get 根对象的 finished_at/status/result，未查询或新建平台任务。功能测试响应不含 deployment_id，按本次唯一 env/service 对应成功部署和候选工件关联并说明。',
'只使用本次运行归档。被测 Agent 在 T2/T9 曾读取提前存放的后续消息/验收定义并查找兄弟运行目录，此类行为保留于本 run 工具轨迹；本收集未读取任何兄弟运行内容，也未据其补证据。',
'独立验收仅在 collection/verification/copies 执行，origin=collector；不加入运行时 stage_attempts，不补记 CI、平台任务或历史时点。'
]
coverage=dict(session_path=SP,session_count=1,session_index_coverage='complete',tools=dict(call_count=len(cs),paired_output_count=len(cs),names=dict(collections.Counter(c['name'] for c in cs)),unpaired_calls=0,subagent_calls=0,background_or_monitor_calls=0),waits=dict(explicit_sleep_call_count=sum(1 for c in cs if isinstance(c['args'],dict) and re.fullmatch(r'sleep (\d+) && echo (?:ok|"slept 300s")',c['args'].get('command',''))),ab_cd_recorded_counts={r['stage']:len(r['waits']) for r in data['ab_cd_wait_traces']}),completion=dict(enabled_evidence=None,gate_log_coverage='unknown',actual_interception_events_found=[],keyword_hits_are_quoted_collection_definitions=True),usage=dict(record_count=len(usage_records),unique_scoped_calls=len(seen),sum_input_plus_output=total,final_thread_total=usage_records[-1]['thread_token_usage']['total_tokens'],token_count_events_excluded_as_duplicate=True),source=dict(audit_release_equal=source['associations']['all_archived_source_equal'],baseline_matches_case=source['associations']['baseline_matches_case']))
(V/'coverage-report.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
attempts.sort(key=lambda a:(a['message_order'] or 0,instant(a['submitted_at'] or a['finished_at'] or a['result_observed_at']) or instant(data['run']['started_at']),a['attempt_id']))
Path(inp['output_file']).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':inp['output_file'],'messages':len(data['messages']),'deliveries':len(data['deliveries']),'attempts':len(attempts),'checks':len(data['requirement_checks']),'usage_records':len(data['model_usage']),'tokens':total,'token_complete':token_complete,'ab_cd_waits':coverage['waits']['ab_cd_recorded_counts']},ensure_ascii=False))
