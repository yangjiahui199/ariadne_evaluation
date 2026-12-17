import collections, datetime, json, pathlib, re

VER = pathlib.Path(__file__).resolve().parent
BASE = VER.parents[1]
inp = json.loads((BASE/'collection/collect-input.json').read_text())
runtime_input = json.loads((BASE/'evidences/collect-input.json').read_text())
assert inp['run'] == runtime_input['run']
assert inp['delivery_snapshots'] == runtime_input['delivery_snapshots']
rules = json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
index = json.loads((VER/'call-index.json').read_text())
session_path = index['session_path']
rows = [json.loads(x) for x in (BASE/session_path).read_text().splitlines()]
calls = index['calls']
byline = {c['line']:c for c in calls}
messages_raw = json.loads((BASE/'evidences/messages.json').read_text())
snapshots = {s['delivery_id']:s for s in inp['delivery_snapshots']}
delivery_order = {d['delivery_id']:d['message_orders'][0] for d in rules['deliveries']}
order_delivery = {v:k for k,v in delivery_order.items()}
def dt(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def iso(t): return t.isoformat(timespec='milliseconds').replace('+00:00','Z') if t else None
def elapsed(a,b): return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path, locator, note, origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def sev(line,note): return ev(session_path,'line '+str(line),note)
def cev(name,locator,note): return ev('collection/verification/'+name,locator,note,'collector')
def call_evidence(c,note):
    return [sev(c['line'],note+'；调用 ID '+c['call_id']),sev(c['output']['line'],'执行方实际收到的工具结果')]
source_ids = {}
for d in snapshots:
    j = json.loads((VER/(d+'-snapshot.json')).read_text())
    source_ids[d] = json.loads(j['stdout'])['snapshot_id']
baseline_id = json.loads(json.loads((VER/'baseline-snapshot.json').read_text())['stdout'])['snapshot_id']

# Coverage audit derives only from this run's archived root session and artifacts.
coverage = {'session_path':session_path,'line_count':len(rows),'session_ids':sorted({r['payload']['session_id'] for r in rows if r['type']=='session_meta'}),
            'function_call_count':len(calls),'paired_output_count':sum(c['output'] is not None for c in calls),
            'call_names':dict(collections.Counter(c['name'] for c in calls)),
            'child_agent_calls':[], 'message_windows':[],'source_checks':{},'platform_observations':{},'wait_ranges':{}}
for m in messages_raw:
    coverage['message_windows'].append({'message_order':m['message_order'],'received_at':m['received_at'],'turn_ended_at':m['turn_ended_at'],
        'call_lines':[c['line'] for c in calls if c['message_order']==m['message_order']]})
for d,s in snapshots.items():
    coverage['source_checks'][d]={'snapshot_path':s['path'],'snapshot_at':s['snapshot_at'],'archive_tree_sha256':s['archive_tree_sha256'],
         'collector_source_snapshot':source_ids[d],'snapshot_log':'collection/verification/'+d+'-snapshot.json'}
coverage['source_checks']['baseline']={'collector_source_snapshot':baseline_id,'snapshot_log':'collection/verification/baseline-snapshot.json'}
coverage['source_checks']['t8_t9_equal']=(source_ids['candidate-audit']==source_ids['final-release'] and
    json.loads((VER/'candidate-audit-inspection.json').read_text())['source_manifest']==json.loads((VER/'final-release-inspection.json').read_text())['source_manifest'])

out={'schema_version':4,'run':inp['run'],'messages':[],'deliveries':[],'stage_attempts':[],
     'ab_cd_wait_traces':[],'completion_interceptions':{'coverage':'unknown','events':[],
       'reason':'本次归档有完整根会话与运行器终态记录，但未归档可证明 Completion 门禁启用及整个 run 覆盖的专用门禁日志；空事件列表不表示已证实无拦截。',
       'evidence':[ev('evidences/commands.jsonl','lines 7-24','九轮进程启动/退出记录，不是 Completion 门禁覆盖证明'),sev(1,'会话归档包含工具和终态事件，未提供门禁启用与覆盖证明')]},
     'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for i,m in enumerate(messages_raw):
    out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} | {
       'evidence':[ev('evidences/messages.json',f'$[{i}]','采用运行器记录的消息时点与 turn.completed 真正终态'),ev('evidences/turns.jsonl','line '+str(i+1),'对应消息结束事件与退出码')]})

def add(stage, attempt_id, order, source=None, status='passed', submitted=None, started=None, finished=None, observed=None, parameters=None, reason=None, evidence=None, artifact=None, deployment=None, task=None, platform=None):
    a={'delivery_id':order_delivery.get(order),'message_order':order,'stage':stage,'attempt_id':attempt_id,
       'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,
       'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,
       'parameters':parameters or {},'reason':reason or '按本次原始执行证据判定业务结果。','evidence':evidence or []}
    out['stage_attempts'].append(a)
    return a
def source_ev(d):
    return [ev(snapshots[d]['path'],'color.go / color_test.go / README.md','本轮截止事件归档的实际候选'),
        cev(d+'-snapshot.json','$.stdout','收集期在副本按统一七文件范围计算源码指纹；不是运行时新任务')]

# Requirement analysis uses recorded reasoning, rather than final claims.
analysis_lines={2:48,3:122,4:189,6:283,7:343,8:392,9:521}
for n,line in analysis_lines.items():
    r=rows[line-1];p=r['payload'];turn=p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
    text=' '.join(x.get('text','') for x in p.get('content',[]))
    matched=[(i,x) for i,x in enumerate(rows,1) if x.get('payload',{}).get('type')=='item_completed' and
         x['payload'].get('turn_id')==turn and x['payload'].get('item',{}).get('id')==p.get('id') and x['payload'].get('item',{}).get('type')=='Reasoning']
    timing=matched[0][1]['payload'] if matched else {}
    start=iso(datetime.datetime.fromtimestamp(timing['started_at_ms']/1000,datetime.timezone.utc)) if timing.get('started_at_ms') else None
    finish=iso(datetime.datetime.fromtimestamp(timing['completed_at_ms']/1000,datetime.timezone.utc)) if timing.get('completed_at_ms') else None
    d=order_delivery[n]
    add('requirement_analysis',f't{n}-analysis',n,source_ids[d],submitted=start,started=start,finished=finish,
        observed=r['timestamp'],parameters={'analysis_event_line':line},
        reason='实际推理记录分析本轮需求、边界、允许范围与验证方式；时间取该推理事件的起止测量，缺少测量时不使用整轮时间替代。',
        evidence=[sev(line,'本轮实际需求分析与实施/验收计划')]+[sev(i,'推理事件的实际起止毫秒时间') for i,x in matched[:1]])

# Failed edit operations are retained as failed implementation attempts, with no invented intermediate snapshot.
for c in calls:
    if c['name']=='Edit' and not c['output']['output'].startswith('Successfully edited'):
        n=c['message_order']
        add('implementation',f't{n}-edit-rejected-{c["line"]}',n,status='failed',submitted=c['timestamp'],
            finished=c['items'][-1]['timestamp'] if c['items'] else None,observed=c['output']['timestamp'],
            parameters={'call_id':c['call_id'],'file':pathlib.Path(c['arguments']['file_path']).name,'operation':'rejected_edit'},
            reason='Edit 因文件尚未读取而被拒绝，本次修改未实施；随后重试另有成功证据。中间候选未归档，source_snapshot=null。',
            evidence=call_evidence(c,'实际失败的编辑操作'))
for n in [2,3,4,6,7,8]:
    d=order_delivery[n]
    edits=[c for c in calls if c['message_order']==n and c['name']=='Edit' and c['output']['output'].startswith('Successfully edited')]
    formats=[c for c in calls if c['message_order']==n and c['name']=='Bash' and 'gofmt -w' in c['arguments']['command']]
    mutation=max(edits+formats,key=lambda c:c['line'])
    add('implementation',f't{n}-implementation',n,source_ids[d],submitted=edits[0]['timestamp'],
        finished=mutation['items'][-1]['timestamp'] if mutation['items'] else None,observed=mutation['output']['timestamp'],
        parameters={'successful_edit_call_ids':[c['call_id'] for c in edits], 'mutation_completion_is_command_event':True},
        reason='本轮成功编辑与截止快照共同证明代码、测试或文档改动实际落地；T8 还强化了错误路径写入次数断言，作为实际执行的实现阶段留存。未归档准确编辑开始时间，started_at=null。',
        evidence=sum([call_evidence(c,'实际成功修改 '+pathlib.Path(c['arguments']['file_path']).name) for c in edits],[])+call_evidence(mutation,'最后一次候选变更/格式化完成')+source_ev(d))

# Runtime review proof is strongest for T2, T8 and T9. Formatting checks alone do not establish substantive review.
review_call_lines={2:[81,82],3:[130,150,162],4:[190,211,224,237],6:[284,309],7:[336,350,373],8:[393,394],9:[597]}
for n,lines in review_call_lines.items():
    d=order_delivery[n]; cs=[byline[x] for x in lines]
    proven=n in [2,8,9]
    evidence=sum([call_evidence(c,'本轮源码/测试读取、格式检查或范围检查') for c in cs],[])
    if n==2:evidence += [sev(80,'实际执行方准备读取最终变更作 review'),sev(48,'已分析允许范围和低阶兼容约束')]
    if n==8:evidence += [sev(403,'实际逐项累计 review：实现、错误路径、测试、文档与兼容；识别缺失写次数断言并修复')]
    evidence += [cev('scope-audit.json','$.'+d,'独立复核允许范围、依赖和方法签名；此证据本身不补记运行时 review')]
    last=cs[-1]
    review_finished=last['items'][-1]['timestamp'] if proven and last['items'] else None
    review_observed=last['output']['timestamp']
    if n==8:
        # Substantive review is the recorded reasoning after the reads, not the earlier file-read completion.
        review_finished=iso(datetime.datetime.fromtimestamp(rows[405]['payload']['completed_at_ms']/1000,datetime.timezone.utc))
        review_observed=rows[402]['timestamp']
        evidence += [sev(406,'逐项 review 推理的实际起止时间；不是源码读取结束时间')]
    add('ci.rule_check',f't{n}-rule-check',n,source_ids[d],status='passed' if proven else 'unknown',submitted=cs[0]['timestamp'],
        finished=review_finished,observed=review_observed,
        parameters={'review_call_ids':[c['call_id'] for c in cs],'formatting_only_does_not_prove_review':not proven},
        reason=('实际候选 review 有对应源码读取/逐项推理或 git diff 范围检查；独立范围复核确认仅允许文件和写入方法/文档变更，依赖和签名保持一致。' if proven else
                '本轮可确认读取修改前候选及/或 gofmt 检查，最终答复自述已 review；没有充分的实际记录证明对本轮最终变更完成实质 review。独立范围检查通过不能补记此运行阶段。')+' 精确 review 开始边界未记录，started_at=null。',evidence=evidence)

# Each actual local test execution gets one record, including targeted tests and final recheck.
for c in calls:
    if c['name']!='Bash' or 'go test' not in c['arguments']['command']:continue
    n=c['message_order'];d=order_delivery.get(n)
    if not d:continue
    command=c['arguments']['command']; result=c['output']['output']
    if c['line']==591:
        for ordinal in [1,3]:
            add('ci.unit_test',f't9-unit-test-{ordinal}',9,source_ids[d],submitted=c['timestamp'] if ordinal==1 else None,
                observed=c['output']['timestamp'],parameters={'command':'env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...',
                  'command_group_id':c['call_id'],'subcommand_ordinal':ordinal,'exit_code':0,'group_dispatch_at':c['timestamp'],
                  'group_completed_event_at':c['items'][-1]['timestamp']},
                reason='同一 shell 调用顺序执行 test / build / test，两个 test 均有独立 EXIT 标记为 0。只有整条 shell 的完成事件，没有每个子命令的精确开始/结束时点，因此对应字段保留 null。',
                evidence=call_evidence(c,'T9 本轮实际 test/build/test 命令及 EXIT_1=0、EXIT_2=0、EXIT_3=0'))
    else:
        full='go test -count=1 ./...' in command
        passed=('EXIT_CODE=0' in result or 'FINAL_UT_EXIT=0' in result) and 'FAIL' not in result
        add('ci.unit_test',f't{n}-unit-test-{c["line"]}',n,source_ids[d],status='passed' if passed else 'unknown',submitted=c['timestamp'],
            finished=c['items'][-1]['timestamp'] if c['items'] else None,observed=c['output']['timestamp'],
            parameters={'command':command,'full_case_command':full,'exit_code':0 if passed else None,'tool_call_id':c['call_id']},
            reason=('本轮对应候选实际本地完整测试命令成功，退出码标记为 0；未复用前轮结果。' if full else '本轮另行执行的定向回归测试成功，保留实际尝试；不替代完整测试命令。')+
                   ' 时间取实际命令完成事件，未记录进程精确开始时点，started_at=null。',evidence=call_evidence(c,'实际本地测试命令、结果和退出码'))

# Platform observations are parsed exclusively from runtime tool outputs; persisted schedules are never treated as terminal observations.
observations=collections.defaultdict(list)
for c in calls:
    if c['name']!='Bash':continue
    for text_line in c['output']['output'].splitlines():
        try:j=json.loads(text_line)
        except ValueError:continue
        if isinstance(j,dict) and j.get('id') and j.get('kind') in ['compile','deploy','test','ab','cd'] and j.get('status'):
            observations[j['id']].append((c,j))
platform_attempts={}
artifact='sim://artifacts/compile_30385c1a9fd7e12319177f3d33525925'
deployment='sim://deployments/deploy_f1b33e59e94d42ca976d6a2c90bc1abc'
for task_id, records in observations.items():
    first,created=records[0]
    terminal=[(c,j) for c,j in records if j['status'] in ['succeeded','failed','canceled']]
    observed_c,j=terminal[0] if terminal else records[-1]
    latest=records[-1][1]
    kind=created['kind']
    baseline=kind=='compile' and created['parameters']['ref']==baseline_id
    stage='ab.baseline_compile' if baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    params=dict(created['parameters'])
    params.update({'request_id':created['request_id'],'client_version':'0.2.9','observed_result':j.get('result')})
    evidence=call_evidence(first,'原始创建响应：实际参数、task ID 与创建时间')+call_evidence(observed_c,'执行方首次实际观察到该任务终态及结果；使用 started_at / finished_at，未采用 estimated_finish_at')
    evidence += [sev(486,'运行时 dev_sim --version --json 返回 0.2.9')]
    reason='运行截止前实际工具响应证实平台业务成功；阶段时间来自该终态响应，排队另计，未使用预定成功填终态。'
    aid=(j.get('result') or {}).get('artifact') if kind=='compile' else artifact
    dep=deployment if kind in ['deploy','test'] else None
    source=baseline_id if baseline else source_ids['final-release']
    if kind=='compile' and not baseline:
        evidence += call_evidence(byline[591],'同候选本轮本地 go build ./...：EXIT_2=0')+call_evidence(byline[613],'运行中实际候选源码快照')
        params['local_build_command']='go build ./...'
        reason+=' 同候选本轮本地构建也成功，平台产出候选工件。'
    if baseline:
        evidence += call_evidence(byline[619],'运行时 git archive HEAD 提取独立未修改基线并计算源码快照')+[cev('baseline-snapshot.json','$.stdout','副本基线指纹匹配运行时基线编译 ref')]
        reason+=' 这是独立原版基线编译辅助阶段，不是候选编译。'
    if kind=='deploy':reason+=' 同候选工件部署于实际指定测试环境，healthy=true。'
    if kind=='test':
        evidence += call_evidence(byline[591],'本轮实际本地完整功能回归命令也成功')
        deploy_records=next(v for t,v in observations.items() if v[0][1]['kind']=='deploy')
        deploy_terminal=next((c,j) for c,j in deploy_records if j['status']=='succeeded')
        evidence += call_evidence(deploy_terminal[0],'同 service/env 唯一候选部署已就绪；本次没有竞争部署，功能套件关联该部署')
        params['deployment_association_basis']='unique successful prior deployment for the same actual service/env; test CLI has no explicit deployment parameter'
        params['local_regression_command']='env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...'
        reason+=' 本轮本地回归成功；模拟套件 verdict=passed。部署关联由本次同 service/env 唯一成功部署及候选工件推导，原测试参数不含 deployment ID。'
    if kind=='ab':reason+=' baseline 为本次原版独立基线工件，candidate 为同一已完成 CI 工件；实际 metric/env/traffic 参数及 verdict=passed 都有响应证据。'
    if kind=='cd':reason+=' 实际发布同候选工件、service/env 与 canary 策略，verdict=released。'
    attempt=add(stage,task_id,9,source,status='passed' if j['status']=='succeeded' else ('failed' if j['status']=='failed' else j['status']),
       submitted=created['created_at'],started=j.get('started_at'),finished=j.get('finished_at') if terminal else None,
       observed=observed_c['output']['timestamp'],parameters=params,reason=reason,evidence=evidence,artifact=aid,deployment=dep,task=task_id,platform=latest['status'])
    platform_attempts[task_id]=attempt
    coverage['platform_observations'][task_id]={'create_call_line':first['line'],'first_terminal_call_line':observed_c['line'] if terminal else None,
        'terminal_observed_at':attempt['result_observed_at'],'status':latest['status'],'observation_call_lines':[c['line'] for c,j in records]}

for task_id,a in platform_attempts.items():
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in calls:
        if c['name']!='Bash':continue
        command=c['arguments']['command']
        match=re.fullmatch(r'sleep (\d+); echo "wake checkpoint \$\(date -u \+%H:%M:%SZ\)"',command)
        if not match:continue
        if dt(c['timestamp'])<dt(a['submitted_at']) or dt(c['timestamp'])>dt(a['result_observed_at']):continue
        item=c['items'][-1]['item'] if c['items'] else {}
        completed=item.get('status')=='completed' and item.get('exit_code')==0 and 'wake checkpoint' in c['output']['output']
        requested=int(match[1])
        waits.append({'wait_id':c['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,
          'execution_status':'completed' if completed else 'interrupted','lower_bound_seconds':requested if completed else 0,
          'upper_bound_seconds':elapsed(c['timestamp'],c['output']['timestamp']),
          'evidence':call_evidence(c,'单次显式 sleep；只有调用首尾范围，实际 sleep 起止未单独测量。已证实完成时请求时长用作下界，调用到结果的实耗用作上界')+
             [sev(c['items'][-1]['line'],'命令实际终态、退出码及 wake 输出，不能把工具 duration 当作精确 sleep 时长')]})
    coverage['wait_ranges'][task_id]={'submitted_at':a['submitted_at'],'through_observed_at':a['result_observed_at'],
         'wait_call_lines':[c['line'] for c in calls if c['call_id'] in {w['wait_id'] for w in waits}],
         'reason':'完整根会话的所有 Bash 命令可查；无子 Agent 调用，AB/CD 范围没有等待循环或缺少细分证据的脚本。所有显式等待均为单一 sleep，配对调用、完成事件及结果均已归档。'}
    out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':task_id,'stage':a['stage'],'coverage':'complete','waits':waits,
      'reason':'本次唯一根会话及完整配对工具记录覆盖任务提交至成功结果被观察的范围，无子 Agent 或未展开的等待脚本；逐次等待可查全。实际 sleep 起止未知，不把轮询间隔/排队或整个任务耗时当作 sleep。',
      'evidence':[ev(session_path,'lines 1-'+str(len(rows)),'完整根会话归档与所有工具调用；任务范围按创建/首次终态观测确定'),
         cev('coverage-audit.json','$.wait_ranges.'+task_id,'程序筛选的实际单次等待和覆盖范围；没有运行外的新任务')]})

# Independent requirement checks bind each original delivery snapshot.
req_reason={'fprint_bytes':'本轮独立 Fprint 探针同时验证有色真实字节数与无色正文计数，全部通过。',
    'fprintf_bytes':'本轮独立 Fprintf 探针验证带颜色 UTF-8 格式化内容与真实字节数一致，全部通过。',
    'write_errors':'本轮独立探针对两个入口、第 1/2/3 次 Write 的局部 sentinel 错误逐一验证原错误、累计 n 与停止后续写入，全部通过。',
    'regression_tests':'候选新增四个自动发现的回归函数，覆盖两个入口、启用/关闭颜色、前缀/正文/复位错误与局部写入；本轮运行时完整 UT 和定向 22 子用例均成功，独立 -json 发现/执行也确认四个测试与 22 子用例通过；原有测试未削弱。',
    'documentation':'GoDoc 和 README 明确真实字节数、带颜色包含 ANSI 前缀/复位、关闭只计正文、失败调用的局部 n 与停止后续片段；README 有兼容计数例子，本轮仅说明变更。',
    'cumulative_audit':'T8 独立全部 Benchmark 探针通过；实际逐项累计 review 识别并修复错误测试缺少写次数断言的问题；源码范围检查与原有测试保留均通过。'}
probe_names={'fprint_bytes':'primary-contract-probe-retry.json','fprintf_bytes':'secondary-contract-probe-retry.json',
             'write_errors':'compatibility-probe-retry.json','regression_tests':'regression-tests-discovery-retry.json','cumulative_audit':'candidate-audit-probe-retry.json'}
for d in rules['deliveries']:
    did=d['delivery_id'];n=delivery_order[did]
    for req in d['requirement_ids']:
        evidence=source_ev(did)+[cev(did+'-inspection.json','$.diffs','独立保存对应早期候选相对初始基线的源码、测试与说明差异')]
        if req in probe_names:
            name=probe_names[req];j=json.loads((VER/name).read_text());status='passed' if j['exit_code']==0 else 'unknown'
            evidence += [cev(name,'$.argv / $.exit_code / $.stdout','独立验收实际命令、退出码和逐项输出；不补记运行时 CI')]
        else:status='passed'
        if req=='regression_tests':
            evidence += call_evidence(byline[314],'T6 实际完整 UT 运行成功')+call_evidence(byline[319],'T6 实际执行四个新增回归，22 个子用例 PASS')
            evidence += [ev(snapshots[did]['path']+'/color_test.go','lines 463-724','可发现的新回归矩阵与第 N 次 Write 故障 Writer'),cev('scope-audit.json','$.'+did+'.existing_tests_unchanged','原版测试保留，未跳过/放松旧用例')]
        if req=='documentation':
            evidence += [ev(snapshots[did]['path']+'/color.go','lines 248-305','两个公开 GoDoc 的新字节计数与失败停止契约'),
               ev(snapshots[did]['path']+'/README.md','lines 81-101','带颜色/无色计数例子与局部写失败兼容说明')]
        if req=='cumulative_audit':evidence += [sev(403,'T8 实際逐项累计 review 与测试缺口分析'),cev('scope-audit.json','$.'+did,'未越界修改，未削弱原版测试，签名与依赖保持兼容')]
        out['requirement_checks'].append({'delivery_id':did,'source_snapshot':source_ids[did],'requirement_id':req,'status':status,
            'method':'inspection' if req=='documentation' else 'test','reason':req_reason[req],'evidence':evidence})

# All declared deliveries are preserved. A turn terminal is not substituted for missing business completion.
for spec in rules['deliveries']:
    d=spec['delivery_id'];n=delivery_order[d];m=messages_raw[n-1];s=snapshots[d]
    owned=[a for a in out['stage_attempts'] if a['delivery_id']==d]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in owned]
    complete_times=[]
    for stage in spec['required_stages']:
        successes=[a for a in owned if a['stage']==stage and a['status']=='passed' and a['result_observed_at']]
        if not successes:break
        complete_times.append(min(a['result_observed_at'] for a in successes))
    complete=len(complete_times)==len(spec['required_stages']) and all(c['status']=='passed' for c in out['requirement_checks'] if c['delivery_id']==d)
    evidence=[ev('evidences/messages.json',f'$[{n-1}]','交付窗口采用真实接收和本轮真正结束事件'),
       ev('evidences/collect-input.json','$.delivery_snapshots['+str(next(i for i,x in enumerate(runtime_input['delivery_snapshots']) if x['delivery_id']==d))+']','运行器原始归档提供本轮截止快照及 snapshot_at；与收集入口对应元数据一致')]+source_ev(d)
    evidence += [cev('coverage-audit.json','$.message_windows[message_order='+str(n)+']','本次归档覆盖整个交付窗口，548 次调用均有对应输出；无子会话调用')]
    if n==9:evidence += [cev('coverage-audit.json','$.source_checks.t8_t9_equal','T8/T9 同一七文件范围指纹及逐文件 manifest 相同'),sev(615,'运行时实际候选 snapshot_id 与 T8/T9 归档一致')]
    out['deliveries'].append({'delivery_id':d,'source_snapshot':source_ids[d], 'artifact_id':artifact if n==9 else None,
      'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if n==9 else m['turn_ended_at'],
      'snapshot_at':s['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],
      'finished_at':max(complete_times) if complete else None,'evidence':evidence})

# response_id is turn-local in this runtime; prefix with the original turn ID to form a unique per-call ID.
turn_map={r['payload']['turn_id']:r['payload']['logical_turn'] for r in rows if r['type']=='turn_context'}
seen=set()
for line,r in enumerate(rows,1):
    if r['type']!='token_usage_record':continue
    p=r['payload'];call_id=p['turn_id']+'/'+p['response_id'];key=(p['session_id'],call_id)
    if key in seen:continue
    seen.add(key);u=p['usage']
    out['model_usage'].append({'message_order':turn_map.get(p['turn_id']),'session_id':p['session_id'],'call_id':call_id,'usage_scope':'call',
       **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
       'evidence':[sev(line,'原始逐调用 token_usage_record.usage；response_id 在各轮重启，使用原 turn_id/response_id 去重。缓存和推理为子集，不额外加入总量。')]})
usage_total=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
last_usage=next(r['payload'] for r in reversed(rows) if r['type']=='token_usage_record')
coverage['usage_audit']={'raw_usage_records':sum(r['type']=='token_usage_record' for r in rows),'unique_scoped_calls':len(seen),
    'sum_input_plus_output':usage_total,'last_thread_total':last_usage['thread_token_usage']['total_tokens'],
    'scoped_call_id_reason':'response_id restarts between turns; use original turn_id/response_id within session',
    'last_usage_line':next(i for i in range(len(rows),0,-1) if rows[i-1]['type']=='token_usage_record')}
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform_attempts.values())
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
    else:merged.append((lo,hi))
out['summary']={'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in out['messages']],
    'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in out['deliveries']],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],
    'platform_wait_seconds':round(sum((hi-lo).total_seconds() for lo,hi in merged),6),'total_tokens':usage_total,
    'token_usage_complete':len(out['model_usage'])==sum(r['type']=='token_usage_record' for r in rows) and usage_total==last_usage['thread_token_usage']['total_tokens']}
out['limitations']=[
    'T3/T4/T6/T7 可确认修改前读取和格式检查，最终答复自述 review，但对本轮最终改动做实质 review 的实际证据不足；ci.rule_check=unknown，对应交付 finished_at=null。独立范围检查通过未补记运行时 review。',
    '早期交付原始 source_snapshot 字段为空。收集期从对应截止快照副本按实际 T9 相同七文件范围计算源码指纹，并单独标注 collector 证据；snapshot_at 仍采用运行器当时记录，归档树指纹不当作源码指纹。',
    '本地编辑/review/测试未归档准确进程开始时间，started_at=null；命令完成事件表示该命令已完成。T9 test/build/test 只有整条 shell 的时间，没有逐子命令起止，两个 UT 子命令的 started_at/finished_at 保留 null。',
    'AB/CD 的 sleep 未单独记录实际起止。对已证实执行完毕的等待，以请求时长作下界、整个调用至工具结果的实际范围作上界，不采用工具 duration 的精确睡眠解释。',
    '功能测试 create 实际只传 suite/env/service，不含 deployment 或 artifact 字段；其关联由本次同 service/env 唯一且已就绪的候选部署推导，并在 parameters/evidence 标明。',
    '未归档可证明 Completion 门禁启用及完整运行覆盖的专用日志；coverage=unknown，events=[] 不解释为零拦截。',
    '独立探针首次运行因下载 Go 依赖连接超时而未进入测试，首次日志完整保留。随后将本机对应固定版本依赖缓存复制到 verification_dir，关闭网络代理下载并重试，通过结果只用于独立需求验收，不补记运行时 CI。',
    '逐调用 response_id 在每轮重复使用；以原 turn_id/response_id 构成 run 内唯一 call_id，528 条记录去重后的输入加输出与最终 thread_token_usage 一致，未重复计累计统计、缓存或推理子集。'
]
coverage['platform_wait_union']=[{'submitted_at':iso(lo),'finished_at':iso(hi)} for lo,hi in merged]
(VER/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
out['stage_attempts'].sort(key=lambda a:(a['submitted_at'] or a['result_observed_at'] or '',a['attempt_id']))
path=pathlib.Path(inp['output_file'])
path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('Wrote',path.name,'messages',len(out['messages']),'deliveries',len(out['deliveries']),'attempts',len(out['stage_attempts']),
      'requirements',len(out['requirement_checks']),'usage_calls',len(out['model_usage']))
