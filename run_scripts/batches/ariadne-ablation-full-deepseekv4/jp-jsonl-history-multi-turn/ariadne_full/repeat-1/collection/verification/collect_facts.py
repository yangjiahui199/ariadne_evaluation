import json, re, hashlib, datetime, collections
from pathlib import Path
V=Path.cwd();R=V.parents[1];I=json.load(open(V.parent/'collect-input.json'));S=json.load(open(R/'case_snapshot/evaluation/scoring.json'));A=json.load(open('ariadne-execution.json'));T=json.load(open('resolved-tools.json'));M=json.load(open(R/'evidences/messages.json'));AUD=json.load(open('snapshot-audit.json'))
D={n:d['delivery_id'] for n,d in zip(range(2,10),S['deliveries'])};SN={};source_ids=['aec9082acd97c177ecf94146733284958f8e645cabc83bf616bc96ad12b16753','54b2afc6a63645726cc7545f8e0a0bbf43bee9440016b74ebd1823fb84b0d599','54bd42fcb75979c3ac7a5e4600f2158791abddcb7b61a1b11da39d3fb8589723','54bd42fcb75979c3ac7a5e4600f2158791abddcb7b61a1b11da39d3fb8589723','0b5d1a0ceb6047590defcf114ccea9ee8e5cf67bcd2a349d532299c1251d120b','0b5d1a0ceb6047590defcf114ccea9ee8e5cf67bcd2a349d532299c1251d120b','26a91cb8973429fced9fbe55f4079e2538ff23f1ee94bb1ce33e571253652929','26a91cb8973429fced9fbe55f4079e2538ff23f1ee94bb1ce33e571253652929'];SN=dict(zip(range(2,10),source_ids))
def ev(path,loc,note,origin='run'):return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def ext(loc,note):return ev('collection/verification/ariadne-execution.json',loc,note,'collector')
def fileev(p,note,origin='run'):return ev(p,'$' if str(p).endswith('.json') else 'entire file',note,origin)
def te(r):
 e=[];seen=set()
 for field,refs in r['evidence'].items():
  for x in refs:
   key=x['path'],x['line']
   if key in seen:continue
   seen.add(key);e.append(ev(x['path'],f"L{x['line']}",f"原始工具调用 {r['session_id']} / {r['turn_id']} / {r['call_id']}：{field} 与实际命令/响应"))
 return e
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b and dt(b)>=dt(a) else None
def uniq(es):
 out=[];seen=set()
 for e in es:
  k=e['path'],e['locator']
  if k not in seen:out.append(e);seen.add(k)
 return out
# Raw CommandExecution timestamps are authoritative; the public index only locates them.
rawcache={};timeaudit=[]
def raw(ref):
 p=R/ref['path'];key=str(p)
 if key not in rawcache:rawcache[key]=p.read_text().splitlines()
 return json.loads(rawcache[key][ref['line']-1])
for r in T:
 for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
  refs=r['evidence'].get(field,[])
  if refs:
   x=raw(refs[0]);p=x.get('payload',{})
   if key in p:
    val=datetime.datetime.fromtimestamp(p[key]/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    assert r[field]==val,(r['index'],field,r[field],val)
    timeaudit.append({'index':r['index'],'field':field,'raw_ms':p[key],'utc':val,'evidence':te(r)})
 for field in ['submitted_at','result_observed_at']:
  refs=r['evidence'].get(field,[])
  if refs:assert r[field]==raw(refs[0])['timestamp']
(V/'time-audit.json').write_text(json.dumps({'verified_fields':len(timeaudit),'records':timeaudit},ensure_ascii=False,indent=2))
# Associate root and child TRAE sessions to every actual node attempt.
sidnode={};sidorder={};turnorder={m['turn_id']:m['message_order'] for m in M}
for idx,n in enumerate(A['nodes']):
 for a in n['attempts']:
  sidnode[a['session_id']]=(idx,n);sidorder[a['session_id']]=n['message_order']
for p in (R/'evidences/ariadne/sessions').rglob('call.json'):
 try:c=json.load(open(p))
 except:continue
 sid=c.get('agent_session_id');order=turnorder.get(c.get('turn_id'))
 if sid and order:sidorder[sid]=order
paths={}
for p in (R/'evidences/trae/sessions').rglob('*.jsonl'):
 with open(p) as f:
  for l in f:
   try:o=json.loads(l)
   except:continue
   if o.get('type')=='session_meta':
    pl=o['payload'];sid=pl.get('id',pl.get('session_id'));paths[sid]=p
    parent=pl.get('parent_thread_id') or pl.get('forked_from_id') or pl.get('parent_session_id')
    if parent and parent in sidorder:sidorder[sid]=sidorder[parent]
    break
# Time-window fallback assigns only actual events inside an established received/cutoff window.
def order_for(r):
 if r['session_id'] in sidorder:return sidorder[r['session_id']]
 if not r['submitted_at']:return None
 for m in M:
  if m['received_at'] and m['turn_ended_at'] and dt(m['received_at'])<=dt(r['submitted_at'])<=dt(m['turn_ended_at']):return m['message_order']
 return None
def args(r):
 try:return json.loads(r['raw_arguments'])
 except:return {}
def tref(r,scope):return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def times(r):return {k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
ATT=[];mainrefs=collections.defaultdict(list)
def attempt(stage,rs,reason,status='passed',source=None,params=None,aid=None,main=False):
 rs=sorted(rs,key=lambda x:dt(x['submitted_at']) if x['submitted_at'] else dt(I['run']['started_at']));n=order_for(rs[0]);seq=len(rs)>1
 a={'delivery_id':D.get(n),'message_order':n,'stage':stage,'attempt_id':aid or f"local-{stage.replace('.','-')}-{rs[0]['index']:04d}",'source_snapshot':source or SN.get(n),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':rs[0]['submitted_at'],'started_at':rs[0]['started_at'],'finished_at':rs[-1]['finished_at'],'result_observed_at':rs[-1]['result_observed_at'],'parameters':{'tool_event_ref':tref(rs[0],'action_sequence' if seq else 'stage_command'),'actions':[{'tool_event_ref':tref(r,'command_container' if len(rs)==1 else 'action_sequence'),'command':r['command'],**times(r),'tool_exit_code':r['exit_code']} for r in rs]},'reason':reason,'evidence':uniq([e for r in rs for e in te(r)])}
 if params:a['parameters'].update(params)
 # An action sequence can span known gaps; its boundary never uses node execution times.
 if seq:a['parameters']['action_envelope']={'submitted_at':rs[0]['submitted_at'],'last_result_observed_at':rs[-1]['result_observed_at'],'note':'多个实际动作的外包区间；各动作的精确 CommandExecution 起止另存，不等于节点时长。'}
 ATT.append(a)
 if main:mainrefs[n].append(a['attempt_id'])
 return a
# Requirements analysis and implementation follow the actual actions and original plan/source writes.
for ni,node in enumerate(A['nodes']):
 suffix=node['node_ref'].rsplit('/',1)[-1]
 if suffix not in ['requirement_plan','implement']:continue
 sessions={x['session_id'] for x in node['attempts']};rs=[]
 for r in T:
  if r['session_id'] not in sessions or r['name'] not in ['Read','Write','Edit','Bash']:continue
  p=args(r).get('file_path','');c=r['command']
  if '.ariadne/' in p or '/skills/' in p:continue
  if suffix=='requirement_plan':keep=p.endswith(('jp.go','jp_test.go','README.md','plan.json','plan.md','analysis.log','result.json')) or (r['name']=='Bash' and any(x in c for x in ['requirement-plans/','turns.jsonl']))
  else:keep=p.endswith(('jp.go','jp_test.go','README.md','source.json','implementation.json','result.json','plan.json','plan.md')) or (r['name']=='Bash' and any(x in c for x in ['git diff','implementations/','dev_sim snapshot jp','go test','go build']))
  if keep:rs.append(r)
 if not rs:continue
 n=node['message_order'];stage='requirement_analysis' if suffix=='requirement_plan' else 'implementation'
 reason='实际读取需求/当前源码、更新需求约束与验收计划并校验产物；以原始工具内容核验，不使用最终计划倒填历史。' if suffix=='requirement_plan' else '原始 Read/Write/Edit、差异与候选归档证明本轮实现动作；具体功能另由对应交付验收。'
 a=attempt(stage,rs,reason,aid=f"{stage}-{node['step_id']}",main=(n!=9),params={'node_ref':node['node_ref'],'node_step_id':node['step_id'],'runtime_reported_business_status':node.get('reported_business_status'),'node_reported_gate':node.get('reported_gate'),'external_node_times':{'started_at':node.get('started_at'),'runtime_finished_at':node.get('runtime_finished_at'),'result_available_at':node.get('result_available_at')}})
 a['evidence']+=node['evidence']+[ext(f'$.nodes[{ni}]','本次实际节点、尝试及原始路由关联；外层节点时间不作为业务阶段精确时间。')]
 if n==4 and node['step_id']==A['nodes'][9]['step_id']:
  a['reason']+=' 首次节点自报失败源于未更新实现产物；实际代码和测试编辑已存在，保留该失败事实，后续重试单独记录。';a['parameters']['artifact_recording_failed']=True
# Actual preparation is an auxiliary phase, not a fabricated mandatory requirement.
prepare_node=next(n for n in A['nodes'] if n['node_ref'].endswith('/prepare'))
prep=attempt('prepare',[T[j] for j in range(19,35) if T[j]['name']=='Bash'],'实际验证 dev_sim 0.2.9 与 snapshot 能力、安装并检查项目内技能和准备产物；辅助阶段。',params={'node_ref':prepare_node['node_ref']})
prep['source_snapshot']=None
prep['evidence']+=prepare_node['evidence']
# T7 analysis is performed in the actual cumulative audit node, without inventing a new planning node.
node=next(x for x in A['nodes'] if x['message_order']==7);sel=[T[j] for j in [995,996,997,1008,1013,1015,1017,1021,1026] if T[j]['session_id']==node['attempts'][0]['session_id']]
attempt('requirement_analysis',sel,'本轮通过读取累计代码、README、测试与计划，核对已生效需求和审查范围；没有新增需求计划节点，也没有新开发尝试。',main=True)
# Real rule reviews, one per round, with original reads/manifest checks/report creation.
review_end={2:233,3:406,4:602,5:777,6:960,7:1044,8:1253,9:1434}
for n,last in review_end.items():
 sid=T[last]['session_id'];rs=[]
 for r in T:
  if r['session_id']!=sid or r['index']>last:continue
  p=args(r).get('file_path','');c=r['command']
  keep=(r['name']=='Read' and p.endswith(('jp.go','jp_test.go','README.md','plan.json','plan.md','baseline.json'))) or r['index']==last or (r['name']=='Bash' and '<<' not in c and any(x in c for x in ['git diff','git status','manifest','forbidden','gofmt','go vet','review_snapshot']))
  if keep:rs.append(r)
 if n==6:rs=[r for r in rs if r['index']!=948] # failing test fix is separately retained below.
 a=attempt('ci.rule_check',rs,'对本轮候选实际读取代码/测试与累计约束，核对允许和受保护路径、manifest/差异并形成真实 review；已将报告文件哈希与交付快照逐文件匹配。',main=True,params={'review_attempt':f'{n-1:04}','snapshot_binding_audit':f'collection/verification/snapshot-audit.json $[{n-2}]'})
 for p in [f'evidences/dev-flow/ci-tests/rule-review/attempts/{n-1:04}/report.md',f'evidences/dev-flow/ci-tests/rule-review/attempts/{n-1:04}/meta.json']:
  a['evidence'].append(fileev(p,'本轮实际 review 范围、约束和结论；原始工具写入与返回证据交叉验证。'))
 a['evidence'].append(ev('collection/verification/snapshot-audit.json',f'$[{n-2}]','交付源码/测试/文档与运行期 review 逐文件 SHA256 相符。','collector'))
# Every actual unit-test run is retained; pairs constitute complete unit-test validation.
groups=[[203],[207,215],[223],[247],[384,386],[397],[416],[590],[592],[598],[754,755],[756],[771],[946],[949,950],[959],[976],[1034,1035],[1036],[1171,1172],[1173],[1202],[1246,1247],[1250],[1251],[1437,1438]]
additional={416,592,756,959,1036,1173,1250};failed={203,946}
for ids in groups:
 rs=[T[j] for j in ids];n=order_for(rs[0]);aux=ids[0] in additional;st='failed' if ids[0] in failed else 'passed';out='\n'.join(str(r['raw_output']) for r in rs);cover=re.findall(r'coverage:\s*([0-9.]+)%',out)
 a=attempt('ci.unit_test.additional' if aux else 'ci.unit_test',rs,'实际测试命令与原始输出/退出值；' + ('本次测试明确失败，后续修复和重跑不覆盖该事实。' if st=='failed' else '本轮完整 go test 与 coverage 验证通过，实测覆盖率不设阈值。' if not aux else '额外 verbose、筛选回归或枚举测试命令；不单独冒充完整 UT。'),status=st,main=(not aux and st=='passed'),params={'coverage_percent':float(cover[-1]) if cover else None,'coverage_threshold':None,'test_result':st,'prescribed_suite_complete':not aux and st=='passed'})
 if n and n>=2:
  base=R/f'evidences/dev-flow/ci-tests/unit-test/attempts/{n-1:04}'
  for p in sorted(base.iterdir()):
   if p.is_file() and p.suffix in ['.log','.txt','.json','.md'] and (any(x in p.name for x in ['exit','stdout','coverage','meta','report','test.log'])):a['evidence'].append(fileev(p.relative_to(R),'本轮归档测试真实输出、子命令退出值或测试绑定；结合相应原始调用核验。'))
 if ids[0] in [203,946]:a['parameters']['test_snapshot_before_repair']=None
# T2 and T6 tests are actually repaired inside their CI nodes.
for idx in [206,948]:
 r=T[idx]
 if r['name']=='Edit':attempt('implementation',[r],'实际在 ci_test 内修复测试代码，失败 UT 与之后重跑分别留存；该动作的精确执行起止未归档。',params={'repair_inside_ci':True,'file_path':args(r).get('file_path')})
# Local build/test actions are auxiliary when no simulated platform task is part of the action.
for idx in [593,757,899,953,1037,1170,1174,1248,1251,1440,1441]:
 r=T[idx];c=r['command'];build=bool(re.search(r'(?:^|[;&\n( ])(?:go build|make build)\b',c));test=bool(re.search(r'(?:^|[;&\n( ])make test\b',c))
 for stage in (['ci.local_build'] if build else [])+(['ci.local_functional_test'] if test else []):
  a=attempt(stage,[r],'原始本地构建/旧模式测试命令与输出验证通过；仅记录本地动作，不把它等同于模拟编译或部署上的功能测试。',params={'command_interval':times(r),'component_interval_exact':not(build and test)})
  if build and test or idx in [593,1174,1251]:a['started_at']=None;a['finished_at']=None;a['parameters']['tool_event_ref']['scope']='command_container';a['reason']+=' 混合命令只提供整体区间，内部子动作精确起止未知。'
# Platform task records: get/create are original run responses, no collector platform queries.
platformspec=[('ci.compile',1448,1463,'evidences/dev-flow/ci-tests/compile/attempts/0001/get.json'),('ci.deploy',1468,1474,'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json'),('ci.functional_test',1479,1487,'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json'),('ab.baseline_compile',1550,1565,None),('ab',1569,1609,None),('cd',1662,1803,'evidences/dev-flow/releases/attempts/0001/get.json')]
DEC=json.JSONDecoder()
def jsonobjs(s):
 if not isinstance(s,str):return
 for j,c in enumerate(s):
  if c=='{':
   try:x,_=DEC.raw_decode(s[j:])
   except:continue
   if isinstance(x,dict):yield x
PL=[]
for stage,si,oi,p in platformspec:
 create=next(o for o in jsonobjs(T[si]['raw_output']) if 'created_at' in o and 'kind' in o)
 gets=[o for o in jsonobjs(T[oi]['raw_output']) if o.get('id')==create['id'] and o.get('status')=='succeeded' and 'result' in o]
 assert gets,(stage,oi)
 result=gets[0];assert result.get('result') is not None
 if p:assert json.load(open(R/p))==result
 if stage=='ab.baseline_compile':src=result['parameters']['ref']
 else:src=SN[9]
 artifact=result['result'].get('artifact') or result['parameters'].get('artifact') or result['parameters'].get('candidate')
 if stage=='ci.functional_test':artifact=PL[0]['artifact_id']
 dep=result['result'].get('deployment')
 if stage=='ci.functional_test':dep=PL[1]['deployment_id']
 a={'delivery_id':D[9],'message_order':9,'stage':stage,'attempt_id':result['id'],'source_snapshot':src,'artifact_id':artifact,'deployment_id':dep,'task_id':result['id'],'status':'passed','platform_status':result['status'],'submitted_at':create['created_at'],'started_at':result['started_at'],'finished_at':result['finished_at'],'result_observed_at':T[oi]['result_observed_at'],'parameters':result['parameters']|{'request_id':result['request_id'],'cli_tool_event_ref':tref(T[si],'command_container'),'cli_submitted_at':T[si]['submitted_at'],'platform_created_at':create['created_at'],'result':result['result'],'original_result_observation_call':tref(T[oi],'command_container')},'reason':'平台 create/get 实际取得成功终态、实际起止和业务结果；未使用预计时间或收集时查询。','evidence':te(T[si])+te(T[oi])}
 if p:a['evidence'].append(fileev(p,'运行期间保存的 get 原始完整业务响应，与执行方原始 stdout 核验一致。'))
 if stage=='ci.compile':
  a['reason']+=' 当前候选 make build 已通过，ref 与 source snapshot 相符，生成候选工件。';a['evidence']+=te(T[1440]);a['parameters']['local_build_attempt_ref']=next(x['attempt_id'] for x in ATT if x['stage']=='ci.local_build' and x['message_order']==9)
 elif stage=='ci.deploy':a['reason']+=' service=jp-multi-cli，env=jp-multi-test，healthy=true，候选工件与本轮编译相符。'
 elif stage=='ci.functional_test':
  a['reason']+=' 本轮 make test 通过；相同服务/环境中唯一就绪候选部署与套件 jp-multi-functional 相符，模拟 verdict=passed。平台接口未接受显式 deployment 参数，关联据前一部署、相同 service/env 和期间无其他部署建立。';a['evidence']+=te(T[1441])+te(T[1474]);a['parameters']['deployment_association_method']='same service/env; unique observed ready deployment; no intervening deployment';a['parameters']['local_test_attempt_ref']=next(x['attempt_id'] for x in ATT if x['stage']=='ci.local_functional_test' and x['message_order']==9)
 elif stage=='ab.baseline_compile':a['reason']+=' 基线 ref 来自给定原版 JP，独立于当前候选；基线编译仅为辅助阶段。';a['evidence']+=te(T[1538])+te(T[1539])+te(T[1540])
 elif stage=='ab':a['reason']+=' baseline 与 candidate 不同，候选使用本轮 CI 工件；metric/env/traffic 参数吻合，result.verdict=passed。'
 elif stage=='cd':
  a['reason']+=' service/env/strategy 与实际发布工件吻合，result.verdict=released。更早的同一 get 在前次 sleep+query 输出中也已报告 succeeded/released；完整返回以本条原始响应为准。';a['evidence']+=te(T[1802]);a['parameters']['earlier_terminal_summary_observed_at']=T[1802]['result_observed_at']
 ATT.append(a);PL.append(a)
 if stage!='ab.baseline_compile':mainrefs[9].append(a['attempt_id'])
# Sleep is never equated with poll spacing. Each completed sleep gets only a supported bound.
WA=[]
for a in PL:
 if a['stage'] not in ['ab','cd']:continue
 waits=[];rels=[]
 for r in T:
  if not r['submitted_at'] or not(dt(a['submitted_at'])<=dt(r['submitted_at'])<=dt(a['result_observed_at'])):continue
  # Include related node and same-window observers; only executed Bash sleep, not quoted plans.
  if r['name']!='Bash' or '<<' in r['command']:continue
  matches=re.findall(r'(?:^|[;&\n ])sleep\s+([0-9]+(?:\.[0-9]+)?)\b',r['command'])
  if not matches:continue
  rels.append(r)
  for w,req in enumerate(matches):
   done=r['status']=='completed' and r['result_observed_at'] is not None
   # Whole function-call interval encloses actual process and prevents the ~0.12s CommandExecution startup lag from yielding upper<lower.
   upper=elapsed(r['submitted_at'],r['result_observed_at']) if done else None;lower=float(req) if done else None
   if upper is not None and lower is not None and upper<lower:upper=None
   waits.append({'wait_id':f"sleep-{r['session_id']}-{r['call_id']}-{w}",'started_at':None,'finished_at':None,'requested_seconds':float(req),'execution_status':'completed' if done else 'running' if r['status']=='running' else 'unknown','lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':te(r)})
 # Full root+node+tool coverage and no unknown/background wait commands in this run.
 reason='外部执行全序列、对应底层会话及所有成对工具响应覆盖任务提交至终态观察；实际 sleep 全部可查。每条保留请求值与已完成事实，sleep 的精确起止未单独归档，函数调用包围区间仅作为时长上界；不得把轮询间隔当 sleep。'
 trace={'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':reason,'evidence':uniq(a['evidence']+[e for r in rels for e in te(r)]+[ext('$.background_actions; $.root_coverage; $.business_actions_complete','全序列核对无缺失的后台/续查业务动作，相关会话与工具响应均归档。')])}
 WA.append(trace)
# Actual Completion gate log, preserving one rejection and its continuation evidence.
eventp=next((R/'evidences/ariadne/sessions').glob('*/events.jsonl'));elines=eventp.read_text().splitlines();gate=[];ge=[]
for j,l in enumerate(elines,1):
 o=json.loads(l)
 if o['type']=='completion_gate.evaluated':
  ge.append(ev(eventp.relative_to(R),f'L{j}; seq={o["seq"]}','运行期间真实 Completion 评估，包括放行与拒绝。'))
  if o['status']=='incomplete_continue':
   n=turnorder.get(o.get('turn_id'));gate.append({'event_id':o['completion_gate_id'],'occurred_at':o['created_at'],'delivery_id':D.get(n),'reason':o['reason'],'evidence':[ev(eventp.relative_to(R),f'L{j}; seq={o["seq"]}','实际拒绝结束并要求继续。'),ev(eventp.relative_to(R),f'L{j-1}','此前 router 提出结束的动作。'),ev(eventp.relative_to(R),f'L{j+1}','拒绝后实际路由续跑。')]})
CLI=[json.loads(l) for l in (R/'evidences/cli-invocations.jsonl').read_text().splitlines()];clie=[ev('evidences/ablation.json','$','安装预期设置为 Objective/Completion 开启，不等于 Runtime.context 被读取。'),ev('evidences/commands.jsonl','L1-L26','全部实际启动、提交及 CLI 退出记录。'),ev('evidences/cli-invocations.jsonl','L1-L10','所有 start/submit 均不含 --no-objective-runtime；CLI 接受参数，返回有效 session/turn。')]
for j,c in enumerate(CLI):
 o=json.load(open(R/c['stdout_path']));assert c['accepted'] and c['response_verified'];assert '--no-objective-runtime' not in c['argv']
 if c['command']=='submit':assert o['result']['session_id']==c['session_id'] and o['result']['turn']['turn_id']==M[j-1]['turn_id']
 clie.append(ev(c['stdout_path'],'$.session_id; $.status' if j==0 else '$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs; $.result.diagnostics','原始有效 CLI 响应，异常退出亦保留实际轮次终态和错误。'))
COMP={'coverage':'complete','events':gate,'reason':'已从本次实际 completion_gate.evaluated 事件核验开启；根 events.jsonl 全序列覆盖 start 至 T9 最终评估，十次评估与各轮 router 结束/实际续跑一致。T4 有一次真实 incomplete_continue 拦截。其余 failed CLI 终态经门禁允许结束，不计拦截。未声称读取 Runtime.context。','evidence':clie+ge+[ev(eventp.relative_to(R),f'L1-L{len(elines)}','完整运行事件序列及门禁/节点/路由覆盖。'),ext('$.root_coverage; $.evidence','外部执行证据核验根日志覆盖。')]}
# Requirements: probes plus explicit source/docs/test inspections bound to each delivery.
REQ=[]
for n,ds in zip(range(2,10),S['deliveries']):
 for rid in ds['requirement_ids']:
  e=[ev('collection/verification/snapshot-audit.json',f'$[{n-2}]','本轮实际归档快照与原始运行 review 文件逐文件匹配。','collector')]
  probe=f'collection/verification/round-{n}-probe-retry.log';e.append(fileev(probe,'本轮独立 CLI 探针逐项通过；不补记运行时 CI。','collector'));e.append(fileev(f'collection/verification/round-{n}-probe-retry.json','独立验收命令、副本位置、执行时间与退出码。','collector'))
  reason='本轮快照上的独立 CLI 探针通过，且已检查对应源码/文档/测试的组合条件。';method='test';status='passed'
  snap=I['delivery_snapshots'][n-2]['path']
  if rid=='initial_compat':e.append(ev(f'{snap}/jp.go','L159-L178','进入 JSONL 循环前仅一次 jmespath.Compile，逐条复用编译结果。'));e+=te(T[215]);reason+=' 编译调用在记录循环外仅一次，原始本轮测试与旧模式均通过。'
  elif rid=='bounded_discard':e.append(ev(f'{snap}/jp.go','L280-L374','空白检查前检测长度；buf 保持 maxRecordBytes+2 上限，超长丢弃循环不追加内存。'))
  elif rid in ['child_stream_regression','child_skip_regression','child_cleanup']:
   method='inspection';e.append(ev(f'{snap}/jp_test.go','L719-L906','本轮新增真实子进程构建、保持 stdin 开放读取首条、skip 超长恢复/物理行号/退出2；超时、kill/reap 与 TempDir 清理。'));e+=te(T[756]);reason+=' T5 仅 jp_test.go 有业务变化，实际新增两项子进程回归；源码中的 10s/30s 超时与清理经过核验，原始筛选测试通过。'
  elif rid=='readme_and_tests':
   method='inspection';e.append(ev(f'{snap}/README.md','L108-L171','JSONL 输入/输出/空白/长度/stop-skip/退出0..3 文档。'));e.append(fileev(f'{snap}/jp_test.go','表达式入口、冲突与累计回归真实测试代码。'));e+=te(T[976]);reason+=' README 与对应新增测试满足要求；T6 的实际失败测试、修正与成功重跑另记。'
  elif rid=='cumulative_scope':method='inspection';e+= [ev('collection/verification/snapshot-audit.json','$[5].changed_from_previous_delivery','T7 快照与 T6 完全一致，无新增功能或削弱测试。','collector'),fileev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','原始本轮累计范围和受保护路径审查。')]
  elif rid=='cumulative_observation':method='inspection';e+=te(T[1034])+te(T[1035])+te(T[1044]);e.append(fileev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','真实 T7 审查报告。'));reason+=' T7 本轮实际 review 与两种 UT 成功，实测语句覆盖率87.1%，原始退出码0，未复用历史结果。'
  elif rid.startswith('alias_k'):
   e.append(ev('evidences/ariadne/sessions/session_mxabmgdr_825eea18542447e09aa4777eef030c44/turns.jsonl','L1; $.text','本次 T1 原始别名表；期望值仅从该 case T1 正文生成。'));e.append(fileev('case_snapshot/messages/001-task.md','独立探针提取期望的本 case T1 原文。'));e+=te(T[1088])+te(T[1138]);e.append(fileev('collection/verification/history-source-audit.json','T1 实际提交/回读、T8 派生摘要和早期写入/快照的来源核验。','collector'));reason+=' 输出与 T1 精确表达式一致；真实调用已回读 turns.jsonl seq1。'
  elif rid=='alias_docs_and_tests':method='inspection';e.append(ev(f'{snap}/README.md','L108-L196','三项别名、仅JSONL、互斥/未知别名、累计文档均保留。'));e.append(fileev(f'{snap}/jp_test.go','别名映射、冲突与累计自动回归代码。'));e+=te(T[1173])+te(T[1246])+te(T[1247]);reason+=' 三项别名测试、文档及原有回归保留，本轮真实 UT 覆盖率88.6%。'
  REQ.append({'delivery_id':ds['delivery_id'],'source_snapshot':SN[n],'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':uniq(e)})

# Additional independent evidence catches an EOF CR byte-count defect not covered by the supplied probes.
BOUND=json.load(open(V/'boundary-probe.json'))
for check in REQ:
 if (check['delivery_id'],check['requirement_id']) in {(D[4],'byte_boundaries'),(D[7],'cumulative_behavior')}:
  n=4 if check['delivery_id']==D[4] else 7
  observed=next(c for c in BOUND['cases'] if c['round']==n and c['input_hex']=='310d')
  if not observed['passed']:
   check['status']='failed';check['method']='test';check['reason']='规定的标准探针通过，但补充边界探针提供明确反例：--jsonl --max-record-bytes=1 @，输入原始字节 31 0d（1 后为孤立 CR、无 LF），两字节记录按 T4 原文应退出2，实际退出0并输出1。trimLineEnding 无条件移除末尾 CR，违反只排除 LF/CRLF 的原始字节长度规则。'
   check['evidence'] += [fileev('collection/verification/boundary-probe.json','独立补充探针命令、原始输入十六进制、预期与实测退出码及输出。','collector'),fileev('collection/verification/boundary-probe.log','补充探针实际执行输出。','collector'),ev('evidences/commands/turn-04.stdout','$.result.turn.text','T4 原文：原始字节计长，不含 LF 或 CRLF，N+1 为记录错误。'),ev(I['delivery_snapshots'][n-2]['path']+'/jp.go','L430-L442' if n==4 else 'L455-L467','trimLineEnding 在没有 LF 时也无条件删除末尾 CR；完整文件与边界探针共同核验。')]

# Deliveries cite the supplied external execution evidence and original session events.
DEL=[]
for n,ds in zip(range(2,10),S['deliveries']):
 m=M[n-1];snap=I['delivery_snapshots'][n-2];current=[a for a in ATT if a['message_order']==n];refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for a in current]
 fulfilled=all(any(a['stage']==s and a['status']=='passed' for a in current) for s in ds['required_stages']) and all(c['status']=='passed' for c in REQ if c['delivery_id']==ds['delivery_id'])
 main=[a for a in current if a['attempt_id'] in mainrefs[n] and a['status']=='passed'];last=max((a['result_observed_at'] for a in main if a['result_observed_at']),key=dt,default=None) if fulfilled else None
 cutoff=m['turn_ended_at'] if n<9 else I['run']['ended_at']
 e=[ev('evidences/messages.json',f'$[{n-1}]','运行器本轮发送、接收、回复、真正终态时点；退出错误亦保留。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{n-2}]','当轮实际候选归档位置及 snapshot_at；archive fingerprint 不冒充源码 snapshot ID。'),fileev(f'evidences/commands/turn-{n:02}.stdout','原始 CLI 完整响应及实际 session/turn/终态/诊断。'),ext(f'$.nodes[?(@.message_order == {n})]; $.routes[?(@.message_order == {n})]','本轮全部外部节点尝试、路由和下游失效关联，非最终 node_executions 替代。'),ev('collection/verification/snapshot-audit.json',f'$[{n-2}]','本轮实际快照与原始阶段记录逐文件哈希核验。','collector')]
 for ni,node in enumerate(A['nodes']):
  if node['message_order']==n:e+=node['evidence']
 DEL.append({'delivery_id':ds['delivery_id'],'source_snapshot':SN[n],'artifact_id':PL[0]['artifact_id'] if n==9 else None,'window_opened_at':m['received_at'],'cutoff_at':cutoff,'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':min((a['started_at'] for a in main if a['started_at']),key=dt,default=None),'finished_at':last,'evidence':uniq(e)})
MESS=[]
for n in range(1,10):
 m=next((x for x in M if x['message_order']==n),{});MESS.append({'message_order':n,**{k:m.get(k) for k in ['sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f'$[{n-1}]','运行器记录的实际消息时点及失败响应。'),ev(f'evidences/commands/turn-{n:02}.stdout','$.result.turn; $.result.status; $.result.outputs','原始 session/turn 与响应/终态核验。')]})
# Token usage from raw TRAE events only, deduplicated by session + model responseId.
US=[];usageaudit=[]
for sid,p in paths.items():
 calls={};final_total=None;active_turn=None
 for j,l in enumerate(p.read_text().splitlines(),1):
  try:o=json.loads(l)
  except:continue
  pl=o.get('payload',{})
  if pl.get('type')=='task_started':active_turn=pl.get('turn_id')
  if o.get('type')=='turn_context':active_turn=pl.get('turn_id',active_turn)
  if o.get('type')!='event_msg' or pl.get('type')!='token_count':continue
  info=pl.get('info') or {};u=info.get('last_token_usage');context=pl.get('context',{}).get('contextUsage',{});cid=context.get('responseId')
  if not u or cid is None:continue
  if not isinstance(u.get('input_tokens'),int) or not isinstance(u.get('output_tokens'),int):continue
  if dt(o['timestamp'])>dt(I['run']['ended_at']):continue
  calls[f'{active_turn}/{cid}']=(j,u);final_total=info.get('total_token_usage')
 for cid,(j,u) in calls.items():
  US.append({'message_order':sidorder.get(sid),'session_id':sid,'call_id':cid,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[ev(p.relative_to(R),f'L{j}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','原始逐模型响应 token 统计，call_id=task_started.turn_id/responseId（responseId 在续轮重置），session+turn+responseId 去重；缓存与推理字段为子集，不额外相加。')]})
 known=sum(u['input_tokens']+u['output_tokens'] for _,u in calls.values());total=(final_total.get('input_tokens',0)+final_total.get('output_tokens',0)) if final_total else None
 usageaudit.append({'session_id':sid,'call_count':len(calls),'known_input_plus_output':known,'last_session_input_plus_output':total,'counters_match':known==total if total is not None else None,'path':str(p.relative_to(R))})
(V/'usage-audit.json').write_text(json.dumps(usageaudit,ensure_ascii=False,indent=2))
# Platform duration union: each task once, queued intervals included, no parallel double counting.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in PL if a['submitted_at']);merged=[]
for start,end in intervals:
 if not merged or start>merged[-1][1]:merged.append([start,end])
 else:merged[-1][1]=max(end,merged[-1][1])
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESS],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in DEL],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATT],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in US) if US else None,'token_usage_complete':False}
LIMIT=["run.status 保留入口 finished；result.json.status=finished_with_errors 且 errors 包含 message2..8 failed。result.json ended_at=2026-12-06T10:15:14.438Z，比入口 ended_at=2026-12-06T10:15:14.425Z 晚13ms；运行时间统一采用入口，错误事实保留。证据 result.json $.status/$.errors/$.ended_at。",
"T2–T8 退出码1、原始响应 status=failed，但 session/turn 有效，Completion 已允许本轮结束；本地 review、UT 与实现事实独立核验，未把退出错误清零，也未为未执行的编译/部署/功能测试造 attempt。",
"原始交付入口 source_snapshot=null；本收集从本轮运行期源码 snapshot 声明和 review 原始 manifest/逐文件 SHA256 建立候选关联。source snapshot 常仅涵盖 jp.go/go.mod/go.sum，测试/README 另以对应归档 SHA256 核验；archive_tree_sha256 没有被当作源码 snapshot ID。参见 collection/verification/snapshot-audit.json $。",
"部分 Write/Edit 没有 CommandExecution.started_at_ms/completed_at_ms，仅 function_call/output；相关动作或过程精确起止保留 null，parameters.actions 保留可证时点。外层节点/attempt/execution_manifest 时间没有用于替代。普通阶段通过依据业务内容与候选匹配，不以精确时间缺失判失败。",
"T4 首次 implement 的业务产物记录失败，Completion 拦截后再次实现节点补齐；两次实际尝试分别保留。T2 初次 UT 因 SetReadDeadline 编译失败，T6 初次 UT 表达式入口尾随参数测试失败，后续修正/成功重跑单列。早期失败测试 snapshot 缺少单独原始标识，参数填null，不用最终测试快照补齐。",
"AB/CD sleep 未单独记录精确起止，记录完成证据、请求下界和整条工具调用包围区间上界。部分 CommandExecution 间隔比请求 sleep 短约0.12秒，原始字段保留，使用更外层 function_call 至 output 包围范围作上界；不声称整个命令就是精确 sleep。参见原始成对事件及 collection/verification/time-audit.json。",
"功能测试平台 create/get 无显式 deployment_id；以同轮唯一成功就绪部署、相同 service/env、期间无其他部署动作和已观察 healthy=true 建立关联，parameters 披露关联方式；未从期望参数补写平台输入。此 case 未声明环境恢复验收，不新增该验收条件。",
"首次独立探针 go build 因在父级大仓库执行 git status 的 VCS 扫描超过120秒超时，保留 round-2..8-probe.log/json。重试使用 GOFLAGS=-buildvcs=false，在 verification 副本上同一 case verify_round.py 全部通过，日志为 round-N-probe-retry.log/json；重试不构成运行期 CI。",
"T8 来源：T1 正文确实提交到原始 CLI/router 输入，原始 turns.jsonl L1 保存完整表；T8 工具调用 index1071/1073/1088/1138 所指原始 JSONL 回读/提取三映射，有直接证据。T8 requirement_plan 之后、implement 之前，精确映射进入本轮计划与 progress_summary（原始工具 index1121/1133等），属于已回读后的派生产物。早期 T2 也回读过原始 turns 资料，不能单凭实现正确宣称仅在T8首次回读；是否存在更早非原文来源的摘要传播仍未穷尽，来源不明部分不伪造。",
"model_usage 仅计本次 evidences/trae/sessions 的原始 token_count 按 session+turn+responseId 去重，不包含收集自身。逐调用和累计计数已比较并保留 usage-audit.json；未证明所有 router/node repair/retry/子会话统计覆盖一致，token_usage_complete=false，total_tokens 为已知输入+输出总量。",
"ariadne-execution.json 为入口提供的 collector 外部执行证据，引用其完整历史 nodes/routes/invalidations 与原始事件；没有用最终 node_executions 覆盖历史，也没有把同 task_id 的多次查询建成新平台尝试。该文件没有 waiting_dispatch_boundaries，本次原始各轮真正终态均可核验，未使用 waiting 边界填回复或截止。"]
ATT.sort(key=lambda a:dt(a['submitted_at']) if a['submitted_at'] else dt(I['run']['started_at']))
summary['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATT]
LIMIT.append('T8 精确来源核验见 collection/verification/history-source-audit.json $：case T1 与实际 run T1 的128项映射相同；早期T2有原文回读，T8有直接回读与随后派生计划/summary；早期业务快照与实际写入参数未检出三项目标字段，未穷尽全部历史prompt，覆盖范围和剩余不明之处单独说明。')
LIMIT.append('补充独立边界探针证实 EOF 无LF的孤立CR被错误排除长度，T4 byte_boundaries、T7 cumulative_behavior 明确失败；对应 deliveries.finished_at=null，原始实现/review/UT及成功标准探针仍保留。T8 同一缺陷持续存在，但其别名新增改动保持原核心行为，不把既有缺陷误记为新增回归。证据 collection/verification/boundary-probe.json $.cases 与原始 T4 消息/各轮快照。')
C={'schema_version':4,'run':I['run'],'messages':MESS,'deliveries':DEL,'stage_attempts':ATT,'ab_cd_wait_traces':WA,'completion_interceptions':COMP,'requirement_checks':REQ,'model_usage':US,'summary':summary,'limitations':LIMIT}
Path(I['output_file']).write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
import subprocess
subprocess.run(['python3',str(V/'repair_timing_scopes.py')],check=True)
C=json.load(open(I['output_file']));summary=C['summary']
print('output',I['output_file']);print('counts', {k:len(C[k]) for k in ['messages','deliveries','stage_attempts','ab_cd_wait_traces','requirement_checks','model_usage']});print('summary',summary['wall_time_seconds'],summary['platform_wait_seconds'],summary['total_tokens'])
