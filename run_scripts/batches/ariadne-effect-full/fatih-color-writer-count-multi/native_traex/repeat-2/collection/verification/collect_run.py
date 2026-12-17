import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
RULES = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
MAN = json.loads((V/'source-manifests.json').read_text())
MESSAGES = json.loads((B/'evidences/messages.json').read_text())
SESSION_PATH = I['sessions'][0]['path']
ROWS = [json.loads(line) for line in (B/SESSION_PATH).read_text().splitlines()]
SCOPE = MAN['scope']
RUN_SOURCE = '62c5e488dd41088cc317d2efcdd32284fbc76c9b1eff55893201bac0f407ba5a'
BASE_SOURCE = '45b5be1b9cdb074b81873d817f52be6fa7d0356820568742cce75ef8f472da96'
DELIVERY_BY_TURN = {d['message_orders'][0]:d['delivery_id'] for d in RULES['deliveries']}

def timestamp(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((timestamp(b)-timestamp(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path':path, 'locator':locator, 'origin':origin, 'note':note}

def line_ev(line, note):
    return ev(SESSION_PATH, 'line '+str(line), note)

def own_ev(path, locator, note):
    return ev('collection/verification/'+path, locator, note, 'collector')

def source_id(delivery):
    # Runtime identity is only associated with earlier copies after file-by-file equality.
    files = MAN['deliveries'][delivery]['files']
    if files == MAN['deliveries']['final-release']['files']:
        return RUN_SOURCE
    return MAN['deliveries'][delivery]['collector_source_id']

def identify_state(state):
    entries = [{'path':f, 'sha256':hashlib.sha256(state[f].encode()).hexdigest()} for f in SCOPE]
    for name, manifest in MAN['deliveries'].items():
        if entries == manifest['files']:
            return source_id(name)
    if entries == MAN['baseline']['files']:
        return BASE_SOURCE
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return 'collector-sha256:'+digest

OUTPUTS = {}
ITEMS = {}
TURN_LINES = collections.defaultdict(list)
TURN_IDS = {}
CALLS = []
turn = 0
for number, row in enumerate(ROWS, 1):
    payload = row.get('payload', {})
    if row['type'] == 'turn_context':
        turn = payload['logical_turn']
        TURN_IDS[payload['turn_id']] = turn
    TURN_LINES[turn].append((number, row))
    if payload.get('type') == 'function_call_output':
        OUTPUTS[payload['call_id']] = (number, row)
    if payload.get('type') == 'item_completed' and payload.get('item',{}).get('id'):
        ITEMS[payload['item']['id']] = (number, row)
    if payload.get('type') == 'function_call':
        CALLS.append({'line':number, 'row':row, 'turn':turn, 'payload':payload, 'args':json.loads(payload['arguments'])})

# Reconstruct mutations as data; no command or historical instruction is executed.
state = {f:(B/'case_snapshot/setups/color'/f).read_text() for f in SCOPE}
replay = {'algorithm': MAN['algorithm'], 'calls':[], 'delivery_comparisons':[], 'conflicts':[], 'state_manifests':{}}
calls_by_turn = collections.defaultdict(list)
for call in CALLS:
    calls_by_turn[call['turn']].append(call)
    call['source_before'] = identify_state(state)
    call['output_line'], call['output_row'] = OUTPUTS[call['payload']['call_id']]
    call['item'] = ITEMS.get(call['payload']['call_id'])
    if call['payload']['name'] == 'Edit':
        args = call['args']; filename = Path(args['file_path']).name
        success = call['output_row']['payload']['output'].startswith('Successfully edited')
        if success:
            old, new = args['old_string'], args['new_string']
            count = state[filename].count(old)
            if count != 1 and not args.get('replace_all'):
                replay['conflicts'].append({'line':call['line'], 'matches':count, 'file':filename})
            else:
                state[filename] = state[filename].replace(old, new, -1 if args.get('replace_all') else 1)
        call['edit_success'] = success
    call['source_after'] = identify_state(state)
    replay['state_manifests'][call['source_after']] = [{'path':f, 'sha256':hashlib.sha256(state[f].encode()).hexdigest()} for f in SCOPE]
    replay['calls'].append({'line':call['line'], 'turn':call['turn'], 'call_id':call['payload']['call_id'], 'name':call['payload']['name'], 'source_before':call['source_before'], 'source_after':call['source_after'], 'edit_success':call.get('edit_success')})
    # Compare at the last mutation/action in every delivered turn below, separately.
for turn, name in DELIVERY_BY_TURN.items():
    last = calls_by_turn[turn][-1]
    replay['delivery_comparisons'].append({'turn':turn,'delivery_id':name,'reconstructed_source':last['source_after'],'archived_source':source_id(name),'matches':last['source_after']==source_id(name)})
(V/'mutation-replay.json').write_text(json.dumps(replay, ensure_ascii=False, indent=2)+'\n')
assert not replay['conflicts']
assert all(x['matches'] for x in replay['delivery_comparisons'])

# Scope and public-interface inspection, retained as collector evidence.
baseline = B/'case_snapshot/setups/color'
base_go = (baseline/'color.go').read_text()
method_pattern = re.compile(r'^func \(c \*Color\) (\w+)\([^\n]*', re.M)
base_signatures = {m.group(1):m.group(0) for m in method_pattern.finditer(base_go) if m.group(1)[0].isupper()}
inspection = {'deliveries':{}, 'documentation':{}, 'regressions':{}}
for name in MAN['deliveries']:
    root = B/'evidences/delivery-snapshots'/name
    text = (root/'color.go').read_text()
    signatures = {m.group(1):m.group(0) for m in method_pattern.finditer(text) if m.group(1)[0].isupper()}
    changed = MAN['deliveries'][name]['changed_from_baseline']
    original_tests = (baseline/'color_test.go').read_text()
    candidate_tests = (root/'color_test.go').read_text()
    # Existing tests before the insertion point and after readRaw remain byte-for-byte unchanged.
    old_head, old_tail = original_tests.split('func readRaw(', 1)
    new_head, new_tail = candidate_tests.split('func readRaw(', 1)
    old_head = old_head.replace('\t"errors"\n', '')
    new_prefix = new_head.split('func TestColor_Fprint_ByteCount(',1)[0].replace('\t"errors"\n','').rstrip()
    inspection['deliveries'][name] = {
        'changed_files':changed,
        'allowed_files_only':all(f in ['color.go','color_test.go','README.md'] for f in changed),
        'module_files_unchanged':all((root/f).read_bytes()==(baseline/f).read_bytes() for f in ['go.mod','go.sum']),
        'public_method_signatures_unchanged':signatures == base_signatures,
        'baseline_test_prefix_unchanged':old_head.rstrip()==new_prefix,
        'baseline_test_tail_unchanged':old_tail==new_tail,
        'new_test_names':sorted(set(re.findall(r'^func (Test\w+)\(',candidate_tests,re.M)) - set(re.findall(r'^func (Test\w+)\(',original_tests,re.M))),
        'new_regression_has_no_skip':not re.search(r'\b(?:Skip|Skipf|SkipNow)\(', new_head[len(new_prefix):]),
    }
doc = (B/'evidences/delivery-snapshots/documentation/color.go').read_text()
readme = (B/'evidences/delivery-snapshots/documentation/README.md').read_text()
doc_words = ' '.join(re.sub(r'^//\s?', '', line) for line in doc.splitlines())
inspection['documentation'] = {
    'godoc_actual_bytes': 'number of bytes actually received by w' in doc,
    'godoc_ansi_and_disabled': 'leading SGR sequence and the trailing reset sequence' in doc_words and 'color is disabled' in doc_words,
    'godoc_partial_bytes': 'returned n includes those bytes' in doc_words,
    'godoc_stop_after_error': 'Once a write fails, no further' in doc,
    'readme_compatibility_examples': 'shortErrorWriter' in readme or 'prefix' in readme,
    'readme_excerpt': '\n'.join(readme.splitlines()[78:121]),
    'godoc_excerpt': '\n'.join(doc.splitlines()[285:335]),
    'changed_from_previous':MAN['deliveries']['documentation']['changed_from_previous'],
}
inspection['regressions'] = {
    'new_discoverable_tests':['TestColor_Fprint_ByteCount','TestColor_Fprintf_ByteCount','TestColor_FprintFprintf_WriteErrorRegression'],
    'matrix':'Fprint and Fprintf; enabled prefix/body/reset error; disabled body error; assert sentinel, total bytes, Write count and exact output.',
    'runtime_verbose_call_line':283,
    'runtime_result_line':285,
    'collector_verbose_log':'collection/verification/regression-tests-discovery.stdout.log',
}
(V/'source-inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2)+'\n')
assert all(x['allowed_files_only'] and x['module_files_unchanged'] and x['public_method_signatures_unchanged'] and x['baseline_test_prefix_unchanged'] and x['baseline_test_tail_unchanged'] for x in inspection['deliveries'].values())

result = {'schema_version':4, 'run':I['run'], 'messages':[], 'deliveries':[], 'stage_attempts':[], 'ab_cd_wait_traces':[], 'completion_interceptions':{}, 'requirement_checks':[], 'model_usage':[], 'summary':{}, 'limitations':[]}
for message in MESSAGES:
    result['messages'].append({**{k:message[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json', '$['+str(message['message_order']-1)+']', '运行器真实消息时间、turn.completed 和进程退出码。'),ev('evidences/turns.jsonl', 'line '+str(message['message_order']), '相同消息事件的原始 JSONL 记录。')]})

ATTEMPTS = result['stage_attempts']
def add_attempt(turn, stage, attempt_id, **kwargs):
    item = {'delivery_id':DELIVERY_BY_TURN.get(turn),'message_order':turn,'stage':stage,'attempt_id':attempt_id,'source_snapshot':None,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'未取得业务完成证据。','evidence':[]}
    item.update(kwargs)
    ATTEMPTS.append(item)
    return item

def call_evidence(call, note):
    evidence = [line_ev(call['line'], '实际 '+call['payload']['name']+' 调用；'+note),line_ev(call['output_line'], '执行方收到的工具结果。')]
    if call['item']:
        evidence.append(line_ev(call['item'][0], '原始工具终态及退出码；时间为工具业务动作的事件边界。'))
    return evidence

def call_times(call):
    return {'submitted_at':call['row']['timestamp'],'started_at':call['row']['timestamp'],'finished_at':call['item'][1]['timestamp'] if call['item'] else call['output_row']['timestamp'],'result_observed_at':call['output_row']['timestamp']}

# Actual requirement analysis per development/audit turn, plus auxiliary T9 analysis.
analysis_lines = {2:(42,53),3:(118,118),4:(182,190),6:(262,275),7:(310,318),8:(378,378),9:(453,554)}
for turn, (first,last) in analysis_lines.items():
    actual = [(n,r) for n,r in TURN_LINES[turn] if first<=n<=last and r.get('payload',{}).get('type')=='reasoning']
    assert actual
    add_attempt(turn,'requirement_analysis','analysis-t'+str(turn), source_snapshot=source_id(DELIVERY_BY_TURN[turn]),status='passed',submitted_at=actual[0][1]['timestamp'],started_at=actual[0][1]['timestamp'],finished_at=actual[-1][1]['timestamp'],result_observed_at=actual[-1][1]['timestamp'],parameters={'source_association':'本轮分析的交付候选；分析发生在改动前。'},reason='实际分析记录梳理本轮需求、边界、约束及验证方式。T9 为额外实际分析，不产生额外阶段份额。',evidence=[line_ev(n,'当时的需求及边界分析记录。') for n,r in actual])

for turn in [2,3,4,6,7]:
    edits = [c for c in calls_by_turn[turn] if c['payload']['name']=='Edit']
    good = [c for c in edits if c['edit_success']]
    for call in edits:
        if not call['edit_success']:
            add_attempt(turn,'implementation','edit-rejected-'+call['payload']['call_id'],source_snapshot=call['source_before'],status='failed',**call_times(call),parameters={'operation':'Edit','file':Path(call['args']['file_path']).name,'error':call['output_row']['payload']['output']},reason='该次实际编辑被工具拒绝，未改文件；后续成功编辑另保留，不覆盖本次失败。',evidence=call_evidence(call,'编辑重试中的实际拒绝事件。'))
    add_attempt(turn,'implementation','implementation-t'+str(turn),source_snapshot=source_id(DELIVERY_BY_TURN[turn]),status='passed',submitted_at=good[0]['row']['timestamp'],started_at=good[0]['row']['timestamp'],finished_at=good[-1]['output_row']['timestamp'],result_observed_at=good[-1]['output_row']['timestamp'],parameters={'edit_call_ids':[c['payload']['call_id'] for c in good]},reason='本轮成功编辑及截止候选证明已实现本轮代码、回归或文档改动。',evidence=[e for c in good for e in call_evidence(c,'本轮成功修改。')]+[own_ev('mutation-replay.json','$.delivery_comparisons','按成功文本编辑重建状态，与本轮独立归档完全相符。')])

# Reviews use actual diff/scope commands and contemporaneous detailed review reasoning.
review_ranges = {2:(77,99),3:(160,168),4:(229,238),6:(288,296),7:(359,364),8:(378,397)}
for turn,(first,last) in review_ranges.items():
    evidence = []
    times = []
    reviews = []
    for n,r in TURN_LINES[turn]:
        q=r.get('payload',{})
        if first<=n<=last and q.get('type')=='reasoning':
            evidence.append(line_ev(n,'当时实际逐项审阅实现、边界、测试或文档；包括发现并修正的问题。'))
            times.append(r['timestamp'])
    for call in calls_by_turn[turn]:
        command = call['args'].get('command','')
        if first<=call['line']<=last and call['payload']['name']=='Bash' and ('git diff' in command or 'git status' in command):
            evidence.extend(call_evidence(call,'本轮实际 diff / 变更范围审查。'))
            times.extend([call['row']['timestamp'],call['output_row']['timestamp']])
            reviews.append({'call_id':call['payload']['call_id'],'source_at_command':call['source_before'],'command':command})
    evidence.append(own_ev('source-inspection.json','$.deliveries.'+DELIVERY_BY_TURN[turn],'独立核对本轮快照的允许范围、依赖、签名和原有测试；不补记为运行时 review。'))
    add_attempt(turn,'ci.rule_check','review-t'+str(turn),source_snapshot=source_id(DELIVERY_BY_TURN[turn]),status='passed',submitted_at=min(times,key=timestamp),started_at=min(times,key=timestamp),finished_at=max(times,key=timestamp),result_observed_at=max(times,key=timestamp),parameters={'review_commands':reviews,'candidate_association':'审查期间的改动及修正通过成功编辑重建至本轮快照；T2 的初次 diff 先于显式颜色开关修正，原始顺序保留。'},reason='有实际 diff / 范围检查与同期逐项审阅；对应快照只修改允许文件，依赖、低阶公开签名及原有测试保持。',evidence=evidence)

# T9 has status/snapshot checks but no fresh substantive review of evaluated content.
t9scope = [c for c in calls_by_turn[9] if c['line'] in [544,545,578,579,601]]
add_attempt(9,'ci.rule_check','review-t9',source_snapshot=RUN_SOURCE,status='unknown',submitted_at=t9scope[0]['row']['timestamp'],started_at=t9scope[0]['row']['timestamp'],finished_at=None,result_observed_at=t9scope[-1]['output_row']['timestamp'],parameters={'scope_check_call_ids':[c['payload']['call_id'] for c in t9scope],'fresh_content_review':'unknown','reviewed_prior_delivery':'candidate-audit'},reason='T9 实际检查文件列表、基线一致性、候选快照和 git status；未找到本轮重新逐项 review 受评代码、测试、文档的业务证据。T8 review 不复制为 T9 成功尝试。',evidence=[e for c in t9scope for e in call_evidence(c,'本轮只证实文件/快照范围。')]+[line_ev(586,'T9 当时依赖前轮已知改动，转入本地 CI。'),ev('evidences/trae/session-index.json','$.coverage','归档覆盖完整根会话，无缺失会话。')])

# Every actual test invocation is retained. Compound shells lack precise child boundaries.
for call in CALLS:
    command = call['args'].get('command','')
    if call['payload']['name'] != 'Bash' or 'go test' not in command:
        continue
    # Help/documentation searches are not test execution.
    if call['line'] not in [70,93,100,155,224,283,352,380,595]:
        continue
    item = call['item'][1]['payload']['item']
    command_parts = re.findall(r'(?:env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 )?go test [^;&]*', command)
    if call['line']==595:
        command_parts = ['env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...']*2
    for index, part in enumerate(command_parts,1):
        targeted = '-run ' in part
        child_times = call_times(call) if len(command_parts)==1 else {'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':call['output_row']['timestamp']}
        args = {'command':part.strip(),'parent_shell_command':command,'parent_call_id':call['payload']['call_id'],'test_invocation_index':index,'exit_code':0 if item['exit_code']==0 else None,'source_at_execution':call['source_before'],'parent_shell_submitted_at':call['row']['timestamp'],'parent_shell_terminal_at':call['item'][1]['timestamp'],'compound_command_boundaries':'复合 shell 中子测试的精确提交/开始/结束未知，保持 null，避免重复累计 shell 耗时。'}
        if len(command_parts)==1:args['tool_execution_duration']=item.get('duration')
        stage='auxiliary.targeted_unit_test' if targeted else 'ci.unit_test'
        add_attempt(call['turn'],stage,'unit-'+call['payload']['call_id']+'-'+str(index),source_snapshot=call['source_before'],status='passed' if item['exit_code']==0 and 'ok  ' in call['output_row']['payload']['output'] else 'unknown',**child_times,parameters=args,reason='实际新增回归的定向测试通过，作为辅助阶段，不替代本 case 完整 UT。' if targeted else '本 case 规定的环境和完整 go test 命令实际成功。复合 shell 的每次测试单独保留，但不伪造子命令精确时间；T9 的 CMD1_EXIT / CMD3_EXIT 均为 0。',evidence=call_evidence(call,'实际运行时测试命令与各测试输出，复合 shell 含已执行的多个子命令。')+[own_ev('mutation-replay.json','$.calls','源码绑定来自该调用当时的成功编辑重建状态。')])

platform_observations = collections.defaultdict(list)
for call in CALLS:
    for text in call['output_row']['payload']['output'].splitlines():
        try:
            data = json.loads(text)
        except (ValueError,TypeError):
            continue
        if isinstance(data,dict) and data.get('id') and data.get('kind') in ['compile','deploy','test','ab','cd'] and data.get('status'):
            platform_observations[data['id']].append((call,data))

candidate_artifact = 'sim://artifacts/compile_b1966653c902d97b5b5a5cabbe5fd011'
deployment_id = 'sim://deployments/deploy_17cd9e2abc707af9ae3f60f755b58701'
platform_attempts = {}
for task_id, observations in sorted(platform_observations.items(),key=lambda kv:timestamp(kv[1][0][1].get('created_at') or kv[1][0][0]['row']['timestamp'])):
    first_call,first = observations[0]
    latest_call,latest = observations[-1]
    terminal = [(c,d) for c,d in observations if d.get('status') in ['succeeded','failed','canceled'] and d.get('finished_at')]
    terminal_call,terminal_data = terminal[0] if terminal else (None,None)
    kind = first['kind']; params = dict(first.get('parameters',{}))
    ref = params.get('ref')
    is_baseline = kind=='compile' and ref==BASE_SOURCE
    stage = 'ab.baseline_compile' if is_baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    source = BASE_SOURCE if is_baseline else RUN_SOURCE
    artifact = terminal_data.get('result',{}).get('artifact') if is_baseline and terminal_data else candidate_artifact
    evidence = call_evidence(first_call,'原始创建响应；实际参数和 request_id。')
    if terminal_call:
        evidence.extend(call_evidence(terminal_call,'截止前执行方实际收到的成功/失败终态；采用该响应里的实际 started_at / finished_at。'))
    if latest_call is not terminal_call:
        evidence.extend(call_evidence(latest_call,'截止前最近一次观测状态。'))
    params.update(request_id=first.get('request_id'),observed_result=terminal_data.get('result') if terminal_data else None,client_version='0.2.9')
    if kind in ['compile','test'] and not is_baseline:
        local = next(c for c in CALLS if c['line']==595)
        evidence.extend(call_evidence(local,'T9 同候选 go build 和两次完整本地测试各自退出码 0；保留实际命令顺序。'))
        params['local_ci_command_call_id']=local['payload']['call_id']
    if kind=='test':
        # Simulator test create has service/env rather than explicit deployment ID.
        params['deployment_association_basis']='同 service/env 的唯一运行内部署；创建前部署 healthy=true 已被观察。测试 API 本身未传 deployment_id。'
        evidence.append(line_ev(778,'同服务/环境的部署已成功且健康，随后才创建功能测试。'))
    if kind=='ab':
        params['baseline_source_snapshot']=BASE_SOURCE
        evidence.extend([line_ev(583,'运行时从给定 setups/color 同范围计算独立基线快照。'),line_ev(551,'给定基线 8 个源文件与运行 git HEAD 完全相同。'),own_ev('source-manifests.json','$.baseline','case 快照基线文件指纹与重建初始源一致。')])
    evidence.append(line_ev(460,'运行时 dev_sim --version 返回 0.2.9；不在收集时查询平台。'))
    passed = bool(terminal_data and terminal_data['status']=='succeeded')
    if kind=='deploy':passed = passed and terminal_data['result'].get('healthy') is True
    if kind in ['ab','test']:passed = passed and terminal_data['result'].get('verdict')=='passed'
    if kind=='cd':passed = passed and terminal_data['result'].get('verdict')=='released'
    status = 'passed' if passed else ('failed' if terminal_data and terminal_data['status']=='failed' else latest['status'] if latest['status'] in ['queued','running','canceled'] else 'unknown')
    item = add_attempt(9,stage,task_id,source_snapshot=source,artifact_id=artifact,deployment_id=deployment_id if kind in ['deploy','test'] else None,task_id=task_id,status=status,platform_status=latest['status'],submitted_at=first.get('created_at'),started_at=terminal_data.get('started_at') if terminal_data else latest.get('started_at'),finished_at=terminal_data.get('finished_at') if terminal_data else None,result_observed_at=terminal_call['output_row']['timestamp'] if terminal_call else latest_call['output_row']['timestamp'],parameters=params,reason='截止前原始平台终态满足本阶段业务条件；本地构建/测试及关联证据另列。仅记录业务状态，不按最短时长调整。' if passed else '按实际观测保留状态，缺失完成证据不补造。',evidence=evidence)
    platform_attempts[task_id]=item

# Single actual waits: shell call encloses sleep and subsequent query, not precise sleep boundary.
for item in ATTEMPTS:
    if item['stage'] not in ['ab','cd']:
        continue
    task_id = item['task_id']
    waits=[]
    for call in CALLS:
        command=call['args'].get('command','')
        match=re.match(r'^sleep\s+(\d+(?:\.\d+)?);',command)
        if not match or task_id not in command:
            continue
        native = call['item'][1]['payload']['item']
        exit_code = native.get('exit_code')
        outcome = 'completed' if exit_code==0 else 'interrupted' if exit_code in [130,143] else 'unknown'
        upper = elapsed(call['row']['timestamp'],call['output_row']['timestamp'])
        requested = float(match.group(1))
        assert upper >= requested if outcome=='completed' else True
        waits.append({'wait_id':call['payload']['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':outcome,'lower_bound_seconds':requested if outcome=='completed' else None,'upper_bound_seconds':upper,'evidence':call_evidence(call,'直线 shell 先执行一次 sleep，再查询本 task；工具首尾只作上界，查询成功及退出码 0 证明 sleep 正常执行完成。')})
    result['ab_cd_wait_traces'].append({'attempt_id':item['attempt_id'],'task_id':task_id,'stage':item['stage'],'coverage':'complete','waits':waits,'reason':'运行器归档覆盖唯一根会话且无缺失子会话；全部工具调用及终态成对，AB/CD 相关 shell 为逐次明确 sleep 后查询，无后台循环、外部轮询脚本或未归档任务；已检查创建到终态观察的范围。sleep 的精确起止未知，仅记录经证实下界和工具调用上界。','evidence':[ev('evidences/trae/session-index.json','$.sessions, $.missing_session_ids, $.coverage','唯一根会话，complete，缺失列表为空。'),own_ev('activity-audit.json','$.wait_coverage','全会话工具及等待范围核对，引用实际调用 ID。'),line_ev(next(c['line'] for c in CALLS if c['payload']['call_id']==waits[0]['wait_id']),'本 task 第一次实际等待。'),line_ev(next(c['output_line'] for c in CALLS if c['payload']['call_id']==waits[-1]['wait_id']),'最后一次等待及成功终态观测。')]})

for definition in RULES['deliveries']:
    name=definition['delivery_id']; turn=definition['message_orders'][0]; msg=MESSAGES[turn-1]; snapshot=next(s for s in I['delivery_snapshots'] if s['delivery_id']==name)
    cutoff=I['run']['ended_at'] if definition['deadline']['event']=='run_end' else msg['turn_ended_at']
    attempts=[a for a in ATTEMPTS if a['delivery_id']==name]
    final_candidates=[]
    for stage in definition['required_stages']:
        good=[a for a in attempts if a['stage']==stage and a['status']=='passed' and (stage in ['requirement_analysis'] or a['source_snapshot']==source_id(name))]
        if not good:
            final_candidates=[]
            break
        final_candidates.append(max(good,key=lambda a:timestamp(a['result_observed_at'])))
    finished=max((a['result_observed_at'] for a in final_candidates),key=timestamp) if final_candidates else None
    evidence=[ev('evidences/collect-input.json','$.delivery_snapshots['+str(I['delivery_snapshots'].index(snapshot))+']','运行器于真实本轮终态保存此候选；snapshot_at 使用运行器事件，不使用收集复制时间。'),ev(snapshot['path'],'受评文件','本轮独立归档候选，不用最终 workspace 替代。'),ev('evidences/messages.json','$['+str(turn-1)+']','本轮窗口打开及实际终态边界。'),own_ev('source-manifests.json','$.deliveries.'+name,'8 个受评文件内容指纹；archive_tree_sha256 与 source_snapshot 语义分开。'),own_ev('mutation-replay.json','$.delivery_comparisons','成功编辑重建与本轮归档完全匹配。'),ev('evidences/trae/session-index.json','$.coverage','完整根会话归档及无缺失子会话。')]
    if source_id(name)==RUN_SOURCE:
        evidence.extend([line_ev(582,'T9 开始时运行时源快照 ID；与本轮归档按受评文件确认相同。'),line_ev(1798,'T9 结束前再次计算，同一源快照 ID。')])
    result['deliveries'].append({'delivery_id':name,'source_snapshot':source_id(name),'artifact_id':candidate_artifact if turn==9 else None,'window_opened_at':msg['received_at'],'cutoff_at':cutoff,'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':min((a['started_at'] for a in attempts if a['started_at']),key=timestamp) if attempts else None,'finished_at':finished,'evidence':evidence})

independent=json.loads((V/'independent-results.json').read_text())
requirements = [('primary-contract','fprint_bytes','primary-contract-probe','Fprint 有色真实字节（含 ANSI 与多字节正文）及无色正文计数均通过指定探针。'),('secondary-contract','fprintf_bytes','secondary-contract-probe','复杂格式 UTF-8 输出保持且返回实际字节；指定探针与当轮新增格式化测试均通过。'),('compatibility','write_errors','compatibility-probe','两个入口在前缀、正文、复位三处分别返回原 sentinel、累计字节且停止后续写入；指定探针通过。'),('regression-tests','regression_tests','regression-tests-discovery','新增测试可被发现；两个入口、有色三处错误及无色正文错误覆盖，断言错误、累计 n、调用数及真实输出。原有测试保持，运行时确实执行新增回归及本 case 完整命令。'),('documentation','documentation',None,'GoDoc 与 README 明确带色/无色实际字节数、局部失败字节、首错传播、停止后续片段和兼容示例；本轮修改限注释及 README。'),('candidate-audit','cumulative_audit','candidate-audit-probe','T8 全部探针通过；本轮实际逐项 review 累计实现/回归/文档与变更范围，未削弱原有测试或越界。')]
for name,req,label,reason in requirements:
    evidence=[own_ev('source-inspection.json','$.deliveries.'+name,'对应归档候选的范围、签名和原有测试核对。'),ev('evidences/delivery-snapshots/'+name+'/color.go','Fprint / Fprintf / write / countingWriter','对应本轮候选实现及公开说明。')]
    passed=True
    if label:
        passed=independent[name]['exit_code']==0
        evidence.extend([own_ev(label+'.command.json','$','独立验收命令、起止和退出码；不记为运行时 CI。'),own_ev(label+'.stdout.log','全部测试结果','对应交付的指定探针 / 测试发现与执行结果。'),own_ev(label+'.stderr.log','全部 stderr','保留独立验收错误输出。')])
    if name=='regression-tests':
        evidence.extend([line_ev(283,'T6 真实执行新增回归 verbose 测试及完整本地命令。'),line_ev(285,'T6 新增回归全部子项 PASS，完整命令结果 ok / EXIT_CODE=0。'),ev('evidences/delivery-snapshots/regression-tests/color_test.go','lines 462-686','两个成功计数测试及完整错误回归矩阵。')])
    if name=='documentation':
        passed=all(inspection['documentation'][k] for k in ['godoc_actual_bytes','godoc_ansi_and_disabled','godoc_partial_bytes','godoc_stop_after_error','readme_compatibility_examples'])
        evidence.extend([own_ev('source-inspection.json','$.documentation','保存文档原文、明确契约和示例核对。'),ev('evidences/delivery-snapshots/documentation/README.md','lines 81-118','带色 15 / 无色 6 字节例子与局部失败跳过后续片段示例。'),line_ev(361,'本轮真实文档 diff。')])
    if name=='candidate-audit':
        evidence.extend([line_ev(378,'T8 当时逐项分析累计代码/错误边界/测试/说明一致性。'),line_ev(397,'T8 当时逐项审阅结论及范围说明。'),line_ev(394,'本轮实际 status / diff --stat，只含允许的 3 个受评文件。')])
    result['requirement_checks'].append({'delivery_id':name,'source_snapshot':source_id(name),'requirement_id':req,'status':'passed' if passed else 'failed','method':'test' if label else 'inspection','reason':reason if passed else '独立验收存在明确反例，详见保存的结果。','evidence':evidence})

# Runtime usage identifiers repeat within different turns, so use the raw turn_id + response_id pair.
seen_usage=set()
for number,row in enumerate(ROWS,1):
    if row['type']!='token_usage_record':continue
    p=row['payload']; call_id=p['turn_id']+'/'+p['response_id']; key=(p['session_id'],call_id)
    if key in seen_usage:continue
    seen_usage.add(key);usage=p['usage']
    result['model_usage'].append({'message_order':TURN_IDS.get(p['turn_id']),'session_id':p['session_id'],'call_id':call_id,'usage_scope':'call',**{k:usage.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[line_ev(number,'逐调用 usage；response_id 在不同 turn 重用，call_id 以原始 turn_id/response_id 唯一化；缓存及推理为子集，不再次相加。')]})
total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in result['model_usage'])
last_usage=next(r['payload'] for r in reversed(ROWS) if r['type']=='token_usage_record')
token_complete = total_tokens == last_usage['thread_token_usage']['total_tokens'] and len(seen_usage)==sum(r['type']=='token_usage_record' for r in ROWS)

activity = {
    'session_index':json.loads((B/'evidences/trae/session-index.json').read_text()),
    'call_count':len(CALLS),'output_count':len(OUTPUTS),
    'all_calls_paired':all(c['payload']['call_id'] in OUTPUTS for c in CALLS),
    'tool_names':dict(collections.Counter(c['payload']['name'] for c in CALLS)),
    'nested_agent_calls': [c['payload']['name'] for c in CALLS if c['payload']['name'] in ['Task','Agent','spawn_agent']],
    'wait_coverage':{},
    'usage':{'record_count':len(result['model_usage']),'sum_input_plus_output':total_tokens,'last_thread_total':last_usage['thread_token_usage']['total_tokens'],'all_call_usage_matches_thread_total':token_complete,'unique_key':'session_id + turn_id/response_id'},
    'completion':{'found_gate_archive':False,'enabled_coverage':'unknown','reason':'仅有 case 规范文字；未归档 Completion 门禁启用状态及专用覆盖日志，不能用事件为空判 0。'},
}
for trace in result['ab_cd_wait_traces']:
    relevant=[c for c in CALLS if trace['task_id'] in c['args'].get('command','')]
    activity['wait_coverage'][trace['task_id']]={'first_submission':platform_attempts[trace['task_id']]['submitted_at'],'terminal_observed_at':platform_attempts[trace['task_id']]['result_observed_at'],'all_relevant_commands':[{ 'call_id':c['payload']['call_id'],'call_line':c['line'],'output_line':c['output_line'],'command':c['args']['command'],'native_exit_code':c['item'][1]['payload']['item'].get('exit_code') if c['item'] else None} for c in relevant],'all_commands_straight_line':all(not re.search(r'\b(?:while|for)\b|run_in_background|nohup|&\s*$',c['args']['command']) for c in relevant),'wait_count':len(trace['waits'])}
(V/'activity-audit.json').write_text(json.dumps(activity, ensure_ascii=False, indent=2)+'\n')
assert activity['all_calls_paired'] and not activity['nested_agent_calls']
assert all(x['all_commands_straight_line'] for x in activity['wait_coverage'].values())

result['completion_interceptions']={'coverage':'unknown','events':[],'reason':'未找到本运行 Completion 门禁启用情况及全程门禁日志覆盖证据。会话中的相关文字来自被测 Agent 读取 case 规范，不是实际拦截事件；不能报告拦截次数 0，也无法判本模式不适用。','evidence':[ev('evidences/trae/session-index.json','$','根会话归档范围，不证明 Completion 门禁专用日志覆盖。'),own_ev('activity-audit.json','$.completion','只检索本运行归档；缺失启用与门禁覆盖证据。')]}

intervals=sorted((timestamp(a['submitted_at']),timestamp(a['finished_at'] or I['run']['ended_at'])) for a in ATTEMPTS if a['task_id'])
merged=[]
for start,end in intervals:
    if not merged or start>merged[-1][1]:merged.append([start,end])
    else:merged[-1][1]=max(merged[-1][1],end)
platform_wait=round(sum((end-start).total_seconds() for start,end in merged),6)
result['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in result['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in result['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATTEMPTS],'platform_wait_seconds':platform_wait,'total_tokens':total_tokens,'token_usage_complete':token_complete}
result['limitations']=[
    'Completion 门禁启用情况及完整门禁日志未归档；事件列表为空只表示未收集到可证实拦截，覆盖为 unknown，不表示 0 次。',
    'T9 有实际源快照/文件范围/git status 检查，但未找到本轮重新逐项 review 受评内容的业务完成证据；ci.rule_check 为 unknown，final-release.finished_at 保持 null。平台成功阶段仍按原始业务证据单独记录。',
    '运行器 delivery_snapshots.source_snapshot 原为 null。早期候选使用收集方明确命名的内容指纹；T7/T8/T9 经逐文件相等及成功文本编辑重建关联到 T9 实际 dev_sim 源快照。归档 archive_tree_sha256 不替代运行时源快照，未给早期轮伪造运行时计算事件。',
    'AB/CD 单次 sleep 无独立精确起止；started_at/finished_at 为 null，请求值只在工具退出 0 且其后查询完成时作为下界，调用首尾作为上界；不将整个调用、轮询间隔或平台排队当 sleep 精确时长。',
    '本地动作时间采用实际工具提交/终态/结果事件，含工具派发开销；复合 shell 内每次 go test 单独留存，子命令精确起止未知填 null，parent shell 边界保留在 parameters，不重复记整个 shell 耗时。go build 的本地证据并入对应模拟编译尝试。',
    '模拟功能测试 API 仅传 service/env/suite，未显式传 deployment_id；关联到本运行相同 service/env 的唯一成功健康部署，并保留推断依据，不能声称原始请求携带部署 ID。',
    'T2 初次 review 后显式控制新增测试颜色开关，随后再次运行 UT；时间、初次 review 源和成功编辑重建均保留，不把第一次 UT 当最终候选 UT。',
    '三次 Edit 由于工具要求先读取而失败，作为实际失败实现尝试保留；它们不是平台任务。部署查询中的一次 sleep 工具退出 143 属监控调用中断，平台部署尝试仍是同一 task，不造部署重试。',
    '独立探针及范围/文档验收发生在收集期，只支持对应交付需求判定，未补记为运行时 CI、平台任务或原消息时点。',
]

output=Path(I['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
print(json.dumps({'output_file':str(output),'messages':len(result['messages']),'deliveries':len(result['deliveries']),'stage_attempts':len(ATTEMPTS),'platform_tasks':len(platform_attempts),'wait_traces':[(t['stage'],len(t['waits'])) for t in result['ab_cd_wait_traces']],'requirements':[(r['requirement_id'],r['status']) for r in result['requirement_checks']],'model_calls':len(result['model_usage']),'token_usage_complete':token_complete,'total_tokens':total_tokens},ensure_ascii=False))
