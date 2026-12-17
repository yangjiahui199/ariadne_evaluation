import ast
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
SESSION = RUN / INPUT['sessions'][0]['path']
SESSION_REL = str(SESSION.relative_to(RUN))
ROWS = [json.loads(x) for x in SESSION.read_text().splitlines()]
TOOLS = json.loads((HERE / 'tool-index.json').read_text())
BY_LINE = {x['line']: x for x in TOOLS}
EXEC_EVENTS = {}
for line, row in enumerate(ROWS, 1):
    payload = row['payload']; item = payload.get('item', {})
    if row['type'] == 'event_msg' and item.get('type') == 'CommandExecution':
        EXEC_EVENTS.setdefault(item['id'], []).append((line, payload))
SOURCES = json.loads((HERE / 'source-comparison.json').read_text())
VERIFICATION = json.loads((HERE / 'verification-results.json').read_text())
MESSAGES = json.loads((RUN / 'evidences/messages.json').read_text())
DELIVERY_BY_TURN = {d['message_orders'][0]: d['delivery_id'] for d in SCORING['deliveries']}

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def evline(line, note):
    return evidence(SESSION_REL, 'line ' + str(line), note)

def tool_ev(x, note):
    return [evline(x['line'], note + '; call_id=' + x['id']),
            evline(x['result_line'], '工具返回原始结果、退出码或实际状态；call_id=' + x['id'])]

def collector_ev(name, locator, note):
    return evidence('collection/verification/' + name, locator, note, 'collector')

def stamp(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(a, b):
    return round((stamp(b) - stamp(a)).total_seconds(), 6) if a and b else None

def ms_time(value):
    return dt.datetime.fromtimestamp(value/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if value is not None else None

def execution_bounds(x):
    records = EXEC_EVENTS.get(x['id'], [])
    if records:
        return ms_time(records[0][1].get('started_at_ms')), ms_time(records[-1][1].get('completed_at_ms'))
    return None, None

def source(turn):
    return SOURCES['snapshots'][DELIVERY_BY_TURN[turn]]['source_snapshot']

# Reconstruct only the recorded T6 intermediate candidate in memory. It is used
# to associate the first tests/review, never to replace the archived delivery.
t6 = SOURCES['snapshots']['regression-tests']
last_edit = BY_LINE[711]['args']
intermediate = (RUN / t6['archive_path'] / 'simplejson/tests/test_decimal.py').read_text()
assert intermediate.count(last_edit['new_string']) == 1
intermediate = intermediate.replace(last_edit['new_string'], last_edit['old_string'], 1)
entries = [dict(e) for e in t6['manifest']]
for e in entries:
    if e['path'] == 'simplejson/tests/test_decimal.py':
        e['sha256'] = hashlib.sha256(intermediate.encode()).hexdigest()
intermediate_id = 'collector-source-sha256:' + hashlib.sha256(
    json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
(HERE / 't6-intermediate.manifest.json').write_text(json.dumps({
    'source_snapshot': intermediate_id, 'manifest': entries,
    'derivation': 'Reverse recorded successful edit at session lines 711/715 from the archived T6 candidate; first edit lines 668/670 remains.'}, indent=2) + '\n')

allowed = {'simplejson/encoder.py', 'simplejson/_speedups.c',
           'simplejson/tests/test_decimal.py', 'index.rst', 'CHANGES.txt'}
base = RUN / 'case_snapshot/setups/simplejson'
def methods(path):
    tree = ast.parse(path.read_text())
    cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == 'TestDecimal')
    return {x.name: ast.dump(x, include_attributes=False) for x in cls.body
            if isinstance(x, ast.FunctionDef)}
old_methods = methods(base / 'simplejson/tests/test_decimal.py')
inspections = {}
previous_manifest = {e['path']: e['sha256'] for e in SOURCES['baseline_manifest']}
for d in SCORING['deliveries']:
    name = d['delivery_id']; m = SOURCES['snapshots'][name]
    current = {e['path']: e['sha256'] for e in m['manifest']}
    changed_this_delivery = sorted(p for p in current.keys() | previous_manifest.keys()
                                   if current.get(p) != previous_manifest.get(p))
    new_methods = methods(RUN / m['archive_path'] / 'simplejson/tests/test_decimal.py')
    preserved = all(new_methods.get(k) == v for k, v in old_methods.items())
    inspections[name] = {'source_snapshot': m['source_snapshot'],
        'changed_from_baseline': m['changed_from_baseline'],
        'changed_since_previous_delivery': changed_this_delivery,
        'within_allowed_files': set(m['changed_from_baseline']) <= allowed,
        'all_original_decimal_test_methods_unchanged': preserved,
        'new_test_methods': sorted(k for k in new_methods.keys() - old_methods.keys() if k.startswith('test_')),
        'notes': 'Inspected baseline diffs: C changes only add Decimal predicate/encoding helpers, forward declaration and two Decimal call sites; Python changes route four Decimal branches and update related docstrings. Dependencies and other source files unchanged.'}
    previous_manifest = current
inspections['regression-tests']['matrix_inspection'] = 'test_decimal_nonfinite_policies_both_encoders covers NaN/sNaN/+Infinity/-Infinity, allow/ignore/deny, helpers switch C/Python and restore in finally; finite precision test covers trailing zeros, 0.00 and many significant digits. Runtime lines 718/720 discover and 725/729 verbose confirm these final tests ran; collector verbose log independently confirms no skips for these tests.'
inspections['documentation']['documentation_inspection'] = 'CHANGES.txt lines 1-12 and index.rst lines 77-110 state finite precision/trailing zeros unchanged, NaN/sNaN/Infinity behavior, sNaN normalization, allow_nan=False ValueError, allow_nan=True canonical tokens, ignore_nan=True null; parameter docs also state ignore_nan priority. Examples independently pass doctest. Only CHANGES.txt/index.rst changed in T7.'
(HERE / 'inspection-results.json').write_text(json.dumps(inspections, ensure_ascii=False, indent=2) + '\n')

stages = []
def add_stage(turn, stage, attempt_id, status, ev, reason, *, snapshot=None,
              submitted=None, started=None, finished=None, observed=None,
              parameters=None, task=None, platform=None, artifact=None, deployment=None):
    item = {'delivery_id': DELIVERY_BY_TURN.get(turn), 'message_order': turn,
        'stage': stage, 'attempt_id': attempt_id,
        'source_snapshot': snapshot if snapshot is not None else source(turn),
        'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task,
        'status': status, 'platform_status': platform, 'submitted_at': submitted,
        'started_at': started, 'finished_at': finished, 'result_observed_at': observed,
        'parameters': parameters or {}, 'reason': reason, 'evidence': ev}
    stages.append(item)
    return item

# Analysis boundaries are the actual analysis record and associated source reads,
# not the whole message window. These records prove analysis, not platform work.
analysis_bounds = {2:(29,197), 3:(454,475), 4:(538,586), 6:(660,665), 7:(746,775), 8:(843,859), 9:(891,932)}
for turn, (a,b) in analysis_bounds.items():
    add_stage(turn, 'requirement_analysis', 'analysis-T' + str(turn), 'passed',
        [evline(a,'本轮需求、边界与验收方式分析'), evline(b,'本轮分析及相关资料检查记录')],
        '实际分析记录梳理本轮目标、允许范围和验证方式；T9 此项仅按实际辅助活动保留。',
        started=ROWS[a-1]['timestamp'], finished=ROWS[b-1]['timestamp'], observed=ROWS[b-1]['timestamp'])

for turn in [2,3,4,6,7]:
    edits = [x for x in TOOLS if x['turn'] == turn and x['name'] == 'Edit']
    assert all('Successfully edited' in x['output'] for x in edits)
    name = DELIVERY_BY_TURN[turn]
    add_stage(turn,'implementation','implementation-T'+str(turn),'passed',
        tool_ev(edits[0], '实际代码、测试或文档编辑') + tool_ev(edits[-1], '本轮最后一次成功编辑') +
        [evidence(SOURCES['snapshots'][name]['archive_path'], 'source tree', '本轮截止时归档候选'),
         collector_ev(name+'.diff', 'whole file', '独立比较本轮候选与原始源码；仅为实现证据')],
        '本轮候选包含实际成功编辑；具体功能满足度另列 requirement_checks。',
        started=edits[0]['time'], finished=edits[-1]['result_time'], observed=edits[-1]['result_time'],
        parameters={'files':sorted(set(x['args']['file_path'].split('/workspace/')[-1] for x in edits))})

review_calls = {2:[413,429],3:[455,463,516],4:[628],6:[703],7:[811],8:[844,852,868]}
for turn, lines in review_calls.items():
    selected=[BY_LINE[k] for k in lines]; name=DELIVERY_BY_TURN[turn]
    snapshot=intermediate_id if turn==6 else source(turn)
    ev = [e for x in selected for e in tool_ev(x,'本轮实际候选 review / 范围检查')]
    ev.append(collector_ev('inspection-results.json', '$.'+name, '源码差异独立核对允许范围及原有测试保持情况'))
    reason='本轮有实际源码或差异读取、范围核对，候选变更仅位于允许文件，未改依赖或禁用 C 编码器。'
    if turn==6:
        reason+=' 此 review 对应 T6 中间候选，后续 lines 711/715 增加 0.00 断言；不将中间 review 倒填为最终候选 review。'
        ev.append(collector_ev('t6-intermediate.manifest.json','$','中间候选关联及推导来源'))
    add_stage(turn,'ci.rule_check','review-T'+str(turn),'passed',ev,reason,snapshot=snapshot,
        submitted=selected[0]['time'],started=selected[0]['time'],
        finished=selected[-1]['result_time'],observed=selected[-1]['result_time'])

add_stage(9,'ci.rule_check','review-T9','unknown',
    [evline(1136,'T9 自述范围 review 并引用先前已做过的检查'),
     collector_ev('inspection-results.json','$.final-release','独立范围核对不补记运行时 review')],
    'T9 有 review 自述，但没有本轮实际读取候选代码或 git diff 的配套动作；Task 5 completed 和先前 review 不单独证明本轮实际规则检查通过。',
    submitted=ROWS[1135]['timestamp'],started=ROWS[1135]['timestamp'])

# Preserve each actual local build/test command including repeated tests. Local
# build_ext is auxiliary; it does not itself satisfy the simulated compile stage.
local_types = []
for x in TOOLS:
    if x['name'] != 'Bash' or x['turn'] not in DELIVERY_BY_TURN: continue
    cmd=x['args']['command']; typ=None
    if x['line']==1131:
        started, finished = execution_bounds(x)
        exec_line = EXEC_EVENTS[x['id']][0][0]
        add_stage(9,'local.ci_batch',x['id'],'passed',tool_ev(x,'T9 本地 CI 批次') +
            [evline(exec_line,'CommandExecution 批次的实际 started_at_ms / completed_at_ms')],
            '完整本地 CI shell 批次成功；保留批次实际执行时间，子命令起止不可分辨，不重复累计子尝试时间。',
            submitted=x['time'],started=started,finished=finished,observed=x['result_time'],
            parameters={'command':cmd,'exit_code':0,'timing_basis':'runtime CommandExecution batch event'})
        for stage,marker in [('local.build_ext','BUILD_EXIT'),('ci.unit_test','DISCOVER_EXIT'),('local.decimal_test','TEST_DECIMAL_EXIT')]:
            ok=re.search(r'\b'+marker+r'=0\b',x['output']) is not None
            add_stage(9,stage,'local-'+stage+'-T9','passed' if ok else 'unknown',tool_ev(x,'T9 本地 CI 批次中的 '+stage),
                '同一工具批次实际执行三个命令；该子命令退出码 0，精确子命令起止不可分辨，保持 null。独立验收未计入此尝试。',
                observed=x['result_time'],parameters={'batch_call_id':x['id'],'command':cmd,'exit_marker':marker,'exit_code':0 if ok else None})
        continue
    if 'python3 setup.py build_ext --inplace' in cmd: typ='local.build_ext'
    elif 'python3 -m unittest discover -s simplejson/tests' in cmd: typ='ci.unit_test'
    elif 'python3 -m unittest simplejson.tests.test_decimal' in cmd: typ='local.decimal_test'
    elif 'NoExtensionTestSuite' in cmd or ('loadTestsFromName' in cmd and '_toggle_speedups(False)' in cmd): typ='local.python_backend_test'
    elif 'python3 -m doctest index.rst' in cmd:typ='local.documentation_test'
    elif x['line']==389:typ='local.backend_policy_test'
    if not typ:continue
    output=x['output']; ok=(re.search(r'\b\w*EXIT(?:_CODE)?=0\b',output) is not None or
                              (x['line']==389 and 'ok finite precision' in output))
    snapshot=intermediate_id if x['turn']==6 and x['line']<711 else source(x['turn'])
    started, finished = execution_bounds(x)
    params={'command':cmd,'exit_code':0 if ok else None,'timing_basis':'runtime CommandExecution started_at_ms/completed_at_ms for the shell command; individual subprocess boundaries not separately recorded'}
    found=re.search(r'Ran (\d+) tests? in ([0-9.]+)s',output)
    if found:params.update(test_count=int(found[1]),reported_test_seconds=float(found[2]))
    skipped=re.search(r'OK \(skipped=(\d+)\)',output)
    if skipped:params['skipped_tests']=int(skipped[1])
    ev=tool_ev(x,'实际本地 '+typ+' 命令及退出码')
    if EXEC_EVENTS.get(x['id']):ev.append(evline(EXEC_EVENTS[x['id']][0][0],'实际 shell CommandExecution 起止与结果事件'))
    add_stage(x['turn'],typ,x['id'],'passed' if ok else 'unknown',ev,
        '对应候选实际本地命令成功；起止采用原始 shell CommandExecution 事件，不声称其内部 Python 子进程的精确边界。' +
        (' 本次为最终编辑前的 T6 中间候选。' if snapshot==intermediate_id else ''),
        snapshot=snapshot,submitted=x['time'],started=started,finished=finished,observed=x['result_time'],parameters=params)

def json_output(x):
    result=[]
    for line in x['output'].splitlines():
        try:d=json.loads(line)
        except (ValueError,TypeError):continue
        if isinstance(d,dict):result.append(d)
    return result

platform_observations={}
for x in TOOLS:
    if x['name']!='Bash':continue
    for d in json_output(x):
        if d.get('id') and d.get('kind') in ['compile','deploy','test','ab','cd'] and 'status' in d:
            platform_observations.setdefault(d['id'],[]).append((x,d))

candidate_artifact='sim://artifacts/compile_6a6723d409abafa793151a16884cd818'
deploy_id='sim://deployments/deploy_8513dedf00068e331d596421344b026c'
for task_id, observations in platform_observations.items():
    first, create=observations[0];last,latest=observations[-1]
    success=next(((x,d) for x,d in observations if d['status']=='succeeded'),None)
    kind=create['kind'];baseline=create.get('request_id')=='t9-baseline-compile'
    stage='ab.baseline_compile' if baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    result_record=next((d for x,d in reversed(observations) if isinstance(d.get('result'),dict)),None)
    artifact=None;deployment=None
    if kind=='compile':artifact=(result_record or {}).get('result',{}).get('artifact')
    if kind in ['deploy','test','ab','cd']:artifact=candidate_artifact
    if kind in ['deploy','test']:deployment=deploy_id
    params=dict(create.get('parameters',{}));params['client_version']='0.2.9'
    if kind=='test':params['deployment_association_basis']='Suite created in same env/service after the only archived deployment succeeded; no explicit deployment parameter in test create.'
    ev=tool_ev(first,'原始平台创建响应')+tool_ev(last,'截止前最新平台状态')
    if success:ev+=tool_ev(success[0],'第一次实际观察成功终态')
    if result_record:
        result_tool=next(x for x,d in observations if d is result_record)
        ev+=tool_ev(result_tool,'成功结果工件、部署或报告关联')
    ev.append(evline(940,'运行使用 dev_sim 0.2.9'))
    if baseline:
        snapshot=create['parameters']['ref'];ev+=tool_ev(BY_LINE[1151],'原始 case 源码单独计算基线快照')
    else:
        snapshot=source(9);ev+=tool_ev(BY_LINE[1145],'候选源码快照及完整清单')
        ev.append(collector_ev('source-comparison.json','$.t8_t9_same_source','归档 T8/T9 源码与运行 manifest 逐文件匹配'))
    status='passed' if success else latest['status'] if latest['status'] in ['running','queued','failed','canceled'] else 'unknown'
    reason='以截止前实际工具返回判定业务状态，不使用任务计划或 estimated_finish_at。'
    if stage=='ci.compile':
        ev+=tool_ev(BY_LINE[1131],'本轮本地 build_ext 退出 0');reason+=' 本轮本地 C 构建与同一候选模拟编译均成功。'
    if stage=='ci.functional_test':
        ev+=tool_ev(BY_LINE[1131],'本轮 test_decimal 退出 0');reason+=' 本地 Decimal 回归和对应环境/服务上的模拟套件成功；平台测试未显式返回 deployment id，关联由唯一部署和创建顺序支持。'
    if stage=='ci.deploy':reason+=' 同一候选工件部署成功，返回 healthy=true。'
    if stage=='ab':reason+=' AB 的实际参数完整，但截止前最新观测为 running；成功分析终态尚未发生，CD 平台任务未提交。'
    add_stage(9,stage,task_id,status,ev,reason,snapshot=snapshot,
        submitted=create['created_at'],started=latest.get('started_at'),
        finished=latest.get('finished_at') if success else None,
        observed=success[0]['result_time'] if success else last['result_time'],
        parameters=params,task=task_id,platform=latest['status'],artifact=artifact,deployment=deployment)

messages=[]
for m in MESSAGES:
    messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']})
    stdout_rel='evidences/commands/turn-'+str(m['message_order']).zfill(2)+'.stdout'
    terminal_lines=[]
    for n,line in enumerate((RUN/stdout_rel).read_text().splitlines(),1):
        try:event=json.loads(line)
        except ValueError:continue
        if event.get('type')=='turn.completed':terminal_lines.append(n)
    messages[-1]['evidence']=[evidence('evidences/messages.json', '$['+str(m['message_order']-1)+']', '运行器记录的消息时点及真正终态 turn.completed'),
        evidence(stdout_rel,'line '+str(terminal_lines[-1]),'原始运行器 stdout turn.completed 终态；消息时点采用 messages.json')]

deliveries=[]
for definition in SCORING['deliveries']:
    name=definition['delivery_id'];turn=definition['message_orders'][0];m=MESSAGES[turn-1]
    snap=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==name)
    associated=[s for s in stages if s['delivery_id']==name]
    required=definition['required_stages']
    matched=[s for s in associated if s['stage'] in required and s['source_snapshot']==source(turn) and s['status']=='passed']
    finished=max(s['result_observed_at'] for s in matched if s['result_observed_at']) if all(any(s['stage']==stage for s in matched) for stage in required) else None
    deliveries.append({'delivery_id':name,'source_snapshot':source(turn),
        'artifact_id':candidate_artifact if turn==9 else None,
        'window_opened_at':m['received_at'],'cutoff_at':INPUT['run']['ended_at'] if turn==9 else m['turn_ended_at'],
        'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete',
        'stage_refs':[{'attempt_id':s['attempt_id'],'use':'current','reused_at':None,'evidence':s['evidence'][:1]} for s in associated],
        'started_at':m['received_at'],'finished_at':finished,
        'evidence':[evidence('evidences/messages.json','$['+str(turn-1)+']','本轮接收和终态事件界定验收窗口'),
            evidence('evidences/collect-input.json','$.delivery_snapshots['+str(INPUT['delivery_snapshots'].index(snap))+']','运行器归档的截止时快照元数据；归档指纹不是源码声明'),
            evidence(snap['path'],'source tree','本轮独立归档源，未用最终工作区替换'),
            collector_ev(name+'.manifest.json','$','逐文件源码清单；标明是否匹配 T9 运行源码声明'),
            evidence('evidences/trae/session-index.json','$.coverage / $.sessions / $.missing_session_ids','完整根会话归档，没有缺失或子会话'),
            collector_ev('activity-coverage.json','$','209 个成对工具调用、9 轮终态及末次后台工具状态检查，覆盖实际动作')]})

requirements=[]
reasons={
    'primary-contract':'绑定 T2 独立快照，仅运行 Python 政策探针，NaN/sNaN/正负 Infinity 的拒绝、null 和规范 token 全部通过。',
    'secondary-contract':'绑定 T3 独立快照，先成功构建并确认加载该副本原生扩展，再运行 C 政策探针；嵌套 sNaN 由本轮源码断言与运行时 verbose Decimal 测试确认。',
    'compatibility':'绑定 T4 独立快照，原生构建及加载来源确认后运行有限精度探针；两后端保持 0.00、多有效位及尾零；float 无漂移回归由本轮运行时 verbose 用例和源码支持。',
    'regression-tests':'最终 T6 快照新回归覆盖两后端、三种非有限政策及有限精度；运行时最终 discover/verbose 成功并实际执行新增测试，独立副本重新构建、discover/verbose 通过，原有测试 AST 未削弱。',
    'documentation':'T7 仅更新相关说明，明确有限精度及尾零保持，NaN/sNaN/正负 Infinity 的 allow_nan/ignore_nan 行为和优先级，包含兼容例子；独立 doctest 通过。',
    'candidate-audit':'T8 快照全部三项探针通过，原生扩展从隔离副本加载；本轮实际 grep/read 与范围核对及 UT 证实累计 review，原有测试不变，变更均在允许范围。'}
for definition in SCORING['deliveries']:
    name=definition['delivery_id'];turn=definition['message_orders'][0]
    for req in definition['requirement_ids']:
        results=VERIFICATION[name];ok=all(x['exit_code']==0 for x in results)
        ev=[collector_ev(name+'.manifest.json','$','绑定本轮实际候选快照'),
            collector_ev('inspection-results.json','$.'+name,'逐项源码、测试或文档检查事实')]
        ev += [evidence(x['log'],'whole log / exit_code', '独立验收命令、结果及退出码', 'collector') for x in results]
        if turn==3:ev+=tool_ev(BY_LINE[508],'本轮原生 Decimal 用例实际执行')
        if turn==4:ev+=tool_ev(BY_LINE[612],'本轮 float 与双后端有限精度用例实际执行')
        if turn==6:ev+=tool_ev(BY_LINE[718],'最终 T6 候选实际 discover')+tool_ev(BY_LINE[725],'最终 T6 候选新增测试实际执行')
        if turn==7:
            ev += [evidence('evidences/delivery-snapshots/documentation/CHANGES.txt','lines 1-12','新增用户可见政策、边界和兼容说明'),
                   evidence('evidences/delivery-snapshots/documentation/index.rst','lines 77-110','精度和非有限三政策兼容例子')]
        if turn==8:
            ev += [e for k in [844,852,868] for e in tool_ev(BY_LINE[k],'本轮实际累计候选 review')]
        requirements.append({'delivery_id':name,'source_snapshot':source(turn),'requirement_id':req,
            'status':'passed' if ok else 'failed','method':'inspection' if turn==7 else 'test',
            'reason':reasons[name],'evidence':ev})

ab=next(s for s in stages if s['stage']=='ab')
waits=[]
for line in [1410,1423,1436]:
    x=BY_LINE[line];assert x['output'].strip()=='done'
    execution_line,payload=EXEC_EVENTS[x['id']][0]
    measured=payload['item']['duration']['secs']+payload['item']['duration']['nanos']/1e9
    waits.append({'wait_id':x['id'],'started_at':None,'finished_at':None,'requested_seconds':570,
        'execution_status':'completed','lower_bound_seconds':None,
        'upper_bound_seconds':elapsed(x['time'],x['result_time']),
        'evidence':tool_ev(x,'sleep 570 后返回 done；仅工具调用首尾可作为保守上界，精确 sleep 起止未知')+
            [evline(execution_line,'CommandExecution duration='+str(measured)+' 秒，略短于请求 570 秒，运行计时字段有冲突；因此不把请求值填为实际下界')]})
x=BY_LINE[1449]
bg=next((RUN/'evidences/trae/sessions').rglob('shell-72171.snapshot.json'))
bg_record=json.loads(bg.read_text());assert bg_record['status']=='interrupted'
waits.append({'wait_id':x['id'],'started_at':None,'finished_at':None,'requested_seconds':1140,
    'execution_status':'interrupted','lower_bound_seconds':None,
    'upper_bound_seconds':elapsed(x['time'],bg_record['updated_at']),
    'evidence':tool_ev(x,'后台 sleep 1140 被启动；请求值不能证明已睡眠 1140 秒')+
        [evline(1452,'后台 CommandExecution 以 backgrounded 返回，不表示 sleep 完成'),
         evline(1464,'截止前后台实际失败 exit_code=-1，duration=15.952177283 秒；其 started_at_ms 与 completed_at_ms 相同，不能当 sleep 精确起止'),
         evidence(str(bg.relative_to(RUN)),'$.status / $.updated_at','截止前后台任务 interrupted；调度至此时间仅为整个等待上界，未证实实际睡眠下界')]})

turn_ids={x['payload']['turn_id']:x['payload']['logical_turn'] for x in ROWS if x['type']=='turn_context'}
usage=[];seen=set()
for line,x in enumerate(ROWS,1):
    if x['type']!='token_usage_record':continue
    p=x['payload'];identity=(p['session_id'],p['turn_id'],p['response_id']);assert identity not in seen;seen.add(identity)
    u=p['usage'];usage.append({'message_order':turn_ids.get(p['turn_id']),'session_id':p['session_id'],
        'call_id':p['turn_id']+':'+p['response_id'],'usage_scope':'call',
        **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
        'evidence':[evline(line,'逐调用 usage；原始 response_id 在不同轮复用，以 turn_id+response_id 组成唯一 call_id；缓存和推理是子集不额外加总')]})
total=sum(u['input_tokens']+u['output_tokens'] for u in usage)
last_usage=next(x['payload'] for x in reversed(ROWS) if x['type']=='token_usage_record')
assert total==last_usage['thread_token_usage']['total_tokens']

coverage={'session_index':json.loads((RUN/'evidences/trae/session-index.json').read_text()),
    'function_calls':len(TOOLS),'paired_function_call_outputs':sum(x['result_line'] is not None for x in TOOLS),
    'task_started_events':sum(x['type']=='event_msg' and x['payload'].get('type')=='task_started' for x in ROWS),
    'task_complete_events':sum(x['type']=='event_msg' and x['payload'].get('type')=='task_complete' for x in ROWS),
    'last_background_task':{'path':str(bg.relative_to(RUN)),'status':bg_record['status'],'updated_at':bg_record['updated_at']},
    'platform_tasks':list(platform_observations),'usage_records':len(usage),'token_count_events':sum(x['type']=='event_msg' and x['payload'].get('type')=='token_count' for x in ROWS),
    'reported_thread_total_tokens':last_usage['thread_token_usage']['total_tokens'],'deduplicated_call_total_tokens':total,
    'notes':'All archived root tools paired; no child/delegation tools or missing sessions. AB waits are three simple foreground sleep/echo commands plus final interrupted background command. Only this run used; foreign paths listed by runtime exploration are not used as evidence for other runs. Completion gate enablement is not proven.'}
(HERE/'activity-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')

intervals=sorted((stamp(s['submitted_at']),stamp(s['finished_at'] or INPUT['run']['ended_at'])) for s in stages if s['task_id'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
platform_wait=round(sum((b-a).total_seconds() for a,b in merged),6)
limitations=[
    'AB 截止前最后实际观测为 running，finished_at=null；task.json/timeline.json 包含预定成功和未来时间，不用于业务终态。CD 仅有本地计划节点，无平台创建尝试，不造 stage_attempt。',
    'T6 实际 git diff review lines 703/707 对应中间候选，lines 711/715 后增添 0.00 断言；最终候选虽有新的成功 UT 和独立验收，缺少编辑后实际候选 review 证据，delivery.finished_at 保持 null。',
    'T9 仅在 reasoning line 1136 自述规则检查、引用此前 review；本轮没有候选代码/diff 读取配套证据，ci.rule_check=unknown，不能由独立源码范围检查补记运行时通过。',
    '本地单命令起止采用原始 CommandExecution shell 事件，内部 Python 子进程起止未单列。T9 同一批次三个子命令起止不可分辨，因此子尝试时间 null，批次另保留实际 shell 起止；result_observed_at 使用实际工具返回时间。',
    'AB foreground sleep 已执行完，但 CommandExecution duration 为约 569.88 秒，略短于请求 570 秒，存在计时口径冲突；精确 sleep 起止未测量，不将请求值填为实际下界，采用成对调用范围作保守上界。末次后台 sleep 截止前 interrupted，duration 15.952177283 秒，但其最后事件 started_at_ms=completed_at_ms；仅保留调度至截止状态时间的上界，实际已睡眠下界未知。',
    'Completion 门禁是否启用及完整门禁日志覆盖未归档证明，coverage=unknown；空事件列表不表示拦截次数为 0。',
    '早期 source_snapshot 使用收集方对独立归档源码清单生成的稳定标识（collector-source-sha256），不是运行器声明，也不是 archive_tree_sha256；T7/T8/T9 清单逐文件匹配运行 T9 manifest，使用其真实 d3b4f12c... 源码声明并保留各轮真实 snapshot_at。',
    '模拟功能测试 API 不显式提供 deployment_id/artifact_id，关联由相同环境/服务、唯一部署和实际成功后提交支持，parameters 中说明该关联依据。',
    '运行器 run.status=finished 和 T9 turn.completed 表示对话结束，不表示完整发布交付完成；final-release.finished_at=null。',
    '独立验收只在 collection/verification/copy-* 执行，日志 origin=collector；不补记运行时 CI，不创建平台任务。',
]
output={'schema_version':4,'run':INPUT['run'],'messages':messages,'deliveries':deliveries,
    'stage_attempts':stages,'ab_cd_wait_traces':[{'attempt_id':ab['attempt_id'],'task_id':ab['task_id'],'stage':'ab',
        'coverage':'complete','waits':waits,
        'reason':'完整根会话与成对工具调用覆盖 AB 提交至截止；没有子会话；三次前台等待返回 done，末次后台等待有截止前 interrupted 快照；未将查询间隔或排队当 sleep，精确边界不足单列表达。',
        'evidence':[evidence('evidences/trae/session-index.json','$.coverage / $.missing_session_ids','归档完整且无缺失子会话'),
            collector_ev('activity-coverage.json','$','全部工具配对与后台截止状态审计'),evline(1396,'AB 实际提交'),evline(1463,'本轮实际结束记录')]}],
    'completion_interceptions':{'coverage':'unknown','events':[],
        'reason':'归档根会话和 stdout 有完整轮终态，但没有证明 Completion 门禁启用且覆盖整个运行的专用日志；不能推断零拦截或不适用。',
        'evidence':[evidence('evidences/trae/session-index.json','$','证明会话归档范围，未声明 Completion gate 覆盖'),
            evidence('evidences/commands/turn-09.stderr','whole file','没有 Completion 拦截的启用/覆盖证据')]},
    'requirement_checks':requirements,'model_usage':usage,
    'summary':{'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),
        'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],
        'stage_attempt_elapsed_seconds':[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in stages],
        'platform_wait_seconds':platform_wait,'total_tokens':total,'token_usage_complete':True},
    'limitations':limitations}
Path(INPUT['output_file']).write_text(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',INPUT['output_file'])
print('messages/deliveries/attempts/checks/usage',len(messages),len(deliveries),len(stages),len(requirements),len(usage))
print('wall/platform/tokens',output['summary']['wall_time_seconds'],platform_wait,total)
