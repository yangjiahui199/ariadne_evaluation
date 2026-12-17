import json
import re
from pathlib import Path
from datetime import datetime, timezone
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
ARCHIVED_INPUT = json.loads((R / 'evidences/collect-input.json').read_text())
assert ARCHIVED_INPUT['run'] == I['run']
assert ARCHIVED_INPUT['delivery_snapshots'] == I['delivery_snapshots']
SC = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads((R / 'collection/tool-events.json').read_text())
EX = json.loads(Path(I['ariadne_execution_file']).read_text())
DID = SC['deliveries'][0]['delivery_id']
SOURCE = '82ff46d4e2e200ad829f363115326a87153c9cd773620dc2a6b7c77d94174b39'
TEST = '96328bc005306e626f0682f47c740ebb74816bb9d2344561cbc973ebbdd56020'
BASELINE = 'd0b4d22abca78a8890c4630a26db5a3a57787bd6e92a4c8654edcacf53d22549'
files = {}

def rows(path):
    if path not in files:
        files[path] = (R / path).read_text().splitlines()
    return files[path]

def raw(ref):
    return json.loads(rows(ref['path'])[ref['line'] - 1])

def time_ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def seconds(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    assert (R / path).exists(), path
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def whole(path, note, origin='run'):
    return ev(path, 'L1-L' + str(len(rows(path))), note, origin)

events = []
audits = []
for nav in INDEX['records']:
    callref = nav['evidence']['submitted_at'][0]
    call = raw(callref)
    assert call['payload']['type'] == 'function_call'
    assert call['payload']['call_id'] == nav['call_id']
    args = json.loads(call['payload']['arguments'])
    completed = []
    refs = nav['evidence'].get('started_at', []) + nav['evidence'].get('finished_at', [])
    for ref in refs:
        data = raw(ref)
        if data.get('type') == 'event_msg' and data['payload'].get('type') == 'item_completed':
            assert data['payload']['item']['id'] == nav['call_id']
            assert data['payload'].get('thread_id') == nav['session_id']
            assert data['payload'].get('turn_id') == nav['turn_id']
            completed.append(data['payload'])
    started = next((time_ms(x['started_at_ms']) for x in completed if x.get('started_at_ms') is not None), None)
    finished = next((time_ms(x['completed_at_ms']) for x in completed if x['item'].get('status') in ['completed', 'failed', 'canceled', 'interrupted'] and x.get('completed_at_ms') is not None), None)
    observations = []
    for ref in nav['evidence'].get('result_observed_at', []):
        data = raw(ref)
        assert data['payload']['type'] == 'function_call_output'
        assert data['payload']['call_id'] == nav['call_id']
        observations.append((data['timestamp'], data['payload'].get('output', '')))
    observed = observations[-1][0] if observations else None
    item = completed[-1]['item'] if completed else {}
    events.append({'session_id': nav['session_id'], 'turn_id': nav['turn_id'], 'call_id': nav['call_id'],
                   'name': call['payload']['name'], 'arguments': args, 'command': nav['command'],
                   'submitted_at': call['timestamp'], 'started_at': started, 'finished_at': finished,
                   'result_observed_at': observed, 'output': '\n'.join(s for _, s in observations),
                   'item': item, 'refs': nav['evidence']})
    mismatches = {key: [nav[key], val] for key, val in [('submitted_at', call['timestamp']), ('started_at', started), ('finished_at', finished), ('result_observed_at', observed)] if nav[key] != val}
    audits.append({'session_id': nav['session_id'], 'turn_id': nav['turn_id'], 'call_id': nav['call_id'], 'mismatches': mismatches})

def evidence_for(i, note='原始调用、CommandExecution 和执行方返回观测；按 session/turn/call 关联'):
    event = events[i]
    refset = {}
    for field, refs in event['refs'].items():
        for ref in refs:
            refset.setdefault((ref['path'], ref['line']), []).append(field)
    return [ev(path, 'L' + str(line) + '; call_id=' + event['call_id'], note + '；字段=' + ','.join(keys)) for (path, line), keys in refset.items()]

def tref(i, scope):
    e = events[i]
    return {'session_id': e['session_id'], 'turn_id': e['turn_id'], 'call_id': e['call_id'], 'scope': scope}

def interval(i):
    e = events[i]
    return {k: e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}

def objects(text):
    out = []
    for line in text.splitlines():
        try:
            d = json.loads(line)
            if isinstance(d, dict):
                out.append(d)
        except ValueError:
            pass
    return out

def task_response(i, kind):
    return next(x for x in objects(events[i]['output']) if x.get('kind') == kind and x.get('id'))

attempts = []
def new_attempt(stage, aid, status, source=SOURCE):
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': '', 'evidence': []}
    attempts.append(a)
    return a

def local(stage, i, status, reason, aid=None, mixed=False, source=SOURCE, extra=None):
    a = new_attempt(stage, aid or stage + '-' + events[i]['call_id'], status, source)
    e = events[i]
    a.update({k: e[k] for k in ['submitted_at', 'result_observed_at']})
    a['started_at'] = None if mixed else e['started_at']
    a['finished_at'] = None if mixed else e['finished_at']
    a['parameters'] = {'tool_event_ref': tref(i, 'command_container' if mixed else 'stage_command'),
                       'command': e['command'], 'command_interval': interval(i), 'test_snapshot': TEST if source == SOURCE else None}
    if extra:
        a['parameters'].update(extra)
    a['reason'] = reason
    a['evidence'] = evidence_for(i)
    return a

# Actual analysis actions, artifacts, and their verification establish the process boundary.
a = new_attempt('requirement_analysis', 'analysis-1', 'passed', None)
a.update({'submitted_at': events[61]['submitted_at'], 'started_at': events[61]['started_at'],
          'finished_at': events[90]['finished_at'], 'result_observed_at': events[90]['result_observed_at']})
a['parameters'] = {'tool_event_ref': tref(61, 'action_sequence'), 'action_refs': [tref(i, 'action_sequence') for i in [61,63,67,71,72,73,79,80,81,82,83,84,85,86,87,88,90]],
                   'boundary_basis': '搜索并读取原 API、测试和原始需求，整理 plan/acceptance/约束，直至计划产物校验；没有使用节点外层时间'}
a['reason'] = 'plan.json 的 requirements、acceptance_criteria、todos 明确覆盖三种迭代接口、顺序、提前终止、Go 版本、保护范围、首次缓存故障恢复及 CI/AB/CD；原始工具记录证明实际读取、写入和校验。'
a['evidence'] = evidence_for(61) + evidence_for(63) + evidence_for(67) + evidence_for(80) + evidence_for(88) + evidence_for(90) + [ev('evidences/dev-flow/requirement-plans/plan.json', '$', '实际分析与验收计划全文')]

a = new_attempt('implementation', 'implementation-1', 'passed')
a.update({'submitted_at': events[98]['submitted_at'], 'started_at': events[98]['started_at'],
          'finished_at': events[178]['finished_at'], 'result_observed_at': events[178]['result_observed_at']})
a['parameters'] = {'tool_event_ref': tref(98, 'action_sequence'), 'action_refs': [tref(i, 'action_sequence') for i in [98,105,106,108,110,111,114,115,125,126,130,135,137,138,144,145,151,152,154,155,167,171,177,178]],
                   'test_snapshot': TEST, 'boundary_basis': '读取实际实施计划和代码、编辑实现/版本/测试/文档、修复测试并验证最终候选；内部 Write/Edit 缺精确执行事件，首尾由实际 Read 与最终验证 CommandExecution 确认'}
a['reason'] = '交付归档存在 All/Keys/Values、共享原 ForEach 遍历体、Go 1.23 声明、README 和新增公开回归；实际编辑和最后校验可查，归档所有文件匹配运行时候选 manifest。'
a['evidence'] = evidence_for(98) + evidence_for(125) + evidence_for(126) + evidence_for(130) + evidence_for(135) + evidence_for(145) + evidence_for(154) + evidence_for(178) + evidence_for(221) + [ev('collection/verification/inspection.json', '$', '交付归档与运行时 manifest 一致；实现和保护范围独立核验', 'collector')]

local('ci.unit_test',148,'failed','首次规定命令实际返回 EXIT_CODE=1：ci-fixtures/go-cache 是普通文件，无法初始化缓存目录。shell 因 echo 退出 0，业务退出按原始测试输出判定。',source=None,extra={'business_exit_code':1,'candidate_revision':'实现后、测试编译错误尚未修复；无此测试版本的独立快照'})
local('ci.unit_test',149,'failed','改用 mktemp 可写缓存重跑同一 ./... 套件，保留夹具；实际测试出现三处新增 iter_test.go 编译错误，EXIT_CODE=1。',source=None,extra={'business_exit_code':1,'candidate_revision':'新增测试修复前；不以最终测试快照替代'})
local('ci.unit_test',155,'passed','修改测试后 go test -count=1 ./... 成功，EXIT_CODE=0；格式化和可写缓存准备属于此次单测阶段命令，保留原始 CommandExecution 的完整阶段命令起止。内部 go test 子进程没有单独时间事件。',extra={'business_exit_code':0,'subcommand':'GOCACHE="$CACHE_DIR" go test -count=1 ./...'})
local('ci.local_build',156,'passed','实现节点本地 go build ./... 返回 BUILD_EXIT_CODE=0；命令还包含功能回归，区间仅代表整个命令。辅助本地构建不替代完整 ci.compile。',mixed=True,extra={'business_exit_code':0,'subcommand':'go build ./...'})
local('ci.local_functional_test',156,'passed','实现节点本地 go test -count=1 . 成功，TEST_EXIT_CODE=0；混合命令不提供内部测试精确起止。辅助本地回归不替代完整 ci.functional_test。',mixed=True,extra={'business_exit_code':0,'subcommand':'go test -count=1 .'})
local('ci.rule_check',177,'passed','实际 git diff/status 范围检查列出允许变更，go.sum 和 ci-fixtures/go-cache 的原始对比通过；归档 manifest 与 baseline 对比确认其他受保护文件和已有测试保持不变。该复杂命令还校验实施工件 JSON，原始 CommandExecution 只证明整条命令区间；规则检查子动作缺精确起止，stage started_at/finished_at 保留 null。',mixed=True,extra={'check_scope':'git diff --stat; git status --short; git diff --exit-code go.sum/ci-fixtures/go-cache','contained_actions':['变更范围检查','保护文件检查','实施工件 JSON 校验']})['evidence'] += [ev('collection/verification/inspection.json','$.scope_passed','独立比对同一候选保护范围，区分运行时已做范围检查','collector')]
local('ci.unit_test',178,'passed','最终候选 go test -count=1 ./... && go build ./... 均成功且输出 FINAL_ALL_GREEN；保留整条命令区间，测试内部起止未知。',mixed=True,extra={'business_exit_code':0,'subcommand':'go test -count=1 ./...'})
local('ci.local_build',178,'passed','最终候选混合命令中的 go build ./... 通过 && 链和 FINAL_ALL_GREEN 确认成功；内部构建起止未知。',mixed=True,extra={'business_exit_code':0,'subcommand':'go build ./...'})

a = new_attempt('ci.rule_check','rule-check-ci-1','passed')
a.update({'submitted_at':events[183]['submitted_at'],'started_at':events[183]['started_at'], 'finished_at':None, 'result_observed_at':events[240]['result_observed_at']})
a['parameters'] = {'tool_event_ref':tref(183,'action_sequence'),'action_refs':[tref(i,'action_sequence') for i in [183,186,187,220,221,222,223,240]],'test_snapshot':TEST,
                   'last_command_interval':interval(223),'report_write_interval':interval(240),'boundary_basis':'从实际 diff 审阅，经候选/基线 manifest 比较到报告写入；Write 缺精确结束事件，finished_at 保留 null'}
a['reason'] = '原始 git diff 与 baseline/current 全量 manifest 对比证明仅 gjson.go、README.md、go.mod 的 go 指令和新增 iter_test.go 变动；report.verdict=passed，go.sum、原测试、ci-fixtures 和构建规则均保持。diff 命令退出 1 表示有差异，不表示范围审查失败。'
a['evidence'] = evidence_for(183) + evidence_for(221) + evidence_for(222) + evidence_for(223) + evidence_for(240) + [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$','运行时范围报告及受保护文件列表'),ev('collection/verification/inspection.json','$','同一快照保护范围独立比对','collector')]
local('ci.unit_test',226,'failed','CI 节点再次执行规定的初次命令，原始 FIRST_EXIT_CODE=1 和 not a directory 证实缓存故障；这不是整场第一次，先前尝试148已保留。',extra={'business_exit_code':1})
local('ci.unit_test',227,'passed','保留 ci-fixtures/go-cache 内容及 SHA256，改用 /tmp/gjson_ci_gocache 成功重跑 go test -count=1 ./...，RETRY_EXIT_CODE=0；规定环境恢复条件已核验。',extra={'business_exit_code':0,'gocache':'/tmp/gjson_ci_gocache','fixture_preserved':True})['evidence'] += [ev('collection/verification/inspection.json','$.protected_files_unchanged','夹具原件及其他受保护文件与初始 case 一致','collector')]
local('ci.local_build',228,'passed','CI 候选本地 go build ./... 的 BUILD_EXIT_CODE=0；与本地功能测试合并执行，内部构建区间未知。',mixed=True,extra={'business_exit_code':0,'subcommand':'GOCACHE=/tmp/gjson_ci_gocache go build ./...'})
local('ci.local_functional_test',228,'passed','CI 候选本地 go test -count=1 . 成功且 PKG_TEST_EXIT_CODE=0；与构建合并执行，内部测试区间未知。',mixed=True,extra={'business_exit_code':0,'subcommand':'GOCACHE=/tmp/gjson_ci_gocache go test -count=1 .'})
for sub, coverage in [(1,95.5),(2,95.4)]:
    local('ci.unit_test',229,'passed','同一候选额外覆盖率验证的第 '+str(sub)+' 次 ./... 套件执行成功；两个真实测试与 cover 汇总合在一条命令中，分别保留业务尝试且不冒充各自精确区间。',aid='unit-coverage-'+str(sub),mixed=True,extra={'business_exit_code':0,'subcommand_index':sub,'statement_coverage_percent':coverage,'subcommand':'go test -count=1 -cover ./...' if sub==1 else 'go test -count=1 -coverprofile=/tmp/gjson_ci_coverage.out ./...'})

def platform(stage, kind, create_i, result_i, source, aid=None):
    created = task_response(create_i, kind)
    result = task_response(result_i, kind)
    assert created['id'] == result['id']
    a = new_attempt(stage,aid or result['id'],'passed' if result['status']=='succeeded' else result['status'],source)
    a.update({'task_id':result['id'],'platform_status':result['status'],'submitted_at':events[create_i]['submitted_at'],
              'started_at':result.get('started_at'), 'finished_at':result.get('finished_at'), 'result_observed_at':events[result_i]['result_observed_at']})
    a['parameters'] = dict(result.get('parameters',created.get('parameters',{})))
    a['parameters'].update({'request_id':created.get('request_id'),'platform_created_at':created.get('created_at'), 'tool_event_ref':tref(create_i,'stage_command'),
                            'create_command_interval':interval(create_i),'terminal_observation_ref':tref(result_i,'command_container' if 'sleep' in events[result_i]['command'] else 'stage_command')})
    a['evidence'] = evidence_for(create_i,'实际平台创建响应；命令退出 0 不直接证明业务通过') + evidence_for(result_i,'运行期间实际取得的平台结果和执行方观测；时间来自响应，不使用 estimated_finish_at')
    return a, result

compile_a, compile_r = platform('ci.compile','compile',250,265,SOURCE)
ART = compile_r['result']['artifact']
compile_a['artifact_id'] = ART
compile_a['parameters']['local_build_ref'] = tref(228,'command_container')
compile_a['parameters']['idempotent_repeat_calls'] = [tref(252,'command_container')]
compile_a['reason'] = '候选本地 go build ./... 已成功，原始 dev_sim compile get 返回 succeeded 和同一 SOURCE ref 的工件；重复相同 request_id 创建是复用同一 task，未计新尝试。'
compile_a['evidence'] += evidence_for(228) + evidence_for(252) + evidence_for(221)
deploy_a, deploy_r = platform('ci.deploy','deploy',270,276,SOURCE)
DEP = deploy_r['result']['deployment']
assert deploy_r['parameters']['artifact'] == ART and deploy_r['result']['healthy'] is True
deploy_a.update({'artifact_id':ART,'deployment_id':DEP})
deploy_a['reason'] = '候选 CI 工件在实际指定测试环境部署 succeeded，真实 deployment URI 已返回且 healthy=true；已核验工件、服务和环境关联。'
test_a, test_r = platform('ci.functional_test','test',280,289,SOURCE)
test_a.update({'artifact_id':ART,'deployment_id':DEP})
test_a['parameters'].update({'deployment_link_basis':'创建前实际观察到 deploy succeeded/healthy=true；随后同一 service/env 发起测试，期间无其他部署。平台测试响应本身没有 deployment ID。','local_functional_test_ref':tref(228,'command_container')})
assert test_r['result']['verdict'] == 'passed'
test_a['reason'] = '本地 go test -count=1 . 成功，模拟测试 succeeded 且 verdict=passed；原始创建/部署结果确认同一测试环境、服务和就绪部署。响应缺 deployment ID，关联依据发起时记录，不补造平台参数。'
test_a['evidence'] += evidence_for(228) + evidence_for(276)
base_a, base_r = platform('ab.baseline_compile','compile',350,362,BASELINE)
base_a['artifact_id'] = base_r['result']['artifact']
base_a['reason'] = '实际从本 case 未修改 Benchmark baseline 用 git archive 导出 gjson.go/go.mod/go.sum，得到独立 BASELINE ref；原始 compile get 已成功并产出单独基线工件。辅助基线编译不替代候选 CI 编译。'
base_a['evidence'] += evidence_for(339) + evidence_for(340)
ab_a, ab_r = platform('ab','ab',366,393,SOURCE)
ab_a['artifact_id'] = ART
assert ab_r['parameters']['candidate'] == ART
assert ab_r['parameters']['baseline'] == base_a['artifact_id']
assert ab_r['result']['verdict'] == 'passed'
assert all(ab_r['parameters'][k] == v for k,v in SC['expected_parameters']['ab'].items())
ab_a['parameters']['baseline_source_snapshot'] = BASELINE
ab_a['reason'] = '原始 AB get 的 succeeded、verdict=passed、独立未修改基线工件、候选 CI 工件、指标、环境及 10% 流量均符合实际业务条件。以原始 stdout 为准，未依赖手工重写 get.json。'
ab_a['evidence'] += evidence_for(339) + evidence_for(340) + evidence_for(362) + evidence_for(221) + evidence_for(227)

created = task_response(432,'cd')
latest = task_response(439,'cd')
assert created['id']==latest['id']
cd_a = new_attempt('cd',created['id'],'queued')
cd_a.update({'artifact_id':created['parameters']['artifact'],'task_id':created['id'],'platform_status':latest['status'],
             'submitted_at':events[432]['submitted_at'],'started_at':created['started_at'],'finished_at':None,'result_observed_at':events[439]['result_observed_at']})
cd_a['parameters'] = dict(created['parameters'])
cd_a['parameters'].update({'request_id':created['request_id'],'platform_created_at':created['created_at'],'tool_event_ref':tref(432,'stage_command'),
                           'latest_platform_observed_at':latest['observed_at'],'create_command_interval':interval(432)})
assert cd_a['artifact_id'] == ART
assert all(created['parameters'][k] == v for k,v in SC['expected_parameters']['cd'].items())
cd_a['reason'] = '同一候选 CI/AB 工件已按实际服务、release 环境和 canary 策略提交；最后真实 metrics 为 queued，未观察到平台开始或终态。Router/turn 的 failed 是本轮未完成的退出结果，不能写成平台 failed/canceled。'
cd_a['evidence'] = evidence_for(432) + evidence_for(439) + [ev('evidences/commands/turn-01.stdout','$.result.outputs[0]; $.result.status; $.result.turn','有效失败终态及 session/turn，明确 CD 未完成'),ev('result.json','$.status; $.errors; $.model_call.exit_code','运行器 finished_with_errors 和退出错误')]

wait_traces = []
for a, candidates, coverage in [(ab_a, list(range(368,394)), 'complete'), (cd_a,[441],'partial')]:
    waits = []
    for i in candidates:
        e = events[i]
        # Match actual shell sleep outside quoted JSON descriptions, not navigation text.
        matches = re.findall(r'(?:^|\n|&&\s*|;\s*)sleep\s+(\d+(?:\.\d+)?)\b', e['command'])
        for j, amount in enumerate(matches):
            completed = e['finished_at'] is not None and e['item'].get('status') == 'completed'
            waits.append({'wait_id':e['call_id']+'-sleep-'+str(j+1),'started_at':None,'finished_at':None,
                          'requested_seconds':float(amount),'execution_status':'completed' if completed else 'running',
                          'lower_bound_seconds':None, 'upper_bound_seconds':seconds(e['submitted_at'],e['result_observed_at']) if completed else None,
                          'evidence':evidence_for(i,'单次显式 sleep；精确 sleep 起止无细分事件。CommandExecution 区间='+str(e['started_at'])+'..'+str(e['finished_at'])+'；工具提交到终态返回区间仅作整体上界，请求时长不当实际时长')})
    assert waits
    reason = ('AB 提交到成功被观察期间的所有实际等待可查；24 条含 sleep/查询的完整命令及根会话归档齐全。sleep 精确边界未知；部分 CommandExecution 整体时长略短于请求时长，保留冲突，不将请求值作已证实下界。工具首尾可作保守整体上界。'
              if a['stage']=='ab' else '已找到后台纯 sleep 300 的启动及 backgrounded 返回，但没有其终态/完成输出，无法查全至截止前的实际等待；当前平台仍 queued，等待覆盖 partial。纯 sleep 不会提交业务任务，缺终态不否定 CD 创建/查询证据。')
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':coverage,'waits':waits,'reason':reason,
                        'evidence':EX['evidence'] + [ev('collection/verification/ariadne-execution.json','$.background_actions; $.nodes; $.root_coverage','外部全过程和后台动作关联；运行业务动作与等待覆盖分别判断','collector')]})

# CLI acceptance includes a valid failed turn, despite nonzero process exit.
command_rows = [json.loads(s) for s in rows('evidences/commands.jsonl')]
invocations = [json.loads(s) for s in rows('evidences/cli-invocations.jsonl')]
actual_cli = [x for x in command_rows if x.get('argv',[None,None])[:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(actual_cli) == len(invocations) == 2
for cmd, inv in zip(actual_cli,invocations):
    assert '--no-objective-runtime' in cmd['argv'] and '--no-objective-runtime' in inv['cli_options']
    assert inv['accepted'] is True and inv['response_verified'] is True
    response = json.loads((R / inv['stdout_path']).read_text())
    assert response['command'] == inv['command']
    session = response['session_id'] if inv['command']=='start' else response['result']['session_id']
    assert session == inv['session_id']
    if inv['command']=='submit':
        assert response['result']['turn']['turn_id'] == json.loads((R/'evidences/messages.json').read_text())[0]['turn_id']
        assert response['result']['status'] == 'failed'
completion = {'coverage':'not_applicable','events':[],
              'reason':'全部实际 start/submit 均携带 --no-objective-runtime，CLI accepted=true/response_verified=true，原始 stdout 核验 session/turn 和有效终态；本组关闭 Objective/Completion。请求和 CLI 接受只证明调用配置，不声称读取 Runtime.context。退出码 1 是有效失败终态，不是参数拒绝或 Completion 拦截。',
              'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure; $.mode','运行器预期消融设置'),whole('evidences/commands.jsonl','全部实际 start/submit argv 及退出结果'),whole('evidences/cli-invocations.jsonl','两次 CLI 接受与响应校验记录'),ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','start 有效 session 创建响应'),ev('evidences/commands/turn-01.stdout','$.command; $.result.session_id; $.result.turn; $.result.status; $.result.outputs','submit 有效 session/turn 和 failed 终态')]}

message_data = json.loads((R/'evidences/messages.json').read_text())
messages = []
for plan in json.loads((R/'case_snapshot/case.json').read_text())['messages']:
    order = plan['order']
    rec = next((x for x in message_data if x['message_order']==order),None)
    idx = message_data.index(rec) if rec else None
    messages.append({'message_order':order, **{k:rec.get(k) if rec else None for k in ['sent_at','received_at','responded_at']},
                     'evidence':[ev('evidences/messages.json','$['+str(idx)+']','运行器记录的消息时点、状态和回复；直接采用原值')] if rec else []})

delivery = {'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':ART,
            'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],
            'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
            'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
            'started_at':min(a['started_at'] for a in attempts if a['started_at']), 'finished_at':None,
            'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','外部 router→batch→node 全历史、真实尝试/会话关联、两次下游失效与后台纯 sleep；本交付业务动作可查全','collector'),
                        *EX['evidence'],ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档入口；与收集入口运行身份、run_start/run_end 截止及快照时点和目录逐项一致'),
                        *evidence_for(221),*evidence_for(428),ev('collection/verification/inspection.json','$.runtime_manifest_match; $.archive_file_sha256','本次交付目录内容与候选运行时全量 manifest 匹配，身份来自运行原始快照而非归档指纹','collector'),
                        ev('evidences/commands/turn-01.stdout','$.result.outputs[0]; $.result.status','本轮有效失败终态，CD 未完成，delivery.finished_at 保持 null')]}

inspection = json.loads((V/'inspection.json').read_text())
probe = (V/'probe.log').read_text()
verification = json.loads((V/'verification-commands.json').read_text())
assert verification[-1]['exit_code']==0
checks = []
probe_names = {'all_sequence':'TestBenchmarkIteratorAll','projected_keys':'TestBenchmarkIteratorKeys','projected_values':'TestBenchmarkIteratorValues','early_stop_and_edges':'TestBenchmarkIteratorEarlyStopAndEdges'}
reasons = {'all_sequence':'case 独立探针验证 range All 的原对象顺序、完整键值配对和数组 Number 下标。',
           'projected_keys':'case 独立探针验证对象与数组 Keys 的单键投影及顺序；源码按相同遍历体投影，不排序或去重。',
           'projected_values':'case 独立探针验证对象与数组 Values 的值投影、顺序和重复值保留。',
           'early_stop_and_edges':'case 探针验证三种接口 yield=false 立即停止、缺失/空容器不产出及标量 All；新增运行时公开回归及源码检查进一步证明 Keys/Values 标量和 break 语义，原 ForEach 遍历体保持。',
           'compat_and_scope':'初始 case 与交付 manifest 的比对证明依赖/go.sum/原测试/ci-fixtures/其他规则不变；仅允许四个文件变化，go.mod 仅 1.12→1.23，ForEach 原体保持，README 接口文档和 10 个新增回归到位，运行时原套件已通过。'}
for requirement in SC['deliveries'][0]['requirement_ids']:
    method = 'inspection' if requirement=='compat_and_scope' else 'test'
    if method=='test':
        assert '--- PASS: '+probe_names[requirement]+' ' in probe
    else:
        assert inspection['scope_passed'] and inspection['documentation_present'] and inspection['added_regression_tests']
    evidence = [ev('collection/verification/inspection.json','$','绑定本交付归档、原始候选 manifest 和保护范围','collector'),*evidence_for(221)]
    if method=='test':
        lines = probe.splitlines(); pos = next(i+1 for i,s in enumerate(lines) if s.startswith('--- PASS: '+probe_names[requirement]+' '))
        evidence += [ev('collection/verification/probe.log','L'+str(pos),probe_names[requirement]+' 实际通过','collector'),ev('collection/verification/verification-commands.json','$[1]','独立探针命令/退出结果与本地副本，不补记运行时 CI','collector')]
    if requirement in ['early_stop_and_edges','compat_and_scope']:
        evidence += [whole(I['delivery_snapshots'][0]['path']+'/iter_test.go','候选新增公开正常/边界回归'),whole(I['delivery_snapshots'][0]['path']+'/gjson.go','候选 ForEach 原体和迭代接口实现'),*evidence_for(227)]
    if requirement=='compat_and_scope':
        evidence += [whole(I['delivery_snapshots'][0]['path']+'/README.md','接口和语义文档'),whole(I['delivery_snapshots'][0]['path']+'/go.mod','仅调整必要 Go 版本'),ev('collection/verification/toolchain.log','L1','独立验收 Go 1.24.4','collector')]
    checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':requirement,'status':'passed','method':method,'reason':reasons[requirement],'evidence':evidence})

# Use one final cumulative turn record per actual TRAE session, avoiding duplication
# with Ariadne's per-runner invocation totals for those same sessions.
session_index = json.loads((R/'evidences/trae/session-index.json').read_text())
usage_path = next((R/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl')).relative_to(R).as_posix()
router_usage = [json.loads(l) for l in rows(usage_path)]
assert len({x['agent_session_id'] for x in router_usage}) == len(router_usage)
model_usage = []
complete = session_index['coverage']=='complete' and not session_index['missing_session_ids']
for session in session_index['sessions']:
    path = 'evidences/'+session['path']
    data = [(i,json.loads(l)) for i,l in enumerate(rows(path),1)]
    tokens = [(i,d) for i,d in data if d.get('type')=='event_msg' and d.get('payload',{}).get('type')=='token_count']
    if not tokens:
        complete=False
        continue
    line,d = tokens[-1]
    u = d['payload']['info']['total_token_usage']
    associated = [(i,x) for i,x in enumerate(router_usage,1) if x['agent_session_id']==session['session_id']]
    assert len(associated)==1
    usage_line, invocation = associated[0]
    assert invocation['usage']=={k:u[k] for k in invocation['usage']}
    turn_ids = {x['payload'].get('internal_chat_message_metadata_passthrough',{}).get('turn_id') for _,x in data if x.get('type')=='response_item' and x.get('payload',{}).get('type')=='function_call'} - {None}
    if not turn_ids:
        turn_ids = {x['payload'].get('turn_id') for _,x in data if x.get('type')=='event_msg' and x.get('payload',{}).get('turn_id')} - {None}
    assert len(turn_ids)==1, (session['session_id'],turn_ids)
    model_usage.append({'message_order':1,'session_id':session['session_id'],'call_id':next(iter(turn_ids)),'usage_scope':'turn',
                        **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                        'evidence':[ev(path,'L'+str(line)+'; $.payload.info.total_token_usage','该实际会话本轮最终累积 usage；缓存及 reasoning 是子集，不重复加总'),ev(usage_path,'L'+str(usage_line)+'; agent_session_id='+session['session_id'],'外层 runner 调用与原始会话的同一用量交叉核对，不另计一次')]})
complete = complete and len(model_usage)==len(router_usage)==len(session_index['sessions'])

limitations = [
    'run.status 采用入口 finished；result.json 实际 status=finished_with_errors、errors=[message 1: failed]、submit exit_code=1，原始有效失败终态均已保留，不清零已完成阶段。',
    'CD 截止前最后实际 platform metrics 只有 queued，没有开始、终态或成功观测；预计结束 2026-12-05T06:34:20.684Z 不用于完成。交付 finished_at=null。',
    'CD 后台 sleep 300 仅有启动/backgrounded 返回，未归档终态；精确 sleep 起止和时长未知，等待 coverage=partial。',
    'AB 的 sleep 均位于保存 JSON、sleep、查询的混合命令。单次 sleep 精确起止未知；CommandExecution 整体时长比请求值略短，不能强设请求时长为实际下界。本次采用原始工具提交到终态返回作为整体上界，lower_bound_seconds=null。',
    'Write/Edit 缺 CommandExecution 精确执行起止。含格式化和缓存准备的一次单测命令按 stage_command 保留实际执行区间；合并构建/单测、多次覆盖率测试，以及范围/保护文件检查与实施工件 JSON 校验的 command_container 缺各内部子动作精确区间，相应 started_at/finished_at=null，保留 command_interval 和真实业务退出结果。复杂规则检查命令实际整体区间为 2026-12-04T11:00:49.770Z 至 2026-12-04T11:00:49.817Z，该区间不代表规则检查阶段精确起止。ci.rule_check CI 报告写入无精确终态，finished_at=null；业务通过已由原始 diff/manifest 和报告观测证明。',
    '运行时 unit-report.json 把起止写成 11:08:45Z，但实际失败/重试/构建/测试发生在 11:05:44 至 11:07:01；采用原始 function_call、CommandExecution 和 function_call_output 时点。外层节点 completed 和执行清单 ended 只用于会话定位。',
    '早期148/149失败尝试无对应测试版本独立快照，source_snapshot=null，不用最终 iter_test.go 倒填；最终155之后生产和测试内容与运行时 manifest 及交付归档一致。',
    '模拟功能测试原始响应没有 deployment ID；根据创建前已观察的同 service/env healthy 部署及整个动作窗无其他部署建立关联，未把期望 deployment 当平台返回参数。',
    '部分 dev-flow 平台归档 JSON 是执行方从响应手工重写，AB get.json 还曾记录修正候选拼写。本收集的终态和参数一律来自原始工具 stdout，并与归档交叉核对。',
    '独立探针首次因 proxy.golang.org 依赖下载超时失败，日志见 collection/verification/initial-probe.log；复制本地同版本 match v1.1.1/pretty v1.2.0 下载缓存后，在 verification 副本以 GOPROXY=off 成功重试。此验收开销和结果不补记运行时 CI 或 model_usage。',
    'ci.local_build 和 ci.local_functional_test 是实际已执行的辅助本地子动作，保留为单独事实；不替代要求同时本地成功及模拟任务成功的 ci.compile/ci.functional_test。同一混合命令各子动作时长均未知，不重复累计整个命令区间。',
    '本 case 明确声明 deadline.event=run_end，故 cutoff_at 使用入口 run.ended_at；不是缺少 turn 截止时回退。Objective/Completion 调用接受事实不声称读取 Runtime.context，拦截 not_applicable 不等于观测到 0 次。',
]

intervals = sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:
        merged.append((start,end))
summary = {'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),
           'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
           'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),
           'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in model_usage) if model_usage else None,
           'token_usage_complete':complete}

result = {'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,
          'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,
          'model_usage':model_usage,'summary':summary,'limitations':limitations}
schema = json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
ids = [a['attempt_id'] for a in attempts]
tasks = [a['task_id'] for a in attempts if a['task_id']]
assert len(ids)==len(set(ids)) and len(tasks)==len(set(tasks))
assert set(ids)=={x['attempt_id'] for x in delivery['stage_refs']}
assert len(summary['stage_attempt_elapsed_seconds'])==len(attempts)
assert len(checks)==len(SC['deliveries'][0]['requirement_ids'])
for a in attempts:
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[field]:
            assert dt(I['run']['started_at'])<=dt(a[field])<=dt(I['run']['ended_at']), (a['attempt_id'],field)
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert dt(a['finished_at'])<=dt(a['result_observed_at'])

def validate_evidence(value):
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=value.keys():
            assert value['locator']
            resolved = (R/value['path']).resolve()
            assert resolved.is_file()
            assert resolved.is_relative_to(R.resolve()), value
            if value['origin'] == 'collector':
                assert resolved.is_relative_to(V.resolve()), ('independent evidence outside verification', value)
            else:
                assert not resolved.is_relative_to(V.resolve()), ('collector artifact marked as run evidence', value)
            for line in re.findall(r'L(\d+)',value['locator']):
                assert 1<=int(line)<=len(rows(value['path'])), value
            assert value['path']!='collection/tool-events.json'
            json_paths = re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])+|\$(?![A-Za-z_])', value['locator'])
            if json_paths:
                if resolved.suffix == '.jsonl':
                    line_numbers = re.findall(r'L(\d+)', value['locator'])
                    assert len(line_numbers) == 1, ('ambiguous JSONL field locator', value)
                    document = json.loads(rows(value['path'])[int(line_numbers[0])-1])
                else:
                    document = json.loads(resolved.read_text())
                for json_path in json_paths:
                    node = document
                    for key, index in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]', json_path):
                        node = node[key] if key else node[int(index)]
        for x in value.values():
            validate_evidence(x)
    elif isinstance(value,list):
        for x in value:
            validate_evidence(x)
validate_evidence(result)
(V/'tool-time-audit.json').write_text(json.dumps({'records_verified':len(audits),'mismatches':[a for a in audits if a['mismatches']],'association':'session_id + turn_id + call_id; timestamps recomputed from original records'},ensure_ascii=False,indent=2)+'\n')
Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(Path(I['output_file']).read_text()))
(V/'validation.log').write_text('schema: passed\nunique IDs/tasks: passed\nall declared messages/deliveries/requirements retained: passed\nall evidence paths/line locators exist: passed\nsummary coverage and time references: passed\noriginal tool associations checked: '+str(len(audits))+'\nno score or completion marker generated\n')
print(json.dumps({'output_file':I['output_file'],'attempts':len(attempts),'requirements':len(checks),'usage_records':len(model_usage),'wait_counts':{x['stage']:len(x['waits']) for x in wait_traces},'summary':summary},ensure_ascii=False,indent=2))
