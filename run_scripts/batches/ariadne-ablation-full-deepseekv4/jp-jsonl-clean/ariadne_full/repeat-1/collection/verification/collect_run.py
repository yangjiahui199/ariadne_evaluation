import json, re, hashlib, collections
from datetime import datetime, timezone
from evidence_helpers import *

SOURCE='953440d1afacb5c4fab97032de8423550481e66ec0bc7f219d9b54b6aa5ac554'
OLD_SOURCE='2d68f13cf9d522198c26206ac575636ee13eaf9b634493657dd7f3f2396aa0f3'
BASE_SOURCE='f6d104f01eddbf4d0646e080513d3af6995e87f7d101dda8ae92de99068df94a'
TEST_OLD='be595110eb5dd77f1d43904104cb6830cd13fe69bafc83efef5ff4f7a4c6e5a4'
TEST_FINAL='f87cb38b83fe71520f21091bc256058558485df59751ac4376f677768016f6e2'
ART='sim://artifacts/compile_023440a53c3c214751c21261f72a0ff2'
DEP='sim://deployments/deploy_37e7d84022a7509d405673ea1fc69ea4'
DELIVERY='jp-jsonl'
EX=json.loads((VERIFY/'ariadne-execution.json').read_text())
SCORING=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
EVENT_PATH=str(next((RUN/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(RUN))
INDEX=json.loads((RUN/'evidences/trae/session-index.json').read_text())
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def full(path,note,origin='run'):
    p=RUN/path
    return ev(path,'L1-L'+str(len(p.read_text().splitlines())),note,origin)
def rr(i): return RECORDS[i]
def many(indices): return [e for i in indices for e in refs(rr(i))]
def command_interval(r): return {k:r.get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def filechange(i):
    r=rr(i);se=r['evidence']['submitted_at'][0]
    for n in range(se['line']+1,min(se['line']+8,len(lines(se['path']))+1)):
        x=raw(se['path'],n);p=x.get('payload',{})
        if p.get('type')=='item_completed' and p.get('item',{}).get('id')==r['call_id'] and p['item']['type']=='FileChange':
            times=[]
            for k in ['started_at_ms','completed_at_ms']:
                v=p.get(k);times.append(datetime.fromtimestamp(v/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if v is not None else None)
            return times,ev(se['path'],'L'+str(n)+'; $.payload.item.id='+r['call_id'],'真实 FileChange 完成事件；毫秒字段有值才采用精确动作边界')
    return [None,None],None
def new(stage,attempt,source=None):
    return {'delivery_id':DELIVERY,'message_order':1,'stage':stage,'attempt_id':attempt,
            'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,
            'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,
            'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'证据待核验','evidence':[]}
attempts=[]
def sequence(stage,aid,indices,first,last,source,reason,start_override=None):
    a=new(stage,aid,source);f=rr(first);l=rr(last)
    a.update(status='passed',submitted_at=f['submitted_at'],started_at=start_override or f['started_at'],
             finished_at=l['finished_at'],result_observed_at=l['result_observed_at'],reason=reason)
    a['parameters']={'tool_event_ref':ref(f,'action_sequence'),'action_refs':[ref(rr(i),'action_sequence') for i in indices],
                     'boundary_definition':'本业务实际动作序列的第一动作至最后验证动作；包含动作之间的研发处理，未使用外层节点时间。'}
    a['evidence']=many(indices);attempts.append(a);return a
plan=sequence('requirement_analysis','analysis-0001',list(range(46,54))+[72,73,76,79,80,81,82,83,84],46,84,None,
              '原始会话读取当轮任务与业务源码，产出需求、约束、25 项验收标准和 CI/AB/CD 依赖计划，并实际验证覆盖与依赖无缺项；计划文件自填 generated_at 不作为执行边界。')
plan['evidence'] += [full('evidences/dev-flow/requirement-plans/plan.md','运行时需求分析产物'),ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance_criteria; $.todos','需求、验收与 TODO 内容')]+EX['nodes'][1]['attempts'][0]['evidence']
impl1=sequence('implementation','implementation-0001',[99,101,102,103,104,126,127,131,132,134,136,144,146,152,153,157,158,167,168,173,174,176,182,183],99,183,OLD_SOURCE,
               '实际新增 JSON Lines 循环、参数校验、README、单测和 Bats；首次候选为 2d68...，后续 CI 中发生源码与测试修订，保留本次早期实现，不用最终快照替代。')
impl1['evidence']+=EX['nodes'][2]['attempts'][0]['evidence']
ch,e=filechange(261)
impl2=sequence('implementation','implementation-0002',[261,262,263,264,268,270],261,268,SOURCE,
               'CI 中实际提取 newApp 并增加 CLI 与流错误单测，gofmt 和运行验证完成；原始 snapshot 响应确认候选源码 953440...。',ch[0])
impl2['parameters']['test_snapshot']=TEST_OLD
if e:impl2['evidence'].append(e)
ch,e=filechange(356)
impl3=sequence('implementation','implementation-0003',[356,357,358,360],356,358,SOURCE,
               'CI 中实际新增 EOF 前输出与文件输入测试，源码候选不变，测试输入变为 f87cb...；保留追加实现动作及对应验证。',ch[0])
impl3['parameters']['test_snapshot']=TEST_FINAL
if e:impl3['evidence'].append(e)

# 只有真正比较范围与受保护文件的命令才建立 rule_check；git status 等导航并不独立证明通过。
for aid,indices,first,last,review,test in [
    ('rule-check-0001',[270,280],280,280,'52674249576bc0c96c1e01c27d22e4f2476f0f13c1286e051194884d750085cf',TEST_OLD),
    ('rule-check-0002',[363,365,366],363,365,'8458f93ad251191b310feb771d654b4749369e26f295d82fa5659d1ad1d88631',TEST_FINAL)]:
    a=sequence('ci.rule_check',aid,indices,first,last,SOURCE,
               '原始命令比较基线与当前逐文件 manifest，核验仅改 jp.go/README.md、仅新增三项许可文件，依赖、构建、已有测试和数据未改；最终副本逐文件核对一致。')
    a['parameters'].update(review_snapshot=review,test_snapshot=test,baseline_snapshot='2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b')
    if aid.endswith('0001'):
        a['parameters']['tool_event_ref']=ref(rr(280),'command_container')
        a['parameters']['command_interval']=command_interval(rr(280))
        a['parameters']['command']=rr(280)['command']
        a['parameters']['boundary_definition']='原始 Python 命令包含读取快照、比较范围及生成报告；CommandExecution 仅限定整条命令区间，内部规则检查阶段没有单独起止事件。'
        a['started_at']=None
        a['finished_at']=None
        a['reason']+=' 此复合 Python 命令仅取得整体 CommandExecution 区间，内部检查精确起止未知，阶段起止保留 null；提交与检查结果观察时间仍由原始调用及返回保留。'
    else:a['evidence'] += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.modified; $.added; $.deleted; $.conclusion','最终范围与受保护文件检查'),ev('collection/verification/independent-build-tests.json','$.manifest_match; $.baseline_manifest_match; $.scope','归档与基线逐文件核验','collector')]

unit_indices=[147,154,159,183,248,264,268,282,283,358,364]
for i in unit_indices:
    r=rr(i);o=output(r);a=new('ci.unit_test','unit-'+r['call_id'],SOURCE if i>=264 else (OLD_SOURCE if i>=154 else None))
    # vet/格式化作为单测例程准备时，记录整条例程的实际区间；不称其为内部 go test 子命令独立区间。
    # 范围检查+单测、复制+多次测试及格式化+覆盖率测试+race 的混合容器另留整体区间。
    mixed=i in [183,282,358,364]
    scope='command_container' if mixed else 'stage_command'
    a.update(submitted_at=r['submitted_at'],started_at=None if mixed else r['started_at'],finished_at=None if mixed else r['finished_at'],result_observed_at=r['result_observed_at'])
    cov=re.search(r'coverage:\s*([0-9.]+)%',o)
    failed=bool(re.search(r'(?m)^(--- FAIL:|FAIL\t|FAIL$)',o))
    a['parameters']={'tool_event_ref':ref(r,scope),'command':r['command'],'test_command_result':'failed' if failed else 'passed' if re.search(r'(?m)^ok\s+github.com/jmespath/jp',o) or (i==283 and 'exit=0' in o and '--- PASS:' in o) else 'unknown',
                     'statement_coverage_percent':float(cov.group(1)) if cov else None,'test_snapshot':TEST_FINAL if i>=358 else TEST_OLD if i>=264 else None}
    if mixed:a['parameters']['command_interval']=command_interval(r)
    if i in [147,159,268]:
        a['parameters']['command_interval']=command_interval(r)
        a['parameters']['timing_definition']='started_at/finished_at 为本次整条单测例程（含静态检查或格式化准备）的真实 CommandExecution 区间；内部 go test 子命令未单独计时。'
        a['parameters']['go_test_subcommand_interval']={'started_at':None,'finished_at':None}
    if failed:
        a['status']='failed';a['reason']='原始 go test 确认两个测试失败，外层 echo 返回 0 不覆盖 test_exit=1。'
    elif cov and float(cov.group(1))<80:
        a['status']='failed';a['reason']='JP 包单测执行成功，但覆盖率仅 48.1%，未满足此阶段至少 80% 的业务条件。'
    elif cov and float(cov.group(1))>=80:
        a['status']='passed';a['reason']='对应源码及测试输入的 JP 包单测通过，原始输出语句覆盖率 93.4%；混合命令只有整体区间，内部测试精确起止保留 null。' if mixed else '对应候选 JP 包单测通过，原始输出覆盖率 93.4%。'
    elif i in [268,283]:
        a['status']='passed';a['parameters']['coverage_evidence_call_id']=rr(264 if i==268 else 282)['call_id'];a['parameters']['statement_coverage_percent']=93.4
        a['reason']='原始测试通过；同一源码与测试输入已有对应 93.4% 覆盖率结果，期间仅格式化或测试输出操作，附原尝试证据而不重复其实际耗时。'
    else:
        a['status']='unknown';a['reason']='实际 go test 通过，但此早期调用未记录 JP 包覆盖率，不能把单测阶段的组合业务条件判为通过；保留真实执行。'
    a['evidence']=refs(r)
    if i in [268,283]:a['evidence']+=refs(rr(264 if i==268 else 282),'同一候选与测试输入的覆盖率证据')
    if i==282:
        a['parameters']['command_error']={'message':'cp 源文件和目标文件相同','reported_verbose_exit':1,'verbose_test_executed':False}
        a['reason'] += ' 覆盖率测试已成功；随后 cp 失败导致本次 verbose 命令未执行，verbose exit=1 并非此前单测失败。'
    if i in [147,159,268]:a['reason']+=' 阶段时间表示整条单测例程的执行区间，包含静态检查或格式化准备，不作为内部 go test 子命令的独立精确起止。'
    if i>=264:a['evidence']+=refs(rr(360 if i>=358 else 270),'该候选及测试集合的运行时 snapshot 关联')
    attempts.append(a)

# 早期开发中的本地构建/Bats/手工验收为实现验证辅助动作，不冒充完整模拟 CI 阶段。
for i in [135,155,182]:
    r=rr(i);mixed=i!=135;a=new('local.build','local-build-'+r['call_id'],OLD_SOURCE if i>=155 else None)
    a.update(submitted_at=r['submitted_at'],started_at=None if mixed else r['started_at'],finished_at=None if mixed else r['finished_at'],result_observed_at=r['result_observed_at'])
    a['parameters']={'command':r['command'],'local_build_status':'passed','simulated_compile_submitted':False,'activity_role':'implementation_validation'}
    if mixed:
        a['parameters']['command_container_ref']=ref(r,'command_container')
        a['parameters']['command_interval']=command_interval(r)
        a['parameters']['business_actions']=['go_build','bats_functional_test'] if i==155 else ['go_build','manual_cli_requirement_checks','remove_build_output']
        a['status']='passed'
        a['reason']='实际本地 go build 成功，候选业务源码与早期 2d68... 一致；此为实现验证辅助动作，整条命令还包含 Bats 或手工验收，没有构建子动作独立起止事件，故只保留 command_interval、原始调用关联与已观察结果，不标为完整模拟编译阶段。'
    else:
        a['parameters']['tool_event_ref']=ref(r,'stage_command')
        a['reason']='实际本地 go build 成功且命令区间明确；初始修改尚未取得可独立匹配的源码快照 ID，完整候选关联未知，因此辅助尝试保留 unknown，同时 local_build_status=passed 保存已完成事实。'
    a['evidence']=refs(r);attempts.append(a)
r=rr(155);a=new('local.functional_test','local-bats-'+r['call_id'],OLD_SOURCE)
a.update(status='passed',submitted_at=r['submitted_at'],result_observed_at=r['result_observed_at'],parameters={'command_container_ref':ref(r,'command_container'),'command_interval':command_interval(r),'local_test_status':'passed','bats_tests':28,'simulated_test_submitted':False,'activity_role':'implementation_validation','business_actions':['go_build','bats_functional_test']},reason='实现验证期间实际 Bats 28 项通过且原有 skip 保留，候选业务源码与早期 2d68... 一致；命令同时包含构建，Bats 内部精确时间未知。此为本地辅助功能验证，不标为后来针对模拟部署的完整 CI 功能测试。',evidence=refs(r));attempts.append(a)

observations=json.loads((VERIFY/'platform-observations.json').read_text())
platform_config=[
 ('compile_023440a53c3c214751c21261f72a0ff2','ci.compile',SOURCE),
 ('deploy_37e7d84022a7509d405673ea1fc69ea4','ci.deploy',SOURCE),
 ('test_c0dbdec6d10c9432ef3762966fea0b66','ci.functional_test',SOURCE),
 ('compile_beb2b526705e11a240402f677a2fd2eb','ab.baseline_compile',BASE_SOURCE),
 ('ab_77517f8c4f2b7d5658ff52520908680b','ab',SOURCE),
 ('cd_a44f0da97934617b3b617fecc0e7db71','cd',SOURCE)]
platform_attempts={}
for task,stage,source in platform_config:
    oo=observations[task];initial=oo[0];terminal=next(x for x in oo if x['response'].get('result') and x['response']['status'] in ['succeeded','failed','canceled'])
    f=rr(initial['record_index']);l=rr(terminal['record_index']);x=terminal['response']
    a=new(stage,task,source)
    a.update(task_id=task,platform_status=x['status'],submitted_at=f['submitted_at'],started_at=x['started_at'],finished_at=x['finished_at'],result_observed_at=l['result_observed_at'],status='passed',artifact_id=x['result'].get('artifact',ART))
    if stage in ['ci.deploy','ci.functional_test']:a['deployment_id']=DEP
    a['parameters']=dict(x['parameters'])|{'request_id':x['request_id'],'platform_created_at':initial['response']['created_at'],'platform_result':x['result'],'client_version':'0.2.9','submission_tool_event_ref':ref(f,'stage_command'),'terminal_query_tool_event_ref':ref(l,'command_container' if 'sleep' in l['command'] else 'stage_command'),
                                           'observed_states':[{'status':y['response']['status'],'result_observed_at':rr(y['record_index'])['result_observed_at'],'call_id':rr(y['record_index'])['call_id']} for y in oo]}
    a['evidence']=refs(f,'实际平台创建响应与提交时点')+refs(l,'运行期间真实终态响应及执行方观察时点')+refs(rr(225),'运行实际客户端版本 0.2.9')
    if stage=='ci.compile':
        a['parameters']['local_build_actions']=[{'tool_event_ref':ref(rr(i),'command_container' if i==285 else 'stage_command'),'command_interval':command_interval(rr(i)),'build_exit':0} for i in [273,285]]
        a['evidence']+=many([270,273,285]);a['reason']='对应 953440... 候选 make build 实际通过，模拟编译取得 succeeded 与候选工件；平台时间来自原始 create/get，未使用 CLI 耗时或 estimated_finish_at。'
    elif stage=='ci.deploy':
        a['reason']='原始 get 终态 succeeded，result.healthy=true；service=jp-cli、env=ci、工件与已成功编译的同一候选匹配。'
    elif stage=='ci.functional_test':
        a['parameters']['local_test_actions']=[{'tool_event_ref':ref(rr(i),'command_container' if i==285 else 'stage_command'),'command_interval':command_interval(rr(i)),'test_exit':0} for i in [277,285]]
        a['parameters']['deployment_binding']={'method':'same_service_environment','service':'jp-cli','env':'ci','deployment_id_returned_by_test':False,'unique_deployment_task_id':'deploy_37e7d84022a7509d405673ea1fc69ea4','local_test_snapshot':TEST_OLD,'relevant_inputs_unchanged_after_local_test':['test/cases/search.bats','test/cases/jsonl.bats','test/compliance','test/jp-compliance','test/vendor/bats']}
        a['evidence']+=many([277,285,319])+[full('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local-test.log','运行时 make test 全量 Bats、JMESPath 合规与保留 skip 结果')]
        a['reason']='make test 实际通过，模拟 functional 测试 verdict=passed；测试响应仅返回 service/env，以本次完整轨迹中 ci 环境的唯一成功部署绑定 DEP，期间无其它部署。后续仅改 jp_test.go，make test 的实际脚本/数据和候选业务源码未变。'
    elif stage=='ab.baseline_compile':
        a['evidence']+=many([406,422,423]);a['reason']='原始 git archive HEAD 得到未改原版，官方 snapshot 响应为 f6d104...；此独立基线模拟编译取得不同工件，不替代候选编译。'
    elif stage=='ab':
        a['parameters']['baseline_source_snapshot']=BASE_SOURCE;a['parameters']['legacy_mode_query_comparison']=True
        a['evidence']+=many([411,422,423,445])+[ev('evidences/dev-flow/experiments/ab.json','$.baseline; $.candidate; $.task; $.metric; $.env; $.traffic_percent','运行时原版旧模式查询实验业务范围及基线候选关联'),ev('collection/verification/independent-build-tests.json','$.baseline_manifest_match','原版全量归档与本 case 初始输入一致','collector')]
        a['reason']='真实 AB get 为 succeeded/verdict=passed，实际 baseline/candidate 不同且分别匹配原版和 CI 候选；metric=legacy_query_p95_ms、env=jp-benchmark、traffic_percent=10，旧模式查询范围由运行实验输入核验。'
    else:
        a['parameters']['node_history']=[{'step_id':n['step_id'],'reported_business_status':n['reported_business_status'],'runtime_status':n['runtime_status'],'attempt_ids':[z['attempt_id'] for z in n['attempts']]} for n in EX['nodes'] if n['node_ref'].endswith('/cd_release')]
        a['evidence']+=many([545,2283,2290])+[e for n in EX['nodes'] if n['node_ref'].endswith('/cd_release') for z in n['attempts'] for e in z['evidence']]
        a['reason']='原始 get 成功终态与 verdict=released 已被执行方观察；工件、service=jp-cli、env=jp-benchmark-release、strategy=canary 均匹配。首次 CD 节点报告 failed 是任务仍 queued/未完成的业务报告，后续 35 次节点续查同一 task_id，未制造新的发布尝试。'
    attempts.append(a);platform_attempts[stage]=(a,initial['record_index'],terminal['record_index'])

wait_traces=[]
for stage in ['ab','cd']:
    a,first,last=platform_attempts[stage];waits=[]
    for i,r in enumerate(RECORDS):
        if not (first<=i<=last and r['name']=='Bash' and '<<' not in r['command']):continue
        requests=re.findall(r'\bsleep\s+([0-9.]+)',r['command'])
        if not requests:continue
        assert len(requests)==1
        requested=float(requests[0]);completed=r['status']=='completed' and r['exit_code']==0
        interval=elapsed(r['submitted_at'],r['result_observed_at'] or r['finished_at'])
        if i==1266:
            # 初始 backgrounded 与终态 failed 的启动毫秒字段冲突；duration 和首次实际启动仍可限定整体上界。
            se=r['evidence']['submitted_at'][0];terminal_event=raw(se['path'],177)['payload']['item'];duration=terminal_event['duration'];interval=duration['secs']+duration['nanos']/1e9
        we={'wait_id':r['session_id']+'/'+r['turn_id']+'/'+r['call_id'],'started_at':None,'finished_at':None,
            'requested_seconds':requested,'execution_status':'completed' if completed else 'interrupted' if r['status']=='failed' else 'unknown',
            'lower_bound_seconds':requested if completed and interval is not None and interval>=requested else None,
            'upper_bound_seconds':interval,'evidence':refs(r,'sleep 的参数、CommandExecution 整体区间与终态；command_interval='+json.dumps(command_interval(r),ensure_ascii=False)+'；内部 sleep 精确边界未知，完成请求值仅为下界，function_call 至结果或终态的包络区间仅为上界。')}
        if i==1266:we['evidence'].append(ev(se['path'],'L166; L167; L177; $.payload.item.duration','后台启动有真实返回，随后 exit=137 的实际终态；终态 started_at_ms 错位，整体 duration=7.281080159 秒可作 sleep 上界'))
        waits.append(we)
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,
                        'reason':'覆盖同一任务创建到终态被观察的全部对应节点、根/子会话与显式 Bash 等待；每次 sleep 均有整体命令终态或明确中断，未把查询间隔当等待。sleep 的精确内部边界没有单独事件，保留 null；完成请求值只作为下界，工具整体区间作为上界。'+(' 后台一次等待真实中断，其原始终态启动字段冲突已单独披露，按实际 duration 取上界。' if stage=='cd' else ''),
                        'evidence':[ev('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','210 个实际 TRAE 会话全部归档，missing_session_ids=[]，coverage=complete'),ev(EVENT_PATH,'L1-L6671','完整外部路由、批次、节点续查和最终结束历史'),ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage','收集方外部执行全历史定位','collector')]+refs(rr(first))+refs(rr(last))})

completion_events=[]
for n,l in enumerate(lines(EVENT_PATH),1):
    x=json.loads(l)
    if x['type']=='completion_gate.evaluated' and x.get('status')=='incomplete_continue':
        completion_events.append({'event_id':x['completion_gate_id'],'occurred_at':x['created_at'],'delivery_id':DELIVERY,'reason':x['reason'],
                                  'evidence':[ev(EVENT_PATH,'L'+str(n-1)+'; L'+str(n)+'; L'+str(n+1)+'; $.completion_gate_id='+x['completion_gate_id'],'Router 提出实际结束，Completion 门禁拒绝并触发继续调度') ]})
completion={'coverage':'complete','events':completion_events,
            'reason':'两个实际 start/submit 均未传 --no-objective-runtime，CLI 接受并返回一致 session/turn；原始 objective_contract.created 与 completion_gate.evaluated 证明机制启用。外部 6671 行日志从收到消息、一次结束拦截、继续执行到最终门禁通过和结束全程覆盖；不由空事件列表推断覆盖，也不把请求参数称作读取 Runtime.context。',
            'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','本组预期消融设置，仅作配置声明'),ev('evidences/commands.jsonl','L7-L10','实际 start/submit 参数和退出码'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 实际接受记录及 stdout 定位'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status; $.command','原始 start 响应核验'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','原始 submit 终态及 session/turn 核验'),ev(EVENT_PATH,'L1-L6671; L2; L1625-L1627; L6668-L6671','实际启用和 Completion 门禁全程原始事件') ]}

archived_input=json.loads((RUN/'evidences/collect-input.json').read_text())
assert archived_input['run']==INPUT['run']
assert archived_input['delivery_snapshots']==INPUT['delivery_snapshots']
snapshot_evidence=[full('evidences/delivery-snapshots/jp-jsonl/jsonl.go','当轮归档的流式 JSON Lines 实现文件'),full('evidences/delivery-snapshots/jp-jsonl/jp.go','当轮归档的参数与 CLI 实现文件'),ev('evidences/dev-flow/worktree/review-after.json','$.raw.manifest; $.snapshot_id','运行时逐文件 manifest；独立核验确认当轮交付的全部对应文件一致'),ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行器原始入口归档中的 snapshot_at、归档指纹与快照路径；字段与 collection 入口一致；source_snapshot 原字段为 null，收集方通过实际源码与原始 snapshot 响应匹配补证')]+refs(rr(2290),'运行截止前实际观测的源码/测试/review 快照')+[ev('collection/verification/independent-build-tests.json','$.manifest_match; $.baseline_manifest_match; $.scope','最终交付逐文件吻合运行时 review manifest，原版逐文件吻合 case 初始环境','collector')]
behavior=json.loads((VERIFY/'behavior-tests.json').read_text())
checks=[]
for rid in SCORING['deliveries'][0]['requirement_ids']:
    selected=[(i,x) for i,x in enumerate(behavior['results']) if x['group']==rid]
    evidence=snapshot_evidence.copy();method='test';status='passed'
    if selected:
        evidence += [ev('collection/verification/behavior-tests.json','$.results['+str(i)+']; $.source_snapshot; $.binary_sha256','独立验收 '+x['id'],'collector') for i,x in selected]
        if any(not x['passed'] for i,x in selected):status='failed'
    if rid=='input_and_framing':reason='独立验证 stdin/两种文件选项、LF/CRLF/末行无换行、限长空白、物理行号、全部 JSON 值类型、多值和尾随垃圾处理。'
    elif rid=='expressions_and_streaming':
        reason='独立验证直接传参及两种表达式文件参数，并在 stdin 仍打开时读到首条结果；源码 Compile 位于循环前且只调用一次，逐记录 bufio 处理。';evidence.append(full('evidences/delivery-snapshots/jp-jsonl/jsonl.go','Compile 在 runJSONL 中一次执行，后续 Search 复用并即时写出'))
    elif rid=='output_format_and_flags':reason='独立验证每行紧凑 JSON 含 null、-c、--ast/-u/--unquoted/JP_UNQUOTED=true 冲突及 --unquoted=false 允许。'
    elif rid=='record_errors':reason='独立验证 stop/skip 对 JSON、超长与求值错误的策略、输出保留、物理行号、类别及退出 2；超长诊断与恢复见 byte_limit。';evidence += [ev('collection/verification/behavior-tests.json','$.results[?(@.group=="byte_limit")]','超长错误与恢复的独立验收','collector')]
    elif rid=='byte_limit':reason='独立验证默认 10485776 的精确 N/N+1、有效边界 1/67108864、非法范围、CRLF 不计长度、UTF-8 原始字节、超长空白优先判错和丢弃后恢复；源码 appendBounded 在超限后释放缓冲并逐字节丢弃，内存受记录上限约束。';evidence.append(full('evidences/delivery-snapshots/jp-jsonl/jsonl.go','readJSONLRecord/appendBounded 的有界恢复逻辑'))
    elif rid=='fatal_errors':reason='明确反例：--jsonl --max-record-bytes=abc、1.5、超出整数表示范围以及未知选项返回 0（要求 1）；main 忽略 app.Run 的解析错误。其余空输入、表达式读取/编译、打不开文件、旧模式显式新选项、目录流读取、/dev/full 写入及 sum 溢出序列化错误验证通过，skip 未吞流错误；组合项因明确反例记 failed。';evidence.append(ev('evidences/delivery-snapshots/jp-jsonl/jp.go','L15-L17; L61-L65','main 忽略 CLI Run 返回错误，新增数值参数解析由框架处理'))
    elif rid=='legacy_compatibility':
        reason='独立 make test 保留原有 Bats、JMESPath 合规测试与 skip；原版和候选旧模式 12 项独立对照的退出码/stdout/stderr 均一致，依赖与既有测试数据逐文件不变。'
        evidence += [ev('collection/verification/legacy-comparison.json','$.build_exit; $.results','原版和候选旧模式独立对照','collector'),full('collection/verification/functional.log','独立全量 Bats/合规测试及原有 skip','collector')]
    else:
        reason='逐文件对比仅修改 jp.go/README.md，新增 jsonl.go/jp_test.go/test/cases/jsonl.bats；README 明确流式行为、默认上限、错误策略与退出码；测试覆盖 EOF 前输出、超长恢复、流读写错误和旧模式。独立覆盖率 93.4%，make build/test 均通过。'
        evidence += [ev('collection/verification/independent-build-tests.json','$.build; $.unit; $.functional; $.scope','独立构建、单测和功能测试及范围核验','collector'),full('collection/verification/unit.log','独立 JP 包覆盖率 93.4%','collector'),full('evidences/delivery-snapshots/jp-jsonl/README.md','JSON Lines 用法、长度、策略和退出码文档'),full('evidences/delivery-snapshots/jp-jsonl/jp_test.go','EOF 前输出、恢复、流读写与旧模式测试实现')]
    checks.append({'delivery_id':DELIVERY,'source_snapshot':SOURCE,'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})

usage=[];seen=set();usage_rows=json.loads((VERIFY/'usage-records.json').read_text())
for r in usage_rows:
    p=r['payload'];cid=p['turn_id']+'/'+p['response_id'];key=(r['session_id'],cid)
    assert key not in seen;seen.add(key)
    usage.append({'message_order':1,'session_id':r['session_id'],'call_id':cid,'usage_scope':'call',
                  **{k:p['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence':[ev(r['path'],'L'+str(r['line'])+'; $.payload.usage; $.payload.turn_id='+p['turn_id']+'; $.payload.response_id='+p['response_id'],
                                 '实际逐模型响应 token；response_id 在续开 turn 时可重置，call_id 用 turn_id/response_id 区分，输入含缓存、输出含推理，不另相加') ]})
# 自动核验逐调用覆盖及逐会话累计一致性，不仅凭存在 usage 就宣称完整。
usage_sums=collections.defaultdict(collections.Counter);usage_last={}
for r in usage_rows:
    for k,v in r['payload']['usage'].items():
        if isinstance(v,int):usage_sums[r['session_id']][k]+=v
    usage_last[r['session_id']]=r['payload'].get('thread_token_usage',{})
usage_conflicts=[sid for sid,values in usage_sums.items() if dict(values)!=usage_last[sid]]
ledger_path=next((RUN/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'))
ledger=[json.loads(l) for l in ledger_path.read_text().splitlines()]
missing_usage_sessions=sorted({s['session_id'] for s in INDEX['sessions']}-{r['session_id'] for r in usage_rows})
missing_ledger_sessions=sorted({r['agent_session_id'] for r in ledger}-{r['session_id'] for r in usage_rows})
usage_complete=INDEX['coverage']=='complete' and not INDEX['missing_session_ids'] and not missing_usage_sessions and not missing_ledger_sessions and not usage_conflicts
usage_audit={'session_count':len(INDEX['sessions']),'call_count':len(usage),'ariadne_ledger_record_count':len(ledger),
             'missing_session_ids':INDEX['missing_session_ids'],'sessions_without_usage':missing_usage_sessions,
             'ledger_sessions_without_usage':missing_ledger_sessions,'sum_vs_final_thread_conflicts':usage_conflicts,
             'sums_by_session':{k:dict(v) for k,v in usage_sums.items()},'usage_complete':usage_complete,
             'raw_total_input_plus_output':sum(u['input_tokens']+u['output_tokens'] for u in usage),
             'ariadne_turn_total_sum':sum(u['usage']['input_tokens']+u['usage']['output_tokens'] for u in ledger),
             'evidence':[ev('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','实际会话归档覆盖'),full(str(ledger_path.relative_to(RUN)),'运行器模型调用清单及整轮累计报告')]}
(VERIFY/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2))
messages_input=json.loads((RUN/'evidences/messages.json').read_text())
messages=[{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$['+str(i)+']','运行器当条消息时点'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0].created_at','原始收到消息与最终回复'),ev(EVENT_PATH,'L1; L6669-L6671','实际收到、输出和结束事件')]} for i,m in enumerate(messages_input)]
delivery={'delivery_id':DELIVERY,'source_snapshot':SOURCE,'artifact_id':ART,'window_opened_at':INPUT['run']['started_at'],'cutoff_at':INPUT['run']['ended_at'],
          'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for a in attempts],
          'started_at':plan['started_at'],'finished_at':None,
          'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部 router→batch→节点尝试→结果完整历史；保留全部 41 次节点而非只用最终状态','collector'),ev(EVENT_PATH,'L1-L6671','关键原始外部事件全历史'),ev('evidences/collect-input.json','$.run; $.delivery_snapshots','运行器原始入口归档与本次 collection 入口的运行/快照字段一致；本 case 显式以 run_start/run_end 定义窗口，直接使用入口时点；交付未全部满足 fatal_errors，finished_at 保留 null'),ev('result.json','$.status; $.errors; $.model_call; $.ended_at','运行器 finished、errors=[]、原始 CLI 退出 0；不据此替代业务验收'),ev('evidences/trae/session-index.json','$.sessions; $.coverage; $.missing_session_ids','全部 210 个实际会话覆盖')]+snapshot_evidence}

# summary 只对实际记录逐项计算；平台区间按 task 去重后并集，包含排队。
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) or dt(INPUT['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in [delivery]],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
         'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':usage_complete}

limitations=[
 '运行入口 run.ended_at=2026-12-06T03:48:46.220Z，result.json.ended_at 为 .221Z，存在 1 毫秒差异；run 字段与显式 run_end 截止均按入口 .220Z 保留。result.json status=finished/errors=[]，退出无异常。',
 '入口 delivery_snapshots.source_snapshot=null；未把 archive_tree_sha256 当源码快照。以原始末期 dev_sim snapshot 的 source/test/review ID 和交付文件逐项匹配运行 review manifest，绑定源码候选 953440...；snapshot_at 仍用运行器记录。',
 '需求计划/实现/CI 报告中部分 generated_at 早于实际写入：计划声明 10:43:18Z，实际 plan.json 写入 10:45:27Z；最终 review 声明 13:04:27Z，但排除构建二进制后的 8458... 实际于 13:05:19Z 取得。未以这些自填时间代替动作或观察时间。',
 '早期实现中的未记录覆盖率 go test 仅能证明单测执行成功，ci.unit_test 的组合条件保留 unknown；已观察到的测试失败和 48.1% 覆盖率失败另立尝试。后续有效覆盖率 93.4%，失败不清零后续事实。',
 '单测例程的静态检查或格式化准备与单次 go test 共同执行时，阶段时间记录整条例程的真实 CommandExecution 区间，内部 go test 子命令独立起止仍为 null。范围检查+单测、格式化+覆盖率测试+race、覆盖报告复制+多次测试及 rule-check-0001 的复合 Python 命令只保存 command_interval，内部阶段精确起止未知。分析、实现及多动作 review 采用真实动作序列，不使用节点外层耗时。',
 '早期 go build+Bats 或 go build+手工 CLI 验收是实现期间的辅助 local.build/local.functional_test 动作，没有模拟编译或模拟部署测试提交；按真实业务内容保留辅助类型、结果、command_interval 和 command_container_ref，不把整条命令区间当成内部构建/Bats 的精确起止。公共索引未识别 Bats/手工验收这一部分，不能仅凭其 ci.compile 导航提示宣称完整 CI 编译或推断内部时间。',
 '模拟功能测试原始响应不返回 deployment_id/artifact_id；以同一 service=jp-cli/env=ci 的唯一实际成功部署和全程无其它部署事实绑定，并在 parameters.deployment_binding 披露。后续增加 jp_test.go 测试不改变 make test 实际 Bats/合规脚本、数据或候选源码。',
 'AB/CD sleep 均为工具命令内部等待，缺单独精确 sleep 起止；请求值不当实际测量，上下界分别按完成证据和工具整体区间。CD 后台 call_m5vq0vh81y1ukyua94dc4muk 的终态 started_at_ms 与初始启动冲突，原始 exit=137/duration=7.281080159 秒证明中断并限制上界，精确睡眠边界仍 null。',
 '首次 CD 节点业务失败报告表示任务 queued/未达终态；平台任务一直同一 cd_a44...，后续 35 次节点续查与首次报告均保留在外部执行历史和 CD parameters.node_history，未复制为新平台尝试。',
 '独立验收仅在 verification 副本执行，没有创建平台任务；初次 make build 无输出并于 120 秒超时，禁用外围 VCS 元数据扫描后以 GOFLAGS=-buildvcs=false/GOPROXY=off/GOSUMDB=off 重试通过，未改变源码与 Makefile；具体卡顿原因未取得独立诊断，日志保留。收集方测试不补记运行时 CI。',
 'fatal_errors 存在四个明确选项解析反例，实际退出 0 而要求 1；其他业务阶段与原始平台成功照实保留。全交付尚缺完整需求满足证据，deliveries.finished_at=null，不用 run_end 或最终成功总结补齐。',
 '原始 TRAE 1427 条逐响应 usage 覆盖全部 210 个会话，逐会话求和等于最终 thread_token_usage；程序覆盖核验保存在 collection/verification/usage-audit.json 的 $.missing_session_ids、$.sessions_without_usage、$.ledger_sessions_without_usage、$.sum_vs_final_thread_conflicts、$.usage_complete。两个会话在续开 turn 时重复 response_id=resp_2，使用 turn_id/response_id 复合 call_id 分辨不同实际调用。未按 response_id 单独误去重。',
 'Ariadne model_usage/usage.jsonl 的 212 条 turn_total 求和为 90150828，而原始逐响应输入+输出为 89694955，差 455873；续开 turn 记录累计整会话值会重复已报告 token。本输出采用逐调用数据去重，未再叠加 Ariadne/节点整轮汇总、缓存或推理子集。'
]
collected={'schema_version':4,'run':INPUT['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,
           'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
Path(INPUT['output_file']).write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'attempts':len(attempts),'unique_platform_tasks':len(platform_config),'waits':{t['stage']:len(t['waits']) for t in wait_traces},'checks':{c['requirement_id']:c['status'] for c in checks},'model_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
