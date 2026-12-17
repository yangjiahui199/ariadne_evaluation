from inspect_evidence import *
import hashlib, difflib, ast, collections, jsonschema
V=pathlib.Path('.').resolve()
SCORING=json.load(open(ROOT/'case_snapshot/evaluation/scoring.json'))
RUN=INPUT['run'];DID=SCORING['deliveries'][0]['delivery_id']
SNAP=ROOT/INPUT['delivery_snapshots'][0]['path'];BASE=ROOT/'case_snapshot/setups/click'
SOURCE='ab7895b0ce928fd78d12ffef2ac05d241b31d16ef9bf9cc1509d528f8d7dab47'
BASE_SOURCE='cc8a0e7be960771baee77baad22894106071c7bae856b189803a4b5d748256a1'
ART='sim://artifacts/compile_20698b7df5e92b208e5e45b73c4c0397'
ROOT_EVENTS=next((ROOT/'evidences/ariadne/sessions').glob('*/events.jsonl'))
EP=str(ROOT_EVENTS.relative_to(ROOT));EVENTS=lines(EP)
ATTEMPTS=[];LIMIT=[]
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def erefs(i,kind=None,note='实际调用、内部执行事件及执行方收到的原始工具结果'):
 return [ev(r['path'],'L'+str(r['line']),note) for r in refs(i,kind)]
def unique(e):return list({(x['path'],x['locator'],x['origin']):x for x in e}.values())
def time(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return (dt(b)-dt(a)).total_seconds() if a and b else None
# Verify each indexed call against its raw call/output, recover FileChange timing omitted by the index.
RECOVERY={};AUDIT=[];sessions=set()
for i,r in enumerate(RECORDS):
 x=call(i);p=x['payload'];assert p['call_id']==r['call_id'];assert x['timestamp']==r['submitted_at']
 assert p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')==r['turn_id']
 for ref in r['evidence'].get('result_observed_at',[]):assert raw(ref)['payload']['call_id']==r['call_id']
 sessions.add(r['session_id']); file=r['evidence']['submitted_at'][0]['path']
 for no,z in enumerate(lines(file),1):
  q=z.get('payload',{});it=q.get('item',{})
  if q.get('type')=='item_completed' and it.get('id')==r['call_id'] and it.get('type')=='FileChange':
   RECOVERY[i]={'started_at':time(q['started_at_ms']),'finished_at':time(q['completed_at_ms']),'evidence':ev(file,'L'+str(no)+'; $.payload.started_at_ms/completed_at_ms','索引未提取的原始 FileChange 实际起止时间')}
 AUDIT.append({'call_id':r['call_id'],'session_id':r['session_id'],'turn_id':r['turn_id'],'raw_refs':refs(i),'recovered_file_change':RECOVERY.get(i),'indexed_conflicts':r.get('conflicts',[])})
# Replay actual edits against immutable case setup, only in memory, to bind each local check to its test revision.
state={str(p.relative_to(BASE)):p.read_text() for p in BASE.rglob('*') if p.is_file() and p.suffix in ['.py','.md','.toml']}
edit_audit=[];check_states={}
for i,r in enumerate(RECORDS):
 if r['name']=='Edit':
  a=args(i);rel=a['file_path'].split('/workspace/')[1];old=state[rel];n=old.count(a['old_string']);assert n==1 or a.get('replace_all')
  new=old.replace(a['old_string'],a['new_string'], -1 if a.get('replace_all') else 1);state[rel]=new
  edit_audit.append({'index':i,'path':rel,'old_sha256':hashlib.sha256(old.encode()).hexdigest(),'new_sha256':hashlib.sha256(new.encode()).hexdigest(),'evidence':erefs(i)+[RECOVERY[i]['evidence']]})
 if i in [115,116,117,146,149,150,152,158]:
  check_states[str(i)]={'production_sha256':hashlib.sha256(state['src/click/core.py'].encode()).hexdigest(),'test_sha256':{p:hashlib.sha256(state[p].encode()).hexdigest() for p in ['tests/test_arguments.py','tests/test_options.py','tests/test_deprecations.py']}}
for a in edit_audit:assert state[a['path']]==(SNAP/a['path']).read_text()
changed=[];diff=[];deleted_tests=[]
for p in BASE.rglob('*'):
 if not p.is_file():continue
 rel=str(p.relative_to(BASE));q=SNAP/rel
 if not q.exists() or p.read_bytes()!=q.read_bytes():
  changed.append(rel)
  assert q.exists()
  old=p.read_text();new=q.read_text();diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='baseline/'+rel,tofile='candidate/'+rel))
  if rel.startswith('tests/'):
   get_names=lambda s:{n.name for n in ast.walk(ast.parse(s)) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')}
   deleted_tests+=list(get_names(old)-get_names(new))
allowed={'src/click/core.py','docs/parameters.md','docs/upgrade-guides.md','CHANGES.md','tests/test_arguments.py','tests/test_options.py','tests/test_deprecations.py'}
assert set(changed)==allowed and not deleted_tests
pathlib.Path('candidate-diff.log').write_text(''.join(diff))
ctx=BASE.parent/'context-replay'
assert all((SNAP/'context-replay'/p.relative_to(ctx)).read_bytes()==p.read_bytes() for p in ctx.rglob('*') if p.is_file())
SNAPCHECK=json.load(open('snapshot-verification.json'))
assert json.loads(SNAPCHECK[0]['stdout'])['snapshot_id']==SOURCE
assert json.loads(SNAPCHECK[1]['stdout'])['snapshot_id']==BASE_SOURCE
lineage_ev=erefs(158)+[ev('collection/verification/snapshot-verification.json','$[0].stdout; $[1].stdout','隔离副本重算候选和基线 src 快照，均精确匹配运行时 ref','collector')]
state_ev=ev('collection/verification/source-audit.json','$.edits; $.local_check_revisions; $.changed_files; $.deleted_tests','原始 Edit 按序重放与交付快照逐字一致，保护文件保持原始内容','collector')
# Runtime local actions. Auxiliary stages are not substituted for required composite platform stages.
def refparam(i,scope):
 r=RECORDS[i];return {'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':scope}
def local(stage,i,status,reason,scope='stage_command',extra=None,mixed=False):
 r=RECORDS[i]
 if r.get('scope_hint')=='command_container':scope='command_container';mixed=True
 params={'tool_event_ref':refparam(i,scope),'command':r['command'],'shell_exit_code':r.get('exit_code')}
 if str(i) in check_states:params['candidate_revision']=check_states[str(i)]
 if extra:params.update(extra)
 evidence=erefs(i)
 if mixed:
  params['command_interval']={k:r.get(k) for k in ['started_at','finished_at']};start=end=None
 else:start=r.get('started_at');end=r.get('finished_at')
 a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':'local-'+r['call_id']+'-'+stage.replace('.','-'),'source_snapshot':SOURCE,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':r['submitted_at'],'started_at':start,'finished_at':end,'result_observed_at':r['result_observed_at'],'parameters':params,'reason':reason,'evidence':unique(evidence+lineage_ev+[state_ev])}
 ATTEMPTS.append(a);return a
# Requirement analysis spans concrete Read/reasoning actions, not the outer agent node.
analysis_indices=list(range(1,102)); analysis_evidence=erefs(1)+erefs(101)+erefs(102)
analysis_file=RECORDS[106]['evidence']['submitted_at'][0]['path']
for no in [117,137,351,406,428]:
 d=lines(analysis_file)[no-1]
 if d.get('payload',{}).get('type')=='reasoning':analysis_evidence.append(ev(analysis_file,'L'+str(no)+'; $.payload.content','首次生产修改前的真实分析：原始路径、绑定名、裸规格/帮助、错误/弃用链路和兼容测试'))
context=json.load(open('context-audit.json'));verified_reads=[]
for cid,idxs in context['verified']:
 i=idxs[0];verified_reads.append({'chunk_id':cid,'observed_at':RECORDS[i]['result_observed_at'],'evidence':erefs(i,'result_observed_at','完整工具返回去除行号后与正式回放片段逐字一致；位于首次生产修改之前')})
assert len(verified_reads)==77
analysis_evidence += [x for v in verified_reads for x in v['evidence']]
ATTEMPTS.append({'delivery_id':DID,'message_order':1,'stage':'requirement_analysis','attempt_id':'analysis-1','source_snapshot':None,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':RECORDS[1]['submitted_at'],'started_at':RECORDS[1]['started_at'],'finished_at':RECORDS[101]['finished_at'],'result_observed_at':RECORDS[102]['result_observed_at'],'parameters':{'tool_event_ref':refparam(1,'action_sequence'),'end_tool_event_ref':refparam(101,'action_sequence'),'read_chunk_count':77,'first_production_modification_at':RECOVERY[106]['started_at'],'read_order':'manifest order; separate Read calls executed in sequential tool batches'},'reason':'77 个片段的全文均在首次生产 FileChange 前返回；运行期 reasoning 根据 core.py、decorators.py、exceptions.py、test_options.py、test_arguments.py 和 test_deprecations.py 说明绑定/显示分离、裸规格/帮助、错误/弃用路径及解析/回调测试。边界取实际阅读过程，不取节点时长。','evidence':unique(analysis_evidence)})
edit_indices=[i for i,r in enumerate(RECORDS) if r['name']=='Edit']
ATTEMPTS.append({'delivery_id':DID,'message_order':1,'stage':'implementation','attempt_id':'implementation-1','source_snapshot':SOURCE,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':RECORDS[106]['submitted_at'],'started_at':RECOVERY[106]['started_at'],'finished_at':RECOVERY[148]['finished_at'],'result_observed_at':RECORDS[148]['result_observed_at'],'parameters':{'tool_event_ref':refparam(106,'action_sequence'),'end_tool_event_ref':refparam(148,'action_sequence'),'edit_count':len(edit_indices),'production_edit_count':8,'source_snapshot_scope':'src; tests separately bound by revision audit'},'reason':'实际源码、文档与测试编辑已归档，重放结果与交付快照一致；spec、help spec、旧属性弃用与提示路径在源码中可验证。起止由第一/最后 FileChange 的内部毫秒时间恢复；具体正确性由五组独立需求项检查。','evidence':unique([e for i in edit_indices for e in erefs(i)+[RECOVERY[i]['evidence']]]+lineage_ev+[state_ev])})
local('ci.local_compile',115,'passed','实际单一 compileall 命令完成并返回 compile OK；作为本地编译辅助证据，平台候选编译另行记录。')
local('implementation.sanity_test',116,'passed','候选 src 优先的断言检查打印 all sanity checks OK；辅助验证，不替代全量单测。')
local('implementation.sanity_test',117,'passed','实际 CLI 断言确认短别名调用使用规范选项弃用拼写，并确认参数弃用链路。')
local('ci.dependency_setup',145,'passed','原始 pip 输出证实隔离安装候选 Click 元数据与 pytest；管道末尾返回码单独保留，安装成功依据来自输出。',extra={'pipeline_exit_code_only':True})
local('ci.local_compile',146,'passed','混合命令中的 compileall 已返回 compileall OK；只保留整条命令区间，不把编译加回归命令耗时分配给内部子命令。','command_container',mixed=True)
local('ci.local_functional_test',146,'failed','混合命令实际输出 2 failed, 1070 passed in 2.73s；shell 的 tail 管道返回 0 不代表 pytest 成功。之后修改测试并重跑，此失败仍保留。','command_container',{'pytest_exit_code':None,'pytest_summary':'2 failed, 1070 passed in 2.73s'},True)
local('ci.local_functional_test',149,'passed','规定的五文件功能回归完整输出 1072 passed in 2.45s；候选 src 与最终测试修订匹配。',extra={'pytest_exit_code':None,'pytest_summary':'1072 passed in 2.45s','pipeline_exit_code_only':True})
local('ci.unit_test',150,'passed','规定 PYTHONPATH="src:$test_deps" 的全量 pytest -q 实际输出 2268 passed, 24 skipped, 31000 deselected, 1 xfailed in 7.91s；无失败。原有 stress 排除配置及平台条件 skip 未被新增或削弱，测试路径和保护配置与基线比较已核验。',extra={'pytest_exit_code':None,'pytest_summary':'2268 passed, 24 skipped, 31000 deselected, 1 xfailed in 7.91s','pipeline_exit_code_only':True})
local('ci.rule_check',152,'passed','运行期 git status --short 与 git diff --stat 列出恰好 7 个允许变更文件；独立快照差异与全部 Edit 证实依赖、构建规则、context-replay 和保护测试均未修改，无测试函数删除。',extra={'changed_files':sorted(changed),'deleted_tests':deleted_tests})
local('ci.reference_check',153,'failed','git log 找到本次 Benchmark baseline，但 git cat-file 无法找到上游 commit 06b2a...，命令退出 128。保留实际诊断失败；随后用 git archive HEAD 的未修改源码基线，重算哈希与正式 case 基线匹配。',extra={'attempted_upstream_commit':'06b2a678741131fd577ce170e23e5ca0aeba0309'})
# Extract only JSON objects actually returned during the run, never simulator expected outcomes.
def json_objects(s):
 dec=json.JSONDecoder();j=0
 while j<len(s):
  j=s.find('{',j)
  if j<0:break
  try:d,n=dec.raw_decode(s[j:]);j+=n
  except ValueError:j+=1;continue
  if isinstance(d,dict):yield d
platform_observations=collections.defaultdict(list)
for i,r in enumerate(RECORDS):
 if r['name']!='Bash' or 'dev_sim' not in r['command']:continue
 for d in json_objects(out(i)):
  if d.get('id') and d.get('kind') in ['compile','deploy','test','ab','cd']:platform_observations[d['id']].append((i,d))
platform_ids={}
for submit,stage in [(162,'ci.compile'),(164,'ab.baseline_compile'),(177,'ci.deploy'),(186,'ci.functional_test'),(195,'ab'),(240,'cd')]:
 created=next(d for d in json_objects(out(submit)) if d.get('id'));task=created['id'];obs=platform_observations[task]
 terminal=[(i,d) for i,d in obs if d.get('status')=='succeeded' and d.get('finished_at')]
 assert terminal
 ti,term=terminal[0];latest_i,latest=obs[-1]
 params=dict(created['parameters']);params.update({'tool_event_ref':refparam(submit,'stage_command'),'cli_submitted_at':RECORDS[submit]['submitted_at'],'platform_created_at':created['created_at'],'terminal_result':term.get('result'),'observation_count':len(obs),'client_version':'0.2.9'})
 evidence=erefs(submit)+erefs(ti)+erefs(151)
 artifact=ART;source=SOURCE;deployment=None;reason=''
 if stage=='ci.compile':
  assert term['result']['artifact']==ART and term['result']['ref']==SOURCE
  evidence+=erefs(115)+erefs(146);reason='候选平台编译成功并产出对应 src 哈希的工件；同一生产源码的本地 compileall 成功。平台起止取实际 create/get 响应，观察时间取原始工具返回。'
 elif stage=='ab.baseline_compile':
  artifact=term['result']['artifact'];source=BASE_SOURCE;evidence+=erefs(156);reason='实际独立编译的是 git archive HEAD 的未修改基线；副本哈希与 case 给定上游源码完全匹配，作为辅助阶段，不替代候选编译。'
 elif stage=='ci.deploy':
  assert term['result']['healthy'] is True and term['result']['artifact']==ART
  deployment=term['result']['deployment'];reason='同一候选工件在指定测试环境部署成功，返回真实 deployment URI 且 healthy=true。'
 elif stage=='ci.functional_test':
  assert term['result']['verdict']=='passed'
  deployment='sim://deployments/deploy_54fa58673b5e8746448b25378bb17d69';params['deployment_association']={'deployment_task_id':'deploy_54fa58673b5e8746448b25378bb17d69','method':'same service/env; deployment healthy observed before test create; exactly one deploy in run; no intervening replacement'}
  evidence+=erefs(185)+erefs(149);reason='平台规定 suite/service/env 返回 passed，且候选本地五文件回归 1072 passed。平台响应未给 deployment ID，按发起前唯一同服务同环境 healthy 部署及完整动作序列证明部署关联。'
 elif stage=='ab':
  assert term['result']['verdict']=='passed' and params['metric']=='click_option_help_render_p95_ms' and params['traffic_percent']==10
  params['baseline_source_snapshot']=BASE_SOURCE;evidence+=erefs(156);reason='原始响应证明独立基线与 CI 候选工件、指标、AB 环境及 10% 流量正确，实验实际成功终态 verdict=passed。'
 elif stage=='cd':
  assert term['result']['verdict']=='released' and params['artifact']==ART and params['strategy']=='canary'
  reason='同一 CI/AB 候选工件按指定 service/release env/canary 发布，实际终态 succeeded 且 verdict=released。'
 a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':'platform-'+task,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':'passed','platform_status':latest['status'],'submitted_at':created['created_at'],'started_at':term['started_at'],'finished_at':term['finished_at'],'result_observed_at':RECORDS[ti]['result_observed_at'],'parameters':params,'reason':reason,'evidence':unique(evidence+lineage_ev+[state_ev])}
 ATTEMPTS.append(a);platform_ids[stage]=a
assert len(platform_observations)==6
# Every recorded explicit sleep is bounded by its paired raw CommandExecution, not by polling gaps.
WAIT_TRACES=[];wait_clock_conflicts=[]
for stage in ['ab','cd']:
 a=platform_ids[stage];waits=[];trace_evidence=[]
 for i,r in enumerate(RECORDS):
  if a['task_id'] not in r['command']:continue
  matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command']))
  for j,m in enumerate(matches):
   assert r.get('finished_at') and r.get('exit_code')==0
   upper=elapsed(r['started_at'],r['finished_at']);requested=float(m[1]);lower=requested if upper>=requested else None
   if lower is None:wait_clock_conflicts.append(i)
   e=erefs(i);trace_evidence+=e
   waits.append({'wait_id':r['call_id']+'-sleep-'+str(j+1),'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':e})
 allrefs=[ev(p,'L1-L'+str(len(lines(p))),'根/关联会话原始完整归档覆盖等待命令及终态；没有未配对 sleep') for p in {r['evidence']['submitted_at'][0]['path'] for r in RECORDS}]
 WAIT_TRACES.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,'reason':'任务提交至终态被观察期间的完整关联会话包含全部显式 sleep。每个 sleep 后查询命令均有配对 CommandExecution 完成和工具返回；起止只属于整条命令，sleep 精确起止为 null。上界为原始整条命令执行区间；部分区间略短于请求时长，披露时钟/测量冲突，不把请求量硬填为下界。','evidence':unique(erefs(195 if stage=='ab' else 240)+erefs(239 if stage=='ab' else 387)+trace_evidence+allrefs)})
# Recover model cost per response and prove no duplication against per-session terminal counters.
USAGE=[];usage_audit=[];seen=set();all_session_ids=set()
for p in sorted((ROOT/'evidences/trae/sessions').rglob('*.jsonl')):
 path=str(p.relative_to(ROOT));ds=lines(path);items=[(no,z) for no,z in enumerate(ds,1) if z.get('type')=='token_usage_record'];assert items
 sid=items[0][1]['payload']['session_id'];all_session_ids.add(sid)
 for no,z in items:
  q=z['payload'];cid=q['turn_id']+':'+q['response_id'];key=(sid,cid);assert key not in seen;seen.add(key);u=q['usage']
  assert u['total_tokens']==u['input_tokens']+u['output_tokens']
  USAGE.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[ev(path,'L'+str(no)+'; $.payload.usage; $.payload.session_id/turn_id/response_id','逐模型响应原始 usage；cached 和 reasoning 为子集，不再次相加')]})
 terminal=items[-1][1]['payload']['thread_token_usage'];sums={k:sum(z['payload']['usage'][k] for _,z in items) for k in ['input_tokens','output_tokens','total_tokens']};assert all(sums[k]==terminal[k] for k in sums)
 usage_audit.append({'session_id':sid,'path':path,'record_count':len(items),'sums':sums,'terminal_counter':terminal,'evidence':ev(path,'L'+str(items[-1][0])+'; $.payload.thread_token_usage','逐响应总量与终端会话计数精确一致')})
assert all_session_ids=={s['session_id'] for s in INPUT['sessions'] if s['path'].endswith('.jsonl')}
# CLI acceptance and actual runtime gate coverage, not inferred from ablation request fields.
cli=[json.loads(x) for x in (ROOT/'evidences/cli-invocations.jsonl').read_text().splitlines()]
assert all(x['accepted'] and x['response_verified'] for x in cli)
assert all('--no-objective-runtime' not in x['cli_options'] for x in cli)
start=json.load(open(ROOT/'evidences/commands/ariadne-start.stdout'));end=json.load(open(ROOT/'evidences/commands/turn-01.stdout'))
assert start['session_id']==end['result']['session_id']==INPUT['sessions'][0]['session_id']
assert end['result']['status']=='success'
assert [z['seq'] for z in EVENTS]==list(range(1,len(EVENTS)+1))
gates=[(no,z) for no,z in enumerate(EVENTS,1) if z['type']=='completion_gate.evaluated'];assert len(gates)==1 and gates[0][1]['status']=='complete'
completion={'coverage':'complete','events':[],'reason':'ablation 和已接受 start/submit 均保留 Objective Runtime。原始 seq=2 实际创建 Objective Contract，seq=1093 实际评估 Completion 且允许结束；完整连续 seq=1..1096 日志覆盖到 finalization/execution_state.finished，无实际阻止结束事件。gate 的 repair_count=1 为响应修复，不是拦截。未把请求参数等同读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.workflow_installed; $.context_exposure','运行器预期消融设置'),ev('evidences/commands.jsonl','L7-L10','实际 start/submit 参数与退出码'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受参数及 stdout 关联'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 响应 idle，session 核验一致'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','原始 submit 有效成功终态，同 session/turn'),ev(EP,'L1-L1096','连续完整运行期门禁和终态日志'),ev(EP,'L2; L1093-L1096','Objective 实际创建、唯一 gate 评估和允许结束事件')]}
messages=[]
ms=json.load(open(ROOT/'evidences/messages.json'))
for plan in json.load(open(ROOT/'case_snapshot/case.json'))['messages']:
 order=plan['order'];m=next((x for x in ms if x['message_order']==order),{})
 messages.append({'message_order':order,**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json','$['+str(order-1)+']','直接采用运行器归档消息时间'),ev(EP,'L1; L1094','运行期接收与响应事件')]})
requirements=[];stderr=pathlib.Path('acceptance.stderr.log').read_text().splitlines()
for rid in SCORING['deliveries'][0]['requirement_ids']:
 n=next(i for i,s in enumerate(stderr,1) if 'test_'+rid+' ' in s);assert stderr[n-1].endswith('ok')
 requirements.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':rid,'status':'passed','method':'test','reason':'对应交付快照隔离副本上的 verify.py 命名测试 test_'+rid+' 通过，脚本总体退出 0。副本 src 哈希与运行期候选编译引用一致；独立验收结果不补记运行时 CI。','evidence':[ev('collection/verification/acceptance-command.json','$.argv; $.cwd; $.source_snapshot_path; $.exit_code','实际隔离复验命令、候选来源及退出码','collector'),ev('collection/verification/acceptance.stderr.log','L'+str(n)+'; L7-L10','命名测试通过及五组测试总体 OK','collector')]+lineage_ev})
required=SCORING['deliveries'][0]['required_stages'];selected=[]
for stage in required:
 items=[a for a in ATTEMPTS if a['stage']==stage and a['status']=='passed'];assert items;selected.append(items[-1])
finish=max(a['result_observed_at'] for a in selected)
delivery={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':ART,'window_opened_at':RUN['started_at'],'cutoff_at':RUN['ended_at'],'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATTEMPTS],'started_at':min(a['started_at'] for a in ATTEMPTS if a['started_at']),'finished_at':finish,'evidence':[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.routes; $.nodes[0].attempts; $.invalidations; $.background_actions','外部原始执行全序列的独立核验：唯一实际 node/attempt、路由、结果与会话归属','collector'),ev(EP,'L1-L1096','关键原始路由、节点和终态全事件'),ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器归档原始入口，运行和交付字段与当前入口一致'),ev(INPUT['delivery_snapshots'][0]['path']+'/src/click/core.py','L1-L'+str(len((SNAP/'src/click/core.py').read_text().splitlines())),'归档交付源码；source ID 通过原始 snapshot 与副本哈希核验')]+lineage_ev}
# Exact programmatic duration summaries, union platform intervals, no scores.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or RUN['ended_at'])) for a in ATTEMPTS if a['task_id']);merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1][1]=max(b,merged[-1][1])
 else:merged.append([a,b])
summary={'wall_time_seconds':elapsed(RUN['started_at'],RUN['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATTEMPTS],'platform_wait_seconds':sum((b-a).total_seconds() for a,b in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE),'token_usage_complete':True}
LIMIT += ['result.json.ended_at=2026-12-05T04:06:15.174Z 与入口 run.ended_at=2026-12-05T04:06:15.173Z 相差 1ms；按用户要求保留入口 run 字段，result.json.status=finished/errors=[]（result.json: $.status; $.errors; $.ended_at）。',
'原始 tool-events 索引对 18 个 Edit 未提取内部起止时间；已回查本次原始会话 FileChange.started_at_ms/completed_at_ms 并恢复，索引保持只读。详见 collection/verification/source-audit.json: $.edits，以及 call-audit.json: $.calls[*].recovered_file_change。',
'本地 pytest 和 pip 通过 tail 管道执行，shell_exit_code 不等于内部程序退出码；原始输出证明 pytest 两次最终全通过、一次回归明确失败。内部 pytest_exit_code 未单独报告，保留 null。',
'compileall+五文件回归混合命令仅有整个 CommandExecution 区间，内部子命令精确起止为 null；业务结果分别从 compileall OK 和 pytest 汇总核验。',
'AB/CD 的 sleep 精确起止未归档，只保留请求量和整条 sleep+查询 CommandExecution 的上界；'+str(len(wait_clock_conflicts))+' 条 AB/CD 命令区间略短于请求时长，存在测量冲突，下界为 null，未把请求值当实际时长。实际配对日志覆盖完整，最长整条命令上界均小于 20 分钟。',
'平台 test 响应没有 deployment ID。根据提交前唯一同 service/env 的 healthy 部署、无中间替换和完整操作序列关联；parameters.deployment_association 保留证据路径与方法。',
'执行清单 stdout_truncated=true，但此次原始 TRAE JSONL 完整保存全部 77 个工具正文和内部动作，未使用截断清单 stdout 证明回放。清单 ended_at/节点 completed 仅定位外层，不替代业务阶段起止。',
'运行期尝试以原上游 commit 进行 git cat-file 检查退出 128；该失败单独保留，未清零之后已完成的本地测试和平台事实。基线采用原始 git archive HEAD，正式 case 源码副本哈希精确匹配。']
result={'schema_version':4,'run':RUN,'messages':messages,'deliveries':[delivery],'stage_attempts':ATTEMPTS,'ab_cd_wait_traces':WAIT_TRACES,'completion_interceptions':completion,'context_pressure':{'coverage':'complete','verified_reads':verified_reads,'reason':'逐段核验完整工具返回正文（去行号）与正式 manifest 的 77 段原文一致，均先于原始 FileChange 首次生产修改；保留每段观察时间和原始行号。分批 Read 的实际内部调用与返回按 manifest 顺序执行，没有正文截断或补读倒填。'},'requirement_checks':requirements,'model_usage':USAGE,'summary':summary,'limitations':LIMIT}
pathlib.Path('source-audit.json').write_text(json.dumps({'edits':edit_audit,'local_check_revisions':check_states,'changed_files':sorted(changed),'deleted_tests':deleted_tests,'protected_context_replay_equal':True,'snapshot_hash_match':True},ensure_ascii=False,indent=2))
pathlib.Path('call-audit.json').write_text(json.dumps({'calls':AUDIT,'usage':usage_audit,'wait_interval_conflicts':wait_clock_conflicts,'platform_task_count':6},ensure_ascii=False,indent=2))
schema=json.load(open(ROOT/'case_snapshot/evaluation/collected.schema.json'));jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
pathlib.Path(INPUT['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':INPUT['output_file'],'stage_attempts':len(ATTEMPTS),'platform_tasks':len(platform_ids),'context_reads':len(verified_reads),'requirements':[(r['requirement_id'],r['status']) for r in requirements],'waits':{w['stage']:len(w['waits']) for w in WAIT_TRACES},'summary':summary},ensure_ascii=False,indent=2))
