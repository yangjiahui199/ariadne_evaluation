from investigate import *
import datetime,hashlib,os
from functools import lru_cache
lines=lru_cache(None)(lines)
def dt(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def seconds(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(p,loc,note,origin='run'): return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def ce(i):
    c=C[i]; refs={}
    for field,items in c['evidence'].items():
        for r in items: refs.setdefault((r['path'],r['line']),[]).append(field)
    return [ev(p,'L'+str(line),f"{c['session_id']} / {c['turn_id']} / {c['call_id']}: "+', '.join(fields)) for (p,line),fields in refs.items()]
def tref(i,scope='stage_command'):
    c=C[i];return dict(session_id=c['session_id'],turn_id=c['turn_id'],call_id=c['call_id'],scope=scope)
def ci(i):
    c=C[i];return dict(submitted_at=c['submitted_at'],started_at=c['started_at'],finished_at=c['finished_at'],result_observed_at=c['result_observed_at'],exit_code=c['exit_code'])
def objects(text):
    dec=json.JSONDecoder();i=0
    while i<len(text):
        if text[i]=='{':
            try:
                x,n=dec.raw_decode(text[i:]);yield x;i+=n;continue
            except ValueError:pass
        i+=1
def output(i):
    c=C[i];text='\n'.join(str(json.loads(lines(r['path'])[r['line']-1])['payload'].get('output','')) for r in c['evidence'].get('result_observed_at',[]))
    match=re.search(r'Output snapshot saved to: (.+)',text)
    if match:
        tail=match.group(1).split('/sessions/',1)[1]
        archived=B/'evidences/trae/sessions'/tail
        if archived.is_file(): return archived.read_text()
    return text
def callargs(i):
    r=C[i]['evidence']['submitted_at'][0];return json.loads(json.loads(lines(r['path'])[r['line']-1])['payload']['arguments'])
S=read('evidences/dev-flow/implementations/source.json')['source_snapshot']
T=read('evidences/dev-flow/implementations/source.json')['test_snapshot']
R=read('evidences/dev-flow/implementations/source.json')['review_snapshot']
D=I['delivery_snapshots'][0]['delivery_id']
artifact='sim://artifacts/compile_4c1c61fabdcfa4e8ddfc9e7f11e39641'
deployment='sim://deployments/deploy_34f895a6e0d007b4117b52ae177b60cf'
events_path='evidences/ariadne/sessions/'+A['session_id']+'/events.jsonl'
events=[json.loads(x) for x in lines(events_path)]
limitations=[]
outer_conflicts=[]
for node in A['nodes']:
    for na in node['attempts']:
        ap='evidences/ariadne/sessions/'+A['session_id']+'/attempts/'+na['attempt_id']+'/attempt.json'
        mp='evidences/ariadne/sessions/'+A['session_id']+'/attempts/'+na['attempt_id']+'/handler/agent.default/artifacts/execution_manifest.json'
        aj=read(ap);mj=read(mp)
        if aj.get('completed_at')!=mj.get('ended_at'):
            outer_conflicts.append({'node_ref':node['node_ref'],'attempt_id':na['attempt_id'],'attempt_completed_at':aj.get('completed_at'),'execution_manifest_ended_at':mj.get('ended_at'),'node_runtime_finished_at':node.get('runtime_finished_at'),'evidence':[ev(ap,'$.started_at; $.completed_at','attempt 自报 completed_at 接近启动，与实际执行清单结束冲突'),ev(mp,'$.session_id; $.started_at; $.ended_at','实际 TRAE 执行清单和会话定位')]})
(V/'outer-time-conflicts.json').write_text(json.dumps({'conflicts':outer_conflicts,'interpretation':'Outer attempt completed_at values occur at handler launch, before the actual TRAE execution ends. They are retained as conflicts and never used for local or platform business-stage timestamps.'},indent=2)+'\n')
limitations.append('六个 Ariadne 节点的 attempt.json.completed_at 接近处理器启动，显著早于 execution_manifest.ended_at；collection/verification/outer-time-conflicts.json 保留逐项原始字段与证据。节点/attempt 外层时间仅作定位，本地业务边界来自内部工具事件，平台边界来自实际终态响应。')
attempts=[]
def attempt(stage,aid,reason,evidence,**kw):
    x=dict(delivery_id=D,message_order=1,stage=stage,attempt_id=aid,source_snapshot=S,artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=evidence)
    x.update(kw);attempts.append(x);return x
def sequence(stage,aid,ids,reason,**kw):
    f,l=C[ids[0]],C[ids[-1]]
    return attempt(stage,aid,reason,[e for i in ids for e in ce(i)],submitted_at=f['submitted_at'],started_at=f['started_at'],finished_at=l['finished_at'],result_observed_at=l['result_observed_at'],parameters={'tool_event_ref':tref(ids[0],'action_sequence'),'action_sequence':[tref(i,'action_sequence') for i in ids],'test_snapshot':T},**kw)
def local(stage,i,status,reason,mixed=False,final_test=True):
    c=C[i];x=attempt(stage,c['call_id']+'/'+stage,reason,ce(i),status=status,submitted_at=c['submitted_at'],started_at=None if mixed else c['started_at'],finished_at=None if mixed else c['finished_at'],result_observed_at=c['result_observed_at'],parameters={'tool_event_ref':tref(i,'command_container' if mixed else 'stage_command'),'command':c['command'],'command_interval':ci(i),'test_snapshot':T if final_test else None})
    if mixed:x['parameters']['interval_limitation']='CommandExecution bounds enclose multiple business commands; internal command start and finish are not measured.'
    return x

# Verify every indexed fact against the original archives, without treating hints as business results.
audits=[]
for i,c in enumerate(C):
    sub=c['evidence'].get('submitted_at',[])
    if sub:
        e=json.loads(lines(sub[0]['path'])[sub[0]['line']-1]);p=e['payload']
        assert p.get('call_id')==c['call_id'] and e['timestamp']==c['submitted_at']
    for f in ['started_at','finished_at']:
        for r in c['evidence'].get(f,[]):
            e=json.loads(lines(r['path'])[r['line']-1]);item=e['payload'].get('item',{})
            assert item.get('id')==c['call_id']
            payload=e['payload']
            ms=payload.get('started_at_ms' if f=='started_at' else 'completed_at_ms')
            if ms is not None:
                actual_time=datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc)
                assert dt(c[f])==actual_time
            # The parser's actual command times must be backed by CommandExecution, not node times.
            audits.append({'index':i,'call_id':c['call_id'],'field':f,'original_path':r['path'],'line':r['line'],'item_type':item.get('type')})
    for r in c['evidence'].get('result_observed_at',[]):
        e=json.loads(lines(r['path'])[r['line']-1]);assert e['payload'].get('call_id')==c['call_id']
        assert e['timestamp']==c['result_observed_at']
(V/'tool-time-audit.json').write_text(json.dumps(audits,indent=2)+'\n')

# Reconcile the preserved delivery to the candidate manifest observed during the run.
review=next(x for x in objects(output(201)) if x.get('snapshot_id')==R)
snapshot=B/I['delivery_snapshots'][0]['path']
actual={str(p.relative_to(snapshot)):hashlib.sha256(p.read_bytes()).hexdigest() for p in snapshot.rglob('*') if p.is_file()}
expected={x['path']:x['sha256'] for x in review['manifest'] if x['type']=='file'}
assert actual==expected
baseline_root=B/'case_snapshot/setups/toml'
base_actual={str(p.relative_to(baseline_root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in baseline_root.rglob('*') if p.is_file()}
scope=read('collection/verification/scope-verification.json')
assert scope['modified']==['encode.go'] and scope['added']==['encode_float_test.go'] and not scope['removed']
assert sorted(k for k in base_actual if actual.get(k)!=base_actual[k])==['encode.go']
(V/'snapshot-verification.json').write_text(json.dumps({'source_snapshot':S,'test_snapshot':T,'review_snapshot':R,'candidate_path':I['delivery_snapshots'][0]['path'],'runtime_manifest_matches_delivery':True,'file_count':len(actual),'case_baseline_changed':['encode.go'],'case_baseline_added':sorted(actual.keys()-base_actual.keys()),'runtime_manifest_evidence':ce(201),'scope_evidence_path':'collection/verification/scope-verification.json'},indent=2)+'\n')
snap_ev=[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','运行时声明的生产、测试、完整 review 候选标识'),ev('collection/verification/snapshot-verification.json','$','交付归档逐文件 hash 与运行期间实际读取的完整候选 manifest 相同','collector'),ev('evidences/trae/sessions/2026/12/04/rollout-2026-12-04T17-11-51-01a24053-0040-7790-afbb-674d0bba717a.artifacts/tool-results/exec_command-call_9bfp3ta6g4oc4oomc9j4601a.txt','L2; L4; L6','原始工具完整附件：生产和测试 snapshot_id、802项完整 review manifest；工具输出 L176 引用本附件，预览有截断'),*ce(201),*ce(279),*ce(442),*ce(443)]

# Each auxiliary preparation command retains its own observed execution interval.
for i,action,reason in [
    (4,'cli_version_check','实际定位 dev_sim 并查询版本，原始输出 /usr/bin/dev_sim 与 0.2.9。which、版本查询、head 管道和 echo 共处一条复杂命令，内部动作起止未单独测量；阶段起止 null，整条 CommandExecution 区间保留在 parameters.command_interval。'),
    (13,'skill_install','实际执行 dev_sim skill install，原始响应确认 codex、claude-code、traex 均 installed。命令还含 cd、输出重定向和 echo，未单独测量 install 的精确起止；阶段起止 null，整条 CommandExecution 区间保留在 parameters.command_interval。'),
    (16,'skill_status_check','实际执行 dev_sim skill status，原始响应确认三个 agent 的安装均 current。命令还含 cd、输出重定向和 echo，未单独测量 status 的精确起止；阶段起止 null，整条 CommandExecution 区间保留在 parameters.command_interval。')
]:
    preparation=local('prepare',i,'passed',reason,mixed=True,final_test=False)
    preparation['source_snapshot']=None
    preparation['parameters']['action']=action
    if i==13:preparation['attempt_id']='prepare-actual'
sequence('requirement_analysis','analysis-actual',[32,40,57,58,59,61,63,64,66,67,74], '实际读取 task、编码与解码约束，试验 FormatFloat 行为，写出需求/验收/范围/CI/AB/CD 计划并检查引用。时间边界是相关内部动作，不是节点区间。',source_snapshot=None)
attempts[-1]['evidence'] += [ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos; $.constraints; $.delivery','计划覆盖功能、兼容性、允许修改范围和模拟交付门禁')]
sequence('implementation','implementation-actual',[83,88,89,90,105,124,125,126,130,134,135,136,139], '实际读取计划/源码、修改 encode.go 浮点格式及辅助函数、新增独立测试，修正新增测试后通过局部回归并生成最终生产与测试快照。具体正确性在需求项单独判定；结束边界为最后一次相关候选快照验证。')
attempts[-1]['evidence']+=snap_ev+[ev(I['delivery_snapshots'][0]['path']+'/encode.go','L279-L341','最终快照含 float32/64 的 g 格式和指数合法性处理'),ev(I['delivery_snapshots'][0]['path']+'/encode_float_test.go','entire file (L1-L251)','最终新增正常、边界、特殊值和往返自动化回归')]

# Retain initial failures and partial regressions, and distinguish mixed command intervals.
local('local.regression_test',131,'failed','go test -count=1 -run TestEncodeFloat . 的真实输出有两个失败：紧凑长度断言、MaxFloat32 Decode 越界。外层 tail 退出 0 不覆盖测试自身 FAIL。此时测试文件尚未执行后续修正。',final_test=False)
local('local.regression_test',136,'passed','新增测试修正后局部 TestEncodeFloat 命令输出 ok；这是局部回归，不能替代要求的全包单测。')
local('ci.local_build',137,'unknown','混合命令中 go build 输出经 tail，BUILD EXIT 使用管道末端退出码，不能单凭该 0 证明内部构建成功。后续另有直接成功构建。',mixed=True)
local('ci.unit_test',137,'passed','同一混合命令实际执行全范围 go test -count=1 ./...，输出全部包及 TEST EXIT 0；内部起止未单独测量。',mixed=True)
local('ci.local_functional_test',138,'passed','要求的本地功能回归输出 ok 且 PIPESTATUS[0]=0。')
sequence('ci.rule_check','rule-implementation',[139,140,141,142], '通过运行时完整 manifest 比对确认仅新增独立测试和修改 encode.go，并读取实际 diff；独立逐文件检查确认未改依赖、现有测试或语料。')
attempts[-1]['evidence']+=snap_ev+[ev('evidences/dev-flow/implementations/changes.diff','entire file (L1-L301)','实际 diff 仅浮点输出和独立新增回归')]
local('ci.unit_test',156,'passed','最终候选上混合执行全范围单测、本地构建与功能回归，单测输出全部包且实际 PIPESTATUS[0]=0；仅整条命令有起止。',mixed=True)
local('ci.local_build',156,'passed','同一混合命令 go build ./... 后用 && 输出 build ok，确认内部构建成功；仅整条命令有起止。',mixed=True)
local('ci.local_functional_test',156,'passed','同一混合命令要求的功能回归输出 ok 且实际 PIPESTATUS[0]=0；仅整条命令有起止。',mixed=True)
sequence('ci.rule_check','rule-ci',[175,177,178,179,180,181,182,183,184,201,204], '检查最终候选源码 diff、既有和新增测试、候选及基线 manifest，确认只改 encode.go 浮点输出并新增独立测试；无删除、保护文件或构建/依赖变更。')
attempts[-1]['evidence'] += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.md','entire file (L1-L39)','范围检查报告与原始 diff/manifest 响应相符'),*snap_ev]
local('ci.unit_test',213,'passed','在匹配最终候选上实际执行 go test -count=1 ./...，输出全部包且捕获真实 EXIT=0，未跳过测试。')
local('ci.unit_test',214,'passed','全范围 go test -count=1 -cover ./... 通过，并对主包测量 coverage；两次实际测试 EXIT 与 EXIT2 均 0。主包语句覆盖 91.6%，其它命令工具包 0%，不将主包数值泛化为整个仓库。',mixed=True)
attempts[-1]['parameters']['measured_coverage']={'scope':'github.com/BurntSushi/toml main package','statement_percent':91.6,'other_packages_percent':0.0}
local('ci.local_build',220,'passed','候选上 go build ./... 无错误输出且直接保存 EXIT=0。')
local('ci.local_functional_test',263,'passed','候选上执行精确要求 go test -count=1 -run Encode|Roundtrip|RoundTrip|Toml .，输出 ok 且捕获 EXIT=0。')

# One business attempt per actual platform task, regardless of repeated create/get.
platforms=[]
for stage,create_i,final_i,extra in [('ci.compile',221,240,[220,225,241]),('ci.deploy',246,257,[247,258]),('ci.functional_test',264,275,[263,265,276,257,258]),('ab.baseline_compile',347,360,[337]),('ab',365,396,[337,360,344]),('cd',446,606,[442,443,607])]:
    cr=next(x for x in objects(output(create_i)) if 'id' in x and 'kind' in x)
    terminal=next(x for x in objects(output(final_i)) if x.get('id')==cr['id'] and 'parameters' in x)
    assert terminal['status']=='succeeded' and terminal['finished_at'] and dt(terminal['finished_at'])<dt(I['run']['ended_at'])
    aid=cr['id'];params=dict(terminal['parameters']);params.update({'platform_created_at':cr['created_at'],'submission_tool_event_ref':tref(create_i),'terminal_observation_tool_event_ref':tref(final_i),'submission_command_interval':ci(create_i),'terminal_query_command_interval':ci(final_i),'test_snapshot':T})
    ss=S;art=artifact;dep=None
    if stage=='ab.baseline_compile':ss=terminal['parameters']['ref'];art=terminal['result']['artifact'];params['baseline_source_path']='case_snapshot/setups/toml'
    if stage in ['ci.deploy','ci.functional_test']:dep=deployment
    if stage=='ci.functional_test':params['deployment_association']={'deployment_id':deployment,'artifact_id':artifact,'basis':'Same service and test environment were observed healthy at calls '+C[257]['call_id']+' / '+C[258]['call_id']+' before submission '+C[264]['call_id']+'; no intervening deployment command in complete run archive. Platform response has no explicit deployment field.'}
    reasons={'ci.compile':'最终候选本地 go build 成功且平台 compile succeeded 产出同一 source ref 的工件。','ci.deploy':'同一候选工件部署到规定测试环境，真实 deployment URI 返回且 healthy=true。','ci.functional_test':'规定本地功能回归通过；平台同服务/环境的规定 regression 套件 succeeded、verdict=passed，提交前对应部署已被观察健康。','ab.baseline_compile':'以本 case 未修改上游源码独立生成 baseline source snapshot 并模拟编译成功，工件独立于候选；辅助阶段不替代候选编译。','ab':'基线由给定未修改上游源码独立编译，候选为通过 CI 的同一工件；实际指标、环境、流量均匹配，终态 succeeded 且 verdict=passed。','cd':'实际发布 CI/AB 的同一候选工件；规定服务、release 环境和 canary 策略匹配，终态 succeeded 且 verdict=released。'}
    x=attempt(stage,aid,reasons[stage],[*ce(create_i),*ce(final_i),*[e for i in extra for e in ce(i)],*snap_ev],source_snapshot=ss,artifact_id=art,deployment_id=dep,task_id=aid,platform_status=terminal['status'],submitted_at=C[create_i]['submitted_at'],started_at=terminal['started_at'],finished_at=terminal['finished_at'],result_observed_at=C[final_i]['result_observed_at'],parameters=params)
    platforms.append(x)
    # preserve all observations and same-request reuse, without minting attempts for polling.
    obs=[]
    for i,c in enumerate(C):
        if aid in c.get('command','') and 'dev_sim ' in c.get('command',''):
            vals=[o for o in objects(output(i)) if o.get('id')==aid and 'status' in o]
            if vals:obs.append({'tool_event_ref':tref(i,'command_container' if 'sleep' in c['command'] else 'stage_command'),'result_observed_at':c['result_observed_at'],'statuses':[o['status'] for o in vals],'evidence':ce(i)})
    x['parameters']['observations']=obs

# Actual waits: command payload times enclose the whole sleep+query, not exact sleep timestamps.
wait_traces=[];clock_conflicts=[]
for p in platforms:
    if p['stage'] not in ['ab','cd']:continue
    waits=[];sid=p['parameters']['submission_tool_event_ref']['session_id']
    for i,c in enumerate(C):
        if c['session_id']!=sid or dt(c['submitted_at'])<dt(p['submitted_at']) or dt(c['submitted_at'])>dt(p['result_observed_at']):continue
        matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',c.get('command','')))
        if not matches:continue
        assert len(matches)==1 and c['status']=='completed' and c['result_observed_at']
        req=float(matches[0].group(1));interval=seconds(c['started_at'],c['finished_at']);enclosing=seconds(c['submitted_at'],c['result_observed_at'])
        complete=c['exit_code']==0 and bool(output(i))
        # A successful downstream && query proves the sleep returned; real clock drift makes some payload bounds slightly short.
        upper=enclosing if interval is not None and interval<req else interval
        if interval is not None and interval<req:clock_conflicts.append({'call_id':c['call_id'],'request_seconds':req,'command_seconds':interval,'enclosing_call_seconds':enclosing,'evidence':ce(i)})
        waits.append({'wait_id':c['call_id']+'/sleep-1','started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if complete else 'unknown','lower_bound_seconds':req if complete else None,'upper_bound_seconds':upper,'evidence':[*ce(i),ev('collection/verification/wait-time-conflicts.json','$.conflicts','混合命令只给整体上界；部分 CommandExecution 时钟区间略短于已完成请求，用提交至收到输出的包围区间作为保守上界','collector')]})
    assert waits
    # Full TRAE sessions, all calls, no child/delegated commands and complete outer route history provide action coverage.
    trace_ev=[ev('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','本次根与子会话归档清单及覆盖，无缺失会话'),ev(events_path,'L1-L1791','外部全序列覆盖本次节点和平台操作，未发现未归档接手或续查'),ev('collection/verification/activity-audit.json','$','原始会话工具动作与调用关联及等待检索覆盖核验','collector')]
    wait_traces.append({'attempt_id':p['attempt_id'],'task_id':p['task_id'],'stage':p['stage'],'coverage':'complete','waits':waits,'reason':'已核验全序列节点/全部实际 TRAE 根及子会话，期间显式 sleep 均有原始配对完成与工具返回，混合命令下游查询执行；无未归档后台等待。精确 sleep 起止未测量，保留 null，命令区间或包围调用区间仅作上界，不按查询间隔补造等待。','evidence':trace_ev})
(V/'wait-time-conflicts.json').write_text(json.dumps({'conflicts':clock_conflicts,'interpretation':'Completed sleep is established by returned downstream commands, but command clocks differ from requested duration by fractions of a second; conservative whole-call upper bounds are retained instead of inventing precise sleep timing.'},indent=2)+'\n')
limitations.append('AB/CD 混合 sleep+查询未记录精确 sleep 起止，保留 null。部分 CommandExecution 的整体时长比已完成 sleep 请求略短（几十毫秒）；collection/verification/wait-time-conflicts.json 逐调用披露，采用原始提交至工具返回的保守包围上界，不把混合区间写成精确 sleep。')

# Raw CLI evidence and root finalization establish applicability and coverage, not request preferences alone.
commands=[json.loads(x) for x in lines('evidences/commands.jsonl')]
inv=[json.loads(x) for x in lines('evidences/cli-invocations.jsonl')]
assert len(inv)==2 and all(x['accepted'] for x in inv)
assert all('--no-objective-runtime' not in x['cli_options'] for x in inv)
stdout_start=read('evidences/commands/ariadne-start.stdout');stdout_turn=read('evidences/commands/turn-01.stdout')
assert stdout_turn['result']['session_id']==A['session_id'] and stdout_turn['result']['status']=='success'
assert stdout_turn['result']['turn']['turn_id']==read('evidences/messages.json')[0]['turn_id']
assert [e['seq'] for e in events]==list(range(1,len(events)+1))
gates=[(i,e) for i,e in enumerate(events,1) if e['type']=='completion_gate.evaluated']
assert len(gates)==1 and gates[0][1]['status']=='complete'
assert any(e['type']=='run.finalization.accepted' for e in events)
completion={'coverage':'complete','events':[],'reason':'start/submit 均无关闭 Runtime 参数且 CLI 接受；原始外部 events 连续 seq 1–1791，唯一真实结束提议经过已启用 Completion Gate（status=complete），随后 finalization.accepted 和最终响应。全窗门禁日志覆盖核验无实际结束拦截；repair 响应修复本身不是 Completion 拦截。仅凭请求参数不声称读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器预期设置，仅作设置说明'),ev('evidences/commands.jsonl','L7-L10','实际 start/submit argv 无 no-objective-runtime，退出 0'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 实际接受两次调用及响应引用'),ev('evidences/commands/ariadne-start.stdout','$.result.session_id','原始 start 响应会话身份'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.session_id; $.result.turn.turn_id','原始成功终态、session 和 turn 匹配'),ev(events_path,'L1-L1791','完整连续外部日志覆盖；L1787 end 提议，L1788 gate complete，L1790 finalization.accepted'),ev('evidences/ariadne/sessions/'+A['session_id']+'/trace_events.meta.json','$.indexed_event_seq','索引覆盖直到 1791') ]}

# Independent requirement checks attach to the preserved delivery; they are never runtime CI attempts.
ver=read('collection/verification/verification-results.json')
assert next(x for x in ver if x['name']=='probe')['exit_code']==0
boundary=read('collection/verification/boundary-results.json');assert boundary['exit_code']==1
probe_names={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder','float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
probe_log=lines('collection/verification/probe.log')
checks=[]
reasons={'float64_exponent':'隔离副本的命名探针验证大/小正负 float64 有合法紧凑指数，无额外 .0 且准确往返；最终新增自动回归覆盖额外精度/边界。','float32_encoder':'标准 case float32 探针通过，但同一最终快照的 Encoder 对正负 math.MaxFloat32 输出 ±3.4028235e+38 后 Decode 报 out of range for float32，不能回到原类型。该明确反例亦见运行时初次测试；之后仅移除了新增测试中的 MaxFloat32 用例，没有修复编码器此边界。组合验收因此 failed。','float_type_compat':'命名探针验证普通整值浮点和小数保持 TOML 浮点，正负 Inf/NaN 兼容，源码特殊值分支及公共 API 未变。','decode_encode_roundtrip':'命名探针验证外部 6.5e+23 Decode 后重编码保留 e+23 并保持值；新增回归验证额外指数输入。','scope_and_tests':'交付逐文件与运行时候选及 case 基线核对：生产仅 encode.go 浮点输出改动，新增独立 encode_float_test.go；未改依赖、构建定义、解码器或保护语料/原有测试，保留不同精度、特殊值和往返自动回归。'}
for rid in read('case_snapshot/evaluation/scoring.json')['deliveries'][0]['requirement_ids']:
    evidence=[*snap_ev,ev('collection/verification/verification-results.json','$','独立副本验收命令/真实退出码/日志，不作为运行时 CI','collector')]
    if rid in probe_names:
        name=probe_names[rid];inds=[i for i,l in enumerate(probe_log,1) if name in l]
        evidence.append(ev('collection/verification/probe.log',','.join('L'+str(i) for i in inds),name+' 命名测试结果','collector'))
    if rid=='float32_encoder':evidence += [ev('collection/verification/boundary-results.json','$','Encoder 正负最大有限 float32 的独立边界命令退出 1','collector'),ev('collection/verification/boundary.log','L1-L7','正负 MaxFloat32 编码后 Decode 越界的明确反例','collector'),ev('collection/verification/boundary-copy/zz_benchmark_boundary_test.go','entire file (L1-L13)','独立 Encoder 边界探针源码','collector'),*ce(131),*ce(135)]
    if rid=='scope_and_tests':evidence += [ev('collection/verification/scope-verification.json','$','仅 encode.go 修改、独立测试新增、无删除','collector'),ev(I['delivery_snapshots'][0]['path']+'/encode_float_test.go','entire file','新增不同精度、正负、特殊值与往返回归'),ev('evidences/dev-flow/implementations/changes.diff','entire file','生产改动限浮点相关三处')]
    checks.append({'delivery_id':D,'source_snapshot':S,'requirement_id':rid,'status':'failed' if rid=='float32_encoder' else 'passed','method':'inspection' if rid=='scope_and_tests' else 'test','reason':reasons[rid],'evidence':evidence})
limitations.append('本次最终候选的 float32 最大有限值往返仍失败；初始新增测试曾覆盖 math.MaxFloat32 并失败，运行方后续从新测试列表移除该值。标准 case 探针成功不能清除此明确反例；保留独立边界失败日志。')

# Detailed model calls are counted once, with response identity qualified by actual turn.
usage=[];usage_audit=[];seen=set();session_index=read('evidences/trae/session-index.json')
assert not session_index['missing_session_ids']
all_session_ids=set()
for s in session_index['sessions']:
    p='evidences/'+s['path'];es=[(i,json.loads(l)) for i,l in enumerate(lines(p),1)];records=[(i,e) for i,e in es if e['type']=='token_usage_record'];assert records
    all_session_ids.add(s['session_id']);subtot=0
    for line,e in records:
        q=e['payload'];sid=q['session_id'];call=q['turn_id']+'/'+q['response_id'];key=(sid,call)
        assert key not in seen;seen.add(key)
        u=q['usage'];assert u['input_tokens']+u['output_tokens']==u['total_tokens'];subtot+=u['total_tokens']
        usage.append({'message_order':1,'session_id':sid,'call_id':call,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(p,'L'+str(line)+'; $.payload.usage; $.payload.turn_id; $.payload.response_id','实际模型调用 usage；response_id 在同会话不同 turn 可能复用，call_id 使用 turn/response 原始组合，输入加输出，不重复加缓存/推理子集')]})
    assert subtot==records[-1][1]['payload']['thread_token_usage']['total_tokens']
    usage_audit.append({'session_id':s['session_id'],'original_path':p,'record_count':len(records),'total_tokens':subtot,'last_usage_line':records[-1][0]})
manifest_ids=[]
for p in (B/'evidences/ariadne/sessions'/A['session_id']).rglob('execution_manifest.json'):
    j=json.loads(p.read_text());manifest_ids.append(j['session_id'])
for p in (B/'evidences/ariadne/sessions'/A['session_id']).rglob('call.json'):
    j=json.loads(p.read_text())
    if j.get('agent_session_id'):manifest_ids.append(j['agent_session_id'])
assert set(manifest_ids)<=all_session_ids
(V/'model-usage-audit.json').write_text(json.dumps({'session_coverage':session_index['coverage'],'missing_session_ids':session_index['missing_session_ids'],'external_agent_sessions':sorted(set(manifest_ids)),'sessions':usage_audit,'scope':'Raw per-call usage reconciles each final thread total; no duplicate Ariadne/manifest aggregate usage included.'},indent=2)+'\n')

# Activity audit explicitly checks all original session calls, delegated/background work and archive scope.
raw_calls=[];delegations=[];background=[]
for s in session_index['sessions']:
    p='evidences/'+s['path']
    for line,txt in enumerate(lines(p),1):
        e=json.loads(txt);q=e.get('payload',{})
        if q.get('type')!='function_call':continue
        key=(s['session_id'],q.get('internal_chat_message_metadata_passthrough',{}).get('turn_id'),q.get('call_id'));raw_calls.append(key)
        name=q.get('name','')
        if name in ['Task','Agent','spawn_agent','collaboration__spawn_agent']:delegations.append({'path':p,'line':line,'name':name})
        if 'run_in_background' in q.get('arguments','') and 'true' in q.get('arguments',''):background.append({'path':p,'line':line})
assert not delegations and not background
assert len(raw_calls)==len(C)
(V/'activity-audit.json').write_text(json.dumps({'run_id':I['run']['run_id'],'external_history_root_coverage':A['root_coverage'],'external_business_actions_complete':A['business_actions_complete'],'external_node_count':len(A['nodes']),'original_session_count':len(session_index['sessions']),'original_function_call_count':len(raw_calls),'indexed_call_count':len(C),'delegations':delegations,'background_calls':background,'missing_session_ids':session_index['missing_session_ids'],'event_lines':len(events),'contiguous_event_sequence':True,'all_manifest_sessions_archived':True,'completion_gate_events':[{'line':i,'status':e['status'],'event_id':e['completion_gate_id']} for i,e in gates],'evidence':[ev(events_path,'L1-L1791','原始全序列'),ev('evidences/trae/session-index.json','$.sessions; $.coverage; $.missing_session_ids','所有本次模型会话定位')]},indent=2)+'\n')

message=read('evidences/messages.json')[0]
messages=[{k:message.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$[0]','运行器直接记录计划消息发送、接收、回复与 CLI turn 边界'),ev(events_path,'L1; L1789; L1791','实际接收及最终响应事件'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.status','实际响应的 session/turn/status')]}]
delivery={'delivery_id':D,'source_snapshot':S,'artifact_id':artifact,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':x['evidence'][:3]} for x in attempts],'started_at':C[32]['started_at'],'finished_at':C[606]['result_observed_at'],'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node→结果全序列；辅助定位，未用节点自报替代业务验收','collector'),ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档的运行身份、run_start/run_end 窗口与交付归档时点；已与本次收集入口核对一致'),ev('result.json','$.status; $.errors; $.model_call; $.ended_at','保留本次运行 status=finished、errors=[]、CLI exit_code=0 及与入口结束时点的1毫秒差异'),*snap_ev,ev(events_path,'L1787-L1791','最终 router end、门禁、回复及运行终态'),*ce(606)]}
delivery['evidence'] += [ev('collection/verification/outer-time-conflicts.json','$.conflicts','记录节点 attempt 与实际执行清单结束冲突，不用外层时间替代业务边界','collector')]
limitations += ['collect-input.run.ended_at 为 2026-12-05T02:43:10.374Z，result.json.ended_at 为 2026-12-05T02:43:10.375Z，相差 1 毫秒；按用户约定直接保留入口 run 时点，result.status=finished 且 errors=[]。', '部分计划/范围/基线文件中的自填 generated_at/checked_at 早于写入或带 8 小时偏移，不能作为实际业务边界；例如 baseline.generated_at=16:59:00Z 而原始生成命令在09:02执行。收集以原始内部工具事件为准，保留这些自报字段仅作内容证据。', '混合编译/单测命令中的各内部子命令没有独立精确起止，相关 attempt.started_at/finished_at 保持 null，parameters.command_interval 留存原始整体区间。', '独立副本 go build 的 VCS 元数据扫描停留于 git status：前两次收集方终止（-15），限制 Git 检索后的第三次仍60秒超时；最终仅禁用 VCS 元数据采集的 go build -buildvcs=false ./... 成功。命令、退出/超时及日志保存在 verification-results.json；这些收集尝试不记入运行时 CI，原始精确 go build ./... 的成功响应单独保留。']
intervals=sorted((dt(x['submitted_at']),dt(x['finished_at']) if x['finished_at'] else dt(I['run']['ended_at'])) for x in platforms)
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
summary={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':seconds(x['started_at'],x['finished_at'])} for x in attempts],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in union),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
print('written',path);print('attempts',len(attempts),'platforms',len(platforms),'waits',[(x['stage'],len(x['waits'])) for x in wait_traces],'usage_calls',len(usage));print(json.dumps(summary,ensure_ascii=False))
