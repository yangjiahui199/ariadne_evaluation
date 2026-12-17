import json,pathlib,re,collections,hashlib
from datetime import datetime
R=pathlib.Path('../..').resolve();I=json.load(open('../collect-input.json'));D=json.load(open('candidate.json'));E=json.load(open('ariadne-execution.json'));T=json.load(open('enriched-navigation.json'))
def e(path,loc,note,origin='run'):return {'path':path,'locator':loc,'origin':origin,'note':note}
def ce(i):
 x=T[i];ans=[];seen=set()
 for field,zs in x['evidence'].items():
  for z in zs:
   k=(z['path'],z['line'])
   if k not in seen:seen.add(k);ans.append(e(z['path'],f"L{z['line']}; session_id={x['session_id']}; turn_id={x['turn_id']}; call_id={x['call_id']}",'prepare 的实际工具调用、执行起止及执行方收到结果'))
 return ans
ids=[6,8,9,10,11,12,13,21];a,b=T[ids[0]],T[ids[-1]];aid=E['nodes'][0]['attempts'][0]['attempt_id']
prep={'delivery_id':'jp-jsonl','message_order':1,'stage':'prepare','attempt_id':aid,'source_snapshot':None,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':a['submitted_at'],'started_at':a['started_at'],'finished_at':b['finished_at'],'result_observed_at':b['result_observed_at'],'parameters':{'action_sequence':[{'session_id':T[i]['session_id'],'turn_id':T[i]['turn_id'],'call_id':T[i]['call_id'],'scope':'action_sequence'} for i in ids],'auxiliary':True,'client_version':'0.2.9'},'reason':'未列为本 case 必做阶段但本次实际执行：CLI 路径/版本与 snapshot probe 验证，三类 agent skill 安装后 state=current，产物验证成功；使用内部真实检查/安装动作起止，不使用外部节点时间。','evidence':sum((ce(i) for i in ids),[])}
if not any(x['attempt_id']==aid for x in D['stage_attempts']):
 D['stage_attempts'].insert(0,prep);D['deliveries'][0]['stage_refs'].insert(0,{'attempt_id':aid,'use':'current','reused_at':None,'evidence':prep['evidence'][:1]})
D['deliveries'][0]['started_at']=prep['started_at']
def walk(v):
 if isinstance(v,dict):
  if set(['path','locator','origin','note'])<=v.keys():
   if v['path']=='evidences/dev-flow/requirement-plans/plan.json':v['locator']=v['locator'].replace('$.acceptance_criteria','$.acceptance')
   if v['path'].endswith('step_mxb9fgxq_425b05f69d1d4e07a564a64540339dff.json') and v['locator']=='$.output':v['locator']='$.error; $.status';v['note']='最终 failed step 只有 error/status，无 output；回查原始 schema 失败事实'
  for x in v.values():walk(x)
 elif isinstance(v,list):
  for x in v:walk(x)
walk(D)
D['limitations'].append('外部 ariadne-execution.json $.nodes[56].evidence 中提供的最终 failed step $.output 定位不存在；本收集回查原始 step 文件 $.error/$.status，并在直接证据引用中修正定位，未修改外部执行文件。')
# Include all query commands (even redirected responses) as navigation refs without manufacturing fresh result observations.
for a in D['stage_attempts']:
 if a['task_id']:
  refs=[]
  for i,x in enumerate(T):
   c=x['command']
   if a['task_id'] in c and re.search(r'\bdev_sim (?:compile|deploy|test|ab|cd) (?:create|get|metrics|status|details|progress|logs)\b',c) and 'cat >' not in c:
    refs.append({'session_id':x['session_id'],'turn_id':x['turn_id'],'call_id':x['call_id'],'scope':'command_container'})
  a['parameters']['all_task_query_command_refs']=refs
# Recalculate all elapsed lists after auxiliary stage insertion.
def parse(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((parse(b)-parse(a)).total_seconds(),6) if a and b and parse(b)>=parse(a) else None
D['summary']['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in D['stage_attempts']]
# Sleep requests are lower bounds only for confirmed completion; if CommandExecution starts slightly late,
# use the larger original call submission-to-observation interval as a conservative upper bound.
wait_conflicts=[]
for tr in D['ab_cd_wait_traces']:
 for w in tr['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None and w['lower_bound_seconds']>w['upper_bound_seconds']:
   x=next(x for x in T if w['wait_id'].startswith(x['call_id']))
   command_upper=w['upper_bound_seconds'];call_upper=elapsed(x['submitted_at'],x['result_observed_at'])
   w['upper_bound_seconds']=call_upper
   if call_upper is None or call_upper<w['lower_bound_seconds']:w['lower_bound_seconds']=None
   for z in w['evidence']:z['note']+='；CommandExecution 区间略短于 sleep 请求，保留冲突；本等待上界改用真实 function_call 提交至 function_call_output 观察的完整工具调用区间，不给出精确 sleep 起止。'
   wait_conflicts.append({'wait_id':w['wait_id'],'stage':tr['stage'],'requested_seconds':w['requested_seconds'],'command_interval_seconds':command_upper,'tool_call_interval_seconds':call_upper,'evidence':w['evidence']})
pathlib.Path('wait-time-audit.json').write_text(json.dumps({'conflicts':wait_conflicts},ensure_ascii=False,indent=2)+'\n')
D['limitations'].append(f'{len(wait_conflicts)} 次已完成 sleep+查询的 CommandExecution 区间比请求时长略短；原始毫秒时间与请求存在边界差异，见 collection/verification/wait-time-audit.json $.conflicts。保留原命令起止，等待上界采用实际 function_call→function_call_output 的完整调用范围；若仍矛盾则下界 null，未扩造时间或称请求值为精确实际等待。')

# Exact actual-time provenance; field locators are checked for every JSON evidence and lines for all JSONL refs.
evs=[]
def gather(v):
 if isinstance(v,dict):
  if set(['path','locator','origin','note'])<=v.keys():evs.append(v)
  for x in v.values():gather(x)
 elif isinstance(v,list):
  for x in v:gather(x)
gather(D);content={};jsons={};errors=[]
for z in evs:
 p=pathlib.Path(z['path']);p=p if p.is_absolute() else R/p
 if not p.is_file():errors.append('missing '+str(p));continue
 if not z['locator']:errors.append('missing locator '+str(p));continue
 if str(p) not in content:content[str(p)]=p.read_text(errors='replace').splitlines()
 loc=z['locator']
 if loc.startswith('L'):
  nums=[int(s) for s in re.findall(r'(?<=L)\d+',loc)]
  if any(s<1 or s>len(content[str(p)]) for s in nums):errors.append('invalid lines '+str(p)+' '+loc)
 if loc.startswith('$') and p.suffix=='.json':
  if str(p) not in jsons:jsons[str(p)]=json.load(open(p))
  for m in re.finditer(r'\$(?:\.[A-Za-z_][\w]*|\[\d+\])*',loc):
   v=jsons[str(p)]
   try:
    for k in re.findall(r'\.([A-Za-z_][\w]*)|\[(\d+)\]',m.group()):v=v[k[0]] if k[0] else v[int(k[1])]
   except (KeyError,IndexError,TypeError):errors.append('invalid field '+str(p)+' '+m.group())
assert not errors,errors
ids=[x['attempt_id'] for x in D['stage_attempts']];assert len(ids)==len(set(ids));assert set(ids)=={x['attempt_id'] for x in D['deliveries'][0]['stage_refs']}
assert len({x['task_id'] for x in D['stage_attempts'] if x['task_id']})==sum(x['task_id'] is not None for x in D['stage_attempts'])
assert len({(x['session_id'],x['call_id']) for x in D['model_usage']})==len(D['model_usage'])
assert [x['message_order'] for x in D['messages']]==[1]
expected=json.load(open(R/'case_snapshot/evaluation/scoring.json'))['deliveries'][0]['requirement_ids'];assert [x['requirement_id'] for x in D['requirement_checks']]==expected
assert all(x['source_snapshot']==D['deliveries'][0]['source_snapshot'] for x in D['requirement_checks'])
for tr in D['ab_cd_wait_traces']:
 a=next(x for x in D['stage_attempts'] if x['attempt_id']==tr['attempt_id']);assert a['task_id']==tr['task_id'] and a['stage']==tr['stage']
 for w in tr['waits']:
  assert w['lower_bound_seconds'] is None or w['upper_bound_seconds'] is None or w['lower_bound_seconds']<=w['upper_bound_seconds']
for a in D['stage_attempts']:
 for field in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[field]:assert parse(a[field])<=parse(D['run']['ended_at']),(a['attempt_id'],field)
 if a['finished_at'] and a['started_at']:assert parse(a['finished_at'])>=parse(a['started_at'])
assert D['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in D['model_usage'])
assert not any(z['path']=='collection/tool-events.json' for z in evs)
assert all(z['locator'] and (R/z['path']).exists() for z in evs)
# Keep original archives read-only: check against copied-source audit from the start of collection.
sa=json.load(open('snapshot-audit.json'));assert all(hashlib.sha256((R/'evidences/delivery-snapshots/jp-jsonl'/p).read_bytes()).hexdigest()==h for p,h in sa['sha256'].items())
pathlib.Path(I['output_file']).write_text(json.dumps(D,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
report={'schema_validation':'pending external Draft202012Validator call','evidence_count':len(evs),'evidence_files':len(content),'line_and_json_field_locator_errors':errors,'message_count':len(D['messages']),'delivery_count':len(D['deliveries']),'stage_attempt_count':len(D['stage_attempts']),'distinct_platform_task_count':sum(x['task_id'] is not None for x in D['stage_attempts']),'requirement_check_count':len(D['requirement_checks']),'attempt_reference_integrity':'passed','usage_deduplication':'passed','time_bounds':'passed','source_snapshot_binding':'passed','raw_delivery_files_unchanged':True,'completion_event_count':len(D['completion_interceptions']['events']),'completion_coverage':D['completion_interceptions']['coverage'],'wait_coverage':{x['stage']:x['coverage'] for x in D['ab_cd_wait_traces']},'total_tokens':D['summary']['total_tokens']}
pathlib.Path('validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
