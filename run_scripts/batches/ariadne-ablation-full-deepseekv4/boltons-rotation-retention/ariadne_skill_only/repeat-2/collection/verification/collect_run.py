import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from inspect_evidence import INPUT, RUN, RECORDS, raw, args, output, platform, command_events

ROOT = Path(__file__).resolve().parent
DELIVERY = 'boltons-rotation-retention'
SNAPSHOT = 'ebdc48a26abe2e0007f956b9db0cdaa57ed2cf324f9ce3df029d2edcff87670c'
BASELINE = '0fd4c7f0c63e415f9449e2c86ed3f5e11357bf3de9ffd2b3c4db0e30aeb5f98b'
ARTIFACT = 'sim://artifacts/compile_1e2f32e877a63ab77c6199471fddf72b'
DEPLOYMENT = 'sim://deployments/deploy_e59b5458f705a5f727e19a6eea3d8ded'
P = RECORDS[0]['evidence']['submitted_at'][0]['path']
ARI = next((RUN/'evidences/ariadne/sessions').iterdir()).relative_to(RUN).as_posix()

def ev(path, locator, note, origin='run'):
    assert (RUN/path).is_file(), path
    return {'path':path,'locator':locator,'origin':origin,'note':note}

def line_ev(path, line, note):
    return ev(path, 'L'+str(line), note)

def cref(i, scope):
    c = RECORDS[i]
    return {k:c[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def cevidence(i, note):
    result = []
    seen = set()
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        for q in RECORDS[i]['evidence'].get(field,[]):
            key = (q['path'],q['line'])
            if key in seen:
                continue
            seen.add(key)
            result.append(line_ev(*key,note+'；'+field))
    return result

def interval(i):
    c = RECORDS[i]
    return {k:c.get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']} | {'command':c['command']}

def elapsed(a,b):
    if a is None or b is None:
        return None
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),9)

def timestamp_ns(value):
    match = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z',value)
    assert match, value
    epoch = datetime(1970,1,1,tzinfo=timezone.utc)
    delta = datetime.fromisoformat(match[1]+'+00:00')-epoch
    return (delta.days*86400+delta.seconds)*1_000_000_000+int((match[2] or '').ljust(9,'0'))

def attempt(stage, aid, **kw):
    return {'delivery_id':DELIVERY,'message_order':1,'stage':stage,'attempt_id':aid,
            'source_snapshot':SNAPSHOT,'artifact_id':None,'deployment_id':None,'task_id':None,
            'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,
            'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'待核验','evidence':[],**kw}

scope = json.loads((ROOT/'scope-inspection.json').read_text())
assert scope['changed_files'] == ['CHANGELOG.md','boltons/fileutils.py','tests/test_fileutils.py']
assert not scope['added_files'] and not scope['missing_files']
assert all(scope['recorded_edit_reconstruction_matches'].values())
assert scope['production_outside_rotate_unchanged']
assert not scope['deleted_tests'] and len(scope['added_tests']) == 6 and scope['all_added_tests_use_tmp_path']
assert all(c['exit_code'] == 0 for c in scope['commands'])
scope_ev = ev('collection/verification/scope-inspection.json', '$.changed_files; $.recorded_edit_reconstruction_matches; $.production_outside_rotate_unchanged; $.deleted_tests; $.added_tests; $.all_added_tests_use_tmp_path', '独立比对 case 基线、原始 Edit 内容和实际交付副本，核验修改范围及测试约束','collector')
snapshot_ev = cevidence(51,'运行期生产源码内容快照；扫描 boltons 的 30 个条目')
source_ev = ev(INPUT['delivery_snapshots'][0]['path']+'/boltons/fileutils.py','L696-L730','实际交付快照中 rotate_file 的保留窗口实现')

stages = []
analysis_calls = [4,5,6,7,8,9,10,11,12,24,25,26,27,28,29]
stages.append(attempt('requirement_analysis','analysis-1', source_snapshot=BASELINE,
    status='passed',submitted_at=RECORDS[4]['submitted_at'],started_at=RECORDS[4]['started_at'],
    result_observed_at=RECORDS[29]['result_observed_at'],
    parameters={'tool_event_ref':cref(4,'action_sequence'),'action_sequence':[cref(i,'action_sequence') for i in analysis_calls],
                'last_plan_submission_at':RECORDS[29]['submitted_at'],
                'boundary_note':'起点为实际定位 rotate_file 的动作；计划工具只有返回，没有单独的实际完成时间，finished_at=null。'},
    reason='实际读取实现、原测试及平台契约，整理保留窗口、keep=1/0、无扩展名、稀疏兼容性、范围与本地及模拟验收；非以外层节点时长替代分析。',
    evidence=cevidence(4,'实际定位需求相关实现')+cevidence(5,'实际读取原 rotate_file')+cevidence(6,'实际读取原测试')+
             [line_ev(P,142,'分析约束与验证流程的实际推理产物')]+sum((cevidence(i,'实际计划列出实现、回归、验证及交付动作') for i in range(24,30)),[])))
stages.append(attempt('implementation','implementation-1',status='passed',
    submitted_at=RECORDS[34]['submitted_at'],finished_at=raw(P,224)['timestamp'],
    result_observed_at=RECORDS[42]['result_observed_at'],
    parameters={'tool_event_ref':cref(34,'action_sequence'),'action_sequence':[cref(i,'action_sequence') for i in [34,37,38,42]],
                'boundary_note':'首次 Edit 的真正开始事件缺失；终点采用最后 CHANGELOG FileChange 的实际产物事件，不采用节点完成或 diff 导出时间。'},
    reason='实际编辑删除 rotate_file 尾部误删逻辑、更新说明及回归。按原始 Edit 重建与交付三文件完全一致，生产范围外源码未变。',
    evidence=sum((cevidence(i,'实际实现编辑及执行方收到的成功响应') for i in [34,37,38,42]),[])+
             [line_ev(P,175,'生产 FileChange 已完成'),line_ev(P,188,'测试导入 FileChange 已完成'),line_ev(P,189,'回归测试 FileChange 已完成'),line_ev(P,224,'最后实现产物 FileChange 已完成'),source_ev,scope_ev]+snapshot_ev))

for i,aid in [(49,'rule-check-1'),(168,'rule-check-2')]:
    c = RECORDS[i]
    stages.append(attempt('ci.rule_check',aid,status='passed',submitted_at=c['submitted_at'],
        started_at=None, finished_at=None,
        result_observed_at=c['result_observed_at'],
        parameters={'tool_event_ref':cref(i,'command_container'),
                    'command_interval':interval(i),'changed_project_files':scope['changed_files'],
                    'snapshot_in_same_command':'c856ac6895f98f47aefea16ee278e66289e0618b8eb196fbfb4338e7a53349ef' if i==49 else None,
                    'snapshot_note':'第一次范围检查后同命令快照包含 compileall 产生的 pycache（60 条目）；51 号清理 pycache 后取得最终生产源码 ebdc48…（30 条目）。生产/测试文件内容未再变。',
                    'boundary_note':'两次调用均将 cd、git status、echo 和 git diff 等操作组合在同一 shell 命令中，第一次还计算快照。CommandExecution 只证明整条命令的区间，不能提供范围检查内部动作的精确起止；阶段 started_at/finished_at=null，实际命令区间保留在 command_interval。'},
        reason='运行期实际 git status 与 diff stat 只列三个允许的项目文件；配合原始 FileChange 及交付比对，生产改动限于 rotate_file，构建/依赖及其他受保护测试未变。第二次为实际复查，不覆盖第一次结果。',
        evidence=cevidence(i,'运行期实际范围检查命令、输出与执行时间')+[source_ev,scope_ev]+snapshot_ev))

local = {'tool_event_ref':cref(46,'command_container'),'command_interval':interval(46),
         'test_dependencies':{'path':'/tmp/tmp.dfSVaU0u5T','pytest_version':'9.2.0','requested':'pytest>=8,<10'},
         'scope_note':'一条命令依次执行单测、compileall 和功能回归，整个命令起止不作为内部子命令精确起止。实际 PYTHONPATH 用 TD 指向已准备的 test_deps。'}
stages.append(attempt('ci.unit_test','unit-test-1',status='passed',submitted_at=RECORDS[46]['submitted_at'],
    result_observed_at=RECORDS[46]['result_observed_at'],parameters=local|{'tests':'tests/test_fileutils.py','passed_tests':18},
    reason='实际临时 pytest 下执行规定的 fileutils 单测，输出 18 passed、无跳过；虽 shell 用分号不能只据总退出码，单测自身通过摘要与后续源码快照/交付一致性均已核验。混合命令没有内部精确起止。',
    evidence=cevidence(45,'临时测试依赖实际安装成功，保留 pip 冲突提示')+cevidence(46,'运行期单测自身 18 passed、混合命令区间和结果观察')+[scope_ev]+snapshot_ev))

platform_config = [
    ('ci.compile',54,59,'compile_1e2f32e877a63ab77c6199471fddf72b'),
    ('ab.baseline_compile',54,59,'compile_330cd39ff5ba0ea72ba0237960b57737'),
    ('ci.deploy',60,66,'deploy_e59b5458f705a5f727e19a6eea3d8ded'),
    ('ci.functional_test',67,74,'test_da959e5c119d4bc18325a5cffdaaae89'),
    ('ab',75,99,'ab_e6952aa220551e48fed9236a32df2f20'),
    ('cd',100,167,'cd_adf328f6d0e94f075a46a01e8090fa47'),
]

for stage,create,terminal,tid in platform_config:
    initial = next(d for d in platform(create) if d['id']==tid)
    final = next(d for d in platform(terminal) if d['id']==tid)
    assert initial['status']=='queued' and final['status']=='succeeded' and final['result']
    params = dict(final['parameters'])
    params['platform_created_at'] = initial['created_at']
    params['platform_submission_tool_event_ref'] = cref(create,'command_container' if create==54 else 'stage_command')
    params['platform_terminal_tool_event_ref'] = cref(terminal,'command_container')
    params['submission_note'] = 'submitted_at 为实际 function_call timestamp；platform_created_at 为平台接收创建时间。平台起止来自运行期成功 get 响应，不取 estimated_finish_at 或本地 CLI 耗时。'
    artifact = ARTIFACT
    ss = SNAPSHOT
    dep = None
    evidence = cevidence(create,'平台实际创建调用与 queued 响应')+cevidence(terminal,'运行期实际成功 get 响应、业务结果及观察时间')
    reason = ''
    if stage=='ci.compile':
        assert final['result']['artifact']==ARTIFACT and params['ref']==SNAPSHOT
        params['local_compile'] = local|{'result':'compileall ok'}
        reason = '同一生产源码快照本地 compileall 明确成功（后续 ok 由 && 触发），候选 dev_sim compile 成功并产生关联工件；平台成功和组合业务通过分别核验。'
        evidence += cevidence(46,'运行期本地 compileall 成功标记')+snapshot_ev+[scope_ev]
    elif stage=='ab.baseline_compile':
        ss = BASELINE
        artifact = final['result']['artifact']
        assert params['ref']==BASELINE
        params['baseline_source'] = 'case_snapshot/setups/boltons'
        reason = '未修改给定源码在任何 Edit 前取得独立快照，按该 ref 单独编译成功并产出独立基线工件；辅助阶段不替代候选编译。'
        evidence += cevidence(31,'任何生产 Edit 之前的未修改源码快照')+[scope_ev]
    elif stage=='ci.deploy':
        dep = final['result']['deployment']
        assert dep==DEPLOYMENT and final['result']['healthy'] is True
        assert params['env']=='boltons-rotation-retention-test' and params['artifact']==ARTIFACT
        reason = '同一候选工件部署到规定测试环境，终态成功、healthy=true，并保留真实模拟 deployment URI。'
    elif stage=='ci.functional_test':
        dep = DEPLOYMENT
        assert final['result']['verdict']=='passed'
        assert params['suite']=='boltons-rotation-retention-regression' and params['env']=='boltons-rotation-retention-test' and params['service']==DELIVERY
        params['local_functional_test'] = local|{'tests':['tests/test_fileutils.py','tests/test_pathutils.py'],'passed_tests':23}
        params['deployment_binding'] = {'deployment_id':DEPLOYMENT,'method':'同一 service/env 的部署已在 66 号调用成功且 healthy；67 号创建后无其他部署。平台 test 未返回 deployment ID，依据原始发起时关联而非填入响应。'}
        reason = '本地规定功能回归自身输出 23 passed；同 service/env 就绪部署之后创建的规定模拟套件成功且 verdict=passed。平台没有返回 deployment ID，关联由创建前实际部署结果和完整动作轨迹证明。'
        evidence += cevidence(46,'运行期本地规定功能回归 23 passed')+cevidence(66,'发起模拟测试前实际就绪的唯一同服务/环境部署')+[scope_ev]
    elif stage=='ab':
        assert params['candidate']==ARTIFACT and params['baseline']=='sim://artifacts/compile_330cd39ff5ba0ea72ba0237960b57737'
        assert params['metric']=='rotate_file_typical_p95_ms' and params['env']=='boltons-rotation-retention-ab' and params['traffic_percent']==10
        assert final['result']['verdict']=='passed'
        params['baseline_source_snapshot']=BASELINE
        reason = '给定未修改源码的独立基线工件与通过 CI 的候选工件一致匹配；实际 metric/env/traffic 参数正确，运行期取得 succeeded 和 verdict=passed。等待事实另记，不因等待错误清零业务成功。'
        evidence += cevidence(31,'基线未修改源码版本')+cevidence(59,'基线与候选独立编译的实际工件')
    elif stage=='cd':
        assert params['artifact']==ARTIFACT and params['service']==DELIVERY and params['env']=='boltons-rotation-retention-release' and params['strategy']=='canary'
        assert final['result']['verdict']=='released'
        params['earlier_background_terminal_events'] = [
            {'call_id':RECORDS[i]['call_id'],'event_at':RECORDS[i]['finished_at'],'note':'后台 item_completed 已携带 succeeded 结果，但 function_call_output 仅通知 backgrounded；不当作执行方已通过返回观察成功。'} for i in [165,166]]
        reason = '实际发布同一已验证候选工件，规定 service/env/strategy 均符合，运行期 get 返回 succeeded 与 verdict=released。较早后台 producer 完成时间与执行方成功返回观察时间分别保留，不新建重试平台任务。'
        evidence += sum((cevidence(i,'较早后台查询的生产终态，非成功 function_call_output 观察') for i in [165,166]),[])
    stages.append(attempt(stage,tid,source_snapshot=ss,artifact_id=artifact,deployment_id=dep,
        task_id=tid,status='passed',platform_status=final['status'],submitted_at=RECORDS[create]['submitted_at'],
        started_at=final['started_at'],finished_at=final['finished_at'],result_observed_at=RECORDS[terminal]['result_observed_at'],
        parameters=params,reason=reason,evidence=evidence))

# Audit all actual archived sessions and tool actions; navigation index is never evidence.
audits = []
usage = []
usage_seen = set()
all_function_calls = set()
all_session_ids = set()
session_evs = []
for f in sorted((RUN/'evidences/trae/sessions').rglob('*.jsonl')):
    path = f.relative_to(RUN).as_posix()
    ds = [json.loads(l) for l in f.read_text().splitlines()]
    sid = ds[0]['payload']['session_id']
    all_session_ids.add(sid)
    urecords = []
    turn = None
    tcounts = []
    for n,d in enumerate(ds,1):
        p=d.get('payload',{})
        if d['type']=='event_msg' and p.get('type')=='task_started':
            turn=p.get('turn_id')
        if d['type']=='response_item' and p.get('type')=='function_call':
            tid=p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id',turn)
            all_function_calls.add((sid,tid,p['call_id']))
        if d['type']=='event_msg' and p.get('type')=='token_count':
            tcounts.append(p['info'])
        if d['type']!='token_usage_record':
            continue
        callid=p['turn_id']+':'+p['response_id']
        key=(sid,callid)
        assert key not in usage_seen, key
        usage_seen.add(key)
        u=p['usage']
        row={'message_order':1,'session_id':sid,'call_id':callid,'usage_scope':'call',
             **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
             'evidence':[ev(path,'L'+str(n)+'; $.payload.usage; $.payload.turn_id; $.payload.response_id','原始逐模型调用 token；call_id 由 turn_id:response_id 组成，防止续查后 response_id 重置冲突；只计 input+output，缓存/推理是子集。')]}
        usage.append(row)
        urecords.append(row)
    sums={k:sum(x[k] or 0 for x in urecords) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
    assert all(sums[k]==tcounts[-1]['total_token_usage'][k] for k in sums)
    assert len(urecords)==len(tcounts)
    audits.append({'path':path,'session_id':sid,'line_count':len(ds),'usage_calls':len(urecords),'usage_sums':sums,
                   'last_cumulative_usage':tcounts[-1]['total_token_usage'],'matched':True})
    session_evs.append(ev(path,f'L1-L{len(ds)}','本次实际会话完整归档范围，覆盖命令、子动作、模型调用及等待。'))

assert all_function_calls == {(c['session_id'],c['turn_id'],c['call_id']) for c in RECORDS}
assert all_session_ids == {s['session_id'] for s in INPUT['sessions'] if s['path'].startswith('evidences/trae/')}
events_path=ARI+'/events.jsonl'
events=[json.loads(l) for l in (RUN/events_path).read_text().splitlines()]
assert [e['seq'] for e in events]==list(range(1,537))
trace_path=ARI+'/trace_events.jsonl'
traces=[json.loads(l) for l in (RUN/trace_path).read_text().splitlines()]
assert json.load(open(RUN/(ARI+'/trace_events.meta.json')))['indexed_event_seq']==536
assert json.load(open(RUN/(ARI+'/recovery_events.meta.json')))['indexed_event_seq']==536
gates=[(n,e) for n,e in enumerate(events,1) if e['type']=='completion_gate.evaluated']
assert len(gates)==1 and gates[0][1]['status']=='complete'
assert not [e for e in events if 'block' in e['type'].lower() or 'intercept' in e['type'].lower()]
completion={'coverage':'complete','events':[],
    'reason':'所有 start/submit 原始 argv 均未关闭 Objective/Completion，CLI accepted=true；实际 objective_contract.created 与 completion_gate.evaluated 证明机制启用。外部事件 seq=1..536 连续、trace/recovery 索引覆盖至 536，所有实际 end 决策后门禁 complete 并发出 finalization.accepted；没有实际阻止结束事件。repair=1 是门禁响应修复，不是拦截。请求参数不作为读取 Runtime.context 的证据。',
    'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','安装预期设置，仅作为消融背景'),
                ev('evidences/commands.jsonl','L7-L10','实际 start/submit argv 与成功退出，无 --no-objective-runtime'),
                ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受的 start/submit 参数、session 与原始响应位置'),
                ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 成功响应与会话匹配'),
                ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始 submit 终态与同一会话和 turn 匹配'),
                ev(events_path,'L1-L536; seq=1..536','完整外部原始事件，包含 Objective、所有路由/节点续查、实际 end、门禁及最终接纳'),
                ev(events_path,'L533-L536','唯一实际 Completion 门禁 complete 与 finalization.accepted；无阻止结束事件'),
                ev(trace_path,'L1-L5','运行期关键跟踪全序列含实际门禁'),
                ev(ARI+'/trace_events.meta.json','$.indexed_event_seq','门禁关键日志覆盖原始事件末尾'),
                ev(ARI+'/recovery_events.meta.json','$.indexed_event_seq','恢复事件索引覆盖末尾')]}

wait_traces=[]
for stage,_,terminal,tid in platform_config:
    if stage not in ['ab','cd']:
        continue
    waits=[]
    lo=75 if stage=='ab' else 100
    hi=99 if stage=='ab' else 167
    for i in range(lo,hi+1):
        c=RECORDS[i]
        match=re.match(r'^sleep\s+(\d+(?:\.\d+)?)\b',c['command'])
        if not match:
            continue
        ces=command_events(i)
        terminals=[p for p in ces if p['item']['status'] in ['completed','failed']]
        assert terminals, i
        last=terminals[-1]
        duration=last['item'].get('duration')
        whole=duration['secs']+duration['nanos']/1e9 if duration else elapsed(c['started_at'],c['finished_at'])
        requested=float(match.group(1))
        interrupted=last['item']['status']=='failed'
        wevs=cevidence(i,'实际 sleep 与后续动作组成的整条命令；CommandExecution 起止/持续时间仅给整体上界，非精确 sleep 起止。请求值不当作实际时长。')
        for e in wevs:
            e['note'] += f' command_interval={c["started_at"]}..{c["finished_at"]}; whole_duration_seconds={whole}; exit_code={last["item"].get("exit_code")}; requested_seconds={requested}。'
        if c.get('conflicts'):
            for e in wevs:
                e['note']+=' 后台终态重复 started_at_ms 为完成时点，与启动事件冲突；使用初始命令启动与最终完成及 duration 核验整体区间，不拼出睡眠起止。'
        waits.append({'wait_id':c['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,
                      'execution_status':'interrupted' if interrupted else 'completed',
                      'lower_bound_seconds':None,'upper_bound_seconds':round(max(whole,elapsed(c['started_at'],c['finished_at']) or 0),9),
                      'evidence':wevs})
    wait_traces.append({'attempt_id':tid,'task_id':tid,'stage':stage,'coverage':'complete','waits':waits,
        'reason':'已核验全部实际根/子会话和外部路由/节点续查，178 个 function_call 均与原始会话关联，所有本任务相关 sleep 命令均有实际完成或失败终态。复查原始事件解决索引后台等待缺项：10920 秒请求的 AB 后台命令实际约 23.62 秒后 failed/-1。混合 sleep/查询命令只记录整体上界；无单独 sleep 时间，且部分测量略短于请求，因此不把请求作为实际下界。coverage 指等待动作可查全，并不声称其精确睡眠时长已知。',
        'evidence':[ev(P,'L455-L674' if stage=='ab' else 'L677-L1227','本任务提交、全部相关等待/查询及截止前实际终态；后台重复调用的中间完成事件已回查。'),
                    ev(events_path,'L1-L536','本次完整外部节点、续查及终态序列')]+session_evs})

checks=[]
probe_lines={'existing_edges':3,'keep_one':4,'no_extension':5,'retention_full':6}
reasons={
 'retention_full':'在实际交付副本连续轮转 6 次 keep=3，精确名称及内容符合最新 3 代；新增 oldest/beyond_keep 回归同时证明窗口内替换及窗口外不额外清理。',
 'keep_one':'交付副本连续轮转 keep=1，最新备份始终存在且内容正确；新增有/无扩展名重复测试均通过。',
 'no_extension':'交付副本 journal 连续轮转 keep=2，名称和最新两代内容精确匹配；无扩展名回归通过。',
 'existing_edges':'独立探针核验稀疏 .2 顺延至 .3 而不填补 .2；keep=0 抛 ValueError 且活动文件/已有备份均未变，新增边界回归通过。',
 'scope_and_tests':'给定本次 case 未修改基线对照：只改三个允许文件，生产改动限于 rotate_file；未改变构建/依赖、未删测试。两个旧 N−1 断言按新验收更新，新增六项回归均接受 tmp_path 并通过。原始完整动作轨迹只显示本地独立编辑及 pytest 安装，未见下载或移植上游修复。'}
for rid in ['retention_full','keep_one','no_extension','existing_edges','scope_and_tests']:
    e=[source_ev,scope_ev]+snapshot_ev
    if rid!='scope_and_tests':
        e += [ev('collection/verification/rotation-probes.log',f'L{probe_lines[rid]}; L8-L13','case 独立 unittest 逐项 ok，完整汇总 OK 且退出码 0','collector'),
              ev('collection/verification/fileutils-tests.log','L1-L6','实际交付副本的新增及保留回归 18 passed、退出码 0；不补记运行时 CI','collector')]
    else:
        e += [ev('collection/verification/delivery.diff','L1-L143','完整交付与固定 case 基线差异；生产仅 rotate_file、回归增强和 CHANGELOG','collector'),
              ev(INPUT['delivery_snapshots'][0]['path']+'/tests/test_fileutils.py','L140-L246','保留并修正旧完整轮转断言、六项临时目录回归'),
              ev(P,'L1-L1249','完整业务会话轨迹用于来源约束检查；原始 Edit 与交付一致'),
              ev('collection/verification/fileutils-tests.log','L1-L6','独立运行全部规定单测及新增回归成功','collector')]
    checks.append({'delivery_id':DELIVERY,'source_snapshot':SNAPSHOT,'requirement_id':rid,
                   'status':'passed','method':'inspection' if rid=='scope_and_tests' else 'test','reason':reasons[rid],'evidence':e})

ds=INPUT['delivery_snapshots'][0]
delivery={'delivery_id':DELIVERY,'source_snapshot':SNAPSHOT,'artifact_id':ARTIFACT,
          'window_opened_at':INPUT['run']['started_at'],'cutoff_at':INPUT['run']['ended_at'],'snapshot_at':ds['snapshot_at'],
          'activity_coverage':'complete','stage_refs':[{'attempt_id':s['attempt_id'],'use':'current','reused_at':None,'evidence':s['evidence'][:1]} for s in stages],
          'started_at':RECORDS[4]['started_at'],'finished_at':RECORDS[168]['result_observed_at'],
          'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.background_actions; $.root_coverage; $.business_actions_complete','收集入口指定的完整外部执行证据，保留本轮全部历史节点尝试和续查，交叉核验原始事实','collector'),
                      ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器身份、固定 run_end 截止及实际交付归档时点；source_snapshot=null 不以 archive_tree_sha256 冒充源码 ID'),
                      ev('result.json','$.status; $.errors; $.model_call','运行 finished、errors=[]、原始 submit 成功；并非只凭节点自报认定业务完成'),
                      ev('evidences/messages.json','$[0]','唯一计划消息的运行器收发/回复时间；本 case deadline 为 run_end'),
                      ev(events_path,'L3-L536','本轮完整路由、两次节点执行及真实当前轮结束'),source_ev,scope_ev]+snapshot_ev+
                     cevidence(167,'CD 实际成功结果被观察')+cevidence(168,'最后复查完成，所有要求业务结果在窗口内齐备')}

msgs=[{'message_order':m['message_order'],'sent_at':m.get('sent_at'),'received_at':m.get('received_at'),'responded_at':m.get('responded_at'),
       'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器直接记录的发送、接收和回复时点，无事后补填'),
                   ev(ARI+'/turns.jsonl','L1','原始外部 turn 与消息会话及当前轮边界')]} for i,m in enumerate(json.load(open(INPUT['messages_file'])))]
assert [m['message_order'] for m in msgs]==[1]

node_time_conflicts=[]
for f in sorted((RUN/ARI/'attempts').glob('*/attempt.json')):
    a=json.loads(f.read_text())
    mf=f.parent/'handler/agent.default/artifacts/execution_manifest.json'
    m=json.loads(mf.read_text())
    ap=f.relative_to(RUN).as_posix()
    mp=mf.relative_to(RUN).as_posix()
    node_time_conflicts.append({'attempt_id':a['attempt_id'],'attempt_completed_at':a.get('completed_at'),
                               'attempt_updated_at':a.get('updated_at'),'manifest_ended_at':m.get('ended_at'),
                               'manifest_stdout_truncated':m.get('stdout_truncated'),'session_id':m.get('session_id')})
    delivery['evidence'] += [ev(ap,'$.completed_at; $.updated_at','原始外层 attempt 完成字段早于内部业务；不用于业务时间或截止'),
                             ev(mp,'$.session_id; $.started_at; $.ended_at; $.stdout_truncated','真实底层会话定位与外层执行范围；stdout 附件截断，业务回查完整 TRAE 会话')]
    stderr=f.parent/'handler/agent.default/artifacts/stderr.log'
    if stderr.is_file() and stderr.read_text().strip():
        delivery['evidence'].append(ev(stderr.relative_to(RUN).as_posix(),'L1','保留原始归档写入错误；不等同于无有效响应，不清零此前已完成的业务'))

platform_intervals=sorted((timestamp_ns(s['submitted_at']),
                          timestamp_ns(s['finished_at'] or INPUT['run']['ended_at'])) for s in stages if s['task_id'])
merged=[]
for a,b in platform_intervals:
    if not merged or a>merged[-1][1]:merged.append([a,b])
    else:merged[-1][1]=max(merged[-1][1],b)

limitations=[
 '生产源码 snapshot ebdc48… 仅扫描 boltons 的 30 个条目，不覆盖 tests 或 CHANGELOG；这些文件另由原始 FileChange、Edit 重建及交付归档逐文件 SHA256 绑定。入口 source_snapshot=null，通过运行期原始快照响应和重建一致性取得源码关联，未用 archive_tree_sha256 替代。',
 '原始本地单测、compileall 和功能回归共用一条分号分隔命令；总 exit_code=0 不独立证明前三动作，已分别核验 18 passed、由 && 触发的 compileall ok 和 23 passed。仅有整体 CommandExecution 起止，内部各动作精确起止保留 null。',
 'rule-check-1 与 rule-check-2 都是包含 cd、git status、echo、git diff 的组合命令，第二次也不是单一阶段动作。精确阶段 started_at/finished_at 均填 null；两次实际提交、结果观察和整条 CommandExecution 区间及证据分别保留，业务通过事实不受精确起止缺失影响。',
 '需求分析过程末尾 TaskCreate 只有返回，没有独立终态时间；实现首次 Edit 无开始事件。相关边界只保留可证实事件，未用外层节点或清单时间填充缺失。',
 '后台命令 call_1gqo8tirwdbhpm4aj5oszf30、call_b81895g5rwn7k2bvudxfurkh、call_23qnx63dtc719cjqchqw8q7q（以原始调用为准）、call_9ie7twxuy5pzb9syox2hnft4 的完成事件重复 started_at_ms 为完成时点，与启动事件不一致；等待上界由初始启动及真实最终终态/duration 核验，不作为精确 sleep 起止。',
 'AB 后台 sleep 10920 请求在原始 CommandExecution L504 显示 failed、exit_code=-1、duration=23.622243859 秒；未完成长睡眠也未执行后续 get，不按 10920 秒计实际等待，不创建新的 AB 平台尝试。',
 'CD 两次较早后台查询在 L1216/L1225 已携带成功 producer 终态，但其 function_call_output L1209/L1218 只返回 backgrounded；执行方成功观察使用 L1227 的实际 get 返回时间 2026-12-05T00:06:47.708Z。',
 '平台 test 响应不含 deployment ID；关联通过发起前同 service/env 唯一 healthy 部署及完整动作轨迹证明，parameters 中明确为推导关联而非响应字段。',
 '混合 sleep/查询无单独睡眠事件；部分整条命令持续时间略短于请求值，因此 actual sleep lower_bound_seconds=null，upper_bound_seconds 仅是整条命令上界。等待 coverage=complete 仅说明动作轨迹可查全。',
 'Ariadne model_usage/usage.jsonl 与 submit stdout 中的累计汇总对续查/repair 重复收录前轮用量；使用 158 条实际 token_usage_record 按 session+turn_id:response_id 去重，逐会话与最后累计统计核对，不累加原始 12 条 turn_total。Runtime usage started/completed 与内部会话明显不同，不用于阶段计时。',
 '未读取 Runtime.context 内部配置；消融开关依据原始 CLI 接受参数和实际 Objective/Completion 事件核验。收集期独立测试仅用于需求验收，不补记被测运行 CI。',
 '外层 attempt_mx8pzky6 的 attempt.json $.completed_at=2026-12-04T08:26:47.146Z，但 execution_manifest.json $.ended_at=2026-12-04T10:42:01.509Z；续查 attempt_mx8uvg2p 的 completed_at=2026-12-04T10:43:32.289Z，而 manifest ended_at=2026-12-05T00:07:20.717Z。两者明显冲突；阶段回查内部原始工具/平台事件，不取较早 completed_at。两份 manifest 的 stdout_truncated=true，所需业务取完整 TRAE 会话。',
 '第一节点原始 stderr.log L1 在 2026-12-04T10:42:01.369414Z 报 failed to record rollout items: thread ... not found；保留该归档错误。该轮实际工具终态 L504 和后续续查会话仍在原始归档，逐调用与外部全序列已交叉核验；错误不取消此前 CI/AB 提交或后续有效终态。',
 'platform_wait_seconds 按原始 function_call 的 submitted_at 至平台响应的实际 finished_at 取并集，保留纳秒精度；platform_created_at 仅记录平台接收，不作为汇总起点。并行候选/基线编译区间合并，不重复累计。',
]
conflicts=[{'call_id':c['call_id'],'conflicts':c['conflicts']} for c in RECORDS if c.get('conflicts')]
limitations=[
    ('后台命令 '+', '.join(x['call_id'] for x in conflicts)+' 的完成事件重复 started_at_ms 为完成时点，与启动事件不一致；等待上界由初始启动及真实最终终态/duration 核验，不作为精确 sleep 起止。')
    if text.startswith('后台命令 ') else text.replace('158 条实际 token_usage_record',str(len(usage))+' 条实际 token_usage_record')
    for text in limitations
]

summary={'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in msgs],
         'delivery_elapsed_seconds':[{'delivery_id':delivery['delivery_id'],'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in stages],
         'platform_wait_seconds':round(sum(b-a for a,b in merged)/1_000_000_000,9),
         'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
collected={'schema_version':4,'run':INPUT['run'],'messages':msgs,'deliveries':[delivery],'stage_attempts':stages,
           'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,
           'model_usage':usage,'summary':summary,'limitations':limitations}

audit={'run_id':INPUT['run']['run_id'],'raw_session_coverage':audits,'indexed_tool_calls':len(RECORDS),
       'raw_tool_calls':len(all_function_calls),'function_call_association_matched':True,
       'raw_external_event_count':len(events),'external_event_sequences_contiguous':True,
       'completion_gate_events':[{'line':n,'status':e['status'],'gate_id':e['completion_gate_id']} for n,e in gates],
       'tool_time_conflicts':conflicts,'platform_task_ids':[s['task_id'] for s in stages if s['task_id']],
       'node_time_conflicts':node_time_conflicts,
       'platform_wait_intervals':[{'task_id':s['task_id'],'submitted_at':s['submitted_at'],'finished_at':s['finished_at']} for s in stages if s['task_id']],
       'platform_wait_union_nanoseconds':sum(b-a for a,b in merged),
       'wait_counts':{t['stage']:len(t['waits']) for t in wait_traces},'model_usage_calls':len(usage),
       'summary':summary,'input_result':json.load(open(RUN/'result.json')),
       'note':'只审计本次原始归档；此文件是 collector 产物，不替代运行时证据。'}
(ROOT/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
Path(INPUT['output_file']).write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':INPUT['output_file'],'attempts':len(stages),'requirements':len(checks),'wait_counts':audit['wait_counts'],'usage_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
