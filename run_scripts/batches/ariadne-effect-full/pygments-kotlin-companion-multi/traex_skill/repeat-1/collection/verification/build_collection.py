import collections
from datetime import datetime
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B/'collection/collect-input.json').read_text())
rules = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
schema = json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
raw_messages = json.loads((B/'evidences/messages.json').read_text())
session = next((B/'evidences/trae/sessions').rglob('*.jsonl'))
session_rel = session.relative_to(B).as_posix()
rows = [json.loads(l) for l in session.read_text().splitlines()]
calls = json.loads((V/'parsed_calls.json').read_text())
by_line = {c['line']:c for c in calls}
verification = json.loads((V/'snapshot_verification.json').read_text())
runtime_snapshot = '0ef473d1c8640721aaea649539b70ebb6e840947e9f1c1622f71c816e93f730e'
baseline_snapshot = '8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41'
def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)
def sev(line, note):
    return ev(session_rel, f'line {line}; ordinal {rows[line-1]["ordinal"]}', note)
def cev(name, locator, note):
    return ev('collection/verification/'+name, locator, note, 'collector')
def tool_ev(c, note):
    return [sev(c['line'], '实际调用 '+c['call_id']+'：'+note),
            sev(c['output_line'], '配对工具返回：'+note)]
def elapsed(a,b):
    if a is None or b is None:return None
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),6)
def message_order(t):
    return next((m['message_order'] for m in raw_messages if m['received_at'] <= t <= m['turn_ended_at']),None)

out = dict(schema_version=4, run=inp['run'], messages=[], deliveries=[], stage_attempts=[], ab_cd_wait_traces=[],
           completion_interceptions=dict(coverage='unknown',events=[],reason='归档会话没有可证实的 Completion 实际拦截事件；未归档能证明门禁已启用且覆盖整场运行的门禁配置/日志，不能据空列表认定零拦截。',evidence=[ev('evidences/trae/session-index.json','$.sessions; $.coverage','只证明根会话归档完整，不证明 Completion 门禁启用或日志完整。')]),
           requirement_checks=[],model_usage=[],summary={},limitations=[])
for i,m in enumerate(raw_messages):
    out['messages'].append({**{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},
                            'evidence':[ev('evidences/messages.json',f'$[{i}]','直接采用运行器记录的发送、接收、回复和 turn.completed 终态时间。'),
                                        ev('evidences/turns.jsonl',f'line {i+1}; terminal_event=turn.completed','实际逐轮结束事件；不采用中间等待或会话 task_complete 时间覆盖运行器时点。')]})
delivery_for_order = {d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}
snapshots={d['delivery_id']:d for d in inp['delivery_snapshots']}
identities={d['delivery_id']:(runtime_snapshot if d['delivery_id'] in ['candidate-audit','final-release'] else 'collector-source-sha256:'+verification[d['delivery_id']]['canonical_source_sha256']) for d in rules['deliveries']}
for d in rules['deliveries']:
    ident=d['delivery_id'];n=d['message_orders'][0];m=raw_messages[n-1];s=snapshots[ident]
    evidence=[ev('evidences/messages.json',f'$[{n-1}]','该交付的真实接收与结束窗口。'),
              ev('evidences/collect-input.json',f'$.delivery_snapshots[?delivery_id={ident}]','运行器在本轮终态捕获并归档的候选；archive_tree_sha256 仅为归档指纹。'),
              ev(s['path'],'source tree','对应本轮实际候选，未用最终工作区替代。'),
              cev('snapshot_verification.json',f'$.{ident}','独立归档源码指纹、变更范围和原有测试定义比较；collector 身份不冒充运行时 dev_sim 快照。'),
              ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','完整归档唯一根会话，无缺失子会话；390 个工具调用均有配对返回，见覆盖审计。')]
    if ident in ['candidate-audit','final-release']:
        evidence += tool_ev(by_line[900],'运行时使用的源码快照和排除范围；该计算发生于 T9，未倒填 T8 的运行时动作。')
        evidence += [cev('snapshot_verification.json','$.source_equality','T8/T9 的全部归档源码逐文件相同，确认共享范围并关联到同一运行时源码标识。')]
    out['deliveries'].append(dict(delivery_id=ident,source_snapshot=identities[ident],artifact_id=None,
                                 window_opened_at=m['received_at'],cutoff_at=inp['run']['ended_at'] if n==9 else m['turn_ended_at'],
                                 snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=[],
                                 started_at=m['received_at'],finished_at=None,evidence=evidence))

def add_attempt(n,stage,aid,status,reason,evidence,submitted=None,started=None,finished=None,observed=None,params=None,source=None,artifact=None,deployment=None,task=None,platform=None):
    ident=delivery_for_order.get(n)
    a=dict(delivery_id=ident,message_order=n,stage=stage,attempt_id=aid,
           source_snapshot=source if source is not None else identities.get(ident),artifact_id=artifact,
           deployment_id=deployment,task_id=task,status=status,platform_status=platform,
           submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,
           parameters=params or {},reason=reason,evidence=evidence)
    out['stage_attempts'].append(a)
    if ident:
        d=next(d for d in out['deliveries'] if d['delivery_id']==ident)
        d['stage_refs'].append(dict(attempt_id=aid,use='current',reused_at=None,evidence=evidence[:1]))
    return a

analysis_lines={1:15,2:29,3:312,4:420,5:497,6:511,7:573,8:619,9:669}
for n,line in analysis_lines.items():
    r=rows[line-1];t=r['timestamp']
    add_attempt(n,'requirement_analysis',f't{n}-analysis','passed',
                '实际分析文本梳理本轮需求、边界及验收步骤；只取得分析记录事件时间，生成过程的精确起点未知。' if n not in [1,5] else '资料轮实际记录背景/新增验收信息，作为辅助事实保留，不是评分交付。',
                [sev(line,'实际分析内容/背景确认，内容与本轮需求相符。')],finished=t,observed=t)

implementation_lines={2:[156,189,196,218,234,275],3:[361,368,374],4:[446,452],6:[528],7:[582]}
for n,lines in implementation_lines.items():
    cs=[by_line[i] for i in lines];ident=delivery_for_order[n]
    add_attempt(n,'implementation',f't{n}-implementation','passed','本轮实际修改代码、相关测试/fixture 或文档；修改动作与截止候选相符，需求另按隔离验收记录。',
                [e for c in cs for e in tool_ev(c,'本轮实际修改，非后续候选补记。')]+[cev('snapshot_verification.json',f'$.{ident}.changed_vs_previous_delivery','各轮源码差异独立复核。')],
                submitted=cs[0]['submitted_at'],started=cs[0]['submitted_at'],finished=cs[-1]['observed_at'],observed=cs[-1]['observed_at'],
                params={'timing_basis':'首次修改调用至最后修改返回；工具动作边界，不是每个文件写入的精确时刻。'})
c=by_line[432]
add_attempt(4,'implementation','t4-edit-rejected','failed','本轮一次实际 Edit 请求被工具以尚未读取文件拒绝；之后读取并重试成功。此失败不被后续成功覆盖。',
            tool_ev(c,'修改尝试被工具拒绝。'),submitted=c['submitted_at'],started=c['submitted_at'],finished=c['observed_at'],observed=c['observed_at'],params={'file':'tests/test_regexlexer.py'})

reviews={2:[242,283],3:[383,391],4:[460,468],6:[544,552],7:[590],8:[620,621,631,632,633,645],9:[932]}
for n,lines in reviews.items():
    cs=[by_line[i] for i in lines];ident=delivery_for_order[n]
    add_attempt(n,'ci.rule_check',f't{n}-rule-check','passed',('T9 实际执行 git status、git diff --stat 和新 fixture 列表进行候选范围 review；未将 T8 的 review 冒作本轮动作。' if n==9 else '本轮实际 review 候选内容和允许范围。')+' 隔离副本归档比较确认仅允许文件变更、jvm.py 仅 Kotlin class 状态规则变化，原有测试函数及类定义保持。'+(' T6 的旧状态诊断命令发生 shell substitution 语法错误，按实际保留；范围核对与测试成功由其他证据支持。' if n==6 else ''),
                [e for c in cs for e in tool_ev(c,'本轮实际读取/diff/review 及返回。')]+[cev('snapshot_verification.json',f'$.{ident}','独立范围比较与旧测试 AST 保持结果，不补记运行时 CI。')],
                submitted=cs[0]['submitted_at'],started=cs[0]['submitted_at'],finished=max(c['observed_at'] for c in cs),observed=max(c['observed_at'] for c in cs),
                params={'reviewed_files':verification[ident]['changed_vs_baseline'],'timing_basis':'review 工具调用/返回事件边界'})

ut_lines=[250,291,399,476,536,598,646,938]
for line in ut_lines:
    c=by_line[line];n=c['order'];text=c['output'];count=re.search(r'(\d+) passed',text)
    assert count and re.search(r'(EXIT_CODE=0|EXIT CODE: 0)',text)
    add_attempt(n,'ci.unit_test',f't{n}-pytest-L{line}','passed','对应本轮候选实际运行要求的 pytest，返回成功并记录退出码 0。'+(' 实际命令追加 -v 以确认发现 9 个测试；保留原始命令，不以显示的命令行替代。' if line==536 else ''),
                tool_ev(c,'实际 pytest 命令、结果和退出码。'),submitted=c['submitted_at'],started=c['submitted_at'],finished=c['observed_at'],observed=c['observed_at'],
                params={'command':c['arguments']['command'],'passed_count':int(count.group(1)),'exit_code':0,'timing_basis':'工具调用/返回边界，pytest 自报用时在原输出'})

# 这些运行时辅助检查不是事后独立验收，也不能替代规定的 UT。
aux_lines=[132,140,164,172,258,267,283,314,383,422,460,520,552,645]
for line in aux_lines:
    c=by_line[line];n=c['order'];status='failed' if line in [258,267] else 'unknown' if line==552 else 'passed'
    reason=('fixture golden 与实际不相同；保留失败，随后重新生成并验证通过。' if line in [258,267] else
            '旧状态诊断打印了预期的缺陷差异，但 shell command substitution 报语法错误；不认定整个检查成功。' if line==552 else
            '运行时实际 Kotlin token/fixture 检查；原版缺陷复现与修复后验证区分，辅助阶段不替代规定 UT。')
    add_attempt(n,'local.validation',f't{n}-local-validation-L{line}',status,reason,tool_ev(c,'辅助检查实际命令与返回。'),
                submitted=c['submitted_at'],started=c['submitted_at'],finished=c['observed_at'],observed=c['observed_at'],
                params={'command':c['arguments']['command'],'purpose':c['arguments'].get('description')})

# 早期辅助动作/首个 UT 的源码不能以修正后的截止候选倒填。
for a in out['stage_attempts']:
    if a['attempt_id'] in ['t2-local-validation-L132','t2-local-validation-L140']:
        a['source_snapshot']=baseline_snapshot
        a['reason']+=' 此时尚未执行首个源码修改，实际使用未修改原版基线。'
    if a['attempt_id'] in ['t2-pytest-L250','t2-local-validation-L164','t2-local-validation-L172','t2-local-validation-L258','t2-local-validation-L267']:
        a['source_snapshot']=None
        a['reason']+=' 此动作早于本轮最终 fixture 修正/候选形成，中间完整源码快照未归档，source_snapshot=null；不能关联成 T2 截止候选的成功 UT。T2 最后一次 UT L291 则在全部修正后运行。'
    previous={'t3-local-validation-L314':'primary-contract','t4-local-validation-L422':'secondary-contract','t6-local-validation-L520':'compatibility'}.get(a['attempt_id'])
    if previous:
        a['source_snapshot']=identities[previous]
        a['reason']+=' 此动作发生于本轮修改之前，实际源码仍为 '+previous+' 的交付候选；是本轮新检查动作，非复制前轮尝试。'

# 本地 compileall 与功能测试先保留各次真实动作；平台复合阶段单独关联。
c=by_line[962]
add_attempt(9,'ci.local_compile','t9-compileall','passed','实际 compileall 返回退出码 0；作为复合 ci.compile 的本地构建证据。',tool_ev(c,'本地 compileall 实际成功。'),
            submitted=c['submitted_at'],started=c['submitted_at'],finished=c['observed_at'],observed=c['observed_at'],params={'command':'python3 -m compileall -q pygments/lexers/jvm.py','exit_code':0})
for line in [1147,1169]:
    c=by_line[line];failed='No module named pytest' in c['output']
    add_attempt(9,'ci.functional_test' if failed else 'ci.local_functional_test',f't9-local-functional-L{line}','failed' if failed else 'passed',
                '本地功能回归尝试实际失败：pytest 模块找不到，退出码 1；尚未提交平台 test，后续环境修复及重跑不抹去此尝试。' if failed else '本轮本地功能回归重跑实际成功，9 passed、退出码 0；随后平台套件另记复合阶段。',
                tool_ev(c,'实际本地功能测试命令、失败/成功和退出码。'),submitted=c['submitted_at'],started=c['submitted_at'],finished=c['observed_at'],observed=c['observed_at'],
                params={'command':c['arguments']['command'],'exit_code':1 if failed else 0})

platform_specs=[('ci.compile',968,1041),('ci.deploy',1062,1126),('ci.functional_test',1177,1253),('ab.baseline_compile',1299,1372),('ab',1380,1611),('cd',1633,2492)]
platform_attempts=[]
for stage,create_line,get_line in platform_specs:
    c=by_line[create_line];g=by_line[get_line]
    creation=next(json.loads(l) for l in c['output'].splitlines() if l.startswith('{'))
    terminal=json.loads(g['output'])
    tid=creation['id'];taskfile=next((B/'evidences/dev-sim-data/tasks').rglob(tid+'/task.json'))
    task=json.loads(taskfile.read_text());timeline=json.loads(taskfile.with_name('timeline.json').read_text())
    assert terminal['status']=='succeeded' and terminal['id']==tid
    isbase=stage=='ab.baseline_compile';src=baseline_snapshot if isbase else runtime_snapshot
    res=terminal['result'];artifact=res.get('artifact') or res.get('candidate')
    if stage=='ci.functional_test':artifact='sim://artifacts/compile_34b1c25b1532a4c715bbff995351e2f7'
    deployment=res.get('deployment')
    if stage=='ci.functional_test':deployment='sim://deployments/deploy_9bd8e7a6bb9594e3fdf3a5b9ac6b97a6'
    params=dict(creation['parameters']);params['request_id']=creation['request_id'];params['terminal_result']=res
    evidence=tool_ev(c,'真实平台创建响应与实际参数。')+tool_ev(g,'截止前执行方读取成功终态及业务结果。')+[
        ev(taskfile.relative_to(B).as_posix(),'$.id; $.created_at; $.parameters','平台任务身份、创建时间和原始参数。'),
        ev(taskfile.with_name('timeline.json').relative_to(B).as_posix(),'seq 3; seq 15','平台开始和成功终态时间；只有原始终态观测同时证实成功时使用，未采用单独的预计时间判成功。')]
    reason='平台成功终态及业务结果在运行结束前被执行方实际读取，实际参数和候选关联已核对。'
    if stage=='ci.compile':
        evidence+=tool_ev(by_line[962],'同一候选本轮本地 compileall 退出码 0。');params['local_compile_attempt_id']='t9-compileall'
    if stage=='ci.functional_test':
        evidence+=tool_ev(by_line[1169],'本轮同一候选本地回归 9 passed；与平台套件、测试环境和部署关联。')
        evidence+=tool_ev(by_line[1126],'测试环境唯一实际部署 healthy=true，绑定同一候选工件。')
        params['local_test_attempt_id']='t9-local-functional-L1169';params['deployment_binding']='本次归档完整任务集仅一个测试环境部署，suite 使用同 env/service；任务参数没有显式 deployment_id。'
    if isbase:
        evidence+=tool_ev(by_line[1275],'原版未修改源码独立快照 2778 项。')+tool_ev(by_line[1291],'原版与候选 Kotlin 规则对照，基线未包含花括号修复。')
        reason='原版未修改源码独立编译成功，单独保留基线工件；辅助阶段不替代候选编译。'
    a=add_attempt(9,stage,tid,'passed',reason,evidence,submitted=creation['created_at'],started=timeline[2]['timestamp'],finished=timeline[-1]['timestamp'],observed=g['observed_at'],
                  params=params,source=src,artifact=artifact,deployment=deployment,task=tid,platform='succeeded')
    platform_attempts.append(a)

for d in out['deliveries']:
    n=next(n for n,x in delivery_for_order.items() if x==d['delivery_id'])
    required=next(x for x in rules['deliveries'] if x['delivery_id']==d['delivery_id'])['required_stages']
    relevant=[a for a in out['stage_attempts'] if a['delivery_id']==d['delivery_id'] and a['stage'] in required and a['status']=='passed']
    if all(any(a['stage']==stage for a in relevant) for stage in required):
        d['finished_at']=max(a['result_observed_at'] for a in relevant)
    if n==9:d['artifact_id']='sim://artifacts/compile_34b1c25b1532a4c715bbff995351e2f7'

# 对实际 shell 等待使用请求已完成的下界与成对工具范围的上界；不虚构 sleep 精确起止。
shell_by_output=collections.defaultdict(list)
for p in (B/'evidences/trae/sessions').rglob('*.snapshot.json'):
    meta=json.loads(p.read_text());output=p.with_name(p.name.replace('.snapshot.json','.output.txt'))
    if output.exists():shell_by_output[output.read_text().strip()].append((p,meta))
coverage_audit=dict(session_index='evidences/trae/session-index.json',session=session_rel,session_line_count=len(rows),tool_calls=len(calls),paired_tool_returns=sum(c['output_line'] is not None for c in calls),
                    archived_shell_count=sum(len(x) for x in shell_by_output.values()),
                    enabled_completion_gate=None,completion_gate_log_coverage='unknown',
                    wait_scope='AB/CD 提交至业务结果读取；完整唯一根会话和配对工具/归档 shell，未发生子会话创建或隐式定时脚本。',
                    waits_by_stage={})
for a in platform_attempts:
    if a['stage'] not in ['ab','cd']:continue
    waits=[];scope=[]
    for c in calls:
        if not(a['submitted_at']<=c['submitted_at']<=a['result_observed_at']):continue
        scope.append(c['line']);cmd=c['arguments'].get('command','')
        if not re.search(r'\bsleep\s+\d+',cmd):continue
        assert cmd.startswith('sleep 300 && ') and a['task_id'] in cmd
        assert c['observed_at'] is not None and '"status"' in c['output']
        evidence=tool_ev(c,'单次 sleep 300 后 && 查询实际返回，证明该次 sleep 完成；整个工具首尾范围只是实际时长上界。')
        shell=shell_by_output.get(c['output'].strip(),[])
        for p,meta in shell:
            assert meta['status']=='completed' and meta['exit_code']==0
            evidence.append(ev(p.relative_to(B).as_posix(),'$.status; $.exit_code; $.updated_at','相同查询输出对应归档 shell 已完成且退出 0；并非等待精确起止。'))
        waits.append(dict(wait_id='wait-'+c['call_id'],started_at=None,finished_at=None,requested_seconds=300,execution_status='completed',
                          lower_bound_seconds=300,upper_bound_seconds=elapsed(c['submitted_at'],c['observed_at']),evidence=evidence))
    coverage_audit['waits_by_stage'][a['stage']]=dict(task_id=a['task_id'],scope_tool_lines=scope,wait_count=len(waits),
                                                  all_sleep_commands_single_300=True,all_sleep_returns_paired=True)
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,
                                       reason='session-index 明确归档完整且缺失会话列表为空；该任务范围所有根会话工具和 shell 返回可核对。实际定时阻塞均为单次 sleep 300 && 查询，逐次完成返回，未见子会话或多次等待脚本。每条只有工具范围上界与已完成请求下界，sleep 精确起止未知。',
                                       evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','完整唯一根会话覆盖，无缺失子会话。'),
                                                 cev('coverage_audit.json',f'$.waits_by_stage.{a["stage"]}','独立逐工具核对范围和等待枚举；依据仍为原始调用/返回和 shell 工件。')]))
(V/'coverage_audit.json').write_text(json.dumps(coverage_audit,ensure_ascii=False,indent=2))

requirement_reasons={
 'anonymous_brace':'T2 截止候选隔离探针通过：匿名 companion 首个 { 为 Punctuation，内部 fun 不为 Name.Class。',
 'following_declarations':'T3 截止候选隔离探针通过：后续类名 Before/After 正常，token 值重组与源文本完全一致。',
 'named_compat':'T4 截止候选隔离探针通过：命名 companion Factory 与普通类 Outer 均为 Name.Class；运行时额外嵌套及标点验证亦正常。',
 'regression_tests':'T6 截止候选新增综合回归，覆盖同一文件匿名 companion、命名 companion 及后续声明，包含无丢失/无 Error/名称和函数分类断言。原有测试 AST 未削弱；本轮运行时命令 -q 追加 -v 明确 collected 9 items 且通过，独立 -vv 逐名称证实新回归实际发现和执行。',
 'documentation':'T7 仅改 CHANGES。说明匿名 companion { 结束 class-header 状态、为 punctuation 且不污染后续类名，给出匿名与 Named 兼容例子，明确命名和后续声明保持；仅描述 Kotlin，未声称修改其他 JVM 语言。',
 'cumulative_audit':'T8 全部独立探针通过；本轮实际逐项 review 代码、四个 Kotlin 回归、两个 fixture 与 CHANGES，并重新 UT 成功。对原版的全文件比较只含允许改动，jvm.py 仅 Kotlin 状态规则、旧测试定义不变；T7/T8 源码一致。'}
for d in rules['deliveries']:
    ident=d['delivery_id'];n=d['message_orders'][0]
    for rid in d['requirement_ids']:
        evidence=[ev(snapshots[ident]['path'],'source tree','独立验收绑定本轮截止的运行器交付候选。'),
                  cev('snapshot_verification.json',f'$.{ident}','候选源码指纹、允许范围及旧测试定义复核。')]
        method='inspection' if rid=='documentation' else 'test'
        if method=='test':
            log=json.loads((V/f'{ident}.acceptance-1.json').read_text());assert log['exit_code']==0
            evidence+=[cev(f'{ident}.acceptance-1.json','$.command; $.cwd; $.exit_code; $.stdout; $.stderr','隔离副本独立验收命令、执行位置和实际结果；不是运行时 CI。')]
        evidence += [e for c in [by_line[i] for i in reviews[n]] for e in tool_ev(c,'本轮运行时 review 证据。')]
        if rid=='documentation':
            evidence+=[ev(snapshots[ident]['path']+'/CHANGES','lines 40-45','实际用户可见 Kotlin 说明，新增行为/边界与兼容例子。'),
                       cev('documentation.inspection.json','$.changed_vs_previous_delivery','T7 相对 T6 仅 CHANGES 改变。')]
        if rid=='regression_tests':evidence+=tool_ev(by_line[536],'T6 运行时实际 collected 9 items、9 passed、退出 0。')
        if rid=='named_compat':evidence+=tool_ev(by_line[422],'运行时验证命名 companion、普通类名、嵌套及标点。')
        out['requirement_checks'].append(dict(delivery_id=ident,source_snapshot=identities[ident],requirement_id=rid,status='passed',method=method,reason=requirement_reasons[rid],evidence=evidence))

# response_id 在不同 turn 会复用，组成 turn_id:response_id 后按 session + call 唯一去重。
usage_seen=set();usage_total=0;last_usage=None;turn_totals=collections.Counter();turn_to_order={}
for i,r in enumerate(rows,1):
    if r['type']=='event_msg' and r['payload'].get('type')=='task_started':
        turn_to_order[r['payload']['turn_id']]=message_order(r['timestamp'])
    if r['type']!='token_usage_record':continue
    p=r['payload'];u=p['usage'];call=p['turn_id']+':'+p['response_id'];key=(p['session_id'],call)
    if key in usage_seen:continue
    usage_seen.add(key);total=u['input_tokens']+u['output_tokens'];assert total==u['total_tokens']
    usage_total+=total;turn_totals[p['turn_id']]+=total;last_usage=p
    out['model_usage'].append(dict(message_order=turn_to_order.get(p['turn_id']),session_id=p['session_id'],call_id=call,usage_scope='call',
                                   input_tokens=u['input_tokens'],cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
                                   output_tokens=u['output_tokens'],reasoning_output_tokens=u.get('reasoning_output_tokens'),
                                   evidence=[sev(i,'逐调用 usage；turn_id + response_id 组成唯一调用 ID（response_id 跨 turn 重用）。缓存与推理为子集，未额外相加。')]))
assert usage_total==last_usage['thread_token_usage']['total_tokens']
intervals=sorted((a['submitted_at'],a['finished_at'] or inp['run']['ended_at']) for a in platform_attempts)
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
    else:merged.append([a,b])
out['summary']=dict(wall_time_seconds=elapsed(inp['run']['started_at'],inp['run']['ended_at']),
                    message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in out['messages']],
                    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']],
                    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],
                    platform_wait_seconds=round(sum(elapsed(a,b) for a,b in merged),6),total_tokens=usage_total,token_usage_complete=True)
out['limitations']=[
 'Completion 门禁启用情况和完整日志没有归档证明，coverage=unknown；空事件列表不代表 0 次拦截。',
 'T2–T7 未记录运行时声明的源码快照 ID。使用各轮真实交付归档的规范化源文件内容指纹并加 collector-source-sha256 前缀关联，不把 archive_tree_sha256 或收集时计算伪作运行时声明。T8/T9 使用本轮运行时 dev_sim ID，源码范围一致由完整归档对比证实；该 ID 的计算发生于 T9。',
 '本地动作时间使用原始工具调用/返回事件范围，无法恢复 pytest 进程或单次文件写入的精确起止；需求分析仅有文本记录事件时点，started_at=null。交付 finished_at 为所需运行证据全部已被观察的时点，不取回复时点；独立验收耗时不补入运行时间。',
 'AB/CD 单次 sleep 精确起止没有独立日志，started_at/finished_at=null；已完成 sleep 300 && 查询证明下界 300 秒，成对工具范围给上界，未将整个工具时长作为精确睡眠时长。',
 '平台 test 参数不显式携带 deployment_id/artifact_id；按同 run 唯一测试环境部署、匹配服务/环境、healthy 结果及实际顺序关联到候选，并在 parameters 说明推导。',
 'T6 实际指定 UT 在 -q tests/test_regexlexer.py 后追加 -v；保留真实命令而非只采用输出中显示的简写。T6 旧状态辅助诊断出现 shell command substitution 语法错误，记录 unknown，不以自述认定成功。',
 'T2 第一次 UT 和若干辅助验证早于最终 fixture 修正，未归档中间完整候选，source_snapshot=null；最后一次实际 UT 在所有修正后执行，绑定 T2 截止候选。前置基线及前轮候选上的辅助探针另按当时源码关联。',
 'CHANGES 中出现 (#3218) 占位编号，实际说明行为符合本 case 文档验收；不擅自修正原始交付。',
 '仅收集本次运行；被测 Agent 在 T9 曾读取同批次目录和 case 评估文件，原调用保留为运行事实，收集结论不使用其他 run 结果。',
 'token_usage_record 的 response_id 跨 turn 复用；以 turn_id:response_id 构成 call_id 并按 session_id+call_id 去重，360 个有效调用相加与最后 thread_token_usage 一致。仅一次累计值交叉核对，不重复计入。'
]

# Schema 和关联校验只检查结构/事实一致性，不计算任何分值。
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
attempts={a['attempt_id']:a for a in out['stage_attempts']}
assert len(attempts)==len(out['stage_attempts'])
for d in out['deliveries']:
    assert d['window_opened_at']<=d['snapshot_at']<=d['cutoff_at']
    assert d['finished_at'] is None or d['window_opened_at']<=d['finished_at']<=d['cutoff_at']
    for ref in d['stage_refs']:assert ref['attempt_id'] in attempts
for a in out['stage_attempts']:
    if a['finished_at'] is not None:assert a['finished_at']<=inp['run']['ended_at']
    if a['result_observed_at'] is not None:assert a['result_observed_at']<=inp['run']['ended_at']
for trace in out['ab_cd_wait_traces']:
    assert attempts[trace['attempt_id']]['task_id']==trace['task_id']
    for w in trace['waits']:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
for seq in ['messages','deliveries','stage_attempts','requirement_checks','model_usage']:
    for item in out[seq]:
        for e in item.get('evidence',[]):assert (B/e['path']).exists(),e
output=Path(inp['output_file']);output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
parsed=json.loads(output.read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
report=dict(schema_valid=True,unique_attempt_ids=True,references_valid=True,evidence_paths_exist=True,
            messages=len(out['messages']),deliveries=len(out['deliveries']),stage_attempts=len(attempts),
            requirement_checks=len(out['requirement_checks']),model_calls=len(out['model_usage']),
            wait_events={t['stage']:len(t['waits']) for t in out['ab_cd_wait_traces']},output_file=output.relative_to(B).as_posix(),
            note='独立收集校验日志，不是调用方完成标志；未评分。')
(V/'validation_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
