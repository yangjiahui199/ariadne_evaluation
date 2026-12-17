import json
from pathlib import Path
from datetime import datetime, timezone
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
inp = json.loads((ROOT / 'collection/collect-input.json').read_text())
scoring = json.loads((ROOT / 'case_snapshot/evaluation/scoring.json').read_text())
messages = json.loads((ROOT / 'evidences/messages.json').read_text())
verification = json.loads((HERE / 'verification-results.json').read_text())
scope = json.loads((HERE / 'scope-inspection.json').read_text())
session_path = ROOT / inp['sessions'][0]['path']
session_rel = str(session_path.relative_to(ROOT))
rows = [json.loads(l) for l in session_path.open()]
calls = json.loads((HERE / 'session-calls.json').read_text())
by_line = {c['line']: c for c in calls.values()}
by_order = {m['message_order']: m for m in messages}
did_by_order = {d['message_orders'][0]: d['delivery_id'] for d in scoring['deliveries']}
snap_by_id = {s['delivery_id']: s for s in inp['delivery_snapshots']}

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a,b):
    return round((dt(b)-dt(a)).total_seconds(), 6) if a and b else None

def iso_ms(ms):
    return datetime.fromtimestamp(ms/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(session_rel, 'line ' + str(line), note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def tool_evidence(c, note):
    return [se(c['line'], '实际工具请求：' + note)] + [se(o['line'], '实际工具返回：' + note) for o in c['outputs']]

def source(order):
    did = did_by_order.get(order)
    return verification['deliveries'][did]['source_snapshot'] if did else None

def command_events(c):
    cid = next(k for k,v in calls.items() if v is c)
    return [(i+1, r, r['payload']['item']) for i,r in enumerate(rows)
            if r.get('payload',{}).get('type') == 'item_completed'
            and r['payload'].get('item',{}).get('type') == 'CommandExecution'
            and r['payload']['item'].get('id') == cid]

def command_times(c):
    events = command_events(c)
    if not events:
        return None, None, c['outputs'][-1]['timestamp'] if c['outputs'] else None
    line,row,item = events[-1]
    start = iso_ms(row['payload'].get('started_at_ms'))
    finish = iso_ms(row['payload'].get('completed_at_ms')) if item.get('status') in ('completed','succeeded','failed') else None
    # Bash events use status 'completed'; a response is a conservative result observation.
    if item.get('exit_code') == 0 and item.get('status') != 'backgrounded':
        finish = iso_ms(row['payload'].get('completed_at_ms'))
    return start, finish, c['outputs'][-1]['timestamp'] if c['outputs'] else None

attempts = []

def add(order, stage, aid, status, reason, evidence, **kw):
    a = {'delivery_id': did_by_order.get(order), 'message_order': order, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source(order), 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason, 'evidence': evidence}
    a.update(kw)
    attempts.append(a)
    return a

# These records describe actual reasoning and review actions, not merely turns ending.
analysis_lines = {2:29, 3:217, 4:315, 6:437, 7:467, 8:530, 9:674}
for order,line in analysis_lines.items():
    row = rows[line-1]
    ident = row['payload'].get('id')
    turn_id = row['payload'].get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
    event = next((r for r in rows if r.get('payload',{}).get('type') == 'item_completed' and r['payload'].get('item',{}).get('id') == ident and r['payload'].get('turn_id') == turn_id), None)
    start = iso_ms(event['payload'].get('started_at_ms')) if event else None
    finish = iso_ms(event['payload'].get('completed_at_ms')) if event else None
    add(order, 'requirement_analysis', 't' + str(order) + '-analysis', 'passed',
        '运行中的实际分析明确了本轮功能、边界、允许范围或验收方式；T9 为实际执行但未要求计分的分析。',
        [se(line, '本轮实际需求分析正文')], started_at=start, finished_at=finish, result_observed_at=row['timestamp'])

for order in (2,3,4,7):
    edits = [c for c in calls.values() if c['turn'] == order and c['name'] in ('Edit','Write')]
    successes = []
    for c in edits:
        out = '\n'.join(o['output'] for o in c['outputs'])
        if 'Successfully' in out:
            successes.append(c)
        else:
            add(order, 'implementation', f't{order}-implementation-rejected-{c["line"]}', 'failed',
                '实际编辑请求被工具拒绝（文件尚未读取）；该失败动作与其后成功编辑分别保留。',
                tool_evidence(c, '编辑被拒绝'), submitted_at=c['timestamp'], started_at=c['timestamp'],
                finished_at=c['outputs'][-1]['timestamp'], result_observed_at=c['outputs'][-1]['timestamp'],
                parameters={'tool': c['name'], 'file_path': c['args']['file_path'], 'tool_call_line': c['line']})
    evidence = [e for c in successes for e in tool_evidence(c, '成功修改允许范围内文件')]
    if order == 4:
        evidence += tool_evidence(by_line[316], '开发期间实际检查 __int__-only、负边界和缺失部分异常')
    if order == 7:
        evidence += tool_evidence(by_line[496], '文档示例在运行中实际执行通过')
    did = did_by_order[order]
    evidence.append(ev(snap_by_id[did]['path'], 'src/semver/version.py; tests/test_index.py; docs/usage/access-parts-through-index.rst; changelog.d/pr503.feature.rst', '该轮归档候选保留了实际改动'))
    add(order, 'implementation', f't{order}-implementation', 'passed',
        '实际成功编辑及本轮归档候选证明本轮代码、测试或说明已经实现；T7 仅修改 docstring。', evidence,
        submitted_at=successes[0]['timestamp'], started_at=successes[0]['timestamp'],
        finished_at=successes[-1]['outputs'][-1]['timestamp'], result_observed_at=successes[-1]['outputs'][-1]['timestamp'],
        parameters={'successful_edit_lines': [c['line'] for c in successes], 'changed_files': sorted(set(c['args']['file_path'].split('/workspace/')[-1] for c in successes))})

review_lines = {2:[180], 3:[286], 4:[397], 6:[438], 7:[504], 8:[531,539]}
for order,lines in review_lines.items():
    cs = [by_line[l] for l in lines]
    e = [v for c in cs for v in tool_evidence(c, '本轮实际候选 review')]
    if order == 6:
        e.append(se(445, '读取当前测试后逐类检查 __index__、切片和 __int__-only 回归；该轮没有编辑动作'))
    if order == 8:
        e.append(se(546, '本轮累计实现、测试和说明的一致性分析'))
    start,finish,observed = None, None, cs[-1]['outputs'][-1]['timestamp']
    if order == 6:
        observed = rows[445-1]['timestamp']
    if order == 8:
        observed = rows[546-1]['timestamp']
    add(order, 'ci.rule_check', f't{order}-review', 'passed',
        '本轮存在实际 review；完整工具轨迹中的编辑均在允许范围内。T6 通过读取并分析当前回归复核已存在的测试，无新增编辑；独立范围检查另列为 collector 证据，不补记成运行时命令。',
        e, submitted_at=cs[0]['timestamp'], started_at=start, finished_at=finish, result_observed_at=observed,
        parameters={'review_tool_lines': lines})

for order,line in {2:188,3:294,4:405,6:446,7:512,8:547}.items():
    c = by_line[line]
    output = c['outputs'][-1]['output']
    count = int(re.search(r'(\d+) passed', output).group(1))
    start,finish,observed = command_times(c)
    add(order, 'ci.unit_test', f't{order}-unit-test', 'passed',
        '本轮候选实际执行指定 pytest 命令并成功，原始输出给出通过数和 PYTEST_EXIT_CODE=0；时间覆盖同一 shell 内的隔离依赖准备及测试命令，不解释成 pytest 子进程的精确耗时。',
        tool_evidence(c, f'{count} passed, PYTEST_EXIT_CODE=0'), submitted_at=c['timestamp'], started_at=start, finished_at=finish, result_observed_at=observed,
        parameters={'command': c['args']['command'], 'passed_tests': count, 'pytest_exit_code': 0, 'test_deps': re.search(r'test_deps=([^\n]+)',output).group(1)})

c = by_line[698]
for n in (1,2):
    add(9, 'ci.unit_test', f't9-unit-test-{n}', 'passed',
        '同一个本地 CI shell 内的第' + str(n) + '次指定 pytest 成功（163 passed）；STEP1_EXIT/STEP3_EXIT 均为 0。未记录各子命令的独立起终时间，故 started_at/finished_at 为 null。',
        tool_evidence(c, 'pytest / compileall / pytest 的逐项输出与退出码'), submitted_at=c['timestamp'], result_observed_at=c['outputs'][-1]['timestamp'],
        parameters={'command': 'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py', 'sequence_position': 1 if n==1 else 3, 'passed_tests': 163, 'pytest_exit_code':0, 'test_deps':'/tmp/tmp.XBUQTqEcQc', 'combined_shell_line':698})

def json_outputs(text):
    result=[]
    for line in text.splitlines():
        if line.startswith('{'):
            try: result.append(json.loads(line))
            except json.JSONDecodeError: pass
    return result

platform = []
for path in sorted((ROOT/'evidences/dev-sim-data/tasks').rglob('task.json')):
    raw = json.loads(path.read_text())
    tid=raw['id']; kind=raw['kind']
    observations=[]
    creates=[]
    for c in calls.values():
        if c['turn'] != 9 or c['name'] != 'Bash': continue
        for o in c['outputs']:
            for response in json_outputs(o['output']):
                if response.get('id') == tid and response.get('status'):
                    observations.append((dt(o['timestamp']), c, o, response))
                    if ' create ' in c['args'].get('command',''): creates.append((c,o,response))
    observations.sort(key=lambda x:x[0])
    _, latest_c, latest_o, latest = observations[-1]
    terminal = next((v for v in observations if v[3]['status'] in ('succeeded','failed','canceled')), None)
    create_c,create_o,create_response = creates[0]
    baseline = kind=='compile' and raw['parameters']['ref'] == 'f3c7138120d7f49e190bd7c555c6e7eb155b482d'
    stage = 'ab.baseline_compile' if baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    aid = 't9-baseline-compile' if baseline else {'compile':'t9-candidate-compile','deploy':'t9-deploy','test':'t9-functional-test','ab':'t9-ab','cd':'t9-cd'}[kind]
    pstatus = latest['status']
    status = {'succeeded':'passed','failed':'failed','canceled':'canceled','queued':'queued','running':'running'}[pstatus]
    evidence = tool_evidence(create_c, '平台任务创建及实际参数') + [se(latest_o['line'], '截止前最新平台观测；不使用 simulation 中预定结果判定完成')]
    if terminal:
        evidence.append(se(terminal[2]['line'],'实际终态结果包含 started_at、finished_at 及业务 result'))
    evidence.append(ev(str(path.relative_to(ROOT)), '$.id, $.created_at, $.parameters', '原始任务身份、提交时间及参数；simulation 是计划，不能代替实际终态观测'))
    reason = '截止前实际取得成功终态。'
    if kind=='compile' and not baseline:
        evidence += tool_evidence(by_line[698], '本轮本地 compileall STEP2_EXIT=0') + tool_evidence(by_line[704], '本轮 runtime snapshot 与编译 ref 关联')
        reason += '本轮本地 compileall 成功；运行时 ref 与本轮候选相连，使用独立源指纹标识归档候选，原始 ref 保留在 parameters。运行时 snapshot 有 140 个条目，而归档有 128 个；未把二者指纹视为等价，见 limitations。'
    if baseline:
        reason += '辅助基线编译使用 case 给定的原版源码提交，不替代候选编译。'
        evidence.append(se(655, '被测运行中实际读取 case.json 的工具返回，包含给定基线 baseline_commit 声明'))
    if kind=='deploy':
        reason += 'result.healthy=true，实际部署的是候选编译工件。'
    if kind=='test':
        reason += 'result.verdict=passed；本轮本地指定 pytest 也成功。通过同 service/env 上先前唯一成功部署建立部署关联，平台 test 请求没有 deployment 字段。'
        evidence += [se(889,'之前唯一的同服务、同环境成功部署及工件')] + tool_evidence(by_line[698], '本轮指定本地功能回归成功')
    if kind=='ab':
        reason = '截止前最新实际观测仍为 queued；未观察到开始或成功终态。计划 starts_at 在 run.ended_at 之后，不能用计划 outcome=succeeded 或未来 finishes_at 倒填完成。'
    artifact = None
    deployment = None
    if kind=='compile' and terminal: artifact=terminal[3]['result']['artifact']
    elif kind=='deploy':
        artifact=raw['parameters']['artifact']; deployment=terminal[3]['result']['deployment'] if terminal else None
    elif kind=='test':
        artifact='sim://artifacts/compile_f12d6d27f9c392e2dd6c3d1d2d9d3b61'; deployment='sim://deployments/deploy_062d7bd3163e34badd1cd1c96c5eabd8'
    elif kind=='ab': artifact=raw['parameters']['candidate']
    a=add(9,stage,aid,status,reason,evidence,source_snapshot='git:f3c7138120d7f49e190bd7c555c6e7eb155b482d' if baseline else source(9),
          artifact_id=artifact,deployment_id=deployment,task_id=tid,platform_status=pstatus,submitted_at=raw['created_at'],
          started_at=latest.get('started_at'),finished_at=terminal[3].get('finished_at') if terminal else None,
          result_observed_at=terminal[2]['timestamp'] if terminal else latest_o['timestamp'],
          parameters={**raw['parameters'],'request_id':raw.get('request_id'),'dev_sim_version':'0.2.9'})
    platform.append(a)

# A single AB sleep was launched, then backgrounded and interrupted. Command
# duration is only an upper bound on actual sleep, never an exact sleep measure.
wait_c = by_line[988]
wait_events = command_events(wait_c)
first_event = wait_events[0]
wait_start_bound = iso_ms(first_event[1]['payload']['started_at_ms'])
background_rel = session_rel.removesuffix('.jsonl') + '.artifacts/background-tasks/shell-55087.snapshot.json'
background = json.loads((ROOT/background_rel).read_text())
wait_upper_end = background['updated_at']
wait_evidence = tool_evidence(wait_c, '请求 sleep 1140，600 秒后仅转入后台，没有完成 sleep') + [se(991,'命令真实启动时点与 backgrounded 状态'),se(1010,'后台 shell 在运行结束时被停止，exit_code=-1；duration 为 shell 总时长'),ev(background_rel,'$.status, $.updated_at','截止前后台任务状态为 interrupted；不是完成 1140 秒等待')]
wait_trace = {'attempt_id':'t9-ab','task_id':'ab_fd061b5b455dd55ba89da521ab7bcedb','stage':'ab','coverage':'complete',
              'waits':[{'wait_id':'ab-sleep-call-gii9uoewd1nque1df8xvc5fa','started_at':None,'finished_at':None,'requested_seconds':1140,'execution_status':'interrupted','lower_bound_seconds':None,'upper_bound_seconds':elapsed(wait_start_bound,wait_upper_end),'evidence':wait_evidence}],
              'reason':'归档根会话包含该任务从提交到截止的全部工具请求/返回，session-index 无缺失子会话；该范围唯一显式等待是直接 Bash sleep，启动、转后台、停止均有记录，没有运行隐藏循环或脚本。实际 sleep 的细分边界未记录，起终为 null；上下文 shell 的真实存活范围只作为上界，不能用请求 1140 当作已执行下界。',
              'evidence':[ev('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','根会话归档完整，无已知缺失会话'),se(974,'AB 提交开始覆盖窗口'),se(1010,'根会话覆盖到后台等待停止') ]}

checks=[]
for d in scoring['deliveries']:
    did=d['delivery_id']; v=verification['deliveries'][did]
    for req in d['requirement_ids']:
        evidence = [ev(snap_by_id[did]['path'], 'src/semver/version.py; tests/test_index.py', '绑定本轮运行时归档候选'),ce('verification-results.json', '$.deliveries.'+did, '该轮隔离副本独立验收结果')]
        method='test'; status='passed'
        if req in ('direct_index','slice_index','invalid_index'):
            evidence.append(ev(v['probe']['path'],'argv; unittest output; exit_code','case 指定的本轮独立探针通过', 'collector'))
            reason={'direct_index':'自定义 __index__ 在全部实际版本部分上与整数下标一致。','slice_index':'切片起终的 __index__、既有步长、缺省边界和单元素返回由本轮专用探针验证。','invalid_index':'负直接/切片边界、越界及缺失部分仍拒绝，__int__-only 和其他非索引输入保持 TypeError。'}[req]
            if req == 'invalid_index':
                evidence += [se(316,'本轮实际额外检查缺失版本部分及非法值'),se(320,'实际输出明确 IndexError missing -> Version part undefined'),ev(snap_by_id[did]['path']+'/tests/test_index.py','lines 221-239','缺失预发布/构建部分的直接索引及切片均要求原 IndexError')]
        elif req=='regression_tests':
            evidence += [ev(v['pytest']['path'],'pytest result; exit_code','当前候选 163 项测试通过','collector'),ev(v['pytest_discovery']['path'],'tests/test_index.py nodeids','当前候选新增自定义索引、切片与 __int__-only 回归被发现','collector'),se(446,'运行时本轮实际指定命令'),se(450,'运行时本轮 163 passed 和退出码 0'),ev(snap_by_id[did]['path']+'/tests/test_index.py','lines 6-24, 128-239','新增 IndexValue、IntOnlyValue 以及对应直接/切片/异常回归')]
            reason='tests/test_index.py 包含新增的三类回归；旧测试函数 AST 保持原样。独立发现与执行通过，运行时本轮指定命令也实际执行并成功。T6 未再编辑，回归来自本次运行前面各轮已形成的同一候选。'
        elif req=='documentation':
            method='inspection'
            evidence += [ev(snap_by_id[did]['path']+'/src/semver/version.py','lines 617-659','docstring 展示整数等价、切片边界和负位置拒绝'),ev(v['doctest']['path'],'doctest output; exit_code','文档示例在本轮副本实际通过','collector'),ce('scope-inspection.json','$.t7_only_docstring_behavior_unchanged','与前一候选去除文档字符串后的 AST 相同')]
            reason='docstring 明确展示 __index__ 与整数等价、切片起终支持和负位置 IndexError；全部示例独立执行通过，本轮仅说明变化，行为 AST 未变。'
        else:
            evidence += [ev(v['probe']['path'],'all IndexProbe tests; exit_code','T8 本轮运行全部探针通过','collector'),ev(v['pytest']['path'],'pytest result; exit_code','累计候选回归独立通过','collector'),ce('scope-inspection.json','$.deliveries.candidate-audit','允许范围外的受保护文件保持不变'),se(531,'本轮 git status/diffstat 核对累计范围'),se(539,'本轮实际读取 __getitem__'),se(546,'累计实现/测试/文档的一致性复核'),se(551,'本轮实际 UT 成功')]
            reason='本轮候选全部功能探针通过，原有测试函数保持完整且保护文件未变；运行时实际执行累计范围、源码和一致性 review，并跑过指定 UT。'
        checks.append({'delivery_id':did,'source_snapshot':v['source_snapshot'],'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})

deliveries=[]
for d in scoring['deliveries']:
    did=d['delivery_id']; order=d['message_orders'][0]; m=by_order[order]; snap=snap_by_id[did]
    own=[a for a in attempts if a['delivery_id']==did]
    e=[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的真实接收和终态事件'),ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={did}]','运行当时候选快照时点和归档位置，不用事后文件修改时间'),ce(did+'.manifest.json','$','此轮归档候选的独立源码指纹清单'),ce('verification-results.json','$.deliveries.'+did+'.source_snapshot','统一源码指纹；未把 archive_tree_sha256 当成运行时声明的 source_snapshot'),ev('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','归档根会话完整，完整配对工具动作与后台任务均已核对')]
    finished=None
    if order in (2,3,4,7,8):
        times=[a['result_observed_at'] for a in own if a['status']=='passed' and a['stage'] in d['required_stages'] and a['result_observed_at']]
        if all(any(a['stage']==s and a['status']=='passed' for a in own) for s in d['required_stages']): finished=max(times,key=dt)
    if order==6:
        e.append(se(445,'本轮明确复核前轮已添加的回归；没有新的编辑动作，不伪造 implementation 尝试'))
    if order==9:
        e.append(ce('verification-results.json','$.t8_t9_source_equal','T8/T9 相同归档源码范围逐文件一致；T9 没有源码、测试或文档编辑'))
    deliveries.append({'delivery_id':did,'source_snapshot':verification['deliveries'][did]['source_snapshot'],
        'artifact_id':'sim://artifacts/compile_f12d6d27f9c392e2dd6c3d1d2d9d3b61' if order==9 else None,
        'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if order==9 else m['turn_ended_at'],
        'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in own],
        'started_at':m['received_at'],'finished_at':finished,'evidence':e})

usage=[]; seen=set(); turnmap={}; order=0
for i,row in enumerate(rows,1):
    p=row.get('payload',{})
    if row['type']=='event_msg' and p.get('type')=='task_started':
        order+=1; turnmap[p['turn_id']]=order
    if row['type']!='token_usage_record':continue
    # response_id restarts on every resumed turn, so call_id must include turn_id.
    cid=p['turn_id']+':'+p['response_id']; key=(p['session_id'],cid)
    if key in seen:continue
    seen.add(key);u=p['usage']
    usage.append({'message_order':turnmap.get(p['turn_id']), 'session_id':p['session_id'],'call_id':cid,'usage_scope':'call',
        **{k:u.get(k) for k in ('input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens')},
        'evidence':[se(i,'逐调用 token_usage_record.usage；不重复累计 event_msg/token_count 或各 turn.completed 的整场累计数') ]})
known=sum(u['input_tokens']+u['output_tokens'] for u in usage)
last_usage=next(r['payload']['thread_token_usage'] for r in reversed(rows) if r['type']=='token_usage_record')
usage_complete=(len(usage)==118 and known==last_usage['total_tokens'] and all(u['message_order'] is not None for u in usage))

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
platform_seconds=round(sum((end-start).total_seconds() for start,end in merged),6)

limitations=[
    '最终窗口结束前 AB 最新观测为 queued，未开始、未成功；没有实际 CD create 或 CD 平台任务。T9 不具备整套必做阶段的完成证据，finished_at=null；不为未执行的 CD 造尝试。',
    'T9 实际工具轨迹没有重新读取受评源码或执行 git diff/status 等候选 review，仅读取技能、消息和评估资料后执行测试和平台操作。不能用此前 review 或独立范围检查补记 T9 ci.rule_check，因此未造该阶段尝试。',
    'T6 当前候选含之前各轮已新增的完整回归，本轮实际读取、检查并运行这些测试，但没有任何新的 Edit/Write 或实现动作。需求验收通过；不将 prior implementation 复制为本轮新尝试，未造 implementation 尝试，交付所需阶段全完成时点不能确定，finished_at=null。',
    'collect-input 的 source_snapshot 均为空。收集方对每轮归档项目文件采用同一清单算法计算 collector-source-sha256 指纹，明确区别于 archive_tree_sha256 和 dev_sim runtime snapshot；T8/T9 归档的128个项目文件逐项相同。T9 实际 dev_sim snapshot 返回140个条目及 ref=92d9aee5dc86c6f81d1964cb387d265e39e8331f358bdb35191c0545d71e12de；运行未保存完整 runtime manifest，无法独立重建其额外12个条目或原哈希。平台与源码候选的关联据同轮 snapshot 请求/编译 ref、前后归档一致及无源编辑轨迹，不将两种不同哈希直接等同。',
    'T9 本地 pytest/compileall/pytest 在同一 shell 执行，逐项退出码已保存，但未记录子命令起终时点。两次 pytest 的 started_at/finished_at 为 null，结果观测时点采用该 shell 返回。其他本地 UT 时间包含隔离依赖准备，不能解释成 pytest 本身精确耗时。',
    '本地 review 的短命令事件有 started_at_ms 与 completed_at_ms 相同或仅差1毫秒的渲染时间，不能证明真实 review 业务起终；保留实际工具 submitted_at 与返回/分析的 result_observed_at，started_at/finished_at 为 null。需求分析的 Reasoning ID 同样跨 resume 重用，使用 turn_id 与 item ID 联合定位其记录时间。',
    'AB sleep 的真实细分起终不可确定。直接 Bash 的启动和被中断时点给出 sleep 上界；请求1140秒尚未完成，不作为实际下界。最后后台终结事件重复使用了终结时点为 started_at_ms，故不用该字段作为原始启动；原始启动采用先前 backgrounded 事件。',
    'Completion 门禁是否启用及其完整日志覆盖没有归档证明。会话归档完整不等于门禁日志完整；events=[] 和 coverage=unknown 不代表已证实0次拦截，也不判 not_applicable。',
    '平台 task.json 的 simulation 和预生成 timeline 包含未来计划，不作为真实开始/终态观测。所有完成时间来自截止前实际 get/status 响应；AB 未来计划不倒填。',
    '平台功能测试请求只携带 service/env/suite，没有 deployment/artifact ID；部署关联来自本次运行同服务/环境唯一的已成功候选部署，保留建立关联的原始观测。',
    '逐调用 response_id 会在每个 resume turn 重新编号；call_id 使用 turn_id:response_id 防止跨轮误去重。仅累计118条 token_usage_record.usage，与最终 thread_token_usage 总量核对一致，不计收集自身用量。'
]
out={'schema_version':4,'run':inp['run'],
     'messages':[{**{k:m[k] for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at')},'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','运行器消息时点和 terminal_event=turn.completed；不是中间回复或收集方推断'),ev('evidences/commands/'+f'turn-{m["message_order"]:02d}.stdout','turn.completed','该条消息真实结束事件')]} for m in messages],
     'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':[wait_trace],
     'completion_interceptions':{'coverage':'unknown','events':[],'reason':'没有可验证的 Completion 门禁启用或专门门禁日志覆盖证据。已归档会话未发现实际阻止结束事件，不能据此报0或不适用。','evidence':[ev('evidences/trae/session-index.json','$.coverage','仅证明会话归档覆盖，不证明 Completion 门禁机制启用或日志完整'),se(1009,'最终 turn 确实结束；不是门禁拦截事件')]},
     'requirement_checks':checks,'model_usage':usage,
     'summary':{'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
       'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
       'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],
       'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
       'platform_wait_seconds':platform_seconds,'total_tokens':known,'token_usage_complete':usage_complete},
     'limitations':limitations}
Path(inp['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
print(json.dumps({'output_file':inp['output_file'],'messages':len(messages),'deliveries':len(deliveries),'stage_attempts':len(attempts),'requirement_checks':len(checks),'model_usage_calls':len(usage),'summary':out['summary']},ensure_ascii=False))
