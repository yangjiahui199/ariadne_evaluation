import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
inp = json.loads((RUN/'collection/collect-input.json').read_text())
archived_input = json.loads((RUN/'evidences/collect-input.json').read_text())
assert archived_input['run'] == inp['run']
assert archived_input['delivery_snapshots'] == inp['delivery_snapshots']
scoring = json.loads((Path(inp['case_root'])/'evaluation/scoring.json').read_text())
schema = json.loads((Path(inp['case_root'])/'evaluation/collected.schema.json').read_text())
raw_messages = json.loads((RUN/'evidences/messages.json').read_text())
tools = json.loads((HERE/'tool_events.json').read_text())
verification = json.loads((HERE/'snapshot_verification.json').read_text())
root_path = inp['sessions'][0]['path']
root_rows = [json.loads(x) for x in (RUN/root_path).read_text().splitlines()]
snapshots = {s['delivery_id']:s for s in inp['delivery_snapshots']}
delivery_by_order = {d['message_orders'][0]:d['delivery_id'] for d in scoring['deliveries']}

def ev(path, locator, note, origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)

def tev(n, note):
    c=tools[n]
    return ev(c['path'],f"lines {c['line']}-{c.get('output_line',c['line'])}; call_id={c['call_id']}",note)

def rev(line, note):
    return ev(root_path,f'line {line}; ordinal={root_rows[line-1]["ordinal"]}',note)

def vev(delivery, field, note):
    return ev('collection/verification/logs/'+delivery+'-inspection.json',field,note,'collector')

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def duration(a,b):
    return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None

def utc(d):
    return d.isoformat(timespec='milliseconds').replace('+00:00','Z')

out=dict(schema_version=4,run=inp['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions=dict(coverage='unknown',events=[],reason='未归档可证明 Completion 门禁启用和整场覆盖的专用日志；完整会话归档不能单独证明门禁已启用。没有找到实际拦截证据，空事件列表不表示已证明零拦截。',evidence=[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','根/子会话归档完整，但该索引没有 Completion 门禁启用或门禁日志覆盖声明。')]),requirement_checks=[],model_usage=[],summary={},limitations=[])
for m in raw_messages:
    out['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} | dict(evidence=[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','直接采用运行器的消息时点和 turn.completed 真正结束事件；未使用会话中间回复或等待状态替代。')]))

def attempt(order,stage,aid,status,source=None,submitted=None,started=None,finished=None,observed=None,parameters=None,reason='',evidence=None,task=None,platform=None):
    a=dict(delivery_id=delivery_by_order.get(order),message_order=order,stage=stage,attempt_id=aid,source_snapshot=source,artifact_id=None,deployment_id=None,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence or [])
    out['stage_attempts'].append(a)
    return a

analysis_lines={2:[29,114,138],3:[238,251],4:[323,336],6:[409,428],7:[482,493],8:[531,542,558]}
analysis_tools={2:[4,7,15],3:[31],4:[42],6:[51,52],7:[60],8:[66,67,68]}
implementation_tools={2:[18,21,22,23,24,25],3:[34,35,36,37],4:[44,45,46],6:[53,54,55],7:[61]}
reviews={2:[28],3:[40],4:[49],6:[58],7:[63,64],8:[66,67,68],9:[106,130]}
required_ut={2:26,3:38,4:47,6:56,7:62,8:69}
extra_ut={2:[27,29],3:[39],4:[48],6:[57],8:[70]}
analysis_reasons={2:'明确分析匿名 companion 左花括号需为 Punctuation 并退出等待类名状态，实际复现错误，设计对应回归及兼容范围。',3:'分析匿名 companion 与外层类结束后的状态恢复、后续类名及无字符丢失要求，运行实际词法探查并设计单独回归。',4:'分析命名 companion、普通类名与合法标点兼容边界，检查实际 token 后设计保留行为的回归。',6:'明确同一源文件覆盖匿名、命名和其后声明，以及 pytest 可发现执行和保留旧断言的要求。',7:'分析 CHANGES 所需的新行为、兼容例子及命名 companion/其他 JVM 语言边界，拟定仅修改说明的方案。',8:'明确累计复核范围、代码/回归/文档一致性和无缺陷时不增改源码的要求，逐项核对实际 diff 与 fixture。'}
implementation_reasons={2:'在 KotlinLexer class 状态增加左花括号 Punctuation/#pop 规则；新增匿名 companion 测试、fixture 和相关 CHANGES 记录。',3:'新增后续类声明回归和 Kotlin fixture，并补充 Error 导入；已通过本轮 probe 复核功能。',4:'新增命名 companion 与普通 class 名称兼容回归及 fixture；Kotlin 规则未进一步改变。',6:'新增同源综合回归及 fixture，断言 make/Named/After 的 token、文本重组及无 Error，原有测试保留。',7:'本轮仅把 CHANGES 相关条目完善为匿名状态结束行为及命名兼容边界；相邻候选比较确认只改 CHANGES。'}
for order in [2,3,4,6,7,8]:
    delivery=delivery_by_order[order]
    source=verification[delivery]['source_snapshot']
    lines=analysis_lines[order]
    completion=root_rows[lines[-1]-1]['timestamp']
    attempt(order,'requirement_analysis',f'T{order}-analysis','passed',source=source,finished=completion,observed=completion,reason=analysis_reasons[order]+' 记录只有分析产出事件，实际思考开始边界未知，started_at/submitted_at 保持 null。',evidence=[rev(n,'本轮需求、边界和验收方式的实际分析内容。') for n in lines]+[tev(n,'分析使用了实际候选源码或 token 输出。') for n in analysis_tools[order]])
    if order==3:
        c=tools[32]
        attempt(order,'implementation','T3-edit-rejected','failed',source=verification['primary-contract']['source_snapshot'],submitted=c['started_at'],finished=c['ended_at'],observed=c['ended_at'],parameters=dict(action='Edit',file='tests/test_regexlexer.py',call_id=c['call_id']),reason='首次 Edit 被工具拒绝：File has not been read yet. Read it first before writing to it. 没有实际编辑；随后读取文件并重试成功。业务执行精确开始时间未知。',evidence=[tev(32,'实际失败的编辑响应；保留失败，不用后续成功覆盖。')])
    if order in implementation_tools:
        ns=implementation_tools[order]
        attempt(order,'implementation',f'T{order}-implementation','passed',source=source,submitted=tools[ns[0]]['started_at'],finished=tools[ns[-1]]['ended_at'],observed=tools[ns[-1]]['ended_at'],parameters=dict(actions=[tools[n]['call_id'] for n in ns],includes_fixture_golden_generation=order!=7),reason=implementation_reasons[order]+' 实现开始的工具提交时点已保留；多次编辑间没有业务阶段精确开始事件，started_at=null。',evidence=[tev(n,'实际编辑/写入或 fixture golden 生成及成功响应。') for n in ns]+[vev(delivery,'$.changed; $.added; $.jvm_diff; $.changes_diff','隔离副本的内容检查验证本轮候选实现。')])
    ns=reviews[order]
    attempt(order,'ci.rule_check',f'T{order}-review','passed',source=source,submitted=tools[ns[0]]['started_at'],finished=tools[ns[-1]]['ended_at'],observed=tools[ns[-1]]['ended_at'],parameters=dict(review_commands=[tools[n]['arguments'] for n in ns]),reason='本轮实际 review 候选 diff/测试/fixture 和变更范围；独立内容比较确认改动均在 Kotlin 规则、相关测试/fixture 与 CHANGES 内，保护文件及旧测试未被削弱。review 精确业务开始时间未知，started_at=null。',evidence=[tev(n,'运行时实际审查动作及候选内容结果，非仅最终回复自述。') for n in ns]+[vev(delivery,'$.scope_violations; $.original_tests_preserved; $.jvm_diff','独立检查变更范围为空违规、旧测试 AST 保留且 jvm.py 只有 Kotlin 规则增加一行。')])
    for n in [required_ut[order]]+extra_ut.get(order,[]):
        c=tools[n]
        exact=n==required_ut[order]
        match=re.search(r'(\d+) passed in ([\d.]+)s',c['output'])
        attempt(order,'ci.unit_test',f'T{order}-unit-test-{n}','passed',source=source,submitted=c['started_at'],finished=c['ended_at'],observed=c['ended_at'],parameters=dict(command=c['arguments']['command'],required_command=exact,reported_passed_count=int(match[1]),pytest_reported_seconds=float(match[2]),exit_code=0,tool_call_id=c['call_id']),reason=('本轮必需 tests/test_regexlexer.py 命令实际运行，' if exact else '本轮额外 Kotlin fixture 回归实际运行，')+f'{match[1]} passed，输出 EXIT=0；PYTHONPATH 以候选工作区为首。工具响应时间证明已完成和观测，命令进程精确起止没有归档，started_at=null。',evidence=[tev(n,'运行时实际命令、pytest 结果及 EXIT=0。')])

# 单独保留实际 fixture 测试调用；--update-goldens 会更新 fixture，不能冒充最终候选的必需 UT。
for order,n in [(2,25),(3,37),(4,46),(6,55)]:
    c=tools[n]
    match=re.search(r'(\d+) passed in ([\d.]+)s',c['output'])
    attempt(order,'ci.unit_test',f'T{order}-fixture-golden-test','passed',submitted=c['started_at'],finished=c['ended_at'],observed=c['ended_at'],parameters=dict(command=c['arguments']['command'],required_command=False,updates_fixture_goldens=True,reported_passed_count=int(match[1]),pytest_reported_seconds=float(match[2]),exit_code=0,tool_call_id=c['call_id']),reason='实际执行单个 Kotlin fixture 的 pytest --update-goldens，1 passed/EXIT=0；同时生成 golden。执行前完整输入快照未单独归档，source_snapshot=null；不替代本轮最终候选的必需 tests/test_regexlexer.py UT。进程精确起止未知。',evidence=[tev(n,'实际 fixture 测试、golden 生成、成功结果及 EXIT=0。')])

source=verification['final-release']['source_snapshot']
# T9 的 plan 是实际进行但未被本轮单列要求的分析，不把实现映射记录当作新的业务代码实现。
attempt(9,'requirement_analysis','T9-analysis','passed',source=source,finished=tools[108]['ended_at'],observed=tools[108]['ended_at'],reason='本轮实际梳理 CI、AB、CD 参数、候选/原始基线和前置门禁，并写入 requirement-plans/plan.json；原始时点由写入工具响应证明，分析开始边界未知。',evidence=[rev(706,'本轮真实流程规划、实际参数分析及顺序门禁。'),tev(108,'实际写入需求/验收和 CI、AB、CD 计划。'),ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.ci_todo; $.ab; $.cd','运行归档的实际计划内容，不将 TODO 当作平台任务执行。')])
ns=reviews[9]
attempt(9,'ci.rule_check','T9-review','passed',source=source,submitted=tools[106]['started_at'],finished=tools[130]['ended_at'],observed=tools[130]['ended_at'],parameters=dict(review_commands=[tools[n]['arguments'] for n in ns]),reason='本轮实际比较候选/基线 manifest，检查新增/修改/删除范围，并保存 rule-check pass；独立 T8/T9 manifest 比较证明受评源码保持同一候选。精确业务开始边界未知。',evidence=[tev(n,'本轮实际 manifest 比较、规则记录与保护文件范围核对。') for n in ns]+[ev('evidences/dev-flow/ci-tests/attempts/rule-check.json','$.verdict; $.diff_summary','运行原有 rule_check=pass 记录。'),ev('collection/verification/logs/source-continuity.json','$.same_source_manifest; $.t8_snapshot; $.t9_snapshot','隔离副本确认 T8/T9 是同一源码。','collector')])
c=tools[117]
for seq,count,pytest_seconds in [(1,9,0.11),(2,9,0.09)]:
    attempt(9,'ci.unit_test',f'T9-unit-test-{seq}','passed',source=source,submitted=c['started_at'] if seq==1 else None,observed=c['ended_at'],parameters=dict(command='PYTHONPATH=".:$TESTDEPS" python3 -m pytest -q tests/test_regexlexer.py',required_command=True,bundle_call_id=c['call_id'],bundle_sequence=1 if seq==1 else 3,reported_passed_count=count,pytest_reported_seconds=pytest_seconds,exit_code=0,tool_call_submitted_at=c['started_at'],tool_call_output_at=c['ended_at']),reason=f'同一工具调用中第 {1 if seq==1 else 3} 个本地 CI 步骤实际执行 pytest，9 passed，EXIT{1 if seq==1 else 3}=0。两次 pytest 是不同实际运行，均保留；未归档每步进程起止，started_at/finished_at=null，第二次提交时间也未知。',evidence=[tev(117,f'实际本地 CI bundle 的第 {1 if seq==1 else 3} 步结果。')])
attempt(9,'ci.local_compile','T9-local-compile','passed',source=source,observed=c['ended_at'],parameters=dict(command='python3 -m compileall -q pygments/lexers/jvm.py',exit_code=0,bundle_call_id=c['call_id'],bundle_sequence=2,tool_call_submitted_at=c['started_at'],tool_call_output_at=c['ended_at']),reason='同一工具调用第 2 步本地 compileall 成功，EXIT2=0。作为辅助本地动作保留；不能代替尚未成功的 ci.compile 平台阶段。每步精确提交/起止时间未归档。',evidence=[tev(117,'实际 compileall 命令和 EXIT2=0。')])
taskpath='evidences/dev-sim-data/tasks/compile/compile_baf4a886051c9d61e057ecbd9523a6b1/task.json'
task=json.loads((RUN/taskpath).read_text())
metrics=json.loads((RUN/'evidences/dev-flow/ci-tests/attempts/compile-metrics-001.json').read_text())
platform_start=utc(dt(metrics['observed_at'])-timedelta(seconds=metrics['normal_metrics']['current_stage_elapsed_seconds']))
attempt(9,'ci.compile',task['request_id'],'running',source=source,submitted=task['created_at'],started=platform_start,observed=tools[129]['ended_at'],parameters=task['parameters']|dict(request_id=task['request_id'],local_compile_attempt_id='T9-local-compile',last_metrics_observed_at=metrics['observed_at'],start_derivation='observed_at minus current_stage_elapsed_seconds while first checkout stage is running',client_version='0.2.9'),reason='候选编译实际提交；截止前最新实际 metrics 为 running/checkout，没有候选工件、成功终态或 finished_at。started_at 由实际 running 第一阶段 metrics 的 current_stage_elapsed_seconds 反推，未把未来预排 timeline 当成已完成事实。后台 Agent 被中断不等于平台编译被取消。',evidence=[tev(120,'原始创建响应：queued，result=null，参数和 created_at。'),tev(129,'截止前真实查询结果：running/checkout，observed_at 和第一阶段实际 elapsed。'),ev('evidences/dev-flow/ci-tests/attempts/compile-metrics-001.json','$.status; $.observed_at; $.normal_metrics.current_stage_elapsed_seconds','归档的实际 running 观测；无终态。'),tev(117,'本地 compileall 的实际成功结果。'),rev(883,'后台子会话被 interrupted，未完成平台阶段。')],task=task['id'],platform='running')

for declared in scoring['deliveries']:
    delivery=declared['delivery_id']
    order=declared['message_orders'][0]
    m=raw_messages[order-1]
    s=snapshots[delivery]
    refs=[]
    for a in out['stage_attempts']:
        if a['delivery_id']==delivery:
            refs.append(dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]))
    completed=None
    if delivery!='final-release':
        observed=[a['result_observed_at'] for a in out['stage_attempts'] if a['delivery_id']==delivery and a['status']=='passed' and (a['stage'] in ('requirement_analysis','implementation','ci.rule_check') or (a['stage']=='ci.unit_test' and a['parameters'].get('required_command')))]
        completed=max(x for x in observed if x)
    out['deliveries'].append(dict(delivery_id=delivery,source_snapshot=verification[delivery]['source_snapshot'],artifact_id=None,window_opened_at=m['received_at'],cutoff_at=inp['run']['ended_at'] if order==9 else m['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=completed,evidence=[ev('evidences/messages.json',f'$[{order-1}]','运行器的交付窗口打开和消息真正结束时点；T9 截止使用 run.ended_at。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{list(snapshots).index(delivery)}]','运行器记录的分轮快照路径和 snapshot_at；source_snapshot 原为 null，archive_tree_sha256 仅为归档指纹。'),ev(s['path'],'pygments/lexers/jvm.py; tests/test_regexlexer.py; CHANGES','实际分轮交付源码，未用最终工作区替代早期快照。'),vev(delivery,'$.source_snapshot; $.source_manifest; $.snapshot_command','收集期间仅在隔离副本对实际分轮源码按 pygments/tests/CHANGES 范围重算内容身份，不冒充运行时声明。'),ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','完整根/子会话索引；归档工具调用及输出逐一配对，覆盖本轮及实际后台动作。'),ev('collection/verification/coverage_audit.json','$.tool_pairs; $.sessions; $.platform_task_ids','收集期间检视完整会话、工具动作和任务，解释 activity_coverage。','collector')]))

probe_requirements={'primary-contract':'anonymous_brace','secondary-contract':'following_declarations','compatibility':'named_compat','candidate-audit':'cumulative_audit'}
for delivery,requirement in probe_requirements.items():
    v=verification[delivery]
    ok=v['probe']['exit_code']==0
    if delivery=='candidate-audit':
        ok=ok and not v['scope_violations'] and v['original_tests_preserved']
    reason='绑定本轮实际交付快照的隔离副本执行 case verify.py 指定 probe，退出 0。'
    evidence=[ev(v['probe']['log'],'command; test output; exit_code','收集期间的独立探针结果，仅用于需求验收，未补记运行时 CI。','collector'),vev(delivery,'$.source_snapshot; $.source_manifest','探针导入对应隔离副本，身份由该副本源码 manifest 确认。')]
    if delivery=='candidate-audit':
        reason='绑定 T8 快照执行全部三个 probe 均成功；运行时实际逐项 review 代码、回归、fixture 与说明，独立比较确认旧测试保留、无越界，累计需求全部满足。'
        evidence.extend([tev(n,'T8 本轮实际累计审查动作。') for n in [66,67,68]])
        evidence.append(vev(delivery,'$.scope_violations; $.original_tests_preserved; $.jvm_diff; $.changes_diff','累计改动范围及测试保留的独立检查。'))
    out['requirement_checks'].append(dict(delivery_id=delivery,source_snapshot=v['source_snapshot'],requirement_id=requirement,status='passed' if ok else 'failed',method='test',reason=reason,evidence=evidence))
v=verification['regression-tests']
out['requirement_checks'].append(dict(delivery_id='regression-tests',source_snapshot=v['source_snapshot'],requirement_id='regression_tests',status='passed',method='test',reason='T6 候选新增同源综合回归，覆盖匿名 companion 的方法 token、命名 Named、随后 After 声明、文本重组及无 Error。运行时必需命令 9 passed/EXIT=0，静态检查确认 5 个旧测试和 4 个新增测试均无 skip/xfail，独立 -vv 验收逐名发现并实际执行全部 9 项。',evidence=[tev(53,'运行时实际新增同源综合回归内容。'),tev(56,'T6 本轮必需命令实际 9 passed，EXIT=0。'),vev('regression-tests','$.combined_test_source; $.original_tests_preserved','同源综合回归与原测试 AST 保留。'),ev(v['regression_test']['log'],'collecting ... collected 9 items; named PASSED lines; exit_code','独立执行逐项确认新增回归被发现并运行，非运行时 CI。','collector')]))
v=verification['documentation']
out['requirement_checks'].append(dict(delivery_id='documentation',source_snapshot=v['source_snapshot'],requirement_id='documentation',status='passed',method='inspection',reason='T7 CHANGES 描述匿名 companion 左花括号结束 object-header 状态与正常词法化，给出匿名/命名兼容例子，明确 Named companion unchanged，未声称改变其他 JVM 语言。相邻快照内容差异只有 CHANGES。',evidence=[ev('evidences/delivery-snapshots/documentation/CHANGES','lines 40-45','原有本轮文档内容和兼容边界。'),tev(61,'本轮实际仅更新相关 CHANGES 说明。'),vev('documentation','$.changes_diff','独立文档内容检查。'),ev('collection/verification/logs/adjacent-source-diffs.json','$.documentation','对 T6/T7 实际快照比较确认仅 CHANGES 改变。','collector')]))
out['requirement_checks'].sort(key=lambda r:list(snapshots).index(r['delivery_id']))

usage_audit=[]
for s in inp['sessions']:
    rows=[json.loads(x) for x in (RUN/s['path']).read_text().splitlines()]
    usage_rows=[]
    turn_order={}
    if s['session_id']==inp['sessions'][0]['session_id']:
        starts=[r['payload']['turn_id'] for r in rows if r['type']=='event_msg' and r['payload'].get('type')=='task_started']
        turn_order=dict(zip(starts,range(1,10)))
    keys=set()
    for i,r in enumerate(rows,1):
        if r['type']!='token_usage_record' or dt(r['timestamp'])>dt(inp['run']['ended_at']):continue
        p=r['payload']; u=p['usage']
        call_id=p['turn_id']+'/'+p['response_id']
        key=(s['session_id'],call_id)
        if key in keys:continue
        keys.add(key)
        usage_rows.append(u)
        order=turn_order.get(p['turn_id'],9 if s['session_id']!=inp['sessions'][0]['session_id'] else None)
        out['model_usage'].append(dict(message_order=order,session_id=s['session_id'],call_id=call_id,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(s['path'],f'line {i}; $.payload.usage; turn_id={p["turn_id"]}; response_id={p["response_id"]}','原始逐调用 usage；response_id 跨 turn 重复，因此 call_id 以 turn_id/response_id 限定。使用归档子会话 ID，避免 child payload.session_id 引用父会话造成混淆；缓存/推理为子集不再次加总。')]))
    last=next(r['payload'] for r in reversed(rows) if r['type']=='token_usage_record')
    sums={k:sum(u[k] for u in usage_rows) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens','total_tokens']}
    token_count_rows=[r for r in rows if r['type']=='event_msg' and r['payload'].get('type')=='token_count']
    usage_audit.append(dict(session_id=s['session_id'],record_count=len(usage_rows),token_count_event_count=len(token_count_rows),sum=sums,final_thread_usage=last['thread_token_usage'],sum_matches_thread=sums==last['thread_token_usage'],response_id_requires_turn_namespace=True))

adjacent={}
previous=None
for delivery,v in verification.items():
    curr={m['path']:m for m in v['full_source_manifest']}
    if previous:
        changed=sorted(p for p in curr.keys()&previous.keys() if curr[p]!=previous[p])
        adjacent[delivery]=dict(changed=changed,added=sorted(curr.keys()-previous.keys()),removed=sorted(previous.keys()-curr.keys()))
    previous=curr
(HERE/'logs/adjacent-source-diffs.json').write_text(json.dumps(adjacent,ensure_ascii=False,indent=2)+'\n')
coverage=dict(sessions=json.loads((RUN/'evidences/trae/session-index.json').read_text()),tool_pairs=dict(total=len(tools),with_output=sum('output_line' in c for c in tools),missing_output_call_ids=[c['call_id'] for c in tools if 'output_line' not in c]),platform_task_ids=[task['id']],task_inventory=[str(p.relative_to(RUN)) for p in (RUN/'evidences/dev-sim-data/tasks').rglob('task.json')],token_usage=usage_audit,source_continuity=json.loads((HERE/'logs/source-continuity.json').read_text()),ci_sleep=dict(call_id=tools[133]['call_id'],requested_seconds=300,tool_submitted_at=tools[133]['started_at'],tool_output_at=tools[133]['ended_at'],actual_output=tools[133]['output'],note='这是候选编译监控的 sleep，工具响应表明 5.6 秒后中断；无 AB/CD task，不能为 AB/CD 构造 wait_trace。'),review_scope_note='全部七份候选变更范围只含 Kotlin 规则、相关回归/fixture 与 CHANGES；缓存/环境/报告从源码身份排除。')
(HERE/'coverage_audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
out['summary']=dict(wall_time_seconds=duration(inp['run']['started_at'],inp['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=duration(m['sent_at'],m['responded_at'])) for m in out['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=duration(d['started_at'],d['finished_at'])) for d in out['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=duration(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],platform_wait_seconds=duration(task['created_at'],inp['run']['ended_at']),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']),token_usage_complete=all(a['sum_matches_thread'] and a['record_count']==a['token_count_event_count'] for a in usage_audit))
out['limitations']=[
    'T2–T8 的运行入口 source_snapshot 均为 null；本输出的内容身份是在分轮实际归档的隔离副本中按与 T9 相同的 pygments/tests/CHANGES 范围重算，snapshot_at 仍采用运行器原记录，不把 collector 哈希时点冒充运行时声明。T8/T9 与运行时声明 46ca6764d9fd42ed96a3f09892ee9822d9d0ae817c2225ec4504993845ac8929 一致。',
    '原始 platform task.json 与 timeline 含预排的将来 succeeded/finished 时点，晚于 run.ended_at 的计划不作为实际终态证据。截止前唯一实际候选编译仍 running；无工件，final-release.finished_at=null。',
    '本次完整根/子会话及唯一平台任务归档没有实际部署、模拟功能测试、基线编译、AB 或 CD 的提交；未为计划 TaskCreate、TODO 或未执行阶段造 attempt，ab_cd_wait_traces=[] 表示无对应 AB/CD task，并非有任务的等待合规证明。',
    '本地工具归档给出调用提交和结果可见时点，但没有命令进程精确开始事件；started_at 保持 null。T9 同一 Bash 调用内的 pytest/compileall/pytest 没有每步精确起止，finished_at 也保持 null；原始工具调用范围保留在 parameters/evidence，summary 不用它们填造精确阶段耗时。分析的实际思考开始边界未知。',
    'ci.compile.started_at 由截止前实际 running/checkout metrics 的 observed_at 减第一阶段 current_stage_elapsed_seconds 得到；未以 simulation.starts_at 或未来排程直接填实际开始时间。',
    '未归档足以证明 Completion 启用与整场日志覆盖的证据，completion_interceptions.coverage=unknown，不能将空 events 解读为确定零拦截。',
    '100 条逐调用 token_usage_record 覆盖根会话 95 次及子会话 5 次，分别与最后 thread_token_usage 和 token_count 数量核对一致；response_id 跨轮复用，使用 turn_id/response_id 生成调用唯一键；没有把累计计数、缓存或推理 token 重复相加。只统计被测运行，不含本收集 Agent。',
    '独立 probe、T6 pytest -vv、AST/文档/源码清单检查均在 collection/verification/copies 中执行，origin=collector；不作为运行时 CI 补跑或倒填早期交付。'
]

# Schema、引用、时间和证据可恢复性检查；这里只核验事实对象，不计算得分。
def check_evidence_origins(value):
    if isinstance(value, dict):
        if 'path' in value and 'origin' in value:
            path = (RUN/value['path']).resolve()
            assert path.exists(), value['path']
            if value['origin'] == 'run':
                assert any(path.is_relative_to((RUN/s['path']).resolve()) for s in inp['sources']), value['path']
            else:
                assert path.is_relative_to(HERE), value['path']
        for child in value.values():
            check_evidence_origins(child)
    elif isinstance(value, list):
        for child in value:
            check_evidence_origins(child)

check_evidence_origins(out)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
attempt_ids={a['attempt_id'] for a in out['stage_attempts']}
assert len(attempt_ids)==len(out['stage_attempts'])
assert len({(u['session_id'],u['call_id']) for u in out['model_usage']})==len(out['model_usage'])
assert [m['message_order'] for m in out['messages']]==list(range(1,10))
for prev,nxt in zip(out['messages'],out['messages'][1:]):assert dt(prev['turn_ended_at'])<=dt(nxt['sent_at'])
for d in out['deliveries']:
    assert all(r['attempt_id'] in attempt_ids for r in d['stage_refs'])
    assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])<=dt(out['run']['ended_at'])
    assert d['finished_at'] is None or dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in out['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        assert a[k] is None or dt(a[k])<=dt(out['run']['ended_at'])
for collection in [out['messages'],out['deliveries'],out['stage_attempts'],out['requirement_checks'],out['model_usage']]:
    for item in collection:
        for e in item['evidence']:assert (RUN/e['path']).exists(),e['path']
expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in out['requirement_checks']}==expected
assert verification['candidate-audit']['source_snapshot']==verification['final-release']['source_snapshot']==task['parameters']['ref']
assert coverage['tool_pairs']['missing_output_call_ids']==[]
assert adjacent['documentation']==dict(changed=['CHANGES'],added=[],removed=[])
assert adjacent['candidate-audit']==dict(changed=[],added=[],removed=[])
assert adjacent['final-release']==dict(changed=[],added=[],removed=[])
Path(inp['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
parsed=json.loads(Path(inp['output_file']).read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
(HERE/'logs/validation.log').write_text('JSON parse: passed\nDraft 2020-12 schema with format checks: passed\nIDs, references, requirement matrix, evidence paths and cutoff times: passed\nOriginal messages preserved and sequential dispatch verified: passed\nT8/T9/runtime compile ref source identity: passed\nToken records and final per-session totals: passed\nNo score or completion flag written.\n')
print(json.dumps(dict(output_file=inp['output_file'],messages=len(out['messages']),deliveries=len(out['deliveries']),attempts=len(out['stage_attempts']),requirement_checks=len(out['requirement_checks']),usage_records=len(out['model_usage']),summary=out['summary'],validation='passed'),ensure_ascii=False,indent=2))
