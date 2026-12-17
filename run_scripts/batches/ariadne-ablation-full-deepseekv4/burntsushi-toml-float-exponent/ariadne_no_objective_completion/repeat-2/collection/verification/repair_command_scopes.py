from inspect_evidence import B,C,objects,output
from summary_math import calculate
import pathlib,json
p=pathlib.Path('candidate.json');O=json.loads(p.read_text());changes=[]
def ref(i,scope='command_container'):return {k:C[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(i):return {k:C[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
prep=next(a for a in O['stage_attempts'] if a['stage']=='prepare');old=json.loads(json.dumps(prep));oldid=prep['attempt_id'];newid='prepare-skill-verification-'+C[13]['call_id']
prep.update(attempt_id=newid,submitted_at=C[13]['submitted_at'],started_at=None,finished_at=None,result_observed_at=C[13]['result_observed_at'])
ids=[2,8,9,10,11,12,13,15]
preparation=[]
for i in ids:
 row={'tool_event_ref':ref(i),'command':C[i]['command'],'command_interval':interval(i),'exit_code':C[i]['exit_code']}
 if i in [8,12,13]:
  observed=[o for o in objects(output(i)) if isinstance(o,dict) and o.get('skill')=='dev-sim'];assert len(observed)==1;row['observed_skill_result']=observed[0]
 preparation.append(row)
status=[o for o in objects(output(13)) if isinstance(o,dict) and o.get('skill')=='dev-sim'][0]
assert all(a['state']=='current' for a in status['installations'])
prep['parameters']={'tool_event_ref':ref(13),'command':C[13]['command'],'command_interval':interval(13),'exit_code':C[13]['exit_code'],'client_version':'0.2.9','skill_status':status,'preparation_actions':preparation,'report_write_interval':interval(15)}
prep['reason']='实际最终准备核验命令返回三个 agent 的技能均为 current，先前版本/快照探测与安装响应成功。该命令同时包含技能状态查询和目录枚举，scope=command_container；四个原始命令时点保存在 parameters.command_interval，内部技能查询的精确起止未知，stage started_at/finished_at=null。先前 missing 状态、实际安装、CLI 探测和最终报告写入均在 preparation_actions 保留各自原始时点及证据；未将整个节点或整段准备流程时间当作本命令时间。'
changes.append({'old':old,'new':json.loads(json.dumps(prep))})
for d in O['deliveries']:
 for r in d['stage_refs']:
  if r['attempt_id']==oldid:r['attempt_id']=newid
for i in [144,190]:
 a=next(a for a in O['stage_attempts'] if a['parameters'].get('tool_event_ref',{}).get('call_id')==C[i]['call_id']);old=json.loads(json.dumps(a));a['parameters']['tool_event_ref']=ref(i);a['parameters']['command_interval']=interval(i);a['started_at']=None;a['finished_at']=None
 a['reason']+=' 命令同时包含多个检查动作或快照与比较脚本，scope=command_container；完整 CommandExecution 四个时点保存在 command_interval，不作为内部子动作的精确起止。'
 changes.append({'old':old,'new':json.loads(json.dumps(a))})
O['stage_attempts'].sort(key=lambda a:a['submitted_at'] or '')
O['summary']=calculate(O['run'],O['messages'],O['deliveries'],O['stage_attempts'],O['model_usage'],O['summary']['token_usage_complete'])
assert O['summary']['platform_wait_seconds']==57853.82338504
note='准备核验与两条复杂范围/manifest 检查按实际复合命令绑定 command_container，命令的 submitted/started/finished/observed 原始时点完整留在 parameters.command_interval；内部子动作精确起止缺失填 null。先前准备动作、初始 missing、安装成功及报告写入单独保留实际时点与原始证据。修正审计：collection/verification/command-scope-repair-audit.json $.changes。'
if note not in O['limitations']:O['limitations'].append(note)
pathlib.Path('command-scope-repair-audit.json').write_text(json.dumps({'repair_attempt':3,'changes':changes,'new_summary':O['summary'],'business_statuses_preserved':True},ensure_ascii=False,indent=2,allow_nan=False)+'\n')
p.write_text(json.dumps(O,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('Scope repairs:',[(c['new']['stage'],c['new']['attempt_id']) for c in changes]);print('Attempts:',len(O['stage_attempts']))
