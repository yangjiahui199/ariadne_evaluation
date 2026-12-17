import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

V=Path(__file__).resolve().parent
B=V.parents[1]
inp=json.loads((B/'collection/collect-input.json').read_text())
rules=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
idx=json.loads((V/'event-index.json').read_text())
verification=json.loads((V/'snapshot-verification.json').read_text())
raw_messages=json.loads((B/'evidences/messages.json').read_text())
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def tev(c,note):
    return ev(c['path'],f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}",note)
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def args(c): return json.loads(c['arguments'])
def command(c): return args(c).get('command','') if c['name']=='Bash' else ''
def tools(order=None,sid=None): return [c for c in idx['tools'] if (order is None or c['message_order']==order) and (sid is None or c['session_id']==sid)]

# Runner traces map each real subprocess session to a business node.
nodes={}
coverage_rows=[]
for p in sorted((B/'evidences/dev-flow/code-flow').glob('*/**/events.jsonl')):
    rows=[json.loads(s) for s in p.read_text().splitlines()]
    sid=next(r['thread_id'] for r in rows if r['type']=='thread.started')
    session=next(s for s in idx['sessions'] if s['session_id']==sid)
    nodes[(session['message_order'],p.parent.name)]=sid
    turns=[r for r in rows if r['type']=='turn.completed']
    records=[u for u in idx['usage'] if u['session_id']==sid]
    sums={k:sum(u['usage'].get(k,0) for u in records) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
    expected=turns[-1]['usage'] if turns else None
    coverage_rows.append({'message_order':session['message_order'],'node':p.parent.name,'session_id':sid,'events_path':str(p.relative_to(B)),'session_path':session['path'],'usage_records':len(records),'call_usage_sum':sums,'turn_usage':expected,'usage_matches':expected is not None and all(sums[k]==expected.get(k,0) for k in sums),'tool_calls':len(tools(sid=sid)),'paired_outputs':sum(c['output_line'] is not None for c in tools(sid=sid))})
coverage={'scope':'Only this run; 9 runner turns and all 38 thread.started sessions archived in collect-input. No delegation tools appear; TaskCreate/TaskUpdate are local task tracking. Bash source and paired outputs are included.','sessions':coverage_rows,'all_sessions_mapped':set(nodes.values())=={s['session_id'] for s in idx['sessions']},'all_tools_paired':all(c['output_line'] is not None for c in idx['tools']),'tool_names':dict(Counter(c['name'] for c in idx['tools']))}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))

delivery_order={d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}
ut_metas={o:json.loads((B/f'evidences/dev-flow/ci-tests/unit-test/attempts/{i:04d}/meta.json').read_text()) for i,o in enumerate([2,3,4,6,7,8,9],1)}
baseline_source='02a5a9ab6a7b4da3d52fe2771b2bf1f84f9d500cf8ed2ffad4a8f8494a4f530f'
source_by_order={o:d['source_snapshot'] for o,d in ut_metas.items()}
source_by_order[1]=baseline_source
source_by_order[5]=source_by_order[4]
candidate_source=source_by_order[9]
messages=[]
for m in raw_messages:
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录的消息发送、接收、回复和真正结束时点。'),ev('evidences/turns.jsonl',f"line {m['message_order']}",'同一次运行的逐轮结束记录。')]})
attempts=[]
def add(stage,aid,order,status='passed',source=None,evidence=None,reason='',parameters=None,**kwargs):
    row={'delivery_id':delivery_order.get(order),'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':source if source is not None else source_by_order.get(order),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':parameters or {},'reason':reason,'evidence':evidence or []}
    row.update(kwargs); attempts.append(row); return row

# These are actual analyses with recorded plan construction, not turn termination assertions.
for o in range(1,10):
    sid=nodes[(o,'requirement_plan')]
    cs=tools(sid=sid)
    plans=[c for c in cs if c['name'] in ['Write','Edit'] and str(args(c).get('file_path','')).endswith('requirement-plans/plan.json')]
    gates=[c for c in cs if c['name']=='Write' and str(args(c).get('file_path','')).endswith('requirement-plans/gate.json')]
    if not plans and o in {6:97,8:185,9:172}: plans=[c for c in cs if c['line']=={6:97,8:185,9:172}[o]]
    if not gates and o==6: gates=[c for c in cs if c['line']==158]
    if not plans: raise ValueError(('missing actual plan',o))
    for c in plans:
        if c['name']=='Write': json.loads(args(c)['content'])
    evidence=[tev(c,'本轮实际写入/更新的需求计划，含需求、约束和验收项。') for c in plans]
    if gates:evidence.append(tev(gates[-1],'本轮计划自检记录；与具体计划内容合并判定。'))
    add('requirement_analysis',f'analysis-T{o}',o,evidence=evidence,reason='本轮会话实际分析并更新需求计划、边界与验收；业务阶段精确起止未测量，未使用外层 node 时间。',result_observed_at=(gates[-1] if gates else plans[-1])['output_timestamp'],parameters={'node':'requirement_plan','session_id':sid})

for o in [2,3,4,6,7]:
    sid=nodes[(o,'implement')];cs=tools(sid=sid)
    edits=[c for c in cs if c['name'] in ['Edit','Write'] and str(args(c).get('file_path','')).endswith(('src/semver/version.py','tests/test_index.py'))]
    result_calls=[c for c in cs if c['name']=='Write' and str(args(c).get('file_path','')).endswith('implementations/implementation.json')]
    evidence=[tev(c,'本轮真实源码/测试/说明修改及工具结果。') for c in edits]
    evidence += [tev(c,'本轮实现业务记录，包含候选和完成的 TODO。') for c in result_calls]
    did=delivery_order[o]
    evidence.append(ev('collection/verification/snapshot-verification.json',f'$["{did}"].diff_from_case_baseline','本轮归档候选的变更和逐文件内容指纹。','collector'))
    reason='本轮归档候选包含要求的实现；内容由独立需求验收复核。精确业务阶段起止未测量。'
    if o==6: reason='T6 未新增文件修改：T2–T4 已加入本需求回归；本轮实际复核、收集并执行这些回归，将既有实现作为本轮候选交付。不能将无修改自述当作新增代码。'
    add('implementation',f'implementation-T{o}',o,evidence=evidence,reason=reason,result_observed_at=(result_calls[-1]['output_timestamp'] if result_calls else edits[-1]['output_timestamp'] if edits else None),parameters={'source_edit_calls':len(edits),'node':'implement','new_source_edits':bool(edits)})

for i,o in enumerate([1,2,3,4,6,7,8,9],1):
    rel=f'evidences/dev-flow/ci-tests/rule-review/attempts/{i:04d}'
    meta=json.loads((B/rel/'meta.json').read_text())
    sid=nodes[(o,'ci_test')]; cs=tools(sid=sid)
    reports=[c for c in cs if c['name']=='Write' and str(args(c).get('file_path','')).endswith(f'rule-review/attempts/{i:04d}/report.md')]
    if i==8 and not reports: reports=[c for c in cs if c['name']=='Bash' and c['line']==476]
    evidence=[ev(rel+'/meta.json','$','本轮独立 review attempt 与变更范围核对。'),ev(rel+'/report.md',None,'累计差异、负索引边界和受保护路径检查记录。')]
    if reports:evidence.append(tev(reports[-1],'本轮 review 报告实际落盘；不是跨轮复用。'))
    if o in delivery_order:evidence.append(ev('collection/verification/snapshot-verification.json',f'$["{delivery_order[o]}"].diff_from_case_baseline','独立检查对应交付快照；仅两处允许文件变化，无新增/删除。','collector'))
    add('ci.rule_check',f'rule-review-{i:04d}',o,evidence=evidence,reason='本轮真实 review 和候选差异均支持允许范围、受保护文件检查通过。review 精确业务起止未知；meta.checked_at 不替代工具时点。',result_observed_at=reports[-1]['output_timestamp'] if reports else None,parameters={'review_snapshot':meta.get('review_snapshot'),'changed_files':meta.get('changed_files',[]),'violations':meta.get('violations',[])})

# Explicitly enumerated executing commands, excluding copied logs/echoes and collect-only.
ut_calls=[(2,'implement',222),(2,'ci_test',85),(2,'ci_test',94),(3,'implement',109),(3,'implement',222),(3,'ci_test',124),(3,'ci_test',146),(4,'implement',95),(4,'implement',128),(4,'ci_test',122),(6,'implement',153),(6,'ci_test',136),(6,'ci_test',154),(7,'implement',178),(7,'ci_test',187),(8,'requirement_plan',112),(8,'requirement_plan',145),(8,'implement',98),(8,'ci_test',109),(8,'ci_test',148),(9,'ci_test',152),(9,'ci_test',460)]
local_t9=[]
for o,node,line in ut_calls:
    c=next(c for c in tools(sid=nodes[(o,node)]) if c['line']==line)
    out=str(c['output']); results=re.findall(r'\d+ passed in [0-9.]+s',out)
    if not results: raise ValueError(('missing test output',o,node,line))
    repetitions=2 if o==9 else 1
    for k in range(repetitions):
        aid=f"ut-{c['session_id'][:8]}-{line}"+(f'-run{k+1}' if repetitions==2 else '')
        evidence=[tev(c,'实际执行指定 pytest 命令并返回通过结果；重复运行各留一个尝试，纯日志复制不造尝试。')]
        params={'command':'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py','node':node,'result':results[k],'tool_call_started_at':c['timestamp'],'tool_call_finished_at':c['output_timestamp'],'test_snapshot':ut_metas[o]['test_snapshot'],'shared_tool_call':c['call_id'],'run_in_tool_call':k+1,'exit_code':0}
        row=add('ci.unit_test',aid,o,evidence=evidence,reason='指定候选本轮实际 pytest 成功；命令可能包括依赖准备/日志输出，工具首尾不是 pytest 的精确业务起止，保留为边界而不伪填时长。',parameters=params,submitted_at=c['timestamp'],result_observed_at=c['output_timestamp'])
        if o==9:local_t9.append(row)

platform_specs=[('ci.compile','ci-tests/compile/attempts/0001'),('ci.deploy','ci-tests/deploy/attempts/0001'),('ci.functional_test','ci-tests/functional-test/attempts/0001'),('ab.baseline_compile','experiments/baseline'),('ab','experiments/attempts/0001'),('cd','releases/attempts/0001')]
platform=[]
for stage,sub in platform_specs:
    rel='evidences/dev-flow/'+sub
    response=json.loads((B/rel/'get.json').read_text()); tid=response['id']
    observations=[]
    for c in tools(9):
        cmd=command(c)
        if f'dev_sim {response["kind"]} ' not in cmd or tid not in str(c['output']):continue
        for text in str(c['output']).splitlines():
            try:d=json.loads(text)
            except (ValueError,TypeError):continue
            if isinstance(d,dict) and d.get('id')==tid and d.get('status')=='succeeded':observations.append((c,d))
    if not observations:raise ValueError(('no real terminal observation',tid))
    terminal,terminal_response=min(observations,key=lambda a:a[0]['output_timestamp'])
    if not terminal_response.get('finished_at'):
        terminal_response=response
    creates=[c for c in tools(9) if f'dev_sim {response["kind"]} create ' in command(c) and tid in str(c['output'])]
    if not creates:raise ValueError(('no create',tid))
    evidence=[tev(creates[0],'运行时实际提交任务并取得 task ID。'),tev(terminal,'执行方在运行截止前收到成功终态；实际时间采用响应，未使用 simulator 的预定 outcome。'),ev(rel+'/create.json','$','保存的原始创建响应。'),ev(rel+'/get.json','$','运行时保存的成功响应、工件及参数。')]
    params=dict(response['parameters']);result=response['result']
    artifact=result.get('artifact') or params.get('candidate')
    deployment=None
    source=baseline_source if stage=='ab.baseline_compile' else candidate_source
    if stage=='ci.deploy':deployment=result['deployment']
    if stage=='ci.functional_test':
        artifact=next(p['artifact_id'] for p in platform if p['stage']=='ci.compile')
        deployment=next(p['deployment_id'] for p in platform if p['stage']=='ci.deploy')
        evidence.append(ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$','本轮套件绑定的部署和候选工件。'))
        evidence.extend(local_t9[0]['evidence']); evidence.extend(local_t9[-1]['evidence'])
    if stage=='ci.compile':evidence.extend(local_t9[0]['evidence']);evidence.extend(local_t9[-1]['evidence']);params['local_build_command']='python3 -m compileall -q src/semver';params['local_build_exit_code']=0
    if stage=='ab':
        bcall=next(c for c in tools(sid=nodes[(9,'ab_validate')]) if c['line']==166)
        evidence.append(tev(bcall,'基线以 git archive HEAD src 单独提取并得到与本运行原始源码相同的指纹。'))
        params['baseline_source_snapshot']=baseline_source
    row=add(stage,tid,9,source=source,evidence=evidence,reason='原始运行响应证实业务成功；候选、工件、部署及实际参数已关联，未按最低时长改写业务状态。',parameters=params,artifact_id=artifact,deployment_id=deployment,task_id=tid,platform_status='succeeded',submitted_at=response['created_at'],started_at=response['started_at'],finished_at=response['finished_at'],result_observed_at=terminal['output_timestamp'])
    platform.append(row)

wait_traces=[]
for stage in ['ab','cd']:
    row=next(a for a in platform if a['stage']==stage);tid=row['task_id']
    cs=[c for c in tools(9) if c['name']=='Bash' and tid in command(c) and re.search(r'\bsleep\s+\d',command(c)) and row['submitted_at']<=c['timestamp']<=row['result_observed_at']]
    waits=[]
    for c in cs:
        requests=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',command(c))
        if len(requests)!=1:raise ValueError(('multiwait needs manual parse',c['line']))
        requested=float(requests[0]);upper=elapsed(c['timestamp'],c['output_timestamp'])
        if upper<requested:raise ValueError(('sleep not completed',c['line']))
        waits.append({'wait_id':c['call_id']+'-sleep1','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':upper,'evidence':[tev(c,f'单次 sleep 后的同一命令已返回平台响应，确认等待完成；实际 sleep 精确起止未测量，下界为已完成请求 {requested:g}s，上界为整次工具调用 {upper:g}s，不能将调用边界当作精确 sleep 时点。')]})
    wait_traces.append({'attempt_id':tid,'task_id':tid,'stage':stage,'coverage':'complete','waits':waits,'reason':'该任务提交至成功被观察到的完整业务会话、全部 Bash 命令及配对输出已归档；无委派、未完成工具或隐藏循环等待。每条命令只有一次显式 sleep，等待完成后继续查询。工具超时参数不计为 sleep。','evidence':[ev('collection/verification/coverage-audit.json','$.sessions','全部根业务会话与工具输出覆盖审计；原始日志路径逐行列出。','collector'),ev(next(s['path'] for s in idx['sessions'] if s['session_id']==nodes[(9,'ab_validate' if stage=='ab' else 'cd_release')]),None,'该任务完整会话日志，包括提交、全部等待/查询和成功终态。')]})

checks=[]
for d in rules['deliveries']:
    did=d['delivery_id'];o=d['message_orders'][0];src=source_by_order[o]
    for rid in d['requirement_ids']:
        evidence=[ev('evidences/collect-input.json',f'$.delivery_snapshots[{[s["delivery_id"] for s in inp["delivery_snapshots"]].index(did)}]','本轮实际截止快照和归档位置。'),ev('collection/verification/snapshot-verification.json',f'$["{did}"]','绑定本轮快照的独立检查、完整文件指纹和基线差异。','collector')]
        if rid in ['direct_index','slice_index','invalid_index','cumulative_audit']:
            method='test';evidence.append(ev(f'collection/verification/{did}-probe.log',None,'仅在本轮快照隔离副本执行 case 规定探针；退出码 0。','collector'))
            reason={'direct_index':'自定义 __index__ 可读取五个实际版本部分。','slice_index':'__index__ 切片起止、缺省边界、步长和单元素返回通过指定探针。','invalid_index':'负直接/切片边界与越界 IndexError；仅 __int__、错误切片起点和 float TypeError 均通过。','cumulative_audit':'全部探针通过；本轮真实 review 核对累计源码、回归、docstring 和允许范围，快照只增加相关断言，未删除或放松旧测试。'}[rid]
        elif rid=='regression_tests':
            method='inspection';reason='候选 tests/test_index.py 相对原版新增 __index__ 直接/切片和仅 __int__ 错误输入回归，旧断言保持；T6 本地指定命令实际执行167例，并通过 collect-only 查明新增用例被发现。回归在 T2–T4 已写入，T6 本身无新增修改。'
            c=next(c for c in tools(sid=nodes[(6,'implement')]) if c['line']==161)
            evidence.append(tev(c,'本轮实际 collect-only 列出三类新增回归。'))
            c=next(c for c in tools(sid=nodes[(6,'ci_test')]) if c['line']==136)
            evidence.append(tev(c,'本轮指定命令实际运行全部167例，exit_code=0，无 skip/xfail。'))
            evidence.append(ev('evidences/delivery-snapshots/regression-tests/tests/test_index.py','lines 6, 54, 107, 167, 186','新增辅助索引类型和直接、切片、非法类型回归。'))
        else:
            method='inspection';reason='__getitem__ docstring 展示自定义 __index__ 与普通整数相同结果、切片边界及步长、None 默认边界、负直接和负切片边界 IndexError。'
            evidence.append(ev(f'evidences/delivery-snapshots/{did}/src/semver/version.py',f'line {verification[did]["getitem_lineno"]}','用户可见 docstring 内容由 AST 提取并检查。'))
        if rid=='cumulative_audit':evidence.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0007/report.md',None,'T8 当轮实际累计 review，非后续补做。'))
        checks.append({'delivery_id':did,'source_snapshot':src,'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence})

deliveries=[]
for d in rules['deliveries']:
    did=d['delivery_id'];o=d['message_orders'][0];m=messages[o-1]
    spec=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==did)
    current=[a for a in attempts if a['delivery_id']==did]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in current]
    observed=[a['result_observed_at'] for a in current if a['result_observed_at']]
    finish=max(observed) if observed and all(any(a['stage']==s and a['status']=='passed' and a['result_observed_at'] for a in current) for s in d['required_stages']) else None
    # Requirements are independently verified; runtime source snapshot confirms delivery association.
    evidence=[ev('evidences/messages.json',f'$[{o-1}]','本交付真实接收和截止事件。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{[s["delivery_id"] for s in inp["delivery_snapshots"]].index(did)}]','运行当时归档快照；archive_tree_sha256 仅为归档指纹。'),ev('collection/verification/snapshot-verification.json',f'$["{did}"].manifest','对应归档候选的源码、测试、文档逐文件指纹。','collector')]
    unit_idx=[2,3,4,6,7,8,9].index(o)+1
    evidence.append(ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{unit_idx:04d}/meta.json','$.source_snapshot, $.test_snapshot','运行时声明的 src 与 tests 指纹；独立归档文件指纹补充测试/文档关联。'))
    if o==9:evidence.append(ev('collection/verification/snapshot-verification.json','$.t8_t9_comparison','T8/T9 同范围全部受评文件内容完全一致。','collector'))
    deliveries.append({'delivery_id':did,'source_snapshot':source_by_order[o],'artifact_id':next((a['artifact_id'] for a in platform if a['stage']=='ci.compile'),None) if o==9 else None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if o==9 else m['turn_ended_at'],'snapshot_at':spec['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':finish,'evidence':evidence})

usage=[];seen=set()
for r in idx['usage']:
    key=(r['session_id'],r['response_id'])
    if key in seen:continue
    seen.add(key)
    u=r['usage']
    usage.append({'message_order':r['message_order'],'session_id':r['session_id'],'call_id':r['response_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(r['path'],f"line {r['line']}; response_id={r['response_id']}",'原始逐调用 usage；input 包括 cache 子集，推理是 output 子集，不重复相加。')]})
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
limitations=[
    'source_snapshot 使用运行原有 src 范围的内容指纹；不同测试候选可共享同一 src 指纹，测试/文档关联另由交付归档、test_snapshot 和 collection/verification/snapshot-verification.json 的全部文件 manifest 明确，未用 archive_tree_sha256 代替 source_snapshot。',
    '需求分析、实现和 review 未记录精确业务开始/结束；本地 pytest 工具调用包含 cd、依赖准备或日志输出，精确 pytest 起止未知。相关时间填 null，result_observed_at 仅用当时配对工具结果；工具调用边界和 pytest 自带 elapsed 保存于 parameters，不伪作业务耗时。',
    'AB/CD 单次 sleep 未单独测量起止，started_at/finished_at 填 null；已完成请求为实际下界，整次工具调用为上界。完整原始会话和配对结果支持全部等待可查，未将轮询间隔或超时参数作实际 sleep。',
    'Completion 门禁启用和专用日志覆盖证据缺失。已归档会话未显示实际拦截事件，completion_interceptions.coverage=unknown，不能报告已证实零拦截。',
    'T6 候选与 T4 相同，新回归在 T2–T4 已完成；本轮实际复核、收集并执行，未制造 T6 新源码修改。T1/T5/T8/T9 的 implement node 仅检查/保留候选，无新增实现尝试，未将节点结束自动记为 implementation。',
    '本轮被测 Agent 在 T1 读取了尚未投递的 case 消息、收集规则和探针（原始 T1 ci_test 会话 lines 82–94）。本收集仍只按运行器真实消息时点和各轮归档候选验收，未据此改写时间或评分。',
    '独立探针只用于 requirement_checks，origin=collector；没有新建平台任务或补记运行时 CI。所有明确业务成功均有当时工具响应，dev-sim-data/task.json 的预定成功未用作终态依据。'
]
result={'schema_version':json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())['properties']['schema_version']['const'],'run':inp['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'归档会话覆盖本运行业务动作，但没有证明 Completion 门禁启用及专用日志完整覆盖的运行证据；空事件数组不证明零拦截。','evidence':[ev('collection/verification/coverage-audit.json','$.sessions','已归档会话范围和类型审计；不包含可确认的 Completion 门禁覆盖证明。','collector')]},'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),'total_tokens':sum(r['input_tokens']+r['output_tokens'] for r in usage),'token_usage_complete':coverage['all_sessions_mapped'] and all(r['usage_matches'] for r in coverage_rows)},'limitations':limitations}
Path(inp['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('output',inp['output_file'])
print('counts',{'messages':len(messages),'deliveries':len(deliveries),'attempts':len(attempts),'requirements':len(checks),'usage':len(usage),'waits':[(t['stage'],len(t['waits'])) for t in wait_traces]})
print('usage_complete',result['summary']['token_usage_complete'],'tokens',result['summary']['total_tokens'])
