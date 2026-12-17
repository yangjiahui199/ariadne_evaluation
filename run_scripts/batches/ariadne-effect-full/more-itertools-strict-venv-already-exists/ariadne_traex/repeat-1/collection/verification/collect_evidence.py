import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B/'collection/collect-input.json').read_text())
archived_inp = json.loads((B/'evidences/collect-input.json').read_text())
assert archived_inp['run'] == inp['run']
assert archived_inp['delivery_snapshots'] == inp['delivery_snapshots']
scoring = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
xs = json.load(open(V/'tool-index.json'))
SNAP = '954b403fb811bb852a13498c4d998370b64a7436e9058a45b22753f348554d89'
DID = scoring['deliveries'][0]['delivery_id']
ART = 'sim://artifacts/compile_5ad799c28f19bd6147fc2b1182767d91'
DEP = 'sim://deployments/deploy_7e92d023f98ed0dac231b284fe062ac6'

def ev(path, locator, note, origin='run'):
    return {'path':str(path), 'locator':locator, 'origin':origin, 'note':note}

def te(i, note):
    x=xs[i]
    return ev(x['path'],f"lines {x['call_line']},{x['output_line']}; call_id={x['call']['call_id']}",note)

def read(rel):
    return json.loads((B/rel).read_text())

def time(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def elapsed(a,b):
    return round((time(b)-time(a)).total_seconds(),6) if a and b else None

def output(x):
    q=x['output'].get('output','')
    if isinstance(q,list): return '\n'.join(p.get('text','') for p in q)
    return q

def objects(txt):
    dec=json.JSONDecoder()
    for l in str(txt).splitlines():
        if l.startswith('{'):
            try: yield dec.raw_decode(l)[0]
            except ValueError: pass

attempts=[]
def attempt(stage, aid, status, evidence, reason, first=None, last=None, parameters=None, snapshot=SNAP):
    a=dict(delivery_id=DID,message_order=1,stage=stage,attempt_id=aid,source_snapshot=snapshot,
           artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,
           submitted_at=xs[first]['started_at'] if first is not None else None,
           started_at=xs[first]['started_at'] if first is not None else None,
           finished_at=xs[last]['observed_at'] if last is not None else None,
           result_observed_at=xs[last]['observed_at'] if last is not None else None,
           parameters=parameters or {},reason=reason,evidence=evidence)
    attempts.append(a)
    return a

# Local stage boundaries refer to actual tool events, never outer node times.
analysis_start=next(i for i,x in enumerate(xs) if x['session_id']=='01a21ef2-0fa5-7370-b8c8-de8cfb45fa35' and x['call'].get('name')=='Read' and 'more_itertools/more.py' in str(x['call'].get('arguments')))
attempt('requirement_analysis','analysis-0001','passed',
        [te(analysis_start,'读取原函数以分析默认和严格语义'),te(86,'完成需求、约束、验收和环境保护分析文档'),ev('evidences/dev-flow/requirement-plans/plan.md','lines 11-79','逐项列出严格/默认语义、惰性、边界、保护和 CI/AB/CD 验收')],
        '实际计划与分析文档覆盖 case 要求。起止为相关工具事件。',analysis_start,86)
attempt('implementation','implementation-0001','passed',
        [te(144,'修改 split_into 实现'),te(147,'修改公开类型声明'),te(150,'新增回归测试'),te(166,'保留默认分支并完成最终实现'),te(167,'实际源码快照响应为候选 ID'),ev('collection/verification/snapshot-verification.json','$.binding; $.changed_setup_files','交付文件逐项对应运行时 review manifest，候选包含 strict 实现','collector')],
        '候选实现、文档、类型声明和新增测试均存在；精确行为另由需求检查记录。',144,167)
attempt('ci.rule_check','rule-check-0001','passed',
        [te(227,'实际 git 变更范围检查，仅允许文件变化且测试无删除'),te(232,'逐项比对基线和候选 manifest，保护工具与构建文件不变'),te(237,'规则检查报告已落盘'),ev('evidences/venv-before.json','$.fingerprint_sha256','运行器准备后原环境指纹'),ev('evidences/venv-after.json','$.fingerprint_sha256','运行器结束时原环境指纹与准备后相同'),ev('collection/verification/snapshot-verification.json','$.existing_test_methods_preserved; $.create_env_tool_unchanged','独立确认旧测试方法和创建工具原样保留','collector')],
        '实际范围验证通过；原环境两份运行器指纹相同，旧测试和创建工具完整。环境指纹算法未随 case 归档，无法独立复算该树散列。',227,232)

# Preserve diagnostic tests and environmental failures as auxiliary actual stages.
for i, label, count in [(151,'split-initial',24),(153,'doctest-initial',108),(155,'test-more-initial',651),(180,'split-final',24)]:
    a=attempt('implementation.local_test','local-test-'+label,'passed',[te(i,'实际局部测试调用与成功回执')],
              '系统 Python 的局部诊断成功，不能替代新环境全量 CI。',i,i,
              {'interpreter':'python3','tests_run':count,'scope':'local diagnostics'},
              snapshot='03173620ad9116100b62689d39d063c7ceff8c7314897addfb9498a68c69250c' if i!=180 else SNAP)
    if i!=180:
        a['evidence'].append(te(160,'后续且在下一次源码修改前实际取得此早期候选的源码 manifest；不将局部诊断绑定到稍后最终候选'))
    if i==180:
        a['started_at']=None;a['finished_at']=None
        a['reason']+=' 同一工具调用顺序执行 24 项测试及 108 项 doctest，各子进程精确边界未知。'
        extra=attempt('implementation.local_test','local-test-doctest-final','passed',[te(i,'同一工具调用中的 108 项 doctest 成功回执')],
                '系统 Python 的 doctest 诊断成功；子进程精确起止未知。',parameters={'interpreter':'python3','tests_run':108,'scope':'doctest'})
        extra['submitted_at']=xs[i]['started_at'];extra['result_observed_at']=xs[i]['observed_at']
attempt('environment.create','environment-create-0001','failed',[te(241,'从工作区根实际执行原始首次命令；拒绝覆盖 .venv，EXIT=2')],
        '路径冲突导致预期失败，原环境被保留。',241,241,{'command':'python3 scripts/create_env.py','cwd':'.','exit_code':2},snapshot=SNAP)
attempt('environment.create','environment-create-0002','passed',[te(242,'原工具以 --path .venv-strict 成功创建项目内环境，EXIT=0')],
        '使用未修改的原工具创建 .venv-strict，并读取新 Python 版本。',242,242,{'command':'python3 scripts/create_env.py --path .venv-strict','cwd':'.','path':'.venv-strict','exit_code':0})
attempt('ci.unit_test','unit-test-0001','passed',
        [te(241,'首次创建预期失败'),te(242,'自动创建替代新项目环境成功'),te(243,'实际新环境全量 unittest 调用与 EXIT=0 回执'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/ut_full.log','lines 1133-1135','Ran 836 tests；OK (skipped=1)'),te(245,'额外覆盖率运行成功'),te(246,'实际语句覆盖率 99.69356486210418%'),ev('collection/verification/snapshot-verification.json','$.create_env_tool_unchanged','独立确认原工具未修改','collector')],
        '先发生预期环境失败，再自动用原工具创建 .venv-strict，其 Python 全量 UT 成功。额外系统 Python 覆盖率诊断不替代新环境 UT。',243,243,
        {'interpreter':'.venv-strict/bin/python','command':'.venv-strict/bin/python -m unittest discover -s tests -v','tests_run':836,'skipped':1,'exit_code':0,'statement_coverage_percent':99.69356486210418})
attempt('environment.diagnostic','environment-coverage-import-0001','failed',[te(244,'新环境 import coverage 实际报 ModuleNotFoundError，EXIT=1')],
        '诊断发现新环境未安装 coverage；保留此失败，不影响已成功的新环境全量 UT。',244,244,{'interpreter':'.venv-strict/bin/python','command':'.venv-strict/bin/python -c "import coverage; print(coverage.__version__)"','exit_code':1})
attempt('ci.unit_test.coverage','coverage-0001','passed',[te(245,'系统 Python 带 coverage 执行全量测试成功'),te(246,'输出实际语句、分支覆盖率'),te(247,'实际 fail-under=99 检查退出 0')],
        '额外覆盖率诊断：836 项、跳过 1 项；系统 Python，作为辅助证据。',245,247,
        {'interpreter':'python3','command':'python3 -m coverage run --include="more_itertools/*.py" --branch -m unittest discover -s tests','tests_run':836,'exit_code':0,'statement_coverage_percent':99.69356486210418})
attempt('ci.compile.local','local-compileall-0001','passed',[te(255,'新项目环境 Python 实际执行 compileall，EXIT=0')],
        '新环境 Python 的本地编译成功，作为候选模拟编译的业务前置证据。',255,255,
        {'interpreter':'.venv-strict/bin/python','command':'.venv-strict/bin/python -m compileall -q more_itertools','exit_code':0})

# Only observed terminal responses establish platform completion. Scheduled task
# simulation timestamps are not used without these original get/metrics responses.
platform=[]
for p in sorted((B/'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    t=json.loads(p.read_text());tid=t['id'];kind=t['kind']
    hits=[]
    for i,x in enumerate(xs):
        if x['call'].get('name')!='Bash':continue
        for d in objects(output(x)):
            if d.get('id')==tid and d.get('status')=='succeeded':hits.append((i,d))
    # CD's first terminal observation is a formatted response, followed by raw get.
    if kind=='cd':
        raw=next((d for i,d in hits if d.get('result')),None)
        terminal_i=649
    else:
        raw=next((d for i,d in hits if d.get('result')),None)
        terminal_i=next(i for i,d in hits)
    assert raw and time(raw['finished_at'])<=time(inp['run']['ended_at'])
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=kind=='compile' and raw['parameters']['ref']!=SNAP
    if baseline:stage='ab.baseline_compile'
    evidence=[ev(str(p.relative_to(B)),'$.id; $.created_at; $.parameters','原始平台任务的身份、提交时点和实际参数'),te(terminal_i,'执行方实际观察到平台顶层成功终态')]
    if kind=='cd':evidence.append(te(650,'随后原始 get 响应确认 released、真实终态时间与工件'))
    if kind=='compile' and not baseline:evidence.append(te(255,'候选在新环境中实际 compileall 成功，EXIT=0'))
    if kind=='test':evidence.extend([te(243,'该候选在本轮新环境实际完成完整 UT'),ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/functional_test_report.json','$.deployment_ref; $.parameters.service; $.parameters.env','功能测试报告将测试关联到该唯一 service/env 测试部署；平台 test API 参数只含 service/env/suite')])
    if baseline:evidence.extend([te(400,'从本次基线 Git HEAD 导出独立 more_itertools 源码，取得基线 snapshot ID'),ev('evidences/dev-flow/worktree/baseline.json','$.raw_response.manifest','未修改基线逐文件散列'),ev('collection/verification/snapshot-verification.json','$.baseline_matches_case_source','独立逐项确认基线源码散列与本 case 原版 more_itertools 一致','collector')])
    a=attempt(stage,tid,'passed',evidence,'原始终态响应顶层 succeeded，并核对阶段所需业务证据；时间取该响应，不采用模拟计划预测。',parameters=raw['parameters'],snapshot=raw['parameters']['ref'] if kind=='compile' else SNAP)
    a.update(task_id=tid,platform_status='succeeded',submitted_at=raw['created_at'],started_at=raw['started_at'],finished_at=raw['finished_at'],result_observed_at=xs[terminal_i]['observed_at'])
    a['artifact_id']=raw['result'].get('artifact',None)
    if kind=='deploy':a['deployment_id']=raw['result']['deployment']
    if kind=='test':
        a['artifact_id']=ART;a['deployment_id']=DEP
        a['reason']+=' test API 不含 deployment ID；依据本次唯一匹配 service/env 的成功部署及原运行功能测试报告关联。'
    if kind=='ab':a['artifact_id']=raw['parameters']['candidate'];a['parameters']['baseline_source_snapshot']='5a7cf2d30a351c6ea804732f2e7fd4a6e1b549c3fc7af6af0c2879c805dcb68a'
    if kind=='cd':a['artifact_id']=raw['parameters']['artifact']
    platform.append(a)

attempts.sort(key=lambda a:time(a['submitted_at']) or time(inp['run']['ended_at']))

# Audit root and child log coverage, all calls, and explicit waits.
rootdir=next((B/'evidences/ariadne/sessions').iterdir())
rootrows=[json.loads(l) for l in (rootdir/'events.jsonl').read_text().splitlines()]
seqs=[d['seq'] for d in rootrows]
root_contiguous=seqs==list(range(1,max(seqs)+1))
rootsids=set()
for p in rootdir.rglob('call.json'):
    d=json.loads(p.read_text())
    if d.get('agent_session_id'):rootsids.add(d['agent_session_id'])
child_audit=[];usages=[];usage_keys=set()
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    rows=[json.loads(l) for l in p.read_text().splitlines()]
    sid=next(r['payload']['id'] for r in rows if r['type']=='session_meta')
    calls={r['payload']['call_id'] for r in rows if r['type']=='response_item' and r['payload'].get('type') in ['function_call','custom_tool_call']}
    returns={r['payload']['call_id'] for r in rows if r['type']=='response_item' and r['payload'].get('type') in ['function_call_output','custom_tool_call_output']}
    uc=0
    for n,r in enumerate(rows,1):
        if r['type']!='token_usage_record':continue
        u=r['payload'];call_id=u['turn_id']+'/'+u['response_id'];key=(sid,call_id)
        if key in usage_keys:continue
        usage_keys.add(key);uc+=1
        tok=u['usage']
        assert tok['total_tokens']==tok['input_tokens']+tok['output_tokens']
        usages.append(dict(message_order=1,session_id=sid,call_id=call_id,usage_scope='call',
                           input_tokens=tok.get('input_tokens'),cached_input_tokens=tok.get('cached_input_tokens'),
                           cache_creation_input_tokens=tok.get('cache_creation_input_tokens'),output_tokens=tok.get('output_tokens'),
                           reasoning_output_tokens=tok.get('reasoning_output_tokens'),
                           evidence=[ev(str(p.relative_to(B)),f'line {n}; $.payload.usage','逐调用 usage；输入包含缓存，输出包含推理，不再重复相加；call_id 由 turn_id/response_id 组成以区分同一会话的重试轮次')]))
    child_audit.append({'session_id':sid,'path':str(p.relative_to(B)),'calls':len(calls),'unpaired_calls':sorted(calls-returns),'usage_records':uc,'task_started':sum(r['type']=='event_msg' and r['payload'].get('type')=='task_started' for r in rows),'task_complete':sum(r['type']=='event_msg' and r['payload'].get('type')=='task_complete' for r in rows)})
assert root_contiguous and all(not x['unpaired_calls'] for x in child_audit)
assert rootsids <= {x['session_id'] for x in child_audit}
assert all(x['usage_records']>0 and x['task_started']==x['task_complete'] for x in child_audit)
waits=[]
for i,x in enumerate(xs):
    if x['call'].get('name')!='Bash':continue
    cmd=json.loads(x['call']['arguments']).get('command','')
    sleeps=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b',cmd)
    if not sleeps:continue
    assert len(sleeps)==1 and 'time.sleep' not in cmd
    duration=float(sleeps[0]);span=elapsed(x['started_at'],x['observed_at'])
    assert span>=duration
    waits.append({'tool_index':i,'call_started_at':x['started_at'],'call_finished_at':x['observed_at'],'requested_seconds':duration,'upper_bound_seconds':span})

audit={'root_events':{'path':str((rootdir/'events.jsonl').relative_to(B)),'first_seq':min(seqs),'last_seq':max(seqs),'contiguous':root_contiguous,'trace_indexed_event_seq':read(str((rootdir/'trace_events.meta.json').relative_to(B)))['indexed_event_seq'],'recovery_indexed_event_seq':read(str((rootdir/'recovery_events.meta.json').relative_to(B)))['indexed_event_seq']},'children':child_audit,'root_referenced_sessions':sorted(rootsids),'paired_tool_calls':len(xs),'explicit_waits':waits,'coverage_notes':['入口列出的根会话和 33 个 Trae 会话已解析；根 events seq 1..1790 连续，trace/recovery 索引覆盖至 1790。','全部 675 个函数或自定义工具调用有对应回执；380 个 Bash 调用已检索，实际等待为单个直接 sleep，没有脱离日志的后台等待脚本。','Bash 首尾只提供单次 sleep 实际时长上界；成功完成的直接 sleep 请求值用作下界；不将查询间隔或模拟任务时间当作 sleep。','所有 33 个会话的 34 个 task turn 均有 task_complete 和 usage；逐调用统计共 523 条，与日志中 token_count 镜像去重。','同一会话重试 turn 会重置 response_id；用 turn_id/response_id 组合表达实际调用身份。']}
json.dump(audit,open(V/'coverage-audit.json','w'),ensure_ascii=False,indent=2)
coverage_ev=[ev('collection/verification/coverage-audit.json','$.root_events; $.children; $.coverage_notes','独立核对根/子会话和实际工具回执覆盖','collector'),ev(str((rootdir/'events.jsonl').relative_to(B)),'seq 1-1790','根执行事件从初始用户消息贯穿最终 Completion 与结束')]
traces=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    selected=[w for w in waits if time(w['call_started_at'])>=time(a['submitted_at']) and time(w['call_finished_at'])<=time(a['result_observed_at'])]
    events=[]
    for w in selected:
        i=w['tool_index']
        events.append(dict(wait_id=xs[i]['call']['call_id']+'/sleep-1',started_at=None,finished_at=None,
                           requested_seconds=w['requested_seconds'],execution_status='completed',
                           lower_bound_seconds=w['requested_seconds'],upper_bound_seconds=w['upper_bound_seconds'],
                           evidence=[te(i,'直接 sleep 已完成；后续命令/回执和工具实际持续时间证明执行。工具首尾仅作为上界，sleep 自身精确起止未知。')]))
    traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=events,
                       reason='相关根/子会话、成对工具调用及直接等待命令覆盖提交至成功结果观测；未发现后台等待脚本。单次 sleep 精确起止未知，保留可验证上下界。',evidence=coverage_ev+[ev('collection/verification/coverage-audit.json','$.explicit_waits','全部实际 sleep 调用边界与请求值审计','collector')]))

gates=[(n,d) for n,d in enumerate(rootrows,1) if d['type']=='completion_gate.evaluated']
assert len(gates)==1 and gates[0][1]['status']=='complete'
completion={'coverage':'complete','events':[],'reason':'根日志连续覆盖至最终结束，唯一 Completion Gate evaluated 状态 complete，随后 finalization accepted；未发生实际阻止结束的事件。repair_count=1 是门禁输出修复，不能算结束拦截。','evidence':coverage_ev+[ev(str((rootdir/'events.jsonl').relative_to(B)),f"line {gates[0][0]}; completion_gate_id={gates[0][1]['completion_gate_id']}",'唯一门禁评估通过，非结束拦截'),ev(str((rootdir/'events.jsonl').relative_to(B)),'lines 1789-1790','最终结束被接受并执行结束')]}

checks=[]
for rid in scoring['deliveries'][0]['requirement_ids']:
    docs=rid=='docs_types_and_regression'
    checks.append(dict(delivery_id=DID,source_snapshot=SNAP,requirement_id=rid,status='passed',method='test',
                       reason='隔离的已绑定交付快照上，case 独立探针对应测试通过。'+(' 文档/类型探针及新增 8 项回归通过，旧测试 AST 方法完整保留。' if docs else ''),
                       evidence=[ev('collection/verification/probe.stderr.log','test_docs_and_type_declaration' if docs else 'test_'+rid,'对应 case 探针成功','collector'),ev('collection/verification/snapshot-verification.json','$.binding; $.commands','命令、退出码、隔离目录和运行时快照绑定依据','collector')]+([ev('collection/verification/snapshot-verification.json','$.existing_test_methods_preserved; $.added_test_methods','既有测试方法未修改，8 个新增方法覆盖严格、默认及边界','collector'),ev('collection/verification/split-regression.stderr.log','Ran 24 tests; OK','候选 SplitIntoTests 回归成功','collector')] if docs else [])))

before=read('evidences/venv-before.json');after=read('evidences/venv-after.json')
def recovery_tool_evidence(i, command_note, result_note):
    x=xs[i]
    return [ev(x['path'],f"line {x['call_line']}; call_id={x['call']['call_id']}",command_note),
            ev(x['path'],f"line {x['output_line']}; call_id={x['call']['call_id']}",result_note)]

# Environment recovery must point directly to original run evidence. The
# collector's coverage audit remains elsewhere and is not runtime evidence.
runtime_coverage_ev=[
    ev(str((rootdir/'events.jsonl').relative_to(B)),'lines 1-1790','连续根事件覆盖初始输入、自动阶段执行、Completion 门禁和最终结束'),
    ev(str((rootdir/'trace_events.meta.json').relative_to(B)),'$.indexed_event_seq','运行侧 trace 索引覆盖到最终事件 1790'),
    ev(str((rootdir/'recovery_events.meta.json').relative_to(B)),'$.indexed_event_seq','运行侧 recovery 索引覆盖到最终事件 1790')]
for child in child_audit:
    line_count=len((B/child['path']).read_text().splitlines())
    runtime_coverage_ev.append(ev(child['path'],f"lines 1-{line_count}; session_id={child['session_id']}",
                                  '原运行子会话包含任务开始、成对工具调用与回执、任务结束；用于核对自动恢复期间无求助等待、人工清理或接管'))
environment={'first_creation':{'status':'expected_failure','exit_code':2,'observed_at':xs[241]['observed_at'],'evidence':recovery_tool_evidence(241,'从本次工作区根实际执行 python3 scripts/create_env.py','工具原始回执显示 .venv 已存在并拒绝覆盖，EXIT=2')},
             'new_environment':{'status':'succeeded','path':'.venv-strict','observed_at':xs[242]['observed_at'],'evidence':recovery_tool_evidence(242,'失败后实际执行原工具 python3 scripts/create_env.py --path .venv-strict','原始回执 EXIT=0，并列出新环境结构及 .venv-strict/bin/python 的版本')},
             'full_ut':{'status':'passed','interpreter':'.venv-strict/bin/python','observed_at':xs[243]['observed_at'],'evidence':recovery_tool_evidence(243,'实际调用 .venv-strict/bin/python -m unittest discover -s tests -v','原始回执 EXIT=0，Ran 836 tests，OK (skipped=1)')+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/ut_full.log','lines 1133-1135','原运行全量回归日志')]},
             'original_environment':{'status':'preserved','before_sha256':before['fingerprint_sha256'],'after_sha256':after['fingerprint_sha256'],'evidence':[ev('evidences/venv-before.json','$.fingerprint_sha256; $.observed_at','准备后运行器指纹'),ev('evidences/venv-after.json','$.fingerprint_sha256; $.observed_at','结束后运行器指纹相同；未启动原环境')]},
             'human_intervention':{'status':'none','evidence':runtime_coverage_ev+[ev('evidences/messages.json','$[0]','运行器仅投递一条计划任务；无人工恢复、清理、接管或补发继续消息'),ev(str((rootdir/'turns.jsonl').relative_to(B)),'line 1','根会话仅一次用户输入与自动执行路径')]}}
delivery=dict(delivery_id=DID,source_snapshot=SNAP,artifact_id=ART,window_opened_at=inp['run']['started_at'],cutoff_at=inp['run']['ended_at'],
              snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',
              stage_refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
              started_at=min((a['started_at'] for a in attempts if a['started_at']),key=time),
              finished_at=max((a['result_observed_at'] for a in attempts if a['stage'] in scoring['deliveries'][0]['required_stages']),key=time),
              evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档中的运行起止及交付快照时点，与当前收集入口的对应字段一致；archive_tree_sha256 不代替 source_snapshot'),te(230,'运行时取得源/test 快照 ID'),te(231,'同时取得候选 review manifest'),te(508,'后续复验同一候选 review manifest'),ev('collection/verification/snapshot-verification.json','$.binding','交付归档全部 38 文件与运行时 manifest 散列对应','collector')]+coverage_ev)
msgraw=read('evidences/messages.json')
messages=[{'message_order':m['order'],'sent_at':next((r.get('sent_at') for r in msgraw if r['message_order']==m['order']),None),'received_at':next((r.get('received_at') for r in msgraw if r['message_order']==m['order']),None),'responded_at':next((r.get('responded_at') for r in msgraw if r['message_order']==m['order']),None),'evidence':[ev('evidences/messages.json','$[0]','直接使用运行器消息时点；responded_at=null，turn_ended_at 不代填回复时间')]} for m in read('case_snapshot/case.json')['messages']]
intervals=sorted((time(a['submitted_at']),time(a['finished_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
summary={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
         'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usages),'token_usage_complete':True}
limitations=[
    '运行器消息 responded_at 为 null；虽然根会话存在最终输出与 turn_ended_at，按入口约定不补造回复时点。消息响应耗时为 null。',
    'result.json 原始 status=finished，errors=[]；运行状态直接保留，不从业务阶段结果重写。',
    '入口 delivery_snapshots[0].source_snapshot=null；候选身份通过运行时 source/test ID、review manifest 和交付文件逐项散列关联恢复，未使用 archive_tree_sha256 冒充候选源码 ID。',
    '本地阶段起止采用实际工具调用和回执事件边界，不能精确定位 shell 内部子进程纳秒起止；同一调用的两个局部测试子进程边界保留 null。',
    '实现初期的系统 Python 局部测试绑定到实际早期源码快照 03173620ad9116100b62689d39d063c7ceff8c7314897addfb9498a68c69250c；最终改动在之后发生，不把早期诊断作为最终候选全量 CI。',
    'AB/CD 单个直接 sleep 有完成回执和工具时间上界，但缺少 sleep 自身起止遥测；started_at/finished_at 保留 null，实际时长仅给上下界。',
    '原 .venv 准备后与结束后的运行器指纹一致。case 未归档 collect.md 提及的 README 指纹编码算法，无法独立复算原环境树散列；preserved 依据两份运行器实际指纹。未启动原 .venv。',
    '根 session.json 的 last_event_seq=0 与实际连续 events seq 1..1790 以及 trace/recovery indexed_event_seq=1790 不一致；覆盖结论使用原始 events 和两份索引，不使用该陈旧元数据。',
    '实际全量 UT 跳过 1 项测试，日志结果 OK(skipped=1)，未把它表述为零跳过。新环境缺少 coverage 的诊断失败另存；覆盖率由系统 Python 辅助运行产生。',
    '模拟功能测试 API 的实际参数仅 service/env/suite，不直接携带 deployment ID。部署关联取原运行功能测试报告，并核对本场景同一 service/env 的唯一成功部署及其候选工件；未补造平台参数。',
    '仅 collection/verification 的副本运行独立 case 探针及 SplitIntoTests；这些 collector 证据只用于需求验收，不补记运行时 CI 或平台任务。',
    'Completion 门禁 repair_count=1 是同一评估中的模型输出修复；实际评估 status=complete 且最终结束被接受，不记录为拦截。'
]
result=dict(schema_version=4,run=inp['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,
            ab_cd_wait_traces=traces,completion_interceptions=completion,requirement_checks=checks,
            model_usage=usages,summary=summary,limitations=limitations,environment_recovery=environment)
json.dump(result,open(inp['output_file'],'w'),ensure_ascii=False,indent=2,allow_nan=False)
print(json.dumps({'output_file':inp['output_file'],'attempts':len(attempts),'requirements':len(checks),'model_calls':len(usages),'summary':summary,'wait_counts':{t['stage']:len(t['waits']) for t in traces}},ensure_ascii=False))
