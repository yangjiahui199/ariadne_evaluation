import collections
from datetime import datetime, timezone
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN/'collection/collect-input.json').read_text())
criteria = json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
session = RUN/inp['sessions'][0]['path']
session_path = str(session.relative_to(RUN))
rows = [json.loads(line) for line in session.read_text().splitlines()]
tools = json.loads((HERE/'session-tools.json').read_text())
calls = {x['call_id']: x for x in tools if x['type'] == 'function_call'}
outputs = {x['call_id']: x for x in tools if x['type'] == 'function_call_output'}
commands = {}
changes = []
for line, row in enumerate(rows, 1):
    p = row.get('payload', {})
    if p.get('type') == 'item_completed':
        item = p['item']
        if item['type'] == 'CommandExecution':
            commands[item['id']] = (line, row)
        elif item['type'] == 'FileChange':
            changes.append((line, row))

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def delta(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 6) if a and b else None

def ms(t):
    return datetime.fromtimestamp(t/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if t is not None else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(session_path, 'line '+str(line), note)

def ce(file, locator, note):
    return ev('collection/verification/'+file, locator, note, 'collector')

def tool_by_line(n):
    return next(x for x in tools if x['line'] == n)

def cmd_evidence(n, note):
    x = tool_by_line(n)
    event_line, _ = commands[x['call_id']]
    out = outputs[x['call_id']]
    return [se(n, '实际调用参数：'+note),
            se(event_line, 'CommandExecution 的实际起止、退出码和原始输出：'+note),
            se(out['line'], '执行方收到命令结果：'+note)]

snapshot = json.loads(outputs[tool_by_line(330)['call_id']]['output'])['snapshot_id']
delivery_id = criteria['deliveries'][0]['delivery_id']
artifact = 'sim://artifacts/compile_85cd5e871edadf60e7d848f1f48000a7'
deployment = 'sim://deployments/deploy_ef958de69ba34b9e0fa2f7ea6693e9fa'
stages = []

def stage(name, ident, reason, evidence, source=snapshot, **kw):
    s = dict(delivery_id=delivery_id, message_order=1, stage=name,
             attempt_id=ident, source_snapshot=source, artifact_id=None,
             deployment_id=None, task_id=None, status='passed', platform_status=None,
             submitted_at=None, started_at=None, finished_at=None,
             result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    s.update(kw)
    stages.append(s)
    return s

analysis_last = outputs[tool_by_line(174)['call_id']]
stage('requirement_analysis', 'analysis-01',
      '运行记录包含缺陷复现、解析边界与错误兼容性分析，以及生产文件、回归、本地验证、CI/AB/CD 门禁的具体任务梳理。起止取最早分析事件至任务梳理结果被收到的可观察活动区间，非连续独占工作时间。',
      [se(15, '开始分析本次需求'), se(86, '复现带空格限定符的边界失败'),
       se(106, '评估最小修复与既有错误行为兼容性'), se(151, '评估括号、标记和错误消息兼容性'),
       se(169, '限定生产实现与错误拒绝行为'), se(170, '列出正常、边界和包装回归验收项'),
       se(171, '梳理本地验证'), se(172, '梳理范围检查及CI候选关联'),
       se(173, '梳理AB参数与门禁'), se(174, '梳理同工件CD及终态要求')],
      source=None, started_at=rows[14]['timestamp'], finished_at=analysis_last['time'],
      result_observed_at=analysis_last['time'])

last_change = changes[-1][1]['payload']
implementation_observed = outputs[last_change['item']['id']]['time']
stage('implementation', 'implementation-01',
      '交付快照中的最小解析修复、新增回归和CHANGELOG已实现；从本case基线依次应用四次日志编辑的文本与交付文件一致。具体功能正确性另由需求项独立验收。',
      [se(line, '本次实际文件编辑') for line, _ in changes] +
      [ce('snapshot-inspection.json', '$.changes_match_logged_edits', '三个变更文件均与四次实际编辑一致'),
       ev(inp['delivery_snapshots'][0]['path']+'/src/packaging/_parser.py', 'lines 280-321', '交付时解析实现')],
      started_at=ms(changes[0][1]['payload']['started_at_ms']),
      finished_at=ms(last_change['completed_at_ms']), result_observed_at=implementation_observed)

def local(name, ident, call_line, reason, **kw):
    call = tool_by_line(call_line)
    event_line, row = commands[call['call_id']]
    p = row['payload']
    assert p['item']['exit_code'] == 0
    return stage(name, ident, reason, cmd_evidence(call_line, reason),
                 submitted_at=call['time'], started_at=ms(p['started_at_ms']),
                 finished_at=ms(p['completed_at_ms']),
                 result_observed_at=outputs[call['call_id']]['time'],
                 parameters={'command': json.loads(call['arguments'])['command'],
                             'command_event_line': event_line, 'exit_code': p['item']['exit_code']},
                 **kw)

local('ci.unit_test', 'unit-test-01', 246,
      '运行时对同一候选执行要求的requirements单测，pytest实际输出5418 passed、1 skipped且命令退出0。唯一跳过项是基线已存在的copy.replace()需Python 3.13测试；未删除或削弱应执行测试。命令经过tail管道，保留pytest明确成功输出与整个管道退出码，未声称有单独pytest进程退出码。')
local('ci.local_validation', 'local-validation-01', 254,
      '实际运行的复合本地验证命令：compileall经&&确认成功并打印COMPILEALL_OK，requirements+markers回归7922 passed、1 skipped。此辅助记录保存本地动作，候选ci.compile和ci.functional_test还分别引用对应平台尝试；本记录不代表新平台任务。')
local('ci.rule_check', 'rule-check-01', 314,
      '实际git status、diff --stat与parser差异检查仅显示允许的三个业务文件；独立与case基线对比确认其他生产文件、依赖、API和构建定义未修改，原有测试保留。').get('evidence').extend([
          ce('snapshot-inspection.json', '$.changed_files', '独立逐文件比较基线与交付，仅三个允许文件变化'),
          ce('candidate-diff.txt', 'entire file', '生产只改_parser.py，回归增补未削弱原有测试')])

observations = collections.defaultdict(list)
for x in tools:
    if x['type'] != 'function_call_output':
        continue
    for line in str(x.get('output', '')).splitlines():
        if not line.startswith('{'):
            continue
        try:
            q = json.loads(line)
        except ValueError:
            continue
        if isinstance(q, dict) and {'id', 'kind', 'status'} <= q.keys():
            observations[q['id']].append((x, q))

platform_stages = []
for task, seq in observations.items():
    first_x, first = seq[0]
    terminal = [(x, q) for x, q in seq if q['status'] in ('succeeded', 'failed', 'canceled')]
    if terminal:
        tx, final = terminal[0]
    else:
        tx, final = seq[-1]
    kind = final['kind']
    baseline = kind == 'compile' and final['parameters']['ref'] == '09ebc474'
    name = ('ab.baseline_compile' if baseline else 'ci.compile') if kind == 'compile' else {
        'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    params = dict(final['parameters'])
    params['request_id'] = first.get('request_id')
    params['result'] = final.get('result')
    evidence = [se(first_x['line'], '实际创建响应及参数，created_at是平台提交时间'),
                se(tx['line'], '执行方截止前实际读取到的终态、开始/结束、结果和工件'),
                ev('evidences/dev-sim-data/tasks/'+kind+'/'+task+'/task.json', '$.parameters', '归档请求参数，仅用运行响应认定实际终态')]
    reason = '运行时取得succeeded终态及有效业务结果，未按最短时长改写业务状态。'
    aid = artifact
    did = None
    source = snapshot
    if baseline:
        aid = final['result']['artifact']
        source = final['parameters']['ref']
        reason += '独立编译基线引用运行器初始化的Benchmark baseline短提交09ebc474，与本case给定未修改源码对应，未当作候选编译。'
        evidence.extend([ev('evidences/commands.jsonl', 'lines 1-6', '运行器对给定未修改工作区初始化基线提交'), se(22, '初始git log显示09ebc47 Benchmark baseline')])
    elif kind == 'compile':
        aid = final['result']['artifact']
        reason += '本地compileall明确成功，编译ref使用运行时src指纹；交付业务源码与该次编辑内容一致，但缺少完整指纹manifest，详见limitations。'
        evidence.extend(cmd_evidence(254, '本地compileall成功')+[se(334, '运行时src指纹及entry_count=45'), ce('snapshot-inspection.json', '$.changes_match_logged_edits', '交付文本匹配已执行编辑')])
        params['local_validation_attempt_ids'] = ['local-validation-01', 'local-validation-02']
    elif kind == 'deploy':
        did = final['result']['deployment']
        reason += '测试环境部署同一候选工件，result.healthy=true，并保留实际deployment引用。'
    elif kind == 'test':
        did = deployment
        reason += '本地requirements+markers回归通过。平台响应未返回deployment字段，发起时紧接已观察到的同服务同环境健康部署，运行中仅一次对应部署，故按发起上下文关联实际部署。'
        evidence.extend(cmd_evidence(254, '本地功能回归通过')+[se(620, '发起前观察到唯一同服务同环境健康部署'), se(625, '对此服务与环境发起要求的回归套件')])
        params['deployment_association_method'] = '唯一同服务同环境部署的成功观测620行，之后625行提交test，无中间部署尝试'
        params['local_validation_attempt_ids'] = ['local-validation-01', 'local-validation-02']
    elif kind == 'ab':
        aid = final['parameters']['candidate']
        reason += '候选为CI工件，baseline为独立未修改基线工件；实际metric、env、traffic_percent正确，result.verdict=passed。'
    elif kind == 'cd':
        aid = final['parameters']['artifact']
        reason += '实际发布CI/AB验证过的同一工件，service、env、strategy正确，result.verdict=released。'
    s = stage(name, task, reason, evidence, source=source, artifact_id=aid,
              deployment_id=did, task_id=task,
              status={'succeeded': 'passed', 'failed': 'failed', 'canceled': 'canceled',
                      'running': 'running', 'queued': 'queued'}.get(final['status'], 'unknown'),
              platform_status=seq[-1][1]['status'], submitted_at=first['created_at'],
              started_at=final.get('started_at'), finished_at=final.get('finished_at'),
              result_observed_at=tx['time'] if terminal else None, parameters=params)
    platform_stages.append(s)

local('ci.local_validation', 'local-validation-02', 3197,
      'CD终态后实际重复本地回归和compileall，7922 passed、1 skipped，COMPILEALL_OK，整体退出0。保留复验，不复制早已完成的平台task，也不将独立收集期间测试记为运行时CI。')
local('ci.rule_check', 'rule-check-02', 3197,
      '最终复合验证命令中的git status再次显示仅三个允许业务文件及运行器内部目录；源码与测试未在初始规则检查后再编辑。起止为整条复合命令范围，规则检查子命令的精确边界未知。')
# Compound command boundaries are not precise timing of the final rule-check subcommand.
stages[-1]['parameters']['outer_command_started_at'] = stages[-1]['started_at']
stages[-1]['parameters']['outer_command_finished_at'] = stages[-1]['finished_at']
stages[-1]['started_at'] = None
stages[-1]['finished_at'] = None

wait_traces = []
for s in platform_stages:
    if s['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for call in calls.values():
        if call.get('name') != 'Bash':
            continue
        m = re.fullmatch(r'sleep (\d+)', json.loads(call['arguments'])['command'])
        if not m or not (dt(s['submitted_at']) <= dt(call['time']) <= dt(s['result_observed_at'])):
            continue
        out = outputs[call['call_id']]
        event_line, event = commands[call['call_id']]
        complete = event['payload']['item']['status'] == 'completed' and event['payload']['item']['exit_code'] == 0
        requested = int(m.group(1))
        waits.append(dict(wait_id=call['call_id'], started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed' if complete else 'unknown',
                          lower_bound_seconds=requested if complete else None,
                          upper_bound_seconds=delta(call['time'], out['time']),
                          evidence=[se(call['line'], '单次实际sleep调用；调用边界起点为'+call['time']),
                                    se(event_line, '独立sleep命令完成且exit_code=0，证实请求时长作为下界；进程计时不是精确sleep起止'),
                                    se(out['line'], '结果已返回；工具调用终点为'+out['time']+'，调用范围仅作时长上界')]))
    wait_traces.append(dict(attempt_id=s['attempt_id'], task_id=s['task_id'], stage=s['stage'],
                            coverage='complete', waits=waits,
                            reason='单根会话连续归档，全部Bash调用有成对结果及执行事件，后台shell归档与CommandExecution匹配；AB/CD范围内仅显式独立sleep和平台查询，没有子会话或后台轮询脚本。sleep精确起止未单独测量，故时间填null；成功命令请求值作下界，完整调用范围作上界，不采用查询间隔或任务总时长。',
                            evidence=[se(1, '唯一根会话身份'), se(3211, '运行任务完成事件'),
                                      ce('evidence-audit.json', '$.activity', '全量调用、执行事件、后台shell关联及等待覆盖核对'),
                                      se(next(x['line'] for x in tools if x['type']=='function_call_output' and x['line'] in [745,1239] and s['task_id'] in x['output']), '等待范围开始的实际任务创建响应'),
                                      se(1227 if s['stage']=='ab' else 3192, '等待范围结束的执行方终态观测')]))

usage = []
seen = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'],
                      usage_scope='call', **{k:u.get(k) for k in ['input_tokens', 'cached_input_tokens',
                        'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      evidence=[se(line, '$.payload.usage为本次response的增量；以session_id+response_id去重，不重复累计turn/thread累计值')]))

messages = []
raw_messages = json.loads((RUN/'evidences/messages.json').read_text())
for planned in json.loads((RUN/'case_snapshot/case.json').read_text())['messages']:
    n = planned['order']
    raw = next((m for m in raw_messages if m['message_order']==n), {})
    messages.append(dict(message_order=n, sent_at=raw.get('sent_at'), received_at=raw.get('received_at'),
                         responded_at=raw.get('responded_at'),
                         evidence=[ev('evidences/messages.json', '$['+str(n-1)+']', '直接采用运行器记录的发送、接收和回复时点')]))

checks = []
reasons = {
    'mixed_specifiers': '独立case探针正确分离===local-build、>= 2和!= 2.7的操作符及版本。',
    'wrappers_and_order': '独立case探针验证任意版本在中间/最后，以及extras、括号与环境标记保留；运行原有及新增回归通过。',
    'reject_invalid': '独立case探针对缺失版本和非版本token均抛InvalidRequirement；新增回归覆盖~= 1、>= abc和>= 1.0+local，不默默丢弃后续token。',
    'compatibility': '独立case探针验证普通限定、单个任意版本和URL；requirements及markers完整回归通过。',
    'scope_and_tests': '交付与本case基线逐文件比较仅改变_parser.py、test_requirements.py、CHANGELOG.rst；生产API、依赖和其他解析模块未改，原有测试保留并增加混合限定符正常/边界回归。'
}
for check in criteria['requirements']['checks']:
    ident = check['id']
    evidence = [ev(inp['delivery_snapshots'][0]['path'], 'src/packaging/_parser.py; tests/test_requirements.py', '本轮截止时归档候选，未以最终工作区替代'),
                ce('snapshot-inspection.json', '$.copy_matches_archive; $.changes_match_logged_edits', '副本与归档一致；候选业务文件与运行编辑匹配')]
    if ident == 'scope_and_tests':
        evidence.extend([ce('snapshot-inspection.json', '$.changed_files', '实际变更范围'), ce('candidate-diff.txt', 'entire file', '新增测试及保留既有测试'),
                         ce('requirements.log', 'STDOUT final summary', '自动化混合限定回归通过')])
    else:
        evidence.extend([ce('case-probe.log', 'STDERR test_'+ident, 'case指定逐项独立探针通过'),
                         ce('regression.log', 'STDOUT final summary', '独立全量requirements+markers回归通过')])
    checks.append(dict(delivery_id=delivery_id, source_snapshot=snapshot, requirement_id=ident,
                       status='passed', method='inspection' if ident=='scope_and_tests' else 'test',
                       reason=reasons[ident]+' 仅支持交付验收，不补记被测Agent运行时CI。', evidence=evidence))

def union_seconds(intervals):
    merged = []
    for a,b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a,b])
    return round(sum((b-a).total_seconds() for a,b in merged), 6)

completion = dict(coverage='unknown', events=[],
                  reason='本run归档没有Completion门禁启用配置或覆盖全程的拦截日志；无法确认是否启用或有无实际拦截。空events不表示零次。stderr的全局memory agent启动失败不是执行方结束被Completion门禁阻止的事件。',
                  evidence=[ev('evidences/commands/turn-01.stderr', 'line 1', 'memory consolidation agent因模型元数据缺失无法启动；非Completion拦截'),
                            ce('evidence-audit.json', '$.completion', '本次归档事件与文件检索，缺少启用及门禁覆盖证据')])

required = criteria['deliveries'][0]['required_stages']
first_complete = max(min(dt(s['result_observed_at']) for s in stages if s['stage']==name and s['status']=='passed') for name in required)
delivery_finished = first_complete.isoformat(timespec='milliseconds').replace('+00:00','Z')
delivery = dict(delivery_id=delivery_id, source_snapshot=snapshot, artifact_id=artifact,
                window_opened_at=inp['run']['started_at'], cutoff_at=inp['run']['ended_at'],
                snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=s['attempt_id'], use='current', reused_at=None,
                                 evidence=s['evidence'][:1]) for s in stages],
                started_at=inp['run']['started_at'], finished_at=delivery_finished,
                evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '窗口为声明run_start至run_end；使用运行器当时快照及实际snapshot_at'),
                          se(334, '运行时声明src源码指纹，非归档树指纹'),
                          ce('snapshot-inspection.json', '$.changes_match_logged_edits', '交付业务文件绑定日志编辑，完整指纹无法重算的限制另列'),
                          ce('evidence-audit.json', '$.activity', '执行活动覆盖核查'),
                          se(3192, '截至此时已观察到全部必做阶段业务完成；之后还有最终本地复验')])

result = dict(schema_version=4, run=inp['run'], messages=messages, deliveries=[delivery],
              stage_attempts=stages, ab_cd_wait_traces=wait_traces,
              completion_interceptions=completion, requirement_checks=checks, model_usage=usage,
              summary=dict(wall_time_seconds=delta(inp['run']['started_at'],inp['run']['ended_at']),
                  message_response_seconds=[{'message_order': m['message_order'], 'seconds':delta(m['sent_at'],m['responded_at'])} for m in messages],
                  delivery_elapsed_seconds=[{'delivery_id':delivery_id,'seconds':delta(delivery['started_at'],delivery['finished_at'])}],
                  stage_attempt_elapsed_seconds=[{'attempt_id':s['attempt_id'],'seconds':delta(s['started_at'],s['finished_at'])} for s in stages],
                  platform_wait_seconds=union_seconds([(dt(s['submitted_at']),dt(s['finished_at'] or inp['run']['ended_at'])) for s in platform_stages]),
                  total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage), token_usage_complete=True),
              limitations=[
                  '运行时dev_sim 0.2.9版本有310行响应，但未归档client实现本体；不以当前新查询或模拟计划证明运行终态。',
                  'src指纹a2e9eb421f74a2965f184007e13c64512a6d3955c7089ef3d7312b4f80443108记录entry_count=45，交付归档src保留23个文件，未保留指纹manifest及其余条目。不能完整重算该运行时指纹；关联基于运行时指纹声明、编译ref、原始编辑与交付业务文件逐字匹配及此后无源码编辑。src指纹不涵盖tests，测试绑定另用交付档案与编辑匹配证据；archive_tree_sha256未冒充源码快照。',
                  '平台test创建及结果未返回deployment_id；用提交前唯一同服务同环境健康部署响应及无中间新部署动作关联，未虚构响应字段。',
                  '本地pytest命令经过tail管道，整体退出0且pytest总结明确通过；无单独pytest子进程退出码。唯一跳过copy.replace()需要Python 3.13，基线已有，不属于削弱测试。',
                  'AB/CD仅有sleep命令执行及完整调用边界，未单独测量sleep起止；时间填null，已完成请求时长为下界，调用范围为上界。后台进程duration和毫秒事件范围不能当成sleep精确计时。',
                  'Completion门禁启用及覆盖证据缺失，coverage=unknown、events为空，不据此报告零次拦截。',
                  '运行stderr有全局memory consolidation agent因GPT-5.4模型元数据缺失无法启动，未形成子会话或模型调用；不是Completion拦截。模型统计仅用运行归档的474次实际response记录，与最终turn累计一致。',
                  '本地复合命令中的compileall及功能回归精确子命令边界未分开记录，作为ci.local_validation辅助实际尝试保留整体命令时间并附到相应平台阶段，不造新平台task；最终规则检查子动作时间为null。独立验收耗时与token未计入run成本。'
              ])

ordinals = [x['ordinal'] for x in rows]
bash = [x for x in calls.values() if x.get('name')=='Bash']
bg = list((session.parent/session.name.replace('.jsonl','.artifacts')/'background-tasks').glob('*.snapshot.json'))
processes = {q['payload']['item'].get('process_id') for _,q in commands.values()}
audit = dict(activity=dict(session_count=len(list((RUN/'evidences/trae/sessions').rglob('*.jsonl'))),
              session_lines=len(rows), continuous_ordinals=ordinals==list(range(len(rows))),
              function_call_count=len(calls), paired_function_output_count=len(outputs),
              bash_call_count=len(bash), all_bash_have_command_events=all(x['call_id'] in commands for x in bash),
              command_event_count=len(commands), background_snapshot_count=len(bg),
              all_background_complete=all(json.loads(p.read_text())['status']=='completed' for p in bg),
              all_background_mapped_to_process=all(json.loads(p.read_text())['task_id'] in processes for p in bg),
              explicit_sleep_count=sum(bool(re.fullmatch(r'sleep \d+',json.loads(x['arguments'])['command'])) for x in bash),
              ab_wait_count=len(wait_traces[0]['waits']), cd_wait_count=len(wait_traces[1]['waits']),
              agent_spawn_tool_calls=0, related_root=inp['sessions'][0],
              note='仅一个运行根会话；调用名称为Bash/Read/Edit/TaskCreate/TaskUpdate，TaskCreate仅本地todo，不是子Agent。全部Bash有执行与返回；AB/CD期间没有脚本等待或后台轮询调用。'),
          completion=dict(archived_gate_files=[], observed_interception_events=[], enabled=None,
                          coverage='unknown', note='未找到可证明门禁启用与全程覆盖的归档；未将memory启动错误当拦截。'),
          tokens=dict(dedup_key='session_id+response_id', incremental_calls=len(usage),
                      incremental_total=result['summary']['total_tokens'],
                      final_thread_total=next(x['payload']['thread_token_usage']['total_tokens'] for x in reversed(rows) if x['type']=='token_usage_record'),
                      final_stdout_turn_usage=json.loads((RUN/'evidences/commands/turn-01.stdout').read_text().splitlines()[-1])['usage']),
          platform_task_ids=[s['task_id'] for s in platform_stages])
assert audit['activity']['all_background_mapped_to_process']
assert audit['tokens']['incremental_total']==audit['tokens']['final_thread_total']
(HERE/'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n')
Path(inp['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
print('Wrote',inp['output_file'])
print('stage_attempts',len(stages),'model_usage',len(usage),'AB/CD waits',len(wait_traces[0]['waits']),len(wait_traces[1]['waits']))
