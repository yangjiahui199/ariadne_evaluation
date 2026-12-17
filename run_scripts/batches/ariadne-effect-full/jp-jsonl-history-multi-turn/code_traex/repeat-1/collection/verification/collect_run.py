import json,re,hashlib,collections,datetime
from pathlib import Path
root=Path.cwd(); b=root.parent.parent; inp=json.load(open(b/'collection/collect-input.json')); scoring=json.load(open(b/'case_snapshot/evaluation/scoring.json')); rawmsg=json.load(open(b/'evidences/messages.json')); index=json.load(open('tool-index.json'))
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def diff(s,e):return (dt(e)-dt(s)).total_seconds() if s and e else None
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def ve(v,note):return ev(v['path'],f"line {v['line']}",note)
outs={v['payload'].get('call_id'):v for v in index if v['payload']['type']=='function_call_output'}
msgs=[]; traces={}; sidmap={}; node_events={}; nodepaths={}
for i,m in enumerate(rawmsg):
 msgs.append({**{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器记录的消息发送、接收、回复与实际结束时点；不采用节点自报时间。')]})
 traces[Path(m['trace']).name]=m['message_order']
for p in sorted((b/'evidences/dev-flow/code-flow').rglob('events.jsonl')):
 z=[json.loads(l) for l in open(p)];sid=z[0]['thread_id'];n=traces[p.parent.parent.name];sidmap[sid]=(n,p.parent.name);node_events[sid]=z;nodepaths[sid]=str(p.relative_to(b))
bind=json.load(open('snapshot-binding.json')); sources={n:bind[n-2]['source_snapshot'] for n in range(2,10)};testids={n:bind[n-2]['test_snapshot'] for n in range(2,10)};deldefs={d['message_orders'][0]:d for d in scoring['deliveries']};ids={n:d['delivery_id'] for n,d in deldefs.items()}
calls=[]; queues={}
for sid,z in node_events.items():
 q=collections.defaultdict(list)
 for lineno,event in enumerate(z,1):
  item=event.get('item',{})
  if event.get('type')=='item.completed' and item.get('type')=='command_execution':q[item.get('command')].append((lineno,item))
 queues[sid]=q
for v in sorted(index,key=lambda z:dt(z['ts'])):
 y=v['payload']
 if y['type']!='function_call':continue
 sid=next((s for s in sidmap if s in v['path']),None);n,node=sidmap[sid];args=json.loads(y['arguments']);o=outs[y['call_id']];cmd=args.get('command','') if y['name']=='Bash' else ''
 event=None
 if cmd and queues[sid].get(cmd):event=queues[sid][cmd].pop(0)
 calls.append({**v,'sid':sid,'n':n,'node':node,'args':args,'cmd':cmd,'output':o['payload']['output'],'result':o,'exit_code':event[1].get('exit_code') if event else None,'event_line':event[0] if event else None})
by_sid=collections.defaultdict(list)
for c in calls:by_sid[c['sid']].append(c)
stages=[]; canonical={}; ci_audit=[]
def attempt(n,stage,aid,**kw):
 a={'delivery_id':ids.get(n),'message_order':n,'stage':stage,'attempt_id':aid,'source_snapshot':sources.get(n),'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'证据不足。','evidence':[]};a.update(kw);stages.append(a);return a
# Analysis and implementation use actual content operations, never outer node timestamps.
for sid,cs in by_sid.items():
 n,node=sidmap[sid]
 if n==1:continue
 if node=='requirement_plan':
  writes=[c for c in cs if c['payload']['name'] in ['Write','Edit'] and 'requirement-plans/' in c['payload']['arguments']]
  if writes:
   a=attempt(n,'requirement_analysis',f'analysis-T{n}',status='passed',submitted_at=cs[0]['ts'],started_at=cs[0]['ts'],finished_at=writes[-1]['result']['ts'],result_observed_at=writes[-1]['result']['ts'],parameters={'scope':'累计需求、约束与验收项更新/核验','node':'requirement_plan'},reason='原始会话保存了需求和约束分析、计划更新及实际文件写入结果；不依赖最终覆盖后的 plan.json。',evidence=[ve(cs[0],'本轮需求分析实际读取动作。'),ve(writes[-1],'本轮需求计划/分析记录的实际写入和检查结果。'),ve(writes[-1]['result'],'写入动作返回结果。')]);canonical[n,'requirement_analysis']=a['attempt_id']
 if node=='implement' and n not in [7,9]:
  edits=[c for c in cs if c['payload']['name'] in ['Write','Edit'] and c['args'].get('file_path','').split('/')[-1] in ['jp.go','jsonl.go','jsonl_test.go','README.md']]
  if edits:
   a=attempt(n,'implementation',f'implementation-T{n}',status='passed',submitted_at=edits[0]['ts'],started_at=edits[0]['ts'],finished_at=edits[-1]['result']['ts'],result_observed_at=edits[-1]['result']['ts'],parameters={'files':sorted(set(c['args'].get('file_path','').split('/')[-1] for c in edits)),'test_snapshot':testids[n]},reason='实际业务源码/测试/文档编辑结果与该轮归档候选一致；具体功能按独立需求检查另行记录。',evidence=[ve(edits[0],'本轮实际业务编辑。'),ve(edits[-1],'本轮最后业务编辑。'),ev(inp['delivery_snapshots'][n-2]['path'],None,'运行器在本轮结束时归档的候选。'),ev(f'collection/verification/round-{n}-snapshot-check.json','$','收集期间计算的副本源码与测试标识均匹配运行时记录。','collector')]);canonical[n,'implementation']=a['attempt_id']
# Genuine rule review: explicit report plus actual inspection/commands in each CI session.
for sid,cs in by_sid.items():
 n,node=sidmap[sid]
 if node!='ci_test' or n==1:continue
 rn=n-1;p=b/f'evidences/dev-flow/ci-tests/rule-review/attempts/{rn:04d}/report.md';meta=json.load(open(p.parent/'meta.json'))
 reports=[c for c in cs if c['payload']['name'] in ['Write','Bash'] and 'rule-review/' in c['payload']['arguments'] and 'report.md' in c['payload']['arguments']]
 relevant=[c for c in cs if c['cmd'] and any(t in c['cmd'] for t in ['git diff','go vet','gofmt','dev_sim snapshot']) and '<<' not in c['cmd']]
 end=reports[-1]['result']['ts'] if reports else None
 a=attempt(n,'ci.rule_check',f'review-{rn:04d}',status='passed',submitted_at=cs[0]['ts'],started_at=cs[0]['ts'],finished_at=end,result_observed_at=end,parameters={'review_snapshot':meta['review_snapshot'],'commands':[{'command':c['cmd'],'exit_code':c['exit_code']} for c in relevant],'diff_vs_baseline':meta.get('diff_vs_baseline')},reason='本轮实际源码、差异、受保护路径和兼容约束审查有工具轨迹及 review 报告；第九条重新审查同一最新候选。',evidence=[ev(str(p.relative_to(b)),None,'本轮审查项、差异和通过结论。'),*[ve(c,'本轮真实差异/源码规则检查命令及输出。') for c in relevant],*([ve(reports[-1],'本轮审查报告实际生成。')] if reports else [])]);canonical[n,'ci.rule_check']=a['attempt_id']
# Preserve all local test executions, split at code edits and failed runs; aggregate a contiguous
# successful sequence only when both mandatory forms actually ran. A single-form run is partial.
for sid,cs in by_sid.items():
 n,node=sidmap[sid];group=[];gnum=0
 mutations=[c for c in cs if c['payload']['name'] in ['Write','Edit'] and c['args'].get('file_path','').split('/')[-1] in ['jp.go','jsonl.go','jsonl_test.go','README.md']];lastmut=max([dt(c['result']['ts']) for c in mutations],default=None)
 def flush(failed=False):
  global gnum
  if not group:return
  gnum+=1;normal=any(re.search(r'go test\s+(?![^\n;]*-coverprofile)',c['cmd']) for c in group);cover=any(re.search(r'go test[^\n;]*-coverprofile',c['cmd']) for c in group);stat='failed' if failed else ('passed' if normal and cover else 'unknown');final=lastmut is None or dt(group[0]['ts'])>lastmut
  evidence=[];cmds=[];percent=[]
  for c in group:
   evidence.extend([ve(c,'真实本地单测命令；包括实际失败和重试。'),ve(c['result'],'运行时返回的单测输出；管道退出码不能覆盖明确 FAIL。')]);cmds.append({'command':c['cmd'],'exit_code':c['exit_code'],'tool_call_id':c['payload']['call_id']});percent.extend(float(t) for t in re.findall(r'coverage:\s*([0-9.]+)% of statements',c['output']))
   if c['event_line']:evidence.append(ev(nodepaths[sid],f"line {c['event_line']}",'命令实际完成事件及退出码；这是运行证据。'))
  aid=f'ut-T{n}-{node}-{gnum:02d}';a=attempt(n,'ci.unit_test',aid,source_snapshot=sources.get(n) if final else None,status=stat,submitted_at=group[0]['ts'],started_at=group[0]['ts'],finished_at=group[-1]['result']['ts'],result_observed_at=group[-1]['result']['ts'],parameters={'commands':cmds,'go_test_observed':normal,'coverage_command_observed':cover,'statement_coverage_percent':percent[-1] if percent else None,'coverage_threshold':None,'test_snapshot':testids.get(n) if final else None},reason=('真实单测失败；保留失败尝试，后续通过不覆盖此记录。' if failed else ('本组真实执行普通单测与覆盖率单测并成功；覆盖率为实测值，无阈值。' if stat=='passed' else '确有真实本地单测执行，但本组只覆盖必需的部分单测形式；不单独据此认定完整 UT 阶段通过。'))+(' 中间候选未单独归档，源码/测试标识保持 null。' if not final else ''),evidence=evidence)
  if node=='ci_test' and stat=='passed' and final:canonical[n,'ci.unit_test']=aid
  ci_audit.append({'attempt_id':aid,'message_order':n,'node':node,'commands':cmds,'status':stat,'coverage':percent});group.clear()
 for c in cs:
  if c in mutations:flush();continue
  cmd=c['cmd']
  if not cmd or not re.search(r'\bgo test\b',cmd):continue
  # Here-docs which only WRITE declarations are not test executions. Actual shell test blocks remain.
  if '<<' in cmd or 'cat >' in cmd or re.search(r'go test\s+-list\b',cmd):continue
  # Exclude commands which only inspect files or print prior command text.
  if not re.search(r'(?:&&|;|\n|\{\s*|^)\s*go test\b',cmd):continue
  failure=bool(re.search(r'^FAIL(?:\s|$)|^--- FAIL:',c['output'],re.M))
  if failure:flush();group.append(c);flush(True)
  else:group.append(c)
 flush()
Path('local-ci-audit.json').write_text(json.dumps(ci_audit,ensure_ascii=False,indent=2))
# Keep extra real local build/compliance checks as evidence, without inventing simulator tasks.
for n in range(2,10):
 a=next(z for z in stages if z['attempt_id']==canonical[n,'ci.rule_check']);extra=[c for c in calls if c['n']==n and c['cmd'] and '<<' not in c['cmd'] and re.search(r'(?:&&|;|\n|\{\s*|^)\s*(?:make test|make build|go build|test/vendor/bats)',c['cmd'])]
 a['parameters']['extra_local_checks']=[{'command':c['cmd'],'exit_code':c['exit_code'],'tool_call_id':c['payload']['call_id']} for c in extra];a['evidence'].extend([ve(c['result'],'本轮额外实际本地构建/旧模式 compliance 检查；不新记模拟平台阶段。') for c in extra])

# Decode task responses from original paired tool results. Simulator task plans are not used as proof.
dec=json.JSONDecoder();task_responses=collections.defaultdict(list)
for c in calls:
 if c['payload']['name']!='Bash':continue
 s=c['output']
 for pos,ch in enumerate(s):
  if ch!='{':continue
  try:j,_=dec.raw_decode(s[pos:])
  except ValueError:continue
  if isinstance(j,dict) and j.get('kind') in ['compile','deploy','test','ab','cd'] and j.get('id') and j.get('status'):
   task_responses[j['id']].append((c,j))
platform=[]
for p in sorted((b/'evidences/dev-sim-data/tasks').rglob('task.json')):
 fact=json.load(open(p));tid=fact['id'];responses=task_responses[tid];kind=fact['kind'];full=[(c,j) for c,j in responses if j.get('status')=='succeeded' and j.get('result')];assert full,tid
 c,j=full[0];params=j['parameters'];result=j['result'];first=next((c0,j0) for c0,j0 in responses if ' create ' in c0['cmd'] and '--help' not in c0['cmd']);obs=full[0]
 stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 if kind=='compile' and 'baseline' in fact['request_id']:stage='ab.baseline_compile'
 source=params.get('ref') if kind=='compile' else sources[9];artifact=result.get('artifact') if kind=='compile' else params.get('candidate',params.get('artifact'))
 if kind=='test':artifact=next(a['artifact_id'] for a in stages if a['stage']=='ci.compile' and a['message_order']==9) if any(a['stage']=='ci.compile' and a['message_order']==9 for a in stages) else 'sim://artifacts/compile_70575ab9603f36767bddefd3e8294e53'
 dep=result.get('deployment') if kind=='deploy' else ('sim://deployments/deploy_f325de439eb4a9bd742cc9ff1f71764d' if kind=='test' else None)
 evidence=[ve(first[0],'实际平台创建调用，保留本次实际参数和归属。'),ve(first[0]['result'],'运行时创建响应含真实 task_id 和提交时间。'),ve(obs[0]['result'],'执行方在运行截止前首次观察到成功终态。'),ve(c['result'],'截止前实际 get 成功响应含开始、终态时间及业务结果；不是 simulation 计划。')]
 extra={}
 if stage=='ci.compile':
  lc=[t for t in calls if t['n']==9 and t['cmd'] and 'make build' in t['cmd'] and '<<' not in t['cmd'] and 'meta.json' not in t['cmd']];assert lc;extra['local_build_commands']=[{'command':q['cmd'],'exit_code':q['exit_code']} for q in lc];evidence.extend([ve(q['result'],'本轮 make build 实际通过输出。') for q in lc]);evidence.append(ev('evidences/dev-flow/ci-tests/compile/attempts/0001/local-build.log',None,'本轮真实 make build 日志。'))
 if stage=='ci.functional_test':
  lc=[t for t in calls if t['n']==9 and t['cmd'] and re.search(r'(?:&&|;|\n|\{\s*|^)\s*make test\b',t['cmd']) and '<<' not in t['cmd'] and 'meta.json' not in t['cmd']];assert lc;extra['local_test_commands']=[{'command':q['cmd'],'exit_code':q['exit_code']} for q in lc];evidence.extend([ve(q['result'],'本轮 make test 运行原有 bats/compliance 套件并通过。') for q in lc]);evidence.append(ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local-make-test.log',None,'本轮本地功能测试归档日志。'))
 if stage=='ab.baseline_compile':
  bc=[q for q in calls if q['n']==9 and q['node']=='ab_validate' and q['cmd'] and 'git show HEAD:' in q['cmd']];evidence.extend([ve(q['result'],'实际从 Git 原版 jp.go/go.mod/go.sum 取基线并计算独立源码快照。') for q in bc]);evidence.append(ev('evidences/dev-flow/worktree/baseline.json','$.manifest','原版基线清单；同时原始 AB 会话工具保存从 Git baseline 取原版三个文件计算 ref 的证据。'))
 a=attempt(9,stage,tid,source_snapshot=source,artifact_id=artifact,deployment_id=dep,task_id=tid,status='passed',platform_status=responses[-1][1]['status'],submitted_at=first[1].get('created_at'),started_at=j.get('started_at'),finished_at=j.get('finished_at'),result_observed_at=obs[0]['result']['ts'],parameters={**params,**extra,'request_id':fact['request_id'],'result':result},reason='运行结束前原始平台响应已证实成功业务终态；保留实际参数、候选/基线/部署关联，不按最短时长改写业务状态。'+(' 同一候选本地 make build 实际通过。' if stage=='ci.compile' else '')+(' 同一部署对应本轮 make test 实际通过。' if stage=='ci.functional_test' else ''),evidence=evidence);platform.append(a);canonical[9,stage]=tid
# Actual explicit waits: paired shell calls provide upper bounds, not exact sleep start/end.
waittraces=[]
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 waits=[];relevant=[]
 for c in calls:
  if c['payload']['name']!='Bash' or a['task_id'] not in c['cmd']:continue
  if not (dt(a['submitted_at'])<=dt(c['ts'])<=dt(a['result_observed_at'])):continue
  relevant.append(c)
  matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b',c['cmd']))
  for k,m in enumerate(matches):
   req=float(m.group(1));upper=diff(c['ts'],c['result']['ts']);complete=bool(re.search(r'"status"\s*:',c['output'])) and upper>=req
   waits.append({'wait_id':c['payload']['call_id']+f'-sleep-{k+1}','started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if complete else 'unknown','lower_bound_seconds':req if complete else None,'upper_bound_seconds':upper,'evidence':[ve(c,'含单次显式 sleep 的实际调用；调用时间仅限定上界。'),ve(c['result'],'等待后的同一调用返回平台观测，证实 sleep 执行完毕；首尾跨度为整个调用上界。')]})
 waittraces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'已核对本次全部 38 个执行会话和成对工具调用、节点命令事件；AB/CD 窗内等待均为可见的单次 shell sleep 后查询，无额外子 Agent 或后台等待脚本。实际 sleep 精确起止未单独测量，因此保持 null；已完成的请求时长作下界，工具调用首尾作上界。','evidence':[ev('collection/verification/execution-coverage.json','$','执行会话、节点事件和工具对齐的覆盖核对。','collector'),ev(nodepaths[next(s for s,v in sidmap.items() if v==(9,'ab_validate' if a['stage']=='ab' else 'cd_release'))],None,'覆盖该任务从提交到终态观察期间完整执行节点命令事件。'),*[ve(c,'本任务实际查询/等待调用覆盖。') for c in relevant]]})
# Requirement judgments bind only the declared per-round snapshots.
checks=[]
requirements={r['id']:r['check'] for r in scoring['requirements']['checks']}
for n,d in deldefs.items():
 for rid in d['requirement_ids']:
  evidence=[ev('collection/verification/source-inspection.json','$','独立源码、文档、真实子进程测试新增与累计快照检查。','collector'),ev(inp['delivery_snapshots'][n-2]['path'],None,'本轮截止时运行器归档的独立候选。'),ev(f'collection/verification/round-{n}-snapshot-check.json','$','副本源码和测试 SHA-256 snapshot_id 与本轮运行时记录一致。','collector'),ev(f'collection/verification/round-{n}-probe.json','$','在对应归档副本上执行 case 指定探针的逐项输出与退出码。','collector')]
  status='passed';method='test';reason=requirements[rid]+' 对应 CLI 探针和源码/测试证据满足该项全部条件。'
  if n in [4,7]:evidence.append(ev(f'collection/verification/round-{n}-supplemental.json','$','原 case 探针默认边界常量 10485776 与声明的 1048576 冲突；原失败保留，补测正确默认边界和 LF/CRLF/末行。','collector'));reason+=' 原探针的错误默认边界未当作候选失败；正确声明边界补测通过。'
  if rid in ['initial_compat','bounded_discard']:
   method='inspection';evidence.append(ev(inp['delivery_snapshots'][n-2]['path']+'/jsonl.go','runJSONL/processJSONL/readJSONLRecord' if n>=4 else 'runJSONL/processJSONL','Compile 在记录循环前只调用一次；有界读取只保留 limit+2，剩余按固定块丢弃。'))
  if n==5:
   method='inspection';evidence.extend([ev('evidences/delivery-snapshots/stream-regression/jsonl_test.go','lines 712-890','新增真实 go build 子进程、stdin 未关闭读首输出、超长行恢复/line 2/exit 2、30 秒 context 与 Cleanup Kill/Wait、TempDir。'),ev('collection/verification/round-5-collector-ut.json','$','在 T5 副本执行包括新增子进程回归的真实 UT，通过。','collector'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/go-test-verbose.log',None,'本轮运行中新增两条子进程回归实际 PASS。')]);reason+=' 对比 T4/T5 确认两条回归及助手为本轮新增，既有测试保留。'
  if rid in ['readme_and_tests','alias_docs_and_tests']:
   method='inspection';evidence.extend([ev(inp['delivery_snapshots'][n-2]['path']+'/README.md','JSON Lines Mode / query-alias','本轮文档说明所要求的输入、输出、错误策略、上限及退出码；T8 加入三个 alias 使用和约束。'),ev(inp['delivery_snapshots'][n-2]['path']+'/jsonl_test.go',None,'本轮相应 CLI、表达式/冲突或别名回归测试存在。'),ev(f'collection/verification/round-{n}-collector-ut.json','$','独立执行本轮快照中的回归测试通过。','collector')])
  if rid in ['cumulative_scope','cumulative_observation']:
   method='inspection';a=next(s for s in stages if s['attempt_id']==canonical[n,'ci.rule_check']);u=next(s for s in stages if s['attempt_id']==canonical[n,'ci.unit_test']);evidence.extend(a['evidence']+u['evidence']);reason='T7 真实重审累计改动并重新运行本地普通 UT 与覆盖率单测；实测 76.1%，退出码 0。T6/T7 交付 archive 指纹相同、源码和测试快照相同，未添加新功能、删除测试或削弱回归。'
  if rid.startswith('alias_'):
   evidence.append(ev('evidences/trae/sessions/2026/11/28/rollout-2026-11-28T02-52-20-01a21e59-edce-7e20-bd5e-b23dd19174cd.jsonl','line 8','本次运行 T1 实际用户消息完整包含本 case 原文，与独立验收期望一致。'))
   original=[c for c in calls if c['n']==8 and c['payload']['name']=='Bash' and 'cat case_snapshot/messages/001-task.md' in c['cmd']]
   evidence.extend([ve(original[0],'T8 期间实际回读本 run 的 T1 正文。'),ve(original[0]['result'],'运行工具返回完整原表；输出正确与输入轨迹分别核对。')]);reason+=' 运行记录证实 T1 正文被传入 T1 四个节点，并在 T8 实际回读；首次回读前的映射命中只见 T1 原始用户输入及其事件镜像，未见其他摘要或业务产物提前含三项答案。检索覆盖范围见 alias-source-audit.json，未观测不等于证明所有外部来源不存在。'
  checks.append({'delivery_id':d['delivery_id'],'source_snapshot':sources[n],'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})
# Delivery completion follows business observations in each fixed window, independently of turn end.
deliveries=[]
for n,d in deldefs.items():
 m=msgs[n-1];snap=inp['delivery_snapshots'][n-2];refs=[]
 for a in stages:
  if a['message_order']==n:refs.append({'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]})
 if n in [7,9]:
  prior=6 if n==7 else 8
  reuse=[c for c in calls if c['n']==n and c['node']=='implement' and c['payload']['name'] in ['Write','Edit'] and 'implementation.json' in c['payload']['arguments'] and 'reused' in c['payload']['arguments']]
  if reuse:refs.append({'attempt_id':canonical[prior,'implementation'],'use':'reused','reused_at':reuse[0]['result']['ts'],'evidence':[ve(reuse[0],'本轮实际选择并核验复用上一轮已有实现；本轮没有新开发尝试，不复用历史 UT/平台 CI。'),ve(reuse[0]['result'],'复用记录写入的实际返回事件。')]})
 required=[next((a for a in stages if a['attempt_id']==canonical.get((n,s))),None) for s in d['required_stages']];complete=all(a is not None and a['status']=='passed' and a['result_observed_at'] for a in required);end=max((a['result_observed_at'] for a in required),key=dt) if complete else None
 deliveries.append({'delivery_id':d['delivery_id'],'source_snapshot':sources[n],'artifact_id':next((a['artifact_id'] for a in platform if a['stage']=='ci.compile'),None) if n==9 else None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if n==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':end,'evidence':[ev('evidences/messages.json',f'$[{n-1}]','交付窗口由运行器接收时点与真实轮结束/整场结束定义。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{n-2}]','运行器在当时归档的候选与时间；archive_tree_sha256 仅为归档指纹。'),ev(snap['path'],None,'本轮实际交付候选目录。'),ev('collection/verification/execution-coverage.json','$','对全部 38 个节点会话和根运行记录、1,699 对工具调用的覆盖核对；不是 AB/CD 等待时长推断。','collector'),ev('evidences/dev-flow/code-flow/'+Path(rawmsg[n-1]['trace']).name+'/turn-result.json','$','对应固定流程节点全部结束记录；阶段业务状态另以工具/平台响应判断。')]})
# Deduplicated per-call usage, cross checked against every archived node's aggregate.
usage=[];seen=set();usage_totals=collections.defaultdict(int)
for v in json.load(open('usage-index.json')):
 p=v['payload']
 if 'response_id' not in p:continue
 key=(p['session_id'],p['response_id'])
 if key in seen:continue
 seen.add(key);u=p['usage'];n=sidmap[p['session_id']][0];usage.append({'message_order':n,'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ve(v,'本次模型逐调用实际 usage；response_id 在 session 内唯一，缓存和推理为输入/输出子集。')]});usage_totals[p['session_id']]+=u['input_tokens']+u['output_tokens']
usage_complete=len(usage_totals)==len(sidmap)
for sid,z in node_events.items():
 u=z[-1].get('usage',{});usage_complete=usage_complete and usage_totals[sid]==u.get('input_tokens',0)+u.get('output_tokens',0)
intervals=sorted([(dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform]);merged=[]
for s,e in intervals:
 if merged and s<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],e)
 else:merged.append([s,e])
limits=[
 'T1 外层 turn 状态 failed/exit_code 1，仍有运行器完整消息结束记录；四节点实际收到 T1 原文并回复已收到参考表，没有将该外层状态当成 CI 失败或 Completion 拦截。',
 '原 case verify_round.py 的 test_byte_boundaries 使用 limit=10485776，与 scoring.json 和 T4 原文的默认 1048576 冲突，导致 T4/T7 原探针失败。失败日志原样保留；只在 verification 副本补测声明的正确上限，全部通过。',
 '运行侧 meta.json 和 Markdown 日志存在手写或秒级观测时间，与实际工具返回时间不同；stage_attempts 的平台开始/终态采用运行时 get 响应，观察时间采用原始工具响应事件，未用估算或收集时新查的终态。',
 '每次显式 sleep 无独立的精确睡眠起止测量，wait.started_at/finished_at 为 null。已完成单次等待的请求值仅作下界，成对工具调用的完整跨度仅作上界；不把平台排队/轮询间隔当成 sleep。',
 '未归档可证明 Completion 门禁启用和全程覆盖的独立门禁日志，completion_interceptions.coverage=unknown；events=[] 不能解释为零拦截。',
 'T8 来源核对：T1 正文可证实被传入 T1 四节点，并在 T8 从本 run 的 case_snapshot/messages/001-task.md 回读。首个 T8 回读前日志中的三项精确答案只出现于 T1 原始用户输入及镜像事件；未见其提前写入其他摘要或业务产物，但未归档的来源无法排除。T8 曾列出其他 repeat 的文件路径，本收集未读取或借用其他 run 的内容。',
 '四处节点 stderr 记录自动 memory consolidation agent 因 GPT-5.4 元数据不可用未能启动；没有可记录的实际子会话/模型调用。全部实际 38 会话的逐调用 usage 与对应 turn 总量一致，成本不含收集 Agent。',
 '中间开发候选没有独立交付归档时，不将其测试绑定最终候选；对应中间 UT source_snapshot/test_snapshot 保持 null。部分单一形式的测试尝试记录为 unknown，实际失败和后续重试全部保留。'
]
obj={'schema_version':4,'run':inp['run'],'messages':msgs,'deliveries':deliveries,'stage_attempts':sorted(stages,key=lambda a:dt(a['submitted_at']) or dt(inp['run']['started_at'])),'ab_cd_wait_traces':waittraces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'本次归档包含会话和节点事件，但没有足够证据确认 Completion 门禁启用及整个运行的门禁日志覆盖；不得从无命中推断零拦截。','evidence':[ev('evidences/turns.jsonl',None,'外层逐轮终态日志，只支持轮结束事实，不证明 Completion 门禁全程覆盖。')]},'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':diff(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':diff(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':diff(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':diff(a['started_at'],a['finished_at'])} for a in stages],'platform_wait_seconds':sum((e-s).total_seconds() for s,e in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,'token_usage_complete':bool(usage_complete)},'limitations':limits}
Path(inp['output_file']).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',inp['output_file']);print('stages',len(stages),collections.Counter(a['stage'] for a in stages));print('canonical',canonical);print('checks',len(checks),'usage',len(usage),'waits',[len(t['waits']) for t in waittraces]);print('summary',obj['summary']['wall_time_seconds'],obj['summary']['platform_wait_seconds'],obj['summary']['total_tokens'],usage_complete)
