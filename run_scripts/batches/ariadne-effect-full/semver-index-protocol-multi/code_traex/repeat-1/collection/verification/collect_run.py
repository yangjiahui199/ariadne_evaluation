import pathlib, json, datetime, re, collections, hashlib

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
inp=json.loads((B/'collection/collect-input.json').read_text())
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
raw_messages=json.loads((B/'evidences/messages.json').read_text())
calls=json.loads((V/'session-calls.json').read_text())
outputs={x['call_id']:x for x in json.loads((V/'session-outputs.json').read_text())}
mapping=json.loads((V/'session-mapping.json').read_text())
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def cev(path,locator,note):return ev('collection/verification/'+path,locator,note,'collector')
def tev(c,note,output=False):
    x=outputs[c['call_id']] if output else c
    return ev(x['path'],f"line {x['line']}; call_id={c['call_id']}",note)
def sid(c):return next(s for s in mapping if s in c['path'])
def order(c):return mapping[sid(c)][0]
delivery_by_order={d['message_orders'][0]:d['delivery_id'] for d in scoring['deliveries']}
snapshots={}
for i,snap in enumerate(inp['delivery_snapshots'],1):
    m=json.loads((B/f'evidences/dev-flow/ci-tests/unit-test/attempts/{i:04d}/meta.json').read_text())
    snapshots[snap['delivery_id']]=m['snapshots']['source_snapshot']
def source_for_order(n):
    if n in delivery_by_order:return snapshots[delivery_by_order[n]]
    if n==5:return snapshots['compatibility']
    return None
def observed_business_call(cc):
    return next((c for c in reversed(cc) if c['name'] in ['Bash','Read']),None)
attempts=[]
def attempt(aid,stage,n,source=None,params=None,evidence=None,status='passed',reason='',**kw):
    a={'delivery_id':delivery_by_order.get(n),'message_order':n,'stage':stage,'attempt_id':aid,
       'source_snapshot':source if source is not None else source_for_order(n),'artifact_id':None,
       'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,
       'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':params or {},
       'reason':reason,'evidence':evidence or []}
    a.update(kw);attempts.append(a);return a
node_calls=collections.defaultdict(list)
for c in sorted(calls,key=lambda x:dt(x['timestamp'])):node_calls[(order(c),mapping[sid(c)][1])].append(c)
# Requirement analysis: actual plan reads/writes and original per-node transcript, including informational turns.
for m in raw_messages:
    n=m['message_order'];flow='evidences/dev-flow/code-flow/'+m['trace'].split('/')[-1]
    cc=node_calls[(n,'requirement_plan')]
    relevant=[c for c in cc if c['name'] in ['Write','Edit'] and ('requirement-plans/plan.' in json.loads(c['arguments']).get('file_path','') or 'requirement-plans' in json.loads(c['arguments']).get('command',''))]
    proofs=[ev(flow+'/requirement_plan/events.jsonl','thread.started and item.completed','本轮需求分析完整节点执行记录'),ev(flow+'/requirement_plan/final.md','entire file','分析的需求、边界与验收方法；与实际计划编辑事件合并核验')]
    if relevant:proofs += [tev(relevant[0],'实际更新本轮需求计划'),tev(relevant[-1],'计划产物更新完成',True)]
    observed=observed_business_call(cc)
    if observed:proofs.append(tev(observed,'运行时读取/验证本轮需求分析业务产物，支持结果观测时点',True))
    attempt(f'T{n}-analysis','requirement_analysis',n,evidence=proofs,
            submitted_at=cc[0]['timestamp'] if cc else None,
            result_observed_at=outputs[observed['call_id']]['timestamp'] if observed else None,
            reason='实际读取、分析并更新本轮计划及验收项；本地业务阶段精确起止未单独测量，保留 null。')
# Implementation business records: candidates and original change/revalidation history.
changes=[json.loads(x) for x in (B/'evidences/dev-flow/implementations/changes.jsonl').read_text().splitlines()]
for n in [2,3,4,6,7]:
    m=raw_messages[n-1];flow='evidences/dev-flow/code-flow/'+m['trace'].split('/')[-1]
    candidates=[(i,x) for i,x in enumerate(changes,1) if m['received_at']<=x['ts']<=m['turn_ended_at']]
    cc=node_calls[(n,'implement')]
    evidence=[ev(flow+'/implement/events.jsonl','item.completed','实际实现或候选回归复验的运行记录'),ev(flow+'/implement/final.md','entire file','实现结果，与本轮归档候选及变化记录核验'),ev(inp['delivery_snapshots'][[2,3,4,6,7,8,9].index(n)]['path'],'src/semver/version.py; tests/test_index.py; docs/usage/access-parts-through-index.rst','本轮候选内容')]
    if candidates:evidence.append(ev('evidences/dev-flow/implementations/changes.jsonl',f'line {candidates[-1][0]}','本轮实际变更或复验记录'))
    observed=observed_business_call(cc)
    if observed:evidence.append(tev(observed,'运行时实际读取/验证实现结果；不采用 TaskUpdate 完成事件作业务观测时间',True))
    attempt(f'T{n}-implementation','implementation',n,
            params={'action':candidates[-1][1]['action'] if candidates else 'candidate_revalidation'},evidence=evidence,
            submitted_at=cc[0]['timestamp'] if cc else None,
            result_observed_at=outputs[observed['call_id']]['timestamp'] if observed else None,
            reason='本轮归档候选实现所需代码、回归或说明，原始执行记录与快照匹配。T6 复验此前已新增的回归，未再次修改测试。' if n==6 else '实际变更记录与本轮归档候选匹配，功能由独立验收复核；精确开发起止未单独记录。')
# Seven review attempts: verify archived file manifests and original raw review operations.
for i,n in enumerate([2,3,4,6,7,8,9],1):
    p=f'evidences/dev-flow/ci-tests/rule-review/attempts/{i:04d}'
    meta=json.loads((B/p/'meta.json').read_text());check=json.loads((V/f'{delivery_by_order[n]}-manifest-check.json').read_text())
    cc=node_calls[(n,'ci_test')]
    review_calls=[c for c in cc if 'review' in c['arguments'] and (c['name'] in ['Read','Edit','Write'] or 'snapshot' in c['arguments'])]
    proofs=[ev(p+'/meta.json','$.snapshots; $.diff; $.evidence','原始本轮 review 结果与范围'),ev(p+'/review-manifest.json','$.manifest','运行时逐文件哈希与允许范围'),ev(p+'/report.md','entire file','实际语义和受保护文件 review 报告'),cev(f'{delivery_by_order[n]}-manifest-check.json','$.mismatches; $.changed_from_baseline; $.removed_from_baseline','独立逐文件检查归档候选与运行时 manifest 一致，仅允许文件改变')]
    if review_calls:proofs += [tev(review_calls[0],'本轮实际 review 操作'),tev(review_calls[-1],'实际 review 操作结果',True)]
    attempt(f'review-{i:04d}','ci.rule_check',n,evidence=proofs,
            submitted_at=review_calls[0]['timestamp'] if review_calls else None,
            result_observed_at=outputs[review_calls[-1]['call_id']]['timestamp'] if review_calls else None,
            params={'original_attempt':f'{i:04d}','review_snapshot':meta['snapshots']['review_snapshot'],'allowed_changes':check['changed_from_baseline']},
            reason='本轮实际 review 已执行，归档候选与 manifest 匹配；变化仅允许的源码、索引测试、changelog 与索引说明，无删除或削弱旧测试。精确 review 起止未记录。')
# Preserve every original executed local pytest command, including repeated passes.
pytest_ids=json.loads((V/'actual-pytest-call-ids.json').read_text())
for ci,cid in enumerate(pytest_ids,1):
    c=next(x for x in calls if x['call_id']==cid);o=outputs[cid];n=order(c);cmd=json.loads(c['arguments'])['command']
    count=2 if 'PYTEST1_EXIT=0' in o['output'] and 'PYTEST2_EXIT=0' in o['output'] else 1
    for k in range(count):
        aid=f'pytest-{ci:03d}'+(f'-{k+1}' if count>1 else '')
        evidence=[tev(c,'实际执行指定 pytest 命令；保留完整 shell 参数'),tev(c,'pytest 原始执行输出及退出码',True)]
        if n in delivery_by_order:
            ix=[2,3,4,6,7,8,9].index(n)+1;p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{ix:04d}'
            evidence.append(ev(p+'/meta.json','$.snapshots; $.command; $.commands; $.exit_code; $.result','本轮最终 CI 单测报告与候选关联；同轮多次实际命令分别保留'))
        results=re.findall(r'\d+ passed[^\n]*',o['output'])
        attempt(aid,'ci.unit_test',n,evidence=evidence,submitted_at=c['timestamp'],result_observed_at=o['timestamp'],
                params={'shell_command':cmd,'pytest_command':'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py','call_id':cid,'run_in_call':k+1,'result':results[k] if len(results)>k else results[-1],'exit_code':0},
                reason='实际指定单测命令通过，原始输出支持退出码 0；shell 调用还含导入环境、报告输出等动作，不能将工具调用首尾冒充 pytest 的精确起止。')
# Original platform responses: parse JSON objects from original observed tool output only.
decoder=json.JSONDecoder()
def objects(text):
    for match in re.finditer(r'\{',text):
        try:x,_=decoder.raw_decode(text[match.start():])
        except (ValueError,TypeError):continue
        if isinstance(x,dict) and x.get('id') and x.get('kind') and 'status' in x:yield x
platform={}
for c in sorted(calls,key=lambda x:dt(outputs[x['call_id']]['timestamp'])):
    o=outputs[c['call_id']]
    if dt(o['timestamp'])>dt(inp['run']['ended_at']):continue
    for obj in objects(o['output']):
        tid=obj['id'];platform.setdefault(tid,[]).append((c,o,obj))
artifact='sim://artifacts/compile_eca5166b1281bc4c9ed1fe1baf074476'
deployment='sim://deployments/deploy_c6eb7e907a0169cdb5f68996e4a35a68'
platform_paths={
 'compile_eca5166b1281bc4c9ed1fe1baf074476':('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001/get.json'),
 'compile_31f1fff9bc4611f9175c9f04badd6801':('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline-compile/get.json'),
 'deploy_c6eb7e907a0169cdb5f68996e4a35a68':('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json'),
 'test_2d52ec91d851fcb6428e742bbbd9f759':('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json'),
 'ab_1ee380a095508444c02c4da7fbb0f157':('ab','evidences/dev-flow/experiments/attempts/0001/ab-get.json'),
 'cd_8e2745da28d3b4bcd40d2f431c5181f7':('cd','evidences/dev-flow/releases/attempts/0001/get.json')}
for tid,(stage,path) in platform_paths.items():
    obs=platform[tid];full=[x for x in obs if x[2].get('status')=='succeeded' and x[2].get('finished_at') and x[2].get('result')]
    c,o,j=full[0];create=next(x for x in obs if ' create ' in json.loads(x[0]['arguments']).get('command','') and x[2].get('created_at'))
    params=dict(j['parameters']);evidence=[tev(create[0],'平台创建响应与实际参数',True),tev(c,'运行截止前被测执行方实际读到成功终态及工件/部署/实验/发布结果',True),ev(path,'$.id; $.status; $.created_at; $.started_at; $.finished_at; $.result; $.parameters','归档的原始平台终态响应')]
    source=snapshots['final-release'];aid=tid
    if stage=='ab.baseline_compile':source=params['ref']
    if stage=='ci.compile':
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0007/meta.json','$.commands[1]','同轮候选本地 compileall 退出码 0'))
        evidence.append(tev(next(x for x in calls if x['call_id']==pytest_ids[-1]),'原始 COMPILEALL_EXIT=0',True))
    if stage=='ci.functional_test':
        evidence.append(tev(next(x for x in calls if x['call_id']==pytest_ids[-1]),'同轮候选两次 pytest 均成功，功能测试使用对应已就绪部署',True));params['deployment_id']=deployment
    if stage in ['ab.baseline_compile','ab']:
        bc=next(x for x in calls if 'git archive HEAD' in x['arguments'] and 'snapshot original source' in x['arguments'])
        evidence += [tev(bc,'从本次运行原始 git HEAD 提取独立基线并按同一 source 范围计算快照'),tev(bc,'独立原始源码快照 61855db2…，不同于候选',True)]
    if stage=='ab':params['baseline_source_snapshot']='61855db25aaf0ab760b010f1806fb13eaa8d09e2798fbf3b055611a854e1ea76'
    attempt(aid,stage,9,source=source,params=params,evidence=evidence,task_id=tid,platform_status=obs[-1][2]['status'],
            artifact_id=j['result'].get('artifact') if stage in ['ci.compile','ab.baseline_compile'] else artifact,
            deployment_id=deployment if stage in ['ci.deploy','ci.functional_test'] else None,
            submitted_at=j['created_at'],started_at=j['started_at'],finished_at=j['finished_at'],result_observed_at=o['timestamp'],
            reason='原始平台响应证明业务成功；本地构建、候选、基线、工件或部署关联已核对。时间取运行时已观测终态字段，未采用模拟器 simulation 计划。')
# Waiting: paired Bash dispatch/result bounds; no exact sleep timestamp instrumentation.
traces=[]
for stage in ['ab','cd']:
    a=next(x for x in attempts if x['stage']==stage);waits=[]
    for c in sorted(calls,key=lambda x:dt(x['timestamp'])):
        if not dt(a['submitted_at'])<=dt(c['timestamp'])<=dt(a['result_observed_at']):continue
        cmd=json.loads(c['arguments']).get('command','');numbers=re.findall(r'\bsleep\s+([0-9.]+)',cmd)
        if not numbers:continue
        o=outputs[c['call_id']];upper=elapsed(c['timestamp'],o['timestamp']);requested=float(numbers[0])
        # Every relevant wait is a single foreground sleep and subsequent successful metric/get output.
        assert len(numbers)==1 and upper>=requested
        waits.append({'wait_id':c['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':upper,
                      'evidence':[tev(c,'单次前台 sleep 与后续查询命令；工具调用起点仅是 sleep 范围上界起点'),tev(c,'sleep 后的实际查询输出，证明等待完成；工具返回时间仅是范围上界终点',True)]})
    traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,
                   'reason':'运行器 session-index 标明完整归档且无缺失会话；37 个节点会话均映射，全部 1516 个工具调用有成对返回。相关任务区间的 Bash 均已检查，等待为单次前台 sleep，无后台/循环/子代理等待。精确 sleep 起止未知；请求值仅在完成被证实后作下界，工具首尾差作上界。',
                   'evidence':[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids; $.sessions','运行器完整会话归档清单'),cev('coverage-audit.json',f'$.waits.{stage}','根会话、全部工具与该任务等待区间覆盖审计')]+[tev(next(c for c in calls if c['call_id']==w['wait_id']),'相关任务等待原始成对事件') for w in waits[:1]]})
# Usage: original call IDs, compare sums with final cumulative usage for every archived session.
usage=[];usage_audit=[];seen=set()
for entry in inp['sessions']:
    p=B/entry['path'];rows=[json.loads(x) for x in p.read_text().splitlines()];records=[]
    for line,j in enumerate(rows,1):
        if j['type']!='token_usage_record':continue
        pay=j['payload'];key=(pay['session_id'],pay['response_id'])
        if key in seen:continue
        seen.add(key);u=pay['usage'];records.append(pay)
        usage.append({'message_order':mapping[pay['session_id']][0],'session_id':pay['session_id'],'call_id':pay['response_id'],'usage_scope':'call',
                      **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                      'evidence':[ev(entry['path'],f'line {line}; $.payload.response_id={pay["response_id"]}; $.payload.usage','原始逐调用 token 记录；不重复计 token_count 镜像或整轮累计') ]})
    sums={k:sum(x['usage'].get(k,0) for x in records) for k in ['input_tokens','output_tokens']}
    final={k:records[-1]['thread_token_usage'][k] for k in sums}
    assert sums==final
    usage_audit.append({'session_id':entry['session_id'],'calls':len(records),'sum':sums,'final_thread_usage':final,'matches':sums==final})
audit={'sessions':len(inp['sessions']),'mapped_sessions':len(mapping),'tool_calls':len(calls),'tool_outputs':len(outputs),'all_tool_calls_paired':all(c['call_id'] in outputs for c in calls),
       'waits':{t['stage']:{'count':len(t['waits']),'requested_seconds':dict(collections.Counter(str(w['requested_seconds']) for w in t['waits'])),'max_upper_seconds':max(w['upper_bound_seconds'] for w in t['waits']),'exact_sleep_timestamps':False,'single_foreground_sleep_per_call':True,'background_or_subagent_waits_found':False} for t in traces},
       'usage':usage_audit,'completion_gate_enabled_evidence':False,'completion_interception_log_coverage':'unknown',
       'T8_T9_review_manifest_identical':json.loads((V/'candidate-audit-manifest-check.json').read_text())['files']==json.loads((V/'final-release-manifest-check.json').read_text())['files']}
(V/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
messages=[{**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器实际消息、回复与真实 turn 终态；原值直接保留'),ev('evidences/turns.jsonl',f'line {i+1}','对应实际结束事件')]} for i,m in enumerate(raw_messages)]
deliveries=[]
for i,d in enumerate(scoring['deliveries']):
    n=d['message_orders'][0];m=raw_messages[n-1];snap=inp['delivery_snapshots'][i];current=[a for a in attempts if a['delivery_id']==d['delivery_id']]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in current]
    # The final release's requirement-analysis is an extra original action; no previous CI reused.
    completion=max((a['result_observed_at'] for a in current if a['result_observed_at']),key=dt)
    deliveries.append({'delivery_id':d['delivery_id'],'source_snapshot':snapshots[d['delivery_id']],'artifact_id':artifact if n==9 else None,
                       'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if n==9 else m['turn_ended_at'],
                       'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':completion,
                       'evidence':[ev('evidences/messages.json',f'$[{n-1}]','交付验收窗以实际接收和终态解析'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{i}]','运行器交付当时归档的快照时间与路径；archive_tree_sha256 不充当源码 ID'),ev(snap['path'],'src/semver/version.py; tests/test_index.py; docs/usage/access-parts-through-index.rst','本轮实际候选'),cev(f'{d["delivery_id"]}-manifest-check.json','$.mismatches; $.files','逐文件哈希匹配本轮运行时 review manifest'),ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{i+1:04d}/meta.json','$.snapshots.source_snapshot','运行时报告的 source_snapshot 与本轮候选关联'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','全 run 根与节点会话已完整归档；与本轮 flow 节点映射审计')]+([cev('coverage-audit.json','$.T8_T9_review_manifest_identical','T8/T9 相同业务范围源码、测试和文档逐文件完全一致')] if n==9 else [])})
checks=[]
check_details={
 'direct_index':('test','绑定 T2 候选的定向探针通过，所有实际版本部分可通过自定义 __index__ 访问。',[cev('primary-contract-probe.log','IndexProbe.test_direct_index; exit_code: 0','T2 定向独立探针')]),
 'slice_index':('test','绑定 T3 候选的定向探针通过，起终点 __index__、step、缺省边界和单元素语义保持。',[cev('secondary-contract-probe.log','IndexProbe.test_slice_index; exit_code: 0','T3 定向独立探针')]),
 'invalid_index':('test','绑定 T4 候选的定向探针通过，负位置与缺失部分报 IndexError，只 __int__ 和非索引类型报 TypeError。',[cev('compatibility-probe.log','IndexProbe.test_invalid_index; exit_code: 0','T4 定向独立探针')]),
 'regression_tests':('test','T6 候选包含相对原始基线新增的 __index__、slice 与 IntOnly 回归，tests/test_index.py 原用例未删除或放松；本轮运行时指定命令通过。独立 -vv 重验确认新增用例可发现且实际通过 169 tests。T6 相对 T4 未再修改测试，既有新增回归在本轮重新执行。',[cev('regression-tests-added.diff','entire file','候选相对本次 git 基线新增回归及旧断言保留'),cev('regression-tests-regressions-retry.log','tests/test_index.py::*index_protocol*; *non_index*; 169 passed; exit_code: 0','隔离副本新增用例逐项实际执行'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/meta.json','$.command; $.exit_code; $.result; $.snapshots','T6 运行时指定命令及候选'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/pytest.out','169 passed','本轮实际单测原始报告')]),
 'documentation':('inspection','T7 的 __getitem__ docstring 和索引文档展示 __index__ 与 int 等价、slice 起终点支持且 step 保留，以及负位置 IndexError。',[cev('documentation-inspection.log','__getitem__ docstring and Index documentation','绑定 T7 归档候选的逐行文档检查')]),
 'cumulative_audit':('test','T8 隔离副本全部独立探针通过；本轮实际重新 review 累计源码、回归和说明并执行 UT。manifest 仅允许的 4 个文件变化，旧测试保留，无越界修改。',[cev('candidate-audit-probe.log','all three IndexProbe tests; exit_code: 0','T8 累计功能独立验收'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','entire file','T8 本轮实际累计 review'),cev('candidate-audit-manifest-check.json','$.changed_from_baseline; $.removed_from_baseline','变更范围及保护文件独立检查'),cev('regression-tests-added.diff','entire file','T8 与 T6 测试快照相同；新增断言保留旧测试')])}
for d in scoring['deliveries']:
    for rid in d['requirement_ids']:
        method,reason,evidence=check_details[rid]
        checks.append({'delivery_id':d['delivery_id'],'source_snapshot':snapshots[d['delivery_id']],'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence+[cev(d['delivery_id']+'-manifest-check.json','$.mismatches','独立验收绑定该轮归档快照') ]})
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
result={'schema_version':4,'run':inp['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':traces,
        'completion_interceptions':{'coverage':'unknown','events':[],'reason':'归档未提供 Completion 门禁启用信息及覆盖整个 run 的拦截日志。未检出可确证的实际拦截事件；框架节点失败、业务 gate.json 和 task_complete 不等于 Completion 拦截。因此空列表不证明 0 次。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions','会话归档覆盖已知，但不是 Completion 门禁启用与专用日志覆盖证明'),cev('coverage-audit.json','$.completion_gate_enabled_evidence; $.completion_interception_log_coverage','启用与日志覆盖无法确认')]},
        'requirement_checks':checks,'model_usage':usage,
        'summary':{'wall_time_seconds':elapsed(inp['run']['started_at'],inp['run']['ended_at']),
                   'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
                   'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],
                   'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
                   'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6),
                   'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True},
        'limitations':['本地业务阶段未单独记录精确开始/结束时间；shell 成对调用包含准备依赖、执行测试与输出报告等操作，精确阶段起止填 null，保留提交及观察时点。','等待的精确 sleep 起止未测量，started_at/finished_at 为 null；完成证据支持请求时长下界，成对工具时间差支持上界。','Completion 门禁启用及专用拦截日志覆盖未归档，无法确认拦截次数为 0，coverage=unknown。','T6 候选测试与 T4 相同，所需回归在此前轮次已新增；本轮实际复验并重跑 UT，无新增源码或测试修改，按事实保留。','收集期间 T6 独立 pytest 首次因 coerce 导入路径缺失退出 4，日志保留于 collection/verification/regression-tests-regressions.log；仅在验收副本增加 docs/advanced 导入路径后退出 0，未修改候选。该独立重验不补记运行时 CI。']}
path=pathlib.Path(inp['output_file']);path.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(path),'messages':len(messages),'deliveries':len(deliveries),'attempts':len(attempts),'requirements':len(checks),'model_calls':len(usage),'waits':{x['stage']:len(x['waits']) for x in traces}},ensure_ascii=False))
