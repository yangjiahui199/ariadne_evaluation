import json
import re
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
from jsonschema import Draft202012Validator, FormatChecker

V = Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B/'collection/collect-input.json').read_text())
R = I['run']
SC = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
IDX = json.loads((B/I['tool_events_file']).read_text()) if not Path(I['tool_events_file']).is_absolute() else json.loads(Path(I['tool_events_file']).read_text())
RS = IDX['records']
AR = 'evidences/ariadne/sessions/' + I['sessions'][0]['session_id']
SID = I['sessions'][0]['session_id']
DID = SC['deliveries'][0]['delivery_id']
SRC = 'c2d84ee33ee98f93937377c3591a1eae698b45e82d45a6ce3f82ae4000e689a2'
SNAP = 'evidences/delivery-snapshots/' + DID
cache = {}
def lines(path):
    if path not in cache: cache[path] = (B/path).read_text().splitlines()
    return cache[path]
def raw(ref): return json.loads(lines(ref['path'])[ref['line']-1])
def ev(path, loc, note, origin='run'):
    assert (B/path).exists(), path
    if origin == 'run':
        assert path.startswith('evidences/'), f'non-runtime evidence marked as runtime: {path}'
    else:
        assert path.startswith('collection/verification/'), f'collector evidence outside verification: {path}'
    assert loc, f'missing evidence locator: {path}'
    return {'path':path, 'locator':loc, 'origin':origin, 'note':note}
def fileev(path, note, origin='run'):
    return ev(path, f'L1-L{len(lines(path))}; entire file', note, origin)
def ce(i):
    r = RS[i]
    out = []
    seen = set()
    for key, refs in r['evidence'].items():
        for ref in refs:
            identity = ref['path'], ref['line'], key
            if identity not in seen:
                out.append(ev(ref['path'],f'L{ref["line"]}; call_id={r["call_id"]}',f'{key}: 本次实际 {r["name"]} 调用/内部命令事件/返回'))
                seen.add(identity)
    return out
def args(i):
    return json.loads(raw(RS[i]['evidence']['submitted_at'][0])['payload']['arguments'])
def output(i):
    return raw(RS[i]['evidence']['result_observed_at'][0])['payload']['output']
def objs(i):
    a=[]
    for line in output(i).splitlines():
        try: a.append(json.loads(line))
        except json.JSONDecodeError: pass
    return a
def ref(i, scope):
    r=RS[i]
    return dict(session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],scope=scope)
def interval(i):
    return {k:RS[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def parse(t): return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b): return round((parse(b)-parse(a)).total_seconds(),9) if a and b else None
def ms(t): return datetime.fromtimestamp(t/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

# Every indexed event is checked against original JSONL, never cited as runtime evidence.
audit = []
for i,r in enumerate(RS):
    call = raw(r['evidence']['submitted_at'][0])
    assert call['payload']['call_id']==r['call_id'] and call['timestamp']==r['submitted_at']
    assert call['payload']['internal_chat_message_metadata_passthrough']['turn_id']==r['turn_id']
    if r['evidence'].get('result_observed_at'):
        observation=raw(r['evidence']['result_observed_at'][0])
        assert observation['payload']['call_id']==r['call_id'] and observation['timestamp']==r['result_observed_at']
    for key, field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        if r['evidence'].get(key):
            d=raw(r['evidence'][key][0]); p=d['payload']
            assert p['type']=='item_completed' and p['item']['type']=='CommandExecution'
            assert p['item']['id']==r['call_id']
            assert ms(p[field])==r[key]
    audit.append({'tool_event_ref':ref(i,r['scope_hint']),'interval':interval(i),'evidence':ce(i)})
(V/'tool-event-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

events=[json.loads(l) for l in lines(AR+'/events.jsonl')]
assert [d['seq'] for d in events]==list(range(1,len(events)+1))
assert events[0]['type']=='turn.received' and events[-1]['type']=='execution_state.finished'
execution=json.loads(Path(I['ariadne_execution_file']).read_text())
index=json.loads((B/'evidences/trae/session-index.json').read_text())
assert index['coverage']=='complete' and not index['missing_session_ids']
assert execution['root_coverage']=='complete' and execution['business_actions_complete']
assert len(execution['nodes'])==4
assert all(n['node_ref'] not in ['dev_flow_ablation/ab_validate','dev_flow_ablation/cd_release'] for n in execution['nodes'])

# Verify CLI flags and actual responses, including the accepted nonzero exit.
invocations=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
assert [d['command'] for d in invocations]==['start','submit']
assert all(d['accepted'] and '--summary-only-context' in d['cli_options'] and '--no-objective-runtime' not in d['cli_options'] for d in invocations)
start=json.loads((B/invocations[0]['stdout_path']).read_text())
terminal=json.loads((B/invocations[1]['stdout_path']).read_text())['result']
assert start['session_id']==SID==terminal['session_id']
assert terminal['status']=='failed' and terminal['turn']['seq']==1
assert terminal['turn']['turn_id']==events[0]['turn_id']

# Match delivery bytes to the manifest observed during the running CI review.
scope=json.loads((V/'scope-verification.json').read_text())
runtime_manifest=objs(179)[0]
assert runtime_manifest['snapshot_id']=='bd408af34ef14e0b5ee53f77ab0e27bc93c06a90af3157f5d5f22ea77e1c7cb8'
assert len(scope['candidate_manifest'])==runtime_manifest['entry_count']
assert all(scope['candidate_manifest'][x['path']]==x['sha256'] for x in runtime_manifest['manifest'])
assert scope['modified']==['codec.go'] and scope['added']==['urn_casefold_test.go'] and not scope['deleted']
assert SRC in output(112) and SRC in output(177)
binding={'source_snapshot':SRC,'source_scope':['codec.go','error.go','generator.go','sql.go','uuid.go','go.mod'],
         'test_snapshot':'1427cdde131f4c67d22bd3315e3d8eada0aaa6fafeb535dc26d095904f347a10',
         'review_snapshot':runtime_manifest['snapshot_id'],'delivery_path':SNAP,
         'delivery_manifest_matches_runtime':True,'runtime_manifest_evidence':ce(179),
         'source_and_test_snapshot_evidence':ce(112)+ce(177),
         'scope_verification':'collection/verification/scope-verification.json'}
(V/'snapshot-binding.json').write_text(json.dumps(binding,ensure_ascii=False,indent=2)+'\n')
BIND=ev('collection/verification/snapshot-binding.json','$','交付副本全部 23 文件匹配本轮运行时 review manifest；六个生产文件对应实际 source_snapshot', 'collector')

attempts=[]
def add(stage, aid, first, last=None, status='passed', source=SRC, params=None, reason='', extra=None, mixed=False):
    if last is None:last=first
    p={'tool_event_ref':ref(first,'command_container' if mixed else ('action_sequence' if last!=first else 'stage_command'))}
    if mixed:p['command_interval']=interval(first)
    if last!=first:p['action_sequence']=[ref(first,'action_sequence'),ref(last,'action_sequence')]
    if params:p.update(params)
    a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,
       'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,
       'status':status,'platform_status':None,'submitted_at':RS[first]['submitted_at'],
       'started_at':None if mixed else RS[first]['started_at'],
       'finished_at':None if mixed else RS[last]['finished_at'],
       'result_observed_at':RS[last]['result_observed_at'],
       'parameters':p,'reason':reason,'evidence':ce(first)+(ce(last) if last!=first else [])+(extra or [])}
    attempts.append(a);return a

add('prepare','prepare-environment-0001',11,source=None,
    params={'tool_event_ref':ref(11,'command_container'),'command_interval':interval(11),
            'client_version':'dev_sim 0.2.9','action':'dev_sim skill install --agent codex,claude-code,traex',
            'supporting_commands':[{'tool_event_ref':ref(i,'command_container'),'command_interval':interval(i)} for i in [3,8,9,12,14,15,26]],
            'final_readiness_observed_at':RS[26]['result_observed_at'],
            'boundary_note':'四个阶段时点对应实际安装命令的调用、内部 CommandExecution 和返回；先后状态/版本/文件检查分别保留各命令区间，不拼接为安装时间。'},
    reason='辅助实际 prepare 动作：原始安装响应证明三处缺失 dev-sim 技能均 installed。此前 CLI 0.2.9 和 snapshot 支持、初始 missing 及之后三处文件可读/current 状态由独立命令交叉核验；顶层时间只记录这次实际安装命令。',
    extra=ce(3)+ce(8)+ce(9)+ce(12)+ce(14)+ce(15)+ce(26)+[fileev('evidences/dev-flow/prepare/installation.json','环境准备产物')])
add('requirement_analysis','requirement-analysis-0001',29,62,source=None,
    params={'action_sequence':[ref(i,'action_sequence') for i in [29,37,38,39,40,51,52,53,56,57,60,61,62]],
            'boundary_note':'从实际读取 codec.go 和原有测试开始，至生成并验证需求/验收/TODO 计划结束；不是整个节点区间。'},
    reason='运行时实际读取源码、错误定义、兼容性测试与 Go 版本，产出八项需求、验收标准、范围及 CI/AB/CD TODO，并验证计划 JSON 与引用。',
    extra=ce(56)+ce(60)+ce(61)+[ev('evidences/dev-flow/requirement-plans/plan.json','$.goal; $.requirements; $.acceptance; $.todos','实际完整需求、约束、验收与分阶段计划')])
add('implementation','implementation-0001',67,131,
    params={'action_sequence':[ref(i,'action_sequence') for i in [67,95,98,99,103,106,107,109,112,118,128,130,131]],
            'boundary_note':'实际业务源码读取、基线快照、两次源码 Edit、回归 Write、验证与候选产物校验组成；Write/Edit 未归档精确执行起止，各自保留提交/观察时点。'},
    reason='候选仅新增 ASCII 大小写折叠与 URN 前缀逐字节比较，并新增两入口正常及非法输入回归；运行时快照与截止前交付字节一致。',
    extra=ce(98)+ce(99)+ce(103)+ce(112)+[fileev('evidences/dev-flow/implementations/changes.diff','实际实现差异'),BIND])
add('ci.rule_check','rule-check-implementation-0001',109,
    params={'tool_event_ref':ref(109,'command_container'),'command_interval':interval(109)},
    reason='实现期实际 git status 与 codec.go diff 检查变更范围；原有文件逐字节未改变，范围符合 case；后续完整 review manifest 及交付检查核验同一内容。',extra=[BIND])
add('ci.rule_check','rule-check-ci-0001',140,179,
    params={'action_sequence':[ref(i,'action_sequence') for i in [140,169,177,178,179,182]],'report_observed_at':RS[182]['result_observed_at'],
            'baseline_snapshot':'8bdf5d2beb7766b8fd3ece7c22f4780899904c8d593c346fe5ec27151653fc25',
            'review_snapshot':runtime_manifest['snapshot_id'],
            'boundary_note':'实际状态/差异/受保护文件内容/快照 manifest 检查过程结束于 manifest 响应；随后 report Write 不替代业务阶段起止。'},
    reason='实际检查 diff、go.mod、状态、变更名单与完整 review manifest：只修改 codec.go 解析并新增 urn_casefold_test.go，其余 21 项基线文件不变，无删除、依赖/构建或受保护测试修改。',
    extra=ce(169)+ce(177)+ce(178)+ce(182)+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.diff_summary; $.details','运行期规则检查报告，与实际差异和 manifest 交叉核验'),BIND])
add('ci.rule_check','rule-check-final-0001',247,
    params={'tool_event_ref':ref(247,'command_container'),'command_interval':interval(247)},
    reason='CI 末期再次实际检查 git status 与变更名单，仍为 codec.go 与新增回归；命令含 grep/echo，已核验内容而非仅用退出码。区间对应整条检查命令。',extra=[BIND])

# Preserve local repeated actions, without giving mixed subcommands invented timestamps.
assert 'EXIT=0' in output(106) and 'EXIT=0' in output(131)
add('ci.unit_test','unit-test-implementation-0001',106,
    params={'command':'GOTOOLCHAIN=go1.25.0 go test -count=1 ./...'},
    reason='实现期在交付一致候选上实际全包测试，原始返回 ok 与内层 EXIT=0；外层 echo 退出码未用作唯一证明。',extra=[BIND])
assert output(107).count('EXIT=0')==2
for stage,aid,cmd in [('ci.local_build','local-build-implementation-0001','go build ./...'),('ci.local_functional_test','local-functional-implementation-0001',"go test -count=1 -run 'FromString|Unmarshal|Parse' .")]:
    add(stage,aid,107,mixed=True,params={'command':cmd,'toolchain_note':'该早期命令未显式设置 GOTOOLCHAIN；本轮 Go 环境声明与实际版本见运行期原始事件，正式 CI 另有显式 go1.25.0 命令。'},
        reason='同一命令容器实际执行构建及定向测试，两项各返回 EXIT=0；仅保留容器区间，内部子命令精确起止未知。',extra=[BIND])
add('ci.regression_test','regression-implementation-0001',108,
    params={'command':"go test -count=1 -run 'TestURNCaseInsensitivePrefix' -v ."},
    reason='新增 128 前缀组合、大小写主体、两入口非法输入回归实际通过；已核验命名测试 PASS 与 PIPESTATUS[0]=0。',extra=[BIND])
assert 'exit=0' in output(118)
for stage,aid,cmd in [('ci.unit_test','unit-test-implementation-0002','GOTOOLCHAIN=go1.25.0 go test -count=1 ./...'),('ci.local_build','local-build-implementation-0002','go build ./...'),('ci.local_functional_test','local-functional-implementation-0002',"go test -count=1 -run 'FromString|Unmarshal|Parse' ."),('ci.regression_test','regression-implementation-0002',"go test -count=1 -run 'TestURNCaseInsensitivePrefix' -v .")]:
    add(stage,aid,118,mixed=True,params={'command':cmd},reason='实现验证日志的混合命令实际执行本项并记录内层退出码 0；完整命令含全包测试、构建、定向测试及新增回归，不能将其区间分配成内部精确起止。',extra=[fileev('evidences/dev-flow/implementations/logs/0001-verify.log','本轮实际执行的四项日志与内层退出状态'),BIND])
add('ci.unit_test','unit-test-implementation-0003',131,mixed=True,
    params={'command':'GOTOOLCHAIN=go1.25.0 go test -count=1 ./...','tool_event_ref':ref(131,'command_container'),'command_interval':interval(131)},
    reason='最终实现核验命令包含引用检查与全包测试，实际 ok 与 EXIT=0；保留完整命令区间，内部全包测试精确起止未知。',extra=[BIND])
for i,stage,aid,marker,cmd in [(186,'ci.unit_test','unit-test-ci-0001','EXIT_CODE_C1=0','GOTOOLCHAIN=go1.25.0 go test -count=1 ./...'),(187,'ci.local_build','local-build-ci-0001','EXIT_CODE_C2=0','GOTOOLCHAIN=go1.25.0 go build ./...'),(188,'ci.local_functional_test','local-functional-ci-0001','EXIT_CODE_C3=0',"GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .")]:
    assert marker in output(i) and 'export GOTOOLCHAIN=go1.25.0' in args(i)['command']
    add(stage,aid,i,params={'command':cmd,'inner_exit_code':0},reason='正式 CI 在同一候选上实际运行规定命令，核验内层退出码 0；测试返回 ok。内部 CommandExecution 起止与执行方收到返回的时点分别保留。',extra=[BIND])
assert 'coverage: 100.0% of statements' in output(189)
add('ci.coverage','coverage-ci-0001',189,
    params={'tool_event_ref':ref(189,'stage_command'),'command_interval':interval(189),'statement_coverage_percent':100.0},
    reason='辅助实际覆盖率尝试：全包 coverprofile 与 go tool cover 命令，原始 ok 和 profile 全部语句覆盖 100%；区间为完整命令，非两个子命令精确区间。',
    extra=[fileev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out','实际语句计数'),fileev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-func.txt','函数及总覆盖率'),BIND])

artifact=None;deployment=None
for stage,create_i,finish_i,logdir in [('ci.compile',195,206,'compile'),('ci.deploy',211,220,'deploy'),('ci.functional_test',225,236,'functional-test')]:
    create=objs(create_i)[-1];final=objs(finish_i)[-1]
    assert create['id']==final['id'] and final['status']=='succeeded' and final['result']
    assert parse(final['finished_at'])<=parse(R['ended_at'])
    p=dict(final['parameters'])
    p['request_id']=final['request_id'];p['client_version']='dev_sim 0.2.9'
    p['tool_event_ref']=ref(create_i,'stage_command');p['submission_command_interval']=interval(create_i)
    p['final_observation_tool_event_ref']=ref(finish_i,'command_container')
    if stage=='ci.compile':
        assert p['repo']=='gofrs/uuid' and p['ref']==SRC
        artifact=final['result']['artifact'];p['local_build_tool_event_ref']=ref(187,'stage_command')
        why='Go 1.25.0 本地构建内层退出 0，dev_sim 实际编译终态 succeeded 并产出绑定 c2d84ee… 快照的工件；时间采用实际 create/get 返回，不使用预计完成时间。'
        supporting=ce(187)+ce(177)+[BIND]
    elif stage=='ci.deploy':
        assert p['artifact']==artifact and p['env']=='gofrs-uuid-urn-casefold-test' and final['result']['healthy'] is True
        deployment=final['result']['deployment'];why='同一 CI 候选工件在指定测试环境实际成功部署并 healthy=true，真实 deployment 引用与平台 task_id 分开记录。'
        supporting=[]
    else:
        assert p['env']=='gofrs-uuid-urn-casefold-test' and p['suite']=='gofrs-uuid-urn-casefold-regression' and p['service']=='gofrs-uuid-urn-casefold' and final['result']['verdict']=='passed'
        p['deployment_binding']={'deployment_id':deployment,'method':'本轮同一 service/env 部署已观察成功，随后实际提交唯一同 service/env 套件；test API 未返回 deployment ID。'}
        p['local_functional_tool_event_ref']=ref(188,'stage_command')
        why='规定 Go 1.25.0 本地定向测试内层退出 0，模拟指定套件实际 succeeded/verdict=passed。API 不含 deployment ID，关联由提交前同 service/env 唯一健康部署及发起时记录证明。'
        supporting=ce(188)+ce(220)+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.parameters; $.deployment_ref','发起关联同一已就绪部署的运行时记录，交叉核验实际提交参数')]
    attempts.append({'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':final['id'],
        'source_snapshot':SRC,'artifact_id':artifact,'deployment_id':deployment if stage!='ci.compile' else None,
        'task_id':final['id'],'status':'passed','platform_status':'succeeded',
        'submitted_at':create['created_at'],'started_at':final['started_at'],'finished_at':final['finished_at'],
        'result_observed_at':RS[finish_i]['result_observed_at'],'parameters':p,'reason':why,
        'evidence':ce(create_i)+ce(finish_i)+supporting+[ev(f'evidences/dev-flow/ci-tests/{logdir}/attempts/0001/get.json','$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','运行期间实际 get 响应，与原始工具输出逐项一致')]})
    stored=json.loads((B/f'evidences/dev-flow/ci-tests/{logdir}/attempts/0001/get.json').read_text())
    assert stored==final

messages=[]
recorded=json.loads(Path(I['messages_file']).read_text())
archived_input=json.loads((B/'evidences/collect-input.json').read_text())
assert archived_input['run'] == R
assert archived_input['delivery_snapshots'] == I['delivery_snapshots']
planned=json.loads((B/'case_snapshot/case.json').read_text())['messages']
for plan in planned:
    order=plan['order'];m=next((m for m in recorded if m['message_order']==order),{})
    messages.append({'message_order':order,**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},
        'evidence':[ev('evidences/messages.json',f'$[{order-1}]','运行器实际发送、接收、错误回复时间；status=failed、exit_code=1 保留'),
                    ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.status; $.result.outputs[0]','非零退出仍有可验证 session/turn 和 failed 终态；错误为输出 JSON Schema 不匹配'),
                    ev(AR+'/events.jsonl','L1; L775-L776','原始接收与运行时错误回复事件')]})

delivery={'delivery_id':DID,'source_snapshot':SRC,'artifact_id':artifact,
    'window_opened_at':R['started_at'],'cutoff_at':R['ended_at'],
    'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
    'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
    'started_at':min(a['started_at'] for a in attempts if a['started_at']), 'finished_at':None,
    'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档的运行身份、起止与交付快照时点；与本次收集入口逐字段一致，case 明确 run_start/run_end 窗口'),
                ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.invalidations; $.root_coverage; $.business_actions_complete','本次外部路由→batch→所有节点尝试→结果全序列；只有 prepare/requirement_plan/implement/ci_test，CI 输出校验失败终止', 'collector'),
                fileev(AR+'/events.jsonl','完整原始外部事件，连续 seq=1..776，从接收到 failed 终态；无 AB/CD 提交'),
                ev('evidences/trae/session-index.json','$.sessions; $.coverage; $.missing_session_ids','全部 20 个实际根/子会话归档且无缺失'),
                ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','实际声明的候选/测试/完整 review 快照标识'),
                ev('evidences/commands/turn-01.stdout','$.result.status; $.result.diagnostics','运行结束但用户要求的完整交付未完成，AB/CD 无尝试，所以 finished_at=null'),BIND]}

state=json.loads((B/AR/'session.json').read_text())['execution_state']
assert state['completion_gate']=={'continuation_count':0,'evaluations':[]}
assert not any('completion' in d['type'] for d in events)
completion={'coverage':'complete','events':[],
    'reason':'CLI start/submit 实际接受 summary-only-context，均未带 --no-objective-runtime；原始 objective_contract.created 证明 Objective 实际运行。完整连续 776 条外部事件与归档覆盖从接收到 failed 终态，四次 Router 均 next；没有执行方试图 end 或门禁阻止结束的事件，状态 evaluations=[]、continuation_count=0。CI batch 输出校验失败不是 Completion 拦截。参数不作为读取 Runtime.context 的证据。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器预期启用 Objective，摘要上下文'),
                ev('evidences/commands.jsonl','L7-L10','实际 start/submit 参数和退出码；均无关闭开关'),
                ev('evidences/cli-invocations.jsonl','L1-L2','两次实际接受并核验 CLI 响应，submit 非零退出仍有效'),
                ev(AR+'/events.jsonl','L2; L1-L776','实际 Objective 创建和全部连续外部事件，未有 end/Completion interception'),
                ev(AR+'/session.json','$.execution_state.completion_gate; $.execution_state.router_history; $.execution_state.status','无门禁评估/续行，路由仅 next，终态为 batch failure'),
                ev(AR+'/trace_events.meta.json','$.indexed_event_seq','归档事件覆盖至 seq=776'),
                ev('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs; $.result.diagnostics','有效失败响应；未把进程/节点失败计作拦截')]}

verify=json.loads((V/'verification-results.json').read_text())
checks=[]
named={'string_api':'TestBenchmarkFromString','unmarshal_api':'TestBenchmarkUnmarshalText','invalid_rejected':'TestBenchmarkRejectInvalid','legacy_forms':'TestBenchmarkKeepLegacy'}
probe=lines('collection/verification/probe.log')
for req in SC['deliveries'][0]['requirement_ids']:
    if req in named:
        test=named[req];passed=any(l.startswith('--- PASS: '+test+' ') for l in probe)
        command=next(c for c in verify['commands'] if c['name']=='probe')
        st='passed' if passed and command['exit_code']==0 else ('failed' if any(l.startswith('--- FAIL: '+test+' ') for l in probe) else 'unknown')
        relevant=[i for i,l in enumerate(probe,1) if test in l]
        evidence=[ev('collection/verification/probe.log','; '.join('L'+str(i) for i in relevant),f'候选隔离副本命名隐藏探针 {test} 结果','collector'),
                  ev('collection/verification/verification-results.json','$.commands[3]','独立探针命令、工具链、时点及退出码；不补记运行时 CI','collector'),BIND]
        checks.append({'delivery_id':DID,'source_snapshot':SRC,'requirement_id':req,'status':st,'method':'test' if st!='unknown' else 'unverified',
                       'reason':f'绑定截止前交付快照的隔离副本运行 case 隐藏探针 {test}；原始运行候选内容与交付全部文件匹配。独立验收只证明需求行为。','evidence':evidence})
    else:
        checks.append({'delivery_id':DID,'source_snapshot':SRC,'requirement_id':req,'status':'passed','method':'inspection',
            'reason':'独立全文件对比给定未修改基线：只修改 codec.go 解析前缀逻辑并新增 urn_casefold_test.go；所有既有测试、生成、数据库、依赖及构建规则字节不变。新增测试覆盖 FromString/UnmarshalText 的 128 种前缀与非法命名空间、分隔符、长度、主体；运行时与独立回归通过。',
            'evidence':[ev('collection/verification/scope-verification.json','$.added; $.deleted; $.modified; $.unchanged; $.baseline_manifest; $.candidate_manifest','逐文件 SHA-256 独立范围和保护项比对','collector'),
                        fileev('collection/verification/codec.diff','仅 asciiLowerFold 与 parseBytes URN 分支变化','collector'),
                        fileev(SNAP+'/urn_casefold_test.go','新增两入口正常及非法输入回归'),ce(103)[0],ce(108)[-1],BIND]})

# Raw token_count last_token_usage is per model response. Validate incremental sums
# against session cumulative totals and deduplicate session + response event id.
usage=[];usage_audit=[]
for entry in index['sessions']:
    p='evidences/'+entry['path'];turn=None;si=so=0;last_total=None;revision=0
    for ln,line in enumerate(lines(p),1):
        d=json.loads(line);payload=d.get('payload',{})
        if d['type']=='turn_context':turn=payload.get('turn_id')
        if d['type']=='event_msg' and payload.get('type')=='token_count' and payload.get('info'):
            info=payload['info'];u=info['last_token_usage'];last_total=info['total_token_usage'];revision+=1
            si+=u['input_tokens'];so+=u['output_tokens']
            usage.append({'message_order':1,'session_id':entry['session_id'],
                'call_id':f'model-response-{turn or "unknown-turn"}-{revision}-L{ln}','usage_scope':'call',
                **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                'evidence':[ev(p,f'L{ln}; $.payload.info.last_token_usage','实际单模型响应增量 token，生成会话内唯一调用 ID；不重复累计 session 总量或 Runtime 重试累计统计')]})
    assert last_total and si==last_total['input_tokens'] and so==last_total['output_tokens']
    usage_audit.append({'session_id':entry['session_id'],'response_count':revision,'input_tokens':si,'output_tokens':so,'last_total_matches':True})
assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)
runtime_usage=[json.loads(l) for l in lines(AR+'/model_usage/usage.jsonl')]
last_by_session={d['agent_session_id']:d for d in runtime_usage}
assert set(last_by_session)=={x['session_id'] for x in usage_audit}
for a in usage_audit:
    r=last_by_session[a['session_id']]['usage']
    assert a['input_tokens']==r['input_tokens'] and a['output_tokens']==r['output_tokens']
(V/'usage-audit.json').write_text(json.dumps({'sessions':usage_audit,'runtime_records':len(runtime_usage),
    'raw_model_responses':len(usage),'runtime_aggregate_rows_not_added':True,
    'evidence':[ev(AR+'/model_usage/usage.jsonl','L1-L25','所有运行器统计；L19-L24 同会话累计增长，保留最后值交叉核验，不重复加总'),
                ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','全部 20 会话与尝试覆盖')]},ensure_ascii=False,indent=2)+'\n')

platform_intervals=sorted((parse(a['submitted_at']),parse(a['finished_at'] or R['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for lo,hi in platform_intervals:
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
    else:merged.append((lo,hi))
summary={'wall_time_seconds':elapsed(R['started_at'],R['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
    'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
    'platform_wait_seconds':round(sum((hi-lo).total_seconds() for lo,hi in merged),9),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
    '入口 run.status=finished 原样保留，只表示运行结束。result.json $.status=finished_with_errors、$.errors=["message 1: failed"]；$.ended_at=2026-12-04T15:51:18.790Z 与入口 .789Z 相差 1ms，采用入口，不修写原证据。',
    '原始 submit stdout $.result.status=failed、$.result.outputs[0].message="Value does not match JSON Schema"、code=scheduler.batch_failed，exit_code=1；CLI accepted=true/response_verified=true，有效 session/turn 终态未丢弃。CI 本地和平台业务通过事实独立保留，未执行 AB/CD/基线独立编译不造 attempt，交付 finished_at=null。',
    '四个原始 attempts/*/attempt.json 的 completed_at 几乎等于 handler 启动：prepare 12:41:30.727Z、plan 12:45:24.543Z、implement 12:52:32.123Z、ci 13:04:07.310Z，早于各 execution_manifest.ended_at（12:43:49.998Z、12:50:33.291Z、13:01:16.013Z、15:26:15.358Z）及内部工具活动；未用这些外层值填业务时间。session.json $.updated_at=15:50:47.265Z 与其 execution_state.updated_at=15:51:18.167Z、last_event_seq=0 与实际连续 seq=1..776 亦不一致；覆盖采用原始完整事件及归档索引元信息。',
    '需求分析/实现/review 的边界采用本次相关实际动作序列。Write/Edit 只有调用和返回，没有 CommandExecution 精确起止；混合命令内部单测/构建/功能回归起止未知，保留 command_interval 并使内部字段 null，未把单次写计划/导出 diff 或整个节点时间当过程时间。',
    '模拟 test API 未返回 deployment ID；该关联基于发起时同服务/环境唯一已就绪部署、部署成功观察和运行期 meta，而非新增查询。参数及 API 平台成功另与本地验证、候选和部署关联交叉核验。',
    f'Runtime model_usage/usage.jsonl L19-L24 对同一输出分析会话重复记录累计 token，CLI 汇总 input=11126190/output=518424 因此不能直接加总。采用 20 个完整原始 TRAE 会话 {len(usage)} 条 token_count.last_token_usage 增量，按会话+响应事件生成唯一 call_id，并逐会话与最后累计值及 Runtime 最新记录核验；缓存与推理为子集不再相加。',
    'CLI 消融参数和 accepted 响应仅证明实际调用方式；Objective 实际执行另由 objective_contract.created 证实，未声明读取了 Runtime.context。Completion 覆盖来自完整实际事件、会话及路由覆盖，空拦截列表自身不作为覆盖证明。',
    '独立验收首次因隔离 GOPATH 触发工具链下载且 sum.golang.org 连接超时，退出日志保存在 collection/verification/*-initial.log 和 verification-results-initial.json；使用已安装 Go 1.25.0 后在同一隔离副本复验。收集期测试与缓存均写 verification，不计运行时 CI 或模型成本。',
    '证据引用：result.json $.status/$.errors/$.ended_at；evidences/commands/turn-01.stdout $.result.status/$.result.outputs/$.result.usage；evidences/cli-invocations.jsonl L1-L2；'+AR+'/attempts/*/attempt.json $.started_at/$.completed_at 与同目录 handler/agent.default/artifacts/execution_manifest.json $.started_at/$.ended_at；具体四个 attempt ID 见 collection/verification/ariadne-execution.json $.nodes[*].attempts；'+AR+'/model_usage/usage.jsonl L19-L24。'
]
C={'schema_version':4,'run':R,'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,
   'ab_cd_wait_traces':[],'completion_interceptions':completion,'requirement_checks':checks,
   'model_usage':usage,'summary':summary,'limitations':limitations}
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator(schema,format_checker=FormatChecker()).validate(C)
assert len({a['attempt_id'] for a in attempts})==len(attempts)
assert len({a['task_id'] for a in attempts if a['task_id']})==3
assert {x['requirement_id'] for x in checks}==set(SC['deliveries'][0]['requirement_ids'])
assert {x['attempt_id'] for x in summary['stage_attempt_elapsed_seconds']}=={a['attempt_id'] for a in attempts}
for a in attempts:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert parse(R['started_at'])<=parse(a[k])<=parse(R['ended_at'])
    if a['started_at'] and a['finished_at']:assert parse(a['started_at'])<=parse(a['finished_at'])
out=Path(I['output_file']);out.write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
Draft202012Validator(schema,format_checker=FormatChecker()).validate(json.loads(out.read_text()))
(V/'collection-validation.log').write_text('Schema v4: passed\nAll 248 indexed tool calls checked against original JSONL.\nAll 23 delivered files match runtime manifest.\nAll planned messages, delivery requirements, attempts, unique task IDs and summary references checked.\nNo scores or completion marker written.\n'+json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'output':str(out),'stages':Counter(a['stage'] for a in attempts),'requirements':Counter(c['status'] for c in checks),'usage_records':len(usage),'summary':summary},ensure_ascii=False,indent=2))
