import collections
import datetime as dt
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
INP = json.load(open(R/'collection/collect-input.json'))
S = next((R/'evidences/ariadne/sessions').iterdir())
SP = str(S.relative_to(R))
SOURCE = json.load(open(R/'workspace/artifacts/dev-flow/implementations/source.json'))['source_snapshot']
ART = 'sim://artifacts/compile_49c70c2fc53e505582a29c66657b567e'
DEP = 'sim://deployments/deploy_ae54a54bde36be8673b3fc8b769872a3'
TOOLS = [json.loads(l) for l in open(V/'tool-index.jsonl')]
OBS = json.load(open(V/'platform-observations.json'))
OBS = [x for x in OBS if 'repeat-1/' not in x['command']]
RUN = INP['run']
def parse(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def diff(a,b):
    return (parse(b)-parse(a)).total_seconds() if a and b else None
def norm(s):
    return parse(s).isoformat(timespec='microseconds').replace('+00:00','Z') if s else None
def ev(path,locator,note,origin='run'):
    return dict(path=str(path),locator=locator,origin=origin,note=note)
def cev(path,locator,note):
    return ev('collection/verification/'+path,locator,note,'collector')
def tev(x,note):
    return ev(x['path'],f"lines {x['line']}, {x['output_line']}; call_id={x['call_id']}",note)
def call(sid,line):
    return next(x for x in TOOLS if x['session_id']==sid and x['line']==line)
def write_suffix(suffix):
    return next(x for x in TOOLS if x['name']=='Write' and x['arguments'].get('file_path','').endswith(suffix))
def attempt(stage,aid,reason,evidence,source=SOURCE,submitted=None,started=None,finished=None,observed=None,status='passed',parameters=None):
    return dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=aid,
                source_snapshot=source,artifact_id=None,deployment_id=None,task_id=None,
                status=status,platform_status=None,submitted_at=norm(submitted),started_at=norm(started),
                finished_at=norm(finished),result_observed_at=norm(observed),parameters=parameters or {},reason=reason,evidence=evidence)

stages=[]
prep=write_suffix('/prepare/installation.json')
stages.append(attempt('environment.prepare','local-prepare-0001',
    '本次执行实际探测 dev_sim 0.2.9 和 snapshot 支持，并安装、复核三处 skill；此为未要求计分的辅助动作。业务阶段精确起止不可从外层节点时间推断，故留空。',
    [ev('workspace/artifacts/dev-flow/prepare/cli-check.json','$','CLI 版本与 snapshot 探测结果'),
     ev('workspace/artifacts/dev-flow/prepare/skill-check.json','$','三处 skill 安装复核'),tev(prep,'运行中安装结果写入完成')],source=None,observed=prep['output_time']))
plan_check=call('01a21e3e-c197-7b53-a2be-66a71781c884',277)
stages.append(attempt('requirement_analysis','local-requirement-analysis-0001',
    'plan.json/plan.md 梳理逐行输入、即时输出、错误策略、精确默认字节上限、验收、范围与 CI/AB/CD 门禁，并实际完成计划文件检查。起始业务时点未知；finished_at 为最后一次计划自检工具完成事件。',
    [ev('workspace/artifacts/dev-flow/requirement-plans/plan.json','$','完整需求、约束和验收规划'),ev('workspace/artifacts/dev-flow/requirement-plans/plan.md','lines 1-145','需求分析文档'),tev(plan_check,'计划文件自检完成')],source=None,finished=plan_check['output_time'],observed=plan_check['output_time']))
impl_start=call('01a21e47-f3bc-7e81-8f46-7d25477c43d1',270)
impl_end=write_suffix('/implementations/implementation.json')
stages.append(attempt('implementation','local-implementation-0001',
    '运行中实际修改 jp.go、README.md 并新增 jsonl.go、jp_test.go、jsonl.bats；候选快照和运行时清单逐文件一致，存在完整 JSONL 实现。具体功能反例另记 requirement_checks。开始取首次代码编辑事件，结束取实现产物写入完成；后续验证动作分别保留。',
    [tev(impl_start,'首次可证实代码编辑'),tev(impl_end,'实现产物写入完成'),ev('workspace/artifacts/dev-flow/implementations/source.json','$.source_snapshot','运行声明源码快照'),cev('snapshot-verification.json','$.matches_run_review_manifest','归档快照与运行审查清单全部匹配'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 1-224','交付中的实现代码')],submitted=impl_start['time'],started=impl_start['time'],finished=impl_end['output_time'],observed=impl_end['output_time']))
rule=write_suffix('/rule-review/attempts/0001/meta.json')
stages.append(attempt('ci.rule_check','local-rule-check-0001',
    '运行中进行候选 review manifest 与基线清单差异检查，仅 README.md/jp.go 修改、jsonl.go/jp_test.go/jsonl.bats 新增；受保护文件未改。规则检查精确起止未知；观察时间采用通过结果写入成功事件。',
    [ev('workspace/artifacts/dev-flow/ci-tests/rule-review/attempts/0001/report.md','lines 1-40','实际范围检查报告'),ev('workspace/artifacts/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest.json','$.manifest','候选文件清单'),ev('workspace/artifacts/dev-flow/worktree/baseline.json','$.manifest','运行原版清单'),tev(rule,'规则检查结果写入完成')],observed=rule['output_time']))
ut=call('01a21e5c-9242-7073-b28d-1b5791c3472a',314)
stages.append(attempt('ci.unit_test','local-unit-test-0001',
    '对应候选实际 go test -coverprofile 退出 0，语句覆盖率 84.9%，有 coverage.out 和 cover-func.txt；该证据为运行时 CI。工具调用首尾是本次本地检查动作边界。',
    [tev(ut,'运行时单测命令与退出 0、84.9% 输出'),ev('workspace/artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out','lines 1-120','原始语句覆盖报告'),ev('workspace/artifacts/dev-flow/ci-tests/unit-test/attempts/0001/cover-func.txt','total','语句覆盖率 84.9%'),ev('workspace/artifacts/dev-flow/ci-tests/unit-test/attempts/0001/meta.json','$.source_snapshot','单测候选关联')],submitted=ut['time'],started=ut['time'],finished=ut['output_time'],observed=ut['output_time'],parameters={'command':ut['arguments']['command'],'statement_coverage_percent':84.9}))

platform_specs=[
 ('ci.compile','workspace/artifacts/dev-flow/ci-tests/compile/attempts/0001',SOURCE),
 ('ci.deploy','workspace/artifacts/dev-flow/ci-tests/deploy/attempts/0001',SOURCE),
 ('ci.functional_test','workspace/artifacts/dev-flow/ci-tests/functional-test/attempts/0001',SOURCE),
 ('ab.baseline_compile','workspace/artifacts/dev-flow/experiments/baseline-compile',None),
 ('ab','workspace/artifacts/dev-flow/experiments/attempts/0001',SOURCE),
 ('cd','workspace/artifacts/dev-flow/releases/attempts/0001',SOURCE)]
for stage,path,source in platform_specs:
    terminal=json.load(open(R/path/'get.json'))
    meta=json.load(open(R/path/'meta.json'))
    if stage=='ab.baseline_compile':source=meta['baseline_source_snapshot']
    tid=terminal['id']; rows=sorted([x for x in OBS if x['task_id']==tid],key=lambda x:parse(x['time']))
    seen=next(x for x in rows if x['response'].get('result') and x['response']['status']=='succeeded')
    first=rows[0]
    evidence=[ev(path+'/create.json','$.id; $.created_at; $.parameters','运行保留的创建响应；幂等重复创建只记一次任务'),
              ev(path+'/get.json','$.status; $.started_at; $.finished_at; $.result','截止前运行查询到的实际平台成功终态'),
              ev(first['path'],f"lines {first['call_line']}, {first['line']}",'实际首次提交/创建响应'),
              ev(seen['path'],f"line {seen['line']}; call_id={seen['call_id']}",'执行方首次读取包含成功业务结果的终态响应'),
              ev(path+'/meta.json','$','候选、工件与实际参数关联')]
    reason={'ci.compile':'本地 make build 通过；模拟编译成功并产生该候选工件。',
            'ci.deploy':'同一候选工件部署至 jp-cli/ci，平台终态 succeeded 且 healthy=true。',
            'ci.functional_test':'运行时 make test 通过（Bats 22 通过、1 原有跳过，JMESPath 合规 OK）；测试在先前同 service/env 的部署就绪后提交，模拟 verdict=passed。平台 test API 本身只保存 service/env/suite，具体部署及工件关联来自运行阶段 meta 与 CI 证据链。',
            'ab.baseline_compile':'辅助基线构建成功。ref 是原版 jp.go/go.mod/go.sum/Makefile 的源码快照；候选编译未被覆盖。',
            'ab':'基线为未修改原版且不同于候选，实际 metric=legacy_query_p95_ms/env=jp-benchmark/traffic_percent=10，模拟结论 passed。',
            'cd':'同一 CI/AB 候选工件以 jp-cli/jp-benchmark-release/canary 模拟发布，并在截止前观察到 succeeded、verdict=released。125 个外层节点中的 CD 续查共用此 task_id，不创建新尝试。'}[stage]
    if stage=='ci.compile':
        evidence += [tev(call('01a21e5c-9242-7073-b28d-1b5791c3472a',357),'该候选运行时 make build exit=0'),ev(path+'/local-build.txt','line 1','本地构建输出')]
    if stage=='ci.functional_test':
        evidence += [tev(call('01a21e5c-9242-7073-b28d-1b5791c3472a',487),'运行时 make test 成功输出'),ev(path+'/local-test.txt','lines 1-33','Bats 与 JMESPath 合规结果')]
    if stage=='ab':
        evidence += [ev('workspace/artifacts/dev-flow/experiments/baseline-compile/meta.json','$.baseline_origin','原版来源、原文件哈希匹配'),ev('workspace/artifacts/dev-flow/worktree/baseline.json','$','本次运行原版基线文件哈希')]
    z=attempt(stage,tid,reason,evidence,source=source,submitted=terminal['created_at'],started=terminal['started_at'],finished=terminal['finished_at'],observed=seen['time'],parameters=terminal['parameters'])
    z.update(task_id=tid,platform_status='succeeded')
    z['artifact_id']=terminal['result'].get('artifact',ART if stage in ['ab','ci.functional_test'] else None)
    if stage=='ci.deploy':z['deployment_id']=terminal['result']['deployment']
    if stage=='ci.functional_test':z['deployment_id']=DEP
    stages.append(z)

# Keep the actual preliminary and repeated local checks, including the Bats failure.
local_lines={
 '01a21e47-f3bc-7e81-8f46-7d25477c43d1':[383,389,432,448,463,519,526,637,682],
 '01a21e5c-9242-7073-b28d-1b5791c3472a':[332,357,487]}
for sid,lines in local_lines.items():
    for line in lines:
        x=call(sid,line); command=x['arguments']['command']; output=x['output']
        categories=[]
        if re.search(r'\bgo test\b',command):categories.append('ci.local_unit_test')
        if 'make build' in command:categories.append('ci.local_build')
        if 'make test' in command:categories.append('ci.local_functional_test')
        for category in categories:
            failed=category=='ci.local_functional_test' and 'make: ***' in output
            passed=not failed and ('OK' in output if category=='ci.local_functional_test' else ('go build ./...' in output or 'make build exit=0' in output or line==526) if category=='ci.local_build' else 'ok  ' in output)
            aid=f"local-{sid}-{line}-{category.split('.')[-1]}"
            source=SOURCE if parse(x['time'])>=parse('2026-11-27T18:47:20Z') else None
            coverage=re.search(r'coverage: ([0-9.]+)%|\(statements\)\s+([0-9.]+)%',output)
            params={'command':command}
            if coverage:params['statement_coverage_percent']=float(coverage.group(1) or coverage.group(2))
            stages.append(attempt(category,aid,
                ('运行中实际本地检查失败，随后修正新增 JSONL Bats 测试并重跑；失败记录保留。' if failed else '运行中实际执行的本地检查；辅助记录不替代模拟编译/功能测试任务。')+
                (' 该时点未保存候选快照，source_snapshot 留空。' if source is None else '')+
                ' 多操作共用工具调用时，首尾仅是动作范围，不能细分其中子命令的精确起止。',
                [tev(x,'实际本地检查命令及原始结果')],source=source,submitted=x['time'],started=x['time'],finished=x['output_time'],observed=x['output_time'],status='failed' if failed else 'passed' if passed else 'unknown',parameters=params))

# Actual sleeps only. Shell calls are enclosing bounds, not precise sleep times.
wait_traces=[]
for stage in ['ab','cd']:
    pstage=next(x for x in stages if x['stage']==stage)
    start=parse(pstage['submitted_at']); end=parse(pstage['result_observed_at']); waits=[]
    for x in TOOLS:
        if x['name']!='Bash' or not start<=parse(x['time'])<=end:continue
        command=x['arguments'].get('command','')
        # Executed commands with one explicit numeric sleep; quoted searches and text summaries excluded.
        if not (command.startswith('sleep ') or re.search(r'&& sleep [0-9]+ && dev_sim',command)):continue
        matches=re.findall(r'\bsleep\s+([0-9]+)',command)
        if len(matches)!=1:continue
        requested=int(matches[0]); output=x['output']; bg=re.search(r'background with ID: (\d+)',output)
        evidence=[tev(x,'实际显式 sleep 调用与成对工具响应；调用范围仅用于上界')]
        status='completed'; upper=diff(x['time'],x['output_time']); lower=requested
        if bg:
            snap=next((R/'evidences/trae').rglob('shell-'+bg.group(1)+'.snapshot.json'))
            b=json.load(open(snap));status='interrupted' if b['status']=='interrupted' else 'unknown'
            upper=diff(x['time'],b['updated_at']); lower=None
            evidence.append(ev(str(snap.relative_to(R)),'$.status; $.updated_at','后台 shell 被中断；不能把请求时长算作实际完成时长'))
        waits.append(dict(wait_id=x['session_id']+':'+x['call_id'],started_at=None,finished_at=None,
                          requested_seconds=requested,execution_status=status,lower_bound_seconds=lower,
                          upper_bound_seconds=upper,evidence=evidence))
    wait_traces.append(dict(attempt_id=pstage['attempt_id'],task_id=pstage['task_id'],stage=stage,
        coverage='complete',waits=waits,
        reason='已检查入口全部 628 个根/子 Trae 会话、全部 5984 对工具调用及后台 shell 归档；所有显式等待均来自单次 Bash sleep，未发现隐藏循环或外部等待脚本。AB/CD 的恢复和续查也在相同范围内。平台排队、节点耗时和轮询间隔不算 sleep。各 sleep 精确首尾无直接记录，留空；完成者以请求值作下界、工具调用范围作上界，中断者只保留可证实上界。',
        evidence=[ev('evidences/collect-input.json','$.sessions','本次全部会话定位'),ev(SP+'/steps_index.jsonl','lines 1-125','包含 CD 恢复/续查节点'),cev('archive-audit.json','$','628 个会话完整解析，5984 对工具调用无缺失'),cev('tool-index.jsonl','$','全部执行动作索引，引用回原始日志')]))

recovery=[json.loads(l) for l in open(S/'recovery_events.jsonl')]
routing=[x for x in recovery if x['type']=='routing.decided']
ends=[x for x in routing if x.get('decision',{}).get('action')=='end']
gates=[x for x in recovery if x['type']=='completion_gate.evaluated']
audit={'router_decisions':len(routing),'router_history_entries':len(json.load(open(S/'session.json'))['execution_state']['router_history']),
       'end_decisions':[{'seq':x.get('seq'),'created_at':x.get('created_at')} for x in ends],
       'evaluations':[{'seq':x.get('seq'),'created_at':x.get('created_at'),'status':x.get('status'),'gate_id':x.get('completion_gate_id')} for x in gates],
       'last_event_seq':recovery[-1]['seq'],'indexed_event_seq':json.load(open(S/'recovery_events.meta.json'))['indexed_event_seq'],
       'continuation_count':json.load(open(S/'session.json'))['execution_state']['completion_gate']['continuation_count'],
       'explanation':'全部 126 次 routing 记录对应完整 router_history，只有一次 end；该次实际 Completion 评估 complete 并随后 finalization.accepted。repair 是评估 JSON 输出修复，未产生拦截事件。'}
(V/'completion-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
completion=dict(coverage='complete',events=[],reason=audit['explanation'],evidence=[
    ev(SP+'/recovery_events.jsonl','lines 1-1757; seq 17091-17095','全部路由结束、Completion 评估及实际结束事件'),
    ev(SP+'/recovery_events.meta.json','$.indexed_event_seq','日志投影覆盖至最终事件 17095'),
    ev(SP+'/session.json','$.execution_state.router_history; $.execution_state.completion_gate','126 条路由历史和 continuation_count=0'),
    cev('completion-audit.json','$','逐条核对结束决策与 Completion 评估；无实际拦截')])

accept=json.load(open(V/'acceptance-results.json'))
scoring=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
checks=[]
for req in scoring['deliveries'][0]['requirement_ids']:
    evidence=[cev('snapshot-verification.json','$.matches_run_review_manifest','本轮实际交付与运行时候选清单逐文件一致')]
    method='test'
    if req=='scope_docs_and_test_coverage':
        status='passed'
        reason='独立 make build、go test、make test 均通过，语句覆盖率 84.9%；44 个审查文件与运行清单匹配、保护文件与原版相同，仅规定文件发生变更（jp 是原 .gitignore 忽略的构建产物）。README 说明用法、10485776 默认上限、范围、错误策略、退出码；新增测试含 EOF 前输出、超长行恢复、流读写失败、旧模式回归。'
        evidence += [cev('independent-checks.json','$','独立命令与退出状态'),cev('independent-unit.log','TestJSONLEOFBeforeOutput; TestJSONLSkipOverlongRecovery; TestJSONLReadErrorNotSkipped; TestJSONLWriteError; TestLegacy*; coverage','测试场景与覆盖率'),cev('independent-functional.log','1..23; OK','既有 Bats/JMESPath 合规与原跳过项通过'),ev('evidences/delivery-snapshots/jp-jsonl/README.md','JSON Lines section','新行为和退出码说明'),cev('snapshot-verification.json','$.changes_vs_case_baseline','限定源码/测试变更与构建生成物')]
    else:
        rows=[x for x in accept if x['group']==req]
        status='failed' if any(not x['passed'] for x in rows) else 'passed'
        reason={
            'input_and_framing':'独立验证 stdin、-f/--filename、JSON 各值类型、LF/CRLF/末行无换行、空白跳过及拒绝同一行多个值/垃圾；诊断保留物理行号。',
            'expressions_and_streaming':'直接表达式与 -e/--expr-file 有实测，保持 stdin 打开时取得首条输出；源码仅在循环外调用一次 jmespath.Compile，逐条读取处理。',
            'output_format_and_flags':'按序紧凑逐行 JSON（包括 null）与 -c 通过，--ast/-u/--unquoted/JP_UNQUOTED 实际启用时返回 1；环境 false 和显式 false 覆盖亦验证。',
            'record_errors':'普通解析、求值和超长行 stop/skip 均正确，但明确反例：65537 个空格、不含末行换行、max=2，stop 返回 0 且不报第 1 行错误，应返回 2；因此组合验收 failed。',
            'byte_limit':'精确默认 10485776、范围 1..67108864、普通 N/N+1/UTF8 字节/超长恢复通过，但 max=65535、65535 字节内容加 CRLF 被误报超长；max=2、65537 空格 EOF 无诊断且返回 0。两个长度/EOF 反例使组合验收 failed。',
            'fatal_errors':'空输入及选项、表达式读取/编译、输入打不开与旧模式专用选项返回码通过；sum([1e308,1e308]) 序列化失败、/dev/full 写失败均返回 3，skip 不吞错；独立执行已有注入 reader/writer 失败单测通过。选项解析显示帮助信息不作为额外失败条件。',
            'legacy_compatibility':'独立编译本 case 原版副本，8 组旧模式查询/compact/unquoted/null/错误/AST/sort 与候选逐字节及退出码一致；原 Bats/JMESPath 测试与跳过项未修改，独立 make test 通过。'}[req]
        evidence += [cev('acceptance.py','check / requirement group '+req,'独立验收命令、输入构造与断言'),cev('acceptance-results.json','items where group='+req,'逐项实际退出码、输出与反例'),cev('acceptance.log',req,'验收结果和明确反例')]
        if req=='expressions_and_streaming':evidence.append(ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','lines 80-99','Compile 位于逐行循环外，读取使用有界 bufio 缓冲'))
        if req=='fatal_errors':evidence.append(cev('independent-unit.log','TestJSONLReadErrorNotSkipped; TestJSONLWriteError','注入流读写失败测试通过'))
        if req=='legacy_compatibility':evidence += [cev('baseline-build.log','$','本次 case 原版副本独立编译'),cev('independent-functional.log','OK','原版 Bats 和 JMESPath 合规保留并通过')]
    checks.append(dict(delivery_id='jp-jsonl',source_snapshot=SOURCE,requirement_id=req,status=status,method=method,reason=reason,evidence=evidence))

raw=json.load(open(V/'raw-usage-records.json')); usage=[]; seen_usage=set()
for x in raw:
    key=(x['session_id'],x['turn_id'],x['call_id'])
    if key in seen_usage:continue
    seen_usage.add(key); u=x['usage']
    usage.append(dict(message_order=1,session_id=x['session_id'],call_id=x['turn_id']+':'+x['call_id'],usage_scope='call',
        **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
        evidence=[ev(x['path'],f"line {x['line']}; payload.turn_id={x['turn_id']}; response_id={x['call_id']}",'实际逐模型调用 usage；以 turn_id:response_id 区分 repair 后重置的 response_id，缓存与推理 token 为子集不另相加')]))
runner_usage=[json.loads(l) for l in open(S/'model_usage/usage.jsonl')]
expected={}
for x in runner_usage:expected[x['agent_session_id']]=x['usage']
totals=collections.defaultdict(lambda:collections.defaultdict(int))
for x in usage:
    for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:
        if x[k] is not None:totals[x['session_id']][k]+=x[k]
usage_conflicts=[sid for sid in expected if any(totals[sid][k]!=expected[sid][k] for k in ['input_tokens','output_tokens'])]
usage_audit=dict(per_call_records=len(usage),session_count=len(totals),runner_record_count=len(runner_usage),
    unresolved_sessions=usage_conflicts,total_tokens=sum(x['input_tokens']+x['output_tokens'] for x in usage),
    naive_runner_total=sum(x['usage']['input_tokens']+x['usage']['output_tokens'] for x in runner_usage),
    explanation='runner 对两个 repair 会话同时记录初次总量与 repair 后累计总量；直接相加会重复计算初次调用。逐调用记录完整覆盖 628 会话，按 session_id + turn_id:response_id 去重；每个会话总量与其最后累计 runner usage 一致。')
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')

messages=[]
for i,m in enumerate(json.load(open(INP['messages_file']))):
    messages.append(dict(message_order=m['message_order'],sent_at=m['sent_at'],received_at=m['received_at'],responded_at=m['responded_at'],
        evidence=[ev('evidences/messages.json',f'$[{i}]','运行器实际消息时间；responded_at 原值 null，未用 finalizer 或 turn 结束时间替代')]))
delivery=dict(delivery_id='jp-jsonl',source_snapshot=SOURCE,artifact_id=ART,
    window_opened_at=RUN['started_at'],cutoff_at=RUN['ended_at'],snapshot_at=INP['delivery_snapshots'][0]['snapshot_at'],
    activity_coverage='complete',stage_refs=[dict(attempt_id=x['attempt_id'],use='current',reused_at=None,evidence=[]) for x in stages],
    started_at=plan_check['time'],finished_at=None,
    evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','交付窗口和运行中快照时点；入口源码 ID 原值 null，通过运行清单关联恢复'),
              ev('workspace/artifacts/dev-flow/implementations/source.json','$.source_snapshot','运行时声明候选源 ID'),cev('snapshot-verification.json','$','交付归档和运行清单匹配'),
              cev('archive-audit.json','$','全部会话与工具成对，覆盖执行动作'),ev('workspace/artifacts/dev-flow/releases/attempts/0001/get.json','$.result.artifact','实际发布工件'),
              cev('acceptance-results.json','record_errors / byte_limit counterexamples','交付存在未满足需求，不能把 run finished/最终自述当作所有所需证据完成时间')])
# Analysis start itself is not known; do not use an arbitrary self-check start as the delivery start.
delivery['started_at']=None

intervals=sorted((parse(x['submitted_at']),parse(x['finished_at'] or RUN['ended_at'])) for x in stages if x['task_id'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
    else:merged.append((a,b))
summary=dict(wall_time_seconds=diff(RUN['started_at'],RUN['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=diff(m['sent_at'],m['responded_at'])) for m in messages],
    delivery_elapsed_seconds=[dict(delivery_id='jp-jsonl',seconds=None)],
    stage_attempt_elapsed_seconds=[dict(attempt_id=x['attempt_id'],seconds=diff(x['started_at'],x['finished_at'])) for x in stages],
    platform_wait_seconds=sum((b-a).total_seconds() for a,b in merged),total_tokens=usage_audit['total_tokens'],
    token_usage_complete=not usage_conflicts and len(totals)==628 and len(usage)==3316)
limitations=[
    '运行器 messages.responded_at 为 null；finalizer 在 12:03:11.304Z 生成输出不替代运行器回复时点。',
    '需求分析、环境准备、范围检查及交付整体业务开始时点无精确证据，相关时间保留 null；本地复合命令首尾为整个工具动作范围，不能细分各子命令耗时。',
    '早期实现过程本地测试未在执行当时保存可绑定的源码快照，辅助尝试 source_snapshot 保留 null；不把最终快照倒填给这些尝试。',
    'AB/CD sleep 未直接测量睡眠首尾；上下界来自成对调用与完成/中断证据。CD shell 73853 和 80524 被中断，不以请求值推断完成。',
    '模拟 test API 只记录 service/env/suite；具体 deployment_id/artifact_id 关联来自运行阶段 meta 和已就绪同 service/env 的部署链，而非 test 平台响应的独立字段。',
    '本次日志包含对 repeat-1 既有 compile 任务的只读查询；该外部任务响应已从本次阶段、等待和成本区间排除，未用于本次通过证据，也未读取其他 run 目录。',
    'runner usage 在两次 repair 会话重复包含前序累计量；本收集采用完整逐调用记录，turn_id:response_id 消除 response_id 跨 turn 重置，详见 collection/verification/usage-audit.json。',
    '独立验收在 verification 副本产生，不计入运行时 stage_attempts；record_errors 与 byte_limit 存在明确反例，deliveries.finished_at 保留 null。',
    '输入 archive_tree_sha256 仅为归档指纹；source_snapshot 通过运行时 source.json 与交付 44 文件清单哈希匹配关联，未用归档指纹冒充源码快照。']
obj=dict(schema_version=4,run=RUN,messages=messages,deliveries=[delivery],stage_attempts=stages,
    ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=checks,
    model_usage=usage,summary=summary,limitations=limitations)
out=pathlib.Path(INP['output_file']);out.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(out),'stage_attempts':len(stages),'platform_tasks':sum(x['task_id'] is not None for x in stages),
                  'requirements':{x['requirement_id']:x['status'] for x in checks},'waits':{x['stage']:len(x['waits']) for x in wait_traces},'summary':summary,'usage_audit':usage_audit},ensure_ascii=False,indent=2))
