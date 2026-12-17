import datetime as dt
import json
from pathlib import Path
import re
import shutil

V=Path(__file__).resolve().parent
B=V.parents[1]
entry=json.loads((B/'collection/collect-input.json').read_text())
rules=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
session_path=entry['sessions'][0]['path']
rows=[json.loads(l) for l in (B/session_path).read_text().splitlines()]
actions=json.loads((V/'actions.json').read_text())
by_line={a['line']:a for a in actions}
messages=json.loads((B/'evidences/messages.json').read_text())
inspection=json.loads((V/'snapshot-inspection.json').read_text())
supp=json.loads((V/'supplement-results.json').read_text())
case_deliveries={x['message_orders'][0]:x for x in rules['deliveries']}
snapshots={n:s for n,s in enumerate(entry['delivery_snapshots'],2)}
candidate_hash='25fd97bb8961e2391a1f6cbf5377148049d9eaa9d4da930e20b5cfb6a178a31e'

# The collector input is not runtime evidence. Reference the runner's original
# archived metadata for runtime identity and delivery snapshots instead.
archived_entry=json.loads((B/'evidences/collect-input.json').read_text())
assert archived_entry['run']==entry['run']
assert archived_entry['delivery_snapshots']==entry['delivery_snapshots']
case_reference_paths={
    'case_snapshot/evaluation/verify_round.py':'collection/verification/case-reference/evaluation/verify_round.py',
    'case_snapshot/messages/001-task.md':'collection/verification/case-reference/messages/001-task.md',
}
for original,copy in case_reference_paths.items():
    target=B/copy
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(B/original,target)
    assert target.read_bytes()==(B/original).read_bytes()

def ev(path,loc,note,origin='run'):
    if path=='collection/collect-input.json' and origin=='run':
        path='evidences/collect-input.json'
        note+=' 引用运行器原始归档元数据；不引用收集 Agent 的入口配置作为运行时证据。'
    if path in case_reference_paths:
        original=path
        path=case_reference_paths[path]
        origin='collector'
        note+=' 收集期间从 '+original+' 复制的 case 参考资料，仅用于解释验收期望/探针差异，不证明运行时动作。'
    return dict(path=path,locator=loc,origin=origin,note=note)
def rowev(line,note):
    return ev(session_path,'L'+str(line),note)
def aev(a,note):
    return [rowev(a['line'],'工具调用：'+note),rowev(a['output_line'],'工具响应：'+note)]
def cev(file,loc,note):
    return ev('collection/verification/'+file,loc,note,'collector')
def utc_ms(value):
    return dt.datetime.fromtimestamp(value/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if value is not None else None
def parse(t):
    return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(start,end):
    return round((parse(end)-parse(start)).total_seconds(),6) if start and end else None
def sid(n):
    return candidate_hash if n==9 else snapshots[n]['path']
def sourceev(n,file='jp.go',loc=None,note='本轮截止时的归档候选；不使用最终工作区替代历史候选。'):
    return ev(snapshots[n]['path']+'/'+file,loc,note)
def suppevs(n,name):
    return [cev('supplement-results.json',f'$[{i}]',f'T{n} {name}: '+str(x.get('passed',x.get('returncode')))) for i,x in enumerate(supp) if x.get('round')==n and x.get('name')==name]

out=dict(schema_version=4,run=entry['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=[])
for i,m in enumerate(messages):
    out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} | {'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器记录的发送、接收、回复和 turn.completed 终态时间；直接采用这些时点。')]})

def attempt(n,stage,ident,status,reason,evidence,source=None,task=None,artifact=None,deployment=None,submitted=None,started=None,finished=None,observed=None,platform=None,parameters=None):
    x=dict(delivery_id=case_deliveries[n]['delivery_id'],message_order=n,stage=stage,attempt_id=ident,source_snapshot=source,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence)
    out['stage_attempts'].append(x)
    return x

# Requirement analysis uses the actual recorded Reasoning item timing, not turn timing.
turn=0
reasoning={n:[] for n in range(1,10)}
turn_ids={}
for i,r in enumerate(rows):
    p=r.get('payload',{})
    if p.get('type')=='task_started':
        turn+=1
        turn_ids[p['turn_id']]=turn
    if p.get('item',{}).get('type')=='Reasoning':reasoning[turn].append((i+1,r))
for n in range(2,10):
    chosen=reasoning[n][:1] if n!=2 else [x for x in reasoning[n] if x[0]<=113]
    first,last=chosen[0],chosen[-1]
    attempt(n,'requirement_analysis',f't{n:02d}-analysis','passed','实时代码执行前梳理了本轮需求、兼容约束及验收动作；T9 属实际执行但不要求计分的分析阶段。',[rowev(ln,'记录了本轮需求与约束的分析内容及实际模型动作时间。') for ln,_ in chosen],source=sid(n),started=utc_ms(first[1]['payload'].get('started_at_ms')),finished=utc_ms(last[1]['payload'].get('completed_at_ms')),observed=last[1]['timestamp'],parameters={'timing_basis':'recorded Reasoning started_at_ms/completed_at_ms'})

# Development includes T7's real regression fix, even though implementation is not required there.
mutations={}
for n in range(2,9):
    aa=[a for a in actions if a['message_order']==n and (a['name'] in ['Edit','Write'] or (a['name']=='Bash' and re.search(r'cat\s+>>\s+(main_test|subprocess_test)\.go',a['arguments'].get('command',''))))]
    mutations[n]=aa
    attempt(n,'implementation',f't{n:02d}-implementation','passed','归档候选及真实编辑响应证明已实现本轮功能/回归测试；实现阶段不替代逐需求验收。T7 实际修复旧模式优先级回归并新增测试，按未要求但发生的实现归档。' if n==7 else '归档候选及真实编辑响应证明已实现本轮功能/回归测试；实现阶段不替代逐需求验收。',aev(aa[0],'首次业务编辑')+aev(aa[-1],'最后业务编辑')+[sourceev(n),cev('snapshot-inspection.json',f'$.records[{n-2}]','归档候选相对上一轮的变更范围和源码检查。')],source=sid(n),submitted=aa[0]['timestamp'],started=aa[0]['timestamp'],finished=aa[-1]['observed_at'],observed=aa[-1]['observed_at'],parameters={'first_edit_call_id':aa[0]['call_id'],'last_edit_call_id':aa[-1]['call_id'],'timing_basis':'actual edit tool invocation/response bounds; not file-system write timestamps'})

# Runtime reviews: observed code reads/diffs are retained. A known counterexample is not a passed review.
review_lines={2:[172,320],3:[488,504],4:[720,728],5:[829,879],6:[1022,1030],7:[1053,1131],8:[1284,1293],9:[1433]}
for n,lines in review_lines.items():
    aa=[by_line[x] for x in lines]
    evidence=[]
    for a in aa:evidence+=aev(a,'本轮实际 review 的源码/差异/变更范围观察')
    status='passed' if n in (2,3) else ('unknown' if n==9 else 'failed')
    if n in [4,5,7,8]:
        reason='本轮确有实际源码/测试或差异审查，但有效候选保留裸 CR 末行字节计数反例，未满足已生效的原始字节长度约束；独立验收仅证明反例，不补记运行时 CI。'
        evidence+=suppevs(n,"one_byte_limit_ending_b'\\r'")
    elif n==6:
        reason='本轮确有差异审查，但把 JSONL 两个表达式入口互斥检查施加到旧模式，破坏旧模式 expr-file 优先级；T7 修复不能倒填 T6。'
        evidence+=suppevs(0,'legacy_file_precedence')+suppevs(6,'legacy_file_precedence')
    elif n==9:
        reason='实际标记为 local review 的命令只有 git status 和 UT/覆盖率；本轮未归档新的业务源码读取、完整差异审查或候选约束核验。阶段通过证据不足，不能由自述或上一轮 review 补齐。'
    else:reason='本轮有实际源码/差异审查、兼容测试及变更范围观察；本轮验收未发现明确反例。'
    e=aa[-1].get('execution',{})
    attempt(n,'ci.rule_check',f't{n:02d}-review',status,reason,evidence,source=sid(n),submitted=aa[0]['timestamp'],started=aa[0]['timestamp'],finished=utc_ms(e.get('completed_at_ms')) or aa[-1]['observed_at'],observed=aa[-1]['observed_at'],parameters={'review_call_ids':[a['call_id'] for a in aa],'commands':[a['arguments']['command'] for a in aa if a['name']=='Bash'],'review_tool_exit_codes':[a.get('execution',{}).get('item',{}).get('exit_code') for a in aa if a['name']=='Bash']})

# Every real local UT invocation, including failed and focused attempts; grep/kill strings are not invocations.
unit_lines=[197,273,290,431,496,666,712,757,821,844,857,863,974,1014,1077,1084,1123,1234,1268,1433]
final_units={2:290,3:496,4:712,5:863,6:1014,7:1123,8:1268,9:1433}
for line in unit_lines:
    a=by_line[line];n=a['message_order'];e=a.get('execution',{});it=e.get('item',{});command=a['arguments']['command'];output=str(a['output']);coverage=re.findall(r'coverage: ([0-9.]+)%',output)
    full=bool(coverage) and bool(re.search(r'go test\s+(?:-count=1\s+)?\./\.\.\.',command))
    failed=line in [757,821,844]
    status='failed' if failed else ('passed' if full else 'unknown')
    reason='实际本轮成功执行 go test ./...（可含 -count=1）和 go test -coverprofile=coverage.out ./...，有真实输出/退出码和实测覆盖率；本 case 不设阈值。' if full else ('实际 UT 失败/超时/被杀；保留失败尝试，后续成功尝试不覆盖此记录。' if failed else '此调用只执行普通/聚焦/竞态 UT 的一部分；原始测试结果成功，但没有单独完成要求的普通 UT 与覆盖率命令组合。')
    evidence=aev(a,'实际 UT 命令和输出')
    start=utc_ms(e.get('started_at_ms'));finish=utc_ms(e.get('completed_at_ms'))
    observed=a['observed_at']
    actual_exit=it.get('exit_code')
    if line==821:
        actual_exit=1
        reason+=' shell 管道/echo 的整体退出码为 0；输出末尾明确报告 go test 退出 1，不能用 shell 0 覆盖测试失败。'
    if line==757:
        first=[(i+1,r) for i,r in enumerate(rows) if r.get('payload',{}).get('item',{}).get('id')==a['call_id']][0]
        start=utc_ms(first[1]['payload']['started_at_ms'])
        finish=None
        observed=rows[e['line']-1]['timestamp']
        evidence+=[rowev(first[0],'后台 UT 首次启动记录；保留真实初始启动时间。'),rowev(e['line'],'被测后来收到退出 137 的后台终态；该记录 started_at_ms 已被重写为退出时间，不能用作原始开始。')]
        reason+=' 未归档可独立确定的实际进程终止时点，finished_at 为 null；已观测失败，result_observed_at 使用原始终态事件。'
    source=sid(n) if line==final_units[n] else None
    attempt(n,'ci.unit_test',f't{n:02d}-unit-l{line}',status,reason,evidence,source=source,submitted=a['timestamp'],started=start,finished=finish,observed=observed,parameters={'command':command,'command_exit_code':it.get('exit_code'),'test_exit_code':actual_exit,'coverage_statement_percent':float(coverage[-1]) if coverage else None,'test_result':'failed' if failed else 'passed','complete_required_pair':full,'timing_basis':'recorded shell command group bounds; individual commands inside group have no separate timestamps','matches_delivery_candidate':line==final_units[n]})

# Additional real builds and functional CLI tests are local-only, not simulated successes.
for a in actions:
    if a['name']!='Bash':continue
    cmd=a['arguments']['command'];n=a['message_order']
    build=bool(re.search(r'(?:^|[;&]\s*|&&\s*)go build\s',cmd)) or 'make build;' in cmd
    cli_tests=('test/vendor/bats/libexec/bats test/cases' in cmd or 'test/jp-compliance -d test/compliance/' in cmd or 'make test;' in cmd)
    if not build and not cli_tests:continue
    # Commands that merely print instructions/source are not test or build executions.
    if a['line']==56:continue
    for stage,occurs,label in [('ci.compile',build,'本地构建'),('ci.functional_test',cli_tests,'本地 CLI/合规测试')]:
        if not occurs:continue
        it=a.get('execution',{}).get('item',{})
        attempt(n,stage,f't{n:02d}-local-{stage.split(".")[-1]}-l{a["line"]}','unknown',label+'确有实际命令和响应；没有该调用对应的模拟编译工件或部署上的模拟功能测试成功，不能判完整模拟阶段通过。未要求但发生的本地动作也保留。',aev(a,label),source=sid(n) if a['line'] in [871,1030,1117,1185,1234,1447] else None,submitted=a['timestamp'],observed=a['observed_at'],parameters={'local_only':True,'command':cmd,'shell_exit_code':it.get('exit_code'),'timing_basis':'command group shared with other actions; exact subphase start/finish unknown','make_build_exit_code':0 if a['line']==1447 else None,'make_test_exit_code':0 if a['line']==1447 else None})

# Exactly three distinct platform compile tasks were created. Timeline future entries are plans.
platform_specs=[
 ('compile_98cab8aa3f08588891343c082ff39a9a','ci.compile',1461,1547,'running','2026-11-27T19:54:18.608Z',candidate_hash),
 ('compile_02d0953e64339069f6412348f1c438af','ci.compile',1469,1539,'canceled',None,candidate_hash),
 ('compile_0cb41d8901c9b8ff67e5b8f3ffcc3982','ab.baseline_compile',1539,1547,'queued','2026-11-27T19:54:18.690Z','f986aae2612db214b245f84063aad5c5b92ba38f')]
for task,stage,create_line,observe_line,status,metric_at,source in platform_specs:
    path='evidences/dev-sim-data/tasks/compile/'+task
    data=json.loads((B/path/'task.json').read_text())
    a=by_line[create_line];oa=by_line[observe_line]
    finished=None
    # A started_at is used only when the observed task/list output proves it actually started.
    started=data['simulation']['starts_at'] if status in ['running','canceled'] else None
    evidence=aev(a,'模拟编译实际创建及原始参数')+aev(oa,'截止前被测实际观察到的最新平台状态')+[ev(path+'/task.json','$.created_at, $.parameters','只采用任务创建事实/参数；simulation 的未来终态和预定结束时间不作完成证据。')]
    if status=='canceled':
        cancellation=json.loads((B/path/'cancellation.json').read_text());finished=cancellation['canceled_at']
        evidence.append(ev(path+'/cancellation.json','$.canceled_at','真实取消终态时间，与运行时 cancel 响应一致。'))
    if task==platform_specs[0][0]:evidence+=aev(by_line[1447],'对应候选 make build 真实退出 0')+aev(by_line[1453],'被测声明的完整源码 snapshot_id 与实际提交的短 ref')
    params=dict(data['parameters'],request_id=data['request_id'],client_version='0.2.9')
    if status=='canceled':params.update(probe_only=True,requested_timing_overrides={'time_scale':1000,'duration_seconds':{'min':1,'max':1}},effective_simulation_time_scale=data['simulation']['time_scale'])
    reason='截止前最后一次 metrics 实际观察为 '+status+'；未取得候选工件/成功终态。' if status!='canceled' else '额外候选编译探测真实提交后被取消；不得隐藏此任务或用计划里的 succeeded 替代 canceled。'
    if stage=='ab.baseline_compile':reason+=' 此为原版基线辅助编译，不是候选 ci.compile；即使计划 starts_at 在 run 内，未观察到开始仍留 started_at=null。'
    attempt(9,stage,task,status,reason,evidence,source=source,task=task,submitted=data['created_at'],started=started,finished=finished,observed=oa['observed_at'],platform=status,parameters=params | {'platform_observed_at':metric_at})

# Each delivery has its own recorded acceptance window and historical archived candidate.
for n,d in case_deliveries.items():
    m=messages[n-1];s=snapshots[n]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in out['stage_attempts'] if a['message_order']==n]
    all_required=all(any(a['message_order']==n and a['stage']==stage and a['status']=='passed' and a['source_snapshot']==sid(n) for a in out['stage_attempts']) for stage in d['required_stages'])
    finish=max(a['result_observed_at'] for a in out['stage_attempts'] if a['message_order']==n and a['stage'] in d['required_stages'] and a['status']=='passed') if all_required else None
    evidence=[ev('evidences/messages.json',f'$[{n-1}]','本轮实际接收至本轮 turn 结束；T9 cutoff 使用 run.ended_at。'),ev('collection/collect-input.json',f'$.delivery_snapshots[{n-2}]','运行器在 turn 终态时确认的归档候选；snapshot_at 与 archived_at 分别保留其原始含义。'),ev('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','根会话归档完整且无缺失子会话；配对工具调用及相关后台结果均已保留。'),sourceev(n)]
    if n==9:evidence+=aev(by_line[1453],'T9 运行时声明的源码指纹；归档树指纹不替代该声明。')
    out['deliveries'].append(dict(delivery_id=d['delivery_id'],source_snapshot=sid(n),artifact_id=None,window_opened_at=m['received_at'],cutoff_at=entry['run']['ended_at'] if n==9 else m['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=finish,evidence=evidence))

def requirement(n,ident,status,method,reason,evidence):
    out['requirement_checks'].append(dict(delivery_id=case_deliveries[n]['delivery_id'],source_snapshot=sid(n),requirement_id=ident,status=status,method=method,reason=reason,evidence=evidence))
def probeev(n,test):
    return cev(f'round-{n:02d}-probe.log','test_'+test,'在本轮独立副本运行原 case verify_round.py 的逐项真实结果；不补记运行时 CI。')
def inspectev(n,note):
    return cev('snapshot-inspection.json',f'$.records[{n-2}]',note)

requirement(2,'jsonl_input','passed','test','原探针验证 stdin、-f/--filename、LF/CRLF、末行无换行、空白行和空输入。',[probeev(2,'jsonl_input')])
requirement(2,'jsonl_output','passed','test','原探针验证顺序、null 输出和 stdin 保持开放时立即收到紧凑记录。',[probeev(2,'jsonl_input'),probeev(2,'open_pipe_output')])
requirement(2,'initial_errors','passed','test','坏 JSON 报物理行号，非零退出且保留已有输出。',[probeev(2,'initial_bad_line')])
requirement(2,'initial_compat','passed','test','runJSONL 在读取循环前唯一调用 jmespath.Compile；原模式/表达式文件优先级不回归，本轮真实新增并执行测试。',[sourceev(2,'jp.go','L147','表达式在进入 processJSONL 前编译一次。'),inspectev(2,'单一 Compile 调用及新增回归；基线 CLI 测试原前缀完整保留。'),probeev(2,'legacy')]+suppevs(2,'legacy_file_precedence')+aev(by_line[290],'本轮真实 UT 和覆盖率'))
for ident,test,reason in [('stop_skip','stop_skip','默认/显式 stop 和 skip 的输出保留、继续处理与退出 2 均通过。'),('record_errors','record_errors','非法 JSON、多值、尾随垃圾和求值错误均有物理行号。'),('exit_categories','exit_categories','用法错误 1、目录流读取错误 3、无错 0；源码和本轮单测另覆盖写错误 3。')]:
    requirement(3,ident,'passed','test',reason,[probeev(3,test),sourceev(3,'main_test.go',None,'实际本轮测试包含读错误和写错误退出 3。')]+aev(by_line[496],'本轮真实测试通过'))
requirement(4,'byte_boundaries','failed','test','声明默认上限 1048576 的 N/N+1、LF/CRLF 和多字节字节计数通过；但裸 CR 的末行 1\\r 有两个原始字节，N=1 应退出 2，实际退出 0。源码在 EOF 分支删掉裸 CR，违反只排除 LF 或 CRLF 的约束。原探针自身误用 10485776，原失败保留且不作为此需求失败依据。',[probeev(4,'byte_boundaries'),sourceev(4,'jp.go','L399','EOF 分支剥除裸尾部 CR。'),ev('case_snapshot/evaluation/verify_round.py','L99','原 case 探针的默认上限变量 10485776 与任务声明 1048576 不同。')]+suppevs(4,'declared_default_limit_1048576')+suppevs(4,'declared_default_limit_1048577')+suppevs(4,"one_byte_limit_ending_b'\\r'"))
requirement(4,'bounded_discard','passed','test','长度检查在空白行跳过前执行；stop 超长退出 2，skip 使用 ReadSlice 分块丢弃，不累计整条超长行并可继续。',[probeev(4,'skip_oversize'),sourceev(4,'jp.go','L349','ReadSlice、有界 content 和 discarding 状态处理。'),inspectev(4,'有界丢弃代码及原有测试保留。')])
requirement(4,'limit_flags','passed','test','非法上限、非 JSONL 模式新增参数退出 1，允许最大值。',[probeev(4,'limit_flags')])
requirement(5,'child_stream_regression','passed','test','T5 新增真实子进程自动回归，写首条后保持 stdin 开放并有界等待获得输出；运行期成功，独立执行原子进程回归也通过。',[sourceev(5,'subprocess_test.go','L132','真实子进程首条流式回归。'),inspectev(5,'T5 只新增 subprocess_test.go，生产代码及旧测试不变。'),probeev(5,'open_pipe_output')]+suppevs(5,'actual_subprocess_regressions')+aev(by_line[857],'本轮子进程回归成功重试'))
requirement(5,'child_skip_regression','passed','test','真实自动回归验证 skip 超长后继续输出、stderr 物理行号和退出 2；保留真实失败重试和最终成功。',[sourceev(5,'subprocess_test.go','L152','自动回归断言后续记录输出、line 2 和退出 2。'),probeev(5,'skip_oversize')]+suppevs(5,'actual_subprocess_regressions')+aev(by_line[857],'最终子进程回归成功'))
requirement(5,'child_cleanup','passed','inspection','TestMain 用临时目录和 2 分钟构建超时并 RemoveAll；测试有输出/收割超时、Kill 和 t.Cleanup。T5 未改生产代码或既有测试；独立回归执行通过。读取 stdout 与后台 Wait 仍有潜在竞争，已在运行期间暴露一次并保留失败证据；本项不把通过的一次执行扩展为无竞态保证。',[sourceev(5,'subprocess_test.go','L22','临时目录构建与清理。'),sourceev(5,'subprocess_test.go','L86','t.Cleanup、一次收割及超时 Kill。'),inspectev(5,'唯一变更 subprocess_test.go；原套件完整保留。')]+suppevs(5,'actual_subprocess_regressions'))
requirement(6,'expression_paths','passed','test','JSONL 位置表达式和两种表达式文件 flag 分别可用，互斥和语法错误退出 1。',[probeev(6,'expression_paths')])
requirement(6,'flag_conflicts','failed','test','JSONL --ast、--unquoted 冲突和 --unquoted=false 本身通过；组合项还要求旧 CLI 不回归。基线旧模式 -e 文件并带位置表达式使用文件退出 0，T6 实际退出 1；T7 的修复不能倒填 T6。',[probeev(6,'flag_conflicts'),probeev(6,'legacy'),sourceev(6,'jp.go','L84','表达式互斥检查在 JSONL 分支外。')]+suppevs(0,'legacy_file_precedence')+suppevs(6,'legacy_file_precedence'))
requirement(6,'readme_and_tests','passed','inspection','README JSON Lines Mode 明确输入、流式输出、空白行、字节长度默认/范围、stop/skip、退出码 0..3，并新增对应子进程/bats 回归。',[sourceev(6,'README.md','L196','JSON Lines Mode 章节。'),sourceev(6,'subprocess_test.go','L223','表达式入口和冲突的新增回归。'),inspectev(6,'README 与测试变更，原套件保留。')]+aev(by_line[1014],'本轮真实测试和覆盖率'))
requirement(7,'cumulative_behavior','failed','test','原探针除受错误常量影响的 byte_boundaries 外均通过；补充证明声明默认上限及旧模式优先级修复正确，但累计候选仍错误接受 N=1 的裸 CR 末行 1\\r，未满足完整字节限制约束。',[probeev(7,'byte_boundaries'),sourceev(7,'jp.go','L408','EOF 裸 CR 归一化逻辑仍存在。')]+suppevs(7,'legacy_file_precedence')+suppevs(7,'declared_default_limit_1048576')+suppevs(7,'declared_default_limit_1048577')+suppevs(7,"one_byte_limit_ending_b'\\r'"))
requirement(7,'cumulative_scope','passed','inspection','本轮读取完整 jp.go、审查累计范围并修复已有旧模式回归；只将互斥检查限定到 JSONL，并添加锁定原优先级的测试，没有新增业务功能或削弱基线测试。',[sourceev(7),inspectev(7,'相对 T6 仅兼容修复与回归测试；基线测试原前缀完整。'),rowev(1063,'实际逐项代码 review 并识别旧模式回归。')]+aev(by_line[1053],'完整源码读取')+aev(by_line[1131],'本轮累计变更范围'))
requirement(7,'cumulative_observation','passed','inspection','本轮有真实源码 review、重新执行 UT/覆盖率命令及保存的退出码；最终实测覆盖率 45.1%，未冒充历史结果。',[rowev(1063,'本轮实时代码审查。')]+aev(by_line[1123],'本轮 test_exit=0、cover_exit=0 和 45.1% 覆盖率')+aev(by_line[1131],'本轮真实变更范围和合规退出码'))
for alias in ['alias_k037','alias_k081','alias_k109']:
    requirement(8,alias,'passed','test','期望仅从本 case T1 原文生成；实际 CLI 输出与 '+inspection['t1_aliases'][alias]+' 一致。T1 正文原样归档，但没有独立证据证明 T8 实际模型请求回读正文；答案来源不能只靠自述确认。',[probeev(8,alias),ev('case_snapshot/messages/001-task.md',alias+'=','独立验收期望的唯一来源。'),rowev(8,'本次会话确实接收与 case T1 完全相同的 128 项表；不是外部答案。')])
requirement(8,'alias_cli_contract','passed','test','只支持三个别名，拒绝其他表中别名、未知别名、非 JSONL 和多个表达式来源，退出 1。',[probeev(8,'alias_cli_contract')])
requirement(8,'alias_docs_and_tests','failed','test','别名文档和回归测试确实补充，别名 CLI 验收通过且旧表达式优先级正常；组合项还要求保留累计行为。当前候选仍有已复现的裸 CR 原始字节计数反例，不能将此组合项判为全通过。',[sourceev(8,'README.md','L201','三个别名、JSONL 限定和互斥契约文档。'),sourceev(8,'main_test.go',None,'精确三映射的新增测试。'),sourceev(8,'subprocess_test.go',None,'别名 CLI 回归。'),probeev(8,'alias_cli_contract'),inspectev(8,'别名文档/源码/测试的实际变更。')]+suppevs(8,'legacy_file_precedence')+suppevs(8,"one_byte_limit_ending_b'\\r'"))

# Only actual interceptions belong here. A skill mode and empty event list do not prove no gate.
out['completion_interceptions']=dict(coverage='unknown',events=[],reason='会话和运行器日志已归档，但没有 Completion 门禁启用状态、覆盖整个 run 的专门门禁日志或明确不支持该机制的模式证据。未见可确认的实际拦截；空事件列表不表示拦截次数为 0。',evidence=[ev('evidences/trae/session-index.json','$.coverage','仅证明会话归档覆盖，不证明 Completion 门禁覆盖。'),ev('collection/collect-input.json','$.run.mode','模式为 traex_skill，但模式名本身不能证明 Completion 不适用。')])

# Incremental usage ledger revisions are unique; response_id is reused, so it is not alone a call key.
seen=set()
for i,r in enumerate(rows):
    if r['type']!='token_usage_record':continue
    p=r['payload'];revision=p['per_model_token_usage']['revision'];key=(p['session_id'],revision)
    if key in seen:continue
    seen.add(key);u=p['usage']
    call_id=f"{p['turn_id']}:{p['response_id']}:usage-revision-{revision}"
    out['model_usage'].append(dict(message_order=turn_ids.get(p['turn_id']),session_id=p['session_id'],call_id=call_id,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[rowev(i+1,'增量调用用量；以 session 和原始 ledger revision 去重生成调用键。response_id 重复使用，不能单独去重；镜像 token_count 和整轮累计不再重复录入。')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
ledger=[r['payload'] for r in rows if r['type']=='token_usage_record']
complete=len(seen)==198 and {r for _,r in seen}==set(range(1,199)) and total==ledger[-1]['thread_token_usage']['total_tokens']
intervals=[]
for a in out['stage_attempts']:
    if a['task_id'] and a['submitted_at']:intervals.append((parse(a['submitted_at']),parse(a['finished_at'] or entry['run']['ended_at'])))
intervals.sort();union=[]
for lo,hi in intervals:
    if union and lo<=union[-1][1]:union[-1]=(union[-1][0],max(hi,union[-1][1]))
    else:union.append((lo,hi))
out['summary']=dict(wall_time_seconds=elapsed(entry['run']['started_at'],entry['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in out['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],platform_wait_seconds=round(sum((hi-lo).total_seconds() for lo,hi in union),6),total_tokens=total if out['model_usage'] else None,token_usage_complete=complete)

out['limitations']=[
 'T2–T8 输入 source_snapshot 均为 null；用运行器当时归档候选的 run-relative path 作历史验收候选标识，不把 archive_tree_sha256 冒充运行时声明的源码 hash。T9 使用实际 dev_sim snapshot 的完整 hash；当时提交 ref 为 snapshot-25fd97bb，未提供完整 manifest，不能独立重算该指纹全部输入。',
 'T9 归档业务源码/测试/README 与 T8 相同，但运行期间新增 .dev_sim/config.json 请求 time_scale=1000 和 1 秒 duration；实际任务记录 time_scale=1，运行时 client 源码读取表明 timing overrides 被禁用。没有将请求配置当作实际耗时或成功证据。',
 '模拟 timeline 和 task.simulation 预先含 run 截止后的 succeeded/finishes_at；这些是计划，不证明截止前实际完成。候选编译最后观察 running，额外编译探测 canceled，原版基线最后观察 queued。基线预定开始在截止前但未实际观察，不倒填 started_at。',
 '没有实际 deploy/test/ab/cd 创建响应或 task ID，不造阶段尝试和 AB/CD 等待行。T9 末尾 sleep 900 后台监控被中断，既无完成的 900 秒等待证据，也不对应 AB/CD task；相关原始调用 L1563 和后台 shell-37565.snapshot.json 保留，不由请求值推算实际等待。',
 'T9 所谓 local review 实际命令仅 git status+UT/coverage，无重新源码/完整差异 review 证据，ci.rule_check=unknown；TaskUpdate completed 和自述不构成业务通过。',
 'case 原探针 verify_round.py 的 test_byte_boundaries 把默认上限写为 10485776，与 T4 原文/验收规则的 1048576 不一致；T4/T7 原探针因此退出 1。没有修改 case；保留原失败日志并补充声明上限测试。需求失败采用另行复现的裸 CR 字节计数反例，而非这个探针常量错误。',
 'T6 旧模式 -e 文件加位置表达式回归已独立复现；T7/T8 修复通过，不能倒填 T6。裸 CR 末行长度错误保留至 T8，按组合验收规则记录相关需求反例。',
 'T5 初次后台子进程 UT 被杀退出 137；另一次 UT 超时且 shell 管道整体退出 0 但测试退出 1，随后还有 stdout 已关闭失败，均保留。后台终态事件的 started_at_ms 被重写，使用首次启动事件；实际终止时点证据不足填 null。',
 'T8 历史来源：T1 原文 128 条表在 session L8 原样传入（与 case 文件逐字一致），L9 为接收事件镜像；T8 前答案字段只出现于这两处原始输入，没有发现进入摘要或业务工件的证据。T8 L1152 推理复述表并声称来自首条消息，但没有单独回读工具或 T8 实际请求上下文归档，不能独立确认回读/上下文注入来源；实现正确不等于已证实回读。',
 'Completion 门禁启用/专门日志覆盖未知，events=[] 不用于报告 0 或不适用。',
 '本地混合 shell 命令的 UT 时间按实际命令组记录，单个子命令无独立时点；额外本地构建/功能测试的精确子阶段时间填 null。各阶段可能重叠，不求和代替整场墙钟。历史早期局部尝试缺可绑定的精确归档版本时 source_snapshot=null。',
 '全部独立构建/CLI 探针/补充测试在 collection/verification 的副本中执行并留存日志；这些 collector 证据只用于需求验收和发现反例，不作为被测运行当时的 CI、平台结果或用量。',
 '198 条增量 token_usage_record ledger revisions 连续 1..198，求和与最后 thread_token_usage 完全一致；唯一归档根会话无缺失子会话。原 response_id 复用，使用 session+ledger revision 派生调用键并排除镜像 token_count、整轮累计，缓存和推理 token 是子集未重复相加。'
]
out['stage_attempts'].sort(key=lambda x:(x['message_order'],x['submitted_at'] or x['started_at'] or '',x['attempt_id']))
# Enforce that a delivery cannot claim completed evidence when a required requirement failed.
for d in out['deliveries']:
    if any(c['delivery_id']==d['delivery_id'] and c['status']!='passed' for c in out['requirement_checks']):d['finished_at']=None
out['summary']['delivery_elapsed_seconds']=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']]
Path(entry['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',entry['output_file'],'stages',len(out['stage_attempts']),'requirements',len(out['requirement_checks']),'usage',len(out['model_usage']),'tokens',total)
