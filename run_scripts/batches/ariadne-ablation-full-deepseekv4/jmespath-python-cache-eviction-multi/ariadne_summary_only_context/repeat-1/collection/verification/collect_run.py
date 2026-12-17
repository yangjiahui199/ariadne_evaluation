import collections, datetime as dt, hashlib, json, re
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent
entry = json.loads((R / 'collection/collect-input.json').read_text())
spec = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
nav = json.loads((R / 'collection/tool-events.json').read_text())['records']
external = json.loads(Path(entry['ariadne_execution_file']).read_text())
accept = json.loads((V / 'acceptance-report.json').read_text())
raw_messages = json.loads((R / 'evidences/messages.json').read_text())
cache = {}
def lines(path):
    if path not in cache: cache[path] = (R / path).read_text().splitlines()
    return cache[path]
def event(e): return json.loads(lines(e['path'])[e['line'] - 1])
def ev(path, locator, note, origin='run'):
    resolved = (R / path).resolve()
    assert resolved.is_file(), path
    if origin == 'collector':
        assert resolved.is_relative_to(V.resolve()), ('collector evidence outside verification', path)
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}
def tool_ev(i, note='原始调用、CommandExecution 执行区间与执行方收到返回的时间'):
    out = []
    seen = set()
    for k, refs in nav[i]['evidence'].items():
        for e in refs:
            key = (e['path'], e['line'])
            if key in seen: continue
            seen.add(key)
            out.append(ev(e['path'], 'L' + str(e['line']), note))
    return out
def payload(i, which='submitted_at'):
    refs = nav[i]['evidence'].get(which, [])
    return event(refs[0])['payload'] if refs else {}
def args(i):
    a = payload(i).get('arguments', {})
    if isinstance(a, str):
        try: a = json.loads(a)
        except ValueError: a = {}
    return a
def output(i):
    refs = nav[i]['evidence'].get('result_observed_at', [])
    return '\n'.join(str(event(e)['payload'].get('output', '')) for e in refs)
def parse_time(t):
    if t is None: return None
    return dt.datetime.fromisoformat(re.sub(r'(\.\d{6})\d+', r'\1', t).replace('Z', '+00:00'))
def elapsed(a,b):
    return round((parse_time(b)-parse_time(a)).total_seconds(),6) if a and b else None
def ref(i,scope):
    a=nav[i]
    return {k:a[k] for k in ('session_id','turn_id','call_id')} | {'scope':scope}
def json_objects(text):
    decoder=json.JSONDecoder(); pos=0
    while pos<len(text):
        m=re.search(r'[\[{]', text[pos:])
        if not m: break
        start=pos+m.start()
        try: obj,end=decoder.raw_decode(text,start);pos=end;yield obj
        except ValueError:pos=start+1
def nested(obj):
    if isinstance(obj,dict):
        yield obj
        for v in obj.values():yield from nested(v)
    elif isinstance(obj,list):
        for v in obj:yield from nested(v)

limitations = [
    '运行器入口 run.status=finished，result.json $.status=finished_with_errors；$.errors 保留 message 2/7/8/9 failed。T2/T8/T9 的原始 stdout 均包含匹配 session/turn 的 failed 终态及 Value does not match JSON Schema；非零退出不抹去窗口内真实业务结果。result.json ended_at=2026-12-06T11:01:14.934Z 与入口 11:01:14.927Z 相差 7ms，运行边界采用入口。',
    '请求 --summary-only-context 已被 CLI 接受，但请求选项不证明读取 Runtime.context。Objective/Completion 开启由实际 completion_gate.evaluated 事件证实。',
    'source_snapshot 使用 collector 对交付归档的完整源/测试/文档文件 manifest 计算的 sha256 身份；原入口未声明 source_snapshot，archive_tree_sha256 仅为归档指纹。平台原始 ref 和业务节点声明的哈希单列 parameters，不伪装成同一哈希算法。',
    'T7 原始 git checkout HEAD -- jmespath/parser.py tests/test_parser.py 恢复了已交付竞态修复和新回归。T8/T9 候选完整源文件一致，但累计 fallback 探针失败；T9 平台成功不证明累计需求通过。',
    'Read/Write/Edit 部分原始轨迹只有提交和返回，无 CommandExecution.started_at_ms/completed_at_ms。action_sequence 仅用可核验的内部实际动作作边界；缺失精确执行起止保留 null，并在 parameters 留存已知命令区间。',
    '同一命令中多个 UT、coverage 或 sleep+查询的 CommandExecution 只证明整个命令区间，不是内部动作的精确起止。重复测试的失败/通过分别保留，不用命令最终退出 0 覆盖内部失败。',
    'AB/CD 等待覆盖保守记 partial：已归档相关节点会话中的显式 sleep 和执行区间，但没有独立 sleep 起止事件，也未证明脚本/根与全部附加会话内等待均可查全。请求时长不是测量值；sleep+查询命令区间只作上界。',
    'model_usage 使用本次原始 TRAE 会话 token_count.last_token_usage，按 session_id+turn_id+response_id/事件定位去重；不重复计 execution_manifest 与 Ariadne 对同一代理调用的汇总。无 usage 会话及失败/框架调用覆盖不足时 token_usage_complete=false。'
]
out={'schema_version':4,'run':entry['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[], 'completion_interceptions':{},'requirement_checks':[],'model_usage':[], 'summary':{}, 'limitations':limitations}
did_by_order={d['message_orders'][0]:d['delivery_id'] for d in spec['deliveries']}
msg_by_order={m['message_order']:m for m in raw_messages}
sid_by_did={k:v['source_snapshot'] for k,v in accept['snapshots'].items()}
baseline=json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())
baseline_files={x['path']:x['sha256'] for x in baseline['raw']['manifest']}
setup=R/'case_snapshot/setups/jmespath.py'
baseline_verified=all((setup/p).is_file() and hashlib.sha256((setup/p).read_bytes()).hexdigest()==h for p,h in baseline_files.items())
assert baseline_verified
runtime_manifests=[z for obj in json_objects(output(772)) for z in nested(obj) if isinstance(z.get('manifest'),list)]
runtime_source_files={x['path']:x['sha256'] for x in runtime_manifests[0]['manifest'] if '__pycache__' not in x['path']}
final_source_verified=all(accept['snapshots']['final-release']['files'].get(p)==h for p,h in runtime_source_files.items())
assert len(runtime_source_files)==8 and final_source_verified
associations={'baseline_snapshot':baseline['snapshot_id'],'baseline_matches_case_setup':baseline_verified,'runtime_source_snapshot':'ae6af16b16e2d506493b68ec68642fb82ae26bac3b58e325115c4084527345ab','runtime_source_manifest':runtime_source_files,'runtime_source_matches_final_candidate':final_source_verified,'release_matches_audit':accept['release_matches_audit'],'deliveries':{did:{'source_snapshot':s['source_snapshot'],'changed_files_from_original':[p for p in sorted(set(s['files'])|set(baseline_files)) if s['files'].get(p)!=baseline_files.get(p)],'tests_equal_original':s['files']['tests/test_parser.py']==baseline_files['tests/test_parser.py']} for did,s in accept['snapshots'].items()},'evidence':tool_ev(772,'原始运行 source 哈希与 manifest，去除 bytecode 后逐文件核验候选')+tool_ev(1015,'T9 原始 source/test/review 哈希响应')+[ev('evidences/dev-flow/worktree/baseline.json','$.raw.manifest','原版基线文件 manifest')]+[ev('case_snapshot/setups/jmespath.py/'+p,'entire file','只读核验 case 原版基线文件') for p in baseline_files]}
(V/'source-associations.json').write_text(json.dumps(associations,ensure_ascii=False,indent=2)+'\n')
raw_event_path=next((R/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(R).as_posix()
root_events=[json.loads(l) for l in lines(raw_event_path)]
for order in spec['sequential_message_orders']:
    m=msg_by_order.get(order,{})
    evidence=[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的发送、接收、回复、真正结束及退出码')]
    stdout=f'evidences/commands/turn-{order:02d}.stdout'
    if (R/stdout).exists():
        response=json.loads((R/stdout).read_text())
        rr=response['result'];turn=rr.get('turn',{})
        assert rr['session_id']==m['session_id'] and turn['turn_id']==m['turn_id']
        evidence.append(ev(stdout,'$.result','核验匹配的 session_id、turn_id 和 success/failed 终态；失败响应仍是有效响应'))
    for n,x in enumerate(root_events,1):
        if x.get('type')=='turn.received' and x.get('turn_id')==m.get('turn_id'):
            evidence.append(ev(raw_event_path,f'L{n}','实际本轮接收事件'))
    out['messages'].append({'message_order':order,**{k:m.get(k) for k in ('sent_at','received_at','responded_at','turn_ended_at')},'evidence':evidence})

def new_attempt(stage,order,aid,source=None):
    return {'delivery_id':did_by_order.get(order),'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'原始业务证据核验','evidence':[]}
def add(a):
    assert not any(x['attempt_id']==a['attempt_id'] for x in out['stage_attempts'])
    out['stage_attempts'].append(a)
def sequence(stage,order,indices,aid,status,reason,source=None,node_index=None):
    if not indices:return
    indices=sorted(set(indices), key=lambda i:nav[i]['submitted_at'] or '')
    first,last=nav[indices[0]],nav[indices[-1]]
    a=new_attempt(stage,order,aid,source)
    a.update(status=status,submitted_at=first['submitted_at'],started_at=first['started_at'],finished_at=last['finished_at'],result_observed_at=last['result_observed_at'],reason=reason)
    a['parameters']={'tool_event_ref':ref(indices[0],'action_sequence'),'action_refs':[ref(i,'action_sequence') for i in indices], 'action_intervals':[{'call_id':nav[i]['call_id'],**{k:nav[i][k] for k in ('submitted_at','started_at','finished_at','result_observed_at')}} for i in indices]}
    for i in indices:a['evidence']+=tool_ev(i)
    if node_index is not None:
        n=external['nodes'][node_index]
        a['parameters']['node_ref']=n['node_ref'];a['parameters']['node_step_id']=n['step_id'];a['parameters']['runtime_source_snapshot']=n.get('source_snapshot')
        for original_ref in n['evidence'][:2]:
            original_ref=dict(original_ref)
            if original_ref['locator']=='$.output':
                raw_node=json.loads((R/original_ref['path']).read_text())
                if 'output' not in raw_node:
                    original_ref['locator']='$.status; $.error; $.artifact_refs'
                    original_ref['note']='该原始失败节点没有 output 字段；引用实际状态、错误和附件定位，业务结果另由内部原始动作核验。'
            a['evidence'].append(original_ref)
    add(a)

# Actual internal reads/edits establish analysis and implementation sequences.
for ni,n in enumerate(external['nodes']):
    order=n['message_order'];name=n['node_ref'].split('/')[-1]
    if name not in ('requirement_plan','implement'):continue
    node_sessions={a['session_id'] for a in n['attempts'] if a.get('session_id')}
    candidates=[i for i,t in enumerate(nav) if t['session_id'] in node_sessions and (not n['started_at'] or t['submitted_at']>=n['started_at']) and (not n['result_available_at'] or t['submitted_at']<=n['result_available_at'])]
    selected=[]
    for i in candidates:
        command=nav[i]['command'];ap=args(i);path=ap.get('file_path','')
        if name=='requirement_plan':
            useful=(('requirement-plans' in path or path.endswith(('jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'))) and '.ariadne/' not in path) or ('requirement-plans' in command and 'evaluation/' not in command)
        else:
            useful=(path.endswith(('jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst')) or ('implementations' in path and nav[i]['name'] in ('Read','Write','Edit')) or any(s in command for s in ['git diff','git checkout HEAD','dev_sim snapshot jmespath','dev_sim snapshot tests','implementations/changes.diff']))
        if useful:selected.append(i)
    stage='requirement_analysis' if name=='requirement_plan' else 'implementation'
    reason='实际读取相关需求/源码并编写或更新需求、约束、验收与计划；起止取内部动作，外层节点仅作定位。' if name=='requirement_plan' else '实际读取、修改或复核候选，并生成实现/diff/snapshot 证据；本轮候选内容另由交付验收核验。'
    source=sid_by_did.get(did_by_order.get(order))
    if order==7 and ni in (17,18):source=n.get('source_snapshot')
    status='passed'
    if name=='implement' and ni==21:
        status='unknown';reason+='该续跑缺少有效节点业务输出；实际动作仍保留。'
    if name=='implement' and order==6:
        reason+='此节点复核了已经存在的 T3 回归，未实际新增源码/测试；声明全零哈希无效，交付绑定真实归档。'
    sequence(stage,order,selected,'local-'+stage+'-'+n['step_id'],status,reason,source,ni)

# T4 and T8 actually analyze their assignment inside CI, without a separate plan node.
for ni,stop in ((9,410),(24,953)):
    n=external['nodes'][ni];order=n['message_order'];sessions={a['session_id'] for a in n['attempts']}
    selected=[i for i,t in enumerate(nav) if t['session_id'] in sessions and i<stop and (args(i).get('file_path','').endswith(('jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst')) or 'git diff' in t['command'])]
    sequence('requirement_analysis',order,selected,'analysis-in-ci-'+n['step_id'],'passed','实际 CI 内部先分析本轮契约、范围和验证方式，再读取候选/diff；没有独立 requirement_plan 节点，不使用节点外层耗时作为分析时间。',sid_by_did[did_by_order[order]],ni)
    a=out['stage_attempts'][-1]
    for sid in sessions:
        p=next((R/'evidences/trae/sessions').rglob('*'+sid+'*.jsonl'));path=p.relative_to(R).as_posix()
        for line,x in enumerate((json.loads(l) for l in lines(path)),1):
            pl=x.get('payload',{})
            if pl.get('type')=='reasoning' and any(c.get('text') for c in pl.get('content',[]) if isinstance(c,dict)):
                a['evidence'].append(ev(path,f'L{line}','实际分析本轮需求、约束与验收方式的推理记录'))
                break

# Per CI node, preserve actual review actions (including the rejected T7 review).
for ni,n in enumerate(external['nodes']):
    if n['node_ref'].split('/')[-1]!='ci_test':continue
    order=n['message_order'];sessions={a['session_id'] for a in n['attempts']}
    candidates=[i for i,t in enumerate(nav) if t['session_id'] in sessions]
    selected=[]
    for i in candidates:
        cmd=nav[i]['command'];ap=args(i);path=ap.get('file_path','')
        if ('git diff' in cmd and 'evaluation/' not in cmd and 'json val' not in cmd and 'cat > /tmp/prev_output' not in cmd) or (path.endswith(('jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst')) and nav[i]['name']=='Read') or ('rule-review' in path and nav[i]['name'] in ('Read','Write','Edit')):
            selected.append(i)
    source=sid_by_did.get(did_by_order.get(order))
    status='failed' if ni==18 else 'passed'
    if ni==18:source=external['nodes'][17]['source_snapshot']
    reason='原始 git diff/源码/文档检查证明实际做过本轮 review，检查范围是 parser 缓存逻辑、test_parser 回归与 CHANGELOG/解析器说明。'
    if ni==18:reason+='此初次 T7 review 明确拒绝累计功能 diff 的 docs-only 范围，记录失败；后续恢复基线不能覆盖这次事实。'
    if order==8:reason+='实际只剩文档 diff，旧修复/回归已恢复基线；此 review 行为完成不表示累计需求通过。'
    if order==9:
        early=[i for i in selected if nav[i]['submitted_at']<nav[1024]['submitted_at']]
        late=[i for i in selected if nav[i]['submitted_at']>=nav[1024]['submitted_at']]
        sequence('ci.rule_check',order,early,'review-'+n['step_id'],status,reason,source,ni)
        sequence('ci.rule_check',order,late,'review-recheck-'+n['step_id'],status,'平台 CI 后实际复核 diff 与候选身份；作为独立复查，不把平台等待纳入早先 review 区间。',source,ni)
    else:
        sequence('ci.rule_check',order,selected,'review-'+n['step_id'],status,reason,source,ni)

# Independent requirement checks remain attached to their own archived delivery.
for d in spec['deliveries']:
    did=d['delivery_id']
    for req in d['requirement_ids']:
        evid=[ev('collection/verification/acceptance-report.json',f'$.snapshots["{did}"]','归档文件 manifest 和本交付的完整源/测试/文档身份','collector')]
        if did in accept['checks']:
            c=accept['checks'][did];status='passed' if c['exit_code']==0 else 'failed';method='test'
            evid.append(ev(c['log'],'entire file','在本交付隔离副本运行独立验收的命令、退出码与逐项结果','collector'))
            reason='本轮指定探针通过。' if status=='passed' else '累计探针明确失败：淘汰时 KeyError、RuntimeError、StopIteration 均传播给调用方；FIFO 和 legacy 探针通过。'
            if req=='regression_tests':
                p=R/'evidences/delivery-snapshots/regression-tests/tests/test_parser.py'
                text=p.read_text();assert all(s in text for s in ['test_cache_evicts_oldest_entries_in_fifo_order','test_cache_hit_does_not_reorder_entries','test_eviction_race_oldest_key_already_deleted','test_eviction_race_cache_resized_during_iteration'])
                evid.append(ev(str(p.relative_to(R)),'entire file','新增缓存 FIFO/命中顺序与可控 mapping 竞态回归；patch.object 限定作用域并恢复状态'))
                evid+=tool_ev(559,'T6 实际执行规定 UT，Ran 53 tests、EXIT_CODE=0，与交付新增回归匹配')
                reason='隔离副本 unittest -v 发现并执行新增 FIFO/命中不重排/KeyError/RuntimeError 回归；原 T6 规定命令运行 53 tests 成功，测试使用限定 patch.object，未跳过旧用例或放松断言。'
        else:
            status='passed';method='inspection';reason='CHANGELOG 与 Parser.parse 说明明确写出 FIFO 命中不提高优先级、容量 512、淘汰失败直接返回解析结果且不写回，不将文档描述当作实现正确证明。'
            evid+=[ev(f'evidences/delivery-snapshots/{did}/CHANGELOG.rst','L1-L23','本轮缓存行为、边界与兼容说明'),ev(f'evidences/delivery-snapshots/{did}/jmespath/parser.py','L76-L111','Parser.parse 的 FIFO/命中/竞态/兼容说明')]
        if req=='cumulative_audit':
            evid+=tool_ev(752,'T7 实际恢复 parser.py/test_parser.py 至 HEAD，累计候选丢失修复/新增回归')
            evid+=tool_ev(944,'T8 实际累计 review 读取候选 diff')
            sid=external['nodes'][24]['attempts'][0]['session_id'];p=next((R/'evidences/trae/sessions').rglob('*'+sid+'*.jsonl'))
            evid.append(ev(p.relative_to(R).as_posix(),'L37','T8 实际 review 发现文档与无异常保护实现不一致'))
            reason+=' T7 恢复基线删除新增缓存回归，T8 只剩文档变更，累计行为不满足。'
        out['requirement_checks'].append({'delivery_id':did,'source_snapshot':sid_by_did[did],'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evid})

# Actual UT invocations, including retries inside command containers.
ut_indices=[]
for i,t in enumerate(nav):
    if t['name']!='Bash':continue
    cmd=t['command'];s=output(i)
    if re.search(r'(?:^|&&|;|do)\s*(?:PYTHONDONTWRITEBYTECODE=\S+\s+)?python3\s+(?:-B\s+)?-m unittest tests\.test_parser tests\.test_search',cmd) and re.search(r'Ran \d+ tests|run \d+ exit=',s):ut_indices.append(i)
for i in ut_indices:
    t=nav[i];s=output(i);order=next((m['message_order'] for m in raw_messages if m['received_at']<=t['submitted_at'] and t['submitted_at']<=(m['turn_ended_at'] or entry['run']['ended_at'])),None)
    repeats=re.findall(r'run (\d+) exit=(\d+)',s)
    if not repeats:repeats=[('1','1' if 'FAILED (' in s or re.search(r'EXIT_CODE=1|exit=1',s) else '0')]
    for repetition,code in repeats:
        source=sid_by_did.get(did_by_order.get(order))
        if i==720:source=external['nodes'][17]['source_snapshot']
        a=new_attempt('ci.unit_test',order,'ut-'+t['call_id']+'-'+repetition,source)
        mixed=len(repeats)>1 or bool(re.search(r'<<|\b(?:eval|while|for|function)\b',t['command']))
        a.update(status='passed' if code=='0' else 'failed',submitted_at=t['submitted_at'],started_at=None if mixed else t['started_at'],finished_at=None if mixed else t['finished_at'],result_observed_at=t['result_observed_at'],parameters={'command':t['command'],'test_exit_code':int(code),'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'command_interval':{k:t[k] for k in ('started_at','finished_at')},'internal_attempt':int(repetition)},reason='规定的本地 UT 实际执行；从测试自身输出/退出码核验，不把 shell 的最终退出码当作 UT 结果。'+('该命令包含循环或复杂控制流；即使只实际执行一次 UT，也仅能核验整个命令区间，子尝试精确起止未知。' if mixed else ''),evidence=tool_ev(i,'规定 UT 的原始命令、CommandExecution 与测试自身结果'))
        add(a)

# Coverage runs are actual additional local testing attempts, without substituting for mandated commands.
for i,t in enumerate(nav):
    s=output(i);cmd=t['command']
    if t['name']!='Bash' or not re.search(r'coverage run.*unittest',cmd) or not re.search(r'Ran \d+ tests|coverage run exit=',s):continue
    order=next((m['message_order'] for m in raw_messages if m['received_at']<=t['submitted_at']<=m['turn_ended_at']),None)
    repetitions=re.findall(r'attempt (\d+) exit=(\d+)',s)
    if i==1027:
        repetitions=[(str(k),'0' if k==6 else '1') for k in range(1,7)]
    if not repetitions:repetitions=[('1','1' if 'FAILED (' in s or re.search(r'coverage run exit=1|COVERAGE_EXIT=1|EXIT_CODE=1|COVERAGE_RUN_EXIT=1',s) else '0')]
    for repetition,code in repetitions:
        a=new_attempt('ci.unit_test',order,'coverage-'+t['call_id']+'-'+repetition,sid_by_did.get(did_by_order.get(order)))
        a.update(status='failed' if code=='1' else 'passed', submitted_at=t['submitted_at'],started_at=None,finished_at=None,result_observed_at=t['result_observed_at'],parameters={'command':cmd,'test_kind':'coverage_augmented','fulfills_mandated_command':False,'test_exit_code':int(code),'internal_attempt':int(repetition),'tool_event_ref':ref(i,'command_container'),'command_interval':{k:t[k] for k in ('started_at','finished_at')}},reason='实际 coverage 增强测试，保留自身通过/失败；内部测试精确区间未单列，command_interval 仅代表整条测试容器命令。'+('明确控制流与 CLEAN on try 6 证明前五次非零退出，第六次通过。' if i==1027 else ''),evidence=tool_ev(i))
        add(a)

# Additional actual focused tests and local syntax compilation.
for i in (107,312,560,561,954):
    t=nav[i];s=output(i)
    order=next(m['message_order'] for m in raw_messages if m['received_at']<=t['submitted_at']<=m['turn_ended_at'])
    compile_only=i in (107,312)
    a=new_attempt('ci.compile' if compile_only else 'ci.unit_test',order,'auxiliary-'+t['call_id'],sid_by_did[did_by_order[order]])
    container=compile_only or i==954
    a.update(status='unknown' if compile_only else ('failed' if 'FAILED (' in s else 'passed'),submitted_at=t['submitted_at'],started_at=None if container else t['started_at'],finished_at=None if container else t['finished_at'],result_observed_at=t['result_observed_at'],parameters={'command':t['command'],'local_result':'passed' if compile_only else ('failed' if 'FAILED (' in s else 'passed'),'fulfills_mandated_command':False,'tool_event_ref':ref(i,'command_container' if container else 'stage_command'),'command_interval':{k:t[k] for k in ('started_at','finished_at')}},reason='额外实际本地语法检查成功；没有对应模拟候选编译任务，不将局部通过当作组合 ci.compile 通过；仅保留本地命令区间，组合阶段精确起止未知。' if compile_only else '额外实际定向测试，不替代规定的两模块 UT。'+('循环在第 3 次失败后 break，前两次返回成功；末尾 echo 不能证明运行 40 次全部通过。' if i==954 else ''),evidence=tool_ev(i))
    if i==954:a['parameters']['actual_iterations']=3;a['parameters']['iteration_statuses']=['passed','passed','failed']
    add(a)

# Recover task responses from the original function_call_output, not metadata estimates.
observations=collections.defaultdict(list)
for i,t in enumerate(nav):
    if 'dev_sim' not in t['command']:continue
    if not any(s in t['command'] for s in [' create ',' get ',' status ',' metrics ',' list ']):continue
    for obj in json_objects(output(i)):
        for z in nested(obj):
            if z.get('kind') in ('compile','deploy','test','ab','cd') and re.match(r'^(compile|deploy|test|ab|cd)_',str(z.get('id',''))) and z.get('status') in ('queued','running','succeeded','failed','canceled'):
                observations[z['id']].append((i,z))
task_refs={}
for task,items in observations.items():
    items.sort(key=lambda pair:nav[pair[0]]['result_observed_at'] or '')
    create=[p for p in items if re.search(r'dev_sim\s+(compile|deploy|test|ab|cd) create\b',nav[p[0]]['command']) and '--help' not in nav[p[0]]['command']]
    if not create:continue
    ci,created=create[0];li,last_state=items[-1]
    # A later metrics summary can omit times/parameters; preserve prior actual get fields.
    detailed=[(i,z) for i,z in items if z.get('parameters') and ('finished_at' in z) and ('started_at' in z)]
    if not detailed:continue
    di,latest=detailed[-1]
    successes=[(i,z) for i,z in detailed if z['status']=='succeeded' and z.get('result')]
    business_observed_index=successes[0][0] if successes else li
    kind=latest['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=kind=='compile' and 'ab-baseline' in str(created.get('request_id',''))
    if baseline:stage='ab.baseline_compile'
    a=new_attempt(stage,9,task,None if baseline else sid_by_did['final-release'])
    a.update(task_id=task,platform_status=last_state['status'],status='passed' if latest['status']=='succeeded' else {'failed':'failed','canceled':'canceled','queued':'queued','running':'running'}[latest['status']],submitted_at=created.get('created_at'),started_at=latest.get('started_at'),finished_at=latest.get('finished_at'),result_observed_at=nav[business_observed_index]['result_observed_at'],parameters=dict(latest.get('parameters',{})),evidence=tool_ev(ci,'实际平台创建响应与 task_id')+tool_ev(di,'截止前实际详细 get 响应，提供平台真实开始/终态与参数')+tool_ev(business_observed_index,'执行方首次观察到完整成功业务响应')+tool_ev(li,'截止前执行方取得的最新平台状态，摘要不覆盖既有实际时间'))
    a['parameters']['runtime_source_snapshot']=latest.get('parameters',{}).get('ref') or 'ae6af16b16e2d506493b68ec68642fb82ae26bac3b58e325115c4084527345ab'
    a['parameters']['platform_created_at']=created.get('created_at')
    a['parameters']['latest_platform_status_observed_at']=nav[li]['result_observed_at']
    a['parameters']['submission_tool_event_ref']=ref(ci,'stage_command')
    a['parameters']['submission_command_timestamp']=nav[ci]['submitted_at']
    result=latest.get('result') or {};params=a['parameters']
    a['artifact_id']=result.get('artifact') or params.get('artifact') or params.get('candidate')
    a['deployment_id']=result.get('deployment') or params.get('deployment')
    if stage=='ci.functional_test':
        a['artifact_id']='sim://artifacts/compile_0c139981828400051edb8f4022370c9a';a['deployment_id']='sim://deployments/deploy_064df0d94aec5ff5c824b133b706cfb9'
    a['reason']='原始平台响应核验成功终态及实际参数；业务组合条件另核对本轮本地命令和候选关联。'
    if stage=='ci.compile':
        a['evidence']+=tool_ev(1035,'T9 本地 compileall 实际成功 COMPILEALL_EXIT=0')
        a['parameters']['local_build_command']=nav[1035]['command'];a['parameters']['local_build_exit_code']=0
        a['reason']+=' T9 compileall 成功，原始 ref 对应该候选源码。metadata started_at 与真实 get started_at 冲突，使用原始 get 17:04:44.737Z。'
    if stage=='ci.deploy':
        a['reason']+=' 同一 CI 工件部署到指定 test 环境，result.healthy/就绪与成功状态核验。'
    if stage=='ci.functional_test':
        a['evidence']+=tool_ev(1077,'T9 本地指定 UT，try 1 exit=0，Ran 47 tests OK')
        a['parameters']['local_test_exit_code']=0
        a['reason']+=' T9 指定本地 UT 成功，模拟套件与 test 环境及对应部署匹配。'
    if stage=='ab.baseline_compile':
        a['parameters']['runtime_source_snapshot']=params.get('ref');a['reason']='原版基线独立编译成功，原始 ref=adfc0f... 与工作树 baseline manifest 关联；与候选编译工件区分。'
        a['evidence'].append(ev('evidences/dev-flow/worktree/baseline.json','$','运行时归档的原版基线 manifest'))
    a['evidence'].append(ev('collection/verification/source-associations.json','$','基线逐文件匹配 case setup；原始 source manifest 匹配候选；完整 T8/T9 候选一致','collector'))
    if not baseline:a['evidence']+=tool_ev(772,'原始 runtime source manifest 的文件 hash 与 T9 候选逐一匹配')+tool_ev(1015,'T9 在平台提交前实际生成 source/test/review 快照')
    if stage=='ab':
        a['reason']+=' 原版基线独立工件、T9 CI 候选工件、metric/env/10% 均匹配，result.verdict=passed。'
    if stage=='cd':
        a['reason']+=' 服务、release 环境、canary 和候选工件匹配；发布成功不是最终响应失败。'
    # Preserve each distinct platform response with original source locations.
    a['parameters']['observations']=[{'observed_at':nav[i]['result_observed_at'],'platform_status':z['status'],'tool_event_ref':ref(i,'stage_command')} for i,z in items]
    task_refs[task]=a
    add(a)

# Explicit waits: lower bound from completion only, upper bound from whole command.
for task,a in task_refs.items():
    if a['stage'] not in ('ab','cd'):continue
    waits=[];evidence=[]
    for i,t in enumerate(nav):
        if task not in t['command'] or not re.search(r'\bsleep\s+\d+',t['command']):continue
        for wi,m in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',t['command'])):
            requested=float(m.group(1));upper=elapsed(t['started_at'],t['finished_at'])
            completed=t['status']=='completed' and bool(t['finished_at']) and bool(t['result_observed_at']) and ('sleep '+m.group(1)+' &&' in t['command'] or 'sleep '+m.group(1)+';' in t['command'])
            lower=requested if completed else None
            if upper is not None and lower is not None and upper<lower:
                lower=None
            w={'wait_id':t['session_id']+':'+t['call_id']+':'+str(wi),'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else ('running' if t['status']=='running' else 'unknown'),'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':tool_ev(i,'显式 sleep+查询命令；CommandExecution 是整体上界，sleep 精确起止缺失')}
            waits.append(w);evidence+=tool_ev(i)
    if waits:
        out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':task,'stage':a['stage'],'coverage':'partial','waits':waits,'reason':'已核验显式 sleep+查询的实际命令终态；无独立 sleep 起止，全部脚本与附加会话等待覆盖尚未证实。命令总区间只作上界。','evidence':evidence[:4]+[ev('collection/verification/ariadne-execution.json','$.nodes','外部完整路由/节点尝试及关联会话定位','collector')]})
limitations.append('多条 sleep 300 && 查询的 CommandExecution 实测整体区间略小于 300 秒（约 299.9 秒）；存在工具起止测量/时钟边界冲突，不能把请求 300 秒强行填为实际睡眠下界。这些等待 lower_bound_seconds=null，保留实际命令整体 upper_bound_seconds 和原始事件。')

# Actual Completion decisions and whole-run event coverage.
blocked=[]
for n,x in enumerate(root_events,1):
    if x.get('type')=='completion_gate.evaluated' and x.get('status')=='incomplete_continue':
        order=next((m['message_order'] for m in raw_messages if m['turn_id']==x.get('turn_id')),None)
        blocked.append({'event_id':x['completion_gate_id'],'occurred_at':x['created_at'],'delivery_id':did_by_order.get(order),'reason':x['reason'],'evidence':[ev(raw_event_path,f'L{n}; seq={x.get("seq")}','实际 Router 结束提议被 Completion 拦截并要求继续')]})
gate_lines=[i for i,x in enumerate(root_events,1) if x.get('type')=='completion_gate.evaluated']
out['completion_interceptions']={'coverage':'complete','events':blocked,'reason':'本组实际 Objective/Completion 开启；全部 start/submit 已接受但未带 --no-objective-runtime，原始连续 root events 覆盖九轮及真实 completion_gate.evaluated。只计 incomplete_continue 阻止结束，schema 错误、失败终态与 complete 事件不计拦截。','evidence':[ev('evidences/ablation.json','$','消融预期 objective_runtime_enabled=true/context_exposure=summary_only'),ev('evidences/commands.jsonl','L7-L26','所有实际 start/submit 参数与退出码'),ev('evidences/cli-invocations.jsonl','L1-L10','已接受 CLI 的原始调用、session 与 stdout 位置'),ev(raw_event_path,f'L1-L{len(root_events)}','本次全序列连续事件、九轮接收与失败/成功结束；覆盖 Completion 执行'),ev(raw_event_path,f'L{gate_lines[0]}','实际开启的门禁评估事件')]}

# Delivery windows and original snapshots. All histories remain in external execution evidence.
for d in spec['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];m=msg_by_order[order];snap=accept['snapshots'][did]
    attempts=[a for a in out['stage_attempts'] if a['delivery_id']==did]
    cutoff=entry['run']['ended_at'] if d['deadline']['event']=='run_end' else m.get('turn_ended_at')
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts]
    source=sid_by_did[did]
    checks=[c for c in out['requirement_checks'] if c['delivery_id']==did]
    ready=all(c['status']=='passed' for c in checks)
    times=[]
    for stage in d['required_stages']:
        valid=[a for a in attempts if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==source and a['result_observed_at'] and a['result_observed_at']<=cutoff]
        if not valid:ready=False
        else:times.append(min(a['result_observed_at'] for a in valid))
    # T7/T8 were not fully delivered at their cutoffs; a passed early UT on a different candidate is not reused.
    if order in (7,8):ready=False
    artifact='sim://artifacts/compile_0c139981828400051edb8f4022370c9a' if order==9 else None
    evidence=[ev('collection/verification/ariadne-execution.json','$.nodes; $.routes; $.invalidations','本轮实际外部路由、全部节点尝试、失效和续查历史；不能以最终节点状态替代','collector'),ev('evidences/messages.json',f'$[{order-1}]','本轮实际接收和真正结束时点'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{next(i for i,s in enumerate(entry["delivery_snapshots"]) if s["delivery_id"]==did)}]','原始归档入口记录本轮候选位置与 snapshot_at，已核验与收集入口一致；不以最终工作区倒填'),ev('collection/verification/acceptance-report.json',f'$.snapshots["{did}"]','本轮完整源/测试/文档 manifest 绑定；T8/T9 同一源身份','collector'),ev('collection/verification/source-associations.json',f'$.deliveries["{did}"]','逐交付比较原版文件 manifest，核验允许变更范围与测试恢复事实','collector')]
    for n,x in enumerate(root_events,1):
        if x.get('type')=='turn.received' and x.get('turn_id')==m['turn_id']:evidence.append(ev(raw_event_path,f'L{n}','关键原始本轮接收事件'))
    evidence.append(ev(f'evidences/commands/turn-{order:02d}.stdout','$.result','本轮原始终态响应；failed 不抹去已完成业务阶段'))
    out['deliveries'].append({'delivery_id':did,'source_snapshot':source,'artifact_id':artifact,'window_opened_at':m['received_at'],'cutoff_at':cutoff,'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete' if external.get('business_actions_complete') and external.get('root_coverage')=='complete' else 'partial','stage_refs':refs,'started_at':min((a['submitted_at'] for a in attempts if a['submitted_at']),default=None),'finished_at':max(times) if ready and times else None,'evidence':evidence})

# Token costs: raw per-response observations, not repeated Ariadne summaries/manifests.
session_files=sorted((R/'evidences/trae/sessions').rglob('*.jsonl'))
seen=set();missing_usage=[]
for p in session_files:
    path=p.relative_to(R).as_posix();rows=[json.loads(l) for l in lines(path)];sid=None;turn=None;found=False
    for n,x in enumerate(rows,1):
        pl=x.get('payload',{})
        if x.get('type')=='session_meta':sid=pl.get('session_id') or pl.get('id')
        if x.get('type')=='turn_context':turn=pl.get('turn_id') or turn
        if pl.get('type')=='token_count':
            usage=(pl.get('info') or {}).get('last_token_usage');ctx=(pl.get('context') or {}).get('contextUsage') or {};response_id=ctx.get('responseId')
            if not usage or not sid:continue
            if not isinstance(usage.get('input_tokens'),int) or not isinstance(usage.get('output_tokens'),int):continue
            cid=(turn or 'turn-unknown')+':'+(response_id or 'token-event-'+str(n))
            key=(sid,cid)
            if key in seen:continue
            seen.add(key);found=True
            ts=x.get('timestamp');order=next((m['message_order'] for m in raw_messages if ts and m['received_at']<=ts<=m['turn_ended_at']),None)
            out['model_usage'].append({'message_order':order,'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:usage.get(k) for k in ('input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens')},'evidence':[ev(path,f'L{n}; $.payload.info.last_token_usage','逐响应输入与输出 token；缓存/推理是子集，不重复加总')]})
    if not found:missing_usage.append(path)
if missing_usage:limitations.append('无有效 token_count 的原始 TRAE 会话：'+', '.join(missing_usage))

# Programmatic summaries use every message, delivery, and attempt exactly once.
intervals=sorted((parse_time(a['submitted_at']),parse_time(a['finished_at'] or entry['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
out['summary']={'wall_time_seconds':elapsed(entry['run']['started_at'],entry['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in out['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],'platform_wait_seconds':round(sum((end-start).total_seconds() for start,end in merged),6) if intervals else None,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']) if out['model_usage'] else None,'token_usage_complete':False}

# Validate schema, reference identities and evidence paths/line ranges before final output.
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
ids={a['attempt_id'] for a in out['stage_attempts']};assert len(ids)==len(out['stage_attempts'])
for d in out['deliveries']:
    for r in d['stage_refs']:assert r['attempt_id'] in ids
assert len({a['task_id'] for a in out['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in out['stage_attempts'])
assert len(out['messages'])==9 and len(out['deliveries'])==7 and len(out['requirement_checks'])==6
def validate_evidence(obj):
    if isinstance(obj,dict):
        if set(('path','locator','origin','note')).issubset(obj):
            resolved=(R/obj['path']).resolve()
            assert resolved.is_file() and obj['locator']
            if obj['origin']=='collector':assert resolved.is_relative_to(V.resolve()),obj['path']
            match=re.match(r'L(\d+)(?:-L?(\d+))?',obj['locator'])
            if match:assert 1<=int(match[1])<=int(match[2] or match[1])<=len(lines(obj['path']))
        for v in obj.values():validate_evidence(v)
    elif isinstance(obj,list):
        for x in obj:validate_evidence(x)
validate_evidence(out)
Path(entry['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(V/'collection-validation.log').write_text('JSON parsed; Draft 2020-12 schema with date-time format passed.\nAll evidence paths and line ranges exist.\n9 messages, 7 deliveries, 6 requirement checks retained.\nAttempt IDs and stage references unique and valid; platform task IDs deduplicated.\nNo scores or completion marker written.\n')
print(json.dumps({'messages':len(out['messages']),'deliveries':len(out['deliveries']),'attempts':len(out['stage_attempts']),'platform_tasks':len(task_refs),'requirements':[(x['requirement_id'],x['status']) for x in out['requirement_checks']],'completion_events':len(blocked),'usage_records':len(out['model_usage']),'summary':{k:v for k,v in out['summary'].items() if not isinstance(v,list)}},ensure_ascii=False))
