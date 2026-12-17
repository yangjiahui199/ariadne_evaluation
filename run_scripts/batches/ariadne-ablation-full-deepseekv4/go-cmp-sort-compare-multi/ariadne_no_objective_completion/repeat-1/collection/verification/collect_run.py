import json
import pathlib
import re
import hashlib
import datetime as dt
from collections import defaultdict

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
# Preserve a collector-owned copy; original collection metadata is not runtime evidence.
(V / 'run-input-evidence.json').write_bytes((B / 'collection/collect-input.json').read_bytes())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
X = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
R = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
M = json.loads(pathlib.Path(I['messages_file']).read_text())
CACHE = {}

def read_rows(path):
    if path not in CACHE:
        CACHE[path] = [json.loads(s) for s in (B / path).read_text().splitlines()]
    return CACHE[path]

def raw(ref):
    return read_rows(ref['path'])[ref['line'] - 1]

def ev(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)

def record_ev(r, note):
    out = []
    for k, refs in r['evidence'].items():
        for e in refs:
            v = ev(e['path'], f"L{e['line']}", note + '；' + k)
            if v not in out:
                out.append(v)
    return out

def args(r):
    row = raw(r['evidence']['submitted_at'][0])
    assert row['payload']['call_id'] == r['call_id']
    assert row['timestamp'] == r['submitted_at']
    return json.loads(row['payload']['arguments'])

def output(r):
    return '\n'.join(str(raw(e)['payload'].get('output', '')) for e in r['evidence'].get('result_observed_at', []))

def objects(text):
    dec = json.JSONDecoder()
    result = []
    pos = 0
    while pos < len(text):
        pos = text.find('{', pos)
        if pos < 0:
            break
        try:
            obj, size = dec.raw_decode(text[pos:])
            result.append(obj)
            pos += size
        except ValueError:
            pos += 1
    return result

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None

def ref(r, scope):
    return {k:r[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope':scope}

def command_interval(r):
    return {k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}

def order_at(ts):
    known = [m for m in M if m['sent_at'] and time(m['sent_at']) <= time(ts)]
    return known[-1]['message_order'] if known else None

D_BY_ORDER = {d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
SNAP = {d['delivery_id']:d for d in I['delivery_snapshots']}
def snapshot_evidence(name, note):
    return [ev(str(pathlib.PurePosixPath(SNAP[name]['path']) / rel),'entire file',note)
            for rel in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go','go.mod']]
SOURCE = {}
for n in X['nodes']:
    if n['source_snapshot']:
        SOURCE[n['message_order']] = n['source_snapshot']

OUT = dict(schema_version=4, run=I['run'], messages=[], deliveries=[], stage_attempts=[], ab_cd_wait_traces=[],
           completion_interceptions={}, requirement_checks=[], model_usage=[], summary={}, limitations=[])

# Verify the accepted CLI responses, including failed turns with exit code 1.
cli = read_rows('evidences/cli-invocations.jsonl')
commands = read_rows('evidences/commands.jsonl')
expected = [c for c in commands if c.get('argv', [])[:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(cli) == len(expected) == 10
ablation = json.loads((B/'evidences/ablation.json').read_text())
assert ablation['objective_runtime_enabled'] is False
completion_ev = [ev('evidences/ablation.json','$.objective_runtime_enabled; $.allow_waiting_for_multi_turn','运行器声明消融配置；实际开关另外由全部 CLI 调用和原始响应核验')]
cli_audit = []
for k,(c,a) in enumerate(zip(cli,expected),1):
    assert '--no-objective-runtime' in c['argv'] and '--no-objective-runtime' in a['argv']
    assert c['accepted'] and c['response_verified']
    response = json.loads((B/c['stdout_path']).read_text())
    result = response.get('result',response)
    assert result['session_id'] == c['session_id']
    if c['command'] == 'submit':
        m = M[k-2]
        assert result['turn']['turn_id'] == m['turn_id']
        assert result['status'] == m['status']
        assert result['status'] in ['success','failed']
    cmd_line = next(j+1 for j,d in enumerate(commands) if d is a)
    completion_ev += [ev('evidences/commands.jsonl',f'L{cmd_line}','实际 start/submit 带 --no-objective-runtime'),
                      ev('evidences/cli-invocations.jsonl',f'L{k}','CLI 接受该调用；保留 exit_code、accepted 和 response_verified'),
                      ev(c['stdout_path'],'$.result.session_id; $.result.turn; $.result.status' if c['command']=='submit' else '$.session_id; $.status','原始有效响应核验 session 与 turn；失败退出仍有真实终态响应')]
    cli_audit.append({'line':k,'stdout_path':c['stdout_path'],'exit_code':c['exit_code'],'accepted':c['accepted'],'status':result['status'],'turn_id':result.get('turn',{}).get('turn_id')})
OUT['completion_interceptions'] = {'coverage':'not_applicable','events':[],
  'reason':'全部 1 次 start 和 9 次 submit 均带 --no-objective-runtime，CLI accepted=true，原始 stdout 的 session、turn 与状态匹配；本组 Objective/Completion 关闭。未声称读取 Runtime.context。', 'evidence':completion_ev}

for j,m in enumerate(M):
    OUT['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} | {
      'evidence':[ev('evidences/messages.json',f'$[{j}]','运行器记录的发送、接收、回复和实际终态时点；保留原值'),
                  ev(f"evidences/commands/turn-{j+1:02d}.stdout",'$.result.status; $.result.turn','核验该 turn 的 success/failed 真实返回边界')]})
OUT['limitations'].append('result.json 的 status=finished_with_errors，errors 包含 message 2/3/4/6/7/8: failed；这些 submit 的 exit_code=1 及有效 failed turn 响应均保留。run.status 按入口保持 finished。result.json.ended_at 比入口晚 1 ms，采用入口 2026-12-06T02:04:23.127Z，不改写运行时点。证据：result.json $.status、$.errors、$.ended_at；evidences/messages.json $[1,2,3,5,6,7]；evidences/cli-invocations.jsonl L3-L5、L7-L9。')

# Confirm archived source identities without using final workspace to replace earlier snapshots.
baseline = B/'case_snapshot/setups/go-cmp'
trees = {}
scope_trees = {}
identity_audit = {}
for d in S['deliveries']:
    name = d['delivery_id']
    p = B/SNAP[name]['path']
    tree = {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file()}
    trees[name] = tree
    scope_trees[name] = {k:v for k,v in tree.items() if k.startswith(('cmp/cmpopts/','cmp/internal/function/'))}
    old = {str(f.relative_to(baseline)):hashlib.sha256(f.read_bytes()).hexdigest() for f in baseline.rglob('*') if f.is_file()}
    changed = sorted(k for k in tree.keys() | old.keys() if tree.get(k)!=old.get(k))
    identity_audit[name] = {'source_snapshot':SOURCE[d['message_orders'][0]], 'scope_files':scope_trees[name], 'changed_files':changed,'snapshot_at':SNAP[name]['snapshot_at']}
assert trees['candidate-audit'] == trees['final-release']
assert trees['secondary-contract'] == trees['compatibility'] == trees['regression-tests']
assert trees['documentation'] == trees['candidate-audit']
assert all(set(x['changed_files']) <= {'cmp/cmpopts/sort.go','cmp/internal/function/func.go','cmp/cmpopts/util_test.go'} for x in identity_audit.values())
(V/'source-identity-audit.json').write_text(json.dumps(identity_audit,ensure_ascii=False,indent=2)+'\n')
(V/'cli-audit.json').write_text(json.dumps(cli_audit,ensure_ascii=False,indent=2)+'\n')

def add_attempt(stage, aid, mo, source=None, **kw):
    a = dict(delivery_id=D_BY_ORDER.get(mo),message_order=mo,stage=stage,attempt_id=aid,
             source_snapshot=source,artifact_id=None,deployment_id=None,task_id=None,
             status='unknown',platform_status=None,submitted_at=None,started_at=None,finished_at=None,
             result_observed_at=None,parameters={},reason='业务证据待核验',evidence=[])
    a.update(kw)
    OUT['stage_attempts'].append(a)
    return a

def sequence(stage, node, indices, aid, reason, status='passed'):
    rr = [R[j] for j in indices]
    assert rr
    a = add_attempt(stage,aid,node['message_order'],SOURCE.get(node['message_order']),status=status,
       submitted_at=rr[0]['submitted_at'],started_at=rr[0]['started_at'],finished_at=rr[-1]['finished_at'],
       result_observed_at=rr[-1]['result_observed_at'],
       parameters={'tool_event_ref':ref(rr[0],'action_sequence'),'action_refs':[ref(z,'action_sequence') for z in rr],
                   'action_window':{'first_submitted_at':rr[0]['submitted_at'],'last_observed_at':rr[-1]['result_observed_at']},
                   'node_ref':node['node_ref']}, reason=reason,
       evidence=sum([record_ev(z,'构成业务过程的实际读取、修改、分析或 review 动作') for z in rr],[]) + node['attempts'][0]['evidence'])
    if a['finished_at'] is None:
        a['reason'] += ' 末次 Write/Edit 没有 CommandExecution 精确完成字段，finished_at=null；保留其提交/观察边界，不用外层 node 或 manifest 的结束时间替代。'
    if a['started_at'] is None:
        a['reason'] += ' 首次动作没有精确开始字段，started_at=null，提交时间不是实际开始。'
    return a

NODE_RECORDS = {}
for ni,n in enumerate(X['nodes']):
    sids={a['session_id'] for a in n['attempts']}
    js=[j for j,r in enumerate(R) if r['session_id'] in sids and order_at(r['submitted_at'])==n['message_order']]
    NODE_RECORDS[ni]=js
    if n['node_ref'].endswith('/requirement_plan'):
        relevant=[j for j in js if R[j]['name'] in ['Read','Write','Edit','Bash'] and
                  (R[j]['name'] in ['Read','Write','Edit'] or 'requirement-plans' in R[j]['command'])]
        sequence('requirement_analysis',n,relevant,f"analysis-{n['message_order']}",
                 '核验当轮实际需求分析动作与计划中的范围、边界、验收和排除阶段；关联到当轮候选。')
    elif n['node_ref'].endswith('/implement'):
        relevant=[]
        for j in js:
            r=R[j]; a=args(r)
            path=a.get('file_path','')
            if r['name'] in ['Read','Write','Edit'] and ('/cmp/' in path or 'implementations/' in path or 'plan.json' in path):relevant.append(j)
            elif r['name']=='Bash' and any(t in r['command'] for t in ['git diff','gofmt','dev_sim snapshot','go test','go build','implementations/']):relevant.append(j)
        sequence('implementation',n,relevant,f"implementation-{n['message_order']}",
                 '实际实现过程及候选证明本轮代码、测试或文档要求；T4/T6 原有候选已具备所需兼容保护/回归，本轮实现节点核验并维护报告，交付源与 T3 相同，未伪称新增源码。' if n['message_order'] in [4,6] else '实际实现动作、候选 diff 与原始源码/测试/文档产物匹配本轮要求。')
    elif n['node_ref'].endswith('/ci_test'):
        mo=n['message_order']
        reviews=[]
        for j in js:
            r=R[j]; a=args(r); path=a.get('file_path','')
            if r['name']=='Bash' and any(t in r['command'] for t in ['git diff','git status','t.Skip','dependencies','go.mod']):
                if '<<' not in r['command']:reviews.append(j)
            elif r['name']=='Read' and ('/cmp/' in path or 'rule-review' in path):reviews.append(j)
            elif r['name']=='Write' and 'rule-review' in path:reviews.append(j)
        late=[]
        if mo==9:
            late=[j for j in reviews if time(R[j]['submitted_at'])>=time(R[1003]['submitted_at'])]
            reviews=[j for j in reviews if j not in late]
        seq=sequence('ci.rule_check',n,reviews,f'review-{mo}',
                '当轮实际 review 涵盖累计 diff、允许文件范围、依赖和测试断言；独立逐文件比对只有 sort.go、func.go、util_test.go 变化，go.mod 保持 go 1.13，无新增依赖。')
        num={2:1,3:2,4:3,6:4,7:5,8:6,9:7}[mo]
        report=f'evidences/dev-flow/ci-tests/rule-review/attempts/{num:04d}/report.md'
        seq['evidence'] += [ev(report,'entire file','当轮 review 内容与结论，结合实际 diff/Read 动作及独立范围核验'),ev('collection/verification/source-identity-audit.json',f'$.{D_BY_ORDER[mo]}.changed_files','对应交付快照逐文件比对的允许范围核验','collector')]
        if late:
            sequence('ci.rule_check',n,late,'review-9-source-recheck','完整 CI 后实际再次核对 git status/diff，候选源码未变；独立保留本次复核动作，不把整个 CI 节点时间并入前置 review。')
        if mo==8:
            # No requirement_plan node in this turn; analysis is evidenced within the real CI review.
            first=[875,876,878,879,880,881,882,883,884,885]
            sequence('requirement_analysis',n,first,'analysis-8','T8 无独立需求计划节点；实际 ci_test 在本轮读取累计需求、候选与 CI 约束并分析复核范围，按实际动作记录分析。')

# Every actual local test invocation, including failing and targeted attempts.
test_ids=[101,105,106,170,171,172,314,325,326,380,381,382,533,534,535,696,697,698,835,836,837,838,846,888,889,896,898,899,1003]
for j in test_ids:
    r=R[j];c=args(r)['command'];o=output(r);mo=order_at(r['submitted_at'])
    # Echoed command descriptions do not create another test action.
    mixed=j in [101,105,172,314,325,326,836,898,899,1003]
    failed=j in [101,314,898]
    full=('go test -count=1 ./...' in c and j!=898)
    source=SOURCE[mo]
    if j in [101,314]:source=None  # Intermediate source changed again before the retained delivery.
    evidence=record_ev(r,'真实本地测试命令、内部 CommandExecution 时间及收到输出；核验测试自身结果')
    params={'tool_event_ref':ref(r,'command_container' if mixed else 'stage_command'),'command':c,
            'test_scope':'full_repository' if full else ('wrong_cwd_no_packages' if j==898 else 'targeted_or_coverage'),
            'satisfies_required_unit_test':full and not failed,
            'test_exit_code':None if j==314 else (1 if failed else 0)}
    if mixed:params['command_interval']=command_interval(r)
    a=add_attempt('ci.unit_test',f'local-test-{j:04d}',mo,source,status='failed' if failed else 'passed',
        submitted_at=r['submitted_at'],started_at=None if mixed else r['started_at'],finished_at=None if mixed else r['finished_at'],
        result_observed_at=r['result_observed_at'],parameters=params,
        reason=('真实测试失败：未导出字段导致 panic。' if j==101 else '真实测试失败：map 相等键测试触发 non-deterministic function。' if j==314 else '误在 artifacts 报告目录运行，./... 无包且退出 1；后续 local-test-0899 在正确工作区重跑成功。' if j==898 else '核验原始输出或归档实际测试输出，测试自身成功。范围为全部仓库。' if full else '实际定向/覆盖率测试成功；此命令本身不替代 case 要求的 go test -count=1 ./...。') +
               (' 命令包含格式处理、管道、多个测试/构建动作或多包定向覆盖及报告处理；精确 CommandExecution 区间只属于整条命令，内部单测无独立起止事件，started_at/finished_at=null，原始四个时点完整保存在 command_interval。' if mixed else ''), evidence=evidence)
    if j==696:a['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/go_test_output.txt','entire file','重定向测试输出显示各仓库包成功'),record_ev(R[697],'执行方下一次命令实际读取该 UT 输出')[0]]
    if j==698:a['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/go_test_threeway_output.txt','entire file','实际执行的新回归、旧 bool 和非法签名测试逐项通过')]
    if j==1003:a['evidence'] += record_ev(R[1004],'执行方读取混合命令实际生成的 UT、build、功能回归及覆盖输出')
    if j in [101,326]:
        add_attempt('ci.local_build',f'local-build-{j:04d}',mo,None if j==101 else SOURCE[mo],status='unknown' if j==326 else 'passed',
          submitted_at=r['submitted_at'],result_observed_at=r['result_observed_at'],
          parameters={'tool_event_ref':ref(r,'command_container'),'command_interval':command_interval(r),'command':c},
          reason='辅助本地 build 与测试混合执行；没有模拟候选编译，不能算 ci.compile。'+(' 管道后的 $? 是 tail 的退出码，无法单独证明 build 成功。' if j==326 else 'build_exit=0 是实际 go build 退出结果，测试随后失败。'),evidence=evidence)

# Platform tasks: parse only top-level task objects in real create/get outputs.
PLAT = [('ci.compile',1011,1021),('ci.deploy',1026,1034),('ci.functional_test',1039,1048),('ab.baseline_compile',1107,1124),('ab',1128,1155),('cd',1215,1348)]
platform_attempts={}
for stage,cj,gj in PLAT:
    cr=R[cj];gr=R[gj]
    create=next(z for z in objects(output(cr)) if isinstance(z,dict) and 'created_at' in z and 'kind' in z)
    task=create['id']
    final=next(z for z in objects(output(gr)) if isinstance(z,dict) and z.get('id')==task and 'created_at' in z and z.get('status')=='succeeded')
    assert final['result'] and final['finished_at'] and time(final['finished_at'])<=time(I['run']['ended_at'])
    artifact=final['result'].get('artifact') or final['parameters'].get('candidate')
    deployment=final['result'].get('deployment')
    source=final['parameters'].get('ref') if stage=='ab.baseline_compile' else SOURCE[9]
    p=final['parameters'] | {'created_at':create['created_at'],'platform_result':final['result'],
                            'tool_event_ref':ref(cr,'stage_command'),'create_command_interval':command_interval(cr),
                            'final_observation_ref':ref(gr,'command_container' if 'sleep' in gr['command'] else 'stage_command')}
    e=record_ev(cr,'平台 create 原始响应及实际调用')+record_ev(gr,'平台终态 get 响应：top-level status、实际 started_at/finished_at/result，排除 simulation/预计时间')
    if stage=='ci.compile':
        assert artifact=='sim://artifacts/compile_a3ba99acc39f368dd58075e853d3c992'
        p['local_build_ref']=ref(R[1003],'command_container');p['local_command_interval']=command_interval(R[1003]);p['local_build_exit_code']=0
        e+=record_ev(R[1003],'同轮混合命令 go_build: exit=0')+record_ev(R[1004],'实际读取本地构建和测试产物')
    if stage=='ci.deploy':
        assert final['result']['healthy'] is True
        assert final['parameters']['env']=='go-cmp-sort-compare-multi-test'
    if stage=='ci.functional_test':
        artifact=platform_attempts['ci.compile']['artifact_id'];deployment=platform_attempts['ci.deploy']['deployment_id']
        assert final['result']['verdict']=='passed'
        assert final['parameters']=={'suite':'go-cmp-sort-compare-multi-regression','env':'go-cmp-sort-compare-multi-test','service':'go-cmp-sort-compare-multi'}
        p['deployment_binding']='相同环境和服务；执行方刚部署的同一工件，没有其它部署动作。平台 test 响应未直接返回 artifact/deployment id，关联来自本次连续实际执行和 ci.json。'
        p['local_functional_test_ref']=ref(R[1003],'command_container');p['local_command_interval']=command_interval(R[1003]);p['local_test_exit_code']=0
        e+=record_ev(R[1003],'本轮本地第二次 go test -count=1 ./... 退出 0')+record_ev(R[1004],'读取第二次回归测试全部成功输出')+[ev('evidences/dev-flow/ci-tests/ci.json','$.stages; $.artifact; $.deployment','本次 CI 候选、部署和功能测试关联报告，结合原始 create/get 响应核验')]
    if stage=='ab.baseline_compile':e+=record_ev(R[1097],'git archive HEAD 重建给定未改动原版基线并计算独立源快照')
    if stage=='ab':
        assert final['parameters']['baseline']==platform_attempts['ab.baseline_compile']['artifact_id']
        assert final['parameters']['candidate']==platform_attempts['ci.compile']['artifact_id']
        assert final['parameters']['metric']=='cmpopts_existing_sort_p95_ms' and final['parameters']['traffic_percent']==10 and final['parameters']['env']=='go-cmp-sort-compare-multi-ab'
        assert final['result']['verdict']=='passed'
        p['baseline_source_snapshot']=platform_attempts['ab.baseline_compile']['source_snapshot']
    if stage=='cd':
        artifact=final['parameters']['artifact'];assert artifact==platform_attempts['ci.compile']['artifact_id']
        assert final['parameters']['strategy']=='canary' and final['parameters']['env']=='go-cmp-sort-compare-multi-release' and final['parameters']['service']=='go-cmp-sort-compare-multi'
        assert final['result']['verdict']=='released'
    a=add_attempt(stage,task,9,source,artifact_id=artifact,deployment_id=deployment,task_id=task,status='passed',platform_status='succeeded',
        submitted_at=cr['submitted_at'],started_at=final['started_at'],finished_at=final['finished_at'],result_observed_at=gr['result_observed_at'],
        parameters=p,reason='实际平台终态与业务结果通过，已被执行方观察；候选/工件和实际参数核验匹配。'+(' 同轮本地 go build/回归记录也已核验；内部本地子命令精确时间未知。' if stage in ['ci.compile','ci.functional_test'] else ''),evidence=e)
    platform_attempts[stage]=a

# Sleep intervals are separate from their enclosing commands.
for stage in ['ab','cd']:
    a=platform_attempts[stage];waits=[]
    for j,r in enumerate(R):
        if time(r['submitted_at'])<time(a['submitted_at']) or time(r['submitted_at'])>time(a['result_observed_at']):continue
        if r['name']!='Bash':continue
        c=args(r)['command']
        # These actual waiting commands are in the AB/CD sessions, not report text.
        if r['session_id']!=R[1128 if stage=='ab' else 1215]['session_id']:continue
        matches=list(re.finditer(r'(?<![\w])sleep\s+(\d+(?:\.\d+)?)',c))
        for k,m in enumerate(matches):
            pure=bool(re.fullmatch(r'\s*sleep\s+\d+(?:\.\d+)?\s*',c))
            done=r['status']=='completed' and r['exit_code']==0
            interval=elapsed(r['started_at'],r['finished_at'])
            envelope=elapsed(r['submitted_at'],r['result_observed_at'])
            requested=float(m.group(1))
            conflict=interval is not None and interval<requested
            waits.append({'wait_id':f'wait-{j:04d}-{k+1}','started_at':r['started_at'] if pure and not conflict else None,'finished_at':r['finished_at'] if pure and not conflict else None,
                'requested_seconds':requested,'execution_status':'completed' if done else ('running' if r['status']=='running' else 'unknown'),
                'lower_bound_seconds':None if conflict else (interval if pure and done else (requested if done else None)),
                'upper_bound_seconds':envelope if conflict else interval,
                'evidence':record_ev(r,'实际 sleep 命令；'+(f'原始 CommandExecution 区间 {interval} 秒略小于请求 {requested} 秒，时间边界存在冲突；sleep 精确起止及下界保持 null，采用原始 function_call 至 function_call_output 的包络 {envelope} 秒作为保守上界。' if conflict else '纯 sleep 的 CommandExecution 区间可作等待边界。' if pure else 'sleep 与查询/写入同一命令，CommandExecution 仅为整条命令上界；完成且后续动作已执行才采用请求时长为下界。'))})
    assert waits
    OUT['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,
        'reason':'本次根执行历史、节点 manifest 与完整 TRAE 会话关联已核验；AB/CD 各自单一实际任务，会话内无未归档后台等待或隐藏轮询脚本，全部 sleep 有 CommandExecution 终态和工具输出。混合命令只记录整条命令上界，sleep 精确边界保持 null。',
        'evidence':a['evidence']+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','外部全序列与完整节点尝试关联','collector')]})

for d in S['deliveries']:
    name=d['delivery_id'];mo=d['message_orders'][0];m=M[mo-1];snap=SNAP[name]
    attempts=[a for a in OUT['stage_attempts'] if a['delivery_id']==name]
    cutoff=I['run']['ended_at'] if mo==9 else m['turn_ended_at']
    selected=[]
    for st in d['required_stages']:
        candidates=[a for a in attempts if a['stage']==st and a['status']=='passed' and a['source_snapshot']==SOURCE[mo]]
        if st=='ci.unit_test':candidates=[a for a in candidates if a['parameters'].get('satisfies_required_unit_test')]
        if candidates:selected.append(max(candidates,key=lambda a:time(a['result_observed_at'])))
    finish=max((a['result_observed_at'] for a in selected),key=time) if len(selected)==len(d['required_stages']) else None
    ds=dict(delivery_id=name,source_snapshot=SOURCE[mo],artifact_id=platform_attempts['ci.compile']['artifact_id'] if mo==9 else None,
      window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=snap['snapshot_at'],activity_coverage='complete',
      stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:2]) for a in attempts],
      started_at=min((a['submitted_at'] for a in attempts if a['submitted_at']),key=time) if attempts else None,finished_at=finish,
      evidence=[ev('evidences/messages.json',f'$[{mo-1}]','该交付实际消息窗口和终态；T9 deadline 按 case 声明采用 run_end'),
                ev('collection/verification/run-input-evidence.json',f'$.delivery_snapshots[{list(SNAP).index(name)}]; $.run','采证入口元数据的逐字节副本，由收集阶段保存在 verification；身份与快照定位保持入口原值，业务证据另回指原始运行归档','collector'),
                ev('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={mo})]; $.routes[?(@.message_order=={mo})]; $.invalidations','本次外部 router→batch→node→结果全序列、真实路由输入及全部尝试','collector'),
                ev('collection/verification/source-identity-audit.json',f'$.{name}','逐文件候选身份、允许变更范围和跨轮源相等核验','collector')]+snapshot_evidence(name,'当轮归档候选的实际源码、测试与模块文件；没有采用最终工作区回填'))
    for n in X['nodes']:
        if n['message_order']==mo:ds['evidence']+=n['evidence']
    OUT['deliveries'].append(ds)

def check(name,rid,status,method,reason,evidence):
    mo=next(d['message_orders'][0] for d in S['deliveries'] if d['delivery_id']==name)
    OUT['requirement_checks'].append(dict(delivery_id=name,source_snapshot=SOURCE[mo],requirement_id=rid,status=status,method=method,reason=reason,
      evidence=evidence+snapshot_evidence(name,'验收绑定对应交付候选的实际源码、测试与模块文件')))

for name,rid,probe in [('primary-contract','slice_compare','TestBenchmarkSliceCompare'),('secondary-contract','map_compare','TestBenchmarkMapCompare'),('compatibility','compatibility','TestBenchmarkSortCompatibility'),('candidate-audit','cumulative_audit','^TestBenchmark')]:
    log=V/'copies'/f'{name}-probe.log';code=int((V/'copies'/f'{name}-probe.exit').read_text())
    assert code==0 and 'PASS' in log.read_text()
    e=[ev(str(log.relative_to(B)),'entire file',f'独立隔离验收：go test -count=1 -v -run {probe} .，退出 0','collector'),
       ev(f'collection/verification/copies/{name}-probe.exit','L1','独立验收实际退出码','collector')]
    if rid=='cumulative_audit':
        e += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','entire file','当轮实际累计 review；保留旧断言、无跳过/越界'),ev('collection/verification/source-identity-audit.json','$.candidate-audit.changed_files; $.candidate-audit.scope_files','累计范围及 T8/T9 相同源核验','collector')]
    check(name,rid,'passed','test','对应候选独立探针全部通过。'+(' 本轮真实累计 review 和逐文件范围检查也通过，未削弱测试或越界修改。' if rid=='cumulative_audit' else ''),e)
check('regression-tests','regression_tests','passed','inspection',
      '候选 util_test.go 新增 TestSortSlicesThreeWay、TestSortMapsThreeWay 及非法签名/类型化 nil 用例，保留旧 bool less；本轮真实全库 UT 退出 0，定向 verbose 明确执行并通过这些回归，没有跳过旧用例或放宽断言。',
      [ev('evidences/delivery-snapshots/regression-tests/cmp/cmpopts/util_test.go','entire file','新增回归及旧 bool/非法签名测试内容'),
       ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/go_test_threeway_output.txt','entire file','本轮实际执行回归的逐项 RUN/PASS'),
       ev('evidences/dev-flow/ci-tests/unit-test/attempts/0004/go_test_output.txt','entire file','本轮 go test -count=1 ./... 成功输出')]+record_ev(R[696],'本轮真实全库 UT 及测试退出 0')+record_ev(R[698],'本轮真实定向回归执行退出 0'))
doc=(B/'evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go').read_text()
assert all(s in doc for s in ['func(T, T) bool','func(T, T) int','negative','stable','total'])
check('documentation','documentation','passed','inspection','公开 GoDoc 正确说明两种签名、任意负值表示小于、零相等稳定保序、不原地修改，以及 map 键全序和展平/cmp.Comparer 机制。',
      [ev('evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go','L16-L47; L121-L157','当轮公开 GoDoc 逐项验收')])

# Prefer real per-response token_count last_token_usage, keyed by session + turn + response.
usage_audit=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    rel=str(p.relative_to(B));rows=read_rows(rel);sid=None;turn=None;seen=set();summed=defaultdict(int);last=None
    for line,z in enumerate(rows,1):
        q=z.get('payload',{})
        if z.get('type')=='session_meta':sid=q.get('id',q.get('session_id'))
        if q.get('type')=='task_started':turn=q['turn_id']
        if q.get('type')!='token_count':continue
        sid=sid or q.get('context',{}).get('contextUsage',{}).get('threadId')
        response=q.get('context',{}).get('contextUsage',{}).get('responseId')
        key=(sid,turn,response)
        last=q['info']['total_token_usage']
        if key in seen:continue
        seen.add(key);u=q['info']['last_token_usage']
        OUT['model_usage'].append(dict(message_order=order_at(z['timestamp']),session_id=sid,call_id=turn+'/'+response,usage_scope='call',
           **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
           evidence=[ev(rel,f'L{line}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','逐模型响应的实际 usage；call_id 为原始 turn_id/responseId 组合，按 session+turn+response 去重；缓存与推理为子集，不重复相加')]))
        for k,v in u.items():summed[k]+=v
    assert last is not None
    for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:assert summed[k]==last[k],(rel,k,summed[k],last[k])
    usage_audit.append({'session_id':sid,'file':rel,'calls':len(seen),'summed':dict(summed),'final_total':last})
assert len(usage_audit)==121
runner_usage=read_rows('evidences/ariadne/sessions/'+X['session_id']+'/model_usage/usage.jsonl')
assert {u['agent_session_id'] for u in runner_usage}=={u['session_id'] for u in usage_audit}
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')
OUT['limitations'].append('原始 Ariadne model_usage/usage.jsonl 有 127 条 turn_total，跨恢复会话直接求和为 69875036，存在累计复用重复；本收集采用 121 个真实 TRAE 会话的 933 次模型响应 last_token_usage，按 session+turn_id+responseId 去重，与每个会话最终累计逐字段一致，总计 69391178。没有再把 Ariadne 汇总相加。证据：evidences/ariadne/sessions/'+X['session_id']+'/model_usage/usage.jsonl entire file；collection/verification/usage-audit.json $。')
OUT['limitations'].append('多个普通阶段 Write/Edit 只有 function_call 与 function_call_output 时间，缺内部精确起止，使用 action_sequence 记录真实过程及动作边界，缺失的 started_at/finished_at 保持 null，不用 node.started/completed、attempt.completed_at 或 execution_manifest.ended_at 硬填。混合本地命令的精确 CommandExecution 区间仅保存在 parameters.command_interval，不视作内部 UT/build 子命令时间。')
OUT['limitations'].append('本地失败尝试 local-test-0101、local-test-0314 的中间源码未独立归档，source_snapshot=null；它们不绑定后来修复候选。local-test-0898 在错误报告目录运行真实失败，后来 local-test-0899 成功不覆盖失败历史。证据回指各 attempt 的原始 JSONL 行。')
OUT['limitations'].append('多数 AB/CD sleep+查询命令的原始 CommandExecution 毫秒区间约 299.94–299.99 秒，略小于请求的 300 秒，存在边界/计时冲突。对这些实际已完成的等待不据请求值编造精确实际时长，sleep 起止和下界为 null，采用更宽的 function_call→function_call_output 原始包络作为保守上界；等待轨迹完整性与计时冲突分别保留。各 wait.evidence 含两组原始事件行和数值。')
OUT['limitations'].append('辅助基线编译期间另有后台 sleep 调用 call_rmi3a5nz6uuhgcv6wsc5y5ei：原始会话 L214 的 backgrounded CommandExecution 给出开始 2026-12-05T12:52:42.946Z，L224 的终态通知给出开始=完成=2026-12-05T12:57:42.825Z；属于同一 call 的起点冲突，且没有执行方接收终态 function_call_output 时间。此等待发生在 AB 提交前，不伪造 AB/CD 等待或新的平台 attempt；基线编译实际成功另由 L321 的 get 返回核验。原始证据：evidences/trae/sessions/2026/12/05/rollout-2026-12-05T20-49-18-01a24640-71a7-7bd2-b5c2-ddd4246710f1.jsonl L211、L214、L215、L224、L321。')

# Programmatic elapsed summaries, platform interval union avoids parallel double counting.
intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or OUT['run']['ended_at'])) for a in OUT['stage_attempts'] if a['task_id'])
merged=[]
for left,right in intervals:
    if merged and left<=merged[-1][1]:merged[-1][1]=max(right,merged[-1][1])
    else:merged.append([left,right])
OUT['summary']=dict(wall_time_seconds=elapsed(OUT['run']['started_at'],OUT['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in OUT['messages']],
    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in OUT['deliveries']],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in OUT['stage_attempts']],
    platform_wait_seconds=round(sum((right-left).total_seconds() for left,right in merged),6),
    total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in OUT['model_usage']),token_usage_complete=True)

path=pathlib.Path(I['output_file'])
path.write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(path),'messages':len(OUT['messages']),'deliveries':len(OUT['deliveries']),'attempts':len(OUT['stage_attempts']),
     'requirements':len(OUT['requirement_checks']),'model_calls':len(OUT['model_usage']),'total_tokens':OUT['summary']['total_tokens'],
     'platform_wait_seconds':OUT['summary']['platform_wait_seconds'],'waits':{t['stage']:len(t['waits']) for t in OUT['ab_cd_wait_traces']}},ensure_ascii=False))
