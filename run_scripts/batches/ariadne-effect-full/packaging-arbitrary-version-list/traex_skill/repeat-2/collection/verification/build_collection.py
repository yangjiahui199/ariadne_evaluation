import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN/'collection/collect-input.json').read_text())
SESSION = Path(INPUT['sessions'][0]['path'])
ROWS = [json.loads(x) for x in (RUN/SESSION).read_text().splitlines()]
DELIVERY = 'packaging-arbitrary-version-list'
SOURCE = '5766654f8e59345a880b0ce1bfe364eaf142de26cde5173a7b06da4d56f88db9'
BASELINE = 'fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a'
ARTIFACT = 'sim://artifacts/compile_6f2d487d177c865b751b69b51b87173a'
DEPLOYMENT = 'sim://deployments/deploy_676a286993feb359a7a6e25ae3553027'

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def rowev(line, note):
    return ev(SESSION, 'line '+str(line)+'; ordinal '+str(ROWS[line-1]['ordinal']), note)

def ce(file, locator, note):
    return ev('collection/verification/'+file, locator, note, 'collector')

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def seconds(a,b):
    return (dt(b)-dt(a)).total_seconds() if a and b else None

def from_ms(n):
    return datetime.fromtimestamp(n/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if n is not None else None

CALLS = {}
OUTPUTS = {}
COMPLETED = {}
for line, row in enumerate(ROWS,1):
    p = row.get('payload',{})
    if p.get('type') == 'function_call':
        CALLS[p['call_id']] = (line, row, json.loads(p['arguments']))
    elif p.get('type') == 'function_call_output':
        OUTPUTS[p['call_id']] = (line, row)
    elif p.get('type') == 'item_completed' and p.get('item',{}).get('type') == 'CommandExecution':
        COMPLETED.setdefault(p['item']['id'],[]).append((line,row))

def local(stage, call_line, status, reason, attempt_id=None):
    row = ROWS[call_line-1]; p = row['payload']; cid = p['call_id']
    out_line, out = OUTPUTS[cid]
    events = COMPLETED.get(cid,[])
    completed = [x for x in events if x[1]['payload']['item'].get('status')=='completed']
    end_event = completed[-1] if completed else None
    start = from_ms(end_event[1]['payload'].get('started_at_ms')) if end_event else None
    end = from_ms(end_event[1]['payload'].get('completed_at_ms')) if end_event else None
    if not start: start = row['timestamp']
    if not end: end = out['timestamp']
    e = [rowev(call_line,'实际阶段动作及参数'), rowev(out_line,'运行期间执行方收到的结果')]
    if end_event: e.append(rowev(end_event[0],'CommandExecution 终态、命令计时和 shell 退出码'))
    return {'delivery_id':DELIVERY,'message_order':1,'stage':stage,
            'attempt_id':attempt_id or stage.replace('.','-')+'-'+str(call_line),
            'source_snapshot':SOURCE,'artifact_id':None,'deployment_id':None,'task_id':None,
            'status':status,'platform_status':None,'submitted_at':row['timestamp'],
            'started_at':start,'finished_at':end,'result_observed_at':out['timestamp'],
            'parameters':json.loads(p['arguments']),'reason':reason,'evidence':e}

attempts = []
analysis = local('requirement_analysis',466,'passed',
    '运行期间写入需求计划，包含功能、兼容性、允许与保护范围、本地验收及 AB/CD 参数；这是业务分析产物证据。分析起点不可精确确定，提交时间仅表示计划写入动作。',
    'requirement-analysis-1')
analysis.update(source_snapshot=None,started_at=None)
analysis['evidence'].append(ev('evidences/dev-flow/requirement-plans/plan.json',
    '$.requirements; $.constraints; $.ci_todos; $.ab_todo; $.cd_todo','实际计划覆盖要求和验收项'))
attempts.append(analysis)
implementation = local('implementation',159,'passed',
    '实际修改解析器并增补测试和 changelog；交付副本与从 case 基线按运行 Edit 事件重建的三个文件逐字一致。需求具体正确性另由独立验收记录。',
    'implementation-1')
implementation['finished_at'] = ROWS[416]['timestamp']
implementation['result_observed_at'] = ROWS[416]['timestamp']
implementation['evidence'] += [rowev(222,'新增自动化回归的 Edit 事件'),rowev(413,'最终 changelog 修改'),
    rowev(417,'最后代码文档修改成功结果'),rowev(441,'清理生成字节码后源码与测试快照的实际返回值'),
    ce('scope-inspection.json','$.runtime_edit_replay_matches_delivery','重建修改与交付副本一致'),
    ce('probe.log','lines 1-9','独立需求探针全部通过')]
attempts.append(implementation)
rule=local('ci.rule_check',421,'passed',
    '实际 git status 和 git diff 显示仅三个允许文件发生版本控制变更，未改保护文件；独立基线全文件比较和运行修改重建确认此范围。稍后的 clean 快照排除了生成字节码。',
    'rule-check-1')
rule['evidence'] += [rowev(441,'实际清洁源码和测试输入快照'),
    ce('scope-inspection.json','$.changed_files; $.scope_passed','case 基线与交付快照的全部文件比较')]
attempts.append(rule)
unit=local('ci.unit_test',237,'passed',
    '实际指定命令执行完毕，pytest 汇总为 5419 passed, 1 skipped；唯一跳过为既有 copy.replace() 需要 Python 3.13。shell 管道退出码为 0，pytest 本身退出码未单独保存；零失败、零错误的完整汇总证明单测业务通过。未要求覆盖率阈值。',
    'unit-test-1')
unit['parameters'].update(test_scope='tests/test_requirements.py',pytest_exit_code=None,shell_exit_code=0,passed=5419,skipped=1)
attempts.append(unit)
local_compile=local('ci.local_compile',243,'passed',
    '同一次 shell 调用先执行 compileall，只有成功才输出 compileall OK 并进入回归测试。该子步骤的精确起止未独立记录，未用组合命令时间冒充其精确边界。',
    'local-compile-1')
local_compile.update(started_at=None,finished_at=None)
local_compile['parameters']={'command':'python3 -m compileall -q src/packaging','parent_call_id':ROWS[242]['payload']['call_id']}
attempts.append(local_compile)
local_regression=local('ci.local_functional_test',243,'passed',
    '实际指定本地回归输出 7923 passed, 1 skipped；跳过为既有 Python 3.13 功能。与 compileall 同一 shell 调用，子步骤精确边界未知。平台功能测试单独保留。',
    'local-regression-1')
local_regression.update(started_at=None,finished_at=None)
local_regression['parameters'].update(test_scope='tests/test_requirements.py tests/test_markers.py',pytest_exit_code=None,shell_exit_code=0,passed=7923,skipped=1)
attempts.append(local_regression)
attempts.append(local('ci.unit_test',251,'failed',
    '额外执行 tests/ 全量测试，在 collection 阶段报告 22 errors，不能以末端 tail 的 shell 退出码 0 当作 pytest 通过。该范围不是本 case 必需单测。',
    'unit-test-full-suite-1'))
attempts.append(local('ci.unit_test',260,'failed',
    '额外 test_specifiers.py 首次执行因 ModuleNotFoundError: pretend 发生 collection error。head 管道返回 0 不改变测试失败事实。',
    'unit-test-specifiers-1'))
attempts.append(local('ci.unit_test',268,'passed',
    '安装临时依赖 pretend 后重试额外 test_specifiers.py，2097 passed, 2 skipped；跳过为 Python 3.13 的既有 copy.replace 功能。',
    'unit-test-specifiers-2'))

platform_cfg = [
    ('ci.compile','compile_6f2d487d177c865b751b69b51b87173a',480,638),
    ('ab.baseline_compile','compile_74dd98cd0d2e319e6a9af59ebc290932',481,681),
    ('ci.deploy','deploy_676a286993feb359a7a6e25ae3553027',644,754),
    ('ci.functional_test','test_fc4f8ab35d61214d2cf0e72026f7b84a',760,840),
    ('ab','ab_dc713ae1d843030f5d62280075d1412f',854,1476),
    ('cd','cd_e1ec52241fdfe4fb8450429c9a980147',1489,3559),
]
platform_index = {}
for stage,task_id,create_line,get_line in platform_cfg:
    kind=task_id.split('_')[0]
    task_path=f'evidences/dev-sim-data/tasks/{kind}/{task_id}/task.json'
    task=json.loads((RUN/task_path).read_text())
    create_id=ROWS[create_line-1]['payload']['call_id']
    create_out_line,create_out=OUTPUTS[create_id]
    creation=json.loads(create_out['payload']['output'])
    get_id=ROWS[get_line-1]['payload']['call_id']
    out_line,out=OUTPUTS[get_id]
    result=json.loads(out['payload']['output'])
    assert result['status']=='succeeded'
    artifact=result['result'].get('artifact') or result['result'].get('candidate')
    if stage in ['ci.functional_test','ab','cd']: artifact=ARTIFACT
    deployment=result['result'].get('deployment')
    if stage=='ci.functional_test': deployment=DEPLOYMENT
    reason={
        'ci.compile':'运行 full get 实际返回候选编译 succeeded、artifact 和 created/started/finished 时间；同一候选此前 compileall 成功。',
        'ab.baseline_compile':'独立基线编译 get 成功，ref 来自 git archive HEAD 的未修改 case 源码；基线工件与候选不同。',
        'ci.deploy':'get 返回同一候选工件在指定测试环境 succeeded、真实 deployment 和 healthy=true。',
        'ci.functional_test':'此前同候选指定本地回归通过；此平台 get 返回指定 suite/service/env 的 verdict=passed。创建时同服务环境只有一条已就绪部署，使用紧邻的部署结果证明关联，平台未直接返回 deployment ID。',
        'ab':'get 返回正确基线/候选/指标/环境/10% 流量的 succeeded 和 verdict=passed；基线源码对应未修改 case 输入。',
        'cd':'get 返回同一候选工件、指定服务/发布环境/canary 的 succeeded 和 verdict=released。',
    }[stage]
    if 'finished_at' not in result:
        reason+=' 运行将 get 结果裁剪为 status/result/error，精确平台开始和终态时间未保留；task.json simulation 和预生成 timeline 的计划时间不补为实际时间。'
    evidence=[rowev(create_line,'实际创建命令和参数'),rowev(create_out_line,'创建响应、真实 task ID 和提交时间'),
              rowev(get_line,'执行方终态读取命令'),rowev(out_line,'截止前执行方实际收到成功业务终态与结果'),
              ev(task_path,'$.id; $.created_at; $.parameters','归档任务身份和输入；不使用 simulation 计划终态证明完成')]
    if stage=='ci.compile': evidence += local_compile['evidence']+[rowev(441,'编译 ref 的真实候选源码快照')]
    if stage=='ab.baseline_compile': evidence.append(rowev(428,'从未修改 HEAD 导出 src 得到基线源码快照和解析器 SHA256'))
    if stage=='ci.functional_test': evidence += local_regression['evidence']+[rowev(756,'发起测试前，同服务环境的就绪部署与工件')]
    if stage=='ab': evidence += [rowev(428,'基线来源'),rowev(640,'CI 候选工件来源'),rowev(842,'发起 AB 前平台功能回归通过')]
    if stage=='cd': evidence += [rowev(1478,'发起 CD 前同候选 AB 结果')]
    attempt={'delivery_id':DELIVERY,'message_order':1,'stage':stage,'attempt_id':task_id,
             'source_snapshot':BASELINE if stage=='ab.baseline_compile' else SOURCE,
             'artifact_id':artifact,'deployment_id':deployment,'task_id':task_id,'status':'passed',
             'platform_status':result['status'],'submitted_at':creation['created_at'],
             'started_at':result.get('started_at'),'finished_at':result.get('finished_at'),
             'result_observed_at':out['timestamp'],'parameters':task['parameters'],
             'reason':reason,'evidence':evidence}
    attempts.append(attempt)
    platform_index[stage]=attempt

final_rule=local('ci.rule_check',3577,'passed',
    '运行结束前再次 git diff --stat 和 git status，仍仅三个允许业务文件；其它未跟踪目录是 dev_sim、skill 与流程生成物。交付独立全文件比对确认没有其它业务改动。',
    'rule-check-final')
final_rule['evidence'].append(ce('scope-inspection.json','$.changed_files','完整交付范围检查'))
attempts.append(final_rule)

wait_traces=[]
for stage in ['ab','cd']:
    a=platform_index[stage]
    waits=[]
    for cid,(line,row,args) in CALLS.items():
        command=args.get('command','')
        match=re.search(r'^sleep ([0-9]+)(?:;|\s+&&)',command)
        if not match or not(dt(a['submitted_at']) <= dt(row['timestamp']) <= dt(a['result_observed_at'])):continue
        out_line,out=OUTPUTS[cid]
        completion=[(l,x) for l,x in COMPLETED.get(cid,[]) if x['payload']['item'].get('status')=='completed']
        assert len(completion)==1
        complete_line,complete_row=completion[0]
        assert complete_row['payload']['item'].get('exit_code')==0
        requested=int(match[1])
        wait_evidence=[rowev(line,'单次显式 sleep 请求；调用起点仅用于整个工具执行的上界'),
                       rowev(complete_line,'对应命令实际执行完成，exit_code=0；命令内部 sleep 起止未独立打点'),
                       rowev(out_line,'原始工具返回；后台返回不作为睡眠已经结束的证据')]
        if 'Command running in background' in out['payload']['output']:
            bg_id=re.search(r'ID: ([0-9]+)',out['payload']['output'])[1]
            snapshot_path=next((RUN/SESSION.parent).rglob('shell-'+bg_id+'.snapshot.json'))
            snapshot=json.loads(snapshot_path.read_text())
            assert snapshot['status']=='completed' and snapshot['exit_code']==0
            bg_output=snapshot_path.with_name('shell-'+bg_id+'.output.txt')
            assert 'elapsed' in bg_output.read_text()
            upper=seconds(row['timestamp'],snapshot['updated_at'])
            assert dt(snapshot['updated_at'])<=dt(a['result_observed_at'])
            wait_evidence += [ev(snapshot_path.relative_to(RUN),'$.status; $.exit_code; $.updated_at','单次等待被工具转后台后的完成记录；更新时点只给等待结束上界'),
                              ev(bg_output.relative_to(RUN),'line 1','sleep 后 elapsed 输出证实已执行完毕')]
        else:
            assert 'elapsed' in out['payload']['output']
            upper=seconds(row['timestamp'],out['timestamp'])
        assert upper>=requested
        waits.append({'wait_id':cid,'started_at':None,'finished_at':None,
                      'requested_seconds':requested,'execution_status':'completed',
                      'lower_bound_seconds':requested,'upper_bound_seconds':upper,
                      'evidence':wait_evidence})
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,
                        'coverage':'complete','waits':waits,
                        'reason':'会话索引声明根会话完整且无缺失会话；所有平台提交至终态观测区间的工具调用与输出、CommandExecution 事件已配对。此区间仅显式 sleep 加 echo 的命令承担等待，没有子 Agent 或后台轮询脚本。AB 有一次 sleep 750 被工具转后台，保留完成事件、后台快照与输出；没有把它和同时进行的 sleep 540 合并。每个单次等待单独记录。精确 sleep 边界未打点，因此时间为 null，完成请求给下界，工具调用或后台完成记录的范围给上界。',
                        'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','归档会话覆盖 complete，只有根会话，无缺失子会话'),
                                    ev(SESSION,'lines 1-3587','全会话所有函数调用、返回和实际命令事件审计'),
                                    ce('coverage-audit.json','$.waits; $.paired_calls','收集时计算的成对调用覆盖审计')]})

scope=json.loads((HERE/'scope-inspection.json').read_text())
verification=json.loads((HERE/'verification-results.json').read_text())
assert scope['scope_passed'] and all(scope['runtime_edit_replay_matches_delivery'].values())
assert all(x['exit_code']==0 for x in verification)
requirements=[]
reasons={
    'mixed_specifiers':'探针 demo===local-build, >= 2 , != 2.7 验证三个操作符和版本均正确。',
    'wrappers_and_order':'探针验证任意版本位于中间和末尾，并保留 html extras、括号及可求值的环境标记。',
    'reject_invalid':'探针验证缺版本的 >= 和 < not-a-version 都抛出 InvalidRequirement；新增测试也覆盖残缺后续限定符。',
    'compatibility':'探针验证传统 >=1,<5、单个 ===custom 和 URL 需求行为；对应既有需求与标记回归在副本全部通过。',
    'scope_and_tests':'case 基线到交付快照的全部文件差异仅为 _parser.py、test_requirements.py、CHANGELOG.rst；运行 Edit 重建逐字一致，新增混合限定符自动化正常及边界回归在交付副本通过，未削弱已有测试或变更保护文件。',
}
for rid,reason in reasons.items():
    e=[ce('verification-results.json','$[0]','独立 case 探针命令、运行位置和退出码 0'),
       ce('probe.log','test_'+rid if rid!='scope_and_tests' else 'Ran 4 tests; OK','本次交付副本逐项探针结果')]
    if rid=='scope_and_tests':
        e=[ce('scope-inspection.json','$.changed_files; $.added_regressions; $.runtime_edit_replay_matches_delivery','完整范围、自动化测试新增及运行候选关联'),
           ce('candidate.diff','全部差异','原 case 到最终候选的生产、测试和文档差异'),
           ce('unit.log','末尾汇总','独立候选单测 5419 passed, 1 skipped'),rowev(222,'运行期间实际新增自动化回归')]
    requirements.append({'delivery_id':DELIVERY,'source_snapshot':SOURCE,'requirement_id':rid,
                         'status':'passed','method':'inspection' if rid=='scope_and_tests' else 'test',
                         'reason':reason,'evidence':e})

usage=[]
seen=set()
for line,row in enumerate(ROWS,1):
    if row['type']!='token_usage_record':continue
    p=row['payload'];key=(p['session_id'],p['response_id'])
    if key in seen:continue
    seen.add(key)
    u=p['usage']
    usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['response_id'],
                  'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens',
                  'cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence':[rowev(line,'原始逐响应 usage；response_id 作为调用 ID；缓存和推理为输入/输出子集，不再累加')]})
last_usage=[r['payload'] for r in ROWS if r['type']=='token_usage_record'][-1]
summed={k:sum(x[k] for x in usage) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
assert all(summed[k]==last_usage['thread_token_usage'][k] for k in summed)
index=json.loads((RUN/'evidences/trae/session-index.json').read_text())
usage_complete=index['coverage']=='complete' and not index['missing_session_ids'] and len(index['sessions'])==1
audit={'session_path':str(SESSION),'session_lines':len(ROWS),'function_call_count':len(CALLS),
       'paired_calls':set(CALLS)==set(OUTPUTS),
       'tool_names':dict(Counter(row['payload']['name'] for _,row,_ in CALLS.values())),
       'session_index':index,'waits':{x['stage']:{'count':len(x['waits']),
               'max_requested_seconds':max(w['requested_seconds'] for w in x['waits']),
               'all_have_completed_command_events':True} for x in wait_traces},
       'token_call_count':len(usage),'token_sums':summed,
       'token_sums_match_thread_aggregate':True,
       'platform_time_coverage':{a['task_id']:{'started_at_retained':a['started_at'] is not None,
               'finished_at_retained':a['finished_at'] is not None} for a in platform_index.values()}}
(HERE/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
assert audit['paired_calls']
messages=[]
for position,m in enumerate(json.loads((RUN/'evidences/messages.json').read_text())):
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']} |
                    {'evidence':[ev('evidences/messages.json',f'$[{position}]','运行器记录的实际发送、接收和回复时点，原值保留')]})
cutoff=INPUT['run']['ended_at']
delivery={'delivery_id':DELIVERY,'source_snapshot':SOURCE,'artifact_id':ARTIFACT,
          'window_opened_at':INPUT['run']['started_at'],'cutoff_at':cutoff,
          'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
          'started_at':ROWS[1]['timestamp'],
          'finished_at':platform_index['cd']['result_observed_at'],
          'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','run_start/run_end 验收窗和运行器交付快照时点；archive_tree_sha256 是归档指纹，不作为源码 snapshot ID'),
                      ev('evidences/delivery-snapshots/'+DELIVERY,'src/packaging/_parser.py; tests/test_requirements.py; CHANGELOG.rst','截止前归档交付文件'),
                      rowev(441,'运行时声明源码 snapshot ID 5766654f... 和测试 snapshot ID 77dfa4dd...'),
                      ce('scope-inspection.json','$.runtime_edit_replay_matches_delivery','交付源码/测试与真实运行 Edit 重建匹配'),
                      ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','根会话完整归档'),
                      rowev(2,'需求轮被测会话实际任务开始事件'),
                      rowev(3561,'最后一个必需业务阶段 CD 成功被执行方观察到，作为业务交付完成时点')]}
limitations=[
    'baseline compile、deploy、functional test、AB、CD 的运行 get 响应被管道裁剪，仅留下 status/result/error。归档 task.json simulation 和预生成 timeline 含计划时间，未用作精确实际开始/终态时间；这些尝试 started_at/finished_at 为 null。平台业务通过和观察时间有截止前直接证据，但平台区间并集缺少终态边界，platform_wait_seconds 为 null。',
    '需求分析精确起点及组合 shell 中 compileall、回归子步骤的精确起止未单独记录，相应时间为 null；记录计划写入/组合调用仅作实际动作证据，不补造阶段边界。',
    '本地 pytest 经 tail/head 管道输出，归档 exit_code 是 shell 管道退出码，不是独立 pytest 退出码。用真实 pytest passed/errors 汇总判业务结果，保留额外全量与 specifiers 首次收集失败。指定单测与回归的既有跳过均为 Python 3.13 copy.replace 功能。',
    '平台功能测试结果不携带 deployment ID，关联依据为提交前紧邻成功部署的唯一相同服务/环境及工件；没有假定平台返回了该字段。',
    '显式 sleep 没有内部独立起止打点，started_at/finished_at 均为 null；完成后请求值为下界，成对工具调用范围为上界。CommandExecution duration 比请求 sleep 略短，不能视为精确 sleep 测量，未用其构造错误的精确时长。',
    '归档没有 Completion 门禁配置、启用证据或完整门禁日志，无法证明无拦截或该模式不支持门禁；completion_interceptions.coverage 为 unknown，events 空列表不表示拦截次数为零。',
    '收集器只在 collection/verification/candidate-copy 独立复验；其通过结果标 origin=collector，不补作运行时 CI、平台阶段或模型成本。',
    '入口 source_snapshot 为 null，只提供归档树指纹；本收集关联使用运行快照命令返回的源码 ID 及从本次 case 基线按运行 Edit 重建与交付快照逐字一致的证据，未把归档树指纹冒充运行源码 ID。',
]
summary={'wall_time_seconds':seconds(INPUT['run']['started_at'],cutoff),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':DELIVERY,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':None,
         'total_tokens':summed['input_tokens']+summed['output_tokens'],
         'token_usage_complete':usage_complete}
collected={'schema_version':4,'run':INPUT['run'],'messages':messages,'deliveries':[delivery],
           'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,
           'completion_interceptions':{'coverage':'unknown','events':[],
               'reason':'该运行有完整会话归档，但未提供门禁启用、配置或整场 Completion 拦截日志覆盖证据；不能以会话结束成功或没有找到拦截记录证明零拦截或不适用。',
               'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions','归档完整会话的事实不替代门禁日志覆盖'),
                           ev('evidences/collect-input.json','$.sources','输入仅列本次运行日志与归档，无门禁日志覆盖声明')]},
           'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(collected)
ids={a['attempt_id'] for a in attempts}
assert len(ids)==len(attempts)
assert all(x['attempt_id'] in ids for x in delivery['stage_refs'])
assert all(x['attempt_id'] in ids for x in wait_traces)
assert len({a['task_id'] for a in attempts if a['task_id']})==6
assert {r['requirement_id'] for r in requirements}==set(reasons)
for a in attempts:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert dt(a[key])<=dt(cutoff)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
for entity in [*attempts,*requirements,*messages,delivery,*usage,*wait_traces,collected['completion_interceptions']]:
    for e in entity['evidence']:assert (RUN/e['path']).exists(),e['path']
output=Path(INPUT['output_file'])
output.write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
parsed=json.loads(output.read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
(HERE/'validation.log').write_text(json.dumps({'output_file':str(output),
    'schema_validation':'passed','format_validation':'passed','unique_attempt_ids':True,
    'references_valid':True,'time_cutoffs_valid':True,'evidence_paths_exist':True,
    'stage_attempts':len(attempts),'requirements':len(requirements),
    'usage_calls':len(usage),'wait_counts':audit['waits'],'summary':summary},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'output_file':str(output),'validation':'passed','attempts':len(attempts),
    'requirements':len(requirements),'usage_calls':len(usage),'waits':audit['waits'],
    'total_tokens':summary['total_tokens']},ensure_ascii=False,indent=2))
