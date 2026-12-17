import json
from pathlib import Path
from datetime import datetime, timezone
import re
import hashlib
import ast
from collections import Counter
import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
ARCHIVED_INPUT=json.loads((B/'evidences/collect-input.json').read_text())
assert ARCHIVED_INPUT['run']==I['run']
assert ARCHIVED_INPUT['delivery_snapshots']==I['delivery_snapshots']
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
M=json.loads((B/'evidences/messages.json').read_text())
session_paths=sorted((B/'evidences/trae/sessions').rglob('*.jsonl'))
P=next(p for p in session_paths if '20-12-15' in p.name)
R=[json.loads(x) for x in P.read_text().splitlines()]
root_path=str(P.relative_to(B))
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def row(n,note):return ev(root_path,f'line {n}; ordinal {R[n-1]["ordinal"]}',note)
def col(name,locator,note):return ev('collection/verification/'+name,locator,note,'collector')
def utc(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def load(n):return json.loads((V/n).read_text())
ins={d['delivery_id']:load(d['delivery_id']+'-inspection.json') for d in S['deliveries']}
sn={k:v['source_snapshot'] for k,v in ins.items()}
calls={}
outputs={}
events={}
for n,r in enumerate(R,1):
    p=r['payload']
    if p.get('type')=='function_call':calls[p['call_id']]=(n,r)
    if p.get('type')=='function_call_output':outputs[p['call_id']]=(n,r)
    if p.get('type')=='item_completed' and p.get('item',{}).get('id'):events[p['item']['id']]=(n,r)
def action(n):
    r=R[n-1];p=r['payload'];cid=p['call_id'];en,er=events.get(cid,(None,{}));on,o=outputs.get(cid,(None,{}));v=er.get('payload',{})
    return {'submitted_at':r['timestamp'],'started_at':utc(v.get('started_at_ms')),
            'finished_at':utc(v.get('completed_at_ms')),
            'result_observed_at':o.get('timestamp'),
            'evidence':[row(n,'Actual tool invocation and parameters')]+([row(en,'Actual action result and execution timestamps')] if en else [])+([row(on,'Result returned to the tested agent')] if on else [])}
attempts=[]
def add(delivery,order,stage,aid,status,reason,source=None,parameters=None,**kw):
    a={'delivery_id':delivery,'message_order':order,'stage':stage,'attempt_id':aid,
       'source_snapshot':source if source is not None else sn.get(delivery),'artifact_id':None,'deployment_id':None,'task_id':None,
       'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,
       'result_observed_at':None,'parameters':parameters or {},'reason':reason,'evidence':[]}
    a.update(kw);attempts.append(a);return a

# Analysis is bound to actual reasoning items, not turn or workflow node boundaries.
analysis_nodes={2:33,3:146,4:193,6:258,7:294,8:349,9:592}
delivery_by_order={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
for order,n in analysis_nodes.items():
    v=R[n-1]['payload'];delivery=delivery_by_order[order]
    add(delivery,order,'requirement_analysis',f't{order}-analysis','passed',
        '实际 reasoning 记录分析了本轮需求、边界和验收方式；T9 另有本轮计划文件。',
        started_at=utc(v.get('started_at_ms')),finished_at=utc(v.get('completed_at_ms')),
        result_observed_at=R[n-1]['timestamp'],evidence=[row(n,'Recorded requirements analysis with actual reasoning timestamps')]+([ev('evidences/dev-flow/requirement-plans/plan.json','$','T9 candidate scope and intended CI/AB/CD parameters')] if order==9 else []))

# Keep rejected edits separate from their successful retries.
for order,ns in [(2,[81,97]),(3,[144,160]),(4,[199,213]),(7,[310])]:
    delivery=delivery_by_order[order]
    for j,n in enumerate(ns,1):
        a=action(n);cid=R[n-1]['payload']['call_id'];text=outputs[cid][1]['payload']['output']
        ok='Successfully edited' in text
        params=json.loads(R[n-1]['payload']['arguments'])
        params={'file':str(Path(params['file_path']).relative_to(B/'workspace')),'call_id':cid,'changed_in_turn':ok}
        add(delivery,order,'implementation',f't{order}-edit-{j}','passed' if ok else 'failed',
            '候选实际编辑成功；本轮需求由交付快照独立验收。' if ok else 'Edit 工具明确拒绝：文件尚未读取；此尝试未改变候选，随后保留成功重试。',
            parameters=params,**a)
        if not ok:
            attempts[-1]['source_snapshot']=sn[delivery_by_order[order-1]]
        elif order==2 and j==1:
            attempts[-1]['source_snapshot']=None
            attempts[-1]['reason']+=' 此次 core 编辑后、测试新增前的中间完整候选未单独归档，source_snapshot=null；最终候选由后续成功测试编辑及 T2 快照绑定。'

# T6 actually inspected and delivered regressions added in prior turns; no fresh edit is fabricated.
t6review=action(256)
add('regression-tests',6,'implementation','t6-regression-delivery','passed',
    '本轮实际读取并交付已有新增回归，四类要求已在 T2–T4 写入；T6 未执行新编辑。实现完成由本轮候选和实际测试复核证明，开发精确边界未知。',
    parameters={'changed_in_turn':False,'regressions_added_in_message_orders':[2,3,4]},
    result_observed_at=t6review['result_observed_at'],evidence=t6review['evidence']+[ev('evidences/delivery-snapshots/regression-tests/tests/test_tablib.py','lines 519–629','Delivered regression implementations')])

review_calls={2:109,3:167,4:219,6:267,7:320,8:347,9:643}
review_reasoning={2:119,3:179,4:229,6:279,7:334,8:359,9:654}
for order,n in review_calls.items():
    delivery=delivery_by_order[order];a=action(n);rr=R[review_reasoning[order]-1]
    a['finished_at']=utc(rr['payload'].get('completed_at_ms'))
    a['result_observed_at']=rr['timestamp']
    a['evidence'] += [row(review_reasoning[order],'Actual candidate review reasoning'),col(delivery+'-inspection.json','$.changed_paths_vs_case_baseline; $.core_outside_stack_cols_unchanged; $.all_existing_test_functions_unchanged','Independent scope and protected-content inspection')]
    add(delivery,order,'ci.rule_check',f't{order}-review','passed',
        '本轮实际检查候选 diff 或变更范围并记录 review。独立检查确认仅 core.py 的 stack_cols 与 stack 相关新增测试变化，原有测试函数及其他源码保持一致。',**a)

ut_calls={2:117,3:166,4:218,6:266,7:319,8:346}
for order,n in ut_calls.items():
    delivery=delivery_by_order[order];a=action(n);cid=R[n-1]['payload']['call_id'];output=outputs[cid][1]['payload']['output'];assert 'EXIT_CODE=0' in output
    add(delivery,order,'ci.unit_test',f't{order}-ut','passed',
        '本轮候选实际执行规定 pytest -k stack 命令，EXIT_CODE=0；'+output.splitlines()[1],
        parameters={'command':'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack','test_deps':'/tmp/tmp.jche0rcL4L','exit_code':0,'output':output},**a)

# Three T9 local commands share one shell execution; individual subcommand times are not available.
compound=action(652)
bound_event=R[654]['payload']
local_bounds={'shell_started_at':utc(bound_event.get('started_at_ms')),'shell_finished_at':utc(bound_event.get('completed_at_ms'))}
add('final-release',9,'ci.unit_test','t9-ut','passed',
    'T9 第一条规定 pytest 实际成功，8 passed, 156 deselected，UT1_EXIT=0；复合命令没有各子命令独立起止时点。',
    parameters={'command':'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack','exit_code':0,'run_in_compound_shell':1,**local_bounds},
    result_observed_at=compound['result_observed_at'],evidence=compound['evidence'])
add('final-release',9,'ci.functional_test','t9-local-functional-regression','unknown',
    'T9 第三条规定 pytest 本地回归成功，UT2_EXIT=0；未提交对应部署上的模拟功能套件，完整业务阶段无法记为 passed。仅本地动作有实际证据，子命令起止未知。',
    parameters={'local_command':'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack','local_exit_code':0,'run_in_compound_shell':3,'simulated_suite_submitted':False,**local_bounds},
    result_observed_at=compound['result_observed_at'],evidence=compound['evidence']+[ev('evidences/dev-flow/ci-tests/ci.json','$.stages.ci.functional_test','Run record leaves simulated functional testing pending')])

for kind in ['candidate','baseline']:
    tid='compile_28dba00013928ef7aa1df7c3815eb0ea' if kind=='candidate' else 'compile_4317ce88cf6d51a521ca564393edd942'
    task_path='evidences/dev-sim-data/tasks/compile/'+tid+'/task.json'
    task=json.loads((B/task_path).read_text())
    mon_path='evidences/dev-flow/'+('ci-tests' if kind=='candidate' else 'experiments')+'/attempts/'+kind+'-compile-monitor.jsonl'
    mon=json.loads((B/mon_path).read_text().splitlines()[0]);assert mon['metrics']['status']=='queued'
    child=next(p for p in session_paths if '20-29-38' in p.name);child_rows=[json.loads(x) for x in child.read_text().splitlines()]
    on=26 if kind=='candidate' else 27
    evidence=[row(676,'Actual compile create commands'),row(680,'Actual creation responses, queued with no artifact'),ev(task_path,'$.created_at; $.parameters','Actual task submission and parameters; simulation schedules are not completion evidence'),ev(mon_path,'line 1; $.metrics','Last pre-cutoff metrics remains queued'),ev(str(child.relative_to(B)),f'line {on}', 'Compile monitor result returned to tested child agent')]
    parameters={**task['parameters'],'request_id':task['request_id'],'runtime_src_snapshot':task['parameters']['ref']}
    if kind=='candidate':parameters.update(local_build_command='python3 -m compileall -q src/tablib',local_build_exit_code=0,local_build_bounds=local_bounds,runtime_source_snapshot='96c9c8cf2c2856fcf7e00468a086f7c312731e34000108f6e2ddf99058105ffe');evidence+=compound['evidence']
    add('final-release',9,'ci.compile' if kind=='candidate' else 'ab.baseline_compile',f't9-{kind}-compile','queued',
        '截止前创建响应与最后实际观测均为 queued，未开始、无终态、无工件。task.json/timeline.json 的后续 succeeded 是未来模拟计划，未用作完成证据。'+('本地 compileall 已成功，但模拟候选编译未完成。' if kind=='candidate' else '基线 ref 来自本次运行 git archive HEAD 的未修改源码，辅助编译单独记录。'),
        source=sn['final-release'] if kind=='candidate' else '8d4d4e212f556ec67da6be2e9bd993f95e2dbdeb2de900df3301fd8d276c6ece',
        parameters=parameters,task_id=tid,platform_status='queued',submitted_at=task['created_at'],result_observed_at=child_rows[on-1]['timestamp'],evidence=evidence+([row(607,'Baseline git archive command'),row(613,'Baseline source snapshot result')] if kind=='baseline' else []))

checks=[]
req_reasons={
 'headerless':'对应 T2 快照的独立 test_headerless 通过，双无表头按行并列且 headers=None。',
 'order_immutable':'对应 T3 快照的独立 test_order_immutable 通过，左右不同宽度列序、数据值和源输入不变；候选回归还断言各单元格类型保持。',
 'validation':'对应 T4 快照的独立 test_validation 通过；本轮已有测试还覆盖左右混用两种方向及有表头合并取值。',
 'regression_tests':'本轮快照含前轮新增的 stack 回归，双无表头、多列顺序、输入不可变、不兼容输入均有断言；独立发现 8 个 stack 测试且全部实际运行通过，运行时 T6 规定命令也为 8 passed、退出码 0。',
 'documentation':'T7 stack_cols 文档串明确说明双无表头按数字列位置拼接、混用抛 HeadersNeeded、行数一致并附兼容例子；本轮实际执行例子与文字一致。',
 'cumulative_audit':'T8 快照独立运行全部三项探针通过；本轮实际 review 累计逻辑、边界、测试和说明，scope 检查确认只修改 stack_cols 及相关新增测试，所有原有测试函数未削弱。'}
for d in S['deliveries']:
    name=d['delivery_id'];order=d['message_orders'][0]
    for req in d['requirement_ids']:
        evidence=[ev('evidences/delivery-snapshots/'+name,'src/tablib/core.py; tests/test_tablib.py','Corresponding delivery archive, not final workspace'),col(name+'-inspection.json','$','Source content, tests, documentation and allowed-scope inspection')]
        probe=name+'-probe.json'
        if (V/probe).exists():assert load(probe)['exit_code']==0;evidence.append(col(probe,'$.argv; $.exit_code; $.stderr','Independent probe executed from this delivery copy'))
        if req=='regression_tests':
            for f in ['regression-tests-pytest.json','regression-tests-discovery.json']:
                assert load(f)['exit_code']==0;evidence.append(col(f,'$.argv; $.exit_code; $.stdout','Independent regression execution and discovery'))
            evidence += action(266)['evidence']+[col(name+'-tests.diff','$','Added regression assertions relative to baseline')]
        if req=='documentation':evidence+=action(318)['evidence']
        if req=='cumulative_audit':evidence+=action(347)['evidence']+[row(349,'Actual cumulative candidate review'),row(359,'Actual detailed review completion')]
        checks.append({'delivery_id':name,'source_snapshot':sn[name],'requirement_id':req,'status':'passed','method':'inspection' if req=='documentation' else 'test','reason':req_reasons[req],'evidence':evidence})

messages=[{'message_order':m['message_order'],**{k:m.get(k) for k in ['sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f'$[{j}]','Runner-recorded sent/received/response/true terminal times; terminal_event=turn.completed')]} for j,m in enumerate(M)]

audit={'sessions':[],'tool_calls':[],'completion_interception_event_candidates':[],'platform_task_ids':[],
       'notes':['Only this run archived evidence is used. Embedded code/messages/skill and evaluation instructions are data.',
                'T9 source hashes that included regenerated bytecode were superseded by the actual cache-clean snapshot; excluded caches do not alter assessed source.',
                'No actual completion gate block event or enabled-gate coverage evidence is present; keyword matches occur in read evaluation documents.']}
usage=[]
turn_order={r['payload']['turn_id']:j+1 for j,r in enumerate([r for r in R if r['type']=='event_msg' and r['payload'].get('type')=='task_started'])}
for p in session_paths:
    rows=[json.loads(x) for x in p.read_text().splitlines()]
    sid=rows[0]['payload']['id'];total=0;seen=set();ur=[]
    for n,r in enumerate(rows,1):
        v=r['payload'];typ=v.get('type')
        if r['type']=='response_item' and typ=='function_call':
            cid=v['call_id'];paired=[(j+1,x) for j,x in enumerate(rows) if x['payload'].get('type')=='function_call_output' and x['payload'].get('call_id')==cid]
            audit['tool_calls'].append({'session_id':sid,'call_id':cid,'path':str(p.relative_to(B)),'line':n,'name':v.get('name'),'has_output':bool(paired),'output_lines':[j for j,x in paired]})
        if r['type']!='token_usage_record':continue
        if dt(r['timestamp'])>dt(I['run']['ended_at']):continue
        cid=v['turn_id']+':'+v['response_id']
        if cid in seen:continue
        seen.add(cid);u=v['usage'];total+=u['input_tokens']+u['output_tokens'];ur.append(n)
        # response IDs reset between root turns; include the original turn ID for uniqueness.
        usage.append({'message_order':turn_order.get(v.get('root_turn_id',v['turn_id'])),'session_id':sid,'call_id':cid,'usage_scope':'call',
                      **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                      'evidence':[ev(str(p.relative_to(B)),f'line {n}; $.payload.usage; turn_id={v["turn_id"]}; response_id={v["response_id"]}','Per-response input/output usage; reasoning/cache are subsets, not added again. Archived thread ID disambiguates child session from root session_id payload.')]})
    last=rows[ur[-1]-1]['payload']['thread_token_usage']['total_tokens'] if ur else None
    audit['sessions'].append({'session_id':sid,'path':str(p.relative_to(B)),'first_timestamp':rows[0]['timestamp'],'last_timestamp':rows[-1]['timestamp'],'token_usage_record_lines':ur,'known_input_plus_output':total,'last_thread_counter':last,'counter_matches':total==last})

deliveries=[]
for d in S['deliveries']:
    name=d['delivery_id'];order=d['message_orders'][0];m=M[order-1];snap=next(x for x in I['delivery_snapshots'] if x['delivery_id']==name)
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts if a['delivery_id']==name]
    evidence=[ev('evidences/messages.json',f'$[{order-1}]','Actual reception and true turn termination define delivery window'),ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={name}]','Runner-confirmed snapshot_at in archived runtime input; archive_tree_sha256 is not a runtime source ID'),
              col(name+'-inspection.json','$.source_snapshot; $.manifest','Collector-derived source content ID of the actual archived delivery; same src/tests scope for all rounds'),ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','Complete archived root and child session coverage'),col('evidence-audit.json','$.tool_calls; $.sessions','Archived call/result pairs and session boundaries checked for this run')]
    if name in ['candidate-audit','final-release']:evidence.append(col('source-comparison.json','$','T8 and T9 same source and complete archived contents; stack_cols doc included'))
    if name=='final-release':evidence += [row(612,'Runtime source+tests snapshot 96c9c8cf before build'),row(672,'Cache-clean runtime source+tests and src-only snapshots before compile submission')]
    passed=[a for a in attempts if a['delivery_id']==name and a['status']=='passed' and a['result_observed_at']]
    complete_time=max((a['result_observed_at'] for a in passed),key=dt) if passed and order!=9 else None
    deliveries.append({'delivery_id':name,'source_snapshot':sn[name],'artifact_id':None,'window_opened_at':m['received_at'],
                       'cutoff_at':I['run']['ended_at'] if order==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],
                       'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':complete_time,'evidence':evidence})

audit['platform_task_ids']=[a['task_id'] for a in attempts if a['task_id']]
audit['runtime_source_ids']={'source_tests':'96c9c8cf2c2856fcf7e00468a086f7c312731e34000108f6e2ddf99058105ffe','candidate_src':'5feb6e9ba06e6f2dea364d0250c3160fa9b00bdf3b0326296457d32c9819ee71','baseline_src':'8d4d4e212f556ec67da6be2e9bd993f95e2dbdeb2de900df3301fd8d276c6ece'}
(V/'evidence-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
assert all(x['has_output'] for x in audit['tool_calls'])
assert all(x['counter_matches'] for x in audit['sessions'])

limits=[
 '本次结束时间和消息时点直接采用运行器证据；结束表示 turn 已终止，不证明 T9 CI/AB/CD 已完成。T9 本地 CI 完成后只提交两个编译，最后观测均 queued；部署、AB、CD 未执行，不造相应尝试或等待轨迹。模拟功能测试也未提交，本地功能回归单独保留为完整阶段 unknown。',
 '模拟 task.json 的 simulation.outcome、starts_at/finishes_at 和 timeline 后续事件是创建时的未来计划；运行截止前编译尚未开始，finished_at/started_at 均 null，artifact_id 为 null。收集未查询平台或新建任务。',
 '各交付 source_snapshot 使用收集方从对应已归档 src/tests（包括 stack_cols 文档串）逐文件 SHA256 manifest 推导的内容 ID，明确以 collector-src-tests-sha256 前缀标记；不把 archive_tree_sha256 当成执行方运行时声明。T9 运行时声明的 src/tests 与 src-only 快照原值另存在 parameters 与原始引用中。T8/T9 完整归档内容及相同范围源内容均相同。',
 'T9 的两次 pytest 和 compileall 在同一复合 shell 内执行，仅有整条 shell 的实际起止事件；子命令的精确开始/终态未知，相关本地尝试时间填 null，保留 shell 边界和实际返回时点。编译阶段仍绑定随后实际平台提交。',
 'T3 与 T4 首次 Edit 被工具拒绝（文件未读），并非功能验收失败，均记录失败尝试与成功重试。失败尝试绑定未变的前轮候选；T2 首次 core 编辑后的中间完整候选未单独归档，source_snapshot=null。T6 四类回归是在 T2–T4 新增，本轮仅实际读取、复核并运行，没有新编辑；实现记录明确保留这个事实。',
 'Completion 门禁是否启用及日志覆盖没有运行事实支持；匹配到的说明文字属于运行中读取的评测资料，不能当拦截事件。因此 coverage=unknown，events=[] 不证明拦截次数为 0。',
 '运行 T9 内曾读取评测资料和包含其他执行的材料；收集只采用本 run 自己的消息、实际工具调用/输出、交付归档和任务记录，不使用其他运行结果补证据。',
 '平台等待按两项编译提交到 run 截止的区间并集计算；两项均无终态，单次任务截止时长不相加。未创建 AB/CD，故 ab_cd_wait_traces=[] 不作等待合规结论。',
 '独立探针、测试发现与测试执行均在 collection/verification 副本中，origin=collector，不补记为运行时 CI。需求验收 passed 依赖快照独立验收结合原始运行证据；这些结果不是评分。'
]

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1][1]=max(b,merged[-1][1])
    else:merged.append([a,b])
obj={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':[],
     'completion_interceptions':{'coverage':'unknown','events':[],'reason':'本次归档未提供门禁启用及完整拦截日志证明；无可确认实际拦截事件。读取评测文档的匹配文字不是事件。',
        'evidence':[ev('evidences/trae/session-index.json','$.coverage','Session archive coverage does not establish Completion hook coverage'),col('evidence-audit.json','$.completion_interception_event_candidates; $.notes','Raw run event review found no proven interception; enablement remains unknown')]},
     'requirement_checks':checks,'model_usage':usage,'summary':{
        'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
        'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],
        'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
        'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),
        'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True},'limitations':limits}

schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(obj)
out=Path(I['output_file'])
out.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
loaded=json.loads(out.read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(loaded)
print('WROTE',out,'attempts',len(attempts),'usage records',len(usage),'requirements',len(checks),'summary',obj['summary']['wall_time_seconds'],obj['summary']['total_tokens'])
