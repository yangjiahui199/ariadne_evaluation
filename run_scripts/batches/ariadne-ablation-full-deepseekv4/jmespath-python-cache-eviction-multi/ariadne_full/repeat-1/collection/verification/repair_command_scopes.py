import json,pathlib,datetime
V=pathlib.Path('.').resolve();B=V.parents[1];I=json.loads((B/'collection/collect-input.json').read_text());P=pathlib.Path(I['output_file']);O=json.loads(P.read_text());idx=json.loads(pathlib.Path(I['tool_events_file']).read_text());R={(r['session_id'],r['turn_id'],r['call_id']):r for r in idx['records']}
# Classified after inspecting original commands and outputs, not solely index hints.
REASONS={
 'call_bdslyymnd2howq90an3hh80r':'带引号的整条 CMD 被 shell 当作程序名，实际 unittest 未能启动；同一命令还创建目录、写入/读取多份报告。CommandExecution 只定位整体失败启动与报告操作。',
 'call_rulikenxjgchf637u2ok3jef':'同一命令先生成测试命令报告，再通过 bash -c "$CMD" 执行测试并写入/读取退出码及输出报告；没有内部 bash/unittest 子命令的独立起止事件。',
 'call_m736zscrq34gk0dndc0fp24q':'同一命令依次执行 coverage erase、coverage run 单测、coverage report 和报告读取，只有整条命令执行区间。',
 'call_qnj7rirmaiol1u55xvyqfgxq':'同一命令依次删除覆盖率缓存、执行 coverage run 单测、coverage report、coverage json 并读取报告，只有整条命令执行区间。',
 'call_7j6otoyiysrr3w5st1ae8dgb':'同一命令依次读取覆盖率配置、执行 coverage run 单测和 coverage report，只有整条命令执行区间。',
 'call_wuol6b3z6qvv0hnmk9v25lci':'同一命令依次执行 coverage run 单测、coverage report、coverage json、报告与测试输出读取，只有整条命令执行区间。',
 'call_qetbvhm8cuh71a7l5wpv344l':'同一命令依次设置覆盖率文件环境、执行 coverage run 单测、coverage report、coverage json 并读取报告，只有整条命令执行区间。',
}
changes=[]
for a in O['stage_attempts']:
 ref=a['parameters'].get('tool_event_ref',{});cid=ref.get('call_id')
 if cid not in REASONS:continue
 r=R[tuple(ref[k] for k in ['session_id','turn_id','call_id'])]
 # Reconfirm all four original tool timestamps against original function and CommandExecution events.
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  for e in r['evidence'].get(k,[]):
   raw=json.loads((B/e['path']).read_text().splitlines()[e['line']-1]);q=raw['payload']
   if k=='submitted_at':assert q['type']=='function_call' and q['call_id']==cid and raw['timestamp']==r[k]
   elif k=='result_observed_at':assert q['type']=='function_call_output' and q['call_id']==cid and raw['timestamp']==r[k]
   else:
    assert q['type']=='item_completed' and q['item']['type']=='CommandExecution' and q['item']['id']==cid
    key='started_at_ms' if k=='started_at' else 'completed_at_ms';actual=datetime.datetime.fromtimestamp(q[key]/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z');assert actual==r[k]
 before={k:a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at','status']};ref['scope']='command_container'
 a['started_at']=None;a['finished_at']=None
 a['parameters']['command_interval']={k:r[k] for k in ['started_at','finished_at']}
 a['parameters']['tool_times']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
 a['parameters']['interval_scope']='仅整条复杂 shell 命令的实际 CommandExecution 区间，不能作为内部单测阶段的精确起止。'
 a['parameters']['stage_timing_limitation']=REASONS[cid]
 a['reason']+=' '+REASONS[cid]+' 阶段 started_at/finished_at 保留 null；原始提交、命令起止及结果观察四个时点保留在 parameters.tool_times，业务结果不因精确阶段时间缺失改变。'
 changes.append({'attempt_id':a['attempt_id'],'classification_basis':REASONS[cid],'before':before,'after':{k:a[k] for k in before},'command_interval':a['parameters']['command_interval'],'scope':'command_container','evidence':[e for e in a['evidence'] if cid in e['note']]})
assert len(changes)==len(REASONS)
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
O['summary']['wall_time_seconds']=elapsed(O['run']['started_at'],O['run']['ended_at'])
O['summary']['message_response_seconds']=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in O['messages']]
O['summary']['delivery_elapsed_seconds']=[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in O['deliveries']]
O['summary']['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in O['stage_attempts']]
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or O['run']['ended_at'])) for a in O['stage_attempts'] if a['task_id']);merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
 else:merged.append((lo,hi))
O['summary']['platform_wait_seconds']=round(sum((hi-lo).total_seconds() for lo,hi in merged),6)
O['summary']['total_tokens']=sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage'])
O['limitations']=[('直接执行且仅含测试及必要包装的本地单测命令使用 scope=stage_command，采用原始 CommandExecution 时间。动态 CMD 启动/报告链与覆盖率 erase/run/report/json 等 7 条复杂命令使用 scope=command_container；其可信整体起止保存在 parameters.command_interval/tool_times，内部单测精确 started_at/finished_at 缺失因此保留 null。失败启动（捕获退出码 127）、成功重试及覆盖率业务结果分别保留。独立的 compileall 命令时间与平台编译时间分开；不从 unittest 自报耗时反推时间。证据 collection/verification/command-scope-repair-audit.json $.changes。' if s.startswith('本地 unittest 阶段只含单测及命令包装') else s) for s in O['limitations']]
P.write_text(json.dumps(O,ensure_ascii=False,indent=2,allow_nan=False)+'\n');(V/'command-scope-repair-audit.json').write_text(json.dumps({'changes':changes,'actual_command_timestamps_rechecked':True,'stage_results_preserved':True,'all_summary_fields_recomputed':True},ensure_ascii=False,indent=2)+'\n')
# Keep the generator consistent without regenerating this already repaired candidate.
p=V/'build_collection.py';s=p.read_text();needle="par['tool_times']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}"
if 'COMPLEX_COMMAND_REASONS' not in s:
 insert="\n COMPLEX_COMMAND_REASONS="+repr(REASONS)+"\n if r['call_id'] in COMPLEX_COMMAND_REASONS:\n  a['parameters']['tool_event_ref']['scope']='command_container'\n  a['started_at']=None;a['finished_at']=None\n  a['parameters']['interval_scope']='仅整条复杂 shell 命令区间，内部单测精确起止未知。'\n  a['reason']+=' '+COMPLEX_COMMAND_REASONS[r['call_id']]+' 内部阶段起止保留 null，原始命令四个时点保存在 parameters.tool_times。'"
 assert needle in s;s=s.replace(needle,needle+insert);p.write_text(s)
print(json.dumps({'complex_commands_corrected':len(changes),'null_stage_intervals':len(changes),'original_command_times_preserved':True,'results_preserved':True},ensure_ascii=False))
