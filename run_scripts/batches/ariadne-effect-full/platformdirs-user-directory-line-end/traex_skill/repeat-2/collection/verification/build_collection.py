import collections
import copy
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R/'collection/collect-input.json').read_text())
DID = 'platformdirs-user-directory-line-end'
SP = I['sessions'][0]['path']
SESSION = I['sessions'][0]['session_id']
BASE = 'a6a50f1ebb533d31f9e852e3368aee4b6b756f0e5029db9afdb589ccdd8fcad4'
CAND = '0487a50bdbe7df3c5a9f6b8184a28bee800e2885ba90046fd786bb103d1ed732'
ARCHIVE = 'evidences/delivery-snapshots/'+DID
rows = [json.loads(l) for l in (R/SP).read_text().splitlines()]
pairs = json.loads((V/'tool_pairs.json').read_text())
byline = {v['line']:v for v in pairs}
events = {}
for line,r in enumerate(rows,1):
    p=r.get('payload',{}); it=p.get('item',{})
    if p.get('type')=='item_completed' and it.get('type') in ['CommandExecution','FileChange']:
        events[it['id']] = (line,p)

def dt(t): return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

def iso(ms): return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None

def delta(a,b): return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None

def ev(path,loc,note,origin='run'): return {'path':path,'locator':loc,'origin':origin,'note':note}

def refs(v,note):
    e=[ev(SP,'L'+str(v['line'])+'; call_id='+v['call_id'],note+'：原始调用参数')]
    if v['call_id'] in events:
        line,p=events[v['call_id']]
        e.append(ev(SP,'L'+str(line)+'; item.id='+v['call_id'],note+'：实际命令/文件动作完成事件和执行状态'))
    if v.get('output_line'):
        e.append(ev(SP,'L'+str(v['output_line'])+'; call_id='+v['call_id'],note+'：执行方当时收到的工具结果'))
    return e

def action_times(v):
    ent=events.get(v['call_id'])
    if ent:
        p=ent[1]
        return iso(p.get('started_at_ms')),iso(p.get('completed_at_ms'))
    return None,None

def objects(v):
    for line in v.get('output','').splitlines():
        try: x=json.loads(line)
        except (ValueError,TypeError): continue
        if isinstance(x,dict): yield x

# Verify the archived baseline and runtime edits without running recorded commands.
manifest=json.loads(byline[206]['output'])['manifest']
setup=R/'case_snapshot/setups/platformdirs'; archive=R/ARCHIVE
baseline_checks=[]
for m in manifest:
    actual=hashlib.sha256((setup/m['path']).read_bytes()).hexdigest()
    baseline_checks.append({'path':m['path'],'expected_sha256':m['sha256'],'actual_sha256':actual,'matched':actual==m['sha256']})
recreated={m['path']:(setup/m['path']).read_text() for m in manifest if m['path'].endswith('.py')}
edit_checks=[]
for line in [244,250,257]:
    v=byline[line]; a=v['arguments']; rel=str(Path(a['file_path']).relative_to(Path(I['workspace'])))
    prior=recreated[rel]; count=prior.count(a['old_string'])
    assert count==1
    recreated[rel]=prior.replace(a['old_string'],a['new_string'],1)
    edit_checks.append({'call_line':line,'call_id':v['call_id'],'path':rel,'old_string_occurrences':count})
match_checks=[]
for m in manifest:
    path=m['path']; expected=recreated[path].encode() if path in recreated else (setup/path).read_bytes()
    actual=(archive/path).read_bytes()
    match_checks.append({'path':path,'recreated_sha256':hashlib.sha256(expected).hexdigest(),'archived_sha256':hashlib.sha256(actual).hexdigest(),'matched':expected==actual})
assert all(x['matched'] for x in baseline_checks+match_checks)
lineage={'baseline_snapshot':BASE,'candidate_snapshot':CAND,'baseline_manifest_source':{'path':SP,'locator':'L210'},'runtime_candidate_snapshot_source':{'path':SP,'locator':'L348'},'baseline_files':baseline_checks,'runtime_edits':edit_checks,'archived_candidate_files':match_checks,'excluded_generated_version':'src/platformdirs/version.py','conclusion':'25 个基线文件与运行时 manifest 一致；三次原始 Edit 应用于基线后，25 个候选 src/tests 文件全部与交付归档逐字节一致；运行时清理缓存后的 snapshot_id 为候选标识。未执行日志中的命令。'}
(V/'source-lineage.json').write_text(json.dumps(lineage,ensure_ascii=False,indent=2)+'\n')

attempts=[]
def add(stage,aid,source,status,submitted,started,finished,observed,params,reason,evidence,artifact=None,deployment=None,task=None,platform=None):
    x={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':params,'reason':reason,'evidence':evidence}
    attempts.append(x)
    return x

v=byline[230]; _,end=action_times(v)
add('requirement_analysis','analysis-01',BASE,'passed',byline[62]['timestamp'],byline[62]['timestamp'],end,v['output_at'],{'activities':['读取 Unix 解析及现有测试','整理 LF/CRLF/EOF、兼容性、范围、隔离和验收项','持久化需求计划']},'源码阅读和计划内容证明实际梳理需求、范围与验收项；开始为最早可定位的源码读取调用，结束为计划落盘事件，不代表完整思考耗时。',refs(byline[62],'读取当前解析')+refs(byline[72],'读取现有测试')+refs(v,'持久化需求分析')+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.implementation_todos','计划明确各项需求和验收')])
s1,_=action_times(byline[244]);_,s2=action_times(byline[257])
add('implementation','implementation-01',CAND,'passed',byline[244]['timestamp'],s1,s2,byline[257]['output_at'],{'changed_files':['src/platformdirs/unix.py','tests/test_unix.py'],'snapshot_scope':['src','tests'],'snapshot_excludes':['src/platformdirs/version.py']},'三次实际 Edit 实现行尾处理并增补回归；交付归档与将这些 Edit 应用于运行时基线的结果逐字节一致。开始/结束取首末源码编辑事件，候选标识由随后运行时快照确认。',refs(byline[244],'解析实现')+refs(byline[250],'增加 LF/EOF 回归')+refs(byline[257],'增加 CRLF 回归')+refs(byline[344],'最终候选内容快照')+[ev('collection/verification/source-lineage.json','$.archived_candidate_files','独立核对运行时源码与交付候选一致','collector')])

def local(line,stage,aid,reason,params=None,exact=True):
    v=byline[line];s,e=action_times(v)
    p={'command':v['arguments'].get('command'), 'tool_exit_code':events.get(v['call_id'],(None,{'item':{}}))[1]['item'].get('exit_code')}
    if params:p.update(params)
    if not exact:
        p.update(container_started_at=s,container_finished_at=e)
        s=e=None
    return add(stage,aid,CAND,'passed',v['timestamp'],s,e,v['output_at'],p,reason,refs(v,reason))

local(284,'implementation.regression_test','targeted-regression-01','实现期定向回归实际返回 34 passed、841 deselected；这是辅助测试，不能替代要求的完整 Unix 单测。',{'pytest_result':'34 passed, 841 deselected','pytest_exit_code':None})
local(292,'ci.unit_test','unit-test-01','完整 tests/test_unix.py 实际返回 875 passed；管道包装退出 0，但未单独打印 pytest 退出码，保留这一证据限制。',{'pytest_result':'875 passed','pytest_exit_code':None})
local(300,'ci.local_compile','local-compile-01','compileall 与后续 echo 使用 &&，执行成功且返回 compileall OK，实际命令退出 0。',{'compile_exit_code':0})
local(301,'ci.local_functional_test','local-functional-01','完整 Unix/API 本地回归实际返回 1279 passed、11 skipped；管道包装退出 0，未单独打印 pytest 退出码。',{'pytest_result':'1279 passed, 11 skipped','pytest_exit_code':None})
s,e=action_times(byline[312]);_,e2=action_times(byline[320])
add('ci.rule_check','rule-check-01',CAND,'passed',byline[312]['timestamp'],s,e2,byline[320]['output_at'],{'checked_baseline':'0c679a34','changed_files':['src/platformdirs/unix.py','tests/test_unix.py'],'protected_files_changed':False},'运行时 git status/diff --stat 和两个文件完整 diff 只显示允许的 Unix 解析及追加测试；保护文件、依赖和构建定义未变。',refs(byline[312],'实际变更范围检查')+refs(byline[320],'实际测试差异检查')+[ev('collection/verification/scope-inspection.json','$.changes','独立复核业务差异；忽略明确生成的版本元数据','collector')])
local(387,'ci.unit_test','unit-test-02','再次执行完整 Unix 单测，显式 unit_exit=0，875 passed，无 deselected 或 skipped。',{'pytest_exit_code':0,'pytest_result':'875 passed'})
local(388,'ci.local_compile','local-compile-02','复跑 compileall 明确 compile_exit=0；该工具调用还顺序执行功能回归，子命令精确起止未记录，因此子阶段起止填 null。',{'compile_exit_code':0},False)
local(388,'ci.local_functional_test','local-functional-02','复跑 Unix/API 本地功能回归明确 func_exit=0，1279 passed、11 skipped；与 compileall 共用工具调用，子命令精确起止未知。',{'pytest_exit_code':0,'pytest_result':'1279 passed, 11 skipped'},False)

platform_attempts={}
for task_file in sorted((R/'evidences/dev-sim-data/tasks').rglob('task.json')):
    raw=json.loads(task_file.read_text());tid=raw['id'];kind=raw['kind']
    creations=[]; terminal=[]; seen=[]
    for v in pairs:
        if v['name']!='Bash':continue
        cmd=v['arguments'].get('command','')
        # Only actual platform create/get/metrics responses, never report echoes.
        if not re.search(r'dev_sim\s+'+kind+r'\s+(create|get|metrics)\b',cmd):continue
        for o in objects(v):
            if o.get('id')!=tid or o.get('kind')!=kind:continue
            seen.append((v,o))
            if re.search(r'dev_sim\s+'+kind+r'\s+create\b',cmd):creations.append((v,o))
            if o.get('status')=='succeeded' and o.get('result') is not None and o.get('finished_at'):terminal.append((v,o))
    assert len(creations)==1 and terminal
    cv,creation=creations[0];tv,term=terminal[0];lastv,last=seen[-1]
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    src=CAND
    if kind=='compile':
        src=term['parameters']['ref']
        if src==BASE:stage='ab.baseline_compile'
    result=term['result'];artifact=result.get('artifact') or result.get('candidate')
    deployment=result.get('deployment')
    params=copy.deepcopy(term['parameters']);params['request_id']=term.get('request_id') or raw['request_id'];params['result']=result
    evidence=refs(cv,'平台真实创建响应')+refs(tv,'平台实际成功终态及执行方观察')+[ev(str(task_file.relative_to(R)),'$.id; $.created_at; $.parameters','归档任务身份与参数；未用 simulation 预定终态判定成功')]
    if stage=='ci.compile':
        reason='候选 compile get 返回 succeeded 和对应工件；同一源码候选的本地 compileall 已显式 exit=0。'
        evidence+=refs(byline[388],'同候选本地 compileall 退出码')+refs(byline[344],'候选快照')
    elif stage=='ab.baseline_compile':
        reason='未修改基线快照单独编译成功，产生独立基线工件；辅助阶段不替代候选 CI 编译。'
        evidence+=refs(byline[206],'未修改基线 manifest')+[ev('collection/verification/source-lineage.json','$.baseline_files','基线 manifest 与 case 原版源码相符','collector')]
    elif kind=='deploy':reason='同一候选工件在指定测试环境成功部署；真实 result 提供 deployment URI 和 healthy=true。'
    elif kind=='test':
        reason='指定服务/环境/套件的模拟功能测试 verdict=passed；同候选本地 Unix/API 回归明确 func_exit=0。平台未返回 deployment ID，依据创建前已观察的唯一同服务同环境部署关联。'
        deployment='sim://deployments/deploy_d74ba103f31edaf06ff07dea1ccca27f'
        artifact='sim://artifacts/compile_434444fdabde32a8ff247133e4f90d17'
        evidence+=refs(byline[584],'测试提交前已成功的同服务、同环境部署')+refs(byline[388],'同候选本地功能回归')
        params['deployment_association_method']='唯一同服务同环境部署的成功响应在 test create 前已被执行方观察；test CLI 无 deployment 参数和结果字段'
    elif kind=='ab':
        reason='独立原版基线工件与 CI 候选工件、实际指标/环境/10% 流量均符合 case，实验成功终态 verdict=passed。'
        evidence+=refs(byline[206],'原版基线快照')+refs(byline[506],'基线工件成功响应')+refs(byline[530],'候选工件成功响应')
    else:reason='CD 对同一 CI/AB 候选工件在指定 release 环境使用 canary 发布，实际成功终态 verdict=released。'
    x=add(stage,tid,src,'passed',creation['created_at'],term['started_at'],term['finished_at'],tv['output_at'],params,reason,evidence,artifact,deployment,tid,last['status'])
    platform_attempts[tid]=x

local(1793,'ci.rule_check','rule-check-02','最终运行时再次检查 tracked diff，仍只有 Unix 解析和关联测试变更；version.py 确认未追踪。',{'checked_baseline':'HEAD (0c679a34)','changed_files':['src/platformdirs/unix.py','tests/test_unix.py'],'protected_files_changed':False})
attempts.sort(key=lambda x:dt(x['submitted_at']) or dt(I['run']['started_at']))

# Full execution audit, including background shell completions and session usage.
index=json.loads((R/'evidences/trae/session-index.json').read_text())
snapshots=list((R/SP).with_suffix('.artifacts').glob('background-tasks/*.snapshot.json'))
bg=[]
for p in snapshots:
    x=json.loads(p.read_text());bg.append({'path':str(p.relative_to(R)),'task_id':x['task_id'],'status':x['status'],'exit_code':x.get('exit_code')})
wait_pairs=[v for v in pairs if re.match(r'^sleep\s+\d+\s*;',v['arguments'].get('command','')) and re.search(r'dev_sim (ab|cd) ',v['arguments']['command'])]
assert len(wait_pairs)==179
assert all(v['call_id'] in events and events[v['call_id']][1]['item']['status']=='completed' and events[v['call_id']][1]['item']['exit_code']==0 for v in wait_pairs)
assert all('output_at' in v for v in pairs)
audit={'session_index':index,'session_jsonl_lines':len(rows),'function_calls':len(pairs),'paired_outputs':sum('output_at' in v for v in pairs),'tool_names':dict(collections.Counter(v['name'] for v in pairs)),'unmatched_command_events':[k for k in events if k not in {v['call_id'] for v in pairs}],'background_shell_snapshots':bg,'ab_cd_sleep_command_count':len(wait_pairs),'wait_bound_method':'每次 sleep 后都有后续 metrics/get 输出且完成事件 exit=0；请求值仅用于已确认完成等待的下界。函数调用提交至返回的整个区间作为上界，sleep 精确起止填 null。个别框架 command duration 比 sleep 参数略短，不能用作精确睡眠实测；保留原始事件，不据此倒填。','completion_gate_coverage':'未知：无门禁启用配置或覆盖全 run 的专用拦截事件日志。会话完成不能证明该机制不适用。','collector_note':'只读取本次原始记录；未新建、查询或重跑任何平台任务。'}
(V/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
wait_traces=[]
for kind in ['ab','cd']:
    a=next(x for x in attempts if x['stage']==kind)
    waits=[]
    for v in wait_pairs:
        if not re.search(r'dev_sim '+kind+' ',v['arguments']['command']):continue
        requested=int(re.match(r'^sleep\s+(\d+)',v['arguments']['command'])[1])
        upper=delta(v['timestamp'],v['output_at']);assert upper>=requested
        waits.append({'wait_id':v['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':upper,'evidence':refs(v,'一次实际完成的显式 sleep；精确 sleep 边界未知，调用全区间仅为上界')})
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':kind,'coverage':'complete','waits':waits,'reason':'归档根会话从 task_started 到 task_complete 完整；session-index 无缺失或子会话，所有工具调用均有返回；该任务每条等待脚本完整且仅含一次 sleep，后台 shell 已完成并归档。覆盖从提交到成功终态被观察，完整性不依赖 waits 列表是否为空。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','运行器明确会话归档覆盖 complete'),ev(SP,'L2; L1806; 所有 function_call/function_call_output 和 CommandExecution','完整运行边界及工具执行轨迹'),ev('collection/verification/coverage-audit.json','$.paired_outputs; $.background_shell_snapshots; $.wait_bound_method','逐工具与后台执行覆盖核对','collector')]+a['evidence'][:3]})

requirements=[]
def req(rid,method,reason,evidence):
    requirements.append({'delivery_id':DID,'source_snapshot':CAND,'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence+[ev('collection/verification/source-lineage.json','$.archived_candidate_files','验收副本绑定运行时候选和截止时交付归档','collector')]})
probe=ev('collection/verification/verify.log','各 unittest 项及 exit_code: 0','case 自带探针在交付副本独立运行通过','collector')
extended=ev('collection/verification/supplemental-verify.log','各 ExtendedProbe 项及 exit_code: 0','临时 HOME/XDG_CONFIG_HOME 的补充独立验收通过','collector')
req('lf_line_end','test','case 探针验证 LF 前尾反斜杠移除，绝对路径和 HOME 路径均正确。',[probe])
req('crlf_line_end','test','case 探针验证 CRLF 绝对路径，补充探针验证 HOME 路径；均无尾 CR 或反斜杠。',[probe,extended])
req('actual_eof','test','case 探针验证实际 EOF 绝对路径保留尾字面反斜杠，补充探针覆盖 HOME 路径。',[probe,extended])
req('parser_compat','test','探针及补充测试验证双引号、内部转义、其他变量保持字面含义、最后有效同名赋值和下一项不被吞并。',[probe,extended,ev(ARCHIVE+'/src/platformdirs/unix.py','L265-L281','变量处理和单双路径转义逻辑未改动')])
req('scope_and_tests','inspection','25 个运行时候选文件与归档一致，业务差异仅 Unix 解析和关联测试追加；构建/依赖/保护测试不变。user_dirs_file 使用 tmp_path HOME 和其 .config，新增回归复用该隔离 fixture。version.py 是用户指定的生成元数据，运行时源码快照明确排除、git 未追踪；归档仍包含它，已单列说明。',[ev('collection/verification/scope-inspection.json','$.changes','全 case 基线与归档差异，仅两处业务修改和生成 version.py','collector'),ev('collection/verification/candidate.diff','Unix 解析及 tests/test_unix.py 的追加内容','原有测试未删除或放宽','collector'),ev(ARCHIVE+'/tests/test_unix.py','L2019-L2031; L2062-L2086','新增临时目录回归和隔离 fixture'),ev(ARCHIVE+'/.gitignore','L1-L7','生成版本元数据被原有规则忽略'),*refs(byline[1793],'运行时最终范围和 version.py 未追踪检查')])

usage=[]; seen_usage=set()
for line,r in enumerate(rows,1):
    if r['type']!='token_usage_record':continue
    p=r['payload'];key=(p['session_id'],p['response_id'])
    assert key not in seen_usage;seen_usage.add(key)
    u=p['usage']
    assert u['total_tokens']==u['input_tokens']+u['output_tokens']
    usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[ev(SP,'L'+str(line)+'; response_id='+p['response_id']+'; $.payload.usage','逐模型调用实际用量；按 session_id + response_id 去重，缓存和推理为子集不另加')]})
final_usage=next(r['payload']['info']['total_token_usage'] for r in reversed(rows) if r.get('payload',{}).get('type')=='token_count')
usage_sum={k:sum(x[k] for x in usage) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
assert all(usage_sum[k]==final_usage[k] for k in usage_sum)
assert len(usage)==269
messages=[]
for m in json.loads((R/'evidences/messages.json').read_text()):
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$[0]','消息时点直接采用运行器原始记录'),ev('evidences/turns.jsonl','L1','需求轮实际结束事件')]})
finished=max((x['result_observed_at'] for x in attempts if x['stage'] in ['requirement_analysis','implementation','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab','cd'] and x['status']=='passed'),key=dt)
delivery={'delivery_id':DID,'source_snapshot':CAND,'artifact_id':'sim://artifacts/compile_434444fdabde32a8ff247133e4f90d17','window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':x['evidence'][:1]} for x in attempts],'started_at':messages[0]['received_at'],'finished_at':finished,'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','身份、run_start/run_end 验收窗和当时交付快照时点'),ev(ARCHIVE,'src/platformdirs/unix.py; tests/test_unix.py','运行器截止前保存的交付归档，未使用最终工作区代替'),*refs(byline[344],'运行时源码快照标识'),ev('collection/verification/source-lineage.json','$.runtime_edits; $.archived_candidate_files','独立内容关联证明，未把 archive_tree_sha256 当源码标识','collector')]}
# Platform submit-to-terminal interval union, including queue and auxiliary baseline compile.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
wait_total=round(sum((end-start).total_seconds() for start,end in merged),9)
limitations=[
'Completion 门禁是否启用及专用日志覆盖未知；仅有完整被测会话，未发现可证实的实际拦截事件。coverage=unknown，空列表不能作为 0 次或不适用的证明。',
'AB/CD 共 179 次实际等待有完整命令、后续平台输出及完成记录，但没有 sleep 本身的精确起止；started_at/finished_at 填 null，以已完成请求时长为下界、整个函数调用区间为上界。部分框架 command duration 约短 0.05 秒，与请求值存在记录精度/计时边界差异，不作为精确实测睡眠时长。',
'复跑 compileall 与本地功能回归在同一工具调用内顺序执行，无法恢复各子命令精确起止；两项辅助尝试时间为 null，保留容器范围和显式各自退出码。初次管道测试未单独打印 pytest 退出码，后续重跑已补足实际 runtime exit=0 证据。',
'模拟功能测试响应没有 deployment ID；依据 test 提交前已观察的唯一同服务同环境健康部署关联，保留推导方法和原始响应。',
'运行器交付归档实际包含 src/platformdirs/version.py，尽管执行方称未纳入交付。该文件为用户指定生成的 gitignored 元数据，运行时 25 文件源码快照明确排除它；业务候选与原始归档树指纹分别记录，不将归档保留文件误称不存在。',
'运行原有 /tmp/ci_*.log 未直接归档；原始会话保存了命令、显式退出码及测试末尾结果。独立探针仅用于需求验收，不补记为被测运行时 CI。',
'归档保存 dev_sim 0.2.9 版本输出和任务响应，未保存 client 可执行源码；终态、参数和时间均采用截止前原始 CLI get/metrics 观察，未采用预定 simulation 终态或收集时重新查询。',
'需求分析起始采用最早可定位源码读取活动、实现起止采用首末源码 Edit；这些是可证实的活动边界，不能代表所有未记录的思考耗时。'
]
summary={'wall_time_seconds':delta(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':delta(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':wait_total,'total_tokens':usage_sum['input_tokens']+usage_sum['output_tokens'],'token_usage_complete':True}
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'原始归档未提供 Completion 门禁启用证明和全 run 专用门禁日志，不能确认拦截覆盖；完整根会话无明确实际拦截事件不等于证明 0 次。','evidence':[ev('evidences/trae/session-index.json','$.sessions; $.coverage','仅证明会话归档覆盖，不能证明门禁日志覆盖'),ev('collection/verification/coverage-audit.json','$.completion_gate_coverage','本次归档覆盖核对及门禁证据缺口','collector')]},'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'attempts':len(attempts),'waits_by_stage':{x['stage']:len(x['waits']) for x in wait_traces},'usage_records':len(usage),'summary':summary},ensure_ascii=False,indent=2))
