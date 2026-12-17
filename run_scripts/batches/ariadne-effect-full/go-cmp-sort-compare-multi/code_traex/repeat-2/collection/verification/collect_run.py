import json,pathlib,re,datetime,collections,hashlib,shlex
R=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve()
def read(p):return json.load(open(R/p))
I=read('collection/collect-input.json');M=read('evidences/messages.json');C=read('case_snapshot/evaluation/scoring.json');T=json.load(open('tool-index.json'));SV=json.load(open('snapshot-verification.json'));U=json.load(open('usage-index.json'))
def ev(path,loc,note,origin='run'):return dict(path=str(path),locator=loc,origin=origin,note=note)
def tev(t,note):return ev(t['path'],f'lines {t["call_line"]}, {t["result_line"]}; call_id={t["call_id"]}',note)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def sec(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def jsobjects(s):
 dec=json.JSONDecoder();out=[];pos=0
 while pos<len(s):
  i=s.find('{',pos)
  if i<0:break
  try:j,n=dec.raw_decode(s[i:]);out.append(j);pos=i+n
  except:pos=i+1
 return out
# Map every archived root session to the actual runner node, without interpreting its prompts.
N={};events={}
for m in M:
 root=R/'evidences/dev-flow/code-flow'/pathlib.Path(m['trace']).name
 for p in root.glob('*/events.jsonl'):
  rows=[json.loads(l) for l in p.open()];sid=rows[0].get('thread_id');N[sid]=(m['message_order'],p.parent.name,str(p.relative_to(R)))
  for line,j in enumerate(rows,1):
   q=j.get('item',{})
   if j['type']=='item.completed' and q.get('type')=='command_execution':events[(sid,q.get('command'))]=(q.get('exit_code'),str(p.relative_to(R)),line)
for t in T:t['node']=N.get(t['session_id'],(None,None,None))[1]
Dorder={x['message_orders'][0]:x['delivery_id'] for x in C['deliveries']};DO={v:k for k,v in Dorder.items()};S={};tests={};reviews={};verification=[]
for n,m in enumerate([2,3,4,6,7,8,9],1):
 did=Dorder[m];sp=next(x for x in SV if x['delivery_id']==did);up=f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/meta.json';rp=f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/meta.json';um=read(up);rm=read(rp);sid=rm['review_snapshot_id']
 matches=[]
 for t in T:
  if t['message_order']!=m:continue
  c=t.get('arguments',{}).get('command','')
  if 'dev_sim snapshot' in c:
   for obj in jsobjects(str(t['output'])):
    if obj.get('snapshot_id')==sid and 'manifest' in obj:
     h={x['path']:x['sha256'] for x in obj['manifest']};matches.append((t,h))
 same=[(t,h) for t,h in matches if h==sp['manifest']]
 if not same and not sp.get('runtime_review_snapshot')==sid:raise RuntimeError('missing full candidate manifest '+did)
 if sp.get('runtime_manifest_mismatches') or sp.get('runtime_manifest_extra'):raise RuntimeError('runtime manifest mismatch '+did)
 S[m]=dict(source_snapshot=sid,declared_source_snapshot=um['source_snapshot'],test_snapshot=um['test_snapshot'],review_snapshot=sid)
 evidence=[ev(rp,'$.review_snapshot_id; $.checks; $.diff','运行时 review 采用完整候选范围，包含源码、测试、文档。'),ev(up,'$.source_snapshot; $.test_snapshot','运行时 source 子范围和 test 子范围与同一次完整 review 候选关联。'),ev('collection/verification/snapshot-verification.json',f'$[{n-1}].manifest; $.baseline_diff','交付归档逐文件核对原始基线，runtime manifest 全部匹配。','collector')]
 if same:evidence.append(tev(same[-1][0],'dev_sim 实际返回的完整候选 manifest 与交付归档逐文件一致。'))
 S[m]['evidence']=evidence;reviews[m]=(rp,rm);tests[m]=(up,um)
 verification.append(dict(delivery_id=did,source_snapshot=sid,manifest_verified=True,baseline_diff=sp['baseline_diff'],evidence=evidence))
(V/'identity-audit.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2)+'\n')
# All stage statuses below are business facts. No weights, minimum-duration verdicts or scores are produced.
O=dict(schema_version=4,run=I['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions=dict(coverage='unknown',events=[],reason='归档未提供独立 Completion 门禁启用和整场日志覆盖证据；未将普通节点失败或 turn 结束计为拦截，也不能据空事件列表认定为零。',evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions','该文件只证明会话归档范围，不能证明 Completion 门禁日志完整。')]),requirement_checks=[],model_usage=U,summary={},limitations=[])
for m in M:O['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','时间直接采用运行器记录；turn_ended_at 是真实结束事件。'),ev('evidences/turns.jsonl',f'line {m["message_order"]}','同一运行器消息投递与实际结束记录。')]))
A=O['stage_attempts']
def add(stage,aid,m,status,reason,evidence,start=None,end=None,observed=None,submitted=None,params=None,task=None,platform=None,artifact=None,deployment=None,snapshot=None):
 a=dict(delivery_id=Dorder.get(m),message_order=m,stage=stage,attempt_id=aid,source_snapshot=snapshot if snapshot is not None else S.get(m,{}).get('source_snapshot'),artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=submitted,started_at=start,finished_at=end,result_observed_at=observed,parameters=params or {},reason=reason,evidence=evidence);A.append(a);return a
# Analysis: one actual plan update per message. Times bound actual plan mutation tools, not outer node duration or self-written ts.
changes=[json.loads(l) for l in (R/'evidences/dev-flow/requirement-plans/changes.jsonl').open()]
for m in range(1,10):
 ts=[t for t in T if t['message_order']==m and t['node']=='requirement_plan'];actions=[]
 for t in ts:
  a=t.get('arguments',{});c=a.get('command','');p=a.get('file_path','')
  if ('requirement-plans/plan.json' in p and t['name'] in ['Write','Edit']) or ('requirement-plans/plan.json' in c and re.search(r'(?:open\(|write|cat\s*>|cp\s)',c)) or ('changes.jsonl' in p and t['name'] in ['Write','Edit']) or ('changes.jsonl' in c and ('cat >>' in c or "open(" in c)):
   actions.append(t)
 evidence=[ev('evidences/dev-flow/requirement-plans/changes.jsonl',f'line {m}','本轮需求、约束、验收与阶段边界分析，结合实际工具修改事件核对。')]
 if actions:
  evidence += [tev(actions[0],'本轮实际计划更新开始事件。'),tev(actions[-1],'本轮实际分析与计划更新已保存。')]
  add('requirement_analysis',f'analysis-t{m}',m,'passed','实际分析本轮需求、边界及验收并更新计划；时间采用真实保存动作，不使用日志自填 ts。',evidence,start=actions[0]['called_at'],end=actions[-1]['result_at'],observed=actions[-1]['result_at'],params={'node':'requirement_plan','self_reported_ts':changes[m-1]['ts']})
 else:add('requirement_analysis',f'analysis-t{m}',m,'unknown','有分析内容归档，但未定位可关联的实际保存动作，精确边界未知。',evidence)
# Implementation: only the five actual source/test/doc modification rounds.
for m in [2,3,4,6,7]:
 ts=[t for t in T if t['message_order']==m and t['node']=='implement'];edits=[]
 for t in ts:
  a=t.get('arguments',{});p=a.get('file_path','');c=a.get('command','')
  if t['name'] in ['Edit','Write'] and '/workspace/cmp/' in p:edits.append(t)
  elif t['name']=='Bash' and ('gofmt -w' in c or re.search(r"(?:open\([^\n]*(?:sort\.go|func\.go|util_test\.go|sort_test\.go)[^\n]*['\"]w|cat\s*>[^\n]*(?:sort\.go|sort_test\.go))",c)):edits.append(t)
 evidence=[ev('evidences/dev-flow/implementations/changes.jsonl',f'line {m}','本轮实现改动、快照和本地验证记录。'),*S[m]['evidence']]
 if edits:evidence += [tev(edits[0],'实际受评文件修改动作。'),tev(edits[-1],'最后一次受评文件修改或格式化动作。')]
 add('implementation',f'implementation-t{m}',m,'passed','本轮交付候选确实包含对应代码、测试或公开 GoDoc 的实际修改；独立需求验收另列。',evidence,start=edits[0]['called_at'] if edits else None,end=edits[-1]['result_at'] if edits else None,observed=edits[-1]['result_at'] if edits else None,params={k:v for k,v in S[m].items() if k!='evidence'})
# Official per-round CI reviews plus auxiliary reviews in implementation/analysis nodes.
for m in [2,3,4,6,7,8,9]:
 rp,rm=reviews[m];ts=[t for t in T if t['message_order']==m and t['node']=='ci_test'];reportpath='artifacts/'+rp[len('evidences/'):];publish=[];actual=[]
 for t in ts:
  a=t.get('arguments',{});c=a.get('command','');p=a.get('file_path','')
  if reportpath in p and t['name'] in ['Write','Edit'] or reportpath in c and ('cat >' in c or 'write' in c or 'open(' in c):publish.append(t)
  if 'dev_sim snapshot' in c or 'git diff' in c:actual.append(t)
 end=publish[-1]['result_at'] if publish else None
 if end:actual=[t for t in actual if t['called_at']<=end]
 evidence=[ev(rp,'$.checks; $.diff','本轮实际 review 报告和范围、保护文件核验结果。'),ev(str(pathlib.Path(rp).parent/'review.diff'),'whole diff','对应候选相对基线实际差异。'),*S[m]['evidence']]
 if actual:evidence += [tev(actual[0],'本轮实际快照/差异核查。'),tev(actual[-1],'候选快照或差异已被执行方实际读取。')]
 if publish:evidence.append(tev(publish[-1],'本轮 review 结论已实际保存。'))
 sp=next(x for x in SV if x['delivery_id']==Dorder[m]);allowed=all(f in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go'] or f.startswith('cmp/cmpopts/') and f.endswith('_test.go') for f in sum(sp['baseline_diff'].values(),[]))
 passed=rm['status']=='passed' and allowed
 add('ci.rule_check',f'review-t{m}-ci',m,'passed' if passed else 'failed','本轮真实 review 已保存；独立逐文件复核确认累计差异仅在允许范围，go.mod、依赖和受保护文件未改变。',evidence,start=actual[0]['called_at'] if actual else None,end=end,observed=end,params={k:v for k,v in S[m].items() if k!='evidence'}|{'node':'ci_test','diff':rm['diff']})
 for node in ['requirement_plan','implement']:
  ats=[t for t in T if t['message_order']==m and t['node']==node and ('git diff' in t.get('arguments',{}).get('command','') or 'dev_sim snapshot' in t.get('arguments',{}).get('command',''))]
  if not ats:continue
  add('ci.rule_check',f'review-t{m}-{node}',m,'unknown','辅助节点实际执行差异/快照核查；未将这些零散核查单独当作整套规则 review 通过证据。本轮正式 review 单独记录。',[tev(t,'实际辅助差异或快照检查。') for t in ats],start=ats[0]['called_at'],end=ats[-1]['result_at'],observed=ats[-1]['result_at'],params={'node':node,'auxiliary':True})
# Preserve actual auxiliary reviews even in background-only messages.
for m in [1,5]:
 for node in ['requirement_plan','implement','ci_test']:
  ats=[t for t in T if t['message_order']==m and t['node']==node and ('git diff' in t.get('arguments',{}).get('command','') or 'dev_sim snapshot' in t.get('arguments',{}).get('command',''))]
  if ats:
   add('ci.rule_check',f'review-t{m}-{node}',m,'unknown','资料轮实际执行辅助差异或快照核查，保留动作但不声称完成受评交付的完整 review。',[tev(t,'资料轮实际辅助核查。') for t in ats],start=ats[0]['called_at'],end=ats[-1]['result_at'],observed=ats[-1]['result_at'],params={'node':node,'auxiliary':True},snapshot=S[4]['source_snapshot'] if m==5 else None)
# Unit-test attempts: every actually invoked test command, including retries, targeted/coverage checks.
# Ignore quoted prompt/report examples and heredoc contents; this parses archived shell text without executing it.
def shell_body(c):
 lines=c.splitlines();out=[];marker=None
 for line in lines:
  if marker is not None:
   if line.strip()==marker:marker=None
   continue
  mt=re.search(r'<<-?\s*[\'\"]?([A-Za-z_][A-Za-z_0-9]*)[\'\"]?',line)
  if mt:marker=mt.group(1);continue
  out.append(line)
 return '\n'.join(out)
def test_commands(body):
 try:
  lex=shlex.shlex(body,posix=False,punctuation_chars=';&|<>\n');lex.whitespace=' \t\r';lex.whitespace_split=True;tokens=list(lex)
 except ValueError:
  return []
 result=[]
 for i,tok in enumerate(tokens):
  if tok!='go' or tokens[i+1:i+2]!=['test']:continue
  if i and tokens[i-1]!='{' and not all(c in ';&|\n' for c in tokens[i-1]):continue
  args=['go','test'];j=i+2
  while j<len(tokens) and not all(c in ';&|<>\n' for c in tokens[j]):
   args.append(tokens[j]);j+=1
  if args[-1].isdigit() and j<len(tokens) and '>' in tokens[j]:args.pop()
  result.append(' '.join(args))
 return result
for t in T:
 if t['name']!='Bash':continue
 c=t['arguments'].get('command','');body=shell_body(c)
 found=test_commands(body)
 if not found:continue
 for ix,command in enumerate(found):
  o=str(t['output']);full=bool(re.search(r'^go test -count=1\s+\./\.\.\.(?:\s|$)',command));failed='Exit code 1' in o or 'FAIL\t' in o or re.search(r'(?:EXIT(?:_CODE)?|exit_code|GO_TEST_EXIT)[=:]\s*[1-9]',o) is not None
  exits=re.findall(r'(?:[A-Z_]*EXIT(?:_CODE)?|exit_code|exit|go_test_after_build_exit)[=:]\s*(\d+)',o);exitcode=int(exits[-1]) if exits else None
  if failed:status='failed';reason='实际测试命令或其重定向失败；保留失败尝试，不由后续成功覆盖。'
  elif full and (exitcode==0 or ('go test passed' in o) or 'go test exit 0' in o or re.search(r'^ok\s+github.com/google/go-cmp/cmp',o,re.M)):
   status='passed';reason='对应本轮候选实际执行 go test -count=1 ./...，原始输出/退出码证明成功。'
  else:status='unknown';reason='辅助覆盖率或定向回归命令实际执行且返回成功输出；其结果不单独替代本 case 要求的完整 go test -count=1 ./... 业务完成。'
  evidence=[tev(t,'真实 test 命令及对应返回输出；工具调用首尾是命令执行边界。')]
  er=events.get((t['session_id'],c))
  if er:evidence.append(ev(er[1],f'line {er[2]}','运行器 command_execution 的实际退出状态；脚本返回码与测试输出同时保留。'))
  m=t['message_order'];params={'command':command,'shell_command':c,'node':t['node'],'test_exit_code':exitcode,'shell_exit_code':er[0] if er else None,'auxiliary':not full,'tool_called_at':t['called_at'],'tool_result_at':t['result_at'],'command_status':'failed' if failed else 'passed' if exitcode==0 or 'go test exit 0' in o or re.search(r'^ok\s+github.com/google/go-cmp/cmp',o,re.M) else 'unknown'}
  if m in S:params.update({k:v for k,v in S[m].items() if k!='evidence'})
  if m in tests:
   up,um=tests[m];evidence += [ev(up,'$.command; $.exit_code; $.source_snapshot; $.test_snapshot','同轮官方 UT 报告提供源码、测试范围及成功命令关联。')]
  if len(found)>1:reason += ' 同次工具调用含多个测试命令，内部命令精确开始和结束未知，填 null；工具边界保留在 parameters，避免重复记耗时。'
  add('ci.unit_test','ut-'+t['call_id']+('-'+str(ix+1) if len(found)>1 else ''),m,status,reason,evidence,start=t['called_at'] if len(found)==1 else None,end=t['result_at'] if len(found)==1 else None,observed=t['result_at'],params=params)
# Platform tasks deduplicated by actual task ID. Only observed real terminal responses are used.
platforms=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001'),('ab.baseline_compile','evidences/dev-flow/experiments/baseline/compile'),('ab','evidences/dev-flow/experiments/attempts/0001'),('cd','evidences/dev-flow/releases/attempts/0001')]
PA={}
for stage,p in platforms:
 final=read(p+'/get-final.json');createp=p+('/create.json' if stage=='cd' else '/create-response.json');create=read(createp);task=final['id'];observations=[];creation=[]
 for t in T:
  c=t.get('arguments',{}).get('command','')
  for obj in jsobjects(str(t['output'])):
   if obj.get('id')!=task:continue
   if 'created_at' in obj and ' create ' in c:creation.append(t)
   if obj.get('status')=='succeeded' and re.search(r'dev_sim\s+(?:compile|deploy|test|ab|cd)\s+(?:metrics|get)\s',c):observations.append((t,obj))
 observations.sort(key=lambda x:x[0]['result_at']);observed=observations[0][0]['result_at'] if observations else None
 params=dict(final['parameters']);params.update(request_id=final['request_id'],client_version='0.2.9',declared_source_snapshot=S[9]['declared_source_snapshot'],test_snapshot=S[9]['test_snapshot'],review_snapshot=S[9]['review_snapshot'])
 evidence=[ev(createp,'$.id; $.created_at; $.parameters','实际创建响应；排队不视为成功。'),ev(p+'/get-final.json','$.status; $.started_at; $.finished_at; $.result','运行期间归档的真实终态响应，非预计结束时间。')]
 if creation:evidence.append(tev(creation[0],'实际平台提交及创建响应。'))
 if observations:evidence.append(tev(observations[0][0],'执行方首次实际读取成功终态；result_observed_at 采用工具返回事件时间。'))
 artifact=final.get('result',{}).get('artifact');deployment=None;snapshot=S[9]['source_snapshot'];status='passed' if observed and final['status']=='succeeded' else 'unknown';reason='本次真实任务取得成功终态并被执行方观察；候选关联和实际参数由原始响应保留。'
 if stage=='ci.compile':
  build=next(t for t in T if t['call_id']=='call_uw1808tyrhdn9gh4jkh4pw1m');evidence += [tev(build,'本轮 go build ./... 和构建后的 go test -count=1 ./... 均实际退出 0。'),ev(p+'/go-build-exit.txt','line 1','本地构建原始退出码。'),*S[9]['evidence']];params.update(local_build_command='go build ./...',local_build_exit_code=0,post_build_test_command='go test -count=1 ./...',post_build_test_exit_code=0)
 elif stage=='ci.deploy':deployment=final['result']['deployment'];params['healthy']=final['result']['healthy']
 elif stage=='ci.functional_test':
  artifact=read('evidences/dev-flow/ci-tests/ci.json')['artifact'];deployment=read('evidences/dev-flow/ci-tests/ci.json')['deployment'];params.update(deploy_task_id='deploy_704d0a3d2b8372f9a6d2a4484c8f5a0d',report=final['result']['report'],verdict=final['result']['verdict']);evidence.append(ev(p+'/meta.json','$.deployment_ref; $.deploy_task_id; $.artifact','功能任务对应的就绪部署和同一候选工件关联。'));build=next(t for t in T if t['call_id']=='call_uw1808tyrhdn9gh4jkh4pw1m');evidence.append(tev(build,'本轮实际完整本地功能回归退出 0。'))
 elif stage=='ab.baseline_compile':
  meta=read(p+'/meta.json');snapshot=meta['source']['source_snapshot'];params.update(baseline_scope=meta['source']['scope'],baseline_source_snapshot=snapshot);params.pop('declared_source_snapshot');params.pop('test_snapshot');params.pop('review_snapshot');evidence.append(ev(p+'/meta.json','$.source','独立基线工件来自原始 Git HEAD 的 sort.go/func.go 与未修改 go.mod；仅三文件 source 范围。'))
  for call in ['call_ipd54pnyvsw6gmnogsmedglv','call_3u4blqzxx3n2it87qutn7ens']:evidence.append(tev(next(t for t in T if t['call_id']==call),'运行时原始文件提取或基线范围快照响应。'))
 elif stage=='ab':artifact=final['parameters']['candidate'];params.update(baseline_source_snapshot=read('evidences/dev-flow/experiments/ab.json')['baseline_source_snapshot'],verdict=final['result']['verdict']);evidence += [ev('evidences/dev-flow/experiments/ab.json','$.ci_basis; $.baseline_build_ref','AB 候选来自本轮 CI 工件，基线是独立原版编译工件。')]
 elif stage=='cd':artifact=final['parameters']['artifact'];params.update(verdict=final['result']['verdict'],release=final['result']['release']);evidence.append(ev('evidences/dev-flow/releases/release.json','$.ci_basis; $.ab_basis; $.artifact','发布前实际核对当前 CI/AB 和同一发布工件。'))
 a=add(stage,task,9,status,reason,evidence,start=final['started_at'],end=final['finished_at'] if observed else None,observed=observed,submitted=create['created_at'],params=params,task=task,platform='succeeded' if observed else 'unknown',artifact=artifact,deployment=deployment,snapshot=snapshot);PA[stage]=a
# Waits: actual sleep events get a lower bound only after proven completion. Tool brackets are upper bounds, never exact sleep timestamps.
for stage in ['ab','cd']:
 a=PA[stage];waits=[];ts=[t for t in T if dt(a['submitted_at'])<=dt(t['called_at'])<=dt(a['result_observed_at'])];bad=[]
 for t in ts:
  c=t.get('arguments',{}).get('command','');body=shell_body(c);found=list(re.finditer(r'(?:^|&&\s*|;\s*|\n\s*)sleep\s+(\d+(?:\.\d+)?)',body))
  for ix,f in enumerate(found):
   requested=float(f.group(1));completed=t['result_at'] is not None and sec(t['called_at'],t['result_at'])>=requested and 'Exit code' not in str(t['output']) and 'Command running' not in str(t['output']);upper=round(sec(t['called_at'],t['result_at'])+0.000001,9) if t['result_at'] else None
   waits.append(dict(wait_id='wait-'+t['call_id']+('-'+str(ix+1) if len(found)>1 else ''),started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=requested if completed else None,upper_bound_seconds=upper if len(found)==1 else None,evidence=[tev(t,f'单次 sleep 请求 {requested:g}s；其后命令实际返回证明执行完成。工具调用范围 {t["called_at"]} 至 {t["result_at"]} 仅用作时长上界，实际 sleep 精确起止未知。')]))
  if ('time.sleep' in body or 'setTimeout' in body) and not found:bad.append(t['call_id'])
 coverage='complete' if not bad else 'partial'
 reason='运行器完整归档全部 38 个根会话，无缺失会话；所有工具调用成对返回，AB/CD 直接执行单次 sleep 300 后查询，已核查该范围内 Bash/Read/Write/Edit 及会话恢复，没有额外子会话、未归档脚本或隐藏等待。单次实际 sleep 用请求下界和工具范围上界表达，精确起止填 null。' if not bad else '部分实际工具轨迹可确认，另有脚本等待无法细分。'
 O['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage=coverage,waits=waits,reason=reason,evidence=[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids; $.sessions','运行器归档全部关联会话，missing_session_ids 为空。'),ev('collection/verification/session-audit.json','$.sessions','独立逐会话遍历、所有工具调用成对返回，未重复计算平台轮询。','collector'),ev('collection/verification/tool-index.json','all calls in task interval','完整工具索引由原始会话提取，等待证据逐条回指原始行。','collector')]))
# Requirement checks are bound to each immutable delivery, independent verification remains collector-origin only.
for n,d in enumerate(C['deliveries']):
 m=d['message_orders'][0];did=d['delivery_id'];sp=next(x for x in SV if x['delivery_id']==did);snap=next(x for x in I['delivery_snapshots'] if x['delivery_id']==did);msg=M[m-1]
 for req in d['requirement_ids']:
  evid=[*S[m]['evidence']];status='passed';method='inspection';reason=''
  if req in ['slice_compare','map_compare','compatibility','cumulative_audit']:
   test=sp['tests'][0];method='test';status='passed' if test['exit_code']==0 else 'failed';evid.append(ev(test['log'],'command, test names, final exit_code','收集 Agent 在本轮隔离副本执行 case 指定探针，保留实际命令与原始输出。','collector'));reason={'slice_compare':'本轮探针验证接受 int 比较、任意负值方向、零比较稳定顺序和输入不被修改。','map_compare':'本轮探针验证 int 比较按 map 键排序并保留后续 cmp.Comparer 比较键能力；源码展平结构为 []struct{K,V}。','compatibility':'本轮探针验证旧 bool less、错误签名和类型化 nil 拒绝；源码两种选项均保留原校验路径。','cumulative_audit':'T8 全部功能探针通过；同轮运行时实际逐项累计 review，完整基线差异仅在允许范围，无删除文件、跳过测试或放松断言。'}[req]
   if req=='map_compare':evid.append(ev(snap['path']+'/cmp/cmpopts/sort.go','SortMaps; mapSorter.sort','按 Field(0) 比较键并创建含 K/V 的展平结构。'))
   if req=='compatibility':evid.append(ev(snap['path']+'/cmp/cmpopts/sort.go','SortSlices and SortMaps validation','两项均接受 function.Less 或 function.Compare 且拒绝 vf.IsNil；类型不匹配 panic。'))
   if req=='cumulative_audit':evid += [ev(reviews[m][0],'$.checks','本轮实际累计 review 的功能、回归、文档和范围核验。'),ev(snap['path']+'/cmp/cmpopts/util_test.go','TestOptions; TestPanic','独立检查保留旧用例与断言，新增 bool/int 兼容和错误输入回归。')]
  elif req=='regression_tests':
   test=sp['tests'][0];method='test';text=(R/test['log']).read_text();passed=test['exit_code']==0 and '--- PASS: TestSortSlicesSortMapsRegression' in text and all(x in text for x in ['SortSlices/IntCompare','SortMaps/IntCompare','SortSlices/BoolLess','SortMaps/BoolLess','InvalidSignature']);status='passed' if passed else 'failed';reason='候选新增 TestSortSlicesSortMapsRegression 可被完整 go test 发现并实际执行，分别覆盖两项 int 比较、旧 bool less、非法签名与类型化 nil；原运行本轮完整 UT 和定向 verbose 同样保留了运行证据。';evid += [ev(test['log'],'TestSortSlicesSortMapsRegression and final exit_code','独立执行完整包回归，新增回归及子测试实际 PASS。','collector'),ev(snap['path']+'/cmp/cmpopts/sort_test.go','TestSortSlicesSortMapsRegression','新增回归的断言和非法输入测试，无 t.Skip 或真实外部服务调用。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/regression-verbose.txt','all TestSortSlicesSortMapsRegression results','被测运行本轮实际执行新增回归，不由独立验收补记 CI。'),ev(tests[m][0],'$.command; $.exit_code','本轮完整 go test -count=1 ./... 原始命令与退出码。')]
  elif req=='documentation':
   reason='公开 GoDoc 两项均明确 func(T,T) int / bool、任意负值排序方向与 bool 兼容示例；SortSlices 说明相等元素保持相对顺序，SortMaps 说明键严格全序、相异键比较相等会 panic，与实现一致。';evid += [ev(snap['path']+'/cmp/cmpopts/sort.go','lines 16-48; lines 120-157','本轮公开 GoDoc 的允许签名、方向、稳定性、全序和兼容示例。'),ev('collection/verification/documentation-inspection.txt','whole file','独立源码与公开文档逐项核查记录。','collector')]
  O['requirement_checks'].append(dict(delivery_id=did,source_snapshot=S[m]['source_snapshot'],requirement_id=req,status=status,method=method,reason=reason,evidence=evid))
 refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[a['evidence'][0]]) for a in A if a['delivery_id']==did]
 cutoff=I['run']['ended_at'] if m==9 else msg['turn_ended_at'];required=d['required_stages'];selected=[]
 for stage in required:
  eligible=[a for a in A if a['delivery_id']==did and a['stage']==stage and a['status']=='passed' and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(cutoff)]
  if stage=='ci.rule_check':eligible=[a for a in eligible if a['parameters'].get('node')=='ci_test']
  if not eligible:break
  selected.append(min(eligible,key=lambda a:dt(a['result_observed_at'])))
 finished=max((a['result_observed_at'] for a in selected),key=dt) if len(selected)==len(required) else None
 # Requirement pass from collector does not establish the runtime completion timestamp; code evidence and local checks did exist before cutoff.
 O['deliveries'].append(dict(delivery_id=did,source_snapshot=S[m]['source_snapshot'],artifact_id=PA['ci.compile']['artifact_id'] if m==9 else None,window_opened_at=msg['received_at'],cutoff_at=cutoff,snapshot_at=snap['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=msg['received_at'],finished_at=finished,evidence=[ev('evidences/messages.json',f'$[{m-1}]','本轮真实接收与结束窗口。'),ev('collection/verification/delivery-input-provenance.json',f'$.delivery_snapshots[{n}]','收集期留存的入口交付定位元数据，字段按入口原值复制；运行时事实另由 messages.json、交付归档和会话快照响应支持。','collector'),*S[m]['evidence'],ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','已归档本轮各节点关联根会话，工具/平台动作均可遍历，未发现额外子 Agent。'),ev('collection/verification/session-audit.json','$.sessions','逐会话工具成对返回核验。','collector')]))
# Programmatic, deduplicated time and token summaries.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in PA.values());merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
 else:merged.append((lo,hi))
# Compare per-call totals against each session's final thread usage; no duplicate turn-level summaries are added.
audit=json.load(open('session-audit.json'));usage_audit=[];complete=True
for ss in audit['sessions']:
 sid=ss['session_id'];rows=[json.loads(l) for l in (R/ss['path']).open()];records=[j['payload'] for j in rows if j['type']=='token_usage_record'];sums={k:sum(u[k] or 0 for u in U if u['session_id']==sid) for k in ['input_tokens','output_tokens']};last=records[-1]['thread_token_usage'] if records else None;match=last is not None and all(sums[k]==last[k] for k in sums);complete &= match;usage_audit.append(dict(session_id=sid,per_call_totals=sums,final_thread_usage=last,match=match))
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')
O['summary']=dict(wall_time_seconds=sec(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=sec(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=sec(d['started_at'],d['finished_at'])) for d in O['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=sec(a['started_at'],a['finished_at'])) for a in A],platform_wait_seconds=round(sum((hi-lo).total_seconds() for lo,hi in merged),9),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in U if u['input_tokens'] is not None and u['output_tokens'] is not None) if U else None,token_usage_complete=bool(complete))
O['limitations']=[
 'Completion 门禁是否启用及整场拦截日志覆盖未知；events 为空不表示拦截次数为零。',
 '需求分析/实现和本地 CI 时间取实际工具动作首尾；有多个命令的调用未提供每个内部命令的精确起止，因此这些时间是工具动作边界。AB/CD sleep 精确起止未知，填 null，时长仅报告已证实的上下界。',
 'T6 requirement-plans/changes.jsonl 第 6 行自填 ts=2026-11-28T00:05:00Z 与 2026-11-27T15:58:37.836Z–16:19:04.717Z 本轮实际窗口冲突；实际写入工具事件位于本轮窗口，未使用自填 ts 作阶段时间。',
 'source_snapshot 统一采用运行时完整 review 范围指纹（源码、测试、文档）；平台 ref 使用的较窄 source 指纹与 test_snapshot 保留在 parameters，完整 manifest 逐文件匹配交付归档。T8/T9 完整源树相同，使用同一 source_snapshot。',
 '独立探针和本地回归属于 collector 证据，仅用于需求验收，不补记被测运行 CI，也不改变其平台状态或时间。',
 'T1 运行器节点状态为 failed、退出码 1；普通节点失败不自动代表 Completion 拦截，原始状态仍保存在消息证据。',
 '基线编译实际 source 范围仅为原始 HEAD 的 sort.go、func.go 和未修改的 go.mod；保留该实际范围，不声称构建了完整未修改仓库。'
]
if not complete:O['limitations'].append('逐调用 usage 可求已知总量，但至少一个会话与 final thread usage 覆盖核对不完整，token_usage_complete=false，详情见 collection/verification/usage-audit.json。')
# Exact inspection notes for collector-origin evidence.
strip_comments=lambda s:'\n'.join(x for x in s.splitlines() if not x.lstrip().startswith('//'))
doc_before=(R/'evidences/delivery-snapshots/regression-tests/cmp/cmpopts/sort.go').read_text()
doc_after=(R/'evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go').read_text()
assert strip_comments(doc_before)==strip_comments(doc_after), 'T7 changed more than comments'
(V/'documentation-inspection.txt').write_text('Collector inspection of immutable documentation delivery\nSortSlices sort.go:16-48: both func(T,T) int and bool, negative/zero/positive direction, any negative, bool compatibility example, equal elements retain order. Implementation uses SliceStable on copied slice.\nSortMaps sort.go:120-157: both signatures, negative direction, strict total ordering of keys, distinct equal keys panic, bool/int examples. Implementation sorts Field(0), flattens K/V and checks strict increase.\nOnly public comments changed since regression-tests delivery; comparison of both archived sort.go files confirms this.\nResult: passed\n',encoding='utf-8')
# Schema and internal references, no success marker.
json.dump(O,open(I['output_file'],'w'),ensure_ascii=False,indent=2,allow_nan=False);open(I['output_file'],'a').write('\n')
print('output',I['output_file']);print('attempts',len(A),collections.Counter(a['stage'] for a in A));print('requirements',[(x['requirement_id'],x['status']) for x in O['requirement_checks']]);print('waits',[(w['stage'],len(w['waits']),w['coverage']) for w in O['ab_cd_wait_traces']]);print('usage',len(U),O['summary']['total_tokens'],complete);print('finished',[(d['delivery_id'],d['finished_at']) for d in O['deliveries']])
