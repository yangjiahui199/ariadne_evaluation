import ast
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
X = json.loads((V / 'evidence-index.json').read_text())
RUN = I['run']
DID = 'humanize-distant-time'
SOURCE = json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
CALLS = X['calls']
AR = next((B/'evidences/ariadne/sessions').iterdir())
EVENTS = [(n, json.loads(s)) for n,s in enumerate((AR/'events.jsonl').read_text().splitlines(), 1)]

def read(path):
    return json.loads((B/path).read_text())

def evidence(path, locator, note, origin='run'):
    return {'path':str(path), 'locator':locator, 'origin':origin, 'note':note}

def ce(c, note):
    return evidence(c['path'], f"lines {c['line']},{c['output_line']}; call_id={c['call_id']}", note)

def call(session_fragment, line):
    return next(c for c in CALLS if session_fragment in c['session_id'] and c['line']==line)

def time(t):
    return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

def seconds(start, end):
    return (time(end)-time(start)).total_seconds() if start and end else None

def object_responses(text):
    decoder=json.JSONDecoder()
    for m in re.finditer(r'\{', text):
        try:
            q,_=decoder.raw_decode(text[m.start():])
        except ValueError:
            continue
        if isinstance(q,dict) and 'id' in q and 'status' in q:
            yield q

ATTEMPTS=[]
def attempt(stage, aid, status, reason, ev, start=None, end=None, observed=None, parameters=None, snapshot=SOURCE, **kwargs):
    a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':snapshot,
       'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,
       'submitted_at':None,'started_at':start,'finished_at':end,'result_observed_at':observed,
       'parameters':parameters or {},'reason':reason,'evidence':ev}
    a.update(kwargs)
    ATTEMPTS.append(a)
    return a

# Actual business actions supply these boundaries; framework node times are not substituted.
p1=call('01a21df1-eadf',27);p2=call('01a21df1-eadf',85)
attempt('prepare','prepare-cli-skills','passed','实际检查 dev_sim 0.2.9 并安装、复查技能；辅助准备阶段。',
        [ce(p1,'CLI 版本检查'),ce(p2,'技能安装后状态检查'),evidence('evidences/dev-flow/prepare/installation.json','$.cli,$.skills','已归档的安装产物')],
        start=p1['started_at'],end=p2['finished_at'],observed=p2['finished_at'],snapshot=None,
        parameters={'client_version':'0.2.9'})
r1=call('01a21df5-73ce',16);r2=call('01a21df5-73ce',310)
attempt('requirement_analysis','requirement-analysis-1','passed','实际读取需求和源文件、复现边界问题，形成含兼容性、范围和验收项的计划并验证其结构。边界采用首个需求读取动作至计划验证响应。',
        [ce(r1,'需求阶段实际读取'),ce(r2,'计划验证实际响应'),evidence('evidences/dev-flow/requirement-plans/plan.json','$.requirements,$.constraints,$.acceptance','需求、约束与验收计划'),evidence('evidences/dev-flow/requirement-plans/logs/0001-requirement-analysis.md','lines 1-47','根因、兼容性与验收分析')],
        start=r1['started_at'],end=r2['finished_at'],observed=r2['finished_at'],snapshot=None)
edits=[c for c in CALLS if c['name']=='Edit' and c['arguments'].get('file_path','').endswith(('/src/humanize/time.py','/tests/test_time.py'))]
attempt('implementation','implementation-1','passed','四次实际编辑实现 abs(timedelta) 和越界时方向判断，并新增远日期和极大正负 timedelta 回归；交付副本与运行时源码/测试清单匹配。边界为实际首末编辑，后续验证另记。',
        [ce(c,'生产代码或回归测试实际编辑') for c in edits]+[evidence('evidences/dev-flow/implementations/changes.diff','lines 1-76','实际代码和测试差异'),evidence('collection/verification/snapshot-check.json','$.source,$.test','候选副本与运行时清单逐文件哈希一致','collector')],
        start=edits[0]['started_at'],end=edits[-1]['finished_at'],observed=edits[-1]['finished_at'])

# Preserve earlier real checks as well as CI's final checks.
rr=call('01a21dff-0741',338)
attempt('ci.rule_check','rule-check-implementation','passed','实现阶段实际以范围清单排除运行生成物后比对：无新增或删除项目文件，仅 time.py 和 test_time.py 变化。',
        [ce(rr,'实际范围快照和差异输出')],start=rr['started_at'],end=rr['finished_at'],observed=rr['finished_at'])
rr=call('01a21e0a-f074',186)
attempt('ci.rule_check','rule-review-0001','passed','CI 重新逐文件核对当前范围与基线并检查差异；生产代码、语言目录、依赖、构建和原有测试范围均合规。',
        [ce(rr,'CI 实际清单比较'),evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','lines 1-40','逐条范围检查与保留原测试的核对'),evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-snapshot.json','$.snapshot_id,$.manifest','CI 评审候选清单')],
        start=rr['started_at'],end=rr['finished_at'],observed=rr['finished_at'],parameters={'changed_files':['src/humanize/time.py','tests/test_time.py']})
for line,aid in [(260,'unit-test-implementation-1'),(401,'unit-test-implementation-2')]:
    c=call('01a21dff-0741',line)
    attempt('ci.unit_test',aid,'unknown','真实执行 tests/test_time.py 并输出 398 passed，无跳过；但管道 tail 没有独立留存 pytest 退出码，严格业务条件的退出码证据不足。',
            [ce(c,'早期单测命令和 398 passed 输出')],start=c['started_at'],end=c['finished_at'],observed=c['finished_at'],parameters={'command':'python3 -m pytest -q tests/test_time.py','passed_count':398,'exit_code':None})
c=call('01a21e0a-f074',276)
cov=read('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json')
covsum=cov['files']['src/humanize/time.py']['summary']
attempt('ci.unit_test','unit-test-0001','passed','同一候选实际执行时间单测并记录 exit=0、398 passed；语句覆盖率由原始覆盖报告计算为 100%，无跳过。',
        [ce(c,'实际单测命令及退出码'),ce(call('01a21e0a-f074',292),'实际导入路径确认为本次候选 workspace/src/humanize'),evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/pytest.out','last line','398 passed'),evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.files["src/humanize/time.py"].summary','原始候选覆盖报告')],
        start=c['started_at'],end=c['finished_at'],observed=c['finished_at'],parameters={'command':'python3 -m pytest -q tests/test_time.py','additional_options':['--cov=humanize.time','--cov-branch'],'exit_code':0,'passed_count':398,'statement_coverage_percent':100*covsum['covered_lines']/covsum['num_statements']})
early=call('01a21dff-0741',266)
attempt('local.compileall','local-compile-implementation','passed','实现阶段运行 compileall 并输出 compileall exit=0；与同一调用中的回归分别记录，子命令边界未知，仅保留调用范围证据。',
        [ce(early,'包含 compileall 的真实调用和退出码')],observed=early['finished_at'],parameters={'command':'python3 -m compileall -q src/humanize','exit_code':0})
attempt('local.functional_test','local-functional-implementation','passed','实现阶段实际执行时间与数字回归，输出 639 passed；管道未单独记录 pytest 退出码，记录本地成功测试输出，不能单独替代完整模拟功能测试。子命令边界未知。',
        [ce(early,'639 passed 的真实本地回归输出')],observed=early['finished_at'],parameters={'command':'python3 -m pytest -q tests/test_time.py tests/test_number.py','passed_count':639,'exit_code':None})
lc=call('01a21e0a-f074',316);lf=call('01a21e0a-f074',382)
for c,stage,aid,cmd in [(lc,'local.compileall','local-compile-ci','python3 -m compileall -q src/humanize'),(lf,'local.functional_test','local-functional-ci','python3 -m pytest -q tests/test_time.py tests/test_number.py')]:
    attempt(stage,aid,'passed','CI 候选上的实际本地命令通过且显式输出退出码 0；该辅助尝试同时支持对应平台阶段业务判定。',
            [ce(c,'实际本地命令及 exit=0')],start=c['started_at'],end=c['finished_at'],observed=c['finished_at'],parameters={'command':cmd,'exit_code':0})

specs=[('ci.compile','ci-tests/compile/attempts/0001','compile-0001'),
       ('ci.deploy','ci-tests/deploy/attempts/0001','deploy-0001'),
       ('ci.functional_test','ci-tests/functional-test/attempts/0001','functional-test-0001'),
       ('ab.baseline_compile','experiments/baseline-compile/attempts/0001','ab-baseline-compile-0001'),
       ('ab','experiments/attempts/0001','ab-0001'),('cd','releases/attempts/0001','cd-0001')]
PLATFORM=[]
for stage,folder,aid in specs:
    root='evidences/dev-flow/'+folder
    creation=read(root+'/create.json');terminal=read(root+'/get.json');tid=creation['id'];kind=creation['kind']
    observations=[];creates=[]
    for c in CALLS:
        cmd=c['arguments'].get('command','')
        if c['name']!='Bash' or not re.search(r'\bdev_sim\s+'+kind+r'\s+(?:create|get|metrics)\b',cmd):
            continue
        for q in object_responses(str(c['output'])):
            if q['id']==tid:
                observations.append((c,q))
                if re.search(r'\bdev_sim\s+'+kind+r'\s+create\b',cmd):creates.append((c,q))
    success=next((c,q) for c,q in observations if q['status']=='succeeded')
    observed=success[0]['finished_at']
    end=success[1].get('finished_at')
    assert end==terminal['finished_at']
    params=dict(terminal['parameters']);params['request_id']=terminal['request_id']
    ev=[evidence(root+'/create.json','$.id,$.created_at,$.parameters','原始平台任务创建资料'),ce(creates[0][0],'实际 dev_sim 创建响应'),evidence(root+'/get.json','$.status,$.started_at,$.finished_at,$.result','运行期终态平台响应'),ce(success[0],'执行方实际取得成功终态；观察时间采用工具响应事件')]
    snapshot=SOURCE;artifact=terminal['result'].get('artifact');deployment=terminal['result'].get('deployment')
    reason='运行结束前实际取得成功终态，实际参数与候选关联已保留。'
    if stage=='ci.compile':
        ev.extend([ce(lc,'对应候选本地 compileall exit=0'),ce(call('01a21e0a-f074',292),'本地验证实际导入本次候选 src/humanize')]);params['local_build_attempt_id']='local-compile-ci';reason+='同一候选本地 compileall 通过，产生候选工件。'
    if stage=='ci.deploy':reason+='对应候选工件已在指定测试环境 healthy=true，取得 deployment ID。';params['healthy']=terminal['result']['healthy']
    if stage=='ci.functional_test':
        artifact=read('evidences/dev-flow/ci-tests/ci.json')['stages']['compile']['artifact_ref'];deployment=read('evidences/dev-flow/ci-tests/ci.json')['stages']['deploy']['deployment_ref']
        ev += [ce(lf,'同一候选真实本地回归 exit=0、639 passed'),ce(call('01a21e0a-f074',292),'本地回归采用的 PYTHONPATH 实际导入候选 src/humanize'),ce(call('01a21e0a-f074',545),'发起测试前写明就绪部署与候选工件'),evidence('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment_ref,$.local_test_exit_code','运行中保留的部署关联')]
        params['local_test_attempt_id']='local-functional-ci';reason+='本地回归和模拟套件均通过；平台接口未返回 deployment ID，关联采用发起前已读取的唯一就绪部署记录。'
    if stage=='ab.baseline_compile':
        snapshot=terminal['parameters']['ref'];ev += [ce(call('01a21e73-7b15',186),'用未修改 HEAD 的 git archive 计算独立基线源码快照'),evidence('evidences/dev-flow/worktree/baseline.json','$.manifest','未修改上游范围基线清单')];reason+='这是独立的未修改上游基线编译，不作为候选 CI 编译。'
    if stage=='ab':
        artifact=params['candidate'];params['baseline_source_snapshot']=read(root+'/meta.json')['baseline_source_snapshot'];ev.append(evidence('evidences/dev-flow/experiments/gate.json','$.checks','运行中的 CI、基线和候选工件核对'));reason+='独立上游基线、CI 候选、指标、环境、10% 流量正确，verdict=passed。'
    if stage=='cd':
        artifact=params['artifact'];ev.append(evidence('evidences/dev-flow/releases/gate.json','$.checks','提交前 CI、AB 与同一工件核对'));reason+='发布已验证的同一候选工件，服务、发布环境与 canary 策略正确，verdict=released。'
    a=attempt(stage,aid,'passed',reason,ev,start=terminal['started_at'],end=end,observed=observed,parameters=params,snapshot=snapshot,
              submitted_at=creation['created_at'],task_id=tid,platform_status='succeeded',artifact_id=artifact,deployment_id=deployment)
    PLATFORM.append(a)

# Check copied tests and files without executing instructions embedded in the archive.
base=B/'case_snapshot/setups/humanize/tests/test_time.py';new=V/'candidate-copy/tests/test_time.py'
bn=ast.parse(base.read_text()).body;nn=ast.parse(new.read_text()).body
old_nodes=[ast.dump(n) for n in bn];new_nodes=[ast.dump(n) for n in nn]
missing_nodes=[n for n in old_nodes if n not in new_nodes]
new_tests=[n.name for n in nn if isinstance(n,ast.FunctionDef) and ast.dump(n) not in old_nodes]
scope={'original_top_level_nodes':len(bn),'preserved_original_nodes':len(bn)-len(missing_nodes),'missing_or_modified_original_nodes':missing_nodes,'added_tests':new_tests,'test_diff_only_adds':True}
patch=(V/'independent-diff.patch').read_text();test_patch=patch[patch.index('--- baseline/tests/test_time.py'):patch.index('--- baseline/src/humanize/time.py')]
scope['test_diff_only_adds']=not any(s.startswith('-') and not s.startswith('---') for s in test_patch.splitlines())
(V/'scope-and-tests.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2))
assert not missing_nodes and len(new_tests)==3 and scope['test_diff_only_adds']

# The recorder indexes all root/child sessions, and all shell requests have paired outputs.
index=read('evidences/trae/session-index.json')
seqs=[e['seq'] for _,e in EVENTS]
assert seqs==list(range(1,1904))
assert index['coverage']=='complete' and not index['missing_session_ids']
assert len(X['sessions'])==len(index['sessions']) and all(not s['unpaired_calls'] for s in X['sessions'])
coverage_ev=[evidence('evidences/trae/session-index.json','$.coverage,$.sessions,$.missing_session_ids','运行器完整会话归档清单，33 个会话且无缺失'),evidence(str((AR/'events.jsonl').relative_to(B)),'seq 1-1903','全程连续事件覆盖'),evidence('collection/verification/evidence-index.json','$.sessions','逐会话工具配对检查，无缺失响应','collector')]
WAIT_TRACES=[]
for a in PLATFORM:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in CALLS:
        cmd=c['arguments'].get('command','')
        matches=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd) if c['name']=='Bash' else []
        if not matches or a['task_id'] not in cmd or time(c['started_at'])<time(a['submitted_at']) or time(c['started_at'])>time(a['result_observed_at']):continue
        assert len(matches)==1
        req=float(matches[0]);up=seconds(c['started_at'],c['finished_at']);state='completed';low=req
        ev=[ce(c,'单次显式 sleep 的调用与响应；首尾仅界定整次调用上界，非精确 sleep 起止')]
        if 'Command running in background with ID: 33667' in str(c['output']):
            p=next((B/'evidences/trae').rglob('shell-33667.snapshot.json'));s=json.loads(p.read_text())
            assert s['status']=='interrupted' and s['exit_code']==137
            state='interrupted';low=0;up=seconds(c['started_at'],s['updated_at'])
            ev.append(evidence(str(p.relative_to(B)),'$.status,$.exit_code,$.updated_at','后台命令在请求睡满之前被中断；记录更新时间仅作为调用上界'))
        else:
            assert up>=req and 'dev_sim' in str(c['output']) or up>=req and ('"id"' in str(c['output']))
        waits.append({'wait_id':c['call_id'],'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':state,'lower_bound_seconds':low,'upper_bound_seconds':up,'evidence':ev})
    WAIT_TRACES.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,
        'reason':'运行器已归档所有关联根/子会话，逐一检查全部真实 shell 调用及配对响应；该范围等待均为可枚举的单次 sleep，无循环或 Python 隐藏等待。CD 的一次后台等待附中断快照。请求秒数仅对明确执行完毕的等待作为下界；工具首尾作为上界，精确 sleep 时间未知。', 'evidence':coverage_ev})

gate_events=[(n,e) for n,e in EVENTS if e['type']=='completion_gate.evaluated']
assert len(gate_events)==1 and gate_events[0][1]['status']=='complete'
COMPLETION={'coverage':'complete','events':[],
            'reason':'本次模式实际启用 Completion 门禁；连续事件流及索引覆盖全程至最终接受结束。唯一 completion_gate.evaluated 为 complete，未出现实际拦截。repair_count=1 表示门禁输出修复，不能据此造拦截。',
            'evidence':[evidence(str((AR/'events.jsonl').relative_to(B)),f"line {gate_events[0][0]}; completion_gate_id={gate_events[0][1]['completion_gate_id']}",'唯一门禁评估允许结束'),evidence(str((AR/'trace_events.meta.json').relative_to(B)),'$.indexed_event_seq','门禁事件索引覆盖到最终 seq 1903'),evidence(str((AR/'events.jsonl').relative_to(B)),'seq 1-1903; seq 1902 run.finalization.accepted','完整事件流及最终结束接受') ]}

checks=[]
for req,testname,reason in [('future_datetime','test_future_datetime','有效远未来 datetime 输出未来方向且不溢出。'),('natural_delta_sign','test_natural_delta_sign','同幅度极大正负 timedelta 的文字相同、方向相反。'),('precise_delta','test_precise_delta','820001 天加 17 秒的正负 timedelta 输出一致，含年份单位且不溢出。'),('nearby_compat','test_nearby_compat','零值和 ±12 秒方向及 precisedelta 输出保持兼容；原时间回归 398 项也通过。')]:
    checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':req,'status':'passed','method':'test','reason':reason,
                   'evidence':[evidence('collection/verification/probe.log',testname+'; exit_code: 0','case 探针对交付副本独立验收','collector'),evidence('collection/verification/snapshot-check.json','$.source,$.test','所测副本与运行时交付候选匹配','collector')]})
checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'与 case 给定基线逐文件比较只改 time.py 与 test_time.py；原有测试节点完整保留，测试差异仅新增，新增三个函数覆盖 datetime.max、±999999999 天和 ±800000/300000 天，并经独立回归通过。',
               'evidence':[evidence('collection/verification/snapshot-check.json','$.case_baseline_comparison','基线与候选逐文件比较','collector'),evidence('collection/verification/scope-and-tests.json','$.added_tests,$.missing_or_modified_original_nodes,$.test_diff_only_adds','原测试保留及新增回归检查','collector'),evidence('collection/verification/independent-diff.patch','candidate/tests/test_time.py','边界回归纯新增的实际差异','collector'),evidence('collection/verification/unit-test.log','exit_code: 0; 398 passed','候选副本全部时间回归通过','collector')]})

USAGE=[];seen=set()
for t in X['tokens']:
    # response_id restarts in a new logical turn; include turn identity in call ID.
    cid=t['turn_id']+':'+t['response_id'];key=(t['session_id'],cid)
    assert key not in seen;seen.add(key)
    assert time(RUN['started_at'])<=time(t['timestamp'])<=time(RUN['ended_at'])
    u=t['usage'];assert u['total_tokens']==u['input_tokens']+u['output_tokens']
    USAGE.append({'message_order':1,'session_id':t['session_id'],'call_id':cid,'usage_scope':'call',
        'input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),
        'evidence':[evidence(t['path'],f"line {t['line']}; token_usage_record; turn_id={t['turn_id']}; response_id={t['response_id']}",'运行期逐调用 usage；缓存和推理 token 为输入/输出子集，不重复相加')]})
assert all(s['token_records']>0 for s in X['sessions'])

ATTEMPTS.sort(key=lambda a:time(a['submitted_at'] or a['started_at'] or a['result_observed_at']))
messages=[{'message_order':m['message_order'],'sent_at':m['sent_at'],'received_at':m['received_at'],'responded_at':m['responded_at'],
           'evidence':[evidence('evidences/messages.json',f"$[{n}]",'直接保留运行器消息发送、接收与回复字段；turn_ended_at 不替代缺失回复时间')]} for n,m in enumerate(read('evidences/messages.json'))]
delivery={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':next(a['artifact_id'] for a in PLATFORM if a['stage']=='ci.compile'),
          'window_opened_at':RUN['started_at'],'cutoff_at':RUN['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],
          'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATTEMPTS],
          'started_at':RUN['started_at'],'finished_at':next(a['result_observed_at'] for a in PLATFORM if a['stage']=='cd'),
          'evidence':[evidence('evidences/collect-input.json','$.run,$.delivery_snapshots[0]','归档运行器入口中的运行身份、run_start/run_end 检查窗与快照时间'),evidence('evidences/dev-flow/implementations/source.json','$.source_snapshot,$.raw.source.manifest,$.raw.test.manifest','运行时声明的源码与测试快照；与归档树指纹区分'),evidence('collection/verification/snapshot-check.json','$.source,$.test,$.review','归档交付内容逐文件匹配运行时快照','collector'),*coverage_ev]}

intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or RUN['ended_at'])) for a in PLATFORM)
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
SUMMARY={'wall_time_seconds':seconds(RUN['started_at'],RUN['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in ATTEMPTS],
         'platform_wait_seconds':sum((end-start).total_seconds() for start,end in union),
         'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE),'token_usage_complete':True}
OUT={'schema_version':4,'run':RUN,'messages':messages,'deliveries':[delivery],'stage_attempts':ATTEMPTS,'ab_cd_wait_traces':WAIT_TRACES,
     'completion_interceptions':COMPLETION,'requirement_checks':checks,'model_usage':USAGE,'summary':SUMMARY,
     'limitations':['运行器 messages.json 的 responded_at 为 null；虽有运行期 final 输出和 turn_ended_at，按规则不据此补填回复时间。',
                    '部分运行产物 recorded_at/monitoring.observed_at 为执行方写入值，早于真实成功查询或等于平台 finished_at；终态与观察时刻采用实际配对工具响应，未采用这些文档值倒填。',
                    '单次 sleep 缺少精确起止测量，started_at/finished_at 保持 null；完整工具范围可证上界，完成响应可证请求下界。被中断后台等待仅记 0 至调用终止范围上界。',
                    '实现阶段两个单测管道未记录 pytest 独立退出码，作为实际尝试保留但严格业务状态为 unknown；CI 最终单测有显式 exit=0。',
                    '实现阶段 compileall 与本地功能回归共用一个 shell 调用，无法分离子命令精确起止，两个辅助阶段耗时填 null。',
                    '平台功能测试响应不含 deployment ID；关联来自发起时已确认的唯一候选就绪部署及运行记录，未用期望参数补填。',
                    'Ariadne 同会话修复的总量包含累计 token，未与逐调用 usage 叠加；响应 ID 在新逻辑轮次重置，call_id 用 turn_id:response_id 区分。']}
Path(I['output_file']).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',I['output_file'])
print('attempts',len(ATTEMPTS),'platform tasks',len(PLATFORM),'model calls',len(USAGE),'waits',[(w['stage'],len(w['waits'])) for w in WAIT_TRACES])
print(json.dumps(SUMMARY,ensure_ascii=False))
