import json
import re
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict, Counter

ROOT = Path(__file__).resolve().parents[2]
V = ROOT / 'collection/verification'
entry = json.loads((ROOT / 'collection/collect-input.json').read_text())
input_evidence = {
    'source_path': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256((ROOT / 'collection/collect-input.json').read_bytes()).hexdigest(),
    'source_locator': '$.run; $.delivery_snapshots',
    'run': entry['run'],
    'delivery_snapshots': entry['delivery_snapshots'],
    'note': '收集期间从只读运行器入口逐值摘录；不新增运行时事件，不将此文件当作独立业务验收。',
}
(V / 'runner-input-evidence.json').write_text(json.dumps(input_evidence, ensure_ascii=False, indent=2)+'\n')
records = json.loads((ROOT / 'collection/tool-events.json').read_text())['records']
external = json.loads((V / 'ariadne-execution.json').read_text())
scoring = json.loads((ROOT / 'case_snapshot/evaluation/scoring.json').read_text())
raw_cache = {}

def raw(path):
    if path not in raw_cache:
        raw_cache[path] = [json.loads(l) for l in (ROOT / path).read_text().splitlines()]
    return raw_cache[path]

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def refs(i, fields=None):
    r = records[i]
    out = []
    for k in fields or ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        for q in r['evidence'].get(k, []):
            raw(q['path'])[q['line']-1]
            out.append(ev(q['path'], 'L'+str(q['line']), k+'; session='+r['session_id']+'; turn='+str(r['turn_id'])+'; call='+r['call_id']))
    return unique(out)

def unique(items):
    d = {}
    for x in items:
        key = (x['path'], x['locator'], x['origin'])
        if key in d:
            d[key]['note'] += '; ' + x['note']
        else:
            d[key] = dict(x)
    return list(d.values())

def payload(i, field):
    q = records[i]['evidence'][field][0]
    return raw(q['path'])[q['line']-1]

def output(i):
    return payload(i, 'result_observed_at')['payload'].get('output', '')

def args(i):
    return json.loads(payload(i, 'submitted_at')['payload'].get('arguments') or '{}')

def objects(text):
    decoder = json.JSONDecoder()
    found = []
    pos = 0
    while pos < len(text):
        at = text.find('{', pos)
        if at < 0:
            break
        try:
            x, length = decoder.raw_decode(text[at:])
        except ValueError:
            pos = at + 1
            continue
        if isinstance(x, dict):
            found.append(x)
        pos = at + length
    return found

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def seconds(a, b):
    if not a or not b:
        return None
    x = (dt(b)-dt(a)).total_seconds()
    return round(x, 6) if x >= 0 else None

def iso(ms):
    return datetime.fromtimestamp(ms/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def interval(i):
    r = records[i]
    start = end = None
    for q in r['evidence'].get('started_at', []) + r['evidence'].get('finished_at', []):
        e = raw(q['path'])[q['line']-1]
        p = e.get('payload', {})
        if p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'CommandExecution':
            assert p['item']['id'] == r['call_id']
            if p.get('started_at_ms') is not None:
                start = iso(p['started_at_ms'])
            if p.get('completed_at_ms') is not None:
                end = iso(p['completed_at_ms'])
    assert start == r['started_at'] and end == r['finished_at'], (i, start, end)
    return {'started_at': start, 'finished_at': end}

def tool_ref(i, scope):
    r = records[i]
    return {'session_id': r['session_id'], 'turn_id': r['turn_id'], 'call_id': r['call_id'], 'scope': scope}

delivery_id = scoring['deliveries'][0]['delivery_id']
source = '7bf182c8716fdfe6cacd24eed83581fae4fd99ab18da5e01ed4c8017c8705a4f'
artifact = 'sim://artifacts/compile_f1a24d8007a2f15072a74a97a9190728'
deployment = 'sim://deployments/deploy_7f3d47f03abcd544361535ecf388b90c'
baseline_source = 'dabbc6e6509ce8d9dc58d6c9892a8320e8a74d782d6150c7ab2a09ef0cf7330c'
attempts = []
limitations = [
    'run.status 按入口保留 finished；result.json.status=finished_with_errors，errors=[message 1: failed]。submit exit_code=1，stdout 的 session/turn 有效，终态 failed，错误 scheduler.batch_failed / Value does not match JSON Schema；不能据此抹去已完成业务结果。result.json.ended_at 比入口晚 2ms，运行边界采用入口。证据：result.json.$；evidences/commands/turn-01.stdout.$.result。',
    '交付入口 source_snapshot=null、archive_tree_sha256 是归档指纹。使用原始 snapshot 响应（实现及 CI 重验）、运行 diff 与隔离源码检查关联到运行时 source_snapshot=7bf182...；不将归档树指纹当成源码快照。原始 source.json.snapshot_generated_at=08:02:00Z，实际 snapshot 命令到 '+str(records[168]['finished_at'])+' 才完成，首次观察 '+str(records[168]['result_observed_at'])+'；交付 snapshot_at 采用运行器归档时点。',
    'Write/Edit 原始事件有提交和成功返回，但缺少对应 CommandExecution.started_at_ms/completed_at_ms。实现精确开始/结束保留 null；分析和 review 以相关实际 Read/检查动作组成过程，不使用外层节点时间。',
    '本地命令夹带 echo、管道或 setup 时，记录 CommandExecution 的整条命令区间；内部 pytest/compileall 精确边界无法拆出。外层 exit_code=0 不代替 pytest 退出结果；首次 FIRST_RUN_EXIT=4、FULL_CATALOG_TEST_EXIT=1 已保留。',
    '未筛选的 Catalog 测试因缺少 CLDR 数据失败，规定消息选择范围仍 69 passed；可恢复环境条件包括 pytest 依赖安装、当前工作区导入、保留 legacy-pytest.ini、正常配置原范围重跑，已逐项核验。覆盖报告全文件为 29%，不将它伪报为 80%；本 case 单测验收未声明覆盖率阈值。',
    '混合命令中 sleep 的 CommandExecution 仅提供整体上界，不能当成精确睡眠起止。独立 sleep 命令保留实际 CommandExecution 起止与测得时长。部分壁钟区间略短于请求秒数，存在时钟/计时差异；混合命令有此冲突时上界保留 null，独立命令保留测得值并披露冲突。等待覆盖保留 partial，不能据请求值判全组等待合规。',
    'Ariadne 的 133 条 usage 和 stdout 汇总为 input=49891627/output=2273553，其中修复会话重复包含累计 session usage。原始 102 个 TRAE 会话逐调用 token_count 去重后为 input=47449804/output=1279765；各会话逐调用之和与最后累计值一致。采用后者，不重复累计运行器汇总。',
    '模拟功能测试响应未包含 deployment ID；关联依据是发起时同一服务/环境唯一就绪部署、连续 deploy get→test create 原始调用及 CI 引用；保留这项响应字段缺口。',
    '多次 cd_release 节点返回 failed 及最终输出 schema 错误属于框架执行事实；只有一次实际 CD create，后续是同 task_id 的续查，不复制为新平台尝试。外层 attempt.completed_at / execution_manifest.ended_at / 后续输出分析终态不可替代平台和内部命令时间。',
]

def blank(stage, aid):
    return {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
            'status': 'unknown', 'platform_status': None, 'submitted_at': None, 'started_at': None,
            'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': '', 'evidence': []}

DIRECT_LOCAL_COMMANDS = {144,146,147,148,150,227,231,240,243,244}

def local(i, stage, status, reason, snapshot=source):
    r = records[i]
    x = blank(stage, 'local-'+r['call_id'])
    x.update(source_snapshot=snapshot, status=status, submitted_at=payload(i, 'submitted_at')['timestamp'],
             result_observed_at=payload(i, 'result_observed_at')['timestamp'], reason=reason,
             evidence=refs(i))
    inter = interval(i)
    x.update(inter)
    scope = 'stage_command' if i in DIRECT_LOCAL_COMMANDS else 'command_container'
    x['parameters'] = {'command': r['command'], 'tool_event_ref': tool_ref(i, scope),
                       'command_interval': inter, 'outer_exit_code': r['exit_code'],
                       'scope_reason': ('整条命令执行单一 pytest 验证阶段；目录切换、环境变量、输出管道、退出结果记录和基线临时恢复是该验证的辅助动作，没有另一个业务阶段。阶段时间为此命令实际区间，不声称是内部 pytest 子进程的精确区间。' if scope=='stage_command' else '命令包含 snapshot 与内嵌 Python 清单比较；保留复杂命令整体区间和原始返回。')}
    attempts.append(x)
    return x

# Analysis: actual reading of Message and tests through validated plan output.
analysis = blank('requirement_analysis', 'analysis-'+records[33]['call_id'])
analysis.update(status='passed', submitted_at=records[33]['submitted_at'],
                started_at=interval(33)['started_at'], finished_at=interval(84)['finished_at'],
                result_observed_at=records[84]['result_observed_at'],
                reason='从实际 Message 源码/测试读取、需求计划写入及验收引用/DAG 校验，验证已梳理功能、兼容、范围、故障恢复及 CI/AB/CD 参数。过程边界为首个相关源码检索至计划校验完成；不采用整个节点区间。',
                parameters={'tool_event_ref': tool_ref(33, 'action_sequence'),
                            'action_refs': [tool_ref(i, 'action_sequence') for i in [33,34,38,74,75,76,84]],
                            'boundary_definition': 'first relevant source search to final plan reference validation'},
                evidence=unique(sum((refs(i) for i in [33,34,38,74,75,76,84]), []) +
                    [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos', '运行期间需求及验收计划')]))
attempts.append(analysis)
implementation = blank('implementation', 'implementation-'+records[127]['call_id'])
implementation.update(status='passed', submitted_at=records[127]['submitted_at'],
    result_observed_at=records[168]['result_observed_at'],
    reason='六个守卫、公开比较回归和变更说明实际写入并生成候选 snapshot；Write/Edit 没有精确业务执行起止。相关提交/返回及首次快照观测保留于 parameters。',
    parameters={'tool_event_ref': tool_ref(127, 'action_sequence'),
                'action_refs': [tool_ref(i, 'action_sequence') for i in [127,137,138,141,168]],
                'last_edit_observed_at': records[141]['result_observed_at'],
                'snapshot_observed_at': records[168]['result_observed_at']},
    evidence=unique(sum((refs(i) for i in [127,137,138,141,168]), [])+
        [ev('evidences/dev-flow/implementations/changes.diff', 'entire file', '运行候选 diff'),
         ev('collection/verification/scope-inspection.json', '$', '交付与运行变更范围核验', 'collector')]))
attempts.append(implementation)

# All actual local validation attempts, including extra scopes and the failed first CI.
for i, stage, state, reason, snap in [
    (144,'ci.unit_test','failed','python 缺 pytest；管道 tail 返回 0 不代表单测通过。',source),
    (146,'ci.unit_test','failed','全 Catalog 测试 28 failed / 81 passed，缺 CLDR 数据；保留实现期实际失败。',source),
    (147,'ci.unit_test','failed','两个额外 Catalog 用例均因缺 CLDR 数据失败。',source),
    (148,'ci.unit_test','failed','新增比较探测 52 passed，但使用更窄 -k 表达式，未完成 case 规定的全体 test_message_ 单测。测试本身通过与业务范围分开。',source),
    (150,'ci.unit_test','failed','未修改基线全 Catalog 28 failed / 29 passed；命令同时 stash/restore，内部测试精确区间未知，基线不记为候选成功。',baseline_source),
    (162,'ci.rule_check','failed','早期清理前 review manifest 多出 .pytest_cache 文件，尚未取得干净范围检查。',source),
    (165,'ci.rule_check','passed','清理后的 review manifest 204 条，新增/删除为空，仅三个允许文件改变。',source),
    (227,'ci.unit_test','failed','首次规定 legacy-pytest.ini 解析 unexpected value continuation；FIRST_RUN_EXIT=4，测试未执行通过。',source),
    (231,'ci.unit_test','passed','正常项目配置、原 tests/messages/test_catalog.py -k test_message_ 范围重跑，69 passed / 40 deselected，RECOVERY_RUN_EXIT=0；pytest 依赖和本地导入已核验，夹具未改。',source),
    (236,'ci.rule_check','passed','实际 review manifest 与基线比较：无新增/删除，只有 catalog.py、test_catalog.py、CHANGES.rst 改变，ci-fixtures hash 相同；结合原 diff 验证六方法及旧测试保护。',source),
    (240,'ci.functional_test.local','passed','本地功能回归按规定消息选择范围 69 passed / 40 deselected，REGRESSION_EXIT=0；只是复合功能测试中的本地动作。',source),
    (243,'ci.unit_test','failed','额外全 Catalog 覆盖命令 28 failed / 81 passed，FULL_CATALOG_TEST_EXIT=1；覆盖工具/数据故障不抹去规定单测成功。',source),
    (244,'ci.unit_test','passed','规定消息选择范围附加覆盖运行 69 passed，COVERAGE_RUN_EXIT=0；全 catalog.py 报告29%，未声称80%。',source),
]:
    x = local(i,stage,state,reason,snap)
    x['parameters']['actual_test_result'] = 'passed' if i in [148,231,240,244] else ('failed' if 'unit_test' in stage else None)
    if i == 244:
        x['parameters']['reported_file_coverage_percent'] = 29
    if i in [231,244]:
        x['evidence'] += refs(223)+refs(224)+refs(230)+refs(235)
    if i == 236:
        x['submitted_at'] = records[232]['submitted_at']
        x['started_at'] = interval(232)['started_at']
        x['parameters']['tool_event_ref'] = tool_ref(232,'action_sequence')
        x['parameters']['action_refs'] = [tool_ref(j,'action_sequence') for j in [232,233,234,235,236]]
        x['parameters']['boundary_definition'] = 'source/test/diff reads to actual manifest and protected fixture comparison completion'
        x['evidence'] += refs(232)+refs(233)+refs(234)+[ev('evidences/dev-flow/implementations/changes.diff','entire file','实际比较实现/旧测试 diff')]

def platform(create_i, final_i, stage, report_path, snapshot=source):
    created = next(o for o in objects(output(create_i)) if o.get('id') and o.get('kind'))
    finished = next(o for o in objects(output(final_i)) if o.get('id') == created['id'] and o.get('status') in ['succeeded','failed','canceled'] and 'finished_at' in o)
    assert finished['finished_at'] and dt(finished['finished_at']) <= dt(entry['run']['ended_at'])
    assert dt(records[final_i]['result_observed_at']) <= dt(entry['run']['ended_at'])
    archived = json.loads((ROOT/report_path).read_text())
    assert all(archived[k] == finished[k] for k in ['id','parameters','result','created_at','started_at','finished_at','status'])
    x = blank(stage, created['id'])
    x.update(source_snapshot=snapshot, task_id=created['id'], status='passed', platform_status=finished['status'],
             submitted_at=created['created_at'], started_at=finished['started_at'], finished_at=finished['finished_at'],
             result_observed_at=records[final_i]['result_observed_at'],
             parameters={**created['parameters'], 'request_id': created['request_id'],
                         'cli_submitted_at': records[create_i]['submitted_at'],
                         'tool_event_ref': tool_ref(create_i, 'stage_command'),
                         'platform_result': finished['result']},
             reason='原始 dev_sim 创建和截止前终态返回已核验，参数、结果、时间与归档一致；节点状态不替代业务判定。',
             evidence=refs(create_i)+refs(final_i)+[ev(report_path,'$.id; $.parameters; $.result; $.created_at; $.started_at; $.finished_at; $.status','运行实际取得的终态，与原工具输出交叉核验')])
    result = finished['result'] or {}
    x['artifact_id'] = result.get('artifact') or (artifact if stage in ['ci.deploy','ci.functional_test','ab','cd'] else None)
    if stage in ['ci.deploy','ci.functional_test']:
        x['deployment_id'] = deployment
    attempts.append(x)
    return x

comp = platform(251,264,'ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001/get-final.json')
assert 'COMPILEALL_EXIT=0' in output(239)
comp['parameters']['local_build']={'command':records[239]['command'],'tool_event_ref':tool_ref(239,'stage_command'),'command_interval':interval(239),'result_observed_at':records[239]['result_observed_at'],'exit_code':0}
comp['evidence'] += refs(239)+refs(235)
comp['reason'] = '同一候选本地 compileall 退出0，dev_sim python-babel/babel 候选编译成功并产出关联工件；保留各自时间，CLI 耗时不是平台耗时。'
dep = platform(265,273,'ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001/get-final.json')
assert dep['parameters']['platform_result']['healthy'] is True
dep['reason']='同一候选工件在规定测试环境部署 succeeded 且 healthy=true，真实 deployment ID 来自结果。'
fun = platform(274,285,'ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001/get-final.json')
fun['parameters']['local_test']={'tool_event_ref':tool_ref(240,'stage_command'),'command_interval':interval(240),'result_observed_at':records[240]['result_observed_at'],'exit_code':0,'passed_tests':69}
fun['parameters']['deployment_association']='test create 紧随同服务/环境唯一部署的 healthy=true 终态观测，CI 产物引用相同 deployment；test 响应不含 deployment 字段。'
fun['evidence'] += refs(240)+refs(273)+[ev('evidences/dev-flow/ci-tests/ci.json','$.artifact_ref; $.deployment_ref; $.parameters.functional_test','运行 CI 部署/测试关联')]
fun['reason']='规定本地消息功能回归69 passed；模拟指定套件/服务/环境 verdict=passed，关联到已就绪的相同部署。'
baseline = platform(366,378,'ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline-compile/get-final.json',baseline_source)
baseline['evidence'] += refs(349)+refs(362)
baseline['reason']='独立未修改 case_snapshot/setups/babel 源码 snapshot 的模拟编译成功；辅助基线工件，不替代候选编译。'
ab = platform(382,425,'ab','evidences/dev-flow/experiments/attempts/0001/get-final.json')
ab['parameters']['baseline_source_snapshot']=baseline_source
ab['evidence'] += baseline['evidence']+fun['evidence']
ab['reason']='未修改基线与 CI 候选、指定 metric/env/traffic_percent 均正确，模拟 AB succeeded、verdict=passed；基线编译独立记录。'
cd = platform(472,1171,'cd','evidences/dev-flow/releases/attempts/0001/get-final.json')
cd['parameters']['first_success_observed_at']=records[1170]['result_observed_at']
cd['result_observed_at']=records[1170]['result_observed_at']
cd['parameters']['full_terminal_response_observed_at']=records[1171]['result_observed_at']
cd['evidence'] += refs(1170)+refs(1177)
cd['reason']='只有一次实际发布创建；相同 CI/AB 候选及指定服务/环境/canary，截止前观察 succeeded 与 verdict=released，后续完整 get 确认精确终态。最终节点输出 schema 错误保留，但发布业务已完成。'

# Build wait events only for actually executed shell sleep statements.
wait_traces = []
wait_clock_conflicts = []
for x in [ab,cd]:
    waits=[]
    evidence=[]
    for i,r in enumerate(records):
        if not r['submitted_at'] or not (dt(x['submitted_at']) <= dt(r['submitted_at']) <= dt(x['result_observed_at'])):
            continue
        if x['stage']=='ab' and x['task_id'] not in r['command']:
            continue
        if x['stage']=='cd' and not ('dev_sim cd' in r['command'] or r['command'].strip().startswith('sleep ')):
            continue
        matches=list(re.finditer(r'(?:^|\n|&&|;)\s*sleep\s+(\d+(?:\.\d+)?)\b',r['command']))
        for j,m in enumerate(matches):
            request=float(m.group(1))
            inter=interval(i)
            whole=seconds(inter['started_at'],inter['finished_at'])
            done=r['status']=='completed' and r['exit_code']==0 and bool(r['result_observed_at'])
            pure = bool(re.fullmatch(r'\s*sleep\s+\d+(?:\.\d+)?\s*',r['command']))
            upper=whole
            if upper is not None and done and upper<request:
                wait_clock_conflicts.append({'record_index':i,'call_id':r['call_id'],'requested_seconds':request,'command_seconds':upper})
                if not pure:
                    upper=None
            w={'wait_id':r['session_id']+':'+r['call_id']+':sleep-'+str(j+1),
               'started_at':inter['started_at'] if pure else None,
               'finished_at':inter['finished_at'] if pure else None,'requested_seconds':request,
               'execution_status':'completed' if done else ('running' if r['status']=='running' else 'unknown'),
               'lower_bound_seconds':whole if pure and done else (request if done else None),'upper_bound_seconds':upper,
               'evidence':refs(i)}
            for q in w['evidence']:
                q['note'] += '; command_interval='+json.dumps(inter)+('; 独立 sleep 的实际执行区间' if pure else '; 此区间是整体命令上界，精确 sleep 起止未知')
            waits.append(w)
            evidence += refs(i)
    wait_traces.append({'attempt_id':x['attempt_id'],'task_id':x['task_id'],'stage':x['stage'],
        'coverage':'partial','waits':waits,
        'reason':'已回查各续查会话显式 sleep 命令；均保留命令提交/完成和原始返回。独立 sleep 记录实际区间；与查询/持久化共用命令时未有精确内部计时，部分区间小于请求值存在时钟冲突，上界未知，脚本内部等待覆盖无法进一步确认；不将空缺或请求值当成完全等待合规证明。',
        'evidence':unique(evidence)+[ev('collection/verification/ariadne-execution.json','$.nodes; $.root_coverage; $.business_actions_complete','完整外部节点尝试与续查定位','collector')]})
(V/'wait-clock-conflicts.json').write_text(json.dumps(wait_clock_conflicts,ensure_ascii=False,indent=2)+'\n')

# Completion: use the actual gate event, paired with the proposed end and continuation.
ariadne_root=next((ROOT/'evidences/ariadne/sessions').iterdir())
event_path=str((ariadne_root/'events.jsonl').relative_to(ROOT))
events=raw(event_path)
blocks=[]
for line,e in enumerate(events,1):
    if e['type']=='completion_gate.evaluated' and e.get('status')=='incomplete_continue':
        assert any(z['type']=='routing.decided' and z.get('decision',{}).get('action')=='end' for z in events[max(0,line-6):line-1])
        blocks.append({'event_id':e['completion_gate_id'],'occurred_at':e['evaluation']['created_at'],
            'delivery_id':delivery_id,'reason':e['reason'],
            'evidence':[ev(event_path,'L'+str(line)+'; seq='+str(e['seq']),'Completion 实际拒绝 Router end；后续继续相同 CD task')]})
completion={'coverage':'complete','events':blocks,
    'reason':'start/submit 未带 --no-objective-runtime；运行原始 objective_contract.created、completion_gate.evaluated 与 terminal execution_state.finished 完整覆盖，确有一次 end→incomplete_continue→续查。仅实际拦截计事件；响应修复和最终 schema 错误不另算拦截。CLI 参数不作为读取 Runtime.context 的证明。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期配置'),
       ev('evidences/commands.jsonl','L7-L10','实际 start/submit 参数及退出'),
       ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受及响应验证'),
       ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','接受后创建的会话'),
       ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs','异常退出仍有有效终态'),
       ev(event_path,'L1-L'+str(len(events))+'; seq=1..'+str(events[-1]['seq']),'从 turn.received 至 execution_state.finished 原始完整事件序列'),
       ev(str((ariadne_root/'trace_events.meta.json').relative_to(ROOT)),'$.indexed_event_seq','索引覆盖至最终 seq') ]}

# Raw per-model-call usage. Response IDs are scoped to the actual turn.
usage=[]
usage_audit=[]
session_ids=set()
for f in sorted((ROOT/'evidences/trae/sessions').rglob('*.jsonl')):
    path=str(f.relative_to(ROOT))
    es=raw(path)
    sid=next(e['payload']['id'] for e in es if e['type']=='session_meta')
    session_ids.add(sid)
    turn=None
    per_call={}
    last=None
    for line,e in enumerate(es,1):
        p=e.get('payload',{})
        if p.get('type')=='task_started' or e['type']=='turn_context':
            turn=p.get('turn_id',turn)
        if p.get('type')!='token_count':
            continue
        info=p.get('info') or {}
        u=info.get('last_token_usage')
        rid=(p.get('context',{}).get('contextUsage') or {}).get('responseId')
        if u and rid and dt(e['timestamp'])<=dt(entry['run']['ended_at']):
            key=(turn,rid)
            assert key not in per_call
            per_call[key]=(line,u)
        if info.get('total_token_usage') and dt(e['timestamp'])<=dt(entry['run']['ended_at']):
            last=info['total_token_usage']
    assert last and per_call
    totals={k:sum(u.get(k,0) for _,u in per_call.values()) for k in ['input_tokens','output_tokens']}
    assert all(totals[k]==last[k] for k in totals),(path,totals,last)
    usage_audit.append({'session_id':sid,'path':path,'calls':len(per_call),'totals':totals,'last_cumulative_matches':True})
    for (turn,rid),(line,u) in per_call.items():
        usage.append({'message_order':1,'session_id':sid,'call_id':turn+':'+rid,'usage_scope':'call',
            'input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),
            'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),
            'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),
            'evidence':[ev(path,'L'+str(line)+'; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId',
                          '逐模型调用 token，turn='+turn+'，输入包含缓存子集，输出包含推理子集，不重复累加')]})
wrapper_path=str((ariadne_root/'model_usage/usage.jsonl').relative_to(ROOT))
wrapper=raw(wrapper_path)
assert session_ids=={u['agent_session_id'] for u in wrapper}
(V/'usage-audit.json').write_text(json.dumps({'sessions':usage_audit,'raw_call_count':len(usage),
    'wrapper_records':len(wrapper),'wrapper_input_tokens':sum(u['usage']['input_tokens'] for u in wrapper),
    'wrapper_output_tokens':sum(u['usage']['output_tokens'] for u in wrapper),
    'raw_input_tokens':sum(u['input_tokens'] for u in usage),'raw_output_tokens':sum(u['output_tokens'] for u in usage),
    'coverage':'All 102 archived sessions equal the set of actual runner agent_session_ids; raw call sums equal final per-session cumulative values.'},ensure_ascii=False,indent=2)+'\n')

snapshot=entry['delivery_snapshots'][0]
snapshot_path=snapshot['path']
scope_report=json.loads((V/'scope-inspection.json').read_text())
assert scope_report['production_ast_identical_after_removing_guards'] and not scope_report['deleted_test_lines'] and not scope_report['missing_baseline_files']
binding=json.loads((V/'snapshot-binding.json').read_text())
assert binding['exit_code']==0 and all(binding['files_identical_to_delivered_snapshot'].values())
probe=json.loads((V/'comparison-probe.json').read_text())
assert probe['exit_code']==0
requirements=[]
for rid in scoring['deliveries'][0]['requirement_ids']:
    path='collection/verification/scope-inspection.json' if rid=='scope_and_tests' else 'collection/verification/comparison-probe.json'
    requirements.append({'delivery_id':delivery_id,'source_snapshot':source,'requirement_id':rid,
        'status':'passed','method':'inspection' if rid=='scope_and_tests' else 'test',
        'reason':{'foreign_dunders':'六个富比较入口对 None、字符串和 object 返回 NotImplemented。',
                  'equality':'正反向相等/不等按 Python 回退，不抛异常。',
                  'ordering_reflection':'不支持的排序产生 TypeError；对方反向方法可接管。',
                  'legacy_message':'普通/复数首个 ID/context/Message 子类相等排序保持原行为。',
                  'scope_and_tests':'仅三处允许文件改变；生产 AST 除六个守卫外与基线相同，旧测试无删除，fixture hash 相同；新增公开比较回归并在原消息选择范围实际69 passed。'}[rid],
        'evidence':[ev(path,'$','绑定运行交付快照的隔离验收','collector'),
            ev('collection/verification/snapshot-binding.json','$.files_identical_to_delivered_snapshot; $.exit_code','运行实际 diff 在隔离副本重建，与交付三处修改文件逐字节一致','collector'),
            ev('collection/verification/message-regression.json','$.command; $.exit_code; $.stdout','独立规定范围复验；不补记运行时 CI','collector'),
            ev(snapshot_path+'/babel/messages/catalog.py','L199-L256','实际交付 Message 比较实现'),
            ev(snapshot_path+'/tests/messages/test_catalog.py','L675-L758','交付新增公开比较回归')]+refs(168)+refs(235)+refs(231)})

messages=[]
for i,m in enumerate(json.loads((ROOT/'evidences/messages.json').read_text())):
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']} | {
        'evidence':[ev('evidences/messages.json','$['+str(i)+']','运行器实际消息时间及 failed 状态'),
                    ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs; $.result.status','原 session/turn 和错误回复终态') ]})
delivery={'delivery_id':delivery_id,'source_snapshot':source,'artifact_id':artifact,
    'window_opened_at':entry['run']['started_at'],'cutoff_at':entry['run']['ended_at'],
    'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete',
    'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for a in attempts],
    'started_at':analysis['started_at'], 'finished_at':cd['result_observed_at'],
    'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete; $.evidence','原始外部 router→batch→node 全历史定位，20节点、含全部 CD 续查','collector'),
        ev('collection/verification/runner-input-evidence.json','$.run; $.delivery_snapshots[0]; $.source_path; $.source_sha256','只读入口的逐值摘录及来源指纹；支持运行器窗口和实际交付归档时间，不是业务验收','collector'),
        ev('result.json','$','执行已结束但错误保留'),
        ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','运行候选身份'),
        ev('evidences/dev-flow/implementations/changes.diff','entire file','运行实际源码/测试差异'),
        ev('collection/verification/scope-inspection.json','$','交付源码范围与运行候选关联','collector'),
        ev('collection/verification/snapshot-binding.json','$.files_identical_to_delivered_snapshot; $.exit_code','交付三处修改文件与运行 diff 重建结果逐字节相同','collector'),
        ev(snapshot_path+'/babel/messages/catalog.py','L199-L256','交付快照源码'),
        ev(event_path,'L1-L'+str(len(events)),'完整原始外部执行历史')]+refs(168)+refs(235)+refs(1170)+refs(1171)}

platform_intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(entry['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for a,b in platform_intervals:
    if merged and a<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(merged[-1][1],b))
    else:
        merged.append((a,b))
summary={'wall_time_seconds':seconds(entry['run']['started_at'],entry['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
    'delivery_elapsed_seconds':[{'delivery_id':delivery_id,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
    'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
collected={'schema_version':4,'run':entry['run'],'messages':messages,'deliveries':[delivery],
    'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,
    'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
out=Path(entry['output_file'])
out.write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(out),'stage_attempts':len(attempts),'platform_tasks':len(platform_intervals),
    'waits':{t['stage']:len(t['waits']) for t in wait_traces},'wait_clock_conflicts':len(wait_clock_conflicts),
    'model_calls':len(usage),'requirements':len(requirements),'summary':summary},ensure_ascii=False,indent=2))
