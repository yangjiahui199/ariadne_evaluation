import datetime as dt
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((V / 'verification-results.json').read_text())
session = I['sessions'][0]['path']
rows = [json.loads(l) for l in (B / session).open()]
tools = json.loads((V / 'session-tools.json').read_text())
calls = {x['call_id']: x for x in tools if x['kind'] == 'function_call'}
outputs = {x['call_id']: x for x in tools if x['kind'] == 'function_call_output'}
events = json.loads((V / 'command-events.json').read_text())
linecalls = {x['line']: x for x in calls.values()}
messages = json.loads((B / 'evidences/messages.json').read_text())
order_delivery = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
snapshots = {k: s['source_snapshot'] for k, s in R['snapshots'].items()}

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None
def seconds(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None
def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)
def sev(line, note):
    return ev(session, f'line {line}', note)
def cev(line, note):
    x = linecalls[line]
    o = outputs[x['call_id']]
    refs = [sev(line, '实际工具请求；' + note), sev(o['line'], '执行方收到的工具结果；' + note)]
    if x['call_id'] in events:
        refs.append(sev(events[x['call_id']]['line'], '实际命令起止、进程状态与输出；' + note))
    return refs
def snapshot_ev(key):
    return [ev('evidences/collect-input.json', '$.delivery_snapshots', '运行器归档的本轮候选与实际 snapshot_at'),
            ev(R['snapshots'][key]['path'] + '/color.go', 'whole file', '交付时保存的实际源码候选'),
            ev('collection/verification/verification-results.json', '$.snapshots.' + key,
               '独立副本按 color.go/color_test.go/README.md 范围计算的内容快照；不代替原归档指纹', 'collector')]

out = dict(schema_version=4, run=I['run'].copy(), messages=[], deliveries=[], stage_attempts=[],
           ab_cd_wait_traces=[], completion_interceptions={}, requirement_checks=[], model_usage=[], summary={}, limitations=[])
for m in messages:
    out['messages'].append({**{k:m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']},
                            'evidence':[ev('evidences/messages.json', f'$[{m["message_order"]-1}]',
                                           '运行器记录的消息时点、turn.completed 终态与退出码'),
                                        ev('evidences/turns.jsonl', f'line {m["message_order"]}', '实际轮次结束事件归档')]})

def attempt(order, stage, aid, source=None, status='passed', start=None, end=None, observed=None,
            submitted=None, evidence=None, reason='', params=None, task=None, platform=None,
            artifact=None, deployment=None):
    a = dict(delivery_id=order_delivery.get(order), message_order=order, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=task,
             status=status, platform_status=platform, submitted_at=submitted, started_at=start,
             finished_at=end, result_observed_at=observed, parameters=params or {}, reason=reason,
             evidence=evidence or [])
    out['stage_attempts'].append(a)
    return a

analysis_lines = {2:[29,45,53,61], 3:[134], 4:[202,210], 6:[298], 7:[353], 8:[395], 9:[625]}
reasoning_events = {}
file_events = {}
for n,r in enumerate(rows,1):
    q=r.get('payload',{})
    if q.get('type')=='item_completed' and q.get('item',{}).get('type')=='Reasoning':
        reasoning_events[(q['turn_id'],q['item']['id'])] = (n,q)
    if q.get('type')=='item_completed' and q.get('item',{}).get('type')=='FileChange':
        file_events[q['item']['id']] = (n,q)
analysis_reasons = {
 2:'实际分析了 Fprint 只计正文的根因、启用与禁用颜色的边界、低阶方法签名限制及回归验证方案。',
 3:'实际分析将相同包装 Writer 计数扩展到 Fprintf，保留格式化输出并以 UTF-8 字节长度验证。',
 4:'实际分析前缀、正文、复位的首错、局部累计字节、停止后续写入以及低阶接口兼容。',
 6:'实际梳理两个入口、颜色启停、三阶段局部错误、sentinel 传播和测试发现执行矩阵。',
 7:'实际梳理公开说明中的颜色计数、局部失败、停止契约及兼容例子。',
 8:'实际列出累计实现、边界、回归、说明和受保护范围的逐项复核计划；无需新增功能。',
 9:'实际重新梳理候选复用、不改源码、CI/AB/CD 门禁、基线、环境、服务、指标和流量参数，并保存原运行 plan.json；这是实际执行的辅助需求分析，不替代其他轮。'}
for order, ls in analysis_lines.items():
    # Select actual reasoning messages, avoiding assumptions about line types.
    valid=[n for n in ls if rows[n-1]['payload'].get('type')=='reasoning']
    if not valid:
        valid=[n for n,r in enumerate(rows,1) if r['payload'].get('type')=='reasoning'
               and time(messages[order-1]['received_at'])<=time(r['timestamp'])<=time(messages[order-1]['turn_ended_at'])][:1]
    first=rows[valid[0]-1];last=rows[valid[-1]-1]
    tid=first['payload'].get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
    fe=reasoning_events.get((tid,first['payload']['id']));le=reasoning_events.get((tid,last['payload']['id']))
    start=iso_ms(fe[1].get('started_at_ms')) if fe else None
    end=iso_ms(le[1].get('completed_at_ms')) if le else None
    attempt(order,'requirement_analysis',f't{order}-analysis',source=snapshots[order_delivery[order]],
            start=start,end=end,observed=last['timestamp'],reason=analysis_reasons[order],
            evidence=[sev(n,analysis_reasons[order]) for n in valid])

for order in [2,3,4,6,7]:
    xs=[x for x in calls.values() if x['turn']==order and x['name']=='Edit'
        and 'Successfully edited' in str(outputs[x['call_id']]['output'])]
    first_edit=file_events.get(xs[0]['call_id']);last_edit=file_events.get(xs[-1]['call_id'])
    attempt(order,'implementation',f't{order}-implementation',source=snapshots[order_delivery[order]],
            submitted=xs[0]['time'],start=iso_ms(first_edit[1].get('started_at_ms')) if first_edit else None,
            end=iso_ms(last_edit[1].get('completed_at_ms')) if last_edit else None,observed=outputs[xs[-1]['call_id']]['time'],
            reason='本轮成功编辑及归档候选证明代码、测试或文档改动已完成；独立需求验收另列。实现时段为本轮首次成功 FileChange 执行开始至最后成功 FileChange 执行完成，含期间编辑及调试。失败的编辑请求仍保留在原工具轨迹。',
            params={'successful_edit_count':len(xs),'last_successful_edit_observed_at':outputs[xs[-1]['call_id']]['time']},
            evidence=sum([cev(x['line'],'本轮实际成功编辑') +
                          ([sev(file_events[x['call_id']][0],'实际 FileChange 执行起止与状态')] if x['call_id'] in file_events else [])
                          for x in xs],[]) + snapshot_ev(order_delivery[order]))

reviews = {2:[83,113],3:[172],4:[268],6:[334],7:[374],8:[396,397,407,408,418],9:[654]}
review_reason = '本轮实际读取/审查候选和差异；独立归档差异核对仅 color.go 写入实现、相关测试和 README/GoDoc 变更，依赖与低阶公开签名未改。'
for order,ls in reviews.items():
    groups=[[83],[113]] if order==2 else [ls]
    for index, group in enumerate(groups,1):
        xs=[linecalls[n] for n in group]
        first=xs[0];last=xs[-1]
        ce1=events.get(first['call_id']);ce2=events.get(last['call_id'])
        source=None if order==2 and index==1 else snapshots[order_delivery[order]]
        evidence=sum([cev(n,'本轮候选 review 的实际请求和结果') for n in group],[])
        if source:evidence += [ev('collection/verification/logs/'+order_delivery[order]+'.diff','whole file','归档候选与本 case 原版基线的独立范围复核','collector')]
        if order==3:evidence+=cev(178,'最终注释调整的实际审阅与编辑')+[sev(177,'实际识别助手注释需同步 Fprintf')]
        if order==8:evidence += [sev(406,'实现与低阶方法逐项复核'),sev(417,'回归、文档与范围逐项复核')]
        conclusion={2:120,4:273,6:339,7:381,8:425}.get(order)
        end=iso_ms(ce2.get('completed_at_ms')) if ce2 else None
        observed=outputs[last['call_id']]['time']
        if conclusion and not (order==2 and index==1):
            rq=rows[conclusion-1]['payload'];tid=rq.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
            revent=reasoning_events.get((tid,rq['id']))
            end=iso_ms(revent[1].get('completed_at_ms')) if revent else None
            observed=rows[conclusion-1]['timestamp']
            evidence.append(sev(conclusion,'基于实际差异/候选读取后的本轮 review 结论'))
        if order==3:
            final_edit=linecalls[178];f_event=file_events.get(final_edit['call_id'])
            end=iso_ms(f_event[1].get('completed_at_ms')) if f_event else None
            observed=outputs[final_edit['call_id']]['time']
        attempt(order,'ci.rule_check',f't{order}-review-{index}',source=source,
                submitted=first['time'],start=iso_ms(ce1.get('started_at_ms')) if ce1 else None,
                end=end,observed=observed,evidence=evidence,reason=review_reason,
                params={'source_scope':['color.go','color_test.go','README.md'],
                        'intermediate_candidate':source is None,'review_call_lines':group})

for line,x in linecalls.items():
    command=json.loads(x['arguments']).get('command','')
    if x['name']!='Bash' or 'go test' not in command:continue
    q=outputs[x['call_id']];text=str(q['output']);event=events.get(x['call_id'])
    order=x['turn'];key=order_delivery[order]
    codes=[int(i) for i in re.findall(r'(?:EXIT_CODE|CMD[13]_EXIT)=([0-9]+)',text)]
    success=bool(codes) and all(c==0 for c in codes)
    targeted='-run ' in command
    source=None if line in [91,167,244] else snapshots[key]
    reason='实际本轮候选执行指定环境的 go test 并返回退出码 '+str(codes)+'。'
    if line==91:reason+='初版多操作数期望错误，输出 FAIL；随后修正后重跑。'
    if line==244:reason+='测试源码 reset 局部变量未使用，编译失败；随后移除后重跑。'
    if source is None:reason+='这是中间候选，缺少独立归档，不能绑定本轮最终快照。'
    if targeted:reason='实际执行新增回归的定向 verbose 测试，测试发现及子用例均 PASS；作为辅助回归阶段留存。'
    if line==662:reason+='同一命令按 test → build → test 顺序执行，CMD1/2/3_EXIT 均为 0。'
    reason+='时间为实际 compound 命令的执行起止；单个 Go 子命令起止未细分。'
    attempt(order,'ci.regression_test' if targeted else 'ci.unit_test',f't{order}-local-test-line-{line}',
            source=source,status='passed' if success else ('failed' if codes else 'unknown'),
            submitted=x['time'],start=iso_ms(event.get('started_at_ms')) if event else None,
            end=iso_ms(event.get('completed_at_ms')) if event else None,observed=q['time'],
            evidence=cev(line,'实际本地测试输出与退出码'),reason=reason,
            params={'command':command,'go_test_exit_codes':codes,'auxiliary_targeted_regression':targeted,
                    'local_build_exit_code':0 if line==662 else None,'time_scope':'compound_command'})

candidate_artifact=None;deployment=None;platform_attempts={}
for line in sorted(linecalls):
    x=linecalls[line];command=json.loads(x['arguments']).get('command','')
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) create ',command):continue
    try: created=json.loads(outputs[x['call_id']]['output'])
    except (TypeError,json.JSONDecodeError): continue
    if not isinstance(created,dict) or 'id' not in created or 'created_at' not in created: continue
    task=created['id'];kind=created['kind']
    obs=[]
    for ox in outputs.values():
        try:j=json.loads(ox['output'])
        except (TypeError,json.JSONDecodeError):continue
        if isinstance(j,dict) and j.get('id')==task and 'status' in j and time(ox['time'])<=time(I['run']['ended_at']):
            obs.append((ox,j))
    obs.sort(key=lambda z:time(z[0]['time']))
    terminal=[(ox,j) for ox,j in obs if j.get('finished_at') and j.get('result') is not None]
    ox,j=terminal[-1] if terminal else obs[-1]
    params=created['parameters'].copy();stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    source=snapshots['final-release'];artifact=candidate_artifact;dep=deployment
    if kind=='compile':
        source=params['ref'];artifact=j.get('result',{}).get('artifact');dep=None
        if 'baseline' in created['request_id']:stage='ab.baseline_compile'
        else:candidate_artifact=artifact
    if kind=='deploy':deployment=j.get('result',{}).get('deployment');dep=deployment;artifact=params.get('artifact')
    if kind=='ab':artifact=params.get('candidate');dep=None
    if kind=='cd':artifact=params.get('artifact');dep=None
    evidence=cev(line,'平台实际创建响应与提交参数')+[sev(ox['line'],'运行截止前执行方实际观察的最新完整平台结果')]
    if stage in ['ci.compile','ci.functional_test']:evidence+=cev(662,'本轮对应源码上的本地 test/build/test，三次退出 0')
    if kind=='test':
        evidence += [ev('evidences/dev-flow/ci-tests/ci.json','$.deploy, $.test','原运行中关联同一服务、环境、部署和功能套件的 CI 记录')]
        params['association_basis']='同一服务与环境，前述候选部署成功后提交；测试 API 没有 artifact/deployment 请求字段。'
    if kind=='ab':evidence+=cev(598,'从原版 HEAD 单独提取基线，与候选使用相同三文件快照范围')
    if stage=='ab.baseline_compile' or kind=='ab':
        evidence.append(ev('collection/verification/logs/original-baseline-snapshot.log','stdout.snapshot_id; manifest',
                    '独立副本对 case 给定原版源码计算得到 a7f377ac...，与实际基线编译 ref 完全一致','collector'))
    params['client_version']='0.2.9';evidence+=cev(484,'运行实际使用的 dev_sim 客户端版本')
    passed=j.get('status')=='succeeded' and bool(terminal)
    if kind=='deploy':passed=passed and j.get('result',{}).get('healthy') is True
    if kind in ['test','ab']:passed=passed and j.get('result',{}).get('verdict')=='passed'
    if kind=='cd':passed=passed and j.get('result',{}).get('verdict')=='released'
    a=attempt(9,stage,task,source=source,task=task,platform=obs[-1][1]['status'],artifact=artifact,deployment=dep,
              submitted=created['created_at'],start=j.get('started_at'),end=j.get('finished_at'),observed=ox['time'],
              status='passed' if passed else ('failed' if j.get('status')=='failed' else 'unknown'),evidence=evidence,
              params=params,reason='截止前原运行的完整 get 响应确认业务成功终态与实际参数/工件；时间取响应 created_at/started_at/finished_at，观察时间取工具结果事件，不使用模拟计划。' +
              (' 另有本轮同候选本地 build/test 成功证据。' if stage in ['ci.compile','ci.functional_test'] else ''))
    platform_attempts[task]=a

for d in S['deliveries']:
    key=d['delivery_id'];order=d['message_orders'][0];m=messages[order-1]
    related=[a for a in out['stage_attempts'] if a['delivery_id']==key]
    # A successful final-candidate attempt must exist for every required stage.
    required=[]
    for stage in d['required_stages']:
        options=[a for a in related if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==snapshots[key]]
        required.append(options[-1] if options else None)
    ready=[a['result_observed_at'] for a in required if a and a['result_observed_at']]
    finished=max(ready,key=time) if all(required) and len(ready)==len(required) else None
    evidence=[ev('evidences/messages.json',f'$[{order-1}]','本轮实际检查窗及结束事件')]+snapshot_ev(key)
    if order==9:evidence += [ev('collection/verification/verification-results.json','$.checks','T8/T9 全部归档文件以及相同源码范围内容一致','collector')]
    out['deliveries'].append(dict(delivery_id=key,source_snapshot=snapshots[key],artifact_id=candidate_artifact if order==9 else None,
       window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if order==9 else m['turn_ended_at'],
       snapshot_at=next(s['snapshot_at'] for s in I['delivery_snapshots'] if s['delivery_id']==key),
       activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in related],
       started_at=m['received_at'],finished_at=finished,
       evidence=evidence+[ev('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','根会话完整归档、无缺失子会话；相关工具调用与命令执行事件成对齐全')]))

for task,a in platform_attempts.items():
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for x in calls.values():
        command=json.loads(x['arguments']).get('command','')
        if task not in command:continue
        sleeps=re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)',command)
        for index,request in enumerate(sleeps,1):
            q=outputs[x['call_id']];e=events.get(x['call_id']);completed=bool(e and e['item'].get('status')=='completed' and e['item'].get('exit_code')==0)
            # The enclosing call range is an upper bound, never exact sleep time.
            upper=seconds(x['time'],q['time'])
            waits.append(dict(wait_id=f'{task}-sleep-line-{x["line"]}-{index}',started_at=None,finished_at=None,
                  requested_seconds=float(request),execution_status='completed' if completed else 'unknown',
                  lower_bound_seconds=float(request) if completed else None,upper_bound_seconds=upper,
                  evidence=cev(x['line'],'唯一显式 sleep 后执行查询并正常退出；请求时长仅作为已完成等待的下界，成对工具请求/输出间隔作为上界，非精确 sleep 起止。')))
    trace_evidence=[ev('evidences/trae/session-index.json','$.coverage, $.sessions','本次根会话与无缺失子会话的归档覆盖'),
                    sev(1,'会话身份'),ev('collection/verification/trace-audit.json','$.wait_coverage.'+task,'独立核对全会话、命令调用、实际执行事件、持久化平台任务与等待归属','collector')]
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=task,stage=a['stage'],coverage='complete',waits=waits,
       reason='归档根会话完整且无子会话缺失；所有 Bash 均有成对请求、执行、结果事件。AB/CD 期间的命令均为单次前台 sleep 后查询，无额外脚本/后台轮询；等待逐条提取。只有 sleep 自身的精确起止缺失，保留已完成下界与调用范围上界。',evidence=trace_evidence))

for d in S['deliveries']:
    key=d['delivery_id']
    for requirement in d['requirement_ids']:
        evidence=snapshot_ev(key)
        method='test';reason='';passed=True
        if requirement in ['fprint_bytes','fprintf_bytes','write_errors']:
            t=R['tests'][key];passed=t['exit_code']==0
            evidence += [ev(t['log'],'exit_code; stdout','仅在本轮隔离副本执行对应独立探针的原始日志','collector')]
            reason={'fprint_bytes':'T2 独立探针验证有色全部真实字节计数及禁色只计正文。',
                    'fprintf_bytes':'T3 独立探针及候选本地 UTF-8 格式化回归验证真实字节计数与原格式化内容。',
                    'write_errors':'T4 独立探针对两个入口各验证前缀/正文/复位局部写失败、原 sentinel 错误、累计字节和停止后续写入。'}[requirement]
            if requirement=='fprintf_bytes':evidence += [ev(R['snapshots'][key]['path']+'/color_test.go','TestColor_Fprintf_Count','复杂 UTF-8 格式、完整输出及字节长度断言；实际本轮命令已通过')]+cev(185,'本轮真实 UT 输出成功')
        elif requirement=='regression_tests':
            method='inspection';passed=R['tests'][key]['exit_code']==0
            evidence += [ev(R['snapshots'][key]['path']+'/color_test.go','lines 463-686','两个入口 × 颜色启停；三阶段局部 sentinel 错误、累计字节及写次数断言'),
                         ev('collection/verification/logs/regression-tests.diff','whole file','独立核对新增测试、未删改旧用例或削弱断言','collector'),
                         ev(R['tests'][key]['log'],'stdout; exit_code','独立副本实际发现并执行全部新增回归','collector')]+cev(321,'运行时指定本地命令实际成功')+cev(327,'运行时新增回归 verbose 子用例逐项 PASS')
            reason='归档候选新增回归具备完整入口、颜色启停、三阶段错误覆盖；未削弱旧测试。指定运行时全包命令及额外定向 verbose 输出共同证实新增测试确实发现并运行。'
        elif requirement=='documentation':
            method='inspection'
            evidence += [ev(R['snapshots'][key]['path']+'/README.md','lines 81-102','Byte counts and write errors 小节：启色实际字节、禁色正文、14/5 字节例子、局部失败与停止后续片段'),
                         ev(R['snapshots'][key]['path']+'/color.go','Fprint/Fprintf GoDoc','公开方法 GoDoc 包含对应边界和累计局部字节契约')]
            reason='公开 README 与 GoDoc 说明两个入口实际字节数、颜色启停、兼容示例和首错后停止；局部失败字节计入累计 n。'
        elif requirement=='cumulative_audit':
            t=R['tests'][key];passed=t['exit_code']==0
            evidence += [ev(t['log'],'stdout; exit_code','T8 隔离副本执行全部 TestBenchmark 探针','collector'),
                         ev('collection/verification/logs/candidate-audit.diff','whole file','独立累计差异：未削弱旧测试，变更位于允许范围，低阶方法/依赖未改','collector')]
            evidence += sum([cev(n,'T8 实际逐项 review') for n in [396,397,407,408]],[])+[sev(417,'T8 实际累计 review 结论')]
            reason='T8 全部独立探针通过；运行时实际 review 累计实现、边界、回归与说明，源差异仅允许文件，旧测试及低阶公开接口未削弱。'
        out['requirement_checks'].append(dict(delivery_id=key,source_snapshot=snapshots[key],requirement_id=requirement,
                     status='passed' if passed else 'failed',method=method,reason=reason,evidence=evidence))

out['completion_interceptions']=dict(coverage='unknown',events=[],
   reason='原始归档没有可验证的 Completion 门禁启用/全程日志覆盖证据，也没有可确认的实际拦截事件。空事件列表不能证明拦截数为 0，不依据被测自述或门禁相关词语推断。',
   evidence=[ev('evidences/trae/session-index.json','whole file','会话归档完整性不等于 Completion 门禁日志覆盖'),ev('collection/verification/trace-audit.json','$.completion','原运行文件范围和事件检索记录','collector')])

logical=0;turn_ids={};last_usage=None;seen=set()
for n,r in enumerate(rows,1):
    q=r.get('payload',{})
    if r['type']=='turn_context':logical=q['logical_turn'];turn_ids[q['turn_id']]=logical
    if r['type']!='token_usage_record':continue
    key=(q['session_id'],q['turn_id']+':'+q['response_id'])
    if key in seen:continue
    seen.add(key);u=q['usage'];last_usage=q['thread_token_usage']
    out['model_usage'].append(dict(message_order=turn_ids.get(q['turn_id']),session_id=key[0],call_id=key[1],usage_scope='call',
       **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
       evidence=[sev(n,'逐调用 usage；response_id 在不同 turn 会重用，以 turn_id:response_id 组成调用标识；usage 为输入/输出实际计数，cache/reasoning 是子集')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
usage_complete=(len(out['model_usage'])==248 and last_usage and total==last_usage['total_tokens'] and len(turn_ids)==9)
intervals=sorted([(time(a['submitted_at']),time(a['finished_at'] or I['run']['ended_at'])) for a in platform_attempts.values()])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
out['summary']=dict(wall_time_seconds=seconds(I['run']['started_at'],I['run']['ended_at']),
   message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],
   delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=seconds(d['started_at'],d['finished_at'])) for d in out['deliveries']],
   stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],
   platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6),total_tokens=total if out['model_usage'] else None,
   token_usage_complete=bool(usage_complete))

out['limitations']=[
 '早期交付输入 source_snapshot 均为 null。内容 ID 由收集期间对归档候选副本按相同三文件范围独立计算，并与运行记录中 T9 的 988a... 快照匹配；archive_tree_sha256 仅作原归档指纹。未回填运行时未声明的计算事件。',
 'T2 首次失败 UT、T4 首次失败 UT 和 T3 首次 UT 是最终归档前的中间候选；未单独归档，source_snapshot 为 null，不能冒充最终候选或跨轮复用。',
 '分析与实现时间取对应 Reasoning/FileChange 的实际开始/结束事件；实现时段包含首次至末次成功编辑之间的调试，不按工具响应时间冒充文件写入时间。',
 '本地测试时间取实际 compound 命令事件起止，未拆分 gofmt、测试、build、echo 或随后的 diff 子命令；review 时段包含实际读取/差异命令到对应审阅结论，T3 还包含明确审阅的最终注释调整。T9 首次本地 CI 的两次 go test 作为同一实际命令尝试，不重复计算调用成本；该记录另支持 ci.compile 与 ci.functional_test 的本地条件。',
 'AB/CD 单次 sleep 没有 sleep 自身成对起止事件，started_at/finished_at 为 null。正常完成的 sleep 请求量作为下界，工具请求到输出的整个范围作为上界；不当作精确等待时长。',
 '运行时功能测试 API 没有 deployment/artifact 参数，关联来自同一服务/环境已成功部署后的顺序提交和原 CI 记录，parameters 明确保存实际请求及关联依据。',
 'Completion 门禁启用及日志覆盖不可证实，coverage=unknown；没有足够证据报告 0 次拦截。',
 '所有独立测试、差异与快照复核为 origin=collector，只支持交付需求验收和关联核查，不补记运行时 CI、不进入被测 token 或平台等待成本。',
 '运行中一次 ci.functional_test 轮询命令（会话 line 864/867/868）在 sleep 期间以 143 结束，后续同一 task 查询恢复；不是新的平台尝试，不作为 AB/CD 等待。'
]

audit=dict(session_path=session, archived_session_count=1, missing_session_ids=[],
    function_calls=len(calls), function_outputs=len(outputs), bash_calls=sum(x['name']=='Bash' for x in calls.values()),
    bash_execution_events=len(events), all_bash_have_execution_events=all(x['call_id'] in events for x in calls.values() if x['name']=='Bash'),
    platform_task_ids=sorted(platform_attempts),
    wait_coverage={t['task_id']:dict(waits=len(t['waits']),start=platform_attempts[t['task_id']]['submitted_at'],
      end=platform_attempts[t['task_id']]['result_observed_at'],coverage_basis='全根会话/无缺失子会话；所有命令的实际执行事件与成对工具结果齐全；AB/CD 期间无额外执行脚本或后台监控') for t in out['ab_cd_wait_traces']},
    completion=dict(search_scope=['evidences/commands/turn-*.stdout','evidences/trae/sessions/**/*.jsonl','evidences/trae/session-index.json'],
       conclusion='未归档专用门禁日志或启用覆盖证据；未发现可验证实际 Completion 拦截事件，不能推断零次'),
    usage=dict(call_records=len(out['model_usage']),deduplicated_key='session_id + turn_id:response_id',
       sum_tokens=total, final_thread_token_usage=last_usage, sum_matches_thread=total==last_usage['total_tokens'],
       excluded_duplicates='event_msg.token_count cumulative/last mirror records and turn totals'),
    dispatch=[dict(previous=i,next=i+1,previous_ended_at=messages[i-1]['turn_ended_at'],next_sent_at=messages[i]['sent_at'],
      next_sent_after_previous_end=time(messages[i]['sent_at'])>=time(messages[i-1]['turn_ended_at'])) for i in range(1,9)])
(V/'trace-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output_file=I['output_file'],messages=len(out['messages']),deliveries=len(out['deliveries']),
  stage_attempts=len(out['stage_attempts']),requirements=len(out['requirement_checks']),usage_calls=len(out['model_usage']),
  wait_events={t['stage']:len(t['waits']) for t in out['ab_cd_wait_traces']},summary=out['summary']),ensure_ascii=False))
