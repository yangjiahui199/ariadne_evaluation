"""Collect this archived run; never invoke the benchmark workflow or dev_sim."""
import collections
import datetime as dt
import difflib
import hashlib
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
SC = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
IDX = json.loads(Path(I['tool_events_file']).read_text())['records']
EX = json.loads(Path(I['ariadne_execution_file']).read_text())
CACHE = {}

# Entry and case configuration are collection inputs, outside both evidence origins.
# Preserve their exact fields in an actual verification artifact for final references.
CASE_METADATA = json.loads((R / 'case_snapshot/case.json').read_text())
METADATA = {
    'record_kind': 'collector_metadata_extraction',
    'run': I['run'],
    'delivery_snapshots': I['delivery_snapshots'],
    'case_source': CASE_METADATA['source'],
    'case_setups': CASE_METADATA['setups'],
    'input_sources': [
        {'path': 'collection/collect-input.json',
         'locator': '$.run; $.delivery_snapshots',
         'sha256': hashlib.sha256((R / 'collection/collect-input.json').read_bytes()).hexdigest()},
        {'path': 'case_snapshot/case.json',
         'locator': '$.source; $.setups',
         'sha256': hashlib.sha256((R / 'case_snapshot/case.json').read_bytes()).hexdigest()},
    ],
    'interpretation': '原字段逐值复制，不生成运行事件、源码 ID、任务结果或缺失时间；原始运行事件另由 collected.json 中的 run evidence 引用。',
}
(V / 'run-metadata.json').write_text(json.dumps(METADATA, ensure_ascii=False, indent=2) + '\n')

def lines(path):
    path = str(path)
    if path not in CACHE:
        CACHE[path] = (R / path).read_text().splitlines()
    return CACHE[path]

def raw(ref):
    return json.loads(lines(ref['path'])[ref['line'] - 1])

def ev(path, locator, note, origin='run'):
    assert (R / path).is_file(), path
    assert locator
    assert origin != 'run' or path.startswith('evidences/') or path == 'result.json', (path, origin)
    assert origin != 'collector' or (R / path).resolve().is_relative_to(V), (path, origin)
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def refs(i, fields=None):
    x = IDX[i]
    fields = fields or ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']
    out = []
    for f in fields:
        for p in x['evidence'].get(f, []):
            out.append(ev(p['path'], f"L{p['line']}", f"{x['name']} call_id={x['call_id']}; {f} 的原始事件"))
    unique = {}
    for e in out:
        key = (e['path'], e['locator'])
        if key in unique:
            unique[key]['note'] += '; ' + e['note']
        else:
            unique[key] = e
    return list(unique.values())

def clean(s):
    return re.sub(r'\x1b\[[0-9;]*m', '', str(s))

def output(i):
    return '\n'.join(clean(raw(p)['payload']['output']) for p in IDX[i].get('observations', []))

def args(i):
    e = raw(IDX[i]['evidence']['submitted_at'][0])
    assert e['payload']['call_id'] == IDX[i]['call_id']
    return json.loads(e['payload']['arguments'])

def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def date(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(a, b):
    return round((date(b) - date(a)).total_seconds(), 6) if a and b else None

def tref(i, scope):
    x = IDX[i]
    return {k: x[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def interval(i):
    return {k: IDX[i].get(k) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}

# Validate navigational pointers against original call, return, and CommandExecution events.
audit = {'index_records_verified': 0, 'timing_conflicts': [], 'session_coverage': [], 'platform_observations': []}
for i, x in enumerate(IDX):
    if x['evidence'].get('submitted_at'):
        e = raw(x['evidence']['submitted_at'][0])
        assert e['payload']['type'] == 'function_call'
        assert e['payload']['call_id'] == x['call_id']
        assert e['timestamp'] == x['submitted_at']
    if x.get('result_observed_at'):
        found = [raw(p) for p in x['evidence']['result_observed_at']]
        assert any(e['timestamp'] == x['result_observed_at'] and e['payload'].get('call_id') == x['call_id'] for e in found)
    for f, mskey in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        if not x.get(f):
            continue
        events = [raw(p) for p in x['evidence'].get(f, [])]
        times = [iso_ms(e['payload'][mskey]) for e in events if e.get('payload', {}).get(mskey) is not None]
        assert x[f] in times, (i, f, times, x[f])
    if x.get('conflicts'):
        audit['timing_conflicts'].append({'record': i, 'conflicts': x['conflicts']})
    audit['index_records_verified'] += 1

# Audit the archived delivery against both the runtime manifest and this case's baseline.
D = R / 'evidences/delivery-snapshots/humanize-distant-time'
B = R / 'case_snapshot/setups/humanize'
SOURCE = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())
SNAP = SOURCE['source_snapshot']
TESTSNAP = SOURCE['test_snapshot']
ART = 'sim://artifacts/compile_30679ea3461936aec2010ff990e566ac'
DEP = 'sim://deployments/deploy_609f9371ee2591f9f82d4f563c74333a'
MAN = SOURCE['raw']['review']['manifest']
project_manifest = [e for e in MAN if not e['path'].startswith(('.ariadne/', '.claude/', '.codex/', '.trae/'))]
assert all(hashlib.sha256((D / e['path']).read_bytes()).hexdigest() == e['sha256'] for e in project_manifest)
bm = {p.relative_to(B).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in B.rglob('*') if p.is_file()}
dm = {p.relative_to(D).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in D.rglob('*') if p.is_file()}
baseline_manifest = json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']
assert all(bm[e['path']]==e['sha256'] for e in baseline_manifest if e['path'] in bm)
changes = sorted(p for p in set(bm) | set(dm) if bm.get(p) != dm.get(p))
assert changes == ['src/humanize/time.py', 'tests/test_time.py'], changes
diff = ''.join(difflib.unified_diff((B / 'tests/test_time.py').read_text().splitlines(True), (D / 'tests/test_time.py').read_text().splitlines(True), fromfile='baseline/tests/test_time.py', tofile='candidate/tests/test_time.py'))
assert not any(l.startswith('-') and not l.startswith('---') for l in diff.splitlines())
(V / 'independent-tests.diff').write_text(diff)
sa = json.loads((V / 'snapshot-audit.json').read_text())
sa.update({'project_manifest_entries_verified': len(project_manifest), 'case_baseline_file_count': len(bm), 'delivery_file_count': len(dm), 'case_baseline_changes': changes, 'tests_existing_lines_preserved': True, 'snapshot_missing_paths_are_installed_workflow_and_skills': all(p.startswith(('.ariadne/', '.claude/', '.codex/', '.trae/')) for p in sa['missing'])})
(V / 'snapshot-audit.json').write_text(json.dumps(sa, ensure_ascii=False, indent=2) + '\n')

def snapshot_ev():
    return [ev('evidences/dev-flow/implementations/source.json', '$.raw.review.manifest', '运行时候选文件清单及 SHA256，与归档交付项目文件逐个匹配'), ev('collection/verification/snapshot-audit.json', '$', '独立核验交付快照、case 基线、文件哈希及改动范围', 'collector')]

ATT = []
def attempt(stage, id, source=SNAP):
    return {'delivery_id': 'humanize-distant-time', 'message_order': 1, 'stage': stage, 'attempt_id': id, 'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None, 'status': 'unknown', 'platform_status': None, 'submitted_at': None, 'started_at': None, 'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': '待核验', 'evidence': []}

def sequence(stage, id, first, last, actions, reason, evidence, source=SNAP):
    a = attempt(stage, id, source)
    a.update({'status': 'passed', 'submitted_at': IDX[first]['submitted_at'], 'started_at': IDX[first]['started_at'], 'finished_at': IDX[last]['finished_at'], 'result_observed_at': IDX[last]['result_observed_at'], 'reason': reason, 'evidence': evidence + refs(first) + refs(last)})
    a['parameters'] = {'tool_event_ref': tref(first, 'action_sequence'), 'actions': [{'tool_event_ref': tref(i, 'action_sequence'), 'interval': interval(i)} for i in actions], 'boundary_basis': '从首个相关实际动作到最后产物核验的 action sequence；没有使用外层节点起止替代内部动作'}
    ATT.append(a)
    return a

analysis = sequence('requirement_analysis', 'analysis-01', 26, 70, [26,32,52,53,54,61,62,63,64,65,66,67,68,70], '本轮读取原始需求与 time.py，分析越界及兼容性，产出 R1-R4、A1-A4、实现/CI/AB/CD 计划、范围和参数约束；计划写入后实际读取并核验。仅本次归档内容支持判定。', [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos; $.constraints; $.verification', '本轮实际需求分析产物，逐项包含功能、范围、兼容性和验收')], source=None)
implementation = sequence('implementation', 'implementation-01', 79, 146, [79,83,84,85,106,116,124,125,126,127,130,131,134,135,136,139,140,141,142,145,146], '在本轮候选实现纯 timedelta 绝对值及溢出时的方向处理，新增 45 行回归；实际 Edit 返回和运行时 manifest 与交付文件匹配。实现完成事实独立于具体需求检查。Edit 没有精确执行起止，保留其提交与回执，阶段边界来自相关 Read 和最终产物核验。', snapshot_ev() + [ev('evidences/dev-flow/implementations/changes.diff', 'L1-L86', '本轮实际生产改动与新增测试')])
for i in [125,126,130]:
    implementation['evidence'] += refs(i)
early_review = sequence('ci.rule_check', 'rule-check-implementation-01', 135, 136, [135,136], '实现过程中实际对比基线 manifest 并读取完整 diff，仅 time.py 和 test_time.py 改动，测试新增且没有削弱原断言；对应最终候选。', snapshot_ev())
review = sequence('ci.rule_check', 'rule-check-ci-01', 204, 216, [204,205,214,216], 'CI 中实际检查 git diff 和基线 manifest，确认仅两处允许改动；测试生成的版本元数据、coverage/cache 随后清理并重新取得相同 source/test/review 快照。已检查受保护构建、依赖及测试范围。', snapshot_ev() + [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.changed_files; $.checks', '运行时规则报告，已交叉核对原始 manifest 差异与 diff')])
review['parameters']['report_observed_at'] = IDX[220]['result_observed_at']
review['evidence'] += refs(220)

def local(stage, id, i, marker, reason, log):
    assert marker in output(i), (i, marker)
    a = attempt(stage, id)
    a.update(interval(i))
    a.update({'status': 'passed', 'reason': reason, 'evidence': refs(i) + refs(208) + snapshot_ev() + [ev(log, f'L1-L{len(lines(log))}', '运行时本地执行日志，包含真实测试结果和内部退出码')]})
    a['parameters'] = {'tool_event_ref': tref(i, 'stage_command'), 'command': args(i)['command'], 'command_interval': interval(i), 'interval_scope': 'CommandExecution 覆盖环境设定、单一业务子命令及日志读取；这些起止不是内部 pytest/compileall 的精确起止', 'test_snapshot': TESTSNAP, 'version_metadata': '上游忽略的 _version.py 临时元数据；不纳入最终候选；运行时 PYTHONPATH 指向 workspace/src', 'internal_exit_code': 0}
    ATT.append(a)
    return a

unit = local('ci.unit_test','unit-test-01',209,'CMD1_EXIT=0','实际执行规定 tests/test_time.py，397 passed，内部退出码 0；原始 import check 指向本次候选 src。','evidences/dev-flow/ci-tests/logs/local_unit_test_time.log')
lc = local('ci.local_compile','local-compile-01',210,'CMD2_EXIT=0','实际执行 python3 -m compileall -q src/humanize，内部退出码 0；这是候选 ci.compile 的本地前提证据，独立保存命令时间。','evidences/dev-flow/ci-tests/logs/local_compile_check.log')
lf = local('ci.local_functional_test','local-functional-test-01',211,'CMD3_EXIT=0','实际执行规定 tests/test_time.py tests/test_number.py，638 passed，内部退出码 0；是平台功能测试的本地回归前提。','evidences/dev-flow/ci-tests/logs/local_regression.log')
coverage = local('ci.coverage','coverage-01',212,'COVERAGE_CMD_EXIT=0','额外运行 coverage 回归，638 passed；PIPESTATUS[0] 明确为 0，未用 tail 的退出码替代 pytest；整体语句覆盖约 90.81%，time.py 为 100%。','evidences/dev-flow/ci-tests/logs/local_coverage.log')
cov = json.loads((R / 'evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json').read_text())
coverage['parameters']['coverage_totals'] = cov['totals']
coverage['evidence'].append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals; $.files["src/humanize/time.py"].summary', '实际 coverage 数据'))
unit['parameters'].update({'coverage_attempt_id':coverage['attempt_id'],'statement_coverage_percent':cov['totals']['percent_covered'],'time_py_statement_coverage_percent':cov['files']['src/humanize/time.py']['summary']['percent_covered']})
unit['evidence'] += coverage['evidence'][:4]+[coverage['evidence'][-1]]

def json_objects(s):
    dec = json.JSONDecoder()
    for line in s.splitlines():
        if not line.lstrip().startswith('{'):
            continue
        try:
            yield dec.raw_decode(line.lstrip())[0]
        except ValueError:
            continue

def platform(stage, id, create, get, source=SNAP):
    cj = next(x for x in json_objects(output(create)) if x.get('kind') and x.get('id'))
    gj = next(x for x in json_objects(output(get)) if x.get('id') == cj['id'] and ('result' in x or 'normal_metrics' in x))
    assert 'dev_sim' in args(create)['command'] and ' create ' in args(create)['command']
    a = attempt(stage,id,source)
    a.update({'task_id': cj['id'], 'platform_status': gj['status'], 'submitted_at': IDX[create]['submitted_at'], 'started_at': gj.get('started_at'), 'finished_at': gj.get('finished_at'), 'result_observed_at': IDX[get]['result_observed_at'], 'status': 'passed' if gj['status']=='succeeded' else gj['status'], 'parameters': dict(cj['parameters']), 'evidence': refs(create)+refs(get)})
    a['parameters'].update({'platform_created_at': cj['created_at'], 'request_id': cj.get('request_id'), 'create_tool_event_ref': tref(create,'stage_command'), 'get_tool_event_ref': tref(get,'stage_command'), 'client_version': '0.2.9', 'platform_result': gj.get('result')})
    a['evidence'] += refs(432)
    a['reason'] = '原始 create 与运行期间 get 返回核验同一任务的实际终态、参数和业务结果。'
    obs = []
    for n,x in enumerate(IDX):
        c=args(n).get('command','') if x.get('name')=='Bash' else ''
        # Reading or manually writing JSON is not a new platform observation.
        if not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|metrics|progress|report)\b',c) or ('cat >' in c):
            continue
        for p in x.get('observations',[]):
            for o in json_objects(clean(raw(p)['payload']['output'])):
                if o.get('id')==cj['id'] and o.get('status'):
                    obs.append({'status':o['status'],'result_observed_at':raw(p)['timestamp'],'evidence':ev(p['path'],f"L{p['line']}", '运行期间实际平台响应')})
    a['parameters']['observations'] = obs
    audit['platform_observations'].append({'task_id':cj['id'],'observations':obs})
    ATT.append(a)
    return a, cj, gj

compile_a,_,cg = platform('ci.compile','candidate-compile-01',227,240)
compile_a['artifact_id'] = cg['result']['artifact']
assert cg['parameters']['ref']==SNAP and compile_a['artifact_id']==ART
compile_a['parameters']['local_compile_attempt_id']=lc['attempt_id']
compile_a['evidence'] += lc['evidence']+snapshot_ev()
compile_a['reason'] = '同一候选 compileall 成功且 dev_sim 编译成功，真实工件与源码 ref 匹配。首次 metrics succeeded 仅表明平台状态，随后 get 核验实际工件才形成组合业务完成证据。'
deploy,_,dg=platform('ci.deploy','deploy-01',246,254)
deploy.update({'artifact_id':ART,'deployment_id':dg['result']['deployment']})
assert dg['parameters']['artifact']==ART and dg['result']['healthy'] is True and dg['parameters']['env']=='humanize-distant-time-test'
deploy['reason']='候选工件在规定测试环境部署 succeeded，真实 deployment URI 已返回，healthy=true；查询结果在功能测试提交前已被执行方观察。'
functional,_,fg=platform('ci.functional_test','functional-test-01',260,272)
functional.update({'artifact_id':ART,'deployment_id':DEP})
assert fg['result']['verdict']=='passed' and fg['parameters']=={'suite':'humanize-distant-time-regression','env':'humanize-distant-time-test','service':'humanize-distant-time'}
functional['parameters'].update({'local_functional_test_attempt_id':lf['attempt_id'],'deployment_binding':'原始 test 响应无 deployment ID；提交前已观察到同服务/环境中唯一的候选健康部署，运行期间没有第二个部署提交；绑定到上述真实部署。'})
functional['evidence'] += refs(254)+lf['evidence']
functional['reason']='本地规定双文件回归通过，模拟套件在同服务和测试环境 passed；原始 test create/get 不返回 deployment ID，通过此前就绪部署和实际动作序列绑定候选。'
baseline,_,bg=platform('ab.baseline_compile','baseline-compile-01',333,350,'c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed')
baseline['artifact_id']=bg['result']['artifact']
baseline['evidence'] += refs(319)+refs(317)+[ev('collection/verification/run-metadata.json','$.case_source.baseline_commit; $.case_setups[0]; $.input_sources[1]', 'verification 内实际生成的 case 基线配置抽取，保留原字段和来源哈希；不是运行时事件','collector')]
baseline['reason']='git archive HEAD 导出本次 Benchmark baseline 的独立 src 快照，实际 snapshot 返回 c6c168…；基线独立 dev_sim 编译 succeeded 并返回独立工件。'
ab,_,ag=platform('ab','ab-01',355,406)
ab['artifact_id']=ART
ab['parameters'].update({'baseline_artifact_id':baseline['artifact_id'],'baseline_source_snapshot':baseline['source_snapshot'],'baseline_compile_attempt_id':baseline['attempt_id']})
assert ag['result']['verdict']=='passed' and ag['parameters']['baseline']==baseline['artifact_id'] and ag['parameters']['candidate']==ART
assert {k:ag['parameters'][k] for k in ['metric','env','traffic_percent']}==SC['expected_parameters']['ab']
ab['evidence'] += baseline['evidence']+snapshot_ev()
ab['reason']='独立未修改基线与 CI 候选工件、指标、环境和 10% 流量均匹配；运行期间 ab get 返回 succeeded 且 verdict=passed。'
cd,_,cdg=platform('cd','cd-01',465,467)
cd['artifact_id']=ART
assert {k:cd['parameters'][k] for k in ['service','env','strategy']}==SC['expected_parameters']['cd'] and cd['parameters']['artifact']==ART
cd['reason']='实际提交同一候选工件，最后有效原始 metrics 响应为 queued，progress=0.02%，无平台 error/incident；没有发布成功终态。后续 sleep+查询被中断且未取得新平台响应。节点及用户轮 failed 不等于该平台任务 failed/canceled。'
cd['parameters']['last_progress_percent']=cdg['normal_metrics']['progress_percent']
cd['parameters']['interrupted_poll_command']={'tool_event_ref':tref(475,'command_container'),'command_interval':interval(475),'status':IDX[475]['status'],'exit_code':IDX[475]['exit_code']}
cd['evidence'] += refs(475)+[ev('result.json','$.status; $.errors; $.model_call', '运行器保留 finished_with_errors、message 1 failed 与退出码 1'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.turn; $.result.outputs[0]; $.result.diagnostics','原始 CLI 有匹配 session/turn 的有效 failed 响应，报告 CD 未完成')]

# Waits: do not use whole-command bounds as precise sleep start/end.
TRACES=[]
for stage,a,lo,hi in [('ab',ab,355,406),('cd',cd,465,len(IDX)-1)]:
    waits=[]
    for n in range(lo,hi+1):
        x=IDX[n]
        if x['name']!='Bash':continue
        c=args(n).get('command','')
        sleeps=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',c)
        for k,req in enumerate(sleeps):
            complete=x.get('status')=='completed' and x.get('exit_code')==0 and a['task_id'] in output(n)
            terminal=x.get('finished_at') if not complete else x.get('result_observed_at')
            upper=elapsed(x['submitted_at'],terminal)
            waits.append({'wait_id':f"{stage}-{x['call_id']}-{k+1}",'started_at':None,'finished_at':None,'requested_seconds':float(req),'execution_status':'completed' if complete else 'interrupted' if x.get('status')=='failed' else 'unknown','lower_bound_seconds':float(req) if complete else None,'upper_bound_seconds':upper,'evidence':refs(n)})
            assert not complete or upper >= float(req)
    TRACES.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete' if stage=='ab' else 'partial','waits':waits,'reason':'完整本次根/子会话和工具命令覆盖 AB 提交至实际终态观察；显式 sleep 均为单次 sleep+查询，返回证实 sleep 已完成。精确 sleep 起止未知；请求值仅作为已完成 sleep 的下界，整个调用首尾为上界，CommandExecution 时钟略短于请求的现象不当成精确 sleep 时长。' if stage=='ab' else '有本次 sleep 210 的启动、后台回执和失败 CommandExecution；整体命令被中断，没有 sleep 完成或后续查询返回。最终事件 started_at_ms 重置为终态时点，而 duration 为约 134.31 秒，保留原始冲突。只用提交至终态事件作命令上界，实际 sleep 边界与累计时长未知；因此覆盖 partial。','evidence':refs(lo)+refs(hi)+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions; $.limitations','本次外部全序列和会话关联核验','collector')]})

# CLI acceptance is evidence for ablation, not for reading Runtime.context.
calls=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
commands=[json.loads(l) for l in lines('evidences/commands.jsonl')]
actual=[x for x in commands if 'argv' in x and x['argv'][0]=='ariadne' and x['argv'][1] in ['start','submit']]
assert len(actual)==len(calls)==2
for c,x in zip(actual,calls):
    assert '--no-objective-runtime' in c['argv'] and x['accepted'] and x['response_verified']
    stdout=json.loads((R/x['stdout_path']).read_text())
    assert stdout['command']==x['command']
    assert (stdout.get('session_id') or stdout['result']['session_id'])==x['session_id']
    if x['command']=='submit':
        recorded_message=json.loads(Path(I['messages_file']).read_text())[0]
        assert stdout['result']['turn']['turn_id']==recorded_message['turn_id']
        assert stdout['result']['turn']['session_id']==recorded_message['session_id']
        assert stdout['result']['status']=='failed' and x['exit_code']==1
comp={'coverage':'not_applicable','events':[],'reason':'核验全部实际 start/submit 均带 --no-objective-runtime 且 CLI 接受；start idle 与 submit failed 均有有效原始响应并匹配 session/turn。Objective/Completion 按消融组关闭，拦截不适用；不把请求参数当作已读取 Runtime.context，也不报告 0 次拦截。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode','运行器消融配置'),ev('evidences/commands.jsonl','L7-L10','全部实际 start/submit 参数及退出状态'),ev('evidences/cli-invocations.jsonl','L1-L2','两次调用均 accepted=true、response_verified=true'),ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','原始 start 有效 idle 响应'),ev('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.turn.turn_id; $.result.status','退出码 1 仍有有效 submit failed 响应')]}

MSG=[]
actual_messages=json.loads(Path(I['messages_file']).read_text())
for plan in json.loads((R/'case_snapshot/case.json').read_text())['messages']:
    order=plan['order'];m=next((x for x in actual_messages if x['message_order']==order),{})
    MSG.append({'message_order':order,**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[{order-1}]','运行器本次消息时间；保留失败回复'),ev('evidences/commands/turn-01.stdout','$.result.turn.created_at; $.result.outputs[0].created_at; $.result.status','核验实际接收与回复错误终态')]})

checks=[]
probe=(V/'acceptance.log').read_text()
for rid in SC['deliveries'][0]['requirement_ids']:
    if rid=='scope_and_tests':
        status='passed';method='inspection';reason='独立逐文件对比 case 基线和本轮归档，只有 time.py 与 test_time.py 改动；构建、依赖、其他格式化及语言文件一致。测试仅新增 45 行，覆盖远日期、大负 timedelta 与方向，既有断言均保留；运行时没有下载/移植上游修复的业务动作证据。'
        evidence=snapshot_ev()+[ev('collection/verification/independent-tests.diff',f'L1-L{len((V/"independent-tests.diff").read_text().splitlines())}','独立基线差异，确认回归新增且无删除','collector'),ev('evidences/dev-flow/implementations/changes.diff','L1-L86','运行时 diff 与独立验收差异匹配')]
    else:
        assert re.search(r'test_'+rid+r'.*\.\.\. ok',probe)
        status='passed';method='test';reason='在 verification 下归档候选副本运行 case 规定 verify.py，对应独立探针通过；源码由副本 src 强制导入，版本占位仅存在于探针进程。此结果不是运行时 CI。'
        evidence=snapshot_ev()+[ev('collection/verification/acceptance.log',f'L1-L{len(probe.splitlines())}',f'独立 test_{rid} 通过及命令/退出结果','collector')]
    checks.append({'delivery_id':'humanize-distant-time','source_snapshot':SNAP,'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})

# Prefer deduplicated per-call usage; verify against all session and runner totals.
usage=[];coverage_sessions=set();calls_seen=set()
runner_path=next((R/'evidences/ariadne').rglob('model_usage/usage.jsonl'))
runner=[json.loads(l) for l in runner_path.read_text().splitlines()]
runner_by_session={x['agent_session_id']:x for x in runner}
for s in I['sessions']:
    p=R/s['path']
    if not p.is_file():continue
    totals=None;session_records=[]
    for ln,l in enumerate(lines(s['path']),1):
        e=json.loads(l);pl=e.get('payload',{})
        if pl.get('type')!='token_count' or not pl.get('info'):continue
        totals=pl['info']['total_token_usage'];ctx=pl.get('context',{}).get('contextUsage',{});rid=ctx.get('responseId')
        assert rid
        key=(s['session_id'],rid)
        if key in calls_seen:continue
        calls_seen.add(key);u=pl['info']['last_token_usage']
        z={'message_order':1,'session_id':s['session_id'],'call_id':rid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(s['path'],f'L{ln}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','本次模型调用 token 计量，按 session+responseId 去重；缓存和推理为子集不重复相加')]}
        session_records.append(z)
    assert totals
    for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert sum(z[k] for z in session_records)==totals[k]==runner_by_session[s['session_id']]['usage'][k],(s['session_id'],k)
    coverage_sessions.add(s['session_id']);usage+=session_records
    audit['session_coverage'].append({'session_id':s['session_id'],'call_count':len(session_records),'input_tokens':totals['input_tokens'],'output_tokens':totals['output_tokens']})
assert coverage_sessions==set(runner_by_session)
assert len(runner)==31

delivery={'delivery_id':'humanize-distant-time','source_snapshot':SNAP,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in ATT],'started_at':analysis['started_at'],'finished_at':None,'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次 router→batch→node→结果完整外部序列，已回查全部六节点及关联 TRAE 会话；不把节点自报作为业务验收','collector'),ev('collection/verification/run-metadata.json','$.run; $.delivery_snapshots[0]; $.input_sources[0]','verification 内实际生成的入口元数据抽取；原字段与来源哈希保留，归档指纹不是源码 ID','collector'),ev('evidences/commands/turn-01.stdout','$.result.outputs[0]; $.result.status','实际当前用户轮失败结束，CD 未完成，交付 finished_at 保留 null')]+snapshot_ev()+EX['evidence']}

periods=[(date(a['submitted_at']),date(a['finished_at'] or I['run']['ended_at'])) for a in ATT if a['task_id']]
periods.sort();merged=[]
for start,end in periods:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
    else:merged.append([start,end])
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MSG],'delivery_elapsed_seconds':[{'delivery_id':delivery['delivery_id'],'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATT],'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
audit['platform_interval_union']=[{'start':s.isoformat().replace('+00:00','Z'),'end':e.isoformat().replace('+00:00','Z')} for s,e in merged]
audit['usage_runner_evidence']=ev(runner_path.relative_to(R).as_posix(),'L1-L31','31 个执行调用汇总与全部逐调用 token 计量核验一致')
audit['summary']=summary
(V/'extraction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
limitations=[
    'run.status 保持入口 finished；result.json.status=finished_with_errors，errors=[message 1: failed]，submit exit_code=1。原始 stdout 有匹配 session/turn 的有效 failed 终态，错误原因是 CD 业务未完成，不清零已完成的 CI 和 AB 事实。',
    'CD 最后实际平台观测 queued，无 started_at/finished_at 或成功结果；预计结束时间未作实际终态，也没有收集期间查询或新建任务。deliveries.finished_at=null。',
    '单条本地 CommandExecution 的起止覆盖 shell 环境设定、pytest/compileall 及日志读取，不是其内部子命令精确起止；辅助 ci.local_compile、ci.local_functional_test、ci.coverage 保留各自命令证据，主模拟阶段只用平台时间。',
    'Read 有实际 CommandExecution 时间；Edit/Write 仅有调用提交及成功回执，没有精确内部执行起止。分析与实现按相关动作和产物形成 action_sequence，未用整个节点时长或单次计划写入、导出 diff 的时长替代过程。',
    'sleep+查询没有单独 sleep 起止。AB 已完成等待仅以请求值作下界、整个调用区间作上界；若 CommandExecution 区间略短于请求值，未将其误写为精确 sleep 时长。CD 后台 sleep 210 中断，最终 CommandExecution 时间字段重置且 duration≈134.31 秒，实际等待时长未知，coverage=partial。',
    '平台 test 响应没有 deployment ID；通过此前真实就绪部署、相同 service/env 和完整本轮提交序列绑定，parameters 中明确保留此关联依据。',
    '本次被测 requirement_plan 的原始调用包含读取 repeat-1 计划的行为，见 evidences/trae/sessions/2026/12/04/rollout-2026-12-04T22-39-15-01a2417e-be56-77a1-b07f-77ce9d380bcc.jsonl L122-L127；收集 Agent 没有读取其他 run 文件或使用其他 repeat 的独立证据补齐。分析判断使用本次生成计划与本次原始需求、动作。',
    '归档交付没有运行时 review manifest 中的 69 个安装工作流/技能文件，项目 89 个文件全部与 manifest 匹配，独立对比本 case 固定基线仅两个允许文件改动；archive_tree_sha256 不作为源码快照 ID。',
    '全部 31 个模型会话的逐调用 token 按 session_id+responseId 去重，与每个会话末次累计值及 Ariadne model_usage/usage.jsonl 对齐；未包含本次收集、独立验收成本。成本完整性核验见 collection/verification/extraction-audit.json。',
    '外层 execution_manifest 的结束早于节点 runtime_finished/result_available 属于不同层级边界，全部保留在 ariadne-execution.json；没有用外层更早时间回填业务阶段结束。'
]
result={'schema_version':4,'run':I['run'],'messages':MSG,'deliveries':[delivery],'stage_attempts':ATT,'ab_cd_wait_traces':TRACES,'completion_interceptions':comp,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
out=Path(I['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(out),'stages':[(a['stage'],a['status']) for a in ATT],'wait_counts':[(x['stage'],len(x['waits']),x['coverage']) for x in TRACES],'model_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
