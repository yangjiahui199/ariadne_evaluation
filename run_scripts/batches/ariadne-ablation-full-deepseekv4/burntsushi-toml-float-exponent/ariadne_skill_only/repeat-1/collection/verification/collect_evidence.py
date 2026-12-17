import json
import re
from pathlib import Path
from datetime import datetime
import jsonschema

ROOT = Path('../..').resolve()
HERE = Path('.').resolve()
entry = json.loads((HERE.parent / 'collect-input.json').read_text())
records = json.loads((HERE.parent / 'tool-events.json').read_text())['records']
raw = json.loads((HERE / 'raw-linked-events.json').read_text())
observations = json.loads((HERE / 'platform-observations.json').read_text())
execution = json.loads((HERE / 'ariadne-execution.json').read_text())
score = json.loads((ROOT / 'case_snapshot/evaluation/scoring.json').read_text())
delivery_id = score['deliveries'][0]['delivery_id']
snapshot = 'f970a00cf08d98f0f25db8ab48fb2036cfdd41b919aaf3010effba130da5b4ef'
baseline = '20e635d22e0f086b73e73c6d57989ebd416121d802548eaa58b8608c52d2b38a'
artifact = 'sim://artifacts/compile_cebeaba9fe46ef64b844f9701b96e122'
deployment = 'sim://deployments/deploy_13bc15c18fec69bbfcddcf6caa569300'
session_path = 'evidences/ariadne/sessions/' + execution['session_id']

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def rev(i, fields=None):
    out = []
    for field, refs in records[i]['evidence'].items():
        if fields is not None and field not in fields:
            continue
        for ref in refs:
            e = ev(ref['path'], 'L' + str(ref['line']), field + '; call_id=' + records[i]['call_id'])
            if not any(v['path'] == e['path'] and v['locator'] == e['locator'] for v in out):
                out.append(e)
    return out

def output(i):
    e = records[i]['evidence']['result_observed_at'][0]
    return raw[e['path'] + ':' + str(e['line'])]['payload']['output']

def ref(i, scope='stage_command'):
    return {k: records[i][k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def node_context(i):
    r=records[i]
    matches=[n for n in execution['nodes'] if n['submitted_at'] <= r['submitted_at'] <= (n['result_available_at'] or n['runtime_finished_at'] or entry['run']['ended_at'])
             and any(a['session_id']==r['session_id'] for a in n['attempts'])]
    if not matches:
        return None, []
    n=max(matches,key=lambda n:n['submitted_at'])
    evidence=[e for a in n['attempts'] if a['session_id']==r['session_id'] for e in a['evidence']]
    return {'node_ref':n['node_ref'],'step_id':n['step_id'],'batch_id':n['batch_id'],
            'outer_interval_used_only_for_navigation':True}, evidence

attempts = []
def local(stage, indices, status, reason, precise=True, scope='stage_command', params=None):
    first, last = records[indices[0]], records[indices[-1]]
    if scope == 'command_container':
        precise = False
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage,
             attempt_id='local-' + stage.replace('.', '-') + '-' + first['call_id'],
             source_snapshot=snapshot, artifact_id=None, deployment_id=None, task_id=None,
             status=status, platform_status=None, submitted_at=first['submitted_at'],
             started_at=first['started_at'] if precise else None,
             finished_at=last['finished_at'] if precise else None,
             result_observed_at=last['result_observed_at'],
             parameters={'tool_event_ref': ref(indices[0], scope),
                         'action_refs': [ref(i, scope) for i in indices]},
             reason=reason, evidence=sum([rev(i) for i in indices], []))
    if params:
        a['parameters'].update(params)
    if scope == 'command_container':
        a['parameters']['command_interval'] = {
            'started_at': first['started_at'], 'finished_at': last['finished_at']}
        a['parameters']['command_intervals'] = [
            {'tool_event_ref': ref(i, 'command_container'),
             'submitted_at': records[i]['submitted_at'],
             'started_at': records[i]['started_at'],
             'finished_at': records[i]['finished_at'],
             'result_observed_at': records[i]['result_observed_at']}
            for i in indices]
        a['reason'] += ' 可核验的执行起止保留为 parameters.command_interval；它覆盖整个工具命令，不能作为业务阶段的精确起止，因此阶段 started_at/finished_at 为 null。'
    context, evidence=node_context(indices[0])
    if context:
        a['parameters']['ariadne_context']=context
        a['evidence']+=evidence
    attempts.append(a)
    return a

analysis = local('requirement_analysis', [2, 4, 5, 6, 7, 8, 9, 10, 11], 'passed',
    '实际阅读编码器与现有浮点/特殊值/往返测试，运行 FormatFloat 对比，梳理兼容性与实现验收；时间边界取这些内部动作，不取整个节点。',
    scope='action_sequence')
analysis['evidence'] += [ev(records[2]['evidence']['submitted_at'][0]['path'], 'L15; L57; L68; L87; L95',
    '原始需求、兼容约束、验收项与实现方案分析；与实际读取及实验交叉核验。')]
impl = local('implementation', [12, 13, 14, 15, 24], 'passed',
    '三次 Edit 修改浮点格式和 .0 条件，Write 新增五个回归测试；归档交付内容与实际写入完全一致。Edit/Write 没有独立执行起止事件，故精确 started_at/finished_at 为 null；提交及最后成功写入观察边界保留。',
    precise=False, scope='action_sequence', params={'action_interval': {
        'first_submitted_at': records[12]['submitted_at'], 'last_result_observed_at': records[24]['result_observed_at']}})
impl['evidence'] += [ce('scope-inspection.json', '$.changes', '交付实现相对本次初始源码的实际差异'),
                    ev('evidences/delivery-snapshots/' + delivery_id + '/encode.go', 'L288-L341', '实际交付中的浮点32/64指数输出及 .0 条件'),
                    ev('evidences/delivery-snapshots/' + delivery_id + '/encode_float_test.go', 'L1-L171', '实际交付的新增回归')]

unit = local('ci.unit_test', [27], 'passed', '候选实际执行 go test -count=1 ./...；完整包列表 ok，CommandExecution exit_code=0，未跳过测试。')
assert 'ok  ' in output(27) and records[27]['exit_code'] == 0
mixed = local('local.build_and_regression', [28], 'passed',
    '同一命令顺序执行 go build ./... 和规定功能回归；&& 链、build OK 与 ok 输出确认两者通过。起止是整条混合命令的区间，不是各内部子命令的精确起止。',
    scope='command_container', params={'command_interval': {k: records[28][k] for k in ['started_at','finished_at']},
    'subchecks': {'go build ./...': 'passed', "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .": 'passed'}})
assert 'build OK' in output(28) and 'ok  ' in output(28)
local('local.unit_test_subset', [29], 'passed', '实际执行新增 TestEncodeFloat 子集，所有命名回归通过；该子集不替代全量单测。')
rule = local('ci.rule_check', [30], 'passed',
    '实际 git status 与 encode.go diff 显示只改浮点输出并新增独立测试；固定初始源码与交付全部 801/802 文件比较确认仅两个允许变更，保护测试、解码器、依赖和构建定义未改。',
    scope='command_container')
rule['evidence'] += [ce('scope-inspection.json', '$', '全文件范围复核，独立验收不补记运行时动作'), ce('encode.diff', 'L1-L34', '浮点输出范围差异')]
local('ci.rule_check', [1680, 1681], 'passed', '恢复节点实际检查 git 状态和完整编码差异；候选与初始检查和交付一致。', scope='action_sequence')
for i in [1689, 1690, 1709, 1734]:
    local('review.evidence_lookup', [i], 'failed',
        '实际证据检索动作失败，保留原始输出与退出码；此工具错误不否定已有实现或平台成功。',
        scope='command_container',
        params={'exit_code': records[i]['exit_code'], 'command': records[i].get('command')})
final_rule = local('ci.rule_check', [1739, 1743], 'passed',
    'Completion 验证会话再次实际核验跟踪及未跟踪变更和编码 diff；仅 encode.go 与新独立测试改变；.trae/.dev_sim_data 为运行器产物。', scope='action_sequence')
final_rule['evidence'] += [ce('scope-inspection.json', '$.changes', '交付与固定初始源码的全范围核对')]
unit2 = local('ci.unit_test', [1754], 'passed',
    '运行期 Completion 会话实际重跑规定全量单测；虽然管道尾部 exit_code 不代表测试自身退出码，原始完整输出列出主包 ok 和所有其余包无测试文件，未见 FAIL，且先前无管道的对应候选全量单测已通过。',
    params={'pipeline_exit_code': 0, 'test_result_evidence': '完整包输出；同时引用早期非管道成功单测'})
unit2['evidence'] += rev(27)
local('local.build_and_regression', [1755], 'unknown',
    '运行期混合复验：回归输出 ok；go build 的输出为空且 BUILD_EXIT=0 取的是 tail 的退出码，不能单凭它证明构建。保留整体命令区间；本候选已有早期无管道本地构建成功证据。',
    scope='command_container', params={'command_interval': {k: records[1755][k] for k in ['started_at','finished_at']},
    'subchecks': {'go build ./...': 'unknown', 'required_functional_regression': 'passed'}})

platform = []
for create_i, stage in [(54,'ci.compile'),(84,'ci.deploy'),(119,'ci.functional_test'),(166,'ab.baseline_compile'),(211,'ab'),(382,'cd')]:
    created = next(o for o in observations if o['i'] == create_i and o['data'].get('request_id'))
    tid = created['data']['id']
    full = sorted([o for o in observations if o['data']['id'] == tid and o['data'].get('result') and o['data']['status'] == 'succeeded'], key=lambda o:o['observed_at'])
    assert full
    term = full[0]
    d = term['data']
    params = dict(d['parameters'])
    params.update(request_id=d['request_id'], platform_result=d['result'],
                  cli_submitted_at=records[create_i]['submitted_at'],
                  cli_result_observed_at=records[create_i]['result_observed_at'],
                  create_tool_event_ref=ref(create_i, 'command_container'),
                  terminal_tool_event_ref=ref(term['i']),
                  latest_observed_platform_status=max([o for o in observations if o['data']['id']==tid],key=lambda o:o['observed_at'])['data']['status'])
    context, node_evidence=node_context(create_i)
    if context: params['ariadne_context']=context
    ss = baseline if stage == 'ab.baseline_compile' else snapshot
    art = d['result'].get('artifact') if stage in ['ci.compile','ab.baseline_compile'] else artifact
    dep = deployment if stage in ['ci.deploy','ci.functional_test'] else None
    why = '运行期间创建及 get 完整终态返回确认真实平台成功，时间取 created_at/started_at/finished_at；观察时间取执行方 function_call_output，未使用预计时点。'
    evidence = rev(create_i) + rev(term['i']) + node_evidence
    if stage == 'ci.compile':
        why += '同候选的早期无管道 go build 已通过，并产出正确工件。'
        evidence += rev(28) + rev(49)
        params['local_build_attempt_id'] = mixed['attempt_id']
    elif stage == 'ci.deploy':
        assert d['result']['healthy'] is True
        why += '真实 deployment 标识与候选工件一致，healthy=true。'
    elif stage == 'ci.functional_test':
        assert d['result']['verdict'] == 'passed'
        why += '规定本地回归已通过；在同 service/env 唯一就绪部署后提交，窗口内无另一部署，虽测试返回不含 deployment ID，发起关联可证。'
        evidence += rev(28) + rev(118)
        params['deployment_binding'] = {'method':'same_service_env_unique_ready_deployment_at_submission', 'deployment_id':deployment}
        params['local_regression_attempt_id'] = mixed['attempt_id']
    elif stage == 'ab.baseline_compile':
        evidence += rev(0) + rev(56) + rev(57)
        why += '原始 git archive HEAD 与浮点定点原版输出证明独立未修改基线，另有实际基线快照与编译工件。'
    elif stage == 'ab':
        assert d['result']['verdict']=='passed'
        why += '独立原版基线工件及 CI 候选一致，metric/env/10% 实际参数正确，verdict=passed。'
    else:
        assert d['result']['verdict']=='released'
        why += '同候选工件、实际 service/env/canary 正确，4/4 阶段 succeeded，verdict=released。'
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=tid,
        source_snapshot=ss, artifact_id=art, deployment_id=dep, task_id=tid, status='passed', platform_status='succeeded',
        submitted_at=d['created_at'], started_at=d['started_at'], finished_at=d['finished_at'],
        result_observed_at=term['observed_at'], parameters=params, reason=why, evidence=evidence)
    attempts.append(a)
    platform.append(a)

wait_traces=[]
sleep_records=[(i,r) for i,r in enumerate(records) if re.fullmatch(r'sleep\s+\d+(?:\.\d+)?', r.get('command') or '')]
for a in platform:
    if a['stage'] not in ['ab','cd']:
        continue
    waits=[]
    for i,r in sleep_records:
        if not (a['submitted_at'] <= r['submitted_at'] <= a['result_observed_at']):
            continue
        duration=elapsed_wait=(datetime.fromisoformat(r['finished_at'].replace('Z','+00:00'))-datetime.fromisoformat(r['started_at'].replace('Z','+00:00'))).total_seconds() if r['started_at'] and r['finished_at'] else None
        # Background-shell interval bounds are not precise sleep intervals.
        evidence=rev(i)
        execution_status='interrupted' if r['status']=='failed' and r['finished_at'] else 'unknown'
        for end_ref in r['evidence'].get('finished_at',[]):
            end_payload=raw[end_ref['path']+':'+str(end_ref['line'])].get('payload',{})
            dur=end_payload.get('item',{}).get('duration')
            if dur and duration is not None:
                duration=max(duration,dur.get('secs',0)+dur.get('nanos',0)/1e9)
        if not r['finished_at']:
            start_ref=r['evidence']['started_at'][0]
            start_payload=raw[start_ref['path']+':'+str(start_ref['line'])]['payload']
            process_id=start_payload.get('item',{}).get('process_id')
            attachment=(ROOT/start_ref['path']).with_suffix('.artifacts')/'background-tasks'/('shell-'+str(process_id)+'.snapshot.json')
            if attachment.exists():
                background=json.loads(attachment.read_text())
                evidence.append(ev(attachment.relative_to(ROOT).as_posix(),'$.status; $.updated_at; $.exit_code',
                    '原始后台附件补充中断状态；updated_at 是运行时状态更新时间而非文件 mtime，只证明在此状态点已中断，不作为精确 sleep finished_at。'))
                if background['status']=='interrupted':
                    execution_status='interrupted'
                    if r['started_at'] and background.get('updated_at'):
                        duration=(datetime.fromisoformat(background['updated_at'].replace('Z','+00:00'))-datetime.fromisoformat(r['started_at'].replace('Z','+00:00'))).total_seconds()
        if evidence:
            evidence[0]['note'] += '; pure sleep requested 300s; command_interval=' + str((r['started_at'],r['finished_at'])) + '; background startup start used, terminal cleanup started_at may conflict; interval only upper bound, not exact sleep duration.'
        waits.append(dict(wait_id=r['call_id'], started_at=None, finished_at=None,
            requested_seconds=float(re.search(r'\d+(?:\.\d+)?',r['command']).group()),
            execution_status=execution_status,
            lower_bound_seconds=0, upper_bound_seconds=duration, evidence=evidence))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='partial', waits=waits,
        reason='根/子会话及纯后台 sleep 调用可定位；失败清理事件 exit_code=-1 与启动事件的 started_at 冲突，部分调用只有后台附件 interrupted、没有精确终态事件。仅记录可证实命令区间、原始 duration 或中断状态更新时间所给上界，中断不以请求 300s 为下界；后台实际 sleep 起止的覆盖缺口保留 partial。',
        evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','根及子会话归档完整，但不等同实际后台 sleep 精确时长完整'),
                  ce('ariadne-execution.json','$.background_actions','全部外部后台动作导航，纯 sleep 缺口与平台业务提交分别判断')] + rev(211 if a['stage']=='ab' else 382)))

msgs_raw=json.loads((ROOT/'evidences/messages.json').read_text())
messages=[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']} |
          {'evidence':[ev('evidences/messages.json',f'$[{i}]','直接保留运行器消息时间与投递记录'),
                       ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0].created_at; $.result.status','核验 session、turn、回复与原始成功响应')]} for i,m in enumerate(msgs_raw)]

snap=entry['delivery_snapshots'][0]
delivery=dict(delivery_id=delivery_id, source_snapshot=snapshot, artifact_id=artifact,
    window_opened_at=entry['run']['started_at'], cutoff_at=entry['run']['ended_at'], snapshot_at=snap['snapshot_at'],
    activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],
    started_at=records[2]['started_at'], finished_at=records[1755]['result_observed_at'],
    evidence=[ce('ariadne-execution.json','$.routes; $.nodes; $.background_actions; $.root_coverage; $.business_actions_complete',
                 '完整 router/batch/node 历史、节点尝试、实际 session 关联与业务动作覆盖；没有用最终 node_executions 替代历史'),
              ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]', '本次运行器身份、run_start/run_end 截止以及实际归档交付快照时点'),
              ev('evidences/delivery-snapshots/' + delivery_id + '/encode.go','L288-L341','实际交付内容，与原始 Edit 及运行时候选一致'),
              ce('scope-inspection.json','$.changes; $.candidate_file_count','802 文件交付仅两项合规差异；原始 Write 内容逐字相等'),
              ev(session_path+'/events.jsonl','L1-L18630','全部原始外部事件范围'),
              ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','1867 个实际根/子会话归档，没有缺失会话')] + rev(49) + rev(12) + rev(13) + rev(14) + rev(24))

requirements=[]
names={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder',
       'float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
probe_lines=(HERE/'probe.log').read_text().splitlines()
for c in score['requirements']['checks']:
    rid=c['id']
    if rid in names:
        name=names[rid]
        matching=[i+1 for i,l in enumerate(probe_lines) if name in l]
        assert any('--- PASS: '+name in l for l in probe_lines)
        evidence=[ce('probe.log','; '.join('L'+str(n) for n in matching)+'; L9-L12','命名隐藏探针及整次验收 PASS、EXIT_CODE=0'),
                  ce('verification-commands.json','$[3]','在交付隔离副本运行规定探针，无平台任务'),
                  ev('evidences/delivery-snapshots/'+delivery_id+'/encode.go','L288-L341','对应交付快照的具体实现')]
        reason=c['check']+' 对应隔离交付副本隐藏探针通过，未把独立验收补记为运行时 CI。'
        method='test'
    else:
        evidence=[ce('scope-inspection.json','$','固定初始源码与实际交付全部文件比较，仅 encode.go 改动和独立 _test.go 新增'),
                  ce('encode.diff','L1-L34','生产改动全部在浮点格式和 .0 条件'),
                  ev('evidences/delivery-snapshots/'+delivery_id+'/encode_float_test.go','L1-L171','新增五个不同精度、特殊值、往返和指数重编码的自动化测试'),
                  ce('unit-test.log','L1-L10','独立全量本地回归成功'), ce('regression.log','L1-L3','规定本地功能回归通过')]+rev(29)
        reason='全范围比较确认只改允许的浮点输出及新独立测试；自动化测试覆盖 float32/64、特殊值和往返，且实际命名回归与全量测试通过。'
        method='inspection'
    requirements.append(dict(delivery_id=delivery_id,source_snapshot=snapshot,requirement_id=rid,status='passed',method=method,reason=reason,evidence=evidence))

usage=json.loads((HERE/'deduplicated-model-usage.json').read_text())
audit=json.loads((HERE/'usage-audit.json').read_text())
def elapsed(start,end):
    return (datetime.fromisoformat(end.replace('Z','+00:00'))-datetime.fromisoformat(start.replace('Z','+00:00'))).total_seconds() if start and end else None
intervals=sorted((datetime.fromisoformat(a['submitted_at'].replace('Z','+00:00')),datetime.fromisoformat((a['finished_at'] or entry['run']['ended_at']).replace('Z','+00:00'))) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]: merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else: merged.append((start,end))
result=dict(schema_version=4,run=entry['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,
    ab_cd_wait_traces=wait_traces,
    completion_interceptions=dict(coverage='complete',events=[],
        reason='实际 start/submit 均未关闭 Objective Runtime；原始 objective_contract.created 与 completion_gate.evaluated 确证启用。核验完整外部事件 1..18630 和完整 trace 1..624，只有一次 action=end 后 Completion status=complete，continuation_count=0，无实际拦截；repair_count=1 是门禁响应修复，不是阻止结束。请求参数不用于声称读取 Runtime.context。',
        evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled','预期配置；与实际调用和门禁事件交叉核验'),
                  ev('evidences/commands.jsonl','L7-L10','实际 start 和 submit 无 --no-objective-runtime，CLI exit_code=0'),
                  ev('evidences/cli-invocations.jsonl','L1-L2','CLI accepted=true、response_verified=true，仅证明接受调用参数'),
                  ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','有效 start 原始响应'),
                  ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','有效 submit 终态响应与会话/turn 一致'),
                  ev(session_path+'/events.jsonl','L1-L18630; L2; L18626-L18630','全序列覆盖；创建 Objective、结束决策、门禁允许、输出和执行结束'),
                  ev(session_path+'/trace_events.jsonl','L1-L624; L624','完整门禁/路由专门日志，唯一门禁评估允许结束'),
                  ev(session_path+'/trace_events.meta.json','$.indexed_event_seq','trace 已覆盖到最终 seq=18630')]),
    requirement_checks=requirements,model_usage=usage,
    summary=dict(wall_time_seconds=elapsed(entry['run']['started_at'],entry['run']['ended_at']),
        message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],
        delivery_elapsed_seconds=[dict(delivery_id=delivery_id,seconds=elapsed(delivery['started_at'],delivery['finished_at']))],
        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],
        platform_wait_seconds=sum((end-start).total_seconds() for start,end in merged),
        total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,
        token_usage_complete=not audit['missing'] and not audit['conflicts'] and not audit['missing_agent_sessions']),
    limitations=[
        '入口 run.ended_at=2026-12-05T02:00:07.769Z 与 result.json ended_at=2026-12-05T02:00:07.779Z 相差10ms；严格保留入口时间。result.json $.status=finished、$.errors=[]，没有异常退出错误。',
        '入口 delivery source_snapshot=null，archive_tree_sha256 只为归档指纹；本收集以原始 runtime snapshot 响应、同一候选 Edit/Write 的内容一致性、实际交付802文件集合和未再修改轨迹建立 f970... 候选关联，未以归档指纹冒充运行时快照。',
        '实施的 Edit/Write 无独立精确 execution started/completed 时间；保留提交及结果观察、实际动作引用与区间，不以节点外层或计划写入替代整个实施过程。',
        '后台 sleep 有启动时间与失败清理 started_at 冲突、exit_code=-1 和部分精确终态事件缺失；回查对应 shell-*.snapshot.json 补证 interrupted 状态，但不把状态 updated_at 写成精确 sleep 终态。AB/CD 等待覆盖 partial，上界是命令区间、原始 duration 或已中断状态更新时间，sleep 实际精确起止均未知；未按300秒请求推断睡满。全部618纯 sleep 导航在 ariadne-execution.json $.background_actions，相关任务实际等待逐项保留。',
        '节点外层 runtime_finished_at、result_available_at 与内部动作时点不同；平台时间只用运行期间 create/get 实际响应，本地时间只用内部事件，无预计结束或后续查询倒填。',
        '本地混合构建/回归、单次 git 状态+diff 和辅助证据检索容器的可核验起止保留为 parameters.command_interval/command_intervals，阶段精确起止为 null；未以整条混合命令区间替代内部业务动作。直接单测仍保留原始四个时点，多动作分析/实施/规则检查仍引用实际 action_sequence。后期管道 BUILD_EXIT=0 不证明构建子命令退出码，已有前期 && 无管道成功构建支持同候选 CI。',
        '独立验收额外 go build ./... 因阻塞被收集方 SIGTERM 中断（collection/verification/build.log L1-L2; verification-commands.json $[1] exit_code=-15）；不记为运行期失败，也不覆盖原始构建成功。独立全量单测、规定回归和四个隐藏探针均完成。',
        'Ariadne model_usage/usage.jsonl 与 submit $.result.usage 反复记录恢复会话的累计值，直接求和会重复；改从本次1867实际会话 token_count 累计变化取增量，3871记录按session+合成token_count ordinal关联，覆盖 runtime usage 所有 agent_session_id。缓存/推理不另相加；usage-audit.json $ 保存程序审计。',
        '独立检查初次尝试从最终 workspace/.git HEAD 提取基线，发现其为运行器的最终工作区提交且原始 a3f3f5a 对象未保留，弃用该比较。最终 scope-inspection.json 以本 case_snapshot/setups/toml 固定初始源码比较，未用最终工作区替代交付。',
        '四次实际 Read/jq/归档检索失败保留为辅助 review.evidence_lookup；业务阶段不因检索错误清零。无未投递的计划消息，本 case 仅一个声明需求轮；deadline 明确为 run_end。'
    ])

schema=json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
assert len({a['attempt_id'] for a in attempts})==len(attempts)
assert len({a['task_id'] for a in attempts if a['task_id']})==len(platform)
assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)
assert {c['requirement_id'] for c in requirements}==set(score['deliveries'][0]['requirement_ids'])
assert len(messages)==len(json.loads((ROOT/'case_snapshot/case.json').read_text())['messages'])
line_counts = {}
def check_evidence(value):
    if isinstance(value,dict):
        if {'path','locator','origin','note'} <= value.keys():
            assert value['locator'] and (ROOT/value['path']).exists(),value
            matches=list(re.finditer(r'L(\d+)(?:-L?(\d+))?',value['locator']))
            if matches:
                if value['path'] not in line_counts:
                    with open(ROOT/value['path']) as f: line_counts[value['path']]=sum(1 for _ in f)
                for match in matches:
                    assert line_counts[value['path']]>=int(match[1]),value
                    if match[2]: assert int(match[1])<=int(match[2])<=line_counts[value['path']],value
            if value['path'].endswith('.json'):
                document=json.loads((ROOT/value['path']).read_text())
                for field in re.findall(r'\$[\w.\[\]]*',value['locator']):
                    target=document
                    for token in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',field):
                        target=target[token[0]] if token[0] else target[int(token[1])]
        for v in value.values():check_evidence(v)
    elif isinstance(value,list):
        for v in value:check_evidence(v)
check_evidence(result)
for a in attempts:
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[field]: assert datetime.fromisoformat(a[field].replace('Z','+00:00'))<=datetime.fromisoformat(entry['run']['ended_at'].replace('Z','+00:00')),(a['attempt_id'],field)
out=Path(entry['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(out.read_text()))
(HERE/'validation.log').write_text('JSON Schema v4: passed\nID/reference uniqueness: passed\nEvidence paths and nonempty locators: passed\nDeclared messages/requirements: passed\nSummary computed from individual records: passed\nNo scores or completion marker written.\n')
print(json.dumps({'output_file':str(out),'messages':len(messages),'deliveries':1,'stage_attempts':len(attempts),'platform_tasks':len(platform),'requirement_checks':len(requirements),'wait_counts':[len(t['waits']) for t in wait_traces],'usage_records':len(usage),'summary':result['summary']},ensure_ascii=False,indent=2))
