"""Describe archived command containers and multi-call stages without changing business results."""
import copy,json
from pathlib import Path
V=Path(__file__).resolve().parent
FIELDS=('submitted_at','started_at','finished_at','result_observed_at')
PROCESS_STAGES={'requirement_analysis','implementation','ci.rule_check'}
# These commands contain additional observable business actions that the navigation parser does not recognize.
MANUAL_MIXED={
 593:'go build 后运行 11 组真实 JP CLI 行为探针；构建与功能验收共用一个 shell 调用，不能分辨内部构建起止。',
 1170:'同一 shell 调用执行 gofmt、go build 与 go vet，内部构建与 vet 检查没有独立起止事件。',
 1174:'go build 后运行 help、别名输出、旧模式守卫和互斥组合 CLI 探针，内部构建起止未独立归档。',
}
def repair_report(report,write_audit=True):
 records=json.load(open(V.parent/'tool-events.json'))['records']
 by={(r['session_id'],r['turn_id'],r['call_id']):r for r in records}
 byindex=json.load(open(V/'resolved-tools.json'))
 index={(r['session_id'],r['turn_id'],r['call_id']):r['index'] for r in byindex}
 previous_path=V/'timing-repair-audit.json'
 previous=json.load(open(previous_path)) if previous_path.exists() else {}
 changes=copy.deepcopy(previous.get('changes',[]))
 def ref(r,scope):return {k:r[k] for k in ('session_id','turn_id','call_id')}|{'scope':scope}
 def key(r):return tuple(r[k] for k in ('session_id','turn_id','call_id'))
 for attempt in report['stage_attempts']:
  if attempt['task_id'] is not None:continue
  p=attempt['parameters'];acts=p.get('actions',[])
  if not acts:continue
  old={'times':{k:attempt[k] for k in FIELDS},'tool_event_ref':copy.deepcopy(p.get('tool_event_ref')),'action_scopes':[x['tool_event_ref'].get('scope') for x in acts]}
  rs=[by[key(a['tool_event_ref'])] for a in acts]
  process=attempt['stage'] in PROCESS_STAGES and len(acts)>1
  # Every listed action records the entire actual call/CommandExecution interval, independent of the phase interval.
  for action,r in zip(acts,rs):
   k=key(r);idx=index[k]
   scope='action_sequence' if process else 'command_container' if idx in MANUAL_MIXED else r['scope_hint']
   action['tool_event_ref']=ref(r,scope)
   action['interval_scope']='actual complete tool call and CommandExecution; no inferred internal subprocess timing'
   for field in FIELDS:action[field]=r[field]
  if process:
   continue
  if len(acts)>1:
   # A single function-call triple cannot stand for the combined local validation.
   p.pop('tool_event_ref',None)
   p['tool_event_refs']=[copy.deepcopy(a['tool_event_ref']) for a in acts]
   p['timing_basis']='multiple_archived_calls'
   p['command_intervals']=[{'tool_event_ref':copy.deepcopy(a['tool_event_ref']),**{k:a[k] for k in FIELDS}} for a in acts]
   p.pop('action_envelope',None)
   p['stage_boundary_definition']='阶段由列明的实际调用组成；提交取首个调用，观察取最后调用。单测包含本轮完整测试及覆盖率命令，每个调用的四个时点单独保留。'
   p['call_envelope']={'first_submitted_at':rs[0]['submitted_at'],'first_command_started_at':rs[0]['started_at'],'last_command_finished_at':rs[-1]['finished_at'],'last_result_observed_at':rs[-1]['result_observed_at']}
   attempt['submitted_at']=rs[0]['submitted_at'];attempt['result_observed_at']=rs[-1]['result_observed_at']
   if all(a['tool_event_ref']['scope']=='stage_command' for a in acts):
    attempt['started_at']=rs[0]['started_at'];attempt['finished_at']=rs[-1]['finished_at']
    p['stage_boundary_definition']+=' 起止取首末直接阶段命令的实际 CommandExecution 边界；两个调用间的间隔不是新增实际任务或累计测试执行时间。'
   else:
    attempt['started_at']=None;attempt['finished_at']=None
    p['stage_boundary_definition']+=' 包含复杂/混合命令，内部业务阶段精确起止未知，阶段起止留 null；完整命令区间均保留在 command_intervals/call_envelope。'
   attempt['reason']+=' 时间修正：联合验证不再绑定到第一条调用；各实际命令时间与阶段边界分开保存。'
  else:
   r=rs[0];idx=index[key(r)]
   attempt['submitted_at']=r['submitted_at'];attempt['result_observed_at']=r['result_observed_at']
   p['command_interval']={k:r[k] for k in FIELDS}
   if idx in MANUAL_MIXED:
    # Preserve explicit actual association under a container reference rather than claim a direct stage command.
    p.pop('tool_event_ref',None)
    p['command_container_ref']=ref(r,'command_container')
    p['timing_basis']='mixed_business_actions_not_recognized_by_navigation_hint'
    p['navigation_scope_hint']=r['scope_hint'];p['actual_container_basis']=MANUAL_MIXED[idx]
    attempt['started_at']=None;attempt['finished_at']=None
    attempt['reason']+=' 时间修正：'+MANUAL_MIXED[idx]+' 原始整体命令四个时点另存 command_interval；不把它们写成内部构建时点。'
   elif r['scope_hint']=='command_container':
    p['tool_event_ref']=ref(r,'command_container')
    p['timing_basis']='archived_command_container'
    p['component_interval_exact']=False
    attempt['started_at']=None;attempt['finished_at']=None
    attempt['reason']+=' 时间修正：此调用包含多条测试命令、其他业务动作或复杂 shell 包装；仅有整体 CommandExecution 区间，内部阶段精确起止留 null。'
   else:
    p['tool_event_ref']=ref(r,'stage_command');p['timing_basis']='archived_direct_stage_command'
    attempt['started_at']=r['started_at'];attempt['finished_at']=r['finished_at']
   # Retain conflicts exactly rather than choosing a convenient timestamp.
   if r['conflicts']:
    attempt['started_at']=None;attempt['finished_at']=None;p['original_timing_conflicts']=r['conflicts']
  new={'times':{k:attempt[k] for k in FIELDS},'tool_event_ref':copy.deepcopy(p.get('tool_event_ref')),'action_scopes':[a['tool_event_ref'].get('scope') for a in acts]}
  if old!=new:
   ci=next((i for i,c in enumerate(changes) if c['attempt_id']==attempt['attempt_id']),len(changes))
   change=({'attempt_id':attempt['attempt_id'],'stage':attempt['stage'],'before':old,'after':new,'timing_basis':p['timing_basis'],'raw_event_refs':[{k:r[k] for k in ('session_id','turn_id','call_id','evidence','conflicts')} for r in rs],'business_status_preserved':attempt['status']})
   if ci==len(changes):changes.append(change)
   else:
    change['before']=changes[ci]['before'];changes[ci]=change
   repair_evidence=({'path':'collection/verification/timing-repair-audit.json','locator':f'$.changes[{ci}]','origin':'collector','note':'修正单调用/多调用/混合命令的时间范围；原始业务结果保持，逐条原始归档定位另存。'})
   if repair_evidence not in attempt['evidence']:attempt['evidence'].append(repair_evidence)
 # Recompute every summary item with the shared read-only calculation, including changed/null elapsed intervals.
 import sys
 sys.path.insert(0,'/data00/dev_sim_benchmark')
 from run_scripts.collector.facts import calculated_summary
 usage_complete=report['summary'].get('token_usage_complete',False)
 report['summary']=calculated_summary(report)
 report['summary']['token_usage_complete']=usage_complete
 note='自动修正1：辅助 prepare 和联合 UT 不再用首个调用的 action_sequence 表示整段命令阶段；每个实际调用时间完整保留。复杂命令与构建后 CLI 探针的整体区间存 parameters，内部阶段起止 null；直接命令四个时点采用原始事件。业务状态、需求判定、平台任务、消息/交付截止不变；全部 summary 重新计算。见 collection/verification/timing-repair-audit.json $.changes。'
 if note not in report['limitations']:report['limitations'].append(note)
 if write_audit:
  (V/'timing-repair-audit.json').write_text(json.dumps({'repair_attempt':1,'changes':changes,'change_count':len(changes)},ensure_ascii=False,indent=2)+'\n')
 return report
if __name__=='__main__':
 I=json.load(open(V.parent/'collect-input.json'));out=Path(I['output_file']);before=V/'candidate-before-repair-1.json'
 if not before.exists():before.write_bytes(out.read_bytes())
 C=repair_report(json.load(open(out)))
 out.write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
 print('Repaired',json.load(open(V/'timing-repair-audit.json'))['change_count'],'attempt timing descriptions')
