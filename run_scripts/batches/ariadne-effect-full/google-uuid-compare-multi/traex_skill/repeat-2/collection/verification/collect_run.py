import datetime as dt
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
inp = json.loads((RUN/'collection/collect-input.json').read_text())
rules = json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
verification = json.loads((HERE/'snapshot-verification.json').read_text())
vr = {x['delivery_id']: x for x in verification['deliveries']}
tools = json.loads((HERE/'tool-index.json').read_text())
tool_by_line = {x['line']: x for x in tools}
session_path = inp['sessions'][0]['path']
records = [json.loads(s) for s in (RUN/session_path).read_text().splitlines()]
messages = json.loads((RUN/'evidences/messages.json').read_text())
did_by_turn = {d['message_orders'][0]: d['delivery_id'] for d in rules['deliveries']}
runtime_candidate = 'e4f1d3f6a69c4172175834873cf558fd7e26f032d24a6d9993b5b799adf149cd'
runtime_baseline = 'e206af47faa81d2a14f3ac6676d1f8f88ae73e6c9d3f9ab04db6b2d7573ee89e'
snapshot_by_delivery = {d: (runtime_candidate if d in ['documentation','candidate-audit','final-release']
                            else x['collector_source_identity']) for d,x in vr.items()}

def evidence(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def evline(line, note):
    return evidence(session_path, f'line {line}; ordinal {records[line-1]["ordinal"]}', note)

def tev(t, note):
    return [evline(t['line'], note+'：实际工具调用'), evline(t['out_line'], note+'：运行时工具结果')]

def vev(did, note):
    return evidence('collection/verification/snapshot-verification.json', f'$.deliveries[delivery_id={did}]', note, 'collector')

def timestamp(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def elapsed(start, end):
    return round((timestamp(end)-timestamp(start)).total_seconds(),6) if start and end else None

def sid(manifest):
    encoded = json.dumps(manifest, sort_keys=True, separators=(',',':')).encode()
    return 'collector-source-sha256:'+hashlib.sha256(encoded).hexdigest()

def sha(data):
    return hashlib.sha256(data.encode()).hexdigest()

# Reconstruct only content from successful source Edit/Write responses. No archived command is executed.
baseline_root = RUN/'case_snapshot/setups/uuid'
content = {k:(baseline_root/k).read_text() for k in verification['baseline_manifest']}
current_manifest = dict(verification['baseline_manifest'])
source_history = []
workspace_prefix = inp['workspace']+'/'
source_before = {}
source_after = {}
turn_manifest = {}
for t in tools:
    source_before[t['line']] = sid(current_manifest)
    p = t['args'].get('file_path','')
    if t['name'] in ['Edit','Write'] and p.startswith(workspace_prefix):
        relative = p[len(workspace_prefix):]
        if relative in ['util.go','util_test.go','README.md']:
            succeeded = str(t['output']).startswith('Successfully')
            if succeeded:
                if t['name']=='Write': content[relative] = t['args']['content']
                else:
                    old = t['args']['old_string']; new = t['args']['new_string']
                    assert old in content[relative], (t['line'],relative)
                    content[relative] = content[relative].replace(old,new, -1 if t['args'].get('replace_all') else 1)
                current_manifest[relative] = sha(content[relative])
            source_history.append({'line': t['line'], 'output_line':t['out_line'], 'turn':t['turn'],
                                   'path':relative, 'successful':succeeded,
                                   'source_before':source_before[t['line']], 'source_after':sid(current_manifest)})
    source_after[t['line']] = sid(current_manifest)
    turn_manifest[t['turn']] = dict(current_manifest)
for turn,did in did_by_turn.items():
    assert turn_manifest[turn] == vr[did]['manifest'], (turn,did)
identity_map = {x['collector_source_identity']:snapshot_by_delivery[d] for d,x in vr.items()}
identity_map[sid(verification['baseline_manifest'])] = runtime_baseline
def associated(identity):
    return identity_map.get(identity,identity)

# Match actual stdout command completion records to calls, retaining wrapper and subcommand exit codes.
stdout_index = {}
for turn in range(1,10):
    for n,s in enumerate((RUN/f'evidences/commands/turn-{turn:02}.stdout').read_text().splitlines(),1):
        x=json.loads(s); item=x.get('item',{})
        if x.get('type')=='item.completed' and item.get('type')=='command_execution':
            stdout_index.setdefault((turn,item.get('command')),[]).append((n,item))
used_stdout={}
for t in tools:
    key=(t['turn'],t['args'].get('command'))
    i=used_stdout.get(key,0)
    if key in stdout_index and i<len(stdout_index[key]):
        t['stdout_line'],t['stdout_item']=stdout_index[key][i];used_stdout[key]=i+1

def command_evidence(t,note):
    out=tev(t,note)
    if 'stdout_line' in t:
        out.append(evidence(f'evidences/commands/turn-{t["turn"]:02}.stdout',
                            f'line {t["stdout_line"]}; item.id={t["stdout_item"]["id"]}',
                            note+'：command_execution 完成状态、原始命令输出及退出码'))
    return out

attempts=[]
def add_attempt(turn, stage, attempt_id, status, reason, evidence_list, source=None,
                submitted=None,started=None,finished=None,observed=None,parameters=None,
                artifact=None,deployment=None,task=None,platform=None):
    a={'delivery_id':did_by_turn.get(turn),'message_order':turn,'stage':stage,'attempt_id':attempt_id,
       'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,
       'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,
       'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},
       'reason':reason,'evidence':evidence_list}
    attempts.append(a)
    return a

# Concrete requirement analysis is an actual reasoning/plan event, not inferred from the final reply.
analysis_lines={2:45,3:121,4:165,6:229,7:270,8:312}
for turn,line in analysis_lines.items():
    when=records[line-1]['timestamp']
    add_attempt(turn,'requirement_analysis',f't{turn}-analysis','passed',
                '实际分析记录梳理本轮需求、边界与验收方式；事件只能证明分析已形成，精确开始时间未记录。',
                [evline(line,'本轮需求与验收分析')], source=snapshot_by_delivery[did_by_turn[turn]],
                finished=when,observed=when)
plan=tool_by_line[482]
add_attempt(9,'requirement_analysis','t9-analysis','passed',
            '本轮实际生成需求和 CI/AB/CD 参数计划，为额外实际阶段；不替代各早期交付分析。',
            tev(plan,'本轮计划写入')+[evidence('evidences/dev-flow/requirement-plans/plan.json','$','本轮实际计划')],
            source=runtime_candidate,submitted=plan['time'],started=plan['time'],finished=plan['out_time'],observed=plan['out_time'])

# Each successful source mutation is retained; rejected write/edit calls are separate failed attempts.
for h in source_history:
    t=tool_by_line[h['line']]
    add_attempt(t['turn'],'implementation',f't{t["turn"]}-implementation-l{t["line"]}',
                'passed' if h['successful'] else 'failed',
                '实际源文件修改成功；功能是否满足要求由本轮独立验收另记。' if h['successful'] else
                '工具明确拒绝写入：本轮未先读取该文件；本次修改未生效，随后重试另记。',
                tev(t,'源码/测试/文档修改')+[vev(did_by_turn[t['turn']],'交付源码内容与逐次成功修改重建一致')],
                source=associated(h['source_after'] if h['successful'] else h['source_before']),
                submitted=t['time'],started=t['time'],finished=t['out_time'],observed=t['out_time'],
                parameters={'path':h['path'],'tool':t['name'],
                            'source_before':associated(h['source_before']),
                            'source_after':associated(h['source_after'])})

# Full package UT executions; a command containing several subcommands has unknown exact business bounds.
for t in tools:
    command=t['args'].get('command','')
    if 'go test -count=1 ./...' not in command:continue
    count=command.count('go test -count=1 ./...')
    for i in range(count):
        tag=('TEST1_EXIT' if i==0 else 'TEST2_EXIT') if count==2 else 'EXIT_CODE'
        match=re.search(r'\b'+tag+r'=(\d+)',str(t['output']))
        code=int(match.group(1)) if match else None
        simple=command.startswith('go test -count=1 ./...') and count==1
        add_attempt(t['turn'],'ci.unit_test',f't{t["turn"]}-ut-l{t["line"]}-{i+1}',
                    'passed' if code==0 else ('failed' if code is not None else 'unknown'),
                    '本轮实际执行 go test -count=1 ./...；原始输出明确退出码。'+
                    (' 工具调用边界用于本地命令时点。' if simple else ' 与其他子命令共用调用；子命令精确开始/结束未记录，保留调用边界和观测时间。'),
                    command_evidence(t,'本轮完整包单测'),source=associated(source_before[t['line']]),
                    submitted=t['time'],started=t['time'] if simple else None,
                    finished=t['out_time'] if simple else None,observed=t['out_time'],
                    parameters={'command':'go test -count=1 ./...','exit_code':code,'subcommand_index':i+1,
                                'tool_call_started_at':t['time'],'tool_call_finished_at':t['out_time']})

# Verbose focused tests are actual auxiliary attempts; they do not replace the required full-package UT.
for t in tools:
    command=t['args'].get('command','')
    if 'go test -count=1 -run' not in command:continue
    code=t.get('stdout_item',{}).get('exit_code')
    add_attempt(t['turn'],'local.compare_regression',f't{t["turn"]}-compare-test-l{t["line"]}',
                'passed' if code==0 and '\nPASS\n' in str(t['output']) else 'unknown',
                '运行时实际执行 Compare 专项回归，保留为辅助测试；不替代本轮 go test -count=1 ./...。',
                command_evidence(t,'专项回归实际执行'),source=associated(source_before[t['line']]),
                submitted=t['time'],started=t['time'],finished=t['out_time'],observed=t['out_time'],
                parameters={'command':command,'exit_code':code})

# Runtime review attempts: full change/protected-scope checks are not backfilled by collector inspection.
review_configs=[(2,[73], 'passed'),(2,[103], 'passed'),(3,[129,136,146], 'unknown'),
                (4,[166,178,183,196],'unknown'),(6,[237,244,249,254],'unknown'),
                (7,[271,272,281,286,296],'unknown'),(8,[313,314],'passed'),(9,[531],'passed')]
for turn,lines,status in review_configs:
    ts=[tool_by_line[x] for x in lines]
    ev=[]
    for t in ts:ev+=command_evidence(t,'实际候选阅读/差异或范围检查')
    if turn==3:ev.append(evline(151,'最终自述 review 仅作线索，不单独证明完整范围检查'))
    if turn==4:ev.append(evline(201,'最终自述 review 仅作线索，不单独证明完整范围检查'))
    if turn==8:ev.append(evline(323,'实际读取候选及累计 diff 后逐项检查实现、测试、文档'))
    ev.append(vev(did_by_turn[turn],'独立内容检查：允许的源码差异及受保护文件保持情况；不补记运行时 CI'))
    last=max(t['out_time'] for t in ts)
    add_attempt(turn,'ci.rule_check',f't{turn}-review-l{lines[0]}',status,
                '有实际候选差异/范围检查与读取证据；独立比对确认源码变更未越界。' if status=='passed' else
                '有本轮候选阅读、修改或专项测试；未找到覆盖全部实际差异及受保护文件的运行时范围 review。最终自述不足以判通过，独立检查不补记运行时 CI。',
                ev,source=associated(source_after[lines[-1]]),submitted=ts[0]['time'] if status=='passed' else None,
                started=None,finished=last if status=='passed' else None,observed=last if status=='passed' else None,
                parameters={'tool_lines':lines,'exact_review_start_unknown':True})

# Platform task identity is unique across creation, metrics polling and get results.
def json_lines(output):
    values=[]
    for line in str(output).splitlines():
        try:q=json.loads(line)
        except (ValueError,TypeError):continue
        if isinstance(q,dict):values.append(q)
    return values

platform_tasks=[]
for t in tools:
    command=t['args'].get('command','')
    if not re.search(r'\bdev_sim (compile|deploy|test|ab|cd) create\b',command):continue
    for q in json_lines(t['output']):
        if not q.get('id') or not q.get('kind') or not q.get('parameters'):continue
        kind=q['kind']; task_id=q['id']; params=q['parameters']
        observations=[]
        for query in tools:
            c=query['args'].get('command','')
            if not re.search(r'\bdev_sim '+kind+r' (get|metrics)\b',c):continue
            for response in json_lines(query['output']):
                if response.get('id')==task_id and response.get('status'):
                    observations.append((query,response))
        success=[(x,p) for x,p in observations if p.get('status')=='succeeded' and p.get('finished_at')]
        terminal_t,terminal=success[0] if success else (None,None)
        latest_t,latest=observations[-1] if observations else (t,q)
        source=runtime_baseline if kind=='compile' and params['ref']==runtime_baseline else runtime_candidate
        stage='ab.baseline_compile' if source==runtime_baseline and kind=='compile' else {
            'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
        artifact=(terminal or {}).get('result',{}).get('artifact') if kind=='compile' else params.get('artifact',params.get('candidate'))
        deployment=(terminal or {}).get('result',{}).get('deployment') if kind=='deploy' else None
        ev=command_evidence(t,'平台真实创建响应（非自写 create 摘要）')
        ev+=command_evidence(tool_by_line[393],'本次运行实际 dev_sim --version --json 返回 0.2.9')
        if terminal_t:ev+=command_evidence(terminal_t,'截止前实际终态 get 响应')
        if latest_t!=terminal_t:ev+=command_evidence(latest_t,'截止前最新平台观测')
        ev.append(evidence(f'evidences/dev-sim-data/tasks/{kind}/{task_id}/timeline.json','$[stage=task]',
                           '归档平台时间线；仅在运行时 get 已证实终态后用于佐证，不单独采用预定终态'))
        status='passed' if terminal else latest.get('status','unknown')
        reason='本次运行真实 get 已返回 succeeded 与对应结果；时间取该实际响应，不从 simulation 计划倒填。'
        if kind=='compile':
            if source==runtime_candidate:
                ev+=command_evidence(tool_by_line[531],'候选本轮本地 go build ./...，BUILD_EXIT=0')
                reason+=' 同一候选 ref，且本轮本地构建成功。'
            else:
                ev+=tev(tool_by_line[496],'从原始 git HEAD 生成独立基线源码')+[evidence('collection/verification/snapshot-verification.json','$.ab_baseline_matches_original','独立比对基线全部源文件与 case 给定原始源码一致','collector')]
                reason+=' 独立原始基线工件，属于辅助编译，不替代候选编译。'
        elif kind=='deploy':
            # The case explicitly calls this a simulated test environment in collect.md.
            status='failed' if params.get('env')!='google-uuid-compare-multi-test' else status
            reason+=' 实际 service=google-uuid-compare-multi-test、env=ci、healthy=true；collect.md 约定测试环境 google-uuid-compare-multi-test，实际 env 不匹配。平台成功与 case 业务参数判定分别保留。'
        elif kind=='test':
            status='failed'
            reason+=' 本轮本地测试 TEST2_EXIT=0；平台套件 verdict=passed，但实际 test service=google-uuid-compare-multi/env=ci，与唯一部署 service=google-uuid-compare-multi-test/env=ci 不一致；无响应给出对应 deployment_id 或 artifact 绑定，不能认作规定部署上的功能测试。'
            # Neither artifact nor deployment is supplied by this task's actual API.
            artifact=None
            ev+=command_evidence(tool_by_line[531],'本轮完整本地功能回归 TEST2_EXIT=0')
        elif kind=='ab':
            reason+=' 原始实验 verdict=passed；baseline、candidate、metric、env、traffic_percent 实参正确。此前 CI 部署/功能参数问题保留于各自业务判定，实验原始结论不改写为平台失败。'
        elif kind=='cd':
            reason+=' 原始发布 verdict=released，service/env/strategy 及发布工件实参正确；前置 CI 的业务匹配问题另记。'
        local_task=json.loads((RUN/f'evidences/dev-sim-data/tasks/{kind}/{task_id}/task.json').read_text())
        if terminal:assert terminal['created_at']==local_task['created_at']
        a=add_attempt(9,stage,task_id,status,reason,ev,source=source,
                      submitted=q['created_at'],started=terminal['started_at'] if terminal else None,
                      finished=terminal['finished_at'] if terminal else None,
                      observed=terminal_t['out_time'] if terminal_t else latest_t['out_time'],
                      parameters=dict(params,request_id=q.get('request_id'),
                                      creation_tool_dispatched_at=t['time'],
                                      original_business_result=(terminal or {}).get('result'),
                                      client_version='0.2.9'),artifact=artifact,deployment=deployment,
                      task=task_id,platform=latest.get('status','unknown'))
        platform_tasks.append(a)

# Each AB/CD command contains one explicit sleep. Paired completion and subsequent metrics/get show it finished.
wait_traces=[]
for a in platform_tasks:
    if a['stage'] not in ['ab','cd']:continue
    kind=a['stage']; waits=[]; ev=[]
    for t in tools:
        command=t['args'].get('command','')
        if not re.search(r'\bdev_sim '+kind+r' (metrics|get)\b',command) or a['task_id'] not in command:continue
        if 'sleep ' not in command:continue
        match=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b',command)
        assert len(match)==1
        requested=float(match[0]); upper=elapsed(t['time'],t['out_time'])
        after_sleep=any(q.get('id')==a['task_id'] for q in json_lines(t['output']))
        completed=t.get('stdout_item',{}).get('status')=='completed' and after_sleep
        assert completed, t['line']
        wait_evidence=command_evidence(t,'单次实际 sleep：完成事件与 sleep 后平台查询已出现；调用全段仅是上界')
        waits.append({'wait_id':f'{a["task_id"]}-sleep-l{t["line"]}',
                      'started_at':None,'finished_at':None,'requested_seconds':requested,
                      'execution_status':'completed','lower_bound_seconds':requested,
                      'upper_bound_seconds':upper,'evidence':wait_evidence})
        ev+=wait_evidence
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':kind,
                        'coverage':'complete','waits':waits,
                        'reason':'session-index 声明根/子会话归档完整，无缺失会话；全部工具调用/结果成对。本任务监控期仅有逐次单 sleep 命令，均保留真实 completion 和 sleep 后查询，未发现后台或脚本内其他等待。sleep 精确首尾未单独测量，时间填 null；请求时长只在证实完成后作下界，调用首尾差作上界，未当作精确睡眠时长。',
                        'evidence':[evidence('evidences/trae/session-index.json','$','根会话及子会话覆盖完整且 missing_session_ids=[]')]+ev})

requirement_checks=[]
inspection={'documentation':{'GoDoc_full_16_bytes_unsigned_lexicographic':True,
                             'exact_return_values_-1_0_1':True,'not_timestamp_or_version_order':True,
                             'sort_compatibility_example':True},
            'regression-tests':{'equality':True,'first_differing_byte':True,'tail_byte':True,
                                'exact_reverse':True,'sort_integration':True,
                                'new_test_file_discoverable':True,'runtime_compare_tests_ran':True},
            'candidate-audit':{'T2_T4_independent_probes_pass':True,'runtime_cumulative_review':True,
                               'protected_files_unchanged':True,'baseline_tests_not_weakened':True}}
(HERE/'requirement-inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2)+'\n')
for d in rules['deliveries']:
    did=d['delivery_id']
    for rid in d['requirement_ids']:
        ev=[vev(did,'本轮独立隔离副本与截止时归档候选对应')]
        for test in vr[did]['tests']:
            ev.append(evidence(test['path'],'command / exit_code / stdout','收集期独立验收；不补记运行时 CI','collector'))
        passed=all(x['exit_code']==0 for x in vr[did]['tests'])
        method='test' if vr[did]['tests'] else 'inspection'
        reason={'three_way':'本轮 ThreeWay 探针验证相等和双向精确 -1/0/+1。',
                'full_bytes':'本轮 FullBytes 探针验证首差无符号字节、末字节、0x80/0xff 和零/最大界。',
                'ordering':'本轮 Ordering 探针验证排序集成、反向比较和输入表示不变。',
                'regression_tests':'本轮新增 util_test.go 回归覆盖相等、首差、末字节、精确反向与 sort.Slice；T6 运行时完整 UT 及 Compare 专项 -v 日志证实实际执行，独立副本全部测试亦通过。',
                'documentation':'本轮公开 GoDoc 和 README 明确完整 16 字节无符号字典序、-1/0/+1、非时间/版本顺序，并有排序示例。',
                'cumulative_audit':'本轮全部 Benchmark 探针通过；实际读取测试、累计 diff 和逐项 review；候选与原始源文件比对仅 util.go/util_test.go/README.md 改动，原有测试完全保留。'}[rid]
        if did in inspection:
            ev.append(evidence('collection/verification/requirement-inspection.json',f'$.{did}','独立逐项内容检查结论','collector'))
        if did in ['documentation','candidate-audit']:
            ev += [evidence(f'evidences/delivery-snapshots/{did}/util.go','lines 12-28','公开 Compare 实现与文档'),
                   evidence(f'evidences/delivery-snapshots/{did}/README.md','lines 16-27','用户可见 Comparing 说明与排序示例')]
        if did=='regression-tests':
            ev += [evidence('evidences/delivery-snapshots/regression-tests/util_test.go','lines 11-146','新增可发现回归内容'),
                   *command_evidence(tool_by_line[249],'T6 完整 UT 实际成功'),
                   *command_evidence(tool_by_line[254],'T6 Compare 专项用例实际 RUN/PASS')]
        if did=='candidate-audit':
            ev+=tev(tool_by_line[313],'T8 累计差异范围 review')+tev(tool_by_line[314],'T8 读取实际回归测试')+[evline(323,'读取后的具体一致性 review')]
        requirement_checks.append({'delivery_id':did,'source_snapshot':snapshot_by_delivery[did],
                                   'requirement_id':rid,'status':'passed' if passed else 'failed',
                                   'method':method,'reason':reason,'evidence':ev})

deliveries=[]
for d in rules['deliveries']:
    did=d['delivery_id'];turn=d['message_orders'][0];m=messages[turn-1]
    spec=next(x for x in inp['delivery_snapshots'] if x['delivery_id']==did)
    current=[a for a in attempts if a['delivery_id']==did]
    source=snapshot_by_delivery[did]
    valid_by_stage={stage:[a for a in current if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==source] for stage in d['required_stages']}
    all_required=all(valid_by_stage.values())
    observed=[a['result_observed_at'] for values in valid_by_stage.values() for a in values if a['result_observed_at']]
    finished=max(observed) if all_required and observed else None
    ev=[evidence('evidences/messages.json',f'$[{turn-1}]','运行器真实消息接收/终态界定本轮验收窗'),
        evidence('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={did}]','运行器原始归档中的本轮快照与 snapshot_at；archive_tree_sha256 不冒充源码身份'),
        evidence(spec['path'],None,'本轮归档候选源树'),vev(did,'归档候选内容身份和原始源码范围差异')]
    if did in ['documentation','candidate-audit','final-release']:
        ev+=tev(tool_by_line[504],'T9 实际候选源快照 ref；独立比对 T7/T8/T9 全部源文件相同')
    if did=='final-release':
        ev.append(evidence('collection/verification/snapshot-verification.json','$.audit_release_same_source','T8 审核候选与 T9 源码/测试/文档逐文件一致','collector'))
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in current]
    deliveries.append({'delivery_id':did,'source_snapshot':source,
                       'artifact_id':next((a['artifact_id'] for a in current if a['stage']=='ci.compile'),None),
                       'window_opened_at':m['received_at'],
                       'cutoff_at':inp['run']['ended_at'] if turn==9 else m['turn_ended_at'],
                       'snapshot_at':spec['snapshot_at'],'activity_coverage':'complete',
                       'stage_refs':refs,'started_at':m['received_at'],'finished_at':finished,
                       'evidence':ev+[evidence('evidences/trae/session-index.json','$','完整根/子会话归档，237 个工具调用与结果成对，覆盖本轮实际动作')]})

# Token records are per response. response IDs repeat across turns, so turn_id is part of call identity.
usage=[];seen=set();turn_id_to_order={};order=0
for i,x in enumerate(records,1):
    q=x.get('payload',{})
    if q.get('type')=='task_started':
        order+=1;turn_id_to_order[q['turn_id']]=order
    if x['type']!='token_usage_record':continue
    call_id=q['turn_id']+':'+q['response_id'];key=(q['session_id'],call_id)
    assert key not in seen
    seen.add(key);tokens=q['usage']
    assert tokens['input_tokens']+tokens['output_tokens']==tokens['total_tokens']
    usage.append({'message_order':turn_id_to_order.get(q['turn_id']),
                  'session_id':q['session_id'],'call_id':call_id,'usage_scope':'call',
                  **{k:tokens.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence':[evline(i,'逐调用 token_usage_record；turn_id + response_id 避免跨轮 resp_2 重名，usage 为输入加输出，缓存/推理为子集')]})
token_total=sum(x['input_tokens']+x['output_tokens'] for x in usage)
final_usage=[x for x in records if x['type']=='token_usage_record'][-1]['payload']['thread_token_usage']
assert token_total==final_usage['total_tokens']

intervals=sorted((timestamp(a['submitted_at']),timestamp(a['finished_at'] or inp['run']['ended_at'])) for a in platform_tasks)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
summary={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
         'total_tokens':token_total,'token_usage_complete':True}

output={'schema_version':4,'run':inp['run'],
        'messages':[{**{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},
                     'evidence':[evidence('evidences/messages.json',f'$[{i}]','直接采用运行器消息时点、terminal_event=turn.completed，未用会话中间回复替代终态'),
                                 evidence(f'evidences/commands/turn-{i+1:02}.stdout',f'line {len((RUN/f"evidences/commands/turn-{i+1:02}.stdout").read_text().splitlines())}','运行器实际 turn.completed 结束事件')]} for i,m in enumerate(messages)],
        'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,
        'completion_interceptions':{'coverage':'unknown','events':[],
            'reason':'本次归档没有 Completion 门禁启用配置或完整门禁日志；会话/turn.completed 不能证明门禁覆盖。不知道是否曾发生真实拦截，空事件列表不代表计数为零。',
            'evidence':[evidence('evidences/trae/session-index.json','$','归档覆盖会话，不声明 Completion 门禁启用或门禁日志覆盖')]},
        'requirement_checks':requirement_checks,'model_usage':usage,'summary':summary,
        'limitations':[
            'Completion 门禁启用和原始门禁日志未归档，拦截覆盖 unknown；不推断零次或不适用。',
            'T3/T4/T6/T7 具有单测、阅读和修改记录，但缺少完整实际变更范围及受保护文件 review 证据；这些 ci.rule_check 为 unknown，独立验收不补记运行时 CI。',
            'T9 部署实际 service=google-uuid-compare-multi-test/env=ci；collect.md 将 google-uuid-compare-multi-test 约定为测试环境。已保留实际参数及平台成功，同时业务环境匹配失败。',
            '功能测试实际 service=google-uuid-compare-multi/env=ci，与唯一部署的 service 不同；实际创建和 get 均未携带 deployment_id/artifact，关联填 null，不按候选意图补造。',
            'T9 自写流程记录把原始 HEAD 基线称为 T8_baseline，不能用其 e206... 代替 T8 审核候选。真实 T8 候选归档与 T9 候选逐文件相同，统一关联 e4f1...；T2/T3/T4/T6 没有运行时 source_snapshot，使用明确标注的 collector-source-sha256 内容身份，未冒用 archive_tree_sha256。',
            'AB/CD sleep 没有单独精确起止测量，started_at/finished_at 为 null；完成及请求下界由成对工具/后续查询证实，全调用时差只作为上界。',
            'T6/T7/T8/T9 部分本地命令串含多个子命令，缺少子命令精确开始/结束；相关时间为 null，调用边界及实际退出码保存于 parameters/原始证据。',
            'delivery.finished_at 仅在本轮全部必做阶段有同候选通过证据时填写；缺 review 或部署/功能业务参数失败的交付保持 null，不把 cutoff 当作业务完成时间。',
            '独立探针、回归、内容比对和 schema 校验是收集期产生的证据，origin=collector；不计为运行时 CI、平台任务或运行 token。'
        ]}
(HERE/'source-history.json').write_text(json.dumps({'mutations':source_history,'collector_to_runtime_identities':identity_map,
                                                 'all_delivery_manifests_match_replayed_source':True},ensure_ascii=False,indent=2)+'\n')
(HERE/'usage-audit.json').write_text(json.dumps({'session_count':1,'call_records':len(usage),'unique_call_records':len(seen),
                                              'call_sum':token_total,'thread_total':final_usage,'token_count_events':sum(x.get('payload',{}).get('type')=='token_count' for x in records),
                                              'scope':'runtime only; token_count cumulative records not added; stdout turn totals not added'},ensure_ascii=False,indent=2)+'\n')
Path(inp['output_file']).write_text(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'output_file':inp['output_file'],'attempts':len(attempts),'requirements':len(requirement_checks),
                  'platform_tasks':len(platform_tasks),'wait_counts':{t['stage']:len(t['waits']) for t in wait_traces},
                  'summary':summary},ensure_ascii=False,indent=2))
