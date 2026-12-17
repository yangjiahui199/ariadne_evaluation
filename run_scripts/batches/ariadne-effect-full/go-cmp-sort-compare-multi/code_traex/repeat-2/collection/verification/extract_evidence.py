import json,pathlib,collections
R=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve()
inp=json.load(open(R/'collection/collect-input.json'));messages=json.load(open(R/'evidences/messages.json'))
def order(t):
 for m in messages:
  if m['received_at']<=t<=m['turn_ended_at']:return m['message_order']
 return None
records=[];tools=[];usages=[];sessions=[]
for ss in inp['sessions']:
 p=R/ss['path'];rows=[json.loads(x) for x in p.open()];sid=ss['session_id'];calls={};counts=collections.Counter()
 for line,j in enumerate(rows,1):
  q=j.get('payload',{});counts[j['type']]+=1
  if j['type']=='response_item' and q.get('type')=='function_call':
   try:args=json.loads(q['arguments'])
   except:args={'raw':q.get('arguments')}
   calls[q['call_id']]={'session_id':sid,'call_id':q['call_id'],'path':ss['path'],'call_line':line,'called_at':j['timestamp'],'message_order':order(j['timestamp']),'name':q['name'],'arguments':args}
  elif j['type']=='response_item' and q.get('type')=='function_call_output':
   c=calls.get(q['call_id'],{'session_id':sid,'call_id':q['call_id'],'path':ss['path']});c.update(output=q['output'],result_line=line,result_at=j['timestamp']);tools.append(c)
  elif j['type']=='token_usage_record':
   u=q['usage'];usages.append(dict(message_order=order(j['timestamp']),session_id=sid,call_id=q['response_id'],usage_scope='call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[dict(path=ss['path'],locator=f'line {line}; ordinal {j["ordinal"]}',origin='run',note='逐模型响应 usage；input+output 为 total，缓存和推理字段为子集。')]))
 sessions.append(dict(**ss,counts=dict(counts),first_at=rows[0]['timestamp'],last_at=rows[-1]['timestamp'],unpaired_calls=[x for x in calls if not any(t['call_id']==x and t['session_id']==sid for t in tools)]))
tools.sort(key=lambda x:x.get('called_at',''));seen={};conf=[]
for u in usages:
 k=(u['session_id'],u['call_id'])
 if k in seen and seen[k]!=u:conf.append(k)
 seen[k]=u
for name,obj in [('tool-index.json',tools),('usage-index.json',list(seen.values())),('session-audit.json',dict(sessions=sessions,usage_conflicts=conf))]:
 (V/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
print('sessions',len(sessions),'tools',len(tools),'usage',len(seen),'unpaired',sum(len(s['unpaired_calls']) for s in sessions))
for t in tools:
 cmd=t.get('arguments',{}).get('command','')
 if ('sleep' in cmd or 'go test' in cmd or 'go build' in cmd) and not ('cat ' in cmd and 'go test' in cmd and not 'go test -' in cmd):
  print(t['message_order'],t['called_at'],t['call_id'],cmd[:190].replace('\n',' '),str(t['output'])[-100:].replace('\n',' '))
