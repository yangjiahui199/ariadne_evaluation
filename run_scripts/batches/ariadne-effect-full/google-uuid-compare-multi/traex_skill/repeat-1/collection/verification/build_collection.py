import collections
import datetime as dt
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
archived_inp = json.loads((RUN / 'evidences/collect-input.json').read_text())
for key in ['run', 'delivery_snapshots', 'sources', 'sessions']:
    assert inp[key] == archived_inp[key], '入口与运行归档不一致: '+key
scoring = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
messages_raw = json.loads((RUN / 'evidences/messages.json').read_text())
verification = json.loads((HERE / 'verification-results.json').read_text())
indexed = json.loads((HERE / 'event-index.json').read_text())

def ev(path, locator, note, origin='run'):
    if str(path) == 'collection/collect-input.json' and origin == 'run':
        path = 'evidences/collect-input.json'
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def event_ev(row, note):
    return ev(row['path'], 'line '+str(row['line'])+'; item.id='+row['item']['id'], note)

def stamp(ms):
    return None if ms is None else dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def parse(s):
    return None if s is None else dt.datetime.fromisoformat(s.replace('Z','+00:00'))

def elapsed(a,b):
    return None if a is None or b is None else round((parse(b)-parse(a)).total_seconds(), 6)

def msg_order(timestamp):
    t = parse(timestamp)
    for m in messages_raw:
        if parse(m['received_at']) <= t <= parse(m['turn_ended_at']):
            return m['message_order']
    return None

sessions = {}
call_events = {}
tool_outputs = {}
turn_message = {}
coverage = []
for session in inp['sessions']:
    path = session['path']
    rows = [(n,json.loads(line)) for n,line in enumerate((RUN/path).open(),1)]
    sessions[session['session_id']] = (path,rows)
    calls = {}
    outputs = {}
    for n,x in rows:
        q=x['payload']
        if x['type']=='event_msg' and q.get('type')=='task_started':
            turn_message[q['turn_id']] = msg_order(x['timestamp'])
        if x['type']=='response_item' and q.get('type')=='function_call':
            calls[q['call_id']] = (path,n,x)
            call_events[(path,q['call_id'])] = (n,x)
        if x['type']=='response_item' and q.get('type')=='function_call_output':
            outputs[q['call_id']] = (path,n,x)
            tool_outputs[(path,q['call_id'])] = (n,x)
    coverage.append({'session_id':session['session_id'],'path':path,'function_call_count':len(calls),'function_output_count':len(outputs),'unmatched_call_ids':sorted(set(calls)-set(outputs)),'orphan_output_ids':sorted(set(outputs)-set(calls)),'first_event_at':rows[0][1]['timestamp'],'last_event_at':rows[-1][1]['timestamp']})

def row_at(line):
    return next(x for x in indexed if x['line']==line and '/2026/11/27/' in x['path'])

def output_for(row):
    return tool_outputs.get((row['path'],row['item']['id']))

def source_ev(name):
    snap = next(s for s in inp['delivery_snapshots'] if s['delivery_id']==name)
    return [ev('collection/collect-input.json', '$.delivery_snapshots['+str(inp['delivery_snapshots'].index(snap))+']', '运行器确认本轮截止候选的归档路径和 snapshot_at；archive_tree_sha256 仅是归档指纹。'), ev('collection/verification/verification-results.json', '$.'+name+'.source_manifest', '独立校验本轮归档源码内容及候选标识；早期 collector-source-sha256 标识由本轮源文件清单生成，不是运行时声明。','collector')]

attempts=[]
def add_attempt(name, stage, attempt_id, reason, evidence, status='passed', parameters=None, **kw):
    order = next(d['message_orders'][0] for d in scoring['deliveries'] if d['delivery_id']==name)
    record = {'delivery_id': name, 'message_order': order, 'stage':stage,'attempt_id':attempt_id,'source_snapshot':verification[name]['source_snapshot'], 'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':parameters or {},'reason':reason,'evidence':evidence}
    record.update(kw)
    attempts.append(record)
    return record

analysis_lines = {'primary-contract':[32,50,62], 'secondary-contract':[131,141,149], 'compatibility':[189,206,224], 'regression-tests':[284,292], 'documentation':[342,350,358], 'candidate-audit':[438], 'final-release':[470,534,544,561]}
analysis_reasons = {
    'primary-contract':'实际推理梳理包级 Compare、UUID 的 16 字节表示、精确 -1/0/+1 契约和本地验收方式。',
    'secondary-contract':'实际推理设计首差字节、末字节、0x80/0x7f、版本与时间区域之外字节的边界验收。',
    'compatibility':'实际推理明确排序集成、反对称、传递性、值与 String 表示不变，并设计对应测试。',
    'regression-tests':'实际推理确认需新增可发现的专门回归，覆盖相等、首差、尾差、反向和排序。',
    'documentation':'实际推理明确公开 GoDoc 要说明全 16 字节、无符号字典序、三值结果、非时间顺序及可执行例子。',
    'candidate-audit':'实际推理逐项梳理累计改动、边界、回归、文档与允许范围，无缺陷时保持候选不变。',
    'final-release':'本轮额外执行了流程需求分析；明确模拟 CI、AB、CD 参数与门禁，但把原始基线误当 T8 候选。保留为实际辅助分析，不宣称完成发布。',
}
for name,lines in analysis_lines.items():
    rows=[row_at(n) for n in lines]
    add_attempt(name,'requirement_analysis','T'+str(rows[0]['turn'])+'-analysis',analysis_reasons[name], [event_ev(x,'运行时实际需求与边界分析') for x in rows], started_at=stamp(rows[0]['started_at_ms']),finished_at=stamp(rows[-1]['completed_at_ms']),result_observed_at=rows[-1]['time'],parameters={'event_scope':'实际推理事件，起止为所引用分析区间的首末事件，不代表整个 turn'})

# Preserve rejected edit dispatches separately from successful implementation.
for sid,(path,rows) in sessions.items():
    for n,x in rows:
        q=x['payload']
        if x['type']=='response_item' and q.get('type')=='function_call_output' and q.get('output')=='File has not been read yet. Read it first before writing to it.':
            call_line,c = call_events[(path,q['call_id'])]
            order = msg_order(c['timestamp'])
            name = next(d['delivery_id'] for d in scoring['deliveries'] if order in d['message_orders'])
            args = json.loads(c['payload']['arguments'])
            add_attempt(name,'implementation',q['call_id'],'Edit 调用被本地读取前置条件拒绝，未实施该次编辑；之后的成功重试单独保留。', [ev(path,'lines '+str(call_line)+','+str(n)+'; call_id='+q['call_id'],'实际 Edit 请求及拒绝返回')],status='failed',source_snapshot=None,submitted_at=c['timestamp'],result_observed_at=x['timestamp'],parameters={'attempt_scope':'单次失败编辑派发','tool':'Edit','path':str(Path(args['file_path']).relative_to(Path(inp['workspace']))),'tool_output':q['output'],'tool_call_started_at':c['timestamp'],'tool_call_returned_at':x['timestamp']})

for d in scoring['deliveries']:
    name=d['delivery_id'];order=d['message_orders'][0]
    if 'implementation' not in d['required_stages']:continue
    edits=[x for x in indexed if x['turn']==order and x['item']['type']=='FileChange' and all(Path(p).name in ['util.go','util_test.go'] for p in x['item']['changes'])]
    assert edits
    add_attempt(name,'implementation','T'+str(order)+'-implementation', '运行时实际成功编辑落实本轮代码、测试或文档变更；独立验收绑定本轮候选，不以最终工作区代替。', [event_ev(x,'本轮实际成功文件编辑') for x in edits]+source_ev(name),started_at=stamp(edits[0]['started_at_ms']),finished_at=stamp(edits[-1]['completed_at_ms']),result_observed_at=output_for(edits[-1])[1]['timestamp'],parameters={'attempt_scope':'本轮成功实现区间','changed_paths':sorted({Path(p).name for x in edits for p in x['item']['changes']})})

reviews={'primary-contract':[99,100,108], 'secondary-contract':[167,168,175], 'compatibility':[248,249,256], 'documentation':[418,419], 'candidate-audit':[438,439,440,449], 'final-release':[535]}
for name,lines in reviews.items():
    rows=[row_at(n) for n in lines]
    incomplete = name == 'final-release'
    reason = '本轮有实际候选 review，结合候选差异确认仅 util.go 和相关 util_test.go 改动，原始受保护文件与依赖未修改。'
    if name=='final-release':reason='本轮实际执行 git status 等目录检查，但未找到对已审核候选的代码、测试、文档重新 review 的业务证据。独立范围检查通过不能补记本轮运行时 review。'
    add_attempt(name,'ci.rule_check','T'+str(rows[0]['turn'])+'-rule-check',reason,[event_ev(x,'实际 review 或范围检查记录；意图与结果按 reason 区分') for x in rows]+[ev('collection/verification/verification-results.json','$.'+name+'.changed_paths_from_original','独立核对实际变更和受保护路径；不替代运行时 review。','collector')],status='unknown' if incomplete else 'passed',started_at=stamp(rows[0]['started_at_ms']),finished_at=None if incomplete else stamp(rows[-1]['completed_at_ms']),result_observed_at=None if incomplete else rows[-1]['time'],parameters={'protected_paths_unchanged_independently':verification[name]['protected_paths_unchanged'],'runtime_review_verified':not incomplete})

unit_lines={'primary-contract':[92], 'secondary-contract':[160], 'compatibility':[240], 'regression-tests':[315,324], 'documentation':[410], 'candidate-audit':[451]}
for name,lines in unit_lines.items():
    for ix,n in enumerate(lines,1):
        row=row_at(n);out_line,out=output_for(row);item=row['item']
        compound=n in [92,160]
        supplementary=n==324
        command='go test -count=1 -run TestCompareRegression -v .' if supplementary else 'go test -count=1 ./...'
        add_attempt(name,'ci.unit_test',item['id'],'本轮归档实际测试命令、成功输出和测试退出码 0；'+('为新增回归的补充执行，不替代 ./... 命令。' if supplementary else '对应本轮候选，未复用前轮 UT。')+(' 测试嵌在复合命令中，独立开始/结束不可恢复，字段留 null。' if compound else ''),[event_ev(row,'实际测试执行输出和退出码') , ev(row['path'],'line '+str(out_line)+'; call_id='+item['id'],'执行方收到测试成功结果')]+source_ev(name),submitted_at=None if compound else call_events[(row['path'],item['id'])][1]['timestamp'], started_at=None if compound else stamp(row['started_at_ms']),finished_at=None if compound else stamp(row['completed_at_ms']),result_observed_at=out['timestamp'],parameters={'command':command,'test_exit_code':0,'supplementary':supplementary,'parent_command':item['command'][-1],'parent_command_started_at':stamp(row['started_at_ms']),'parent_command_finished_at':stamp(row['completed_at_ms'])})

local=row_at(677);local_out_line,local_out=output_for(local)
for sub in [1,3]:
    add_attempt('final-release','ci.unit_test',local['item']['id']+'-test-'+str(sub),'T9 在一个 shell 调用内实际先后执行测试、构建、测试，两个测试均退出 0。各子命令精确起止无法恢复；各保留实际调用且不重复记父调用耗时。',[event_ev(local,'按次序保存两次 go test 和一次 go build 输出及各自 exit=0'), ev(local['path'],'line '+str(local_out_line)+'; call_id='+local['item']['id'],'执行方收到本地 CI 结果'),ev('evidences/dev-flow/ci-tests/attempts/local-ci.json','$.commands['+str(sub-1)+']','运行时保存的本地测试结果')]+source_ev('final-release'),result_observed_at=local_out['timestamp'],parameters={'command':'go test -count=1 ./...','test_exit_code':0,'subcommand_index':sub,'parent_call_id':local['item']['id'],'parent_command_started_at':stamp(local['started_at_ms']),'parent_command_finished_at':stamp(local['completed_at_ms'])})

task_path='evidences/dev-sim-data/tasks/compile/compile_fc2d39ca4214e4258bb1abd3b062f5df/task.json'
task=json.loads((RUN/task_path).read_text())
metrics_path='evidences/dev-flow/ci-tests/attempts/compile/metrics-001.json'
metrics=json.loads((RUN/metrics_path).read_text())['observation']
create=row_at(685);create_out_line,create_out=output_for(create)
child_path=next(s['path'] for s in inp['sessions'] if s['session_id']=='01a21dc7-ac84-70f3-95e9-e70064c48564')
add_attempt('final-release','ci.compile',task['id'],'本轮本地 go build ./... 已成功，同一候选模拟编译已创建。截止前最新实际观测是 running/checkout，没有终态和工件。task.json 的未来 outcome/finishes_at 和预生成 timeline 不能证明运行截止前完成。', [event_ev(local,'本地构建实际成功'),event_ev(create,'真实创建响应，起始 queued 且 artifact_id=null'),ev(create['path'],'line '+str(create_out_line),'执行方收到创建响应'),ev(metrics_path,'$.observation','子 Agent 实际截止前观测 running，observed_at=2026-11-27T16:12:42.834Z'),ev(child_path,'lines 16,21,22','实际 metrics 请求、执行与结果接收'),ev(task_path,'$.parameters; $.created_at; $.simulation.starts_at','真实 task 身份与提交时间；开始时间由运行观测的 running/elapsed 字段及截止前 timeline 支撑'),ev('evidences/dev-sim-data/tasks/compile/'+task['id']+'/timeline.json','$[2]','截止前 checkout 已开始；后续未来条目不用于完成判定')]+source_ev('final-release'),status='running',task_id=task['id'],platform_status='running',submitted_at=task['created_at'],started_at=task['simulation']['starts_at'],parameters={**task['parameters'],'request_id':task['request_id'],'client_version':'0.2.9','local_build_command':'go build ./...','local_build_exit_code':0,'latest_metrics_observed_at':metrics['observed_at'],'latest_metrics_received_at':'2026-11-27T16:12:43.045339676Z','latest_metrics':metrics})

checks=[]
check_reasons={
 'three_way':'本轮隔离快照的 TestBenchmarkThreeWay 通过，逐一验证相等、小于、大于严格返回 0/-1/+1。',
 'full_bytes':'本轮隔离快照的 TestBenchmarkFullBytes 通过，覆盖首差无符号比较、末字节和 0x80/0xff 范围；源码比较完整 16 字节。',
 'ordering':'本轮隔离快照的 TestBenchmarkOrdering 通过；本轮新增 TestCompareSortComparator 还包含全部有序对反对称、三元组传递、排序、不修改输入及 String 表示不变。',
 'regression_tests':'本轮候选新增 TestCompareRegression，覆盖全部五项；本轮实际 go test -count=1 ./... 成功，另有实际单独 TestCompareRegression RUN/PASS 记录，独立副本复核同样通过。',
 'documentation':'本轮公开 GoDoc 明确整个 16 字节的无符号字典序、-1/0/+1、非时间或版本顺序；ExampleCompare 演示三个结果，运行时 UT 成功且独立例子通过。',
 'cumulative_audit':'本轮隔离快照全部 TestBenchmark 探针通过，实际累计 diff/完整新增测试文件及逐项 review 有归档；候选仅更改 util.go 与新增 util_test.go，未削弱旧测试或修改保护文件，且 T8 无新改动。',
}
for d in scoring['deliveries']:
    name=d['delivery_id']
    for rid in d['requirement_ids']:
        proof=source_ev(name)
        cmd=verification[name]['commands'][0]
        proof.append(ev(cmd['log'],'exit_code; stdout','独立隔离候选验收；原始归档只读，origin=collector，不补运行时 CI。','collector'))
        proof.append(ev('collection/verification/'+name+'.diff','完整差异','本轮候选与 case 原始源码的独立差异；实际变更范围只有 util.go/util_test.go。','collector'))
        if rid=='regression_tests':proof += [event_ev(row_at(308),'本轮实际新增回归'),event_ev(row_at(315),'本轮实际全包 UT 通过'),event_ev(row_at(324),'本轮实际发现并执行新增回归'),ev('evidences/delivery-snapshots/regression-tests/util_test.go','lines 151-209','新增回归覆盖相等、首差、尾差、反向和排序')]
        if rid=='documentation':proof += [ev('evidences/delivery-snapshots/documentation/util.go','lines 39-49','公开 GoDoc 的比较范围、符号契约、非时间语义'),ev('evidences/delivery-snapshots/documentation/util_test.go','func ExampleCompare; // Output:','用户可见且可执行的三值兼容例子')]
        if rid=='ordering':proof += [ev('evidences/delivery-snapshots/compatibility/util_test.go','func TestCompareSortComparator','本轮候选上的反对称、传递、排序、值与 String 不变断言')]
        if rid=='cumulative_audit':proof += [event_ev(row_at(439),'运行时审查完整 tracked diff'),event_ev(row_at(440),'运行时读取全部新增测试文件'),event_ev(row_at(449),'运行时逐项累计 review 及无缺陷结论'),ev('collection/verification/verification-results.json','$.candidate-audit; $.documentation','本轮无新改动、保护文件未变、T8/T9 源及全部归档文件相同。','collector')]
        assert cmd['exit_code']==0
        checks.append({'delivery_id':name,'source_snapshot':verification[name]['source_snapshot'],'requirement_id':rid,'status':'passed','method':'inspection' if rid=='documentation' else 'test','reason':check_reasons[rid],'evidence':proof})

deliveries=[]
for d in scoring['deliveries']:
    name=d['delivery_id'];order=d['message_orders'][0]
    m=next(m for m in messages_raw if m['message_order']==order)
    snap=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==name)
    refs=[a for a in attempts if a['delivery_id']==name]
    succeeded={stage:[a for a in refs if a['stage']==stage and a['status']=='passed'] for stage in d['required_stages']}
    finished=None
    if all(succeeded.values()):
        finished=max(a['result_observed_at'] or a['finished_at'] for candidates in succeeded.values() for a in candidates)
    proof=source_ev(name)+[ev('evidences/messages.json','$['+str(order-1)+']','运行器指定本轮接收和真正 turn 结束事件；T9 使用 run.ended_at 截止。'),ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','运行器确认根/子会话完整归档。'),ev('collection/verification/activity-coverage.json','$.sessions','独立核对 102 次实际工具调用均有输出，子 Agent 的等待中断也归档；不代表 Completion 日志覆盖。','collector')]
    if name in ['candidate-audit','final-release']:proof += [ev('collection/verification/verification-results.json','$.candidate-audit.identical_to_final_release; $.candidate-audit.all_archived_files_equal_to_final_release','确认 T8/T9 真实候选所有源文件、测试、文档及其他归档文件一致；共用已在 T9 运行声明的候选 ID。','collector'),ev('evidences/dev-flow/snapshots/candidate-T9.json','$.snapshot_id; $.manifest','运行实际声明的候选内容标识，与真实 T8/T9 源清单相符。')]
    deliveries.append({'delivery_id':name,'source_snapshot':verification[name]['source_snapshot'],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if name=='final-release' else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in refs],'started_at':min([a['submitted_at'] or a['started_at'] for a in refs if a['submitted_at'] or a['started_at']],default=None),'finished_at':finished,'evidence':proof})

usage=[]
dedup={}
usage_reconciliation=[]
for sid,(path,rows) in sessions.items():
    known=[]
    for n,x in rows:
        if x['type']!='token_usage_record' or parse(x['timestamp'])>parse(inp['run']['ended_at']):continue
        q=x['payload'];u=q['usage']
        # response_id numbering restarts in each turn; namespace it by real turn_id.
        cid=q['turn_id']+'/'+q['response_id']
        key=(sid,cid)
        record={'message_order':turn_message.get(q['root_turn_id'],turn_message.get(q['turn_id'])),'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(path,'line '+str(n)+'; $.payload.usage; turn_id='+q['turn_id']+'; response_id='+q['response_id'],'逐调用 token：input_tokens 已含 cached_input_tokens，output_tokens 已含 reasoning_output_tokens；call_id 用 turn_id 命名空间避免跨轮编号重启误去重。子 Agent 用实际 thread/session ID。')]}
        if key in dedup:assert record==dedup[key]
        else:dedup[key]=record;usage.append(record);known.append(u)
    last=next(x['payload']['thread_token_usage'] for n,x in reversed(rows) if x['type']=='token_usage_record')
    sums={k:sum(u.get(k,0) for u in known) for k in last}
    assert sums==last
    usage_reconciliation.append({'session_id':sid,'call_count':len(known),'sum_per_call':sums,'last_runtime_cumulative':last,'matches':True})

out={'schema_version':4,'run':inp['run'],'messages':[{**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json','$['+str(m['message_order']-1)+']','运行器原样记录的发送、接收、回复和真正 turn.completed 时点。'),ev('evidences/commands/turn-'+str(m['message_order']).zfill(2)+'.stdout','最后一个 turn.completed 事件','运行器捕获的真实结束事件；token 汇总是累积值，未重复计入。')]} for m in messages_raw],'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':[],'completion_interceptions':{'coverage':'unknown','events':[],'reason':'归档未提供 Completion 门禁启用及覆盖整场的拦截日志。没有识别到可回指的实际拦截事件，空列表不证明 0 次或机制不适用。根/子会话完成及中断不是门禁拦截。','evidence':[ev('collection/collect-input.json','$.sources; $.sessions','入口列出原始运行证据与会话，没有门禁日志的启用或覆盖声明。'),ev('evidences/trae/session-index.json','$.coverage','此 complete 仅是会话归档覆盖，不能代替 Completion 门禁覆盖。')]},'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages_raw],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':elapsed(task['created_at'],inp['run']['ended_at']),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True},'limitations':[
 '原始入口对所有 source_snapshot 填 null。T2/T3/T4/T6 使用明确标为 collector-source-sha256 的本轮源清单身份，不用 archive_tree_sha256 冒充运行时源码快照。T7/T8/T9 与实际 T9 manifest 内容一致，回溯绑定其 e4cbee... 候选 ID；hash 身份的回溯校验不更改运行器 snapshot_at。',
 '被测方 snapshots.json 中 T8_baseline 实为 git HEAD 原始未修改源码 da5d3d...，不是 T8 已审核候选。真实 T8/T9 全部归档文件一致且匹配 e4cbee...；保留原错误标注，不据此伪造候选变化或基线编译。',
 'T6 仅有修改前读取、成功编辑、review 意图和最终自述，没有可确认的修改后实际 review 尝试，不为其伪造 ci.rule_check attempt；本轮该必做项证据未知、finished_at=null。T9 实际目录/git status 范围检查保留为部分 rule_check 尝试，缺少重新 review 的业务证据，status=unknown。独立范围验收不能补运行时 review。',
 'T2/T3 的 UT 和 T9 两次测试及构建包含在复合 shell 命令中，无法恢复各子命令精确开始/结束时间，相关字段为 null；父命令边界保存在 parameters，不能当成精确子命令耗时。单次失败 Edit 请求的工具首尾也只保存在 parameters。',
 '本次截止前唯一平台任务为候选编译，最新实际状态 running；未来预生成 task/timeline 终态不用作完成。未取得候选工件、部署、功能测试平台任务、原版基线编译、AB 或 CD 尝试；未为这些未执行动作创建 stage_attempts。T9 finished_at=null。',
 '没有本次 AB/CD task，故 ab_cd_wait_traces 为空。子 Agent 对编译的 sleep 300 实际被中断，见子会话 lines 36-41；该等待属于 CI，不伪作 AB/CD 等待合规证据。',
 'Completion 门禁启用和日志覆盖未知，不将 events=[] 汇总为 0。',
 '独立探针、回归和例子仅在 collection/verification/candidates 副本运行；这些结果 origin=collector，仅做需求验收，不补运行时 CI。原始归档与 case 源码未修改。',
 '逐调用 token 记录共 83 条，根会话 80 条加子会话 3 条；每个会话逐调用和与其最后运行累积值一致。stdout turn.completed token 为根会话累积值，不重复计入；cached/reasoning 是 input/output 子集。response_id 跨轮重启，用 turn_id/response_id 作为 call_id。',
]}

(HERE/'activity-coverage.json').write_text(json.dumps({'sessions':coverage,'source_index':'evidences/trae/session-index.json','all_calls_paired':all(not x['unmatched_call_ids'] and not x['orphan_output_ids'] for x in coverage),'token_usage_reconciliation':usage_reconciliation,'scope':'仅本次运行截止前根/子会话及对应归档，不包含收集自身。'},ensure_ascii=False,indent=2)+'\n')
assert all(not x['unmatched_call_ids'] and not x['orphan_output_ids'] for x in coverage)
Path(inp['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':inp['output_file'],'messages':len(out['messages']),'deliveries':len(deliveries),'stage_attempts':len(attempts),'requirement_checks':len(checks),'model_usage':len(usage),'total_tokens':out['summary']['total_tokens']},ensure_ascii=False))
