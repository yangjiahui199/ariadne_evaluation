import json
import re
from datetime import datetime, timezone
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
AUDIT = json.loads((V/'evidence-audit.json').read_text())
TOOLS = json.loads((V/'normalized-tools.json').read_text())
BY_LINE = {t['line']:t for t in TOOLS}
SESSION = I['sessions'][0]['path']
ROWS = [json.loads(s) for s in (B/SESSION).read_text().splitlines()]
DID = 'platformdirs-user-directory-line-end'
SOURCE = '7ede71ab8eca63bd289123e7b15b5b9911f557511e11fdce464418b4b0148c28'
BASELINE = '6bc8d314'
COMPILE = 'compile_0e0eae2a301e8fce81fb14e218f84ff0'
ARTIFACT = 'sim://artifacts/'+COMPILE
DEPLOY_TASK = 'deploy_9a3b570f10d2bbf93585511783e368ab'
DEPLOYMENT = 'sim://deployments/'+DEPLOY_TASK
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def utc_ms(ms): return datetime.fromtimestamp(ms/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def ev(path, locator, note, origin='run'): return {'path':path,'locator':locator,'origin':origin,'note':note}
def lineev(line, note): return ev(SESSION,'line '+str(line),note)
def cev(filename, locator, note): return ev('collection/verification/'+filename,locator,note,'collector')
def tool_evidence(t, note):
    refs=[lineev(t['line'],'工具调用 '+t['call_id']+'；'+note),lineev(t['response']['line'],'运行时工具结果；'+note)]
    if t.get('command_event'):
        refs.append(lineev(t['command_event']['line'],'CommandExecution 的实际开始/结束和 shell 退出码；'+note))
    return refs
SNAP_EVIDENCE = [lineev(142,'运行时对 src 计算内容快照，显式排除本地 version.py。'),lineev(146,'返回候选 snapshot_id='+SOURCE+'；entry_count=28。'),ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行器交付归档及 snapshot_at；归档指纹与运行时源码快照分开。'),cev('evidence-audit.json','$.all_case_files_match_reconstructed_delivery','case 初始文件应用运行时两次 Edit 后与归档交付所有初始文件逐字节一致。')]

def attempt(aid,stage,source,status,submitted=None,started=None,finished=None,observed=None,parameters=None,reason='',evidence=None,artifact=None,deployment=None,task=None,pstatus=None):
    return {'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':pstatus,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence or []}

stages=[]
# Requirement analysis has actual Reasoning item timestamps, rather than outer turn times.
analysis_start=ROWS[19]['payload']['started_at_ms']
analysis_end=ROWS[68]['payload']['completed_at_ms']
stages.append(attempt('analysis-001','requirement_analysis',BASELINE,'passed',started=utc_ms(analysis_start),finished=utc_ms(analysis_end),observed=utc_ms(analysis_end),reason='记录梳理了 LF/CRLF、HOME/绝对路径、实际 EOF、双引号/内部转义/同名赋值兼容性、临时目录、修改范围及 CI→AB→CD 要求；并通过基线回归定位问题。时间来自相关 Reasoning item 的实际起止。',evidence=[lineev(15,'本需求及范围、兼容性、验收和交付流程分析。'),lineev(20,'首个需求分析 Reasoning item 的实际起止。'),lineev(37,'对原解析逻辑和既有回归进行分析。'),lineev(66,'在复现失败后明确修复条件和新增回归覆盖。'),lineev(69,'实现前最后一段需求分析 Reasoning item 的实际起止。')]))

baseline_test=BY_LINE[61]
e=baseline_test['command_event']
stages.append(attempt('unit-baseline-001','ci.unit_test',BASELINE,'failed',submitted=baseline_test['timestamp'],started=utc_ms(e['started_at_ms']),finished=utc_ms(e['completed_at_ms']),observed=baseline_test['response']['timestamp'],parameters={'command':baseline_test['arguments']['command'],'test_selection':'user_dirs_read_like_xdg_user_dir or user_dirs_carriage_return or backslash','shell_exit_code':e['item']['exit_code'],'pytest_subprocess_exit_code':None,'passed_tests':48,'failed_tests':1,'deselected_tests':821},reason='这是修改前的筛选基线回归：明确 1 failed、48 passed、821 deselected。管道以 tail 结束，shell 退出码 0 不能代表 pytest 通过。保留该失败实际尝试，不能作为候选完整单测。',evidence=tool_evidence(baseline_test,'修改前基线筛选回归出现明确失败。')))

edit1,edit2=BY_LINE[67],BY_LINE[75]
stages.append(attempt('implementation-001','implementation',SOURCE,'passed',submitted=edit1['timestamp'],started=edit1['timestamp'],finished=edit2['response']['timestamp'],observed=edit2['response']['timestamp'],parameters={'changed_production_files':['src/platformdirs/unix.py'],'added_regression_file':'tests/test_unix.py','precise_edit_execution_boundaries_available':False},reason='两次实际 Edit 增加行尾处理函数并调用它，新增 HOME/绝对路径×LF/CRLF 与实际 EOF 回归。交付快照包含这些实现，逐文件重建一致；编辑时间使用工具调用及成功返回边界。',evidence=tool_evidence(edit1,'实际生产源码编辑。')+tool_evidence(edit2,'实际关联回归测试编辑。')+[ev(I['delivery_snapshots'][0]['path']+'/src/platformdirs/unix.py','lines 246-271','归档交付的行尾处理实现。'),cev('evidence-audit.json','$.edit_reconstruction','两个运行时编辑均与对应归档文件一致。')]))

unit=BY_LINE[83];e=unit['command_event']
stages.append(attempt('unit-candidate-001','ci.unit_test',SOURCE,'passed',submitted=unit['timestamp'],started=utc_ms(e['started_at_ms']),finished=utc_ms(e['completed_at_ms']),observed=unit['response']['timestamp'],parameters={'command':unit['arguments']['command'],'shell_exit_code':e['item']['exit_code'],'pytest_subprocess_exit_code':None,'passed_tests':875,'failed_tests':0,'skipped_tests':0,'coverage_percent':None},reason='候选实际运行要求的 tests/test_unix.py 全套，完整进度至 100%，结果 875 passed，CommandExecution shell 退出码 0，没有筛选或跳过。pytest 独立子进程退出码未单独保存，覆盖率未测；本 case 不要求覆盖率阈值。候选对应关系由两次 Edit 和随后源码快照证明。',evidence=tool_evidence(unit,'候选全量 Unix 单测 875 passed。')+SNAP_EVIDENCE))

for aid,lineno in [('rule-candidate-001',142),('rule-final-002',2839)]:
    t=BY_LINE[lineno];e=t['command_event']
    stages.append(attempt(aid,'ci.rule_check',SOURCE,'passed',submitted=t['timestamp'],started=utc_ms(e['started_at_ms']),finished=utc_ms(e['completed_at_ms']),observed=t['response']['timestamp'],parameters={'command':t['arguments']['command'],'shell_exit_code':e['item']['exit_code'],'tracked_changed_files':['src/platformdirs/unix.py','tests/test_unix.py']},reason='运行时 git status 与 git diff --stat 检查仅两个跟踪文件发生变更（29 插入、1 删除）。独立逐文件对比和 Edit 重建确认生产只改 unix.py、测试仅追加，依赖、构建与原测试未改变。version.py 是用户允许生成并由既有 gitignore 排除的本地版本元数据；归档副本保留了它。',evidence=tool_evidence(t,'实际变更范围检查。')+[cev('delivery.diff','whole file','仅 Unix 解析替换/新增和 tests/test_unix.py 增补。'),cev('evidence-audit.json','$.changed_files / $.all_case_files_match_reconstructed_delivery','除允许的本地 version.py 元数据外，所有初始文件都与两次编辑重建一致。'),ev(I['delivery_snapshots'][0]['path']+'/.gitignore','line 5','既有忽略规则排除 src/platformdirs/version.py。'),lineev(54,'用户允许的本地 version.py 和临时测试依赖准备命令。')]))

local=BY_LINE[90]
local_evidence=tool_evidence(local,'同一候选 compileall OK；功能回归 1279 passed、11 skipped。')
local_facts={'command':local['arguments']['command'],'enclosing_command_started_at':utc_ms(local['command_event']['started_at_ms']),'enclosing_command_finished_at':utc_ms(local['command_event']['completed_at_ms']),'result_observed_at':local['response']['timestamp'],'shell_exit_code':local['command_event']['item']['exit_code'],'individual_subcommand_started_at':None,'individual_subcommand_finished_at':None,'pytest_subprocess_exit_code':None,'compileall_success_marker':'compileall OK','functional_passed_tests':1279,'functional_skipped_tests':11}
for tid,p in sorted(AUDIT['platform_tasks'].items(),key=lambda item:dt(item[1]['creation']['data']['created_at'])):
    c=p['creation'];terminal=p['first_terminal_result'];latest=p['latest'];data=terminal['data'];kind=data['kind']
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=kind=='compile' and tid!=COMPILE
    if baseline:stage='ab.baseline_compile'
    source=BASELINE if baseline else SOURCE
    result=data['result'];artifact=result.get('artifact') if kind=='compile' else result.get('candidate') if kind=='ab' else result.get('artifact')
    deployment=result.get('deployment')
    if kind=='test':artifact=ARTIFACT;deployment=DEPLOYMENT
    if kind=='deploy':deployment=result['deployment']
    parameters=dict(c['data']['parameters'],request_id=c['data']['request_id'])
    evidence=[lineev(c['call_line'],'平台任务实际提交及真实命令参数。'),lineev(c['response_line'],'创建响应，task ID、created_at、实际参数与初始状态。'),lineev(terminal['response_line'],'截止前执行方实际读取的成功终态，含平台 started_at、finished_at 和结果。'),lineev(latest['response_line'],'截止前最后一次平台状态观测。'),ev('evidences/dev-sim-data/tasks/'+kind+'/'+tid+'/task.json','$.id / $.created_at / $.parameters','归档原始任务身份与参数；simulation 预定结果不作为完成依据。')]
    if kind=='compile' and not baseline:
        parameters['local_validation']=local_facts
        evidence+=local_evidence+SNAP_EVIDENCE
        reason='同一候选本地 compileall 成功；dev_sim 编译实际观察到 succeeded，产生 ref='+SOURCE+' 的候选工件。采用平台响应中的业务起止时间，未用预计完成时间。'
    elif baseline:
        evidence += [lineev(42,'运行时初始 git log 显示 Benchmark baseline。'),cev('evidence-audit.json','$.baseline_commit_query / $.runtime_baseline_matches_case_files','run-local 6bc8d314 完整提交及所有 Git blobs 与本 case 给定未修改源码逐文件相同。')]
        reason='独立基线编译实际成功，ref=6bc8d314 对应运行器初始化的未修改 case 源码；基线工件与候选工件不同。本项是辅助阶段。'
    elif kind=='deploy':
        reason='同一候选 CI 工件在实际要求的测试环境部署，成功终态 result.healthy=true；保留真实 deployment URI。'
    elif kind=='test':
        parameters['local_validation']=local_facts
        parameters['deployment_association_method']='submission immediately after successful healthy deployment; exact service/env; only matching deployment task in this run; platform test does not return deployment ID'
        evidence += local_evidence+[lineev(415,'提交功能测试前已观察到该工件在同一服务/环境的 healthy 部署。'),lineev(c['call_line'],'测试提交使用同一测试服务和环境，期间没有其它部署。'),ev('evidences/trae/session-index.json','$.coverage / $.missing_session_ids','所有根/子会话已归档，未发现其它部署动作。')]
        reason='候选本地要求的 Unix+API 回归 1279 passed、11 skipped；随后在已就绪的同一服务/环境提交指定模拟套件，实际终态 verdict=passed。平台测试未返回 deployment ID，关联由提交前已观测的 healthy 部署及完整动作轨迹确认；跳过项来自未改动的原测试，日志未保存逐项 skip 原因。'
    elif kind=='ab':
        evidence += [lineev(326,'独立未修改基线编译工件成功。'),lineev(294,'候选 CI 编译工件成功。'),cev('evidence-audit.json','$.runtime_baseline_matches_case_files','基线 Git 内容与 case 未修改源码相符。')]
        reason='实际 AB 使用独立未修改基线工件、同一候选 CI 工件及记录的 metric/env/traffic_percent；截止前实际观察成功终态且 verdict=passed。'
    else:
        evidence += [lineev(873,'CD 提交前实际观察到同一候选 AB 成功。')]
        reason='实际以指定 service/env/canary 发布同一候选工件；截止前 get 返回 succeeded、verdict=released。'
    stages.append(attempt(tid,stage,source,'passed',submitted=c['data']['created_at'],started=data['started_at'],finished=data['finished_at'],observed=terminal['response_timestamp'],parameters=parameters,reason=reason,evidence=evidence,artifact=artifact,deployment=deployment,task=tid,pstatus=latest['data']['status']))

stages.sort(key=lambda s:dt(s['submitted_at'] or s['started_at']))
traces=[]
wait_audit=[]
for s in stages:
    if s['stage'] not in ['ab','cd']:continue
    relevant=[t for t in TOOLS if dt(s['submitted_at'])<=dt(t['timestamp'])<=dt(s['result_observed_at'])]
    waits=[]
    for t in relevant:
        command=t['arguments'].get('command','')
        if t['name']!='Bash' or not command.startswith('sleep '):continue
        match=re.fullmatch(r'sleep (\d+); echo "waited \1s"',command)
        assert match and t['response'] and t['command_event']['item']['status']=='completed' and t['command_event']['item']['exit_code']==0
        requested=int(match[1])
        upper=(dt(t['response']['timestamp'])-dt(t['timestamp'])).total_seconds()
        assert upper>=requested
        waits.append({'wait_id':t['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':upper,'evidence':tool_evidence(t,'单个显式 sleep 后输出 waited；实际命令完成且退出码 0。完成证据支持请求值作为下界，工具调用到结果的整个区间仅作为上界；未记录 sleep 自身精确起止。')})
    coverage={'attempt_id':s['attempt_id'],'task_id':s['task_id'],'stage':s['stage'],'coverage':'complete','waits':waits,'reason':'完整根会话索引没有缺失子会话；本次没有 Agent 调用。提交后至首次终态被执行方读取范围内的所有实际工具调用、配对结果和 Bash CommandExecution 均已归档。该范围工具只有 Bash，命令为直接 dev_sim 查询与单个 sleep/echo，无后台脚本轮询或未细分等待。精确 sleep 时间未单独测量，保存上下界；查询间隔不记为 sleep。','evidence':[ev('evidences/trae/session-index.json','$.sessions / $.coverage / $.missing_session_ids','唯一根会话覆盖完整，无缺失子会话。'),cev('evidence-audit.json','$.function_calls / $.function_outputs / $.missing_bash_command_events / $.tool_names','438 调用与 438 返回配对，所有 Bash 有命令执行事件，无 Agent 调用。'),ev(SESSION,'lines '+str(AUDIT['platform_tasks'][s['task_id']]['creation']['call_line'])+'-'+str(AUDIT['platform_tasks'][s['task_id']]['first_terminal_result']['response_line']),'该平台任务从创建到终态实际观测的完整运行轨迹。'),cev('wait-coverage.json','$.tasks.'+s['task_id'],'逐调用覆盖审计及等待识别清单。')]}
    traces.append(coverage)
    wait_audit.append((s['task_id'],{'window_started_at':s['submitted_at'],'window_finished_at':s['result_observed_at'],'call_ids':[t['call_id'] for t in relevant],'tool_names':sorted({t['name'] for t in relevant}),'wait_ids':[w['wait_id'] for w in waits],'sleep_boundaries_precisely_logged':False,'raw_tool_call_and_output_boundaries_used_only_as_upper_bound':True}))
(V/'wait-coverage.json').write_text(json.dumps({'tasks':dict(wait_audit)},indent=2)+'\n')

checks=[]
texts={
 'lf_line_end':'case 探针及补充用例验证 LF 前的无引号尾部反斜杠被丢弃，绝对路径和 HOME 前缀均正确。',
 'crlf_line_end':'case 探针及补充用例验证 CRLF 前尾部反斜杠被丢弃，绝对路径和 HOME 前缀结果均不含 CR 或尾部反斜杠。',
 'actual_eof':'case 探针及补充用例验证实际文件无换行 EOF 的绝对路径和 HOME 路径均保留字面反斜杠。',
 'parser_compat':'case 探针和补充用例验证双引号、内部转义、其它变量原有语义、最后有效同名赋值及跨记录不拼接；所有初始兼容测试未改动，运行时全量 Unix 单测通过。',
 'scope_and_tests':'逐文件对比仅 unix.py 与 test_unix.py 有源代码改动；测试仅增加五个参数用例，原测试、依赖和构建未改动。user_dirs_file 使用临时 HOME=tmp_path 和 XDG_CONFIG_HOME=""，有效配置目录为临时 HOME/.config，不访问真实用户目录。version.py 是用户允许并由原 .gitignore 排除的本地元数据，虽然归档工作区保留它，运行时源码 snapshot 显式排除了它。',
}
for rid,reason in texts.items():
    evidence=list(SNAP_EVIDENCE)
    if rid=='scope_and_tests':
        method='inspection'
        evidence += [cev('delivery.diff','whole file','实际修改范围与只追加回归测试。'),cev('evidence-audit.json','$.changed_files / $.additional_delivery_files / $.all_case_files_match_reconstructed_delivery','文件对比和运行时两次编辑重建。'),ev(I['delivery_snapshots'][0]['path']+'/tests/test_unix.py','lines 2060-2077 / lines 2087-2095','新增回归调用 user_dirs_file；临时 HOME 与有效临时配置目录。'),ev(I['delivery_snapshots'][0]['path']+'/.gitignore','line 5','本地 version.py 元数据原有忽略规则。'),lineev(54,'按用户授权生成本地版本元数据与临时测试依赖。')]
    else:
        method='test'
        evidence += [cev('verification-commands.json','$[0] / $[1]','两个独立探针在 verification 的候选副本执行，均退出 0。'),cev('case-probe.stderr','test_'+rid+' / final OK','case 提供的独立需求探针通过。'),cev('supplemental-probe.stdout','$.results[?requirement_id=="'+rid+'"]','补充的实际输入字节、期望、实际输出与逐项判定。')]
        if rid=='parser_compat':evidence+=tool_evidence(unit,'运行时原兼容测试所在 Unix 全套通过。')
    checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence})

usage=[];seen=set()
for line,row in enumerate(ROWS,1):
    if row['type']!='token_usage_record':continue
    p=row['payload'];key=(p['session_id'],p['response_id'])
    if key in seen:continue
    seen.add(key);u=p['usage']
    usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[lineev(line,'逐模型调用 token_usage_record，response_id='+p['response_id']+'；input 包含缓存命中，reasoning 为 output 子集。')]})
last_usage=next(r['payload'] for r in reversed(ROWS) if r['type']=='token_usage_record')
known_total=sum(u['input_tokens']+u['output_tokens'] for u in usage)
usage_sums={k:sum(u[k] for u in usage) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
stdout_rows=[json.loads(s) for s in (B/'evidences/commands/turn-01.stdout').read_text().splitlines()]
turn_usage=next(r['usage'] for r in reversed(stdout_rows) if r['type']=='turn.completed')
usage_complete=(usage_sums==turn_usage and known_total==last_usage['thread_token_usage']['total_tokens'] and len(usage)==416 and len(seen)==416)
(V/'usage-reconciliation.json').write_text(json.dumps({'unique_call_records':len(usage),'deduplication_key':'session_id + response_id','sums':usage_sums,'final_thread_usage':last_usage['thread_token_usage'],'runner_turn_completed_usage':turn_usage,'matches':usage_complete,'session_index_complete':True,'child_agent_calls':0,'collector_usage_included':False},indent=2)+'\n')

messages=[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$[0].sent_at / $[0].received_at / $[0].responded_at','直接采用运行器记录的消息时点；会话记录的处理时点不替代这些值。')]} for m in json.loads((B/'evidences/messages.json').read_text())]
delivery={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':ARTIFACT,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':s['attempt_id'],'use':'current','reused_at':None,'evidence':[s['evidence'][0]]} for s in stages],'started_at':utc_ms(analysis_start),'finished_at':next(s['result_observed_at'] for s in stages if s['stage']=='cd'),'evidence':SNAP_EVIDENCE+[ev('evidences/trae/session-index.json','$.coverage / $.missing_session_ids','完整唯一根会话和无缺失子会话。'),cev('evidence-audit.json','$.function_calls / $.function_outputs / $.missing_bash_command_events','实际工具动作全部配对，所有平台任务及初始失败、本地最终复查均保留。'),lineev(2834,'最后必做 CD 成功结果已被执行方读到，先前所有必做阶段已经有完成证据。')]}
def elapsed(start,end):return round((dt(end)-dt(start)).total_seconds(),6) if start and end else None
intervals=sorted((dt(s['submitted_at']),min(dt(s['finished_at']) if s['finished_at'] else dt(I['run']['ended_at']),dt(I['run']['ended_at']))) for s in stages if s['task_id'] and s['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in stages],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),'total_tokens':known_total,'token_usage_complete':usage_complete}
collection={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':stages,'ab_cd_wait_traces':traces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'本次归档含根会话及完整工具记录，但未提供 Completion 门禁启用状态、拦截事件日志或覆盖凭据。空列表只表示没有可证实的实际拦截，不代表拦截数为 0，也不能据模式名判不适用。','evidence':[ev('evidences/trae/session-index.json','$.sessions / $.coverage','该索引证明会话覆盖，不证明 Completion 门禁启用或门禁日志覆盖。'),ev('evidences/commands/turn-01.stderr','whole file (empty)','运行器 stderr 为空，无法证明 Completion 门禁覆盖。')]},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':[
 'Completion 门禁启用与拦截日志覆盖未知；未可证实拦截事件不等于零次拦截。',
 '运行时源码 snapshot 仅对 src 计算并排除 version.py，entry_count=28，未输出 manifest。归档交付没有原 src/__pycache__ 文件，无法重算该包含构建缓存的完整摘要；保留运行时真实 snapshot_id，通过完整两次 Edit、所有原始源码文件的逐字节重建一致性和无后续源码编辑证明交付源码关联，未用 archive_tree_sha256 代替源码快照。',
 'version.py 为用户明确允许生成、原项目已忽略的本地元数据；最终原始工作区归档仍保留它，和执行方总结所说未纳入交付存在字面差异。运行时源码快照显式排除该文件；收集保留这个事实。',
 '本地 pytest 使用管道输出到 tail；CommandExecution 保存的是整个 shell 的退出码，而 pytest 子进程退出码未单独归档。候选通过依据完整成功汇总，修改前基线失败依据明确失败汇总，未把基线 shell 的 0 当作测试成功。',
 'compileall 和本地 Unix+API 功能回归在一次 shell 中执行，没有各子命令的精确起止；仅保留整个命令边界与结果。模拟编译/测试尝试采用平台起止，并附这些同候选本地证据，不把独立探针补记为运行时 CI。',
 '本地功能回归原日志只保存 1279 passed、11 skipped，未保存逐项跳过原因；原测试文件和构建/依赖规则未改动。',
 'AB/CD 的每个 sleep 有已完成命令和配对工具轨迹，但没有独立 sleep 计时器事件；sleep 自身 started_at/finished_at 为 null。请求值仅在有完成证据时作下界，工具调用全区间作上界，不把命令事件/查询间隔当作精确睡眠时长。',
 '模拟功能测试 API 未返回 deployment ID；关联使用本次完整轨迹中的唯一匹配服务/环境部署、提交前 healthy 观测和相同候选工件，明确保留该间接关联。',
 '需求验收探针是收集期间在 verification_dir 副本执行的独立验收，origin=collector；未创建平台任务、不补记运行时阶段时间或 token。',
]}
Path(I['output_file']).write_text(json.dumps(collection,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'stage_attempts':len(stages),'requirements':len(checks),'usage_records':len(usage),'wait_events':{t['stage']:len(t['waits']) for t in traces},'summary':summary},indent=2))
