import json,pathlib,re,hashlib
from datetime import datetime,timezone
V=pathlib.Path(__file__).resolve().parent;I=json.load(open(V.parent/'collect-input.json'));R=pathlib.Path(I['run_dir']);P=pathlib.Path(I['output_file']);D=json.load(open(P));T=json.load(open(I['tool_events_file']))['records'];tm={(x['session_id'],x['turn_id'],x['call_id']):x for x in T};report=[];changes=[]
def iso(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def actual_payload(x):
 for ref in x['evidence'].get('finished_at',[]):
  p=R/ref['path'];z=json.loads(p.read_text().splitlines()[ref['line']-1]);q=z.get('payload',{});it=q.get('item',{})
  if q.get('type')=='item_completed' and it.get('type')=='CommandExecution' and it.get('id')==x['call_id'] and q.get('thread_id')==x['session_id'] and q.get('turn_id')==x['turn_id']:return q,ref
 raise ValueError('no original CommandExecution for '+x['call_id'])
# Commands with compilation and separate test actions are mixed. Formatting/vet and coverage reporting
# belong to the direct JP unit-test verification command when no build or functional test is present.
for a in D['stage_attempts']:
 if a['task_id']:continue
 ref=a['parameters'].get('tool_event_ref')
 if not ref or ref['scope']=='action_sequence':continue
 x=tm[(ref['session_id'],ref['turn_id'],ref['call_id'])];c=x['command'];build=bool(re.search(r'\bgo build\b|\bmake build\b',c));unit=bool(re.search(r'\bgo test\b',c));functional=bool(re.search(r'\bmake test\b|test/vendor/bats/[^\s]+\s+test/',c));manual=bool(re.search(r'/(?:tmp/jp|jp)(?:\s|$)',c) and not functional)
 kinds=[k for k,v in [('build',build),('unit_test',unit),('functional_test',functional),('manual_function_checks',manual)] if v]
 mixed=len(kinds)>1
 expected='command_container' if mixed else 'stage_command';rec={'attempt_id':a['attempt_id'],'stage':a['stage'],'call_id':x['call_id'],'command':c,'business_actions':kinds,'previous_scope':ref['scope'],'expected_scope':expected,'index_scope_hint':x['scope_hint']}
 if ref['scope']!=expected:
  q,orig=actual_payload(x);old={k:a[k] for k in ['started_at','finished_at','result_observed_at']};ref['scope']=expected
  if expected=='stage_command':
   a['started_at']=iso(q['started_at_ms']);a['finished_at']=iso(q['completed_at_ms']);a['parameters'].pop('command_interval',None)
   if a['stage']=='ci.unit_test':a['reason']='直接 JP 单测验证命令包含 gofmt 检查、go vet、go test ./... 与覆盖率报告，无独立编译或功能测试动作；go test 真实通过，JP 包整体语句覆盖率 81.1%。started_at/finished_at 来自原始 CommandExecution payload 毫秒时间，表示整条单测验证动作的执行边界。'
   elif a['stage']=='local.build':a['reason']='直接本地构建验证命令，go vet 和 echo 属于该动作的附带检查/报告；没有单测或功能测试动作。原始 CommandExecution 起止可确定，但管道与 echo 的退出码不能单独证明 go build 成功，业务状态仍为 unknown。'
  else:
   a['parameters']['command_interval']={k:x[k] for k in ['started_at','finished_at']};a['started_at']=None;a['finished_at']=None
  rec['original_command_execution']={'path':orig['path'],'line':orig['line'],'started_at_ms':q.get('started_at_ms'),'completed_at_ms':q.get('completed_at_ms')};rec['previous_times']=old;rec['new_times']={k:a[k] for k in old};changes.append(rec)
 rec['final_scope']=a['parameters']['tool_event_ref']['scope'];report.append(rec)
# Validate the fixed unit-test call specifically against all three original raw events.
a=next(x for x in D['stage_attempts'] if x['attempt_id']=='unit-call_wxxjkcog426yfgjjtxc201s9');ref=a['parameters']['tool_event_ref'];x=tm[(ref['session_id'],ref['turn_id'],ref['call_id'])];q,orig=actual_payload(x);assert ref['scope']=='stage_command';assert a['started_at']==iso(q['started_at_ms']);assert a['finished_at']==iso(q['completed_at_ms']);assert a['submitted_at']==x['submitted_at'];assert a['result_observed_at']==x['result_observed_at'];assert q['item']['exit_code']==0 and 'coverage: 81.1%' in q['item']['stdout']
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b and dt(b)>=dt(a) else None
D['summary']['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in D['stage_attempts']]
D['limitations'].append('第2次自动修正：回查全部本地阶段命令的业务动作。call_wxxjkcog426yfgjjtxc201s9 的 gofmt/go vet/go test/coverage 是直接单测验证，不含编译或功能测试，改为 stage_command 并采用 L467 CommandExecution 的 11:56:23.431Z→11:56:25.078Z；同时将仅含 go build/go vet/echo 的辅助 local.build 调用修正为直接构建验证，业务成功仍保留 unknown。真正包含编译+单测或功能测试的命令继续保留 command_container 和子动作精确时间 null。')
P.write_text(json.dumps(D,ensure_ascii=False,indent=2,allow_nan=False)+'\n');(V/'scope-repair-audit.json').write_text(json.dumps({'repair_attempt':2,'checked_local_command_count':len(report),'changes':changes,'all_local_commands':report},ensure_ascii=False,indent=2)+'\n')
# Keep the generation script aligned with the audited command scopes, without rerunning collection.
b=V/'build_collection.py';s=b.read_text().replace('mixed=i in [135,137,165,255,303]','mixed=i in [135,137,165,303]').replace('mixed=i!=113','mixed=i not in [108,113]');b.write_text(s)
print(json.dumps({'checked_local_commands':len(report),'changes':[{'attempt_id':x['attempt_id'],'scope':x['final_scope'],'started_at':x['new_times']['started_at'],'finished_at':x['new_times']['finished_at']} for x in changes]},ensure_ascii=False))
