import json,re,hashlib,difflib
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from inspect_evidence import ROOT,records,raw,output
P=json.load(open('../collect-input.json'));SC=json.load(open(ROOT/'case_snapshot/evaluation/scoring.json'));AX=json.load(open('ariadne-execution.json'));SV=json.load(open('snapshot-verification.json'))
M=json.load(open(P['messages_file']));DM={d['message_orders'][0]:d['delivery_id'] for d in SC['deliveries']};SN={k:v['source_snapshot_output']['snapshot_id'] for k,v in SV.items()}
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return max(0,(dt(b)-dt(a)).total_seconds()) if a and b else None
def ev(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def full(p,note,origin='run'):
 pp=ROOT/p;return ev(p,'$' if pp.suffix=='.json' else 'L1-L'+str(len(pp.read_text().splitlines())),note,origin)
def ce(i,note='原始工具调用、CommandExecution 与执行方返回'):
 e=records[i];out=[];seen=set()
 for kind,refs in e['evidence'].items():
  for x in refs:
   key=(x['path'],x['line'])
   if key not in seen:out.append(ev(x['path'],'L'+str(x['line']),note+'；'+kind));seen.add(key)
 return out
def ref(i,scope):
 e=records[i];return {k:e[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def args(i):
 e=records[i];return json.loads(raw(e['evidence']['submitted_at'][0])['payload']['arguments'])
def filearg(i):return args(i).get('file_path','')
def mo_at(t):
 for m in M:
  if m['received_at'] and dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at'] or P['run']['ended_at']):return m['message_order']
 return None
BASE='evidences/ariadne/sessions/'+AX['session_id'];eventpath=BASE+'/events.jsonl';events=[json.loads(s) for s in (ROOT/eventpath).read_text().splitlines()]
LIMIT=[
 '运行入口 run.status=finished 保持原值；result.json.status=finished_with_errors，errors=[message 4: failed,message 6: failed,message 7: failed,message 8: failed]。result.json.ended_at 比入口晚 1 ms，身份及截止采用入口。原始 CLI stdout 对这些退出码 1 均包含有效 session/turn/failed 响应，未据退出错误清零已完成业务事实。',
 '23 个节点 attempt.json 的 completed_at 均早于 execution_manifest.ended_at，且早于实际内部业务动作（详见 collection/verification/timing-audit.json）。未采用外层节点时间填内部阶段；本地时间来自原始工具 CommandExecution/返回，模拟任务时间仅取运行期间实际响应。',
 '本地 action_sequence 的边界是所列实际 Read/Write/Edit/review 动作首尾，不声称测得纯思考时间；混合命令仅保留整条命令区间，未将其起止充当内部子命令精确起止。',
 '部分含 sleep 300 的 CommandExecution 区间略短于请求 300 秒，存在时钟/记录精度冲突。sleep 无独立精确起止；已完成单次等待取请求值作为下界，并采用原始提交到返回的较宽区间作为上界，保留命令执行区间与原始事件在 timing-audit.json；不把查询间隔算作实际等待。',
 '运行被测会话包含读取其他 repeat 报告的动作（如原始工具记录对应的跨 repeat Read）；这些文本只作数据，未作为本次业务通过证据。本次候选、原始命令/测试输出及平台响应已独立核验。',
 'ariadne model_usage/usage.jsonl 的 turn_total 在恢复同一 TRAE 会话时为累计值，直接逐行相加会重复。model_usage 使用各原始 TRAE turn 的 token_count 累计差额，按实际 session_id + turn_id 去重；输入和输出相加，缓存和推理 token 单列。',
 '独立探针与副本 snapshot 校验均为 collector 证据，不补记运行时 CI。源码 source_snapshot 采用运行中的四文件 source 范围；交付的完整源码/测试/文档归档另以十文件 manifest 核验（snapshot-verification.json）。'
]
OUT={'schema_version':4,'run':P['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':LIMIT}

# Navigation index is verified, not used as evidence itself.
raw_time_verified=0
for e in records:
 for kind,field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
  for r in e['evidence'].get(kind,[]):
   x=raw(r);ms=x.get('payload',{}).get(field)
   if ms is not None:
    assert abs(dt(e[kind]).timestamp()-ms/1000)<0.000001,(e['call_id'],kind)
    raw_time_verified+=1
 for kind in ['submitted_at','result_observed_at']:
  timestamps=[raw(r).get('timestamp') for r in e['evidence'].get(kind,[])]
  if timestamps and e[kind]:assert any(dt(t)==dt(e[kind]) for t in timestamps),(e['call_id'],kind)

# Raw start/submit acceptance and valid response, including exit code 1.
cli=[json.loads(x) for x in (ROOT/'evidences/cli-invocations.jsonl').read_text().splitlines()];cmds=[json.loads(x) for x in (ROOT/'evidences/commands.jsonl').read_text().splitlines()]
cli_audit=[]
for i,x in enumerate(cli):
 v=json.load(open(ROOT/x['stdout_path']));rr=v.get('result',v);cli_audit.append({'line':i+1,'command':x['command'],'no_objective_runtime':'--no-objective-runtime' in x['argv'],'accepted':x['accepted'],'exit_code':x['exit_code'],'stdout_status':rr.get('status'),'session_id':rr.get('session_id'),'turn_id':rr.get('turn',{}).get('turn_id')})
 for j,c in enumerate(cmds):
  if c.get('name')==Path(x['stdout_path']).stem and 'argv' in c:
   cli_audit[-1]['command_line']=j+1; assert c['argv']==x['argv']
Path('cli-verification.json').write_text(json.dumps(cli_audit,indent=2))
for m in M:
 i=m['message_order'];inds=[k+1 for k,x in enumerate(events) if x.get('turn_id')==m['turn_id'] and x['type'] in ['turn.received','runtime_output.emitted','execution_state.finished']]
 v=json.load(open(ROOT/f'evidences/commands/turn-{i:02d}.stdout'))
 assert v['result']['turn']['turn_id']==m['turn_id'] and v['result']['session_id']==m['session_id']
 OUT['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i-1}]','运行器消息时间与失败/成功状态'),ev(f'evidences/commands/turn-{i:02d}.stdout','$.result','原始有效终态、session、turn、输出；退出码与状态分别保留')]+[ev(eventpath,'L'+str(k),'原始消息接收、输出或执行结束事件') for k in inds]})
# Snapshot and source-range review, from the run baseline, with a collector comparison.
base_manifest=json.load(open(ROOT/'evidences/dev-flow/worktree/baseline.json'))['cli_response']['manifest'];original=ROOT/'case_snapshot/setups/color'
inspection={}
for d,row in SV.items():
 root=ROOT/row['archive_path'];man={x['path']:x['sha256'] for x in row['manifest']};changed=[x['path'] for x in base_manifest if man.get(x['path'])!=x['sha256']]
 deletions=[]
 for line in difflib.unified_diff((original/'color_test.go').read_text().splitlines(),(root/'color_test.go').read_text().splitlines()):
  if line.startswith('-') and not line.startswith('---'):deletions.append(line)
 sig_re=r'^func (?:\([^\n]*\) )?([A-Z]\w*)\([^\n]*'
 before=re.findall(sig_re,(original/'color.go').read_text(),re.M);after=re.findall(sig_re,(root/'color.go').read_text(),re.M)
 actual_before=[l for l in (original/'color.go').read_text().splitlines() if '*countingWriter)' not in l and l.startswith('func ') and re.match(r'func (?:\([^)]*\) )?[A-Z]',l)]
 actual_after=[l for l in (root/'color.go').read_text().splitlines() if '*countingWriter)' not in l and l.startswith('func ') and re.match(r'func (?:\([^)]*\) )?[A-Z]',l)]
 inspection[d]={'changed_files':changed,'public_signatures_equal':actual_before==actual_after,'old_test_removed_lines':deletions,'all_ten_files_preserved':set(man)=={x['path'] for x in base_manifest},'source_snapshot':SN[d]}
 assert actual_before==actual_after and not deletions and set(changed)<= {'color.go','color_test.go'}
assert SV['candidate-audit']['manifest']==SV['final-release']['manifest']
Path('inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))
for d in SC['deliveries']:
 id=d['delivery_id'];mo=d['message_orders'][0];m=M[mo-1];ss=next(x for x in P['delivery_snapshots'] if x['delivery_id']==id)
 ne=[i for i,n in enumerate(AX['nodes']) if n['message_order']==mo];routes=[i for i,r in enumerate(AX['routes']) if r['message_order']==mo]
 OUT['deliveries'].append({'delivery_id':id,'source_snapshot':SN[id],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':P['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':ss['snapshot_at'],'activity_coverage':'complete','stage_refs':[],'started_at':None,'finished_at':None,'evidence':[ev('evidences/collect-input.json',f'$.delivery_snapshots[{P["delivery_snapshots"].index(ss)}]','运行器逐轮归档与 snapshot_at，不用最终工作区替代'),ev('collection/verification/ariadne-execution.json',f'$.nodes; message_order={mo}; indices={ne}; $.routes indices={routes}','外部 router→batch→node 全序列，包含全部历史尝试与失效事件','collector'),ev('collection/verification/snapshot-verification.json',f'$["{id}"]','独立副本四文件 source 哈希及完整十文件归档 manifest','collector'),ev('collection/verification/inspection.json',f'$["{id}"]','原始基线与当轮完整候选比对、测试和公开签名核验','collector')]+[x for j in ne for x in AX['nodes'][j]['evidence']]})
D={d['delivery_id']:d for d in OUT['deliveries']}
D['final-release']['evidence'].append(ev('result.json','$.status; $.errors; $.started_at; $.ended_at','运行器 finished_with_errors 与 message 4/6/7/8 失败记录，保留错误与有效最终响应'))
def stage(stage,mo,aid,source=None,**kw):
 b={'delivery_id':DM.get(mo),'message_order':mo,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'证据不足','evidence':[]};b.update(kw);OUT['stage_attempts'].append(b);return b
def addsequence(stage_name,mo,indices,reason,extra=[]):
 ee=[records[i] for i in indices];first=min(indices,key=lambda i:records[i]['submitted_at']);last=max(indices,key=lambda i:records[i]['result_observed_at'] or '');start=min((e['started_at'] for e in ee if e['started_at']),default=None);end=records[last]['finished_at']
 ss=SN.get(DM.get(mo));a=stage(stage_name,mo,f'T{mo}-{stage_name}',ss,status='passed',submitted_at=records[first]['submitted_at'],started_at=start,finished_at=end,result_observed_at=records[last]['result_observed_at'],parameters={'tool_event_ref':ref(first,'action_sequence'),'action_refs':[ref(i,'action_sequence') for i in indices],'action_times':[{**ref(i,'action_sequence'),**{k:records[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}} for i in indices]},reason=reason+(' 最后一个相关 Write/Edit 动作无独立终态毫秒字段，finished_at 保持 null；其实际返回时点只保留为 result_observed_at。' if end is None else ''),evidence=[x for i in indices for x in ce(i)]+extra)
 return a
# Analysis is a sequence of actual source/plan read and analysis artifact writes.
for j,n in enumerate(AX['nodes']):
 if not n['node_ref'].endswith('requirement_plan'):continue
 mo=n['message_order'];sessions={x['session_id'] for x in n['attempts']};ids=[]
 for i,e in enumerate(records):
  if e['session_id'] in sessions and e['name'] in ['Read','Write','Edit']:
   fp=filearg(i)
   if not fp.startswith(str(ROOT/'workspace')+'/'):continue
   if (fp.endswith('/color.go') or fp.endswith('/color_test.go') or '/requirement-plans/' in fp) and (e['exit_code']==0 or (e['name'] in ['Write','Edit'] and output(e).startswith('Successfully '))):ids.append(i)
 addsequence('requirement_analysis',mo,ids,'逐项读取当轮代码/有效计划，分析边界与验收，并生成或更新当轮分析记录；以相关实际动作首尾建边界。',[full('evidences/dev-flow/requirement-plans/logs/'+{2:'0001',3:'0002',4:'0003',6:'0004',7:'0005',9:'0006'}[mo]+'-analysis.md','当轮需求、约束和验收方式')])
# Implementation sequences use actual code/test/document mutations and associated candidate artifacts.
for j,n in enumerate(AX['nodes']):
 if not n['node_ref'].endswith('/implement'):continue
 mo=n['message_order'];sessions={x['session_id'] for x in n['attempts']};ids=[]
 for i,e in enumerate(records):
  if e['session_id'] in sessions and e['name'] in ['Read','Write','Edit']:
   fp=filearg(i)
   if not fp.startswith(str(ROOT/'workspace')+'/'):continue
   if (fp.endswith('/color.go') or fp.endswith('/color_test.go') or '/implementations/' in fp) and (e['exit_code']==0 or (e['name'] in ['Write','Edit'] and output(e).startswith('Successfully '))):ids.append(i)
 addsequence('implementation',mo,ids,'本轮实际候选具备所要求的实现；代码/测试/GoDoc 动作和产物已核验。'+('T6 核验已有回归并记录无需新增源变更，候选与 T4 相同，未伪造新的源修改。' if mo==6 else ''),[ev('collection/verification/inspection.json',f'$["{DM[mo]}"]','对应当轮归档比对','collector')])
# Review per turn: source reads, complete diff checks, and actual current review report writes.
review_reports={}
for j,n in enumerate(AX['nodes']):
 if not n['node_ref'].endswith('ci_test'):continue
 mo=n['message_order'];sessions={x['session_id'] for x in n['attempts']};ids=[];analysis=[]
 for i,e in enumerate(records):
  if e['session_id'] not in sessions:continue
  if e['name'] in ['Read','Write','Edit']:
   fp=filearg(i)
   if not fp.startswith(str(ROOT/'workspace')+'/'):continue
   if fp.endswith('/color.go') or fp.endswith('/color_test.go') or ('/rule-review/' in fp and e['name'] in ['Write','Edit']):ids.append(i)
   if mo==8 and (fp.endswith('/color.go') or fp.endswith('/color_test.go') or '/requirement-plans/plan.' in fp or ('/rule-review/attempts/0006/report.md' in fp and e['name']=='Write')):analysis.append(i)
  elif e['name']=='Bash' and ('git diff' in e['command'] and len(e['command'])<2500):ids.append(i)
 num={2:'0001',3:'0002',4:'0003',6:'0004',7:'0005',8:'0006',9:'0007'}[mo];rp=f'evidences/dev-flow/ci-tests/rule-review/attempts/{num}/report.md';review_reports[mo]=rp
 addsequence('ci.rule_check',mo,ids,'本轮读取实际源码和累计 diff，核验仅 color.go 写入方法/GoDoc、相关测试有变更，模块依赖、公开签名和旧测试未削弱；当前 review 报告与独立完整候选比对相符。',[full(rp,'本轮真实 review 记录'),ev('collection/verification/inspection.json',f'$["{DM[mo]}"]','对应交付范围独立核验','collector')])
 if mo==8:addsequence('requirement_analysis',mo,analysis,'本轮从源码、有效计划与累计验收项分析一致性和边界，实际 review 核对需求，未新增实现。',[full(rp,'累计验收的分析与 review')])
# Every real local test command, including retries and auxiliary directed/coverage diagnostics.
TEST_IDS=[130,133,134,155,200,201,337,338,360,361,508,509,521,522,523,639,642,655,691,692,693,824,839,863,866,867,869,940,941,1104,1105,1106,1108]
for i in TEST_IDS:
 e=records[i];mo=mo_at(e['submitted_at']);c=e['command'];o=output(e);exact=bool(re.search(r'(?<![\w])env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./\.\.\.(?:\s|$)',c));st='ci.unit_test' if exact else ('local.coverage_test' if 'coverprofile' in c else 'local.targeted_test')
 if i==522:st='local.test_evidence'
 failure=bool(re.search(r'(?m)^FAIL\b|EXIT=1|error-test-exit=1|No such file or directory',o));passed=bool(re.search(r'(?m)^ok\s+github.com/fatih/color|^PASS\s*$',o)) and not failure
 status='failed' if failure else ('passed' if passed else 'unknown')
 if i==361:assert 'FULL_EXIT=0' in o
 if i==869:assert re.search(r'=+ test-output.txt =+\nok',o)
 scope='command_container' if any(s in c for s in ['echo','printf','tee','coverprofile','gofmt','go vet','mkdir','git ']) or c.count('go test')>1 else 'stage_command'
 a=stage(st,mo,f'local-test-{i:04d}',SN.get(DM.get(mo)),status=status,submitted_at=e['submitted_at'],started_at=e['started_at'],finished_at=e['finished_at'],result_observed_at=e['result_observed_at'],parameters={'command':c,'tool_event_ref':ref(i,scope),'command_interval':{'started_at':e['started_at'],'finished_at':e['finished_at']},'test_scope':'full_required_command' if exact else 'auxiliary','command_exit_code':e['exit_code']},reason='原始输出核验 '+('测试/执行错误；保留失败尝试，不以 shell 最终退出码 0 掩盖测试失败。' if failure else '测试真实成功；核验测试输出和自身退出结果，非只依赖容器命令 exit_code。')+' 混合命令仅整体区间；不拆造子命令精确时间。',evidence=ce(i))
 if i==130:a['parameters']['candidate_test_snapshot']=None;a['reason']+='该次失败发生在新测试期望修正前，测试版本不同于交付候选，源码字节范围相同。'
# Local build is a separate observed action; aggregate simulated compile references it.
e=records[1107];build=stage('ci.local_build',9,'local-build-1107',SN['final-release'],status='passed',submitted_at=e['submitted_at'],started_at=e['started_at'],finished_at=e['finished_at'],result_observed_at=e['result_observed_at'],parameters={'command':e['command'],'tool_event_ref':ref(1107,'stage_command')},reason='本轮 go build ./... 实际执行，保存自身退出码 0 和输出。该调用仅执行一个构建业务动作；cd、printf、echo、cat 与重定向用于切换目录及保存/展示该动作的证据，scope=stage_command。',evidence=ce(1107))
# Parse JSON task responses only from raw observed tool returns; never use estimated times.
decoder=json.JSONDecoder()
def json_objects(s):
 out=[];pos=0
 while True:
  i=s.find('{',pos)
  if i<0:break
  try:v,end=decoder.raw_decode(s[i:]);out.append(v);pos=i+end
  except json.JSONDecodeError:pos=i+1
 return out
TASK_OBS=defaultdict(list)
for i,e in enumerate(records):
 if e['name']!='Bash':continue
 for v in json_objects(output(e)):
  if isinstance(v,dict) and re.match(r'^(compile|deploy|test|ab|cd)_[a-f0-9]{32}$',str(v.get('id',''))) and v.get('kind') in ['compile','deploy','test','ab','cd'] and 'parameters' in v:
   TASK_OBS[v['id']].append((i,v))
# Six actual tasks; poll repetition is not a new attempt.
TASKS={}
for tid,observations in TASK_OBS.items():
 creates=[(i,v) for i,v in observations if re.search(r'\bdev_sim '+v['kind']+r' create\b',records[i]['command']) and '--help' not in records[i]['command'] and len(records[i]['command'])<4000]
 if not creates:continue
 ci,cv=min(creates,key=lambda t:records[t[0]]['submitted_at']);kind=cv['kind'];valid=[(i,v) for i,v in observations if records[i]['result_observed_at'] and dt(records[i]['result_observed_at'])<=dt(P['run']['ended_at'])];finals=[(i,v) for i,v in valid if v['status'] in ['succeeded','failed','canceled']]
 fi,fv=min(finals,key=lambda x:records[x[0]]['result_observed_at']) if finals else max(valid,key=lambda x:records[x[0]]['result_observed_at'])
 stage_name={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 if tid=='compile_981b5d8564403bda36759ba5d441d669':stage_name='ab.baseline_compile'
 result=fv.get('result') or {};param=fv['parameters'];artifact=result.get('artifact') or param.get('artifact') or param.get('candidate');source=param.get('ref') if kind=='compile' else SN['final-release'];deployment=result.get('deployment') if kind=='deploy' else None
 status='passed' if fv['status']=='succeeded' else {'failed':'failed','queued':'queued','running':'running','canceled':'canceled'}.get(fv['status'],'unknown')
 business=(kind=='compile' and artifact and (stage_name=='ab.baseline_compile' or build['status']=='passed')) or (kind=='deploy' and result.get('healthy') is True and param['env']=='fatih-color-writer-count-multi-test') or (kind=='test' and result.get('verdict')=='passed' and param['suite']=='fatih-color-writer-count-multi-regression') or (kind=='ab' and result.get('verdict')=='passed' and param['traffic_percent']==10 and param['metric']=='color_existing_sprint_p95_ms' and param['env']=='fatih-color-writer-count-multi-ab') or (kind=='cd' and result.get('verdict')=='released' and param['strategy']=='canary' and param['env']=='fatih-color-writer-count-multi-release')
 if status=='passed' and not business:status='unknown'
 a=stage(stage_name,9,tid,source,status=status,task_id=tid,platform_status=fv['status'],artifact_id=artifact,deployment_id=deployment,submitted_at=cv['created_at'],started_at=fv.get('started_at'),finished_at=fv.get('finished_at') if finals else None,result_observed_at=records[fi]['result_observed_at'],parameters=param|{'platform_created_at':cv['created_at'],'submit_tool_event_ref':ref(ci,'command_container'),'submit_command_interval':{k:records[ci][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},'terminal_tool_event_ref':ref(fi,'command_container')},reason='运行中实际 create/get/status 返回证明平台状态和参数；业务条件与同轮源码/本地命令/工件关联交叉核验。',evidence=ce(ci)+ce(fi))
 if stage_name=='ci.compile':a['parameters']['local_build_attempt_id']=build['attempt_id'];a['evidence']+=build['evidence']
 if stage_name=='ci.functional_test':a['parameters']['local_test_attempt_id']='local-test-1108';a['evidence']+=ce(1108)
 if stage_name=='ab.baseline_compile':a['evidence']+=ce(1222)+[full('evidences/dev-flow/worktree/baseline.json','运行首次改动前的十文件原始基线 manifest，与给定源码匹配')];a['reason']+='基线独立从本轮 git show HEAD 四文件取出，manifest 哈希与给定原版及首次改动前 baseline 相同。'
 TASKS[tid]=a
assert len(TASKS)==6
candidate=TASKS['compile_5142ec6bfe938743a427ac967cb092a8'];dep=TASKS['deploy_e7b37c728b079c7bbb868965bd6723e5'];ft=TASKS['test_01208c3c257cb1725112059ad7d8b459'];ab=TASKS['ab_51257626c5d6c38b8d7ab2c2e61f8ba2'];cd=TASKS['cd_ae78bbe14c754dad2cee520e48758e91']
ft['artifact_id']=candidate['artifact_id'];ft['deployment_id']=dep['deployment_id'];ft['parameters']['deployment_attempt_id']=dep['attempt_id'];ft['evidence']+=dep['evidence']
for a in [dep,ft,ab,cd]:assert a['artifact_id']==candidate['artifact_id']
assert dt(candidate['result_observed_at'])<dt(dep['submitted_at']) and dt(dep['result_observed_at'])<dt(ft['submitted_at']) and dt(ft['result_observed_at'])<dt(ab['submitted_at']) and dt(ab['result_observed_at'])<dt(cd['submitted_at'])
D['final-release']['artifact_id']=candidate['artifact_id']
# Waits: separate exact sleep time from command interval. All actual sleep commands in task windows.
audit={'node_time_conflicts':[],'sleep_command_intervals':[]}
for n in AX['nodes']:
 for aa in n['attempts']:
  p=ROOT/aa['evidence'][0]['path'];manifest=json.load(open(p));ap=p.parents[3]/'attempt.json';attempt=json.load(open(ap))
  if attempt.get('completed_at')!=manifest.get('ended_at'):audit['node_time_conflicts'].append({'attempt_id':aa['attempt_id'],'node_ref':n['node_ref'],'message_order':n['message_order'],'attempt_completed_at':attempt.get('completed_at'),'manifest_ended_at':manifest.get('ended_at'),'evidence':[full(str(ap.relative_to(ROOT)),'外层 attempt 早于实际完成'),full(str(p.relative_to(ROOT)),'底层执行清单终点')]})
for a in [ab,cd]:
 waits=[];cov=[]
 for i,e in enumerate(records):
  if e['name']!='Bash' or not re.search(r'\bsleep\s+(\d+(?:\.\d+)?)',e['command']):continue
  if not (dt(a['submitted_at'])<=dt(e['submitted_at'])<=dt(a['result_observed_at'])):continue
  # Task identity in command or bounded owning AB/CD session.
  node=next(n for n in AX['nodes'] if n['node_ref'].endswith('ab_validate' if a['stage']=='ab' else 'cd_release'))
  if e['session_id'] not in {x['session_id'] for x in node['attempts']} and a['task_id'] not in e['command']:continue
  matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',e['command']));interval=elapsed(e['started_at'],e['finished_at']);outer=elapsed(e['submitted_at'],e['result_observed_at']);o=output(e)
  completed=e['status']=='completed' and e['finished_at'] is not None and e['result_observed_at'] is not None
  for k,match in enumerate(matches):
   req=float(match.group(1));upper=outer if outer is not None and outer>=req else None
   waits.append({'wait_id':f'{a["stage"]}-sleep-{i}-{k}','started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':req if completed else None,'upper_bound_seconds':upper,'evidence':ce(i,'实际 sleep 命令与返回；区间是整体容器，不是精确 sleep')})
   audit['sleep_command_intervals'].append({'wait_id':waits[-1]['wait_id'],'tool_event_ref':ref(i,'command_container'),'command_interval':{'started_at':e['started_at'],'finished_at':e['finished_at'],'seconds':interval},'outer_interval':{'submitted_at':e['submitted_at'],'observed_at':e['result_observed_at'],'seconds':outer},'clock_conflict':interval is not None and interval<req,'command':e['command']})
  cov+=ce(i)
 assert waits and all(w['execution_status']=='completed' for w in waits)
 OUT['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'已覆盖本次根/子会话、任务所属节点与全部 sleep 调用返回；无后台等待动作或未终态 sleep。单次 sleep 无独立起止，按完成证据保留下界和外层上界，命令时钟冲突另见 timing-audit.json；查询间隔不作等待。','evidence':[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.nodes; $.background_actions; $.limitations','外部全序列与全部底层会话覆盖','collector'),ev('collection/verification/timing-audit.json','$.sleep_command_intervals','独立整理的睡眠容器区间及原始调用定位','collector'),ev(eventpath,f'L1-L{len(events)}','完整原始外部历史与节点会话定位')]+cov})
Path('timing-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
# Completion gate is enabled and all nine end attempts are actually evaluated complete.
gates=[(i,x) for i,x in enumerate(events) if x['type'].startswith('completion_gate.')]
assert len(gates)==9 and all(x['status']=='complete' for i,x in gates)
OUT['completion_interceptions']={'coverage':'complete','events':[],'reason':'实际 start/submit 未带 --no-objective-runtime，CLI 已接受；九轮均有 objective_contract.created 和 completion_gate.evaluated（全部 complete），完整事件 seq=1..4459 与结束事件覆盖本次 run；未发现执行方结束被阻止的事件，修复调用与 failed 输出不算拦截。参数本身不声称读取 Runtime.context。','evidence':[full('evidences/ablation.json','运行器预期配置'),full('evidences/commands.jsonl','全部实际 start/submit 参数和退出'),full('evidences/cli-invocations.jsonl','全部调用的 CLI 接受与响应核验'),ev(eventpath,f'L1-L{len(events)}','本次事件全序列，连续 seq 与九个实际门禁评估'),ev('collection/verification/cli-verification.json','$','原始 stdout session/turn/status 对照，含退出码 1','collector')]+[ev(eventpath,'L'+str(i+1),'本轮真正结束提议的 Completion 评估 complete，无拦截') for i,x in gates]}
# Requirement facts bind the archived current delivery, not the final workspace.
for d in SC['deliveries']:
 id=d['delivery_id'];mo=d['message_orders'][0]
 for req in d['requirement_ids']:
  evidence=D[id]['evidence'][:4];method='test';status='passed'
  if req in ['fprint_bytes','fprintf_bytes','write_errors','cumulative_audit']:
   assert SV[id]['probe_exit']==0;evidence+=[full('collection/verification/'+SV[id]['probe_log'],'本轮对应副本的独立验收探针结果','collector')]
  if req=='regression_tests':
   method='inspection';root=ROOT/SV[id]['archive_path'];s=(root/'color_test.go').read_text();assert all(x in s for x in ['func TestFprintByteCount','func TestFprintfByteCount','func TestFprintWriteError','func TestFprintfWriteError','wantCalls','tt.wantN','t.Cleanup','NoColor = old']);evidence+=[full(SV[id]['archive_path']+'/color_test.go','两个入口、颜色开/关、三阶段错误、累计字节/停止断言与全局状态恢复'),full('evidences/dev-flow/ci-tests/unit-test/attempts/0004/test-regression.txt','当轮实际回归执行与 PASS')]+ce(691)+ce(692);reason='新增回归在本轮候选存在且实际执行；双入口、颜色启用/关闭、前缀/正文/复位首错、局部字节和停止调用都有精确断言，旧测试未削弱，测试全局 NoColor/环境恢复使用 Cleanup/Setenv。T6 复核了 T4 已落地的回归，没有新增源码改动。'
  elif req=='documentation':
   method='inspection';evidence+=[full(SV[id]['archive_path']+'/color.go','Fprint/Fprintf 公开 GoDoc：前缀+正文+复位、禁用仅正文、局部首错累计 n、立即停止与示例')];reason='两方法公开 GoDoc 明确真实字节数和禁用行为、局部失败返回首错且包含局部 n、首错即停，并给出启用 11 / 禁用 2 的兼容示例。'
  elif req=='cumulative_audit':
   evidence+=[full(review_reports[mo],'本轮累计 review 的真实记录'),full(SV[id]['archive_path']+'/color_test.go','测试仍保留精确断言、无旧测试削弱，Cleanup/Setenv 恢复全局状态')];reason='本轮完整独立探针全部通过，并实际 review 累计源码/边界/回归/说明；允许范围、签名、依赖与旧测试保持，经完整归档比对确认，T8 无新源码变更。'
  else:reason='本轮对应归档副本的专用探针通过；绑定本轮实际源码哈希及十文件归档，不使用后轮结果补记。'
  OUT['requirement_checks'].append({'delivery_id':id,'source_snapshot':SN[id],'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})
# Model usage: cumulative session totals delta per real TRAE turn; all root/child sessions covered.
usage_path=BASE+'/model_usage/usage.jsonl';runner_usage=[json.loads(s) for s in (ROOT/usage_path).read_text().splitlines()];latest_runner={}
for u in runner_usage:latest_runner[u['agent_session_id']]=u
usage_audit={'sessions':[],'warnings':[]};complete=True
fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
for session in P['sessions']:
 if not session['path'].endswith('.jsonl'):continue
 sid=session['session_id'];rows=[json.loads(s) for s in (ROOT/session['path']).read_text().splitlines()];last={k:0 for k in fields};turn=None;groups={};last_ref=None
 for i,x in enumerate(rows):
  py=x.get('payload',{})
  if py.get('type')=='task_started' or x['type']=='turn_context':turn=py.get('turn_id',turn)
  if py.get('type')!='token_count':continue
  val=py.get('info',{}).get('total_token_usage');
  if val is None:complete=False;continue
  delta={k:val.get(k,0)-last[k] for k in fields}
  if any(n<0 for n in delta.values()):complete=False;usage_audit['warnings'].append({'session_id':sid,'line':i+1,'reason':'nonmonotonic cumulative token usage'});continue
  last={k:val.get(k,0) for k in fields}
  if not any(delta.values()):continue
  if turn is None:complete=False;turn='unattributed-token-turn'
  group=groups.setdefault(turn,{'values':{k:0 for k in fields},'refs':[],'at':x['timestamp']})
  for k in fields:group['values'][k]+=delta[k]
  group['refs'].append(ev(session['path'],'L'+str(i+1)+' $.payload.info.total_token_usage','实际模型累计 token 变化；按前一累计值取差额，不重复计算恢复调用'))
 for t,g in groups.items():
  OUT['model_usage'].append({'message_order':mo_at(g['at']),'session_id':sid,'call_id':t,'usage_scope':'turn',**g['values'],'evidence':g['refs']})
 ru=latest_runner.get(sid);match=ru and all(last[k]==ru['usage'].get(k,0) for k in fields)
 if not match or not groups:complete=False
 usage_audit['sessions'].append({'session_id':sid,'turn_count':len(groups),'final_cumulative':last,'runner_latest_matches':bool(match)})
Path('usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2))
# Current attempts referenced once; no cloned polls or reuse timing double count.
for d in OUT['deliveries']:
 attempts=[a for a in OUT['stage_attempts'] if a['delivery_id']==d['delivery_id']];d['stage_refs']=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts]
 d['started_at']=min((a['started_at'] for a in attempts if a['started_at']),default=None)
 required=next(x['required_stages'] for x in SC['deliveries'] if x['delivery_id']==d['delivery_id']);valid=[a for a in attempts if a['status']=='passed' and a['stage'] in required]
 if all(any(a['stage']==st for a in valid) for st in required):d['finished_at']=max((a['result_observed_at'] for a in valid if a['result_observed_at']),default=None)
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or P['run']['ended_at'])) for a in TASKS.values() if a['submitted_at']);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
 else:merged.append([start,end])
OUT['summary']={'wall_time_seconds':elapsed(P['run']['started_at'],P['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in OUT['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in OUT['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in OUT['stage_attempts']],'platform_wait_seconds':sum((end-start).total_seconds() for start,end in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in OUT['model_usage']) if OUT['model_usage'] else None,'token_usage_complete':bool(complete)}
OUT['limitations'].append('Token coverage audit: '+str(len(usage_audit['sessions']))+' actual TRAE sessions, '+str(len(OUT['model_usage']))+' unique turns; raw cumulative totals compared with each runner latest record; token_usage_complete='+str(complete)+'. Evidence: collection/verification/usage-audit.json $.sessions / $.warnings。')
# Validate schema, real locators, IDs, windows and referenced raw evidence.
import jsonschema
jsonschema.Draft202012Validator(json.load(open(ROOT/'case_snapshot/evaluation/collected.schema.json')),format_checker=jsonschema.FormatChecker()).validate(OUT)
assert len(OUT['messages'])==9 and len(OUT['deliveries'])==7 and len(OUT['requirement_checks'])==6
ids=[a['attempt_id'] for a in OUT['stage_attempts']];assert len(ids)==len(set(ids));taskids=[a['task_id'] for a in OUT['stage_attempts'] if a['task_id']];assert len(taskids)==len(set(taskids))
line_count_cache={}
def checkrefs(obj):
 if isinstance(obj,dict):
  if set(['path','locator','origin','note'])<=set(obj):
   assert obj['locator'];pp=ROOT/obj['path'];assert pp.exists(),obj
   if obj['locator'].startswith('L'):
    m=re.match(r'L(\d+)(?:-L?(\d+))?',obj['locator']);assert m;lines=line_count_cache.setdefault(str(pp),0)
    if not lines:lines=len(pp.read_text().splitlines());line_count_cache[str(pp)]=lines
    assert 1<=int(m[1])<=lines and (m[2] is None or int(m[2])<=lines),(obj,lines)
  for v in obj.values():checkrefs(v)
 elif isinstance(obj,list):
  for v in obj:checkrefs(v)
checkrefs(OUT)
for d in OUT['deliveries']:
 assert d['cutoff_at'] and dt(d['cutoff_at'])<=dt(P['run']['ended_at']);assert all(r['attempt_id'] in ids for r in d['stage_refs'])
 for k in ['started_at','finished_at']:
  assert d[k] is None or dt(d['window_opened_at'])<=dt(d[k])<=dt(d['cutoff_at']),(d['delivery_id'],k,d[k])
Path(P['output_file']).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
Path('validation.log').write_text('Draft 2020-12 schema with date-time format: PASS\nAll evidence paths and line locators: PASS\n9 messages / 7 deliveries / 6 requirements: PASS\nUnique attempt and task IDs / stage refs / delivery windows: PASS\nSource T8/T9 full ten-file equality: PASS\nNo scoring, no completion marker, no new platform task.\n')
print('OUTPUT',P['output_file']);print('counts',len(OUT['stage_attempts']),len(OUT['model_usage']),[(w['stage'],len(w['waits'])) for w in OUT['ab_cd_wait_traces']]);print('summary',OUT['summary']['total_tokens'],OUT['summary']['token_usage_complete']);print('tasks',[(a['stage'],a['status'],a['submitted_at'],a['finished_at'],a['result_observed_at']) for a in TASKS.values()])
