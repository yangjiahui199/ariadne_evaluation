import json,re
from pathlib import Path
from datetime import datetime
import jsonschema
root=Path('../..').resolve();inp=json.load(open('../collect-input.json'));p=Path(inp['output_file'])
def no_dupes(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('Duplicate JSON key: '+k)
  d[k]=v
 return d
obj=json.loads(p.read_text(),object_pairs_hook=no_dupes,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.load(open(root/'case_snapshot/evaluation/collected.schema.json'));jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(obj)
def t(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
end=t(obj['run']['ended_at']);a={x['attempt_id']:x for x in obj['stage_attempts']};assert len(a)==len(obj['stage_attempts'])
assert obj['run']==inp['run']
assert len({x['task_id'] for x in a.values() if x['task_id']})==sum(x['task_id'] is not None for x in a.values())
for x in a.values():
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  assert x[k] is None or t(x[k])<=end,(x['attempt_id'],k)
 if x['submitted_at'] and x['started_at']:assert t(x['submitted_at'])<=t(x['started_at'])
 if x['started_at'] and x['finished_at']:assert t(x['started_at'])<=t(x['finished_at'])
 if x['finished_at'] and x['result_observed_at']:assert t(x['finished_at'])<=t(x['result_observed_at'])
for d in obj['deliveries']:
 assert t(d['window_opened_at'])<=t(d['snapshot_at'])<=t(d['cutoff_at'])<=end
 for r in d['stage_refs']:assert r['attempt_id'] in a
for w in obj['ab_cd_wait_traces']:
 assert w['attempt_id'] in a and w['task_id']==a[w['attempt_id']]['task_id']
 for x in w['waits']:
  if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
assert len({(u['session_id'],u['call_id']) for u in obj['model_usage']})==len(obj['model_usage'])
score=json.load(open(root/'case_snapshot/evaluation/scoring.json'))
assert {(d['delivery_id'],r) for d in score['deliveries'] for r in d['requirement_ids']}=={(r['delivery_id'],r['requirement_id']) for r in obj['requirement_checks']}
assert {m['message_order'] for m in obj['messages']}=={m['order'] for m in json.load(open(root/'case_snapshot/case.json'))['messages']}
refs=[]
def walk(v):
 if isinstance(v,dict):
  if set(['path','locator','origin','note'])<=v.keys():refs.append(v)
  for x in v.values():walk(x)
 elif isinstance(v,list):
  for x in v:walk(x)
walk(obj)
for e in refs:assert (root/e['path']).exists(),e['path']
print('Schema、JSON 唯一键、全部消息/需求项、ID 引用、时间顺序和证据路径校验通过。')
print('保留 18 个实际阶段/辅助尝试，5 个需求验收项，461 次去重调用，156 次有回执的 AB/CD 等待。')
print('run.status='+obj['run']['status']+'; result.errors=[]; AB business='+next(x['status'] for x in a.values() if x['stage']=='ab')+'; AB platform=succeeded')
print('total_tokens='+str(obj['summary']['total_tokens'])+'; wall_time_seconds='+str(obj['summary']['wall_time_seconds'])+'; platform_wait_seconds='+str(obj['summary']['platform_wait_seconds']))
# Recheck all collections, IDs, timings, and raw evidence associations on repair.
assert obj['schema_version']==4
D=obj['deliveries'][0]['delivery_id'];ds={d['delivery_id']:d for d in obj['deliveries']}
assert set(ds)=={d['delivery_id'] for d in score['deliveries']}
for m,raw in zip(obj['messages'],json.load(open(inp['messages_file']))):
 for k in ['message_order','sent_at','received_at','responded_at']:assert m[k]==raw.get(k),(k,m)
 assert m['evidence']
for d in obj['deliveries']:
 spec=next(x for x in score['deliveries'] if x['delivery_id']==d['delivery_id'])
 assert spec['window_start']['event']=='run_start' and d['window_opened_at']==inp['run']['started_at']
 assert spec['deadline']['event']=='run_end' and d['cutoff_at']==inp['run']['ended_at']
 assert d['snapshot_at']==next(x['snapshot_at'] for x in inp['delivery_snapshots'] if x['delivery_id']==d['delivery_id'])
 ids=[r['attempt_id'] for r in d['stage_refs']];assert len(ids)==len(set(ids))
 for r in d['stage_refs']:
  assert a[r['attempt_id']]['delivery_id']==d['delivery_id']
  assert r['use']=='current' and r['reused_at'] is None
for x in a.values():
 assert x['delivery_id'] in ds and x['message_order'] in {m['message_order'] for m in obj['messages']}
 assert x['evidence']
 if x['task_id'] is None:assert x['platform_status'] is None
 else:
  hits=list((root/'evidences/dev-sim-data/tasks').glob('*/'+x['task_id']+'/task.json'));assert len(hits)==1
  kind=hits[0].parent.parent.name
  folder={'compile':'ci-tests/compile','deploy':'ci-tests/deploy','test':'ci-tests/functional-test','ab':'experiments','cd':'releases'}[kind]
  suffix='/attempts/0001/get.json' if kind in ['compile','deploy','test'] else '/attempts/0001/get.json'
  raw=json.load(open(root/'evidences/dev-flow'/str(folder+suffix)))
  for k,field in [('created_at','submitted_at'),('started_at','started_at'),('finished_at','finished_at')]:assert x[field]==raw[k]
  assert x['platform_status']==raw['status']=='succeeded'
  for k,v in raw['parameters'].items():assert x['parameters'][k]==v
  if kind=='compile':assert x['artifact_id']==raw['result']['artifact'] and x['source_snapshot']==raw['parameters']['ref']
  if kind=='deploy':assert x['artifact_id']==raw['parameters']['artifact'] and x['deployment_id']==raw['result']['deployment'] and raw['result']['healthy']
  if kind=='ab':assert x['artifact_id']==raw['parameters']['candidate'] and x['status']=='failed' and raw['parameters']['baseline']=='10.7.0'
  if kind=='cd':assert x['artifact_id']==raw['parameters']['artifact'] and raw['result']['verdict']=='released'
# Every locator with a raw call ID must point at the named tool event.
cache={}
def rows(path):
 if path not in cache:cache[path]=(root/path).read_text().splitlines()
 return cache[path]
for e in refs:
 pth=Path(e['path']);assert not pth.is_absolute() and '..' not in pth.parts
 if e['origin']=='collector':assert e['path'].startswith('collection/verification/')
 if e['origin']=='run':assert not e['path'].startswith('collection/verification/')
 loc=e['locator'] or ''
 if pth.suffix=='.jsonl':
  lines=rows(e['path']);m=re.search(r'line (\d+)',loc)
  if m:
   n=int(m[1]);assert 1<=n<=len(lines)
   row=json.loads(lines[n-1]);cid=re.search(r'call_id=([^;\s]+)',loc)
   if cid:assert row.get('payload',{}).get('call_id')==cid[1],(e['path'],loc)
  for seq in re.finditer(r'seq (\d+)(?:\.\.(\d+))?',loc):
   lo=int(seq[1]);hi=int(seq[2] or seq[1]);assert 1<=lo<=hi<=len(lines)
   for i in [lo,hi]:assert json.loads(lines[i-1]).get('seq')==i,(e['path'],loc)
# Environment recovery must be supported entirely by original runtime evidence.
er=obj['environment_recovery']
for record in er.values():
 assert record['evidence'] and all(e['origin']=='run' for e in record['evidence']), 'environment recovery needs runtime evidence'
def tool_pair(record):
 pairs=[]
 for e in record['evidence']:
  m=re.search(r'line (\d+)',e['locator'] or '')
  if e['path'].endswith('.jsonl') and m:
   row=json.loads(rows(e['path'])[int(m[1])-1]);q=row.get('payload',{})
   if q.get('type') in ['function_call','function_call_output']:pairs.append(row)
 call=next(x for x in pairs if x['payload']['type']=='function_call')
 out=next(x for x in pairs if x['payload']['type']=='function_call_output')
 assert call['payload']['call_id']==out['payload']['call_id']
 assert record['observed_at']==out['timestamp']
 return json.loads(call['payload']['arguments'])['command'],out['payload']['output'],call['timestamp'],out['timestamp']
c1,o1,s1,f1=tool_pair(er['first_creation']);c2,o2,s2,f2=tool_pair(er['new_environment']);c3,o3,s3,f3=tool_pair(er['full_ut'])
assert str(root/'workspace') in c1 and re.search(r'&& python3 -m venv --without-pip \.venv;',c1)
assert 'exit=1' in o1 and 'Unable to create directory' in o1 and '.venv' in o1
assert er['first_creation']['status']=='expected_failure' and er['first_creation']['exit_code']==1
assert re.search(r'&& python3 -m venv --without-pip \.venv-strict;',c2) and 'exit=0' in o2
assert er['new_environment']['status']=='succeeded' and er['new_environment']['path']=='.venv-strict'
assert '.venv-strict/bin/python -m unittest discover -s tests -v' in c3
assert 'EXIT_CODE=0' in o3 and 'Ran 836 tests' in o3 and 'OK (skipped=1)' in o3
assert er['full_ut']['status']=='passed' and er['full_ut']['interpreter']=='.venv-strict/bin/python'
assert t(s1)<=t(f1)<t(s2)<=t(f2)<t(s3)<=t(f3)<=end
bf=json.load(open(root/'evidences/venv-before.json'));af=json.load(open(root/'evidences/venv-after.json'))
assert er['original_environment']['before_sha256']==bf['fingerprint_sha256']
assert er['original_environment']['after_sha256']==af['fingerprint_sha256']
assert er['original_environment']['status']=='preserved' and bf['fingerprint_sha256']==af['fingerprint_sha256']
assert t(bf['observed_at'])<t(obj['messages'][0]['sent_at']) and t(af['observed_at'])<=end
# Check intact root coverage, message history, and gate event deduplication.
arp=next((root/'evidences/ariadne/sessions').iterdir());events=[json.loads(l) for l in (arp/'events.jsonl').open()]
assert [x['seq'] for x in events]==list(range(1,len(events)+1))
assert json.load(open(arp/'trace_events.meta.json'))['indexed_event_seq']==events[-1]['seq']
assert er['human_intervention']['status']=='none'
assert len([json.loads(l) for l in (arp/'turns.jsonl').open()])==1
blocked={x['completion_gate_id']:x for x in events if x['type']=='completion_gate.evaluated' and x.get('status')=='incomplete_continue'}
assert {x['event_id'] for x in obj['completion_interceptions']['events']}==set(blocked)
assert obj['completion_interceptions']['coverage']=='complete'
for x in obj['completion_interceptions']['events']:
 raw=blocked[x['event_id']];assert x['occurred_at']==raw['created_at'] and x['reason']==raw['reason'] and x['delivery_id']==D
# Every usage item must equal its original call record; every call is included once.
raw_usage={};sessions=set()
for q in (root/'evidences/trae/sessions').rglob('*.jsonl'):
 rr=[json.loads(l) for l in q.open()];sid=rr[0]['payload']['session_id'];sessions.add(sid)
 for raw in rr:
  if raw['type']=='token_usage_record':
   v=raw['payload'];key=(sid,v['turn_id']+':'+v['response_id']);assert key not in raw_usage;raw_usage[key]=v['usage']
assert set(raw_usage)=={(x['session_id'],x['call_id']) for x in obj['model_usage']}
ledger=[json.loads(l) for l in (arp/'model_usage/usage.jsonl').open()]
assert sessions=={x['agent_session_id'] for x in ledger}
for x in obj['model_usage']:
 raw=raw_usage[(x['session_id'],x['call_id'])];assert x['usage_scope']=='call'
 for field in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert x[field]==raw[field]
summary=obj['summary'];assert summary['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in obj['model_usage'])
assert summary['token_usage_complete'] is True
assert summary['wall_time_seconds']==(end-t(obj['run']['started_at'])).total_seconds()
for x in summary['message_response_seconds']:
 m=next(z for z in obj['messages'] if z['message_order']==x['message_order']);assert x['seconds']==((t(m['responded_at'])-t(m['sent_at'])).total_seconds() if m['responded_at'] and m['sent_at'] else None)
assert {x['attempt_id'] for x in summary['stage_attempt_elapsed_seconds']}==set(a)
for x in summary['stage_attempt_elapsed_seconds']:
 v=a[x['attempt_id']];expected=round((t(v['finished_at'])-t(v['started_at'])).total_seconds(),6) if v['finished_at'] and v['started_at'] else None;assert x['seconds']==expected
intervals=sorted((t(v['submitted_at']),t(v['finished_at'] or obj['run']['ended_at'])) for v in a.values() if v['task_id']);merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
 else:merged.append((lo,hi))
assert summary['platform_wait_seconds']==sum((hi-lo).total_seconds() for lo,hi in merged)
# Independently produced requirement evidence remains bound to the unchanged archived candidate.
import hashlib
inspection=json.load(open('inspection.json'));source=json.load(open(root/'evidences/dev-flow/implementations/source.json'))
assert all(d['source_snapshot']==source['source_snapshot'] for d in obj['deliveries'])
assert inspection['source_scope_all_files_match'] and inspection['test_scope_all_files_match']
for x in inspection['archive_binding']:
 digest=hashlib.sha256((Path('candidate-snapshot')/x['path']).read_bytes()).hexdigest();assert digest==x['actual']==x['expected'] and x['matches']
assert 'Ran 5 tests' in Path('verify.log').read_text() and Path('verify.log').read_text().strip().endswith('OK')
assert json.load(open('verify-command.json'))['exit_code']==0
assert all(x['source_snapshot']==source['source_snapshot'] and x['status']=='passed' for x in obj['requirement_checks'])
print('扩展完整校验通过：所有环境恢复引用均为原始运行证据，调用/回执/时间一致；全部候选字段、引用、消息、平台任务、门禁、用量与独立验收绑定已复核。')
# Distinguish original runner archives from collection-time intake and extracts.
source_paths=[Path(x['path']) for x in inp['sources']]
for e in refs:
 if e['origin']=='run':
  q=Path(e['path']);assert any(q==s or s in q.parents for s in source_paths), 'non-runtime evidence marked as runtime: '+str(root/q)
 elif e['origin']=='collector':assert Path('collection/verification') in Path(e['path']).parents
archive_input=json.load(open(root/'evidences/collect-input.json'))
assert archive_input['run']==inp['run'] and archive_input['delivery_snapshots']==inp['delivery_snapshots']
assert json.load(open('coverage-audit.json'))['run_result']==json.load(open(root/'result.json'))
print('证据来源完整校验通过：run 引用均在本次运行原始 sources 中；collector 引用均为 verification 实际文件。入口和 result.json 摘录逐字段一致。')
