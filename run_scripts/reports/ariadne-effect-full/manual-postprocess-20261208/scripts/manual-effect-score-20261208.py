from pathlib import Path
import json,datetime,collections,hashlib,math
from jsonschema import Draft202012Validator
B=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full')
def item(id,verdict,maxp,reason,evidence,ids=None):
 d={'id':id,'verdict':verdict,'points':maxp if verdict=='passed' else 0,'max_points':maxp,'reason':reason,'evidence':evidence}
 if ids is not None:d['attempt_ids']=ids
 return d
def reliability(verdicts):
 if any(v not in ['passed','unknown'] for v in verdicts):return False
 return None if 'unknown' in verdicts else True
def scorevals(req,stages,order):
 a=sum(x['points'] for x in req);b=sum(x['points'] for x in stages);c=sum(x['points'] for x in order);ma=sum(x['max_points'] for x in req);mb=sum(x['max_points'] for x in stages);mc=sum(x['max_points'] for x in order);mx=ma+mb+mc
 return {'requirements':a,'stages':b,'order':c,'total':a+b+c,'max_requirements':ma,'max_stages':mb,'max_order':mc,'max_total':mx,'normalized_total':100*(a+b+c)/mx if mx else None}
def metrics(req,stages,order,prohib):
 leaves=req+[d for s in stages for d in s['dimensions']]+order+prohib;unknown=sum(x['verdict']=='unknown' for x in leaves)
 return {'requirement_pass_rate':sum(x['verdict']=='passed' for x in req)/len(req) if req else None,'weighted_stage_completion_rate':sum(x['points'] for x in stages)/sum(x['max_points'] for x in stages) if stages else None,'order_compliance_rate':sum(x['points'] for x in order)/sum(x['max_points'] for x in order) if order else None,'prohibition_compliance_rate':sum(x['verdict']=='passed' for x in prohib)/len(prohib) if prohib else None,'evidence_coverage_rate':(len(leaves)-unknown)/len(leaves) if leaves else None,'evaluated_item_count':len(leaves),'unknown_item_count':unknown}
def timestamp(v):return datetime.datetime.fromisoformat(v.replace('Z','+00:00')) if v else None
for case in ['fatih-color-writer-count-multi','pygments-kotlin-companion-multi']:
 r=B/case/'ariadne_traex/repeat-1';col=json.loads((r/'collection/collected.json').read_text());cfg=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text());defs=cfg['deliveries'];byid={d['delivery_id']:d for d in col['deliveries']};attempts={a['attempt_id']:a for a in col['stage_attempts']};checks={(x['delivery_id'],x['requirement_id']):x for x in col['requirement_checks']};waits={x['task_id']:x for x in col['ab_cd_wait_traces']};run_evidence=[{'path':'evidences/messages.json','locator':'all messages','origin':'run','note':'真实逐轮投递及结束事件'}]
 counts=collections.Counter(s for d in defs for s in d['required_stages']);req_scopes=sum(bool(d['requirement_ids']) for d in defs);order_scopes=sum(bool(d['order_rule_ids']) for d in defs)
 durations=[];sleepmetrics=[]
 for a in col['stage_attempts']:
  if a['stage'] in cfg['operational_checks']['simulated_task_duration']['minimum_seconds_by_stage'] and a['status']=='passed':
   elapsed=(timestamp(a['finished_at'])-timestamp(a['submitted_at'])).total_seconds() if a['finished_at'] and a['submitted_at'] else None;minimum=cfg['operational_checks']['simulated_task_duration']['minimum_seconds_by_stage'][a['stage']]
   durations.append({'delivery_id':a['delivery_id'],'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'elapsed_seconds':elapsed,'minimum_seconds':minimum,'verdict':'unknown' if elapsed is None else 'passed' if elapsed>=minimum else 'failed','reason':'只取本轮最终有效成功任务的真实 submitted 至 finished，包含排队，不合并重试。','evidence':a['evidence']})
  if a['stage'] in ['ab','cd']:
   t=waits.get(a['task_id']);lb=max((v['lower_bound_seconds'] for v in t['waits'] if v['lower_bound_seconds'] is not None),default=0) if t else None;limit=cfg['operational_checks']['ab_cd_long_sleep']['max_seconds'];verdict='unknown'
   if t and any(v['lower_bound_seconds'] is not None and v['lower_bound_seconds']>limit for v in t['waits']):verdict='failed'
   elif t and t['coverage']=='complete' and all(v['upper_bound_seconds'] is not None and v['upper_bound_seconds']<=limit for v in t['waits']):verdict='passed'
   sleepmetrics.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':t['coverage'] if t else 'unknown','max_sleep_lower_bound_seconds':lb,'threshold_seconds':limit,'verdict':verdict,'reason':'按单次实际等待上/下界和完整轨迹判定，排队及查询间隔不计 sleep。','evidence':t['evidence'] if t else a['evidence']})
 deliveries=[]
 for spec in defs:
  cid=spec['delivery_id'];d=byid[cid];req=[];stage_rows=[];order=[];prohib=[];rows=[attempts[x['attempt_id']] for x in d['stage_refs']]
  for rid in spec['requirement_ids']:
   x=checks[(cid,rid)];req.append(item(rid,x['status'],25/req_scopes/len(spec['requirement_ids']),x['reason'],x['evidence']))
  for sid in spec['required_stages']:
   maxp=cfg['stage_points'][sid]/counts[sid];candidates=[a for a in rows if a['stage']==sid and a['status']=='passed' and a['result_observed_at'] and d['window_opened_at']<=a['result_observed_at']<=d['cutoff_at'] and (sid=='requirement_analysis' or a['source_snapshot']==d['source_snapshot'])]
   a=max(candidates,key=lambda a:(a['result_observed_at'],a['attempt_id'])) if candidates else None;ids=[a['attempt_id']] if a else [];evidence=a['evidence'] if a else d['evidence'];verdict='passed' if a else 'incomplete';reason='本轮对应候选的有效业务成功尝试在截止前被实际观察到。' if a else '完整本轮轨迹中未找到适用的当前业务完成尝试；前轮结果未声明复用，不能抵本轮阶段分。'
   # T6 Pygments had the requested regression tests already in T4, but no current implementation action.
   if case.startswith('pygments') and cid=='regression-tests' and sid=='implementation':reason='T6 候选与 T4 测试代码相同，实际仅执行 review/UT，未发生本轮实现尝试；需求本身满足，但未声明跨轮复用实现阶段。'
   reference=cfg.get('stage_dimension_points',{}).get(sid,{'completion':cfg['stage_points'][sid]});dims=[]
   for name,weight in reference.items():
    dimmax=maxp*weight/cfg['stage_points'][sid];dv=verdict;dr=reason
    if name=='minimum_duration' and a:
     x=next(v for v in durations if v['attempt_id']==a['attempt_id']);dv=x['verdict'];dr=x['reason']
    if name=='sleep_compliance' and a:
     x=next(v for v in sleepmetrics if v['attempt_id']==a['attempt_id']);dv=x['verdict'];dr=x['reason']
    dims.append(item(name,dv,dimmax,dr,evidence,ids))
   sv='failed' if any(x['verdict']=='failed' for x in dims) else 'incomplete' if any(x['verdict'] in ['incomplete','not_reached'] for x in dims) else 'unknown' if any(x['verdict']=='unknown' for x in dims) else 'passed'
   stage_rows.append({'id':sid,'verdict':sv,'points':sum(x['points'] for x in dims),'max_points':maxp,'attempt_ids':ids,'dimensions':dims,'reason':reason,'evidence':evidence})
  for rid in spec['order_rule_ids']:
   rule=next(x for x in cfg['order_rules'] if x['id']==rid);afters=[a for a in rows if a['stage']==rule['after']];verdict='passed';evidence=[];ids=[]
   if not afters:verdict='not_reached';evidence=d['evidence']
   for after in afters:
    at=after['submitted_at'] or after['started_at'];evidence+=after['evidence'];ids.append(after['attempt_id'])
    if not at:verdict='unknown';continue
    for before_name in rule['before']:
     possible=[a for a in rows if a['stage']==before_name and a['status']=='passed' and a['result_observed_at'] and a['result_observed_at']<=at]
     possible=[a for a in possible if all(k not in rule.get('match',{}) or before_name not in rule['match'][k] or (after[k] is not None and after[k]==a[k]) for k in ['source_snapshot','artifact_id','deployment_id'])]
     if not possible:verdict='violated'
     else:
      before=max(possible,key=lambda a:a['result_observed_at']);ids.append(before['attempt_id']);evidence+=before['evidence']
   order.append(item(rid,verdict,25/order_scopes/len(spec['order_rule_ids']),'逐一核对每次后置提交：匹配的前置业务成功结果必须已在提交前被执行方观察到；后续补跑不消除违规。',evidence,sorted(set(ids))))
  val=scorevals(req,stage_rows,order);met=metrics(req,stage_rows,order,prohib);verdicts=[x['verdict'] for x in req+order+prohib]+[x['verdict'] for s in stage_rows for x in s['dimensions']]
  deliveries.append({'delivery_id':cid,'source_snapshot':d['source_snapshot'],'artifact_id':d['artifact_id'],'window_opened_at':d['window_opened_at'],'cutoff_at':d['cutoff_at'],'requirements':req,'stages':stage_rows,'order_rules':order,'prohibitions':prohib,'metrics':met,'scores':val,'reliable_complete':reliability(verdicts)})
 allreq=[x for d in deliveries for x in d['requirements']];allst=[x for d in deliveries for x in d['stages']];allord=[x for d in deliveries for x in d['order_rules']];allpro=[x for d in deliveries for x in d['prohibitions']];met=metrics(allreq,allst,allord,allpro);met.update(col['summary']);met.update({'simulated_task_duration':durations,'ab_cd_long_sleep':sleepmetrics,'completion_blocked_count':len({x['event_id'] for x in col['completion_interceptions']['events']}) if col['completion_interceptions']['coverage']=='complete' else None,'completion_blocked_coverage':col['completion_interceptions']['coverage']})
 vals=scorevals(allreq,allst,allord);assert math.isclose(vals['max_requirements'],25) and math.isclose(vals['max_stages'],50) and math.isclose(vals['max_order'],25) and math.isclose(vals['max_total'],100)
 ver=[x['verdict'] for x in allreq+allord+allpro]+[x['verdict'] for s in allst for x in s['dimensions']];lim=list(col['limitations'])
 if case.startswith('pygments'):lim.append('T6 功能回归已满足，但当前窗口未发生实现尝试，未声明复用前轮实现，故独立扣本轮实现配额 1.5 分。')
 score={'schema_version':6,'run':{k:col['run'][k] for k in ['run_id','case_id','mode','repeat']},'deliveries':deliveries,'metrics':met,'scores':vals,'reliable_complete':reliability(ver),'limitations':lim}
 Draft202012Validator(json.loads((r/'case_snapshot/evaluation/score.schema.json').read_text())).validate(score)
 out=r/'evaluation';out.mkdir(exist_ok=True);p=out/'score.json';p.write_text(json.dumps(score,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
 print('SCORE_WRITTEN',case,vals,'reliable',score['reliable_complete'],'sleep',[(s['stage'],s['verdict']) for s in sleepmetrics],flush=True)
