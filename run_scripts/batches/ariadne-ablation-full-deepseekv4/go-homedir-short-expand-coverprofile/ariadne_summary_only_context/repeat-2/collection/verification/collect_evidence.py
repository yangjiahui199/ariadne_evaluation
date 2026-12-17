import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'validation-deps'))
INPUT = json.loads((HERE.parent/'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
SID = INPUT['sessions'][0]['session_id']
ARI = 'evidences/ariadne/sessions/'+SID
DELIVERY = 'go-homedir-short-expand-coverprofile'
records = json.loads(Path(INPUT['tool_events_file']).read_text())['records']
source = json.loads((RUN/'evidences/dev-flow/implementations/source.json').read_text())
SOURCE = source['source_snapshot']
TEST = source['test_snapshot']
BASE_SOURCE = 'e6b71b1400fdcbad8776af6fb002a1d8347529f62ff0df9722e8d08c5867cd17'
data_cache = {}
archived_input=json.loads((RUN/'evidences/collect-input.json').read_text())
assert archived_input['run']==INPUT['run']
assert archived_input['delivery_snapshots']==INPUT['delivery_snapshots']
start_response=json.loads((RUN/'evidences/commands/ariadne-start.stdout').read_text())
submit_response=json.loads((RUN/'evidences/commands/turn-01.stdout').read_text())
assert start_response['session_id']==submit_response['result']['session_id']==SID
assert start_response['status']=='idle' and submit_response['result']['status']=='failed'
assert submit_response['result']['turn']['turn_id']==json.loads(Path(INPUT['messages_file']).read_text())[0]['turn_id']
invocations=[json.loads(l) for l in (RUN/'evidences/cli-invocations.jsonl').read_text().splitlines()]
assert len(invocations)==2 and all(a['accepted'] and a['response_verified'] for a in invocations)
assert all('--summary-only-context' in a['cli_options'] and '--no-objective-runtime' not in a['cli_options'] for a in invocations)

def lines(p):
    if p not in data_cache:
        data_cache[p] = (RUN/p).read_text().splitlines()
    return data_cache[p]

def evidence(path, locator, note, origin='run'):
    assert (RUN/path).exists(), path
    assert locator
    if origin=='collector':
        assert (RUN/path).is_file() and (RUN/path).resolve().is_relative_to(Path(INPUT['verification_dir']).resolve()),path
    return dict(path=path, locator=locator, origin=origin, note=note)

def raw(i, field):
    es = records[i]['evidence'].get(field, [])
    return [json.loads(lines(e['path'])[e['line']-1]) for e in es]

def output(i):
    return raw(i,'result_observed_at')[0]['payload']['output']

def arguments(i):
    return json.loads(raw(i,'submitted_at')[0]['payload']['arguments'])

def refs(i, note):
    seen = set()
    out = []
    for key, es in records[i]['evidence'].items():
        for e in es:
            pair = (e['path'],e['line'])
            if pair not in seen:
                seen.add(pair)
                out.append(evidence(e['path'], 'L'+str(e['line']), note+'；'+key))
    return out

def ref(i, scope):
    c = records[i]
    return {k:c[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def iso(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def time(i,k):
    if k in ('submitted_at','result_observed_at'):
        es=raw(i,k)
        return es[0]['timestamp'] if es else None
    es=raw(i,k)
    if not es:
        return None
    a=es[0]
    p=a['payload']
    assert a['type']=='event_msg' and p['type']=='item_completed'
    assert p['item']['type']=='CommandExecution'
    assert p['item']['id']==records[i]['call_id']
    assert p['thread_id']==records[i]['session_id'] and p['turn_id']==records[i]['turn_id']
    return iso(p['started_at_ms' if k=='started_at' else 'completed_at_ms'])

def interval(i):
    return {k:time(i,k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}

def seconds(a,b):
    if a is None or b is None:
        return None
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-
                  datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),6)

# Verify index navigation against actual original events, including intermediate
# CommandExecution events. No evidence reference points to the navigation index.
index_checks=[]
for i,c in enumerate(records):
    a=raw(i,'submitted_at')[0]
    assert a['payload']['type']=='function_call' and a['payload']['call_id']==c['call_id']
    assert a['payload']['internal_chat_message_metadata_passthrough']['turn_id']==c['turn_id']
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        actual=time(i,k)
        assert actual==c[k], (i,k,actual,c[k])
    index_checks.append(dict(session_id=c['session_id'],turn_id=c['turn_id'],call_id=c['call_id'],
                             raw_evidence=refs(i,'核验调用关联和原始时点')))

attempts=[]
def attempt(stage,aid,status,reason,ev, *, i=None, start=None,end=None,params=None,
            snapshot=SOURCE,artifact=None,deployment=None,task=None,platform=None):
    t=interval(i) if i is not None else dict(submitted_at=None,started_at=None,
                                           finished_at=None,result_observed_at=None)
    if start is not None:
        t['submitted_at']=time(start,'submitted_at')
        t['started_at']=time(start,'started_at')
    if end is not None:
        t['finished_at']=time(end,'finished_at')
        t['result_observed_at']=time(end,'result_observed_at')
    a=dict(delivery_id=DELIVERY,message_order=1,stage=stage,attempt_id=aid,
           source_snapshot=snapshot,artifact_id=artifact,deployment_id=deployment,
           task_id=task,status=status,platform_status=platform,parameters=params or {},
           reason=reason,evidence=ev,**t)
    attempts.append(a)
    return a

def sequence(indices):
    return [ref(i,'action_sequence') for i in indices]

# Auxiliary preparation consists of separately observed commands. Each row keeps
# its own CommandExecution interval, not an invented aggregate stage interval.
assert '/usr/bin/dev_sim' in output(6) and '0.2.9' in output(6)
snapshot_probe=json.loads(output(8).splitlines()[0])
assert snapshot_probe['version']==1 and snapshot_probe['algorithm']=='sha256' and snapshot_probe['entry_count']==0
initial_skills=json.loads(output(9).splitlines()[0])
installed_skills=json.loads(output(10).splitlines()[0])
current_skills=json.loads(output(11).splitlines()[0])
assert all(x['state']=='missing' for x in initial_skills['installations'])
assert all(x['status']=='installed' for x in installed_skills['installations'])
assert all(x['state']=='current' for x in current_skills['installations'])
assert all(f'{agent}/skills/dev-sim/SKILL.md' in output(12) and
           f'{agent}/skills/dev-sim/references/snapshot.md' in output(12)
           for agent in ['.codex','.claude','.trae'])
assert 'Wrote:' in output(14) and 'installation.json' in output(14)
assert 'installation errors: 0' in output(15) and 'result errors: 0' in output(15) and output(15).rstrip().endswith('OK')
prep_commands=[
    (6,'cli_probe','passed','CLI 定位、版本和帮助诊断成功，确认 dev_sim 0.2.9 可用；不只凭管道末端退出码判定。'),
    (8,'snapshot_capability_probe','passed','原始能力探针返回有效 sha256 空范围快照，确认 snapshot 命令受支持。'),
    (9,'initial_skill_readiness_check','failed','初次就绪检查实际返回三个 agent 的技能均 missing；CLI 查询本身退出 0，环境尚未就绪。'),
    (10,'skill_installation','passed','实际安装响应确认三个 agent 的 dev-sim 技能均 installed。'),
    (11,'post_install_readiness_check','passed','安装后原始状态响应确认三个 agent 的技能均 current。'),
    (12,'skill_file_presence_check','passed','原始文件检查确认三个 agent 的 SKILL.md 和 snapshot.md 均存在且可读。'),
    (14,'preparation_artifact_write','passed','实际命令写入准备阶段的五个报告文件，原始返回列出文件及字节数。'),
    (15,'preparation_artifact_validation','passed','原始校验输出 installation errors=0、result errors=0 且 OK；不从外层退出码猜测业务结果。'),
]
for ordinal,(i,operation,status,reason) in enumerate(prep_commands,1):
    assert records[i]['scope_hint']=='command_container'
    attempt('environment_preparation',f'environment-preparation-{ordinal:02d}',status,
            reason+' 辅助准备命令；四个时点分别来自该调用和 CommandExecution。started_at/finished_at 是整条命令的执行区间，不表示内部子动作的精确起止。',
            refs(i,'实际准备命令、执行区间及业务返回'),i=i,snapshot=None,
            params={'tool_event_ref':ref(i,'command_container'),'command':records[i]['command'],
                    'command_interval':interval(i),'operation':operation,'client_version':'dev_sim 0.2.9',
                    'outer_exit_code':records[i]['exit_code']})

assert 'ALL CHECKS PASSED' in output(69)
attempt('requirement_analysis','requirement-analysis-01','passed',
        '已读取实际源码与测试，梳理空串、单独 ~、普通路径、旧分隔符和错误行为、修改范围、夹具恢复及 CI/AB/CD 验收。动作边界从源码读取到计划追溯校验；不使用整个节点时长。',
        refs(21,'分析原始源码')+refs(22,'分析原始测试')+refs(47,'核验故障夹具')+
        refs(51,'写入需求与约束计划')+refs(52,'写入验收计划')+refs(69,'最终计划追溯校验')+
        [evidence('evidences/dev-flow/requirement-plans/plan.json','$','需求、约束、验收和依赖计划')],
        start=21,end=69,params={'tool_event_ref':ref(21,'action_sequence'),
                              'action_refs':sequence([21,22,47,51,52,61,62,63,64,65,66,67,68,69])},snapshot=None)

assert 'ok ' in output(48) and 'exit=0' in output(48)
a=attempt('local.functional_test','baseline-local-functional-01','passed',
          '分析期间在未修改基线上执行 TestExpand 并获得实际 ok 输出；辅助回归探测，不能复用为候选功能阶段。该命令只有一个测试阶段，版本输出为诊断；保存整条 CommandExecution 的区间，不将其声称为内部 go test 的独立起止，不只凭管道退出码判定。',
          refs(48,'基线 TestExpand 实际输出')+refs(90,'后续改动前同一基线的 source snapshot'),
          i=48,snapshot=BASE_SOURCE,
          params={'tool_event_ref':ref(48,'stage_command'),'command':records[48]['command'],
                  'command_interval':interval(48),'test_result':'ok','contains_pipeline':True})

assert 'Successfully edited' in output(106) and 'Successfully edited' in output(107)
assert SOURCE in output(113) and TEST in output(113)
attempt('implementation','implementation-01','passed',
        '实际编辑 Expand 添加长度保护并增补测试；归档候选源码和测试哈希与运行时快照一致。边界为读取源码、实际编辑、读取结果到生成候选快照的动作序列；Edit 未单独提供执行起止。',
        refs(73,'读取待实现源码')+refs(106,'生产实际编辑')+refs(107,'测试实际编辑')+
        refs(113,'生成实现候选及测试快照')+refs(117,'保存候选关联')+
        [evidence('evidences/dev-flow/implementations/changes.diff','L1-L81','运行期间保存的完整实现差异'),
         evidence('collection/verification/snapshot-inspection.json','$.files','交付源码和测试匹配运行时哈希','collector')],
        start=73,end=113,params={'tool_event_ref':ref(73,'action_sequence'),
                               'action_refs':sequence([73,74,102,106,107,108,109,113]),
                               'test_snapshot':TEST,'edit_exact_execution_times_available':False})

review=output(164)
assert SOURCE in review and 'bba6a7d9bd7ed22b32651f79dbf54494b19dfbe38a4280bb954fb04a3ae35594' in review
a=attempt('ci.rule_check','rule-check-01','passed',
          '实际读取候选和测试、检查 git 变更范围、比对完整 review manifest 后写入规则报告；生产只改 Expand，旧测试和夹具保留，无依赖或构建配置变更。报告 Write 没有 CommandExecution 精确终态，因此 finished_at 保留 null，业务结果观察时间仍可确认。',
          refs(139,'读取需求和范围')+refs(152,'读取候选源码')+refs(153,'读取候选测试')+
          refs(156,'实际 git 范围检查')+refs(157,'夹具内容核验')+refs(164,'同候选完整 review 哈希')+
          refs(180,'写入已核验的规则结论')+refs(276,'后续确认夹具仍保留')+
          [evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.md','L1-L39','规则报告全文'),
           evidence('collection/verification/snapshot-inspection.json','$','独立核验范围和未删旧测试；披露夹具归档缺口','collector')],
          start=139,end=180,params={'tool_event_ref':ref(139,'action_sequence'),
                                  'action_refs':sequence([139,141,142,152,153,156,157,164,180]),
                                  'review_snapshot':source['review_snapshot'],'test_snapshot':TEST})
assert a['finished_at'] is None

assert 'BUILD_EXIT_CODE=0' in output(165)
attempt('local.build','candidate-local-build-01','passed','同一候选本地 GO111MODULE=off go build . 成功；辅助本地动作，并由对应平台编译尝试引用。时点为此构建命令整体执行区间。',
        refs(165,'构建子命令退出码为 0')+refs(164,'构建前候选哈希'),i=165,
        params={'tool_event_ref':ref(165,'stage_command'),'command':records[165]['command'],
                'command_interval':interval(165),'build_exit_code':0})
assert '--- PASS: TestExpand' in output(168) and 'TEST_EXIT_CODE=0' in output(168)
attempt('local.functional_test','candidate-local-functional-01','passed','同一候选本地 GO111MODULE=off go test -count=1 -run TestExpand -v . 通过；额外 -v 不改变规定范围。由对应模拟功能尝试引用。时点为此回归命令整体执行区间。',
        refs(168,'TestExpand 输出与实际退出结果')+refs(164,'回归前候选哈希'),i=168,
        params={'tool_event_ref':ref(168,'stage_command'),'command':records[168]['command'],
                'command_interval':interval(168),'test_exit_code':0})

assert 'is a directory' in output(171) and 'COVER_EXIT_CODE=1' in output(171)
attempt('ci.unit_test','unit-test-initial-01','failed',
        '首次带覆盖率完整命令确实因 ci-fixtures/coverage.out 已是目录而失败，实际 go test 退出码 1；外层 Bash 末尾 echo 返回 0 不代表单测成功。保留此失败尝试。时点为单测阶段命令整体区间。',
        refs(171,'首次失败的原始命令与退出证据')+refs(164,'同一候选快照'),i=171,
        params={'tool_event_ref':ref(171,'stage_command'),'command':records[171]['command'],
                'command_interval':interval(171),'test_exit_code':1,'outer_exit_code':0,'test_snapshot':TEST})
assert 'COVER_FALLBACK_EXIT_CODE=0' in output(172) and 'mode: set' in output(172)
assert '45.9%' in output(173)
attempt('ci.unit_test','unit-test-recovery-01','passed',
        '保留受保护目录，仅换覆盖率输出文件，使用同一候选重跑完整带覆盖率测试；go test 退出码 0，生成真实 mode:set 报告，语句覆盖率 45.9%。按本 case 业务条件记录通过，不自行套用其他 case 的 80% 门槛。起止为该单测阶段命令整体区间，包含准备报告目录及读取报告，非内部 go test 的独立计时。',
        refs(172,'恢复命令、退出码及实际覆盖率文件')+refs(173,'覆盖率汇总')+
        refs(164,'同候选且夹具哈希未改')+refs(276,'后续夹具仍在')+
        [evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out','L1-L29','完整真实 Go 覆盖率报告')],i=172,
        params={'tool_event_ref':ref(172,'stage_command'),'command':records[172]['command'],
                'command_interval':interval(172),'test_snapshot':TEST,'test_exit_code':0,
                'statement_coverage_percent':45.9,'coverage_report':'evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out',
                'fixture_preserved':True,'recovery_of':'unit-test-initial-01'})

assert 'UNIT_TEST_EXIT_CODE=0' in output(182) and '--- PASS: TestDir' in output(182)
attempt('local.unit_test','additional-full-unit-test-01','passed',
        '随后额外执行不带覆盖率的完整 go test -count=1 -v . 并通过；作为辅助实际测试记录，规定的覆盖率单测业务由 unit-test-recovery-01 提供。',
        refs(182,'额外完整单测的实际退出与测试输出'),i=182,
        params={'tool_event_ref':ref(182,'stage_command'),'command':records[182]['command'],
                'command_interval':interval(182),'test_exit_code':0,'test_snapshot':TEST})

platforms=[]
for kind,stage,aid,create_i,get_i in [
    ('compile','ci.compile','candidate-compile-01',185,214),
    ('deploy','ci.deploy','candidate-deploy-01',219,233),
    ('functional-test','ci.functional_test','candidate-functional-01',237,263),
]:
    objects=[]
    for l in output(get_i).splitlines():
        if l.startswith('{'):
            objects.append(json.loads(l))
    p=next(p for p in objects if p.get('kind') in ['compile','deploy','test'] and 'created_at' in p)
    q=next(json.loads(l) for l in output(create_i).splitlines() if l.startswith('{'))
    saved=json.loads((RUN/f'evidences/dev-flow/ci-tests/{kind}/attempts/0001/get.json').read_text())
    assert p==saved and q['id']==p['id'] and p['status']=='succeeded'
    assert p['started_at'] and p['finished_at'] and p['result']
    platforms.append(p)
    artifact=(p['result'].get('artifact') if stage!='ci.functional_test' else platforms[0]['result']['artifact'])
    deployment=(p['result'].get('deployment') if stage!='ci.functional_test' else platforms[1]['result']['deployment'])
    params=p['parameters'] | {'request_id':p['request_id'],'client_version':'dev_sim 0.2.9',
                             'platform_created_at':p['created_at'],'tool_event_ref':ref(create_i,'stage_command'),
                             'submit_command_interval':interval(create_i),'terminal_query_interval':interval(get_i)}
    ev=refs(create_i,'平台真实提交和创建响应')+refs(get_i,'截止前平台终态响应及执行方观察')
    reason=''
    if stage=='ci.compile':
        assert p['parameters']['repo']=='mitchellh/go-homedir' and p['parameters']['ref']==SOURCE
        params['local_attempt_id']='candidate-local-build-01'
        ev+=refs(165,'同一候选本地构建通过')+refs(164,'候选 ref 核验')
        reason='同一源码快照本地构建成功，dev_sim 编译实际成功并产生候选工件。开始和终态取原始平台响应，提交时点取 function_call，平台 created_at 单独保留；未使用预计终态。'
    elif stage=='ci.deploy':
        assert artifact==platforms[0]['result']['artifact'] and p['result']['healthy'] is True
        assert p['parameters']['env']=='go-homedir-short-expand-coverprofile-test'
        assert p['parameters']['service']=='go-homedir-short-expand-coverprofile'
        params['compiled_attempt_id']='candidate-compile-01'
        ev+=refs(214,'提交部署前编译成功已被观察')
        reason='经 CI 编译的同一工件部署到规定测试环境并 healthy=true，保留真实 deployment ID。平台成功与就绪均已在运行期被观察；时间取原始平台事实。'
    else:
        assert p['result']['verdict']=='passed'
        assert p['parameters']==dict(suite='go-homedir-short-expand-coverprofile-regression',
                                     env='go-homedir-short-expand-coverprofile-test',
                                     service='go-homedir-short-expand-coverprofile')
        params['deployment_id']=deployment
        params['deployment_link_method']='提交前相同 env/service 唯一部署成功并就绪，原始查询和同轮 CI 关联记录一致；平台 test 响应未返回 deployment ID。'
        params['local_attempt_id']='candidate-local-functional-01'
        ev+=(refs(168,'同一候选本地功能回归通过')+refs(233,'提交前唯一匹配 env/service 部署成功且就绪')+
             [evidence('evidences/dev-flow/ci-tests/ci.json','$.stages.functional_test','本轮测试记录关联同一 deployment_ref')])
        reason='同一候选 TestExpand 本地回归通过；规定环境、服务与套件模拟测试 verdict=passed。平台 test 响应无 deployment ID，通过提交前同环境同服务唯一就绪部署及当轮关联证明绑定，不能只凭平台 succeeded 判组合通过。'
    a=attempt(stage,aid,'passed',reason,ev,i=create_i,artifact=artifact,deployment=deployment,
              task=p['id'],platform='succeeded',params=params)
    a['started_at']=p['started_at'];a['finished_at']=p['finished_at']
    a['result_observed_at']=time(get_i,'result_observed_at')

# All actually emitted routes and node/handler attempts are checked, not merely
# the final node_executions object.
execution=json.loads(Path(INPUT['ariadne_execution_file']).read_text())
events=[json.loads(l) for l in lines(ARI+'/events.jsonl')]
assert [e['seq'] for e in events]==list(range(1,823))
assert events[0]['type']=='turn.received' and events[-1]['type']=='execution_state.finished'
assert len(execution['nodes'])==4 and len(execution['routes'])==4
assert execution['root_coverage']=='complete' and execution['business_actions_complete'] is True
index=json.loads((RUN/'evidences/trae/session-index.json').read_text())
assert index['coverage']=='complete' and not index['missing_session_ids']
original_call_count=0
usage=[]
usage_keys=set()
usage_audit=[]
for session in index['sessions']:
    path='evidences/'+session['path']
    es=[json.loads(l) for l in lines(path)]
    original_call_count+=sum(e.get('payload',{}).get('type')=='function_call' for e in es)
    prior_total=collections.Counter()
    call_sum=collections.Counter()
    found=[]
    active_turn=None
    active_turn_line=None
    for n,e in enumerate(es,1):
        payload=e.get('payload',{})
        if e.get('type')=='turn_context' or payload.get('type')=='task_started':
            active_turn=payload['turn_id']
            active_turn_line=n
        if e.get('type')!='event_msg' or payload.get('type')!='token_count':
            continue
        u=payload['info']['last_token_usage']
        rid=payload['context']['contextUsage']['responseId']
        assert active_turn
        call_id=active_turn+'/'+rid
        key=(session['session_id'],call_id)
        assert key not in usage_keys
        usage_keys.add(key)
        fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
        call_sum.update({k:u[k] for k in fields})
        totals=payload['info']['total_token_usage']
        assert all(call_sum[k]==totals[k] for k in fields), (path,n,'usage totals mismatch')
        usage.append(dict(message_order=1,session_id=session['session_id'],call_id=call_id,usage_scope='call',
                          **{k:u.get(k) for k in fields},evidence=[evidence(path,'L'+str(n)+' $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId',
                          '原始逐模型响应 usage；input+output 计总量，缓存和推理为子集，未再次相加'),
                          evidence(path,'L'+str(active_turn_line)+' $.payload.turn_id','响应 ID 在每个 turn 内重置，call_id 使用真实 turn_id/responseId 关联，避免不同修复轮次被错误合并')]))
        found.append(n)
    assert found and es[-1]['payload'].get('type')=='task_complete'
    usage_audit.append(dict(session_id=session['session_id'],path=path,token_event_lines=found,
                            final_total=dict(call_sum),coverage='complete'))
assert original_call_count==len(records)
assert len(index['sessions'])==len(INPUT['sessions'])-1==20

snap=INPUT['delivery_snapshots'][0]
messages=[]
for m in json.loads(Path(INPUT['messages_file']).read_text()):
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']} |
                    {'evidence':[evidence('evidences/messages.json','$[0]','入口消息原始时点及失败回复'),
                                 evidence(ARI+'/events.jsonl','L1','真实收到本轮消息'),
                                 evidence(ARI+'/events.jsonl','L819-L822','失败批次、错误回复和运行终态'),
                                 evidence('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs','退出 1 仍有可核验的失败终态、session 与 turn')]})

delivery=dict(delivery_id=DELIVERY,source_snapshot=SOURCE,
              artifact_id=platforms[0]['result']['artifact'],
              window_opened_at=INPUT['run']['started_at'],cutoff_at=INPUT['run']['ended_at'],
              snapshot_at=snap['snapshot_at'],activity_coverage='complete',
              started_at=time(6,'started_at'),finished_at=None,
              stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],
              evidence=[evidence('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.root_coverage; $.business_actions_complete','原始外部全序列解析，含实际路由、节点和 handler 尝试；无 AB/CD 路由','collector'),
                        evidence('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档的起止与交付快照元数据，与当前入口逐字段一致；本轮窗口按 case 明示 run_start/run_end 解析'),
                        evidence(ARI+'/events.jsonl','L1-L822','完整原始外部步骤，从本轮接收到错误终态'),
                        evidence('evidences/trae/session-index.json','$.coverage; $.missing_session_ids; $.sessions','完整根及子会话归档'),
                        evidence('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw_responses.review.manifest','运行期候选标识及文件哈希'),
                        evidence('collection/verification/snapshot-inspection.json','$.files; $.archived_snapshot','本轮归档源码哈希匹配与夹具缺失说明','collector'),
                        evidence('result.json','$.status; $.errors; $.model_call','保留 finished_with_errors 和 message 1 failed；AB/CD 未完成，交付 finished_at=null')])

session=json.loads((RUN/(ARI+'/session.json')).read_text())
assert session['last_event_seq']==0
assert session['execution_state']['completion_gate']['evaluations']==[]
assert events[1]['type']=='objective_contract.created'
assert not any('completion' in e['type'].lower() for e in events)
completion=dict(coverage='complete',events=[],
                reason='start/submit 实际均不带 --no-objective-runtime，CLI 接受 --summary-only-context 并存在实际 objective_contract.created。外部事件 seq=1..822 连续，全部 20 个执行会话归档完整，completion_gate.evaluations=[]；运行因 scheduler.batch_failed 结束，未尝试 router end，未发生实际 Completion 拦截。Schema 失败不是拦截。参数只证明 CLI 接受，不能证明被测节点读取 Runtime.context。',
                evidence=[evidence('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置，仅作为辅助'),
                          evidence('evidences/commands.jsonl','L7-L10','全部 start/submit 原始 argv 与退出；无关闭参数'),
                          evidence('evidences/cli-invocations.jsonl','L1-L2','两次调用均 accepted=true 且 response_verified=true'),
                          evidence('evidences/commands/ariadne-start.stdout','$.session_id; $.status','start CLI 实际成功响应'),
                          evidence('evidences/commands/turn-01.stdout','$.result.status; $.result.session_id; $.result.turn.turn_id; $.result.outputs','submit 有效失败终态及 session/turn 关联'),
                          evidence(ARI+'/events.jsonl','L2; L1-L822','Objective Contract 实际创建及全程事件覆盖'),
                          evidence(ARI+'/session.json','$.updated_at; $.execution_state.completion_gate','此 session 快照在 step.failed 时持久化，门禁 evaluations 为空；完整覆盖依据原始 events 全序列'),
                          evidence('evidences/trae/session-index.json','$.coverage; $.missing_session_ids; $.sessions','所有执行会话归档完整')])

probes={
    'empty_path':'TestBenchmarkEmptyPath',
    'lone_tilde':'TestBenchmarkLoneTilde',
    'relative_paths':'TestBenchmarkRelativePaths',
    'separator_and_error':'TestBenchmarkSeparatorAndError',
}
probe_log=lines('collection/verification/probe.log')
assert 'exit_code: 0' in probe_log
checks=[]
for rid,test in probes.items():
    n=next(i for i,l in enumerate(probe_log,1) if l.startswith('--- PASS: '+test))
    checks.append(dict(delivery_id=DELIVERY,source_snapshot=SOURCE,requirement_id=rid,status='passed',method='test',
                       reason='在本轮归档候选的隔离副本运行 case 指定探针，'+test+' 通过；独立验收不补记运行时 CI。',
                       evidence=[evidence('collection/verification/probe.log',f'L1-L3; L{n}','规定探针、实际退出 0 与逐项通过','collector'),
                                 evidence('collection/verification/snapshot-inspection.json','$.files; $.source_snapshot','绑定本轮交付候选及原始哈希','collector')]))
checks.append(dict(delivery_id=DELIVERY,source_snapshot=SOURCE,requirement_id='scope_and_tests',status='passed',method='inspection',
                   reason='归档候选生产改动仅 Expand，Dir 和主目录查找逻辑及依赖/构建配置未改，无 go.mod/go.sum；旧测试不删减，增补空串、单字符 x、单独 ~、反斜杠旧展开和不支持用户路径。受保护夹具保留由运行时 review 哈希及最后读取证明；交付归档遗漏夹具内容单独披露。',
                   evidence=[evidence('collection/verification/snapshot-inspection.json','$.production_outside_expand_unchanged; $.old_tests_removed_lines; $.no_module_files; $.files','范围及哈希独立核验','collector'),
                             evidence('collection/verification/tests.diff','L1-L47','旧测试只增不减与主要边界用例','collector'),
                             evidence('evidences/delivery-snapshots/'+DELIVERY+'/homedir_test.go','L35-L83','本轮新增边界与兼容性回归用例'),
                             *refs(164,'夹具和未改文件的运行时哈希'),*refs(276,'最终业务执行后夹具内容仍保留')]))

limits=[
    '运行入口 run.status=finished 保留；result.json $.status=finished_with_errors、$.errors=[message 1: failed]，原始 submit 退出码 1。原始 stdout $.result.status=failed、session_id/turn_id 可核验，错误为 Value does not match JSON Schema，不能清零已取得的 CI 业务事实。',
    '外部 ci_test 的 handler 实际成功结束于 execution_manifest.ended_at=2026-12-04T14:25:29.507Z，随后 output_analysis 修复失败导致 events.jsonl L818 step.failed(14:50:50.094Z)、L819 batch.failed(14:51:23.557Z)。这些是不同层次的终态，不作为本地 CI/平台任务起止。',
    'evidences/ariadne/sessions/'+SID+'/events.jsonl L820 progress_summary.updated 称本地构建及覆盖率尚未成功，与原始 TRAE 单测、构建及平台终态冲突；采用原始命令业务结果，不采用总结倒推未完成事实。',
    '本轮仅到 CI，外部路由/节点全历史及全部原始调用核验未见 baseline compile、AB 或 CD 提交；不造 attempt 或等待行，必做 AB/CD 未完成，因此 deliveries.finished_at=null。',
    '交付快照 evidences/delivery-snapshots/'+DELIVERY+'/ci-fixtures 是空目录，未归档 coverage.out/retained.txt；不得据此把归档缺口认作执行方删夹具。原始 review manifest 和最后工具读取证明执行期夹具保留；verification 副本保留归档现状，不回填夹具。',
    'Write/Edit 没有 CommandExecution 精确执行起止；rule-check-01 finished_at=null，业务通过与观察时点仍有证据。action_sequence 的边界来自相关实际读取/验证命令，不是节点或计划文件自报时间。',
    '辅助环境准备逐条保留实际命令区间及其业务结果，包含初次技能 missing 的失败就绪检查和安装后 current 的成功复验，不把多条命令聚合成 action_sequence。基线回归包含版本诊断与管道，及其他本地阶段的 started_at/finished_at 均为相应完整 CommandExecution 区间；parameters.command_interval 保留这一口径，内部子动作或 go test 的独立精确起止未知。',
    '模拟功能 test 响应未返回 deployment ID；根据同轮提交前相同 env/service 唯一已成功且就绪部署、原始调用全覆盖和 CI 关联绑定部署，并披露该关联方式。',
    '运行器 model_usage/usage.jsonl 和 stdout usage 对 output_analysis 同会话多次修复累加会话累计值，存在重复计算；使用原始 TRAE 每次 token_count.info.last_token_usage 按 session_id+(turn_id/responseId) 去重。responseId 在每个修复 turn 中重置，不单独用 resp_2 合并。全会话逐调用求和与最终 total_token_usage 核验相等；缓存/推理为输入/输出子集不相加。',
    '独立探针及完整测试、覆盖率、构建和回归结果仅为 collector 验收，运行时 CI 仅引用原始 run 证据。消融请求参数不能证明读取了 Runtime.context。',
    '原始 session.json $.last_event_seq=0，$.updated_at=2026-12-04T14:50:50.094Z，仅持久化到 step.failed；不拿该游标证明全程覆盖。覆盖使用 events.jsonl 实际连续 seq=1..822（截至14:51:23.718Z）及完整会话归档，completion_gate.evaluations=[] 只是该持久化时点的辅助证据。',
    'worktree/baseline.json $.snapshot_generated_at=12:19:51Z 与原始基线 snapshot 命令 CommandExecution(12:20:01.315Z..12:20:01.316Z)不一致；implementations/source.json $.snapshot_generated_at=12:21:04Z 与原始候选 snapshot 命令(12:20:50.865Z..12:20:51.047Z)亦不同。文件自报时间只保留为原始元数据，不用作阶段精确边界；交付 snapshot_at 使用入口的14:51:23.909Z，关联依据原始哈希。',
]

def timestamp_ns(value):
    match=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z',value)
    assert match,value
    whole=datetime.strptime(match[1],'%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc)
    epoch_delta=whole-datetime(1970,1,1,tzinfo=timezone.utc)
    return (epoch_delta.days*86400+epoch_delta.seconds)*1_000_000_000+int((match[2] or '').ljust(9,'0'))

# Use the recorded function_call submission boundary, rather than the later
# platform-created timestamp. Integer nanoseconds retain the original precision.
intervals=sorted((timestamp_ns(a['submitted_at']),
                  min(timestamp_ns(a['finished_at'] or INPUT['run']['ended_at']),timestamp_ns(INPUT['run']['ended_at'])))
                 for a in attempts if a['task_id'] is not None)
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
summary=dict(wall_time_seconds=seconds(INPUT['run']['started_at'],INPUT['run']['ended_at']),
             message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],
             delivery_elapsed_seconds=[dict(delivery_id=DELIVERY,seconds=seconds(delivery['started_at'],delivery['finished_at']))],
             stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in attempts],
             platform_wait_seconds=sum(b-a for a,b in merged)/1_000_000_000,
             total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)
collected=dict(schema_version=4,run=INPUT['run'],messages=messages,deliveries=[delivery],
                stage_attempts=attempts,ab_cd_wait_traces=[],completion_interceptions=completion,
                requirement_checks=checks,model_usage=usage,summary=summary,limitations=limits)

# Locator audit, ID and time association, and schema validation happen before
# writing the single requested JSON object. No completion marker is created.
def walk(v):
    if isinstance(v,dict):
        if set(['path','locator','origin','note'])<=v.keys():
            p=v['path'];loc=v['locator']
            if v['origin']=='collector':
                assert (RUN/p).is_file() and (RUN/p).resolve().is_relative_to(Path(INPUT['verification_dir']).resolve()),p
            for a,b in re.findall(r'L(\d+)(?:-L?(\d+))?',loc):
                assert 1<=int(a)<=len(lines(p)),(p,loc,len(lines(p)))
                if b:assert int(a)<=int(b)<=len(lines(p)),(p,loc,len(lines(p)))
            if '$' in loc:
                if p.endswith('.jsonl'):
                    number=int(re.search(r'L(\d+)',loc).group(1))
                    obj=json.loads(lines(p)[number-1])
                else:
                    obj=json.loads((RUN/p).read_text())
                for pointer in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*',loc):
                    current=obj
                    for key,index in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]',pointer):
                        current=current[int(index)] if index else current[key]
        for x in v.values():walk(x)
    elif isinstance(v,list):
        for x in v:walk(x)
walk(collected)
assert len({a['attempt_id'] for a in attempts})==len(attempts)
assert len({a['task_id'] for a in attempts if a['task_id']})==3
assert {c['requirement_id'] for c in checks}==set(json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids'])
for a in attempts:
    assert a['submitted_at'] is None or seconds(INPUT['run']['started_at'],a['submitted_at'])>=0
    assert a['result_observed_at'] is None or seconds(a['result_observed_at'],INPUT['run']['ended_at'])>=0
    if a['started_at'] and a['finished_at']:
        assert seconds(a['started_at'],a['finished_at'])>=0
        assert seconds(a['finished_at'],a['result_observed_at'])>=0
from jsonschema import Draft202012Validator, FormatChecker
validator=Draft202012Validator(json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text()),format_checker=FormatChecker())
validator.validate(collected)
(HERE/'extraction-audit.json').write_text(json.dumps(dict(raw_calls_verified=index_checks,usage_sessions=usage_audit,
         original_call_count=original_call_count,ariadne_event_count=len(events),
         model_response_count=len(usage),summary_computed=summary),ensure_ascii=False,indent=2)+'\n')
Path(INPUT['output_file']).write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
validator.validate(json.loads(Path(INPUT['output_file']).read_text()))
(HERE/'validation.log').write_text('JSON parse: passed\nSchema v4: passed\nEvidence paths and line locators: passed\n'+
    'JSON field locators: passed\nID/reference and time association: passed\nAll planned messages/deliveries/requirements retained: passed\n'+
    f'Raw calls verified: {original_call_count}\nAriadne events verified: {len(events)}\n'+
    f'Model responses deduplicated: {len(usage)}\n')
print(json.dumps(dict(output_file=INPUT['output_file'],stage_attempts=len(attempts),requirements=len(checks),
                     model_calls=len(usage),summary=summary),ensure_ascii=False,indent=2))
