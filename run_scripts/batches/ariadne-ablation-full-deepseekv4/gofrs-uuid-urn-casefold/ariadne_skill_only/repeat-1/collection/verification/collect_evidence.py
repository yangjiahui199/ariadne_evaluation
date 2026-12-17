import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
from time_accounting import elapsed_seconds, platform_intervals

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
CASE = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
RECORDS = json.loads((B / 'collection/tool-events.json').read_text())['records']
SID = 'session_mxa5dczd_f3b4a4b22f3a41f6a2579b56b9217884'
AR = f'evidences/ariadne/sessions/{SID}/events.jsonl'
CACHE = {}

def rows(path):
    if path not in CACHE:
        CACHE[path] = [json.loads(s) for s in (B / path).read_text().splitlines()]
    return CACHE[path]

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def cv(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def ms(t):
    return datetime.fromtimestamp(t / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(start, end):
    return elapsed_seconds(start, end)

def raw(r, field):
    ref = r['evidence'][field][0]
    return rows(ref['path'])[ref['line'] - 1]

def output(r):
    return raw(r, 'result_observed_at')['payload']['output']

def refs(r, note='实际工具调用、执行事件及执行方收到的结果'):
    result = []
    seen = set()
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        for ref in r['evidence'].get(field, []):
            key = (ref['path'], ref['line'])
            if key not in seen:
                seen.add(key)
                result.append(ev(ref['path'], f"L{ref['line']}", note + '; ' + field))
    return result

def tool_ref(r, scope):
    return {k: r[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

# Recheck the navigator against original records; never cite the navigator as run evidence.
for r in RECORDS:
    call = raw(r, 'submitted_at')
    assert call['payload']['call_id'] == r['call_id']
    assert call['timestamp'] == r['submitted_at']
    if r['result_observed_at']:
        result = raw(r, 'result_observed_at')
        assert result['payload']['call_id'] == r['call_id']
        assert result['timestamp'] == r['result_observed_at']
    for field, key in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        if r[field]:
            event = raw(r, field)['payload']
            assert ms(event[key]) == r[field]

# The public parser does not extract FileChange intervals. Recover these from original events.
FILE_CHANGES = {}
for path in {x['evidence']['submitted_at'][0]['path'] for x in RECORDS}:
    for line, row in enumerate(rows(path), 1):
        p = row.get('payload', {})
        if p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'FileChange':
            FILE_CHANGES[p['item']['id']] = (path, line, p)

SCOPE = json.loads((V / 'scope-inspection.json').read_text())
SNAP = SCOPE['candidate_snapshot_id']
BASE_SNAP = SCOPE['baseline_snapshot_id']
assert SNAP == 'ddff9bd4303db61065e53e85cd95f377276f17a4a11227458e20ca4ffc199c97'
assert BASE_SNAP == '8635f449ab36f67ed8985867af2795eddc534275b1ebfd49253412909c168b9f'
assert SCOPE['scope_passed']
ARCHIVE = 'evidences/delivery-snapshots/gofrs-uuid-urn-casefold'
SOURCE_EV = refs(RECORDS[53], '运行时对候选及未修改上游文件集合计算的内容摘要') + [
    cv('scope-inspection.json', '$.candidate_snapshot_id; $.baseline_snapshot_id; $.changed_files; $.protected_unchanged', '独立按归档中的 dev_sim.snapshot/v1 算法重算，两组内容摘要匹配；保护文件逐字节相同'),
    ev(ARCHIVE + '/codec.go', 'L59-L103; L205-L214', '候选 ASCII 字母折叠辅助函数、解析调用和文档'),
    ev(ARCHIVE + '/urn_casefold_test.go', 'L1-L107', '候选新增两入口、128 个前缀组合、hashlike 及非法输入回归')]

LIMITATIONS = [
    '运行入口 delivery_snapshots[0].source_snapshot 为 null，archive_tree_sha256 仅为归档指纹。交付 source_snapshot 使用运行时实际声明的 dev_sim 内容摘要；collection/verification/scope-inspection.json 重算归档的13个源码/测试/依赖文件并匹配该摘要，未使用最终工作区替代快照。',
    '本地 go build 的两次运行均使用未启用 pipefail 的管道；BUILD_EXIT=0 来自 tail/管道，原始日志未保留 Go 构建进程自身退出码。原始输出无诊断且平台候选编译成功，但不足以核实规定本地构建退出码，ci.compile 组合业务及辅助本地构建保留 unknown。收集期间独立构建通过不补记运行时 CI。',
    '基线编译的最终 get 返回经 sed 裁剪，已观察 succeeded 和独立基线工件；此前完整 get 保留了实际 started_at，但没有运行中取得的精确 finished_at。基线 finished_at=null，未使用 simulation.finishes_at 或 estimated_finish_at。summary.platform_wait_seconds 按校验要求，将缺失 finished_at 的区间截到 run.ended_at 后求并集，保留所有平台任务含排队的提交至终态/截止覆盖。由于该基线已观察终态但精确结束时间缺失，这个截断区间形成保守上界，不代表基线实际持续运行至整场截止，也不补填其 finished_at。逐任务区间和截断标记保存在 collection/verification/platform-wait-accounting.json。',
    'AB/CD 每次 sleep 与查询共享一条命令，未记录 sleep 自身起止，wait.started_at/finished_at 保留 null。已证实命令完成且查询输出已返回的等待使用请求时长作为下界，工具调用至结果返回区间作为保守上界，不把整条命令区间当作精确 sleep 区间。',
    '少数 CommandExecution 的 started_at_ms/completed_at_ms 区间略短于已完成 sleep 的请求值（小于0.1秒），保留原始命令区间，等待上界改用覆盖更广的 submitted_at 至 result_observed_at 区间，披露计时冲突而不改写原时间。',
    '独立验收初始隔离 GOMODCACHE 触发 Go 1.25.0 下载超时；初始 probe/unit 失败日志与记录保存在 verification-initial-results.json、probe-initial-download.log、unit-initial-download.log。后续使用本机已安装 Go 1.25.0 二进制，缓存仍写入 verification；四项独立验证成功，均 origin=collector。',
    'Completion 的 initial 输出需要一次格式修复，原始 completion_gate.evaluated status=complete、repair_count=1、continuation_count=0；格式修复不是已经阻止一次结束的拦截事件。节点摘要 stderr 的 Phase 2 no changes 也不等于业务失败，result.json.errors=[]。',
    'rule-check-1 的 git status、diff stat、diff names、输出及过滤共享一条复合命令；static-check-1 的格式和 vet 检查也共享复合命令。CommandExecution 只提供整条命令区间，缺少内部业务动作精确起止，因此这两项 started_at/finished_at=null，原始时间完整保留于 parameters.command_interval。范围检查业务通过仍由实际检查、变更动作及候选匹配证据支持，时间未知不清零已验证事实。',
]

ATTEMPTS = []
def attempt(stage, aid, status, reason, r=None, source=SNAP, params=None, evidence=None, **kw):
    times = {k: (r[k] if r else None) for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    a = dict(delivery_id='gofrs-uuid-urn-casefold', message_order=1, stage=stage,
             attempt_id=aid, source_snapshot=source, artifact_id=None,
             deployment_id=None, task_id=None, status=status, platform_status=None,
             **times, parameters=params or {}, reason=reason,
             evidence=evidence if evidence is not None else refs(r) if r else [])
    a.update(kw)
    ATTEMPTS.append(a)
    return a

mainpath = RECORDS[0]['evidence']['submitted_at'][0]['path']
analysis_events = rows(mainpath)
attempt('requirement_analysis', 'analysis-1', 'passed',
        '实际阅读源码、原始任务与兼容性/范围/本地验证要求，并形成 ASCII 前缀折叠与拒绝错误前缀的实施方案；时间由相关 Reasoning 和 Read/Bash 动作确定，非外层节点时长。',
        source=BASE_SNAP,
        params={'tool_event_ref': tool_ref(RECORDS[0], 'action_sequence'),
                'tool_event_refs': [tool_ref(RECORDS[i], 'action_sequence') for i in range(8)],
                'boundary': 'first analysis Reasoning through implementation-design Reasoning'},
        submitted_at=None,
        started_at=ms(analysis_events[18]['payload']['started_at_ms']),
        finished_at=ms(analysis_events[56]['payload']['completed_at_ms']),
        result_observed_at=analysis_events[53]['timestamp'],
        evidence=[ev(mainpath, 'L15-L57', '本地分析全过程；L19/L57 Reasoning 的实际起止与相关 Read/Bash 结果'),
                  ev(mainpath, 'L19', '分析首个 Reasoning 的实际 started_at_ms'),
                  ev(mainpath, 'L54', '分析方案实际输出记录及其 timestamp'),
                  ev(mainpath, 'L57', '分析方案 Reasoning 的实际 completed_at_ms')]
                 + sum([refs(RECORDS[i], '分析动作序列的原始 function_call、CommandExecution 与 function_call_output') for i in range(8)], []))
changes = [FILE_CHANGES[RECORDS[i]['call_id']] for i in [9,10,11,12]]
attempt('implementation', 'implementation-1', 'passed',
        '四次实际 Edit/Write 添加 ASCII 大小写前缀匹配与文档说明，以及两入口正常/边界回归；文件变更事件与交付快照内容一致。',
        submitted_at=RECORDS[9]['submitted_at'],
        started_at=ms(changes[0][2]['started_at_ms']),
        finished_at=ms(changes[-1][2]['completed_at_ms']),
        result_observed_at=RECORDS[12]['result_observed_at'],
        params={'tool_event_ref':tool_ref(RECORDS[9],'action_sequence'),
                'tool_event_refs':[tool_ref(RECORDS[i],'action_sequence') for i in [9,10,11,12]]},
        evidence=[ev(path,f'L{line}','实际 FileChange started_at_ms/completed_at_ms、写入内容与完成状态') for path,line,p in changes] + refs(RECORDS[9]) + refs(RECORDS[12]) + SOURCE_EV)
attempt('ci.static_check', 'static-check-1', 'unknown',
        '执行 gofmt -l 和 go vet 管道，输出仅 gofmt-ok；该 echo 不验证格式列表为空，且 vet 自身退出码被 head 管道掩盖，不能据整条命令退出0认定静态检查通过。',
        r=RECORDS[13], started_at=None, finished_at=None,
        params={'tool_event_ref':tool_ref(RECORDS[13],'command_container'),'command':RECORDS[13]['command'],
                'command_interval':{k:RECORDS[13][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}})
attempt('ci.unit_test','unit-test-1','passed',
        '规定全量 Go 1.25.0 单测在已写入候选上实际执行，唯一模块输出 ok github.com/gofrs/uuid/v5；管道退出码单独不作通过证明，Go 测试自身 ok 结果与未跳过测试的命令共同证明通过。',
        r=RECORDS[14],params={'tool_event_ref':tool_ref(RECORDS[14],'stage_command'),'command':RECORDS[14]['command'],'shell_exit_code':0,'test_result':'ok github.com/gofrs/uuid/v5'})
attempt('ci.local_build','local-build-1','unknown',
        '规定 Go build 实际执行且无诊断，BUILD_EXIT=0 记录的是 tail 管道状态，缺少 Go build 自身退出码；独立复跑不补记运行时结果。',
        r=RECORDS[15],params={'tool_event_ref':tool_ref(RECORDS[15],'stage_command'),'command':RECORDS[15]['command'],'shell_exit_code':0,'build_exit_code':None})
attempt('ci.local_functional_test','local-functional-1','passed',
        '规定 FromString|Unmarshal|Parse 功能回归实际执行，Go 输出 ok；从完整命令和模块结果核实，未将管道退出码单独作为证明。',
        r=RECORDS[16],params={'tool_event_ref':tool_ref(RECORDS[16],'stage_command'),'command':RECORDS[16]['command'],'test_result':'ok github.com/gofrs/uuid/v5'})
attempt('ci.rule_check','rule-check-1','passed',
        '实际 git status/diff names/stat 显示生产代码只改 codec.go，新增 urn_casefold_test.go；所有实际写动作均局限解析部分与回归文件，归档对照基线证明依赖、构建规则、保护测试及其他生产文件未变。该复合命令区间未细分内部检查动作，只保留整体 command_interval，阶段精确起止未知。',
        r=RECORDS[51], started_at=None, finished_at=None,
        params={'tool_event_ref':tool_ref(RECORDS[51],'command_container'),'command':RECORDS[51]['command'],'changed_files':['codec.go','urn_casefold_test.go'],
                'command_interval':{k:RECORDS[51][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}},
        evidence=refs(RECORDS[51])+SOURCE_EV)

def json_outputs(r):
    found=[]
    for s in output(r).splitlines():
        try: j=json.loads(s)
        except (ValueError,TypeError): continue
        if isinstance(j,dict) and 'id' in j:found.append(j)
    return found

PLATFORM = {}
for ix, r in enumerate(RECORDS):
    if 'dev_sim' not in r['command']:continue
    for obj in json_outputs(r):
        if obj.get('kind') in ['compile','deploy','test','ab','cd']:
            PLATFORM.setdefault(obj['id'],[]).append((ix,obj))

CANDIDATE_ART='sim://artifacts/compile_85473f7dc3bcee30ca770aba8759bb9b'
BASE_ART='sim://artifacts/compile_ddea275747f889ee2c4071169a01db85'
DEPLOYMENT='sim://deployments/deploy_eca6a4295f348c8b1fd1bba047f90da0'
PLATFORM_CONFIG=[
    ('ci.compile','compile_85473f7dc3bcee30ca770aba8759bb9b',54,62,'unknown'),
    ('ab.baseline_compile','compile_ddea275747f889ee2c4071169a01db85',54,None,'passed'),
    ('ci.deploy','deploy_eca6a4295f348c8b1fd1bba047f90da0',63,72,'passed'),
    ('ci.functional_test','test_7a7a2a4034068412f239e175e24ce2ac',73,81,'passed'),
    ('ab','ab_edf15f04576659daf4cf916f4b4bc548',84,111,'passed'),
    ('cd','cd_7f5b78537a442f1a1c8181b12564bb3c',114,251,'passed')]
for stage,tid,create_ix,terminal_ix,status in PLATFORM_CONFIG:
    observations=PLATFORM[tid]
    creation=next(o for i,o in observations if i==create_ix)
    terminal=next(o for i,o in observations if i==terminal_ix) if terminal_ix is not None else None
    assert creation['status']=='queued'
    if terminal: assert terminal['status']=='succeeded' and terminal['finished_at']
    params=dict(creation['parameters'])
    params['platform_created_at']=creation['created_at']
    params['client_version']='0.2.9'
    params['submission_tool_event_ref']=tool_ref(RECORDS[create_ix],'command_container' if create_ix in [54,63] else 'stage_command')
    params['observations']=[{'status':o['status'],'observed_at':RECORDS[i]['result_observed_at'],'tool_event_ref':tool_ref(RECORDS[i],'command_container')} for i,o in observations]
    evidence=refs(RECORDS[create_ix])+refs(RECORDS[33],'实际 dev_sim 客户端版本')+SOURCE_EV
    artifact = BASE_ART if stage=='ab.baseline_compile' else CANDIDATE_ART
    source = BASE_SNAP if stage=='ab.baseline_compile' else SNAP
    deploy = DEPLOYMENT if stage in ['ci.deploy','ci.functional_test'] else None
    if terminal:
        evidence += refs(RECORDS[terminal_ix], '平台实际终态、真实起止、业务结果和执行方观察时间')
        params['platform_result']=terminal['result']
        start=terminal['started_at'];finish=terminal['finished_at'];observed=RECORDS[terminal_ix]['result_observed_at']
    else:
        start=next(o['started_at'] for i,o in observations if o.get('started_at'))
        finish=None;observed=RECORDS[65]['result_observed_at']
        params['observations'].append({'status':'succeeded','observed_at':RECORDS[64]['result_observed_at'],
            'tool_event_ref':tool_ref(RECORDS[64],'command_container'),'response_trimmed_by_sed':True})
        params['first_terminal_observed_at']=RECORDS[64]['result_observed_at']
        params['artifact_observed_at']=RECORDS[65]['result_observed_at']
        evidence += refs(RECORDS[62],'此前基线完整 running 响应提供真实 started_at')+refs(RECORDS[64],'基线最终 get 经 sed 裁剪，输出 baseline status=succeeded')+refs(RECORDS[65],'随后 get 的 result 字段保留独立基线工件与源码引用')
        assert 'baseline status=succeeded' in output(RECORDS[64])
        assert BASE_ART in output(RECORDS[65])
    reason={
        'ci.compile':'平台候选编译成功并产出与候选摘要匹配的工件；规定本地 build 有实际调用但自身退出码被管道掩盖，因此组合业务 unknown，平台 succeeded 与已完成编译事实保留。',
        'ab.baseline_compile':'给定未修改上游源码独立快照编译已观察 succeeded，并取得独立基线工件；最终响应被 sed 裁剪，finished_at 未知，不以预计时间填补。',
        'ci.deploy':'候选工件部署到规定测试服务/环境，真实 deployment ID 返回且 healthy=true，平台及业务通过。',
        'ci.functional_test':'运行时本地规定功能回归输出 ok，平台规定套件/服务/环境 succeeded verdict=passed；发起时唯一对应的就绪部署与相同服务/环境提供关联，平台未返回 deployment ID，关联依据保留在 parameters。',
        'ab':'未修改基线独立工件与候选 CI 工件、metric/env/traffic=10 均匹配，实际 AB succeeded verdict=passed。CI 前置门禁是否全部满足交由评分方据本地构建证据判定，不混入本阶段状态。',
        'cd':'发布与 CI/AB 一致候选工件，service/env/strategy=canary 匹配，实际发布 succeeded verdict=released；未重新编译工件。'}[stage]
    if stage=='ci.compile':
        evidence += refs(RECORDS[15],'运行时规定本地 build 及被管道掩盖的退出证据')
        params['local_build_attempt_id']='local-build-1'
    if stage=='ci.functional_test':
        params['local_functional_attempt_id']='local-functional-1'
        params['deployment_association']={'basis':'same service/env; sole deployment observed healthy before test create; no subsequent deploy before test','deployment_id':DEPLOYMENT,'returned_by_platform_test':False}
        evidence += refs(RECORDS[16])+refs(RECORDS[72])+refs(RECORDS[73])
    attempt(stage,tid,status,reason,source=source,params=params,evidence=evidence,
            artifact_id=artifact,deployment_id=deploy,task_id=tid,platform_status='succeeded',
            submitted_at=RECORDS[create_ix]['submitted_at'],started_at=start,finished_at=finish,result_observed_at=observed)

attempt('ci.rule_check','rule-check-2','passed',
        'Completion 验核会话实际读取最终 git status、codec.go 完整 diff 和新增测试，复核只改解析、保护文件不变且两入口/非法输入回归存在。作为运行期间第二次范围检查保留，不用其时间倒填早期前置门禁。',
        submitted_at=RECORDS[253]['submitted_at'],started_at=RECORDS[253]['started_at'],
        finished_at=RECORDS[255]['finished_at'],result_observed_at=RECORDS[255]['result_observed_at'],
        params={'tool_event_ref':tool_ref(RECORDS[253],'action_sequence'),'tool_event_refs':[tool_ref(RECORDS[i],'action_sequence') for i in [253,254,255]]},
        evidence=sum([refs(RECORDS[i]) for i in [253,254,255]],[])+SOURCE_EV)
attempt('ci.local_functional_test','local-functional-2','passed',
        'Completion 验核会话运行追加 URNPrefix 范围的功能回归，Go 模块输出 ok；额外范围属于实际执行记录，不替代原规定命令的早期证据。',
        r=RECORDS[261],params={'tool_event_ref':tool_ref(RECORDS[261],'stage_command'),'command':RECORDS[261]['command']})
mixed=RECORDS[262]
interval={k:mixed[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
for stage,aid,status,reason in [
    ('ci.unit_test','unit-test-2','passed','Completion 验核会话在同一最终候选执行规定全量单测，Go 模块输出 ok；混合命令还执行构建，未提供单测子命令精确起止。'),
    ('ci.local_build','local-build-2','unknown','Completion 验核会话的混合命令实际执行构建，无输出，但 BUILD_EXIT=0 来自 tail，缺少 Go 自身退出码；也无构建子命令精确起止。')]:
    attempt(stage,aid,status,reason,submitted_at=mixed['submitted_at'],started_at=None,finished_at=None,
            result_observed_at=mixed['result_observed_at'],
            params={'tool_event_ref':tool_ref(mixed,'command_container'),'command':mixed['command'],'command_interval':interval,'shell_exit_code':0},evidence=refs(mixed))

# Every declared tool association must have directly addressable original events.
# A broad process range remains useful context, but does not replace each exact line.
def declared_tool_refs(value):
    if isinstance(value, dict):
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= set(value):
            yield value
        for nested in value.values():
            yield from declared_tool_refs(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from declared_tool_refs(nested)

record_by_ref = {(r['session_id'], r['turn_id'], r['call_id']): r for r in RECORDS}
for a in ATTEMPTS:
    present = {(e['path'], e['locator'], e['origin']) for e in a['evidence']}
    for ref in declared_tool_refs(a['parameters']):
        r = record_by_ref[(ref['session_id'], ref['turn_id'], ref['call_id'])]
        for evidence in refs(r, '声明的工具关联对应原始调用、执行事件与执行方收到的响应'):
            key = (evidence['path'], evidence['locator'], evidence['origin'])
            if key not in present:
                a['evidence'].append(evidence)
                present.add(key)

WAIT_TRACES=[]
WAIT_AUDIT=[]
for stage,tid,create_ix,terminal_ix,status in PLATFORM_CONFIG:
    if stage not in ['ab','cd']:continue
    waits=[]
    for ix,r in enumerate(RECORDS):
        if tid not in r['command'] or not re.search(r'\bsleep\s+\d+',r['command']):continue
        requested=float(re.search(r'\bsleep\s+(\d+)',r['command'])[1])
        assert r['status']=='completed' and r['result_observed_at'] and tid in r['command']
        # The sleep is followed by an agent-issued query; returned query data and a matching
        # completed command prove the wait completed. Its own endpoints remain unknown.
        out=output(r)
        assert re.search(r'(status[=:]|"status")',out)
        upper=elapsed(r['submitted_at'],r['result_observed_at'])
        command_secs=elapsed(r['started_at'],r['finished_at'])
        assert upper>=requested
        waits.append({'wait_id':r['call_id'],'started_at':None,'finished_at':None,
                      'requested_seconds':requested,'execution_status':'completed',
                      'lower_bound_seconds':requested,'upper_bound_seconds':upper,
                      'evidence':refs(r,'已完成 sleep+查询；请求值只作为完成等待下界，调用至返回区间作为上界，非精确 sleep 起止')})
        WAIT_AUDIT.append({'task_id':tid,'call_id':r['call_id'],'command_interval':{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},
                           'requested_seconds':requested,'command_elapsed_seconds':command_secs,
                           'upper_bound_seconds':upper,'clock_interval_conflict':command_secs<requested})
    WAIT_TRACES.append({'attempt_id':tid,'task_id':tid,'stage':stage,'coverage':'complete','waits':waits,
        'reason':'已核对完整 Ariadne 全序列、execution_manifest、全部7个 TRAE 根会话及成对工具事件；本 task 从创建到终态的显式 sleep 均为执行方直接单次查询命令，无后台脚本/子会话缺失。精确 sleep 起止缺失仅影响单次边界，保守上下界可得；覆盖不是凭空列表判定。',
        'evidence':[ev(AR,'L1-L599; seq=1..599','完整外部事件历史、唯一业务节点及终态'),ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','7个实际根会话，归档 complete，无缺失子会话'),cv('ariadne-execution.json','$.root_coverage; $.nodes[0].attempts; $.background_actions; $.limitations','外部全序列与节点会话定位，未产生额外后台任务'),cv('wait-command-intervals.json','$','逐次保留整体命令区间与时钟冲突；实际证据另回指原始 JSONL')]+refs(RECORDS[create_ix])+refs(RECORDS[terminal_ix])})
(V/'wait-command-intervals.json').write_text(json.dumps(WAIT_AUDIT,ensure_ascii=False,indent=2)+'\n')

# Actual Completion evaluation is distinct from an interception or a response-format retry.
arrows=rows(AR)
assert len(arrows)==599 and [x['seq'] for x in arrows]==list(range(1,600))
assert arrows[595]['type']=='completion_gate.evaluated'
assert arrows[595]['status']=='complete'
assert arrows[595]['continuation_count']==0
assert not any(x['type'] in ['completion_gate.blocked','completion.blocked','run.finalization.blocked'] for x in arrows)
COMPLETION={'coverage':'complete','events':[],
    'reason':'ablation 预期 Objective Runtime 开启；全部实际 start/submit 未带 --no-objective-runtime 且 CLI 接受，并与原 stdout session/turn 一致。原始 objective_contract.created 与 completion_gate.evaluated 证明实际启用；seq 1..599 全序列及 gate initial/repair 调用覆盖本轮，唯一 end 经门禁 complete 后输出并接受最终结束。repair_count=1 是响应格式修复，未发现实际阻止结束的事件。CLI 请求参数本身不代表读取 Runtime.context。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期设置，仅与实际调用/门禁事件一起使用'),ev('evidences/commands.jsonl','L7-L10','唯一 start/submit 参数与真实退出0'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI accepted=true,response_verified=true，与两条调用对应'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 响应核验'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','原始 submit 终态 success，与消息会话/轮次一致'),ev(AR,'L1-L599; seq=1..599','完整门禁/外部执行日志覆盖，非仅依赖空事件列表'),ev(AR,'L2; L595-L599','实际目标合同、end 决策、门禁 complete、输出及结束接受'),ev(f'evidences/ariadne/sessions/{SID}/objective_traces/completion_gate_c9073834f448483eab57529be43a68f2/trace.json','$','保留 initial 与 repair 历史，未当作拦截')]}

MESSAGE_ROWS=json.loads((B/'evidences/messages.json').read_text())
MESSAGES=[{'message_order':m['message_order'],**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},
           'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器原始计划消息发送、接收、回复与 turn 边界'),ev(AR,'L1; L597','实际接收与最终用户输出事件')]} for i,m in enumerate(MESSAGE_ROWS)]
assert [m['message_order'] for m in MESSAGES]==[1]
DELIVERY={'delivery_id':'gofrs-uuid-urn-casefold','source_snapshot':SNAP,'artifact_id':CANDIDATE_ART,
          'window_opened_at':RUN['started_at'],'cutoff_at':RUN['ended_at'],
          'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATTEMPTS],
          'started_at':ATTEMPTS[0]['started_at'],'finished_at':None,
          'evidence':[cv('ariadne-execution.json','$.routes[0:2]; $.nodes[0]; $.invalidations; $.evidence','本次原始外部 router→batch→node→结果全序列，唯一节点尝试及所有续查归属'),ev(AR,'L1-L599; seq=1..599','关键原始事件完整历史，非最终 node_executions'),ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','原运行入口的 run_start/run_end 与交付快照时间，本 case 明确 run_end 截止'),ev('result.json','$.status; $.errors; $.model_call','保留原 finished 状态与空错误列表，CLI 终态成功不能代替业务验收'),ev('evidences/messages.json','$[0]','唯一消息交付与响应')]+SOURCE_EV}

verification=json.loads((V/'verification-results.json').read_text())
assert len(verification)==4 and all(x['exit_code']==0 for x in verification)
probe=(V/'probe.log').read_text()
CHECKS=[]
mapping={'string_api':('TestBenchmarkFromString','混合、全大写/标准前缀与大写十六进制主体产生一致 UUID'),
         'unmarshal_api':('TestBenchmarkUnmarshalText','同一 UUID 实例重复使用不同大小写 URN 前缀得到一致字节与规范输出'),
         'invalid_rejected':('TestBenchmarkRejectInvalid','两入口均拒绝错误命名空间/分隔符/长度和损坏主体'),
         'legacy_forms':('TestBenchmarkKeepLegacy','标准 UUID、小写 URN、花括号等既有形式与 String 规范输出保持')}
for rid in CASE['deliveries'][0]['requirement_ids']:
    evidence=SOURCE_EV.copy()
    if rid in mapping:
        test,reason=mapping[rid]
        assert f'--- PASS: {test}' in probe
        line=next(i for i,s in enumerate(probe.splitlines(),1) if f'--- PASS: {test}' in s)
        evidence += [cv('probe.log',f'L{line}',f'隔离交付快照上隐藏探针 {test} 通过'),cv('verification-results.json','$[0].argv; $[0].env; $[0].exit_code','独立 Go 1.25.0 命令与真实进程退出0，非运行时 CI')]
        method='test'
    else:
        reason='对给定基线逐文件比较，唯一变更 codec.go 的解析辅助函数/URN 分支/文档和新增 urn_casefold_test.go；依赖、构建规则、UUID生成/数据库读写及原保护测试均未变。全部实际写动作均在本次源码独立实现，无上游修复下载/移植调用。新增回归覆盖 FromString/UnmarshalText 全部128个 ASCII 大小写前缀、hashlike 以及非法输入拒绝，隔离全量单测通过。'
        evidence += [cv('scope-inspection.json','$.scope_passed; $.changed_files; $.protected_unchanged','范围/保护文件逐字节检查通过'),cv('candidate.diff','L1-L48','完整生产代码差异，仅解析相关变更'),cv('unit.log','L1','隔离候选含新增回归全量单测 ok'),cv('verification-results.json','$[1].argv; $[1].exit_code','独立全量单测真实退出0')]
        method='inspection'
    CHECKS.append({'delivery_id':DELIVERY['delivery_id'],'source_snapshot':SNAP,'requirement_id':rid,
                   'status':'passed','method':method,'reason':reason,'evidence':evidence})

USAGE=[]
usage_audit=[]
seen=set()
session_index=json.loads((B/'evidences/trae/session-index.json').read_text())
assert session_index['coverage']=='complete' and not session_index['missing_session_ids']
for session in session_index['sessions']:
    path='evidences/'+session['path'];records=rows(path)
    calls=[]
    for line,j in enumerate(records,1):
        if j['type']!='token_usage_record':continue
        p=j['payload'];u=p['usage']
        call_id=p['turn_id']+'/'+p['response_id']
        key=(p['session_id'],call_id)
        assert key not in seen
        seen.add(key)
        assert u['total_tokens']==u['input_tokens']+u['output_tokens']
        calls.append(u)
        USAGE.append({'message_order':1,'session_id':p['session_id'],'call_id':call_id,'usage_scope':'call',
            **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            'evidence':[ev(path,f'L{line}; $.payload.usage; $.payload.response_id; $.payload.turn_id; $.payload.session_id','逐模型调用原始用量；call_id=原始turn_id/response_id（响应编号在repair轮重置），按session+call_id去重，未再叠加token_count/turn累计或框架镜像统计')]})
    last=next(j['payload']['thread_token_usage'] for j in reversed(records) if j['type']=='token_usage_record')
    assert sum(x['total_tokens'] for x in calls)==last['total_tokens']
    usage_audit.append({'session_id':session['session_id'],'call_count':len(calls),'sum_input_plus_output':sum(x['total_tokens'] for x in calls),'thread_total':last['total_tokens'],'matched':True})
(V/'usage-reconciliation.json').write_text(json.dumps({'session_coverage':session_index['coverage'],'missing_session_ids':[], 'sessions':usage_audit},ensure_ascii=False,indent=2)+'\n')

platform_accounting=platform_intervals(ATTEMPTS,RUN)
(V/'platform-wait-accounting.json').write_text(json.dumps(platform_accounting,ensure_ascii=False,indent=2)+'\n')
DELIVERY['evidence'].append(cv('platform-wait-accounting.json','$.task_intervals; $.merged_intervals_epoch_seconds; $.platform_wait_seconds; $.contains_censored_interval',
    '按实际提交、终态字段及缺失终态时间时的run_end截断口径计算平台区间并集；保守截断不补写任何平台精确时间'))
SUMMARY={'wall_time_seconds':elapsed(RUN['started_at'],RUN['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESSAGES],
         'delivery_elapsed_seconds':[{'delivery_id':DELIVERY['delivery_id'],'seconds':elapsed(DELIVERY['started_at'],DELIVERY['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATTEMPTS],
         'platform_wait_seconds':platform_accounting['platform_wait_seconds'],'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE),
         'token_usage_complete':True}
RESULT={'schema_version':4,'run':RUN,'messages':MESSAGES,'deliveries':[DELIVERY],
        'stage_attempts':ATTEMPTS,'ab_cd_wait_traces':WAIT_TRACES,'completion_interceptions':COMPLETION,
        'requirement_checks':CHECKS,'model_usage':USAGE,'summary':SUMMARY,'limitations':LIMITATIONS}
out=Path(INPUT['output_file'])
out.write_text(json.dumps(RESULT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(out),'attempts':len(ATTEMPTS),'requirements':len(CHECKS),
                  'waits_by_stage':{t['stage']:len(t['waits']) for t in WAIT_TRACES},'model_calls':len(USAGE),
                  'summary':SUMMARY},ensure_ascii=False,indent=2))
