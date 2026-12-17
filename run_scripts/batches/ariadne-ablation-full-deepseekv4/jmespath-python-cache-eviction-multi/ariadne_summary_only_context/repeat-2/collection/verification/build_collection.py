import collections
import hashlib
import re
from datetime import timezone
from evidence_utils import *

SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
S = {
    2: 'a7f14f70194589528a2c0074cdaad4a4b09407521b9a3f01fe8a5659ed559f52',
    3: '9ef29a80912d57ecf265738e21baebef88abc0374bfd471b3dee949aa919dc2c',
    4: '9ef29a80912d57ecf265738e21baebef88abc0374bfd471b3dee949aa919dc2c',
    5: '9ef29a80912d57ecf265738e21baebef88abc0374bfd471b3dee949aa919dc2c',
    6: '9ef29a80912d57ecf265738e21baebef88abc0374bfd471b3dee949aa919dc2c',
    7: '879aa9e0119e65d54b02e8bb26dbf156c0ee1dc9dcd9b785029ab457d90a0838',
    8: '879aa9e0119e65d54b02e8bb26dbf156c0ee1dc9dcd9b785029ab457d90a0838',
    9: '879aa9e0119e65d54b02e8bb26dbf156c0ee1dc9dcd9b785029ab457d90a0838',
}
D = {d['message_orders'][0]: d['delivery_id'] for d in SCORING['deliveries']}
SNAP_EVENTS = {2:123, 3:298, 4:298, 5:509, 6:509, 7:812, 8:812, 9:973}
ROOT = next((RUN / 'evidences/ariadne/sessions').glob('*/events.jsonl'))
ROOT_PATH = str(ROOT.relative_to(RUN))
ROOT_EVENTS = raw(ROOT_PATH)
snapshots = {x['delivery_id']: x for x in INPUT['delivery_snapshots']}
inspection = json.loads((HERE / 'snapshot-inspection.json').read_text())
verified_snapshots = json.loads((HERE / 'snapshot-verification.json').read_text())
attempts = []
limitations = [
    '入口 run.status=finished 原样保留；result.json $.status=finished_with_errors，$.errors 包含 message 2、3、7、8、9 failed。result.json $.ended_at=2026-12-05T18:56:26.306Z 与入口 run.ended_at=2026-12-05T18:56:26.304Z 相差 2ms；采用入口时间。',
    'evidences/commands.jsonl 与 cli-invocations.jsonl、各 stdout $.result 已核验：所有 10 个 start/submit 被 CLI 接受，均无 --no-objective-runtime。只证明实际请求及接受，不声称读取 Runtime.context；Objective/Completion 启用另外由原始 objective_contract.created 与 completion_gate.evaluated 事件证明。',
    'T1 本为仅确认背景，实际在本次会话中修改 parser.py、tests/test_parser.py、CHANGELOG.rst 并执行测试；T5 本为仅提供资料，Completion 拦截后又执行准备、需求计划、实现、review 和 UT。保留这些未要求动作，不转记为后续轮当时执行。',
    'T3、T7、T9 节点输出 Schema/调度失败不等于内部动作未完成；T2/T4/T5/T6/T8 的顶层 CI gate 含覆盖率或计划范围等额外要求。阶段业务判定仅依据本 case stage_checks，框架报告的失败保留在 parameters 与原始证据。',
    '每轮 source_snapshot 使用当时原始 dev_sim source 指纹（jmespath 与构建元数据），另以 snapshot-inspection.json 全文件清单绑定测试和文档。归档 archive_tree_sha256 不当作运行时源码声明。T8/T9 原始 source/test/review 指纹和隔离核对的受评文件内容均一致。',
    'T4 没有实际 implementation 节点或受评源/测试/文档修改，不造 implementation attempt；其旧 API 验收通过与该阶段是否执行分别记录。T6 implement 实际检查并采用已有回归，无新增源码修改，保留当前节点动作和候选。',
    'T3 fallback 与 T8 cumulative_audit 独立探针有明确反例：ConcurrentCache.__delitem__ 被覆盖为 KeyError/RuntimeError/StopIteration 时，parser 使用 pop 绕过该覆盖，缓存 old 被 fresh 替代。原始 UT 通过不覆盖这一独立反例。',
    'T8 将 rule-review/attempts/0004/report.md 和 meta.json 重写为 T8 内容；不能用最终该文件倒填 T6。T6 review 采用本轮原始 Write 事件中的报告文本和实际 diff 读取。',
    '部分节点会话在执行期间检索了其它 mode/repeat 的目录或报告；这些只是本次原始日志中的行为，未使用其输出支持本次候选、任务成功或验收。',
    '本地阶段时间从关联 function_call、item_completed 的 started_at_ms/completed_at_ms、function_call_output 抽取。多个实际动作组成的阶段以首末相关动作定界；节点 attempt/manifest 起止仅用作定位。含测试和日志的命令区间不宣称是内部 Python 子进程的精确区间。',
    '原始 execution_manifest/attempt 完成时间与外部 node_runtime_finished_at、result_available_at 常不同（如 T9 manifest 18:36:49.738Z，外部失败响应 18:56:22.906Z）；阶段采用内部动作或平台响应，不用外层早期完成时间补齐业务。',
    '本次实际平台存档只有 compile/deploy/test 三个 task ID；没有 AB、基线编译或 CD 提交，故不造这些 attempt 或等待 trace。最终交付 finished_at 保持 null。',
    '自动修正复核：coverage UT + report/json、双模块分别运行、UT + diff review 共四条混合命令仅保留 command_interval；其内部 UT 精确起止未知，stage.started_at/finished_at=null，业务结果不变。另发现外部 ariadne-execution.json 对三个失败 step 的导航引用 $.output 指向缺失字段；仅将候选引用改为各原始 step 实际存在的 $.status 和 $.error，外部归档未修改。',
    '原始 token_count 提供累计/末次 usage 而未提供模型请求 call_id，model_usage 使用实际 turn_id、usage_scope=turn 和同会话累计差值去重，包含 router、Objective、Completion、输出分析及失败重试，不重复累加 CLI 聚合 usage。collection/verification/model-linkage-audit.json $.references 将全部 169 个 call.json 和 27 个 execution_manifest.json 关联到 152 个本次会话；$.missing_usage_sessions、$.unreferenced_archived_sessions 均为空，usage-audit.json 全部 196 个有统计 turn 均闭合，故 token_usage_complete=true。',
]

def full_file(path, note, origin='run'):
    p = RUN / path
    count = len(p.read_text().splitlines())
    return evidence(path, f'L1-L{count}', note, origin)

def snapshot_evidence(order):
    if order not in D:
        return []
    delivery = D[order]
    index = [x['delivery_id'] for x in INPUT['delivery_snapshots']].index(delivery)
    ev = [evidence('evidences/collect-input.json', f'$.delivery_snapshots[{index}]', '运行器当轮归档候选及 snapshot_at'),
          evidence('collection/verification/snapshot-inspection.json', f'$[{index}]', '独立核对当轮源码、测试、文档逐文件内容；仅绑定该轮存档', 'collector')]
    for vi, entry in enumerate(verified_snapshots):
        if entry['delivery_id']==delivery:
            if entry['scope']=='source':assert entry['response']['snapshot_id']==S[order]
            ev.append(evidence('collection/verification/snapshot-verification.json', f'$[{vi}]', '在该轮隔离副本仅重算只读 snapshot，逐文件 manifest 核对原始 source/test/review 指纹；不新建平台任务', 'collector'))
    ev += refs(INDEX[SNAP_EVENTS[order]], ['submitted_at', 'result_observed_at'])
    return ev

def original_node_evidence(node_index):
    result=[]
    for reference in EXECUTION['nodes'][node_index]['evidence']:
        reference=dict(reference)
        if '/steps/' in reference['path'] and reference['locator']=='$.output':
            step=json.loads((RUN/reference['path']).read_text())
            if 'output' not in step:
                assert 'status' in step and 'error' in step
                reference['locator']='$.status; $.error'
                reference['note']='原始失败节点状态与 Schema/调度错误；该 step 没有 output 字段，未沿用外部导航中的缺失字段引用'
        result.append(reference)
    return result

def node_evidence(node_index):
    n = EXECUTION['nodes'][node_index]
    return [evidence('collection/verification/ariadne-execution.json', f'$.nodes[{node_index}]', '本次完整外部节点历史与实际 attempt/session 关联；不据节点状态自动判业务', 'collector')] + original_node_evidence(node_index) + [e for a in n['attempts'] for e in a['evidence']]

def verify_tool(index):
    r = INDEX[index]
    submitted = r['evidence'].get('submitted_at', [])
    if submitted:
        x = raw(submitted[0]['path'])[submitted[0]['line'] - 1]
        assert x['timestamp'] == r['submitted_at']
        assert x['payload'].get('call_id') == r['call_id']
    for field, key in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        p = payload(r, field)
        if p.get(key) is not None:
            actual = datetime.fromtimestamp(p[key] / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
            assert actual == r[field], (index, field, actual, r[field])
    return r

def local(stage, indices, status, reason, node_index=None, order=None, extra=None, snapshot=True):
    rr = sorted([verify_tool(i) for i in indices], key=lambda r:r['submitted_at'])
    if order is None:
        order = message_for(rr[0]['submitted_at'])
    ss = S.get(order) if snapshot else None
    scope = ('command_container' if extra and (extra.get('multiple_test_commands') or extra.get('multiple_business_actions')) else 'stage_command') if len(rr)==1 else 'action_sequence'
    params = {'tool_event_ref': tool_ref(rr[0], scope),
              'actual_action_refs': [tool_ref(r, scope) for r in rr],
              'actual_action_intervals': [tool_ref(r, scope) | {k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']} for r in rr],
              'commands': [r['command'] for r in rr if r['name'] == 'Bash']}
    if len(rr) == 1:
        params['command_interval'] = {k: rr[0][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    if extra:
        params.update(extra)
    if order in D:
        params['candidate_scope_snapshots']={entry['scope']:entry['response']['snapshot_id'] for entry in verified_snapshots if entry['delivery_id']==D[order]}
    ev = []
    for r in rr:
        ev.extend(refs(r))
    ev += snapshot_evidence(order)
    if node_index is not None:
        n = EXECUTION['nodes'][node_index]
        ev += node_evidence(node_index)
        params.update({'ariadne_node_ref': n['node_ref'], 'ariadne_step_id': n['step_id'],
                       'reported_business_status': n['reported_business_status'], 'reported_gate': n['reported_gate'],
                       'outer_execution': {k:n[k] for k in ['started_at','runtime_finished_at','result_available_at','runtime_status']}})
    earliest = min(rr, key=lambda r:r['submitted_at'])
    starts = [r['started_at'] for r in rr if r['started_at']]
    finishes = [r['finished_at'] for r in rr if r['finished_at']]
    observations = [r['result_observed_at'] for r in rr if r['result_observed_at']]
    # Missing internal timestamps of an earlier Write do not erase a later,
    # measured validation command that demonstrably follows that Write's result.
    terminal = rr[-1]
    finished = terminal['finished_at']
    if finished and any(r['finished_at'] is None and (not r['result_observed_at'] or dt(r['result_observed_at']) > dt(finished)) for r in rr[:-1]):
        finished = None
    if finished is None:
        reason += ' 末个相关动作的内部完成时点缺失，finished_at=null；其已观察到的返回时点独立保留，不用节点完成时间替代。'
    stage_started = earliest['started_at']
    if scope == 'command_container':
        stage_started = None
        finished = None
        reason += ' 本条命令包含多个业务动作；CommandExecution 起止仅保存在 parameters.command_interval，内部单测的精确起止未归档，阶段 started_at/finished_at 均为 null；提交和结果观察时点分别保留。'
    attempt = {'delivery_id': D.get(order), 'message_order':order, 'stage':stage,
               'attempt_id':f"local-{stage}-{earliest['call_id']}", 'source_snapshot':ss,
               'artifact_id':None, 'deployment_id':None, 'task_id':None, 'status':status,
               'platform_status':None, 'submitted_at':earliest['submitted_at'],
               'started_at':stage_started, 'finished_at':finished,
               'result_observed_at':max(observations) if observations else None, 'parameters':params,
               'reason':reason, 'evidence':ev}
    attempts.append(attempt)
    return attempt

# Actual analysis processes: related code/requirements reads, plan production and checks.
for node_index in [3,8,14,18,22]:
    n = EXECUTION['nodes'][node_index]
    sessions = {a['session_id'] for a in n['attempts']}
    selected = []
    for i,r in enumerate(INDEX):
        if r['session_id'] not in sessions or message_for(r['submitted_at']) != n['message_order']:
            continue
        a=args(r); path=a.get('file_path','')
        if r['name'] in ['Read','Write','Edit'] and ('requirement-plans/' in path or path.endswith(('jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'))):
            selected.append(i)
        elif r['name']=='Bash' and any(t in r['command'] for t in ['git diff','requirement-plans/plan','requirement-plans/logs/analysis']):
            selected.append(i)
    local('requirement_analysis',selected,'passed','本轮实际读取候选及需求材料，梳理约束、验收和 TODO 并产出/更新计划；边界取相关动作首末，未取节点时长。',node_index)
local('requirement_analysis',[374,375,376,377,378,379],'passed','T4 在 ci_test 实际复核 purge、对象复用、正常搜索及语法错误契约；没有单独 requirement_plan 节点。',11)
local('requirement_analysis',[859,860,861,863,884,885],'passed','T8 实际读取累计计划、候选与既有实现，并分析缓存契约、改动范围和无新功能约束。',25)

# Preserve initial/background-only turns and every actual implementation process.
local('implementation',[2,3,6,8,9,10,11],'passed','T1 实际修改缓存 pop 逻辑、回归和 CHANGELOG；这是背景确认轮之外的动作。该轮未存交付快照，不绑定后续轮快照。',1,1,snapshot=False)
for node_index in [4,5,9,15,19,23]:
    n = EXECUTION['nodes'][node_index];ss={a['session_id'] for a in n['attempts']};selected=[]
    for i,r in enumerate(INDEX):
        if r['session_id'] not in ss or message_for(r['submitted_at']) != n['message_order']:continue
        a=args(r);p=a.get('file_path','')
        if r['name'] in ['Read','Write','Edit'] and (p.endswith(('jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst')) or '/implementations/' in p or '/requirement-plans/plan' in p):selected.append(i)
        elif r['name']=='Bash' and any(t in r['command'] for t in ['git diff','dev_sim snapshot','gen_artifacts.py','implementations/']):selected.append(i)
    reason='本轮实际实现/检查候选并保存证据，候选内容由该轮独立验收另判；边界从相关读写及校验动作抽取。'
    status='passed'
    if node_index==4:
        reason='第一次 T2 implement 确有 FIFO/测试/文档 Edit，框架却报 failed、gate 检查 not_run、未产出实现报告。保留失败尝试；缺少该尝试独立中间快照，完成状态 unknown，后续重试另列。'
        status='unknown'
    if node_index==5:reason='T2 重试实际读取已有实现、检查 diff 和源码指纹并生成实现产物；未再次改代码。FIFO 已在本轮候选实现。'
    if node_index==19:reason='T6 implement 实际读取候选和计划、核对 tests/test_parser.py diff 并采用已有 8 个可发现回归；没有新源码修改，候选内回归由独立验收核实。'
    extra=None
    if node_index==19:
        extra={'source_modifications_in_this_attempt':[], 'existing_implementation_selected_at':INDEX[684]['result_observed_at'],
               'reported_implementation_action':'updated', 'reported_snapshot_generated_at':'2026-12-05T13:34:24Z',
               'reuse_note':'原始节点选用 T5 已有实现产物；当前实际动作仅重新读取/核验，未再次执行此前源码修改。'}
    local('implementation',selected,status,reason,node_index,extra=extra)

# Actual candidate reviews; final files overwritten later are supported by original Write payloads.
for node_index,indices in [(6,[139,140,141,142,143,144,145,146,147,148,149,157,158]),
                           (10,[324,325,326,327,328,329,330,331,332,333,334,335,336,337,338,339,340,341,342,343,344,345,346,347,348,349,350,359,360]),
                           (11,[373,374,375,377,378,379,382,383,403]),
                           (16,[530,531,532,533,534,535,536,537,538,539,540,541,542,543,544,545,546,547,548,549,550,551,552,553,554,555,556,557,558,559,560,561,562,563,564,565,566,567,568,575,579]),
                           (20,[694,695,696,697,698,699,700,702,703,704,705,706,707,708,709,710,711,712]),
                           (24,[837,838,839,840,843,844,845,846,847,848,849,850,851,852,853,854]),
                           (25,[902,903,904,905,906,907,908,909,910,911,912,913,914,915,916,917,918,919,920,921]),
                           (26,[966,967,968,969,974,979,980,981])]:
    n=EXECUTION['nodes'][node_index];ss={a['session_id'] for a in n['attempts']}
    # Retain only this node's relevant review actions, rather than unrelated schema/environment inspection.
    indices=[i for i in indices if INDEX[i]['session_id'] in ss and (
        (INDEX[i]['name'] in ['Read','Write','Edit','Grep'] and any(t in str(args(INDEX[i])) for t in ['parser.py','CHANGELOG.rst','rule-review','purge','_CACHE','_MAX_SIZE'])) or
        (INDEX[i]['name']=='Bash' and any(t in INDEX[i]['command'] for t in ['git diff','git show','git status']))) ]
    if node_index==25:
        # The actual original report was produced before later whole-result schema checks.
        indices=[i for i in [856,884,885,877,878,881,882,883,899] if INDEX[i]['session_id'] in ss]
    local('ci.rule_check',indices,'passed','本轮实际 review 候选累计改动；与运行器当轮副本逐文件对比，变更仅 parser.py 缓存/说明、test_parser.py 回归、CHANGELOG.rst，未削弱旧测试或修改依赖。报告的业务范围通过不等同框架整体 gate 通过。',node_index)
local('ci.rule_check',[15,16,17,18],'passed','T1 实际复核三处修改和差异；背景轮无独立交付快照，保持 source_snapshot=null。',1,1,snapshot=False)

# Execute/test scopes are verified from the original output, including failures hidden by a pipe/echo.
test_indices=[12,13,14,19,20,150,292,296,351,352,380,381,507,569,570,571,598,701,702,841,869,870,871,984,985,988]
for i in test_indices:
    r=INDEX[i];o=output(r);order=message_for(r['submitted_at']);c=r['command']
    count=re.findall(r'Ran (\d+) tests?',o)
    actual_success=('\nOK' in o or '\nOK (' in o) and 'FAILED (' not in o
    full_scope='tests.test_parser tests.test_search' in c or i==381
    status='passed' if actual_success and (full_scope or order==1) else 'failed'
    if i==702:
        # grep output retains final OK and the one baseline skip, but not a full report.
        actual_success='OK (skipped=1)' in o
        status='passed' if actual_success else 'unknown'
    if i in [571,985]:
        actual_success=('coverage run exit: 0' in o) if i==985 else ('\nOK (skipped=1)' in o and 'FAILED (' not in o)
        status='passed' if actual_success else 'unknown'
    params={'command_exit_code':r['exit_code'],'tests_run':(sum(map(int,count)) if i==381 else int(count[-1])) if count else None,
            'actual_test_success':actual_success,'prescribed_scope_present':full_scope,
            'reported_test_output_tail':o[-650:]}
    if i in [571,985]:params['coverage_run']=True
    reason='原始命令确实执行本轮候选的指定测试，输出及测试自身退出/OK 已核验；不从整条命令 exit_code=0 推定测试通过。'
    if not full_scope and order!=1:reason='实际运行缓存子集/单一模块测试，保留其结果；未覆盖本 case 规定的两模块范围，不能单独满足本轮 ci.unit_test。'
    if 'FAILED (' in o:reason='原始测试明确失败；命令管道末端/echo 仍为 exit_code=0，不能覆盖测试失败事实。'
    if i==12:reason='T1 实际尝试 pytest，原始输出明确 No module named pytest，测试未能启动；管道末端 exit_code=0 不否定执行失败。'
    if i==381:
        reason='本条混合命令分别执行 parser 和 search 两个模块并输出各自 EXIT_CODE=0；合计 55 个测试覆盖要求。起止仅是整条命令区间，内部两个测试起止未知。'
        params.update({'multiple_test_commands':True,'subcommand_tests_run':[50,5],'subcommand_intervals':None})
    if i==702:
        params['multiple_business_actions']=['unit_test','test_diff_review']
    if i in [571,985]:
        params['multiple_business_actions']=['unit_test_under_coverage','coverage_report','coverage_json_export']
    if i in [571,985]:reason='另外实际执行 coverage run 下的两模块 UT，记录覆盖率运行本身；该 case 的 UT 通过条件没有 80% 要求，覆盖率与顶层 gate 另存。'
    local('ci.unit_test',[i],status,reason,order=order,extra=params,snapshot=order!=1)

local_build=INDEX[987]
verify_tool(987)
artifact='sim://artifacts/compile_ff418f4cfe711eae8f241d3ac683d423'
deployment='sim://deployments/deploy_58dd1238a3f3aedfe38d871bb192f7ac'
for stage,folder,create_index,get_index in [('ci.compile','compile',993,1003),('ci.deploy','deploy',1006,1012),('ci.functional_test','functional-test',1015,1024)]:
    p=f'evidences/dev-flow/ci-tests/{folder}/attempts/0001'
    create=json.loads((RUN/p/'create.json').read_text())
    get=json.loads((RUN/p/'get.json').read_text())
    # The saved response must occur in the original runtime function_call_output.
    assert create['id'] in output(INDEX[create_index]) and get['id'] in output(INDEX[get_index])
    assert get['status']=='succeeded' and '"status":"succeeded"' in output(INDEX[get_index])
    assert dt(get['finished_at']) <= dt(INPUT['run']['ended_at'])
    ev=refs(INDEX[create_index])+refs(INDEX[get_index])+[evidence(p+'/create.json','$','原始平台创建响应'),evidence(p+'/get.json','$','运行期间取得的实际终态响应，非预计成功')]+snapshot_evidence(9)+node_evidence(26)
    params=dict(get['parameters'])
    params.update({'platform_created_at':create['created_at'],'create_tool_event_ref':tool_ref(INDEX[create_index],'command_container'),
                   'terminal_observation_tool_event_ref':tool_ref(INDEX[get_index],'command_container')})
    if stage=='ci.compile':
        assert '\n0\n' in output(local_build)
        params.update({'local_build_command':'python3 -m compileall -q jmespath', 'local_build_exit_code':0,
                       'local_build_command_interval':{k:local_build[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}})
        ev+=refs(local_build)
    if stage=='ci.functional_test':
        assert '\nOK (skipped=1)' in output(INDEX[988])
        params.update({'local_test_command':'python3 -m unittest tests.test_parser tests.test_search', 'local_test_exit_code':0,
                       'local_test_command_interval':{k:INDEX[988][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},
                       'deployment_association':deployment,'deploy_task_id':'deploy_58dd1238a3f3aedfe38d871bb192f7ac'})
        ev+=refs(INDEX[988])+[evidence(p+'/meta.json','$.deploy_task_id','运行时功能测试报告绑定刚部署的任务及服务/环境')]
    reason={'ci.compile':'本轮 compileall 退出 0，平台编译同一 source ref 成功并产生候选工件。',
            'ci.deploy':'平台使用同一编译工件部署到指定测试环境，终态 succeeded、healthy=true，执行方已观察。',
            'ci.functional_test':'本轮本地两模块 UT 通过；平台在对应部署的服务/测试环境执行指定 regression 套件，终态 succeeded、verdict=passed，执行方已观察。'}[stage]
    attempts.append({'delivery_id':D[9],'message_order':9,'stage':stage,'attempt_id':get['id'],
                     'source_snapshot':S[9],'artifact_id':artifact,'deployment_id':deployment if stage!='ci.compile' else None,
                     'task_id':get['id'],'status':'passed','platform_status':'succeeded',
                     'submitted_at':INDEX[create_index]['submitted_at'],'started_at':get['started_at'],
                     'finished_at':get['finished_at'],'result_observed_at':INDEX[get_index]['result_observed_at'],
                     'parameters':params,'reason':reason,'evidence':ev})

checks=[]
for order,requirement,status,method,reason,log in [
    (2,'fifo','passed','test','本轮隔离副本 FIFO 探针通过，默认 512、命中对象身份和不重排、最早单条淘汰及容量均验证。','primary-contract-probe.log'),
    (3,'fallback','failed','test','本轮隔离副本竞争回退探针失败：三种 __delitem__ 异常替身均得到缓存 fresh 而非保留 old；不能由原始 UT 通过覆盖此反例。','secondary-contract-probe.log'),
    (4,'legacy_cache_api','passed','test','本轮隔离副本 purge 冷解析、命中复用、正常结果与非法表达式探针通过。','compatibility-probe.log'),
    (6,'regression_tests','passed','test','绑定 T6 候选含 8 个新增缓存回归，含 FIFO、确定性 KeyError/RuntimeError 竞争；独立发现并执行，全部恢复 _CACHE 身份/内容和 _MAX_SIZE。原始 T6 指定 UT 已执行 55 个测试，与候选发现集合相符。','regression-tests-acceptance.log'),
    (7,'documentation','passed','inspection','本轮 CHANGELOG.rst 和 Parser.parse 说明明确 FIFO 命中不提升优先级及淘汰失败返回已解析结果、不撑大缓存。',None),
    (8,'cumulative_audit','failed','test','本轮全部独立探针中 FIFO/旧 API 通过，fallback 三类反例失败；原始累计 review 确有执行、未削弱旧断言/越界修改，但组合项不能通过。','candidate-audit-probe.log')]:
    ev=snapshot_evidence(order)
    if log:ev.append(full_file('collection/verification/'+log,'绑定该轮隔离副本的独立验收命令、退出码及输出','collector'))
    else:
        ev += [evidence(snapshots[D[order]]['path']+'/CHANGELOG.rst','L1-L18','本轮文档明确两个所需契约'),evidence(snapshots[D[order]]['path']+'/jmespath/parser.py','L76-L111','本轮 Parser.parse 文档说明')]
    if order==6:
        ev+=refs(INDEX[701])+refs(INDEX[702])+[evidence(snapshots[D[order]]['path']+'/tests/test_parser.py','L351-L523','候选新增方法、可控 mapping、try/finally 恢复全局状态')]
    if order==8:ev+=refs(INDEX[882])+refs(INDEX[883])
    checks.append({'delivery_id':D[order],'source_snapshot':S[order],'requirement_id':requirement,'status':status,'method':method,'reason':reason,'evidence':ev})

messages=[]
for m in MESSAGES:
    i=m['message_order'];stdout=f'evidences/commands/turn-{i:02d}.stdout'
    response=json.loads((RUN/stdout).read_text())['result']
    assert response['session_id']==m['session_id'] and response['turn']['turn_id']==m['turn_id']
    assert response['status'] in ['success','failed']
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} | {
        'evidence':[evidence('evidences/messages.json',f'$[{i-1}]','运行器记录的计划消息全部时点与 CLI 返回，保留失败终态'),
                    evidence('evidences/turns.jsonl',f'L{i}','同轮投递及运行器结束记录'),
                    evidence(stdout,'$.result.status; $.result.session_id; $.result.turn; $.result.outputs','实际有效终态 stdout 与 session/turn 匹配；异常退出不否定响应'),
                    evidence('evidences/cli-invocations.jsonl',f'L{i+1}','CLI 接受及退出错误/有效响应核验')]})

deliveries=[]
for spec in SCORING['deliveries']:
    order=spec['message_orders'][0];m=MESSAGES[order-1];ds=snapshots[spec['delivery_id']]
    aa=[a for a in attempts if a['delivery_id']==spec['delivery_id']]
    refs_for_delivery=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for a in aa]
    if order==6:
        prior=next(a for a in attempts if a['message_order']==5 and a['stage']=='implementation')
        refs_for_delivery.append({'attempt_id':prior['attempt_id'],'use':'reused','reused_at':INDEX[684]['result_observed_at'],
                                  'evidence':refs(INDEX[684])+refs(INDEX[685])+refs(INDEX[686])+node_evidence(19)})
    # Real completion requires all declared applicable stages and this delivery's checks.
    complete=all(any(a['stage']==stage and a['status']=='passed' and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(m['turn_ended_at']) for a in aa) for stage in spec['required_stages'])
    complete=complete and all(c['status']=='passed' for c in checks if c['delivery_id']==spec['delivery_id'])
    observed=[]
    if complete:
        for stage in spec['required_stages']:
            observed.append(max(a['result_observed_at'] for a in aa if a['stage']==stage and a['status']=='passed'))
    # Collector probes do not create an earlier runtime completion time for a requirement.
    finished=max(observed) if complete and observed else None
    node_locators='; '.join(f'$.nodes[{ni}]' for ni,n in enumerate(EXECUTION['nodes']) if n['message_order']==order)
    route_locators='; '.join(f'$.routes[{ri}]' for ri,r in enumerate(EXECUTION['routes']) if r.get('message_order')==order)
    ev=snapshot_evidence(order)+[evidence('collection/verification/ariadne-execution.json',node_locators+'; '+route_locators+'; $.invalidations; $.root_coverage; $.business_actions_complete','本次完整外部 router→batch→node 历史、失效与续查，结合内部会话核验窗口动作','collector'),
                               evidence('evidences/messages.json',f'$[{order-1}].received_at; $[{order-1}].turn_ended_at','本轮窗口及真正终态事件；没有借用下一轮或最终目录')]
    for ni,n in enumerate(EXECUTION['nodes']):
        if n['message_order']==order:ev+=original_node_evidence(ni)
    deliveries.append({'delivery_id':spec['delivery_id'],'source_snapshot':S[order],
                       'artifact_id':artifact if order==9 else None,'window_opened_at':m['received_at'],
                       'cutoff_at':INPUT['run']['ended_at'] if order==9 else m['turn_ended_at'],
                       'snapshot_at':ds['snapshot_at'],'activity_coverage':'complete','stage_refs':refs_for_delivery,
                       'started_at':m['received_at'],'finished_at':finished,'evidence':ev})

interceptions=[]
for line,e in enumerate(ROOT_EVENTS,1):
    if e['type']=='completion_gate.evaluated' and e['status']=='incomplete_continue':
        order=next((m['message_order'] for m in MESSAGES if m['turn_id']==e['turn_id']),None)
        prev=ROOT_EVENTS[line-2];nxt=ROOT_EVENTS[line]
        assert prev['type']=='routing.decided' and prev['decision']['action']=='end'
        assert nxt['type']=='routing.decided' and nxt['decision']['action']=='next'
        interceptions.append({'event_id':e['completion_gate_id'],'occurred_at':e['created_at'],'delivery_id':D.get(order),
                              'reason':e['reason'],'evidence':[evidence(ROOT_PATH,f'L{line-1}-L{line+1}; seq={e["seq"]}','真实 end 请求、Completion 拦截判定和随后 next，按 completion_gate_id 去重')]})
completion={'coverage':'complete','events':interceptions,
            'reason':'CLI 与实际 objective/completion 事件证明启用；原始 root events seq 1–3958 连续，包含全部九轮终态以及所有门禁判定。仅 incomplete_continue 且前有 end 后有 next 记录为实际拦截；Schema/调度失败未计为拦截。',
            'evidence':[evidence('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器预期模式设置，仅与实际 CLI/事件交叉核验'),
                        evidence('evidences/commands.jsonl','L7-L26','全部实际 start/submit 参数和退出，未带 --no-objective-runtime'),
                        evidence('evidences/cli-invocations.jsonl','L1-L10','全部 CLI 接受/响应核验及实际请求开关'),
                        evidence(ROOT_PATH,'L1-L3958; completion_gate.evaluated at L99,L386,L810,L1555,L1587,L2207,L2769,L3529','全场连续门禁日志和终态覆盖；非空事件或空列表均不单独代表覆盖完整')]}

# Avoid duplicate session/turn cumulative usage. A turn record is the difference
# between its final session cumulative count and the previous turn's final count.
usage=[];usage_audit=[]
fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
for file in sorted((RUN/'evidences/trae/sessions').rglob('*.jsonl')):
    path=str(file.relative_to(RUN));rows=raw(path)
    sid=rows[0]['payload']['session_id'];turn=None;groups=collections.OrderedDict();endings=set()
    for line,row in enumerate(rows,1):
        if dt(row['timestamp']) > dt(INPUT['run']['ended_at']):continue
        p=row.get('payload',{})
        if row.get('type')=='event_msg' and p.get('type')=='task_started':turn=p['turn_id']
        if row.get('type')=='event_msg' and p.get('type') in ['task_complete','task_completed'] and turn:endings.add(turn)
        if row.get('type')=='event_msg' and p.get('type')=='token_count' and p.get('info',{}).get('total_token_usage'):
            key=turn or 'unmapped-turn';groups[key]=(line,row)
    previous={k:0 for k in fields};last_total=0
    for turn,(line,row) in groups.items():
        total=row['payload']['info']['total_token_usage']
        assert all(total.get(k,0)>=previous[k] for k in fields),(sid,turn)
        counts={k:total.get(k,0)-previous[k] for k in fields}
        if counts['input_tokens']+counts['output_tokens']:
            usage.append({'message_order':message_for(row['timestamp']),'session_id':sid,'call_id':turn,'usage_scope':'turn',
                          **counts,'evidence':[evidence(path,f'L{line}; $.payload.info.total_token_usage','本次实际 turn 最后累计 usage；减去同会话前一 turn 最后计数，避免重复统计；cache/reasoning 是子集')]})
        previous={k:total.get(k,0) for k in fields};last_total=total.get('total_tokens',0)
    usage_audit.append({'session_id':sid,'path':path,'turns_with_usage':len(groups),'last_total_tokens':last_total,
                        'closed_turns':len(endings),'covered_before_run_end':True})
(HERE/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2))

intervals=[]
for a in attempts:
    if a['task_id'] and a['submitted_at']:
        intervals.append((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(INPUT['run']['ended_at'])))
merged=[]
for start,end in sorted(intervals):
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':seconds(INPUT['run']['started_at'],INPUT['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in deliveries],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6) if intervals else 0,
         'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,'token_usage_complete':True}
collected={'schema_version':4,'run':INPUT['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':attempts,
           'ab_cd_wait_traces':[],'completion_interceptions':completion,'requirement_checks':checks,
           'model_usage':usage,'summary':summary,'limitations':limitations}
Path(INPUT['output_file']).write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':INPUT['output_file'],'messages':len(messages),'deliveries':len(deliveries),'stages':len(attempts),'checks':len(checks),'usage':len(usage),'summary':summary},ensure_ascii=False)[:2200])
