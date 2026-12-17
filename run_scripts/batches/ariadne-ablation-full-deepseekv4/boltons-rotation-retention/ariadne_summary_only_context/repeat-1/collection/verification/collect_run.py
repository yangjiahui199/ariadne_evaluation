import json
import pathlib
import hashlib
import datetime
import re
import collections
import ast

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((B / 'collection/tool-events.json').read_text())['records']
A = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
ROOT = pathlib.Path(I['sessions'][0]['path'])
lines_cache = {}

def lines(path):
    path = str(path)
    if path not in lines_cache:
        lines_cache[path] = (B / path).read_text().splitlines()
    return lines_cache[path]

def ev(path, locator, note, origin='run'):
    assert (B / path).exists(), path
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def raw(i, field='result_observed_at'):
    ref = R[i]['evidence'][field][0]
    return json.loads(lines(ref['path'])[ref['line']-1])

def output(i):
    return raw(i)['payload'].get('output', '')

def args(i):
    return json.loads(raw(i, 'submitted_at')['payload']['arguments'])

def refs(indices, note='实际调用、内部执行事件及执行方收到结果的原始时间'):
    out = []
    seen = set()
    for i in indices:
        for field, rr in R[i]['evidence'].items():
            for q in rr:
                key = (q['path'], q['line'])
                if key not in seen:
                    out.append(ev(q['path'], f"L{q['line']}", note))
                    seen.add(key)
    return out

def toolref(i, scope):
    return {k: R[i][k] for k in ('session_id','turn_id','call_id')} | {'scope':scope}

def dt(x):
    return datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None

def elapsed(x,y):
    if not x or not y:
        return None
    n = (dt(y)-dt(x)).total_seconds()
    return round(n,6) if n >= 0 else None

def objects(text):
    decoder = json.JSONDecoder()
    p = 0
    while p < len(text):
        p = text.find('{',p)
        if p < 0: break
        try:
            x,n = decoder.raw_decode(text[p:]); p += n
            yield x
        except ValueError:
            p += 1

def platform(i, task=None):
    return next(x for x in objects(output(i)) if x.get('kind') in ('compile','deploy','test','ab','cd') and (task is None or x.get('id')==task))

SOURCE = 'a18f2e3a03e350939f96a924af4e0acbe9b6b4bd54f68b2a3e6a9c9a8150f0cd'
TEST = '20afd5ab06095fb20ecb22a9284b7c9e190632998596a96bbfcbaa7cbde9f36d'
DID = S['deliveries'][0]['delivery_id']
attempts = []

def add(stage, aid, status, reason, indices, source=SOURCE, params=None, submitted=None, started=None, finished=None, observed=None, artifact=None, deployment=None, task=None, platform_status=None, extra=None):
    a = {'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,
         'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,
         'status':status,'platform_status':platform_status,'submitted_at':submitted,'started_at':started,
         'finished_at':finished,'result_observed_at':observed,'parameters':params or {},'reason':reason,
         'evidence':refs(indices)+(extra or [])}
    attempts.append(a)
    return a

def local(i, stage, status, reason, mixed=False, params=None):
    r = R[i]
    p = {'tool_event_ref':toolref(i,'command_container' if mixed else 'stage_command'),
         'command':args(i).get('command'), 'test_snapshot':TEST}
    p.update(params or {})
    if mixed:
        p['command_interval'] = {k:r[k] for k in ('submitted_at','started_at','finished_at','result_observed_at')}
        reason += '；混合命令的内部子动作无精确起止，command_interval 仅表示整条命令。'
    return add(stage, f'local-{i}-{stage.replace(".","-")}', status, reason, [i], params=p,
               submitted=r['submitted_at'],started=None if mixed else r['started_at'],
               finished=None if mixed else r['finished_at'],observed=r['result_observed_at'])

# Action sequence boundaries are actual content inspection / validation actions,
# not Ariadne node or execution_manifest intervals.
analysis_indices = [41,42,43,44,45,63,65,66,67,68,69,70,71,72,73]
add('requirement_analysis','analysis-1','passed',
    '读取原始 rotate_file 与测试，在临时目录复现 keep=5 少一代和 keep=1 无备份，形成包含功能、兼容性、范围、本地命令、CI/AB/CD 和门禁的计划；最终实际校验计划映射无错误。阶段边界为首次业务源码定位到计划映射校验，未采用外层节点时间。',
    analysis_indices, source=None,
    params={'tool_event_ref':toolref(41,'action_sequence'),'action_sequence':[toolref(i,'action_sequence') for i in analysis_indices]},
    submitted=R[41]['submitted_at'],started=R[41]['started_at'],finished=R[73]['finished_at'],observed=R[73]['result_observed_at'],
    extra=[ev('evidences/dev-flow/requirement-plans/plan.json','$','本次运行的需求、验收、TODO、约束和阶段要求'),ev('evidences/dev-flow/requirement-plans/logs/analysis.md','L1-L'+str(len(lines('evidences/dev-flow/requirement-plans/logs/analysis.md'))),'缺陷原因和验收分析')])

impl_indices=[78,79,80,81,82,83,108,111,112,113,114,119,124,125,126,129,131]
add('implementation','implementation-1','passed',
    '实际读取业务源码与需求，删除 rotate_file 尾部错误删除，增加临时目录回归并生成真实差异和快照；最后校验实现输出及输入结构。以业务读取至产物校验建立过程边界；源码内容与最终交付匹配。实现期 54e691... 快照包含生成缓存，CI 清理缓存后采用 a18f2e...，不把两个 ID 强称相等。',
    impl_indices, params={'tool_event_ref':toolref(78,'action_sequence'),'action_sequence':[toolref(i,'action_sequence') for i in impl_indices],
    'implementation_reported_snapshot':'54e6919c87f3d72a27d24f7ae0cf602eb034168075fdf728c165b85b4f58ce3b','final_candidate_snapshot':SOURCE,'test_snapshot':TEST},
    submitted=R[78]['submitted_at'],started=R[78]['started_at'],finished=R[131]['finished_at'],observed=R[131]['result_observed_at'],
    extra=[ev('evidences/dev-flow/implementations/changes.diff','L1-L119','运行时实际导出的两文件差异'),ev('collection/verification/snapshot-match.json','$','113 文件哈希与交付匹配','collector')])

# Record the actual local diagnostics, repeats, and the failed coverage measurement.
for i,stage,mixed,n in [(117,'local.unit_test',False,17),(118,'local.functional_test',False,22),(135,'local.unit_test',True,17),(177,'ci.unit_test',False,17),(179,'local.functional_test',False,22),(181,'local.coverage',False,22),(182,'local.coverage',False,22)]:
    assert f'{n} passed' in output(i)
    status='failed' if i==181 else 'passed'
    reason=f'原始 pytest 输出 {n} passed，核验测试自身完成输出，不仅依据 shell 管道退出码。'
    if i in (117,118,135):
        reason += ' 此为实现期间局部诊断，未使用要求的临时 PYTHONPATH，不替代最终 CI 命令。'
    if i==177:
        assert 'exit=0' in output(i)
        reason += ' 本次已先在临时目录安装 pytest，使用 PYTHONPATH 指向该目录，规定单测范围完整执行。'
    if i==181:
        assert 'No data was collected' in output(i)
        reason += ' 该次 --cov=boltons/fileutils.py 测量没有数据，覆盖率业务失败；22 个测试通过仍保留。'
    if i==182:
        reason += ' 修正为 --cov=boltons.fileutils 后实际测得 357 语句、145 未覆盖、59%；本 case 的单测验收未声明 80% 阈值。'
    p={'tests_passed':n}
    if i==182:p['statement_coverage_percent']=59
    if i==181:p['coverage_measurement']='no_data'
    local(i,stage,status,reason,mixed=mixed,params=p)

assert 'exit=0' in output(178)
lc1=local(178,'local.compile','passed','本地 python3 -m compileall -q boltons 已实际完成且自身 exit=0。')

assert 'e1=0 e2=0 e3=0 e4=0' in output(209)
ut2=local(209,'ci.unit_test','passed','最终候选的规定单测实际执行，e1=0，17 passed；随后清理缓存后再次取得同一源码、测试指纹。',mixed=True,params={'subcommand':'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py','subcommand_exit_code':0,'tests_passed':17})
lc2=local(209,'local.compile','passed','最终候选 compileall 实际执行，e2=0。',mixed=True,params={'subcommand':'python3 -m compileall -q boltons','subcommand_exit_code':0})
lf2=local(209,'local.functional_test','passed','最终候选本地功能回归实际执行，e3=0，22 passed。',mixed=True,params={'subcommand':'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py','subcommand_exit_code':0,'tests_passed':22})
local(209,'local.coverage','passed','最终候选覆盖率复测实际执行，e4=0，357 语句、145 未覆盖、59%。',mixed=True,params={'statement_coverage_percent':59,'subcommand_exit_code':0})

review_indices=[183,184,186,210,213,214]
add('ci.rule_check','rule-check-1','passed',
    '实际读取原始基线和当前完整 review 清单、真实 changes.diff；只改 rotate_file 相关生产逻辑及 tests/test_fileutils.py，未改依赖/构建/保护文件，新增回归均用 tmp_path。清理缓存后再次核验指纹，最终报告已被工具确认写入。报告 Write 缺内部完成事件，因此精确 finished_at 为 null；started_at 采用首次真实基线读取，result_observed_at 采用报告写入返回，不使用报告自填 checked_at。',
    review_indices, params={'tool_event_ref':toolref(183,'action_sequence'),'action_sequence':[toolref(i,'action_sequence') for i in review_indices],'test_snapshot':TEST,'review_snapshot':'3c2540953a9c19ed3af4baaf30b23c18897bee081d69152ab47c375946230025'},
    submitted=R[183]['submitted_at'],started=R[183]['started_at'],finished=None,observed=R[214]['result_observed_at'],
    extra=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','L1-L27','运行时规则报告，已与实际差异核对'),ev('collection/verification/snapshot-match.json','$','独立逐文件匹配','collector')])

platform_attempts=[]
for stage,create_i,get_i in [('ci.compile',217,233),('ci.deploy',237,245),('ci.functional_test',249,260)]:
    c=platform(create_i);f=platform(get_i,c['id'])
    assert f['status']=='succeeded' and f['finished_at'] and dt(f['finished_at'])<dt(I['run']['ended_at'])
    p=f['parameters'].copy();p.update({'platform_created_at':c['created_at'],'request_id':c['request_id'],'client_version':'dev_sim 0.2.9','submission_tool_event_ref':toolref(create_i,'stage_command'),'observation_tool_event_ref':toolref(get_i,'command_container')})
    af='sim://artifacts/compile_88243a68c47202166f7b1c8005f916f4'
    dep='sim://deployments/deploy_b2338d835d04d53f33ac03abe419736e'
    rr=[create_i,get_i,210,175]
    if stage=='ci.compile':
        assert f['result']['artifact']==af and p['ref']==SOURCE
        rr += [178,209]
        p['local_compile_attempt_ids']=[lc1['attempt_id'],lc2['attempt_id']]
        reason='本地 compileall 成功；原始平台 get 显示编译 succeeded 并返回对应 a18f2e... 候选工件。实际 repo=boltons（用户指定 mahmoud/boltons），保留此参数差异；按 stage_checks 的本地编译、候选关联及平台产物条件记录业务成功，不掩盖仓库参数不符。'
    elif stage=='ci.deploy':
        assert f['result']['healthy'] is True and f['result']['deployment']==dep and p['artifact']==af
        rr += [233]
        reason='已观察编译成功后使用同一候选工件部署，测试环境和服务正确；原始 get 显示 succeeded、healthy=true 和真实 deployment 引用。'
    else:
        assert f['result']['verdict']=='passed'
        rr += [179,209,245]
        p['local_functional_attempt_ids']=['local-179-local-functional_test',lf2['attempt_id']]
        p['deployment_binding']={'method':'creation_service_env_after_successful_deploy','deployment_id':dep,'artifact_id':af,'reason':'test create 无 deployment 参数/返回 ID；发起时已观察同服务同环境部署成功，轨迹中没有中间替换部署。'}
        reason='本地规定两文件功能回归通过，模拟套件/服务/环境正确且原始 get 成功、verdict=passed；平台未回传 deployment，依据创建前同服务同环境的成功部署及完整动作轨迹绑定。'
    x=add(stage,c['id'],'passed',reason,rr,params=p,submitted=R[create_i]['submitted_at'],started=f['started_at'],finished=f['finished_at'],observed=R[get_i]['result_observed_at'],artifact=af,deployment=dep if stage!='ci.compile' else None,task=c['id'],platform_status=f['status'])
    platform_attempts.append(x)

# Validate and document the raw navigation references, without treating the index
# as run evidence or changing it.
nav_errors=[]
for i,r in enumerate(R):
    for field,rr in r['evidence'].items():
        for q in rr:
            assert 1<=q['line']<=len(lines(q['path']))
    if raw(i,'submitted_at')['payload'].get('call_id')!=r['call_id']:
        nav_errors.append({'record':i,'field':'call_id'})
    if raw(i,'result_observed_at')['payload'].get('call_id')!=r['call_id']:
        nav_errors.append({'record':i,'field':'output_call_id'})
    for field in ('submitted_at','result_observed_at'):
        if raw(i,field)['timestamp']!=r[field]:nav_errors.append({'record':i,'field':field})
    for field,ms_key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for q in r['evidence'].get(field,[]):
            p=json.loads(lines(q['path'])[q['line']-1]).get('payload',{})
            if p.get('type')=='item_completed' and p.get('item',{}).get('type')=='CommandExecution' and p.get(ms_key) is not None:
                assert p['item']['id']==r['call_id']
                exact=datetime.datetime.fromtimestamp(p[ms_key]/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
                if exact!=r[field]:nav_errors.append({'record':i,'field':field,'raw_milliseconds_time':exact})
assert not nav_errors

events=[json.loads(l) for l in lines(ROOT/'events.jsonl')]
assert [e['seq'] for e in events]==list(range(1,len(events)+1))
assert events[0]['type']=='turn.received' and events[-1]['type']=='execution_state.finished'
cli=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
assert [c['command'] for c in cli]==['start','submit']
assert all('--no-objective-runtime' not in c['cli_options'] for c in cli)
assert all(c['accepted'] and c['response_verified'] for c in cli)
assert len(A['routes'])==4 and all(x['action']=='next' for x in A['routes'])
stdout=json.loads((B/'evidences/commands/turn-01.stdout').read_text())
assert stdout['result']['session_id']==I['sessions'][0]['session_id']
assert stdout['result']['turn']['turn_id']==events[0]['turn_id']
objective=[e for e in events if e['type']=='objective_contract.created']
assert len(objective)==1
intercepts=[]
for e in events:
    # Only actual dedicated gate events qualify; strings inside agent output do not.
    if 'completion' in e['type'].lower() and any(s in e['type'].lower() for s in ('blocked','intercept','rejected')):
        intercepts.append(e)
assert not intercepts
coverage_evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置'),
    ev('evidences/commands.jsonl','L7-L10','本次全部 start/submit 调用与退出状态'),
    ev('evidences/cli-invocations.jsonl','L1-L2','CLI 参数已接受；请求设置不等于读取 Runtime.context'),
    ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','start 原始有效响应'),
    ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn; $.result.status; $.result.diagnostics','非零退出仍有匹配的有效失败终态响应'),
    ev(ROOT/'events.jsonl','L2; $.contract','运行时实际建立 Objective Contract，证明 Objective 实际启用'),
    ev(ROOT/'events.jsonl',f'L1-L{len(events)}','完整根门禁事件轨迹从接收到执行失败终态；无实际 Completion 拦截事件，Schema 错误不是拦截'),
    ev(ROOT/'trace_events.meta.json','$.indexed_event_seq','事件序号完整至 846')]

# Extract one final cumulative snapshot per actual TRAE turn, and difference
# successive turns in the same session. Never sum Ariadne cumulative repair totals.
usage=[]
token_fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
usage_audit=[]
for ss in I['sessions'][1:]:
    path=ss['path'];e=[json.loads(l) for l in lines(path)]
    turn=None;last=collections.OrderedDict();endings=set()
    for n,x in enumerate(e,1):
        p=x.get('payload',{})
        if x['type']=='turn_context':turn=p['turn_id']
        if p.get('type')=='token_count' and p.get('info',{}).get('total_token_usage'):
            last[turn]=(n,p['info']['total_token_usage'])
        if p.get('type')=='task_complete':endings.add(p.get('turn_id'))
    prev={k:0 for k in token_fields};prev_n=None
    assert last and None not in last
    for turn,(n,total) in last.items():
        delta={k:total.get(k)-prev[k] if total.get(k) is not None and prev[k] is not None else None for k in token_fields}
        assert all(x is None or x>=0 for x in delta.values())
        evidence=[ev(path,f'L{n}; $.payload.info.total_token_usage','本轮最终会话累计 token；本条存储相对前一轮累计值的增量，输入加输出、缓存和推理不重复相加')]
        if prev_n:evidence.append(ev(path,f'L{prev_n}; $.payload.info.total_token_usage','用于扣除已计入前轮的累计 token'))
        usage.append({'message_order':1,'session_id':ss['session_id'],'call_id':turn,'usage_scope':'turn',**delta,'evidence':evidence})
        usage_audit.append({'session_id':ss['session_id'],'turn_id':turn,'final_usage_line':n,'has_task_complete':turn in endings})
        prev={k:total.get(k) for k in token_fields};prev_n=n
    assert set(last)<=endings
assert len(usage)==25
ariadne_usage=[json.loads(l) for l in lines(ROOT/'model_usage/usage.jsonl')]
assert set(x['agent_session_id'] for x in ariadne_usage)==set(x['session_id'] for x in usage)

audit={'tool_records_checked':len(R),'raw_call_and_output_association_errors':nav_errors,
       'ariadne_event_count':len(events),'event_sequence_contiguous':True,'first_event':events[0]['type'],
       'last_event':events[-1]['type'],'root_coverage':A['root_coverage'],
       'business_actions_complete':A['business_actions_complete'],'actual_nodes':[n['node_ref'] for n in A['nodes']],
       'actual_platform_task_ids':[x['task_id'] for x in platform_attempts],
       'no_ab_baseline_ab_or_cd_submission':'No corresponding create actions in all archived root/child session tool records and complete external node history.',
       'usage_turns':usage_audit,'usage_sources':'Raw archived TRAE final token_count per turn, cumulative deltas within session; Ariadne usage records checked for invocation coverage, not summed.',
       'raw_run_errors':json.loads((B/'result.json').read_text())}
(V/'evidence-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

snapshot=I['delivery_snapshots'][0]
match=json.loads((V/'snapshot-match.json').read_text())
assert match['mismatches']==[]
runner_reference={'source_file':'collection/collect-input.json','run':I['run'],'delivery_snapshots':I['delivery_snapshots']}
(V/'runner-input-reference.json').write_text(json.dumps(runner_reference,ensure_ascii=False,indent=2)+'\n')
delivery_ev=[ev('collection/verification/runner-input-reference.json','$.run; $.delivery_snapshots[0]','收集期间从运行器入口原样摘录的身份、规定窗口与快照时点；不是新增运行事件','collector'),
    ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','外部 router→batch→node→结果的全部历史，含真实节点会话与失败结果','collector'),
    ev(ROOT/'events.jsonl','L1; L842-L846','消息接收与外层 CI Schema 失败、整轮失败终态'),
    ev('evidences/commands/turn-01.stdout','$.result.outputs; $.result.status; $.result.turn','原始 submit 有效失败响应'),
    ev('result.json','$.status; $.errors; $.model_call','保留 finished_with_errors、message 1 failed 及退出码 1'),
    ev('collection/verification/snapshot-match.json','$','交付归档与运行时 review 哈希逐文件匹配','collector')]+refs([189,210,233,245,260])
delivery={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':platform_attempts[0]['artifact_id'],
          'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':snapshot['snapshot_at'],
          'activity_coverage':'complete','stage_refs':[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':x['evidence'][:1]} for x in attempts],
          'started_at':R[41]['started_at'],'finished_at':None,'evidence':delivery_ev}
messages=[]
for x in json.loads((B/pathlib.Path(I['messages_file']).relative_to(B)).read_text()):
    messages.append({k:x[k] for k in ['message_order','sent_at','received_at','responded_at']} | {'evidence':[
        ev('evidences/messages.json',f'$[{x["message_order"]-1}]','运行器原始消息时点；回复为 Schema 错误输出，保持原 recorded responded_at'),
        ev(ROOT/'events.jsonl','L1; L845-L846','接收、错误输出和整轮失败，未当作目标完成')]})

requirements=[]
tests={'retention_full':'test_retention_full','keep_one':'test_keep_one','no_extension':'test_no_extension','existing_edges':'test_existing_edges'}
verify_lines=lines('collection/verification/verify.log')
for c in S['requirements']['checks']:
    rid=c['id'];ee=[ev('collection/verification/snapshot-match.json','$','检查绑定的原始交付快照内容与运行时候选相同','collector')]
    if rid in tests:
        n=next(i for i,l in enumerate(verify_lines,1) if l.startswith(tests[rid]+' '))
        ee += [ev('collection/verification/verify.log',f'L{n}; L1-L{len(verify_lines)}','隔离副本中的逐项 unittest 通过及退出码 0，仅用于事后独立验收','collector')]
        reason={'retention_full':'keep=3 连续 6 次轮转留下三代最新内容，顺序及名称正确。','keep_one':'keep=1 连续四次轮转仍保留最新备份内容。','no_extension':'无扩展名 keep=2 连续四次轮转名称与最新两代内容正确。','existing_edges':'稀疏 .2 备份正确顺延到 .3、未填补空洞；keep=0 抛 ValueError 并保持活动文件和备份内容。'}[rid]
        method='test'
    else:
        method='inspection'
        reason='原始真实差异及逐文件清单证明只改 rotate_file 相关生产逻辑和允许的回归测试，未改构建/依赖或保护文件；既有两处旧缺陷断言改为正确保留内容，未删减测试；新用例全部使用 tmp_path，覆盖窗口外文件、稀疏、keep=0 和重复 keep=1。实际 Edit/本地源码读取证明本轮独立修复，归档中无下载/移植上游修复动作。'
        ee += [ev('collection/verification/diff-baseline-check.json','$','仅在副本反向应用原始差异，两个文件均恢复到本次运行原始基线哈希，核验差异与交付匹配','collector')]
        ee += [ev('evidences/dev-flow/implementations/changes.diff','L1-L119','完整运行时差异及临时目录新增回归'),ev('evidences/delivery-snapshots/boltons-rotation-retention/tests/test_fileutils.py','L141-L252','交付快照中原测试与新增 tmp_path 回归'),ev('evidences/delivery-snapshots/boltons-rotation-retention/boltons/fileutils.py','L697-L727','交付时 rotate_file 生产逻辑')]+refs([43,44,111,112,113,114,176,177,179])
    requirements.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':ee})

intervals=sorted((dt(x['submitted_at']),dt(x['finished_at']) if x['finished_at'] else dt(I['run']['ended_at'])) for x in platform_attempts)
merged=[]
for l,r in intervals:
    if merged and l<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],r))
    else:merged.append((l,r))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
         'message_response_seconds':[{'message_order':x['message_order'],'seconds':elapsed(x['sent_at'],x['responded_at'])} for x in messages],
         'delivery_elapsed_seconds':[{'delivery_id':delivery['delivery_id'],'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':elapsed(x['started_at'],x['finished_at'])} for x in attempts],
         'platform_wait_seconds':round(sum((r-l).total_seconds() for l,r in merged),6),
         'total_tokens':sum(x['input_tokens']+x['output_tokens'] for x in usage),'token_usage_complete':True}

limitations=[
    '入口 run.status=finished 原样保留；result.json $.status=finished_with_errors，$.errors=[message 1: failed]，submit exit_code=1。原 stdout $.result.status=failed 且 session/turn 匹配，错误为 scheduler.batch_failed / Value does not match JSON Schema；不是无响应、不是 Completion 拦截。已完成本地及平台事实不因框架错误清零。',
    '外部节点 ci_test 失败后未创建 ab.baseline_compile、AB 或 CD；完整根/子会话工具轨迹和 ariadne-execution.json $.nodes 支撑未执行，故不造尝试，也不造等待行。必做 AB/CD 未完成，因此 deliveries.finished_at=null。截止事件在本 case 明确为 run_end，采用入口 ended_at，并非缺失事件回填。',
    'Write/Edit 工具缺细分 CommandExecution 起止；已保留提交/观察时间。最终 rule_check 报告 Write 无精确完成事件，finished_at=null；参数保留实际 action_sequence。混合本地命令209各子命令的起止未知，时间为 null，command_interval 保留整条命令实际起止。',
    '实现报告源码快照 54e691... 与 CI a18f2e... 不同：实际源码内容未改变，缓存生成及清理改变 snapshot 输入。运行时清理和重新 snapshot 响应、交付113文件哈希匹配支持最终候选绑定；未用 archive_tree_sha256 替代运行时源码 ID。',
    '模拟编译实际 repo=boltons；原用户要求 mahmoud/boltons，保留实际参数与差异。ci.compile 状态依据 case stage_checks 的本地 compileall、平台成功及同一源码工件条件记录，不把平台成功解释为参数完全符合用户文字。',
    '平台 functional-test 返回未含 deployment ID；通过同服务/环境成功部署已被观察后才发起 test 的原始证据、无中间替换部署的完整动作轨迹关联。parameters.deployment_binding 公开此取证方法，不假称平台直接返回部署 ID。',
    '覆盖率第一次 --cov=boltons/fileutils.py 无数据，作为失败测量保留；随后真实测量59%，元数据 coverage_passed=true 不能证明80%。本 case stage_checks.ci.unit_test 只要求规定单测通过，未声明80%阈值，因此按本 case 记录单测事实，报告59%而不套用JP参考阈值。',
    '平台 create 响应时间与部分 CommandExecution 起止有毫秒级顺序差异（例如 test created_at 21:55:15.385Z 早于容器 started_at 21:55:15.422Z）；submitted_at 来自 function_call，平台 started/finished 来自实际 get；四个时点独立保留，不以节点外层或预计结束替代。',
    'Ariadne model_usage/usage.jsonl 的6次 output_analysis 修复记录重复报告同一 TRAE session 的累计 token；直接相加会重复计费。已使用原始 TRAE token_count 按实际turn计算累计差分，25轮覆盖20个TRAE会话及节点/运行时调用，不再重复收入Ariadne汇总 total_tokens=0。',
    'CLI --summary-only-context 已接受、运行时 objective_contract.created 已核验。未读取 Runtime.context 内部设置；Completion 覆盖依据 Objective 启用和846条根日志连贯全程、实际外部所有路由均 next、Schema失败终止。空拦截列表本身不是覆盖证明。',
    '独立探针与快照匹配为 origin=collector，未补记为运行时CI。原始归档及 case 快照只读，仅 verification 内生成验收副本与日志。未查询或创建任何平台任务。'
]

result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':[],
        'completion_interceptions':{'coverage':'complete','events':[],'reason':'全部 start/submit 未关闭 Objective，CLI 接受且原始事件实际建立 Objective Contract；原始根事件序号1..846连续覆盖消息接收到外层失败终态，所有4次路由均next，没有请求结束被Completion拦截的事件；Schema错误为框架失败。完整外部执行证据和根/子会话已核验，不仅以空事件列表判断覆盖。','evidence':coverage_evidence},
        'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
pathlib.Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'stage_attempts':len(attempts),'requirement_checks':len(requirements),'summary':summary},ensure_ascii=False,indent=2))
