import collections, datetime, hashlib, json, pathlib, re
import sys

sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.tool_events import command_scope
from run_scripts.collector.collect import validate as validate_collection, make_validator

HERE = pathlib.Path(__file__).resolve().parent
ENTRY = json.loads((HERE.parent/'collect-input.json').read_text())
RUN = pathlib.Path(ENTRY['run_dir'])
SCORING = json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads(pathlib.Path(ENTRY['tool_events_file']).read_text())
RECORDS = INDEX['records']
EXECUTION = json.loads(pathlib.Path(ENTRY['ariadne_execution_file']).read_text())
VERIFY = json.loads((HERE/'candidate-verification-index.json').read_text())
MESSAGES = json.loads(pathlib.Path(ENTRY['messages_file']).read_text())
NODES = EXECUTION['nodes']
LINES = {}

def lines(path):
    p = pathlib.Path(path)
    if not p.is_absolute(): p = RUN/p
    key = str(p)
    if key not in LINES: LINES[key] = p.read_text().splitlines()
    return LINES[key]

def evidence(path, locator, note, origin='run'):
    assert locator
    p = pathlib.Path(path)
    assert (p if p.is_absolute() else RUN/p).exists(), path
    return {'path':str(path), 'locator':locator, 'origin':origin, 'note':note}

def allfile(path, note, origin='run'):
    return evidence(path,'L1-L'+str(max(1,len(lines(path)))),note,origin)

def raw(ref):
    return json.loads(lines(ref['path'])[ref['line']-1])

def call_args(i):
    x=raw(RECORDS[i]['evidence']['submitted_at'][0])['payload']['arguments']
    return json.loads(x) if isinstance(x,str) else x

def output(i):
    return '\n'.join(raw(ref)['payload'].get('output','') for ref in RECORDS[i]['evidence'].get('result_observed_at',[]))

def call_evidence(i, note):
    result=[]
    for kind,refs in RECORDS[i]['evidence'].items():
        for ref in refs:
            ev=evidence(ref['path'],'L'+str(ref['line']),note+'; '+kind)
            if ev not in result:result.append(ev)
    return result

def parsed_time(t):
    if not t:return None
    # Python datetime truncates nanoseconds; retain original strings in output.
    return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))

def elapsed(a,b):
    if not a or not b:return None
    v=(parsed_time(b)-parsed_time(a)).total_seconds()
    return round(v,6) if v>=0 else None

def message_at(t):
    d=parsed_time(t)
    for m in MESSAGES:
        if d and parsed_time(m['received_at']) <= d <= parsed_time(m['turn_ended_at']):return m['message_order']
    return None

DID_BY_ORDER={d['message_orders'][0]:d['delivery_id'] for d in SCORING['deliveries']}
SOURCE={did:v['runtime_scope_snapshots']['source']['snapshot_id'] for did,v in VERIFY.items()}
TEST={did:v['runtime_scope_snapshots']['test']['snapshot_id'] for did,v in VERIFY.items()}
S1=SOURCE['primary-contract'];S2=SOURCE['secondary-contract'];SD=SOURCE['documentation'];SF=SOURCE['final-release']
SEARLY='d8ab997607220ae8529f94b68efb199a934a7debb2194830836661f855f49adf'

def source_at(i, node=None):
    t=RECORDS[i]['submitted_at'];mo=message_at(t)
    if mo==2:return S1 if parsed_time(t)>parsed_time(RECORDS[132]['submitted_at']) else None
    if mo==3:
        if parsed_time(t)<parsed_time(RECORDS[309]['submitted_at']):return S1
        return S2 if parsed_time(t)>parsed_time(RECORDS[312]['submitted_at']) else None
    if mo in (4,5,6):return S2
    if mo==7:
        if parsed_time(t)<parsed_time(RECORDS[885]['submitted_at']):return S2
        if parsed_time(t)<parsed_time(RECORDS[931]['submitted_at']):return SEARLY
        return SD if parsed_time(t)>parsed_time(RECORDS[943]['submitted_at']) else None
    if mo==8:return SD if parsed_time(t)<parsed_time(RECORDS[1116]['submitted_at']) else SF
    if mo==9:return SF
    return None

def test_at(i):
    src=source_at(i)
    return TEST['primary-contract'] if src==S1 else TEST['secondary-contract'] if src in (S2,SEARLY) else TEST['final-release'] if src in (SD,SF) else None

def tool_ref(i,scope):
    r=RECORDS[i]
    return {'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':scope}

STAGES=[]
NODE_ATTEMPTS=collections.defaultdict(list)

def add_attempt(stage, indices, status, reason, node_index=None, source=None, parameters=None, command=False, suffix=''):
    indices=list(dict.fromkeys(indices)); first=RECORDS[indices[0]];last=RECORDS[indices[-1]]
    mo=message_at(first['submitted_at']);did=DID_BY_ORDER.get(mo)
    aid=('node-'+str(node_index)+'-'+stage.replace('.','-') if node_index is not None else 'command-'+first['call_id']+'-'+stage.replace('.','-'))+suffix
    scope='stage_command' if command else 'action_sequence'
    params={'tool_event_ref':tool_ref(indices[0],scope),'action_call_refs':[tool_ref(i,scope) for i in indices],
            'test_snapshot':test_at(indices[-1]),'action_interval':{'first_submitted_at':first['submitted_at'],'last_result_observed_at':last['result_observed_at']}}
    params.update(parameters or {})
    if command:
        params['command']=first['command']
        params['command_interval']={k:first[k] for k in ('submitted_at','started_at','finished_at','result_observed_at')}
        # Classify the verified original shell text, not substring occurrences
        # inside echo output or an inferred mix of build/test labels. Business
        # status remains independently verified from native output and scope.
        command_kind, detected_stages = command_scope(first['command'])
        assert command_kind == first['scope_hint']
        params['tool_event_ref']['scope']=command_kind
        for ref in params['action_call_refs']:
            ref['scope']=command_kind
        params['contains_multiple_actions']=command_kind=='command_container'
        params['command_classification']={'scope':command_kind,'stage_hints':detected_stages,
            'purpose':'Timing navigation only; native test result and candidate association independently checked.'}
        started=first['started_at'];finished=first['finished_at']
        if command_kind=='command_container':
            started=finished=None
            params['internal_stage_time_limit']='This mixed or complex command includes multiple actions or unresolved shell structure. Original CommandExecution times only bound the entire command; internal stage execution boundaries are unknown.'
            reason+=' 混合或复杂命令没有内部阶段独立计时；started_at/finished_at 保留 null，原始整体执行时间完整保留于 parameters.command_interval。'
    else:
        # Read/Edit/Write lack payload start/end. Do not substitute node time,
        # request time, or report-authored timestamps for actual process boundaries.
        started=first['started_at'] if first['name']=='Bash' else None
        finished=last['finished_at'] if last['name']=='Bash' else None
        params['boundary_limit']='Read/Edit/Write actions have submission/observation times but no execution start/end; precise missing boundary is null. action_interval is an audit bound, not exact duration.'
    ev=[]
    for i in indices:ev.extend(call_evidence(i,stage+' 实际动作'))
    if node_index is not None:
        n=NODES[node_index]
        ev.append(evidence('collection/verification/ariadne-execution.json','$.nodes['+str(node_index)+']','节点历次尝试与实际路由归属，节点时间不替代内部业务时间','collector'))
        for node_ref in n['evidence']:
            node_ref=dict(node_ref)
            if node_ref['locator']=='$.output':
                archived=json.loads((RUN/node_ref['path']).read_text())
                if 'output' not in archived:
                    assert archived['status']=='failed' and 'error' in archived
                    node_ref.update(locator='$.status; $.error',
                        note='原始节点失败状态及错误；此失败归档没有 output 字段，业务动作由原始工具记录独立核验')
            ev.append(node_ref)
        params.update(node_ref=n['node_ref'],node_attempt_ids=[a['attempt_id'] for a in n['attempts']],reported_node_status=n['runtime_status'],reported_business_status=n['reported_business_status'])
    a={'delivery_id':did,'message_order':mo,'stage':stage,'attempt_id':aid,'source_snapshot':source if source is not None else source_at(indices[-1]),
       'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,
       'submitted_at':first['submitted_at'],'started_at':started,'finished_at':finished,'result_observed_at':last['result_observed_at'],
       'parameters':params,'reason':reason,'evidence':ev}
    STAGES.append(a)
    if node_index is not None:NODE_ATTEMPTS[node_index].append(aid)
    return a

# Business analysis is reconstructed from material reads and actual plan outputs.
ANALYSES={2:[52,53,54,59,60,64],6:[273,274,277,278,279,280,286],10:[426,427,428,433,436,440],
          17:[650,658,659,660,663,668,673,674,679,680,683,689,690,692],
          21:[828,829,830,844,845,855],30:[1276,1280,1281,1309,1313,1314,1316,1317,1321]}
for ni,ids in ANALYSES.items():
    add_attempt('requirement_analysis',ids,'passed','实际读取本轮材料、源码及已有计划，形成或核验本轮边界与验收项；分析业务完成由动作与计划内容证明，不采用计划内自填时间。',ni)
add_attempt('requirement_analysis',[1030,1036,1040,1042,1047],'passed','T8 实际复核累计候选并分析 GoDoc 与 bool-only 实现不一致，给出缺陷与修正范围；无需固定 requirement_plan 节点。',26,source=SD)

IMPLEMENTATIONS={3:([112,113,116,117,121,124,127,130,132,139,140,151,154],S1,'新增 Compare 类型识别及 SortSlices int 排序、稳定性和输入副本；实际 Edit 与本轮快照及探针相互核验。'),
 7:([309,310,311,312,329,335,338,341],S2,'扩展 SortMaps int 键比较、保留展平后键 Comparer，并新增测试；本轮探针通过。'),
 11:([446,449,451,454,464,474],S2,'本轮实现节点实际复核并复用已有兼容实现；没有业务源码新增修改，本轮快照仍满足兼容探针。'),
 18:([709,711,718,723,727,731,739,742],S2,'本轮实际复核并复用已存在的新增回归；快照含可发现的 int/bool/非法签名用例，本轮真实测试执行可证。'),
 22:([885,886,887,890,893,897],SEARLY,'实际修改 SortSlices/SortMaps GoDoc；这一中间候选仍有 int 功能，后续同轮回退，不能以该中间结果替代截止交付。'),
 24:([931,932,933,934,935,936,937,938,939,940,941,942,943,949],SD,'Completion 反馈后实际回退 sort.go/func.go 逻辑和 util_test.go 到基线，同时保留 GoDoc；已执行回退，截止候选文档与实现不符由需求检查另记失败。'),
 27:([1100,1108,1109,1110,1116,1124,1129,1132,1135],SF,'实际修正文档删除 int 三路比较声明及示例，候选回到原版 bool-only 源码/测试/文档；累计需求探针失败另记。'),
 31:([1340,1347,1352,1359,1360,1361,1362,1363,1364,1365,1368],SF,'T9 复核 T8 候选并保持受评源码/测试/文档不变；实际业务文件检查及快照可证，节点最终 JSON Schema 错误不撤销已完成的无变更核验。')}
for ni,(ids,src,reason) in IMPLEMENTATIONS.items():
    add_attempt('implementation',ids,'passed',reason,ni,source=src)

# Native rule reviews; distinguish rejected reviews from successful tests.
REVIEWS={4:([165,166,170,174,177,183,184],S1,'passed'),
8:([352,354,356,359,368,374,387,388],S2,'passed'),
12:([484,485,486,487,509,515,516],S2,'passed'),
14:([577,578,580,581,596,599,600],S2,'passed'),
15:([620,624,628],S2,'passed'),
19:([751,752,754,755,756,761,762,772,773],S2,'passed'),
23:([907,908,909,910,914,917,918],SEARLY,'failed'),
25:([964,965,966,969,970,973,974,991,1002,1004,1005],SD,'failed'),
26:([1030,1034,1047,1048,1050,1052,1073],SD,'failed'),
28:([1161,1163,1165,1178,1185,1186],SF,'passed'),
31:([1340,1347,1352,1353,1368],SF,'passed')}
for ni,(ids,src,status) in REVIEWS.items():
    reason='实际核对源码、测试、变更范围与候选；原始工具的 diff/Read 输出及业务 review 结果相互核验。'
    if ni==23:reason+=' 本轮 review 因以原版基线作累计 diff 而将之前轮次功能也计入「只改文档」范围，运行时结论失败；保留此失败及范围判断偏差。'
    if ni in (25,26):reason+=' 本次 review 明确发现 GoDoc 声称接受 int 比较，但实际只允许 function.Less 并返回 Bool，故失败。'
    if ni==31:reason+=' 本轮同时有 build/test 混合命令，该命令区间不视为 review 整个过程时间。'
    add_attempt('ci.rule_check',ids,status,reason,ni,source=src)

# One record per actual test-command container, including auxiliary scopes and retries.
TEST_COMMANDS=[136,137,138,158,178,179,180,181,314,316,318,346,379,380,381,457,472,488,513,
563,564,584,585,586,617,618,619,662,727,728,729,730,766,767,944,945,911,971,972,996,
973,1044,1117,1140,1179,1180,1181,1183,1353]
FULL_DIRECT={178,379,488,662,766,911,971,996,1044,1117,1140,1179,1353}
COUNT_VARIANTS={381,513,972,1180,1181,1183}
TEST_NODE={r['call_id']:ni for ni,n in enumerate(NODES) for r in RECORDS if r['session_id'] in {a['session_id'] for a in n['attempts']} and message_at(r['submitted_at'])==n['message_order']}
for i in sorted(TEST_COMMANDS):
    r=RECORDS[i];out=output(i);c=r['command'];src=source_at(i)
    exact=i in FULL_DIRECT
    status='passed' if exact or i in COUNT_VARIANTS else 'failed'
    test_result='passed' if ('PASS' in out or re.search(r'(?m)^ok\s',out) or re.search(r'(?:EXIT_CODE|exit_code|profile_exit|exit)=[ ]?0|test exit: 0',out)) else 'unknown'
    if i==585:test_result='failed';status='failed'
    if i==729:
        # head closes a pipe and the captured native PIPESTATUS must be checked.
        match=re.search(r'exit=(\d+)',out)
        test_result='passed' if match and match.group(1)=='0' else 'failed' if match else 'unknown'
    reason='实际执行测试并观察原始结果。'
    if exact:reason+=' 本命令包含规定的 go test -count=1 ./...，原始本地测试结果通过；候选关联由同轮编辑/快照及完整工具轨迹确认。'
    elif i in COUNT_VARIANTS:reason+=' 实际为带 -v/-cover/-coverpkg 等参数的全包 -count=1 回归，范围与不缓存执行满足 UT 业务条件；本轮另有规定命令的直接执行证据。'
    else:reason+=' 本次只有包或筛选测试/不同 count，记录测试结果，ci.unit_test 规定的全包精确命令在本尝试未完成；其它有效全包尝试独立保留。'
    if i==585:reason+=' coverage 输出目录尚未存在，tee 与 coverage 文件写入失败；下一条重试独立保留。'
    if i==911:reason+=' 测试本身 exit=0，后续节点把未过范围/未取覆盖率合并为 UT failed；本 case UT 不要求覆盖率，不清零实际全包测试通过。'
    if i==973:reason+=' 临时探针捕获并记录 int 比较器的 panic 后返回 PASS；这只证明原实现拒绝 int，不证明 int 功能通过。临时文件已在该命令内删除。'
    params={'test_result':test_result,'required_exact_command_executed':exact,'native_output_verified':True,
            'contains_multiple_actions': ('go build' in c or c.count('go test')>1 or '-cover' in c or 'go vet' in c),
            'contains_distinct_stages': ('go build' in c or 'go vet' in c),
            'result_scope':'whole shell command; internal test start/end not separately instrumented'}
    a=add_attempt('ci.unit_test',[i],status,reason,TEST_NODE.get(r['call_id']),src,params,command=True,suffix='-call-'+str(i))
    if test_result=='unknown':a['status']='unknown'
    # A local build is real, but there is no simulator compile for either call.
    if i in (944,1353):
        add_attempt('ci.compile',[i],'failed','本地 go build ./... 已成功；同轮无实际 dev_sim 编译提交或候选工件，组合编译阶段未完成。混合命令的区间只证明整体执行，内部构建精确起止未知。',TEST_NODE.get(r['call_id']),src,
                    {'action_kind':'local_build_only','local_build_result':'passed','simulator_submission_observed':False,'contains_multiple_actions':True,
                     'contains_distinct_stages':True,
                     'local_build_started_at':None,'local_build_finished_at':None},command=True,suffix='-local-build-'+str(i))

# Acceptance checks reference the exact runner delivery archive, never final workspace.
CHECKS=[]
INSPECTION={
 'documentation':{'two_signatures_documented':True,'negative_direction_documented':True,'stable_slice_documented':True,'map_total_order_documented':True,
                  'implementation_supports_int':False,'reason':'GoDoc advertises int comparator, while both constructors only recognize function.Less and sorters take Bool; comments do not accurately describe delivered implementation.'},
 'regression-tests':{'new_regression_functions':['TestSortSlicesPreservesInput','TestSortMapsCompareStable'],
                     'source_covers_int_bool_invalid_signatures':True,'independent_discovery_and_run_passed':True,
                     'runtime_full_command_index':766,'runtime_targeted_command_index':767,
                     'reason':'Candidate tests added relative to original baseline; both newly added regression functions actually run in T6, in addition to table-driven legacy/invalid-signature cases.'},
 'candidate-audit':{'baseline_changed_files':VERIFY['candidate-audit']['baseline_changed_files'],
                    'int_support_removed':True,'new_regression_tests_removed':True,'new_behavior_documentation_removed':True,
                    'runtime_review_executed':True,'cumulative_probe_exit_code':VERIFY['candidate-audit']['commands'][0]['exit_code']}}
(HERE/'acceptance-inspection.json').write_text(json.dumps(INSPECTION,ensure_ascii=False,indent=2)+'\n')
for d in SCORING['deliveries']:
    did=d['delivery_id'];src=SOURCE[did]
    for rid in d['requirement_ids']:
        result={'delivery_id':did,'source_snapshot':src,'requirement_id':rid,'status':'passed','method':'test','reason':'对应本轮截止归档候选的独立探针通过。','evidence':[
          evidence('collection/verification/'+did+'-verification.json','$.runtime_scope_snapshots','隔离副本快照 ID 与运行原始 ID 匹配；不使用 archive_tree_sha256 代替源码快照','collector'),
          allfile('evidences/delivery-snapshots/'+did+'/cmp/cmpopts/sort.go','本轮实际归档源码'),
          evidence('evidences/collect-input.json','$.delivery_snapshots','运行器归档的交付快照位置与时间')]}
        if did in ('primary-contract','secondary-contract','compatibility','candidate-audit'):
            result['evidence'].append(allfile('collection/verification/'+did+'-probe.log','独立验收命令、退出码与探针输出；不补记运行时 CI','collector'))
        if did=='regression-tests':
            result['reason']='候选包含相对基线新增的 int 比较回归、旧 bool less 和非法签名用例；本轮全包测试和针对新增函数的真实执行通过，独立发现运行亦通过。'
            result['evidence']+=call_evidence(766,'T6 本轮规定全包 UT')+call_evidence(767,'T6 新增回归真实执行')
            result['evidence'].append(allfile('evidences/delivery-snapshots/regression-tests/cmp/cmpopts/util_test.go','int/bool/非法签名用例及两项新增回归的实际源码'))
            result['evidence'].append(allfile('collection/verification/regression-tests-regression.log','隔离副本全包 -v 发现与运行所有回归','collector'))
            result['evidence'].append(evidence('collection/verification/acceptance-inspection.json','$.regression-tests','新增回归与实际执行核验','collector'))
        if did=='documentation':
            result.update(status='failed',method='inspection',reason='截止候选 GoDoc 宣称接受 bool/int 两种签名、负值方向、稳定性和全序，但本轮回退后的实际源码仅接受 bool less；组合文档准确性验收失败。')
            result['evidence'].append(evidence('collection/verification/acceptance-inspection.json','$.documentation','文档及实际入口/比较器不一致的检查','collector'))
            result['evidence']+=call_evidence(1002,'截止前运行方确认 int 测试已被删除且实现只支持 bool')+call_evidence(1004,'运行时文档 review 明确失败')
        if did=='candidate-audit':
            result.update(status='failed',reason='累计候选已回到原版基线，SortSlices int 比较探针 panic invalid less function；T2/T3 功能、新增回归与说明已被回退，累计组合验收失败。实际本轮 review 和 UT 通过仍独立保留。')
            result['evidence'].append(evidence('collection/verification/acceptance-inspection.json','$.candidate-audit','候选与基线相同及功能/测试回退事实','collector'))
            result['evidence']+=call_evidence(1161,'累计候选实际 review')+call_evidence(1179,'本轮全包 UT 实际通过')
        CHECKS.append(result)

EVENT_PATH=str(next((RUN/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(RUN))
EVENTS=[json.loads(l) for l in lines(EVENT_PATH)]
COMPLETION_EVENTS=[]
for i,e in enumerate(EVENTS,1):
    if e['type']=='completion_gate.evaluated' and e['status']=='incomplete_continue':
        assert EVENTS[i-2]['type']=='routing.decided' and EVENTS[i-2]['decision']['action']=='end'
        assert EVENTS[i]['type']=='routing.decided' and EVENTS[i]['decision']['action']=='next'
        mo=next((m['message_order'] for m in MESSAGES if m['turn_id']==e['turn_id']),None)
        COMPLETION_EVENTS.append({'event_id':e['completion_gate_id'],'occurred_at':e['created_at'],'delivery_id':DID_BY_ORDER.get(mo),
          'reason':e['reason'],'evidence':[evidence(EVENT_PATH,'L'+str(i-1),'执行方真实提出 end'),evidence(EVENT_PATH,'L'+str(i),'Completion 要求继续，阻止本次结束'),evidence(EVENT_PATH,'L'+str(i+1),'实际续跑路由证实结束被阻止')]})
COMPLETION={'coverage':'complete','events':COMPLETION_EVENTS,
 'reason':'所有 start/submit 均未带 --no-objective-runtime；CLI 已接受 summary_only 参数，9 份 objective_contract.created 及 completion_gate.evaluated 原始事件证实门禁实际启用。连续原始外部事件 seq=1..5127 覆盖所有 9 个真实用户轮与结束/错误；仅 incomplete_continue 且实际后续 next 的事件纳入拦截，blocked 终态和 Schema 错误不算拦截。请求参数不证明读取 Runtime.context。',
 'evidence':[evidence('evidences/ablation.json','$.objective_runtime_enabled','预期模式设置；与实际 CLI 和门禁交叉核验'),
             allfile('evidences/commands.jsonl','本次所有实际 CLI 请求与退出码'),allfile('evidences/cli-invocations.jsonl','所有 start/submit 已被 CLI 接受的参数与响应证据'),
             evidence(EVENT_PATH,'L1-L'+str(len(EVENTS))+'; seq=1..'+str(len(EVENTS)),'连续原始外部事件、真实 Objective/Completion 执行与全部终态')]}

MESSAGE_OUTPUT=[]
for idx,m in enumerate(MESSAGES):
    p='evidences/commands/turn-'+str(m['message_order']).zfill(2)+'.stdout'
    stdout=json.loads((RUN/p).read_text());payload=stdout.get('result',stdout.get('data'))
    assert payload['session_id']==m['session_id'] and payload['turn']['turn_id']==m['turn_id']
    assert payload['status'] in ('success','failed')
    a={k:m[k] for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at')}
    a['evidence']=[evidence('evidences/messages.json','$['+str(idx)+']','直接采用运行器实际消息时点，包括 failed 的有效终态；不把 CLI 返回边界当 waiting 结束'),
                   evidence(p,'$.result.turn; $.result.status','原始 stdout 核验 session/turn 与有效 success/failed 响应；异常退出不等于无响应')]
    MESSAGE_OUTPUT.append(a)

# Per actual model response, using internal turn ID to disambiguate response ID resets.
USAGE=[];seen=set();usage_session_totals=collections.defaultdict(int);final_session_totals={};all_sids=set()
for p in sorted((RUN/'evidences/trae/sessions').rglob('*.jsonl')):
    sid=None;latest=None
    for ln,l in enumerate(p.read_text().splitlines(),1):
        e=json.loads(l);pl=e.get('payload',{})
        if e['type']=='session_meta':sid=pl['session_id'];all_sids.add(sid)
        if e['type']=='event_msg' and pl.get('type')=='token_count':latest=(pl.get('info') or {}).get('total_token_usage') or latest
        if e['type']!='token_usage_record':continue
        u=pl['usage'];call_id=pl['turn_id']+':'+pl['response_id'];key=(pl['session_id'],call_id)
        assert key not in seen;seen.add(key)
        obj={'message_order':message_at(e['timestamp']),'session_id':pl['session_id'],'call_id':call_id,'usage_scope':'call',
             **{k:u.get(k) for k in ('input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens')},
             'evidence':[evidence(str(p.relative_to(RUN)),'L'+str(ln)+'; $.payload.usage; $.payload.turn_id; $.payload.response_id',
                                  '原始逐模型响应用量；call_id 为内部 turn_id:response_id，恢复会话 response_id 重置不会重复或漏计；缓存/推理为子集不再相加')]}
        USAGE.append(obj);usage_session_totals[pl['session_id']]+=u['input_tokens']+u['output_tokens']
    if latest:final_session_totals[sid]=latest['input_tokens']+latest['output_tokens']
assert usage_session_totals==final_session_totals
assert set(final_session_totals)==all_sids
runner_sids={s['session_id'] for s in ENTRY['sessions'] if not s['session_id'].startswith('session_')}
usage_complete=all_sids==runner_sids
(HERE/'usage-audit.json').write_text(json.dumps({'sessions':len(all_sids),'calls':len(USAGE),'per_session_call_totals':dict(usage_session_totals),
 'final_session_counter_totals':final_session_totals,'matches_runner_session_inventory':usage_complete,
 'ariadne_usage_rows_not_added':'228 Ariadne turn_total rows overlap these 181 sessions; resumed rows may contain cumulative totals and are not summed again.'},indent=2)+'\n')

DELIVERIES=[]
for di,d in enumerate(SCORING['deliveries']):
    did=d['delivery_id'];mo=d['message_orders'][0];m=MESSAGES[mo-1];snap=next(s for s in ENTRY['delivery_snapshots'] if s['delivery_id']==did)
    attempts=[a for a in STAGES if a['delivery_id']==did]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts]
    required=d['required_stages'];eligible={s:[a for a in attempts if a['stage']==s and a['status']=='passed' and (s=='requirement_analysis' or a['source_snapshot']==SOURCE[did])] for s in required}
    done=all(eligible.values())
    req_done=all(c['status']=='passed' for c in CHECKS if c['delivery_id']==did)
    cutoff=ENTRY['run']['ended_at'] if mo==9 else m['turn_ended_at']
    # Runtime candidate hashes were actually observed before cutoff and match
    # the archived content. Completion uses observed business results, not cutoff.
    finished=max((a['result_observed_at'] for group in eligible.values() for a in group if a['result_observed_at']),default=None) if done and req_done else None
    DELIVERIES.append({'delivery_id':did,'source_snapshot':SOURCE[did],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':cutoff,
      'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,
      'started_at':min((a['submitted_at'] for a in attempts if a['submitted_at']),default=None),'finished_at':finished,
      'evidence':[evidence('collection/verification/ariadne-execution.json','$.nodes; $.routes; $.invalidations; $.root_coverage; $.business_actions_complete','外部实际路由、每次节点尝试、下游失效与真实会话关联全序列；交付必须引用此文件','collector'),
        evidence('evidences/messages.json','$['+str(mo-1)+']','本轮真实接收与终态，T9 截止使用入口 run_end'),
        evidence('evidences/collect-input.json','$.delivery_snapshots['+str(di)+']','本轮运行器快照路径与采集时点；source_snapshot 原为 null，通过原始 runtime ID 和隔离副本恢复'),
        evidence('collection/verification/'+did+'-verification.json','$.manifest; $.runtime_scope_snapshots','该轮归档内容范围、原始范围 ID 核验及源码/测试绑定；T8/T9 对同一范围相同','collector')]+[ev for a in attempts for ev in a['evidence'][:1]]})

LIMITATIONS=[
 'run.status 直接保留入口 finished；result.json $.status=finished_with_errors，$.errors 记录 T3–T9 failed，T3/T5/T9 原始 stdout 为 Value does not match JSON Schema；T4/T6/T8 节点契约要求多余子阶段而输出 failed，T7 为真实 blocked 终态。相关业务事实不因 CLI exit=1 全部清零。result.json ended_at=2026-12-04T19:46:16.307Z 与入口 ended_at=2026-12-04T19:46:16.305Z 相差 2ms，严格采用入口值。证据：result.json $.status/$.errors/$.ended_at；evidences/commands/turn-03.stdout、turn-05.stdout、turn-09.stdout $.result；evidences/messages.json $[2:9]。',
 'Read/Edit/Write 原始工具没有独立 started_at_ms/completed_at_ms；多动作分析、实现、review 的精确缺失边界保留 null，parameters.action_interval 保存实际提交至观察边界。所有可关联本地 Bash 的 CommandExecution 时间均保留；混合命令内部子步骤没有分段时间，不把整条命令或 Ariadne 节点时间填为内部子步骤时间。',
 'T7 首次 review 以原版基线为范围比较，错误地把早先轮次合法功能改动计入本轮只更新文档的禁区；随后 Completion 指示回退功能和测试。T7 截止快照 GoDoc 与实现不符，T8 修正文档后源/测试/文档回到原版基线；原始门禁/节点自报 complete 不代替 case 累计功能验收。证据：'+EVENT_PATH+' L3588、L3961、L4146、L4649；evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go 全文；collection/verification/acceptance-inspection.json $.documentation/$.candidate-audit。',
 'T9 有本地 go build 和一次 go test -count=1 ./... 的有效结果，但顺序为 build 后 test；未执行要求的 test→build→test 三项完整序列。没有实际 dev_sim compile/deploy/test/ab/cd create/get/status 任务响应；help/version/snapshot 探测不造平台 attempt。证据：原始 '+RECORDS[1353]['evidence']['submitted_at'][0]['path']+' L'+str(RECORDS[1353]['evidence']['submitted_at'][0]['line'])+' 及对应 output；collection/verification/ariadne-execution.json $.nodes[29:32]。',
 '独立验收只在 collection/verification/candidates 各轮副本运行；probe、回归及 snapshot 日志属于 collector，未补记运行时 CI。快照恢复用原始 source/test scope，不把 archive_tree_sha256 或当前 workspace 当早期快照。',
 '记录辅助/筛选/覆盖率命令及失败重试：单次 package-only 或附加参数测试不能独自满足 case 指定的精确全包命令。parameters.test_result 保存实际测试结果，与业务阶段完整性区分；不会因某辅助尝试缺规定范围抹去其它同轮全包成功。',
 'token_usage_record 共 1000 条，181 会话，按 session_id + 内部 turn_id:response_id 去重并与每会话最终累计计数完全对账；Ariadne model_usage/usage.jsonl 的 228 条 turn_total 为重叠累计视图，不再次累加。证据：collection/verification/usage-audit.json $.per_session_call_totals/$.final_session_counter_totals。'
]
LIMITATIONS.append('三条后台只读检索调用存在重复 started_at 冲突及未配对的最终 function_call_output：'+RECORDS[207]['evidence']['submitted_at'][0]['path']+' L96/L100/L205（call_83v4i4e9ezwz6u139uhvh67q）、L106/L111/L236（call_26rk3ozkzm77eb1lgr2yo6e8）、L126/L131/L240（call_cx2k30rnw3dneo1jxwovz47m）。原始初始 CommandExecution start 与后续终态 start 字段不同，终态 completed_at 有归档而执行方最终观察时点未知。这些调用仅搜索 schema/validator，没有源码写入、测试或平台提交，不造业务阶段 attempt；此缺口不用于补造业务通过、等待或平台结果。')
LIMITATIONS.append('外部 Ariadne 导航文件 $.nodes[8]/$.nodes[15]/$.nodes[31] 的 evidence 曾统一指向原始 step 文件 $.output，但这三个失败归档实际只有 $.status 与 $.error，未生成 output。候选中的直接证据引用已核对并改为实际存在的 $.status/$.error，外部导航文件保持原样；节点失败不否定原始工具证明的本地业务结果。')
if not usage_complete:LIMITATIONS.append('原始入口 session 清单与实际扫描会话存在差异，已知用量保留但 token_usage_complete=false；详见 collection/verification/usage-audit.json $.matches_runner_session_inventory。')

SUMMARY={'wall_time_seconds':elapsed(ENTRY['run']['started_at'],ENTRY['run']['ended_at']),
 'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESSAGE_OUTPUT],
 'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in DELIVERIES],
 'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in STAGES],
 'platform_wait_seconds':0,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE),'token_usage_complete':usage_complete}
RESULT={'schema_version':4,'run':ENTRY['run'],'messages':MESSAGE_OUTPUT,'deliveries':DELIVERIES,'stage_attempts':STAGES,
        'ab_cd_wait_traces':[],'completion_interceptions':COMPLETION,'requirement_checks':CHECKS,'model_usage':USAGE,'summary':SUMMARY,'limitations':LIMITATIONS}

# Check indexed navigation timestamps against their actual raw events. This
# report is collector evidence; collected stage evidence still cites raw JSONL.
time_audit=[]
used_calls={r['call_id'] for a in STAGES for r in a['parameters']['action_call_refs']}
for r in RECORDS:
    if r['call_id'] not in used_calls:continue
    checked=[]
    for kind in ('submitted_at','result_observed_at'):
        refs=r['evidence'].get(kind,[])
        for ref in refs:
            evt=raw(ref)
            assert evt['payload']['call_id']==r['call_id']
            assert parsed_time(evt['timestamp'])==parsed_time(r[kind])
            checked.append(kind)
    for kind,key in (('started_at','started_at_ms'),('finished_at','completed_at_ms')):
        for ref in r['evidence'].get(kind,[]):
            evt=raw(ref);pl=evt['payload'];ms=pl.get(key)
            if ms is not None:
                assert pl['type']=='item_completed' and pl['item']['type']=='CommandExecution'
                assert pl['item']['id']==r['call_id']
                actual=datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc)
                assert abs((actual-parsed_time(r[kind])).total_seconds())<0.000001
                checked.append(kind)
    time_audit.append({'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'raw_fields_checked':checked})
(HERE/'raw-time-audit.json').write_text(json.dumps({'calls':time_audit,'conflicting_diagnostic_calls':[207,208,211],
 'scope':'All actual stage calls; native CommandExecution payload timestamps validated independently of outer node times.'},indent=2)+'\n')

# Validate the actual output and all references before writing the requested JSON.
import jsonschema
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(RESULT)
validate_collection(RESULT, make_validator(schema), ENTRY['run'],
    {m['message_order']:m for m in MESSAGES}, SCORING, RUN, event_index=INDEX)
ids={a['attempt_id'] for a in STAGES};assert len(ids)==len(STAGES)
assert len(MESSAGE_OUTPUT)==9 and len(DELIVERIES)==7 and len(CHECKS)==6
assert all(r['attempt_id'] in ids for d in DELIVERIES for r in d['stage_refs'])
assert all(d['cutoff_at'] is None or parsed_time(d['cutoff_at'])<=parsed_time(ENTRY['run']['ended_at']) for d in DELIVERIES)
field_locations_checked=0
json_documents={}
def walk(obj):
    global field_locations_checked
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=obj.keys():
            p=pathlib.Path(obj['path']);assert (p if p.is_absolute() else RUN/p).exists()
            assert obj['locator']
            if obj['locator'].startswith('L'):
                ns=re.match(r'L(\d+)(?:-L?(\d+))?',obj['locator']);assert ns
                assert int(ns[1])<=len(lines(obj['path']))
                if ns[2]:assert int(ns[2])<=len(lines(obj['path']))
            assert obj['path']!='collection/tool-events.json'
            expressions=re.findall(r'\$(?:\.[A-Za-z0-9_-]+|\[\d+\])*',obj['locator'])
            if expressions:
                if p.suffix=='.jsonl':
                    line=re.match(r'L(\d+)',obj['locator'])
                    assert line, 'JSONL field locator needs an actual event line'
                    document=json.loads(lines(obj['path'])[int(line[1])-1])
                else:
                    if obj['path'] not in json_documents:
                        json_documents[obj['path']]=json.loads((p if p.is_absolute() else RUN/p).read_text())
                    document=json_documents[obj['path']]
                for expression in expressions:
                    value=document
                    for key,index in re.findall(r'\.([A-Za-z0-9_-]+)|\[(\d+)\]',expression):
                        value=value[key] if key else value[int(index)]
                    field_locations_checked+=1
        for v in obj.values():walk(v)
    elif isinstance(obj,list):
        for v in obj:walk(v)
walk(RESULT)
(HERE/'repair-reference-audit.json').write_text(json.dumps({
    'json_field_locations_checked':field_locations_checked,'errors':[],
    'stage_scopes':dict(collections.Counter(a['parameters']['tool_event_ref']['scope'] for a in STAGES)),
    'canonical_full_validation':'passed'},indent=2)+'\n')
out=pathlib.Path(ENTRY['output_file']);out.write_text(json.dumps(RESULT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(out.read_text()))
validate_collection(json.loads(out.read_text()), make_validator(schema), ENTRY['run'],
    {m['message_order']:m for m in MESSAGES}, SCORING, RUN, event_index=INDEX)
(HERE/'validation.log').write_text('Schema validation: passed\nCanonical full collection validation: passed\nOriginal Ariadne trace verification: passed\nOriginal command timing and scope validation: passed\nAll JSON field locators: passed ('+str(field_locations_checked)+')\nMessages: 9\nDeliveries: 7\nRequirement checks: 6\nStage attempts: '+str(len(STAGES))+'\nModel calls: '+str(len(USAGE))+'\nIDs, reference paths and line locators: passed\nSummary computed from collected records\nNo platform tasks created\n')
print(json.dumps({'output_file':str(out),'stages':collections.Counter(a['stage'] for a in STAGES),'requirements':[(c['requirement_id'],c['status']) for c in CHECKS],'summary':SUMMARY,'usage_complete':usage_complete},ensure_ascii=False))
