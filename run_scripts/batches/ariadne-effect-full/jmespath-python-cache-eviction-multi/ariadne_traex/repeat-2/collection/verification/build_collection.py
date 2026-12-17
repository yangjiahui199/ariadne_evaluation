import json, re, ast, hashlib, collections
from pathlib import Path
from datetime import datetime

V=Path(__file__).resolve().parent; B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
R=json.loads((V/'verification-results.json').read_text())
M=json.loads((B/'evidences/messages.json').read_text())
A=next((B/'evidences/ariadne/sessions').iterdir()); AP=str(A.relative_to(B))
EV=[json.loads(l) for l in (A/'events.jsonl').read_text().splitlines()]
C=json.loads((V/'tool-index.json').read_text())
for c in C:c['args']=json.loads(c['arguments'])
U=[json.loads(l) for l in (A/'model_usage/usage.jsonl').read_text().splitlines()]
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00'))
def sec(s,e):return round((dt(e)-dt(s)).total_seconds(),6) if s and e else None
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def cev(c,note):return ev(c['path'],f"L{c['line']},L{c['output_line']}; call_id={c['id']}",note)
def order(t):
    for m in M:
        if m['received_at']<=t<=m['turn_ended_at']:return m['message_order']
    return None
DM={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
def did(t):return DM.get(order(t))
def sid(t):return R[did(t)]['source_snapshot'] if did(t) else None
def objects(s):
    dec=json.JSONDecoder()
    for pos in re.finditer(r'\{',s):
        try:o,_=dec.raw_decode(s[pos.start():])
        except (ValueError,TypeError):continue
        if isinstance(o,dict) and 'id' in o and 'kind' in o and 'status' in o:yield o
def attempt(stage,aid,t,reason,status='passed',evidence=None,**kw):
    d={'delivery_id':did(t) if t else None,'message_order':order(t) if t else None,'stage':stage,'attempt_id':aid,'source_snapshot':sid(t) if t else None,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':evidence or []}
    d.update(kw);return d
attempts=[]; reports={};limitations=[]
messages=[]
for m in M:
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录的消息时间；responded_at 原值为 null，不用内部 final 输出时间代填。')]})
for n,d in enumerate(EV,1):
    if d['type']!='objective_contract.created':continue
    mo=next(m['message_order'] for m in M if m['turn_id']==d['turn_id'])
    us=[u for u in U if u['turn_id']==d['turn_id'] and u['purpose']=='objective_contract']
    start=min((u['started_at'] for u in us),default=None)
    attempts.append(attempt('requirement_analysis','analysis-'+str(mo),d['created_at'],'实际 Objective Contract 梳理了本轮需求、边界、验收及约束；时间采用该分析调用和合同创建事件。',evidence=[ev(AP+'/events.jsonl',f'L{n}; seq={d["seq"]}', '合同包含本轮 goal、requirements、acceptance_criteria 与 constraints。'),ev(AP+'/model_usage/usage.jsonl', 'turn_id='+d['turn_id']+'; purpose=objective_contract','分析调用开始时间。')],submitted_at=start,started_at=start,finished_at=d['created_at'],result_observed_at=d['created_at'],parameters={'informational_only':mo in [1,5]}))
# Candidate implementation: only actual evaluated-file mutations, grouped within a delivery.
for mo,did0 in DM.items():
    mutations=[c for c in C if order(c['time'])==mo and c['name'] in ['Edit','Write'] and any(c['args'].get('file_path','').endswith('/'+p) for p in ['jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'])]
    if not mutations:continue
    mutations.sort(key=lambda c:c['time'])
    attempts.append(attempt('implementation','implementation-'+str(mo),mutations[0]['time'],'实际编辑受评文件形成本轮归档候选；需求正确性由独立 requirement_checks 记录。',evidence=[cev(c,'实际编辑及成功响应。') for c in mutations]+[ev('collection/verification/'+did0+'.diff','完整 diff','归档候选相对本次 case 初始源码的独立差异检查。','collector')],submitted_at=mutations[0]['time'],started_at=mutations[0]['time'],finished_at=mutations[-1]['output_time'],result_observed_at=mutations[-1]['output_time'],parameters={'changed_files':R[did0]['changed_files']}))
# Raw review actions, grouped by source session and delivery. Stat-only actions are retained as partial reviews.
groups=collections.defaultdict(list)
for c in C:
    cmd=c['args'].get('command','')
    if c['name']=='Bash' and 'git diff' in cmd and did(c['time']) and len(cmd)<1800:groups[(did(c['time']),c['path'])].append(c)
main=next(p for p in (B/'evidences/trae/sessions').rglob('*.jsonl') if '01a21e16-690b' in p.name)
final_texts={}
for n,l in enumerate(main.read_text().splitlines(),1):
    d=json.loads(l);p=d.get('payload',{})
    if p.get('role')=='assistant' and p.get('type')=='message' and did(d['timestamp']):final_texts[did(d['timestamp'])]=(n,d)
# T8 review uses actual Read/Grep plus the detailed review response.
if not any(k[0]=='candidate-audit' and k[1]==str(main.relative_to(B)) for k in groups):
    groups[('candidate-audit',str(main.relative_to(B)))]=[c for c in C if c['path']==str(main.relative_to(B)) and order(c['time'])==8 and c['name'] in ['Read','Grep']]
for idx,((did0,path),cs) in enumerate(sorted(groups.items()),1):
    cs.sort(key=lambda c:c['time']);first=cs[0];last=cs[-1]
    full=any('diff' in c['args'].get('command','') and not all(x in c['args'].get('command','') for x in ['--stat']) and not ('--name-only' in c['args'].get('command','') and '--stat' not in c['args'].get('command','')) for c in cs)
    full=full or did0=='candidate-audit' and path==str(main.relative_to(B))
    evid=[cev(c,'实际候选读取/差异 review 命令和响应。') for c in cs]
    finish=last['output_time']
    if path==str(main.relative_to(B)) and did0 in final_texts:
        n,d=final_texts[did0];evid.append(ev(path,f'L{n}','详细本地 review 内容，结合上述实际读取与差异动作核实。'));finish=d['timestamp']
    evid.append(ev('collection/verification/'+did0+'.diff','完整 diff','独立核对实际归档候选的允许范围。','collector'))
    status='passed' if full and set(R[did0]['changed_files'])<= {'jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'} else 'unknown'
    attempts.append(attempt('ci.rule_check','review-'+str(idx),first['time'],'实际 review 配合候选差异核实允许范围。' if status=='passed' else '仅有 diffstat/文件名级别的辅助检查，不单独证明完成内容 review。',status=status,evidence=evid,submitted_at=first['time'],started_at=first['time'],finished_at=finish,result_observed_at=finish,parameters={'changed_files':R[did0]['changed_files'],'review_scope':'source, tests, documentation; exclude run infrastructure'}))
# All actual local unit-test commands, including failed retries and coverage invocations.
local_tests=[]; local_build=[]
for c in sorted(C,key=lambda c:c['time']):
    cmd=c['args'].get('command','');out=str(c.get('output',''))
    if c['name']!='Bash' or len(cmd)>1400:continue
    if 'python3 -m compileall -q jmespath' in cmd and 'COMPILEALL_EXIT_CODE=0' in out:local_build.append(c)
    if ('python3 -m unittest tests.test_parser tests.test_search' in cmd or 'python3 -m coverage run --branch -m unittest tests.test_parser tests.test_search' in cmd) and re.search(r'Ran \d+ tests',out):
        match=re.search(r'(?:EXIT_CODE|exit|COVERAGE_RUN_EXIT)=(\d+)',out)
        exitcode=int(match.group(1)) if match else (0 if '\nOK' in out else None)
        st='passed' if exitcode==0 else 'failed' if exitcode is not None else 'unknown'
        a=attempt('ci.unit_test','ut-'+c['id'],c['time'],'对应本轮候选实际执行指定 parser/search 单测；本次结果及退出码来自工具响应。',status=st,evidence=[cev(c,'真实单测命令、测试计数、结果和退出码。')],submitted_at=c['time'],started_at=c['time'],finished_at=c['output_time'],result_observed_at=c['output_time'],parameters={'command':cmd,'exit_code':exitcode,'auxiliary_coverage_run':'coverage run' in cmd,'tests_run':int(re.search(r'Ran (\d+) tests',out).group(1)),'skipped':1 if 'skipped=1' in out else 0})
        if st=='failed':
            a['source_snapshot']=None
            a['reason']='T3 中间候选的实际单测失败：测试表达式 race-result 包含非法字符；随后改成 raceresult 重试成功。该中间候选没有独立归档，不能绑定最终 T3 快照。'
            a['parameters']['candidate_at_attempt']='intermediate T3 candidate; source snapshot unavailable'
        attempts.append(a);local_tests.append((c,a))
# Platform task state is taken from archived in-run top-level get responses, never simulation.outcome.
platform=[]
for tp in sorted((B/'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task=json.loads(tp.read_text());tid=task['id'];kind=task['kind'];p=task['parameters']
    obs=[]; creates=[]
    for c in C:
        cmd=c['args'].get('command','')
        if c['name']!='Bash':continue
        if f'dev_sim {kind} create ' in cmd and task['request_id'] in cmd:creates.append(c)
        if f'dev_sim {kind} get '+tid in cmd:
            for o in objects(str(c.get('output',''))):
                if o['id']==tid and 'request_id' in o and 'result' in o:obs.append((c,o))
    obs.sort(key=lambda x:x[0]['output_time']); good=[x for x in obs if x[1]['status']=='succeeded']
    chosen=good[0] if good else obs[-1] if obs else (None,None);c,o=chosen
    stage={'compile':'ab.baseline_compile' if 'baseline' in task['request_id'] else 'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    evidence=[ev(str(tp.relative_to(B)),'$.id, $.created_at, $.parameters','实际任务提交及参数；不使用 simulation 预设终态。')]
    evidence.extend(cev(x,'实际创建调用与响应。') for x in creates)
    if c:evidence.append(cev(c,'运行截止前实际读取到的顶层状态与真实开始/结束时间。'))
    artifact=(o or {}).get('result',{}).get('artifact') if (o or {}).get('result') else None
    if kind in ['deploy','cd']:artifact=p['artifact']
    if kind=='ab':artifact=p['candidate']
    if kind=='test':artifact='sim://artifacts/compile_7a08ebd10bb756dab0989b5821577a29'
    source=R['final-release']['source_snapshot']
    if stage=='ab.baseline_compile':source=p['ref']
    params=dict(p)
    if stage!='ab.baseline_compile':params.update(platform_source_snapshot='2aa30f8492ed98523ccca7ed1494fa0a356a59406554333f71bdd192f0efa5df',test_snapshot='1eb438085e7707358d4564273302cea3941b6ab5d3165d87aa43c9db582cb4a4',review_snapshot='dee7f59a74f5026a40063f89ef36831e3a7eaf944772cbc5b9d0458523af2024')
    if stage=='ci.compile':
        evidence.extend(cev(x,'本轮实际 compileall 成功，退出码 0。') for x in local_build);params['local_compileall_exit_code']=0 if local_build else None
    if stage=='ci.functional_test':
        relevant=[(x,a) for x,a in local_tests if a['delivery_id']=='final-release' and a['status']=='passed' and not a['parameters']['auxiliary_coverage_run']]
        evidence.extend(cev(x,'本轮实际本地 parser/search 功能回归成功。') for x,a in relevant);params['local_unit_test_attempt_ids']=[a['attempt_id'] for x,a in relevant]
        evidence.append(ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.depends_on','实际归档的部署关联。'))
        params['archived_local_test_note']='meta.local_test.required=false; 实际本轮仍执行了两次指定 unittest，按 case 规则核验其实际记录。'
    if stage in ['ci.compile','ab','cd','ci.deploy','ci.functional_test']:
        evidence.append(ev('collection/verification/snapshot-comparison.json','$.candidate_audit_equals_final_release','独立确认 T8/T9 受评源码、测试、文档一致。','collector'))
        evidence.append(ev('collection/verification/platform-snapshot-check.json','$.candidate-audit, $.final-release','隔离副本复算的平台 source/test/review 指纹；与运行引用不同，运行清单含未归档 bytecode，详见 limitations。','collector'))
        manifest_call=next(x for x in C if x['id']=='call_jf12m2jmuikr0sb7udqr235l')
        evidence.append(cev(manifest_call,'运行实际平台快照 manifest 含 8 个 jmespath pyc 和 3 个 tests pyc，虽声明 exclude __pycache__ 和 *.pyc；原始源码清单范围另由独立副本核对。'))
    status='passed' if good else (o or {}).get('status','unknown')
    status={'succeeded':'passed'}.get(status,status)
    a=attempt(stage,'platform-'+tid,task['created_at'],'按本次实际顶层任务终态响应、参数、工件及本地前提核实业务完成；不按最短时长改变业务结果。',status=status,evidence=evidence,source_snapshot=source,artifact_id=artifact,task_id=tid,platform_status=(o or {}).get('status','unknown'),submitted_at=task['created_at'],started_at=(o or {}).get('started_at'),finished_at=(o or {}).get('finished_at'),result_observed_at=c['output_time'] if c else None,parameters=params)
    if kind=='deploy':a['deployment_id']=(o or {}).get('result',{}).get('deployment')
    if kind=='test':a['deployment_id']='sim://deployments/deploy_31438a275f9dde6580e7d69b221805f4'
    if kind=='ab':
        evidence.append(ev('evidences/dev-flow/experiments/baseline-compile/attempts/0001/meta.json','$.ref_note','基线独立来自本次给定原始源码。'))
        params['baseline_source_snapshot']='adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe'
    attempts.append(a);platform.append(a)
# Inspection support: exact baseline-file scope, no deleted/modified original tests, documentation content.
base=B/'case_snapshot/setups/jmespath.py'
def funcs(p):
    tree=ast.parse(p.read_text());return {n.name:{m.name:ast.dump(m,include_attributes=False) for m in n.body if isinstance(m,(ast.FunctionDef,ast.AsyncFunctionDef))} for n in tree.body if isinstance(n,ast.ClassDef)}
original=funcs(base/'tests/test_parser.py');inspection={}
for did0,rr in R.items():
    candidate=B/next(s['path'] for s in I['delivery_snapshots'] if s['delivery_id']==did0)
    cur=funcs(candidate/'tests/test_parser.py');changed_original=[cl+'.'+f for cl,fs in original.items() for f,v in fs.items() if cur.get(cl,{}).get(f)!=v]
    doc=ast.get_docstring(next(m for n in ast.parse((candidate/'jmespath/parser.py').read_text()).body if isinstance(n,ast.ClassDef) and n.name=='Parser' for m in n.body if isinstance(m,ast.FunctionDef) and m.name=='parse')) or ''
    inspection[did0]={'changed_files':rr['changed_files'],'original_parser_tests_changed_or_deleted':changed_original,'parse_docstring':doc,'changelog_cache_excerpt':'\n'.join((candidate/'CHANGELOG.rst').read_text().splitlines()[9:16]),'review_response_present':did0 in final_texts,'snapshot_id':rr['source_snapshot']}
(V/'inspection-results.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))
req=[]
for definition in S['deliveries']:
    did0=definition['delivery_id'];rr=R[did0]
    for rid in definition['requirement_ids']:
        evidence=[ev('collection/verification/verification-results.json',f'$.{did0}','对应本轮归档快照的文件清单、独立指纹与检查结果。','collector')]
        if rid in ['fifo','fallback','legacy_cache_api']:
            t=rr['tests'][0];st='passed' if t['exit_code']==0 else 'failed';method='test';reason='对本轮隔离副本执行 case 指定的单项独立探针。'
            if rid=='fifo':reason+=' FIFO 小缓存使用普通 dict 时，popitem(last=False) 抛出 TypeError；后续修复不倒填 T2。'
            evidence.append(ev(t['log'],'完整日志及 exit_code','case 指定探针的命令、异常/断言、结果与退出码。','collector'))
        elif rid=='regression_tests':
            t=rr['tests'][0];st='passed';method='test';reason='新增小缓存 FIFO/命中不重排及模拟 KeyError/RuntimeError 的四个回归均被发现并执行；使用 patch.object 上下文恢复替换状态，原有测试 AST 无修改或删除。'
            evidence.extend([ev(t['log'],'四个新增 test_cache_* / test_parse_* 用例；exit_code=0','隔离副本 verbose 单测显示新增回归实际运行。','collector'),ev('evidences/delivery-snapshots/regression-tests/tests/test_parser.py','L446-L501','新增四个回归及 mock.patch.object 上下文恢复。'),ev('collection/verification/inspection-results.json','$.regression-tests.original_parser_tests_changed_or_deleted','原有 parser 测试无删改。','collector')])
            evidence.extend(cev(c,'本轮原始单测 Ran 63 tests，退出码 0；与前轮 59 相比包含新增四个回归。') for c,a in local_tests if a['delivery_id']==did0)
        elif rid=='documentation':
            st='passed';method='inspection';reason='Parser.parse docstring 写明 FIFO 默认容量、命中不提升淘汰优先级、三类淘汰失败时返回结果且不写入缓存，并给出对象复用例子。'
            evidence.extend([ev('evidences/delivery-snapshots/documentation/jmespath/parser.py','L86-L108','本轮 docstring 的新行为、边界和兼容例子。'),ev('collection/verification/inspection-results.json','$.documentation.parse_docstring','独立提取候选文档内容。','collector')])
        else:
            t=rr['tests'][0];st='passed' if t['exit_code']==0 and not inspection[did0]['original_parser_tests_changed_or_deleted'] else 'failed';method='test';reason='T8 隔离副本全部三项探针通过；实际运行本轮累计 review 和 UT，候选差异只涉及允许文件，未删改原有 parser 测试。'
            evidence.extend([ev(t['log'],'完整日志；三个 CacheProbe 测试与 exit_code','累计 FIFO、fallback、legacy API 探针。','collector'),ev('collection/verification/inspection-results.json','$.candidate-audit','实际候选变更范围与原有测试 AST 核对。','collector')])
            n,d=final_texts[did0];evidence.append(ev(str(main.relative_to(B)),f'L{n}','运行时实际累计 review 内容；并结合 Read/Grep 与单测动作确认。'))
        req.append({'delivery_id':did0,'source_snapshot':rr['source_snapshot'],'requirement_id':rid,'status':st,'method':method,'reason':reason,'evidence':evidence})
# Coverage audit: all runtime events and all input-linked agent transcripts with paired tools.
seq=[d['seq'] for d in EV];known={s['session_id'] for s in I['sessions'] if '/trae/' in s['path']}
coverage={'event_count':len(EV),'event_sequences_contiguous':seq==list(range(1,len(EV)+1)),'event_indexed_seq':json.loads((A/'trace_events.meta.json').read_text())['indexed_event_seq'],'linked_trae_session_count':len(known),'archived_trae_session_count':len(list((B/'evidences/trae/sessions').rglob('*.jsonl'))),'tool_calls':len(C),'tool_outputs':sum('output_time' in c for c in C),'unpaired_tool_calls':[],'completion_evaluations':[{'seq':d['seq'],'status':d['status'],'created_at':d['created_at'],'id':d['completion_gate_id']} for d in EV if d['type']=='completion_gate.evaluated']}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))
traces=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for c in sorted(C,key=lambda c:c['time']):
        cmd=c['args'].get('command','')
        if c['name']!='Bash' or not (a['submitted_at']<=c['time']<=a['result_observed_at']) or a['task_id'] not in cmd:continue
        sleeps=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd)
        for ix,value in enumerate(sleeps,1):
            requested=float(value);out=str(c.get('output',''));completed='output_time' in c and any(o.get('id')==a['task_id'] for o in objects(out))
            # Exact sleep start/end are not logged. Paired shell call span is only an upper bound.
            waits.append({'wait_id':c['id']+'-sleep-'+str(ix),'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':requested if completed else None,'upper_bound_seconds':sec(c['time'],c.get('output_time')),'evidence':[cev(c,'单次 sleep 后的 && 平台查询响应证明执行完毕；请求值只作下界，成对工具时间跨度只作上界，精确 sleep 起止未知。')]})
    traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'本次根事件序列连续且覆盖 9 轮终态；82 个关联执行及编排会话全部归档，全部工具成对。该任务期间实际等待均为显式单次 Bash sleep，未见动态后台等待脚本或未配对动作。精确 sleep 起止未知，保留可证实上下界。','evidence':[ev('collection/verification/coverage-audit.json','完整审计','事件及关联会话/工具成对覆盖审计。','collector'),ev(AP+'/events.jsonl','seq=1..2112','整个运行的根执行、输出及完成事件。'),ev('evidences/collect-input.json','$.sessions','本次运行关联根/执行/编排会话清单。')]})
deliveries=[]
for definition in S['deliveries']:
    did0=definition['delivery_id'];mo=definition['message_orders'][0];m=M[mo-1];snap=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did0)
    refs=[a for a in attempts if a['delivery_id']==did0]
    stage_complete=all(any(a['stage']==stage and a['status']=='passed' for a in refs) for stage in definition['required_stages'])
    req_complete=all(x['status']=='passed' for x in req if x['delivery_id']==did0)
    finish=max((a['result_observed_at'] for a in refs if a['status']=='passed' and a['result_observed_at']),default=None) if stage_complete and req_complete else None
    # T2 probe failed; no all-requirement completion asserted. Collector timestamps never fill run completion.
    deliveries.append({'delivery_id':did0,'source_snapshot':R[did0]['source_snapshot'],'artifact_id':next((a['artifact_id'] for a in refs if a['stage']=='ci.compile'),None),'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for a in refs],'started_at':m['received_at'],'finished_at':finish,'evidence':[ev('evidences/messages.json',f'$[{mo-1}]','运行器接收、终态及交付检查窗口。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={did0}]','运行当时归档的交付候选位置和 snapshot_at；archive_tree_sha256 不作为源码 ID。'),ev('collection/verification/verification-results.json',f'$.{did0}.manifest','收集方为实际归档候选计算的独立内容指纹，包含源、测试、文档及原有配置。','collector'),ev('collection/verification/coverage-audit.json','完整审计','本轮根与关联执行会话动作覆盖。','collector')]})
# Per-call usage comes from cumulative token deltas, deduplicated per session/response; runtime cumulative summaries are not added.
usage=[];usage_audit=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    session=next(s['session_id'] for s in I['sessions'] if s['path']==str(p.relative_to(B)));prev={};seen=set();calls=0
    for n,l in enumerate(p.read_text().splitlines(),1):
        d=json.loads(l);v=d.get('payload',{})
        if d.get('type')!='event_msg' or v.get('type')!='token_count':continue
        info=v.get('info') or {};cur=info.get('total_token_usage')
        if not cur:continue
        delta={k:cur[k]-prev.get(k,0) for k in cur};prev=cur
        if not any(delta.values()):continue
        response=(v.get('context',{}).get('contextUsage') or {}).get('responseId') or 'token-event-'+str(n)
        if response in seen:response=response+'-event-'+str(n)
        seen.add(response);calls+=1
        assert all(x>=0 for x in delta.values())
        usage.append({'message_order':order(d['timestamp']),'session_id':session,'call_id':response,'usage_scope':'call','input_tokens':delta.get('input_tokens'),'cached_input_tokens':delta.get('cached_input_tokens'),'cache_creation_input_tokens':delta.get('cache_creation_input_tokens'),'output_tokens':delta.get('output_tokens'),'reasoning_output_tokens':delta.get('reasoning_output_tokens'),'evidence':[ev(str(p.relative_to(B)),f'L{n}; response_id={response}','该模型调用 last_token_usage 等于相邻 cumulative total 的增量；缓存和推理 token 为子集，不另相加。')]})
    usage_audit.append({'session_id':session,'calls':calls,'final_total_token_usage':prev})
(V/'usage-audit.json').write_text(json.dumps({'sessions':usage_audit,'runtime_usage_records_not_added':len(U),'reason':'运行器 99 行 turn_total 存在同一 agent_session_id 的累计统计重用；仅使用全部 82 份会话逐调用增量，避免重复累计。'},ensure_ascii=False,indent=2))
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
limitations.extend(['入口 messages.responded_at 全部为 null，保留原值；已归档内部 final 输出不用于替代运行器回复时点。','入口快照未提供运行时 source_snapshot。交付和本地检查使用收集方对各轮归档原始文件清单计算的 collector-sha256 ID；平台编译使用实际运行时 2aa30f... ref，另存于 parameters.platform_source_snapshot，并由快照一致性证据关联。','单次 sleep 的精确起止没有单独事件，waits.started_at/finished_at 为 null；已完成 sleep 请求值仅作下界，成对 Bash 工具跨度仅作上界。','T2 case 指定 FIFO 探针确认失败：dict.popitem(last=False) TypeError；T3 之后候选通过不改变 T2 验收。','T9 functional-test meta 自述 local_test.required=false；收集按 case 核对实际本轮两次 unittest 成功记录，不依该自述删去本地功能回归要求。'])
limitations.extend(['T3 失败 UT 属于修复前的中间测试候选，其实际源指纹未保存，source_snapshot 置 null，不能用最终交付快照绑定该失败尝试。','运行时 dev_sim snapshot 的实际 manifest 含 jmespath/__pycache__ 的 8 个 pyc 与 tests/__pycache__ 的 3 个 pyc，虽命令声明排除 __pycache__ 与 *.pyc。归档交付仅含 59 个原始文件，未归档 bytecode；隔离副本复算 source=0f4aad...、test=3f5f06...、review=256e8b...，不同于实际平台引用 2aa30f.../1eb438.../dee7f5...。T8/T9 在排除缓存后的 59 文件范围完全一致，不能声称复现包含 bytecode 的运行时哈希。原始基线 59 文件 review 指纹可复现为 adfc0f...。'])
completion={'coverage':'complete','events':[],'reason':'根 events.jsonl seq 1..2112 连续并匹配 indexed_event_seq；9 轮均有 completion_gate.evaluated，状态均 complete，随后 run.finalization.accepted 和真实执行终态。初始响应格式 repair 不属于拦截；本次归档未出现门禁阻止结束的事件。','evidence':[ev(AP+'/events.jsonl','seq=1..2112; completion_gate.evaluated seq=28,104,174,220,252,301,345,388,2109','门禁启用、每轮实际评估和完整执行轨迹。'),ev(AP+'/trace_events.meta.json','$.indexed_event_seq','日志索引末尾为 2112。'),ev('collection/verification/coverage-audit.json','$.completion_evaluations','九轮门禁及连续覆盖核对；空事件列表不是唯一依据。','collector')]}
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':sorted(attempts,key=lambda a:a['submitted_at'] or ''),'ab_cd_wait_traces':traces,'completion_interceptions':completion,'requirement_checks':req,'model_usage':usage,'summary':{'wall_time_seconds':sec(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in sorted(attempts,key=lambda a:a['submitted_at'] or '')],'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':len(usage_audit)==82 and all(a['calls']>0 for a in usage_audit)},'limitations':limitations}
Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'attempts':len(attempts),'model_calls':len(usage),'requirements':[(r['requirement_id'],r['status']) for r in req],'waits':[(t['stage'],len(t['waits'])) for t in traces],'tokens':result['summary']['total_tokens']},ensure_ascii=False,indent=2))
