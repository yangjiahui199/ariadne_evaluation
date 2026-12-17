import json,pathlib,datetime
V=pathlib.Path(__file__).resolve().parent
p=V/'candidate.json';x=json.loads(p.read_text());index=json.load(open(V.parent/'tool-events.json'))['records'];records={(r['session_id'],r['turn_id'],r['call_id']):r for r in index};changes=[]
for a in x['stage_attempts']:
 ref=a['parameters'].get('tool_event_ref')
 if a['task_id'] or not ref or ref['scope']=='action_sequence':continue
 r=records[(ref['session_id'],ref['turn_id'],ref['call_id'])]
 # Inspecting actual commands confirms these contain inline scripts, setup plus install,
 # or multiple Git diagnostics. Their raw timing is for the container as a whole.
 complex_command=r['scope_hint']=='command_container' or a['stage']=='ci.reference_check'
 if not complex_command:continue
 before={'scope':ref['scope'],'started_at':a['started_at'],'finished_at':a['finished_at']}
 ref['scope']='command_container';a['parameters']['command_interval']={'started_at':r['started_at'],'finished_at':r['finished_at']}
 a['parameters']['timing_basis']='原始 CommandExecution 的整条命令区间；内部检查/安装/诊断的精确起止未分别归档'
 a['started_at']=None;a['finished_at']=None
 if before['started_at'] is not None or before['finished_at'] is not None:
  a['reason']+=' 原始执行事件仅证明包含多个动作的完整命令区间；内部阶段精确起止为 null，完整区间保留在 parameters.command_interval。'
  changes.append({'attempt_id':a['attempt_id'],'before':before,'after':{'scope':ref['scope'],'started_at':None,'finished_at':None,'command_interval':a['parameters']['command_interval']},'raw_evidence':r['evidence']})
assert len(changes)==5
x['limitations'].append('两条 Python here-document 断言脚本、隔离依赖安装、git status+diff 变更检查和多步 Git 基线诊断只有完整 CommandExecution 区间；已统一按 command_container 保存 parameters.command_interval，阶段 started_at/finished_at 及对应 summary 耗时为 null。提交时间和结果观察时间仍采用原始 function_call/function_call_output，业务结论依据原始输出保留。')
def td(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def seconds(a,b):return (td(b)-td(a)).total_seconds() if a and b else None
s=x['summary'];s['wall_time_seconds']=seconds(x['run']['started_at'],x['run']['ended_at'])
s['message_response_seconds']=[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in x['messages']]
s['delivery_elapsed_seconds']=[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in x['deliveries']]
s['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]
intervals=sorted((td(a['submitted_at']),td(a['finished_at'] or x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id']);merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1][1]=max(b,merged[-1][1])
 else:merged.append([a,b])
s['platform_wait_seconds']=sum((b-a).total_seconds() for a,b in merged);s['total_tokens']=sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(V/'command-timing-repair.json').write_text(json.dumps({'changes':changes,'changed_attempt_count':len(changes)},ensure_ascii=False,indent=2)+'\n')
p=V/'collect_evidence.py';script=p.read_text();old="r=RECORDS[i];params={'tool_event_ref':refparam(i,scope)";new="r=RECORDS[i]\n if r.get('scope_hint')=='command_container' or stage=='ci.reference_check':scope='command_container';mixed=True\n params={'tool_event_ref':refparam(i,scope)";assert old in script;script=script.replace(old,new);p.write_text(script)
p=V/'validate_repair.py';script=p.read_text();old="if interval:assert interval['started_at']==r['started_at'] and interval['finished_at']==r['finished_at'] and a['started_at'] is None and a['finished_at'] is None";new="if r['scope_hint']=='command_container' or a['stage']=='ci.reference_check':\n    assert ref['scope']=='command_container' and interval and a['started_at'] is None and a['finished_at'] is None,('mixed/complex command cannot supply exact stage timing',a['attempt_id'])\n   if interval:assert interval['started_at']==r['started_at'] and interval['finished_at']==r['finished_at'] and a['started_at'] is None and a['finished_at'] is None";assert old in script;script=script.replace(old,new);p.write_text(script)
print('Corrected complex command timing for '+str(len(changes))+' attempts')
for c in changes:print(c['attempt_id'])
