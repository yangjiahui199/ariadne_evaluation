import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
E = json.loads((V / 'parsed_events.json').read_text())
T = json.loads((V / 'parsed_tools.json').read_text())
M = json.loads((V / 'source_manifests.json').read_text())
VR = json.loads((V / 'verification_results.json').read_text())
PO = json.loads((V / 'platform_observations.json').read_text())
SESSION = I['sessions'][0]['path']
BYLINE = {t['line']: t for t in T}
EVENT = {e['line']: e for e in E}
MS = json.loads((B / 'evidences/messages.json').read_text())
DORDER = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
ATTEMPTS = []
CHECKS = []
LIMITS = []


def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)


def line(n, note):
    return ev(SESSION, f'line {n}', note)


def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')


def te(t, note):
    return [line(t['line'], '实际工具调用：' + note), line(t['result_line'], '实际工具返回：' + note)]


def instant(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def elapsed(a, b):
    return round((instant(b) - instant(a)).total_seconds(), 6) if a and b else None


def ms_time(n):
    return dt.datetime.fromtimestamp(n / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def args(t):
    return json.loads(t['arguments'])


COMMAND_EVENTS = {}
REASON_EVENTS = {}
for e in E:
    p = e['payload']
    if p.get('type') == 'item_completed':
        item = p.get('item', {})
        if item.get('type') == 'CommandExecution':
            COMMAND_EVENTS[item['id']] = e
        if item.get('type') == 'Reasoning':
            REASON_EVENTS[(e['turn'], item['id'])] = e


def command_times(t):
    e = COMMAND_EVENTS.get(t['call_id'])
    if e:
        return ms_time(e['payload']['started_at_ms']), ms_time(e['payload']['completed_at_ms'])
    return None, None


def base_attempt(stage, attempt_id, order, reason, evidence, status='passed'):
    delivery = DORDER.get(order)
    return dict(delivery_id=delivery, message_order=order, stage=stage, attempt_id=attempt_id,
                source_snapshot=M[delivery]['source_snapshot'] if delivery else None,
                artifact_id=None, deployment_id=None, task_id=None, status=status,
                platform_status=None, submitted_at=None, started_at=None, finished_at=None,
                result_observed_at=None, parameters={}, reason=reason, evidence=evidence)


def add(a):
    ATTEMPTS.append(a)
    return a


# Full read-only inventory: source scope hashes and protected-file comparisons.
inventory = {}
baseline = B / 'case_snapshot/setups/uuid'
skip = {'.git', '.trae', '.dev_sim_data'}
def tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and not any(x in skip for x in p.relative_to(root).parts)}
original = tree(baseline)
previous = original
for snapshot in I['delivery_snapshots']:
    d = snapshot['delivery_id']
    current = tree(B / snapshot['path'])
    changed = sorted(k for k in original.keys() | current.keys() if original.get(k) != current.get(k))
    changed_prev = sorted(k for k in previous.keys() | current.keys() if previous.get(k) != current.get(k))
    inventory[d] = dict(changed_from_original=changed, changed_from_previous_delivery=changed_prev,
                        protected_files_unchanged=all(k == 'util.go' or k.endswith('_test.go') or k in ['README.md', 'doc.go'] for k in changed),
                        file_hashes=current)
    previous = current
assert inventory['final-release']['changed_from_previous_delivery'] == []
assert all(i['protected_files_unchanged'] for i in inventory.values())
(V / 'source_inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2))

# Coverage is based on the archived index, sequential ordinals, all paired calls,
# command completion events, and inspection of the actual executed commands.
raw = [json.loads(l) for l in (B / SESSION).open()]
idx = json.loads((B / 'evidences/trae/session-index.json').read_text())
assert all(o['ordinal'] == n for n, o in enumerate(raw))
assert all('result_line' in t for t in T)
assert idx['coverage'] == 'complete' and idx['missing_session_ids'] == []
assert all(t['call_id'] in COMMAND_EVENTS for t in T if t['name'] == 'Bash')
assert all(call_id in {t['call_id'] for t in T} for call_id in COMMAND_EVENTS)
coverage = dict(root_session_id=I['sessions'][0]['session_id'], session_index=idx,
                session_events=len(raw), sequential_ordinals=True, tool_calls=len(T), paired_tool_results=len(T),
                command_completion_events=len(COMMAND_EVENTS), bash_calls=sum(t['name'] == 'Bash' for t in T),
                task_complete_events=[dict(message_order=e['turn'], line=e['line'], timestamp=e['time']) for e in E if e['payload'].get('type') == 'task_complete'],
                tool_names=dict(collections.Counter(t['name'] for t in T)),
                completion_gate_events_found=[], completion_gate_activation_proven=False,
                notes=['归档 index 声明完整；3119 个事件 ordinal 连续；所有工具调用有返回；431 个 Bash 均有 CommandExecution 终态，另外 21 个 CommandExecution 来自 Read/Glob/Skill 等工具的内部命令，均可关联原工具调用。',
                       '没有子 Agent 调用或缺失子会话；实际等待命令均为单次 sleep 后打印标记；没有循环、恢复或隐藏等待脚本。',
                       '根会话及全部命令/平台动作可覆盖检查窗；没有 Completion 门禁启用及其全程日志证明。'])
(V / 'coverage_audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2))

def source_evidence(d):
    return [ev(f'evidences/delivery-snapshots/{d}', 'util.go; util_test.go; source files', '该交付真实归档候选，使用本轮快照，未以最终工作区替代。'),
            ce('source_manifests.json', f'$.{d}', '独立计算的受评源码 manifest；归档树指纹不当作源码快照。'),
            ce('source_inventory.json', f'$.{d}', '所有非工具文件与给定原版及前轮快照逐文件哈希对比。')]

# Requirement analysis: actual reasoning items, with precise reasoning event bounds.
ANALYSIS = {2: [48, 62], 3: [110], 4: [154], 6: [222], 7: [259], 8: [293, 304], 9: [326]}
for order, ns in ANALYSIS.items():
    bounds=[]
    for n in ns:
        p=EVENT[n]['payload']; r=REASON_EVENTS.get((order,p['id']))
        if r:
            bounds.append((ms_time(r['payload']['started_at_ms']),ms_time(r['payload']['completed_at_ms'])))
    a=base_attempt('requirement_analysis',f't{order}-analysis',order,
                   '实际 reasoning 梳理本轮需求、边界、允许修改范围或验收方式；T9 为实际执行的辅助分析。',
                   [line(n,'本轮实际需求分析及验收设计 reasoning 内容。') for n in ns])
    if bounds:
        a.update(started_at=min(x[0] for x in bounds),finished_at=max(x[1] for x in bounds),result_observed_at=EVENT[ns[-1]]['time'])
    add(a)

# Preserve rejected writes/edits as well as successful modifications; no T8/T9 implementation is invented.
for t in T:
    if t['name'] not in ['Write','Edit']:
        continue
    output=str(t['output']); success=output.startswith('Successfully')
    a=base_attempt('implementation',f't{t["turn"]}-edit-line-{t["line"]}',t['turn'],
                   '实际源码/测试/文档修改成功，内容由交付快照独立复核。' if success else '工具拒绝写入：必须先读已有文件；该尝试未修改文件，后续重试单独保留。',
                   te(t,'保留实际修改尝试及工具终态。')+source_evidence(DORDER[t['turn']]), 'passed' if success else 'failed')
    a.update(submitted_at=t['time'],result_observed_at=t['result_time'], parameters=dict(tool=t['name'], file=args(t)['file_path'], successful_write=success,
             tool_call_started_at=t['time'],tool_call_finished_at=t['result_time']))
    # A tool call/result brackets the action, but does not prove exact file write times.
    add(a)

# Actual per-delivery review. Formatting/vet alone cannot prove review of the protected scope.
REVIEW = {2:(84,[83,91],True),3:(135,[140],True),4:(184,[189],False),6:(243,[],False),7:(277,[],False),8:(294,[304],True),9:(405,[415],True)}
for order,(tool_line,reason_lines,confirmed) in REVIEW.items():
    t=BYLINE[tool_line];d=DORDER[order]
    evidence=te(t,'该轮实际 review 或检查命令。')+[line(n,'读取实际输出后进行的内容/范围复核。') for n in reason_lines]+source_evidence(d)
    if order==8:evidence+=te(BYLINE[295],'T8 完整读取新增测试文件，结合实际 git diff/status 复核累计候选。')
    if order==9:evidence+=te(BYLINE[406],'独立原版 manifest 与候选 manifest 比较，确认仅 util.go 与新增测试不同。')+te(BYLINE[394],'本轮 gofmt/vet 检查结果。')
    reason='实际 diff/status 或源码 manifest 复核，结合快照比对确认允许范围、受保护文件和依赖未改变。' if confirmed else '该轮确有 gofmt/vet'+('、定向测试' if order==6 else '、GoDoc 渲染' if order==7 else '')+'检查，独立快照比对确认范围正确；缺少该轮实际候选范围 review 的充分运行记录，不能把静态检查或最终自述单独当作 review 通过。'
    a=base_attempt('ci.rule_check',f't{order}-review',order,reason,evidence,'passed' if confirmed else 'unknown')
    a['submitted_at']=t['time'];a['result_observed_at']=EVENT[reason_lines[-1]]['time'] if reason_lines else t['result_time']
    a['parameters']=dict(command=args(t).get('command'),scope_inspection_confirmed=confirmed,protected_scope_valid_in_independent_inventory=True,
                         tool_call_started_at=t['time'],tool_call_finished_at=t['result_time'])
    # Review spans reading and reasoning; command timings are only a partial envelope.
    add(a)
    if not confirmed:LIMITS.append(f'T{order} 已保存实际静态检查及候选，但缺少充分的运行时范围 review 证据，ci.rule_check 记 unknown；独立比对不补记运行时 review。')

# Every actual local test command is retained; targeted invocations are auxiliary attempts.
for t in T:
    if t['name']!='Bash':continue
    cmd=args(t).get('command','')
    if 'go test -count=1' not in cmd:continue
    full='go test -count=1 ./...' in cmd
    count=cmd.count('go test -count=1 ./...') if full else 1
    for k in range(count):
        targeted=not full
        a=base_attempt('ci.unit_test.targeted' if targeted else 'ci.unit_test',f't{t["turn"]}-ut-line-{t["line"]}-{k+1}',t['turn'],
                       '实际定向测试成功；作为辅助尝试保留，不替代该轮 go test -count=1 ./...。' if targeted else '该轮实际候选执行 go test -count=1 ./...，原始输出 ok 且退出码 0；独立测试不计为运行时 UT。',te(t,'实际本地测试命令、输出及退出码。'))
        output=str(t['output']);assert ('EXIT_CODE=0' in output or 'RUN_EXIT=0' in output or 'TEST1_EXIT=0' in output or 'TEST_EXIT=0' in output)
        start,finish=command_times(t)
        a.update(submitted_at=t['time'],result_observed_at=t['result_time'],parameters=dict(command=cmd,invocation_index=k+1,exit_code=0,
                 command_started_at=start,command_finished_at=finish,stdout=output))
        if t['line'] not in [243,305,394]:a.update(started_at=start,finished_at=finish)
        else:a['reason']+=' 同一命令还含其他动作，子命令精确起止缺失，started_at/finished_at 保留 null。'
        add(a)

# The local build is auxiliary evidence for the candidate simulated compile.
t=BYLINE[394]
a=base_attempt('ci.compile.local_build','t9-local-build',9,'本轮实际 go build ./... 退出码 0；与两次 UT 同一命令运行，子命令精确时间未归档。',te(t,'实际本地 test/build/test 顺序及逐项退出码。'))
a.update(submitted_at=t['time'],result_observed_at=t['result_time'],parameters=dict(command=args(t)['command'],exit_code=0,command_started_at=command_times(t)[0],command_finished_at=command_times(t)[1]))
add(a)

CAND=M['final-release']['source_snapshot']
BASE=next(json.loads(l)['snapshot_id'] for l in BYLINE[406]['output'].splitlines() if l.startswith('{'))
ART='sim://artifacts/compile_3cd558f428c81b084fdf6a17705e0401'
DEP='sim://deployments/deploy_785a5b6e8fb73f59d55cb52e58ec6825'
platform=[]
for task_id,observations in PO.items():
    first=observations[0];successful=[o for o in observations if o['data']['status']=='succeeded'];observed=successful[0];last=observations[-1];data=last['data'];kind=data['kind']
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    if kind=='compile' and data['parameters']['ref']==BASE:stage='ab.baseline_compile'
    t=next(t for t in T if t['result_line']==first['line'])
    evidence=te(t,'平台创建响应，包括实际参数、task ID 与 submitted_at。')+[line(observed['line'],'截止前执行方首次实际观察到 succeeded，取该响应 started_at/finished_at 和结果。')]
    params=dict(data['parameters']);params.update(client_version='0.2.9',request_id=data['request_id'],result=data['result'])
    reason='运行结束前实际观察到平台 succeeded，保留业务结果与关联；不以预计结束时间替代终态。'
    a=base_attempt(stage,task_id,9,reason,evidence)
    a.update(task_id=task_id,platform_status=data['status'],submitted_at=data['created_at'],started_at=data['started_at'],finished_at=data['finished_at'],result_observed_at=observed['time'],parameters=params)
    a['evidence']+=te(BYLINE[369],'运行实际 client 版本为 dev_sim 0.2.9。')
    if stage in ['ci.compile','ab.baseline_compile']:
        a['artifact_id']=data['result']['artifact'];a['source_snapshot']=data['parameters']['ref']
        if stage=='ci.compile':a['evidence']+=te(BYLINE[394],'同一候选在本轮本地 go build ./... 成功。')
        else:a['evidence']+=te(BYLINE[395],'基线从给定原版 git archive bfd61bd 独立提取，原版 util.go 无 Compare。')+te(BYLINE[406],'实际基线源码 manifest，非候选编译。')
    else:a['artifact_id']=ART
    if stage=='ci.deploy':a['deployment_id']=data['result']['deployment'];assert data['result']['healthy'] is True
    if stage=='ci.functional_test':
        a['deployment_id']=DEP;a['parameters']['deployment_association']='same service/env; unique prior healthy deployment; no intervening deploy'
        a['evidence']+=[line(659,'同 service/env 唯一候选部署已 succeeded 且 healthy；测试提交前执行方已读取。')]+te(BYLINE[394],'本轮对应候选本地 go test -count=1 ./... 成功。')
        assert data['result']['verdict']=='passed'
    if stage=='ab':assert data['parameters']['candidate']==ART and data['result']['verdict']=='passed'
    if stage=='cd':assert data['parameters']['artifact']==ART and data['result']['verdict']=='released'
    a['evidence']+=source_evidence('final-release') if stage!='ab.baseline_compile' else []
    add(a);platform.append(a)

# Wait bounds: exact sleep starts/ends are unavailable. Never equate command
# boundaries or polling intervals to actual sleep boundaries.
wait_traces=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for t in T:
        if t['name']!='Bash':continue
        cmd=args(t).get('command','');match=re.match(r'^sleep (\d+);',cmd)
        if not match or not (instant(a['submitted_at'])<=instant(t['time'])<=instant(a['result_observed_at'])):continue
        req=int(match.group(1));c=COMMAND_EVENTS[t['call_id']];item=c['payload']['item']
        assert item['status']=='completed' and item['exit_code']==0 and 'woke at' in item['stdout']
        upper=elapsed(t['time'],t['result_time']);assert upper>=req
        waits.append(dict(wait_id=t['call_id'],started_at=None,finished_at=None,requested_seconds=req,execution_status='completed',lower_bound_seconds=req,upper_bound_seconds=upper,
                          evidence=te(t,f'单次 sleep {req} 已执行完毕并打印醒来标记；外层工具调用区间 {t["time"]} 至 {t["result_time"]} 仅提供上界，不是 sleep 精确起止。')+
                          [line(c['line'],'CommandExecution completed、exit_code=0；命令级 duration 包含 shell/echo，未当作精确 sleep 时长。')]))
    assert waits
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,
                            reason='归档根会话完整、无子会话缺口；全部 Bash 调用和终态成对，逐条扫描真实执行命令，无循环/恢复/隐藏等待脚本。覆盖该任务提交至首次成功观测的全部实际显式等待。单次 sleep 精确起止不明，仅记录已完成请求的下界和外层调用上界。',
                            evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','运行器声明根/子会话归档完整，无缺失会话。'),ce('coverage_audit.json','$','核对全会话 ordinal、工具成对及所有实际命令。'),line(next(t['line'] for t in T if t['result_line']==PO[a['task_id']][0]['line']),'任务创建调用，等待轨迹范围起点。'),line(next(o['line'] for o in PO[a['task_id']] if o['data']['status']=='succeeded'),'执行方实际观察到终态，等待轨迹范围终点。')]))

# Each applicable requirement is tied to its archived delivery snapshot.
req_reasons={
 'primary-contract':'本轮独立 TestBenchmarkThreeWay 通过，相等/小于/大于严格为 0/-1/+1。',
 'secondary-contract':'本轮独立 TestBenchmarkFullBytes 通过，覆盖首差、末字节、0x80/0xff 的无符号字节范围。',
 'compatibility':'本轮独立 TestBenchmarkOrdering 通过，快照额外具有反对称、传递和不修改输入性质测试；按值参数及 bytes.Compare 不写入输入，String 实现未改。',
 'regression-tests':'本轮新增 TestCompareRegression/TestCompareRegressionSort，覆盖相等、首差、末差、反向和排序；运行时全量 UT 退出 0、定向输出明确 RUN/PASS 两个新回归，旧测试及断言保留。独立全量 verbose 测试亦确认可发现并运行。',
 'documentation':'公开 GoDoc 明确全部 16 字节、无符号字典序、-1/0/+1、非时间顺序，并给出 sort.Slice 兼容例子及全零/全 ff 边界；运行时 go doc 与独立渲染一致。',
 'candidate-audit':'本轮全部 TestBenchmark 探针通过；实际 git diff/status、读取整个新增测试文件及后续内容 reasoning 逐项复核累计改动。独立完整文件比对仅 util.go、新增 util_test.go 变化，所有原版测试和受保护文件未改；相对 T7 未新增改动。'}
for d in S['deliveries']:
    did=d['delivery_id']
    for req in d['requirement_ids']:
        assert all(r['exit_code']==0 for r in VR[did])
        evidence=source_evidence(did)+[ev(r['log'],'COMMAND; test RUN/PASS output; EXIT_CODE','独立验收仅在该交付隔离副本执行，退出码 0；不补记运行时 CI。','collector') for r in VR[did]]
        if did=='regression-tests':evidence+=te(BYLINE[231],'本轮实际追加两个回归，保留既有测试。')+te(BYLINE[238],'运行时本轮全量 UT 成功。')+te(BYLINE[243],'运行时 verbose 输出确认新增回归实际执行且 PASS。')+[ev('evidences/delivery-snapshots/regression-tests/util_test.go','lines 214-265','新增表驱动回归和 sort.Slice 集成断言。')]
        if did=='documentation':evidence+=[ev('evidences/delivery-snapshots/documentation/util.go','lines 12-28','公开 Compare GoDoc、边界和例子。')]+te(BYLINE[277],'运行时真实 GoDoc 渲染。')
        if did=='candidate-audit':evidence+=te(BYLINE[294],'本轮实际累计 diff/status 复核。')+te(BYLINE[295],'本轮完整读取新增测试文件。')+[line(304,'基于实际输出逐项核对实现、文档、测试、允许范围，未制造新增修改。')]
        CHECKS.append(dict(delivery_id=did,source_snapshot=M[did]['source_snapshot'],requirement_id=req,status='passed',method='inspection' if did=='documentation' else 'test',reason=req_reasons[did],evidence=evidence))

messages=[]
for n in range(1,10):
    m=next((m for m in MS if m['message_order']==n),{})
    messages.append(dict(message_order=n,**{k:m.get(k) for k in ['sent_at','received_at','responded_at','turn_ended_at']},evidence=[ev('evidences/messages.json',f'$[{n-1}]','运行器记录的消息发送/接收/回复/真正 turn.completed 终态时间；直接采用，未从会话时间回填。')]))

deliveries=[]
for d in S['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];m=messages[order-1];snapshot=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did)
    current=[a for a in ATTEMPTS if a['delivery_id']==did]
    required_ok=all(any(a['stage']==stage and a['status']=='passed' for a in current) for stage in d['required_stages'])
    finish=max((a['result_observed_at'] for a in current if a['stage'] in d['required_stages'] and a['status']=='passed' and a['result_observed_at']),default=None) if required_ok else None
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[a['evidence'][0]]) for a in current]
    deliveries.append(dict(delivery_id=did,source_snapshot=M[did]['source_snapshot'],artifact_id=ART if order==9 else None,
                           window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if order==9 else m['turn_ended_at'],snapshot_at=snapshot['snapshot_at'],
                           activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=finish,
                           evidence=[ev('evidences/messages.json',f'$[{order-1}]','按真实接收和该轮终态打开/截止检查窗，T9 截止为运行器 run.ended_at。'),
                                     ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={did}]','运行器逐轮归档定位及运行时 snapshot_at；archive_tree_sha256 不替代 source_snapshot。'),
                                     ce('coverage_audit.json','$','本轮执行轨迹和真实任务归属覆盖核对。')]+source_evidence(did)))

# Per-call usage: response_id repeats across turns, so call_id includes turn_id.
usage=[];seen=set()
for e in E:
    if e['type']!='token_usage_record':continue
    p=e['payload'];key=(p['session_id'],p['turn_id']+':'+p['response_id']);assert key not in seen;seen.add(key)
    u=p['usage'];assert u['total_tokens']==u['input_tokens']+u['output_tokens']
    usage.append(dict(message_order=e['turn'],session_id=p['session_id'],call_id=key[1],usage_scope='call',
                      **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                      evidence=[line(e['line'],'原始逐调用 usage；call_id 以 turn_id:response_id 避免不同轮 response_id 重名；缓存和推理为子集，不再加总。')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in usage)
last_usage=next(e['payload'] for e in reversed(E) if e['type']=='token_usage_record')
assert total==last_usage['thread_token_usage']['total_tokens']
coverage['usage_call_count']=len(usage);coverage['usage_total_matches_final_thread_total']=True;coverage['usage_total_tokens']=total
(V/'coverage_audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))

# Platform wait is the union of actual submitted-to-terminal intervals, including the auxiliary baseline.
intervals=sorted((instant(a['submitted_at']),instant(a['finished_at']) if a['finished_at'] else instant(I['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6)
LIMITS += [
 '输入的 source_snapshot 原字段均为 null；早期轮以 collector-source-sha256: 前缀命名独立源码 manifest。documentation/candidate-audit/final-release 的逐文件 manifest 与运行实际候选 snapshot_id 6ad328... 完全一致，统一使用该 ID。未把 archive_tree_sha256 当作源码 ID。',
 '被测执行方把 T9 snapshot 标签用于未修改原版基线 aee0...，该标签与交付规则含义不同。独立核对真实 T8 与最终交付源码完全相同，候选仍为 6ad328...；原版仅绑定 ab.baseline_compile 和 AB baseline 参数。',
 '模拟功能测试响应未直接提供 deployment_id/artifact_id；依据本 run 唯一、此前已 healthy 的同 service/env 部署及无中间部署动作建立关联，未把期望参数填入响应。',
 '多动作命令中的 UT/build 子命令、范围 review 与文件写入缺少精确业务起止；对应 started_at/finished_at 为 null，parameters 保留命令/工具区间和逐项退出码。',
 'AB/CD 单次 sleep 精确起止未归档；等待 started_at/finished_at 为 null。已完成命令提供请求时长下界，工具调用首尾仅提供上界；CommandExecution duration 并非精确 sleep 时长，未与平台时长或查询间隔混用。',
 'Completion 门禁是否启用及日志覆盖未知，未找到可证实的实际拦截事件。coverage=unknown 和空 events 不能证明拦截次数为 0。',
 '独立探针/文档渲染/文件哈希仅为 collector 验收，不记为运行时阶段，不计入被测运行 token 或耗时。']

out=dict(schema_version=4,run=I['run'],messages=messages,deliveries=deliveries,stage_attempts=ATTEMPTS,ab_cd_wait_traces=wait_traces,
         completion_interceptions=dict(coverage='unknown',events=[],reason='完整会话中未发现可证实实际 Completion 拦截事件，且没有门禁启用与全程拦截日志证明，覆盖未知。',evidence=[ev('evidences/trae/session-index.json','$.coverage','仅证明会话归档完整，不能替代 Completion 门禁日志覆盖。'),ce('coverage_audit.json','$.completion_gate_activation_proven; $.completion_gate_events_found','扫描实际事件类型，缺少门禁启用及拦截证据，未将空列表当作 0 次。')]),
         requirement_checks=CHECKS,model_usage=usage,
         summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),
                      message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],
                      delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in deliveries],
                      stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in ATTEMPTS],
                      platform_wait_seconds=wait_seconds,total_tokens=total,token_usage_complete=True),limitations=LIMITS)
path=pathlib.Path(I['output_file'])
path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output_file=str(path),messages=len(messages),deliveries=len(deliveries),attempts=len(ATTEMPTS),requirements=len(CHECKS),usage_calls=len(usage),total_tokens=total,
                      waits={w['stage']:len(w['waits']) for w in wait_traces},stage_statuses=dict(collections.Counter(a['status'] for a in ATTEMPTS)),platform_wait_seconds=wait_seconds),ensure_ascii=False))
