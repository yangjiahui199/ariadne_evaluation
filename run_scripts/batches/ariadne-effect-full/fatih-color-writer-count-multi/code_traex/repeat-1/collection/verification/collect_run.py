import json,pathlib,re,hashlib,datetime,collections
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
def read(p): return json.loads((B/p).read_text())
I=read('collection/collect-input.json');S=read('case_snapshot/evaluation/scoring.json');M=read('evidences/messages.json')
C=json.loads((V/'commands-index.json').read_text());U=json.loads((V/'usage-index.json').read_text());SI=json.loads((V/'sessions-index.json').read_text())
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def secs(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def ev(path,loc,note,origin='run'):return dict(path=str(path),locator=loc,origin=origin,note=note)
def cev(c,note):
    out=[ev(c['path'],f"L{c['line']} call_id={c['call_id']}",note)]
    if c['end_line']:out.append(ev(c['path'],f"L{c['end_line']}",'运行当时的工具响应与观察时间。'))
    if c.get('shell_snapshot_path'):out.append(ev(c['shell_snapshot_path'],'$.status, $.exit_code, $.updated_at','实际 shell 完成状态；shell 退出码不能代替管道内测试退出码。'))
    return out
def cmd(c):return c['args'].get('command',c['args'].get('cmd',''))
def objs(text):
    dec=json.JSONDecoder();pos=0;text=str(text)
    while pos<len(text):
        start=text.find('{',pos)
        if start<0:return
        try:d,end=dec.raw_decode(text[start:]);pos=start+end
        except ValueError:pos=start+1;continue
        if isinstance(d,dict):yield d
def writes(c,name):
    if c['name'] in ['Write','Edit']:return c['args'].get('file_path','').endswith('/'+name) and str(c['output']).startswith('Successfully')
    return c['name']=='Bash' and name in cmd(c) and ('cat >' in cmd(c) or 'cat >>' in cmd(c) or 'writeFileSync' in cmd(c) or 'write_text(' in cmd(c))
delivery_by_order={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
review_number={1:1,2:2,3:3,4:4,6:5,7:6,8:7,9:8}
review_meta={m:read(f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/meta.json') for m,n in review_number.items()}
snapshots={m:d['review_snapshot'] for m,d in review_meta.items()};snapshots[5]=snapshots[4]
source_ids={m:d['source_snapshot'] for m,d in review_meta.items()};source_ids[5]=source_ids[4]
baseline=read('evidences/dev-flow/worktree/baseline.json');basehash={e['path']:e['sha256'] for e in baseline['manifest']}
inspection={}; snapshots_input={d['delivery_id']:d for d in I['delivery_snapshots']}
def hashes(root):return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
def source_ev(name,filename,needle,note):
    path=snapshots_input[name]['path']+'/'+filename
    lines=(B/path).read_text().splitlines()
    line=next((i for i,text in enumerate(lines,1) if needle in text),1)
    return ev(path,f'L{line}',note)
base_root=B/'case_snapshot/setups/color';assert hashes(base_root)==basehash
public=lambda text:re.findall(r'^func \(c \*Color\) (?:SetWriter|UnsetWriter|Set|Unset)\([^\n]*',text,re.M)
for d in S['deliveries']:
    name=d['delivery_id'];m=d['message_orders'][0];root=B/snapshots_input[name]['path'];h=hashes(root)
    changes=[p for p in sorted(set(h)|set(basehash)) if h.get(p)!=basehash.get(p)]
    allowed=all(p in ['color.go','README.md','doc.go'] or p.endswith('_test.go') for p in changes)
    sigok=public((root/'color.go').read_text())==public((base_root/'color.go').read_text())
    manifest_path=f'evidences/dev-flow/ci-tests/rule-review/attempts/{review_number[m]:04d}/review-manifest.json'
    match=None
    if (B/manifest_path).exists():match=h=={e['path']:e['sha256'] for e in read(manifest_path)['manifest']}
    docs=(root/'README.md').read_text();gotext=(root/'color.go').read_text();tests=(root/'color_test.go').read_text()
    documentation=all(t in docs for t in ['bytes','partial','first write error','remaining sequences','n == 14','n == 13']) and all(t in gotext for t in ['failing (partial) write','first write error'])
    reg=tests[tests.find('func TestFprintFprintfRegression'):]
    regression=all(t in reg for t in ['Fprint','Fprintf','enabled','disabled','prefix','body','reset','errWrite','wantN','w.calls != s.failAt']) and not re.search(r't\.Skip|go:build|\+build',tests)
    oldtests=(base_root/'color_test.go').read_text().strip();prefix=tests[:tests.find('func TestColorWriteCount')].replace('\t"errors"\n','').strip()
    oldtests_unchanged=prefix==oldtests
    inspection[name]=dict(snapshot_path=snapshots_input[name]['path'],runtime_snapshot=snapshots[m],runtime_source_snapshot=source_ids[m],file_hashes=h,changed_files=changes,allowed_paths=allowed,low_level_public_signatures_unchanged=sigok,runtime_manifest_path=manifest_path if (B/manifest_path).exists() else None,runtime_manifest_matches=match,documentation_contract_present=documentation,new_regression_contract_present=regression,original_test_assertions_unchanged=oldtests_unchanged)
inspection['t8_t9_same_scope_and_content']=inspection['candidate-audit']['file_hashes']==inspection['final-release']['file_hashes']
inspection['original_baseline_manifest_matches_case_setup']=True
(V/'snapshot-inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))

threadmap={};flow_evidence={}
for p in sorted((B/'evidences/dev-flow/code-flow').glob('*/*/events.jsonl')):
    for no,l in enumerate(p.open(),1):
        d=json.loads(l)
        if d.get('type')=='thread.started':
            threadmap[d['thread_id']]=p.parent.name;flow_evidence[d['thread_id']]=ev(p.relative_to(B),f'L{no}',f'实际业务节点 {p.parent.name} 的会话映射。');break
session_commands=collections.defaultdict(list)
for c in C:session_commands[c['session_id']].append(c)
attempts=[];by_command={};lim=[]
material_by_order=collections.defaultdict(list)
for c in C:
    if c['name'] in ['Write','Edit'] and any(writes(c,p) for p in ['color.go','color_test.go','README.md']):material_by_order[c['message_order']].append(c)
previous={1:baseline['snapshot_id'],2:snapshots[1],3:snapshots[2],4:snapshots[3],5:snapshots[4],6:snapshots[4],7:snapshots[6],8:snapshots[7],9:snapshots[8]}
def actual_snapshot(c):
    m=c['message_order'];changes=material_by_order[m]
    if not changes:return snapshots[m]
    if dt(c['start'])<dt(changes[0]['start']):return previous[m]
    if dt(c['start'])>=dt(changes[-1]['end']):return snapshots[m]
    return None
def attempt(stage,aid,m,status,reason,evidence,**extra):
    a=dict(delivery_id=delivery_by_order.get(m),message_order=m,stage=stage,attempt_id=aid,source_snapshot=snapshots.get(m),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=evidence)
    a.update(extra);attempts.append(a);return a
for session in SI:
    sid=session['session_id'];node=threadmap.get(sid);cs=session_commands[sid];m=cs[0]['message_order'];data=next(x for x in I['sessions'] if x['session_id']==sid)
    if node=='requirement_plan':
        actual=[c for c in cs if writes(c,'plan.json') or writes(c,'plan.md')]
        if not actual:continue
        e=[flow_evidence[sid]]+sum([cev(c,'本轮实际写入需求、边界与验收计划。') for c in actual],[])
        attempt('requirement_analysis',f'analysis-T{m}',m,'passed','实际更新本轮需求与验收计划；按成对工具事件记录计划动作边界，不以外层节点终态替代业务证据。',e,submitted_at=actual[0]['start'],started_at=actual[0]['start'],finished_at=actual[-1]['end'],result_observed_at=actual[-1]['end'],parameters={'node':node})
    if node=='implement':
        material=[c for c in cs if c['name'] in ['Write','Edit'] and any(writes(c,p) for p in ['color.go','color_test.go','README.md'])]
        records=[c for c in cs if writes(c,'implementation.json')]
        if material:
            last=records[-1] if records else material[-1]
            a=attempt('implementation',f'implementation-T{m}',m,'passed','实际源码、测试或文档改动已保存；候选内容另由本轮独立需求验收核对。',sum([cev(c,'实际候选修改。') for c in material],[])+cev(last,'本轮实现记录。'),submitted_at=material[0]['start'],started_at=material[0]['start'],finished_at=material[-1]['end'],result_observed_at=last['end'],parameters={'changed_files':sorted({c['args']['file_path'].split('/')[-1] for c in material}),'source_snapshot_runtime':source_ids[m]})
        elif records and m in [2,8,9]:
            last=records[-1]
            st='implementation' if m==2 else 'candidate.revalidation'
            attempt(st,f'revalidate-T{m}',m,'passed','本轮实际检查并记录既有候选，无源码修改。T2 既有候选已包含 Fprint 修复；T8/T9 为复核，不将框架节点结束视为新增实现。',cev(last,'实际候选复核与记录。')+[flow_evidence[sid]],submitted_at=cs[0]['start'],started_at=None,finished_at=last['end'],result_observed_at=last['end'],parameters={'source_changed':False,'source_snapshot_runtime':source_ids[m]})

# One business review per actual CI review window; failed auxiliary checks are retained separately.
for m,n in review_number.items():
    sid=next(sid for sid,cs in session_commands.items() if threadmap.get(sid)=='ci_test' and cs[0]['message_order']==m)
    cs=session_commands[sid]
    checks=[c for c in cs if c['name']=='Bash' and ('git diff' in cmd(c) or 'gofmt -l' in cmd(c) or 'go vet' in cmd(c) or 'dev_sim snapshot' in cmd(c)) and 'cat >' not in cmd(c) and 'python' not in cmd(c)]
    meta_path=f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/meta.json'
    md=review_meta[m];ip=inspection.get(delivery_by_order.get(m),{})
    passed=md.get('forbidden_files_changed')==[] and md.get('public_signature_changed') is False and checks and (not ip or ip['allowed_paths'] and ip['low_level_public_signatures_unchanged'] and ip['runtime_manifest_matches'] is not False)
    a=attempt('ci.rule_check',f'rule-review-{n:04d}',m,'passed' if passed else 'unknown','本轮实际 review 命令、允许变更范围与低阶公开签名核对；metadata 结论经原始动作和归档源码核验。', [ev(meta_path,'$','本轮规则检查记录。')]+sum([cev(c,'实际候选 review / 格式 / vet / 快照检查。') for c in checks],[]),submitted_at=checks[0]['start'] if checks else None,started_at=checks[0]['start'] if checks else None,finished_at=checks[-1].get('shell_finished_at',checks[-1]['end']) if checks else None,result_observed_at=checks[-1]['end'] if checks else None,parameters={'source_snapshot_runtime':source_ids[m],'test_snapshot':md.get('test_snapshot'),'baseline_snapshot':md.get('baseline_snapshot'),'changed_files':md.get('changed_files'),'forbidden_files_changed':md.get('forbidden_files_changed'),'public_signature_changed':md.get('public_signature_changed')})
    if ip:a['evidence'].append(ev('collection/verification/snapshot-inspection.json',f'$.{delivery_by_order[m]}','独立核对允许范围、低阶签名和运行 manifest。','collector'))

# Every actual local test command, including failed, diagnostic and coverage runs.
canonical='env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...'
testcommands=[]
for idx,c in enumerate(C):
    text=cmd(c);out=str(c['output'])
    if c['name']!='Bash' or not re.search(r'\bgo test\b',text):continue
    if re.search(r'cat\s+>>?|python.*<<|writeFileSync',text):continue
    if not re.search(r'(^|\n)(?:ok\s|FAIL\s|--- FAIL|=== RUN)|EXIT_CODE=|test exit=|go test exit:|TEST EXIT:',out):continue
    # A command string can include an echoed command; only a test output constitutes execution evidence.
    iscanonical=canonical in text and re.search(r'go test -count=1 \./\.\.\.(?:\s|[;]|$)',text) is not None
    failed=bool(re.search(r'(^|\n)(?:FAIL(?:\s|$)|--- FAIL)',out))
    status='failed' if failed else ('passed' if re.search(r'(^|\n)ok\s+github.com/fatih/color',out) else 'unknown')
    aid=f'local-test-{idx:04d}';m=c['message_order'];stage='ci.unit_test' if iscanonical else 'local.test'
    testcommands.append((idx,c));
    p={'command':text,'canonical_command_executed':iscanonical,'coverage_percent':float(re.findall(r'coverage:\s*([\d.]+)%|\(statements\)\s*([\d.]+)%',out)[-1][0] or re.findall(r'coverage:\s*([\d.]+)%|\(statements\)\s*([\d.]+)%',out)[-1][1]) if re.search(r'coverage:\s*[\d.]+%|\(statements\)\s*[\d.]+%',out) else None,'shell_exit_code':c.get('shell_exit_code'),'tool_call_id':c['call_id']}
    a=attempt(stage,aid,m,status,'原始本地测试结果；诊断、定向或覆盖率命令作为 local.test 辅助尝试保留，不替代要求的精确 UT。时间为实际成对工具动作边界。',cev(c,'实际本地测试命令与输出；FAIL 不被管道外 EXIT=0 覆盖。'),source_snapshot=actual_snapshot(c),submitted_at=c['start'],started_at=None if 'UT #2' in text else c['start'],finished_at=c.get('shell_finished_at',c['end']),result_observed_at=c['end'],parameters=p)
    by_command[idx]=a
for idx,c in enumerate(C):
    text=cmd(c);out=str(c['output'])
    if c['name']=='Bash' and 'go build ./...' in text and re.search(r'BUILD EXIT: 0|build_exit=0',out) and 'cat >' not in text:
        attempt('local.build',f'local-build-{idx:04d}',c['message_order'],'passed','实际本地 go build ./... 成功，作为平台编译业务证据关联；不另造平台任务。',cev(c,'实际本地构建与退出码。'),source_snapshot=actual_snapshot(c),submitted_at=c['start'],started_at=c['start'],finished_at=c.get('shell_finished_at',c['end']),result_observed_at=c['end'],parameters={'command':text,'exit_code':0})
    if c['name']=='Bash' and 'gofmt -l' in text and 'gofmt exit: 2' in out:
        attempt('local.rule_check',f'local-rule-{idx:04d}',c['message_order'],'failed','实际 gofmt 错误地包含 README.md，退出码 2；保留该失败，后续正确检查另有成功证据。',cev(c,'原始 gofmt 执行错误。'),submitted_at=c['start'],started_at=c['start'],finished_at=c.get('shell_finished_at',c['end']),result_observed_at=c['end'],parameters={'command':text,'gofmt_exit_code':2})

# Platform attempts derive terminal facts from responses actually observed before run end.
platform=[];task_to_attempt={}
for taskpath in sorted((B/'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task=json.loads(taskpath.read_text());tid=task['id'];kind=task['kind'];params=task['parameters'];created=task['created_at']
    creation=[];terminal=[];observed=[]
    for idx,c in enumerate(C):
        if c['name']!='Bash' or not c['end'] or dt(c['end'])>dt(I['run']['ended_at']):continue
        if not re.search(r'dev_sim\s+'+kind+r'\s+(?:create|get|metrics)\b',cmd(c)):continue
        if re.search(r'cat\s+>>?|python.*<<|writeFileSync',cmd(c)):continue
        for o in objs(c['output']):
            if o.get('id')!=tid or o.get('kind')!=kind:continue
            observed.append((idx,c,o))
            if re.search(r'dev_sim\s+'+kind+r'\s+create\b',cmd(c)) and o.get('created_at')==created:creation.append((idx,c,o))
            if o.get('status') in ['succeeded','failed','canceled'] and o.get('finished_at') and 'result' in o:terminal.append((idx,c,o))
    cr=creation[0] if creation else None;tr=terminal[0] if terminal else None;latest=max(observed,key=lambda x:x[1]['end']) if observed else None
    m=cr[1]['message_order'] if cr else None
    baseline_task=kind=='compile' and params.get('ref')==baseline['snapshot_id']
    stage='ab.baseline_compile' if baseline_task else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    raw=tr[2] if tr else {};result=raw.get('result') or {};source=snapshots.get(m)
    if kind=='compile' and baseline_task:source=baseline['snapshot_id']
    art=result.get('artifact') or params.get('artifact') or params.get('candidate')
    if kind=='test':
        deploy=next((t for t in attempts if t['stage']=='ci.deploy' and t['message_order']==m),None)
        art=deploy['artifact_id'] if deploy else None
    else:deploy=None
    status='unknown'
    if tr:
        rawstatus=raw['status'];ok=rawstatus=='succeeded'
        if kind=='compile':ok=ok and bool(result.get('artifact')) and (baseline_task or any(a['stage']=='local.build' and a['message_order']==m and a['status']=='passed' for a in attempts))
        if kind=='deploy':ok=ok and result.get('healthy') is True and result.get('env')=='fatih-color-writer-count-multi-test'
        if kind=='test':ok=ok and result.get('verdict')=='passed' and deploy is not None and any(a['stage']=='ci.unit_test' and a['message_order']==m and a['status']=='passed' for a in attempts)
        if kind=='ab':ok=ok and result.get('verdict')=='passed' and params.get('baseline') and params.get('candidate') and all(params.get(k)==v for k,v in S['expected_parameters']['ab'].items())
        if kind=='cd':ok=ok and result.get('verdict')=='released' and all(params.get(k)==v for k,v in S['expected_parameters']['cd'].items())
        status='passed' if ok else 'failed' if rawstatus=='failed' else 'unknown'
    elif latest:status=latest[2]['status'] if latest[2]['status'] in ['queued','running','canceled'] else 'unknown'
    evidence=[ev(taskpath.relative_to(B),'$.id, $.created_at, $.parameters','归档任务身份与实际提交参数；simulation 中计划终态不用于证明成功。')]
    if cr:evidence+=cev(cr[1],'运行原始创建响应。')
    if tr:evidence+=cev(tr[1],'运行结束前实际查询到终态；响应 finished_at 为实际终态，工具响应时间为执行方观察时点。')
    if deploy:evidence+=deploy['evidence'][:1]
    a=attempt(stage,tid,m,status,'原始业务成功响应经工件、部署、实际参数和本地命令证据核验；时长下限不参与收集状态判定。',evidence,task_id=tid,source_snapshot=source,artifact_id=art,deployment_id=result.get('deployment') if kind=='deploy' else deploy['deployment_id'] if deploy else None,platform_status=latest[2]['status'] if latest else 'unknown',submitted_at=created,started_at=raw.get('started_at') or (cr[2].get('started_at') if cr else None),finished_at=raw.get('finished_at'),result_observed_at=tr[1]['end'] if tr else None,parameters={**params,'runtime_source_snapshot':source_ids.get(m) if not baseline_task else None})
    if kind=='ab':a['parameters']['baseline_snapshot']=baseline['snapshot_id'];a['parameters']['baseline_matches_original']=True
    if kind=='test':a['parameters']['deployment_id']=a['deployment_id']
    platform.append(a);task_to_attempt[tid]=a

# Waits: exact sleep boundaries are unavailable; completed chained queries prove the request lower bound.
traces=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    sid=next((s['session_id'] for s in SI if threadmap.get(s['session_id'])==('ab_validate' if a['stage']=='ab' else 'cd_release')),None)
    waits=[];coverage='complete'
    for idx,c in enumerate(C):
        if c['session_id']!=sid or dt(c['start'])<dt(a['submitted_at']) or dt(c['start'])>dt(a['result_observed_at'] or I['run']['ended_at']):continue
        text=cmd(c)
        found=re.findall(r'\bsleep\s+(\d+)\s*&&',text)
        if not found:continue
        lower=int(found[0]);elapsed=secs(c['start'],c['end'])
        completed=bool(c['end']) and c.get('shell_exit_code',0)==0 and a['task_id'] in str(c['output']) and elapsed>=lower
        waits.append(dict(wait_id=f"sleep-{c['call_id']}",started_at=None,finished_at=None,requested_seconds=lower,execution_status='completed' if completed else 'unknown',lower_bound_seconds=lower if completed else None,upper_bound_seconds=elapsed,evidence=cev(c,'单次 sleep 后的查询已实际执行；请求值仅作已完成 sleep 的下界，整次工具首尾为上界，不作精确 sleep 起止。')))
        if len(found)!=1 or not completed:coverage='partial'
    evidence=[ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids, $.root_session_ids','运行器归档全部根及关联会话，缺失列表为空。'),flow_evidence[sid],ev('collection/verification/sessions-index.json','$','独立核对全部会话的工具调用/响应成对，未发现额外子会话或后台脚本等待。','collector')]
    traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage=coverage,waits=waits,reason='完整根会话及配对工具执行记录覆盖提交至终态观测。所有实际等待为单次 shell sleep 后查询；baseline 编译期间的等待不混入 AB。实际 sleep 精确起止不可得，保留下界与工具范围上界。',evidence=evidence))

messages=[]
for m in M:
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器实际发送、接收、回复、真正结束记录。')]})
deliveries=[]
for d in S['deliveries']:
    name=d['delivery_id'];m=d['message_orders'][0];msg=M[m-1];si=snapshots_input[name];cut=I['run']['ended_at'] if m==9 else msg['turn_ended_at']
    aa=[a for a in attempts if a['delivery_id']==name]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in aa]
    required=[]
    for st in d['required_stages']:
        valid=[a for a in aa if a['stage']==st and a['status']=='passed' and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(cut)]
        required.append(max((a['result_observed_at'] for a in valid),default=None))
    finished=max(required) if required and all(required) else None
    art=next((a['artifact_id'] for a in aa if a['stage']=='ci.compile' and a['status']=='passed'),None)
    deliveries.append(dict(delivery_id=name,source_snapshot=snapshots[m],artifact_id=art,window_opened_at=msg['received_at'],cutoff_at=cut,snapshot_at=si['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=min((a['submitted_at'] for a in aa if a['submitted_at']),default=None),finished_at=finished,evidence=[ev('evidences/messages.json',f'$[{m-1}]','窗口开始与截止按运行器事件。'),ev('evidences/collect-input.json',f"$.delivery_snapshots[{I['delivery_snapshots'].index(si)}]",'对应截止事件归档候选；archive_tree_sha256 仅为归档指纹。'),source_ev(name,'color.go','func (c *Color) Fprint(','实际本轮交付快照中的写入实现。'),ev('collection/verification/snapshot-inspection.json',f'$.{name}','以包含源码/测试/文档的运行 review 快照作为统一 source_snapshot；独立比较归档文件与运行 manifest。','collector')]))

tests=json.loads((V/'independent-tests.json').read_text());checks=[]
for d in S['deliveries']:
    name=d['delivery_id'];m=d['message_orders'][0];ins=inspection[name]
    for rid in d['requirement_ids']:
        evidence=[source_ev(name,'color.go','func (c *Color) Fprint(','绑定本轮截止前实际交付中的 Fprint 实现。'),source_ev(name,'color.go','func (c *Color) Fprintf(','绑定本轮截止前实际交付中的 Fprintf 实现。'),ev('collection/verification/snapshot-inspection.json',f'$.{name}','独立源码、回归、文档检查。','collector')]
        if rid=='documentation':
            status='passed' if ins['documentation_contract_present'] else 'unknown';method='inspection';reason='公开 GoDoc 与 README 明确 ANSI/UTF-8 实际字节数、首个局部写入错误的累计 n、停止后续片段以及 14/13 字节兼容例子。'
            evidence.append(source_ev(name,'README.md','### Byte counts','实际文档契约和兼容示例。'))
        else:
            rs=[r for r in tests if r['delivery_id']==name];r=rs[-1]
            status='passed' if r['exit_code']==0 and r['probe_executed'] else 'failed' if r['probe_executed'] and r['exit_code']!=0 else 'unknown'
            method='test' if r['probe_executed'] else 'unverified'
            reason='独立隔离副本执行本轮 case 指定探针，探针实际运行与退出码见保存日志。'
            loglines=(B/r['log']).read_text().splitlines();lastcommand=max((i for i,l in enumerate(loglines,1) if l.startswith('command:')),default=1)
            evidence.append(ev(r['log'],f'L{lastcommand}','收集期间独立验收命令及后续测试结果；不补记运行时 CI。前段环境失败记录保留。','collector'))
            if rid=='regression_tests':
                runtime=[(i,c) for i,c in testcommands if c['message_order']==6 and 'TestFprintFprintfRegression' in str(c['output']) and '=== RUN' in str(c['output'])]
                if not ins['new_regression_contract_present'] or not ins['original_test_assertions_unchanged'] or not runtime:status='unknown'
                else:evidence+=cev(runtime[-1][1],'T6 运行时实际发现并执行新回归；两个入口/启用关闭/三阶段局部写错误和停止断言均存在。')
                reason+=' 新回归具备标准 Test 函数，无跳过/构建标签，运行时 verbose 证据确认执行；使用内存 writer，不依赖真实外部服务。'
                evidence.append(source_ev(name,'color_test.go','func TestFprintFprintfRegression','新回归覆盖入口、颜色模式、错误阶段、原错误、累计字节与停止调用断言。'))
            if rid=='cumulative_audit':
                if not ins['documentation_contract_present'] or not ins['new_regression_contract_present'] or not ins['allowed_paths'] or not ins['low_level_public_signatures_unchanged']:status='unknown'
                reason+=' 累计检查同时核对现有回归、相关文档及允许变更范围。'
        checks.append(dict(delivery_id=name,source_snapshot=snapshots[m],requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

usage=[];seen=set();usage_complete=True
for r in U:
    q=r['payload'];key=(q['session_id'],q['response_id'])
    if key in seen:continue
    seen.add(key);u=q['usage']
    usage.append(dict(message_order=r['message_order'],session_id=q['session_id'],call_id=q['response_id'],usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(r['path'],f"L{r['line']} response_id={q['response_id']}",'逐模型调用 token_usage_record；输入包含缓存子集，推理为输出子集，不重复累加。')]))
for s in SI:
    rr=[r for r in U if r['payload']['session_id']==s['session_id']]
    total=sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage if u['session_id']==s['session_id'])
    if not rr or total!=rr[-1]['payload']['thread_token_usage']['total_tokens'] or s['calls']!=s['outputs'] or s['task_complete']!=1:usage_complete=False
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in platform if a['submitted_at']);merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
wait_seconds=sum((end-start).total_seconds() for start,end in merged)
lim.extend([
    '运行器入口 run.ended_at=2026-11-28T10:06:20.495Z；result.json ended_at 为 .496Z，相差 1ms。身份和截止使用入口值，result.json status=finished、errors=[] 原样事实见原始文件。',
    '入口 delivery_snapshots.source_snapshot 均为 null，archive_tree_sha256 不作为源码 ID。本收集使用运行时包含全部 10 个受评文件的 review_snapshot，并核对对应归档；原窄 source_snapshot/test_snapshot 保留在阶段 parameters。T8/T9 同一范围文件逐字节一致。',
    '若 metadata.completed_at 或 result_observed_at 与实际工具事件不同，采用成对工具事件和原始 get 响应；部分手写 metadata 将预计/实际终态时点写成观测时点。未使用任务 simulation 计划成功证明完成。',
    '若本地工具包含多个命令，时间为该实际工具动作边界，无法提供独立子命令精确启动；T9 同一工具的 build/UT#2 共享范围，UT#2 started_at=null。',
    'AB/CD sleep 精确起止没有单独埋点，started_at/finished_at=null；已完成 chained sleep 以请求秒数作下界，成对工具范围作上界，不能当作精确 sleep 时长。',
    'Completion 门禁是否启用及全程门禁日志覆盖无明确归档证据；events=[] 与 coverage=unknown 不表示拦截次数为 0。',
    '独立验收首轮下载依赖超时且探针未执行，保留失败日志；重试仅在 verification 复制精确依赖版本缓存。独立验收不创建平台任务，不计入运行 stage_attempts 或模型用量。',
    'T1 是资料消息但实际提前修改 color.go/color_test.go 并执行完整 CI；这些未要求的运行事实保留，归属 message_order=1、delivery_id=null，不挪作 T9 流程。T5 的实际本地 sanity 测试同样保留。'
])
attempts.sort(key=lambda a:a['submitted_at'] or I['run']['started_at'])
obj=dict(schema_version=4,run=I['run'],messages=messages,deliveries=deliveries,stage_attempts=attempts,ab_cd_wait_traces=traces,completion_interceptions=dict(coverage='unknown',events=[],reason='未找到可以证明 Completion 门禁启用及其全程日志覆盖的原始证据；不能把未发现拦截视为 0。',evidence=[ev('evidences/trae/session-index.json','$.coverage','会话归档完整不等于 Completion 门禁日志覆盖完整。')]),requirement_checks=checks,model_usage=usage,summary=dict(wall_time_seconds=secs(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=secs(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=secs(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=secs(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=wait_seconds,total_tokens=sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage) if usage else None,token_usage_complete=usage_complete),limitations=lim)
output=pathlib.Path(I['output_file']);output.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(output),'messages':len(messages),'deliveries':len(deliveries),'attempts':len(attempts),'checks':[(c['requirement_id'],c['status']) for c in checks],'waits':[(t['stage'],t['coverage'],len(t['waits'])) for t in traces],'usage_calls':len(usage),'token_usage_complete':usage_complete},ensure_ascii=False,indent=2))
