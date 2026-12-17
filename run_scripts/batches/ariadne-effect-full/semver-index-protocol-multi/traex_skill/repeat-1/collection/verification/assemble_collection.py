import collections
import json
from pathlib import Path
from datetime import datetime
import jsonschema

V = Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(I['run_dir'])
C = Path(I['case_root'])
SC = json.loads((C / 'evaluation/scoring.json').read_text())
schema = json.loads((C / 'evaluation/collected.schema.json').read_text())
messages = json.loads(Path(I['messages_file']).read_text())
session_path = R / I['sessions'][0]['path']
session_rel = str(session_path.relative_to(R))
events = [json.loads(l) for l in session_path.read_text().splitlines()]
tools = json.loads((V / 'tool-events.json').read_text())
calls = {e['line']: e for e in tools if e['type'] == 'function_call'}
outputs = {e['call_id']: e for e in tools if e['type'] == 'function_call_output'}
inventory = json.loads((V / 'source-inventory.json').read_text())
verify = json.loads((V / 'verification-results.json').read_text())
by_order = {d['message_orders'][0]: d['delivery_id'] for d in SC['deliveries']}
snapshots = {d['delivery_id']: d for d in I['delivery_snapshots']}
archived_input = json.loads((R / 'evidences/collect-input.json').read_text())
assert archived_input['run'] == I['run']
assert archived_input['delivery_snapshots'] == I['delivery_snapshots']
candidate = 'b222e68819169f516b385c9e43acd5bf4098a9558df846902ba64a3b645578be'
baseline = '6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45'
candidate_digest = inventory['deliveries']['candidate-audit']['source_identity']
source = {n: candidate if s['source_identity'] == candidate_digest else s['source_identity'] for n,s in inventory['deliveries'].items()}

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(session_rel, f'line {line}; ordinal {events[line-1]["ordinal"]}', note)

def ce(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def ts(line):
    return events[line-1]['timestamp']

def pair(line, note):
    c = calls[line]
    o = outputs[c['call_id']]
    return [se(line, '实际工具调用 ' + c['call_id']), se(o['line'], note)]

def source_evidence(name):
    idx = list(snapshots).index(name)
    return [ev('evidences/collect-input.json', f'$.delivery_snapshots[{idx}]', '运行器归档本轮候选及其运行时 snapshot_at；archive_tree_sha256 仅为归档指纹'), ce('source-inventory.json', '$.deliveries.' + name, '按文件字节和相对软链接目标复核源内容、复制一致性、变更范围；collector-source-tree-sha256 仅标识已归档内容')]

attempts = []
def attempt(order, stage, aid, status, reason, evidence, start=None, end=None, observed=None, submitted=None, src='current', artifact=None, deployment=None, task=None, platform=None, parameters=None):
    name = by_order.get(order)
    if src == 'current':
        src = source.get(name)
    a = {'delivery_id': name, 'message_order': order, 'stage': stage, 'attempt_id': aid, 'source_snapshot': src, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': start, 'finished_at': end, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    attempts.append(a)
    return a

# Only phases and actions that are actually recorded become attempts.
analysis_ranges = {2:(26,121), 3:(205,205), 4:(298,306), 6:(410,410), 7:(456,467), 8:(534,534)}
for order,(first,last) in analysis_ranges.items():
    attempt(order, 'requirement_analysis', f't{order}-requirement-analysis', 'passed', '实际 reasoning 记录本轮需求、边界和验收方式；时间为记录可定位的分析事件范围，单事件时无法确认开始时间。', [se(first,'本轮需求与约束分析'), se(last,'实现或复核前的方案和边界分析')], start=ts(first) if first != last else None, end=ts(last), observed=ts(last), src=None)

# Successful implementation phases plus the rejected mutation retries.
for order in (2,3,4,6,7):
    mutations = [x for x in calls.values() if x['turn']==order and x['name'] in ('Edit','Write')]
    successful = []
    for c in mutations:
        o = outputs[c['call_id']]
        if str(o['output']).startswith('Successfully'):
            successful.append(c)
        else:
            attempt(order, 'implementation', f't{order}-implementation-rejected-{c["line"]}', 'failed', '本次修改工具拒绝执行：' + str(o['output']) + '；保留失败重试，不把它计为已完成修改。中间源码身份未留存。', pair(c['line'], '修改被拒绝的原始响应'), start=c['time'], end=o['time'], observed=o['time'], src=None, parameters=json.loads(c['arguments']))
    first,last = successful[0],successful[-1]
    end = outputs[last['call_id']]['time']
    evidence = [e for c in successful for e in pair(c['line'], '实际成功修改受评源码、测试或文档')]
    evidence += source_evidence(by_order[order])
    attempt(order, 'implementation', f't{order}-implementation', 'passed', '成功修改工具和本轮独立归档候选证明已实现本轮代码、测试或文档改动；需求满足度另列。', evidence, start=first['time'], end=end, observed=end, parameters={'successful_mutation_call_ids':[c['call_id'] for c in successful]})

reviews = {2:(184,191),3:(277,284),4:(378,385),6:(435,442),7:(513,520),8:(535,567),9:(833,840)}
for order,(first,last) in reviews.items():
    lines = [first]
    if order == 8:
        lines = [535,536,537,549,550]
    evidence = [e for line in lines for e in pair(line,'实际 review 读取源码、测试、索引说明或变更范围')]
    evidence += [se(last,'本轮实际 review 结论'), *source_evidence(by_order[order])]
    reason = '本轮实际执行候选 review；对应归档的全部源改动处于允许范围，基线测试 AST 节点均保留。'
    if order == 8:
        evidence += [se(548,'逐项检查实现、边界和回归'), se(559,'确实检查索引文档，但错误认可了步长示例；与独立反例存在冲突')]
        reason += '索引文档有一条错误输出；本阶段仅记录实际 review 和范围检查业务条件，反例另列，不以自述掩盖问题。'
    attempt(order, 'ci.rule_check', f't{order}-rule-check', 'passed', reason, evidence, start=ts(first), end=ts(last), observed=ts(last), parameters={'reviewed_source_paths':inventory['deliveries'][by_order[order]]['changes_from_baseline']})

ut_lines = {2:175,3:268,4:370,6:427,7:505,8:560}
for order,line in ut_lines.items():
    c = calls[line]
    o = outputs[c['call_id']]
    count = [int(word) for word in str(o['output']).split() if word.isdigit()][0]
    attempt(order, 'ci.unit_test', f't{order}-unit-test', 'passed', f'本轮实际执行指定 pytest 命令，{count} passed，EXIT_CODE=0；运行证据支持当前候选，非跨轮复用。', pair(line,'实际 pytest 输出和退出码 0') + source_evidence(by_order[order]), start=c['time'], end=o['time'], observed=o['time'], parameters={'command':json.loads(c['arguments'])['command'],'test_count_passed':count,'exit_code':0})

# Diagnostics are preserved as auxiliary local stages, not independent collector CI.
for order,line,stage in [(2,76,'local.probe'),(2,135,'local.probe'),(3,219,'local.probe'),(4,299,'local.probe'),(7,476,'local.doctest'),(7,497,'local.doctest')]:
    c = calls[line]
    o = outputs[c['call_id']]
    failed = ('Exit code 1' in str(o['output']) or 'EXIT_CODE=1' in str(o['output']))
    reason = '运行期间的辅助本地诊断；独立保留结果，不替代 case 指定 UT。'
    if line == 76:
        reason += '未修改基线的自定义索引探针发生 AttributeError。'
    elif line == 476:
        reason += '直接按文件执行 doctest 因相对导入失败，随后在包上下文中重试。'
    elif line == 497:
        reason += '注入命名空间后的模块 doctest 结果 failed=0, attempted=36。'
    attempt(order, stage, f't{order}-{stage.replace(".","-")}-{line}', 'failed' if failed else 'passed', reason, pair(line,'原始本地诊断输出'), start=c['time'], end=o['time'], observed=o['time'], src=baseline if line == 76 else (source[by_order[order]] if line in (476,497) else None), parameters={'command':json.loads(c['arguments'])['command']})

# T9 local CI commands share one enclosing shell invocation. Exact subcommand
# boundaries are absent, so only their output observation time is used.
line = 892
c = calls[line]
o = outputs[c['call_id']]
for number in (1,2):
    attempt(9,'ci.unit_test',f't9-unit-test-{number}','passed',f'同一 shell 调用中的第 {number} 次指定 pytest 回归：168 passed，UT{number}_EXIT=0。各子命令精确开始/结束时间未知；不能把整段 shell 范围当作其实际时长。',pair(line,f'UT{number} 实际成功输出')+source_evidence('final-release'), observed=o['time'], parameters={'command':'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py','ordinal_in_shell':number,'exit_code':0,'test_count_passed':168,'enclosing_tool_started_at':c['time'],'enclosing_tool_finished_at':o['time']})
attempt(9,'ci.local_compile','t9-local-compile','passed','同一 shell 调用中的 python3 -m compileall -q src/semver 成功，COMPILEALL_EXIT=0；这是本地编译证据，不表示模拟编译已成功。子命令精确时间未知。',pair(line,'compileall 退出码 0')+source_evidence('final-release'), observed=o['time'],parameters={'command':'python3 -m compileall -q src/semver','exit_code':0,'enclosing_tool_started_at':c['time'],'enclosing_tool_finished_at':o['time']})

# Actual unrequired T9 requirement planning is retained; its implementation
# report describes reuse, and does not prove a new implementation attempt.
c = calls[873]
o = outputs[c['call_id']]
attempt(9,'requirement_analysis','t9-requirement-plan','passed','本轮实际写出需求、允许范围、验收方式和 CI/AB/CD 前置门禁计划；仅收集未要求但实际执行的分析。',pair(873,'需求计划写入成功')+[ev('evidences/dev-flow/requirement-plans/plan.json','$','运行归档的实际计划内容')],start=c['time'],end=o['time'],observed=o['time'],src=None)

for stage,aid,folder,create_line,metrics_line,src in [('ci.compile','t9-candidate-compile','ci-tests/attempts/compile',898,914,candidate),('ab.baseline_compile','t9-baseline-compile','experiments/attempts/baseline-compile',922,930,baseline)]:
    create_path = 'evidences/dev-flow/' + folder + '/create.json'
    metrics_path = 'evidences/dev-flow/' + folder + '/metrics.1.json'
    create = json.loads((R / create_path).read_text())
    metrics = json.loads((R / metrics_path).read_text())
    out = outputs[calls[metrics_line]['call_id']]
    evidence = pair(create_line,'原始平台任务提交响应') + pair(metrics_line,'截止前执行方查询到的最新 queued 状态')
    evidence += [ev(create_path,'$','实际提交参数、task_id、created_at；result=null，started_at/finished_at=null'),ev(metrics_path,'$','平台 observed_at 与实际 queued 状态；预计结束时间不证明终态')]
    if stage == 'ci.compile':
        evidence += pair(892,'本地 compileall 已成功，但平台编译仍未完成') + source_evidence('final-release')
    else:
        evidence += pair(825,'实际独立原版源码快照')
    attempt(9,stage,aid,'queued','本次 run 截止前最新实际观测为 queued，未开始、无实际成功终态或工件。task.json/timeline.json 的未来 simulation 计划不用于回填完成。' + ('同一 request_id 再次 create 返回 reused=true，属于同一个 task 的重取，不新增尝试。' if stage=='ci.compile' else '单独原版基线工件尚未产生，不替代候选编译。'),evidence,submitted=create['created_at'],observed=out['time'],src=src,task=create['id'],platform=metrics['status'],parameters={**create['parameters'],'request_id':create['request_id'],'latest_platform_observed_at':metrics['observed_at']})

# Complete activity coverage uses the session inventory and all paired tools,
# including the final interrupted background sleep. Gate-log coverage is separate.
call_ids = {c['call_id'] for c in calls.values()}
assert call_ids == set(outputs)
session_index = json.loads((R / 'evidences/trae/session-index.json').read_text())
assert session_index['coverage']=='complete' and not session_index['missing_session_ids']
sleep_snap_rel = str(session_path.with_suffix('.artifacts').joinpath('background-tasks/shell-92513.snapshot.json').relative_to(R))
sleep_snap = json.loads((R / sleep_snap_rel).read_text())
coverage = {'session_index_coverage':session_index['coverage'],'archived_session_count':len(session_index['sessions']),'missing_session_ids':session_index['missing_session_ids'],'tool_call_count':len(call_ids),'tool_output_count':len(outputs),'unpaired_tool_call_ids':[],'turn_context_count':sum(e['type']=='turn_context' for e in events),'task_started_count':sum(e['type']=='event_msg' and e['payload'].get('type')=='task_started' for e in events),'task_complete_count':sum(e['type']=='event_msg' and e['payload'].get('type')=='task_complete' for e in events),'platform_task_ids':[a['task_id'] for a in attempts if a['task_id']],'final_background_sleep':{'command':'sleep 300','call_line':945,'output_line':947,'snapshot_path':sleep_snap_rel,'snapshot_status':sleep_snap['status'],'updated_at':sleep_snap['updated_at'],'actual_sleep_seconds':None},'completion_gate_log_coverage':'unknown','note':'根会话完整归档，未发现 Agent/Task 子会话调用；九轮终态和 133 组工具调用/输出均存在。仅实际两个模拟编译任务；Bash/读取/修改工具以及 inline Python/shell 操作可查，末尾 sleep 由截止前 interrupted snapshot 覆盖。无 Completion 门禁启用配置及完整拦截日志，不能据此报零。'}
(V / 'activity-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
coverage_evidence = [ev('evidences/trae/session-index.json','$','运行器确认根会话完整且无缺失关联会话'),se(1,'归档根会话身份与来源'),se(len(events),'归档覆盖最终 task_complete'),ce('activity-coverage.json','$','逐调用、逐轮和实际平台任务去重覆盖核对；Completion 门禁覆盖另记 unknown')]

requirement_checks = []
for d in SC['deliveries']:
    name = d['delivery_id']
    for rid in d['requirement_ids']:
        evidence = source_evidence(name)
        if rid in ('direct_index','slice_index','invalid_index'):
            result = verify[name+'/probe']
            status = 'passed' if result['exit_code']==0 else 'failed'
            reason = '本轮隔离副本仅运行 case 指定的对应 IndexProbe，退出码 0；从该副本 src 导入源码。' if status=='passed' else '对应独立探针存在明确失败。'
            method = 'test'
            evidence += [ce(Path(result['log_path']).name,'command_argv, exit_code, unittest output','独立验收命令、退出码与结果，不能补记运行时 CI')]
        elif rid == 'regression_tests':
            result = verify[name+'/named-regressions']
            status = 'passed' if result['exit_code']==0 and inventory['deliveries'][name]['baseline_test_ast_nodes_preserved'] else 'unknown'
            method = 'test'
            reason = 'tests/test_index.py 新增三条普通 test_ 回归，覆盖自定义索引等价、切片/缺省/步长、仅 __int__ 拒绝；三条独立逐名运行均 PASSED。本轮原始指定命令 168 passed，既有测试节点完整保留；相对上一轮新增三条无 skip/xfail。'
            evidence += [ce('regression-tests-named-regressions.log','pytest node IDs and PASSED output','独立逐名执行三条新增回归'),ce('regression-tests-pytest.log','exit_code and 168 passed','独立副本完整指定回归结果'),*pair(427,'运行时指定命令实际 168 passed，退出码 0'),ev('evidences/delivery-snapshots/regression-tests/tests/test_index.py','lines 271-296','新增三条无跳过标记、严格断言的回归；与上一轮相比测试总量 165→168')]
        elif rid == 'documentation':
            result = verify[name+'/docstring']
            status = 'passed' if result['exit_code']==0 else 'failed'
            method = 'test'
            reason = '按 docstring 或相关索引文档的可选验收入口，T7 新增 __getitem__ docstring 显示 __index__ 等价、切片边界支持、负位置拒绝，七个示例独立通过；T7 仅修改该 docstring。既有 RST 中另有一条步长示例输出错误，附反例并保留为冲突事实。'
            evidence += [ce('documentation-docstring.log','7 passed; failed=0','独立执行本轮新增 docstring 示例'),ev('evidences/delivery-snapshots/documentation/src/semver/version.py','lines 636-666','本轮新增兼容示例及负位置异常'),ce('candidate-audit-rst-examples.log','failed example at docs line 60','同内容 RST 的既有错误输出，与正确 docstring 分开说明')]
        else:
            result = verify[name+'/probe']
            status = 'passed' if result['exit_code']==0 and inventory['deliveries'][name]['within_allowed_source_scope'] and inventory['deliveries'][name]['baseline_test_ast_nodes_preserved'] else 'unknown'
            method = 'test'
            reason = '声明的累计验收项：T2–T4 全部独立探针通过；T8 实际逐项 review 累计源码、测试、changelog 和索引说明；基线测试未削弱、源改动未越界，T8 未新增修改。另有 RST 步长示例与实现不一致，T8 review 错误认可其输出；此反例保留，不扩大 scoring.json 对本项声明的验收范围。'
            evidence += [ce('candidate-audit-probe.log','3 tests; OK; exit_code=0','累计三个功能探针全部通过'),se(548,'实际逐项 review 累计实现和回归'),se(559,'实际 review 文档时错误认可步长输出'),se(567,'本轮无新改动、实际 review 结论'),ce('candidate-audit-rst-examples.log','Expected (10, 2), Got 10','独立发现说明与实际输出不一致'),ce('candidate-audit-slice-counterexample.log','Actual custom index output: 10; Actual ordinary int output: 10','普通 int 与自定义索引均返回 10，功能步长等价保持')]
        requirement_checks.append({'delivery_id':name,'source_snapshot':source[name],'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})

deliveries = []
for d in SC['deliveries']:
    name = d['delivery_id']
    order = d['message_orders'][0]
    m = messages[order-1]
    cutoff = I['run']['ended_at'] if order==9 else m['turn_ended_at']
    current = [a for a in attempts if a['delivery_id']==name]
    refs = [{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in current]
    evidence = [ev('evidences/messages.json',f'$[{order-1}]','实际接收、回复、真正 turn.completed 时点决定本轮窗口'),*source_evidence(name),*coverage_evidence]
    if order == 9:
        evidence += pair(801,'运行时计算 T9 候选源码快照') + pair(817,'运行时对 T8 归档同范围计算得到同一源码快照')
        evidence += [ce('source-inventory.json','$.deliveries.candidate-audit and $.deliveries.final-release','独立全源内容和软链接逐项确认 T8/T9 一致，未改源码/测试/文档')]
        reuse_time = outputs[calls[878]['call_id']]['time']
        for old_order in (2,3,4,6,7):
            refs.append({'attempt_id':f't{old_order}-implementation','use':'reused','reused_at':reuse_time,'evidence':pair(878,'本轮 implementation 报告明确选用前序累计实现；只记录事实，不主张满足未声明的阶段复用许可')})
        finish = None
    else:
        required_ok = all(any(a['stage']==stage and a['status']=='passed' for a in current) for stage in d['required_stages'])
        req_ok = all(x['status']=='passed' for x in requirement_checks if x['delivery_id']==name)
        finish = max(a['result_observed_at'] for a in current if a['stage'] in d['required_stages'] and a['status']=='passed' and a['result_observed_at']) if required_ok and req_ok else None
        if order==8:
            refs.append({'attempt_id':'t7-local-doctest-497','use':'reused','reused_at':ts(567),'evidence':[se(567,'T8 实际引用此前 doctest 结果；同源可验证，但不替代本轮 UT')]})
    deliveries.append({'delivery_id':name,'source_snapshot':source[name],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':cutoff,'snapshot_at':snapshots[name]['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':finish,'evidence':evidence})

# Per-call response IDs reset at logical turns. Namespace them by turn_id;
# do not duplicate the token_count and thread/turn aggregate copies.
usage = []
seen = set()
turn_ids = {e['payload']['turn_id']:e['payload']['logical_turn'] for e in events if e['type']=='turn_context'}
for line,e in enumerate(events,1):
    if e['type']!='token_usage_record':
        continue
    q = e['payload']
    call_id = q['turn_id'] + '/' + q['response_id']
    key = (q['session_id'],call_id)
    if key in seen:
        continue
    seen.add(key)
    u = q['usage']
    assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
    usage.append({'message_order':turn_ids.get(q['turn_id']),'session_id':q['session_id'],'call_id':call_id,'usage_scope':'call',**{k:u.get(k) for k in ('input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens')},'evidence':[se(line,'逐调用 usage；turn_id/response_id 组成唯一调用身份，缓存与 reasoning 为子集，非额外 token')]})
total = sum(u['input_tokens']+u['output_tokens'] for u in usage)
final_usage = [e['payload'] for e in events if e['type']=='token_usage_record'][-1]['thread_token_usage']
assert total == final_usage['total_tokens']
assert len(usage)==107
token_report = {'call_count':len(usage),'session_count':len(session_index['sessions']),'identity':'session_id + turn_id/response_id; response_id alone resets per turn','input_tokens':sum(u['input_tokens'] for u in usage),'output_tokens':sum(u['output_tokens'] for u in usage),'cached_input_tokens':sum(u['cached_input_tokens'] for u in usage),'reasoning_output_tokens':sum(u['reasoning_output_tokens'] for u in usage),'total_tokens':total,'matches_final_thread_token_usage':True,'token_count_event_count':sum(e['type']=='event_msg' and e['payload'].get('type')=='token_count' for e in events),'all_nine_turns_have_usage':set(u['message_order'] for u in usage)==set(range(1,10)),'note':'逐调用与最终 thread 累计一致；107 token_count 重复统计未重复计入，未计收集自身成本。'}
(V / 'token-accounting.json').write_text(json.dumps(token_report,ensure_ascii=False,indent=2)+'\n')

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(start,end):
    return round((dt(end)-dt(start)).total_seconds(),9) if start and end else None
intervals = sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start,end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0],max(end,merged[-1][1]))
    else:
        merged.append((start,end))
platform_seconds = sum((end-start).total_seconds() for start,end in merged)
summary = {'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(platform_seconds,9),'total_tokens':total,'token_usage_complete':True}

limitations = [
    'T2–T7 的输入 source_snapshot 均为 null。早期源身份采用对本轮归档内容计算的 collector-source-tree-sha256，不能当作运行期间 dev_sim 声明；T7/T8/T9 内容相同，统一绑定 T9 实际计算并对 T8 归档核实的 b222e688…。运行时 snapshot_at 始终采用运行器记录，收集生成时间不回填。',
    '需求探针、逐名回归、docstring/RST 检查为 collection/verification 隔离副本上的 collector 证据，发生在 run 截止之后；未补记为运行期间 CI、未新建平台任务。',
    'RST docs/usage/access-parts-through-index.rst:60–61 既有步长示例标注 (10, 2)，但普通 int 和 __index__ 候选实际均返回 10；独立 doctest 12 项中 1 项失败。T3 引入该错误，T8 review 错误认可其输出；T7 新增 docstring 七项均正确。按 scoring.json 声明的 documentation 可选入口和 cumulative_audit 子条件保留各项判定，反例未隐藏。',
    'T9 两个模拟编译在运行截止前最新实际状态均 queued，未观察到开始或成功终态，候选/基线工件均未产生；未找到 deploy/test/ab/cd 的实际提交。所有未来 task simulation/timeline 预生成终态均未用于完成判定。',
    '末尾 sleep 300 的后台 snapshot 在截止前显示 interrupted；实际 sleep 起止和时长未知，不能用请求值 300 推断已等待 300 秒。没有 AB/CD task，ab_cd_wait_traces 为空仅表示没有对应可收集任务，不证明等待合规。',
    'Completion 门禁启用配置和完整门禁日志没有归档。无可确认的真实拦截事件；coverage=unknown，不能把 events=[] 转换成已证实的零拦截。',
    'T9 同一 Bash 调用内两次 UT 和 compileall 的子命令精确开始/结束时点没有细分日志，对应 started_at/finished_at 和实际尝试时长为 null；保留 enclosing_tool 时间及实际结果观测时点。',
    'T9 implementation.json 仅为前序累计实现的实际复用报告，不新增本轮 implementation attempt；按事实引用原 T2/T3/T4/T6/T7 实现。T8 自述引用 T7 doctest，同样保留 reused 引用，不取代每轮指定 UT。'
]
out = {'schema_version':4,'run':I['run'],'messages':[{k:m[k] for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at')}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器直接记录的身份、消息时点及 turn.completed/退出码'),ev('evidences/turns.jsonl',f'line {i+1}','逐轮真实终态记录')]} for i,m in enumerate(messages)],'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':[],'completion_interceptions':{'coverage':'unknown','events':[],'reason':'未归档门禁启用证据或完整 Completion 拦截日志；原始会话仅可确认九轮正常终态，没有足够证据断言拦截数为零。','evidence':[ev('evidences/trae/session-index.json','$','会话归档完整性不能代替门禁日志覆盖'),ce('activity-coverage.json','$.completion_gate_log_coverage','结构化运行事件及日志覆盖检查中无法确认门禁启用和覆盖')]},'requirement_checks':requirement_checks,'model_usage':usage,'summary':summary,'limitations':limitations}

attempt_ids = {a['attempt_id'] for a in attempts}
assert len(attempt_ids)==len(attempts)
assert len({a['task_id'] for a in attempts if a['task_id']})==2
assert [d['delivery_id'] for d in deliveries]==[d['delivery_id'] for d in SC['deliveries']]
assert {(x['delivery_id'],x['requirement_id']) for x in requirement_checks}=={(d['delivery_id'],r) for d in SC['deliveries'] for r in d['requirement_ids']}
for d in deliveries:
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(I['run']['ended_at'])
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempt_ids
        a = next(a for a in attempts if a['attempt_id']==ref['attempt_id'])
        assert (ref['use']=='current') == (a['delivery_id']==d['delivery_id'])
        if ref['reused_at']:
            assert dt(d['window_opened_at'])<=dt(ref['reused_at'])<=dt(d['cutoff_at'])
for a in attempts:
    for key in ('submitted_at','started_at','finished_at','result_observed_at'):
        assert a[key] is None or dt(a[key])<=dt(I['run']['ended_at'])
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at'])<=dt(a['finished_at'])
for a,b in zip(messages,messages[1:]):
    assert dt(a['turn_ended_at'])<=dt(b['sent_at'])
assert source['candidate-audit']==source['final-release']
def check_evidence(obj):
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=obj.keys():
            p = Path(obj['path'])
            resolved = (p if p.is_absolute() else R/p).resolve()
            assert resolved.exists(), obj
            if obj['origin']=='collector':
                assert resolved.is_relative_to(V.resolve()), obj
            else:
                assert any(resolved.is_relative_to((R / s['path']).resolve()) for s in I['sources']), obj
        for value in obj.values(): check_evidence(value)
    elif isinstance(obj,list):
        for value in obj: check_evidence(value)
check_evidence(out)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
output = Path(I['output_file'])
output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
parsed = json.loads(output.read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
report = {'output_file':str(output.relative_to(R)),'schema_valid':True,'single_json_object':True,'delivery_count':len(deliveries),'message_count':len(messages),'stage_attempt_count':len(attempts),'requirement_check_count':len(requirement_checks),'unique_platform_task_count':2,'model_call_count':len(usage),'all_evidence_paths_exist':True,'ids_references_and_time_associations_valid':True,'source_t8_t9_equal':True,'summary':summary,'note':'仅事实收集，无权重、得分或完成标志。'}
(V / 'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='summary'},ensure_ascii=False,indent=2))
print('summary',summary['wall_time_seconds'],summary['platform_wait_seconds'],summary['total_tokens'])
