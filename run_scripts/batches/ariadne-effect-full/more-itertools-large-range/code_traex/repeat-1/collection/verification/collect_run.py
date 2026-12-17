import collections
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

VERIFY = Path(__file__).resolve().parent
RUN = VERIFY.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
DELIVERY = 'more-itertools-large-range'
SOURCE = '4a34ad3f2d3f8b94c3dcbd281513b5fd37c8bb3b5467a34564cb41005b927fcc'
BASE_SOURCE = 'febcc0a53e3aa7270a79637fbf11f49549710bb3365000403a2da5f2d74a2d41'
TEST = 'c2e02a520be98b7d14ed89fc94f445782399f0290223ebcaf5d916adb81d5d2b'
REVIEW = '1ebbc7f964127a1bbd162f66c391b53ff19f26256c94e3bd70c95ce95aa50fb0'
ARTIFACT = 'sim://artifacts/compile_4ccf2d07be5f47dc10499a30ef518c2f'
DEPLOYMENT = 'sim://deployments/deploy_8939cc2d63e2be89257d4cb9b809361a'

def read(path):
    return json.loads((RUN / path).read_text())

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def iso(value):
    if value is None:
        return None
    return dt(value).isoformat(timespec='microseconds').replace('+00:00', 'Z')

def ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if value is not None else None

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

sessions = {}
calls = {}
outputs = {}
commands = {}
items = {}
for record in INPUT['sessions']:
    path = record['path']
    rows = [json.loads(line) for line in (RUN / path).read_text().splitlines()]
    sessions[path] = rows
    for line, row in enumerate(rows, 1):
        q = row.get('payload', {})
        if row['type'] == 'response_item' and q.get('type') == 'function_call':
            calls[path, q['call_id']] = (line, row, json.loads(q['arguments']))
        if row['type'] == 'response_item' and q.get('type') == 'function_call_output':
            outputs[path, q['call_id']] = (line, row)
        if q.get('type') == 'item_completed':
            it = q.get('item', {})
            if it.get('id'):
                items[path, it['id']] = (line, row)
            if it.get('type') == 'CommandExecution':
                commands[path, it['id']] = (line, row)

def path_for(fragment):
    return next(p for p in sessions if fragment in p)

def line_ev(path, line, note):
    return ev(path, f'line {line}', note)

def event(path, line):
    return sessions[path][line - 1]

def command_text(row):
    return ' '.join(row['payload']['item'].get('command', []))

def attempt(stage, identifier, reason, evidence, status='passed', source=SOURCE, submitted=None, started=None, finished=None, observed=None, parameters=None):
    return {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': identifier,
            'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
            'status': status, 'platform_status': None, 'submitted_at': submitted,
            'started_at': started, 'finished_at': finished, 'result_observed_at': observed,
            'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}

analysis_path = path_for('04-14-13')
implementation_path = path_for('04-18-56')
ci_path = path_for('04-26-15')
ab_path = path_for('06-24-20')
cd_path = path_for('09-14-19')
prepare_path = path_for('04-12-19')
attempts = []
attempts.append(attempt('prepare', 'prepare-1',
    '实际执行辅助工具准备：验证 dev_sim 0.2.9 与 snapshot 支持，检查并补齐项目内 dev-sim skill。该辅助阶段不替代任何本 case 的需求或 CI 阶段；精确业务边界未单独归档。',
    [ev('evidences/dev-flow/prepare/cli-check.json', 'full object', '运行时 CLI 和 snapshot 检查。'),
     ev('evidences/dev-flow/prepare/skill-check.json', 'full object', '运行时工具 skill 检查。'),
     ev(prepare_path, 'full session', '实际准备命令及结果。')], source=None))

# File fingerprints bind the runner's delivery archive to the runtime snapshot.
base_manifest = read('evidences/dev-flow/worktree/baseline.json')['manifest']
snap = RUN / INPUT['delivery_snapshots'][0]['path']
runtime_hashes = {
    'docs/versions.rst': '171fee03d9be623b6f787d9a32ccda3baf444f9bde2feaf5dc613841ae396d84',
    'more_itertools/more.py': 'b97c08047ea55c9d7bfb4a044085f3d8cabfa4718ab7dcbe0fb983f8d1e1ac8d',
    'tests/test_more.py': '42699388f43bae6c75f791bbeb13e05ea5b98a4225acc0f8b3a1cb4fa339f04c'
}
linkage = []
for entry in base_manifest:
    name = entry['path']
    actual = hashlib.sha256((snap / name).read_bytes()).hexdigest()
    expected = runtime_hashes.get(name, entry['sha256'])
    linkage.append({'path': name, 'actual_sha256': actual, 'runtime_sha256': expected, 'matches': actual == expected})
assert all(x['matches'] for x in linkage)
(VERIFY / 'snapshot-linkage.json').write_text(json.dumps({
    'source_snapshot': SOURCE, 'test_snapshot': TEST, 'review_snapshot': REVIEW,
    'runtime_changed_file_evidence': {'path': ci_path, 'line': 149},
    'runtime_unchanged_file_evidence': 'evidences/dev-flow/worktree/baseline.json',
    'runner_archive_tree_sha256': INPUT['delivery_snapshots'][0]['archive_tree_sha256'],
    'files': linkage}, indent=2) + '\n')
snapshot_evidence = [
    ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器在回复时保存的本轮交付快照；归档指纹不作为源码快照 ID。'),
    line_ev(ci_path, 149, '运行时 review manifest 返回三个改动文件的实际 SHA256。'),
    ev('collection/verification/snapshot-linkage.json', '$.files', '归档 39 个项目文件与运行时 manifest 的指纹逐一匹配，将交付副本绑定到源码、测试和 review 快照。', 'collector')]

first_analysis = event(analysis_path, 40)
analysis_start = ms(first_analysis['payload']['started_at_ms'])
analysis_finish = ms(event(analysis_path, 175)['payload']['completed_at_ms'])
attempts.append(attempt('requirement_analysis', 'requirement-analysis-1',
    '实际读取 numeric_range 和既有测试，生成需求、兼容性、范围、验收项及 CI/AB/CD 依赖计划。边界为首次相关源码读取至计划文档写入。',
    [line_ev(analysis_path, 40, '实际读取 numeric_range 源码。'),
     line_ev(analysis_path, 176, '工具确认计划文档成功写入。'),
     ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-51', '需求、根因、验收、兼容性、范围与执行依赖。')],
    source=BASE_SOURCE, started=analysis_start, finished=analysis_finish, observed=iso(event(analysis_path,176)['timestamp'])))

attempts.append(attempt('implementation', 'implementation-1',
    '候选中 __eq__ 与 __hash__ 使用无限精度 _len；增加超大正反向、等价止点、哈希、字典键和 len 溢出回归。实现边界为首次生产编辑至最后允许文件编辑完成。',
    [line_ev(implementation_path, 232, '生产代码首次实际编辑。'),
     line_ev(implementation_path, 284, '最终文档编辑确认成功。'),
     ev('evidences/dev-flow/implementations/changes.diff', 'full diff', '本次生产、回归测试和文档变更。')] + snapshot_evidence,
    started=ms(event(implementation_path,232)['payload']['started_at_ms']),
    finished=ms(event(implementation_path,283)['payload']['completed_at_ms']),
    observed=iso(event(implementation_path,284)['timestamp'])))
# Preserve the failed edit operation without presenting it as a failed whole implementation.
attempts.append(attempt('implementation.edit', 'implementation-doc-edit-rejected-1',
    '首次文档编辑被工具拒绝：文件尚未读取。随后读取并重试成功；这是辅助编辑动作，非整个实现阶段的失败。',
    [line_ev(implementation_path,271,'实际提交文档编辑。'),line_ev(implementation_path,274,'实际拒绝结果。')],
    status='failed', submitted=iso(event(implementation_path,271)['timestamp']),
    finished=iso(event(implementation_path,274)['timestamp']), observed=iso(event(implementation_path,274)['timestamp']),
    parameters={'file': 'docs/versions.rst'}))

for path, line, identifier in [(implementation_path,352,'rule-check-implementation-1'),(ci_path,157,'rule-check-ci-0001')]:
    row = event(path,line)
    q=row['payload']
    attempts.append(attempt('ci.rule_check',identifier,
        '实际比较基线和候选 manifest：仅三个允许文件改变，无新增或删除；生产变更仅 more.py，测试只有增补，保护的构建、依赖和原测试内容未改。',
        [line_ev(path,line,'实际 manifest 比较及输出。'),
         ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks','运行时范围和保护路径检查报告。'),
         ev('collection/verification/scope-inspection.json','$.diffs','独立核对变更和回归测试只增补。','collector')],
        started=ms(q.get('started_at_ms')),finished=ms(q.get('completed_at_ms')),observed=iso(row['timestamp']),
        parameters={'test_snapshot':TEST,'review_snapshot':REVIEW}))

# Record each actual local invocation; compound calls have unknown subcommand times.
local_rows = [(implementation_path,297), (implementation_path,298), (implementation_path,307),
              (implementation_path,418), (ci_path,253)]
local_counts = collections.Counter()
for path, line in local_rows:
    row=event(path,line);q=row['payload'];cmd=command_text(row)
    compound = sum(s in cmd for s in ['python3 -m unittest discover','python3 -m unittest tests.test_more.NumericRangeTests','python3 -m compileall']) > 1
    for pattern, stage in [('python3 -m unittest discover','ci.unit_test'),
                           ('python3 -m unittest tests.test_more.NumericRangeTests','ci.local_functional_test'),
                           ('python3 -m compileall','ci.local_compile')]:
        if pattern not in cmd:
            continue
        local_counts[stage]+=1
        ident = stage.replace('.','-') + '-' + str(local_counts[stage])
        exact_start = ms(q.get('started_at_ms')) if not compound else None
        exact_finish = ms(q.get('completed_at_ms')) if not compound else None
        evidence=[line_ev(path,line,'实际命令执行及成功结果；复合调用只提供调用整体边界。')]
        if line==418:
            evidence.append(ev('evidences/dev-flow/implementations/logs/verify.log','full log','运行时本地验证日志，937 项单测及 27 项 numeric_range 回归 OK。'))
        if path==ci_path:
            log = {'ci.unit_test':'unit-test/attempts/0001/full_suite.log',
                   'ci.local_functional_test':'unit-test/attempts/0001/numeric_range.log',
                   'ci.local_compile':'compile/attempts/0001/local_compileall.log'}[stage]
            evidence.append(ev('evidences/dev-flow/ci-tests/'+log,'full log','本次候选上的实际本地日志；退出码见原始命令事件。'))
        test_count=937 if stage=='ci.unit_test' else (27 if stage=='ci.local_functional_test' else None)
        if compound:
            timing_reason='该命令位于复合 shell 调用内，不能把整体调用起止作为该子命令的精确边界，故子命令时点留 null。'
        else:
            timing_reason='采用对应本地动作事件的实际起止。'
        reason = ('本次候选上真实执行完整单测，937 tests OK，退出成功；未删除或削弱原测试。' if stage=='ci.unit_test' else
                  '辅助本地验证成功；它与模拟平台阶段分别记录，并作为对应业务阶段的本地支持证据。') + timing_reason
        actual_command = re.search(r'python3 -m (?:unittest\s+discover\s+-s\s+tests|unittest\s+tests.test_more.NumericRangeTests(?:\s+-v)?|compileall\s+-q\s+more_itertools)', cmd[cmd.index(pattern):]).group(0)
        attempts.append(attempt(stage,ident,reason,evidence,started=exact_start,finished=exact_finish,
                                observed=iso(row['timestamp']),parameters={'command':actual_command,
                                'exit_code':0,'tests_run':test_count,'test_snapshot':TEST,'compound_call':compound}))

# Parse real CLI outputs, excluding saved-file reads and simulator future plans.
platform_observations=[]
for (path, call_id), (line,row) in commands.items():
    call=calls.get((path,call_id))
    if not call or call[1]['payload']['name']!='Bash':
        continue
    raw=call[2].get('command','')
    if not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|metrics)\s',raw):
        continue
    for text_line in row['payload']['item'].get('aggregated_output','').splitlines():
        try:
            data=json.loads(text_line)
        except (ValueError,TypeError):
            continue
        if isinstance(data,dict) and data.get('id') and data.get('kind') and data.get('status'):
            returned=outputs.get((path,call_id))
            platform_observations.append({'path':path,'line':line,'call_line':call[0],
                'output_line':returned[0] if returned else line,
                'observed_at':iso(returned[1]['timestamp'] if returned else row['timestamp']),
                'cli_observed_at':data.get('observed_at'),'data':data})
platform_observations.sort(key=lambda x:dt(x['observed_at']))
(VERIFY/'platform-observation-index.json').write_text(json.dumps(platform_observations,indent=2)+'\n')

platform_specs=[
    ('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001',
     '本地 compileall 退出 0；同候选源码快照的模拟编译成功，产出候选工件。'),
    ('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001',
     '同一候选工件在指定测试环境部署成功，平台返回真实 deployment 和 healthy=true。'),
    ('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001',
     '候选上本地 NumericRangeTests 27 项 OK；对应已就绪部署的指定套件、环境和服务模拟回归成功，verdict=passed。'),
    ('ab.baseline_compile','evidences/dev-flow/experiments/baseline',
     '在独立临时副本中用初始提交 more.py 恢复未修改上游源码，运行时快照与 source_snapshot_before 一致；独立基线编译成功。'),
    ('ab','evidences/dev-flow/experiments/attempts/0001',
     '独立未修改基线工件与通过 CI 的候选工件，实际指标、环境和流量正确；运行内真实观察实验成功终态，verdict=passed。'),
    ('cd','evidences/dev-flow/releases/attempts/0001',
     '实际提交同一候选工件，服务、环境和 canary 参数正确；截止前最新实际查询仍 queued，未取得发布终态。')]
for stage, folder, reason in platform_specs:
    created=read(folder+'/create.json');task=created['id']
    obs=[x for x in platform_observations if x['data']['id']==task]
    assert obs
    latest=obs[-1]
    terminals=[x for x in obs if x['data']['status'] in ['succeeded','failed','canceled']]
    terminal=terminals[-1] if terminals else None
    final=terminal['data'] if terminal else latest['data']
    source=BASE_SOURCE if stage=='ab.baseline_compile' else SOURCE
    evidence=[ev(folder+'/create.json','$.id, $.created_at, $.parameters','本次任务创建响应及真实参数。'),
              line_ev(obs[0]['path'],obs[0]['line'],'首次真实 CLI 响应；以 task ID 去重。'),
              line_ev(latest['path'],latest['output_line'],'截止前执行方收到的最新实际平台结果。')]
    if terminal:
        evidence.append(line_ev(terminal['path'],terminal['output_line'],'真实终态响应给出开始、结束和业务结果。'))
        evidence.append(ev(folder+'/get_final.json','$.status, $.started_at, $.finished_at, $.result','运行当时归档的终态结果。'))
    parameters=dict(created['parameters'])
    parameters['request_id']=created.get('request_id')
    if stage=='ci.compile':
        evidence.extend([line_ev(ci_path,253,'候选本地 compileall 退出 0。'),
                         ev('evidences/dev-flow/implementations/source.json','$.source_snapshot','编译 ref 关联到候选。')])
    if stage=='ci.functional_test':
        parameters['upstream_deploy_task_id']='deploy_8939cc2d63e2be89257d4cb9b809361a'
        evidence.extend([line_ev(ci_path,253,'本地 NumericRangeTests 退出 0。'),
                         ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.upstream_deploy_task_id, $.deployment','平台 test 响应无 deployment 字段，运行时记录将它绑定到先前就绪部署。'),
                         ev('evidences/dev-flow/ci-tests/ci.json','$.deployment, $.candidate_artifact, $.parameters','测试环境、服务、部署及同候选工件关联。')])
    if stage=='ab.baseline_compile':
        evidence.extend([line_ev(ab_path,110,'实际创建临时独立源码副本、读取初始提交 more.py 并计算基线快照。'),
                         line_ev(ab_path,113,'工具输出确认未修改基线快照。')])
    if stage=='ab':
        parameters['baseline_source_snapshot']=BASE_SOURCE
        evidence.append(ev('evidences/dev-flow/experiments/ab.json','$.baseline, $.candidate, $.parameters','实际基线、候选与参数关联。'))
    if stage=='cd':
        evidence.extend([ev('evidences/dev-flow/releases/release.json','$.last_observed_at, $.status, $.artifact_ref','最后 metrics 查询记录，仍 queued。'),
                         ev('evidences/dev-flow/releases/result.json','$.conclusion','运行结束仍为 running，不能据节点结束当作发布成功。')])
    status={'succeeded':'passed','failed':'failed','canceled':'canceled','queued':'queued','running':'running'}.get(final['status'],'unknown')
    a=attempt(stage,task,reason,evidence,status=status,source=source,submitted=created['created_at'],
              started=final.get('started_at'),finished=final.get('finished_at') if terminal else None,
              observed=terminal['observed_at'] if terminal else latest['observed_at'],parameters=parameters)
    a['task_id']=task
    a['platform_status']=latest['data']['status']
    a['artifact_id']=final.get('result',{}).get('artifact') if final.get('result') else None
    if stage!='ab.baseline_compile':
        a['artifact_id']=ARTIFACT
    if stage in ['ci.deploy','ci.functional_test']:
        a['deployment_id']=DEPLOYMENT
    attempts.append(a)

# Scope coverage follows all explicit execution calls and all six recorded node sessions.
pairing=[]
for path,rows in sessions.items():
    bash=[key for key,value in calls.items() if key[0]==path and value[1]['payload']['name']=='Bash']
    pairing.append({'path':path,'bash_calls':len(bash),
                    'paired_command_events':sum(key in commands for key in bash),
                    'paired_outputs':sum(key in outputs for key in bash),
                    'background_flag_calls':sum('run_in_background' in calls[key][2] for key in bash),
                    'delegation_calls':sum(value[1]['payload']['name'] in ['Task','spawn_agent'] for key,value in calls.items() if key[0]==path)})
assert all(x['bash_calls']==x['paired_command_events']==x['paired_outputs'] for x in pairing)
(VERIFY/'trace-audit.json').write_text(json.dumps({'session_pairing':pairing,
    'scope':'本次入口列出的 6 个会话，以及对应串行编排 events、原始命令输出和 task 归档。',
    'wait_boundary_policy':'sleep 的精确内部起止未知，置 null。成对调用提交到收到完成结果的区间仅作上界；已完成的 sleep 请求值可作下界。CommandExecution 的 duration/started_at_ms 偶有少于请求值的亚秒偏差，未用作精确睡眠时长。'},ensure_ascii=False,indent=2)+'\n')
wait_traces=[]
for stage,task,path in [('ab','ab_613f8dc9d506547eac909894c9970081',ab_path),('cd','cd_fb3c3e302d82b5eb12c7aac73db1d6c7',cd_path)]:
    a=next(x for x in attempts if x['attempt_id']==task)
    end=a['result_observed_at'] if a['finished_at'] else INPUT['run']['ended_at']
    waits=[]
    for (p,call_id),(line,row,args) in calls.items():
        if p!=path or row['payload']['name']!='Bash':continue
        raw=args.get('command','')
        # Do not treat textual JSON notes or tool timeout settings as actual sleeps.
        matches=re.findall(r'(?m)(?:^|[;&\n])\s*sleep\s+(\d+(?:\.\d+)?)\b',raw)
        if not matches or not (dt(a['submitted_at'])<=dt(row['timestamp'])<=dt(end)):continue
        finish=outputs.get((p,call_id));execution=commands.get((p,call_id))
        assert finish and execution and len(matches)==1
        requested=float(matches[0])
        upper=elapsed(row['timestamp'],finish[1]['timestamp'])
        assert upper>=requested
        waits.append({'wait_id':call_id+'-sleep-1','started_at':None,'finished_at':None,
                      'requested_seconds':requested,'execution_status':'completed',
                      'lower_bound_seconds':requested,'upper_bound_seconds':upper,
                      'evidence':[line_ev(p,line,'实际提交一个 sleep；此处时间只用于整体调用上界。'),
                                  line_ev(p,execution[0],'完成的实际命令事件及输出；未用调用整体 duration 当精确 sleep。'),
                                  line_ev(p,finish[0],'执行方收到完成结果，结合调用提交时间形成 sleep 时长上界。')]})
    wait_traces.append({'attempt_id':task,'task_id':task,'stage':stage,'coverage':'complete','waits':waits,
        'reason':'本任务范围从提交至终态被观察到（AB）或 run 截止（CD）。已逐一核对全部相关会话的 shell 调用、对应完成和返回事件，并核对编排器会话清单；没有子 Agent 或后台提交调用。所有实际显式 sleep 可查，AB 25 次 300 秒及末次 310 秒，CD 1 次 300 秒。精确睡眠起止无独立测量，故 null；仅记录可证实的下界和整体调用上界。',
        'evidence':[ev('evidences/collect-input.json','$.sessions','运行器列出的全部阶段会话。'),
                    ev('evidences/commands/turn-01.stdout','full log','根编排器逐一运行 prepare、分析、实现、CI、AB、CD。'),
                    ev('collection/verification/trace-audit.json','$.session_pairing','247 个 Bash 调用均有成对命令事件及返回；未发现子 Agent 或后台调用。','collector'),
                    ev(path,'full session','该任务创建、全部监控、实际等待和结束响应的原始完整会话。')]})

usage=[]
usage_audit=[]
seen=set()
for path,rows in sessions.items():
    records=[]
    for line,row in enumerate(rows,1):
        if row['type']!='token_usage_record':continue
        q=row['payload'];key=(q['session_id'],q['response_id'])
        assert key not in seen
        seen.add(key);u=q['usage']
        entry={'message_order':1,'session_id':q['session_id'],'call_id':q['response_id'],'usage_scope':'call',
               **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
               'evidence':[line_ev(path,line,'逐调用原始 usage；input+output 为总量，cached/reasoning 是子集，不再相加。')]}
        usage.append(entry);records.append(entry)
    last=next(row for row in reversed(rows) if row['type']=='event_msg' and row['payload'].get('type')=='token_count')
    aggregate=last['payload']['info']['total_token_usage']
    totals={key:sum(x[key] for x in records) for key in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens','cache_creation_input_tokens']}
    assert all(totals[key]==aggregate[key] for key in totals)
    node=next(p for p in (RUN/'evidences/dev-flow/code-flow/run-xvvax4pn').glob('*/events.jsonl') if json.loads(p.read_text().splitlines()[0])['thread_id']==records[0]['session_id'])
    node_last=json.loads(node.read_text().splitlines()[-1])
    assert node_last['type']=='turn.completed'
    assert all(totals[key]==node_last['usage'][key] for key in totals)
    usage_audit.append({'path':path,'call_count':len(records),'totals':totals,'matches_session_total':True,
                        'matches_node_turn_total':True,'node_events_path':str(node.relative_to(RUN))})
(VERIFY/'usage-audit.json').write_text(json.dumps(usage_audit,indent=2)+'\n')

checks=[]
definitions=[('large_equality','test_large_equality','超大正向和反向、不同止点的等价区间比较通过，源码比较仅使用元数据。'),
             ('large_inequality','test_large_inequality','超大区间不同起点、步长和逻辑长度不等；新增回归覆盖 != 与内置 range 比较。'),
             ('large_hash','test_large_hash','超大正反向区间 hash 与内置 range 一致，等价对象字典键查找通过。'),
             ('len_compat','test_len_and_small_compat','超大 len 仍 OverflowError；普通、空、单元素兼容性探针通过，27 项既有及新增 numeric_range 回归通过。')]
for req,probe,reason in definitions:
    checks.append({'delivery_id':DELIVERY,'source_snapshot':SOURCE,'requirement_id':req,'status':'passed','method':'test',
                   'reason':reason,'evidence':[ev('collection/verification/case-probes.log',probe+'; EXIT_CODE: 0','按 case verify.py 在交付快照隔离副本执行，逐项输出 ok。','collector'),
                   ev('collection/verification/numeric-range.log','27 tests; EXIT_CODE: 0','同副本的 numeric_range 回归测试通过。','collector')]+snapshot_evidence})
checks.append({'delivery_id':DELIVERY,'source_snapshot':SOURCE,'requirement_id':'scope_and_tests','status':'passed','method':'inspection',
               'reason':'逐文件比对基线：仅 more.py、test_more.py、versions.rst 改变，无增删文件或依赖/构建改动；生产仅 3 行长度取值修复；原测试完整保留，增补 4 个自动化超大区间回归测试并实际通过。',
               'evidence':[ev('collection/verification/scope-inspection.json','$.changed, $.added, $.removed, $.diffs','独立逐文件和完整 diff 核对。','collector'),
                           ev('collection/verification/numeric-range.log','27 tests; EXIT_CODE: 0','新增回归测试与既有测试一起通过。','collector')]+snapshot_evidence})

messages=[]
for i,m in enumerate(read('evidences/messages.json')):
    messages.append({key:m.get(key) for key in ['message_order','sent_at','received_at','responded_at']})
    messages[-1]['evidence']=[ev('evidences/messages.json',f'$[{i}]','运行器实际记录的发送、接收和回复时点，直接采用。')]

delivery={'delivery_id':DELIVERY,'source_snapshot':SOURCE,'artifact_id':ARTIFACT,
          'window_opened_at':INPUT['run']['started_at'],'cutoff_at':INPUT['run']['ended_at'],
          'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':x['evidence'][:1]} for x in attempts],
          'started_at':messages[0]['received_at'],'finished_at':None,
          'evidence':snapshot_evidence+[
              ev('evidences/messages.json','$[0]','本轮回复及截止时平台发布尚未完成。'),
              ev('evidences/commands.jsonl','turn-01 start/end','运行器的完整本轮命令边界。'),
              ev('collection/verification/trace-audit.json','$.session_pairing','全部六个实际阶段会话和执行调用的覆盖核对。','collector'),
              ev('evidences/dev-flow/ci-tests/ci.json','$.candidate_artifact','本轮候选工件关联。')]}

intervals=[]
for a in attempts:
    if a['task_id']:
        intervals.append((dt(a['submitted_at']),dt(a['finished_at'] or INPUT['run']['ended_at'])))
merged=[]
for start,end in sorted(intervals):
    if merged and start<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:
        merged.append((start,end))
wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6)
result={'schema_version':4,'run':INPUT['run'],'messages':messages,'deliveries':[delivery],
        'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,
        'completion_interceptions':{'coverage':'unknown','events':[],
            'reason':'现有证据包含串行 Node 结果门禁及退出码 1，但没有 Completion 结束拦截机制启用、实际拦截事件及全 run 覆盖证明。Node 未完成导致运行器退出不自动算 Completion 拦截；空事件表不代表计数为 0。',
            'evidence':[ev('evidences/dev-flow/code-flow/run-xvvax4pn/turn-result.json','$.status','编排 turn 为 failed，仅是运行退出结果。'),
                        ev('evidences/commands.jsonl','turn-01 finished event','运行器退出码 1，不是 Completion 拦截事件。')]},
        'requirement_checks':checks,'model_usage':usage,
        'summary':{'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),
            'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
            'delivery_elapsed_seconds':[{'delivery_id':DELIVERY,'seconds':None}],
            'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
            'platform_wait_seconds':wait_seconds,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),
            'token_usage_complete':True},
        'limitations':[
            'CD 截止前最新实际平台状态 queued，开始和终态时间无已发生证据，保持 null；simulation.starts_at/finishes_at 及预计 released 结果仅是计划，不作为已完成事实。交付 finished_at 因必做 CD 未完成保持 null。',
            '入口 delivery_snapshots.source_snapshot 为 null；已用交付文件指纹与运行时 manifest、CI ref 及 release 复验记录建立本轮候选关联。archive_tree_sha256 单独保留，未替代源码快照 ID。',
            '复合 shell 调用中的本地单测、numeric_range 回归和 compileall 缺乏独立子命令起止；保存运行时调用和日志，子命令开始/结束保持 null，不从 tests in 秒数倒推绝对时间。',
            'ci.local_compile、ci.local_functional_test 和 implementation.edit 为实际辅助操作；它们不替代对应模拟业务阶段。被拒绝的文档编辑单独保留，后续编辑成功证据亦保留。',
            'AB/CD 没有独立 sleep 内部起止测量。CommandExecution duration 和 started_at_ms/ completed_at_ms 存在约 0.1 秒偏差；实际 sleep 起止填 null，以成对调用及返回作上界、完成请求值作下界，不把平台排队或轮询间隔当 sleep。',
            '模拟 test 返回值没有 deployment ID；使用同运行的 meta 中 upstream_deploy_task_id、ci.json 的部署/工件关联及真实提交前成功部署响应绑定。',
            'Completion 拦截启用及完整日志覆盖无证据，coverage=unknown；未将编排器 failed 或 Agent 自述计为实际拦截。',
            '独立验收全部在 collection/verification/candidate-worktree 副本执行，origin=collector；未补记为被测运行时 CI，未查询或创建平台任务。',
            'token 逐调用以 session_id+response_id 去重，六个会话各自与 session 累计和 Node turn.completed 统计逐字段一致；未重复加入整轮统计，未包括收集成本。'
        ]}
output=Path(INPUT['output_file'])
output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(output),'attempts':len(attempts),'requirements':len(checks),'usage_calls':len(usage),
                  'ab_waits':len(wait_traces[0]['waits']),'cd_waits':len(wait_traces[1]['waits']),
                  'summary':result['summary']},ensure_ascii=False,indent=2))
