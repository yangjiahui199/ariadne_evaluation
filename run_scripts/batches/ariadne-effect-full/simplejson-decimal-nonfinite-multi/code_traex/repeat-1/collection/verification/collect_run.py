import json
import pathlib
import re
import hashlib
import datetime
import difflib
from collections import Counter, defaultdict

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
M = json.loads((B / 'evidences/messages.json').read_text())
IDX = json.loads((V / 'tool-index.json').read_text())
OUT = {(x['session_id'], x['call_id']): x for x in IDX if x['type'] == 'function_call_output'}
CALLS = [x for x in IDX if x['type'] == 'function_call']
for x in CALLS:
    x['args'] = json.loads(x.get('arguments', '{}'))

def read(rel):
    return json.loads((B / rel).read_text())

def dt(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, loc, note, origin='run'):
    return dict(path=str(path), locator=loc, origin=origin, note=note)

def tev(x, note):
    return ev(x['path'], 'line %s; call_id=%s' % (x['line'], x['call_id']), note)

def output(x):
    return OUT[(x['session_id'], x['call_id'])]

def textout(x):
    v = output(x).get('output', '')
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)

def paired_evidence(x, note):
    return [tev(x, '实际调用：' + note), tev(output(x), '实际返回：' + note)]

def when_done(x):
    return output(x)['timestamp']

order_by_flow = {pathlib.Path(x['trace']).name: x['message_order'] for x in M}
session_map = {}
flow_map = {}
flow_evidence = []
for p in sorted((B / 'evidences/dev-flow/code-flow').glob('run-*/*/events.jsonl')):
    rows = [json.loads(l) for l in p.read_text().splitlines()]
    sid = rows[0]['thread_id']
    order = order_by_flow[p.parent.parent.name]
    session_map[sid] = (order, p.parent.name)
    flow_map[(order, p.parent.name)] = sid
    flow_evidence.append(dict(path=str(p.relative_to(B)), session_id=sid, message_order=order,
                              node=p.parent.name, turn_completed=rows[-1].get('type') == 'turn.completed'))

by_session = defaultdict(list)
for x in CALLS:
    by_session[x['session_id']].append(x)
    x['order'], x['node'] = session_map[x['session_id']]

delivery_by_order = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
snap_meta = {x['delivery_id']: x for x in I['delivery_snapshots']}
ci_summaries = [json.loads(l) for l in (B / 'evidences/dev-flow/ci-tests/results.jsonl').read_text().splitlines()]
summary_by_order = dict(zip(range(1, 10), ci_summaries))
full_by_order = {order: row['review_snapshot'] for order, row in summary_by_order.items()}
baseline = read('evidences/dev-flow/worktree/baseline.json')
inspections = read('collection/verification/snapshot-inspection.json')
baseline_mismatches=[]
for m in baseline['manifest']:
    original=B/'case_snapshot/setups/simplejson'/m['path']
    if not original.is_file() or hashlib.sha256(original.read_bytes()).hexdigest()!=m['sha256']:
        baseline_mismatches.append(m['path'])
assert not baseline_mismatches, baseline_mismatches

# Validate archived full source scope against runtime review manifests. Archive fingerprints are not used as source IDs.
snapshot_links = {}
for order, did in delivery_by_order.items():
    if order == 2:
        num = 2
    elif order in (3, 4):
        num = order
    else:
        num = order - 1
    rel = 'evidences/dev-flow/ci-tests/rule-review/attempts/%04d/current_review_manifest.json' % num
    manifest = read(rel)
    actual = inspections[did]['files']
    mismatches = [m['path'] for m in manifest['manifest'] if actual.get(m['path']) != m.get('sha256')]
    missing = sorted(set(actual) - {m['path'] for m in manifest['manifest']})
    assert not mismatches and not missing, (did, mismatches, missing)
    assert manifest['snapshot_id'] == full_by_order[order]
    snapshot_links[did] = dict(source_snapshot=full_by_order[order], runtime_manifest=rel,
                              matched_files=len(actual), mismatch_files=[], extra_files=[],
                              archive=snap_meta[did]['path'], snapshot_at=snap_meta[did]['snapshot_at'],
                              runtime_code_snapshot=summary_by_order[order]['source_snapshot'],
                              runtime_test_snapshot=summary_by_order[order]['test_snapshot'])
assert inspections['candidate-audit']['files'] == inspections['final-release']['files']
snapshot_links['release_source_equal'] = True

usage = []
usage_coverage = []
seen_usage = set()
session_rows = {}
executions = {}
for ss in I['sessions']:
    rows = [json.loads(l) for l in (B / ss['path']).read_text().splitlines()]
    session_rows[ss['session_id']] = rows
    for n, x in enumerate(rows, 1):
        p = x.get('payload', {}); item = p.get('item', {})
        if x['type']=='event_msg' and p.get('type')=='item_completed' and item.get('type')=='CommandExecution':
            executions[(ss['session_id'], item['id'])] = dict(path=ss['path'], line=n, timestamp=x['timestamp'], payload=p)
    totals = Counter()
    last = None
    count = 0
    for n, x in enumerate(rows, 1):
        if x['type'] != 'token_usage_record':
            continue
        p = x['payload']; last = p
        key = (ss['session_id'], p['response_id'])
        if key in seen_usage:
            continue
        seen_usage.add(key); count += 1
        u = p['usage']
        fields = ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']
        totals.update({k: u.get(k, 0) for k in fields})
        usage.append(dict(message_order=session_map[ss['session_id']][0], session_id=ss['session_id'],
                          call_id=p['response_id'], usage_scope='call',
                          **{k: u.get(k) for k in fields},
                          evidence=[ev(ss['path'], 'line %s; payload.response_id=%s; payload.usage' % (n, p['response_id']),
                                       '逐调用 usage；输入含缓存子集，输出含推理子集；不累加 turn/thread 累计值。')]))
    expected = last.get('turn_token_usage') if last else None
    match = expected is not None and all(totals[k] == expected.get(k, 0) for k in totals)
    complete = any(x['type'] == 'event_msg' and x['payload'].get('type') == 'task_complete' for x in rows)
    usage_coverage.append(dict(session_id=ss['session_id'], path=ss['path'], calls=count,
                               sum_matches_final_turn_usage=match, task_complete_present=complete,
                               input_plus_output_tokens=totals['input_tokens']+totals['output_tokens']))

unpaired = [x['call_id'] for x in CALLS if (x['session_id'], x['call_id']) not in OUT]
assert not unpaired
assert set(session_map) == set(session_rows)
coverage_complete = all(x['turn_completed'] for x in flow_evidence)
audit = dict(session_coverage=flow_evidence, paired_function_calls=len(CALLS), missing_call_outputs=unpaired,
             session_ids_match_flow_archive=True, snapshots=snapshot_links, usage_coverage=usage_coverage,
             original_baseline_manifest_matches_case=True, original_baseline_matched_files=len(baseline['manifest']),
             notes=['仅解析本次运行及 case 快照；独立验收位于 collection/verification。',
                    'source_snapshot 使用本次运行的 review_snapshot（62 个源码、测试、说明及受保护文件），运行代码子集和测试子集指纹单列在 parameters/evidence。',
                    '未将模拟任务计划中的 simulation.finishes_at 或 estimated_finish_at 作为终态证据。',
                    'tool-index.json 是收集索引，判定均回指原始 session 行或原始工件。'])

attempts = []
def add(stage, aid, order, source=None, **kw):
    a = dict(delivery_id=delivery_by_order.get(order), message_order=order, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None, status='unknown',
             platform_status=None, submitted_at=None, started_at=None, finished_at=None,
             result_observed_at=None, parameters={}, reason='证据不足。', evidence=[])
    a.update(kw); attempts.append(a); return a

analysis_by_order = {}
implementation_by_order = {}
for order in range(1, 10):
    sid = flow_map[(order, 'requirement_plan')]
    xs = by_session[sid]
    updates = [x for x in xs if x['name'] in ('Write','Edit') and x['args'].get('file_path','').endswith('/requirement-plans/plan.json')]
    if updates:
        u = updates[-1]
        rows = session_rows[sid]
        reasoning = next(((n, x) for n, x in enumerate(rows,1) if x['type']=='response_item' and x['payload'].get('type')=='message' and x['payload'].get('role')=='assistant' and x['payload'].get('channel')=='analysis'), None)
        evidence = paired_evidence(u, '本轮实际写入或更新需求、边界与验收计划。')
        if reasoning:
            evidence.append(ev(I['sessions'][[s['session_id'] for s in I['sessions']].index(sid)]['path'], 'line %s' % reasoning[0], '本轮需求与约束的实际分析内容。'))
        a = add('requirement_analysis', 'analysis-T%d' % order, order, status='passed',
                finished_at=when_done(u), result_observed_at=when_done(u),
                parameters={'plan_artifact':'evidences/dev-flow/requirement-plans/plan.json', 'timing_scope':'last_observed_plan_update'},
                reason='本轮实际分析并更新计划中的需求、限制、验收和流程范围。精确阶段开始未记录，started_at=null；完成时间采用最后实际计划更新返回，不用节点起止时间。', evidence=evidence)
        analysis_by_order[order] = a
    sid = flow_map[(order, 'implement')]
    xs = by_session[sid]
    updates = [x for x in xs if x['name'] in ('Write','Edit') and x['args'].get('file_path','').endswith('/implementations/implementation.json')]
    updates += [x for x in xs if x['name']=='Bash' and 'implementations/implementation.json' in x['args'].get('command','')
                and 'update implementation.json' in x['args'].get('description','').lower()
                and 'updated implementation.json' in textout(x)]
    updates.sort(key=lambda x:dt(x['timestamp']))
    if updates and order < 8:
        u = updates[-1]
        a = add('implementation', 'implementation-T%d' % order, order, full_by_order[order], status='passed',
                finished_at=when_done(u), result_observed_at=when_done(u),
                parameters={'runtime_code_snapshot':summary_by_order[order]['source_snapshot'],
                            'runtime_test_snapshot':summary_by_order[order]['test_snapshot'],
                            'runtime_review_snapshot':full_by_order[order],
                            'new_source_change': order in (1,2,6,7)},
                reason='本轮实现节点实际更新候选实现记录；T3/T4/T5 对已有实现核验后更新记录、未新改源码。本轮候选实现内容由交付快照与逐项验收绑定。精确阶段开始未知；完成时间采用最后实际实现记录更新返回。',
                evidence=paired_evidence(u,'候选实现记录的实际更新。') +
                         ([ev(snap_meta[delivery_by_order[order]]['path'], '.', '本轮截止候选，源码/测试/说明内容已匹配运行 review manifest。')] if order in delivery_by_order else []) )
        for c in xs:
            if c['name'] in ('Write','Edit') and c['args'].get('file_path','').endswith(('simplejson/encoder.py','simplejson/_speedups.c','simplejson/tests/test_decimal.py','index.rst','CHANGES.txt')):
                a['evidence'] += paired_evidence(c,'本轮实际修改受评源码/测试/说明内容，支持实现事实。')
            elif c['name']=='Bash' and any(k in c['args'].get('description','').lower() for k in ['wiring','dual-backend','dual backend']):
                a['evidence'] += paired_evidence(c,'本轮实现节点实际检查已有候选后端行为或 C 扩展 wiring。')
        implementation_by_order[order] = a

formal_reviews = {}
formal_units = {}
used_unit_calls = set()
for num, order in [(1,1),(2,2),(3,3),(4,4),(5,6),(6,7),(7,8),(8,9)]:
    rel = 'evidences/dev-flow/ci-tests/rule-review/attempts/%04d' % num
    meta = read(rel+'/meta.json'); report = read(rel+'/report.json')
    sid=flow_map[(order,'ci_test')]; xs=by_session[sid]
    updates = [x for x in xs if x['name'] in ('Write','Edit') and x['args'].get('file_path','').endswith('/rule-review/attempts/%04d/report.json' % num)]
    u = updates[-1] if updates else None
    evidence=[ev(rel+'/meta.json','$','实际 review 尝试及本轮绑定。'),ev(rel+'/report.json','$.checks; $.changed_files; $.rule_violations','运行时逐项 review 结果、变更范围、受保护文件、依赖和 C 编码路径检查。')]
    if u: evidence += paired_evidence(u,'本轮实际生成候选 review 报告。')
    review_calls=[c for c in xs if c['name']=='Bash' and any(k in c['args'].get('command','') for k in ['git diff','dev_sim snapshot'])
                  and (not u or dt(c['timestamp'])<=dt(u['timestamp']))
                  and not any(k in c['args'].get('description','').lower() for k in ['write','append','publish'])]
    for c in review_calls:
        evidence += paired_evidence(c,'实际读取本轮差异/计算候选清单并核对受评修改；支持 runtime review 活动，不只依赖报告自述。')
    a=add('ci.rule_check','rule-review-%04d'%num,order,full_by_order[order],status='passed',
          finished_at=when_done(u) if u else None,result_observed_at=when_done(u) if u else None,
          parameters={'runtime_code_snapshot':summary_by_order[order]['source_snapshot'],
                      'runtime_test_snapshot':summary_by_order[order]['test_snapshot'],
                      'runtime_review_snapshot':full_by_order[order], 'changed_files':report.get('changed_files'),
                      'added_files':report.get('added_files',[]),'removed_files':report.get('removed_files',[])},
          reason='本轮实际执行 review，并保存允许范围/受保护文件/依赖/C 编码器等检查报告；受评交付的报告已逐文件匹配归档候选。精确 review 开始未知，完成时间采用报告写入返回；没有写入事件则时间保持 null。',evidence=evidence)
    formal_reviews[order]=a

# Identify real executions only, excluding reads, result writes, and instructions embedded in shell heredocs.
unit_execs=[]
for x in CALLS:
    if x['name']!='Bash':continue
    cmd=x['args'].get('command',''); desc=x['args'].get('description','').lower()
    out=textout(x)
    has_runner=('python3 -m unittest discover' in cmd or 'python3 -m simplejson.tests._cibw_runner' in cmd or 'python3 -m coverage run --source=simplejson -m simplejson.tests._cibw_runner' in cmd)
    if has_runner and re.search(r'\nRan \d+ tests',out) and not any(k in desc for k in ['append','verify business','summary','inspect','read','view','review']):
        # Commands that print stored logs are not new test executions.
        if re.search(r'(?<![\w\"\'])python3 -m (?:unittest discover|simplejson.tests._cibw_runner|coverage run)',cmd):
            unit_execs.append(x)

for num in range(1,10):
    order=num
    rel='evidences/dev-flow/ci-tests/unit-test/attempts/%04d'%num
    meta=read(rel+'/meta.json');sid=flow_map[(order,'ci_test')]
    choices=[x for x in unit_execs if x['session_id']==sid]
    if num==1:
        choices=[x for x in choices if '_cibw_runner . > /tmp/cibw_run.log' in x['args'].get('command','')]
    else:
        exact=[x for x in choices if 'test_run.log' in x['args'].get('command','')]
        if exact: choices=exact
    x=choices[-1] if choices else None
    if x:used_unit_calls.add((x['session_id'],x['call_id']))
    evidence=[ev(rel+'/meta.json','$.runner; $.exit_code; $.local_build; $.result','本轮独立 UT 尝试、真实命令及保存的退出码。'),
              ev(rel+'/test_run.log','lines 1-end','原始 UT 输出；成功测试数及 skipped 原样保留。')]
    if x:evidence+=paired_evidence(x,'本轮对应候选实际执行 UT。')
    builds=[c for c in by_session[sid] if c['name']=='Bash' and 'python3 setup.py build_ext' in c['args'].get('command','') and (not x or dt(c['timestamp'])<=dt(x['timestamp'])) and 'copying build/' in textout(c)]
    if builds:evidence+=paired_evidence(builds[-1],'本轮实际编译 C 扩展；生成物不属受评源快照。')
    a=add('ci.unit_test','unit-test-%04d'%num,order,full_by_order[order],status='passed',
          submitted_at=x['timestamp'] if x else None,started_at=x['timestamp'] if x else None,
          finished_at=when_done(x) if x else None,result_observed_at=when_done(x) if x else None,
          parameters={'command':meta['runner'],'exit_code':meta['exit_code'],'result':meta.get('result'),
                      'runtime_code_snapshot':meta['source_snapshot'],'runtime_test_snapshot':meta['test_snapshot'],
                      'runtime_review_snapshot':full_by_order[order], 'local_build':meta.get('local_build'),
                      'coverage':meta.get('coverage'), 'timing_scope':'recorded_shell_execution'},
          reason=('实际原始日志确认本轮 UT 成功，C 扩展构建和后端核验可查。T1 使用 _cibw_runner，属于未要求的额外 UT，不能替代后续轮的 discover。' if order==1 else
                  '本轮实际执行 python3 -m unittest discover -s simplejson/tests 并成功，226 tests，30 个原有 skipped；本轮独立保存输出及退出码，未用前轮结果替代。')+
                 ' 本地时间是包含 shell/日志操作的实际工具动作边界，不声称为单个测试进程的精确起止。',evidence=evidence)
    formal_units[order]=a

# Retain failures and additional actual full suite executions, without duplicating a formal attempt's execution.
for x in unit_execs:
    if (x['session_id'],x['call_id']) in used_unit_calls:continue
    out=textout(x);failed=bool(re.search(r'\nFAILED\b',out));passed=bool(re.search(r'\nOK(?:\s|$)',out))
    status='failed' if failed else 'passed' if passed else 'unknown'
    source=None
    a=add('ci.unit_test','local-UT-'+x['call_id'],x['order'],source,status=status,
          submitted_at=x['timestamp'],started_at=x['timestamp'],finished_at=when_done(x),result_observed_at=when_done(x),
          parameters={'command':x['args']['command'],'execution_node':x['node'],
                      'test_output_summary':re.findall(r'Ran \d+ tests[^\n]*|FAILED[^\n]*|\nOK[^\n]*',out),
                      'exit_code':1 if failed and re.search(r'\w*EXIT\w*=1',out) else 0 if passed and re.search(r'(?:exit[:=]|\w*EXIT\w*=)0',out,re.I) else None,
                      'timing_scope':'recorded_shell_execution'},
          reason=('T2 实现期间单测实际失败：把 sNaN 用作字典键导致 TypeError，随后修正测试并重跑；失败时测试候选未归档，source_snapshot=null。' if failed else
                  '除正式 UT 尝试外的实际全套测试执行，包含实现/分析阶段的本地回归与正式 CI 的重跑。保留原始调用，不复制正式尝试；中间执行候选未单独归档，source_snapshot=null，不用本轮最终快照反推中间候选。'),
          evidence=paired_evidence(x,'实际额外 UT / 失败重试及返回。'))

decoder=json.JSONDecoder()
def embedded_json(txt):
    result=[];pos=0
    while True:
        start=txt.find('{',pos)
        if start<0:break
        try:
            obj,end=decoder.raw_decode(txt,start)
        except ValueError:
            pos=start+1;continue
        if isinstance(obj,dict):result.append(obj)
        pos=end
    return result

platform_observations=defaultdict(list)
for x in CALLS:
    if x['name'] != 'Bash':continue
    cmd=x['args'].get('command','')
    for obj in embedded_json(textout(x)):
        kind=obj.get('kind')
        direct_query=kind in ('compile','deploy','test','ab','cd') and re.search(r'(?:^|&&\s*|;\s*|\n)dev_sim\s+'+str(kind)+r'\s+(?:create|get|metrics|status|progress|details)\s',cmd)
        if direct_query and obj.get('id') and obj.get('status'):
            platform_observations[obj['id']].append((when_done(x),obj,x))

platform_specs=[('ci.compile','ci-tests/compile/attempts/0001/get.json',1),
                ('ci.deploy','ci-tests/deploy/attempts/0001/get.json',1),
                ('ci.functional_test','ci-tests/functional-test/attempts/0001/get.json',1),
                ('ci.compile','ci-tests/compile/attempts/0002/get.json',9),
                ('ci.deploy','ci-tests/deploy/attempts/0002/get.json',9),
                ('ci.functional_test','ci-tests/functional-test/attempts/0002/get.json',9),
                ('ab.baseline_compile','experiments/attempts/0001/baseline_compile_get.json',9),
                ('ab','experiments/attempts/0001/ab_get.json',9),
                ('cd','releases/attempts/0001/get.json',9)]
platform_attempts={}
platform_audit=[]
for stage,sub,order in platform_specs:
    rel='evidences/dev-flow/'+sub
    raw=read(rel);task=raw['id'];obs=sorted(platform_observations[task],key=lambda r:dt(r[0]))
    terminal=[r for r in obs if r[1].get('status') in ('succeeded','failed','canceled') and dt(r[0])<=dt(I['run']['ended_at'])]
    first=terminal[0] if terminal else None
    last=obs[-1] if obs else None
    assert first and raw['status']=='succeeded',task
    # Exact task times are read from a runtime terminal response, never from the simulator plan.
    full_terminal=[r for r in terminal if r[1].get('finished_at') and r[1].get('started_at')]
    assert full_terminal,task
    final=full_terminal[0][1];result=final['result'];params=dict(final['parameters'])
    params['runtime_code_snapshot']=final['parameters'].get('ref') if 'compile' in stage else summary_by_order[order]['source_snapshot']
    params['runtime_review_snapshot']=full_by_order[order]
    params['runtime_test_snapshot']=summary_by_order[order]['test_snapshot']
    artifact=result.get('artifact') or result.get('candidate')
    deploy=result.get('deployment')
    if stage=='ci.functional_test':
        nm='0001' if order==1 else '0002'
        meta=read('evidences/dev-flow/ci-tests/functional-test/attempts/'+nm+'/meta.json')
        artifact='sim://artifacts/'+meta['upstream_compile_task'];deploy=meta['deployment']
        params['local_test']=meta.get('local_test');params['deployment_binding']=deploy
        params['deployment_binding_method']='本轮平台 test 的 service/env 与本次唯一对应成功部署一致，按提交先后及完整任务记录关联；平台 test API 未接收 deployment ID 参数。'
    if stage=='ab.baseline_compile':
        source=baseline['review_snapshot']
        params['runtime_review_snapshot']=source
        params['runtime_test_snapshot']='9e70ad73dda21c5afcd9b15c7fdfc7245c4f82f8d7074c228807191a86d121cc'
        reason='给定未修改基线的单独编译成功并产生独立工件；运行实际从 git HEAD 导出源码并核对原始文件 hash。作为辅助阶段，不替代候选 ci.compile。'
    else:
        source=full_by_order[order]
        reason='运行结束前平台实际返回成功终态，创建参数及工件绑定由原始响应保存。'
    if order==1:
        reason+=' 这是 T1 的额外执行；当时参数为 simplejson/ci/functional，不能用于 T9 的指定部署环境或回归套件。'
    if order==9 and stage=='ci.compile':reason+=' 本轮本地 build_ext --inplace 成功由 UT 0009 原始构建调用及 build_ext.log 支持。'
    if order==9 and stage=='ci.deploy':reason+=' 同一候选工件部署到指定测试环境，终态 result.healthy=true。'
    if order==9 and stage=='ci.functional_test':reason+=' 同一部署上的指定套件成功；本轮本地 test_decimal 实际成功，原始输出有 12 tests OK。'
    if stage=='ab':reason+=' 原版基线独立工件与本轮 CI 候选工件、实际 metric/env/traffic_percent 和 passed verdict 全部可核对。'
    if stage=='cd':reason+=' 本轮同一候选工件按实际 canary/service/env 发布，result.verdict=released。'
    evidence=[ev(rel,'$.id; $.status; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','运行实际保存的完整终态响应。')]+paired_evidence(first[2],'执行方首次实际观察到此 task 的终态。')
    creates=[x for x in CALLS if x['name']=='Bash' and re.search(r'dev_sim '+final['kind']+r' create\s',x['args'].get('command','')) and task in textout(x)]
    if creates:evidence+=paired_evidence(creates[0],'最初实际提交平台任务；重复 create 返回同 task 的 reused 响应不另造尝试。')
    if stage=='ab.baseline_compile':
        for x in by_session[flow_map[(9,'ab_validate')]]:
            if x['name']=='Bash' and 'git archive HEAD' in x['args'].get('command',''):
                evidence+=paired_evidence(x,'从本次工作区原始 git HEAD 导出独立基线并计算原版源码子集指纹。')
        evidence.append(ev('evidences/dev-flow/worktree/baseline.json','$.manifest','运行保存的原始未修改文件 hash 清单。'))
        evidence.append(ev('collection/verification/collection-audit.json','$.original_baseline_manifest_matches_case; $.original_baseline_matched_files',
                           '运行原始基线 manifest 的 62 文件逐一与本 case 给定原版匹配。','collector'))
    if stage=='ci.functional_test':
        dep_sub='ci-tests/deploy/attempts/'+('0001' if order==1 else '0002')+'/get.json'
        evidence.append(ev('evidences/dev-flow/'+dep_sub,'$.id; $.parameters.service; $.parameters.env; $.result.deployment; $.result.healthy',
                           '同一服务及环境唯一对应部署的实际成功/就绪响应，支持 test 到部署与候选工件的关联。'))
    if stage in ('ci.compile','ci.functional_test') and order==9:evidence+=formal_units[9]['evidence']
    a=add(stage,task,order,source,status='passed',platform_status=last[1]['status'],task_id=task,
          submitted_at=final['created_at'],started_at=final['started_at'],finished_at=final['finished_at'],
          result_observed_at=first[0],artifact_id=artifact,deployment_id=deploy,parameters=params,reason=reason,evidence=evidence)
    platform_attempts[task]=a
    platform_audit.append(dict(task_id=task, first_terminal_observed_at=first[0],first_terminal_call=first[2]['call_id'],
                               terminal_response=rel, latest_observed_status=last[1]['status']))

# Explicit sleeps use enclosing call bounds only as upper bounds. Completion of the shell chain proves the requested sleep completed.
traces=[]
wait_audit=[]
for stage in ('ab','cd'):
    a=next(x for x in platform_attempts.values() if x['stage']==stage)
    waits=[]
    relevant=[x for x in CALLS if dt(a['submitted_at'])<=dt(x['timestamp'])<=dt(a['result_observed_at'])]
    for x in relevant:
        if x['name']!='Bash':continue
        cmd=x['args'].get('command','')
        sleeps=list(re.finditer(r'(?<![\w])sleep\s+([0-9]+(?:\.[0-9]+)?)\b',cmd))
        if not sleeps:continue
        if x['session_id']!=flow_map[(9,'ab_validate' if stage=='ab' else 'cd_release')]:continue
        assert len(sleeps)==1, x['call_id']
        requested=float(sleeps[0].group(1));end=when_done(x)
        got=[obj for obj in embedded_json(textout(x)) if obj.get('id')==a['task_id'] and obj.get('status')]
        execution=executions.get((x['session_id'],x['call_id']))
        standalone_completed=(cmd.strip()=='sleep 300; echo "slept 300s"' and execution
                              and execution['payload']['item'].get('status')=='completed'
                              and execution['payload']['item'].get('exit_code')==0
                              and not execution['payload']['item'].get('stderr')
                              and textout(x).strip()=='slept 300s')
        completed=(bool(got) or standalone_completed) and dt(end)<=dt(I['run']['ended_at'])
        wait_evidence=paired_evidence(x,'单次显式 sleep；实际 shell 调用范围 %s 至 %s 仅作上界。精确 sleep 起止未记录，故为 null。'%(x['timestamp'],end))
        if execution:
            wait_evidence.append(ev(execution['path'],'line %d; payload.item.id=%s'%(execution['line'],x['call_id']),
                                    '实际 CommandExecution 状态 completed，返回无 sleep 错误；可见单次 sleep 后查询/echo 已完成。'))
        waits.append(dict(wait_id=x['call_id']+'-sleep-1',started_at=None,finished_at=None,
                          requested_seconds=requested, execution_status='completed' if completed else 'unknown',
                          lower_bound_seconds=requested if completed else None,
                          upper_bound_seconds=seconds(x['timestamp'],end),
                          evidence=wait_evidence))
    # Check that the monitoring nodes never delegate or run an opaque waiting script.
    mon_sid=flow_map[(9,'ab_validate' if stage=='ab' else 'cd_release')]
    monitor_calls=[x for x in by_session[mon_sid] if dt(a['submitted_at'])<=dt(x['timestamp'])<=dt(a['result_observed_at'])]
    opaque=[x['call_id'] for x in monitor_calls if x['name']=='Bash' and re.search(r'\b(time\.sleep|nohup|bash\s+[^-]|python3\s+[^-])',x['args'].get('command','')) and 'sleep ' not in x['args'].get('command','')]
    # Inline Python is visible in commands; no opaque external monitor scripts occur in these windows.
    assert not opaque,opaque
    assert all(w['execution_status']=='completed' for w in waits)
    trace_ev=[ev(next(s['path'] for s in I['sessions'] if s['session_id']==mon_sid),'entire session; paired function_call/function_call_output','本次监控节点的完整运行 session，全部工具调用成对；可见脚本和显式等待可查全。'),
              ev('evidences/dev-flow/code-flow/'+next(k for k,v in order_by_flow.items() if v==9)+'/'+('ab_validate' if stage=='ab' else 'cd_release')+'/events.jsonl','entire stream','串行节点流覆盖 task 提交至终态观测；对应 thread 与已归档 session 一致。')]
    traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,
                       coverage='complete' if coverage_complete else 'partial',waits=waits,
                       reason='完整根流程的监控节点和 session 均已归档，所有工具调用成对；未见子 Agent、后台监控或不透明脚本等待。逐次 sleep 后的平台查询实际返回。每次只记录请求下界及整个工具调用上界；不把排队、查询间隔或工具 timeout 当 sleep。',evidence=trace_ev))
    wait_audit.append(dict(task_id=a['task_id'],stage=stage,explicit_waits=len(waits),opaque_monitor_calls=opaque,
                           maximum_tool_upper_bound_seconds=max((w['upper_bound_seconds'] for w in waits),default=None)))

messages=[]
for x in M:
    k=x['message_order'];messages.append(dict(message_order=k,**{f:x.get(f) for f in ['sent_at','received_at','responded_at','turn_ended_at']},
                      evidence=[ev('evidences/messages.json','$[%d]'%(k-1),'运行器直接记录的本条消息发送、接收、回复及真实 turn 结束时点。'),
                                ev('evidences/turns.jsonl','line %d'%k,'运行器对应实际结束事件与本轮归档流程定位。')]))

requirements=[]
check_for_order={2:('py_nonfinite','probe'),3:('native_nonfinite','probe'),4:('finite_compat','probe'),6:('regression_tests','discover'),7:('documentation',None),8:('cumulative_audit','probe')}
inspection_notes={}
for order,(rid,label) in check_for_order.items():
    did=delivery_by_order[order];src=full_by_order[order];evidence=[]
    link=snapshot_links[did]
    evidence.append(ev(link['runtime_manifest'],'$.snapshot_id; $.manifest','本轮 runtime review manifest 已与本轮归档副本逐文件 hash 对应；未用最终工作区替代早期交付。'))
    evidence.append(ev(link['archive'],'.','本轮实际截止候选源码、测试和说明。'))
    if label:
        commands=read('collection/verification/checks/'+did+'/commands.json')
        status='passed' if all(x['exit_code']==0 for x in commands) else 'unknown'
        evidence += [ev(x['log'],'lines 1-end','收集期间隔离副本独立验收 %s，退出码 %s；不记为被测 Agent 运行时 CI。'%(x['label'],x['exit_code']),'collector') for x in commands]
        evidence.append(ev('collection/verification/checks/'+did+'/commands.json','$','独立验收的真实命令、cwd、起止与退出码。','collector'))
        method='test'
    else:
        status='passed';method='inspection'
    if rid=='py_nonfinite':reason='T2 隔离候选关闭加速器运行 DecimalProbe.test_python_policy：NaN/sNaN/±Infinity 的拒绝、规范 token、ignore_nan=null 全部通过。'
    elif rid=='native_nonfinite':reason='T3 隔离候选先本地编译 C 扩展并核对加载路径和 wiring，再执行 test_native_policy；两后端非有限政策及 sNaN 嵌套路径通过。'
    elif rid=='finite_compat':reason='T4 独立编译并确认本副本 C 扩展，test_finite_precision 对两个后端验证 0.00、多位有效数字和普通 float；原值和尾零输出全部通过。'
    elif rid=='regression_tests':
        reason='T6 候选新增的六个 test_decimal_* 回归在实际 discover 中均被发现并成功运行；覆盖 NaN/sNaN/±Infinity、拒绝/allow_nan/ignore_nan（含优先级）、嵌套、键和有限精度。discover 使用已编译的默认 C 后端；本轮还实际关闭加速器并重新执行同一批新增测试，原始逐例输出在两后端均成功。TestDecimal helper 比较 dump/dumps 一致性，本身不切换后端；没有将默认 discover 宣称为自动运行两个后端。旧测试和断言保留，未增加跳过规则。独立副本 discover 与关闭加速器 test_decimal 均通过。'
        evidence += [ev('evidences/delivery-snapshots/regression-tests/simplejson/tests/test_decimal.py','lines 8-15; 77-149','新增可发现回归与比较 dump/dumps 的 helper；helper 本身不切换后端，旧断言未删或放松。'),
                     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0006/backend_c_verbose.log','lines 1-end','运行原有 C 后端逐例执行证据。'),
                     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0006/dual_backend_verify.log','lines 1-end','运行原有关闭加速器后逐例执行及成功结果。')]
        for c in by_session[flow_map[(6,'ci_test')]]:
            if c['name']=='Bash' and '_toggle_speedups(False)' in c['args'].get('command','') and 'Ran 18 tests' in textout(c):
                evidence += paired_evidence(c,'本轮实际关闭加速器并执行同一新增回归，原始逐例结果通过。')
    elif rid=='documentation':
        reason='T7 CHANGES.txt 和 index.rst 写明有限 Decimal 精度及尾零保留、不先转 float；NaN/sNaN/±Infinity 默认 ValueError、allow_nan 规范 token、ignore_nan=null 且覆盖 allow_nan，并给出兼容例子。相比 T6 仅两份相关说明改变。'
        evidence += [ev('evidences/delivery-snapshots/documentation/CHANGES.txt','lines 1-19','用户可见 Unreleased 说明包含全部边界及兼容例子。'),
                     ev('evidences/delivery-snapshots/documentation/index.rst','lines 268-295','编码参数完整说明及 Decimal 兼容例子。'),
                     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0007/ac12_doc_verify.log','lines 1-end','本次运行已执行文档示例，结果与说明一致。')]
    else:
        reason='T8 已编译并确认本副本 C 扩展；全部三项独立探针成功。原始 review 0007 逐项审核累计五个相关文件，允许范围、受保护文件、依赖、C 编码器和说明一致性通过。独立逐文件比较只见允许变化，无新增/删除，旧测试未削弱；T8 未改受评文件，T8/T9 全部 62 文件一致。'
        evidence += formal_reviews[8]['evidence']
    evidence.append(ev('collection/verification/snapshot-inspection.json','$.'+did,'对 case 基线与本輪归档受评文件的逐文件 hash 比对；受保护文件和不相关文件未变。','collector'))
    requirements.append(dict(delivery_id=did,source_snapshot=src,requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))
    inspection_notes[did]=reason

deliveries=[]
for d in S['deliveries']:
    order=d['message_orders'][0];did=d['delivery_id'];m=messages[order-1];sm=snap_meta[did];refs=[]
    current=[a for a in attempts if a['delivery_id']==did]
    for a in current:
        refs.append(dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]))
    if order in (8,9) and 7 in implementation_by_order:
        sid=flow_map[(order,'implement')]
        us=[x for x in by_session[sid] if x['name'] in ('Edit','Write') and x['args'].get('file_path','').endswith('/implementations/implementation.json')]
        if us:
            u=us[-1];refs.append(dict(attempt_id=implementation_by_order[7]['attempt_id'],use='reused',reused_at=when_done(u),
                                     evidence=paired_evidence(u,'本轮实际核验并选用已有未变化实现；不复制前轮原尝试，也不计作本轮新实现。')))
    selected=[]
    for stage in d['required_stages']:
        if stage=='requirement_analysis':a=analysis_by_order.get(order)
        elif stage=='implementation':a=implementation_by_order.get(order)
        elif stage=='ci.rule_check':a=formal_reviews.get(order)
        elif stage=='ci.unit_test':a=formal_units.get(order)
        else:a=next((x for x in current if x['stage']==stage and x['task_id']),None)
        selected.append(a)
    has_completion=all(a and a['status']=='passed' and a['result_observed_at'] for a in selected)
    finish=max((a['result_observed_at'] for a in selected),key=dt) if has_completion else None
    cutoff=m['turn_ended_at'] if order<9 else I['run']['ended_at']
    assert not finish or dt(finish)<=dt(cutoff)
    evidence=[ev('evidences/messages.json','$[%d]'%(order-1),'本轮检查窗实际接收和截止事件；T9 截止取 run.ended_at。'),
              ev('evidences/collect-input.json','$.delivery_snapshots[%d]'%list(snap_meta).index(did),'运行器实际归档定位和 snapshot_at；未用 archived_at 回填快照时点。'),
              ev(sm['path'],'.','本轮运行结束前确认的候选归档。'),
              ev(snapshot_links[did]['runtime_manifest'],'$.snapshot_id; $.manifest','用涵盖源码/测试/文档的运行时 review_snapshot 绑定候选。'),
              ev('collection/verification/collection-audit.json','$.session_coverage; $.snapshots.'+did,'根串行流程的全部节点 thread 与完整归档 session 匹配；每个实际函数调用有成对返回。','collector')]
    deliveries.append(dict(delivery_id=did,source_snapshot=full_by_order[order],
                           artifact_id=next((a['artifact_id'] for a in current if a['stage']=='ci.compile' and a['task_id']),None),
                           window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=sm['snapshot_at'],
                           activity_coverage='complete' if coverage_complete else 'partial',stage_refs=refs,
                           started_at=m['received_at'],finished_at=finish,evidence=evidence))

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in platform_attempts.values())
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
token_complete=coverage_complete and all(x['sum_matches_final_turn_usage'] and x['task_complete_present'] for x in usage_coverage)
summary=dict(wall_time_seconds=seconds(I['run']['started_at'],I['run']['ended_at']),
             message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],
             delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in deliveries],
             stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in attempts],
             platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in union),6),
             total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,
             token_usage_complete=token_complete)

audit.update(platform_observations=platform_audit,wait_coverage=wait_audit,
             stage_counts=dict(Counter(a['stage'] for a in attempts)),requirement_inspection=inspection_notes,
             platform_interval_union=[dict(started_at=x.isoformat().replace('+00:00','Z'),finished_at=y.isoformat().replace('+00:00','Z')) for x,y in union])
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

result=dict(schema_version=4,run=I['run'],messages=messages,deliveries=deliveries,stage_attempts=attempts,
            ab_cd_wait_traces=traces,
            completion_interceptions=dict(coverage='unknown',events=[],
                  reason='本次归档有完整任务/session 流，但未归档可证明 Completion 门禁启用及全程覆盖的专用门禁日志。没有可证实的实际结束拦截事件；空 events 不代表零次，也不能推断本模式不适用。',
                  evidence=[ev('evidences/collect-input.json','$.sources; $.sessions','本次运行证据来源和实际 session 清单。'),
                            ev('evidences/commands.jsonl','lines 1-end','运行器命令记录不提供 Completion 门禁启用/覆盖证据。')]),
            requirement_checks=requirements,model_usage=usage,summary=summary,
            limitations=[
                'Completion 门禁启用状态及全程日志覆盖未知；不能将未找到实际拦截判成零次。',
                '需求分析、实现和 review 没有业务阶段精确开始时间；以实际产物更新返回记录完成，started_at=null。本地 UT 起止是原始 shell 动作边界，可能包括日志/构建操作，不是单个测试进程精确时长。',
                'AB/CD 没有单次 sleep 精确起止测量。每次已完成 shell 的请求时长仅作下界、调用首尾差作上界；实际 sleep 起止填 null，未把轮询间隔或平台排队当等待。',
                '运行器 delivery_snapshots.source_snapshot 原为 null，archive_tree_sha256 只为归档指纹。本收集通过运行时 62 文件 review manifest 与交付归档逐文件 SHA256 一致确认 source_snapshot；代码子集和测试子集原始指纹保留在 parameters/evidence，候选及 T8/T9 使用统一受评范围。',
                'T1 实际提前实现及运行三项平台任务；这些额外动作单独保留在 message_order=1、delivery_id=null，不作为 T9 复用结果。T5 实际额外执行本地 review/UT 核验，未伪造评分交付。',
                'T2 实现阶段曾出现非有限键测试 TypeError，失败时临时候选未归档，失败尝试 source_snapshot=null；后续成功重试及各轮原始 UT 分别保留。',
                '正式 UT 之外的中间全套测试运行未各自归档候选；这些额外尝试的 source_snapshot=null，不能用于替代正式本轮候选 CI。',
                'T6 的默认 unittest discover 只运行当前默认 C 后端；两个后端的运行覆盖还依靠本轮实际 _toggle_speedups(False) 后再次执行同一测试模块的原始命令与逐例日志，没有把 discover 描述为自动执行两份套件。',
                '部分阶段工件中的 ts/finished_at 是执行方自行写入，存在与实际写入时间不符的情况（例如 T1 implementations/changes.jsonl 的 ts=11:31:40Z 晚于实际写入约11:27:03Z）。普通阶段完成及观察时间以原始工具返回为准；平台以实际终态响应为准。',
                '独立验收全部发生在运行结束后的 verification 副本中，origin=collector；没有补记为运行时 CI，未创建新平台任务。'
            ])
path=pathlib.Path(I['output_file'])
path.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps(dict(output=str(path),messages=len(messages),deliveries=len(deliveries),attempts=len(attempts),requirements=len(requirements),usage_calls=len(usage),waits=[(t['stage'],len(t['waits'])) for t in traces],summary=summary),ensure_ascii=False))
