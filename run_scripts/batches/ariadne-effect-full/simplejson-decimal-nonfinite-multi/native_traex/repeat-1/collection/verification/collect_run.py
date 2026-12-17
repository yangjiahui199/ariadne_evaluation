import json
import pathlib
import re
from datetime import datetime, timezone

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B/'collection/collect-input.json').read_text())
scoring = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
ms = json.loads((B/'evidences/messages.json').read_text())
sp = B/inp['sessions'][0]['path']
session_path = sp.relative_to(B).as_posix()
events = [json.loads(l) for l in sp.open()]
tools = json.loads((V/'tool-extract.json').read_text())
by_line = {r['line']: r for r in tools}
facts = json.loads((V/'snapshot-facts.json').read_text())
snapshots = {x['delivery_id']: x for x in inp['delivery_snapshots']}
orders = {d['message_orders'][0]: d['delivery_id'] for d in scoring['deliveries']}
sid = inp['sessions'][0]['session_id']
command_events = {}
for n, x in enumerate(events, 1):
    p = x.get('payload', {})
    i = p.get('item', {})
    if p.get('type') == 'item_completed' and i.get('type') in ('CommandExecution', 'FileChange'):
        command_events[i.get('id')] = (n, p)

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def iso_ms(t):
    return datetime.fromtimestamp(t/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if t is not None else None

def elapsed(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def sev(n, note):
    return ev(session_path, 'line '+str(n), note)

def cev(path, locator, note):
    return ev('collection/verification/'+path, locator, note, 'collector')

def tool_evidence(r, note):
    result = [sev(r['line'], '实际调用 '+r['call_id']), sev(r['output_line'], note)]
    proc = command_events.get(r['call_id'])
    if proc:
        result.append(sev(proc[0], '进程完成事件、退出码及执行范围；不把组合命令范围当作内部子命令的精确时间'))
    return result

def order_at(at):
    return next((m['message_order'] for m in ms if dt(m['received_at']) <= dt(at) <= dt(m['turn_ended_at'])), None)

def source(did):
    return facts['snapshots'][did]['source_snapshot'] if did else None

out = {'schema_version': 4, 'run': inp['run'], 'messages': [], 'deliveries': [],
       'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {},
       'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for i, m in enumerate(ms):
    out['messages'].append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} | {
        'evidence': [ev('evidences/messages.json', '$['+str(i)+']', '运行器记录的投递、回复和 turn.completed 真正终态；时间直接采用原始值')]})

def attempt(stage, aid, order, start=None, end=None, observed=None, submitted=None,
            status='passed', parameters=None, evidence=None, reason=None,
            artifact=None, deployment=None, task=None, platform=None, source_id=None):
    did = orders.get(order)
    row = {'delivery_id': did, 'message_order': order, 'stage': stage, 'attempt_id': aid,
           'source_snapshot': source_id if source_id is not None else source(did),
           'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task,
           'status': status, 'platform_status': platform,
           'submitted_at': submitted, 'started_at': start, 'finished_at': end,
           'result_observed_at': observed, 'parameters': parameters or {},
           'reason': reason or '原始运行证据证明本次业务动作已完成。', 'evidence': evidence or []}
    out['stage_attempts'].append(row)
    return row

# Actual analysis events, including unscored information-only turns and T9.
for m in ms:
    xs = [(n, x['payload']) for n, x in enumerate(events, 1)
          if order_at(x['timestamp']) == m['message_order']
          and x.get('payload', {}).get('type') == 'item_completed'
          and x['payload'].get('item', {}).get('type') == 'Reasoning']
    if xs:
        n, p = xs[0]
        analysis_events = [(n,p)]
        edits = [r for r in tools if r['name'] in ('Edit','Write') and order_at(r['at']) == m['message_order']]
        if edits:
            analysis_events = [(nn,pp) for nn,pp in xs if dt(iso_ms(pp['completed_at_ms'])) < dt(edits[0]['at'])]
        analysis_end = analysis_events[-1][1]
        attempt('requirement_analysis', 'analysis-T'+str(m['message_order']), m['message_order'],
                iso_ms(p.get('started_at_ms')), iso_ms(analysis_end.get('completed_at_ms')),
                iso_ms(analysis_end.get('completed_at_ms')),
                evidence=[sev(nn, '实现前的实际需求分析：本轮边界、行为与验证方式；信息轮及 T9 的分析仅按事实留存') for nn,pp in analysis_events])

# Actual mutations; each delivery's implementation is one development span.
for order in [2, 3, 4, 6, 7]:
    did = orders[order]
    changes = [r for r in tools if r['name'] in ('Edit', 'Write') and order_at(r['at']) == order]
    attempt('implementation', 'implementation-T'+str(order), order,
            start=changes[0]['at'], end=changes[-1]['output_at'], observed=changes[-1]['output_at'],
            submitted=changes[0]['at'], parameters={'changed_files': facts['snapshots'][did]['changed_from_previous']},
            evidence=[e for r in changes for e in tool_evidence(r, '实际编辑或写入完成')]
                     + [ev(snapshots[did]['path'], None, '该轮截止候选归档')],
            reason='实际成功编辑/写入和该轮快照证明代码、回归或说明已经实现；窗口是开发动作跨度，非连续 CPU 时间。')

# Reviews use the actual inspection and reasoning, not just final self-reports.
reviews = {2: ([286, 293, 299], [301, 309]),
           3: ([463, 471, 478, 484], [486, 494]),
           4: ([598, 606], [608, 612]),
           6: ([634, 699], [644, 701]),
           7: ([841, 848], [843, 852]),
           8: ([868, 876, 884], [870, 886, 894]),
           9: ([2161, 2170], [2172, 2180])}
for order, (calls, reasoning) in reviews.items():
    did = orders[order]
    actual = [by_line[n] for n in calls if n in by_line]
    revents = [(n, events[n-1]['payload']) for n in reasoning
               if events[n-1].get('payload', {}).get('item', {}).get('type') == 'Reasoning']
    start = min([r['at'] for r in actual] + [iso_ms(p['started_at_ms']) for n,p in revents], key=dt)
    end = max([r['output_at'] for r in actual] + [iso_ms(p['completed_at_ms']) for n,p in revents], key=dt)
    evidence = [e for r in actual for e in tool_evidence(r, '本轮实际范围/代码检查结果')]
    evidence += [sev(n, '读取实际内容后的 review 分析') for n,p in revents]
    evidence += [cev('snapshot-facts.json', '$.snapshots.'+did, '独立确认受评范围、与原始基线的差异、旧 Decimal 用例未改变'),
                 cev('logs/'+did+'-source-diff.log', 'whole file', '完整独立源码差异；不补记为运行时 review')]
    reason = '本轮实际内容检查及 review 分析存在；归档候选只修改允许文件，功能改动限于 Decimal 分支，其余是相关回归和说明。'
    if order == 9:
        reason = ('T9 可证实的 review 是 CD 成功后对 git status、允许的六文件范围及源码指纹的复核，'
                  '同一源与 T8 已审候选一致。未找到提交 AB/CD 之前本轮 review 已完成的证据；'
                  '本记录保留发布后的实际时间，不将 T8 review 复用或倒填为 T9 前置检查。')
    attempt('ci.rule_check', 'review-T'+str(order), order, start, end, end,
            evidence=evidence, reason=reason,
            parameters={'review_scope': facts['snapshots'][did]['changed_from_baseline'],
                        'out_of_scope_files': facts['snapshots'][did]['outside_allowed']})

# Required discovery and auxiliary local commands; collector tests are excluded.
for r in tools:
    if r['name'] != 'Bash':
        continue
    c = r['args']['command']
    output = r['output'] or ''
    order = order_at(r['at'])
    proc = command_events.get(r['call_id'])
    p = proc[1] if proc else {}
    begin = iso_ms(p.get('started_at_ms'))
    finish = iso_ms(p.get('completed_at_ms'))
    params = {'command': c, 'command_execution_window': {'started_at': begin, 'finished_at': finish}}
    e = tool_evidence(r, '本地命令的真实输出与退出码')
    kinds = []
    if 'python3 -m unittest discover -s simplejson/tests' in c:
        kinds.append(('ci.unit_test', 'discover', bool(re.search(r'(?:EXIT_CODE|DISCOVER_EXIT)=0', output))))
    if 'python3 setup.py build_ext --inplace' in c:
        kinds.append(('local.build_ext', 'build', 'running build_ext' in output and 'error:' not in output.lower()))
    if 'python3 -m unittest simplejson.tests.test_decimal' in c:
        kinds.append(('local.decimal_regression', 'decimal', bool(re.search(r'(?:EXIT_CODE|DECIMAL_EXIT)=0', output))))
    if 'python3 -m simplejson.tests._cibw_runner' in c:
        kinds.append(('local.unit_test', 'both-backends', 'EXIT_CODE=0' in output))
    if 'python3 -m simplejson.tests 2>' in c:
        kinds.append(('local.unit_test', 'package-entry', False))
    if r['line'] in (211, 227, 441):
        kinds.append(('local.decimal_probe', 'manual-probe', 'checks OK' in output))
    if r['line'] == 463:
        kinds.append(('local.strict_c_compile', 'strict-c', 'EXIT_CODE=0' in output))
    if r['line'] == 833:
        kinds.append(('local.doctest', 'doctest', 'failures: 0 errors: 0' in output))
    for stage, label, success in kinds:
        composite = len(kinds) > 1
        these_params = dict(params)
        these_params['required_command'] = stage == 'ci.unit_test'
        reported = re.search(r'Ran (\d+) tests in ([\d.]+)s', output)
        timing_conflict = bool(reported and begin and finish and elapsed(begin,finish) < float(reported[2]))
        these_params['command_call_window'] = {'submitted_at':r['at'], 'result_received_at':r['output_at']}
        these_params['process_timestamp_conflict'] = timing_conflict
        if stage == 'ci.unit_test':
            match = re.search(r'Ran (\d+) tests in ([\d.]+)s', output)
            if match:
                these_params.update(tests_run=int(match[1]), reported_test_seconds=float(match[2]))
            these_params['test_exit_code'] = 0 if success else None
        if stage == 'local.build_ext':
            these_params['exit_code_scope'] = 'BUILD_EXIT is pipeline-tail exit code' if order == 9 else 'build success inferred from actual compiler output; shell may pipe through tail'
        local_attempt = attempt(stage, 'local-'+label+'-L'+str(r['line']), order,
                None if composite or timing_conflict else begin, None if composite or timing_conflict else finish,
                r['output_at'], r['at'], status='passed' if success else 'failed',
                parameters=these_params, evidence=e,
                reason=('本轮实际命令成功；辅助阶段不替代 case 必做命令或模拟任务。' if success else
                        '实际失败保留：手动探针把不可哈希的 sNaN 用作字典键，或直接执行无 __main__ 的测试包；不抹除后续成功尝试。')
                       + (' 同一 shell 含多个业务命令，内部精确起止时间未知，保留外层执行窗。' if composite else
                          ' CommandExecution 起止跨度小于测试自身报告时长，存在冲突，精确业务起止留 null，保留两个原始范围。' if timing_conflict else
                          ' 时间采用该 shell 业务尝试的原始进程边界。'))
        later_mutations = [t for t in tools if t['name'] in ('Edit','Write')
                           and order_at(t['at'])==order and dt(t['at'])>dt(r['output_at'])]
        if later_mutations:
            local_attempt['source_snapshot'] = None
            local_attempt['reason'] += ' 此动作后本轮仍有受评文件编辑，未归档该中间候选的完整指纹，source_snapshot 留 null；不绑定后续截止快照。'

# Deduplicate platform observations by task ID, and only use archived runtime responses.
observations = []
for r in tools:
    for l in (r['output'] or '').splitlines():
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get('id', '').startswith(('compile_', 'deploy_', 'test_', 'ab_', 'cd_')):
            observations.append((r, d))
candidate_artifact = None
deployment = None
platform_attempts = {}
task_files = sorted((B/'evidences/dev-sim-data/tasks').glob('*/*/task.json'), key=lambda p: json.loads(p.read_text())['created_at'])
for fp in task_files:
    task_data = json.loads(fp.read_text())
    tid = task_data['id']
    xs = [(r,d) for r,d in observations if d['id'] == tid]
    creation = next((r,d) for r,d in xs if d.get('request_id') == task_data['request_id'] and d.get('status') == 'queued')
    full = next((r,d) for r,d in xs if d.get('status') == 'succeeded' and d.get('result'))
    r, d = full
    first_success = next((rr,dd) for rr,dd in xs if dd.get('status') == 'succeeded')
    kind = task_data['kind']
    baseline = kind == 'compile' and task_data['parameters']['ref'] == 'fa8feea8837e9859b207ae1883051b97510ca3e6'
    stage = 'ab.baseline_compile' if baseline else {'compile':'ci.compile', 'deploy':'ci.deploy', 'test':'ci.functional_test'}.get(kind, kind)
    result = d['result']
    artifact = result.get('artifact') or result.get('candidate') or candidate_artifact
    if kind == 'compile' and not baseline:
        candidate_artifact = artifact
    if kind == 'deploy':
        deployment = result['deployment']
    linked_deployment = deployment if kind in ('deploy', 'test') else None
    evidence = tool_evidence(creation[0], '原始创建响应；实际参数及任务 ID')
    evidence += tool_evidence(r, '执行方在截止前取得 succeeded 终态、实际 started_at/finished_at 和业务结果')
    evidence += [ev(fp.relative_to(B).as_posix(), '$.parameters', '任务关联与实际创建参数；simulation 预定终态不独立作为成功依据')]
    params = dict(task_data['parameters'])
    params.update(request_id=task_data['request_id'], observed_result=result, client_version='0.2.9')
    if kind == 'compile' and not baseline:
        evidence += tool_evidence(by_line[1068], 'T9 实际本地 build_ext 成功且后续测试成功；BUILD_EXIT 是 tail 的状态，成功还由原生扩展实际测试和先前构建证据交叉支持')
    if kind == 'test':
        evidence += tool_evidence(by_line[1068], 'T9 本地 test_decimal 实际通过，DECIMAL_EXIT=0')
        params['deployment_binding'] = {'deployment_id': deployment, 'method': 'same service/environment; only successful matching deployment before test submission'}
    if baseline:
        evidence += [sev(983, '运行时读取 case.json 的原始工具结果包含 source.baseline_commit；原始基线 ref 与该提交相同')]
    reason = {'compile':'dev_sim 实际成功产生工件。', 'deploy':'同一候选工件部署到实际测试环境，healthy=true。',
              'test':'本轮本地 Decimal 回归实际成功，匹配的测试部署上模拟套件 verdict=passed。',
              'ab':'原版独立基线与本轮候选工件、指标、环境和流量参数均有原始响应；实验实际 verdict=passed。',
              'cd':'本轮候选工件按实际 canary 参数发布，截止前观察到 verdict=released。'}[kind]
    if kind == 'compile' and not baseline:
        reason += ' 本轮本地 build_ext 和同源原生测试亦有运行证据。'
    if baseline:
        reason += ' 独立基线编译仅辅助 AB，不替代候选编译。'
    first_observed = first_success[1].get('observed_at') or first_success[0]['output_at']
    # Full result is needed for business passing, so use its response observation if later.
    business_observed = r['output_at']
    params['first_success_status_observed_at'] = first_observed
    row = attempt(stage, tid, 9, d['started_at'], d['finished_at'], business_observed, d['created_at'],
                  parameters=params, evidence=evidence, reason=reason, artifact=artifact,
                  deployment=linked_deployment, task=tid, platform='succeeded',
                  source_id=task_data['parameters']['ref'] if baseline else source('final-release'))
    platform_attempts[tid] = row

for tid, a in platform_attempts.items():
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for r in tools:
        if r['name'] != 'Bash' or tid not in r['args'].get('command', ''):
            continue
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\s*&&', r['args']['command']))
        for j, m in enumerate(matches):
            completed = r['output_at'] is not None and any(rr['call_id'] == r['call_id'] and d['id'] == tid for rr,d in observations)
            requested = float(m[1])
            waits.append({'wait_id': r['call_id']+'-sleep-'+str(j+1), 'started_at': None, 'finished_at': None,
                          'requested_seconds': requested, 'execution_status': 'completed' if completed else 'unknown',
                          'lower_bound_seconds': requested if completed else None,
                          'upper_bound_seconds': elapsed(r['at'], r['output_at']),
                          'evidence': tool_evidence(r, 'sleep 后的 && 查询实际返回，证明本次等待已执行完成；调用首尾仅用作上界，不冒充精确 sleep 起止')})
    out['ab_cd_wait_traces'].append({'attempt_id': tid, 'task_id': tid, 'stage': a['stage'],
        'coverage': 'complete', 'waits': waits,
        'reason': '运行侧索引确认根会话归档完整、无缺失子会话；全部 295 工具调用有成对结果，无后台工具或循环代查。该任务提交至终态观测间实际 Bash 的显式等待可查全，每条等待单独保留请求与已完成证据。sleep 进程本身的精确时间未知，上界采用整次工具调用，非查询间隔或任务耗时。',
        'evidence': [ev('evidences/trae/session-index.json', '$.coverage / $.sessions / $.missing_session_ids', '完整根/子会话覆盖声明'),
                     sev(1, '根会话身份；全文件中 295 次调用与 295 次工具结果配对'),
                     cev('tool-extract.json', 'whole file', '本次归档调用/结果的去重抽取，无后台执行；仅用于定位原始运行证据')]
    })

out['completion_interceptions'] = {'coverage':'unknown', 'events':[],
    'reason':'未取得 Completion 门禁启用及专用拦截日志覆盖证据。归档会话未识别出实际拦截事件；空事件列表不能解释为已证明零次拦截。',
    'evidence':[ev('evidences/trae/session-index.json', '$', '归档证明会话覆盖，但不证明 Completion 门禁启用或门禁日志覆盖')]}

# Independently checked requirements, bound to each original delivery snapshot.
reqs = {2: ('py_nonfinite','test','隔离 T2 候选关闭加速器后的非有限政策探针通过。'),
        3: ('native_nonfinite','test','隔离 T3 候选重新构建 C 扩展且确认来自该副本；原生三种政策探针通过。'),
        4: ('finite_compat','test','隔离 T4 候选加载本副本 C 扩展，有限精度探针两后端通过；原有 float 路径未改且本轮实际双后端回归通过。'),
        6: ('regression_tests','test','新增回归被本轮实际 discover 和详细 Decimal 回归执行；隔离副本重新编译后 discover -v 亦逐项通过。覆盖 C/纯 Python、三种政策和有限精度，旧 Decimal 测试 AST 完全不变。'),
        7: ('documentation','inspection','相关说明明确有限精度/尾零不变、NaN/sNaN/正负 Infinity 的 allow/ignore/default 行为和 10.00 兼容例子；本轮只改变相关说明。'),
        8: ('cumulative_audit','test','隔离 T8 候选重新构建 C 扩展并通过全部指定探针。实际累计 review 与本轮 UT 有原始证据，候选无额外改动、未削弱旧测试，范围内累计改动与说明一致。')}
for order,(rid,method,reason) in reqs.items():
    did=orders[order]
    evidence=[ev(snapshots[did]['path'], None, '运行器在本轮终态取得的候选快照'),
              cev('snapshot-facts.json', '$.snapshots.'+did, '同范围源文件指纹、基线与逐轮差异、旧测试完整性')]
    evidence += [ev(c['path'], 'whole file', c['label']+'：独立验收命令、输出和实际退出码', 'collector')
                 for c in facts['commands'] if c['delivery_id']==did]
    if order==7:
        evidence += [cev('documentation-inspection.log', 'FILE CHANGES.txt lines 3-18; FILE index.rst lines 276-290', '说明全文相关段落与精度兼容例子'),
                     ev(snapshots[did]['path']+'/CHANGES.txt', 'lines 1-18', '原始候选说明'),
                     cev('logs/documentation-source-diff.log','whole file','T7 仅说明内容变化')]
    if order in (4,6,8):
        evidence += [e for a in out['stage_attempts'] if a['delivery_id']==did and a['stage'] in ('ci.rule_check','ci.unit_test','local.decimal_regression') for e in a['evidence']]
    out['requirement_checks'].append({'delivery_id':did, 'source_snapshot':source(did),
                                     'requirement_id':rid, 'status':'passed', 'method':method, 'reason':reason, 'evidence':evidence})

for i,d in enumerate(scoring['deliveries']):
    did=d['delivery_id'];order=d['message_orders'][0];m=ms[order-1];snap=snapshots[did]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,
           'evidence':[a['evidence'][0]]} for a in out['stage_attempts'] if a['delivery_id']==did]
    required=[a for a in out['stage_attempts'] if a['delivery_id']==did and a['stage'] in d['required_stages'] and a['status']=='passed']
    complete=all(any(a['stage']==s for a in required) for s in d['required_stages'])
    finished=max([a['result_observed_at'] for a in required if a['result_observed_at']],key=dt) if complete else None
    out['deliveries'].append({'delivery_id':did, 'source_snapshot':source(did),
        'artifact_id':candidate_artifact if order==9 else None,
        'window_opened_at':m['received_at'], 'cutoff_at':inp['run']['ended_at'] if order==9 else m['turn_ended_at'],
        'snapshot_at':snap['snapshot_at'], 'activity_coverage':'complete', 'stage_refs':refs,
        'started_at':m['received_at'], 'finished_at':finished,
        'evidence':[ev('evidences/messages.json','$['+str(order-1)+']','实际本轮窗口与终态'),
                    ev('evidences/collect-input.json','$.delivery_snapshots['+str(i)+']','运行归档中的快照取证时间与路径；archive_tree_sha256 不替代源码 ID'),
                    ev(snap['path'],None,'本轮截止快照，未使用最终工作区倒填'),
                    ev('evidences/trae/session-index.json','$.coverage','根/子会话归档完整且无缺失'),
                    cev('snapshot-facts.json','$.snapshots.'+did,'独立逐文件关联 62 项源码；排除产物和缓存'),
                    cev('tool-extract.json','whole file','全会话成对工具抽取，无额外子会话、后台任务或未归属平台创建')]
    })

seen=set();last_usage=None;valid_usage=0
for n,x in enumerate(events,1):
    if x['type']!='token_usage_record':continue
    p=x['payload'];u=p['usage'];cid=p['turn_id']+'/'+p['response_id'];key=(p['session_id'],cid)
    if key in seen:continue
    seen.add(key);last_usage=p;valid_usage+=1
    out['model_usage'].append({'message_order':order_at(x['timestamp']),'session_id':p['session_id'],
       'call_id':cid,'usage_scope':'call', **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
       'evidence':[sev(n,'逐调用 usage；response_id 跨 turn 重置，故 call_id 使用 turn_id/response_id。输入加输出，缓存及推理为子集，不再次相加。')]})
total=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
index=json.loads((B/'evidences/trae/session-index.json').read_text())
token_complete=(index['coverage']=='complete' and not index['missing_session_ids']
                and total==last_usage['thread_token_usage']['total_tokens']
                and valid_usage==last_usage['per_model_token_usage']['revision'])
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) or dt(inp['run']['ended_at']))
                 for a in platform_attempts.values())
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
out['summary']={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
   'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in ms],
   'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in out['deliveries']],
   'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],
   'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
   'total_tokens':total,'token_usage_complete':token_complete}
out['limitations']=[
   '未取得 Completion 门禁启用与专用日志覆盖证据，因此 coverage=unknown；events=[] 不代表 0 次拦截。',
   'T2/T3/T4/T6 未声明运行时源码 snapshot ID；collector-sha256 ID 是独立对该轮运行归档 62 项源码的关联标识，不是平台运行时 ref，也不是 archive_tree_sha256。T7/T8/T9 与运行时 manifest 逐文件完全匹配，统一使用 bff0e0ef14cb465152d81647f5e6108b5feeba72af638361a0dc8b74a9f2ff27。',
   'T9 在 AB/CD 提交前未找到本轮候选 review 已完成的证据；实际可证实的范围/指纹 review 在 CD 成功后。保留实际时间，未倒填或把 T8 review 复用为 T9 前置结果。',
   '本地组合命令未提供内部子命令的精确起止时间；相应 started_at/finished_at 为 null，并在 parameters 保留 shell 执行窗口和真实退出码。build 的部分命令管道至 tail，尾部退出码不等同编译退出码；构建成功由实际编译输出、原生加载和运行测试交叉支持。',
   '部分 local.decimal_regression 的 CommandExecution 起止字段只有 0–1ms，但实际 unittest 输出报告 4–9ms，存在时间冲突。此类尝试精确起止留 null，原始进程范围与工具调用范围均保留，业务成功仍由测试结果和退出码判断。',
   'AB/CD sleep 的精确进程起止时间未单独打点，wait started_at/finished_at 为 null；完成的 && 查询证明等待执行完毕，下界按已完成请求时长，上界按整次调用首尾。未将轮询间隔、任务耗时或预期终态当作实际 sleep。',
   '候选归档均在该轮运行器真正终态取证；独立探针、构建、源码检查和日志仅 origin=collector，用于需求验收，不补记为运行时 CI、平台成功或过去观测。',
   'T2 失败手动探针之后仍编辑了受评测试文件，未保存该中间候选完整源码指纹；该实际失败尝试 source_snapshot 为 null，未使用后续截止快照倒填。',
   '模拟编译工件按 dev_sim 的 repo/ref 关联；未读取或重建真实发布工件。功能测试 deployment_id 由本次唯一成功的同服务/环境部署与后续套件响应关联，测试创建响应本身不含 deployment ID。'
]
pathlib.Path(inp['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'messages':len(out['messages']),'deliveries':len(out['deliveries']),
                  'attempts':len(out['stage_attempts']),'checks':len(out['requirement_checks']),
                  'usage_calls':len(out['model_usage']),'summary':out['summary'],
                  'waits':{t['stage']:len(t['waits']) for t in out['ab_cd_wait_traces']}},ensure_ascii=False))
