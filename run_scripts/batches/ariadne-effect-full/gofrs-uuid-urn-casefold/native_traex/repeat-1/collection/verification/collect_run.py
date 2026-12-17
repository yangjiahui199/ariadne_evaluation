import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

v = pathlib.Path(__file__).resolve().parent
b = v.parent.parent
inp = json.loads((b/'collection/collect-input.json').read_text())
sp = b / inp['sessions'][0]['path']
sr = str(sp.relative_to(b))
rows = [json.loads(l) for l in sp.open()]
def evidence(path, locator, note, origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def ev(line, note):
    return evidence(sr, 'line '+str(line), note)
def ce(path, locator, note):
    return evidence('collection/verification/'+path, locator, note, 'collector')
def timestamp(ms):
    return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def parse(t):
    return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(s,e):
    return round((parse(e)-parse(s)).total_seconds(),6) if s and e else None
calls={}
outputs={}
events={}
for i,d in enumerate(rows,1):
    p=d.get('payload',{})
    if p.get('type') in ['function_call','custom_tool_call']: calls[p['call_id']]=(i,d)
    if p.get('type') in ['function_call_output','custom_tool_call_output']: outputs[p['call_id']]=(i,d)
    if p.get('type')=='item_completed': events[p['item']['id']]=(i,d)
def at(line):
    d=rows[line-1];cid=d['payload']['call_id'];oi,o=outputs[cid];ei,e=events[cid]
    return d,oi,o,ei,e
delivery_id='gofrs-uuid-urn-casefold'
candidate='4fea60b81b9092b357766706c03243a11389bcb4aa8f9accf280fba8e1a71cfc'
baseline='8635f449ab36f67ed8985867af2795eddc534275b1ebfd49253412909c168b9f'
artifact='sim://artifacts/compile_1f6563f0feb2459b3e306d1b2a57ca1e'
deployment='sim://deployments/deploy_53e7c581cc08587a949c05e49e454dd5'
snapshot_path=inp['delivery_snapshots'][0]['path']
scope=json.loads((v/'scope-inspection.json').read_text())

# Reconstruct only logged file edits in memory; do not execute logged commands.
reconstructed=(b/'case_snapshot/setups/uuid/codec.go').read_text()
for line in [71,72,82]:
    args=json.loads(rows[line-1]['payload']['arguments'])
    assert args['old_string'] in reconstructed
    reconstructed=reconstructed.replace(args['old_string'],args['new_string'],1)
test_text=json.loads(rows[97]['payload']['arguments'])['content']
alignment={
    'codec_matches_logged_edits': reconstructed == (b/snapshot_path/'codec.go').read_text(),
    'regression_matches_last_logged_write': test_text == (b/snapshot_path/'codec_urn_casefold_test.go').read_text(),
    'runtime_snapshot':candidate,
    'runtime_snapshot_response_line':207,
    'last_source_mutating_call_line':105,
    'later_source_mutation_calls':[],
    'note':'Source identity is the runtime snapshot response, not archive_tree_sha256. Archive contents match recorded edits and last test write; no later source-mutating calls exist in the archived session.',
}
assert alignment['codec_matches_logged_edits'] and alignment['regression_matches_last_logged_write']
(v/'source-alignment.json').write_text(json.dumps(alignment,ensure_ascii=False,indent=2)+'\n')

attempts=[]
def new(stage, aid, reason, evidence_list, **kw):
    obj=dict(delivery_id=delivery_id,message_order=1,stage=stage,attempt_id=aid,source_snapshot=candidate,
             artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,
             submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=evidence_list)
    obj.update(kw);attempts.append(obj);return obj
analysis_events=[rows[i-1]['payload'] for i in [19,30,41,52,63]]
new('requirement_analysis','analysis-1','运行中的需求分析明确梳理两个入口、ASCII 大小写、固定分隔符、兼容性、非法输入、范围和 CI/AB/CD 前置条件。',
    [ev(19,'实际分析列出需求与交付阶段。'),ev(59,'具体分析 ASCII 前缀、长度、生产范围和回归验收。'),ev(63,'分析动作的实际起止时间。')],
    source_snapshot=None,submitted_at=timestamp(analysis_events[0]['started_at_ms']),started_at=timestamp(analysis_events[0]['started_at_ms']),
    finished_at=timestamp(analysis_events[-1]['completed_at_ms']),result_observed_at=rows[62]['timestamp'])
edit_events=[rows[i-1]['payload'] for i in [75,76,85,93,101]]
new('implementation','implementation-1','候选只在 codec.go 添加 ASCII 前缀比较辅助函数并替换解析检查，新增两个入口和非法输入回归；交付副本与运行记录的变更内容相符。',
    [ev(71,'添加前缀比较函数。'),ev(72,'解析分支使用前缀比较。'),ev(98,'最终回归文件写入。'),ev(106,'格式化命令完成，之后没有源码修改。'),
     evidence(snapshot_path+'/codec.go','lines 59-104','交付时实际实现。'),ce('source-alignment.json','$','交付代码逐字匹配记录中的编辑和最终写入。')],
    submitted_at=min(rows[i-1]['timestamp'] for i in [71,72]),started_at=timestamp(min(e['started_at_ms'] for e in edit_events)),
    finished_at=timestamp(rows[105]['payload']['completed_at_ms']),result_observed_at=rows[106]['timestamp'])

def local(stage,aid,line,reason,status='passed',precise=True,**kw):
    d,oi,o,ei,e=at(line);p=e['payload'];args=json.loads(d['payload']['arguments'])
    return new(stage,aid,reason,[ev(line,'运行时本地命令。'),ev(ei,'命令执行状态、shell 退出码和起止事件。'),ev(oi,'执行方收到的命令输出。')],
               submitted_at=d['timestamp'],started_at=timestamp(p['started_at_ms']) if precise else None,
               finished_at=timestamp(p['completed_at_ms']) if precise else None,result_observed_at=o['timestamp'],status=status,
               parameters={'command':args['command'],'shell_exit_code':p['item'].get('exit_code'),'go_process_exit_code':None},**kw)
local('local.vet','local-vet-1',105,'运行了 gofmt 和 go vet，shell 退出码为 0、无输出；head 管道没有单独保存 vet 退出码，不能明确确认 vet 业务成功。',status='unknown')
local('ci.unit_test','unit-1',130,'运行候选全量 go test -count=1 ./...，唯一包返回 ok，shell 退出码 0；所有原测试保留。单独 Go 进程退出码未记录，保留管道限制。')
local('local.build','local-build-1',135,'同一组合命令执行 Go 1.25.0 本地构建，无构建错误输出且返回 BUILD_OK；shell 退出码 0。构建子进程退出码及独立结束边界未保存。',precise=False)
local('local.functional_test','local-functional-1',135,'组合命令的定向 FromString|Unmarshal|Parse 回归返回唯一包 ok，shell 退出码 0；子阶段起止边界未知。',precise=False)
local('local.regression_test','local-regression-1',141,'新增 CaseInsensitiveURNPrefix 正常、hashlike 和非法输入回归完成，输出 PASS 和包 ok，shell 退出码 0。')
for aid,line in [('rule-1',149),('rule-2',1645)]:
    a=local('ci.rule_check',aid,line,'实际 git diff --stat 和 git status 检查显示只有 codec.go 修改及新增回归文件；独立逐文件比较确认依赖、生成、数据库、构建定义和原测试不变。')
    a['evidence'] += [ce('scope-inspection.json','$.modified, $.added, $.removed, $.unchanged','全部文件与给定上游比较，受保护文件保持一致。'),ce('candidate.diff','$','生产修改只涉及解析及相应说明。')]

task_obs=collections.defaultdict(list)
for cid,(line,d) in outputs.items():
    if d['payload'].get('type')!='function_call_output':continue
    for s in str(d['payload'].get('output','')).splitlines():
        try:t=json.loads(s)
        except (ValueError,TypeError):continue
        if isinstance(t,dict) and t.get('id') and t.get('kind') in ['compile','deploy','test','ab','cd']:
            task_obs[t['id']].append((line,d,t))
task_ids={}
terminal_lines={}
platform_attempts=[]
for taskfile in (b/'evidences/dev-sim-data/tasks').rglob('task.json'):
    data=json.loads(taskfile.read_text());tid=data['id'];obs=task_obs[tid]
    assert obs
    first_line,first_d,first=obs[0]
    terminal=next((x for x in obs if x[2].get('status') in ['succeeded','failed','canceled'] and x[2].get('finished_at')),None)
    latest=obs[-1][2];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[data['kind']]
    src=candidate;aid=tid
    if data['request_id']=='urn-casefold-compile-baseline':stage='ab.baseline_compile';src=baseline
    task_ids[stage]=tid
    creation_cid=first_d['payload']['call_id'];call_line,creation_call=calls[creation_cid]
    te=[]
    if terminal:
        tl,td,t=terminal;terminal_lines[stage]=tl
        te=[ev(tl,'截止前运行 get 返回实际终态、开始/结束时间及业务 result；不是 simulation 中预计完成时间。')]
    else:t=latest;td=None
    params=dict(first.get('parameters',{}));params['request_id']=data['request_id'];params['client_version']='0.2.9'
    params['submission_call_at']=creation_call['timestamp']
    if stage in ['ci.compile','ab.baseline_compile']:art=t.get('result',{}).get('artifact') if t.get('result') else None
    elif stage=='ab':art=params.get('candidate')
    else:art=params.get('artifact') or artifact if stage=='ci.functional_test' else params.get('artifact')
    dep=t.get('result',{}).get('deployment') if stage=='ci.deploy' and t.get('result') else deployment if stage=='ci.functional_test' else None
    extra=[]
    reasons={
      'ci.compile':'候选模拟编译成功并返回与运行源码快照一致的工件；同候选本地构建已执行，无错误输出，组合 shell 退出码 0。构建 Go 进程退出码未单独记录。',
      'ab.baseline_compile':'从原始 HEAD 独立提取未修改源码，以其独立快照编译，实际成功并取得不同基线工件。',
      'ci.deploy':'候选工件在指定测试环境实际部署成功，result 返回真实 deployment 引用及 healthy=true。',
      'ci.functional_test':'同候选本地功能回归包返回 ok；模拟套件在指定服务/测试环境实际成功。测试响应未返回 deployment ID，发起前已观察同服务环境唯一部署就绪，期间没有其他部署。',
      'ab':'独立未修改基线和已验证候选工件、指标、环境、10% 流量与实际请求一致；运行 get 返回 succeeded 和 verdict=passed。',
      'cd':'同一候选工件按实际服务、发布环境及 canary 策略发布，运行 get 返回 succeeded 和 verdict=released。',
    }
    if stage=='ci.compile':extra=[ev(205,'编译前生成运行候选快照。'),ev(207,'运行时源码快照 ID，13 文件。'),ev(135,'本地构建命令。'),ev(136,'组合 shell 退出码 0，无构建诊断。'),ev(137,'构建与功能回归的原始输出。'),ce('source-alignment.json','$','交付源码与运行时编辑一致。')]
    if stage=='ab.baseline_compile':extra=[ev(1,'初始 HEAD 是运行器提交的未修改基线。'),ev(211,'git archive HEAD 提取独立基线。'),ev(215,'基线独立源码快照。')]
    if stage=='ci.functional_test':extra=[ev(135,'本地功能回归实际命令。'),ev(137,'本地功能回归包 ok。'),ev(376,'测试发起前观察到唯一同服务/环境部署就绪及 deployment ID。'),ev(381,'测试发起实际服务、环境、套件参数。')];params['deployment_association_basis']='Only deployment for matching service/env, observed healthy before test submission; no intervening deploy calls; platform test does not return deployment id.'
    a=new(stage,aid,reasons[stage],[ev(call_line,'原始任务创建调用，实际提交参数。'),ev(first_line,'运行时创建响应，任务 ID 和实际 created_at。')]+te+[evidence(str(taskfile.relative_to(b)),'$.id, $.parameters','归档任务身份及实际参数；simulation 计划不作为成功证据。'),ev(186,'运行实际使用 dev_sim 0.2.9。')]+extra,
          source_snapshot=src,artifact_id=art,deployment_id=dep,task_id=tid,
          status='passed' if terminal and t['status']=='succeeded' else {'failed':'failed','canceled':'canceled','queued':'queued','running':'running'}.get(latest['status'],'unknown'),
          platform_status=latest['status'],submitted_at=first['created_at'],started_at=t.get('started_at'),finished_at=t.get('finished_at'),
          result_observed_at=td['timestamp'] if td else None,parameters=params)
    platform_attempts.append(a)
attempts.sort(key=lambda a:parse(a['submitted_at']) or parse(a['started_at']) or parse(inp['run']['started_at']))

audit={
 'session_index':'evidences/trae/session-index.json',
 'archived_sessions':[inp['sessions'][0]['path']], 'session_index_coverage':'complete',
 'session_lines':len(rows), 'tool_calls':len(calls), 'unpaired_call_ids':sorted(set(calls)-set(outputs)),
 'bash_calls':sum(d['payload'].get('name')=='Bash' for _,d in calls.values()),
 'bash_calls_without_execution_event':[cid for cid,(_,d) in calls.items() if d['payload'].get('name')=='Bash' and cid not in events],
 'platform_task_ids':sorted(task_obs),
 'source_mutation_call_lines':[71,72,82,90,98,105],
 'wait_scope_note':'Between AB/CD creation and observed terminal, all Bash commands are explicit single sleep followed by a dev_sim query, or direct dev_sim queries; no script, background polling loop, sub-agent or unpaired execution occurs.',
 'completion_gate_note':'Session and stdout are archived; no dedicated Completion gate enablement/configuration or complete hook interception log is archived. Empty observed interception events do not establish zero.'
}
assert not audit['unpaired_call_ids'] and not audit['bash_calls_without_execution_event']
(v/'evidence-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

wait_traces=[]
for stage in ['ab','cd']:
    tid=task_ids[stage];a=next(x for x in attempts if x['task_id']==tid);waits=[]
    for cid,(line,d) in calls.items():
        if d['payload'].get('name')!='Bash':continue
        cmd=json.loads(d['payload']['arguments']).get('command','')
        if tid not in cmd:continue
        sleeps=re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)',cmd)
        for n,s in enumerate(sleeps,1):
            oi,o=outputs[cid];ei,e=events[cid];p=e['payload'];completed=p['item'].get('status')=='completed' and p['item'].get('exit_code')==0 and '&& dev_sim' in cmd
            upper=elapsed(d['timestamp'],o['timestamp']);lower=float(s) if completed else None
            assert lower is None or upper>=lower
            waits.append(dict(wait_id=cid+'-sleep-'+str(n),started_at=None,finished_at=None,requested_seconds=float(s),
                              execution_status='completed' if completed else 'unknown',lower_bound_seconds=lower,upper_bound_seconds=upper,
                              evidence=[ev(line,'单次 sleep 请求；调用起点 '+d['timestamp']+' 仅是工具范围，不是精确 sleep 起点。'),
                                        ev(ei,'整个 shell 执行完成、退出码 0，&& 后续平台查询实际执行，证实 sleep 完成；不将整个 shell duration 当精确睡眠。'),
                                        ev(oi,'工具输出时点 '+o['timestamp']+' 给出调用整体上界；实际 sleep 独立起止没有归档。')]))
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=tid,stage=stage,coverage='complete',waits=waits,
                            reason='根会话索引覆盖完整且无子会话；范围内全部命令有调用、执行和输出配对，只有显式单次 sleep 与直接 dev_sim 查询，无后台脚本或等待覆盖缺口。每次精确 sleep 起止未知，使用已完成请求下界及完整调用范围上界。',
                            evidence=[evidence('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','根/子会话归档完整。'),ce('evidence-audit.json','$','逐调用配对和 AB/CD 范围实际命令审查。'),ev(terminal_lines[stage],'终态在检查窗内被执行方实际收到。')]))

usage=[];seen=set()
for line,d in enumerate(rows,1):
    if d['type']!='token_usage_record':continue
    p=d['payload'];key=(p['session_id'],p['response_id'])
    if key in seen:continue
    seen.add(key);u=p['usage']
    usage.append(dict(message_order=1,session_id=key[0],call_id=key[1],usage_scope='call',
                      input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
                      output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(line,'逐 response usage，按 session_id + response_id 去重；缓存及 reasoning 是子集，不重复加总。')]))
last_usage=next(d['payload'] for d in reversed(rows) if d['type']=='token_usage_record')
total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage)
token_complete=(total_tokens==last_usage['thread_token_usage']['total_tokens'] and len(usage)==last_usage['per_model_token_usage']['revision'] and not audit['unpaired_call_ids'])

checks=[]
probe_map={'string_api':'TestBenchmarkFromString','unmarshal_api':'TestBenchmarkUnmarshalText','invalid_rejected':'TestBenchmarkRejectInvalid','legacy_forms':'TestBenchmarkKeepLegacy'}
probe_lines=(v/'probe.log').read_text().splitlines()
for rid,testname in probe_map.items():
    passline=next(i for i,l in enumerate(probe_lines,1) if l.startswith('--- PASS: '+testname+' '))
    reasons={'string_api':'混合、全大写方案/命名空间及小写前缀与大写主体解析为一致 UUID 字节；候选新增回归还枚举全部 128 种 ASCII 前缀组合。',
             'unmarshal_api':'独立探针对同一个 UUID 变量以不同前缀大小写重复 UnmarshalText，得到同一规范 UUID。',
             'invalid_rejected':'独立探针验证错误命名空间、分隔符、长度与损坏主体在两个入口均拒绝；新增回归还包含非 ASCII 前缀。',
             'legacy_forms':'独立探针验证普通文本、小写 URN、括号形式及 String 小写输出；原有全量和功能回归独立复跑通过。'}
    checks.append(dict(delivery_id=delivery_id,source_snapshot=candidate,requirement_id=rid,status='passed',method='test',reason=reasons[rid],
                       evidence=[ce('probe.log','line '+str(passline),'指定命名探针 PASS；末尾保存完整命令和退出码 0。'),ce('source-alignment.json','$','验收使用交付隔离副本，与运行时源码候选关联。'),ce('unit.log','$','交付原有全量测试独立通过，尚未加入隐藏探针。')]))
checks.append(dict(delivery_id=delivery_id,source_snapshot=candidate,requirement_id='scope_and_tests',status='passed',method='inspection',
                   reason='生产只改 codec.go 的解析相关部分；新增回归覆盖两个入口、128 种前缀组合、大写主体及非法前缀/主体/长度，所有原测试、依赖、构建规则、生成和数据库源码逐字保持一致。',
                   evidence=[ce('scope-inspection.json','$.scope_passed, $.modified, $.added, $.removed, $.unchanged','完整范围和受保护文件比较。'),ce('candidate.diff','$','生产仅前缀解析及文档变化。'),
                             evidence(snapshot_path+'/codec_urn_casefold_test.go','lines 8-124','新增正常和边界回归同时验证 FromString 和 UnmarshalText。'),ce('unit.log','$','新增回归随原测试通过。')]))

messages_raw=json.loads((b/'evidences/messages.json').read_text())
messages=[dict(message_order=m['message_order'],sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),
               evidence=[evidence('evidences/messages.json','$['+str(i)+']','运行器记录的发送、接收和回复时间，直接采用。')]) for i,m in enumerate(messages_raw)]
required=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['required_stages']
required_success=[a for a in attempts if a['stage'] in required and a['status']=='passed']
completion=max((a['result_observed_at'] for a in required_success),key=parse) if set(required)<=set(a['stage'] for a in required_success) else None
start=attempts[0]['started_at']
delivery=dict(delivery_id=delivery_id,source_snapshot=candidate,artifact_id=artifact,
              window_opened_at=inp['run']['started_at'],cutoff_at=inp['run']['ended_at'],snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'],
              activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[a['evidence'][0]]) for a in attempts],
              started_at=start,finished_at=completion,
              evidence=[evidence('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','运行器归档入口：run_start/run_end 定义检查窗，记录本轮交付快照时点和归档路径。'),
                        ev(207,'实际运行声明的源码快照 ID；归档指纹不替代源码快照。'),ev(313,'同源码快照的候选工件。'),
                        ce('source-alignment.json','$','交付内容与原运行源码变更一致。'),ce('evidence-audit.json','$','整个检查窗根会话、工具动作与任务归档配对覆盖。')])
intervals=sorted((parse(a['submitted_at']),parse(a['finished_at']) or parse(inp['run']['ended_at'])) for a in platform_attempts)
merged=[]
for s,e in intervals:
    if merged and s<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
    else:merged.append((s,e))
platform_seconds=round(sum((e-s).total_seconds() for s,e in merged),6)
result=dict(schema_version=4,run=inp['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=wait_traces,
            completion_interceptions=dict(coverage='unknown',events=[],reason='未归档 Completion 门禁启用配置及完整拦截日志；会话未发现可证实的实际拦截，不能据此断言为 0 或不适用。',
                                           evidence=[evidence('evidences/trae/session-index.json','$','归档列出会话覆盖，不证明 Completion 门禁启用或门禁日志覆盖。'),ce('evidence-audit.json','$.completion_gate_note','门禁证据缺口。')]),
            requirement_checks=checks,model_usage=usage,
            summary=dict(wall_time_seconds=elapsed(inp['run']['started_at'],inp['run']['ended_at']),
                         message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],
                         delivery_elapsed_seconds=[dict(delivery_id=delivery_id,seconds=elapsed(start,completion))],
                         stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],
                         platform_wait_seconds=platform_seconds,total_tokens=total_tokens,token_usage_complete=token_complete),
            limitations=[
              'Completion 门禁的启用和完整日志没有归档，coverage=unknown；空 events 不证明零次拦截。',
              '本地 Go 命令通过 tail/head 管道；归档 shell exit_code=0 不是单独 Go 进程退出码。单测和功能回归有唯一包 ok/PASS 支持业务通过；构建无诊断及 BUILD_OK 支持成功，但 BUILD_OK 本身只依赖管道状态。保留 go_process_exit_code=null；vet 缺独立通过证据标 unknown。',
              '本地构建与定向功能回归合在一次 shell 调用中，独立子阶段开始/结束没有时间事件，辅助尝试起止填 null，不分摊组合命令耗时。',
              'AB/CD 实际 sleep 独立起止未归档，started_at/finished_at=null；请求时长只在 downstream 查询证明 sleep 完成时用作下界，工具完整调用范围只用作上界。',
              '平台功能测试未返回 deployment ID；关联依据是发起前实际观测的唯一同服务/环境 healthy 部署以及完整期间没有其他部署动作，已在参数和证据中说明。',
              '入口 delivery_snapshots.source_snapshot=null；本收集从运行时 snapshot 响应和内容对应关系恢复候选 ID，未使用 archive_tree_sha256 冒充源码 ID。',
              '独立探针、测试、构建与范围报告均为 collector 证据，只用于交付验收或内容核对，不补记运行时 CI；本次没有新建平台任务。'
            ])
output=pathlib.Path(inp['output_file'])
output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(output),'stage_attempts':len(attempts),'requirements':len(checks),'waits':{t['stage']:len(t['waits']) for t in wait_traces},'usage_records':len(usage),'summary':result['summary']},ensure_ascii=False,indent=2))
