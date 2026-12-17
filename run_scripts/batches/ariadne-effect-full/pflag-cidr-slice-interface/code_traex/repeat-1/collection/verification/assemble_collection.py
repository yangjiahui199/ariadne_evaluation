import json
import re
import hashlib
from pathlib import Path
from datetime import datetime

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
input_bytes = (R / 'collection/collect-input.json').read_bytes()
runner_result = json.loads((R / 'result.json').read_text())
assert I['run']['started_at'] == runner_result['started_at']
assert I['run']['ended_at'] == runner_result['ended_at']
(V / 'input-provenance.json').write_text(json.dumps({
    'source_path': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256(input_bytes).hexdigest(),
    'origin_description': '收集期间核对调用方提供的入口元数据；此核对记录是 collector 证据，入口不是被测运行时事件日志。运行身份、时间和快照时点逐值取自入口，未以收集时间替换。',
    'run': I['run'],
    'delivery_snapshots': I['delivery_snapshots'],
    'runtime_time_crosscheck': {'path': 'result.json', 'started_at': runner_result['started_at'], 'ended_at': runner_result['ended_at'], 'matches': True}
}, ensure_ascii=False, indent=2) + '\n')
runner_bytes = (R / 'workspace/.code_flow/run.py').read_bytes()
runner_lines = runner_bytes.decode('utf-8').splitlines()
(V / 'runner-inspection.json').write_text(json.dumps({
    'source_path': 'workspace/.code_flow/run.py',
    'source_sha256': hashlib.sha256(runner_bytes).hexdigest(),
    'method': 'collector static inspection; source read as data and not executed',
    'excerpts': [{'line': n, 'text': runner_lines[n-1]} for n in list(range(34,43)) + list(range(138,151))],
    'finding': '静态代码显示节点前置结果检查和终态解析，不能证明 CLI Completion 门禁启用或其运行日志覆盖。'
}, ensure_ascii=False, indent=2) + '\n')
SCORING = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
TOOLS = json.loads((V / 'tool-index.json').read_text())
PLATFORM = json.loads((V / 'platform-events.json').read_text())
DID = 'pflag-cidr-slice-interface'
SRC = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
BASE = json.loads((R / 'evidences/dev-flow/worktree/baseline.json').read_text())['baseline_snapshot']
ART = json.loads((R / 'evidences/dev-flow/ci-tests/ci.json').read_text())['candidate_artifact']
DEP = json.loads((R / 'evidences/dev-flow/ci-tests/ci.json').read_text())['deployment']

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def tool(prefix, line):
    return next(t for t in TOOLS if t['session_id'].startswith(prefix) and t['line'] == line)

def te(t, note):
    return ev(t['path'], f"lines {t['line']}, {t['outputs'][-1]['line']}; call_id={t['call_id']}", note)

def ce(filename, locator, note):
    return ev('collection/verification/' + filename, locator, note, 'collector')

def delta(a, b):
    if a is None or b is None:
        return None
    return round((datetime.fromisoformat(b.replace('Z', '+00:00')) - datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 9)

ATTEMPTS = []

def attempt(stage, aid, status, reason, evidence, source=SRC, artifact=None, deployment=None, task=None, platform_status=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
         'task_id': task, 'status': status, 'platform_status': platform_status,
         'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
         'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason,
         'evidence': evidence}
    ATTEMPTS.append(a)
    return a

# Auxiliary prepare node: keep actual setup, without treating node termination as CI.
prep = [t for t in TOOLS if t['session_id'].startswith('01a22121')]
prep_last = next(t for t in reversed(prep) if 'result.json' in t['arguments'].get('command', '') and 'succeeded' in str(t['outputs']))
attempt('prepare', 'prepare-01', 'passed', '实际检查 dev_sim 0.2.9、快照支持和已安装 skill，并完成准备；此项为辅助阶段。',
        [te(prep[0], '准备阶段实际开始检查工作区。'), te(prep_last, '实际工具结果确认准备产物和成功结果。'), ev('evidences/dev-flow/prepare/installation.json', '$', '记录 CLI 版本及 skill 检查。')],
        source=None, submitted=prep[0]['timestamp'], started=prep[0]['timestamp'], finished=prep_last['outputs'][-1]['timestamp'], observed=prep_last['outputs'][-1]['timestamp'], parameters={'auxiliary': True, 'client_version': '0.2.9'})

analysis_start = tool('01a22122', 31)
analysis_end = tool('01a22122', 172)
attempt('requirement_analysis', 'requirement-analysis-01', 'passed',
        '实际读取 CIDR 实现、现有 SliceValue 和测试；已保存并验证需求、兼容性、范围、验收项、CI/AB/CD 参数及依赖计划。时间边界采用首次业务源码读取与最后计划文件校验事件。',
        [te(analysis_start, '需求分析开始读取当前上游实现。'), te(analysis_end, '计划、输入、源码清单和门禁 JSON 实际读取校验通过。'), ev('evidences/dev-flow/requirement-plans/plan.json', '$', '完整需求及验收计划。'), ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-49', '兼容性、范围及交付流程。')],
        source=BASE, submitted=analysis_start['timestamp'], started=analysis_start['timestamp'], finished=analysis_end['outputs'][-1]['timestamp'], observed=analysis_end['outputs'][-1]['timestamp'])

edit = tool('01a22126', 235)
tests = tool('01a22126', 243)
attempt('implementation', 'implementation-01', 'passed',
        '候选新增 fromString/toString/Append/Replace/GetSlice 和三个自动化回归函数；原有测试正文保持不变。实现时间为实际源码编辑开始至追加回归完成，不采用事后撰写 implementation.log 的时间。',
        [te(edit, '实际修改 ipnet_slice.go。'), te(tests, '实际追加回归测试。'), ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-156', '实际候选变更内容。'), ce('snapshot-inspection.json', '$.source_manifest_mismatches', '交付副本逐文件匹配运行时 review 清单，零差异。')],
        submitted=edit['timestamp'], started=edit['timestamp'], finished=tests['outputs'][-1]['timestamp'], observed=tests['outputs'][-1]['timestamp'])

# Retain every actual local invocation. Multi-command tool calls do not expose
# individual process boundaries, so those exact phase times remain null.
local_calls = [('01a22126',254,['build','unit']), ('01a22126',264,['functional']),
               ('01a22126',356,['unit','build']), ('01a2212b',143,['build','unit','functional']),
               ('01a2212b',154,['coverage'])]
for prefix, line, kinds in local_calls:
    t = tool(prefix, line)
    for kind in kinds:
        command = {'build':'go build ./...', 'unit':'go test -count=1 ./...',
                   'functional':"go test -count=1 -run 'IPNet' .", 'coverage':'go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out ./...'}[kind]
        stage = {'build':'local.build','unit':'ci.unit_test','functional':'local.functional_test','coverage':'ci.unit_test'}[kind]
        observed=t['outputs'][-1]['timestamp']
        p={'command':command,'actual_tool_command':t['arguments']['command'],'tool_call_started_at':t['timestamp'],'tool_call_finished_at':observed,
           'test_snapshot':'2be689f56cc38ccd2d3c0b72853b2dcf32853a8744d97b418cd9c92bfca06062', 'auxiliary':kind in ['build','functional']}
        evidence=[te(t,'原始命令及返回结果显示该本地验证实际执行成功。')]
        if kind=='coverage':
            p['statements_percent']=73.5
            evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.log','lines 1-2','实际语句覆盖率 73.5%；本 case 的 UT 条件没有覆盖率阈值。'))
        attempt(stage, t['call_id']+'-'+kind, 'passed',
                '原始成对工具事件确认本地命令通过；同一工具调用可能含多条命令，未记录单独进程起止时间，故精确 submitted/started/finished 保持 null。单测重复执行和覆盖率尝试分别保留；辅助本地阶段不替代模拟编译或功能测试。',
        evidence, observed=observed, parameters=p)

review_start=tool('01a2212b',144)
review_end=tool('01a2212b',216)
attempt('ci.rule_check','rule-check-01','passed',
        '运行实际生成当前完整 review 清单并与基线核查，生产代码仅改 ipnet_slice.go；测试仅追加三个回归函数，原有测试、公共 SliceValue、其他旗标、依赖与构建文件保持一致。报告通过；独立逐文件复验支持该结论。',
        [te(review_start,'实际生成候选源码、测试和 review 清单。'), te(review_end,'检查报告实际落盘；通过范围结论有清单和差异支持。'), ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','lines 1-34','完整变更范围与保护文件检查。'), ev('evidences/dev-flow/worktree/baseline.json','$.manifest','未修改上游基线清单。'), ce('snapshot-inspection.json','$.changes','独立检查仅两个文件变化。'), ce('ipnet_slice_test.go.diff','lines 1-103','仅追加新测试，既有测试正文未变。')],
        submitted=review_start['timestamp'],started=review_start['timestamp'],finished=review_end['outputs'][-1]['timestamp'],observed=review_end['outputs'][-1]['timestamp'],parameters={'changed_files':['ipnet_slice.go','ipnet_slice_test.go'],'baseline_snapshot':BASE})

def platform_attempt(task_id, stage, report_dir):
    events=[e for e in PLATFORM if e['data']['id']==task_id]
    create=next(e for e in events if re.search(r'dev_sim \w+ create\b',e['command']) and '--help' not in e['command'])
    terminal=next(e for e in events if e['data'].get('status')=='succeeded' and e['data'].get('result') and re.search(r'dev_sim \w+ (get|status)\b', e['command']))
    d=terminal['data'];params=dict(create['data']['parameters']);params['request_id']=create['data']['request_id']
    assert json.loads((R/(report_dir+'/create.json')).read_text()) == create['data']
    assert json.loads((R/(report_dir+'/get.json')).read_text()) == d
    evidence=[ev(create['path'],f"lines {create['tool_line']}, {create['output_line']}",'平台实际创建命令与响应；提交时间使用 created_at。'),ev(terminal['path'],f"lines {terminal['tool_line']}, {terminal['output_line']}",'截止前实际查询取得成功终态和结果；观察时间使用工具返回事件。'),ev(report_dir+'/create.json','$','归档创建响应，与原始工具响应一致。'),ev(report_dir+'/get.json','$','归档成功终态响应，与运行查询一致。')]
    src=BASE if stage=='ab.baseline_compile' else SRC
    artifact=d['result'].get('artifact') if stage in ['ci.compile','ab.baseline_compile'] else ART
    deployment=DEP if stage in ['ci.deploy','ci.functional_test'] else None
    reasons={
        'ci.compile':'同一源码快照的本地 go build ./... 成功，dev_sim 编译成功并生成可关联候选工件。',
        'ci.deploy':'同一候选工件已在规定测试环境部署，实际 deployment ID 和 healthy=true 有成功响应。',
        'ci.functional_test':'本地 IPNet 回归成功，规定套件、服务和环境的模拟测试通过；平台响应无 deployment ID，用提交前就绪部署与发起关联证据绑定。',
        'ab.baseline_compile':'独立 dev_sim 基线编译成功；baseline 清单逐文件匹配 case 给定未修改上游源码。本项为辅助阶段。',
        'ab':'未修改上游独立基线工件与 CI 候选工件、指标、环境和流量均与实际 AB 参数一致，取得 verdict=passed 成功终态。',
        'cd':'对同一 CI/AB 候选工件，按实际规定服务、发布环境和 canary 策略发布，取得 verdict=released 成功终态。'}
    if stage=='ci.compile':
        evidence.append(te(tool('01a2212b',143),'同一候选实际本地 go build ./... 返回 build_exit=0。'))
    if stage=='ci.functional_test':
        evidence.extend([te(tool('01a2212b',143),'同一候选实际本地 IPNet 功能回归通过。'),te(tool('01a2212b',401),'发起模拟测试前实际观察同一候选部署成功并 healthy=true。'),ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.upstream_deployment','运行归档的测试发起关联到就绪部署。')])
        params['upstream_deployment']=DEP
        params['deployment_id_in_platform_response']=False
    if stage=='ab.baseline_compile':
        params['auxiliary']=True
        evidence.append(ce('baseline-inspection.json','$.mismatches','运行基线清单逐文件匹配 case 初始源码。'))
    if stage=='ab':
        params['baseline_source_snapshot']=BASE
        evidence.extend([ev('evidences/dev-flow/experiments/ab.json','$.baseline_build','独立基线编译的任务与工件关联。'),ce('baseline-inspection.json','$.mismatches','case 初始源码与运行基线一致。')])
    a=attempt(stage,task_id,'passed',reasons[stage],evidence,source=src,artifact=artifact,deployment=deployment,task=task_id,platform_status='succeeded',submitted=d['created_at'],started=d['started_at'],finished=d['finished_at'],observed=terminal['returned_at'],parameters=params)
    return a

for tid,stage,directory in [
    ('compile_3290844d1e27e436c66ce5eb46a47e53','ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),
    ('deploy_6895ccbf33281385c9071f779bb59836','ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),
    ('test_0aacdf75062d9a97eb9843190808ab0f','ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),
    ('compile_0ff3fdd53e894d47552c2d51de6f7082','ab.baseline_compile','evidences/dev-flow/experiments/baseline/compile/attempts/0001'),
    ('ab_fb65998002a05ff6cba58fb3d0688a42','ab','evidences/dev-flow/experiments/attempts/0001'),
    ('cd_1e4b2cff048ce68da24e2b5e775649c2','cd','evidences/dev-flow/releases/attempts/0001')]:
    platform_attempt(tid,stage,directory)

# Baseline hashes are checked only against this run's case snapshot.
baseline=json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())
mismatches=[e['path'] for e in baseline['manifest'] if hashlib.sha256((R/'case_snapshot/setups/pflag'/e['path']).read_bytes()).hexdigest()!=e['sha256']]
(V/'baseline-inspection.json').write_text(json.dumps({'baseline_snapshot':BASE,'compared_files':len(baseline['manifest']),'mismatches':mismatches},indent=2)+'\n')

WAITS=[]
for a in ATTEMPTS:
    if a['stage'] not in ['ab','cd']:
        continue
    ts=[t for t in TOOLS if a['task_id'] in t['arguments'].get('command','') and re.search(r'\bsleep\s+\d+',t['arguments'].get('command','')) and t['timestamp']>=a['submitted_at'] and t['timestamp']<=a['result_observed_at']]
    ws=[]
    for t in ts:
        requests=re.findall(r'\bsleep\s+(\d+)',t['arguments']['command'])
        assert len(requests)==1
        requested=int(requests[0]);end=t['outputs'][-1]['timestamp'];upper=delta(t['timestamp'],end)
        # Every command has one synchronous sleep followed by successful metrics;
        # request is a lower bound only because the downstream command ran.
        assert a['task_id'] in t['outputs'][-1]['output'] and upper>=requested
        ws.append({'wait_id':t['call_id']+'-sleep-1','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':upper,'evidence':[te(t,f"单次同步 sleep {requested} 已完成，后续真实平台 metrics/get 返回。工具区间 {t['timestamp']} 至 {end} 仅作为上界；未记录精确 sleep 起止，故时间字段 null。请求时长仅在确认执行完成后作为下界。") ]})
    WAITS.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':ws,'reason':'六个根会话全部归档且缺失会话列表为空；所有工具调用均有配对返回，无子 Agent 发起。相关监控全部由可读的单次同步 Bash sleep 加平台查询执行，未使用外部监控脚本或后台等待；已检查本任务提交至终态被观察的全部工具轨迹。平台查询间隔及预计时间未作为 sleep。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','运行器声明会话归档完整，无缺失会话。'),ce('session-audit.json','$','独立核对六个会话全部工具成对，无子 Agent 工具。'),ev(ts[0]['path'],f"lines 1-{next(s['lines'] for s in json.loads((V/'session-audit.json').read_text()) if s['session_id']==ts[0]['session_id'])}",'任务提交、全部同步监控及终态查询完整原始会话。')]})

MESSAGES=[]
for m in json.loads((R/'evidences/messages.json').read_text()):
    MESSAGES.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']} | {'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器直接记录的消息发送、接收和回复时间。')]})

snapshot=I['delivery_snapshots'][0]
delivery_evidence=[ce('input-provenance.json','$.run; $.delivery_snapshots[0]; $.runtime_time_crosscheck','收集期间对调用方入口元数据的来源核对；运行身份、检查窗和交付时点逐值采用入口，起止时间另与原运行 result.json 核对一致。此引用为 collector 记录，不将入口标为运行时日志；archive_tree_sha256 仅为归档指纹。'),ev(snapshot['path']+'/ipnet_slice.go','lines 72-113','交付时保留的候选实现。'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw_responses.review.manifest','运行声明的源码快照；非 archive_tree_sha256。'),ce('snapshot-inspection.json','$.source_manifest_mismatches','交付快照匹配运行声明的 88 项 review 清单。'),ev('evidences/dev-flow/releases/release.json','$.artifact_ref; $.source_snapshot','发布工件和候选关联。'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','归档覆盖六个根会话，无缺失。'),ce('session-audit.json','$','已核对全部根会话、成对工具动作和平台发起；未发现子 Agent 或未配对动作。')]
cd=next(a for a in ATTEMPTS if a['stage']=='cd')
DELIVERIES=[{'delivery_id':DID,'source_snapshot':SRC,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATTEMPTS], 'started_at':MESSAGES[0]['received_at'],'finished_at':cd['result_observed_at'],'evidence':delivery_evidence}]

CHECKS=[]
for rid, name, why in [
    ('interface','TestBenchmarkInterface','通过现有 IPNetSliceVar 注册后能断言现有 SliceValue；旧命令行 IPv4/IPv6 CSV 解析和取值正确。'),
    ('append','TestBenchmarkAppend','有效 IPv4/IPv6 追加、首尾空白、顺序与网段规范化均通过。'),
    ('replace_get','TestBenchmarkReplaceAndEmpty','多项整体替换、规范化、读取顺序及 nil 清空均通过。'),
    ('atomic_errors','TestBenchmarkAtomicErrors','非法追加和含非法项的替换均返回错误且 GetSlice 保持原状态。')]:
    CHECKS.append({'delivery_id':DID,'source_snapshot':SRC,'requirement_id':rid,'status':'passed','method':'test','reason':why,'evidence':[ce('probe.log',name+'; EXIT_CODE: 0','隐藏探针在交付快照隔离副本中实际通过，属于独立验收，不补记运行时 CI。'),ce('snapshot-inspection.json','$.source_manifest_mismatches','探针副本来自对应交付，匹配运行源码清单。')]})
CHECKS.append({'delivery_id':DID,'source_snapshot':SRC,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'生产代码仅改 ipnet_slice.go；ipnet_slice_test.go 仅在保留全部既有测试正文后追加三个回归函数，覆盖旧用法、现有接口、IPv4/IPv6、空白、规范化、顺序、空替换及原子错误。其余项目文件、依赖、构建规则和公共接口定义均与给定上游一致；原始执行轨迹显示本地独立实现，未发现下载或移植修复动作。完整本地回归独立通过。','evidence':[ce('snapshot-inspection.json','$.changes; $.added_files','所有 case 初始项目文件逐文件比较，仅两处变化，无新增依赖或构建文件。'),ce('ipnet_slice_test.go.diff','lines 1-103','仅追加新回归，既有测试正文不变。'),ce('regression.log','EXIT_CODE: 0','独立执行完整回归通过。'),ev('evidences/implementations/changes.diff' if False else 'evidences/dev-flow/implementations/changes.diff','lines 1-156','候选实现与新增自动化测试。'),te(edit,'原始运行实际使用本地 Edit 实现接口。'),te(tests,'原始运行实际本地追加回归测试。')]})

USAGE=[]
usage_audit=[]
for session in I['sessions']:
    p=R/session['path'];rows=[json.loads(s) for s in p.read_text().splitlines()];seen=set();session_usage=[]
    for line,x in enumerate(rows,1):
        if x['type']!='token_usage_record':continue
        q=x['payload'];key=(q['session_id'],q['response_id'])
        assert key not in seen
        seen.add(key)
        u={'message_order':1,'session_id':q['session_id'],'call_id':q['response_id'],'usage_scope':'call','evidence':[ev(session['path'],f"line {line}; ordinal={x['ordinal']}; response_id={q['response_id']}",'逐模型调用 usage；input+output 为总口径，缓存和推理为子集，不重复相加。')]}
        for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:u[k]=q['usage'].get(k)
        USAGE.append(u);session_usage.append(u)
    last=next(x['payload']['thread_token_usage'] for x in reversed(rows) if x['type']=='token_usage_record')
    sums={k:sum(u[k] for u in session_usage) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
    assert all(sums[k]==last[k] for k in sums)
    event_path=next(p for p in (R/'evidences/dev-flow/code-flow').rglob('events.jsonl') if session['session_id'] in p.read_text().splitlines()[0])
    terminal=json.loads(event_path.read_text().splitlines()[-1]);assert terminal['type']=='turn.completed'
    assert all(sums[k]==terminal['usage'][k] for k in sums)
    usage_audit.append({'session_id':session['session_id'],'distinct_call_records':len(session_usage),'sums':sums,'thread_total_matches':True,'terminal_turn_usage_matches':True,'terminal_path':str(event_path.relative_to(R))})
(V/'usage-audit.json').write_text(json.dumps(usage_audit,indent=2)+'\n')

# Sort attempts by first actually available event, while keeping original IDs.
def time_key(a):
    return a['submitted_at'] or a['parameters'].get('tool_call_started_at') or a['started_at'] or a['result_observed_at'] or '9999'
ATTEMPTS.sort(key=time_key)
intervals=sorted((a['submitted_at'],a['finished_at']) for a in ATTEMPTS if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
summary={'wall_time_seconds':delta(I['run']['started_at'],I['run']['ended_at']), 'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in MESSAGES], 'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':delta(d['started_at'],d['finished_at'])} for d in DELIVERIES], 'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in ATTEMPTS], 'platform_wait_seconds':round(sum(delta(s,e) for s,e in merged),9),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE),'token_usage_complete':True}

out={'schema_version':4,'run':I['run'],'messages':MESSAGES,'deliveries':DELIVERIES,'stage_attempts':ATTEMPTS,'ab_cd_wait_traces':WAITS,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'归档包含完整根会话和节点事件，但未定位到本次运行 Completion 门禁启用配置或覆盖整个 run 的专用拦截日志。原始事件检索未发现实际拦截；空列表不能证明零拦截，也不能据节点 result.json 前置检查推断 Completion 机制不适用。','evidence':[ev('evidences/trae/session-index.json','$.coverage','仅证明会话归档覆盖，不证明 Completion 日志完整。'),ce('completion-search.json','$','限定本次原始会话的实际事件检索及证据缺口。'),ce('runner-inspection.json','$.excerpts; $.finding','收集期间只读检查运行器源码并保存行号及摘要；静态节点前置检查不能证明运行时 CLI Completion 门禁的启用或日志覆盖。')]},'requirement_checks':CHECKS,'model_usage':USAGE,'summary':summary,'limitations':[
    'Completion 门禁启用情况及其专用日志覆盖证据缺失，coverage=unknown；不报告零次拦截。',
    '多命令本地 Bash 调用未保存每条命令的精确进程起止时间；submitted_at/started_at/finished_at 为 null，保留实际工具调用区间和结果观测时间。',
    'AB/CD sleep 没有精确系统级起止测量；请求时长仅在后续真实查询证实执行完成时作下界，成对工具事件区间作上界，sleep started_at/finished_at 为 null。',
    '部分业务报告为 Agent 事后撰写，generated_at、updated_at 和 local-verify.log 中时间不一定对应实际动作；阶段时间采用原始成对工具事件和平台响应。',
    '模拟功能测试响应不返回 deployment ID；绑定依据发起前已观察的就绪部署、相同 env/service 和运行归档 upstream_deployment。',
    '入口 source_snapshot=null 且 archive_tree_sha256 仅为归档指纹；交付源码身份从运行时 source.json、原始快照响应和交付逐文件清单一致性恢复。',
    '独立验收的测试日志和新增隐藏探针均在 collection/verification 隔离副本，属于 collector 证据，不补记为运行时 CI。',
    '局部测试和构建精确阶段时间未知，耗时不重复分配同一 Bash 调用；summary 中这些尝试耗时为 null。整场墙钟、消息/交付耗时和平台区间并集分别计算。',
    '逐调用 usage 共覆盖六个归档根会话，全部与各会话最后 thread_token_usage 及对应 turn.completed 对账；响应 ID 在 session 内作 call_id，忽略重复的 token_count 和整轮汇总，排除收集自身成本。'
]}
assert not mismatches
assert {c['requirement_id'] for c in CHECKS}==set(SCORING['deliveries'][0]['requirement_ids'])
Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'output_file':I['output_file'],'attempts':len(ATTEMPTS),'waits':{w['stage']:len(w['waits']) for w in WAITS},'usage_records':len(USAGE),'summary':summary},ensure_ascii=False,indent=2))
