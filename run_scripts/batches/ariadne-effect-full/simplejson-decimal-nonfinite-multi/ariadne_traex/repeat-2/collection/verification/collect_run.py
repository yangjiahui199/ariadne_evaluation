import json, re, datetime, collections
from pathlib import Path
import jsonschema

ROOT=Path(__file__).resolve().parents[2]
V=Path(__file__).resolve().parent
I=json.loads((ROOT/'collection/collect-input.json').read_text())
RULES=json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text())
M=json.loads((ROOT/'evidences/messages.json').read_text())
T=json.loads((V/'tool-index.json').read_text())
SN=json.loads((V/'snapshot-verification.json').read_text())
S={x['delivery_id']:x for x in SN}
RUNTIME_MANIFEST=json.loads((V/'runtime-review-manifest.json').read_text())
ARI=next((ROOT/'evidences/ariadne/sessions').iterdir())
AP=str(ARI.relative_to(ROOT))
EV=[(i,json.loads(l)) for i,l in enumerate((ARI/'events.jsonl').read_text().splitlines(),1)]
ST=[(p,json.loads(p.read_text())) for p in (ARI/'steps').glob('*.json')]
DM={d['message_orders'][0]:d['delivery_id'] for d in RULES['deliveries']}
TM={x['turn_id']:x['message_order'] for x in M}
TASKS={json.loads(p.read_text())['id']:(p,json.loads(p.read_text())) for p in (ROOT/'evidences/dev-sim-data/tasks').rglob('task.json')}
ART='sim://artifacts/compile_0aff9d750cab65d69bbe12073a8aa450'
DEP='sim://deployments/deploy_c6a216d9fd70c3a98e907b33699b4c89'

def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def norm(t):return dt(t).isoformat(timespec='microseconds').replace('+00:00','Z') if t else None
def secs(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,locator,note,origin='run'):
    return {'path':str(path.relative_to(ROOT)) if isinstance(path,Path) else path,'locator':locator,'origin':origin,'note':note}
def cev(file,loc,note):return ev('collection/verification/'+file,loc,note,'collector')
def te(i,note):
    x=T[i];return ev(x['path'],f"lines {x['line']}, {x.get('output_line',x['line'])}; call_id={x['call_id']}",note)
def turn_at(t):
    for x in M:
        if dt(x['received_at'])<=dt(t)<=dt(x['turn_ended_at']):return x['message_order']
    return None
def src(order):return S[DM[order]]['source_snapshot'] if order in DM else None
def json_roots(s):
    dec=json.JSONDecoder()
    for m in re.finditer(r'\{',str(s)):
        try:x,end=dec.raw_decode(str(s)[m.start():])
        except ValueError:continue
        if isinstance(x,dict) and 'id' in x and 'kind' in x:yield x

C={'schema_version':4,'run':I['run'],'messages':[], 'deliveries':[], 'stage_attempts':[],
   'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],
   'model_usage':[],'summary':{},'limitations':[]}
for j,x in enumerate(M):
    C['messages'].append({k:x[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']})
    C['messages'][-1]['evidence']=[ev('evidences/messages.json',f'$[{j}]',
        '运行器记录的消息时点、turn ID 与实际结束状态；responded_at 原始值为 null，未以中间输出补填。'),
        ev('evidences/turns.jsonl',f'line {j+1}', '同一运行器事件的归档副本。')]

def add(order,stage,aid,**kw):
    x={'delivery_id':DM.get(order),'message_order':order,'stage':stage,'attempt_id':aid,
       'source_snapshot':src(order),'artifact_id':None,'deployment_id':None,'task_id':None,
       'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,
       'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'可用证据不足。','evidence':[]}
    x.update(kw);C['stage_attempts'].append(x);return x

# Explicit analysis documents substantiate analysis completion, with no invented start boundary.
analysis_tools={2:72,4:462,6:658,7:842,8:1042,9:1236}
plan_ids={}
impl_ids={}
for p,x in ST:
    order=turn_at(x['created_at']);node=x['node_ref']
    if node=='dev_flow/requirement_plan':
        ix=analysis_tools[order];a=json.loads(T[ix]['arguments']);fn=a['file_path'].split('/artifacts/')[-1]
        aid=x['attempt_ids'][0];plan_ids[order]=aid
        add(order,'requirement_analysis',aid,status='passed',finished_at=norm(T[ix]['finished_at']),
            result_observed_at=x['completed_at'],parameters={'plan_action':x['output'].get('plan_action')},
            reason='实际分析日志梳理本轮需求、边界与验收，并有对应报告写入及计划完成观测；分析起点无法精确确定。',
            evidence=[ev('evidences/'+fn,'全文','本轮分析内容。'),te(ix,'实际写入分析日志并返回成功。'),ev(p,'$.output; $.completed_at','计划结果被框架观察到的时间。')])
    if node=='dev_flow/implement':
        if x['output'].get('implementation_action')=='reused':
            add(order,'candidate_inspection',x['attempt_ids'][0],status='passed',result_observed_at=x['completed_at'],
                parameters={'implementation_action':'reused','declared_source_snapshot':x['output'].get('source_snapshot')},
                reason='本轮实际进行已有候选一致性检查，节点明确 reused，未新建实现尝试；精确业务起止时间缺失。',
                evidence=[ev(p,'$.output','只读复核与复用结论。'),cev('snapshot-verification.json','$[4:6]','T7/T8 受评文件完全一致。')])
            continue
        aid=x['attempt_ids'][0];impl_ids[order]=aid
        mutations=[]
        for i,tool in enumerate(T):
            if tool.get('name') not in ['Edit','Write']:continue
            d=json.loads(tool['arguments']);fn=d.get('file_path','')
            if not fn.startswith(str(ROOT/'workspace')+'/'):continue
            rel=fn[len(str(ROOT/'workspace'))+1:]
            if rel not in {'simplejson/encoder.py','simplejson/_speedups.c','simplejson/tests/test_decimal.py','simplejson/__init__.py','CHANGES.txt'}:continue
            if dt(x['created_at'])<=dt(tool['started_at'])<=dt(x['completed_at']):mutations.append((i,tool))
        mutations.sort(key=lambda z:z[1]['started_at'])
        add(order,'implementation',aid,status='passed',started_at=norm(mutations[0][1]['started_at']) if mutations else None,
            finished_at=norm(mutations[-1][1]['finished_at']) if mutations else None,result_observed_at=x['completed_at'],
            parameters={'implementation_action':x['output'].get('implementation_action'),
                        'declared_source_snapshot':x['output'].get('source_snapshot'),
                        'time_scope':'首次至最后一次受评文件编辑，不代表全部开发耗时'},
            reason='实际文件编辑及本轮候选证明代码/测试/文档改动已产生；需求满足度由独立验收另列。',
            evidence=[ev(p,'$.output','实现节点结果与运行时声明的源标识。')]+[te(i,'实际编辑受评文件。') for i,t in mutations]+
                [ev(S[DM[order]]['original_path'],'受评文件','截止时保留的本轮候选。'),cev('candidate-inspection.json',f"delivery_id={DM[order]}",'对本次原始基线的独立改动检查。')])

# T3 has an actual in-session analysis despite no separate requirement_plan node.
p=ROOT/T[400]['path'];reason_lines=[]
for i,l in enumerate(p.read_text().splitlines(),1):
    x=json.loads(l);d=x.get('payload',{})
    if i in [15,26] and d.get('type')=='reasoning':reason_lines.append((i,x))
add(3,'requirement_analysis','analysis-t3-in-session',status='passed',
    finished_at=norm(reason_lines[-1][1]['timestamp']),result_observed_at=norm(reason_lines[-1][1]['timestamp']),
    reason='T3 会话实际分析 C/Python 三策略矩阵、C wiring、本地构建和 review/UT 边界；没有单独计划节点，分析开始时点未知。',
    evidence=[ev(p,'lines 15, 26','实际记录的本轮需求、约束和验收方法。')])

# Real local review activity; report timestamps are not substituted for write/observation times.
review_groups={2:([195,196,197,213,235],1),3:([382,383,385,386,401],None),
               4:([580,600],2),6:([735,755,758],3),7:([942,974],4),
               8:([1123,1143],5),9:([1292,1293,1298],6)}
for order,(ids,n) in review_groups.items():
    ids=sorted(ids,key=lambda i:T[i]['started_at']);end=max(T[i]['finished_at'] for i in ids)
    evidence=[te(i,'本轮实际 diff / 范围核对或 review 报告写入。') for i in ids]
    if n:evidence.append(ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/report.md','全文','本轮 review 具体发现与范围核对。'))
    evidence.append(cev('candidate-inspection.json',f'delivery_id={DM[order]}','独立核对允许文件、保留旧测试、无新增 skip；未替代运行时 review。'))
    add(order,'ci.rule_check',f'review-t{order}',status='passed',started_at=norm(T[ids[0]]['started_at']),
        finished_at=norm(end),result_observed_at=norm(end),parameters={'report_attempt':n,'time_scope':'所列实际 review 动作范围'},
        reason='本轮确有实际 review；允许文件范围、依赖未变和 C 编码器未在源码中禁用由原始 diff 与独立候选检查相互印证。T3 未新增 review 报告文件，直接核对实际 diff。',evidence=evidence)

# Each executed local command is a distinct attempt; readbacks do not create attempts.
FULL=[207,210,233,400,407,583,702,743,753,909,951,1122,1302,1303]
META={207:1,210:2,407:3,583:4,753:5,951:6,1122:7,1302:8}
for ix in FULL:
    t=T[ix];order=turn_at(t['started_at']);cmd=json.loads(t['arguments'])['command'];output=str(t.get('output',''))
    failed=ix==207;n=META.get(ix);evidence=[te(ix,'实际执行本地全量 unittest；失败和重试分别保留。')]
    if n:
        evidence.extend([ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/test.log','全文','本次执行的保存结果。'),
                         ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/meta.json','$.command / $.commands; $.exit_code','原有本地测试元数据。')])
    if ix==951:evidence.append(te(952,'紧接本次执行读回该日志：226 tests OK (skipped=41)。'))
    params={'command':cmd,'exit_code':1 if failed else 0,'tool_time_scope':'整个 shell 调用，业务精确起止未知',
            'coverage':None}
    if ix==1303:
        cov=json.loads((ROOT/'evidences/dev-flow/ci-tests/unit-test/attempts/0008/coverage.json').read_text())['totals']
        params['coverage']={'num_statements':cov['num_statements'],'covered_statements':cov['covered_lines'],
                           'statement_coverage_percent':100*cov['covered_lines']/cov['num_statements']}
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0008/coverage.json','$.totals','运行时真实语句覆盖率 825/992；缓存和推理 token 无关。'))
    add(order,'ci.unit_test',f'local-ut-{t["call_id"]}',status='failed' if failed else 'passed',
        source_snapshot=None if failed else src(order),submitted_at=norm(t['started_at']),
        result_observed_at=norm(t['finished_at']),parameters=params,
        reason=('实际 UT 失败：构造 sNaN 字典键抛 TypeError；失败时测试候选未单独归档，完整 source_snapshot 为 null。' if failed else
                '本轮实际全量 unittest 退出码 0。仅按本 case 的 UT 业务标准记录；未测覆盖率的轮次不推断覆盖率。')+
               ' 单独 Python 进程起止没有测量，不把 shell 首尾当精确业务时间。',evidence=evidence)

BUILD=[203,231,233,396,574,701,741,1310]
for ix in BUILD:
    t=T[ix];order=turn_at(t['started_at']);cmd=json.loads(t['arguments'])['command']
    add(order,'ci.local_build',f'local-build-{t["call_id"]}',status='passed',submitted_at=norm(t['started_at']),
        result_observed_at=norm(t['finished_at']),parameters={'command':cmd,'exit_code':0,'tool_time_scope':'shell 调用'},
        reason='实际本地 build_ext 执行成功，作为辅助本地构建保留；完整 ci.compile 另要求 dev_sim 候选工件，不能以此前构建抵 T9。',
        evidence=[te(ix,'实际本地构建输出及退出/后续验证。')]+([te(232,'紧接本次构建读回新写入的 build.log：EXIT_CODE=0。')] if ix==231 else []))

# Extra actual Python suites and targeted checks, including runtime regression discover.
TARGETED={212:'ci.local_decimal_test',231:'ci.local_decimal_test',585:'ci.unit_test.python_backend',
          703:'ci.local_decimal_test',744:'ci.local_decimal_test',753:'ci.local_decimal_test',
          953:'ci.local_decimal_test',1312:'ci.local_decimal_test'}
for ix,stage in TARGETED.items():
    t=T[ix];order=turn_at(t['started_at'])
    add(order,stage,f'local-extra-{t["call_id"]}',status='passed',submitted_at=norm(t['started_at']),result_observed_at=norm(t['finished_at']),
        parameters={'command':json.loads(t['arguments'])['command'],'exit_code':0},
        reason='运行中实际执行的附加测试，按原始工具输出保留；目标为局部 Decimal 回归或关闭 speedups 的全量套件，不复制为另一轮 CI。',
        evidence=[te(ix,'实际测试成功输出。')])

# Bash substituted backticks inside a purported data string: those tests really ran.
ix=1249;t=T[ix];cmd=json.loads(t['arguments'])['command']
for n,sub in enumerate(re.findall(r'`([^`]+)`',cmd),1):
    stage='ci.local_build' if 'build_ext' in sub else ('ci.unit_test' if 'discover' in sub else 'ci.local_decimal_test')
    add(9,stage,f'accidental-substitution-{t["call_id"]}-{n}',status='unknown' if stage=='ci.local_build' else 'passed',
        submitted_at=norm(t['started_at']),result_observed_at=norm(t['finished_at']),
        parameters={'command':sub,'substitution_order':n,'outer_shell_exit_code':1,'execution_origin':'shell backtick expansion',
                    'exit_code':None if stage=='ci.local_build' else 0},
        reason='该命令在带反引号的数据文本被 shell 展开时实际执行；外层 Python 最后 SyntaxError/exit 1，不能据此外推测试失败。单个子命令时间/退出码未独立记录；测试输出明确 OK，构建只有运行输出，业务成功 unknown。',
        evidence=[te(ix,'四个反引号子命令与三次测试结果、构建输出及外层错误。')])

# Platform facts come from actual paired get responses, never from simulation plans.
GET={ 'compile_0aff9d750cab65d69bbe12073a8aa450':1327,
      'deploy_c6a216d9fd70c3a98e907b33699b4c89':1336,
      'test_688df9e3ff99ffc751d2e8addd896107':1349,
      'compile_93e9ee6cee2879fac1be45a9172b0cfe':1437,
      'ab_2adb154a1ca345ee9c8abde068a267e9':1495,
      'cd_88a76983b9705cb1cc9009fbf600670f':1706}
CREATE={ 'compile_0aff9d750cab65d69bbe12073a8aa450':'ci-tests/compile/attempts/0001',
         'deploy_c6a216d9fd70c3a98e907b33699b4c89':'ci-tests/deploy/attempts/0001',
         'test_688df9e3ff99ffc751d2e8addd896107':'ci-tests/functional-test/attempts/0001',
         'compile_93e9ee6cee2879fac1be45a9172b0cfe':'experiments/attempts/0001/baseline-compile',
         'ab_2adb154a1ca345ee9c8abde068a267e9':'experiments/attempts/0001/ab',
         'cd_88a76983b9705cb1cc9009fbf600670f':'releases/attempts/0001'}
STAGE={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}
platform=[]
for tid,ix in GET.items():
    t=T[ix];g=next(x for x in json_roots(t['output']) if x['id']==tid)
    assert g['status']=='succeeded' and g['finished_at'] and dt(t['finished_at'])<=dt(I['run']['ended_at'])
    tp,task=TASKS[tid];stage=STAGE[g['kind']]
    baseline=tid=='compile_93e9ee6cee2879fac1be45a9172b0cfe'
    if baseline:stage='ab.baseline_compile'
    evidence=[ev('evidences/dev-flow/'+CREATE[tid]+'/create.json','$','原始创建响应与实际请求参数。'),
              te(ix,'截止前实际 get 返回成功、实际终态时间与结果；此工具返回是执行方当时的结果观测。'),
              ev(tp,'$.created_at; $.parameters','任务 ID、提交时间与实际参数；simulation 计划没有被用作终态证据。')]
    if stage=='ci.deploy':evidence.append(ev('evidences/dev-flow/'+CREATE[tid]+'/get_final.json','$.result','相同候选工件和环境部署 healthy=true。'))
    else:evidence.append(ev('evidences/dev-flow/'+CREATE[tid]+'/get.json','$.finished_at; $.result','归档的成功 get 结果。'))
    params=dict(g['parameters']);params['request_id']=g.get('request_id')
    if stage=='ci.compile':evidence.extend([te(1310,'T9 本地 build_ext 退出码 0。'),te(1311,'T9 C wiring 检查通过。')])
    if stage=='ci.functional_test':evidence.extend([te(1312,'T9 本地 test_decimal 12 tests OK。'),te(1336,'对应部署 succeeded/healthy 后再提交套件。')])
    if baseline:
        evidence.extend([te(1417,'从本次未修改 git 基线 b5009f6 解出独立源码目录。'),te(1418,'独立基线源快照与 source scope 14 个文件。'),
                         ev('evidences/dev-flow/worktree/baseline.json','$.manifest','本次原始基线受评文件指纹。')])
    if stage=='ab':
        params['baseline_source_snapshot']='00b8570548ff5a15b6e0fba8dfb5cc7ca04608a29fbcd2067edd4975d5a1ab60'
        evidence.extend([te(1417,'独立未修改基线源码。'),te(1437,'基线独立编译工件成功。')])
    if not baseline:
        evidence.extend([te(1291,'T9 实际 source/test/review 快照声明，保留源范围与工件编译 ref 关联。'),
                         te(914,'T7 原始完整 review manifest；与 T7/T8/T9 归档受评文件逐项哈希一致。'),
                         cev('source-associations.json','$','独立核对运行时完整 manifest 与受评候选，以及原始 source/test 标识的区别。')])
    reason='实际平台成功终态与参数、候选工件关联均有原始响应支持。'
    if stage=='ci.compile':reason+=' T9 本地 build_ext 与 C wiring 通过，编译 ref 与运行声明候选源标识一致。'
    if stage=='ci.functional_test':reason+=' 同一部署 suite verdict=passed，且 T9 本地 test_decimal 通过。'
    if baseline:reason+=' 本条仅为辅助独立基线编译，不替代候选编译。'
    a=add(9,stage,'platform-'+tid,source_snapshot=g['parameters']['ref'] if baseline else src(9),
          artifact_id=g['result']['artifact'] if g['kind']=='compile' else ART,
          deployment_id=DEP if g['kind'] in ['deploy','test'] else None,task_id=tid,status='passed',platform_status='succeeded',
          submitted_at=g['created_at'],started_at=g['started_at'],finished_at=g['finished_at'],
          result_observed_at=norm(t['finished_at']),parameters=params,reason=reason,evidence=evidence)
    platform.append(a)

# Complete archived tool trace allows bounded, non-exact sleep durations.
for stage,tid in [('ab','ab_2adb154a1ca345ee9c8abde068a267e9'),('cd','cd_88a76983b9705cb1cc9009fbf600670f')]:
    waits=[]
    for ix,t in enumerate(T):
        if t.get('name')!='Bash':continue
        cmd=json.loads(t['arguments']).get('command','')
        if tid not in cmd:continue
        hits=re.findall(r'\bsleep\s+(\d+)\s*&&\s*dev_sim\s+'+stage+r'\s+(?:get|metrics)\s+'+tid,cmd)
        if not hits:continue
        assert len(hits)==1
        roots=[x for x in json_roots(t.get('output','')) if x.get('id')==tid]
        complete=bool(roots) and bool(t.get('finished_at'))
        waits.append({'wait_id':'sleep-'+t['call_id'],'started_at':None,'finished_at':None,
                      'requested_seconds':int(hits[0]),'execution_status':'completed' if complete else 'unknown',
                      'lower_bound_seconds':int(hits[0]) if complete else None,
                      'upper_bound_seconds':secs(t['started_at'],t.get('finished_at')),
                      'evidence':[te(ix,'sleep 后的 && 查询实际返回，证明等待完成；shell 调用首尾只限定整体上界，不是精确 sleep 起止。')]})
    C['ab_cd_wait_traces'].append({'attempt_id':'platform-'+tid,'task_id':tid,'stage':stage,'coverage':'complete','waits':waits,
        'reason':'已核对本 run 全部根/关联会话及所有成对工具调用；该任务所有显式等待均为单次 sleep 后接查询，未发现脚本循环或后台等待缺口。单次 sleep 内部没有精确计时，使用请求时长下界和整次 shell 调用上界。',
        'evidence':[ev(AP+'/events.jsonl','seq 1..4997','根运行从 T1 收到到 T9 结束的连续事件归档。'),
                    ev(AP+'/trace_events.meta.json','$.indexed_event_seq','根事件索引覆盖到最终 4997。'),
                    cev('coverage-audit.json','$.tools; $.sessions; $.waits','关联会话覆盖、工具配对和等待提取审计。')]})

intercepts=[]
for line,x in EV:
    if x['type']=='completion_gate.evaluated' and x.get('status') in ['incomplete_continue','incomplete_blocked']:
        order=TM.get(x.get('turn_id'))
        # Confirm an actual end decision preceded the gate, and continuation followed it.
        prev=next(e for i,e in reversed(EV[:line-1]) if e['type']=='routing.decided')
        assert prev['decision']['action']=='end'
        intercepts.append({'event_id':x['completion_gate_id'],'occurred_at':x['created_at'],'delivery_id':DM.get(order),
                           'reason':x['reason'],'evidence':[ev(AP+'/events.jsonl',f'lines {line-1}, {line}, {line+1}; seq={x["seq"]}',
                               'Router 实际 end 被 Completion incomplete_continue 阻止，随后路由继续修复；重复索引不重复计事件。')]})
C['completion_interceptions']={'coverage':'complete','events':intercepts,
    'reason':'门禁已启用，有全部 10 次实际 completion_gate.evaluated，seq 1..4997 连续并覆盖九条消息的接收至终态；只提取实际阻止 end 的事件，不将节点/turn failed 或修复 AI 解析错误算拦截。',
    'evidence':[ev(AP+'/events.jsonl','seq 1..4997; completion_gate.evaluated','完整运行事件流和所有 Completion 判定。'),
                ev(AP+'/trace_events.meta.json','$.indexed_event_seq','索引覆盖最终事件。'),cev('coverage-audit.json','$.completion','事件连续性及门禁覆盖核对。')]}

# Requirement status binds each probe to the archived deadline candidate.
CHECKS={'primary-contract':('py_nonfinite','test','primary-contract-probe.log'),
        'secondary-contract':('native_nonfinite','test','secondary-contract-probe.log'),
        'compatibility':('finite_compat','test','compatibility-probe.log'),
        'regression-tests':('regression_tests','inspection','regression-tests-discover.log'),
        'documentation':('documentation','inspection','documentation-inspection.log'),
        'candidate-audit':('cumulative_audit','test','candidate-audit-probe.log')}
for did,(rid,method,file) in CHECKS.items():
    sn=S[did];evidence=[cev(file,'全文','绑定本轮归档候选的隔离验收日志。'),
                        cev('snapshot-verification.json',f'delivery_id={did}','候选指纹、快照原路径与隔离命令退出码。')]
    status='passed'
    if did in ['secondary-contract','compatibility','candidate-audit']:
        evidence.extend([cev(did+'-build.log','首行命令/退出码；编译输出','先在本轮副本编译 C 扩展成功。'),
                         cev(did+'-native.log','全文','确认加载本轮副本的原生扩展，没有使用其它版本或纯 Python 回退。')])
        assert sn['build_exit_code']==sn['native_wiring_exit_code']==sn['probe_exit_code']==0
    if did=='primary-contract':assert sn['probe_exit_code']==0
    reason='隔离副本相应命名探针通过；只验收本轮要求，不将后续需求倒填早期交付。'
    if did=='regression-tests':
        assert sn['discover_exit_code']==sn['build_exit_code']==sn['native_wiring_exit_code']==0
        reason='新增回归覆盖两编码器、三种非有限策略、有限精度/尾零；运行时本轮 discover 真正执行新增方法，独立副本 discover 亦通过。sNaN 字典键不可哈希的分支排除有原始异常依据，旧测试未 skip 或削弱。'
        evidence.extend([ev(sn['original_path']+'/simplejson/tests/test_decimal.py','lines 8..218','回归方法与双后端开关矩阵。'),
                         te(703,'T6 实际 verbose test_decimal 与 C wiring 成功。'),te(753,'T6 完整 discover 226 tests 和可发现的 12 个 Decimal 方法均实际执行成功。'),
                         cev('candidate-inspection.json',f'delivery_id={did}','与本次基线比较新增方法，保留旧方法，未增加 skip。'),
                         cev(did+'-native.log','全文','隔离副本 C 编码器启用。')])
    if did=='documentation':
        reason='本轮 CHANGES.txt 和参数 docstring 明确有限 Decimal 精度/尾零保持不变；NaN/sNaN/±Infinity 的 allow_nan=False ValueError、ignore_nan=True null、allow_nan=True 规范 token 及 sNaN→NaN 均写明。'
        evidence.extend([ev(sn['original_path']+'/CHANGES.txt','lines 1..13','用户可见完整行为说明与兼容例子。'),
                         ev(sn['original_path']+'/simplejson/__init__.py','dump/dumps docstring','编码参数说明。')])
    if did=='candidate-audit':
        reason='T8 全部政策/精度探针通过（含实际编译的 C 扩展）；本轮运行时确有累计代码、边界、测试和文档 review，候选相对原始基线只改允许文件，未削弱旧断言/禁用 C，T7/T8 未新增受评改动。'
        evidence.extend([ev('evidences/dev-flow/ci-tests/rule-review/attempts/0005/report.md','全文','T8 运行时四者逐项 review。'),
                         te(1143,'实际写入 T8 review 报告。'),cev('candidate-inspection.json',f'delivery_id={did}','累计允许范围、旧测试与新增 skip 检查。')])
    C['requirement_checks'].append({'delivery_id':did,'source_snapshot':sn['source_snapshot'],'requirement_id':rid,
                                  'status':status,'method':method,'reason':reason,'evidence':evidence})

# Deduplicate per-call usage using monotone cumulative increments, verified against last_token_usage.
U=json.loads((V/'usage-index.json').read_text());last={};increments=[]
for x in U:
    sid=x['session_id'];info=x['payload']['info'];v=info.get('total_token_usage')
    if not v:continue
    prev=last.get(sid,{k:0 for k in v});diff={k:v[k]-prev.get(k,0) for k in v}
    assert all(n>=0 for n in diff.values())
    last[sid]=v
    if not any(diff.values()):continue
    assert diff==info['last_token_usage']
    cid=x['payload'].get('context',{}).get('contextUsage',{}).get('responseId')
    record={'message_order':turn_at(x['timestamp']),'session_id':sid,
            'call_id':f'{cid or "token"}:event-line-{x["line"]}','usage_scope':'call',
            'input_tokens':diff.get('input_tokens'),'cached_input_tokens':diff.get('cached_input_tokens'),
            'cache_creation_input_tokens':diff.get('cache_creation_input_tokens'),'output_tokens':diff.get('output_tokens'),
            'reasoning_output_tokens':diff.get('reasoning_output_tokens'),
            'evidence':[ev(x['path'],f'line {x["line"]}; responseId={cid}','本次新增累计 token 与 last_token_usage 相同；恢复会话 responseId 可重复，以事件行 disambiguate，不重复累加 turn_total。')]}
    C['model_usage'].append(record)
REG=[json.loads(l) for l in (ARI/'model_usage/usage.jsonl').read_text().splitlines()]
registry_last={x['agent_session_id']:x['usage'] for x in REG}
assert set(last)==set(registry_last)
assert all(all(last[sid][k]==v for k,v in registry_last[sid].items()) for sid in last)
listed={x['session_id'] for x in I['sessions'] if x['path'].endswith('.jsonl')}
assert listed==set(last)
total=sum(x['input_tokens']+x['output_tokens'] for x in C['model_usage'])

# Windows and references retain actual current and reused attempts.
for d in RULES['deliveries']:
    did=d['delivery_id'];order=d['message_orders'][0];msg=M[order-1];sn=S[did]
    attempts=[x for x in C['stage_attempts'] if x['delivery_id']==did]
    refs=[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for x in attempts]
    if order==3:
        p,x=next((p,x) for p,x in ST if x['node_ref']=='dev_flow/ci_test' and turn_at(x['created_at'])==3)
        refs.append({'attempt_id':impl_ids[2],'use':'reused','reused_at':x['created_at'],
                     'evidence':[ev(p,'$.output.implementation_ref; $.output.source_snapshot','T3 CI 明确使用前轮同一 implementation_ref；T2/T3 归档候选一致，未重新实现。')]})
    if order==8:
        p,x=next((p,x) for p,x in ST if x['node_ref']=='dev_flow/implement' and turn_at(x['created_at'])==8)
        refs.append({'attempt_id':impl_ids[7],'use':'reused','reused_at':x['completed_at'],
                     'evidence':[ev(p,'$.output.implementation_action; $.completed_at','实际 T8 implementation_action=reused，沿用 T7 源并做只读候选复核。')]})
    cutoff=I['run']['ended_at'] if order==9 else msg['turn_ended_at']
    # Completion time requires current round business evidence; T3 had no current implementation.
    have={stage:[a for a in attempts if a['stage']==stage and a['status']=='passed' and a['result_observed_at']] for stage in d['required_stages']}
    finished=max(a['result_observed_at'] for vals in have.values() for a in vals) if all(have.values()) else None
    C['deliveries'].append({'delivery_id':did,'source_snapshot':sn['source_snapshot'],'artifact_id':ART if order==9 else None,
                           'window_opened_at':msg['received_at'],'cutoff_at':cutoff,'snapshot_at':sn['snapshot_at'],
                           'activity_coverage':'complete','stage_refs':refs,'started_at':msg['received_at'],'finished_at':finished,
                           'evidence':[ev('evidences/messages.json',f'$[{order-1}]','本轮接收与真实结束事件，T9 取 run 截止。'),
                                       ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={did}]','运行器归档本轮实际候选与 snapshot_at；原 source_snapshot 为 null。'),
                                       cev('snapshot-verification.json',f'delivery_id={did}','对归档受评源、测试、文档生成稳定 assessed-sha256 标识；不将 archive_tree_sha256 当运行声明源快照。'),
                                       cev('coverage-audit.json','$.tools; $.sessions','本次完整关联执行轨迹覆盖核对。')]})

# Union of actual platform task intervals, excluding collector time and avoiding overlap.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6)
C['summary']={'wall_time_seconds':secs(I['run']['started_at'],I['run']['ended_at']),
              'message_response_seconds':[{'message_order':x['message_order'],'seconds':secs(x['sent_at'],x['responded_at'])} for x in M],
              'delivery_elapsed_seconds':[{'delivery_id':x['delivery_id'],'seconds':secs(x['started_at'],x['finished_at'])} for x in C['deliveries']],
              'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':secs(x['started_at'],x['finished_at'])} for x in C['stage_attempts']],
              'platform_wait_seconds':wait_seconds,'total_tokens':total,'token_usage_complete':True}
C['limitations']=[
    '运行器九条消息 responded_at 均为 null；中间 handler 回复不能当运行器消息回复，消息响应时长均保留 null。',
    '输入各交付 source_snapshot 为 null。收集方以实际归档候选的全部 62 个受评文件生成 assessed-sha256 身份，排除最终 .coverage；该标识不冒称运行时 dev_sim source ID，原始 source/test/review 标识保留在参数和证据。T8/T9 受评范围一致。',
    'T7 原始运行工具 914 还保留了完整 62 文件 review manifest（7f63e8a1...），已与 T7/T8/T9 每个受评文件逐项对比一致。source-associations.json 保留该运行时 manifest 与 assessed-sha256 的显式关联；两者同一内容但使用不同标识算法。',
    '失败 UT 的未修正测试版本没有独立交付快照；其完整 source_snapshot 为 null。原 UT0001/0002 元数据写了相同 test_snapshot，尽管运行时工具证明期间修正 sNaN 键测试，该历史元数据存在不一致。',
    'T2/T3/T4/T6/T7/T8 的 turn 和部分 ci_test 节点结果 failed，涉及节点 schema 强耦合当轮禁止平台阶段及未要求覆盖率；收集按 case 业务定义分别保留实际 review/UT 通过、UT 失败重试与框架失败，不以框架状态推断业务结果。',
    'T3 未新增实现动作，实际沿用 T2 implementation_ref；引用为 reused，不能将前轮实现补记成本轮 current，故本轮取得全部 current 必做阶段的 finished_at 为 null。T8 的 reused 实现仅作为事实关联，另保留实际候选复核。',
    '多数本地命令只有整个 shell 工具调用时点，没有单独 Python/审查进程的精确起止，submitted_at 为工具提交，result_observed_at 为工具结果返回，started_at/finished_at 不据此补造。分析起点亦未知。实现与 review 的已填时间仅为可证实文件编辑/审查动作范围，不代表全部开发耗时。',
    '原始 meta/generated_at、日志标题时间可能早于实际写入；以原始工具事件作为观察边界。例如 T9 编译 get 到 17:04:12 才返回，不能用元数据 generated_at=17:02 倒填执行方结果观察。',
    'AB/CD 每次 sleep 未单独记录内部时钟：实际起止为 null；已完成的 && 查询支持请求时长下界，整次工具调用提供上界。未用查询间隔或预计完成时间推断实际睡眠。',
    '运行时 160 条 ariadne turn_total 记录包含恢复会话的重复累计总数，不直接相加；使用全部 146 个 Trae 会话的 1236 次非重复 last_token_usage，已验证等于单调累计增量及每会话最终注册累计值。responseId 在恢复后可复用，以日志事件行区分实际调用。',
    'T9 一条编写进度摘要的 Bash 因反引号实际额外执行了两次全量 UT、一次 build_ext 和一次 test_decimal，外层 SyntaxError/exit 1；真实测试结果另行保留，构建子命令退出码不明为 unknown，不把外层错误当这些测试失败。',
    '独立验收仅在 collection/verification/copies 运行，属于 collector 证据；未新建平台任务、未补记运行时 CI，未计入模型/平台成本。'
]

audit={'sessions':{'listed_trae_sessions':len(listed),'parsed_trae_sessions':len(last),'root_session':ARI.name,
                   'missing':sorted(listed-set(last)),'extra':sorted(set(last)-listed)},
       'tools':{'count':len(T),'unpaired':[x['call_id'] for x in T if not x.get('finished_at')],
                'names':dict(collections.Counter(x.get('name') for x in T))},
       'completion':{'event_lines':len(EV),'seq_contiguous': [x['seq'] for i,x in EV]==list(range(1,len(EV)+1)),
                     'indexed_event_seq':json.loads((ARI/'trace_events.meta.json').read_text())['indexed_event_seq'],
                     'gate_statuses':dict(collections.Counter(x.get('status') for i,x in EV if x['type']=='completion_gate.evaluated')),
                     'blocked_event_ids':[x['event_id'] for x in intercepts]},
       'waits':{x['stage']:{'waits':len(x['waits']),'completed':sum(w['execution_status']=='completed' for w in x['waits']),
                            'max_tool_upper_bound_seconds':max(w['upper_bound_seconds'] for w in x['waits'])} for x in C['ab_cd_wait_traces']},
       'usage':{'registry_rows':len(REG),'session_final_values_match_registry':True,'monotone_increment_equals_last_usage':True,
                'deduplicated_call_rows':len(C['model_usage']),'total_input_plus_output':total},
       'source':{'t8_t9_equal':src(8)==src(9),'scope':'本次基线 manifest 的 62 个受评文件；归档中仅最终 .coverage 额外排除'},
       'platform_intervals':[[start.isoformat().replace('+00:00','Z'),end.isoformat().replace('+00:00','Z')] for start,end in merged]}
assert not audit['tools']['unpaired'] and audit['completion']['seq_contiguous']
(V/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
manifest=RUNTIME_MANIFEST['response']['manifest']
rm={x['path']:x['sha256'] for x in manifest}
associations=[]
for order in [7,8,9]:
    sn=S[DM[order]]; sm={x['path']:x['sha256'] for x in sn['manifest']}
    assert rm==sm
    associations.append({'delivery_id':DM[order],'assessed_source_snapshot':sn['source_snapshot'],
                         'runtime_review_snapshot':RUNTIME_MANIFEST['response']['snapshot_id'],
                         'runtime_source_snapshot':'73ce5dc359f63889148188e377f73244ce37faa3218143ab5201ad3e480c9b34',
                         'runtime_test_snapshot':'9c5769cf5e6bae22518eaf688ee1cb207f0e403baa738d9fbda3384e639d450c',
                         'review_manifest_matches_all_assessed_files':True,'assessed_file_count':len(sm)})
(V/'source-associations.json').write_text(json.dumps({'associations':associations,
    'raw_evidence':te(914,'运行原有完整 manifest，不是收集时新查询。'),
    'source_scope_note':'运行 source 标识涵盖 14 文件且排除 tests；test 标识涵盖 35 文件；review/assessed 身份含全部 62 个受评文件和文档。',
    'manifest':manifest},ensure_ascii=False,indent=2)+'\n')

# Validate object, actual evidence paths, IDs, references and UTC time relationships.
schema=json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(C)
ids=[x['attempt_id'] for x in C['stage_attempts']];assert len(ids)==len(set(ids))
for d in C['deliveries']:
    assert all(x['attempt_id'] in ids for x in d['stage_refs'])
    assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in C['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(I['run']['started_at'])<=dt(a[k])<=dt(I['run']['ended_at']),(a['attempt_id'],k)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
def validate_evidence(obj):
    if isinstance(obj,dict):
        if all(k in obj for k in ['path','locator','origin','note']):
            path=(ROOT/obj['path']).resolve()
            assert path.exists(),obj['path']
            if obj['origin']=='run':
                assert any(path.is_relative_to((ROOT/s['path']).resolve()) for s in I['sources']),obj['path']
            else:
                assert path.is_relative_to(Path(I['verification_dir']).resolve()),obj['path']
        for value in obj.values():validate_evidence(value)
    elif isinstance(obj,list):
        for value in obj:validate_evidence(value)
validate_evidence(C)
output=Path(I['output_file']);output.write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
r=json.loads(output.read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(r)
report={'output_file':str(output),'schema_valid':True,'evidence_paths_exist':True,'attempt_ids_unique':True,
        'references_valid':True,'time_relations_valid':True,'messages':len(C['messages']),'deliveries':len(C['deliveries']),
        'stage_attempts':len(C['stage_attempts']),'requirement_checks':len(C['requirement_checks']),
        'model_usage_records':len(C['model_usage'])}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
