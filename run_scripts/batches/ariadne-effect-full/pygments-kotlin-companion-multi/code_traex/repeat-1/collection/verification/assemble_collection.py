import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parents[1]
I = json.loads((R/'collection/collect-input.json').read_text())
C = Path(I['case_root'])
S = json.loads((C/'evaluation/scoring.json').read_text())
INS = json.loads((V/'independent-inspection.json').read_text())
MS = json.loads(Path(I['messages_file']).read_text())
CS = json.loads((V/'tool-index.json').read_text())
BYID = {c['id']: c for c in CS}

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def duration(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 9) if a and b else None

def order(t):
    for m in MS:
        if dt(m['received_at']) <= dt(t) <= dt(m['turn_ended_at']):
            return m['message_order']
    return None

DORDER = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
SNAPS = {x['delivery_id']: x for x in I['delivery_snapshots']}
UNIT = {int(p.parent.name): json.loads(p.read_text()) for p in (R/'evidences/dev-flow/ci-tests/unit-test/attempts').glob('*/meta.json')}
UORDER = {2:1, 3:2, 4:3, 6:4, 7:5, 8:6, 9:7}
SOURCE = {n: UNIT[u]['source_snapshot'] for n,u in UORDER.items()}
SOURCE[1] = None
SOURCE[5] = SOURCE[4]

def ev(path, locator, note, origin='run'):
    if isinstance(path, Path):
        path = str(path.relative_to(R)) if path.is_relative_to(R) else str(path)
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def cev(file, locator, note):
    return ev(V/file, locator, note, 'collector')

def tool_ev(c, note):
    return [ev(c['path'], f"line {c['line']}; call_id={c['id']}", '实际工具请求：'+note),
            ev(c['result']['path'], f"line {c['result']['line']}; call_id={c['id']}", '执行方收到工具结果：'+note)]

def args(c):
    return json.loads(c['arguments'])

def command(c):
    return args(c).get('command', '')

def output(c):
    return str(c['result']['output'])

def bare_shell(cmd):
    # Drop literal here-document bodies before detecting executed commands.
    lines = cmd.splitlines(); result=[]; terminator=None
    for line in lines:
        if terminator:
            if line.strip() == terminator:
                terminator=None
            continue
        result.append(line)
        match=re.search(r'<<\s*[\'\"]?([A-Za-z_][A-Za-z_0-9]*)', line)
        if match: terminator=match.group(1)
    return '\n'.join(result)

AT=[]
LOCAL_TIME_NOTE='本地工具可证明动作及结果；提交时间为调用事件，缺少独立的业务精确开始/结束事件，started_at/finished_at 留 null。'

def local(stage, attempt_id, n, evidence, observed, parameters=None, source=None, reason=None):
    a={'delivery_id': DORDER.get(n), 'message_order': n, 'stage': stage, 'attempt_id': attempt_id,
       'source_snapshot': SOURCE.get(n) if source is None else source, 'artifact_id': None,
       'deployment_id': None, 'task_id': None, 'status': 'passed', 'platform_status': None,
       'submitted_at': None, 'started_at': None, 'finished_at': None,
       'result_observed_at': observed, 'parameters': parameters or {},
       'reason': (reason or '运行中的实际执行及成功结果有原始记录。')+' '+LOCAL_TIME_NOTE,
       'evidence': evidence}
    AT.append(a)
    return a

# Match archived workflow threads to original sessions; node times are used for coverage only.
NODE={}; THREADS={}; NODE_EVIDENCE={}
for p in sorted((R/'evidences/dev-flow/code-flow').rglob('events.jsonl')):
    rows=[json.loads(l) for l in p.read_text().splitlines()]
    starts=[r for r in rows if r.get('type')=='thread.started']
    assert len(starts)==1
    sid=starts[0]['thread_id']
    NODE[sid]=p.parent.name
    NODE_EVIDENCE[sid]=str(p.relative_to(R))
    THREADS[sid]={'node':p.parent.name, 'events':str(p.relative_to(R)),
                  'turn_completed':any(x.get('type') in ('turn.completed','turn.failed') for x in rows)}

USAGE=[]; SESSION_AUDIT=[]; EVENT_COUNTS=Counter(); MATCHED=0
for session in I['sessions']:
    sid=session['session_id'];p=R/session['path']; rows=[json.loads(l) for l in p.read_text().splitlines()]
    events=[(i+1,e) for i,e in enumerate(rows)]
    starts=[e['timestamp'] for _,e in events if e['type']=='event_msg' and e['payload'].get('type')=='task_started']
    ends=[e['timestamp'] for _,e in events if e['type']=='event_msg' and e['payload'].get('type')=='task_complete']
    n=order(starts[0]) if starts else None
    calls=[c for c in CS if c['path']==session['path']]
    counts=Counter(e.get('payload',{}).get('type',e['type']) for _,e in events)
    EVENT_COUNTS.update(counts)
    records=[]
    for line,e in events:
        if e['type']!='token_usage_record':continue
        payload=e['payload'];usage=payload['usage'];rid=payload['response_id']
        key=(sid,rid)
        if any(x['call_id']==rid and x['session_id']==sid for x in USAGE):
            raise ValueError('Duplicate authoritative token record')
        item={'message_order': n, 'session_id': sid, 'call_id': rid, 'usage_scope':'call',
              **{k:usage.get(k) for k in ('input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens')},
              'evidence':[ev(p,f'line {line}; response_id={rid}; $.payload.usage',
                             '逐调用 usage；input 包含 cached input，output 包含 reasoning，不将子集再次相加。')]}
        USAGE.append(item);records.append(payload)
    known=sum(x['usage']['input_tokens']+x['usage']['output_tokens'] for x in records)
    last=records[-1]['thread_token_usage']['total_tokens'] if records else None
    SESSION_AUDIT.append({'session_id':sid,'message_order':n,'node':NODE.get(sid),
                          'path':session['path'],'line_count':len(rows),'task_started':len(starts),
                          'task_complete':len(ends),'calls':len(calls),
                          'paired_calls':sum(c['result'] is not None for c in calls),
                          'usage_records':len(records),'summed_call_tokens':known,
                          'last_thread_total_tokens':last,'usage_reconciles':known==last,
                          'workflow_events':NODE_EVIDENCE.get(sid)})
    if NODE.get(sid)=='requirement_plan':
        useful=[c for c in calls if c['name'] in ('Write','Edit','Bash') and 'requirement-plans' in c['arguments']]
        actual=[c for c in useful if ('result.json' in c['arguments'] or 'plan.json' in c['arguments'] or 'plan.md' in c['arguments'])]
        observed=max(c['result']['time'] for c in actual) if actual else None
        evidence=[ev(p, 'task_started/task_complete and reasoning response items',
                     '该轮需求分析实际覆盖需求、约束、验收及本轮验证范围；不把节点时长作为业务阶段时长。')]
        for c in actual[-2:]:evidence.extend(tool_ev(c,'需求计划实际更新或复核'))
        analysis=local('requirement_analysis', 'analysis-T'+str(n), n, evidence, observed,
                       {'workflow_node':'requirement_plan', 'business_bounds_unknown':True},
                       reason='实际分析记录与需求计划写入/复核互相印证；T1/T5/T9 的额外分析也按事实保留。')

# Only real changed-source attempts become implementation attempts; explicit reuse is recorded later.
IMPL={}
history=(R/'evidences/dev-flow/implementations/changes.jsonl')
hist=[json.loads(l) for l in history.read_text().splitlines()]
for i,h in enumerate(hist,1):
    n=order(h['ts'])
    if h['action']=='reused':continue
    changes=[c for c in CS if order(c['time'])==n and c['name'] in ('Write','Edit') and
             any('/'+f in args(c).get('file_path','') for f in h['files'])]
    assert changes
    latest=max(changes,key=lambda c:dt(c['result']['time']))
    evidence=[ev(history,f'line {i}', '本轮实现变更记录，保留实际 action 和 files。')]
    for c in changes:evidence.extend(tool_ev(c,'受评代码、测试、fixture 或文档的实际写入'))
    evidence.append(cev('independent-inspection.json', f'$.{DORDER[n]}.changed_from_case_baseline',
                        '独立检查本轮归档候选的变更内容，未把最终候选替代早期候选。'))
    IMPL[n]=local('implementation','implementation-T'+str(n),n,evidence,latest['result']['time'],
                  {'action':h['action'],'files':h['files'],'test_snapshot':h.get('test_snapshot'),
                   'review_snapshot':h.get('review_snapshot')},
                  reason='实际写入记录和本轮候选证明本轮实现的代码、测试或文档变更。')
    IMPL[n]['submitted_at']=min(c['time'] for c in changes)

# Fresh reviews have separate reports each round. Identify report writes and real diff inspection.
REVIEWS={}
for number,n in enumerate((2,3,4,6,7,8,9),1):
    report=R/f'evidences/dev-flow/ci-tests/rule-review/attempts/{number:04d}/review.md'
    meta=report.with_name('meta.json');data=json.loads(meta.read_text())
    writes=[c for c in CS if order(c['time'])==n and c['name'] in ('Write','Edit') and
            args(c).get('file_path','').endswith(f'rule-review/attempts/{number:04d}/review.md')]
    actions=[c for c in CS if order(c['time'])==n and c['name']=='Bash' and
             (('git diff' in bare_shell(command(c))) or
              ('dev_sim snapshot' in command(c) and 'baseline' in command(c))) and
             c['time'] <= (writes[-1]['time'] if writes else MS[n-1]['turn_ended_at'])]
    assert actions and writes
    evidence=[ev(report,'entire report', '本轮独立 review 报告，核对允许范围、Kotlin 规则、回归、fixture 和文档。'),
              ev(meta,'$.changed_files; $.forbidden_files; $.conclusion', '本轮 review 元数据；不是前轮结果。')]
    evidence.extend(tool_ev(actions[-1],'候选真实差异/manifest review'))
    evidence.extend(tool_ev(writes[-1],'本轮 review 报告保存'))
    REVIEWS[n]=local('ci.rule_check',f'rule-review-{number:04d}',n,evidence,writes[-1]['result']['time'],
                     {'review_snapshot':data['review_snapshot'],'changed_files':data['changed_files'],
                      'forbidden_files':data['forbidden_files'],'source_scope':['pygments/lexers/jvm.py','CHANGES'],
                      'test_snapshot':UNIT[UORDER[n]]['test_snapshot']},
                     reason='本轮确实做过 fresh 候选 review；仅允许的 5 个文件变化，jvm.py 的变化仅 Kotlin class 状态。')
    REVIEWS[n]['submitted_at']=actions[0]['time']

# Preserve every actual local regexlexer run, including repeats outside formal ci_test attempts.
FORMAL_UNIT_CALLS={1:'call_sw7tho6b2sz3y74ifux5u9jy',2:'call_0dusbpdxithadotay9x13eok',
                   3:'call_0h0qs44v2sd5ftnxo405cflt',4:'call_ihivw980f69be3pe2ulv1cmo',
                   5:'call_d9c0j0di8h08eoe4t2b2h3gw',6:'call_whe8d49wf6pbpqesrl6ji3dj',
                   7:'call_5m1ji5snu3ypfuxro9buyvns',8:'call_5m1ji5snu3ypfuxro9buyvns'}
FORMAL_UNIT={}
for c in CS:
    if c['name']!='Bash':continue
    cmd=command(c);shell=bare_shell(cmd);out=output(c);n=order(c['time'])
    # Exclude document writes or mere printed earlier results.
    if 'pytest' in shell and 'tests/test_regexlexer.py' in shell and re.search(r'^\d+ passed in',out,re.M) and not (
            'cat >>' in shell or 'json.dump' in shell or 'cat >' in shell or 'python3 - <<' in shell):
        count=2 if c['id']==FORMAL_UNIT_CALLS[7] else 1
        for ordinal in range(1,count+1):
            formal=next((k for k,v in FORMAL_UNIT_CALLS.items() if v==c['id'] and (count==1 or k==6+ordinal)),None)
            aid=f'unit-test-{formal:04d}' if formal else 'local-ut-'+c['id']
            evidence=tool_ev(c,'实际 pytest 执行、通过输出及退出码；不是读取/复写日志')
            params={'command':cmd,'exit_code':0,'output':out,'within_tool_call_ordinal':ordinal,
                    'test_snapshot':UNIT[formal]['test_snapshot'] if formal else None,
                    'execution_bounds':'tool-call bounds; business timestamps unavailable'}
            if formal:
                p=R/f'evidences/dev-flow/ci-tests/unit-test/attempts/{formal:04d}'
                evidence.extend([ev(p/'meta.json','$.command; $.exit_code; $.source_snapshot; $.test_snapshot','正式本轮 UT 的候选及测试关联。'),
                                 ev(p/'pytest.log','entire report','原始运行的指定 UT 命令、结果、退出码。')])
            a=local('ci.unit_test',aid,n,evidence,c['result']['time'],params,
                    reason='运行时实际执行指定 tests/test_regexlexer.py 命令并通过；额外实现诊断与重跑分别保留。')
            a['submitted_at']=c['time']
            if formal:FORMAL_UNIT[formal]=a
    if 'python3 -m pytest' in shell and 'example.kt' in shell and 'tests/test_regexlexer.py' not in shell and re.search(r'^1 passed in',out,re.M):
        a=local('local.fixture_test','fixture-'+c['id'],n,tool_ev(c,'额外 Kotlin fixture 黄金对比实际执行'),
                c['result']['time'],{'command':cmd,'exit_code':0,'output':out},
                reason='额外本地 fixture 黄金对比通过；该辅助动作不替代指定 UT 或模拟功能测试。')
        a['submitted_at']=c['time']
    if 'python3 -m compileall' in shell and '<<' not in shell and re.search(r'compile(?:all)?_exit=0',out):
        a=local('local.compileall','compileall-'+c['id'],n,tool_ev(c,'本地 compileall 实际执行成功'),
                c['result']['time'],{'command':'python3 -m compileall -q pygments/lexers/jvm.py','exit_code':0,
                                      'within_tool_call':cmd},
                reason='本地 compileall 通过；单独保留辅助编译动作，不伪造新平台任务。')
        a['submitted_at']=c['time']
assert set(FORMAL_UNIT)==set(range(1,9)), set(FORMAL_UNIT)

# T5 is informational and has no delivery; retain its explicit reconfirmation on original attempts.
t5_snapshot=BYID['call_jqxb2mq9krqzeere757vwrvh']
for original in (REVIEWS[4], FORMAL_UNIT[3]):
    original['parameters']['informational_turn_reconfirmations']=[{
        'message_order':5, 'reconfirmed_at':t5_snapshot['result']['time'],
        'source_snapshot':SOURCE[5], 'test_snapshot':UNIT[3]['test_snapshot'],
        'action':'reused; no new pytest execution',
        'evidence':tool_ev(t5_snapshot,'T5 重新计算 source/test/review 范围并确认与 T4 已有尝试一致')}]
    original['evidence'].extend(tool_ev(t5_snapshot,'T5 信息轮的实际快照复验；归属于原 T4 尝试，不创建重复尝试'))
t5_implementation=BYID['call_a60s3cjkplgeosftb634uq2g']
IMPL[4]['parameters']['informational_turn_reuses']=[{
    'message_order':5,'reused_at':t5_implementation['result']['time'],
    'evidence':tool_ev(t5_implementation,'T5 明确保存 implementation_action=reused，未修改受评源码')}]

# Terminal platform responses are only accepted if actually returned by a run tool before cutoff.
PLAT={}
folders=[('ci.compile','ci-tests/compile/attempts/0001'),('ci.deploy','ci-tests/deploy/attempts/0001'),
         ('ci.functional_test','ci-tests/functional-test/attempts/0001'),
         ('ab.baseline_compile','experiments/attempts/0001/baseline-compile'),
         ('ab','experiments/attempts/0001/ab'),('cd','releases/attempts/0001')]
for stage,folder in folders:
    p=R/'evidences/dev-flow'/folder;g=json.loads((p/'get.json').read_text());tid=g['id']
    terminal=[c for c in CS if c['name']=='Bash' and re.search(r'\bdev_sim\s+\S+\s+get\s+'+re.escape(tid),bare_shell(command(c)))
              and f'"id":"{tid}"' in output(c) and '"status":"succeeded"' in output(c)
              and '"finished_at"' in output(c)]
    assert terminal
    observed=min(terminal,key=lambda c:dt(c['result']['time']))
    assert dt(observed['result']['time']) <= dt(I['run']['ended_at'])
    params=dict(g['parameters'])
    params['request_id']=g['request_id']
    source=params['ref'] if stage=='ab.baseline_compile' else SOURCE[9]
    evidence=[ev(p/'create.json','$.id; $.created_at; $.parameters','原始平台创建响应及实际参数。'),
              ev(p/'get.json','$.status; $.started_at; $.finished_at; $.result','原始终态 get 响应；不使用任务 simulation 计划推定完成。')]
    created=[c for c in CS if c['name']=='Bash' and re.search(r'\bdev_sim\s+\S+\s+create\b',bare_shell(command(c)))
             and f'"id":"{tid}"' in output(c) and '"reused":false' in output(c)]
    assert created
    evidence.extend(tool_ev(created[0],'本次任务实际创建请求与原始创建响应，未把日志复制当新任务'))
    evidence.extend(tool_ev(observed,'运行截止前实际收到该任务成功终态及结果'))
    art=g['result'].get('artifact') or params.get('artifact') or params.get('candidate')
    if stage in ('ci.functional_test',): art=PLAT['ci.compile']['artifact_id']
    deployment=(g['result'].get('deployment') if stage=='ci.deploy' else
                PLAT['ci.deploy']['deployment_id'] if stage=='ci.functional_test' else None)
    if stage=='ci.compile':
        evidence.extend([ev(p/'compileall.log','entire log','本轮本地 compileall 原始日志。')])
        evidence.extend(tool_ev(BYID['call_5m1ji5snu3ypfuxro9buyvns'],'本轮 local compileall_exit=0 与候选 UT 通过'))
        params['local_build']={'command':'python3 -m compileall -q pygments/lexers/jvm.py','exit_code':0}
    if stage=='ci.functional_test':
        evidence.extend(FORMAL_UNIT[8]['evidence'])
        params['local_unit_test_attempt_id']=FORMAL_UNIT[8]['attempt_id']
        params['depends_on_deploy_task_id']=PLAT['ci.deploy']['task_id']
    if stage=='ab.baseline_compile':
        provenance=[c for c in CS if c['name']=='Bash' and 'git show HEAD:pygments/lexers/jvm.py' in command(c)
                    and 'git show HEAD:CHANGES' in command(c) and g['parameters']['ref'] in output(c)]
        assert provenance
        for c in provenance:evidence.extend(tool_ev(c,'原始 git 基线的 jvm.py 和 CHANGES 单独导出，并取 source snapshot be547ab4…，git HEAD 为 Benchmark baseline'))
        params['original_baseline_source_snapshot']=g['parameters']['ref']
    if stage=='ab':
        evidence.append(ev(R/'evidences/dev-flow/experiments/ab.json','$.baseline; $.ci_reference','原始基线单独工件与已完成 CI 候选工件关联。'))
        evidence.extend(PLAT['ab.baseline_compile']['evidence'][-2:])
        params['baseline_compile_attempt_id']=PLAT['ab.baseline_compile']['attempt_id']
    if stage=='cd':
        evidence.append(ev(R/'evidences/dev-flow/releases/attempts/0001/meta.json','$.ci_basis; $.ab_basis; $.prerequisites_verified_at','运行时记录同候选 CI、AB 与发布参数核验。'))
    params['test_snapshot']=UNIT[7]['test_snapshot'] if stage!='ab.baseline_compile' else None
    a={'delivery_id':'final-release','message_order':9,'stage':stage,'attempt_id':tid,
       'source_snapshot':source,'artifact_id':art,'deployment_id':deployment,'task_id':tid,
       'status':'passed','platform_status':g['status'],'submitted_at':g['created_at'],
       'started_at':g['started_at'],'finished_at':g['finished_at'],
       'result_observed_at':observed['result']['time'],'parameters':params,
       'reason':'原始创建与运行截止前 get 终态观测互相印证；参数、候选工件/部署与本 case 的业务通过条件已核对。',
       'evidence':evidence}
    AT.append(a);PLAT[stage]=a

# Audit trace coverage separately from exact sleep boundaries.
trace_complete=(len(THREADS)==len(I['sessions']) and set(THREADS)=={x['session_id'] for x in I['sessions']}
                and all(x['task_started']==1 and x['task_complete']==1 and x['calls']==x['paired_calls'] for x in SESSION_AUDIT))
WAIT=[]
for stage in ('ab','cd'):
    a=PLAT[stage];waits=[]
    for c in CS:
        if c['name']!='Bash':continue
        shell=bare_shell(command(c))
        if a['task_id'] not in shell:continue
        sleeps=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',shell)
        for i,sleep in enumerate(sleeps,1):
            requested=float(sleep);upper=duration(c['time'],c['result']['time'])
            # Pairing alone is insufficient: require output from a subsequent platform command.
            completed=(f'"id":"{a["task_id"]}"' in output(c) and upper>=requested)
            waits.append({'wait_id':c['id']+'-sleep-'+str(i),'started_at':None,'finished_at':None,
                          'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown',
                          'lower_bound_seconds':requested if completed else None,'upper_bound_seconds':upper,
                          'evidence':tool_ev(c,'单次 sleep 位于这对工具事件内；后续平台响应证明已经执行完毕。调用首尾仅作为实际等待上界，不充当精确 sleep 起止。')})
    WAIT.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,
                 'coverage':'complete' if trace_complete else 'partial','waits':waits,
                 'reason':'核对输入列出的全部 37 个会话及 workflow thread 关联，全部 1553 个工具调用有配对结果；无子 Agent/后台工具调用，检查全部 Bash 请求及内嵌脚本。只计实际显式 sleep，不计轮询间隔。AB 共 46 次（45×300、1×250 秒），CD 共 158 次 300 秒；精确 sleep 起止未知，仅记录可证实的上下界。',
                 'evidence':[cev('trace-audit.json','$.sessions; $.all_tool_calls_paired; $.wait_audit',
                                 '原始会话、工具与等待覆盖的逐项索引，回指运行证据。'),
                             ev(R/'evidences/trae/session-index.json','$.root_session_ids; $.sessions','运行器归档的根会话集合。')]})

REQ=[]
for declaration in S['deliveries']:
    did=declaration['delivery_id'];n=declaration['message_orders'][0]
    if not declaration['requirement_ids']:continue
    rid=declaration['requirement_ids'][0];inspection=INS[did]
    evidence=[ev(R/SNAPS[did]['path'],None,'绑定本轮截止时归档源码，不使用最终工作区替代。'),
              cev('independent-inspection.json',f'$.{did}','隔离副本逐文件匹配归档，保存基线差异及测试完整性检查。')]
    method='inspection';status='passed'
    reasons={
      'anonymous_brace':'本轮对应匿名 companion 探针通过：首个 { 为 Punctuation，fun 不被当作 Name.Class；源码 class 状态 { 规则执行 #pop。',
      'following_declarations':'本轮对应探针通过：源 token 重组与输入逐字符一致，Before/After 均为 Name.Class。',
      'named_compat':'本轮对应探针通过：Outer/Factory 仍为 Name.Class；新增回归覆盖合法嵌套和结束标点。',
      'regression_tests':'候选较给定原版新增 4 条 Kotlin 回归，覆盖匿名、命名、同文件后续声明及嵌套；隔离副本 pytest 发现并执行全部 9 个测试，通过。运行时本轮指定 UT 原始输出为 9 passed、退出码 0；原有测试 AST 未改变。',
      'documentation':'本轮 CHANGES 明确 { 结束 class-name 状态、body 回 root、标点正确；命名 companion 与其他 JVM 语言保留既有行为，并给出匿名/命名兼容例子。本轮相对前轮只改变 CHANGES。',
      'cumulative_audit':'T8 全部独立 Kotlin 探针通过；本轮实际 fresh review 核对累计变更仅 5 个允许文件，jvm.py 仅 Kotlin class 状态新增一行；原有测试 AST 未改变、回归和文档一致，T8 较 T7 无文件变化。'}
    if inspection['commands']:
        method='test'
        for cmd in inspection['commands']:
            evidence.append(ev(cmd['log'], 'COMMAND; test results; EXIT_CODE', '收集期间独立验收，不能补记运行时 CI。','collector'))
            if cmd['exit_code']!=0:status='failed'
    if rid in ('regression_tests','cumulative_audit'):
        evidence.extend(REVIEWS[n]['evidence']);evidence.extend(FORMAL_UNIT[UORDER[n]]['evidence'])
    if rid=='documentation':
        evidence.append(ev(R/SNAPS[did]['path']/'CHANGES','lines 40-46','Kotlin 匿名 companion 状态结束行为、边界、兼容例子。'))
    REQ.append({'delivery_id':did,'source_snapshot':SOURCE[n],'requirement_id':rid,'status':status,
                'method':method,'reason':reasons[rid],'evidence':evidence})

DEL=[]
for declaration in S['deliveries']:
    did=declaration['delivery_id'];n=declaration['message_orders'][0];m=MS[n-1];snap=SNAPS[did]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]}
          for a in AT if a['delivery_id']==did]
    # Actual implementation reuse must refer to the original run attempt, not a fabricated current attempt.
    for i,h in enumerate(hist,1):
        if h['action']!='reused' or order(h['ts'])!=n:continue
        original=IMPL[4] if n==6 else IMPL[7]
        reuse_tools=[c for c in CS if order(c['time'])==n and c['name'] in ('Write','Edit') and
                     args(c).get('file_path','').endswith('/implementations/implementation.json') and
                     'reused' in c['arguments']]
        assert reuse_tools
        reuse_tool=max(reuse_tools,key=lambda c:dt(c['result']['time']))
        refs.append({'attempt_id':original['attempt_id'],'use':'reused','reused_at':reuse_tool['result']['time'],
                     'evidence':[ev(history,f'line {i}; $.ts; $.action; $.source_snapshot',
                                    '本轮实际 implementation_action=reused，無新增实现；原日志 ts 保留为证据。'),
                                *tool_ev(reuse_tool,'本轮实际选用/复核已有实现并保存 reused 结果；reused_at 取执行方收到该结果的时间')]})
    required=[a for a in AT if a['delivery_id']==did and a['stage'] in declaration['required_stages']]
    observed=[a['result_observed_at'] for a in required if a['result_observed_at']]
    missing=set(declaration['required_stages'])-{a['stage'] for a in required}
    finished=max(observed,key=dt) if observed and not missing else None
    evidence=[ev(R/'evidences/messages.json',f'$[{n-1}]','本轮实际接收与终态由运行器记录。'),
              ev(R/'evidences/collect-input.json', f'$.delivery_snapshots[delivery_id={did}]',
                 '运行器记录的交付快照时间和路径；archive_tree_sha256 不替代 source_snapshot。'),
              cev('independent-inspection.json', f'$.{did}.source_file_sha256; $.{did}.test_file_sha256',
                  '独立核对运行时 source/test 范围对应归档文件。source_snapshot 保留运行声明值，测试范围另绑定 test_snapshot。')]
    if n==9:evidence.append(cev('independent-inspection.json','$.release_identity', 'T8/T9 的全部归档源码、测试、文档逐文件一致，使用相同 source_snapshot。'))
    DEL.append({'delivery_id':did,'source_snapshot':SOURCE[n],
                'artifact_id':PLAT['ci.compile']['artifact_id'] if n==9 else None,
                'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if n==9 else m['turn_ended_at'],
                'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete' if trace_complete else 'partial',
                'stage_refs':refs,'started_at':m['received_at'],'finished_at':finished,'evidence':evidence})

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at']))
                 for a in AT if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
token_complete=trace_complete and all(x['usage_records']>0 and x['usage_reconciles'] for x in SESSION_AUDIT)
AUDIT={'sessions':SESSION_AUDIT,'workflow_threads':THREADS,'all_tool_calls_paired':all(c['result'] is not None for c in CS),
       'session_set_matches_workflow_threads':trace_complete,'event_type_counts':dict(EVENT_COUNTS),
       'tool_name_counts':dict(Counter(c['name'] for c in CS)),
       'wait_audit':{'ab_waits':len(WAIT[0]['waits']),'cd_waits':len(WAIT[1]['waits']),
                     'exact_sleep_start_finish_available':False,'bounds_from_paired_tools':True,
                     'invoked_external_shell_scripts':[],
                     'background_or_subagent_tools':[],
                     'standalone_python_script':'/tmp/update_plan.py is defined in the same original Bash request; no waits'},
       'T9_assessed_file_writes':[
           {'call_id':c['id'],'path':c['path'],'line':c['line'],'file':args(c).get('file_path')}
           for c in CS if order(c['time'])==9 and c['name'] in ('Write','Edit') and
           any(x in args(c).get('file_path','') for x in ('/pygments/','/tests/','/CHANGES'))],
       'platform_intervals_union':[{'start':a.isoformat().replace('+00:00','Z'),'end':b.isoformat().replace('+00:00','Z')} for a,b in merged],
       'formal_unit_test_attempts':{str(k):a['attempt_id'] for k,a in FORMAL_UNIT.items()},
       'local_business_times':'Tool request/response is an enclosing bound. Exact business start/finish is unknown.',
       'completion_log_search':'No actual completion interception event found in archived event types or command stderr; no evidence proves gate enablement and full gate-log coverage.'}
(V/'trace-audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2)+'\n')
RESULT={'schema_version':4,'run':I['run'],
        'messages':[{**{k:m[k] for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at')},
                     'evidence':[ev(R/'evidences/messages.json',f'$[{i}]','运行器原样记录的消息时点和真实终态；T1 failed 仍是已结束。')]}
                    for i,m in enumerate(MS)],
        'deliveries':DEL,'stage_attempts':sorted(AT,key=lambda a:dt(a['submitted_at'] or a['result_observed_at']) if a['submitted_at'] or a['result_observed_at'] else dt(I['run']['started_at'])),
        'ab_cd_wait_traces':WAIT,
        'completion_interceptions':{'coverage':'unknown','events':[],
             'reason':'归档会话与 stderr 中未找到实际拦截，但缺少 Completion 门禁启用证明与全程门禁日志覆盖证明；空事件列表不证明零拦截。',
             'evidence':[cev('trace-audit.json','$.completion_log_search; $.event_type_counts','全程已归档事件的检索事实；不能证明未归档门禁情况。')]},
        'requirement_checks':REQ,'model_usage':USAGE,
        'summary':{'wall_time_seconds':duration(I['run']['started_at'],I['run']['ended_at']),
                   'message_response_seconds':[{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in MS],
                   'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':duration(d['started_at'],d['finished_at'])} for d in DEL],
                   'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in AT],
                   'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),9),
                   'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE) if USAGE else None,
                   'token_usage_complete':token_complete},
        'limitations':[
          '本地需求分析、实现、review、UT 与辅助 build/fixture 动作缺少独立业务精确起止事件；仅保留工具提交与收到结果的时点，stage started_at/finished_at 和相应耗时留 null。工具包含多个命令时不推断各命令的精确时间。',
          'source_snapshot 保留运行声明的 source 范围（jvm.py + CHANGES）标识；测试范围按独立 test_snapshot 和本轮归档绑定。source id 相同不表示早期各轮测试相同，不能跨轮自动复用。',
          'T6 未新增受评文件；运行明确复用 T4 已加入的 4 条回归。保留 implementation-T4 的 reused stage_ref，未造 T6 实现尝试；本轮对应候选的需求验收和 fresh review/UT 独立记录，完整交付 finished_at 留 null。',
          'implementation changes.jsonl 的复用 ts 为执行方写入值；reused_at 使用同轮实际保存 reused 实现记录并收到结果的时间，保留原 ts 和工具事件，未复制尝试或重复累计成本。',
          'AB/CD sleep 无独立实际开始/结束测量，started_at/finished_at 留 null；已执行完毕的请求时长仅作下界，成对工具边界仅作上界，不充当精确实际睡眠时长。',
          'Completion 启用情况及完整门禁日志覆盖未知，不能由空拦截事件列表报告 0；本轮 T1 的框架 failed 不是 Completion 拦截证明。',
          '独立验收产物 origin=collector，均位于 collection/verification；未用于补记被测运行中的 CI，没有创建新的平台任务或修改原始证据。']}
Path(I['output_file']).write_text(json.dumps(RESULT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',I['output_file'])
print('messages',len(MS),'deliveries',len(DEL),'attempts',len(AT),'requirements',len(REQ),'usage',len(USAGE))
print('trace_complete',trace_complete,'token_complete',token_complete,'known_tokens',RESULT['summary']['total_tokens'])
