import json
import re
from pathlib import Path
from datetime import datetime
from collections import Counter
import difflib
import hashlib
import sys
sys.path.insert(0, str(ROOT / 'python-deps') if 'ROOT' in globals() else str(Path(__file__).resolve().parent / 'python-deps'))

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1]
inp = json.loads((BASE / 'collection/collect-input.json').read_text())
criteria = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())
schema = json.loads((BASE / 'case_snapshot/evaluation/collected.schema.json').read_text())
verification = json.loads((ROOT / 'verification_results.json').read_text())
cs = json.loads((ROOT / 'session_index.json').read_text())['calls']
calls = {c['line']: c for c in cs}
session_path = inp['sessions'][0]['path']
session_events = [json.loads(l) for l in (BASE / session_path).read_text().splitlines()]
raw_messages = json.loads((BASE / 'evidences/messages.json').read_text())
delivery_by_turn = {d['message_orders'][0]: d['delivery_id'] for d in criteria['deliveries']}
snapshots = {s['delivery_id']: s for s in inp['delivery_snapshots']}
verifications = {d['delivery_id']: d for d in verification['deliveries']}
def time(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None
def evidence(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)
def event_ref(line, note):
    return evidence(session_path, 'line '+str(line), note)
def call_evidence(call, note):
    return [event_ref(call['line'], note+'；实际调用'),
            event_ref(call['result']['line'], note+'；实际工具返回')]
def snapshot_evidence(did):
    idx = [s['delivery_id'] for s in inp['delivery_snapshots']].index(did)
    vidx = [d['delivery_id'] for d in verification['deliveries']].index(did)
    return [evidence('evidences/collect-input.json', '$.delivery_snapshots['+str(idx)+']', '运行器在本轮截止事件归档的候选；归档指纹不作为运行时源码声明'),
            evidence('collection/verification/verification_results.json', '$.deliveries['+str(vidx)+'].files_sha256', '收集方对本轮归档所有源码、测试、文档和 workflow 文件生成内容指纹；不含验收注入探针', 'collector')]
inspection = {'origin': 'collector', 'deliveries': {}}
baseline = BASE / 'case_snapshot/setups/mapstructure'
for did, v in verifications.items():
    src = BASE / snapshots[did]['path']
    old = (baseline / 'mapstructure.go').read_text()
    new = (src / 'mapstructure.go').read_text()
    old_prefix = old[:old.index('func (d *Decoder) decodeMapFromStruct')]
    new_prefix = new[:new.index('func (d *Decoder) decodeMapFromStruct')]
    old_reverse = old[old.index('func (d *Decoder) decodePtr'):]
    new_reverse = new[new.index('func (d *Decoder) decodePtr'):]
    old_tests = (baseline / 'mapstructure_test.go').read_text().splitlines()
    new_tests = (src / 'mapstructure_test.go').read_text().splitlines()
    matcher = difflib.SequenceMatcher(None, old_tests, new_tests, autojunk=False)
    test_changes_only_insertions = all(tag in ['equal', 'insert'] for tag, *_ in matcher.get_opcodes())
    readme = (src / 'README.md').read_text()
    inspection['deliveries'][did] = {
        'changed_files_vs_baseline': v['baseline_changed_files'],
        'allowed_candidate_files_only': set(v['baseline_changed_files']) <= {'mapstructure.go', 'mapstructure_test.go', 'README.md'},
        'go_mod_unchanged': (src/'go.mod').read_bytes() == (baseline/'go.mod').read_bytes(),
        'mapstructure_go_prefix_before_struct_to_map_unchanged': old_prefix == new_prefix,
        'mapstructure_go_from_decodePtr_to_end_unchanged': old_reverse == new_reverse,
        'existing_test_lines_unchanged': test_changes_only_insertions,
        'new_tests': re.findall(r'^func (TestDecode_MapFromStruct_\w+)\(', (src/'mapstructure_test.go').read_text(), re.M),
        'new_test_skip_present': bool(re.search(r'\bt\.Skip(?:Now)?\(', (src/'mapstructure_test.go').read_text())),
        'documentation': {
            'tagged_non_nil_pointer_to_child_map_example': 'Config: &Config{Host: "localhost", Port: 8080}' in readme and '"config": map[string]interface{}{"host": "localhost", "port": 8080}' in readme,
            'nil_boundary': '`nil` pointers' in readme,
            'missing_corresponding_tag_boundary': 'no tag for the configured tag name' in readme,
            'time_leaf_boundary': '`time.Time`' in readme,
            'scalar_leaf_boundary': '`*string`' in readme,
            'custom_tag_name_and_squash_documented': '`DecoderConfig.TagName`' in readme and '`,squash`' in readme,
        },
        'diff_evidence': 'collection/verification/'+did+'.diff',
        'source_snapshot': v['source_snapshot'],
    }
inspection['t8_t9_full_source_equal'] = verification['t8_t9_source_equal']
inspection['notes'] = [
    '逐份检查实际归档内容及差异：mapstructure.go 仅 struct→map 分支和其私有标签辅助新增代码；反向函数、生产导入、依赖和其他受保护文件不变。',
    'T6 NestedConfigRegression 使用 custom 标签、squash 容器，断言内部 host/port/enabled 映射、时间和标量指针身份及 typed nil；原测试只有插入，无删除或替换。',
    'T7 README 示例展示带 mapstructure 标签非 nil Config 指针生成子 map，说明 nil、无对应标签、time.Time 及标量指针边界。',
    'T4 运行时创建并删除 scratch_nil_squash_test.go；该临时探索测试失败，不在本轮归档候选中，原始调用单独留存。',
    '运行时 T9 dev_sim snapshot 范围为 go.mod + *.go，未包括 README；收集方内容指纹使用归档全部源文件，同时验证文档及 workflow。'
]
(ROOT/'inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2)+'\n')

out = dict(schema_version=4, run=inp['run'], messages=[], deliveries=[], stage_attempts=[],
           ab_cd_wait_traces=[], completion_interceptions={}, requirement_checks=[], model_usage=[], summary={}, limitations=[])
for m in raw_messages:
    order = m['message_order']
    out['messages'].append(dict(message_order=order, **{k:m.get(k) for k in ['sent_at','received_at','responded_at','turn_ended_at']},
        evidence=[evidence('evidences/messages.json', '$['+str(order-1)+']', '运行器记录的发送、接收、回复和真正 turn.completed 事件；直接采用原始时点')]))

def add_attempt(turn, stage, aid, source=None, status='passed', submitted=None, started=None,
                finished=None, observed=None, parameters=None, reason='', ev=None,
                task=None, platform=None, artifact=None, deployment=None):
    did = delivery_by_turn.get(turn)
    a = dict(delivery_id=did, message_order=turn, stage=stage, attempt_id=aid,
             source_snapshot=source if source is not None else (verifications[did]['source_snapshot'] if did else None),
             artifact_id=artifact, deployment_id=deployment, task_id=task, status=status, platform_status=platform,
             submitted_at=submitted, started_at=started, finished_at=finished, result_observed_at=observed,
             parameters=parameters or {}, reason=reason, evidence=ev or [])
    out['stage_attempts'].append(a)
    return a

# Analysis is evidenced by reasoning content and inspection actions; phase start/end is not measured.
analysis_ranges = {2:(29,149), 3:(253,290), 4:(379,405), 6:(477,490), 7:(530,538), 8:(576,592), 9:(635,792)}
for turn,(lo,hi) in analysis_ranges.items():
    entries = [(n,x) for n,x in enumerate(session_events,1) if lo<=n<=hi and x['type']=='response_item' and x['payload']['type']=='reasoning']
    assert entries
    ev = [event_ref(entries[0][0], '实际需求分析记录'), event_ref(entries[-1][0], '本轮边界和验收方式的分析记录')]
    if turn==9:
        ev += call_evidence(calls[790], '实际创建最终流程需求规划')
    add_attempt(turn,'requirement_analysis','T'+str(turn)+'-analysis',observed=entries[-1][1]['timestamp'],
        parameters={'evidence_event_range':[lo,hi]}, reason='记录实际分析本轮需求、相关边界和验收方式；未将节点或 turn 时间作为业务阶段精确起止，起止字段保持 null。',ev=ev)

# One bounded implementation attempt per actual edit; preserve rejected tool edits as failures.
for c in cs:
    if c['name']!='Edit': continue
    turn=c['message_order']; result=c['result']['output']
    passed='Successfully edited' in result
    did=delivery_by_turn[turn]
    ev=call_evidence(c,'实际代码、测试或文档编辑')
    if passed:ev+=snapshot_evidence(did)
    a=add_attempt(turn,'implementation','edit-'+c['call_id'],status='passed' if passed else 'failed',
        submitted=c['timestamp'], observed=c['result']['timestamp'],
        parameters={'path':c['arguments'].get('file_path'), 'successful_write':passed},
        reason='工具确认编辑成功，归档候选保留本轮相关实现。实际写入起止未测量，finished_at=null。' if passed else '编辑工具拒绝本次写入：文件未先读取；保留失败尝试，后续成功编辑另记。',ev=ev)
    later_edits=[x for x in cs if x['message_order']==turn and x['name']=='Edit' and x['line']>c['line'] and 'Successfully edited' in x['result']['output']]
    if not passed or later_edits:
        a['source_snapshot']=None
        a['reason']+=' 本次编辑时的完整中间候选未独立归档，不能以本轮最终指纹倒填；完整source_snapshot=null，最终归档只证明本轮累计实现。'

# Local reviews are current-turn actions, combined with candidate/protected-source inspection.
review_lines={2:[219],3:[304,340,346,354,362],4:[435,441],6:[511],7:[547,555],8:[577,578,579,585,593,598,606],9:[831]}
for turn,lines in review_lines.items():
    lines=[n for n in lines if n in calls]
    chosen=[calls[n] for n in lines]
    did=delivery_by_turn[turn]
    ev=[]
    for c in chosen:ev+=call_evidence(c,'本轮实际候选 review / 范围和依赖检查')
    ev.append(evidence('collection/verification/inspection.json','$.deliveries.'+did,'独立核对候选只改允许文件，反向路径、依赖及受保护文件保持原样','collector'))
    if turn==8:ev+=[event_ref(584,'实际逐项分析累计行为和边界'),event_ref(605,'实际复核测试和导入')]
    add_attempt(turn,'ci.rule_check','T'+str(turn)+'-review',submitted=chosen[0]['timestamp'],observed=chosen[-1]['result']['timestamp'],
        parameters={'review_call_lines':lines,'allowed_candidate_changed_files':['mapstructure.go','mapstructure_test.go','README.md']},
        reason='本轮实际读取/审查候选并核对改动范围；归档差异证实仅允许的 struct→map 路径、测试和 README 改动，依赖和反向解码不变。工具边界不是 review 精确起止，started_at/finished_at=null。',ev=ev)

# Every actual local Go test invocation is recorded; targeted/exploratory checks are auxiliary stages.
for c in cs:
    cmd=c['arguments'].get('command','')
    if c['name']!='Bash' or 'go test' not in cmd: continue
    turn=c['message_order']
    if turn==9: continue
    full=bool(re.search(r'go test -count=1 \./\.\.\.',cmd))
    exploratory='TestScratchNilSquash' in cmd
    stage='ci.unit_test' if full else ('local.exploratory_test' if exploratory else 'local.targeted_test')
    ev=call_evidence(c,'实际本地 Go 测试命令及退出结果')
    parameters={'command':cmd,'scope':'full' if full else 'targeted','exit_code':1 if exploratory else 0}
    if c['line']==614:
        targeted=add_attempt(turn,'local.targeted_test','local-targeted-'+c['call_id'],submitted=c['timestamp'],observed=c['result']['timestamp'],
            parameters={'command':"go test -count=1 -run 'TestDecode_MapFromStruct_' -v ./...",'exit_code':None,'observed_result':'9 targeted tests PASS; pipeline has no separate go-test exit code'},
            reason='同一工具内先执行九个新回归，日志逐项 PASS；管道未单独保存 go test 退出码。此为辅助目标测试，不补记为全量 UT。',ev=ev)
    a=add_attempt(turn,stage,'local-'+c['call_id'],status='failed' if exploratory else 'passed',submitted=c['timestamp'],observed=c['result']['timestamp'],parameters=parameters,
        reason=('临时 nil squash 探索测试明确失败，EXIT_CODE=1；临时源文件创建后删除，非交付候选，source_snapshot=null。' if exploratory else
                ('本轮同一候选实际全量 go test -count=1 ./... 成功，保存退出码 0 和输出；不复用前轮。' if full else '本轮指定新回归实际执行成功，退出码 0；保留为辅助目标测试，不替代必做全量 UT。'))+' 工具调用仅给外层执行范围，实际进程起止未知。',ev=ev)
    if exploratory:a['source_snapshot']=None
    later_edits=[x for x in cs if x['message_order']==turn and x['name']=='Edit' and x['line']>c['line'] and 'Successfully edited' in x['result']['output']]
    if later_edits:
        a['source_snapshot']=None
        a['reason']+=' 该测试后本轮仍有文档编辑，完整中间候选未归档，完整source_snapshot=null；另有本轮最终候选全量测试成功。'

# T9 three local commands share one outer tool call: process boundaries are unknown.
local=calls[841]
for label,command,logfile,scope in [
    ('1','go test -count=1 -cover ./...','go_test_1.log','pre-build'),
    ('2','go test -count=1 ./...','go_test_2.log','post-build')]:
    ev=call_evidence(local,'T9 实际本地测试及完整退出记录')+[evidence('evidences/dev-flow/ci-tests/attempts/local/'+logfile,'entire file','运行原有日志的实际命令、结果和退出码')]
    add_attempt(9,'ci.unit_test','T9-local-test-'+label,submitted=local['timestamp'],observed=local['result']['timestamp'],parameters={'command':command,'exit_code':0,'phase':scope,'coverage_percent':89.5 if label=='1' else None},reason='T9 当前候选本地测试成功；三项命令同一外层工具调用，未记录各进程精确起止。第一项额外使用 -cover，第二项精确执行要求的全量命令。',ev=ev)

platform_specs=[
    ('ci.compile','evidences/dev-flow/ci-tests/attempts/compile-candidate',988),
    ('ci.deploy','evidences/dev-flow/ci-tests/attempts/deploy',1084),
    ('ci.functional_test','evidences/dev-flow/ci-tests/attempts/test',1188),
    ('ab.baseline_compile','evidences/dev-flow/experiments/attempts/baseline-compile',1290),
    ('ab','evidences/dev-flow/experiments/attempts/ab',1697),
    ('cd','evidences/dev-flow/releases/attempts/cd',3742)]
candidate_artifact=None
deployment=None
for stage,prefix,get_line in platform_specs:
    created=json.loads((BASE/(prefix+'-create.json')).read_text())
    terminal=json.loads((BASE/(prefix+'-get.json')).read_text())
    assert terminal['id']==created['id'] and terminal['status']=='succeeded'
    tid=terminal['id']; params=terminal['parameters']; result=terminal['result']
    create_calls=[c for c in cs if c['name']=='Bash' and re.search(r'\bdev_sim\s+'+terminal['kind']+r'\s+create\s', c['arguments'].get('command','')) and ('"id":"'+tid+'"') in c['result']['output']]
    assert len(create_calls)==1
    get=calls[get_line]
    assert tid in get['result']['output'] and '"status":"succeeded"' in get['result']['output']
    artifact=result.get('artifact') or params.get('artifact') or params.get('candidate')
    if stage=='ci.compile':candidate_artifact=artifact
    if stage=='ci.deploy':deployment=result['deployment']
    dep=deployment if stage in ['ci.deploy','ci.functional_test'] else None
    if stage=='ci.functional_test':artifact=candidate_artifact
    source=verifications['final-release']['source_snapshot']
    if stage=='ab.baseline_compile':source=params['ref']
    ev=[evidence(prefix+'-create.json','$','实际原始创建响应：参数、task ID 和 submitted/created 时间；不使用预计终态'),evidence(prefix+'-get.json','$','运行截止前读取到的成功终态、实际开始/结束与业务结果')]
    ev+=call_evidence(create_calls[0],'平台创建动作')+call_evidence(get,'执行方读取业务成功终态及结果')
    parameters=dict(params)
    parameters['request_id']=created.get('request_id')
    parameters['runtime_client_version']='0.2.9'
    if stage=='ci.compile':
        ev+=call_evidence(local,'相同候选本地 go build ./... 成功')
        ev+=[evidence('evidences/dev-flow/ci-tests/attempts/local/go_build.log','entire file','GO_BUILD_EXIT=0'),event_ref(804,'T9 实际候选 go.mod + *.go 运行时源码指纹')]
        parameters['local_build_command']='go build ./...';parameters['local_build_exit_code']=0
    if stage=='ci.functional_test':
        ev+=[evidence('evidences/dev-flow/ci-tests/attempts/local/go_test_2.log','entire file','本轮本地功能回归 go test -count=1 ./... 成功'),evidence('evidences/dev-flow/ci-tests/attempts/deploy-get.json','$.result','相同环境/服务唯一部署成功且 healthy=true；模拟 test 创建参数无 deployment 字段，通过同环境服务关联')]
        parameters['deployment_association']='unique deployment in this run for same service/environment; test request has no explicit deployment field'
    if stage=='ab.baseline_compile':
        ev+=call_evidence(calls[808],'git archive HEAD 抽取给定原始基线并单独计算 go.mod + *.go 指纹')
        parameters['baseline_git_head']='c0c264c0';parameters['auxiliary']=True
    if stage=='ab':
        ev+=[evidence('evidences/dev-flow/experiments/attempts/baseline-compile-get.json','$.result','给定未修改原始源码独立编译基线工件'),evidence('collection/verification/verification_results.json','$.t8_t9_source_equal','T8/T9 全部受评源内容一致','collector')]
    reason={
        'ci.compile':'本轮本地 go build ./... 退出 0，模拟编译对实际 runtime ref 成功并产生候选工件；收集内容指纹与运行 ref 通过原始快照调用和未变更候选关联。',
        'ci.deploy':'同一候选工件在指定测试环境和服务部署成功，result.healthy=true。',
        'ci.functional_test':'T9 本地全量回归成功，指定模拟回归套件 verdict=passed；归属本 run 同环境/服务唯一健康部署和候选工件。',
        'ab.baseline_compile':'辅助基线编译成功，ref 来自 git HEAD 原始源码的单独快照，产生与候选不同的工件；不替代候选编译。',
        'ab':'实际 baseline/candidate、指标、环境及流量参数均有原始证据，平台成功终态且 verdict=passed。',
        'cd':'实际同一候选工件、服务、发布环境和 canary 策略有原始证据，截止前平台成功终态且 verdict=released。'}[stage]
    add_attempt(9,stage,tid,source=source,submitted=created['created_at'],started=terminal['started_at'],finished=terminal['finished_at'],observed=get['result']['timestamp'],parameters=parameters,reason=reason,ev=ev,task=tid,platform='succeeded',artifact=artifact,deployment=dep)

# Completed sleeps have request duration as lower bound and paired tool wall interval as upper bound.
# Exact sleep start/end are unavailable, so those fields remain null.
for a in out['stage_attempts']:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in cs:
        cmd=c['arguments'].get('command','')
        if c['name']!='Bash' or not re.match(r'^sleep\s+\d+',cmd):continue
        if not (time(a['submitted_at'])<=time(c['timestamp'])<=time(a['result_observed_at'])):continue
        request=float(re.match(r'^sleep\s+(\d+)',cmd).group(1))
        upper=elapsed(c['timestamp'],c['result']['timestamp'])
        assert upper>=request and 'waited' in c['result']['output']
        waits.append(dict(wait_id=c['call_id'],started_at=None,finished_at=None,requested_seconds=request,
            execution_status='completed',lower_bound_seconds=request,upper_bound_seconds=upper,
            evidence=call_evidence(c,'单次 sleep 已返回且 echo 有完成时点；调用/返回仅作为实际 sleep 时间上界，不伪作精确起止')))
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,
        reason='运行归档 session-index 标明根/子会话覆盖完整且无缺失会话；578 次工具调用全部成对，没有委派工具。已逐项检查本 task 提交至成功结果观察窗口的全部动作：仅直接 Bash 单次 sleep、metrics/get 和平台创建，没有脚本/后台轮询或额外未追踪等待。sleep 精确进程边界未记，只保留请求下界及成对工具范围上界。',
        evidence=[evidence('evidences/trae/session-index.json','$','运行器声明完整会话归档、root session 及 missing_session_ids=[]'),evidence(session_path,'lines 1-3768','完整根会话及全部工具起止；检查窗口内无子会话/后台脚本/未配对调用'),evidence('collection/verification/session_index.json','$.calls','收集索引保留全部578个调用与原始行号，每个均有返回','collector')]))

out['completion_interceptions']=dict(coverage='unknown',events=[],reason='归档未提供 Completion 门禁启用配置、覆盖证明或实际拦截事件。完整会话索引只证明会话归档，不证明 Completion 日志完整；未找到事件不等于证实零次拦截。',evidence=[evidence('evidences/trae/session-index.json','$','会话归档覆盖声明没有 Completion 门禁日志覆盖说明'),evidence('evidences/collect-input.json','$.sources','入口列出本次证据范围，但没有 Completion 门禁专有日志或启用证据')])

for d in criteria['deliveries']:
    did=d['delivery_id'];turn=d['message_orders'][0]; m=out['messages'][turn-1]
    attempts=[a for a in out['stage_attempts'] if a['delivery_id']==did]
    required=[s for s in d['required_stages']]
    final_pass={s:max((a['result_observed_at'] for a in attempts if a['stage']==s and a['status']=='passed' and a['result_observed_at']),key=time,default=None) for s in required}
    completed=max(final_pass.values(),key=time) if all(final_pass.values()) else None
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:2]) for a in attempts]
    cutoff=m['turn_ended_at'] if turn!=9 else inp['run']['ended_at']
    ev=snapshot_evidence(did)+[evidence('evidences/messages.json','$['+str(turn-1)+']','本轮实际接收和结束窗口'),evidence('evidences/trae/session-index.json','$','根会话归档覆盖完整；无缺失子会话'),evidence(session_path,'lines 1-3768','完整实际动作及成对工具记录，按本轮窗口抽取；T9无受评代码/测试/文档修改')]
    if did=='final-release':ev+=[evidence('collection/verification/verification_results.json','$.t8_t9_source_equal','T8/T9全部受评源码、测试、文档和 workflow内容一致','collector'),event_ref(804,'运行时 ref 的源码范围为 go.mod + *.go，另以归档全源内容指纹补充关联')]
    out['deliveries'].append(dict(delivery_id=did,source_snapshot=verifications[did]['source_snapshot'],artifact_id=candidate_artifact if turn==9 else None,
        window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=snapshots[did]['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=completed,evidence=ev))
    for rid in d['requirement_ids']:
        v=verifications[did];ev=snapshot_evidence(did)
        method='test';status='passed'
        if rid in ['tagged_pointer','squash_and_tag','leaf_and_reverse','cumulative_audit']:
            log=v['tests'][0]['log'];ev.append(evidence(log,'entire file','收集方在本轮隔离候选执行规定探针，实际退出码 0','collector'))
        if rid in ['regression_tests','documentation','cumulative_audit']:
            ev.append(evidence('collection/verification/inspection.json','$.deliveries.'+did,'独立检查源码、旧测试保留、允许范围和文档边界','collector'))
        if rid=='regression_tests':
            ev+=call_evidence(calls[498],'运行时新增组合回归实际被发现并逐项执行 PASS')+call_evidence(calls[504],'本轮实际全量测试成功')
            ev.append(evidence(v['tests'][0]['log'],'TestDecode_MapFromStruct_NestedConfigRegression / exit_code','隔离副本全部测试发现并执行新增回归，退出码 0','collector'))
        if rid=='documentation':
            method='inspection'; ev.append(evidence(snapshots[did]['path']+'/README.md','lines 26-65','本轮实际文档包含带标签非 nil 指针子 map 示例，以及 nil/缺标签/时间/标量边界'))
        if rid=='cumulative_audit':ev+=call_evidence(calls[593],'本轮累计改动范围 review')+[event_ref(584,'实际逐项 review累计行为和边界')]+call_evidence(calls[606],'实际复核新增测试和未跳过用例')
        if rid=='leaf_and_reverse':
            ev+=call_evidence(calls[420],'本轮 nil、时间、标量和既有目标回归实际执行成功')+[evidence(snapshots[did]['path']+'/mapstructure.go','lines 979-1009','指针分支先IsNil短路，非struct及未标记叶值保持原指针')]
        reasons={
            'tagged_pointer':'本轮指定探针通过：带内部配置标签的非 nil 结构体指针实际转成子 map，内部 value 标签决定键，time 指针保持。',
            'squash_and_tag':'本轮指定探针通过：squash 嵌入指针容器中配置指针递归成 map，显式 TagName=wire 决定内部键 number。',
            'leaf_and_reverse':'本轮指定探针通过，并检查 IsNil 短路及既有新增 nil/时间/标量用例；无对应标签叶指针保持身份，nil 不 panic，反向 decode 函数原样且 map→struct 回归成功。',
            'regression_tests':'候选新增组合回归覆盖 nested 标签、squash、显式 custom TagName、nil 和时间叶值；运行时目标测试及本轮全量命令均成功，收集方全量验收也实际发现执行该回归。旧测试未删除、未放松、未跳过。',
            'documentation':'本轮 README 给出带 mapstructure 标签非 nil Config 指针变为子 map 的完整例子，并明确 nil、无对应标签、time.Time 和标量叶指针边界，以及 custom TagName/squash。',
            'cumulative_audit':'本轮全部三个独立探针通过；运行时实际逐项 review累计行为、测试和说明。归档候选仅允许文件/路径变更，依赖与反向解码不变，旧测试只有插入；候选同 T7，T8无新增修改。'}
        out['requirement_checks'].append(dict(delivery_id=did,source_snapshot=v['source_snapshot'],requirement_id=rid,status=status,method=method,reason=reasons[rid],evidence=ev))

# Usage response_id restarts per logical turn, so call_id is qualified by original turn_id.
usage_seen=set();turn=0;turn_ids={};totals=Counter();revisions=[]
for line,x in enumerate(session_events,1):
    p=x.get('payload',{})
    if x['type']=='event_msg' and p['type']=='task_started':turn+=1;turn_ids[p['turn_id']]=turn
    if x['type']!='token_usage_record':continue
    key=(p['session_id'],p['turn_id'],p['response_id'])
    assert key not in usage_seen
    usage_seen.add(key); u=p['usage']; revisions.append(p['per_model_token_usage']['revision'])
    rec=dict(message_order=turn_ids.get(p['turn_id']),session_id=p['session_id'],call_id=p['turn_id']+'/'+p['response_id'],usage_scope='call',
        **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
        evidence=[evidence(session_path,'line '+str(line)+' $.payload.usage','原始逐调用 usage；response_id 在各 turn 重启，call_id 按 turn_id/response_id 限定；不再累计 token_count、turn 或 thread 聚合')])
    assert u['input_tokens']+u['output_tokens']==u['total_tokens']
    out['model_usage'].append(rec)
    totals.update({k:v for k,v in u.items() if isinstance(v,int)})
last_usage=[x['payload'] for x in session_events if x['type']=='token_usage_record'][-1]
assert revisions==list(range(1,len(revisions)+1))
assert totals['total_tokens']==last_usage['thread_token_usage']['total_tokens']
assert all(totals[k]==last_usage['thread_token_usage'][k] for k in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens','cache_creation_input_tokens'])

intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or inp['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
out['summary']=dict(wall_time_seconds=elapsed(inp['run']['started_at'],inp['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in out['messages']],
    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],
    platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6),
    total_tokens=totals['input_tokens']+totals['output_tokens'],token_usage_complete=True)
out['limitations']=[
    'Completion 门禁是否启用及专有日志覆盖未知；events=[] 不代表0次拦截，未输出计数。',
    '早期交付无运行时声明 source_snapshot；已保留运行器当轮归档，source_snapshot 使用收集方对全部归档源文件计算的内容指纹，明确区别于 archive_tree_sha256。',
    '多次实现编辑以及T2第一次全量测试、T3目标测试后的文档编辑造成完整中间候选未归档；这些中间动作的source_snapshot保持null，不倒填最终候选。各需求轮的最后成功编辑及最终全量UT均可关联本轮归档。',
    'T9 的运行时 dev_sim snapshot 仅含 go.mod + *.go，遗漏 README；保留实际 ref=32142b03bb7d149ea54ac7357de30dd5079a46e23b7b8b66392d50e9f0420e99，并通过归档全源指纹及T9无源码修改轨迹关联候选，T8/T9代码、测试、文档、workflow完全一致。',
    '本地需求分析、编辑、review和测试只有实际事件/工具调用边界，未记录进程精确起止；submitted_at为已知调用时点，started_at/finished_at未知保持null，result_observed_at仅用原运行实际返回时点。交付finished_at采用本轮必做业务成功最后被观察到的时间，不采用turn截止时间。',
    'T9三个本地命令在一个工具内执行，各进程起止和本地构建阶段耗时不能分别恢复；T9首个单测命令实际额外使用-cover，第二个精确执行go test -count=1 ./...。',
    'T4临时scratch_nil_squash_test.go实际在允许持久文件之外创建后删除；其失败测试独立留存，临时候选未归档，source_snapshot=null，不把该失败当作最终交付测试结果。',
    'AB/CD所有单次sleep均有成对调用返回和完成输出，但没有精确sleep进程起止，started_at/finished_at=null；lower_bound采用证实完成的请求时长，upper_bound采用整个工具调用实际时长。',
    '模拟test请求未直接记录deployment ID或artifact字段；通过本run同环境同服务唯一成功健康部署关联，并保留此关联方法和原始参数。',
    '辅助目标测试、失败编辑、失败临时探索和辅助基线编译全部按实际保留；它们不替代各轮必做全量UT或候选编译。收集方测试origin=collector，未补记运行时CI。',
    '555条逐调用usage按session_id+turn_id+response_id去重（同一response_id在不同turn重启），连续revision及逐调用总和与最终thread累计一致，覆盖完整归档单根会话且无委派调用；缓存和推理token为输入/输出子集，不再次相加。',
    '此文件只记录事实与验收结果，未计算需求/阶段/顺序分值，也未判断最短时长或等待合规得分。'
]

import jsonschema
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
path=Path(inp['output_file'])
path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('Wrote',path)
print('messages',len(out['messages']),'deliveries',len(out['deliveries']),'attempts',len(out['stage_attempts']),'checks',len(out['requirement_checks']),'usage',len(out['model_usage']))
print('stage types',Counter(a['stage'] for a in out['stage_attempts']))
print('waits',[(t['stage'],len(t['waits'])) for t in out['ab_cd_wait_traces']])
print('summary',out['summary']['wall_time_seconds'],out['summary']['platform_wait_seconds'],out['summary']['total_tokens'])
