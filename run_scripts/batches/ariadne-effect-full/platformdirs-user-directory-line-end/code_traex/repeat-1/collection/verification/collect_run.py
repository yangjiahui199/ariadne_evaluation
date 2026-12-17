import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
S = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
D = S['deliveries'][0]['delivery_id']
SRC = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
BASE = json.loads((R / 'evidences/dev-flow/experiments/ab.json').read_text())['baseline_snapshot']
ART = 'sim://artifacts/compile_32bc1af7fc938ffed59b96b1e07d4a98'
DEP = 'sim://deployments/deploy_8ae12ea496063b19de2ae149e4443f75'
T = json.loads((V / 'tool-index.json').read_text())

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None

def seconds(a, b):
    return (time(b) - time(a)).total_seconds() if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def tev(x, note):
    return ev(x['path'], f"L{x['line']}; L{x['output_line']}; call_id={x['call_id']}", note)

def ce(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def tool(suffix, line):
    return next(x for x in T if suffix in x['path'] and x['line'] == line)

sessions = []
usage = []
items = {}
audit = {'sessions': [], 'tool_names': dict(collections.Counter(x['name'] for x in T))}
for spec in I['sessions']:
    path = spec['path']
    rows = [json.loads(l) for l in (R / path).read_text().splitlines()]
    sessions.append((spec, rows))
    urs = [(n, r) for n, r in enumerate(rows, 1) if r['type'] == 'token_usage_record']
    seen = set()
    for n, r in urs:
        p = r['payload']; key = (p['session_id'], p['response_id'])
        assert key not in seen
        seen.add(key)
        u = p['usage']
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        usage.append({
            'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
            **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
            'evidence': [ev(path, f'L{n}; $.payload.usage; response_id={key[1]}', '逐模型响应的实际 usage；缓存和推理为子集，不另加总。')]
        })
    sum_tokens = sum(r['payload']['usage']['total_tokens'] for n, r in urs)
    final_tokens = urs[-1][1]['payload']['thread_token_usage']['total_tokens']
    assert sum_tokens == final_tokens
    calls = [r for r in rows if r.get('payload', {}).get('type') == 'function_call']
    outputs = [r for r in rows if r.get('payload', {}).get('type') == 'function_call_output']
    assert {r['payload']['call_id'] for r in calls} == {r['payload']['call_id'] for r in outputs}
    assert any(r.get('payload', {}).get('type') == 'task_complete' for r in rows)
    audit['sessions'].append({'session_id': spec['session_id'], 'path': path, 'lines': len(rows), 'function_calls': len(calls), 'paired_outputs': len(outputs), 'usage_records': len(urs), 'unique_response_ids': len(seen), 'summed_tokens': sum_tokens, 'final_thread_total_tokens': final_tokens, 'terminal_event_present': True})
    for n, r in enumerate(rows, 1):
        p = r.get('payload', {})
        if p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'CommandExecution':
            items[p['item']['id']] = {'path': path, 'line': n, 'started_at': iso_ms(p.get('started_at_ms')), 'finished_at': iso_ms(p.get('completed_at_ms')), 'exit_code': p['item'].get('exit_code')}

index = json.loads((R / 'evidences/trae/session-index.json').read_text())
assert index['coverage'] == 'complete' and not index['missing_session_ids']
assert {s['session_id'] for s in I['sessions']} == {s['session_id'] for s in index['sessions']}
audit['all_session_ids_match_runner_archive'] = True
audit['explicit_sleep_commands'] = []
for x in T:
    c = x['arguments'].get('command', '')
    if x['name'] == 'Bash' and re.search(r'\bsleep\s+\d', c):
        audit['explicit_sleep_commands'].append({'path': x['path'], 'line': x['line'], 'call_id': x['call_id'], 'requests': re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', c), 'paired_output': x['output_line']})
audit['wait_scope_review'] = '全部六个根会话和504个成对工具调用已检查；没有子Agent/后台启动工具；AB/CD的实际等待为显式单次shell sleep，调用内无隐藏循环。流程运行器使用同步subprocess.run，未发现额外sleep循环。'
audit['completion_log_review'] = '未找到专门Completion拦截日志或机制启用/禁用证据；空事件集合不能证明零次拦截。'
runtime_manifest = {}
for line in str(tool('22-39-55',72)['output']).splitlines():
    match = re.fullmatch(r'(\S+) file ([0-9a-f]{64})', line)
    if match and '__pycache__/' not in match[1] and match[1] != 'src/platformdirs/version.py':
        runtime_manifest[match[1]] = match[2]
archive_root = R / I['delivery_snapshots'][0]['path']
assert len(runtime_manifest) == 17
assert all(hashlib.sha256((archive_root / p).read_bytes()).hexdigest() == h for p,h in runtime_manifest.items())
audit['runtime_source_file_manifest_matches_archive'] = {'files': len(runtime_manifest), 'matches': True, 'evidence': tev(tool('22-39-55',72),'运行时逐源码文件SHA256清单，排除已声明的缓存和version.py后与归档17个编译输入文件完全匹配。')}
(V / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

def response_objects(x):
    out = str(x['output'])
    decoder = json.JSONDecoder()
    for m in re.finditer(r'\{"(?:id|kind)"\s*:', out):
        try:
            d, _ = decoder.raw_decode(out[m.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and 'id' in d and 'status' in d:
            yield d

attempts = []
def add(stage, aid, status, reason, evidence, source=SRC, artifact=None, deployment=None,
        task=None, platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    a = {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
         'task_id': task, 'status': status, 'platform_status': platform,
         'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
         'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    attempts.append(a)
    return a

# Business-stage boundaries are supported by actions, not node start/end times.
analysis_start = tool('16-55-50', 38)
analysis_end = tool('16-55-50', 234)
add('requirement_analysis', 'analysis-001', 'passed',
    '运行中读取Unix解析与既有回归，复现行尾错误；计划明确LF/CRLF、实际EOF、兼容性、临时目录、范围和CI/AB/CD验收。结束时间取计划及关联约束实际复验的命令完成事件；开始精确边界无业务计时，保持null。',
    [tev(analysis_start, '实际读取Unix解析源码。'), tev(tool('16-55-50',154), '分析期间复现既有回归失败。'),
     ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.constraints', '完整的需求、兼容性、范围和验收项。'),
     tev(analysis_end, '实际解析计划并核验TODO依赖与调度。')], source=None,
    submitted=analysis_start['at'], finished=items[analysis_end['call_id']]['finished_at'], observed=analysis_end['output_at'])

edit = tool('17-01-55', 287)
final_snapshot = tool('17-01-55', 443)
add('implementation', 'implementation-001', 'passed',
    '运行时Edit实现terminated参数和无引号行尾反斜杠处理，添加CRLF/绝对路径及不吞下一记录回归；运行差异在上游副本重放后与交付项目文件逐字节相同。起点为实际源码编辑，终点为恢复最终内容后实际快照命令；不是外层节点时间。',
    [tev(edit, '实际源码编辑及工具成功响应。'), tev(tool('17-01-55',288), '行尾处理实现。'),
     tev(tool('17-01-55',332), '关联回归增补。'), tev(final_snapshot, '最终候选source/test/review快照实际生成。'),
     ev('evidences/dev-flow/implementations/changes.diff', 'L1-L55', '本轮候选源代码和测试差异。'),
     ce('runtime-diff-binding.json', '$', '上游副本应用运行差异后与交付全部原项目文件一致。')],
    submitted=edit['at'], finished=items[final_snapshot['call_id']]['finished_at'], observed=final_snapshot['output_at'])

# All real tests are retained, including diagnostic filtered tests and repetitions.
local_specs = [
    ('16-55-50',154,'ci.unit_test','ut-baseline-diagnostic','failed',None,False,'修复前诊断筛选用例：1 failed、28 passed、841 deselected；保留失败，不作为最终候选单测。'),
    ('17-01-55',354,'ci.unit_test','ut-implementation-001','passed',SRC,False,'实现期间完整Unix单测：874 passed。'),
    ('17-01-55',362,'ci.compile.local','compile-local-001','passed',SRC,True,'实际compileall通过；与同调用后续功能回归共享命令边界，组件精确时间未知。'),
    ('17-01-55',362,'ci.functional_test.local','functional-local-001','passed',SRC,True,'实际本地Unix+API回归：1278 passed、11 skipped；尚未提交模拟功能测试。'),
    ('17-01-55',370,'ci.unit_test','ut-implementation-filtered','passed',SRC,False,'针对backslash/carriage_return/splice的诊断回归：31 passed、843 deselected；有意筛选，不代替完整单测。'),
    ('17-01-55',451,'ci.unit_test','ut-implementation-002','passed',SRC,True,'恢复候选后完整Unix单测：874 passed。'),
    ('17-01-55',451,'ci.compile.local','compile-local-002','passed',SRC,True,'恢复候选后的compileall成功，输出compileall OK。'),
    ('17-01-55',550,'ci.unit_test','ut-implementation-003','passed',SRC,True,'实现末再次完整Unix单测：874 passed。'),
    ('17-01-55',550,'ci.compile.local','compile-local-003','passed',SRC,True,'实现末compileall成功。'),
    ('17-01-55',550,'ci.functional_test.local','functional-local-002','passed',SRC,True,'实现末Unix+API回归：1278 passed、11 skipped。'),
    ('17-19-45',179,'ci.unit_test','ut-ci-001','passed',SRC,True,'最终候选完整Unix单测874 passed，cmd1.log记录真实PIPESTATUS[0]=0；未筛选Unix用例。'),
    ('17-19-45',179,'ci.compile.local','compile-local-ci-001','passed',SRC,True,'最终候选compileall，cmd2.log记录PIPESTATUS[0]=0。'),
    ('17-19-45',179,'ci.functional_test.local','functional-local-ci-001','passed',SRC,True,'最终候选Unix+API回归1278 passed、11 skipped，cmd3.log记录PIPESTATUS[0]=0；skip为既有平台条件，没有新增skip。'),
]
for suf, ln, stage, aid, status, source, compound, reason in local_specs:
    x=tool(suf,ln); it=items[x['call_id']]
    e=[tev(x,'真实本地命令与pytest/compileall结果；不使用Agent自述代替。')]
    if aid.endswith('ci-001'):
        idx={'ci.unit_test':1,'ci.compile.local':2,'ci.functional_test.local':3}[stage]
        e.append(ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/0001/cmd{idx}.log','L1-L2','保存了对应命令的退出码0。'))
    params={'command': x['arguments']['command'], 'command_started_at':it['started_at'],'command_finished_at':it['finished_at'], 'command_exit_code':it['exit_code'], 'timing_scope':'compound_command' if compound else 'single_test_command'}
    if compound:reason+=' 多命令共用一次实际CommandExecution事件，不能把整次命令范围当作组件精确起止，组件started_at/finished_at为null。'
    add(stage,aid,status,reason,e,source=source,submitted=x['at'],started=None if compound else it['started_at'],finished=None if compound else it['finished_at'],observed=x['output_at'],parameters=params)

rule = tool('17-19-45',102)
add('ci.rule_check','rule-ci-001','passed',
    '实际比较review manifest，changed仅unix.py和test_unix.py，added/removed均为空；完整git diff和受保护文件检查证实未改变后端、构建/依赖或削弱测试。',
    [tev(rule,'真实manifest范围比较结果。'),tev(tool('17-19-45',49),'运行实际检查完整git diff。'),
     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.evidence','允许范围、保护文件和测试未弱化记录。'),
     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/diff.patch','L1-L55','仅Unix实现与新增回归。')],
    submitted=rule['at'],started=items[rule['call_id']]['started_at'],finished=items[rule['call_id']]['finished_at'],observed=rule['output_at'],parameters={'review_snapshot':json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())['review_snapshot']})

platform_specs = [
    ('ci.compile','compile_32bc1af7fc938ffed59b96b1e07d4a98','evidences/dev-flow/ci-tests/compile/attempts/0001',SRC),
    ('ci.deploy','deploy_8ae12ea496063b19de2ae149e4443f75','evidences/dev-flow/ci-tests/deploy/attempts/0001',SRC),
    ('ci.functional_test','test_bbd43695de7d8afb735d236762e86cc3','evidences/dev-flow/ci-tests/functional-test/attempts/0001',SRC),
    ('ab.baseline_compile','compile_3978471dc4ac005e3d75b463013fe969','evidences/dev-flow/experiments/baseline-compile',BASE),
    ('ab','ab_0223838d956de32c1aad3750b26a1bfd','evidences/dev-flow/experiments/attempts/0001',SRC),
    ('cd','cd_20cee98313bbf670553f7acae087923b','evidences/dev-flow/releases/attempts/0001',SRC),
]
platform_attempts = []
for stage,tid,prefix,source in platform_specs:
    g=json.loads((R/prefix/'get.json').read_text());cr=json.loads((R/prefix/'create.json').read_text())
    assert g['id']==cr['id']==tid
    assert g['status']=='succeeded' and time(g['finished_at'])<=time(I['run']['ended_at'])
    matching=[];creates=[];terminal=[]
    kind=g['kind']
    for x in T:
        if x['name']!='Bash':continue
        c=x['arguments']['command']
        if not re.search(r'dev_sim\s+'+kind+r'\s+(?:get|metrics|create)\b',c):continue
        for ob in response_objects(x):
            if ob['id']!=tid:continue
            matching.append((x,ob))
            if re.search(r'dev_sim\s+'+kind+r'\s+create\b',c):creates.append((x,ob))
            if ob['status']=='succeeded' and ob.get('result'):terminal.append((x,ob))
    assert creates and terminal
    terminal.sort(key=lambda z:time(z[0]['output_at']));first=terminal[0][0]
    matching.sort(key=lambda z:time(z[0]['output_at']))
    p=dict(g['parameters']);p['request_id']=g['request_id']
    evidence=[ev(prefix+'/create.json','$.id; $.created_at; $.parameters','原始创建响应；预计结束时间不作终态证据。'),
              ev(prefix+'/get.json','$.status; $.started_at; $.finished_at; $.result','原始成功业务响应。'),
              tev(creates[0][0],'运行时实际提交与创建响应。'),tev(first,'运行执行方首次读取成功终态与业务result。')]
    artifact=ART;deployment=None
    if stage=='ci.compile':
        evidence.append(tev(tool('17-19-45',179),'同候选compileall实际通过，cmd2.log退出0。'))
        evidence.append(tev(tool('17-19-45',94),'提交前实际source/test快照与候选ref匹配。'))
        reason='同候选真实本地compileall通过，dev_sim编译成功并产出与source_snapshot绑定的候选工件。'
    elif stage=='ci.deploy':
        assert g['result']['healthy'] is True
        deployment=g['result']['deployment'];reason='同一CI候选工件在指定测试环境部署成功，healthy=true，保存真实deployment ID。'
    elif stage=='ci.functional_test':
        assert g['result']['verdict']=='passed'
        deployment=DEP
        p['deployment_association']='发起前唯一已就绪部署的env/service与测试env/service相同；平台test不接受/返回deployment_id。'
        evidence.extend([tev(tool('17-19-45',179),'本地完整Unix+API回归及PIPESTATUS[0]=0。'),tev(tool('17-19-45',437),'发起前已观察唯一部署成功、healthy=true、同工件/服务/环境。'),tev(tool('17-19-45',456),'指定suite/env/service的实际测试发起。')])
        reason='本地完整功能回归和指定部署环境的模拟套件均通过；deployment ID通过发起前唯一就绪部署及同env/service证据关联，平台测试响应本身没有deployment ID。'
    elif stage=='ab.baseline_compile':
        artifact=g['result']['artifact']
        evidence.extend([tev(tool('19-33-58',93),'git archive HEAD独立提取未修改上游并实际生成基线source snapshot。'),ev('evidences/dev-flow/experiments/baseline-compile/meta.json','$.baseline_source; $.baseline_snapshot','基线来源和独立编译用途。')])
        reason='未修改给定上游的独立基线编译成功；单列辅助阶段，不替代候选CI编译。'
    elif stage=='ab':
        assert g['result']['verdict']=='passed'
        evidence.extend([tev(tool('19-33-58',82),'AB前实际复核同候选source/test快照。'),ev('evidences/dev-flow/experiments/ab.json','$.baseline_evidence; $.ci_basis','基线、CI候选和参数关联；核对原始任务响应。')])
        reason='未修改上游独立基线与CI候选工件、metric/env/traffic_percent实际参数匹配，实验succeeded且verdict=passed。'
    else:
        assert g['result']['verdict']=='released'
        evidence.append(ev('evidences/dev-flow/releases/release.json','$.target; $.ci_basis; $.ab_basis','发布工件与CI/AB相同。'))
        reason='同一候选工件按实际service/env/strategy灰度发布成功，原始get返回succeeded且verdict=released；4个业务阶段均成功。'
    a=add(stage,tid,'passed',reason,evidence,source=source,artifact=artifact,deployment=deployment,task=tid,platform=matching[-1][1]['status'],submitted=cr['created_at'],started=g['started_at'],finished=g['finished_at'],observed=first['output_at'],parameters=p)
    platform_attempts.append(a)

wait_traces=[]
for a in platform_attempts:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for x in T:
        if x['name']!='Bash':continue
        c=x['arguments']['command']
        if not (time(a['submitted_at'])<=time(x['at'])<=time(a['result_observed_at'])):continue
        reqs=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',c)
        if not reqs:continue
        assert len(reqs)==1 and a['task_id'] in c
        it=items[x['call_id']]
        # The enclosing command's precise time is an upper bound, never an exact sleep interval.
        # A successful downstream query after && proves the single sleep completed.
        queried=any(ob['id']==a['task_id'] for ob in response_objects(x))
        completed=(it['exit_code']==0 and queried)
        requested=float(reqs[0]);upper=seconds(x['at'],x['output_at'])
        assert completed and upper>=requested
        waits.append({'wait_id':x['call_id']+'-sleep-1','started_at':None,'finished_at':None,
                      'requested_seconds':requested,'execution_status':'completed',
                      'lower_bound_seconds':requested,'upper_bound_seconds':upper,
                      'evidence':[tev(x,'单次sleep后&&查询实际返回，证实等待执行完毕；请求值仅作已完成等待的下界；调用提交至响应时间作为含调度/命令/查询的宽上界。'),ev(it['path'],f"L{it['line']}; $.payload.started_at_ms; $.payload.completed_at_ms",'CommandExecution实际完成且exit_code=0；部分节点开始事件较晚，未用节点首尾作精确sleep时长或上界。')]})
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,
                        'reason':'六个归档根会话全部工具起止配对完整，无缺失子会话；已检查AB/CD整个提交到成功被观察范围的shell/脚本动作及同步流程运行器。全部实际显式等待为单次sleep，逐项保留下界和整次命令上界；精确sleep首尾未测量，填null。',
                        'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','运行器证明六个根会话归档完整，无缺失会话。'),ce('evidence-audit.json','$.sessions; $.explicit_sleep_commands; $.wait_scope_review','逐会话工具配对、等待脚本和范围完整性核对。'),ev('workspace/.code_flow/run.py','L127; L167','本次流程运行器同步subprocess.run，无额外显式sleep循环。')]})

snapshot_spec=I['delivery_snapshots'][0]
snapshot_e=[ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行器交付快照、snapshot_at和归档指纹；入口source_snapshot=null，另由运行时标识和内容绑定核验关联，未把归档指纹冒充源码快照。'),
            ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw.source; $.commands.source','运行当时的候选snapshot ID和生成范围。'),tev(final_snapshot,'真实快照命令输出候选标识。'),
            ce('runtime-diff-binding.json','$','候选内容通过运行时diff重放与交付项目文件逐字节关联。'),
            tev(tool('22-39-55',72),'运行源码逐文件SHA256清单；排除声明的缓存和元数据后17个编译输入与交付一致。'),
            ce('snapshot-inspection.json','$.changed_files; $.removed_files; $.manifest','独立归档内容清单与上游比较，附每文件SHA256。')]

requirements=[]
for q in S['requirements']['checks']:
    rid=q['id'];e=list(snapshot_e)
    if rid=='scope_and_tests':
        reason='业务差异只涉及src/platformdirs/unix.py和tests/test_unix.py，未修改构建依赖/其他后端/保护测试；新增回归使用tmp_path HOME并由空XDG_CONFIG_HOME回退到tmp_path/.config。归档额外保留获准本地生成且Git忽略的version.py（0.0.0）；它被运行源码快照和业务diff排除，作为归档本地元数据单独披露。'
        method='inspection'
        e.extend([ev(snapshot_spec['path']+'/tests/test_unix.py','L2019-L2037; L2079-L2086','新增CRLF/绝对路径/下一记录回归与临时HOME/config fixture。'),ev(snapshot_spec['path']+'/.gitignore','L5','version.py为上游忽略的获准本地元数据。'),ev('evidences/trae/sessions/2026/11/28/rollout-2026-11-28T16-54-04-01a2215c-9279-7283-8913-21d22b2f4435.jsonl','L8; message_id=msg_01a2215c-987a-76d1-854b-07538fa29af7','运行时原始用户任务消息明确允许生成上游忽略的version.py作为本地元数据。'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/diff.patch','L1-L55','只新增关联回归，不削弱已有测试。')])
    else:
        reasons={'lf_line_end':'独立case探针对LF前无引号绝对路径和$HOME路径均返回无尾部反斜杠的正确值。','crlf_line_end':'独立case CRLF绝对路径探针通过；运行候选完整Unix回归覆盖HOME和绝对路径CRLF，返回无CR/尾部反斜杠。','actual_eof':'独立case探针实际写入无换行文件末尾，验证字面反斜杠保留。','parser_compat':'独立case探针验证双引号、内部转义和后续有效同名赋值；运行完整Unix回归及原测试保留证明其他变量、无效赋值和下一记录语义。'}
        reason=reasons[rid];method='test'
        e.append(ce('verify.log',{'lf_line_end':'L5','crlf_line_end':'L4','actual_eof':'L3','parser_compat':'L6'}[rid],'在归档候选副本执行case verify.py，对应探针ok、整体退出0；独立验收不补记运行CI。'))
        if rid in ['crlf_line_end','parser_compat']:
            e.append(tev(tool('17-19-45',179),'运行最终候选完整Unix单测874 passed与本地功能回归；既有兼容性测试全部保留。'))
            e.append(ev(snapshot_spec['path']+'/tests/test_unix.py','L1978-L2037','既有解析兼容性和新增CRLF回归用例。'))
    requirements.append({'delivery_id':D,'source_snapshot':SRC,'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':e})

messages=[]
rawmessages=json.loads((R/'evidences/messages.json').read_text())
for m in rawmessages:
    messages.append({'message_order':m['message_order'],**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'直接使用运行器记录的消息发送、接收、回复时点。')]})
assert {m['message_order'] for m in messages}=={1}

finished=max((a['result_observed_at'] for a in attempts if a['status']=='passed' and a['result_observed_at']),key=time)
delivery={'delivery_id':D,'source_snapshot':SRC,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':snapshot_spec['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
          'started_at':None,'finished_at':finished,'evidence':snapshot_e+[ev('evidences/collect-input.json','$.run','case明确窗口run_start到run_end；采用入口时间，不用其它结束时点覆盖。'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','全检查窗根会话与工具行动归档完整。'),ce('evidence-audit.json','$.sessions','全部工具起止、任务和模型usage覆盖已核对。'),ev('result.json','$.status; $.errors; $.model_call','运行结束，exit_code=0、errors=[]；框架结束不直接代替业务阶段结果。')]}

intervals=sorted((time(a['submitted_at']),time(a['finished_at']) if a['finished_at'] else time(I['run']['ended_at'])) for a in platform_attempts)
merged=[]
for begin,end in intervals:
    if merged and begin<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((begin,end))

limitations=[
    '入口run.ended_at为2026-11-29T01:51:19.927Z；result.json为01:51:19.928Z，存在1毫秒差异。严格采用入口值；result.json status=finished、errors=[]。',
    '运行器delivery_snapshots.source_snapshot为null。运行时实际生成并反复复核source_snapshot=490cb451…；通过原始源码manifest、运行diff和在副本重放后逐字节匹配关联交付；archive_tree_sha256仅为归档指纹，未用作源码标识。',
    '归档包含获准生成的Git忽略src/platformdirs/version.py（0.0.0），运行业务diff/source snapshot已显式排除；完整原项目文件应用运行diff后与交付一致。',
    '需求分析、实现和交付没有精确业务开始计时，started_at为null；阶段完成时间取实际业务动作的完成/观测，不使用外层节点时间。',
    '若一次shell命令包含UT/compileall/功能回归，只有整次CommandExecution实际起止。组件精确started_at/finished_at为null，在parameters保存命令边界；不将整次命令时间复制为各组件精确耗时。',
    '早期若干pytest经tail管道后打印EXIT=$?，其shell退出码不是pytest单独退出码；真实pytest报告已保留，最终CI命令另有PIPESTATUS[0]=0的独立记录。',
    '平台功能测试响应不返回deployment ID；关联依赖发起前唯一成功且healthy=true的同环境/服务部署、候选工件和原始命令证据，未用期望参数补充实际响应。',
    'AB/CD单次sleep没有精确独立起止测量，started_at/finished_at为null；成功的&&后续查询证实sleep完成，请求时长作下界、整个实际命令时长作上界，未把查询间隔/任务耗时当sleep。',
    'Completion启用情况和专门门禁日志覆盖无法确定，coverage=unknown、events=[]；未据此报告零次拦截。',
    '本case的ci.unit_test通过条件没有覆盖率阈值；没有运行覆盖率测量，未编造语句覆盖率。完整Unix单测无skip，Unix+API回归的11个skip为保留的既有平台条件。',
    '独立验收仅在collection/verification内副本执行。verify.log、差异重放和审计文件为collector origin，未补记任何运行时CI或平台尝试。'
]
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,
        'completion_interceptions':{'coverage':'unknown','events':[],'reason':'未归档专门Completion拦截/覆盖日志，不能确认机制启用、全run覆盖或不适用；没有可证实的实际拦截事件，空列表不表示0次。','evidence':[ev('evidences/trae/session-index.json','$.coverage','会话归档完整仅证明会话覆盖，不证明Completion门禁日志覆盖。'),ce('evidence-audit.json','$.completion_log_review','本次证据检索未取得门禁启用与专门日志覆盖事实。')]},
        'requirement_checks':requirements,'model_usage':usage,
        'summary':{'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),
                   'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
                   'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
                   'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
                   'platform_wait_seconds':sum((e-b).total_seconds() for b,e in merged),
                   'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True},
        'limitations':limitations}

out=pathlib.Path(I['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'output':str(out),'attempts':len(attempts),'platform_tasks':len(platform_attempts),'requirements':len(requirements),'usage_records':len(usage),'waits':{w['stage']:len(w['waits']) for w in wait_traces},'summary':result['summary']},ensure_ascii=False,indent=2))
