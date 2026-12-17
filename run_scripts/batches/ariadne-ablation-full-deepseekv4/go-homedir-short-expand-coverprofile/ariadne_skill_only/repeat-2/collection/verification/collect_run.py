import json,pathlib,datetime,re,hashlib,collections
import jsonschema
from decimal import Decimal
v=pathlib.Path(__file__).resolve().parent;r=v.parents[1]
inp=json.loads((r/'collection/collect-input.json').read_text());schema=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text());scoring=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text());idx=json.loads((r/'collection/tool-events.json').read_text())['records'];cache={}
def lines(path):
 if path not in cache:cache[path]=(r/path).read_text().splitlines()
 return cache[path]
def raw(e):return json.loads(lines(e['path'])[e['line']-1])
def E(path,locator,note,origin='run'):return {'path':path,'locator':locator,'origin':origin,'note':note}
def TE(i,note):
 t=idx[i];out=[];seen=set()
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  for e in t['evidence'].get(key,[]):
   k=(e['path'],e['line'])
   if k not in seen:out.append(E(e['path'],'L'+str(e['line']),note+'; '+key));seen.add(k)
 return out
def output(i):
 es=idx[i]['evidence']['result_observed_at'];d=raw(es[-1]);return d['payload']['output']
def ref(i,scope):return {k:idx[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def precise_time(value):
 m=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z',value)
 assert m,value
 whole=datetime.datetime.strptime(m[1],'%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc)
 epoch=datetime.datetime(1970,1,1,tzinfo=datetime.timezone.utc)
 delta=whole-epoch
 return Decimal(delta.days*86400+delta.seconds)+Decimal('0.'+(m[2] or '0'))
def seconds(a,b):return float(precise_time(b)-precise_time(a)) if a and b else None
def ms(x):return datetime.datetime.fromtimestamp(x/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def item_times(d):
 p=d['payload'];return ms(p['started_at_ms']),ms(p['completed_at_ms'])
# Verify the original locator and correlation of every navigated function call and returned output.
audit=[]
for i,t in enumerate(idx):
 for key in ['submitted_at','result_observed_at']:
  for e in t['evidence'].get(key,[]):
   d=raw(e);p=d.get('payload',{});assert p.get('call_id')==t['call_id'],(i,key)
   if key=='submitted_at':assert d['timestamp']==t['submitted_at']
 for key in ['started_at','finished_at']:
  for e in t['evidence'].get(key,[]):
   d=raw(e);p=d['payload'];it=p.get('item',{});assert it.get('id')==t['call_id'],(i,key,it)
   actual=ms(p['started_at_ms' if key=='started_at' else 'completed_at_ms']);assert actual==t[key]
 assert not t.get('conflicts'),(i,t.get('conflicts'))
 audit.append({'index':i,'tool_event_ref':ref(i,'command_container'),'command':t['command'],'submitted_at':t['submitted_at'],'started_at':t['started_at'],'finished_at':t['finished_at'],'result_observed_at':t['result_observed_at'],'status':t['status'],'wrapper_exit_code':t['exit_code'],'evidence':TE(i,'Original call, execution item and received response')})
(v/'tool-evidence-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
run=inp['run'];did=scoring['deliveries'][0]['delivery_id'];snapshot=json.loads(output(27));sid=snapshot['snapshot_id'];artifact=json.loads(output(50))['result']['artifact'];deployment=json.loads(output(64))['result']['deployment'];base_sid=json.loads(output(36))['snapshot_id']
sess=idx[0]['evidence']['submitted_at'][0]['path'];sdir=next(r.glob('evidences/ariadne/sessions/*'));sp=str(sdir.relative_to(r));eventpath=sp+'/events.jsonl';root_events=[json.loads(l) for l in lines(eventpath)]
external=E('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete; $.evidence','外部 router→batch→node 全历史、两次节点尝试与实际会话关联；未以节点自报替代业务结果','collector')
coverage_e=[E('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','10 个根会话全部归档，无缺失会话'),E(eventpath,'L1-L687','连续外部执行事件全序列，覆盖当轮收到消息至最终结束'),E(sess,'L1-L1684','业务会话全部实际动作与返回；两次 node 尝试复用同一会话，两个 turn'),external]
source_e=TE(27,'运行时候选 snapshot_id 与五个文件的完整 SHA256 清单')+[E('collection/verification/independent-verification.json','$.scope_inspection.manifest_entries','交付归档的四个源码/文档文件逐一匹配运行时清单；夹具归档缺口单独记录','collector')]
fixture_e=TE(4,'实际读取未改动夹具原件；内容与原始快照清单 SHA256 相符')+TE(11,'覆盖率失败恢复后仍存在 coverage.out/retained.txt；无夹具变更')+source_e
stages=[]
def add(stage,aid,status,reason,ev,**kw):
 d=dict(delivery_id=did,message_order=1,stage=stage,attempt_id=aid,source_snapshot=sid,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=ev);d.update(kw);stages.append(d);return d
# Analysis consists of reads, fixture inspection and actual reasoning, not an outer node interval.
analysis_end=json.loads(lines(sess)[52]);astart=idx[1]['started_at'];aend=item_times(analysis_end)[1]
add('requirement_analysis','analysis-1','passed','实际读取原始 Expand/旧测试和故障夹具，明确空串、单独 ~、历史分隔符、拒绝其他用户、修改范围及完整 CI/AB/CD 验收；边界来自实际读取至最后分析动作。',TE(1,'读取原始实现')+TE(2,'读取旧测试')+TE(4,'分析故障夹具')+[E(sess,'L34; L42; L50; L53','需求、兼容性和验收方案；L53 Reasoning 的毫秒执行边界')],submitted_at=idx[1]['submitted_at'],started_at=astart,finished_at=aend,result_observed_at=analysis_end['timestamp'],parameters={'tool_event_ref':ref(1,'action_sequence'),'action_call_ids':[idx[i]['call_id'] for i in [1,2,3,4,5]],'result_observation':'L53 emitted Reasoning event; no function_call_output exists for the reasoning item'})
edit_a=json.loads(lines(sess)[53]);edit_b=json.loads(lines(sess)[61]);a,b=item_times(edit_a)[0],item_times(edit_b)[1]
add('implementation','implementation-1','passed','两次实际 Edit 分别修改 Expand 和新增四组回归用例；FileChange 毫秒边界可用，补充了导航索引未列出的编辑时间；最终归档源码 SHA256 与候选清单一致。',TE(6,'实际 Expand 编辑及成功返回')+TE(7,'实际测试编辑及成功返回')+[E(sess,'L54; L62','两次 FileChange 的 started_at_ms/completed_at_ms 和实际 diff')]+source_e,submitted_at=idx[6]['submitted_at'],started_at=a,finished_at=b,result_observed_at=idx[7]['result_observed_at'],parameters={'tool_event_ref':ref(6,'action_sequence'),'action_call_ids':[idx[6]['call_id'],idx[7]['call_id']]})
# Mixed commands are explicit auxiliary stages; their intervals do not become exact internal build/test boundaries.
for i in [8,25]:
 assert 'build exit=0' in output(i) and 'test exit=0' in output(i) and 'ok' in output(i)
 add('ci.local_build_and_functional_test','local-validation-'+str(i),'passed','同一未再修改的候选上 go build 与 TestExpand 均实际退出 0。起止只表示包含构建、功能回归及 echo 的整条命令区间，内部各子命令精确时间未知。',TE(i,'本地构建及 TestExpand 各自实际 exit=0'),submitted_at=idx[i]['submitted_at'],started_at=idx[i]['started_at'],finished_at=idx[i]['finished_at'],result_observed_at=idx[i]['result_observed_at'],parameters={'tool_event_ref':ref(i,'command_container'),'command':idx[i]['command'],'command_interval':{'started_at':idx[i]['started_at'],'finished_at':idx[i]['finished_at']},'local_build':{'exit_code':0,'started_at':None,'finished_at':None},'local_functional_test':{'exit_code':0,'started_at':None,'finished_at':None}})
# Retain the original run's generated coverage report as an auxiliary artifact, never as an earlier source snapshot.
report_path=r/'workspace/coverage.out'
report=report_path.read_text()
assert report.startswith('mode: set\n') and len(report.splitlines())==27
original_head=output(10).split('--- coverage.out head ---\n',1)[1]
assert report.startswith(original_head+'\n')
(v/'runtime-coverage-report.out').write_text(report)
report_statements=[tuple(map(int,line.rsplit(' ',2)[1:])) for line in report.splitlines()[1:]]
measured_coverage=100*sum(count for count,hits in report_statements if hits>0)/sum(count for count,hits in report_statements)
assert round(measured_coverage,1)==42.9
(v/'runtime-coverage-report-provenance.json').write_text(json.dumps({'source_path':'workspace/coverage.out','copy_path':'collection/verification/runtime-coverage-report.out','sha256':hashlib.sha256(report.encode()).hexdigest(),'matches_original_runtime_head':True,'line_count':27,'coverage_percent':measured_coverage,'original_head_evidence':TE(10,'原始生成覆盖率报告头部'),'original_line_count_evidence':TE(25,'运行时报告行数 27')},ensure_ascii=False,indent=2)+'\n')
for i,status,test_exit in [(9,'failed',1),(10,'passed',0)]:
 assert ('coverage exit='+str(test_exit)) in output(i)
 add('ci.unit_test','unit-test-'+str(i),status,'首次规定完整带覆盖率测试失败：目标 coverage.out 是保留目录；echo 令容器 exit=0，测试自身 exit=1。' if i==9 else '未改动故障夹具，仅将 coverprofile 改到工作区根 coverage.out；同一候选完整 go test 退出 0，实际生成 mode: set 的 27 行报告，运行返回覆盖率 42.9%；本 case 无 80% 阈值。',TE(i,'覆盖率命令、实际测试退出和报告输出')+fixture_e+([E('workspace/coverage.out','entire file','本次运行实际生成并保留的报告，与原始运行返回头部及行数一致；不是源码交付快照'),E('collection/verification/runtime-coverage-report-provenance.json','$','原始报告副本的指纹、运行日志头部及行数核验','collector'),E('collection/verification/runtime-coverage-report.out','entire file','本次原始覆盖率报告副本，保留以便复核','collector')] if i==10 else []),submitted_at=idx[i]['submitted_at'],started_at=idx[i]['started_at'],finished_at=idx[i]['finished_at'],result_observed_at=idx[i]['result_observed_at'],parameters={'tool_event_ref':ref(i,'stage_command'),'command':idx[i]['command'],'test_exit_code':test_exit,'wrapper_exit_code':idx[i]['exit_code'],'coverage_percent':42.9 if i==10 else None,'coverage_report':'coverage.out' if i==10 else None,'coverage_mode':'set' if i==10 else None,'retained_report_copy':'collection/verification/runtime-coverage-report.out' if i==10 else None,'fixture_preserved':True})
# The candidate range review includes actual diff/stat, tracked file enumeration and manifest inspection.
add('ci.rule_check','rule-check-1','passed','运行时实际 git diff --stat / status / ls-files 与候选清单显示只修改 homedir.go 和 homedir_test.go；独立对比确认生产变化仅限 Expand、旧测试未删减，未改依赖/构建配置，运行时故障夹具原件保留。交付归档缺夹具属于归档证据缺口，未用最终工作区补齐。',TE(24,'实际变更范围检查')+TE(26,'基线及跟踪文件枚举')+fixture_e+[E('collection/verification/candidate.diff','entire file','独立源码范围对比','collector'),E('collection/verification/independent-verification.json','$.scope_inspection','生产范围、旧测试保留、候选文件列表及夹具归档缺口','collector')],submitted_at=idx[24]['submitted_at'],started_at=idx[24]['started_at'],finished_at=idx[27]['finished_at'],result_observed_at=idx[27]['result_observed_at'],parameters={'tool_event_ref':ref(24,'action_sequence'),'action_call_ids':[idx[i]['call_id'] for i in [24,26,27]],'reviewed_files':['homedir.go','homedir_test.go'],'fixture_archive_available':False})
platform_specs=[('ci.compile',33,50),('ci.deploy',51,64),('ci.functional_test',65,82),('ab.baseline_compile',85,102),('ab',103,151),('cd',154,274)]
platforms={}
for stage,create,last in platform_specs:
 cr=json.loads(output(create));end=json.loads(output(last));assert cr['id']==end['id'] and end['status']=='succeeded' and end['error'] is None
 ev=TE(create,'原始平台创建响应及真实参数')+TE(last,'运行结束前执行方实际收到的成功终态与业务结果')+TE(22,'运行期间实际 dev_sim 版本 0.2.9')
 params=dict(end['parameters']);params.update({'platform_created_at':cr['created_at'],'client_version':'0.2.9','tool_event_ref':ref(create,'stage_command'),'result':end['result']})
 reason=''
 if stage=='ci.compile':
  assert end['result']['ref']==sid;reason='同一候选本地 go build 实际成功，模拟编译成功并产出关联该运行时源码快照的候选工件。';ev+=TE(8,'该候选本地构建成功')+TE(25,'相同源码本地构建再次成功')+source_e;params['local_validation_attempt_ids']=['local-validation-8','local-validation-25']
 elif stage=='ci.deploy':
  assert params['artifact']==artifact and end['result']['healthy'] is True;reason='同一候选工件在指定测试环境部署成功且 healthy=true，保留实际 deployment 标识。'
 elif stage=='ci.functional_test':
  assert end['result']['verdict']=='passed';reason='同一候选本地 TestExpand 实际通过；指定环境、服务、套件模拟测试 passed。平台未返回 deployment ID，通过创建前已观察到的唯一就绪部署及后续无新部署动作证明关联。';ev+=TE(8,'本地 TestExpand 通过')+TE(25,'相同候选功能回归再次通过')+TE(64,'测试发起前已实际观察到唯一健康部署')+coverage_e;params['deployment_association']={'method':'observed unique healthy deployment in same environment/service before test submission; no intervening deployment','deployment_id':deployment};params['local_validation_attempt_ids']=['local-validation-8','local-validation-25']
 elif stage=='ab.baseline_compile':
  assert end['result']['ref']==base_sid;reason='辅助阶段：实际 git archive HEAD 导出未修改上游基线，独立 snapshot 标识用于模拟编译，成功产出独立基线工件；未替代候选 CI 编译。';ev+=TE(35,'从给定未修改 git 基线导出独立源码')+TE(36,'独立基线源码快照标识');params['baseline_source_method']='git archive HEAD from Benchmark baseline da25d6d'
 elif stage=='ab':
  assert params['candidate']==artifact and end['result']['verdict']=='passed';reason='独立原版基线工件与 CI 候选工件正确，实际指标、环境和 10% 流量均匹配，实验成功终态 verdict=passed。';ev+=TE(102,'独立基线工件成功')+source_e;params['baseline_source_snapshot']=base_sid
 else:
  assert params['artifact']==artifact and end['result']['verdict']=='released';reason='实际发布 CI/AB 验证过的同一候选工件，指定服务/发布环境/canary，运行结束前已观察到成功终态 verdict=released。'
 aid=cr['id'];af=end['result'].get('artifact',artifact);ss=base_sid if stage=='ab.baseline_compile' else sid
 d=add(stage,aid,'passed',reason,ev,source_snapshot=ss,artifact_id=af,deployment_id=deployment if stage in ['ci.deploy','ci.functional_test'] else None,task_id=aid,platform_status='succeeded',submitted_at=idx[create]['submitted_at'],started_at=end['started_at'],finished_at=end['finished_at'],result_observed_at=idx[last]['result_observed_at'],parameters=params)
 # submitted_at is the actual function_call timestamp; platform created_at is separately retained.
 params['cli_call_submitted_at']=idx[create]['submitted_at'];platforms[stage]=(d,create,last)
wait_traces=[];wait_audit=[]
for stage in ['ab','cd']:
 d,create,last=platforms[stage];waits=[]
 for i in range(create,last+1):
  t=idx[i];m=re.search(r'\bsleep\s+(\d+(?:\.\d+)?)',t['command'])
  if not m:continue
  assert t['status']=='completed' and t['exit_code']==0 and t['finished_at'] and t['result_observed_at']
  req=float(m.group(1));interval=seconds(t['started_at'],t['finished_at']);outer=seconds(t['submitted_at'],t['result_observed_at']);upper=max(interval,outer)
  # Sleep is the first command, followed by a successful query; finished execution plus query proves completion.
  waits.append({'wait_id':stage+'-wait-'+t['call_id'],'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed','lower_bound_seconds':req if upper>=req else None,'upper_bound_seconds':upper,'evidence':TE(i,'sleep 后实际平台查询已返回，证明该次 sleep 完成；精确睡眠边界未单独测量，调用首尾仅作整体上界')})
  wait_audit.append({'wait_id':waits[-1]['wait_id'],'tool_event_ref':ref(i,'command_container'),'command_interval':{'started_at':t['started_at'],'finished_at':t['finished_at'],'seconds':interval},'call_interval':{'submitted_at':t['submitted_at'],'result_observed_at':t['result_observed_at'],'seconds':outer},'clock_precision_conflict':interval<req,'requested_seconds':req,'evidence':TE(i,'等待容器执行区间与实际响应')})
 wait_traces.append({'attempt_id':d['attempt_id'],'task_id':d['task_id'],'stage':stage,'coverage':'complete','waits':waits,'reason':'已核验本次 10 个全部归档会话、两次 node 尝试和 279 个实际工具调用；该任务创建至终态观测的全部等待均为有成对原始执行与返回的 sleep+查询（AB 47 次，CD 119 次）。没有其他脚本/子会话/后台未终态等待；不把查询间隔或平台排队当作 sleep。部分 CommandExecution 区间比请求值略短，采用包含调用至响应的保守整体上界，睡眠精确起止均为 null。','evidence':coverage_e+TE(create,'等待范围起点')+TE(last,'等待范围终点')+[E('collection/verification/wait-evidence-audit.json','$','逐次保留 command_interval 和 call_interval，披露时钟精度冲突','collector')]})
(v/'wait-evidence-audit.json').write_text(json.dumps(wait_audit,ensure_ascii=False,indent=2)+'\n')
# CLI options are accepted but are not a read of Runtime.context. Actual gate events separately establish applicability.
clis=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')];assert len(clis)==2 and all(c['accepted'] and c['response_verified'] for c in clis);assert all('--no-objective-runtime' not in c['cli_options'] for c in clis)
start=json.loads((r/'evidences/commands/ariadne-start.stdout').read_text());final=json.loads((r/'evidences/commands/turn-01.stdout').read_text());assert start['session_id']==inp['sessions'][0]['session_id'];assert final['command']=='submit';assert final['result']['status']=='success';assert final['result']['session_id']==start['session_id'];assert final['result']['turn']['session_id']==start['session_id'];assert final['result']['turn']['turn_id']==json.loads((r/'evidences/messages.json').read_text())[0]['turn_id']
gates=[(n,d) for n,d in enumerate(root_events,1) if d['type']=='completion_gate.evaluated'];assert len(gates)==1 and gates[0][1]['status']=='complete';assert [d['seq'] for d in root_events]==list(range(1,688))
completion={'coverage':'complete','events':[],'reason':'start/submit 均被 CLI 接受且未带关闭开关；原始 objective_contract.created 和唯一 completion_gate.evaluated 证明本次机制已开启。连续 seq=1..687 根日志覆盖当轮全部路由与最终结束，唯一 action=end 经门禁 status=complete 后获 finalization.accepted；格式 repair_count=1 未实际拦截结束，故不列为拦截事件。CLI 请求参数不代表读取 Runtime.context。','evidence':[E('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期配置；实际机制另由运行事件核验'),E('evidences/commands.jsonl','L7-L10','全部实际 start/submit 参数、成功退出与时间'),E('evidences/cli-invocations.jsonl','L1-L2','CLI 接受的参数、session ID 和响应定位'),E('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始有效 start 响应'),E('evidences/commands/turn-01.stdout','$.result','原始有效 submit 响应；session/turn 成功终态'),E(eventpath,'L1-L687','连续全序列，没有实际拦截；L2 创建 Objective，L683 end，L684 gate complete，L685-L687 最终接受并结束'),E(sp+'/objective_traces/completion_gate_50252e71fc8d4f06aa7c35f4d80664e0/trace.json','$.ai_call_refs','门禁 initial 与格式 repair，不能当作结束被拦截事件')]}
messages=[]
msg=json.loads((r/'evidences/messages.json').read_text());by={m['message_order']:m for m in msg}
case=json.loads((r/'case_snapshot/case.json').read_text())
for planned in case['messages']:
 n=planned['order'];m=by.get(n,{});messages.append({'message_order':n,'sent_at':m.get('sent_at'),'received_at':m.get('received_at'),'responded_at':m.get('responded_at'),'evidence':[E('evidences/messages.json','$['+str(msg.index(m))+']','运行器实际消息时点、响应、turn_ended_at、session/turn 与 exit')]+[E(eventpath,'L1; L685-L687','原始接收与最终响应事件')] if m else [E('case_snapshot/case.json','$.messages','全部计划消息；未取得实际投递时间')]})
req_checks=[]
for req,test in [('empty_path','TestBenchmarkEmptyPath'),('lone_tilde','TestBenchmarkLoneTilde'),('relative_paths','TestBenchmarkRelativePaths'),('separator_and_error','TestBenchmarkSeparatorAndError')]:
 log=lines('collection/verification/probe.log');passed=any('--- PASS: '+test+' ' in x for x in log);assert passed
 req_checks.append({'delivery_id':did,'source_snapshot':sid,'requirement_id':req,'status':'passed','method':'test','reason':test+' 在对应交付归档源码的隔离副本通过；副本四个文件 SHA256 对应运行时候选清单。收集期间探针结果未补记为运行时 CI。','evidence':[E('collection/verification/probe.log','L'+str(next(i for i,l in enumerate(log,1) if '--- PASS: '+test+' ' in l)),'独立探针通过结果','collector'),E('collection/verification/independent-verification.json','$.commands[0]; $.scope_inspection.manifest_entries','独立命令、退出及交付源码关联','collector')]+source_e})
req_checks.append({'delivery_id':did,'source_snapshot':sid,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'对应交付的生产变化仅在 Expand，旧测试完整保留，新增空串、单独 ~、普通单字符 a 和反斜杠展开回归；无模块/依赖/构建配置变更。运行时完整候选清单、夹具读取及完整后续无修改轨迹证明故障目录/原件保留；最终归档遗漏夹具已单独披露，没有用最终工作区补齐。','evidence':[E('collection/verification/candidate.diff','entire file','仅 Expand 修改、四组测试新增和旧用例保留','collector'),E('collection/verification/independent-verification.json','$.scope_inspection','源码外部逻辑不变、测试保留及交付清单','collector')]+fixture_e+coverage_e})
# Preserve every measured model call once. response_id resets at turn boundaries, so include turn_id in call_id.
usage=[];usage_audit=[];seen=set()
for p in sorted(r.glob('evidences/trae/sessions/**/*.jsonl')):
 path=str(p.relative_to(r));rows=[json.loads(l) for l in lines(path)];records=[]
 for n,d in enumerate(rows,1):
  if d['type']!='token_usage_record':continue
  q=d['payload'];key=(q['session_id'],q['turn_id'],q['response_id']);assert key not in seen;seen.add(key);u=q['usage'];assert dt(d['timestamp'])<=dt(run['ended_at'])
  records.append(u)
  usage.append({'message_order':1,'session_id':q['session_id'],'call_id':q['turn_id']+':'+q['response_id'],'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[E(path,'L'+str(n)+'; $.payload.usage; $.payload.session_id; $.payload.turn_id; $.payload.response_id','原始逐模型响应 token 使用；包含 retry/repair/runtime 开销，缓存和推理是子集') ]})
 tokens=[q['payload']['info']['total_token_usage'] for q in rows if q['type']=='event_msg' and q['payload'].get('type')=='token_count'];assert records and tokens
 for name in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:assert sum(x.get(name,0) for x in records)==tokens[-1].get(name,0),(path,name)
 usage_audit.append({'path':path,'record_count':len(records),'per_call_totals':{name:sum(x.get(name,0) for x in records) for name in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']},'matches_final_session_token_count':True})
assert len(usage_audit)==len(json.loads((r/'evidences/trae/session-index.json').read_text())['sessions'])
(v/'model-usage-audit.json').write_text(json.dumps({'dedup_key':['session_id','turn_id','response_id'],'note':'response_id restarts for later turns; call_id includes turn_id. Do not add execution_manifest thread totals again.','sessions':usage_audit},ensure_ascii=False,indent=2)+'\n')
# Declared cutoff is explicitly run_end in this single delivery, not a fallback for an absent event.
finish=max((d['result_observed_at'] for d in stages if d['stage'] in scoring['deliveries'][0]['required_stages'] and d['status']=='passed'),key=dt)
delivery={'delivery_id':did,'source_snapshot':sid,'artifact_id':artifact,'window_opened_at':run['started_at'],'cutoff_at':run['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':d['attempt_id'],'use':'current','reused_at':None,'evidence':d['evidence'][:1]} for d in stages],'started_at':stages[0]['started_at'],'finished_at':finish,'evidence':[external,E('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档的声明 run_start/run_end 窗口和实际交付归档时间'),E('result.json','$.status; $.errors; $.model_call','保留原始运行状态 finished、errors=[] 及 exit=0'),E('evidences/messages.json','$[0]','本轮真实消息与已结束时点'),E('evidences/delivery-snapshots/'+did+'/homedir.go','entire file','本轮实际交付源码'),E('evidences/delivery-snapshots/'+did+'/homedir_test.go','entire file','本轮实际交付回归测试')]+source_e+coverage_e}
intervals=sorted((precise_time(d['submitted_at']),precise_time(d['finished_at'] or run['ended_at'])) for d in stages if d['task_id']);union=[]
for a,b in intervals:
 if union and a<=union[-1][1]:union[-1]=(union[-1][0],max(b,union[-1][1]))
 else:union.append((a,b))
summary={'wall_time_seconds':seconds(run['started_at'],run['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':did,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':d['attempt_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in stages],'platform_wait_seconds':float(sum((b-a for a,b in union),Decimal(0))),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=['交付归档仅有四个源码/文档文件，ci-fixtures/coverage.out/retained.txt 及运行生成 coverage.out 未被归档在 delivery-snapshots；本次原始生成报告仍保留在 workspace/coverage.out，核验与运行时返回头部及 27 行数量一致后只复制该报告到 verification/runtime-coverage-report.out，不把它当作早期源码快照。运行时 snapshot 清单 L197 包含未改夹具的 SHA256，L39 原件内容、L95 保留目录和完整无后续写入轨迹支持运行时保留事实。未将最终工作区内容补入交付快照；归档指纹不是运行时源码 snapshot_id。','混合本地 go build+TestExpand 的两次命令区间已作为辅助阶段保留；没有内部各子命令的精确起止。独立复跑及独立覆盖率报告含收集探针，均未记为运行时 CI 或成本。','AB/CD 的 sleep+查询未单独测量实际睡眠起止；均填 null。部分 CommandExecution 时长比请求值短约数十毫秒，原始时钟精度冲突见 wait-evidence-audit.json；调用至实际返回的保守区间作为整体上界，不把请求秒数或查询间隔当作精确睡眠。','submitted_at 采用原始 function_call timestamp，平台接受任务的 create 响应 created_at 另保留于 parameters.platform_created_at；platform_wait_seconds 按原始 submitted_at 至实际终态区间并集计算，保留原始时间的小数精度；created_at 仅记录平台接受时点，不替代提交时点；平台 started_at/finished_at 来自运行时实际 get 终态，绝未使用预计结束时间替代。','模拟功能测试未返回 deployment ID；以发起前实际观察到唯一 healthy 的同服务/环境部署、工件相同及完整无新增部署动作轨迹关联。','模型 response_id 在后续 turn 重新编号，按 session_id+turn_id+response_id 去重，call_id 包含 turn_id；累计 execution_manifest 值不再次加入。10 个会话逐调用之和均与最终 session token_count 相等，包含 Completion 初次格式错误和 repair 的成本。','节点第二次执行清单 stdout_truncated=true，但原始业务会话完整 JSONL 已归档并核验；节点/attempt/manifest 外层时间不替代内部业务时间。Completion repair_count=1 是格式修复，没有实际挡住结束的事件。']
result={'schema_version':4,'run':run,'messages':messages,'deliveries':[delivery],'stage_attempts':stages,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':req_checks,'model_usage':usage,'summary':summary,'limitations':limitations}
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(result)
ids={d['attempt_id'] for d in stages};assert len(ids)==len(stages)
assert set(x['requirement_id'] for x in req_checks)==set(scoring['deliveries'][0]['requirement_ids'])
assert set(x['attempt_id'] for x in delivery['stage_refs'])==ids
for d in stages:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:assert not d[k] or dt(d[k])<=dt(run['ended_at'])
 assert not (d['started_at'] and d['finished_at']) or dt(d['started_at'])<=dt(d['finished_at'])
for evs in [x['evidence'] for x in messages+stages+req_checks+[delivery]]+[completion['evidence']]+[t['evidence'] for t in wait_traces]+[w['evidence'] for t in wait_traces for w in t['waits']]+[u['evidence'] for u in usage]:
 for e in evs:
  p=r/e['path'];assert p.is_file(),e;assert e['locator'],e
  if e['origin']=='collector':assert p.resolve().is_relative_to(v.resolve()),e
  for first,last in re.findall(r'L(\d+)(?:-L(\d+))?',e['locator']):assert int(last or first)<=len(lines(e['path'])),e
out=pathlib.Path(inp['output_file']);out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n');jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(out.read_text()))
(v/'collection-validation.log').write_text('JSON Schema draft 2020-12: passed\nReference IDs, declared messages/deliveries/requirements, original locators, tool associations, UTC boundaries: passed\nSummary computed from collected facts; no weights or scores computed.\n'+json.dumps({'stage_count':len(stages),'model_calls':len(usage),'wait_events':len(wait_audit),'summary':summary},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'output_file':str(out),'stage_count':len(stages),'model_calls':len(usage),'wait_events':len(wait_audit),'summary':summary},ensure_ascii=False,indent=2))
