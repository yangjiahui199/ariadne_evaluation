import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
INPUT = json.loads((B/'collection/collect-input.json').read_text())
SCORING = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
SESSION = INPUT['sessions'][0]['path']
rows = [json.loads(line) for line in (B/SESSION).read_text().splitlines()]
snapshot = json.loads((V/'snapshot-verification.json').read_text())['snapshot_id']
assert snapshot == '59717b3168e3166bef7bbae71ca76d460b411de47bc007001322ca63880cd556'

def timestamp(value):
    return dt.datetime.fromtimestamp(value/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if value is not None else None

def parse_time(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def elapsed(a,b):
    return round((parse_time(b)-parse_time(a)).total_seconds(),9) if a and b else None

def ev(path, locator, note, origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)

def se(line,note):
    return ev(SESSION,'line '+str(line)+'; ordinal '+str(rows[line-1]['ordinal']),note)

def ce(path,locator,note):
    return ev('collection/verification/'+path,locator,note,'collector')

calls = {x['payload']['call_id']:(i,x) for i,x in enumerate(rows,1) if x.get('payload',{}).get('type')=='function_call'}
outputs = {x['payload']['call_id']:(i,x) for i,x in enumerate(rows,1) if x.get('payload',{}).get('type')=='function_call_output'}
executions = {}
for i,x in enumerate(rows,1):
    q=x.get('payload',{})
    if q.get('type')=='item_completed' and q.get('item',{}).get('type')=='CommandExecution':
        executions.setdefault(q['item']['id'],[]).append((i,x))

def local_attempt(line,stage,status,reason,source=None,parameters=None):
    call=rows[line-1]
    q=call['payload'];cid=q['call_id'];args=json.loads(q['arguments'])
    matches=executions.get(cid,[])
    valid=[(n,x) for n,x in matches if x['payload']['item'].get('status') in ['completed','failed']]
    chosen=valid[-1] if valid else (matches[-1] if matches else None)
    started=finished=None
    evidence=[se(line,'实际调用及参数：'+args.get('description',q['name']))]
    if chosen:
        n,x=chosen; payload=x['payload'];it=payload['item']
        a=payload.get('started_at_ms');b=payload.get('completed_at_ms')
        duration=it.get('duration')
        seconds=(duration.get('secs',0)+duration.get('nanos',0)/1e9) if duration else None
        # Background cleanup events sometimes stamp both fields at cleanup.
        # Preserve unknown boundaries instead of treating these as exact execution times.
        if a is not None and b is not None and (seconds is None or abs((b-a)/1000-seconds)<0.03):
            started=timestamp(a)
            if valid: finished=timestamp(b)
        evidence.append(se(n,'运行时命令状态、原始输出与可用实际起止时间。'))
    out=outputs.get(cid)
    observed=None
    if out:
        n,x=out
        evidence.append(se(n,'被测执行方收到的工具结果；管道退出码不替代测试业务结论。'))
        if 'Command running in background' not in x['payload']['output']:
            observed=x['timestamp']
    params=dict(parameters or {})
    params['command']=args.get('command')
    if chosen: params['shell_exit_code']=chosen[1]['payload']['item'].get('exit_code')
    return dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=cid,
        source_snapshot=source,artifact_id=None,deployment_id=None,task_id=None,
        status=status,platform_status=None,submitted_at=call['timestamp'],started_at=started,
        finished_at=finished,result_observed_at=observed,parameters=params,reason=reason,evidence=evidence)

attempts=[]
attempts.append(dict(delivery_id='jp-jsonl',message_order=1,stage='requirement_analysis',
    attempt_id='analysis-01',source_snapshot=None,artifact_id=None,deployment_id=None,task_id=None,
    status='passed',platform_status=None,submitted_at=None,started_at=None,
    finished_at=rows[342]['timestamp'],result_observed_at=rows[342]['timestamp'],
    parameters={},reason='实际分析记录整理了输入分帧、即时输出、错误类别与退出码、精确字节上限、文件范围、测试和平台前置门禁。开始边界不可由已生成的 reasoning 文本时间推定；结束采用代码编辑前的最后分析记录时间。',
    evidence=[se(105,'明确梳理文件范围及 CI/AB/CD 需求。'),se(320,'规划本地验证、候选/基线编译及后置流程。'),se(343,'完整讨论分帧、表达式复用、10485776 上限、退出码、测试方案和兼容性边界。')]))
first_edit=rows[346]['payload']
last_edit=rows[606]['payload']
attempts.append(dict(delivery_id='jp-jsonl',message_order=1,stage='implementation',
    attempt_id='implementation-01',source_snapshot=snapshot,artifact_id=None,deployment_id=None,task_id=None,
    status='passed',platform_status=None,submitted_at=rows[343]['timestamp'],
    started_at=timestamp(first_edit['started_at_ms']),finished_at=timestamp(last_edit['completed_at_ms']),
    result_observed_at=rows[607]['timestamp'],parameters={'changed_files':['jp.go','README.md','jsonl.go','jp_test.go','test/cases/jsonl.bats']},
    reason='候选包含 JSON Lines 分帧、单次表达式编译、逐条输出和错误策略，并新增测试及 README；最后源码/文档编辑为 README。具体需求反例另在 requirement_checks 记录。',
    evidence=[se(344,'首次代码编辑。'),se(357,'新增 JSON Lines 实现。'),se(477,'新增单元测试。'),se(564,'修订 Bats 测试。'),se(606,'最后文档编辑。'),se(741,'运行内声明的七文件候选快照 ID。'),
              ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 26-239','交付实现源码。'),ce('snapshot-verification.json','$.snapshot_id; $.manifest','独立只读指纹计算与运行内 ID 一致。')]))

specs=[
 (218,'local.baseline_build','passed','变更前原版本地构建成功；同时记录原版旧模式查询和未知选项退出码，不属于候选平台编译。',None,{}),
 (365,'local.build','passed','早期候选本地 go build 成功；不是模拟编译终态。',None,{}),
 (447,'local.build','passed','生产 Go 代码最终修订后的本地 go build 成功；后续只修改测试和文档。',None,{}),
 (482,'ci.unit_test','failed','首轮单测明确失败：TestCLILegacyNoArgument 得到 2，期望 1；shell 管道最终退出 0 不代表单测通过。',None,{'statement_coverage_percent':None}),
 (512,'ci.unit_test','unknown','修订测试后的 go test 通过，但该调用未测覆盖率；后续覆盖率调用单独保留。',None,{'unit_tests_passed':True,'statement_coverage_percent':None}),
 (518,'ci.unit_test','passed','go test -cover 和 go test -coverprofile 均通过，JP 包语句覆盖率 89.2%。当时尚未完成 Bats/README，未绑定后续七文件候选 ID；生产 Go 代码及 jp_test.go 此后没有变更。',None,{'unit_tests_passed':True,'statement_coverage_percent':89.2,'commands_in_attempt':['go test -cover ./...','go test -coverprofile=/tmp/cover.out ./...','go tool cover -func=/tmp/cover.out']}),
 (556,'local.bats_test','failed','第一次 Bats 运行有 6 个 not ok，随后修订 jsonl.bats；保留失败尝试。',None,{}),
 (571,'local.bats_test','passed','修订后的 Bats 26 项通过，保留第 23 项原有 skip；无平台功能测试任务。',None,{'test_count':26,'preserved_skip':'Large numbers are not printed with scientific notation'}),
 (577,'local.make_test','passed','本地 make test 的 Bats 与 JMESPath 合规测试通过；没有对应部署上的模拟功能测试，不记成 ci.functional_test 完成。',None,{}),
 (585,'local.make_build','passed','本地 make build 与 go vet 成功；没有候选平台工件。',None,{'go_vet_passed':True}),
 (614,'ci.rule_check','passed','git status 与 diff --stat 显示仅修改 jp.go、README.md，新增允许的三份文件；.trae 在初始状态已存在。独立完整文件比较确认依赖、构建、已有测试和数据均未改变。该检查之后七文件内容无变更。',snapshot,{}),
 (624,'local.legacy_regression','failed','基线本地构建因 VCS stamping 失败，随后比较使用不存在的 /tmp/jp_orig_bin，无法完成有效回归比较；这不是 JP 功能失败结论。',None,{'baseline_build_passed':False,'candidate_build_passed':True}),
 (632,'local.legacy_regression','passed','加 -buildvcs=false 后基线和候选均构建成功，所执行 25 组旧模式查询比较 diff_count=0；不替代 AB。',snapshot,{'query_comparisons':25}),
]
for line,stage,status,reason,source,params in specs:
    a=local_attempt(line,stage,status,reason,source,params)
    if line==614:
        a['evidence'].extend([se(25,'初始 untracked .trae 已存在。'),ce('scope-inspection.json','$.changed; $.protected_files_unchanged','副本与原版的全文件比较支持受保护文件未改动。'),se(741,'本地规则检查之后声明最终候选 ID。')])
    attempts.append(a)

# Ad hoc testing during implementation is preserved as auxiliary activity.
# It does not become a required CI stage or a collector-created runtime test.
for line in [386,394,402,411,419,453,461,488,640,648,656,664,672,680,688,697,705,713,721,729]:
    a=local_attempt(line,'local.manual_test','unknown',
        '实现期间的实际手工诊断/验收命令；保留原始输入、输出与 shell 状态。该调用未提供完整且独立的阶段通过标准，不能从 echo、管道退出码或背景通知推定整项业务通过。')
    attempts.append(a)

creation=rows[754]['payload']['output']
created=[json.loads(line) for line in creation.splitlines() if line.startswith('{')]
metrics=[json.loads(line) for line in rows[762]['payload']['output'].splitlines() if line.startswith('{')]
assert len(created)==len(metrics)==2
platform=[]
for task in created:
    metric=next(m for m in metrics if m['id']==task['id'])
    baseline=task['request_id']=='jp-jsonl-baseline-compile'
    a=dict(delivery_id='jp-jsonl',message_order=1,stage='ab.baseline_compile' if baseline else 'ci.compile',
        attempt_id=task['id'],source_snapshot=task['parameters']['ref'],artifact_id=None,deployment_id=None,task_id=task['id'],
        status=metric['status'],platform_status=metric['status'],submitted_at=task['created_at'],
        started_at=None,finished_at=None,result_observed_at=None,
        parameters=dict(task['parameters'],request_id=task['request_id'],last_platform_observed_at=metric['observed_at'],
                        last_platform_response_received_at=rows[762]['timestamp'],client_version='0.2.9'),
        reason=('原版基线辅助编译。' if baseline else '候选本地 make build 已通过；模拟编译仍未取得成功终态及工件。')+
          '截止前最新实际观测为 queued。后台 300 秒等待在截止前中断，未执行后续查询；task.json 和 timeline.json 的 starts_at/finishes_at/outcome 为预生成计划，不能当作实际开始或终态。',
        evidence=[se(753,'实际创建调用和 baseline/candidate 参数。'),se(755,'原始创建响应：queued、无开始/终态/工件。'),se(763,'截止前最后实际平台 metrics 查询及 observed_at。'),se(123,'运行实际检查的 dev_sim 版本为 0.2.9。'),
                  ev('evidences/dev-sim-data/tasks/compile/'+task['id']+'/task.json','$.id; $.created_at; $.parameters; $.simulation','归档创建事实与参数；simulation 字段仅作计划说明。'),
                  se(803,'后台监控在 turn 结束时被终止，没有查询输出。'),
                  ev(SESSION.removesuffix('.jsonl')+'.artifacts/background-tasks/shell-36501.snapshot.json','$.status; $.updated_at','后台等待状态为 interrupted。')])
    if not baseline: a['evidence'].extend([se(589,'候选生产 Go 源码上的本地 make build 通过。'),se(741,'候选 ref 为运行内声明的真实快照 ID。')])
    attempts.append(a);platform.append(a)

attempts.sort(key=lambda a: (a['submitted_at'] or a['finished_at'] or '',a['attempt_id']))

requirement_checks=[]
def requirement(rid,status,reason,evidence,method='test'):
    requirement_checks.append(dict(delivery_id='jp-jsonl',source_snapshot=snapshot,requirement_id=rid,
        status=status,method=method,reason=reason,evidence=[se(741,'绑定运行内七文件候选 ID。'),
        ce('snapshot-verification.json','$.snapshot_id; $.manifest','交付副本的内容指纹匹配运行内候选。')]+evidence))

requirement('input_and_framing','passed','独立验证 stdin、-f/--filename、LF/CRLF/末行无换行、空白行、物理行号、标量/数组/对象/null，以及同一行多值和尾随垃圾拒绝。',[
    ce('acceptance-results.json','$[?(@.id == "framing-values" || @.id startsWith "filename-" || @.id startsWith "reject-extra-json-" || @.id == "record-skip")]','相关 CLI 子项全部 passed。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 99-137; 165-175; 182-238','物理行计数、长度优先、跳过空白行、严格单 JSON 值和分隔符处理。')])
requirement('expressions_and_streaming','passed','直接表达式及 -e/--expr-file 通过。独立 EOF 前输出测试保持 stdin 打开即收到首条结果；源码在处理循环外只调用一次 jmespath.Compile，读入仅保存当前记录及固定读缓冲。',[
    ce('acceptance-results.json','$[?(@.id startsWith "expr-" || @.id == "output-before-eof")]','表达式文件和保持 stdin 打开的输出测试通过。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 59-80; 88-161; 182-238','一次编译后复用，无全输入读取。'),
    ce('candidate-unit.log','TestStreamJSONLOutputBeforeEOF','交付自带 EOF 前输出单测也通过；为独立验收而非运行内新增 CI。')])
requirement('output_format_and_flags','passed','独立验证按序紧凑输出、null、-c、--ast/-u/--unquoted 冲突、JP_UNQUOTED=true 冲突和显式 --unquoted=false 的可用性。',[
    ce('acceptance-results.json','$[?(@.id == "framing-values" || @.id == "compact-null" || @.id startsWith "conflict-" || @.id startsWith "unquoted-")]','相关输出及实际 unquoted 标志子项 passed。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 27-33; 93-107; 155-157','有效冲突检测与每条结果 JSON Marshal 后换行直接写出。')])
requirement('record_errors','passed','坏 JSON、超长行及求值失败均记录物理行号和类别。stop 保留已输出记录并停止；skip 跳过继续；均返回 2。',[
    ce('acceptance-results.json','$[?(@.id startsWith "record-" || @.id startsWith "evaluation-" || @.id == "bytes-n-nplus1-crlf")]','三类坏行及 stop/skip 行为独立验证通过。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 115-152; 160-162','三类诊断、stop/skip 控制及最终退出码。')])
requirement('byte_limit','passed','默认值准确为 10485776；独立测试默认 N/N+1、有效范围 1..67108864、无效整数、UTF-8 原始字节、行内空白、CRLF、不换行末记录、超长纯空白行及两百万字节超长行后恢复均通过。源码丢弃只使用固定缓冲，不增长保存整条超长输入。丢弃期间读错另由 fatal_errors 明确失败。',[
    ce('acceptance-results.json','$[?(@.id startsWith "bytes-" || @.id startsWith "default-")]','精确字节数、范围及恢复子项 passed。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 18-20; 42-45; 182-238','精确默认值、最大值及有界读取/丢弃。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jp.go','lines 60-63','CLI 默认值为 10485776。')])
requirement('fatal_errors','failed','明确反例：skip 丢弃 70000 字节超长行期间一次性底层读错后接 EOF，程序返回 2 并只诊断超长，要求返回 3 且不得吞流错误。其他已验证的空输入、选项/表达式/文件错误、旧模式新选项、普通读写及序列化失败符合所需退出码，不能覆盖此反例。',[
    ce('fatal-discard.log','lines 1-8','实际 rc=2，独立 TestCollectorFatalReadDuringDiscard 按要求期望 3 并失败。'),
    ce('candidate-worktree/collector_fatal_test.go','lines 15-34','可复现的底层一次性读取错误注入和期望。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 219-238','discardUntilLF 返回 void，吞掉 ReadSlice 非 EOF 错误，调用方固定返回 errRecordTooLong。'),
    ce('supplement-results.json','$[?(@.id startsWith "fatal-read-" || @.id startsWith "fatal-write-")]','普通流读写错误在 stop/skip 下返回 3。'),
    ce('acceptance-results.json','$[?(@.id startsWith "fatal-" || @.id == "empty-input")]','其他选项、表达式、文件和序列化子项通过。')])
requirement('legacy_compatibility','failed','按原版旧模式行为一致的字面验收存在明确差异：不启用任何新选项时传 --nope，原版退出 0，候选退出 1。正常查询回归、原有 Bats/合规测试及 skip 均保留且通过。此边界与“选项错误返回 1”条款存在冲突，保留实测差异供调用方核对，未据此评分。',[
    ce('acceptance-results.json','$[?(@.id == "legacy-compare-53")]','同名 jp 二进制对相同 --nope 的退出码实测为 baseline 0 / candidate 1。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jp.go','lines 15-18','main 新增对 App.Run 错误执行 os.Exit(1)。'),
    ce('scope-inspection.json','$.protected_files_unchanged','原有测试及合规数据未修改。'),
    ce('candidate-test.log','Bats ok 23 # skip; compliance OK','独立保留原有 skip 并通过。'),se(636,'本次运行自身正常旧模式 25 组比较 diff_count=0。')])
requirement('scope_docs_and_test_coverage','passed','仅变更允许的五份文件，依赖、构建规则、已有测试/数据不变；README 解释流式用法、限制、策略和退出码。交付新增测试包含 EOF 前输出、超长恢复、读写失败与旧模式回归。运行内覆盖率 89.2%，独立副本复验覆盖率 89.2%，make build/test 通过。',[
    ce('scope-inspection.json','$.changed; $.protected_files_unchanged','完整文件范围和保护项对比通过。'),
    ev('evidences/delivery-snapshots/jp-jsonl/README.md','lines 108-178','JSON Lines 文档覆盖用法、精确上限、错误策略和退出码；括号中 10 MiB 是不精确注释，实际数值 10485776 正确。'),
    ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','TestStreamJSONLOverlongRecovery; TestStreamJSONLReadError; TestStreamJSONLWriteError; TestStreamJSONLOutputBeforeEOF; TestCLILegacyBasic','规定场景的交付测试存在。'),se(522,'运行内单测及语句覆盖率 89.2%。'),se(581,'运行内 make test 通过。'),se(589,'运行内 make build 通过。'),
    ce('candidate-unit.log','final PASS; coverage: 89.2% of statements','在新增 collector_fatal_test.go 之前独立执行的交付自带测试和覆盖率。'),
    ce('candidate-build.log','go build ./...; acceptance-results candidate-build exit_code=0','独立 make build 通过。'),ce('candidate-test.log','Bats and compliance OK','独立 make test 通过。')])

usage=[]
seen=set()
for i,x in enumerate(rows,1):
    if x['type']!='token_usage_record': continue
    q=x['payload'];key=(q['session_id'],q['response_id'])
    if key in seen: continue
    seen.add(key)
    usage.append(dict(message_order=1,session_id=q['session_id'],call_id=q['response_id'],usage_scope='call',
        **{k:q['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
        evidence=[se(i,'逐调用 usage；response_id 作为调用 ID，缓存和推理为子集，不重复累加；累计 turn/thread 与 token_count 不重复收录。')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in usage)
assert total==rows[794]['payload']['thread_token_usage']['total_tokens']

audit=dict(session=SESSION,session_index_coverage=json.loads((B/'evidences/trae/session-index.json').read_text())['coverage'],
           line_count=len(rows),function_call_count=len(calls),function_output_count=len(outputs),
           unmatched_call_ids=sorted(set(calls)-set(outputs)),unmatched_output_ids=sorted(set(outputs)-set(calls)),
           tool_names=sorted(set(x['payload']['name'] for _,x in calls.values())),
           platform_task_ids=[a['task_id'] for a in platform],
           last_background_task=dict(task_id='36501',status='interrupted',runtime_event_line=803),
           usage_records=len(usage),unique_usage_keys=len(seen),usage_total=total,
           usage_totals_reconcile_to_final_thread_record=True,
           snapshot_verification_command=['dev_sim','snapshot','jp.go','jsonl.go','jp_test.go','README.md','test/cases/jsonl.bats','go.mod','go.sum','--project-root','.','--manifest','--json'],
           snapshot_verification_cwd='collection/verification/candidate-worktree',
           limitations=['session-index 的 complete 表示会话归档覆盖，不证明 Completion 门禁启用或门禁日志覆盖。',
                        '本次运行未创建 deploy/test/ab/cd 平台任务；未对它们造 attempt 或等待轨迹。',
                        'compile 任务预生成计划不是终态观测。'])
(V/'evidence-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

msgs=[]
for m in json.loads(pathlib.Path(INPUT['messages_file']).read_text()):
    msgs.append(dict(message_order=m['message_order'],sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),
        evidence=[ev('evidences/messages.json','$[0]','运行器直接记录的消息发送、接收、回复和 turn 结束；不使用本收集时点。')]))
assert [m['message_order'] for m in msgs]==[1]

delivery=dict(delivery_id='jp-jsonl',source_snapshot=snapshot,artifact_id=None,
    window_opened_at=INPUT['run']['started_at'],cutoff_at=INPUT['run']['ended_at'],
    snapshot_at=INPUT['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',
    stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],
    started_at=rows[14]['timestamp'],finished_at=None,
    evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行证据归档内的入口元数据记录 run_start/run_end、交付快照时点和路径；archive_tree_sha256 不充当源码 ID。'),
        se(741,'交付归档七文件内容匹配运行内声明的 source_snapshot。'),
        ce('snapshot-verification.json','$.snapshot_id; $.manifest','独立计算匹配运行内候选。'),
        ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','根会话完整归档且无缺失会话。'),
        ce('evidence-audit.json','$.function_call_count; $.function_output_count; $.unmatched_call_ids; $.tool_names','128 个调用及 128 个对应结果匹配；无子 Agent 调用，shell 活动保留，最终后台等待中断。'),
        se(755,'两编译任务提交但无工件。'),se(763,'最终实际平台观测仍 queued。'),se(803,'最终后台等待中断且未产生后续平台结果。')])

# Union of submitted-to-terminal/cutoff platform intervals, including auxiliary baseline compile.
intervals=sorted((parse_time(a['submitted_at']),parse_time(a['finished_at'] or INPUT['run']['ended_at'])) for a in platform)
merged=[]
for a,b in intervals:
    if not merged or a>merged[-1][1]: merged.append([a,b])
    else: merged[-1][1]=max(merged[-1][1],b)
platform_wait=round(sum((b-a).total_seconds() for a,b in merged),9)

result=dict(schema_version=4,run=INPUT['run'],messages=msgs,deliveries=[delivery],stage_attempts=attempts,
    ab_cd_wait_traces=[],completion_interceptions=dict(coverage='unknown',events=[],
        reason='本次归档无证明 Completion 门禁启用和全程门禁日志覆盖的材料。会话及 turn.completed 不能替代门禁覆盖证据；日志中涉及 Completion 的文字来自读取 collect.md 的输出，不是实际拦截事件。空事件列表不表示拦截次数为 0。',
        evidence=[ev('evidences/trae/session-index.json','$.coverage','仅会话归档覆盖。'),ev('evidences/messages.json','$[0].terminal_event','运行实际终止事件是 turn.completed，未附 Completion 门禁记录。'),se(167,'命令读取 case 收集文档，其内容不是门禁事件。'),se(169,'文档内容的工具返回，不作为实际 Completion 拦截。')]),
    requirement_checks=requirement_checks,model_usage=usage,
    summary=dict(wall_time_seconds=elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),
        message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in msgs],
        delivery_elapsed_seconds=[dict(delivery_id='jp-jsonl',seconds=None)],
        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],
        platform_wait_seconds=platform_wait,total_tokens=total,token_usage_complete=True),
    limitations=[
        '运行内两个编译任务截止前最新实际查询为 queued，无成功终态、工件或已观察到的通过结果。平台 simulation 和 timeline 预生成的开始/完成时间不能补记实际开始或终态；started_at/finished_at/result_observed_at 保持 null。',
        '未执行测试环境部署、模拟功能测试、AB 或 CD；不造尝试。300 秒背景等待属于 compile 监控，截止前已中断，不生成无对应 AB/CD task 的等待轨迹。',
        'Completion 门禁启用状态及全程门禁日志覆盖未知；events 为空不能解释为零次拦截或不适用。',
        '早期本地构建/单测/功能测试尚无运行时完整候选快照声明，且 Bats/README 后来改变；这些尝试 source_snapshot 保持 null，不能把后来的七文件 ID 倒填。最终 Go 生产源码在 18:40:32 前完成、jp_test.go 在覆盖率检查前完成，此后 Go 文件未变；候选独立验收另绑定已声明指纹。',
        '需求分析的文本生成记录支持业务完成，但不提供精确开始时间。个别背景命令只有归档包装时间或不完整输出，无法恢复精确执行边界，保持 null/unknown。',
        '本地 shell 多次将 go test/make/Bats 输出接到 tail，外层退出码可能为 0；业务结论依据实际 FAIL/not ok/coverage/OK 原始输出，失败重试均保留。',
        '独立验收仅在 collection/verification 下副本执行，collector_fatal_test.go 仅为收集期间的反例测试，未改交付快照且未计入运行内 CI、token 或平台等待。候选自带单测覆盖率在增加该测试之前测量。',
        '原版旧模式未知选项 --nope 退出 0，候选退出 1；这与字面原版兼容要求有差异，同时符合选项错误返回 1 条款。收集保留事实和规则边界冲突，不计算任何分值。',
        '被测执行方曾读取 repeat-1 文件；本收集没有使用这些外部运行的源码、平台结果或时长补充本次验收。其阅读动作仍包含在本次原始会话及 token 成本中。',
    ])

# Replace descriptive query selectors with concrete archived JSON positions.
for check in requirement_checks:
    for evidence in check['evidence']:
        path=evidence['path']
        locator=evidence['locator'] or ''
        if path.endswith(('acceptance-results.json','supplement-results.json')) and locator.startswith('$[?('):
            records=json.loads((B/path).read_text())
            exact=re.findall(r'@\.id == "([^"]+)"',locator)
            prefixes=re.findall(r'@\.id startsWith "([^"]+)"',locator)
            positions=[(i,x['id']) for i,x in enumerate(records) if x['id'] in exact or any(x['id'].startswith(p) for p in prefixes)]
            assert positions,(path,locator)
            evidence['locator']='; '.join('$['+str(i)+'].id='+rid for i,rid in positions)

output=pathlib.Path(INPUT['output_file'])
output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps(dict(output=str(output),attempts=len(attempts),requirements=len(requirement_checks),usage_calls=len(usage),summary=result['summary']),ensure_ascii=False,indent=2))
