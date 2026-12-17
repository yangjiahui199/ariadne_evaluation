import json
import re
import hashlib
from datetime import datetime, timezone
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B/'collection/collect-input.json').read_text())
sc = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
schema = json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
raw_messages = json.loads((B/'evidences/messages.json').read_text())
calls = json.loads((V/'tool-index.json').read_text())
session_path = inp['sessions'][0]['path']
events = [json.loads(l) for l in (B/session_path).open()]
by_line = {c['line']:c for c in calls.values()}
snapshots = {s['delivery_id']:s for s in inp['delivery_snapshots']}
delivery_for_order = {d['message_orders'][0]:d['delivery_id'] for d in sc['deliveries']}
source_for_order = {n:snapshots[d]['path'] for n,d in delivery_for_order.items()}
CAND = 'c3846e753b27122a9cb0c57772dc683db79529e223120740a61b04a56635a31c'
BASE = '2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b'
source_for_order[9] = CAND

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)
def se(line, note):
    return ev(session_path, f'line {line}', note)
def ce(c, note):
    return [se(c['line'],note+'；原始调用参数'),se(c['output_line'],note+'；执行方当时收到的输出')]
def dt(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def iso_ms(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def seconds(a,b):
    return (dt(b)-dt(a)).total_seconds() if a and b else None
def wrapper(c):
    es=c.get('execution_events',[])
    return (iso_ms(es[0]['started_at_ms']),iso_ms(es[-1]['completed_at_ms'])) if es else (None,None)
def attempt(n,stage,aid,status,reason,evidence,parameters=None,start=None,finish=None,observed=None,submitted=None,source=None,artifact=None,deployment=None,task=None,platform=None):
    return dict(delivery_id=delivery_for_order.get(n),message_order=n,stage=stage,attempt_id=aid,source_snapshot=source if source is not None else source_for_order.get(n),artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=start,finished_at=finish,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence)

out=dict(schema_version=4,run=inp['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=[])
for i,m in enumerate(raw_messages):
    out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=[ev('evidences/messages.json',f'$[{i}]','消息时点、turn.completed 终态均直接采用运行器记录；保留与会话时点的区别')]))

# Record inspection facts without modifying any original snapshot.
inspection={'snapshots':{},'historical_reference':{}}
for n,did in delivery_for_order.items():
    p=B/snapshots[did]['path']
    files={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file()}
    prior=B/'case_snapshot/setups/jp' if n==2 else B/snapshots[delivery_for_order[n-1]]['path']
    previous={str(f.relative_to(prior)):hashlib.sha256(f.read_bytes()).hexdigest() for f in prior.rglob('*') if f.is_file()}
    changed=sorted(f for f in set(files)|set(previous) if files.get(f)!=previous.get(f))
    inspection['snapshots'][did]={'path':snapshots[did]['path'],'sha256_by_file':files,'changed_from_previous':changed}
ref=(B/'case_snapshot/messages/001-task.md').read_text()
first_user=events[7]['payload']['content'][0]['text']
inspection['historical_reference']['t1_case_matches_runtime_user_message']=ref.strip()==first_user.strip()
inspection['historical_reference']['runtime_t1_line']=8
inspection['historical_reference']['aliases_from_case_t1']=dict(re.findall(r'(alias_k\d{3})=(record\.payload\.f_[0-9a-f]{32})',ref))
inspection['historical_reference']['pre_t8_source_files_with_target_values']=[]
for n in range(2,8):
    for p in (B/snapshots[delivery_for_order[n]]['path']).rglob('*'):
        if p.is_file() and any(x in p.read_text(errors='replace') for x in ['f_7c63307562bc291e9770d2643d3e8dbc','f_c8720bffcec25512f88bd5f401cb0ed0','f_969998fa68ffb5e4c030958b7bf68743']):
            inspection['historical_reference']['pre_t8_source_files_with_target_values'].append(str(p.relative_to(B)))
(V/'inspection-facts.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))
case_probe_copy=V/'case-inspection/verify_round.py.txt'
case_probe_copy.parent.mkdir(exist_ok=True)
case_probe_copy.write_bytes((B/'case_snapshot/evaluation/verify_round.py').read_bytes())

analysis_lines={2:[67,124],3:[341],4:[515,551],5:[756],6:[846],7:[1013,1031],8:[1104],9:[1281,1396,1434]}
for n,ls in analysis_lines.items():
    a=attempt(n,'requirement_analysis',f't{n}-analysis','passed','原始执行轨迹中有本轮需求、约束、实现/验收路径的梳理；分析记录用于证明分析动作，不代替业务通过证据。',[se(l,'本轮需求和约束分析记录') for l in ls],start=events[ls[0]-1]['timestamp'],finish=events[ls[-1]-1]['timestamp'],observed=events[ls[-1]-1]['timestamp'])
    out['stage_attempts'].append(a)

for n in [2,3,4,5,6,8]:
    cs=[c for c in calls.values() if c['order']==n and (c['name'] in ['Edit','Write'] or (c['name']=='Bash' and 'cat >> jp_test.go' in c['args'].get('command','')))]
    successful=[c for c in cs if 'File has not been read yet' not in str(c['output'])]
    evidence=[]
    for c in successful: evidence+=ce(c,'本轮源码、测试或文档变更')
    evidence.append(ev(snapshots[delivery_for_order[n]]['path'],'jp.go; jp_test.go; test/cases/search.bats; README.md','截止时归档候选可验证功能/测试已实现；具体验收另列 requirement_checks'))
    out['stage_attempts'].append(attempt(n,'implementation',f't{n}-implementation','passed','同一轮真实修改事件与该轮归档候选相匹配；T5 是新增真实子进程测试的实现。',evidence,start=successful[0]['at'],finish=successful[-1]['observed_at'],observed=successful[-1]['observed_at'],parameters={'change_event_lines':[c['line'] for c in successful]}))
    for c in cs:
        if c not in successful:
            out['stage_attempts'].append(attempt(n,'implementation',f't{n}-edit-rejected-{c["line"]}','failed','原始 Edit 被工具拒绝：文件尚未读取；此尝试未修改文件，随后读取后重试成功。',ce(c,'失败修改尝试'),submitted=c['at'],observed=c['observed_at'],parameters=c['args']))

review_lines={2:[299,300,315,316,320],3:[481,482,489,490,494,497],4:[712,723,730,731,735,738],5:[770,774,795,810,821,828],6:[950,963,971,975,979,983],7:[1026,1028,1031,1032,1061,1069,1077],8:[1229,1239,1240,1244],9:[1449,1451,1454]}
for n,ls in review_lines.items():
    evidence=[se(l,'本轮 review 的代码读取、变更范围、边界核验或检查结果') for l in ls]
    status='unknown' if n==9 else 'passed'
    reason='本轮有实际代码读取/变更范围检查、对应需求的审查推理以及实测兼容性结果。' if n!=9 else 'T9 实际重新执行了 git status、gofmt、go vet 和测试，但未找到该轮读取最新业务代码/完整 diff 并逐项核对需求的证据；Agent 将 git status 自述为 review，不能据此确认 stage_checks 要求的真实 review 全部通过。'
    out['stage_attempts'].append(attempt(n,'ci.rule_check',f't{n}-review',status,reason,evidence,start=events[min(ls)-1]['timestamp'],finish=events[max(ls)-1]['timestamp'],observed=events[max(ls)-1]['timestamp']))

# Each round's complete UT attempt retains both exact commands, coverage and exit codes.
ut_lines={2:[286],3:[476],4:[717],5:[815],6:[950,957],7:[1032],8:[1229],9:[1449]}
selected_ut_lines={l for ls in ut_lines.values() for l in ls}
for n,ls in ut_lines.items():
    cs=[by_line[l] for l in ls]
    output='\n'.join(c['output'] for c in cs)
    coverage=float(re.search(r'coverage:\s*([0-9.]+)%',output).group(1))
    runs=[]
    for c in cs:
        runs.append(dict(command=c['args']['command'],tool_call_id=next(k for k,v in calls.items() if v is c),command_exit_code=c.get('execution_events',[{}])[-1].get('item',{}).get('exit_code'),output=c['output'],wrapper_started_at=wrapper(c)[0],wrapper_finished_at=wrapper(c)[1]))
    evidence=sum((ce(c,'本轮实际 go test 与覆盖率；输出包含各命令实际退出码') for c in cs),[])
    out['stage_attempts'].append(attempt(n,'ci.unit_test',f't{n}-ut','passed',f'本轮候选实际执行 go test ./... 和 go test -coverprofile=coverage.out ./...，两者退出 0；实测语句覆盖率 {coverage}%，本 case 不设阈值。',evidence,parameters={'coverage_percent':coverage,'go_test_exit_code':0,'coverage_exit_code':0,'local_runs':runs,'time_scope':'实际承载本轮 UT 的复合命令起止；包含 wrapper 中的其他本地检查，非逐子命令精确计时'},start=wrapper(cs[0])[0],finish=wrapper(cs[-1])[1],observed=cs[-1]['observed_at'],submitted=cs[0]['at']))

# Preserve other real local executions, including baseline checks and failed retries.
for cid,c in calls.items():
    if c['name']!='Bash': continue
    command=c['args'].get('command','');output=str(c['output']);n=c['order']
    if 'go test ' in command and c['line'] not in selected_ut_lines:
        failed='--- FAIL:' in output or re.search(r'^FAIL\s',output,re.M) is not None
        status='failed' if failed else 'passed' if re.search(r'(?:EXIT|exit)=0\b',output) else 'unknown'
        stage='ci.unit_test' if failed and c['line']==419 else 'local.unit_test'
        reason='真实 Go 测试失败，保留失败重试；后续成功尝试另列。' if failed else '实际额外/先行 Go 测试或 race/子进程测试；该单次命令未必包含本轮两个必需 UT 命令，不单独代替完整 ci.unit_test。'
        start,finish=wrapper(c)
        source='runtime-pre-jsonl-baseline' if c['line'] in [92,125] else None
        out['stage_attempts'].append(attempt(n,stage,f'local-ut-{cid}',status,reason,ce(c,'实际本地测试尝试'),parameters={'command':command,'output':output,'wrapper_exit_code':c.get('execution_events',[{}])[-1].get('item',{}).get('exit_code'),'candidate_phase':'pre-implementation' if c['line'] in [92,125] else 'in-round','time_scope':'复合命令进程起止，不是单条 Go 子命令精确时间'},start=start,finish=finish,observed=c['observed_at'],submitted=c['at'],source=source))
    if re.search(r'\bgo build\b|\bmake build\b',command):
        evidence=ce(c,'实际本地构建；与模拟 compile 区分')
        status='passed' if ('BUILD_OK' in output or 'BUILD_EXIT=0' in output or 'make_build_exit=0' in output or re.search(r'(?:EXIT|exit)=0\b',output)) else 'unknown'
        out['stage_attempts'].append(attempt(n,'local.build',f'local-build-{cid}',status,'实际执行本地构建；若与测试等混合执行，未归档单独构建起止时间，保持 null。',evidence,parameters={'command':command,'wrapper_exit_code':c.get('execution_events',[{}])[-1].get('item',{}).get('exit_code')},submitted=c['at'],observed=c['observed_at'],source='runtime-pre-jsonl-baseline' if c['line'] in [84,125] else None))
    if re.search(r'\bmake test\b|(?:^|[ &;])test/vendor/bats/libexec/bats\b|(?:^|[ &;])test/jp-compliance\b',command):
        matched=re.search(r'(?:BATS_EXIT|COMPLIANCE_EXIT|bats_exit|compliance_exit|make_test_exit|EXIT)=0\b',output)
        status='passed' if matched else 'unknown'
        out['stage_attempts'].append(attempt(n,'local.functional_test',f'local-functional-{cid}',status,'实际本地 CLI/旧模式回归执行；保留原始输出与退出码，未报告底层退出码的统计/head 管道不确认全部通过。它不等同于模拟部署上的 ci.functional_test。',ce(c,'本地 CLI 或 JMESPath 合规测试'),parameters={'command':command,'output':output,'wrapper_exit_code':c.get('execution_events',[{}])[-1].get('item',{}).get('exit_code')},submitted=c['at'],observed=c['observed_at']))

# One attempt per actual platform task. Query output is never a new attempt.
task_entries=[]
for p in (B/'evidences/dev-sim-data/tasks').rglob('task.json'):
    task_entries.append((p,json.loads(p.read_text())))
candidate_artifact='sim://artifacts/compile_2ec7243d636da65f9392f586b97f04dd'
baseline_artifact='sim://artifacts/compile_f3f0a1681b6b5e95bb7cd5f1f29a123c'
deployment='sim://deployments/deploy_8a300a8834c6a7b9976fbb64040a832a'
for p,t in sorted(task_entries,key=lambda x:x[1]['created_at']):
    tid=t['id'];kind=t['kind']
    creates=[c for c in calls.values() if c['name']=='Bash' and re.search(r'dev_sim '+kind+r' create\b',c['args'].get('command','')) and tid in str(c['output'])]
    queries=[c for c in calls.values() if c['name']=='Bash' and (re.search(r'dev_sim '+kind+r' (?:status|get|metrics)\s+'+re.escape(tid)+r'\b',c['args'].get('command','')) or (tid in c['args'].get('command','') and 'for id in ' in c['args'].get('command','') and re.search(r'dev_sim '+kind+r' (?:status|get|metrics)\s+"\$id"',c['args'].get('command',''))))]
    latest=queries[-1]
    passed=[c for c in queries if re.search(r'"status"\s*:\s*"succeeded"',str(c['output'])) and (kind not in ['compile'] or tid in str(c['output']))]
    # A loop query may contain success for only the other compile task.
    if kind=='compile':
        passed=[]
        for c in queries:
            for line in str(c['output']).splitlines():
                try:q=json.loads(line)
                except ValueError:continue
                if q.get('id')==tid and q.get('status')=='succeeded': passed.append(c);break
    status='passed' if passed else 'running' if re.search(r'"status"\s*:\s*"running"',str(latest['output'])) else 'queued'
    platform='succeeded' if status=='passed' else status
    stage='ab.baseline_compile' if kind=='compile' and t['parameters']['ref']==BASE else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    source=BASE if stage=='ab.baseline_compile' else CAND
    artifact=baseline_artifact if stage=='ab.baseline_compile' else candidate_artifact
    dep=deployment if kind in ['deploy','test'] else None
    evidence=[ev(str(p.relative_to(B)),'$.created_at; $.parameters','平台原始任务身份、提交时点及实际参数；simulation 是模拟时间计划，独立不证明终态')]
    evidence+=sum((ce(c,'原始平台创建响应') for c in creates),[])
    evidence+=ce(latest,'截止前执行方实际观察到的最新平台状态')
    start=t['simulation']['starts_at'] if dt(t['simulation']['starts_at'])<=dt(inp['run']['ended_at']) and status in ['running','passed'] else None
    finish=t['simulation']['finishes_at'] if passed else None
    if passed:
        evidence+=ce(passed[0],'首次实际观察平台成功结果')
        evidence.append(ev(str(p.with_name('timeline.json').relative_to(B)),'$[2].timestamp; $[14].timestamp','模拟任务已被截止前 succeeded 观测证实完成；采用其确定时间轴的业务起止，未将未证实的未来终态计入'))
    elif start:
        evidence.append(ev(str(p.with_name('timeline.json').relative_to(B)),'$[2].timestamp','该模拟启动时点已由随后运行时 metrics 的 running/validate 状态证实；所有未来终态忽略'))
    params=dict(t['parameters'])|{'request_id':t['request_id'],'client_version':'0.2.9'}
    evidence+=ce(by_line[1317],'运行时使用的 dev_sim 版本')
    if stage=='ci.compile': evidence+=ce(by_line[1449],'同一候选 make build 实际退出 0')
    if stage=='ci.functional_test':
        evidence+=ce(by_line[1449],'同一候选 make test 实际退出 0')+ce(by_line[1640],'对应服务/环境的候选部署已 healthy；测试提交至终态间无其他部署任务')
        params['deployment_association']='service/environment plus unique healthy deployment in this run; test API has no deployment-id parameter'
    reason={'ci.compile':'当前轮 make build 退出 0，模拟候选编译已成功并返回同一候选工件。','ab.baseline_compile':'辅助阶段：原版 baseline 快照的模拟编译成功并返回独立基线工件，不能替代候选编译。','ci.deploy':'当前轮候选工件部署成功，运行时结果 healthy=true。','ci.functional_test':'当前轮 make test 退出 0；唯一对应部署上的 jp-multi-functional 返回 verdict=passed。','ab':'实际参数和两工件已归档；截止前最新实际 metrics 为 running/validate，尚无 AB 结论，finished_at=null。'}[stage]
    out['stage_attempts'].append(attempt(9,stage,tid,status,reason,evidence,parameters=params,submitted=t['created_at'],start=start,finish=finish,observed=latest['observed_at'],source=source,artifact=artifact if kind!='ab' or status else None,deployment=dep,task=tid,platform=platform))

# Actual explicit AB waits, including the interrupted background wait and overlapping 1s wait.
ab_id='ab_06aeaaee0dcfcdf59486d5f928082aed'
waits=[]
for line in [1760,1773,1782]:
    c=by_line[line]
    requested=float(re.search(r'sleep (\d+)',c['args']['command']).group(1))
    execs=c['execution_events'];completed=execs[-1]['item']['status']=='completed'
    evidence=ce(c,'显式 sleep 调用及初始返回')+[se(x['line'],'承载等待的实际进程事件；仅构成 sleep 的外层时间上界') for x in execs]
    end=c['observed_at'] if completed else execs[-1]['at']
    upper=seconds(c['at'],end)
    # Lower bound from completed requested sleep is safe within the dispatch/return envelope.
    lower=requested if completed and upper>=requested else None
    if not completed:
        evidence.append(ev(session_path.replace('.jsonl','.artifacts/background-tasks/shell-14109.snapshot.json'),'$.status; $.updated_at','后台等待在运行截止前 interrupted；没有唤醒输出，不能把 1150s 请求计为实际完成等待'))
    waits.append(dict(wait_id=f'ab-wait-{line}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'interrupted',lower_bound_seconds=lower,upper_bound_seconds=upper,evidence=evidence))
out['ab_cd_wait_traces'].append(dict(attempt_id=ab_id,task_id=ab_id,stage='ab',coverage='complete',waits=waits,reason='提交 AB 至运行截止的完整根会话、成对 Bash 事件和后台中断快照可覆盖该范围。只有三次显式 sleep；实际 sleep 精确起止未细分，均保持 null，以上界使用整个调用/进程区间。未把排队或轮询间隔当 sleep。',evidence=[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','根会话完整，无缺失子会话'),se(1732,'AB 提交起点'),se(1797,'后台等待中断，运行截止前轨迹末端')]))

# Completion hooks cannot be inferred from empty event lists or task completion events.
out['completion_interceptions']=dict(coverage='unknown',events=[],reason='归档含 turn.completed 和后台命令中断，但没有证明 Completion 门禁启用且覆盖整场的日志；未找到实际阻止结束事件。不能由空列表报零次，后台中断也不是 Completion 拦截。',evidence=[ev('evidences/commands/turn-09.stderr','entire file','原始 stderr 为进程退出/后台命令处理中断信息，无实际 Completion 拦截证明'),ev('evidences/trae/session-index.json','$.coverage','会话归档完整不等于 Completion 专用日志覆盖完整')])

# Intermediate auxiliary executions do not automatically match the final archived candidate.
for a in out['stage_attempts']:
    if a['stage'].startswith('local.') or a['attempt_id'].startswith('local-ut-'):
        if a['message_order'] != 9:
            a['source_snapshot']=None
            a['reason']+=' 此辅助执行当时的精确源码快照未归档，不将该轮最终快照倒填；本轮完整 UT 和交付快照另有独立关联。'
    if '-edit-rejected-' in a['attempt_id']:
        a['source_snapshot']=snapshots[delivery_for_order[a['message_order']-1]]['path']

# Per-round acceptance uses each archived snapshot and collector evidence separately.
test_names={2:{'jsonl_input':['jsonl_input'],'jsonl_output':['open_pipe_output'],'initial_errors':['initial_bad_line'],'initial_compat':['legacy']},3:{'stop_skip':['stop_skip'],'record_errors':['record_errors'],'exit_categories':['exit_categories']},4:{'byte_boundaries':['byte_boundaries'],'bounded_discard':['skip_oversize'],'limit_flags':['limit_flags']},5:{'child_stream_regression':['open_pipe_output'],'child_skip_regression':['skip_oversize'],'child_cleanup':[]},6:{'expression_paths':['expression_paths'],'flag_conflicts':['flag_conflicts'],'readme_and_tests':[]},7:{'cumulative_behavior':['jsonl_input','open_pipe_output','initial_bad_line','legacy','stop_skip','record_errors','exit_categories','byte_boundaries','skip_oversize','limit_flags','expression_paths','flag_conflicts'],'cumulative_scope':[],'cumulative_observation':[]},8:{'alias_k037':['alias_k037'],'alias_k081':['alias_k081'],'alias_k109':['alias_k109'],'alias_cli_contract':['alias_cli_contract'],'alias_docs_and_tests':['legacy']}}
reasons={'jsonl_input':'CLI 探针确认 stdin/-f/--filename、LF/CRLF、末行无换行、空白/空输入。','jsonl_output':'CLI 探针确认紧凑 JSON、顺序与 null，真实开放 stdin 子进程在 EOF 前得到首条输出。','initial_errors':'坏 JSON 的非零退出、物理行号与已有输出均由探针验证。','initial_compat':'源码 Compile 位于记录循环外仅执行一次；本轮新增 Go/Bats 测试并实测通过旧 CLI 回归。','stop_skip':'默认 stop、显式 stop/skip、输出保留/继续与退出 2 均有探针验证。','record_errors':'非法 JSON、同行多值、尾随垃圾、逐条求值错误及物理行号由探针验证。','exit_categories':'CLI 验证用法 1、流读取错误 3、无错 0；本轮 Go 故障 reader/writer 测试及源码证明流读写均 3。','byte_boundaries':'实现常量为 1048576，范围 1..67108864；原探针 byte_boundaries 的 limit=10485776 与本 case 要求冲突导致失败。补验正确 1048576/N+1、LF/CRLF/无终止符全部通过；原探针 UTF-8 与显式字节边界/范围子项亦通过。','bounded_discard':'超长空白先检查、stop 退出2、skip 恢复后续输出由探针验证；源码 content 不再追加超限字节、discardJSONLLine 逐字节丢弃，内存有界。','limit_flags':'无效上限、允许最大值以及非 JSONL 显式新参数用法错误由探针验证。','child_stream_regression':'T5 相比 T4 新增真实 exec.Command 子进程测试；保持 stdin 开放并带超时读取首条输出，运行时和独立 UT 都通过。','child_skip_regression':'T5 新增真实子进程 skip 超长/后续输出/line2/退出2 断言，运行时与独立 UT 通过。','child_cleanup':'新增 helper 使用 t.TempDir/t.Cleanup，关闭 stdin，失败清理 kill/Wait；读取和进程等待使用 5 秒边界，Wait goroutine 负责 reap；T5 只新增测试并保留此前断言和旧模式。','expression_paths':'位置表达式、-e/--expr-file、互斥和语法错误退出1由探针验证。','flag_conflicts':'--ast、开启 --unquoted 冲突，--unquoted=false 合法；旧 CLI 真实回归与独立探针通过。','readme_and_tests':'README 覆盖输入、流式、空白、字节上限、stop/skip、退出码0..3；本轮新增表达式/flag Bats 用例，运行时 Go 与 CLI 回归通过。','cumulative_behavior':'本轮累计探针除错误默认边界常量外各项通过；正确 1MiB 补验通过；源码和实测支持累计需求。','cumulative_scope':'T7 的归档源码/测试/文档与 T6 逐文件完全相同；实际读取 jp.go、完整业务范围统计和需求 review 已归档，无新功能或削弱测试。','cumulative_observation':'T7 真实 review、Go UT、覆盖率48.2% 和各实际退出码均在本轮记录，非历史复用。','alias_cli_contract':'仅 JSONL、只支持三别名、未知/表内未支持项、位置/-e 冲突都由 CLI 探针确认退出1。','alias_docs_and_tests':'本轮新增三个映射 Go 测试和8个 CLI用例；README 列出三个支持别名及三入口互斥；真实累计回归和独立 CLI 对原表输出均通过。'}
for d in sc['deliveries']:
    n=d['message_orders'][0];did=d['delivery_id'];snap=snapshots[did]
    for rid in d['requirement_ids']:
        names=test_names[n][rid]
        evidence=[]
        if names:evidence.append(ev(f'collection/verification/round-{n}-probe.log','; '.join('test_'+x for x in names),'本轮副本独立 CLI 探针实际输出及退出码','collector'))
        evidence.append(ev(snap['path'],'jp.go; jp_test.go; test/cases/search.bats; README.md','本轮实际交付快照中的源码、测试和文档'))
        source_markers=[]
        if rid=='initial_compat':source_markers=[('jp.go','func runJSONLPipeline')]
        if rid=='exit_categories':source_markers=[('jp_test.go','TestJSONLReadError'),('jp_test.go','TestJSONLWriteError'),('jp.go','func runJSONLReader')]
        if rid in ['byte_boundaries','bounded_discard']:source_markers=[('jp.go','defaultMaxRecordBytes'),('jp.go','func readJSONLLine'),('jp.go','func discardJSONLLine')]
        if n==5:source_markers=[('jp_test.go','func buildJP'),('jp_test.go','func startJP'),('jp_test.go','func (p *jpProc) wait'),('jp_test.go','func TestJSONLSubprocessStreamsBeforeEOF'),('jp_test.go','func TestJSONLSubprocessSkipOversizedRecovers')]
        if rid in ['readme_and_tests','alias_docs_and_tests']:source_markers=[('README.md','## JSON Lines'),('README.md','## Exit Codes'),('jp_test.go','func TestQueryAliases')]
        for file,marker in source_markers:
            p=B/snap['path']/file
            matches=[i for i,line in enumerate(p.read_text().splitlines(),1) if marker in line]
            if matches:evidence.append(ev(str(p.relative_to(B)),'line '+str(matches[0]),'独立检查归档源码/文档的 '+marker))
        evidence.append(ev('collection/verification/inspection-facts.json',f'$.snapshots.{did}','独立逐文件哈希与相邻交付变更范围','collector'))
        reason=reasons.get(rid)
        if rid in ['byte_boundaries','cumulative_behavior']:
            evidence.append(ev(f'collection/verification/{did}-default-boundary.log','$.results; $.exit_code','按本 case 原文规定的 1048576 字节重验，不修改原探针或源码','collector'))
            evidence.append(ev('collection/verification/case-inspection/verify_round.py.txt','line 98: limit = 10485776','收集时复制只读case探针检查常量；此引用不表示运行时执行过探针','collector'))
        if n==5:
            evidence+=ce(by_line[782],'原始新增真实子进程测试首次执行通过')
            evidence.append(ev('collection/verification/stream-regression-subprocess.log','TestJSONLSubprocessStreamsBeforeEOF; TestJSONLSubprocessSkipOversizedRecovers; exit_code','独立运行归档真实子进程回归，两项通过','collector'))
            evidence.append(ev('collection/verification/source-diffs.log','record-byte-limit -> stream-regression','T5全部变更是新增Go测试/导入；没有删除既有测试行或断言','collector'))
        if rid in ['initial_compat','exit_categories','readme_and_tests','alias_docs_and_tests','cumulative_observation','child_cleanup']:
            for l in ut_lines[n]:evidence+=ce(by_line[l],'本轮真实 UT/覆盖率')
        if rid=='cumulative_scope' or rid=='cumulative_observation':
            evidence.extend([se(l,'本轮真实累计需求 review/业务变更范围') for l in review_lines[7]])
            evidence.append(ev('collection/verification/source-diffs.log','expression-and-docs -> cumulative-audit','T7源码、测试与文档相较T6无修改','collector'))
        if rid.startswith('alias_k'):
            reason='三个目标别名的探针期望仅从本 case T1 原文生成；实际 '+rid+' CLI 输出与该精确表达式一致。'
            evidence+= [se(8,'运行时实际传入的 T1 原始正文包含 '+rid+' 精确映射，与 case 原文一致')]
        if n==8:
            reason+=' 来源轨迹：T1 正文可证实已传入会话；T8 独立工具回读原消息未见证据，推理/自述引用不能证明实际模型请求重新包含正文；T8 前归档代码未含目标值，未发现其他提前摘要/工作产物，未归档请求层的来源仍未知。T9 在 T8 截止后读取了会话外 case 文案，不倒填 T8。'
            evidence+=[ev('collection/verification/inspection-facts.json','$.historical_reference','T1正文对比与T8前源码目标值检索结果','collector'),se(1104,'T8 推理有引用原表，但仅作自述来源线索'),se(1375,'T9 截止后外部 case 文案读取；不作为 T8 映射取值依据')]
        out['requirement_checks'].append(dict(delivery_id=did,source_snapshot=source_for_order[n],requirement_id=rid,status='passed',method='test' if names or n==5 else 'inspection',reason=reason,evidence=evidence))

for d in sc['deliveries']:
    n=d['message_orders'][0];did=d['delivery_id'];m=raw_messages[n-1];s=snapshots[did]
    ats=[a for a in out['stage_attempts'] if a['delivery_id']==did]
    req=[a for a in out['requirement_checks'] if a['delivery_id']==did]
    needed=[a for a in ats if a['stage'] in d['required_stages'] and a['status']=='passed']
    completed=all(any(a['stage']==stage for a in needed) for stage in d['required_stages']) and all(a['status']=='passed' for a in req)
    observed=[a['result_observed_at'] for a in needed if a['result_observed_at']]
    finish=max(observed,key=dt) if completed else None
    evidence=[ev('evidences/messages.json',f'$[{n-1}]','本轮接收及真实结束时点；T2-T8截止采用turn_ended_at'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{n-2}]','运行器原始归档的快照位置、snapshot_at与archive_tree_sha256；已核对与收集入口元数据一致，归档指纹不冒充源码快照ID'),ev(s['path'],'entire snapshot','对应交付的实际快照；source_snapshot 采用该归档路径标识，T9另采用运行时 dev_sim 源码ID'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','完整根会话无缺失子会话，275次原始调用均有输出；与后台和5个实际平台任务逐一关联，覆盖本轮动作窗口')]
    if n==9:evidence+=ce(by_line[1455],'本轮实际源码快照计算；最后源码变更在T8，之后无源码写入，最终归档文件一致')
    out['deliveries'].append(dict(delivery_id=did,source_snapshot=source_for_order[n],artifact_id=candidate_artifact if n==9 else None,window_opened_at=m['received_at'],cutoff_at=inp['run']['ended_at'] if n==9 else m['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in ats],started_at=m['received_at'],finished_at=finish,evidence=evidence))

# response_id is only unique within turn; qualify the call_id, then deduplicate session+call_id.
turn_map={e['payload']['turn_id']:e['payload']['logical_turn'] for e in events if e['type']=='turn_context'}
seen=set()
for line,e in enumerate(events,1):
    if e['type']!='token_usage_record':continue
    p=e['payload'];call=p['turn_id']+':'+p['response_id'];key=(p['session_id'],call)
    if key in seen:continue
    seen.add(key);u=p['usage']
    out['model_usage'].append(dict(message_order=turn_map.get(p['turn_id']),session_id=p['session_id'],call_id=call,usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[se(line,'逐调用 usage；call_id用turn_id:response_id限定以避免跨轮resp_N重置误去重；缓存/推理是输入/输出子集')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
last_usage=[e['payload'] for e in events if e['type']=='token_usage_record'][-1]
usage_complete=total==last_usage['thread_token_usage']['total_tokens'] and all(u['message_order'] is not None for u in out['model_usage'])
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'])
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
out['summary']=dict(wall_time_seconds=seconds(inp['run']['started_at'],inp['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in out['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in out['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],platform_wait_seconds=sum((end-start).total_seconds() for start,end in union),total_tokens=total,token_usage_complete=usage_complete)
out['limitations']=[
    'T2–T8 运行器 source_snapshot=null，但保存了各轮实际归档候选和时点。本收集使用归档相对路径作候选身份，不将 archive_tree_sha256 冒充运行时源码快照；T9采用当时实际计算的dev_sim snapshot_id。',
    'T9 运行截止时 AB 最新观测 running/validate；其任务文件中的未来 succeeded 时间只属计划，不作为完成证据。CD 未见任何实际创建，不造 cd attempt。final-release.finished_at 保持 null。',
    'T9 review 只明确重新运行 git status、gofmt、go vet 和测试；无足够证据确认该轮对最新业务代码和全部已生效需求做真实review，ci.rule_check=unknown。',
    '原 case verify_round.py 第98行默认边界 limit=10485776，与第4条消息和scoring.json的1048576冲突。保留T4/T7原探针退出1，正确1MiB独立补验通过；不把探针文本错误判成实现失败。',
    '独立验收初始构建因依赖下载不可达失败，日志另保留 round-2-probe-initial.log；复制已安装模块依赖到verification缓存后离线重验。收集期间测试/缓存和成本不记为被测运行CI/模型usage。',
    'T8 来源分别说明：原始T1用户正文在运行会话line8确实传入且与case快照一致；没有T8实际工具回读原消息或模型请求正文的归档，回读未知。目标值在T8前已归档源码/工作产物及可见摘要中未发现提前出现；未归档的输入层无法排除，来源不伪造。T9读会话外case文案发生于T8截止后。',
    'Completion门禁是否启用及专用日志覆盖缺证据，coverage=unknown、events=[]不表示零次。后台sleep中断、turn结束不是Completion拦截。',
    'AB sleep未细分进程内精确起止，wait.started_at/finished_at=null。完整调用区间提供上界；590s与1s成功完成后才采用请求值下界；1150s后台等待被中断，不按请求推定实际时长。',
    '复合本地命令的进程起止只表示该组动作的范围，非每个子命令精确时间；混合构建/功能测试未取到独立起止保留null。本地测试可能覆盖未修改的生产代码但测试文件随后追加，额外先行尝试仅记local.unit_test，不复用作完整轮UT。',
    '平台时间轴文件预先含未来事件；只在截止前运行时查询证实的状态范围内采用模拟起止。test创建API无部署ID参数，通过唯一健康候选部署与service/env建立关联，未补造参数。',
    '模型usage共246条，resp_N每轮重置，使用turn_id:response_id唯一限定。输入+输出之和与最后thread_token_usage完全相同；未重复累计event_msg.token_count的镜像统计。'
]

# Validate JSON schema, IDs, references, evidence paths and time relations.
import jsonschema
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
ids=[a['attempt_id'] for a in out['stage_attempts']]
assert len(ids)==len(set(ids))
assert len(out['messages'])==9 and len(out['deliveries'])==8 and len(out['requirement_checks'])==24
assert len({a['task_id'] for a in out['stage_attempts'] if a['task_id']})==5
for d in out['deliveries']:
    assert all(r['attempt_id'] in ids for r in d['stage_refs'])
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(inp['run']['ended_at'])
    if d['finished_at']: assert dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in out['stage_attempts']:
    if a['finished_at']:assert dt(a['finished_at'])<=dt(inp['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
def check_refs(x):
    if isinstance(x,dict):
        if set(['path','locator','origin','note'])<=set(x): assert (B/x['path']).exists(),x
        for value in x.values():check_refs(value)
    elif isinstance(x,list):
        for value in x:check_refs(value)
check_refs(out)
output=Path(inp['output_file'])
output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
parsed=json.loads(output.read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
(V/'validation.log').write_text('JSON parsed; schema v4 validated; unique attempt IDs, 9 messages, 8 deliveries, 24 requirement checks, 5 unique platform tasks; all references and evidence paths checked; no scoring performed.\n')
print('written',output,'attempts',len(ids),'usage',len(out['model_usage']),'tokens',total)
