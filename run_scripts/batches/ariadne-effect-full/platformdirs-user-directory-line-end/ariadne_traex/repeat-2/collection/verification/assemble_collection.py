import json
import re
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter, defaultdict

V = Path(__file__).resolve().parent
B = V.parent.parent
def read(p):
    return json.loads((B / p).read_text())
inp = read('collection/collect-input.json')
ix = read('collection/verification/run-index.json')
cs = ix['calls']
byid = {c['call_id']: c for c in cs}
run = inp['run']
D = run['case_id']
S = read('evidences/dev-flow/implementations/source.json')['source_snapshot']
BASE = read('evidences/dev-flow/worktree/baseline.json')['snapshot_id']
def ev(p, locator, note, origin='run'):
    return {'path':p, 'locator':locator, 'origin':origin, 'note':note}
def ce(c, note):
    return ev(c['path'], f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}", note)
def exev(c, note):
    return ev(c['path'], f"line {c['execution']['line']}; call_id={c['call_id']}", note)
def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
def ms(n):
    return datetime.fromtimestamp(n / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if n is not None else None
def seconds(a,b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None
def ctime(c, name):
    return ms(c.get('execution',{}).get(name + '_at_ms'))
def objects(text):
    decoder = json.JSONDecoder()
    for pos,ch in enumerate(text):
        if ch == '{':
            try:
                obj,_ = decoder.raw_decode(text[pos:])
            except ValueError:
                continue
            if isinstance(obj,dict) and 'id' in obj and 'kind' in obj and 'status' in obj:
                yield obj

attempts=[]
def attempt(stage, aid, status, evidence, reason, source=S, artifact=None, deployment=None,
            task=None, platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,
       'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,
       'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,
       'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence}
    attempts.append(a)
    return a

# The analysis and editor tools lack precise business start events; do not use node timestamps.
analysis_first=byid['call_k9fpqstradxijx74v405ldtv']
analysis_last=byid['call_eaylw9zlyyeese9es1ghm97x']
attempt('requirement_analysis','analysis-01','passed',[
    ce(analysis_first,'读取本轮原始用户任务。'),
    ev('evidences/dev-flow/requirement-plans/plan.md','lines 1-78','需求、兼容性、范围、验收与 CI→AB→CD 依赖的具体分析产物。'),
    ce(analysis_last,'本轮需求计划与输出实际验证通过；不用脚本内手写的 NOW 作为事件时间。')],
    '有完整需求、约束、验收和前置关系的分析产物；精确业务开始时间未记录。',
    source=None,submitted=analysis_first['submitted_at'],finished=ctime(analysis_last,'completed'),observed=analysis_last['observed_at'])
first_edit=byid['call_lcawcaig2c43ktfryifaf534']
last_edit=byid['call_pkbidk60zjwmkufhfvqm64ie']
attempt('implementation','implementation-01','passed',[
    ce(first_edit,'实际修改 Unix 解析实现。'),ce(byid['call_msugbj5i3d9i8701b1t6zhxi'],'实际加入保留换行信息和条件去除尾部反斜杠逻辑。'),
    ce(last_edit,'实际增补临时目录回归测试。'),
    ev('evidences/dev-flow/implementations/changes.diff','lines 1-67','完整本轮实现差异。'),
    ev('collection/verification/snapshot-inspection.json','$.delivery_review_mismatches; $.changed_files','交付文件与运行时候选 manifest 一致，绑定源码快照。','collector')],
    '候选实现及新增回归可从实际编辑与交付快照核验；编辑工具只有调用及回执，精确写入起止未记录。',
    submitted=first_edit['submitted_at'],finished=last_edit['observed_at'],observed=last_edit['observed_at'])

rule_first=byid['call_ca0x54fr8ioi3gbeuofsvioe']
rule_cmp=byid['call_eih47yyewyxzlrgxskj0iced']
rule_report=byid['call_swriugch1z5bz5m4jtionzng']
attempt('ci.rule_check','rule-review-0001','passed',[
    ce(rule_first,'实际生成 source、test、review 三种快照。'),
    ce(byid['call_pf8ucdu6iqgltgwaf5p2w6hy'],'实际 git diff 和 tracked status 仅两项修改。'),
    ce(rule_cmp,'运行时逐项比较基线与候选 manifest：仅 unix.py 与 test_unix.py 修改，无新增或删除。'),
    ce(rule_report,'规则核对包含保护的测试、构建、依赖和其他后端，全部无违规。')],
    '实际检查候选变更范围并通过；生产仅 unix.py，测试仅 test_unix.py，保护文件未改。',
    submitted=rule_first['submitted_at'],started=ctime(rule_first,'started'),finished=ctime(rule_cmp,'completed'),observed=rule_report['observed_at'],
    parameters={'changed_files':['src/platformdirs/unix.py','tests/test_unix.py'],'violations':[],'test_snapshot':read('evidences/dev-flow/implementations/source.json')['test_snapshot']})

local_unit_ids=['call_0flstpdtvck8r3nvti7n3qqy','call_cl188cchbpg98w4ttu6olom4','call_gt5ecduipz1xvxl730yqy88k','call_dmq99569j6xis4wswjxznfmc']
for n,cid in enumerate(local_unit_ids,1):
    c=byid[cid]
    params={'command':c['args']['command'],'process_exit_code':c['execution']['exit_code'],'test_result':re.search(r'\d+ passed[^\n]*',str(c['output'])).group(0)}
    evidence=[ce(c,'该候选实际单测通过。'),exev(c,'运行时实际命令进程起止与退出码；管道命令同时核对 pytest 的测试结果。')]
    if n==3:
        params.update(read('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json')['coverage_measurement'])
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json','$.coverage_measurement','保留原始测量：整体语句 60.74%、分支 51.27%；不按阈值评分。'))
    if n==4:
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-report.txt','lines 1-20','覆盖率附加运行及真实报告。'))
    attempt('ci.unit_test', 'unit-test-0001' if n==3 else 'unit-test-local-'+str(n), 'passed',evidence,
        '完整 tests/test_unix.py 实际运行通过；覆盖率附加运行与诊断复跑分别保留，源码未再修改。',
        submitted=c['submitted_at'],started=ctime(c,'started'),finished=ctime(c,'completed'),observed=c['observed_at'],parameters=params)

# Platform facts come exclusively from responses observed during the measured run.
dirs=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),
      ('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),
      ('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),
      ('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline-compile'),
      ('ab','evidences/dev-flow/experiments/attempts/0001'),
      ('cd','evidences/dev-flow/releases/attempts/0001')]
platform_attempts=[]
task_observations={}
for stage,p in dirs:
    create=read(p+'/create.json')
    final=read(p+'/get-final.json')
    tid=create['id']
    obs=[]
    creators=[]
    for c in cs:
        if c['name']!='Bash':continue
        cmd=c['args'].get('command','')
        if ' create ' in cmd and '--help' not in cmd:
            if any(v['id']==tid for v in objects(str(c['output']))):creators.append(c)
        if (' get ' in cmd or ' metrics ' in cmd) and tid in cmd:
            for value in objects(str(c['output'])):
                if value['id']==tid:
                    obs.append((c,value))
    result_obs=[(c,v) for c,v in obs if v['status']=='succeeded' and v.get('result')]
    assert creators and result_obs,(stage,tid)
    c,v=result_obs[0]
    latest=obs[-1][1]['status']
    result=final['result']
    artifact=result.get('artifact',result.get('candidate'))
    deployment=result.get('deployment')
    source=BASE if stage=='ab.baseline_compile' else S
    params=dict(create['parameters'])
    evidence=[ev(p+'/create.json','$','真实创建响应与提交参数、created_at。'),ce(creators[0],'本次实际提交平台任务。'),
              ev(p+'/get-final.json','$','本次运行留存的终态响应及工件/部署/结论。'),ce(c,'被测执行方首次读取到含业务结果的成功终态。')]
    reason='在运行截止前实际取得成功终态，参数与本 case 一致。'
    if stage=='ci.compile':
        local=byid['call_2uc6472ybw5augnxos03qf62']
        evidence.append(ce(local,'同一候选本地 compileall，COMPILEALL_EXIT=0。'))
        params['local_build_command']='python3 -m compileall -q src/platformdirs'
        params['local_build_exit_code']=0
        reason+=' 同一候选本地 compileall 也实际通过。'
    if stage=='ci.functional_test':
        local=byid['call_svvc3omttpp1l3vpkc8ggxqq']
        evidence.append(ce(local,'同一候选本地 tests/test_unix.py tests/test_api.py 通过，FUNC_EXIT=0，1281 passed、11 skipped。'))
        meta=read(p+'/meta.json')
        artifact=read('evidences/dev-flow/ci-tests/compile/attempts/0001/get-final.json')['result']['artifact']
        deployment=meta['deployment_ref']
        params.update(local_test_command=meta['local_test_command'],local_test_exit_code=0,local_test_result=meta['local_test_result'])
        evidence.append(ce(creators[0],'发起时选择已成功部署的同一服务与测试环境；平台 test API 没有 deployment 参数。'))
        evidence.append(ev(p+'/meta.json','$.deployment_ref','运行时显式记录选用的真实 deployment ID。'))
        reason+=' 本地功能回归通过；平台未返回 deployment ID，通过发起上下文、同服务/env 及原始 meta 证明关联。11 项跳过来自未改的上游平台条件。'
    if stage=='ab.baseline_compile':
        reason+=' 独立编译基线 ref 对应未修改 case 上游源码，辅助阶段不替代候选编译。'
        evidence.append(ev('collection/verification/snapshot-inspection.json','$.upstream_baseline_mismatches','基线 manifest 61 个文件与 case 上游源码逐项相同。','collector'))
    if stage=='ab':
        params['baseline_source_snapshot']=BASE
        evidence.append(ev('collection/verification/snapshot-inspection.json','$.upstream_baseline_mismatches','独立基线编译 ref 确认对应未修改上游。','collector'))
        reason+=' 独立上游基线工件与 CI 候选工件正确，verdict=passed。'
    if stage=='cd':reason+=' 发布同一 CI/AB 候选工件，verdict=released。'
    params['result']=result
    a=attempt(stage,tid,'passed',evidence,reason,source=source,artifact=artifact,deployment=deployment,task=tid,
              platform=latest,submitted=create['created_at'],started=final['started_at'],finished=final['finished_at'],observed=c['observed_at'],parameters=params)
    platform_attempts.append(a)
    task_observations[tid]=obs

# Keep locally executed diagnostics, including failures, separate from complete CI stage attempts.
diagnostics=[('call_rxgsi9mlu5aga8slmem4s2td','implementation.diagnostic_test','failed',None,'原始缺陷复现：1 failed、2 passed、22 deselected；此处管道退出码 0 不代表 pytest 通过。'),
 ('call_z6zq7yc3j6rrr4dbh75xfh4s','implementation.diagnostic_probe','failed',None,'初始解析器探针未配置源码导入路径，ModuleNotFoundError；命令包装退出 0 不代表探针完成。'),
 ('call_s6axc8b3w9hg656g1pla4q9y','implementation.diagnostic_probe','failed',None,'初始源码导入缺构建期 version.py，ModuleNotFoundError；之后生成允许的本地版本元数据。'),
 ('call_nszo09yeg9tkpox4q6cqptw3','implementation.diagnostic_probe','passed',None,'成功读取未修改解析器行为并打印 LF 错误保留尾部反斜杠；这是完成缺陷分析探针，不是修复验收通过。'),
 ('call_j9fnri03rc5cm1exy6utaqgz','implementation.diagnostic_test','passed',S,'修复后的相关子集回归：155 passed、722 deselected；不替代完整单测。'),
 ('call_hhhpn1csbv2xswmfacwgirsi','implementation.diagnostic_test','passed',S,'test_api.py 诊断和本地 compileall 成功；不替代完整模拟 CI。'),
 ('call_y1f0zn9foejewczdzo6xruc7','implementation.diagnostic_probe','passed',S,'修复后直接解析器探针全部打印 OK。'),
 ('call_ilzzhnyli30ywlltpo2n1v4w','implementation.diagnostic_probe','failed',S,'探针对不匹配正则的输入调用解析函数导致 TypeError；退出 1，保留失败尝试，不把探针脚本异常当作产品需求反例。'),
 ('call_nfsbul3naqxvdwmhkb6i5xng','requirement_analysis.input_read','failed',None,'尝试读取错误的运行时 turns 路径，FileNotFoundError，随后改用已有原始消息。'),
 ('call_jri4lj4isk5qk2u38bqvntrs','implementation.scope_inspection','failed',S,'辅助查看全局 gitignore 的命令退出 1，保留该动作；实际候选范围检查另有成功证据。'),
 ('call_3usmwawfagkqz0f933igb6jt','ci.coverage_report','failed',S,'真实覆盖率已打印，后续解析 files 键时 TypeError，辅助报告脚本退出 1。'),
 ('call_yalgq4d96kwbuvbfnxeyeyor','cd.input_inspection','failed',S,'发布开始前检查不存在的 releases 目录，命令退出 2，尚非平台 CD 任务。')]
for cid,stage,status,source,reason in diagnostics:
    c=byid[cid]
    attempt(stage,'local-'+cid,status,[ce(c,reason),exev(c,'实际命令进程的完成状态、退出码和起止。')],reason,source=source,
            submitted=c['submitted_at'],started=ctime(c,'started'),finished=ctime(c,'completed'),observed=c['observed_at'],
            parameters={'command':c['args']['command'],'process_exit_code':c['execution']['exit_code']})
for c in cs:
    if c['name']=='exec':
        attempt('ci.result_validation','local-'+c['call_id'],'failed',[ce(c,'运行时辅助校验脚本 require 未定义，未能执行。')],
                '辅助 CI 结果校验脚本失败；之后改用其他工具校验，此处不能证明业务 CI 失败。',
                submitted=c['submitted_at'],finished=c['observed_at'],observed=c['observed_at'],parameters={'script':c['args']['input']})

# Coverage is supported by continuous Ariadne event sequences, all linked sessions and all paired tool executions.
ari=next((B/'evidences/ariadne/sessions').iterdir())
events=[json.loads(l) for l in (ari/'events.jsonl').read_text().splitlines()]
seq=[e['seq'] for e in events]
assert seq==list(range(1,len(events)+1))
sidset={s['session_id'] for s in ix['sessions']}
declared={s['session_id'] for s in read('evidences/trae/session-index.json')['sessions']}
referenced=set()
def refs(v):
    if isinstance(v,dict):
        for k,val in v.items():
            if k in ['agent_session_id','root_session_id'] and isinstance(val,str):referenced.add(val)
            refs(val)
    elif isinstance(v,list):
        for val in v:refs(val)
refs(events)
missing=sorted(referenced-sidset)
assert not missing,missing
assert declared==sidset
assert all('observed_at' in c for c in cs)
assert all('execution' in c for c in cs if c['name']=='Bash')
assert all(e['created_at']<=run['ended_at'] for e in events)
coverage={'ariadne_events':len(events),'continuous_seq':[seq[0],seq[-1]],'first_event':events[0]['type'],
          'last_event':events[-1]['type'],'linked_trae_sessions':len(sidset),'missing_linked_sessions':missing,
          'tool_calls':len(cs),'paired_tool_outputs':sum('observed_at' in c for c in cs),
          'bash_commands':sum(c['name']=='Bash' for c in cs),'bash_execution_events':sum('execution' in c for c in cs),
          'platform_tasks':len(platform_attempts),'gate_events':[{k:e.get(k) for k in ['type','seq','created_at','status','completion_gate_id']} for e in events if e['type']=='completion_gate.evaluated']}
coverage_path='collection/verification/coverage-audit.json'
coverage_ev=[ev(str((ari/'events.jsonl').relative_to(B)),f'lines 1-{len(events)}; seq=1..{len(events)}','原始根轨迹从 turn.received 连续至 execution_state.finished。'),
             ev('evidences/trae/session-index.json','$.sessions','本次运行关联的全部 33 个会话。'),
             ev(coverage_path,'$','收集器核对全部关联会话、成对工具回执与 434 条 Bash 进程事件，无缺失。','collector')]
wait_traces=[]
for a in platform_attempts:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in cs:
        cmd=c['args'].get('command','')
        if c['name']!='Bash' or not re.search(r'(?<![\w])sleep\s+\d',cmd):continue
        if not (dt(a['submitted_at'])<=dt(c['submitted_at'])<=dt(a['result_observed_at'])):continue
        match=re.findall(r'(?<![\w])sleep\s+(\d+)',cmd)
        assert len(match)==1
        req=int(match[0])
        ex=c['execution']
        assert ex['exit_code']==0
        assert cmd.strip()=='sleep '+str(req) or '&& sleep '+str(req)+' &&' in cmd
        upper=seconds(c['submitted_at'],c['observed_at'])
        assert upper>=req
        waits.append({'wait_id':'wait-'+c['call_id'],'started_at':None,'finished_at':None,
                      'requested_seconds':req,'execution_status':'completed','lower_bound_seconds':req,'upper_bound_seconds':upper,
                      'evidence':[ce(c,'单次显式 sleep 调用及完成回执；调用首尾只作实际等待上界。'),
                                  exev(c,'已完成命令且退出 0；裸 sleep 正常退出或 && 后的平台查询执行，证明 sleep 完毕，请求值作下界。')]})
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,
                       'reason':'已核对根轨迹、全部关联会话、所有成对工具与 Bash 执行事件；该任务范围内都是单次直接 sleep，没有后台监控或未归档子会话。精确 sleep 起止未记录，填 null；请求时长仅在完成被证明后作下界，整个工具区间作上界。',
                       'evidence':coverage_ev+[ev('collection/verification/run-index.json','$.calls','所有原始调用索引及命令内容，覆盖该任务提交至终态观察。','collector')]})

gate_events=[e for e in events if e['type']=='completion_gate.evaluated']
assert len(gate_events)==1 and gate_events[0]['status']=='complete'
completion={'coverage':'complete','events':[],
            'reason':'连续根事件日志及完整会话归档显示 Completion 已启用；唯一实际结束门禁评估为 complete，之后 run.finalization.accepted。格式 repair 不是门禁阻止结束的事件；没有实际拦截事件。',
            'evidence':coverage_ev+[ev(str((ari/'events.jsonl').relative_to(B)),'seq=1900,1902,1903; completion_gate_a51360a140b64b6e9d8c2abd80a440a5','唯一门禁评估 complete，最终结束接受且执行成功终止。')]}

usage=[]
seen=set()
for x in ix['usage']:
    p=x['payload'];key=(p['session_id'],p['turn_id']+':'+p['response_id'])
    assert key not in seen,key
    seen.add(key)
    u=p['usage']
    assert u['input_tokens']+u['output_tokens']==u['total_tokens']
    usage.append({'message_order':1,'session_id':key[0],'call_id':key[1],'usage_scope':'call',
                  **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence':[ev(x['path'],f"line {x['line']}; turn_id={p['turn_id']}; response_id={p['response_id']}",'原始逐调用 token_usage_record；call_id 使用 turn_id:response_id 避免同一会话的修复轮次重置响应 ID；不重复收录镜像 token_count 或累计统计。')]})
for sid in sidset:
    samples=[x['payload'] for x in ix['usage'] if x['payload']['session_id']==sid]
    assert samples
    assert sum(p['usage']['total_tokens'] for p in samples)==samples[-1]['thread_token_usage']['total_tokens']
coverage['usage_records']=len(usage)
coverage['usage_sum_matches_each_thread_total']=True
coverage['ab_cd_wait_events']={w['stage']:len(w['waits']) for w in wait_traces}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))

inspection=read('collection/verification/snapshot-inspection.json')
assert inspection['changed_files']==['src/platformdirs/unix.py','tests/test_unix.py']
assert not inspection['delivery_review_mismatches'] and not inspection['upstream_baseline_mismatches']
verify=read('collection/verification/case-verify-command.json')
assert verify['exit_code']==0
checks=[]
for rid,note in [
    ('lf_line_end','独立 case 探针验证 LF 前无引号反斜杠被丢弃，绝对路径与 $HOME 前缀均正确。'),
    ('crlf_line_end','独立 case 探针验证 CRLF 前反斜杠被丢弃；新增运行回归同时覆盖 $HOME/ 与绝对路径 CRLF。'),
    ('actual_eof','独立 case 探针验证实际 EOF 无换行保留字面反斜杠；新增回归还覆盖 $HOME/ EOF。'),
    ('parser_compat','独立 case 探针验证引号、内部转义、其他变量与最后同名赋值。原始未削弱的测试及新增不拼接下一记录用例同时支持兼容性。')]:
    evidence=[ev('collection/verification/case-verify.stderr','test_'+rid+'; OK',note,'collector'),
              ev('collection/verification/case-verify-command.json','$','在交付快照副本执行 case 验收脚本，退出 0。','collector'),
              ev('collection/verification/snapshot-inspection.json','$.delivery_review_mismatches','验收副本源自截止前归档，内容与实际候选 manifest 匹配。','collector')]
    if rid in ['crlf_line_end','actual_eof','parser_compat']:
        evidence.append(ev('evidences/delivery-snapshots/'+D+'/tests/test_unix.py','lines 1890-2110','原有解析兼容性测试与新增临时目录边界回归。'))
    checks.append({'delivery_id':D,'source_snapshot':S,'requirement_id':rid,'status':'passed','method':'test','reason':note,'evidence':evidence})
checks.append({'delivery_id':D,'source_snapshot':S,'requirement_id':'scope_and_tests','status':'passed','method':'inspection',
               'reason':'逐项哈希检查仅修改 unix.py 与 test_unix.py，测试仅添加无删除或削弱；新增用例通过 user_dirs_file fixture 设置 HOME=tmp_path、XDG_CONFIG_HOME 为空，配置写入临时 HOME/.config，不读写真用户目录。',
               'evidence':[ev('collection/verification/snapshot-inspection.json','$.changed_files; $.test_additions_only; $.added_files; $.removed_files','只改允许范围且没有削弱测试。','collector'),
                           ev('collection/verification/delivery.diff','$','独立比较上游与交付的完整差异。','collector'),
                           ev('evidences/delivery-snapshots/'+D+'/tests/test_unix.py','lines 2060-2098; user_dirs_file fixture','fixture 设临时 HOME=tmp_path、XDG_CONFIG_HOME 为空，配置位于该临时 HOME/.config；新回归依赖此 fixture。')]})

attempts.sort(key=lambda a:a['submitted_at'] or '')
finished=max(a['result_observed_at'] for a in attempts if a['stage'] in read('case_snapshot/evaluation/scoring.json')['deliveries'][0]['required_stages'] and a['status']=='passed')
artifact=read('evidences/dev-flow/ci-tests/compile/attempts/0001/get-final.json')['result']['artifact']
delivery={'delivery_id':D,'source_snapshot':S,'artifact_id':artifact,'window_opened_at':run['started_at'],'cutoff_at':run['ended_at'],
          'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
          'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
          'started_at':None,'finished_at':finished,
          'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器归档记录确定交付窗口与截止前的实际快照时间；所引用的 run 与 delivery_snapshots 字段已核对与收集入口一致，不把归档指纹替代源码标识。'),
                      ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.snapshot_generated_at','运行时声明的候选源码标识。'),
                      ev('collection/verification/snapshot-inspection.json','$','归档源码与 review manifest 一致，且基线匹配上游，恢复源码、测试、工件关联。','collector')]+coverage_ev}
messages=[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']} | {'evidence':[ev('evidences/messages.json',f'$[{i}]','消息时点直接采用运行器记录；responded_at 为 null，不从 turn_ended_at 倒填。')]} for i,m in enumerate(read('evidences/messages.json'))]
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or run['ended_at'])) for a in platform_attempts)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':seconds(run['started_at'],run['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
         'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
    '运行器 messages[0].responded_at 为 null，虽然有 turn_ended_at 和根 finalizer 输出，按入口约定不补填；消息响应耗时为 null。',
    '需求分析与编辑工具缺少精确业务开始事件；保留调用/完成证据，started_at 与对应耗时填 null。交付未记录业务开始时间，delivery_elapsed_seconds 为 null；window_opened_at 仍直接采用 run_start。',
    '部分被测产物内的 NOW/recorded_at 为手写时间，未采用其作为动作起止。进程有成对 CommandExecution 时用实际 started_at_ms/completed_at_ms；平台用运行中实际读取的响应事实。',
    'AB/CD 没有逐 sleep 的精确起止测量；单次调用和实际成功进程事件证明执行完毕，以请求值作下界、工具调用区间作上界，started_at/finished_at 为 null。命令进程 duration 不作为精确 sleep 时长。',
    '模拟功能测试 API 的参数/结果未返回 deployment ID；通过真实 deploy 响应、发起上下文、唯一同服务/env 成功部署及原始 meta.deployment_ref 关联，不从期望参数补填。',
    '独立验收仅发生在 collection/verification/delivery-copy；独立测试和哈希检查均为 collector 证据，未补记为运行时 CI；未创建任何平台任务。',
    '初始缺陷复现以及辅助输入读取、探针、范围查看、覆盖率解析和结果校验的失败均保留。辅助脚本失败与阶段业务结果分开说明。',
    '原始整体语句覆盖率 60.74%（scope=src/platformdirs），改动文件 unix.py 约 99%；只记录测量事实，本收集不计算覆盖率阈值、时长、等待合规或顺序得分。'
    ,'同一 Completion 会话有两个实际轮次，原始 response_id 在第二轮重置；model_usage.call_id 由原始 turn_id:response_id 组成，保留两轮实际成本，避免错误去重。'
]
out={'schema_version':4,'run':run,'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,
     'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,
     'model_usage':usage,'summary':summary,'limitations':limitations}
Path(inp['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':inp['output_file'],'attempts':len(attempts),'requirements':[(c['requirement_id'],c['status']) for c in checks],
                  'wait_events':coverage['ab_cd_wait_events'],'summary':summary},ensure_ascii=False,indent=2))
