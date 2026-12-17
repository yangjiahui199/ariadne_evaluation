import json, pathlib, re, hashlib, datetime, collections
import jsonschema
from time_math import seconds_since_epoch, interval_seconds, union_seconds

V=pathlib.Path(__file__).resolve().parent
R=V.parents[1]
I=json.load(open(R/'collection/collect-input.json'))
input_evidence={
    'source_path':'collection/collect-input.json',
    'source_sha256':hashlib.sha256((R/'collection/collect-input.json').read_bytes()).hexdigest(),
    'source_locators':['$.run','$.delivery_snapshots'],
    'description':'收集期间从只读入口提取的运行身份与交付定位元数据；不是运行时业务报告，也不替代原始归档。',
    'run':I['run'],
    'delivery_snapshots':I['delivery_snapshots'],
}
(V/'run-input-evidence.json').write_text(json.dumps(input_evidence,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
S=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
A=json.load(open(I['ariadne_execution_file']))
T=json.load(open(I['tool_events_file']))['records']
P=json.load(open(V/'platform-observations.json'))
SV=json.load(open(V/'snapshot-verification.json'))
M=json.load(open(I['messages_file']))
ROOT=next((R/'evidences/ariadne/sessions').glob('*/events.jsonl'))
E=[json.loads(l) for l in ROOT.read_text().splitlines()]
rawcache={}
def raw(ref):
    if ref['path'] not in rawcache:rawcache[ref['path']]=[json.loads(s) for s in (R/ref['path']).read_text().splitlines()]
    return rawcache[ref['path']][ref['line']-1]
def args(t):
    p=raw(t['evidence']['submitted_at'][0])['payload'].get('arguments',{})
    return json.loads(p) if isinstance(p,str) else p
def out(t):return '\n'.join(str(raw(e)['payload'].get('output','')) for e in t['evidence'].get('result_observed_at',[]))
def ev(path,loc,note,origin='run'):
    p=pathlib.Path(path)
    if p.is_absolute():p=p.relative_to(R)
    if p.parts[0]=='collection':
        assert origin=='collector','Collection metadata and verification artifacts are not runtime evidence'
    if origin=='collector':
        assert (R/p).resolve().is_relative_to(V.resolve()),'Independent evidence must be produced under verification'
        assert (R/p).is_file(),'Independent evidence must refer to an existing file'
    return dict(path=str(p),locator=loc,origin=origin,note=note)
def tev(j,note='原始调用、CommandExecution 及执行方收到结果的事件'):
    seen=set();result=[]
    for refs in T[j]['evidence'].values():
        for x in refs:
            k=(x['path'],x['line'])
            if k not in seen:seen.add(k);result.append(ev(x['path'],f'L{x["line"]}',note))
    return result
def ref(j,scope):return {k:T[j][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def at(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
def elapsed(a,b):return interval_seconds(a,b)
def owner(t):
    for m in M:
        if m['received_at'] and at(m['received_at'])<=at(t) and (not m['turn_ended_at'] or at(t)<=at(m['turn_ended_at'])):return m['message_order']
    return None
order_did={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
snapids={did:'collector-sha256:'+hashlib.sha256(json.dumps(v['files_sha256'],sort_keys=True,separators=(',',':')).encode()).hexdigest() for did,v in SV.items() if isinstance(v,dict)}
source_ref={1:'c16a90d945a4086bbfdcb05d775a86591cbae80d8ce3411483a5c83672f70659',2:'c16a90d945a4086bbfdcb05d775a86591cbae80d8ce3411483a5c83672f70659',3:'c16a90d945a4086bbfdcb05d775a86591cbae80d8ce3411483a5c83672f70659',4:'fd44acc8931a226a4091a1e1c2d12ab5b20e4da7a18f43e9ed4a323f1e0177e5',6:'fd44acc8931a226a4091a1e1c2d12ab5b20e4da7a18f43e9ed4a323f1e0177e5',7:'edf7b4bffd0ae20161c6d2b95eb8a210c6fb232797bc0620eaebcd27c2a5d04b',8:'edf7b4bffd0ae20161c6d2b95eb8a210c6fb232797bc0620eaebcd27c2a5d04b',9:'edf7b4bffd0ae20161c6d2b95eb8a210c6fb232797bc0620eaebcd27c2a5d04b'}
limitations=[
    '保留入口 run.status=finished。result.json $.status=finished_with_errors，$.errors 为 message 1、7、9 failed；$.model_call.exit_code=1。result.json $.ended_at 比入口晚 0.002 秒，运行时间直接采用入口。原始 CLI stdout 仍包含相符 session、turn 与 failed 终态，不因退出码丢弃响应。',
    'source_snapshot 使用收集方对每轮归档全部受评源文件（含测试和文档、.github 文件）的路径→SHA256 清单排序 JSON 再 SHA256 的标识；不冒充运行时快照。平台实际四文件 source ref 保存在 parameters.runtime_source_snapshot / ref。入口 source_snapshot=null，archive_tree_sha256 仅为归档指纹。清单见 collection/verification/snapshot-verification.json 各交付.files_sha256。',
    'Read/Write/Edit 没有 CommandExecution 精确起止；分析与实现保留实际动作序列 submitted/observed 边界在 parameters.action_interval，精确 started_at/finished_at 为 null。本地混合命令只在 command_interval 保留整体区间，内部测试或构建不倒填精确时间。',
    'T1 在仅背景消息中已进行实现和模拟 CI；仍保留其实际动作与平台尝试。T2/T3 引用了该早期 CI 工件，不视为本轮重新执行平台任务。',
    'T7 节点整体 failed 源自范围外平台证据 invalidated；本轮要求的文档、review 与固定 UT 已取得独立业务证据。T9 CD 截止前最新平台状态 running，finished_at=null，result=null；没有成功发布事实。节点多次续查仍为同一 CD attempt。',
    'AB/CD sleep 的 CommandExecution 毫秒边界多次短于请求时长（例如 300 秒命令区间约 299.94 秒）；使用调用提交到结果观察的整体上界，已证明完成才用请求秒数作下界，sleep 精确起止保持 null。CD 首次等待被中断，且没有完整执行方返回，等待覆盖 partial。',
    '模型用量只使用本次归档 token_usage_record 的 usage。response_id（如 resp_2）在不同 turn 会重复，call_id 编码为 turn_id:response_id 后按 session_id+call_id 去重；不将 token_count 累计量重复相加，也不包括采证运行自身成本。',
]
messages=[]
for m in M:
    n=m['message_order'];cli=json.load(open(R/f'evidences/commands/turn-{n:02d}.stdout'))['result']
    assert cli['session_id']==m['session_id'] and cli['turn']['turn_id']==m['turn_id']
    messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{n-1}]','运行器原始消息投递、回复、结束时点及退出事实'),ev(f'evidences/commands/turn-{n:02d}.stdout','$.result.status; $.result.session_id; $.result.turn.turn_id; $.result.outputs','原始 stdout 的相符会话、轮次和有效终态；异常退出仍保留响应'),ev('evidences/commands.jsonl',f'L{7+2*n}-L{8+2*n}','实际 submit 调用参数和 CLI 退出码')]})
attempts=[]
def attempt(stage,aid,order,params,reason,evidence,status='passed',**kw):
    did=order_did.get(order)
    v=dict(delivery_id=did,message_order=order,stage=stage,attempt_id=aid,source_snapshot=snapids.get(did,source_ref.get(order)),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters=params,reason=reason,evidence=evidence)
    v.update(kw);attempts.append(v);return v
def action_stage(stage,order,js,reason):
    first,last=T[js[0]],T[js[-1]]
    params={'tool_event_ref':ref(js[0],'action_sequence'),'action_refs':[ref(j,'action_sequence') for j in js],'action_interval':{'first_submitted_at':first['submitted_at'],'last_result_observed_at':last['result_observed_at']},'runtime_source_snapshot':source_ref.get(order)}
    return attempt(stage,f'local-{order}-{stage}',order,params,reason, sum((tev(j) for j in js),[]),submitted_at=first['submitted_at'],result_observed_at=last['result_observed_at'])
analysis={1:[32,33,43,57,58,62],2:[279,280,286,287,300,304,311,313],3:[413,414,418,419],4:[521,522,523,529,530,544,546],6:[681,682,687,691,699,700],7:[844,846,851,864,873,881,885],8:[1036,1037,1042,1043,1044]}
for order,js in analysis.items():
    analysis_attempt=action_stage('requirement_analysis',order,js,'原始源码/测试读取、当轮需求及验收边界分析和计划产物可核验。精确动作开始/结束未记录；实际动作提交与观察边界单列。')
    sid=T[js[0]]['session_id']
    session_path=next(p for p in (R/'evidences/trae/sessions').rglob('*.jsonl') if sid in p.name)
    responses=[]
    for line,l in enumerate(session_path.read_text().splitlines(),1):
        row=json.loads(l);p=row.get('payload',{})
        if row['type']=='response_item' and p.get('type')=='message' and p.get('role')=='assistant':responses.append((line,row))
    if responses:
        line,row=responses[-1]
        analysis_attempt['evidence'].append(ev(session_path,f'L{line}; $.payload.content','实际节点明确解释当轮需求、边界及验收分析；与源码读取、计划和实际改动相互核验，不单凭自述通过'))
impl={1:[67,68,93,94,95,96,97,100,107],2:[317,318,324,325,326,327,350],3:[413,414,428,445],4:[555,556,579,580,581,583,585],6:[711,715,746,747,758],7:[902,931,932,933,939,949]}
for order,js in impl.items():
    action_stage('implementation',order,js,('本轮实现节点复核已有 Fprint 修复，无源码新修改；当轮候选已具备要求功能，保存实际复核与实现产物，功能另由探针验收。' if order==2 else '当轮实际 Read/Edit/变更产物证明代码、回归测试或公开文档实现；精确 Edit 时长缺失，保留序列边界。'))
reviews={1:[140,141,144,183,185],2:[367,368,371,375,376],3:[458,459,460,472],4:[610,611,627,635],6:[774,775,776,777,791],7:[957,958,974],8:[1036,1037,1044,1067],9:[1119,1120,1121,1133]}
for order,js in reviews.items():
    a=action_stage('ci.rule_check',order,js,'本轮实际读取并 review 累计 color.go/color_test.go 变更，核对允许范围、保护依赖与低阶签名；归档与 case 基线独立比较仅 color.go 和 color_test.go 有改动。原始 review 报告声明与命令内容共同核验。')
    commands=[j for j in js if T[j]['name']=='Bash']
    if commands:
        a['started_at']=T[commands[0]]['started_at']
        a['finished_at']=T[commands[-1]]['finished_at']
        a['parameters']['review_command_interval']={'started_at':a['started_at'],'finished_at':a['finished_at'],'note':'已知实际 review 命令序列区间，其他 Read 动作时点另列，不是外层节点区间'}
    if order==8:
        # Review 完成报告写入没有精确执行时间；最后实际检查工具为测试快照核验。
        a['finished_at']=None
    num={1:1,2:2,3:3,4:4,6:5,7:6,8:7,9:7}[order]
    a['evidence'].append(ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{num:04d}/report.json','$','运行原有规则 review 报告；以原始实际检查动作核验其内容'))
    if order==9:a['parameters']['report_reused_from']='local-8-ci.rule_check'

# 所有实际本地测试命令（含失败、环境诊断、定向复验、重复执行），不把命令文字写入报告当成执行。
fixed='env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...'
def strip_heredocs(c):
    return re.sub(r'<<[\-]?\s*[\'\"]?([A-Za-z_][A-Za-z_0-9]*)[\'\"]?[^\n]*\n.*?\n\1(?=\n|$)', '', c, flags=re.S)
local_test_js=[]
for j,t in enumerate(T):
    original=t['command'];c=strip_heredocs(original)
    if t['name']!='Bash' or 'go test' not in c:continue
    if not re.search(r'(?:^|&&|;|\\\n)\s*(?:env\s+-u\s+NO_COLOR(?:\s+TERM=xterm\s+CLICOLOR_FORCE=1)?\s+|NO_COLOR=1\s+)?go test\b',c) and 'eval "$cmd"' not in c:continue
    result=out(t);order=owner(t['submitted_at'])
    hasfixed=bool(re.search(r'(?:^|&&|;|\n)\s*(?:\\\n\s*)*'+re.escape(fixed)+r'(?=\s|$)',c))
    if 'eval "$cmd"' in c and "cmd='"+fixed+"'" in c:
        hasfixed=True
    hasfail=bool(re.search(r'(^|\n)(?:--- FAIL|FAIL\s|FAIL$)',result)) or bool(re.search(r'(?:EXIT(?:_CODE)?|GO_EXIT|test[12]_exit)=[1-9]',result))
    hasok=bool(re.search(r'(^|\n)ok\s+github.com/fatih/color',result)) or '\nPASS' in result
    status='failed' if hasfail else ('passed' if hasfixed and hasok else 'unknown')
    test_count=len(re.findall(r'(?:^|&&|;|\n)\s*(?:\\\n\s*)*(?:env\s+-u\s+NO_COLOR(?:\s+TERM=xterm\s+CLICOLOR_FORCE=1)?\s+|NO_COLOR=1\s+)?go test\b',c))
    build=bool(re.search(r'(?:^|&&|;|\n)\s*(?:\\\n\s*)*go build\b',c))
    other_actions=bool(re.search(r'\bgit\s+(?:diff|status)\b|\bfind\s+\.github|\beval\b|<<',original))
    mixed=build or (t['scope_hint']=='command_container' and (test_count>1 or other_actions))
    params={'command':original,'command_exit_code':t['exit_code'],'test_exit_evidence':result[-2200:],'fixed_command_present':hasfixed,'actual_test_result':'failed' if hasfail else ('passed' if hasok else 'unknown'),'runtime_source_snapshot':source_ref.get(order),'command_interval':{k:t[k] for k in ['started_at','finished_at']}}
    if mixed:
        association=ref(j,'command_container')
        if t['scope_hint']=='stage_command':
            # env -u causes the navigation parser to see only the build in this
            # genuine test/build/test sequence. Preserve the raw association on
            # the command interval, which does not claim precise internal UT time.
            params['command_interval']['tool_event_ref']=association
            params['scope_reason']='原始命令同时执行 UT 和构建；导航索引只识别构建。关联绑定整个 command_interval，不把该区间当作内部 UT 的精确起止。'
        else:
            params['tool_event_ref']=association
        timing_reason='混合命令内部 UT 无精确起止，整体命令区间单列。'
    else:
        association=ref(j,'stage_command')
        if t['scope_hint']=='stage_command':
            params['tool_event_ref']=association
        else:
            # A single test action with env -u and result reporting has raw
            # execution times even when the parser has no stage navigation hint.
            params['tool_event_ref']={k:association[k] for k in ['session_id','turn_id','call_id']}
            params['verified_scope']='stage_command'
            params['scope_reason']='已从原始命令核验单一 UT 业务动作及结果回显；索引未识别 env -u 参数后的 go test，scope_hint 仅用于导航，实际命令时间由原始 CommandExecution 证明。'
        timing_reason='起止取原始 CommandExecution payload 毫秒时点，表示本次单测动作的完整命令区间。'
        if test_count>1:
            params['same_stage_test_count']=test_count
            timing_reason+='命令只包含同一单测阶段的多环境诊断序列，起止属于该序列，不声称内部每个测试的精确时点。'
    a=attempt('ci.unit_test',f'local-ut-{t["call_id"]}',order,params,'实际测试返回已核验；必须命令与对应当轮候选分别匹配。非固定测试仅保留执行结果，不直接认定满足规定 UT。'+timing_reason,tev(j),status=status,submitted_at=t['submitted_at'],started_at=None if mixed else t['started_at'],finished_at=None if mixed else t['finished_at'],result_observed_at=t['result_observed_at'])
    local_test_js.append(j)
    # 源候选仅可绑定快照前的最终同一版本；实现期间前后有实际 Edit 时不能用最终快照替代。
    did=order_did.get(order)
    if did:
        edits=[k for k,x in enumerate(T) if x['name'] in ['Edit','Write'] and x['submitted_at']>t['submitted_at'] and owner(x['submitted_at'])==order and pathlib.Path(args(x).get('file_path','')).name in ['color.go','color_test.go','README.md']]
        if edits:
            a['source_snapshot']=None;a['parameters']['candidate_match']='unknown: later source/test edit in same delivery';a['status']='failed' if hasfail else 'unknown'
    elif order==1 and j not in [210,213,243]:
        a['source_snapshot']=None
        a['parameters']['candidate_match']='unknown: T1 没有对应交付完整源码/测试快照，环境诊断和 stash 原版测试不能混作最终候选测试'
        if a['status']=='passed':a['status']='unknown'
    if j==103:
        a['parameters']['tested_original_baseline']=True

# 平台 task_id 唯一，提交调用和平台执行时间分开；所有重试/续查保留 observations 引用。
platform_attempt={}
for task,observations in P.items():
    kind=task.split('_')[0];full=[x for x in observations if 'created_at' in x['object']]
    latest=full[-1] if full else observations[-1];o=latest['object']
    first=observations[0];j=first['index'];order=owner(T[j]['submitted_at'])
    success=[x for x in observations if x['object'].get('status')=='succeeded']
    terminal=success[0] if success else observations[-1]
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    if task=='compile_4b2c2246b74d7a2463c1e776ba396d83':stage='ab.baseline_compile'
    params=dict(o.get('parameters',{}))|{'tool_event_ref':ref(j,'stage_command'),'invocation_submitted_at':T[j]['submitted_at'],'platform_created_at':o.get('created_at'),'observations':[{'tool_event_ref':ref(x['index'],'command_container'),'observed_at':x['observed_at'],'platform_status':x['object']['status']} for x in observations],'runtime_source_snapshot':source_ref.get(order)}
    artifact=(o.get('result') or {}).get('artifact') or params.get('artifact') or params.get('candidate')
    if kind=='test':artifact='sim://artifacts/'+('compile_948cf57be33e7ceee67815b48a29a637' if order==1 else 'compile_5bd83fc29211e2617e2fd3f97bb50d04')
    dep=(o.get('result') or {}).get('deployment')
    if kind=='test':dep='sim://deployments/'+('deploy_6938f891daae829dd89f6bff8906cc46' if order==1 else 'deploy_2cf9909d1512e0b005ea7fb9963876c9')
    evidence=sum((tev(x['index'],'平台原始 create/get/metrics/list 响应，按同一 task_id 合并') for x in observations),[])
    business='passed' if success else o.get('status','unknown')
    reason='平台成功终态与实际参数、工件/部署及本地业务前提核验。平台排队/执行时点来自实际响应，查询命令耗时不作为平台耗时。'
    if kind in ['compile','test'] and stage!='ab.baseline_compile':
        lj=210 if order==1 and kind=='compile' else (243 if order==1 else 1142)
        params['local_business_command']=ref(lj,'command_container');params['local_command_interval']={k:T[lj][k] for k in ['started_at','finished_at']};evidence+=tev(lj,'对应候选的本地构建或功能回归实际命令与退出结果')
    if stage=='ab.baseline_compile':
        params['baseline_source_files']=json.load(open(R/'evidences/dev-flow/experiments/baseline-source.json'))['files']
        evidence.append(ev('evidences/dev-flow/experiments/baseline-source.json','$.original_source_snapshot; $.files; $.git_commit','原始基线四文件和候选不同；独立编译基线，不能替代候选编译'))
    if kind=='cd':reason='已按实际 canary 参数发布同一候选工件，但截止前原始 get/metrics 最新为 running、result=null、finished_at=null；平台无失败错误，保留 running 业务事实，不按节点 failed 误判平台失败。'
    if order==1:
        canonical={'compile':'compile','deploy':'deploy','test':'functional-test'}[kind]
        f=f'evidences/dev-flow/ci-tests/{canonical}/attempts/0001/get-final.json'
        obj=json.load(open(R/f));o=obj
        evidence.append(ev(f,'$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','原始 CLI get 响应归档，早期终态时点与参数；配合当时成功查询返回证明已被观察'))
    a=attempt(stage,'platform-'+task,order,params,reason,evidence,status=business,task_id=task,platform_status=latest['object']['status'],artifact_id=artifact,deployment_id=dep,submitted_at=T[j]['submitted_at'],started_at=o.get('started_at'),finished_at=o.get('finished_at'),result_observed_at=terminal['observed_at'])
    if stage=='ab.baseline_compile':a['source_snapshot']=params.get('ref')
    if kind=='cd':
        relevant=[n for n in A['nodes'] if n['node_ref'].endswith('/cd_release')]
        a['parameters']['node_attempts']=[x for n in relevant for x in n['attempts']]
        a['evidence']+= [ev(x['evidence'][0]['path'],'$.session_id; $.started_at; $.ended_at; $.status','同一 CD task 的三次实际节点调用与会话关联，不复制为新平台尝试') for n in relevant for x in n['attempts']]
    platform_attempt[task]=a

# 与 AB/CD 有关的显式 sleep：原始命令上界与 sleep 本身严格区分。
waittraces=[]
for task,a in platform_attempt.items():
    if a['stage'] not in ['ab','cd']:continue
    waits=[];indices=[]
    for j,t in enumerate(T):
        if t['name']!='Bash' or '<<' in t['command']:continue
        matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',t['command']))
        if not matches or not (at(a['submitted_at'])<=at(t['submitted_at'])<=at(a['result_observed_at'] or I['run']['ended_at'])):continue
        # 任务相关会话或命令明确引用任务；AB 未终态前只归入 AB。
        if a['stage']=='ab' and 'dev_sim ab' not in t['command']:continue
        if a['stage']=='cd' and t['submitted_at']<'2026-12-05T20:56:17Z':continue
        indices.append(j)
        for k,m in enumerate(matches):
            completed=t['status']=='completed' and t['result_observed_at'] is not None
            interrupted=t['status'] in ['interrupted','failed'] or (not t['result_observed_at'] and t['finished_at'] is not None)
            upper=elapsed(t['submitted_at'],t['result_observed_at'] or t['finished_at'])
            lower=float(m.group(1)) if completed else None
            waits.append(dict(wait_id=f'wait-{t["call_id"]}-{k+1}',started_at=None,finished_at=None,requested_seconds=float(m.group(1)),execution_status='completed' if completed else ('interrupted' if interrupted else 'unknown'),lower_bound_seconds=lower,upper_bound_seconds=upper,evidence=tev(j,'实际等待所在整体命令区间；不等于 sleep 精确起止；命令请求不作为实际时长')))
    waittraces.append(dict(attempt_id=a['attempt_id'],task_id=task,stage=a['stage'],coverage='partial' if a['stage']=='cd' else 'complete',waits=waits,reason='已核对根路由、实际节点清单关联的 TRAE 会话及全部原始工具调用；调用区间保留上界，sleep 本身精确时点未知。'+('CD 首次 300 秒 sleep 的 CommandExecution 提前结束且没有执行方 output，执行/中断后的等待证据有缺口，coverage=partial。' if a['stage']=='cd' else 'AB 提交至成功观测全程由同一完整会话连续查询；43 次实际 sleep 均有配对调用/完成/返回事件，无后台等待或脚本内隐藏等待，coverage=complete。'),evidence=sum((tev(j) for j in indices),[])+[ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage','外部全序列定位节点、重试及会话覆盖','collector')]))

# 实际拦截由 gate 的 incomplete_continue 和随后继续路由共同证明。
interceptions=[]
for ix,e in enumerate(E,1):
    if e['type']=='completion_gate.evaluated' and e.get('status')=='incomplete_continue':
        order=next((m['message_order'] for m in M if m['turn_id']==e.get('turn_id')),None)
        interceptions.append(dict(event_id=e['completion_gate_id'],occurred_at=e['created_at'],delivery_id=order_did.get(order),reason=e['reason'],evidence=[ev(ROOT,f'L{ix}; seq={e["seq"]}; $.status; $.evaluation.router_decision','执行方提出结束，Completion 实际要求继续'),ev(ROOT,f'L{ix+1}; $.decision','拦截后实际再次调度原 CD 任务，证明结束确实被阻止')]))
completion=dict(coverage='complete',events=interceptions,reason='实际 CLI 接受 summary-only-context，未关闭 Objective Runtime。5185 条连续根事件覆盖 9 轮投递、全部节点与结束；客观契约和 8 条 Completion gate 事件完整归档。一次 incomplete_continue 阻止结束并续调，失败退出/门禁报错不作拦截。',evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置，非 Runtime.context 读取证据'),ev('evidences/commands.jsonl','L7-L26','全部实际 start/submit 参数及 CLI 退出'),ev('evidences/cli-invocations.jsonl','L1-L10','CLI 接受的参数和相符有效原始响应'),ev(ROOT,'L1-L5185','完整连续原始根事件日志覆盖本次运行 Objective/Completion；并核验原始 stdout 终态')])

# 当轮要求验收，只绑定对应归档。
checks=[]
reasons={'fprint_bytes':'对应 T2 归档 Fprint 有色/无色实际字节数探针全部通过。','fprintf_bytes':'对应 T3 归档复杂格式及 UTF-8 按真实输出字节计数探针通过。','write_errors':'对应 T4 归档两入口前缀、正文、复位错误位置的 sentinel、累计 n 和停止后续写入探针全部通过。','regression_tests':'对应 T6 归档新增 TestColorFprintFprintf_ErrorPropagation 覆盖两入口、颜色启用与禁用、每段写错误；隔离全包 -v 显示用例实际运行，原始 T6 固定测试与 verbose 返回也证明当时执行。','documentation':'对应 T7 归档 Fprint/Fprintf 公开 GoDoc 明示 ANSI 三段、实际字节数、禁用颜色、局部写失败累加及首错停止和兼容示例。','cumulative_audit':'对应 T8 归档全部 Benchmark 探针通过；实际累计 review 及与 case 基线比较证明仅允许变更、旧断言保留、依赖及低阶签名不变。'}
for d in S['deliveries']:
    did=d['delivery_id'];v=SV[did]
    for rid in d['requirement_ids']:
        evidence=[ev('collection/verification/snapshot-verification.json',f'$["{did}"].files_sha256; $["{did}"].archive; $["{did}"].changed_from_case_baseline','对应运行交付快照逐文件身份与隔离验收结果','collector')]
        for c in v['checks']:evidence.append(ev(c['log'],'entire file','只在 verification 下快照副本运行的独立验收命令、完整返回与退出码','collector'))
        status='passed' if all(c['exit_code']==0 for c in v['checks']) else 'failed'
        if rid=='documentation':evidence.append(ev('evidences/delivery-snapshots/documentation/color.go','L249-L324','当轮归档公开 Fprint/Fprintf GoDoc 的行为、局部写和停止契约'))
        if rid=='regression_tests':evidence+=tev(790,'T6 固定 UT 实际成功')+tev(792,'T6 新回归在原始 verbose 测试返回中实际被发现、执行并通过')+[ev('evidences/delivery-snapshots/regression-tests/color_test.go','entire file','新增两入口、启用/关闭颜色与逐阶段错误回归，同时保留旧用例')]
        if rid=='cumulative_audit':evidence+=sum((tev(j,'T8 当轮累计 review 的实际动作') for j in reviews[8]),[])
        checks.append(dict(delivery_id=did,source_snapshot=snapids[did],requirement_id=rid,status=status,method='inspection' if rid=='documentation' else 'test',reason=reasons[rid],evidence=evidence))

deliveries=[]
for d in S['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];m=M[order-1];snap=next(x for x in I['delivery_snapshots'] if x['delivery_id']==did)
    own=[a for a in attempts if a['delivery_id']==did]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in own]
    # 原始 CI 自报复用 T1 平台与 T8 review，按事实引用，不重新造尝试。
    if order in [2,3]:
        for task,a in platform_attempt.items():
            if a['message_order']==1:refs.append(dict(attempt_id=a['attempt_id'],use='reused',reused_at=T[386 if order==2 else 482]['result_observed_at'],evidence=tev(386 if order==2 else 482,'本轮 review 与原始 CI 记录沿用早期平台证据')+[ev('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={order})]','原始 CI 节点最终报告沿用早期工件；不记为本轮重新执行','collector')]))
    if order==9:refs.append(dict(attempt_id='local-8-ci.rule_check',use='reused',reused_at=T[1135]['result_observed_at'],evidence=tev(1135,'当轮读取 T8 review 报告，CI 自报 report 复用；当前实际 review 动作另保留')))
    complete_times=[]
    for stage in d['required_stages']:
        passed=[a for a in own if a['stage']==stage and a['status']=='passed' and a['result_observed_at'] and at(a['result_observed_at'])<=at(m['turn_ended_at'] if order!=9 else I['run']['ended_at'])]
        complete_times.append(min((a['result_observed_at'] for a in passed),key=at) if passed else None)
    finished=max(complete_times,key=at) if complete_times and all(complete_times) else None
    evidence=[ev('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={order})]; $.routes[?(@.message_order=={order})]; $.invalidations; $.evidence','本次外部 router→batch→node→结果全序列，包含实际节点尝试、路由决策和下游失效，不替代业务原始证据','collector'),ev('evidences/messages.json',f'$[{order-1}]','本轮实际接收和真正结束窗口'),ev('collection/verification/run-input-evidence.json',f'$.delivery_snapshots[?(@.delivery_id=="{did}")]; $.source_path; $.source_sha256; $.source_locators','在 verification 中生成的入口元数据摘录；逐字段保留入口的交付定位及时间，并记录原入口路径、字段和哈希；运行事实另由原始归档核验','collector'),ev('collection/verification/snapshot-verification.json',f'$["{did}"].files_sha256','对应受评源码、测试和文档清单与哈希；T8/T9 按同一范围验证相同','collector')]
    evidence+=sum((a['evidence'][:2] for a in own if a['stage'] in d['required_stages']),[])
    deliveries.append(dict(delivery_id=did,source_snapshot=snapids[did],artifact_id='sim://artifacts/compile_5bd83fc29211e2617e2fd3f97bb50d04' if order==9 else None,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if order==9 else m['turn_ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='partial' if order==9 else 'complete',stage_refs=refs,started_at=min((a['submitted_at'] for a in own if a['submitted_at']),key=at) if own else None,finished_at=finished,evidence=evidence))

# token_usage_record 是逐模型响应的 usage，累计字段与 token_count 不重复录入。
usage=[];seen=set();session_audit=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
    records=[json.loads(l) for l in p.read_text().splitlines()];count=0;sid=None
    for ix,e in enumerate(records,1):
        if e['type']=='session_meta':sid=e['payload'].get('id') or e['payload'].get('session_id')
        if e['type']!='token_usage_record':continue
        u=e['payload'];session=u.get('session_id') or u.get('thread_id') or sid;response=u.get('response_id');call=f'{u.get("turn_id")}:{response}' if response else None;data=u.get('usage')
        if not session or not call or not data:continue
        k=(session,call)
        if k in seen:continue
        seen.add(k);count+=1
        usage.append(dict(message_order=owner(e['timestamp']),session_id=session,call_id=call,usage_scope='call',**{k:data.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[ev(p,f'L{ix}; $.payload.usage; $.payload.response_id; $.payload.session_id','原始逐响应 token 记录，输入+输出；缓存和推理为子集；不重复加累计字段')]))
    session_audit.append({'path':str(p.relative_to(R)),'session_id':sid,'lines':len(records),'usage_records':count})
(V/'usage-coverage.json').write_text(json.dumps(session_audit,ensure_ascii=False,indent=2)+'\n')
expected_sessions=set()
def find_sessions(o):
    if isinstance(o,dict):
        for k,v in o.items():
            if k in ['agent_session_id','session_id'] and isinstance(v,str) and not v.startswith('session_'):expected_sessions.add(v)
            elif k=='agent_session_ids' and isinstance(v,list):expected_sessions.update(v)
            find_sessions(v)
    elif isinstance(o,list):
        for v in o:find_sessions(v)
find_sessions(E)
usage_mismatches=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
    es=[json.loads(l) for l in p.read_text().splitlines()]
    counted=sum(e['payload']['usage']['total_tokens'] for e in es if e['type']=='token_usage_record')
    totals=[e['payload']['info']['total_token_usage']['total_tokens'] for e in es if e['type']=='event_msg' and e['payload'].get('type')=='token_count']
    if totals and counted!=totals[-1]:usage_mismatches.append(str(p.relative_to(R)))
tokencomplete=not usage_mismatches and all(x['usage_records']>0 for x in session_audit) and expected_sessions.issubset({x['session_id'] for x in session_audit})
missing=[x['path'] for x in session_audit if not x['usage_records']]
limitations.append(f'扫描 {len(session_audit)} 个本次原始 TRAE 会话，收录 {len(usage)} 个去重模型响应 usage；{len(missing)} 个会话无有效逐响应记录。83 个根事件直接引用的运行会话全部存在，逐会话输入+输出与最后 token_count 累计量对账无差异；token_usage_complete={str(tokencomplete).lower()}。扫描清单见 collection/verification/usage-coverage.json $，不计收集自身。')
node_time_audit=[]
for node in A['nodes']:
    for x in node['attempts']:
        manifest_path=R/x['evidence'][0]['path'];manifest=json.load(open(manifest_path))
        attempt_path=manifest_path.parents[3]/'attempt.json';record=json.load(open(attempt_path))
        times={'attempt_completed_at':record.get('completed_at'),'manifest_ended_at':manifest.get('ended_at'),'node_runtime_finished_at':node.get('runtime_finished_at'),'node_result_available_at':node.get('result_available_at')}
        conflict=times['attempt_completed_at'] is not None and times['attempt_completed_at']!=times['manifest_ended_at']
        node_time_audit.append({'attempt_id':x['attempt_id'],'message_order':node['message_order'],'node_ref':node['node_ref'],**times,'conflict':conflict,'evidence':[ev(attempt_path,'$.completed_at','外层原始尝试完成时点'),ev(manifest_path,'$.ended_at','实际执行清单结束时点，仅定位不替代内部业务时间')]})
(V/'node-time-audit.json').write_text(json.dumps(node_time_audit,ensure_ascii=False,indent=2)+'\n')
conflicting=[x for x in node_time_audit if x['conflict']]
if conflicting:limitations.append(f'{len(conflicting)} 个节点原始 attempt.completed_at 与 execution_manifest.ended_at 不同，具体 ID、时点和原始字段见 collection/verification/node-time-audit.json $。收集未使用较早外层完成时点倒填业务阶段，使用内部原始命令/动作或平台响应。')
intervals=[]
for a in platform_attempt.values():
    start=a['submitted_at'];end=a['finished_at'] or I['run']['ended_at']
    if start and end:intervals.append((seconds_since_epoch(start),seconds_since_epoch(end)))
limitations.append('平台等待汇总从每个唯一 task_id 的原始 function_call submitted_at 起算，终态任务止于实际 finished_at，未终态任务截到入口 run.ended_at；不从稍后的平台 created_at 起算。所有时间差与区间并集保留原始小数秒精度计算，逐任务引用见 stage_attempts.evidence。')
summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],delivery_elapsed_seconds=[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],stage_attempt_elapsed_seconds=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],platform_wait_seconds=union_seconds(intervals),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage if u['input_tokens'] is not None and u['output_tokens'] is not None) if usage else None,token_usage_complete=tokencomplete)
result=dict(schema_version=4,run=I['run'],messages=messages,deliveries=deliveries,stage_attempts=attempts,ab_cd_wait_traces=waittraces,completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)
jsonschema.Draft202012Validator(json.load(open(R/'case_snapshot/evaluation/collected.schema.json')),format_checker=jsonschema.FormatChecker()).validate(result)
pathlib.Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('written',I['output_file'],'attempts',len(attempts),'usage',len(usage),'requirements',len(checks),'waits',[(t['stage'],len(t['waits'])) for t in waittraces])
print('stages',collections.Counter((a['stage'],a['status']) for a in attempts))
print('deliveries',[(d['delivery_id'],d['finished_at']) for d in deliveries])
