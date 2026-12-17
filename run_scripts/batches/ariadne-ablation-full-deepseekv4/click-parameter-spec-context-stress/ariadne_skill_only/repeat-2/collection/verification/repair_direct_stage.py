import json,pathlib,datetime
V=pathlib.Path(__file__).resolve().parent;R=V.parent.parent
p=V/'candidate.json';x=json.loads(p.read_text());index=json.load(open(V.parent/'tool-events.json'))['records']
a=next(a for a in x['stage_attempts'] if a['stage']=='ci.reference_check');ref=a['parameters']['tool_event_ref'];r=next(r for r in index if (r['session_id'],r['turn_id'],r['call_id'])==(ref['session_id'],ref['turn_id'],ref['call_id']))
rawref=r['evidence']['started_at'][0];event=json.loads((R/rawref['path']).read_text().splitlines()[rawref['line']-1]);q=event['payload'];item=q['item'];assert item['type']=='CommandExecution' and item['id']==ref['call_id'] and item['exit_code']==128
assert 'fatal: git cat-file: could not get object info' in item['stdout'] and 'verify HEAD src' not in item['stdout']
def stamp(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
before={'scope':ref['scope'],'started_at':a['started_at'],'finished_at':a['finished_at']}
ref['scope']='stage_command';a['started_at']=stamp(q['started_at_ms']);a['finished_at']=stamp(q['completed_at_ms'])
a['parameters'].pop('command_interval',None)
a['parameters']['timing_basis']='原始 CommandExecution 是本次失败的 Git 基线检查动作；采用 payload.started_at_ms/completed_at_ms。毫秒分辨率下起止相同，保留 0 秒，不猜测更精细耗时。'
a['reason']='本次调用直接执行 Git 基线引用检查；git log 显示 Benchmark baseline，git cat-file 无法找到上游 commit 并以 128 退出，后续由 && 连接的 diff 没有执行。该失败检查动作有配对 CommandExecution 起止和工具返回，按 stage_command 记录。随后独立 git archive HEAD 基线的源码哈希与正式 case 基线匹配，已完成事实另行保留。'
a['evidence'].append({'path':rawref['path'],'locator':'L'+str(rawref['line'])+'; $.payload.started_at_ms; $.payload.completed_at_ms; $.payload.item.exit_code','origin':'run','note':'该次直接基线检查的实际起止毫秒时间、失败退出码和 stdout；后续 diff 未执行'})
for i,lim in enumerate(x['limitations']):
 if lim.startswith('两条 Python here-document 断言脚本、隔离依赖安装、git status+diff 变更检查和多步 Git 基线诊断'):
  x['limitations'][i]='两条 Python here-document 断言脚本、隔离依赖安装和 git status+diff 变更检查只保存完整 CommandExecution 区间；按 command_container 保存 parameters.command_interval，阶段精确起止及对应 summary 耗时为 null。Git 基线引用检查在 git cat-file 失败时终止，后续 diff 未执行；该次直接检查按 stage_command 记录可信内部起止。提交和观察时间始终保留原始事件值。'
def td(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def secs(a,b):return (td(b)-td(a)).total_seconds() if a and b else None
summary=x['summary'];summary['wall_time_seconds']=secs(x['run']['started_at'],x['run']['ended_at'])
summary['message_response_seconds']=[{'message_order':m['message_order'],'seconds':secs(m['sent_at'],m['responded_at'])} for m in x['messages']]
summary['delivery_elapsed_seconds']=[{'delivery_id':d['delivery_id'],'seconds':secs(d['started_at'],d['finished_at'])} for d in x['deliveries']]
summary['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':secs(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]
intervals=sorted((td(a['submitted_at']),td(a['finished_at'] or x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id']);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
 else:merged.append([start,end])
summary['platform_wait_seconds']=sum((end-start).total_seconds() for start,end in merged);summary['total_tokens']=sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(V/'direct-stage-repair.json').write_text(json.dumps({'attempt_id':a['attempt_id'],'before':before,'after':{'scope':ref['scope'],'started_at':a['started_at'],'finished_at':a['finished_at']},'evidence':a['evidence'][-1]},ensure_ascii=False,indent=2)+'\n')
p=V/'collect_evidence.py';s=p.read_text().replace("if r.get('scope_hint')=='command_container' or stage=='ci.reference_check':", "if r.get('scope_hint')=='command_container':");p.write_text(s)
p=V/'validate_repair.py';s=p.read_text().replace("if r['scope_hint']=='command_container' or a['stage']=='ci.reference_check':", "if r['scope_hint']=='command_container':");needle="if interval:assert interval['started_at']==r['started_at'] and interval['finished_at']==r['finished_at'] and a['started_at'] is None and a['finished_at'] is None";replacement="if r['scope_hint']=='stage_command':\n    assert ref['scope']=='stage_command' and not interval,('direct stage command is not a mixed command_container',a['attempt_id'])\n   "+needle;assert needle in s;s=s.replace(needle,replacement);p.write_text(s)
print('Restored direct baseline check scope and raw timestamps: '+a['attempt_id'])
