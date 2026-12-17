from collect_lib import *
from summary_utils import compute_summary
import copy,hashlib
c=json.load(open(I['output_file']));before=copy.deepcopy(c)
p=next(a for a in c['stage_attempts'] if a['attempt_id']=='prepare-01');r=R[21]
for key in ['submitted_at','started_at','finished_at','result_observed_at']:p[key]=r[key]
p['parameters']={'command':r['command'],'tool_event_ref':{'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':'stage_command'},'candidate_binding':'准备环境未针对已生成候选，保留 source_snapshot=null。','related_actions':[{'session_id':R[k]['session_id'],'turn_id':R[k]['turn_id'],'call_id':R[k]['call_id'],'name':R[k]['name'],**{field:R[k][field] for field in ['submitted_at','started_at','finished_at','result_observed_at']}} for k in range(16,33) if k!=21]}
p['reason']='本条辅助阶段对应实际 dev_sim skill install 命令；原始响应显示三个 agent 的技能均 installed，后续 status 核验为 current。前后版本检查及报告归档动作另存 related_actions，不将多条命令的包络当作本命令时长。'
for a in c['stage_attempts']:
 if a['stage']!='ci.unit_test':continue
 command=a['parameters']['command'];mixed=len(re.findall(r'\bgo (?:test|build)\b',command))>1 or a['attempt_id']=='unit-call-0488'
 a['parameters']['tool_event_ref']['scope']='command_container' if mixed else 'stage_command'
 if mixed:
  a['started_at']=None;a['finished_at']=None
  if a['attempt_id']=='unit-call-0488':a['reason']+='同一命令还执行 git 差异及格式检查；CommandExecution 仅证明整条命令区间，单测内部精确起止未知，保留 null。'
for d in c['deliveries']:
 actual=[a for a in c['stage_attempts'] if a['delivery_id']==d['delivery_id'] and a['started_at']]
 d['started_at']=min((a['started_at'] for a in actual),key=dt,default=None)
c['summary']=compute_summary(c)
pathlib.Path(I['output_file']).write_text(json.dumps(c,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
changes=[]
for old,new in zip(before['stage_attempts'],c['stage_attempts']):
 keys=['submitted_at','started_at','finished_at','result_observed_at','parameters','reason']
 altered=[key for key in keys if old[key]!=new[key]]
 if altered:changes.append({'attempt_id':new['attempt_id'],'fields':altered,'scope':new['parameters']['tool_event_ref']['scope']})
(V/'scope-repair.json').write_text(json.dumps({'changes':changes,'summary_before':before['summary'],'summary_after':c['summary'],'candidate_sha256':hashlib.sha256(pathlib.Path(I['output_file']).read_bytes()).hexdigest()},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'changes':changes,'platform_wait_seconds':c['summary']['platform_wait_seconds']},ensure_ascii=False,indent=2))
