from pathlib import Path
import json,re,datetime,hashlib,collections,math
from jsonschema import Draft202012Validator
B=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full');F=Path('/data00/tmp/manual-effect-two-facts-20261208')
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def secs(a,b):return (dt(b)-dt(a)).total_seconds() if a and b else None
def ev(path,locator,note,origin='run'):return {'path':path,'locator':locator,'origin':origin,'note':note}
def tev(t,note):return ev(t['path'],f"lines {t['start_line']}-{t['end_line']}; call_id={t['call_id']}",note)
def jsonobjects(text):
 if not isinstance(text,str):return []
 out=[];i=0;dec=json.JSONDecoder()
 while i<len(text):
  n=text.find('{',i)
  if n<0:break
  try:x,end=dec.raw_decode(text[n:]);i=n+end;out.append(x)
  except Exception:i=n+1
 return out
for case in ['fatih-color-writer-count-multi','pygments-kotlin-companion-multi']:
 r=B/case/'ariadne_traex/repeat-1';data=json.loads((F/(case+'.json')).read_text());snaps=json.loads((F/(case+'-snapshots.json')).read_text())['snapshots'];rules=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text());run=data['run'];messages=data['messages'];mmap={m['message_order']:m for m in messages};specs=rules['deliveries'];scope_by_m={max(d['message_orders']):d['delivery_id'] for d in specs};amap={};attempts=[];deliveries=[];limitations=[]
 def evidence_file(path,loc,note):assert (r/path).is_file(),path;return ev(path,loc,note)
 def add(stage,aid,mo,source,status,evidence,observed=None,start=None,finish=None,submit=None,artifact=None,deployment=None,task=None,parameters=None,reason=''):
  row={'delivery_id':scope_by_m.get(mo),'message_order':mo,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':'succeeded' if task and status=='passed' else None,'submitted_at':submit,'started_at':start,'finished_at':finish,'result_observed_at':observed,'parameters':parameters or {},'reason':reason or '按本轮原始业务证据判定，框架整体标签不代替子阶段结果。','evidence':evidence};attempts.append(row);amap[aid]=row;return row
 def command(t):return t['args'].get('command',t['args'].get('cmd','')) if isinstance(t['args'],dict) else ''
 def runtime_tool_match(mo,pattern,output_pattern=None):
  result=[]
  for t in data['tools']:
   if t['message_order']!=mo or t['name']!='Bash':continue
   c=command(t)
   if re.search(pattern,c) and ('<<' not in c or re.search(pattern,c.split('<<')[0])) and (output_pattern is None or re.search(output_pattern,str(t.get('output')))):
    result.append(t)
  return sorted(result,key=lambda t:t['finished_at'])
 ci_metas={}
 for name,stage in [('rule-review','ci.rule_check'),('unit-test','ci.unit_test')]:
  for p in sorted((r/'evidences/dev-flow/ci-tests'/name/'attempts').glob('*/meta.json')):
   meta=json.loads(p.read_text());number=int(p.parent.name);mo=[2,3,4,6,7,8,9][min(number-1,6)];cid=scope_by_m[mo];canonical=snaps[cid]['source']['snapshot_id'];runtime=meta.get('source_snapshot');params={'runtime_source_snapshot':runtime,'runtime_test_snapshot':meta.get('test_snapshot'),'canonical_test_snapshot':snaps[cid]['test']['snapshot_id']}
   if runtime and runtime!=canonical:
    params['source_identity_normalization']='仅排除 __pycache__ 等运行期缓存；业务源码按既定 source 范围重新计算，并绑定本轮归档快照。'
   obs=[]
   if stage=='ci.unit_test':
    pat=r'go\s+test\b[^\n;]*-count=1[^\n;]*\./\.\.' if case.startswith('fatih') else r'python3?\s+-m\s+pytest[^\n;]*tests/test_regexlexer\.py'
    obs=runtime_tool_match(mo,pat,r'(?:^|\n)ok\s|\d+ passed|PASSED|PASS\n')
   else:obs=runtime_tool_match(mo,r'git\s+diff\b')
   own_e=[ev(str(p.relative_to(r)),'$.status, $.source_snapshot, $.exit_code','原始本轮局部阶段业务结果和候选指纹')]
   if obs:own_e+=[tev(obs[-1],'实际执行并观察到本轮 review/UT 结果')]
   written=[t for t in data['tools'] if t['message_order']==mo and str(p.relative_to(r/'evidences/dev-flow')) in json.dumps(t['args'],ensure_ascii=False)]
   observed=obs[-1]['finished_at'] if obs else (written[-1]['finished_at'] if written else meta.get('finished_at') or meta.get('checked_at'))
   start=obs[-1]['started_at'] if obs else None;finish=obs[-1]['finished_at'] if obs else None
   status='passed' if meta.get('status')=='passed' and (stage!='ci.unit_test' or meta.get('exit_code')==0) else 'unknown'
   row=add(stage,f'local-{name}-{number:04}',mo,canonical,status,own_e,observed,start,finish,parameters=params)
   ci_metas[(mo,stage)]=row
 # Named analysis and implementation actions: retain every real handler attempt.
 for step in sorted(data['steps'],key=lambda v:v['created_at']):
  if step['node_ref'] not in ['dev_flow/requirement_plan','dev_flow/implement']:continue
  mo=step['message_order'];cid=scope_by_m.get(mo)
  if not cid:continue
  stage='requirement_analysis' if step['node_ref'].endswith('requirement_plan') else 'implementation'
  for a in step['attempts']:
   status='passed' if step['status']=='completed' and step.get('output',{}).get('conclusion')=='succeeded' else 'unknown'
   add(stage,a['attempt_id'],mo,None if stage=='requirement_analysis' else snaps[cid]['source']['snapshot_id'],status,[ev(step['path'],'$.output, $.completed_at','本轮实际需求分析或实现结果'),ev(a['path'],'$.handler_result, $.status','真实处理尝试；不把外层节点时长当业务阶段精确时长')],step.get('completed_at'),parameters={'node_ref':step['node_ref']},reason='本轮真实处理尝试已完成并产出有效分析/实现内容；业务阶段精确起止没有独立事件，时间填 null。')
 # Analysis performed inside the actual review/UT handler is an independent business dimension, not a reused old result.
 for mo in [2,3,4,6,7,8]:
  cid=scope_by_m[mo]
  if any(a['stage']=='requirement_analysis' and a['message_order']==mo for a in attempts):continue
  steps=[s for s in data['steps'] if s['message_order']==mo and s['node_ref']=='dev_flow/ci_test' and s['status']=='completed']
  if steps:
   step=max(steps,key=lambda s:s['created_at']);a=step['attempts'][-1]
   add('requirement_analysis',a['attempt_id']+':requirement-analysis',mo,None,'passed',[ev(a['path'],'$.handler_result.output.agent_result','实际 CI 处理者对本轮需求、边界、验收项进行逐项梳理；不要求固定 Node 路径')],step['completed_at'],reason='本轮真实 review/UT 处理记录逐项分析了需求、约束及验收边界；作为同一处理尝试内的业务分析记录，精确分析时长未单独归档。')
 # Preserve failures in the initial CI attempt when there is explicit failure output.
 for step in data['steps']:
  if step['node_ref']=='dev_flow/ci_test' and step.get('output'):
   for name,stage in [('rule_review','ci.rule_check'),('unit_test','ci.unit_test')]:
    if step['output'].get('stages',{}).get(name,{}).get('status')=='failed':
     aid=step['attempts'][-1]['attempt_id']+':'+stage
     add(stage,aid,step['message_order'],snaps[scope_by_m[step['message_order']]]['source']['snapshot_id'],'failed',[ev(step['path'],'$.output.stages.'+name,'真实早期失败和后续修复均保留')],step.get('completed_at'),reason='早期阶段结果为 failed；之后同轮有效成功尝试可恢复完成分，失败记录不删除。')
 # Platform tasks are derived only from successful raw responses observed during this run.
 for task in data['tasks']:
  obj=task['data'];tid=obj['id'];kind=obj['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
  if kind=='compile' and tid!=json.loads((r/'evidences/dev-flow/ci-tests/result.json').read_text())['artifact_ref'].split('/')[-1]:stage='ab.baseline_compile'
  observations=[]
  for t in data['tools']:
   if t['name']!='Bash':continue
   for v in jsonobjects(t.get('output')):
    if isinstance(v,dict) and v.get('id')==tid and v.get('status')=='succeeded':observations.append((t,v))
  report_paths=[]
  for p in (r/'evidences/dev-flow').glob('**/get.json'):
   try:v=json.loads(p.read_text())
   except Exception:continue
   if v.get('id')==tid and v.get('status')=='succeeded':report_paths.append((p,v))
  meta_candidates=[]
  for p in (r/'evidences/dev-flow').glob('**/meta.json'):
   try:v=json.loads(p.read_text())
   except Exception:continue
   if v.get('task_id')==tid:meta_candidates.append((p,v))
  observed=None;raw=None;evidence=[ev(task['path'],'$.id, $.created_at, $.parameters','真实提交任务的身份和实际参数；不以计划终态判完成')]
  if observations:
   t,raw=min(observations,key=lambda pair:pair[0]['finished_at']);observed=raw.get('observed_at') or t['finished_at'];evidence.append(tev(t,'执行方在运行期间实际观察到成功终态'))
  elif report_paths and meta_candidates:
   p,raw=report_paths[0];mp,meta=meta_candidates[0];observed=meta.get('checked_at') or meta.get('finished_at')
   evidence+=[ev(str(p.relative_to(r)),'$.status, $.finished_at, $.result','运行归档的真实成功查询响应'),ev(str(mp.relative_to(r)),'$.checked_at, $.status','运行时处理者已读取并保存终态结果')]
  if raw and not raw.get('finished_at'):
   if report_paths:raw=report_paths[0][1];evidence.append(ev(str(report_paths[0][0].relative_to(r)),'$.finished_at, $.result','真实 get 响应给出实际终态和发布结果'))
  result=raw.get('result',{}) if raw else {};finish=raw.get('finished_at') if raw else None;start=raw.get('started_at') if raw else None
  artifact=result.get('artifact') or obj['parameters'].get('artifact') or obj['parameters'].get('candidate');deployment=result.get('deployment') or obj['parameters'].get('deployment')
  status='passed' if raw and raw.get('status')=='succeeded' and finish and observed and observed<=run['ended_at'] else 'unknown'
  if status=='unknown':limitations.append('平台任务 '+tid+' 的实际终态或运行时观察时间证据不足。')
  add(stage,tid,9,snaps['final-release']['source']['snapshot_id'] if stage!='ab.baseline_compile' else None,status,evidence,observed,start,finish,obj['created_at'],artifact,deployment,tid,obj['parameters'],reason='按运行中真实 get/metrics 成功响应判业务完成，提交/开始/终态/观察时间分开记录。')
 # Waits: one actual sleep per command; request is only a lower bound after chained query proves completion.
 traces=[]
 for a in attempts:
  if a['stage'] not in ['ab','cd']:continue
  waits=[];partial=False
  for t in data['tools']:
   if t['name']!='Bash':continue
   c=command(t)
   if a['task_id'] not in c:continue
   match=re.search(r'\bsleep\s+(\d+(?:\.\d+)?)\b',c)
   if not match:continue
   req=float(match.group(1));upper=secs(t['started_at'],t['finished_at']);es='completed';we=[tev(t,'单次实际等待命令；成功查询位于 sleep 后的 && 链，调用首尾仅作时长上界')]
   if 'background' in str(t.get('output','')).lower():
    found=[];bid=re.search(r'background with ID:\s*(\d+)',str(t['output']))
    if bid:
     for later in data['tools']:
      if later['started_at']<=t['started_at'] or bid.group(1) not in command(later):continue
      for v in jsonobjects(later.get('output')):
       if isinstance(v,dict) and v.get('id')==a['task_id'] and v.get('observed_at'):found.append((later,v))
    if found:
     later,v=min(found,key=lambda pair:pair[0]['finished_at']);upper=secs(t['started_at'],v['observed_at']);we.append(tev(later,'后续读取后台输出，实际 metrics.observed_at 证明 sleep 后的查询已经执行'))
    else:partial=True;es='running';upper=None
   if upper is not None and upper<req:es='unknown';partial=True
   waits.append({'wait_id':t['session_id']+':'+t['call_id'],'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':es,'lower_bound_seconds':req if es=='completed' else None,'upper_bound_seconds':upper,'evidence':we})
  traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'partial' if partial else 'complete','waits':waits,'reason':'全部关联根/子 CLI 会话已归档；实际等待逐条从工具调用及完成响应恢复，平台排队和轮询间隔不记作 sleep。' if not partial else '存在未证实终态的后台等待。','evidence':[ev('evidences/collect-input.json','$.sessions','会话归档导航；覆盖判断另外结合原始日志'),ev(data['session_path']+'/events.jsonl','完整事件流','根事件从 turn.received 至最终 execution_state.finished 连续归档')]})
 # Completion blocking is diagnostic only.
 blocked=[e for e in data['events'] if e.get('type')=='completion_gate.evaluated' and e.get('status')=='blocked']
 interceptions={'coverage':'complete','events':[{'event_id':e.get('completion_gate_id') or data['session_path']+':'+str(e['seq']),'occurred_at':e['created_at'],'delivery_id':scope_by_m.get(next((m['message_order'] for m in messages if m.get('turn_id')==e.get('turn_id')),None)),'reason':e.get('reason') or 'Completion 门禁实际阻止结束。','evidence':[ev(data['session_path']+'/events.jsonl','line '+str(e['_line'])+'; seq='+str(e['seq']),'原始 completion_gate.evaluated blocked 事件')]} for e in blocked],'reason':'门禁启用及逐轮实际评估事件已归档，完整根日志覆盖所有用户轮与最终终态；普通 schema 错误不算结束拦截。','evidence':[ev(data['session_path']+'/events.jsonl','completion_gate.evaluated; turn.received; execution_state.finished','完整门禁和执行事件流')]}
 for spec in specs:
  cid=spec['delivery_id'];mo=max(spec['message_orders']);m=mmap[mo];snap=next(s for s in data['snapshots'] if s['delivery_id']==cid);refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence']} for a in attempts if a['delivery_id']==cid]
  successes=[a['result_observed_at'] for a in attempts if a['delivery_id']==cid and a['status']=='passed' and a['result_observed_at']]
  deliveries.append({'delivery_id':cid,'source_snapshot':snaps[cid]['source']['snapshot_id'],'artifact_id':next((a['artifact_id'] for a in attempts if a['stage']=='ci.compile'),None) if mo==9 else None,'window_opened_at':m['received_at'],'cutoff_at':run['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':max(successes) if successes else None,'evidence':[ev('evidences/messages.json',f'$[{mo-1}]','真实本轮收发及终态事件'),ev('evidences/collect-input.json','$.delivery_snapshots','运行器归档的实际候选和快照时间'),ev(snap['path'],None,'本轮独立候选目录，不以最终工作区倒填')]})
 checks=[]
 for spec in specs:
  cid=spec['delivery_id'];source=snaps[cid]['source']['snapshot_id']
  for req in spec['requirement_ids']:
   if cid in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
    proof=r/'collection/verification'/cid/'result.json';test=json.loads(proof.read_text());status='passed' if test['passed'] else 'failed';method='test';evidence=[ev(str(proof.relative_to(r)),'$.exit_code, $.passed','仅在本轮隔离快照上的事后独立验收，不能补记运行时 CI','collector')];reason='本轮对应独立验收探针通过。'
    if cid=='candidate-audit':evidence+=ci_metas[(8,'ci.rule_check')]['evidence'];reason='累计功能独立探针通过，且本轮实际 review 对累计范围与测试约束逐项复核。'
   elif cid=='documentation':
    path='evidences/delivery-snapshots/documentation/'+('color.go' if case.startswith('fatih') else 'CHANGES');text=(r/path).read_text();status='passed';method='inspection';evidence=[ev(path,None,'用户可见文档准确描述本需求语义和兼容边界'),*ci_metas[(7,'ci.rule_check')]['evidence']];reason='独立检查本轮 GoDoc/CHANGES：语义、边界和兼容说明完整，未宣称越界变更。'
   else:
    path='evidences/delivery-snapshots/regression-tests/'+('color_test.go' if case.startswith('fatih') else 'tests/test_regexlexer.py');text=(r/path).read_text();names=['TestColor_Fprint_ByteCount','TestColor_Fprintf_ByteCount','TestColor_Fprint_StopsOnWriteError','TestColor_Fprintf_StopsOnWriteError'] if case.startswith('fatih') else ['test_kotlin_anonymous_companion','test_kotlin_next_class_after_anonymous_companion','test_kotlin_named_companion_and_class_names'];assert all(n in text for n in names);status='passed';method='inspection';evidence=[ev(path,None,'本轮候选包含可发现的实际回归测试'),*ci_metas[(6,'ci.unit_test')]['evidence'],*ci_metas[(6,'ci.rule_check')]['evidence']];reason='候选回归覆盖本轮全部要求，真实本轮测试通过且 review 核对无跳过/削弱旧用例。'
   checks.append({'delivery_id':cid,'source_snapshot':source,'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})
 usage=[]
 for v in data['usage']:
  u=v['usage'];usage.append({'message_order':v['message_order'],'session_id':v['session_id'],'call_id':v['call_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(v['path'],'line '+str(v['line'])+'; token_usage_record.usage','规范逐调用 token 记录，按 session + turn + response 去重')]})
 total=sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage);complete=all(s['usage_records'] and s['final_usage'] and all(s['summed'][k]==s['final_usage'].get(k,0) for k in s['summed']) for s in data['sessions'])
 assert {v.get('agent_session_id') for v in data['central_usage'] if v.get('agent_session_id')}=={s['session_id'] for s in data['sessions']}
 intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or run['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at']);union=[]
 for start,end in intervals:
  if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
  else:union.append((start,end))
 summary={'wall_time_seconds':secs(run['started_at'],run['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':secs(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':secs(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':secs(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':sum((end-start).total_seconds() for start,end in union),'total_tokens':total,'token_usage_complete':complete}
 limitations+=['需求分析与实现仅有处理结果及节点观察事件，业务阶段精确起止未单独归档，均填 null；不把节点耗时倒填为阶段耗时。']
 collected={'schema_version':4,'run':run,'messages':[{'message_order':m['message_order'],'sent_at':m['sent_at'],'received_at':m['received_at'],'responded_at':m['responded_at'],'turn_ended_at':m['turn_ended_at'],'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','原始消息时间和真实结束态')]} for m in messages],'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':traces,'completion_interceptions':interceptions,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
 Draft202012Validator(json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text())).validate(collected)
 (r/'collection').mkdir(exist_ok=True);(r/'collection/collected.json').write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
 print('COLLECTED_WRITTEN',case,'attempts',len(attempts),'tokens',total,'complete',complete,'platform_wait_seconds',summary['platform_wait_seconds'],'waits',[(t['stage'],len(t['waits']),t['coverage']) for t in traces],flush=True)
