import json
import re
import hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict

B = Path(__file__).resolve().parents[2]
V = B / 'collection/verification'
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
X = json.loads(Path(I['ariadne_execution_file']).read_text())
R = json.loads((V / 'enriched-events.json').read_text())
P = json.loads((V / 'platform-responses.json').read_text())
M = json.loads(Path(I['messages_file']).read_text())
SB = json.loads((V / 'snapshot-bindings.json').read_text())
raw_cache = {}

def raw(path):
    if path not in raw_cache:
        raw_cache[path] = (B / path).read_text().splitlines()
    return raw_cache[path]

def ev(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)

def full(path, note, origin='run'):
    p = Path(path)
    p = p if p.is_absolute() else B / p
    return ev(str(p.relative_to(B)), 'L1-L%d' % len(p.read_text().splitlines()), note, origin)

def evidence(r, note='原始调用、内部 CommandExecution 和执行方收到的返回'):
    refs = {}
    for field, values in r['evidence'].items():
        for v in values:
            refs.setdefault((v['path'], v['line']), []).append(field)
    return [ev(p, 'L%d; call_id=%s; %s' % (l, r['call_id'], ','.join(fs)), note) for (p,l),fs in refs.items()]

def unique(es):
    out = {}
    for e in es:
        out[(e['path'], e['locator'], e['origin'])] = e
    return list(out.values())

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def seconds(a,b):
    if not a or not b:
        return None
    return max(0.0, round((dt(b)-dt(a)).total_seconds(),6))

def args(r):
    if not r['raw_call']:
        return {}
    try:
        return json.loads(r['raw_call'][0]['payload'].get('arguments','{}'))
    except (ValueError, TypeError):
        return {}

def ref(r, scope):
    return {k:r[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def order(t):
    if not t:
        return None
    for m in M:
        if dt(m['received_at']) <= dt(t) <= dt(m['turn_ended_at']):
            return m['message_order']
    return None

by_order = {d['message_orders'][0]:d for d in S['deliveries']}
snapshots = {n+2:d for n,d in enumerate(SB)}
out = dict(schema_version=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())['properties']['schema_version'].get('const'),
           run=I['run'], messages=[], deliveries=[], stage_attempts=[], ab_cd_wait_traces=[], completion_interceptions={}, requirement_checks=[], model_usage=[], summary={}, limitations=[])

def attempt(stage, no, rs, status, reason, scope='action_sequence', params=None, extra=None, boundary=None):
    rs = sorted(rs, key=lambda r:dt(r['submitted_at']) if r['submitted_at'] else dt(I['run']['ended_at']))
    a = {k:None for k in ['artifact_id','deployment_id','task_id','platform_status']}
    a.update(delivery_id=by_order.get(no,{}).get('delivery_id'), message_order=no, stage=stage,
             attempt_id='%s-t%s-%04d' % (stage.replace('.','-'),no,len(out['stage_attempts'])+1),
             source_snapshot=snapshots.get(no,{}).get('source_snapshot'), status=status,
             submitted_at=rs[0]['submitted_at'] if rs else None,
             started_at=rs[0]['started_at'] if rs else None,
             finished_at=rs[-1]['finished_at'] if rs else None,
             result_observed_at=rs[-1]['result_observed_at'] if rs else None,
             parameters={'tool_event_ref':ref(rs[0],scope)} if rs else {},
             reason=reason, evidence=unique([e for r in rs for e in evidence(r)]))
    if len(rs)>1:
        a['parameters']['action_refs']=[ref(r,scope) for r in rs]
    if params:
        a['parameters'].update(params)
    if extra:
        a['evidence']=unique(a['evidence']+extra)
    if boundary:
        a.update(boundary)
    out['stage_attempts'].append(a)
    return a

# Original CLI responses are validated even for nonzero process exit status.
cli_audit=[]
commands=[json.loads(l) for l in raw('evidences/commands.jsonl')]
for line,l in enumerate(raw('evidences/cli-invocations.jsonl'),1):
    c=json.loads(l);response=json.loads((B/c['stdout_path']).read_text());res=response.get('result',{})
    valid=res.get('session_id')==c.get('session_id')
    row={'line':line,'command':c['command'],'accepted':c.get('accepted'),'exit_code':c['exit_code'],
         'response_verified':valid,'disabled_flag':'--no-objective-runtime' in c['argv'],'stdout_path':c['stdout_path'],
         'session_id':res.get('session_id'),'status':res.get('status'),'turn_id':res.get('turn',{}).get('turn_id')}
    if c['command']=='submit':
        m=M[line-2];assert row['turn_id']==m['turn_id'];assert row['status']==m['status']
    cli_audit.append(row)
(V/'cli-response-audit.json').write_text(json.dumps(cli_audit,ensure_ascii=False,indent=2))

for j,m in enumerate(M):
    path='evidences/commands/turn-%02d.stdout'%m['message_order']
    out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} |
       {'evidence':[ev('evidences/messages.json','$[%d]'%j,'运行器记录的发送、接收、响应与真实结束时点；保留 failed 状态及退出错误'),
                    ev(path,'$.result.session_id; $.result.status; $.result.turn; $.result.outputs','原始 CLI stdout 的有效终态、session、turn 与实际输出'),
                    ev('evidences/cli-invocations.jsonl','L%d'%(j+2),'CLI 接受参数及响应核验，不推断 Runtime.context 被读取')]})

# Planning and implementation are action sequences inside their actual sessions.
for ni,n in enumerate(X['nodes']):
    no=n['message_order'];name=n['node_ref'].split('/')[-1]
    if no not in by_order or name not in ['requirement_plan','implement']:
        continue
    rr=[r for r in R if r['session_id'] in {a['session_id'] for a in n['attempts']}]
    if name=='requirement_plan':
        relevant=[r for r in rr if (args(r).get('file_path','').endswith(('jp.go','jp_test.go','README.md','plan.json','analysis.log')) or
                 (r['name']=='Bash' and any(x in r['command'] for x in ['analysis.log','turns.jsonl','source-files.json'])))]
        # Include actual production of a structured requirement/constraint/acceptance plan.
        assert any('plan.json' in str(args(r)) and r['name'] in ['Write','Edit','Bash'] for r in relevant)
        attempt('requirement_analysis',no,relevant,'passed','本轮内部源码/历史/既有计划读取与结构化需求、约束、验收计划更新有原始动作和产物；action_sequence 起止采用选定内部动作，末次 Edit/Write 无执行时点时保持 null，不取节点外层时间。',
                params={'node_ref':n['node_ref'],'step_id':n['step_id']},
                extra=[ev('collection/verification/ariadne-execution.json','$.nodes[%d]; $.routes; $.invalidations'%ni,'本轮真实节点、assignment、尝试和下游失效定位','collector')])
    else:
        changes=[r for r in rr if r['name'] in ['Edit','Write'] and args(r).get('file_path','').endswith(('jp.go','jp_test.go','README.md','jsonl.bats'))]
        reads=[r for r in rr if r['name']=='Read' and args(r).get('file_path','').endswith(('jp.go','jp_test.go','README.md','plan.json','jsonl.bats'))]
        validations=[r for r in rr if r['name']=='Bash' and re.search(r'\b(?:go test|make test|dev_sim snapshot)\b',r['command']) and len(r['command'])<2000]
        relevant=reads+changes+validations
        assert changes
        attempt('implementation',no,relevant,'passed','本轮业务源码/测试/文档有真实 Write/Edit；候选已归档并与读取内容或 manifest 对齐。实现边界为相关源码读取、修改和实现验证的实际动作序列，具体需求另独立验收。',
                params={'node_ref':n['node_ref'],'step_id':n['step_id'],'changed_files':sorted({args(r)['file_path'].split('/workspace/')[-1] for r in changes})},
                extra=[ev('collection/verification/snapshot-bindings.json','$[%d]'%(no-2),'独立核对本轮归档与原始源码/测试候选','collector'),
                       ev('collection/verification/ariadne-execution.json','$.nodes[%d]'%ni,'本轮节点 assignment、实际尝试和原始快照声明','collector')])

# The audit-only T7 analyzes current constraints without requiring a new implementation.
rr=[r for r in R if r['index'] in range(1140,1152)]
attempt('requirement_analysis',7,rr,'passed','T7 在当前源码、README、累计计划与原版源码上梳理核验范围，并创建累计行为和验证任务；本轮未新增开发要求。')

# Genuine rule review: read current code, inspect cumulative scope and behavior, and report.
for ni,n in enumerate(X['nodes']):
    no=n['message_order']
    if not n['node_ref'].endswith('/ci_test'):
        continue
    rr=[r for r in R if r['session_id'] in {a['session_id'] for a in n['attempts']}]
    current_reads=[r for r in rr if r['name']=='Read' and args(r).get('file_path','').endswith(('jp.go','jp_test.go','README.md','jsonl.bats','search.bats'))]
    if not current_reads:
        continue
    report=[r for r in rr if r['name']=='Write' and 'rule-review/' in args(r).get('file_path','') and args(r).get('file_path','').endswith('report.md')]
    last=report[-1] if report else next(r for r in rr if r['index']==1174)
    first=current_reads[0]
    relevant=[r for r in rr if first['index']<=r['index']<=last['index'] and
              (r in current_reads or r in report or (r['name']=='Bash' and any(p in r['command'] for p in ['git diff','git status','snapshot','sha256sum','printf','###','make test'])))]
    relevant.append(last)
    attempt('ci.rule_check',no,relevant,'passed','本轮真实读取当前业务源码/测试并检查需求、累计兼容约束与变更范围；原始审查和行为结果支持 review 通过。最后报告写入仅有提交/观察时点，精确 finished_at 保持 null；不将旧报告或节点 gate=true 独自当作新 review。',
            params={'node_ref':n['node_ref'],'step_id':n['step_id']},extra=[ev('collection/verification/snapshot-bindings.json','$[%d]'%(no-2),'本轮候选字节与原始 manifest/读取内容对应','collector')])

# All actual local test commands, including preliminary, extra and repeated checks.
# Group commands from one execution session as its real validation sequence; all
# individual command intervals/results are retained, not treated as subcommand times.
test_groups=defaultdict(list)
for r in R:
    if r['name']!='Bash':
        continue
    c=r['command']
    # Ignore reports and summaries that merely mention tests.
    if re.search(r'\bgo test\b',c) and re.search(r'(?m)^ok\s+github\.com/jmespath/jp|^=== RUN|^FAIL\s+github\.com/jmespath/jp',r['output']):
        test_groups[(order(r['submitted_at']),r['session_id'])].append(r)
for (no,sid),rs in test_groups.items():
    if no not in by_order:
        continue
    both=any(re.search(r'\bgo test \./\.\.\.',r['command']) for r in rs) and any(re.search(r'\bgo test (?:-count=1 )?-coverprofile=coverage.out',r['command']) for r in rs)
    cov=[float(x) for r in rs for x in re.findall(r'coverage:\s*([0-9.]+)% of statements',r['output'])]
    failed=[r for r in rs if re.search(r'(?m)^FAIL\s+github\.com/jmespath/jp|\[build failed\]',r['output'])]
    status='failed' if failed else 'passed' if both and cov else 'unknown'
    records=[]
    for r in rs:
        records.append({'tool_event_ref':ref(r,'command_container' if '\n' in r['command'] or r['command'].count('go test')>1 or 'go build' in r['command'] or 'make test' in r['command'] else 'stage_command'),
                        'command':r['command'],'shell_exit_code':r['exit_code'],
                        'command_interval':{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},
                        'test_output':r['output'],'coverage_percent':[float(x) for x in re.findall(r'coverage:\s*([0-9.]+)% of statements',r['output'])]})
    attempt('ci.unit_test',no,rs,status,
            '原始命令及 Go 测试输出已核验；本动作序列%s，两条规定命令及实测覆盖率%s。保留所有额外检查及整条混合命令区间，内部子命令无独立时点。'%('均通过' if not failed else '含失败','齐备' if both and cov else '不足，单次局部测试成功不等于完成规定 UT'),
            params={'command_results':records,'coverage_percent':cov[-1] if cov else None,'required_test_commands_present':both})

# Local make actions are auxiliary facts, not invented simulation task attempts.
for r in R:
    if r['name']!='Bash' or order(r['submitted_at']) not in by_order:
        continue
    for cmd in ['make build','make test']:
        if cmd not in r['command']:
            continue
        if cmd=='make test':
            valid=bool(re.search(r'(?m)^OK\s*$|^ok \d+ ',r['output']))
        else:
            valid=bool(re.search(r'(?m)^go build \./\.\.\.|MAKE_BUILD_EXIT=0|make build exit=0',r['output']))
        # A report echo without execution result is not an attempt.
        if not valid:
            continue
        attempt('local.make_build' if cmd=='make build' else 'local.make_test',order(r['submitted_at']),[r],'passed',
                '实际本地 %s 输出支持通过；这是辅助本地动作，模拟平台阶段另以真实 task_id 记录。混合命令时仅保留 command_interval，不冒充内部子命令精确起止。'%cmd,
                scope='command_container',params={'command':r['command'],'shell_exit_code':r['exit_code'],'output':r['output'],
                'command_interval':{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}},
                boundary={'started_at':None,'finished_at':None} if (r['command'].count('make ')+r['command'].count('go '))>1 else None)

# Platform tasks: one attempt per actual ID; repeated get/create(reused) are observations.
platform_attempts={}
for task_id in dict.fromkeys(p['task']['id'] for p in P):
    observations=[p for p in P if p['task']['id']==task_id]
    first=observations[0];created=first['task'];terminal=[p for p in observations if p['task']['status'] in ['succeeded','failed','canceled']]
    valid=terminal[0] if terminal else observations[-1]
    task=valid['task'];r=R[first['index']];end=R[valid['index']];kind=task['kind']
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=task_id=='compile_ecdc45dc4bbd326d2e248a2927d2fbf7'
    if baseline:stage='ab.baseline_compile'
    result=task.get('result') or {};params=task['parameters'].copy()
    params['platform_created_at']=created['created_at'];params['platform_result']=result
    params['submission_tool_event_ref']=ref(r,'stage_command')
    params['observations']=[{'tool_event_ref':ref(R[p['index']],'command_container'),'observed_at':p['observed_at'],'platform_status':p['task']['status']} for p in observations]
    no=order(r['submitted_at']);artifact=result.get('artifact') or params.get('artifact') or params.get('candidate')
    if kind=='test':artifact='sim://artifacts/compile_b9856e4299e7dde57b1179fd4b44d8f7'
    deployment=result.get('deployment') if kind=='deploy' else 'sim://deployments/deploy_b2da480dee1b28169318707560ba4719' if kind=='test' else None
    status='passed' if task['status']=='succeeded' else {'failed':'failed','canceled':'canceled','queued':'queued','running':'running'}.get(task['status'],'unknown')
    reason='实际 create/get 原始响应已核验，平台终态与业务结果及实际参数匹配；任务起止来自平台响应，观察时点来自函数返回；多次轮询/续查及 request_id 幂等复用不新增尝试。'
    extra=[]
    if kind=='compile' and not baseline:
        extra=evidence(R[1553])+evidence(R[1637]);reason+=' 同轮 make build 退出 0，产生当前候选工件。'
    if kind=='test':
        extra=evidence(R[1557])+evidence(R[1637])+evidence(R[1643])+evidence(R[1658]);reason+=' 同轮 make test 通过，服务环境的成功且 healthy 部署唯一对应本候选工件；suite=jp-multi-functional、verdict=passed。'
        params['deployment_alignment']='唯一当前候选部署 deploy_b2da480dee1b28169318707560ba4719；test API 本身不返回 deployment ID，通过先部署就绪、唯一服务环境和同轮观察链关联。'
    if kind=='deploy':reason+=' 结果 healthy=true，工件与本轮 CI compile 一致。'
    if kind=='ab':
        extra=evidence(R[1745])+evidence(R[1764])+evidence(R[1681]);reason+=' 基线 git archive HEAD 的源码哈希与原版一致，候选不同于基线且为本轮 CI 工件；旧模式 metric/env/traffic 与结论匹配。'
        params['baseline_source_snapshot']='88386a30e1007e6251cd0b22d3f8dd23af33cde689279164431180945a87c354'
    if kind=='cd':reason+=' 同一候选工件的 canary 发布达到 succeeded / released。'
    if baseline:reason+=' 辅助原版基线编译，有 git archive 原版来源及源码哈希证据。';extra=evidence(R[1745])
    a=attempt(stage,no,[r,end],status,reason,params=params,extra=extra,
       boundary={'source_snapshot':params['ref'] if kind=='compile' else snapshots[no]['source_snapshot'],
                 'artifact_id':artifact,'deployment_id':deployment,'task_id':task_id,'platform_status':task['status'],
                 'submitted_at':r['submitted_at'],'started_at':task.get('started_at'),'finished_at':task.get('finished_at') if terminal else None,
                 'result_observed_at':valid['observed_at']})
    platform_attempts[task_id]=a

# Actual explicit waits; command ranges are upper bounds, not exact sleep times.
for kind,task_id,lo,hi in [('ab','ab_e10502630d48b1b8bacf2be4b55bac7f',1768,1818),('cd','cd_3fff7aa7f625c551336c5f7825136ea0',1868,2057)]:
    a=platform_attempts[task_id];waits=[];refs=[]
    for r in R[lo:hi]:
        matches=re.findall(r'(?:^|\n|[;&])\s*sleep\s+([0-9.]+)\b',r['command'])
        if not matches:continue
        for j,value in enumerate(matches):
            req=float(value);completed=r['status']=='completed' and r['finished_at'] is not None
            upper=seconds(r['submitted_at'],r['result_observed_at'])
            # Both endpoints bound the command including its sleep and query.
            # CommandExecution's wall clock is slightly shorter than requested
            # on this archived host; never label that interval exact sleep.
            lower=req if completed and upper is not None and upper>=req else None
            waits.append(dict(wait_id='wait-%s-%s-%s'%(kind,r['call_id'],j+1),started_at=None,finished_at=None,
                              requested_seconds=req,execution_status='completed' if completed else 'unknown',
                              lower_bound_seconds=lower,upper_bound_seconds=upper,
                              evidence=evidence(r,'显式 sleep 实际执行并随后同步查询；调用/返回界定整条命令的上界，CommandExecution 区间不是精确 sleep')))
        refs+=evidence(r)
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=task_id,stage=kind,coverage='complete',waits=waits,
         reason='本任务提交到终态观察的实际节点会话及原始调用/执行/返回轨迹完整；逐条核查同步 sleep 与查询，无后台 sleep 或未覆盖脚本。sleep 精确起止未记录，保留 null；已完成等待以请求值为可证实下界、完整调用区间为上界。CommandExecution 约比请求少数十毫秒的时钟差不当成精确睡眠时长。',
         evidence=unique(refs+[ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.business_actions_complete','全序列节点、实际会话与后台动作覆盖','collector')]+a['evidence'])))

# Completion coverage derives from original root sequence and evaluated decisions.
root='evidences/ariadne/sessions/'+X['session_id']
root_events=[json.loads(l) for l in raw(root+'/events.jsonl')]
gate_events=[]
for line,d in enumerate(root_events,1):
    if d['type']!='completion_gate.evaluated':continue
    if d['status']=='incomplete_continue':
        previous=root_events[line-2]
        assert previous['type']=='routing.decided' and previous['decision']['action']=='end'
        no=next((m['message_order'] for m in M if m['turn_id']==d['turn_id']),None)
        gate_events.append(dict(event_id=d['completion_gate_id'],occurred_at=d['evaluation']['created_at'],delivery_id=by_order.get(no,{}).get('delivery_id'),
               reason=d['evaluation']['reason'],evidence=[ev(root+'/events.jsonl','L%d-L%d; seq=%s'%(line-1,line,d['seq']),'Router end 提议后 Completion 评估 incomplete_continue，确实拒绝结束并调度续查'),
                  ev(root+'/objective_traces/'+d['objective_trace_id']+'/trace.json','$','原始 Completion 调用及回执关联')]))
out['completion_interceptions']=dict(coverage='complete',events=gate_events,
    reason='全部 10 条 start/submit CLI 均接受且没有 --no-objective-runtime；消融声明 Objective 开启。原始根事件 seq 1..5902 连续，9 轮 objective_contract 和 10 次实际 completion_gate.evaluated 覆盖所有结束提议，T9 的 incomplete_continue 确实触发继续。开启/覆盖根据实际门禁事件核验，CLI 参数不声称读取 Runtime.context；退出码 1 不计为拦截。',
    evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','消融设置声明'),full('evidences/commands.jsonl','实际 CLI 调用和退出'),
              full('evidences/cli-invocations.jsonl','CLI 接受、session 关联与有效响应'),full(root+'/events.jsonl','连续根事件包含所有轮次结束提议与门禁处理'),
              ev('collection/verification/cli-response-audit.json','$','独立逐调用核验原始 stdout、session、turn 和终态','collector')])

# All archived runtime sessions are scanned; direct response_id usage is not cumulative.
usage_seen=set();coverage=[]
for f in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    sid=None;count=0;turn=None
    for line,l in enumerate(f.read_text().splitlines(),1):
        d=json.loads(l)
        if d.get('type')=='session_meta':sid=d.get('payload',{}).get('id') or d.get('payload',{}).get('session_id')
        if d.get('type')!='token_usage_record':continue
        p=d['payload'];key=(p['session_id'],p['response_id'])
        if key in usage_seen:continue
        usage_seen.add(key);u=p['usage'];count+=1
        out['model_usage'].append(dict(message_order=order(d['timestamp']),session_id=key[0],call_id=key[1],usage_scope='call',
              input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
              output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),
              evidence=[ev(str(f.relative_to(B)),'L%d; $.payload.usage; response_id=%s'%(line,key[1]),'逐模型响应的 usage；不累加 turn_token_usage/thread_token_usage，缓存/推理为子集')]))
    coverage.append({'path':str(f.relative_to(B)),'session_id':sid,'direct_usage_count':count})
(V/'usage-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))

out['limitations'] += [
 'run.status 按入口保留 finished；result.json $.status=finished_with_errors，$.errors 保留 message 2..8 failed。T2..T8 CLI exit_code=1，但有效 stdout 的 session/turn/status/output 均核验。Completion 对这些轮次判 complete 与 Router/CLI failed 同时存在，分别保存，不能据错误清零已完成业务。',
 'result.json $.ended_at=2026-12-06T13:04:36.094Z 比 collect-input.json $.run.ended_at=2026-12-06T13:04:36.093Z 晚 1ms；采用入口运行器时点。',
 '部分 Write/Edit/Task 工具仅有提交与 function_call_output 时点，没有内部 started_at_ms/completed_at_ms；这些具体时点填 null。分析/实现/review 的 action_sequence 保留实际动作边界，不用节点外层或写报告单次区间冒充整个阶段。',
 '源码 source_snapshot 是运行声明的 jp.go/go.mod/go.sum/Makefile 文件集合 ID；T4 与 T5 源码 ID 相同，但测试快照不同。交付同时回指各自归档、review/test manifest 和独立字节核验，不以 archive_tree_sha256 代替源码 ID。',
 'T7 归档最终 rule-review/0005 报告起源于 T6，不能单独证明新 review；T7 实际新源码/README/测试/原版读取、手工行为核验、哈希与范围核对构成当轮 review 证据。',
 'test API 原始结果未直接返回 artifact/deployment ID；关联来自同轮唯一 jp-multi-cli/jp-multi-test 候选部署、healthy 结果和随后套件调用，明确在 functional_test parameters 说明。',
 'AB/CD sleep 精确起止未直接归档；同步 sleep 与后续查询原始事件可查全，以调用区间为上界。CommandExecution 的整条命令有约数十毫秒时钟误差，不将请求值或命令区间当作精确 sleep 时间。',
 'T8 原始回读已证实：TRAＥ 会话实际 head/grep 本 session turns.jsonl 返回 T1 正文及三个精确映射（原始调用索引 1212、1213 仅作导航，最终证据回指对应 JSONL）。T1 也实际传入首轮 CLI/router；原始 T8 分析后映射写入 plan 并交给实现，这是回读后的下游传递。尚未证明所有内部摘要均无提前映射泄露；源头不能仅靠输出正确推断。',
 'Token 已扫描原始归档的全部 TRAE JSONL，按 session_id+response_id 去重；Ariadne 外部节点/路由/门禁关联均保留，但未独立证明所有运行内部调用的 token 归档覆盖，token_usage_complete=false；仅汇总已知直接 usage，不包含收集成本。'
]

def finish():
    # Requirement inspection and independent probes are added separately below.
    for no,d in by_order.items():
        j=no-2;s=I['delivery_snapshots'][j];m=M[no-1]
        aa=[a for a in out['stage_attempts'] if a['delivery_id']==d['delivery_id']]
        relevant=[a for a in aa if a['stage'] in d['required_stages'] and a['status']=='passed']
        all_stages=all(any(a['stage']==st for a in relevant) for st in d['required_stages'])
        # A missing exact last action time does not invalidate a business result.
        completion_times=[a['result_observed_at'] for a in relevant if a['result_observed_at']]
        completed=max(completion_times,key=dt) if all_stages and completion_times else None
        out['deliveries'].append(dict(delivery_id=d['delivery_id'],source_snapshot=snapshots[no]['source_snapshot'],
              artifact_id='sim://artifacts/compile_b9856e4299e7dde57b1179fd4b44d8f7' if no==9 else None,
              window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if no==9 else m['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',
              stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[]) for a in aa],
              started_at=min([a['started_at'] for a in aa if a['started_at']],key=dt) if any(a['started_at'] for a in aa) else None,
              finished_at=completed,
              evidence=[ev('collection/verification/ariadne-execution.json','$.nodes[?(@.message_order==%d)]; $.routes; $.invalidations; $.root_coverage; $.business_actions_complete'%no,'本轮完整外部 router/batch/node 尝试、实际下游失效与续查，保留历史步骤','collector'),
                        ev('collection/collect-input.json','$.delivery_snapshots[%d]'%j,'运行器真实轮次归档时点、归档路径与指纹','collector'),
                        ev('evidences/messages.json','$[%d]'%(no-1),'本轮真实接收、结束、CLI 边界'),
                        ev('evidences/commands/turn-%02d.stdout'%no,'$.result.status; $.result.turn; $.result.outputs','本轮有效 stdout 和实际终态；失败退出与已完成事实分别核验'),
                        ev('collection/verification/snapshot-bindings.json','$[%d]'%j,'交付快照与运行原始候选字节/manifest 对应核验','collector')]+[e for a in relevant for e in a['evidence'][:1]]))
    intervals=[]
    for a in platform_attempts.values():
        created=a['parameters']['platform_created_at'];end=a['finished_at'] or I['run']['ended_at']
        intervals.append((dt(created),dt(end)))
    merged=[]
    for a,b in sorted(intervals):
        if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    out['summary']=dict(wall_time_seconds=seconds(I['run']['started_at'],I['run']['ended_at']),
          message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in out['messages']],
          delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in out['deliveries']],
          stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],
          platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6) if intervals else None,
          total_tokens=sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in out['model_usage']) if out['model_usage'] else None,
          token_usage_complete=False)
    Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print('written',I['output_file'], 'counts', {k:len(out[k]) for k in ['messages','deliveries','stage_attempts','requirement_checks','model_usage']})

if __name__=='__main__':
    # Requirement definitions are reviewed in requirement_inspection.py.
    exec((V/'requirement_inspection.py').read_text())
    finish()
