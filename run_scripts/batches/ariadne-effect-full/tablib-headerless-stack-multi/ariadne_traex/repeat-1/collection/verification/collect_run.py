import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

here = Path(__file__).resolve().parent
run = here.parent.parent
inp = json.loads((run/'collection/collect-input.json').read_text())
criteria = json.loads((run/'case_snapshot/evaluation/scoring.json').read_text())
messages = json.loads((run/'evidences/messages.json').read_text())
inspections = json.loads((here/'snapshot-inspections.json').read_text())
ari = next((run/'evidences/ariadne/sessions').iterdir())
ari_rel = str(ari.relative_to(run))
tools = json.loads((here/'tool-index.json').read_text())
calls = sorted([t for t in tools if t['type'] in ['function_call','custom_tool_call']], key=lambda t:t['timestamp'])
outputs = {(t['path'],t['call_id']):t for t in tools if t['type'].endswith('output')}
events = [(i,json.loads(l)) for i,l in enumerate((ari/'events.jsonl').open(),1)]
steps = sorted([(p,json.loads(p.read_text())) for p in (ari/'steps').glob('*.json')],key=lambda p:p[1]['created_at'])

def dt(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def norm(t):
    return dt(t).isoformat(timespec='microseconds').replace('+00:00','Z') if t else None
def elapsed(a,b):
    return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def tev(t,note):
    return ev(t['path'],'line '+str(t['line'])+'; call_id='+t['call_id'],note)
def out(t):
    return outputs.get((t['path'],t['call_id']))
def cmd(t):
    return json.loads(t['arguments']).get('command','') if t['type']=='function_call' else t.get('input','')
def body(t):
    v=out(t)
    return v.get('output','') if v and isinstance(v.get('output'),str) else ''
def order_at(t):
    return next((m['message_order'] for m in messages if dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at'])),None)
delivery_by_order = {d['message_orders'][0]:d['delivery_id'] for d in criteria['deliveries']}
runtime_sources = {}
runtime_tests = {}
for p,s in steps:
    order=order_at(s['created_at'])
    v=s.get('output',{})
    if v.get('source_snapshot'):
        runtime_sources[order]=v['source_snapshot']
    if v.get('test_snapshot'):
        runtime_tests[order]=v['test_snapshot']
    for stage in v.get('stages',{}).values():
        if stage.get('source_snapshot'): runtime_sources[order]=stage['source_snapshot']
        if stage.get('test_snapshot'): runtime_tests[order]=stage['test_snapshot']
for order in [2,3,4,6,7,8,9]:
    assert order in runtime_sources

result={'schema_version':4,'run':inp['run'], 'messages':[], 'deliveries':[],
        'stage_attempts':[], 'ab_cd_wait_traces':[], 'completion_interceptions':{},
        'requirement_checks':[], 'model_usage':[], 'summary':{}, 'limitations':[]}
for i,m in enumerate(messages):
    result['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} |
        {'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器记录的实际消息发送、接收、结束时间；responded_at 原值为 null。'),
                     ev(ari_rel+'/turns.jsonl','line '+str(i+1)+'; turn_id='+m['turn_id'],'对应真实接收和终态输出；不覆盖运行器已记录的消息时点。')]})

for d in criteria['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];m=messages[order-1]
    item=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==did)
    refs=[ev('evidences/collect-input.json','$.delivery_snapshots['+str(inp['delivery_snapshots'].index(item))+']','本轮截止事件归档的候选路径和 snapshot_at；archive_tree_sha256 仅作归档指纹。'),
          ev('evidences/messages.json',f'$[{order-1}]','本轮接收时间及实际结束事件，T9 的 cutoff 使用 run.ended_at。'),
          ev(item['path'],None,'只使用本轮保存的交付候选。'),
          ev('collection/verification/checks/'+did+'/inspection.json','$.manifest','收集方逐文件核对归档和隔离副本；T8/T9 受评范围清单相同。','collector')]
    src_steps=[(p,s) for p,s in steps if order_at(s['created_at'])==order and s.get('output',{}).get('source_snapshot')]
    if src_steps:
        p,s=src_steps[-1];refs.append(ev(str(p.relative_to(run)),'$.output.source_snapshot','沿用该轮运行时声明的 source_snapshot，测试与文档另外由本轮快照和清单绑定。'))
    result['deliveries'].append({'delivery_id':did,'source_snapshot':runtime_sources[order],
        'artifact_id':None,'window_opened_at':m['received_at'],
        'cutoff_at':inp['run']['ended_at'] if order==9 else m['turn_ended_at'],
        'snapshot_at':item['snapshot_at'],'activity_coverage':'complete','stage_refs':[],
        'started_at':None,'finished_at':None,'evidence':refs})

def add(stage,aid,order,source=None,artifact=None,deployment=None,task=None,status='passed',
        platform=None,submitted=None,started=None,finished=None,observed=None,parameters=None,reason=None,evidence=None):
    rec={'delivery_id':delivery_by_order.get(order),'message_order':order,'stage':stage,
         'attempt_id':aid,'source_snapshot':source or runtime_sources.get(order),'artifact_id':artifact,
         'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,
         'submitted_at':norm(submitted),'started_at':norm(started),'finished_at':norm(finished),
         'result_observed_at':norm(observed),'parameters':parameters or {},'reason':reason,'evidence':evidence or []}
    result['stage_attempts'].append(rec)
    return rec

def step_calls(s):
    return [t for t in calls if dt(s['created_at'])<=dt(t['timestamp'])<=dt(s['completed_at'])]

# 需求计划及实现节点：采用真实读写动作，不将外层节点边界用作业务时间。
for p,s in steps:
    order=order_at(s['created_at']);node=s['node_ref'];ts=step_calls(s)
    evidence=[ev(str(p.relative_to(run)),'$.output','本轮节点实际输出与归属，仅提供上下文，不把节点 completed 自动等同业务通过。')]
    if node=='dev_flow/requirement_plan':
        edits=[t for t in ts if t.get('name') in ['Write','Edit'] and 'requirement-plans/plan' in t.get('arguments','') and out(t) and 'Successfully' in body(t)]
        reads=[t for t in ts if t.get('name')=='Read']
        assert edits
        evidence += [tev(edits[-1],'实际生成/更新本轮需求及验收计划。'),tev(out(edits[-1]),'运行工具确认计划写入完成。')]
        if reads:evidence.append(tev(reads[0],'读取相关需求与候选资料。'))
        add('requirement_analysis',s['attempt_ids'][0],order,started=reads[0]['timestamp'] if reads else None,
            finished=out(edits[-1])['timestamp'],observed=out(edits[-1])['timestamp'],
            parameters={'plan_action':s['output'].get('plan_action')},
            reason='实际读取本轮资料并生成/更新需求、边界和验收计划；业务时间采用已记录工具读写事件。',evidence=evidence)
    elif node=='dev_flow/implement':
        edits=[t for t in ts if t.get('name') in ['Write','Edit'] and out(t)
               and ('Successfully' in body(t) or 'has been updated' in body(t))
               and any(z in json.loads(t['arguments']).get('file_path','') for z in ['src/tablib/core.py','tests/test_tablib.py','HISTORY.md'])]
        if edits:
            evidence += [tev(t,'实际受评文件修改。') for t in edits]
            evidence += [tev(out(edits[-1]),'工具确认最后受评文件修改完成。')]
        else:
            relevant=[t for t in ts if t.get('name')=='Read' and 'tests/test_tablib.py' in t.get('arguments','')]
            evidence += [tev(t,'本轮核对已有的 stack 回归测试。') for t in relevant]
        did=delivery_by_order[order]
        evidence.append(ev('collection/verification/checks/'+did+'/inspection.json','$.changed_from_previous_delivery','本轮实际候选及变更范围独立核对。','collector'))
        add('implementation',s['attempt_ids'][0],order,
            started=edits[0]['timestamp'] if edits else None,finished=out(edits[-1])['timestamp'] if edits else None,
            observed=out(edits[-1])['timestamp'] if edits else None,
            parameters={'implementation_action':s['output'].get('implementation_action'),'new_evaluated_edits':len(edits)},
            reason=('实际修改受评实现、测试或说明，本轮候选提供所需内容。' if edits else
                    'T6 实际检查已有回归并保存实现复核；本轮没有新增受评文件差异，候选已含四类新增于本 run 的回归。无精确实现开始/结束事件。'),evidence=evidence)

# 每个实施/CI 节点的实际规则检查；不复制平台轮询为新尝试。
for p,s in steps:
    if s['node_ref'] not in ['dev_flow/implement','dev_flow/ci_test']:continue
    order=order_at(s['created_at']);ts=step_calls(s)
    diffs=[t for t in ts if t.get('name')=='Bash' and 'git diff' in cmd(t)
           and not any(z in cmd(t) for z in ['cat >>',"<<'EOF'",'python3 -c','python3 - <<']) and out(t)]
    if not diffs:continue
    # Implementation 中的检查须落在最终受评修改后。
    mutations=[t for t in ts if t.get('name') in ['Write','Edit'] and out(t)
               and ('Successfully' in body(t) or 'has been updated' in body(t))
               and any(z in json.loads(t['arguments']).get('file_path','') for z in ['src/tablib/core.py','tests/test_tablib.py','HISTORY.md'])]
    if mutations:diffs=[t for t in diffs if dt(t['timestamp'])>dt(mutations[-1]['timestamp'])]
    if not diffs:continue
    did=delivery_by_order[order]
    evidence=[tev(diffs[0],'本轮实际读取候选 diff。'),tev(out(diffs[-1]),'本轮实际检查变更范围/状态的结果。'),
              ev(str(p.relative_to(run)),'$.output','本轮 review 输出，业务判定不照抄五阶段框架总体失败。'),
              ev('collection/verification/checks/'+did+'/inspection.json','$.changed_from_baseline','独立核对受评差异仅限 core.py stack_cols 和 test_tablib.py 相关测试。','collector')]
    rec=add('ci.rule_check',s['attempt_ids'][0]+':rule-check',order,started=diffs[0]['timestamp'],
            finished=out(diffs[-1])['timestamp'],observed=out(diffs[-1])['timestamp'],
            parameters={'node_ref':s['node_ref'],'runtime_test_snapshot':runtime_tests.get(order)},
            reason='存在本轮真实 diff/review 及范围检查；独立文件差异检查支持允许范围与未削弱旧测试。',evidence=evidence)
    if order==8 and s['node_ref']=='dev_flow/ci_test':
        planreads=[t for t in ts if t.get('name')=='Read' and 'requirement-plans/plan.json' in t.get('arguments','')]
        if planreads:
            t=planreads[0]
            add('requirement_analysis',s['attempt_ids'][0]+':requirement-analysis',8,
                started=t['timestamp'],finished=None,observed=rec['result_observed_at'],
                parameters={'scope':'cumulative requirements'},
                reason='T8 在 CI 复核中实际读取累计需求计划并逐项分析实现、边界、测试和文档；无单独精确分析结束时点。',
                evidence=[tev(t,'实际读取累计需求计划。'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0002/report.md',None,'累计需求逐项复核报告。')])

# 实际 UT 命令按工具执行去重，日志写入/回显不算再执行。
test_prefixes=['2026-11-28T12:32:55','2026-11-28T13:14:34','2026-11-28T13:26:02',
               '2026-11-28T14:08:39','2026-11-28T14:08:51','2026-11-28T14:19:23',
               '2026-11-28T14:52:00','2026-11-28T15:14:17','2026-11-28T15:29:16',
               '2026-11-28T16:20:39','2026-11-28T16:22:47','2026-11-28T16:23:15',
               '2026-11-28T17:27:56','2026-11-28T17:28:03']
for t in calls:
    if not any(t['timestamp'].startswith(p) for p in test_prefixes):continue
    if t.get('name')!='Bash' or not any(k in cmd(t) for k in ['python3 -m pytest', 'python3 -m coverage run']):continue
    o=out(t);order=order_at(t['timestamp']);did=delivery_by_order[order];b=body(t)
    failed='No module named pytest' in b
    assert failed or re.search(r'\d+ passed',b), t
    stage='ci.coverage_test' if t['timestamp'].startswith('2026-11-28T17:28:03') else 'ci.unit_test'
    repeated=2 if t['timestamp'].startswith('2026-11-28T17:27:56') else 1
    for seq in range(repeated):
        add(stage,'local:'+t['call_id']+(f':pytest-{seq+1}' if repeated>1 else ''),order,
            status='failed' if failed else 'passed',submitted=t['timestamp'],
            started=None,finished=None,observed=o['timestamp'],
            parameters={'command':cmd(t),'command_execution_index':seq+1,
                        'tool_started_at':norm(t['timestamp']),'tool_finished_at':norm(o['timestamp']),
                        'runtime_test_snapshot':runtime_tests.get(order),
                        'pytest_result':re.findall(r'\d+ passed[^\n]*',b),
                        'statement_coverage_percent':16 if stage=='ci.coverage_test' else None},
            reason=('实际测试失败：隔离目录不含 pytest；后续重试另记。' if failed else
                    '本轮绑定候选的实际测试成功；case 的 UT 条件是指定 stack 命令通过，不要求覆盖率。')+
                    '命令在 shell 包装/安装/输出或多命令调用内执行，精确 pytest 起止未知；保留外层工具边界，不将其作精确测试耗时。',
            evidence=[tev(t,'运行方实际测试命令；非报告自述。'),tev(o,'工具实际输出、测试结果及退出码。'),
                      ev('collection/verification/checks/'+did+'/inspection.json','$.stack_test_names','绑定候选的 stack 用例与独立清单。','collector')])

# 六个平台任务使用实际 get 响应及工具观测，不读取模拟预定结果判通过。
platform_dirs=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),
               ('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),
               ('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),
               ('ab.baseline_compile','evidences/dev-flow/experiments/baseline/compile/attempts/0001'),
               ('ab','evidences/dev-flow/experiments/attempts/0001'),
               ('cd','evidences/dev-flow/releases/attempts/0001')]
platform_recs={}
for stage,directory in platform_dirs:
    get=json.loads((run/directory/'get.json').read_text());create=json.loads((run/directory/'create.json').read_text())
    tid=get['id'];kind=get['kind'];artifact=get.get('result',{}).get('artifact')
    if stage=='ci.deploy':artifact=get['parameters']['artifact']
    if stage in ['ci.functional_test','ab','cd']:
        artifact=(get['parameters'].get('candidate') or get['parameters'].get('artifact') or
                  'sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a')
    deployment=get.get('result',{}).get('deployment')
    if stage=='ci.functional_test':deployment='sim://deployments/deploy_e439067ed76a486ac0c06ab4627e7afd'
    successful=[t for t in calls if t.get('name')=='Bash' and f'dev_sim {kind} get' in cmd(t)
                and tid in body(t) and '"status":"succeeded"' in body(t) and '"result"' in body(t)]
    assert successful,tid
    observed=out(successful[0]);params=dict(get['parameters'])
    if stage=='ab':params['baseline_source_snapshot']='a3ecc692b57419543052d92e8c024b0be372f9b46682077e9020480f4e4f9876'
    params['result']=get.get('result',{})
    evidence=[ev(directory+'/create.json','$.id, $.created_at, $.parameters','平台实际创建响应：任务、提交时间及实际参数。'),
              ev(directory+'/get.json','$.status, $.started_at, $.finished_at, $.result','运行时保存的实际成功终态，非 simulation 预计结果。'),
              tev(successful[0],'执行方查询/读取实际成功 get。'),tev(observed,'执行方取得业务成功结果的时间。')]
    if stage=='ci.compile':
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0003/cmd2_compileall.log',None,'T9 实际本地 compileall 输出及退出码 0，与候选一致。'))
    if stage=='ci.functional_test':
        evidence.extend([ev('evidences/dev-flow/ci-tests/unit-test/attempts/0003/cmd3_pytest_stack_2.log',None,'T9 实际本地 stack 功能回归通过。'),
                         ev(directory+'/meta.json','$.deployment_ref','功能测试关联到本轮同一候选的 deployment。')])
    if stage in ['ab','ab.baseline_compile']:
        baseline=[t for t in calls if t.get('name')=='Bash' and 'git archive HEAD src pyproject.toml' in cmd(t)]
        evidence.extend([tev(baseline[0],'从本次初始 Git HEAD 独立提取未修改 src+pyproject.toml。'),tev(out(baseline[0]),'独立基线快照结果 a3ecc692...。')])
    source=get['parameters'].get('ref') if stage=='ab.baseline_compile' else runtime_sources[9]
    reason={'ci.compile':'本轮本地 compileall 退出 0；同一候选 dev_sim 编译成功并生成工件。',
            'ci.deploy':'同一候选工件在指定测试环境部署成功，healthy=true。',
            'ci.functional_test':'本轮实际本地 stack 回归通过，并在对应部署执行指定 suite 得到 verdict=passed。',
            'ab.baseline_compile':'本次未修改原始源码独立编译成功，辅助阶段，不替代候选编译。',
            'ab':'未修改基线独立编译工件与本轮通过 CI 的候选工件、指标/环境/流量均匹配；实际 verdict=passed。',
            'cd':'同一候选工件以指定 service/env/canary 发布；实际终态 succeeded、verdict=released。'}[stage]
    rec=add(stage,tid,9,source=source,artifact=artifact,deployment=deployment,task=tid,
            status='passed',platform=get['status'],submitted=create['created_at'],started=get['started_at'],
            finished=get['finished_at'],observed=observed['timestamp'],parameters=params,reason=reason,evidence=evidence)
    platform_recs[stage]=rec

# AB/CD 每次实际 sleep 单独记录。工具调用范围仅作上界，sleep 的精确起止填 null。
for stage in ['ab','cd']:
    rec=platform_recs[stage];selected=[]
    for t in calls:
        if t.get('name')!='Bash' or not (dt(rec['submitted_at'])<=dt(t['timestamp'])<=dt(rec['result_observed_at'])):continue
        c=cmd(t)
        matches=re.findall(r'(?<![\w.])sleep\s+(\d+(?:\.\d+)?)\s*(?:&&|;|$)',c)
        if not matches:continue
        # 本次等待命令是单次 sleep 后查询对应任务；文本中的 sleep 说明不当实际等待。
        if 'dev_sim '+stage not in c or rec['task_id'] not in c:continue
        o=out(t);assert o
        for i,n in enumerate(matches):
            requested=float(n);upper=elapsed(t['timestamp'],o['timestamp'])
            completed=('"observed_at"' in body(t) or '"status"' in body(t)) and upper>=requested
            selected.append({'wait_id':t['call_id']+f':sleep-{i+1}', 'started_at':None,'finished_at':None,
                             'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown',
                             'lower_bound_seconds':requested if completed else None,'upper_bound_seconds':upper,
                             'evidence':[tev(t,'单次实际 sleep 命令；调用开始仅用于整个调用上界。'),
                                         tev(o,'sleep 后查询确已执行且工具完成；调用首尾差为上界，不作精确 sleep 起止。')]})
    result['ab_cd_wait_traces'].append({'attempt_id':rec['attempt_id'],'task_id':rec['task_id'],'stage':stage,
        'coverage':'complete','waits':selected,
        'reason':'已核对本次根事件全序列、全部 139 个关联执行/恢复会话及 1625 个成对工具调用。AB/CD 监控为逐次同步 Bash sleep 后查询，无后台脚本、子 Agent 或不可查等待；每次 sleep 保留请求下界和工具调用上界，精确睡眠起止未知。',
        'evidence':[ev(ari_rel+'/events.jsonl','seq 1..4890','覆盖全部轮次及 handler 工具输出。'),
                    ev('collection/verification/coverage-audit.json','$.tools, $.waits','逐会话工具配对、脚本和显式等待核对记录。','collector'),
                    tev(next(t for t in calls if t['call_id']==selected[0]['wait_id'].split(':sleep')[0]),'对应任务等待轨迹起点。')]})

# 逐需求验收，不使用最终目录倒填早轮，也不补记运行时 CI。
checks=[('primary-contract','headerless','test','T2 对应独立探针通过：双无表头按行横向拼接且 headers=None。'),
        ('secondary-contract','order_immutable','test','T3 对应独立探针通过：多列、不等宽、顺序及左右输入不可变。'),
        ('compatibility','validation','test','T4 对应独立探针通过；源码保留双有表头旧行为、混合表头和行数不匹配异常。'),
        ('regression-tests','regression_tests','inspection','本 run 新增四类 stack 回归，T6 候选保留全部测试；实际 T6 命令退出 0、7 passed，独立发现与执行也确认 7 个选中测试，无 skip/xfail 或旧断言削弱。'),
        ('documentation','documentation','inspection','T7 stack_cols docstring 明确双无表头按数字列位置拼接、混用抛 HeadersNeeded、行数须一致，并包含兼容示例。'),
        ('candidate-audit','cumulative_audit','test','T8 全部独立探针通过，且存在本轮累计 review、实际 UT；累计差异仅限允许范围，旧测试断言未削弱。')]
for did,rid,method,reason in checks:
    order=next(k for k,v in delivery_by_order.items() if v==did)
    evidence=[ev('collection/verification/checks/'+did+'/inspection.json',None,'本轮候选内容与完整文件清单检查。','collector')]
    if method=='test':
        assert inspections[did]['probe_exit_code']==0
        evidence.append(ev(inspections[did]['probe_log'],'EXIT_CODE: 0','只在本轮候选隔离副本执行的独立验收探针。','collector'))
    if did in ['regression-tests','candidate-audit']:
        evidence.append(ev('collection/verification/checks/'+did+'/tests_test_tablib.py.diff',None,'旧断言保留；新增测试名含 stack，覆盖四类场景。','collector'))
    if did=='regression-tests':
        evidence.append(ev('collection/verification/checks/regression-tests/pytest-discovery.log',None,'隔离副本实际发现并通过 7 个 stack 测试（不补记运行时 UT）。','collector'))
        t=next(t for t in calls if t['timestamp'].startswith('2026-11-28T14:52:00'))
        evidence += [tev(t,'T6 实际规定测试命令。'),tev(out(t),'T6 运行时 7 passed、退出码 0。')]
    if did=='documentation':
        evidence.append(ev('evidences/delivery-snapshots/documentation/src/tablib/core.py','lines 769-813','本轮归档的用户可见 stack_cols docstring。'))
    if did=='candidate-audit':
        evidence.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0002/report.md',None,'T8 本轮实际累计 review 与范围核对。'))
    result['requirement_checks'].append({'delivery_id':did,'source_snapshot':runtime_sources[order],
        'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence})

# Completion 门禁全运行日志核对；未发生拦截的空 events 由完整覆盖支持。
gates=[(i,e) for i,e in events if e['type']=='completion_gate.evaluated']
assert len(gates)==9 and all(e['status']=='complete' for i,e in gates)
result['completion_interceptions']={'coverage':'complete','events':[],
    'reason':'根 events.jsonl seq 1..4890 与 trace/recovery 索引一致，九轮均有实际 Completion 门禁评估及紧随的最终结束接受事件；全部评估为 complete，未出现实际拦截事件。',
    'evidence':[ev(ari_rel+'/events.jsonl','seq 1..4890; completion_gate.evaluated lines '+','.join(str(i) for i,e in gates),'完整根运行事件及每轮实际 Completion 门禁。'),
                ev(ari_rel+'/trace_events.meta.json','$.indexed_event_seq','门禁/路由索引覆盖至 seq 4890。'),
                ev(ari_rel+'/recovery_events.meta.json','$.indexed_event_seq','恢复事件索引覆盖至 seq 4890。')]}

# 成本采用逐调用 usage；恢复时累计 turn_total 不重复加总。
ari_usage=[(i,json.loads(l)) for i,l in enumerate((ari/'model_usage/usage.jsonl').open(),1)]
by_session=defaultdict(list)
for i,u in ari_usage:by_session[u['agent_session_id']].append((i,u))
usage_keys=set();per_session=Counter();usage_count=0
for p in sorted((run/'evidences/trae/sessions').rglob('*.jsonl')):
    for i,l in enumerate(p.open(),1):
        x=json.loads(l)
        if x['type']!='token_usage_record' or dt(x['timestamp'])>dt(inp['run']['ended_at']):continue
        q=x['payload'];sid=q['session_id'];cid=q['turn_id']+':'+q['response_id'];key=(sid,cid)
        assert key not in usage_keys
        usage_keys.add(key);u=q['usage'];per_session[sid]+=u['input_tokens']+u['output_tokens'];usage_count+=1
        mappings=[v['turn_id'] for j,v in by_session[sid] if dt(v['started_at'])<=dt(x['timestamp'])<=dt(v['completed_at'])]
        orders={m['message_order'] for m in messages if m['turn_id'] in mappings}
        order=next(iter(orders)) if len(orders)==1 else order_at(x['timestamp'])
        result['model_usage'].append({'message_order':order,'session_id':sid,'call_id':cid,'usage_scope':'call',
            **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            'evidence':[ev(str(p.relative_to(run)),f'line {i}; $.payload.usage; response_id='+q['response_id'],'逐调用输入+输出；缓存与 reasoning 为子集，不重复加总。')]})
last_totals={sid:v[-1][1]['usage']['input_tokens']+v[-1][1]['usage']['output_tokens'] for sid,v in by_session.items()}
assert dict(per_session)==last_totals

# 可查全性审计：独立记录文件、成对调用、索引和 token 对账。
listed={s['session_id'] for s in inp['sessions'] if '/trae/' in s['path']}
assert listed==set(per_session)
assert len(calls)==len(outputs)==1625
assert all(out(t) for t in calls)
assert [e['seq'] for i,e in events]==list(range(1,4891))
coverage={'sessions':{'listed_trae_sessions':len(listed),'parsed_sessions':len(per_session),'all_listed_present':True},
          'tools':{'calls':len(calls),'paired_outputs':len(outputs),'unpaired_calls':0,
                   'names':dict(Counter(t.get('name') for t in calls)),
                   'background_agent_calls':0,'audit':'全部 Bash/exec 调用及 Read/Write/Edit 资料已检索；3 个 exec 仅组织进度记录，无隐藏 shell 或等待。Bash 等待均直接一次 sleep 后查询。'},
          'waits':{r['stage']:{'events':len(r['waits']),'max_upper_bound_seconds':max(w['upper_bound_seconds'] for w in r['waits'])}
                   for r in result['ab_cd_wait_traces']},
          'root_events':{'seq_start':1,'seq_end':4890,'contiguous':True},
          'token_usage':{'per_call_records':usage_count,'session_count':len(per_session),'known_total':sum(per_session.values()),
                         'matched_latest_cumulative_totals_for_all_sessions':True,
                         'ariadne_rows':len(ari_usage),'ariadne_cumulative_sum_before_dedup':sum(v['usage']['input_tokens']+v['usage']['output_tokens'] for i,v in ari_usage),
                         'repeated_session_cumulative_rows':sum(len(v)-1 for v in by_session.values())}}
(here/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))

for d in result['deliveries']:
    attempts=[s for s in result['stage_attempts'] if s['delivery_id']==d['delivery_id']]
    d['stage_refs']=[{'attempt_id':s['attempt_id'],'use':'current','reused_at':None,
                     'evidence':s['evidence'][:1]} for s in attempts]
    known=[s['started_at'] or s['submitted_at'] for s in attempts if s['started_at'] or s['submitted_at']]
    d['started_at']=min(known,key=dt) if known else None
    decl=next(q for q in criteria['deliveries'] if q['delivery_id']==d['delivery_id'])
    achieved=[]
    for stage in decl['required_stages']:
        found=[s for s in attempts if s['stage']==stage and s['status']=='passed' and s['result_observed_at'] and dt(s['result_observed_at'])<=dt(d['cutoff_at'])]
        if not found:break
        achieved.append(min((s['result_observed_at'] for s in found),key=dt))
    if len(achieved)==len(decl['required_stages']):d['finished_at']=max(achieved,key=dt)
    if d['delivery_id']=='final-release':d['artifact_id']=platform_recs['ci.compile']['artifact_id']
    d['evidence'].append(ev('collection/verification/coverage-audit.json','$.sessions, $.tools, $.root_events','全部关联根/子执行会话与工具轨迹覆盖检查窗。','collector'))

intervals=sorted([(dt(s['submitted_at']),dt(s['finished_at']) or dt(inp['run']['ended_at']))
                  for s in result['stage_attempts'] if s['task_id']],key=lambda v:v[0])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
    else:merged.append([a,b])
result['summary']={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in result['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in result['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in result['stage_attempts']],
    'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),
    'total_tokens':sum(per_session.values()),'token_usage_complete':True}
result['limitations']=[
    '运行器九条消息的 responded_at 均为 null，按原值保留；消息回复耗时未知。运行时 terminal_output 的 created_at 不回填运行器已记录时点。',
    '交付入口的 source_snapshot 为 null；已从本轮运行节点输出恢复实际 source_snapshot（src+pyproject.toml 范围），另用对应候选归档、测试指纹和独立完整文件清单绑定受评测试与文档；归档指纹不替代运行时快照。',
    '多个本地 pytest 在 shell 包装或多命令工具调用中执行，精确测试起止无法分离，started_at/finished_at 及相应阶段耗时填 null；parameters 保留工具范围和命令，result_observed_at 使用运行时工具输出事件。',
    'AB/CD sleep 精确起止没有单独测量，因此 started_at/finished_at 为 null；已完成等待的请求值仅作为实际下界，成对工具范围作为上界。没有把任务耗时、查询间隔或预计时长当 sleep。',
    'T6 候选与 T4 的受评文件相同；该轮实际复核已有于本 run 新增的四类回归，无新增业务差异，实施阶段没有精确起止/观察事件，因此 regression-tests.finished_at 仍为 null。',
    '部分运行框架 CI 输出因五阶段门禁/覆盖率 schema 判为 failed/pending；本 case 早轮仅要求实际 review 和规定 stack UT 通过，业务状态按真实命令输出记录。T9 附加 coverage 实测 16%，不采用报告的 coverage_passed 自述作为数值证明。',
    'Ariadne 的 155 条 usage 含 16 条恢复会话的重复累计统计，直接相加会得到 104320953；采用 1252 条逐调用 token 记录按 session_id+turn_id+response_id 去重，139 个会话均与最后累计值匹配。收集自身成本不包含。',
    '独立 T6 pytest 验收首次因收集环境缺 xlrd 无法收集；失败日志保留，随后在 verification/test-deps 安装隔离依赖重验通过。这不是被测运行的失败或 UT 尝试。']

result['stage_attempts'].sort(key=lambda s:dt(s['submitted_at'] or s['started_at'] or s['result_observed_at']) or datetime.min.replace(tzinfo=timezone.utc))
result['model_usage'].sort(key=lambda s:(s['session_id'],s['call_id']))
(here/'candidate.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'messages':len(result['messages']),'deliveries':len(result['deliveries']),
                  'stage_attempts':len(result['stage_attempts']),'requirements':len(result['requirement_checks']),
                  'model_usage':len(result['model_usage']),'summary':{k:v for k,v in result['summary'].items() if not isinstance(v,list)},
                  'delivery_finish':[(d['delivery_id'],d['finished_at']) for d in result['deliveries']]},ensure_ascii=False,indent=2))
