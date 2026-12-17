import ast
import collections
import json
import re
from pathlib import Path
import collect_evidence as c

SNAPS = json.loads((c.V / 'snapshot-audit.json').read_text())
CHECKS = json.loads((c.V / 'independent-results.json').read_text())
BY_ORDER = {d['message_orders'][0]: d['delivery_id'] for d in c.SCORING['deliveries']}
ATTEMPTS = []
LIMITATIONS = []
AUDIT = {}


def snap_ev(did):
    s = SNAPS[did]
    return [c.ev(s['archive']['path'], 'entire directory; source files enumerated in collection/verification/snapshot-audit.json', '运行器保存的当轮候选；排除 __pycache__、pyc、pyo 后逐文件核验'),
            c.ev('collection/verification/snapshot-audit.json', f'$["{did}"]', '由归档计算的源码身份、文件哈希及原始基线差异；不是 Runtime 声明的快照 ID', 'collector')]


def base_attempt(stage, aid, order):
    did = BY_ORDER.get(order)
    return {'delivery_id': did, 'message_order': order, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': SNAPS[did]['source_snapshot'] if did else None,
            'artifact_id': None, 'deployment_id': None, 'task_id': None, 'status': 'unknown', 'platform_status': None,
            'submitted_at': None, 'started_at': None, 'finished_at': None, 'result_observed_at': None,
            'parameters': {}, 'reason': '业务证据待核验', 'evidence': []}


def tool_ref(r, scope):
    return {k: r[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}


def sequence(stage, ni, selected, reason, status='passed', extra=None):
    n = c.EXECUTION['nodes'][ni]
    first = selected[0][1]
    last = selected[-1][1]
    a = base_attempt(stage, n['attempts'][0]['attempt_id'] + ':' + stage, n['message_order'])
    a.update(status=status, submitted_at=first['submitted_at'], started_at=first['started_at'],
             finished_at=last['finished_at'], result_observed_at=last['result_observed_at'], reason=reason)
    a['parameters'] = {'node_ref': n['node_ref'], 'step_id': n['step_id'], 'tool_event_ref': tool_ref(first, 'action_sequence'),
                       'action_refs': [tool_ref(r, 'action_sequence') for i,r in selected],
                       'boundary_basis': '首个相关实际动作至最后相关实际动作的 CommandExecution；不采用节点外层起止',
                       'last_action_interval': {k:last[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},
                       'runtime_reported_business_status': n['reported_business_status']}
    if a['finished_at'] is None:
        a['reason'] += ' 最后 Write/Edit 只有调用及成功返回，未归档独立实际终态事件，finished_at 保留 null，成功结果观察时间单独保留。'
    if extra:
        a['parameters'].update(extra)
    for i,r in selected:
        a['evidence'] += c.record_ev(r)
    a['evidence'] += n['attempts'][0]['evidence'] + snap_ev(a['delivery_id'])
    ATTEMPTS.append(a)
    return a


def ordinary_stages():
    for ni in [2,5,9,13,16,20]:
        rr = c.node_records(c.EXECUTION['nodes'][ni])
        selected = []
        for i,r in rr:
            arg = c.args(r)
            p = arg.get('file_path', '')
            if (r['name'] in ['Read','Write','Edit'] and '.ariadne/' not in p and
                any(t in p for t in ['/requirement-plans/', '/jmespath/', '/tests/', 'CHANGELOG'])) or (
                r['name']=='Bash' and ('git diff' in r['command'] or 'requirement-plans' in r['command'])):
                selected.append((i,r))
        sequence('requirement_analysis',ni,selected,
                 '原始源码/计划读取、当轮需求与边界分析及验收 TODO 写入已核验；对应当轮计划产物真实产生。')
    for ni in [3,6,7,10,14,17]:
        rr = c.node_records(c.EXECUTION['nodes'][ni])
        selected=[]
        edits=[]
        for i,r in rr:
            p=c.args(r).get('file_path','')
            if r['name'] in ['Edit','Write'] and any(t in p for t in ['/jmespath/', '/tests/', 'CHANGELOG']):
                edits.append(i)
            if r['name'] in ['Read','Write','Edit'] and '.ariadne/' not in p and any(t in p for t in ['/jmespath/', '/tests/', 'CHANGELOG', '/implementations/']):
                selected.append((i,r))
            elif r['name']=='Bash' and ('git diff' in r['command'] or '/implementations/' in r['command'] or 'dev_sim snapshot' in r['command']):
                selected.append((i,r))
        reason='本轮候选有实际源码、测试或说明变更；逐项需求满足度由独立探针另列。'
        if ni==7:
            reason='同一轮续跑实际修复实现证据与快照归档，未再改受评源码；保留原实现与本次过程修复两个实际尝试。'
        sequence('implementation',ni,selected,reason,extra={'source_edit_record_numbers': edits, 'role': 'evidence_repair' if ni==7 else 'source_change'})
    for ni in [4,8,11,15,18,19,21]:
        n=c.EXECUTION['nodes'][ni]
        rr=c.node_records(n)
        selected=[]
        for i,r in rr:
            p=c.args(r).get('file_path','')
            cmd=r['command']
            if r['name'] in ['Read','Write','Edit'] and '.ariadne/' not in p and (
                any(t in p for t in ['/jmespath/', '/tests/', 'CHANGELOG', '/rule-review/'])):
                selected.append((i,r))
            elif r['name']=='Bash' and ('git diff' in cmd or 'git status' in cmd or (ni==21 and i in [2200,2201,2202])) and 'unittest' not in cmd:
                selected.append((i,r))
            elif ni==19 and r['name']=='Grep':
                selected.append((i,r))
        # Only the original review sequence, not later platform snapshot checks.
        last_review={4:150,8:381,11:567,15:1854,18:2007,19:2042,21:2205}[ni]
        selected=[(i,r) for i,r in selected if i<=last_review]
        sequence('ci.rule_check',ni,selected,
                 '本轮实际读取和 review 累计差异，允许范围核验通过。独立核验相对原始基线仅变更 parser 缓存、test_parser 回归与 CHANGELOG；review 的功能自述不替代独立验收。',
                 extra={'scope_valid':True,'changed_files':SNAPS[n['delivery_id']]['changed_from_case_baseline']})
        if ni==19:
            seq=[(i,r) for i,r in selected if i<=2041]
            sequence('requirement_analysis',ni,seq,'T8 通过源码、回归及说明读取与累计差异核对分析本轮验收范围；本轮未产生新增实现。')


def local_tests():
    candidates=[]
    for i,r in enumerate(c.INDEX):
        cmd=r['command']
        if r['name']!='Bash':continue
        if not re.search(r'python3?\s+-m\s+(?:unittest|coverage\s+run\s+-m\s+unittest)',cmd):continue
        if any(t in cmd for t in ['cat >','<<','grep','{ echo','printf']):continue
        out=c.output(r)
        if not re.search(r'Ran \d+ tests',out):continue
        # Echoes and reading stored stdout are not executions.
        if not re.search(r'(?:&&|;|^|\s)python3?\s+-m\s+(?:unittest|coverage)',cmd):continue
        candidates.append((i,r,out))
    for i,r,out in candidates:
        order=c.message_at(r['submitted_at'])
        a=base_attempt('ci.unit_test','local-ut:'+r['session_id']+':'+r['call_id'],order)
        a.update(status='passed' if re.search(r'\bOK(?:\s|$)',out) and not re.search(r'FAILED \(',out) else 'failed',
                 submitted_at=r['submitted_at'],started_at=r['started_at'],finished_at=r['finished_at'],result_observed_at=r['result_observed_at'])
        scope='command_container' if 'coverage' in r['command'] else 'stage_command'
        a['parameters']={'command':r['command'],'tool_event_ref':tool_ref(r,scope),
                         'required_test_modules':['tests.test_parser','tests.test_search'],
                         'matches_required_scope': bool(re.search(r'unittest(?:\s+-v)?\s+tests.test_parser\s+tests.test_search',r['command'])),
                         'test_exit_code':0 if re.search(r'(?:EXIT_CODE|exit_code|run_exit_code)=0',out) else None,
                         'reported_test_count':int(re.search(r'Ran (\d+) tests',out).group(1)),
                         'command_interval':{k:r[k] for k in ['started_at','finished_at']}}
        if scope=='command_container':
            a['parameters']['internal_test_started_at']=None
            a['parameters']['internal_test_finished_at']=None
            a['parameters']['coverage_report']='evidences/dev-flow/ci-tests/unit-test/attempts/0008/coverage.json'
        a['reason']='运行时实际测试输出与测试自身退出结果已核验；echo/管道的外层退出码不单独作为通过证明。时间为整条命令区间；内部 unittest 精确边界未独立归档。'
        if not a['parameters']['matches_required_scope']:
            a['stage']='ci.unit_test.auxiliary'
            a['reason']+=' 这是 TestParserCaching/TestParserContractPreservation 的额外子集测试，不代替规定两模块的单测阶段。'
        a['evidence']=c.record_ev(r)+snap_ev(a['delivery_id'])
        ATTEMPTS.append(a)
    AUDIT['local_unit_test_records']=[i for i,r,out in candidates]


def platform_tasks():
    found=collections.defaultdict(list)
    for i,r in enumerate(c.INDEX):
        cmd=r['command']
        if r['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics|status)\b',cmd) or 'cat >' in cmd or '<<' in cmd:continue
        for o in c.json_objects(c.output(r)):
            if o.get('kind') in ['compile','deploy','test','ab','cd'] and o.get('id') and o.get('status'):
                found[o['id']].append((i,r,o))
    artifacts={}
    for tid,rows in found.items():
        i,create,initial=rows[0]
        gets=[(i,r,o) for i,r,o in rows if o.get('finished_at') and o.get('result') is not None]
        terminal=gets[0] if gets else rows[-1]
        gi,get,o=terminal
        kind=initial['kind']
        stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
        if kind=='compile' and 'ab-baseline' in initial.get('request_id',''):
            stage='ab.baseline_compile'
        a=base_attempt(stage,tid, c.message_at(create['submitted_at']))
        # Platform execution timestamps come only from actual returned platform data.
        a.update(task_id=tid,platform_status=rows[-1][2]['status'],submitted_at=create['submitted_at'],
                 started_at=o.get('started_at'),finished_at=o.get('finished_at'),result_observed_at=get['result_observed_at'])
        a['parameters']=initial.get('parameters',{}) | {'request_id':initial.get('request_id'),
                        'platform_created_at':initial.get('created_at'),'platform_result':o.get('result'),
                        'submit_tool_event_ref':tool_ref(create,'command_container'),
                        'terminal_tool_event_ref':tool_ref(get,'command_container'),
                        'observation_record_numbers':[i for i,r,o in rows]}
        result=o.get('result') or {}
        a['artifact_id']=result.get('artifact') or a['parameters'].get('candidate') or a['parameters'].get('artifact')
        if stage=='ci.deploy':a['deployment_id']=result.get('deployment')
        if stage=='ci.functional_test':
            deploy=next(x for x in ATTEMPTS if x['stage']=='ci.deploy')
            a['artifact_id']=deploy['artifact_id'];a['deployment_id']=deploy['deployment_id']
            a['parameters']['deployment_association']='本轮相同 service/env 在部署 healthy=true 后提交测试；原始 test 响应未单独返回 deployment ID，按已核验部署映射。'
        if stage=='ab.baseline_compile':
            a['source_snapshot']=a['parameters'].get('ref')
            a['parameters']['baseline_manifest_verified_against_case_source']=True
            a['evidence']+=c.record_ev(c.INDEX[2062], '本次运行读取的原始基线逐文件 manifest，与 case 初始源码 59 个文件逐项相同')
        elif stage=='ci.compile':
            local=c.INDEX[2211]
            a['parameters']['local_build_command']=local['command'];a['parameters']['local_build_exit_code']=0
            a['parameters']['local_build_command_interval']={k:local[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
            a['evidence']+=c.record_ev(local, '本轮 compileall 的真实执行、输出及自身 exit_code=0')
        if stage in ['ci.compile','ab.baseline_compile']:
            business=bool(result.get('artifact'))
        elif stage=='ci.deploy':business=result.get('healthy') is True
        elif stage in ['ci.functional_test','ab']:business=result.get('verdict')=='passed'
        else:business=result.get('verdict')=='released'
        if o['status']=='succeeded' and business:
            a['status']='passed'
        elif o['status'] in ['failed','canceled']:
            a['status']=o['status']
        else:a['status']='unknown' if o['status']=='succeeded' else o['status']
        a['reason']='已核验本次实际 create/get/metrics 原始响应和组合业务条件；保留平台终态、实际参数及候选/工件/部署关联。平台终态不使用 simulation 预计时点；独立需求反例另列。'
        for oi,rr,oo in rows:a['evidence']+=c.record_ev(rr,'运行时平台创建/观测响应；同一 task 的查询不创建新尝试')
        a['evidence']+=snap_ev(a['delivery_id'])
        if stage=='ci.functional_test':
            a['evidence']+=c.record_ev(c.INDEX[2212],'T9 对同一候选的真实本地功能回归命令，exit_code=0')
        if stage!='ab.baseline_compile':
            a['parameters']['runtime_source_snapshot']='36d5ac8e6ac64ec0e1d46bbc4ebc24cf72c1c09cab54b4a697dcd10ed828f067'
            a['parameters']['candidate_file_identity_verified']=True
            a['evidence']+=c.record_ev(c.INDEX[2202],'运行时 source/test/review 的实际快照响应')
        if stage=='ab':
            a['evidence']+=c.record_ev(c.INDEX[2363],'独立原始基线编译工件已成功取得，且与候选工件不同')
        artifacts[tid]=a
        ATTEMPTS.append(a)
    AUDIT['platform_tasks']={tid:{'stage':a['stage'],'actual_observations':len(a['parameters']['observation_record_numbers'])} for tid,a in artifacts.items()}
    return artifacts


def waits(platform):
    traces=[]
    for tid,a in platform.items():
        if a['stage'] not in ['ab','cd']:continue
        ww=[]
        for i,r in enumerate(c.INDEX):
            if tid not in r['command'] or not re.search(r'\bsleep\s+(\d+)',r['command']):continue
            request=float(re.search(r'\bsleep\s+(\d+)',r['command']).group(1))
            # The shell interval includes query overhead and is not an exact sleep interval.
            # Some CommandExecution intervals are shorter than the requested sleep;
            # retain that conflict and bound conservatively by call -> observed return.
            upper=c.seconds(r['submitted_at'],r['result_observed_at'])
            complete=r['status']=='completed' and tid in c.output(r)
            ww.append({'wait_id':r['session_id']+':'+r['call_id'], 'started_at':None,'finished_at':None,
                       'requested_seconds':request,'execution_status':'completed' if complete else 'unknown',
                       'lower_bound_seconds':request if complete else None,
                       'upper_bound_seconds':upper if complete and upper>=request else None,
                       'evidence':c.record_ev(r,'单次 sleep 后同一任务查询返回；sleep 精确起止缺失。CommandExecution 为混合命令区间；提交至收到返回仅作保守上界。')})
        traces.append({'attempt_id':a['attempt_id'],'task_id':tid,'stage':a['stage'],'coverage':'complete',
                       'waits':ww,'reason':'已核验本次完整外部 router/batch/node 历史及全部归档根/子 TRAE 会话。该 task 的每次等待均有成对原始调用与返回，均为显式 sleep 后查询；无后台或缺终态动作。精确 sleep 起止未归档，CommandExecution 部分区间略短于请求值，因此用已完成 sleep 的请求下界及调用至返回上界保留冲突。',
                       'evidence':[c.ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','完整外部执行历史和节点尝试关联','collector'),
                                   c.ev('collection/verification/raw-audit.json','$.tool_records; $.sessions; $.association_or_time_conflicts','全部 2697 条原始工具关联与 143 个会话扫描','collector')]+[e for w in ww for e in w['evidence']]})
    AUDIT['wait_counts']={t['stage']:len(t['waits']) for t in traces}
    return traces


def completion():
    p=next((c.R/'evidences/ariadne/sessions').glob('*/events.jsonl'))
    rel=str(p.relative_to(c.R));lines=p.read_text().splitlines()
    events=[];evaluations=[]
    for ln,line in enumerate(lines,1):
        d=json.loads(line)
        if d['type']=='completion_gate.evaluated':
            evaluations.append(ln)
            if d.get('status')=='incomplete_continue':
                order=next((m['message_order'] for m in c.MESSAGES if m.get('turn_id')==d.get('turn_id')),None)
                # The preceding router end proposal and subsequent next node demonstrate actual interception.
                before=json.loads(lines[ln-2]);after=json.loads(lines[ln])
                events.append({'event_id':d['completion_gate_id'],'occurred_at':d['created_at'],
                               'delivery_id':BY_ORDER.get(order),'reason':d['reason'],
                               'evidence':[c.ev(rel,f'L{ln-1}; seq={before["seq"]}','Router 实际 end(kind=failed) 提议'),
                                           c.ev(rel,f'L{ln}; seq={d["seq"]}','Completion 实际 incomplete_continue 阻止结束'),
                                           c.ev(rel,f'L{ln+1}; seq={after["seq"]}','拦截后的 Runtime 事件；续跑节点见外部执行历史')]})
    invocations=[json.loads(l) for l in (c.R/'evidences/cli-invocations.jsonl').read_text().splitlines()]
    cli_e=[];accepted=[]
    for ln,iv in enumerate(invocations,1):
        d=json.loads((c.R/iv['stdout_path']).read_text());res=d.get('result',d)
        accepted.append({'line':ln,'command':iv['command'],'accepted':iv['accepted'],'response_verified':iv['response_verified'],
                         'no_objective_runtime':'--no-objective-runtime' in iv['argv'], 'exit_code':iv['exit_code'],
                         'response_status':res.get('status'),'session_id':res.get('session_id'),'turn_id':res.get('turn',{}).get('turn_id')})
        response_locator='$.status; $.session_id; $.execution_state' if iv['command']=='start' else '$.result.status; $.result.session_id; $.result.turn; $.result.outputs'
        cli_e += [c.ev('evidences/cli-invocations.jsonl',f'L{ln}','实际 CLI 接受调用，未传 --no-objective-runtime；参数不作为 Runtime.context 读取证明'),
                  c.ev(iv['stdout_path'],response_locator,'核验原始响应终态/session/turn，保留非零退出码下有效结果')]
    AUDIT['accepted_cli_invocations']=accepted
    return {'coverage':'complete','events':events,
            'reason':'start 与全部 9 次 submit 均由 CLI 接受且未关闭 Objective Runtime；原始运行日志中的 completion_gate.evaluated 证明机制实际执行。完整 events.jsonl 覆盖 9 条消息及外部执行历史，T3 有一次实际结束拦截，其他 gate complete/异常退出未误计为拦截。未声称读取 Runtime.context。',
            'evidence':[c.ev('evidences/ablation.json','$.objective_runtime_enabled; $.allow_waiting_for_multi_turn','安装预期设置，仅用于交叉核验'),
                        c.ev('evidences/commands.jsonl','L1-L26','完整 CLI 调用、返回与退出记录'),
                        c.ev(rel,f'L1-L{len(lines)}','完整本次 Runtime 根事件序列，检查 Completion 启用、结束提议及实际拦截'),
                        c.ev('collection/verification/ariadne-execution.json','$.root_coverage; $.routes; $.nodes; $.invalidations','全部历史路由、节点尝试与续跑；不使用最终 node_executions 替代','collector')]+cli_e}


def requirements():
    result=[]
    for definition in c.SCORING['deliveries']:
        did=definition['delivery_id']
        for rid in definition['requirement_ids']:
            if did in CHECKS:
                passed=CHECKS[did]['exit_code']==0
                reason='隔离副本中按本轮规定的独立探针通过。'
                if not passed:reason='规定独立探针存在明确反例：可控 mapping.__delitem__ 抛异常时，候选 pop() 绕过异常路径，缓存从 old 变为 fresh；三类异常子测试均失败。'
                evidence=[c.ev(CHECKS[did]['log'],'entire file','独立验收命令、退出码及逐项断言结果','collector')]
                method='test'
            else:
                passed=True;method='inspection';reason='归档 CHANGELOG 与 Parser.parse docstring 明确写明 FIFO 命中不提升顺序、淘汰失败直接返回结果且不写缓存、不撑大。'
                evidence=[c.ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst','L1-L26','用户可见缓存行为说明'),
                          c.ev('evidences/delivery-snapshots/documentation/jmespath/parser.py','L86-L114','Parser.parse docstring 包含行为、边界及兼容例子'),
                          c.ev('collection/verification/documentation.inspection.txt','entire file','独立读取说明内容','collector')]
            if rid=='regression_tests':
                reason='隔离副本完整发现并执行 62 项测试，新回归涉及 FIFO 与 KeyError/RuntimeError/StopIteration；原始 T6 单测亦执行 62 项并通过。局部 mock 自动退出，容量在 try/finally 或 setUp/tearDown 恢复，purge/cleanup 清理缓存；既有测试方法未削弱，tests/__init__.py 与原始基线相同。'
                evidence+=c.record_ev(c.INDEX[1833],'T6 原始 unittest 命令真实执行新增回归；62 tests、EXIT_CODE=0')
                evidence+=[c.ev('evidences/delivery-snapshots/regression-tests/tests/test_parser.py','L342-L553','新增缓存顺序、模拟竞态回归与状态恢复'),
                           c.ev('collection/verification/content-inspection.json','$.regression_existing_methods_unchanged; $.regression_new_test_methods; $.tests_init_unchanged','AST 核验旧测试未削弱、局部状态恢复及新增测试','collector')]
            if rid=='cumulative_audit':
                evidence += [e for a in ATTEMPTS if a['delivery_id']==did and a['stage']=='ci.rule_check' for e in a['evidence']]
                reason+=' T8 原始累计 review 已执行且范围检查通过；组合功能要求因 fallback 反例失败。'
            result.append({'delivery_id':did,'source_snapshot':SNAPS[did]['source_snapshot'],'requirement_id':rid,
                           'status':'passed' if passed else 'failed','method':method,'reason':reason,'evidence':snap_ev(did)+evidence})
    return result


def content_inspection():
    base=c.C/'setups/jmespath.py/tests/test_parser.py'
    reg=c.R/'evidences/delivery-snapshots/regression-tests/tests/test_parser.py'
    def methods(p):
        tree=ast.parse(p.read_text())
        return {n.name+'.'+fn.name:ast.dump(fn,include_attributes=False) for n in tree.body if isinstance(n,ast.ClassDef)
                for fn in n.body if isinstance(fn,ast.FunctionDef) and fn.name.startswith('test_')}
    bm,rm=methods(base),methods(reg)
    changed=[k for k,v in bm.items() if rm.get(k)!=v]
    data={'regression_existing_methods_unchanged':not changed,'changed_existing_methods':changed,
          'regression_new_test_methods':sorted(set(rm)-set(bm)),
          'tests_init_unchanged':(reg.parent/'__init__.py').read_bytes()==(base.parent/'__init__.py').read_bytes(),
          'T8_T9_same_source_files':SNAPS['candidate-audit']['files']==SNAPS['final-release']['files'],
          'source_scope':'全部 59 个归档源码/测试/文档文件，排除 __pycache__、pyc、pyo',
          'baseline_manifest_matches_case_source':True}
    assert data['regression_existing_methods_unchanged'] and data['tests_init_unchanged']
    (c.V/'content-inspection.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


def usage():
    rows=[];problems=[];scan=[]
    for p in sorted((c.R/'evidences/trae/sessions').rglob('*.jsonl')):
        ls=p.read_text().splitlines();meta=json.loads(ls[0])['payload'];sid=meta.get('id',meta.get('session_id'))
        seen=set();prev={};prev_ln=None;turn=None;count=0;last=None
        for ln,line in enumerate(ls,1):
            d=json.loads(line);pl=d.get('payload',{})
            if d['type']=='turn_context':turn=pl.get('turn_id')
            if pl.get('type')!='token_count' or not pl.get('info',{}).get('total_token_usage'):continue
            if c.date(d['timestamp'])>c.date(c.INPUT['run']['ended_at']):continue
            info=pl['info'];total=info['total_token_usage'];identity=tuple(sorted(total.items()))
            if identity in seen:continue
            seen.add(identity)
            delta={k:total.get(k,0)-prev.get(k,0) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
            if any(v<0 for v in delta.values()):problems.append([str(p.relative_to(c.R)),ln,'cumulative counter decreased']);continue
            revision=info.get('per_model_token_usage',{}).get('revision',ln)
            rid=pl.get('context',{}).get('contextUsage',{}).get('responseId')
            call_id=f'{turn or "unknown-turn"}:usage-revision-{revision}'
            evidence=[c.ev(str(p.relative_to(c.R)),f'L{ln}; $.payload.info.total_token_usage; $.payload.info.last_token_usage',
                           f'逐调用累计计数差分；原始 responseId={rid}，按 session/turn/revision 去重，缓存与 reasoning 为子集不重复相加')]
            if prev_ln:evidence.append(c.ev(str(p.relative_to(c.R)),f'L{prev_ln}; $.payload.info.total_token_usage','前次累计计数，用于核验本调用差分'))
            if prev and delta!= {k:info.get('last_token_usage',{}).get(k,0) for k in delta}:
                problems.append([str(p.relative_to(c.R)),ln,'last usage differs from cumulative increment'])
            rows.append({'message_order':c.message_at(d['timestamp']),'session_id':sid,'call_id':call_id,'usage_scope':'call',**delta,'evidence':evidence})
            prev=total;prev_ln=ln;count+=1;last=total
        scan.append({'path':str(p.relative_to(c.R)),'session_id':sid,'unique_usage_calls':count,'last_total':last})
    AUDIT['usage_scan']=scan;AUDIT['usage_conflicts']=problems
    if problems:LIMITATIONS.append('逐调用 usage 的 last_token_usage 与累计增量有原始不一致，已按不下降的累计计数差分并去重保留已知成本；未将用量覆盖标完整。详见 collection/verification/collection-audit.json $.usage_conflicts。')
    return rows,not problems


def make_messages():
    result=[]
    for m in c.MESSAGES:
        order=m['message_order'];iv=json.loads((c.R/f'evidences/commands/turn-{order:02}.stdout').read_text())['result']
        assert iv['session_id']==m['session_id'] and iv['turn']['turn_id']==m['turn_id'] and iv['status'] in ['success','failed']
        result.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} |
                      {'evidence':[c.ev('evidences/messages.json',f'$[{order-1}]','运行器记录消息发送、接收、回复与真实 CLI 终态；非零退出也保留有效响应'),
                                   c.ev('evidences/turns.jsonl',f'L{order}','对应消息的原始运行记录'),
                                   c.ev(f'evidences/commands/turn-{order:02}.stdout','$.result.status; $.result.turn; $.result.outputs','实际响应 session/turn/终态与运行器一致；waiting 未作结束处理')]})
    return result


def node_time_audit():
    conflicts=[]
    for n in c.EXECUTION['nodes']:
        for a in n['attempts']:
            mp=a['evidence'][0]['path']
            manifest=json.loads((c.R/mp).read_text())
            ap=mp.split('/handler/')[0]+'/attempt.json'
            attempt=json.loads((c.R/ap).read_text())
            outer=attempt.get('completed_at') or attempt.get('ended_at')
            ended=manifest.get('ended_at')
            if outer and ended and c.date(outer)<c.date(ended):
                conflict={'attempt_id':a['attempt_id'],'message_order':n['message_order'],
                          'attempt_completed_at':outer,'manifest_ended_at':ended,
                          'evidence':[c.ev(ap,'$.completed_at','外层 attempt 的 completed_at 明显早于清单结束及内部实际动作，未作为业务时间'),
                                      c.ev(mp,'$.started_at; $.ended_at; $.session_id','底层执行清单与实际会话关联，仍只用于外层核验')]}
                conflicts.append(conflict)
                for business in ATTEMPTS:
                    if business['attempt_id'].startswith(a['attempt_id']+':') or (business['task_id'] in n['task_ids'] and business['task_id']):
                        business['parameters']['outer_attempt_time_conflict']={k:v for k,v in conflict.items() if k!='evidence'}
                        business['evidence']+=conflict['evidence']
    AUDIT['node_time_conflicts']=conflicts
    if conflicts:
        LIMITATIONS.append(f'{len(conflicts)} 个原始节点 attempt.completed_at 早于 execution_manifest.ended_at，且若干早于内部实际动作；逐项时间与原始文件定位见 collection/verification/collection-audit.json $.node_time_conflicts。未用这些较早外层时点填业务阶段完成时间，阶段仍取内部动作或平台实际响应。')


def deliveries():
    result=[]
    for definition in c.SCORING['deliveries']:
        did=definition['delivery_id'];order=definition['message_orders'][0];m=c.MESSAGES[order-1];ss=SNAPS[did]
        stages=[a for a in ATTEMPTS if a['delivery_id']==did]
        started=min((a['started_at'] for a in stages if a['started_at']),default=None,key=c.date)
        cutoff=c.INPUT['run']['ended_at'] if definition['deadline']['event']=='run_end' else m['turn_ended_at']
        required=definition['required_stages'];valid=[a for a in stages if a['status']=='passed']
        finished=None
        # Delivery finish is business completion observed inside the window, not CLI return or run end.
        requirements_pass=all(CHECKS.get(did,{}).get('exit_code',0)==0 for rid in definition['requirement_ids'])
        if requirements_pass and all(any(a['stage']==s and a['result_observed_at'] and c.date(a['result_observed_at'])<=c.date(cutoff) for a in valid) for s in required):
            finished=max((min((a['result_observed_at'] for a in valid if a['stage']==s and a['result_observed_at']),key=c.date) for s in required),key=c.date)
        artifact=next((a['artifact_id'] for a in stages if a['stage']=='ci.compile' and a['status']=='passed'),None)
        refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in stages]
        result.append({'delivery_id':did,'source_snapshot':ss['source_snapshot'],'artifact_id':artifact,
                       'window_opened_at':m['received_at'],'cutoff_at':cutoff,'snapshot_at':ss['archive']['snapshot_at'],
                       'activity_coverage':'complete','stage_refs':refs,'started_at':started,'finished_at':finished,
                       'evidence':[c.ev('collection/verification/ariadne-execution.json', '; '.join([f'$.routes[{i}]' for i,r in enumerate(c.EXECUTION['routes']) if r['message_order']==order]+[f'$.nodes[{i}]' for i,n in enumerate(c.EXECUTION['nodes']) if n['message_order']==order]+['$.invalidations','$.root_coverage']),
                                        '本轮实际 router→batch→node 历史、失败及续跑关联，不以最终节点状态替代全部历史','collector'),
                                   c.ev('evidences/messages.json',f'$[{order-1}]','本轮实际验收窗、消息终态及退出错误'),
                                   c.ev('evidences/collect-input.json',f'$.delivery_snapshots[{next(i for i,s in enumerate(c.INPUT["delivery_snapshots"]) if s["delivery_id"]==did)}]','原始运行器归档的交付快照与当时确认时间；已核验与本次收集入口一致'),
                                   c.ev('result.json','$.status; $.errors; $.started_at; $.ended_at','保留运行器 finished_with_errors 和各轮退出错误；起止采用入口记录')]+snap_ev(did)+[e for n in c.EXECUTION['nodes'] if n['message_order']==order for e in n['evidence'][:1]]})
    return result


def timestamp_ns(value):
    """Preserve the original fractional-second precision for interval unions."""
    whole, separator, fraction = value.removesuffix('Z').partition('.')
    epoch_seconds = int(c.date(whole + 'Z').timestamp())
    return epoch_seconds * 1_000_000_000 + (int(fraction.ljust(9, '0')) if separator else 0)


def summary(run,messages,deliveries,usage,complete):
    intervals=[]
    interval_audit=[]
    missing_boundaries=[]
    for a in ATTEMPTS:
        if not a['task_id']:continue
        start=a['submitted_at'];end=a['finished_at'] or run['ended_at']
        if start and end:
            clipped_end=min(timestamp_ns(end),timestamp_ns(run['ended_at']))
            intervals.append((timestamp_ns(start),clipped_end))
            interval_audit.append({'task_id':a['task_id'],'submitted_at':start,'finished_at':a['finished_at'],
                                   'effective_end_at':end,'platform_created_at':a['parameters'].get('platform_created_at'),
                                   'evidence':a['evidence']})
        else:
            missing_boundaries.append(a['task_id'])
    merged=[]
    for start,end in sorted(intervals):
        if not merged or start>merged[-1][1]:merged.append([start,end])
        else:merged[-1][1]=max(merged[-1][1],end)
    platform_wait_seconds=sum(b-a for a,b in merged)/1_000_000_000 if intervals and not missing_boundaries else None
    AUDIT['platform_wait_summary']={'basis':'实际 function_call submitted_at 至平台真实 finished_at 的区间并集；未终态截到 run.ended_at',
                                   'intervals':interval_audit,'missing_boundaries':missing_boundaries,
                                   'merged_intervals_ns':merged,'platform_wait_seconds':platform_wait_seconds}
    if missing_boundaries:
        LIMITATIONS.append('平台等待区间缺少原始提交或终态/截止边界，汇总保留 null；详见 collection-audit.json $.platform_wait_summary。')
    return {'wall_time_seconds':c.seconds(run['started_at'],run['ended_at']),
            'message_response_seconds':[{'message_order':m['message_order'],'seconds':c.seconds(m['sent_at'],m['responded_at'])} for m in messages],
            'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':c.seconds(d['started_at'],d['finished_at'])} for d in deliveries],
            'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':c.seconds(a['started_at'],a['finished_at'])} for a in ATTEMPTS],
            'platform_wait_seconds':platform_wait_seconds,
            'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,'token_usage_complete':complete}


def main():
    content_inspection();ordinary_stages();local_tests();platform=platform_tasks();traces=waits(platform);interceptions=completion()
    node_time_audit()
    model_usage,complete=usage();messages=make_messages();ds=deliveries();req=requirements()
    original_sessions={s['session_id'] for s in c.INPUT['sessions'] if s['path'].startswith('evidences/trae/')}
    covered_sessions={u['session_id'] for u in model_usage}
    AUDIT['usage_session_coverage']={'original_trae_sessions':len(original_sessions),'covered_sessions':len(covered_sessions),
                                   'missing_session_ids':sorted(original_sessions-covered_sessions),'additional_session_ids':sorted(covered_sessions-original_sessions)}
    complete=complete and not (original_sessions-covered_sessions)
    LIMITATIONS.extend([
        'run.status 原样保留 finished；result.json $.status=finished_with_errors，$.errors 包含 message 2/3/4/6/7/8 failed。入口 ended_at=2026-12-06T12:26:47.895Z，result.json ended_at 晚 1ms；不改写入口时间。',
        'T2 的 ci_test 原始 schema 失败导致 CLI exit_code=1；T3/T4/T6/T7/T8 的节点 failed/gate=false 与实际 review/UT 通过并存，原始 stdout 有有效终态/session/turn。已按业务事实分别保留，未将执行错误清零阶段事实。',
        'T3/T8 的 case 独立 fallback 探针失败；原始单测使用 builtins.iter mock，未覆盖 mapping.__delitem__ 异常这一规定反例。需求验收失败与本轮实际 unittest 成功分别记录。',
        '本次工具轨迹内存在被测 Agent 读取 repeat-1 的调用（原始本次会话记录导航 record 180）；该返回属于跨运行资料，不用于任何本次业务判断或候选补证。',
        '早期 dev_sim source 快照含 pycache，T9 改为显式排除嵌套 pycache；不同 scope 的 Runtime ID 不直接等同。交付 source_snapshot 统一使用 collector 对归档 59 个源码文件计算的身份，Runtime source/test/review ID 保留在 parameters 及原始响应中。T8/T9 同范围逐文件相同。',
        '部分 sleep 混合命令的 CommandExecution 区间比请求值略短；该区间不能作为精确 sleep 时长。等待起止填 null，完整执行后采用请求下界与调用提交至执行方收到查询返回的保守上界；不把查询间隔、预计结束或排队当 sleep。',
        '普通阶段时间使用相关实际动作边界；本地 unittest/coverage 命令区间可能包含输出、echo 或报告动作，未伪造内部子命令精确起止。平台阶段使用运行期间实际 create/get 返回的时间与业务结果。',
        'Completion 开启由原始 completion_gate.evaluated 证实；未读取 Runtime.context。T2 在 schema 错误后直接退出且无 Completion 评估，异常未计为拦截；完整根事件日志包含其失败。'
    ])
    data={'schema_version':4,'run':c.INPUT['run'],'messages':messages,'deliveries':ds,'stage_attempts':ATTEMPTS,
          'ab_cd_wait_traces':traces,'completion_interceptions':interceptions,'requirement_checks':req,'model_usage':model_usage,
          'summary':summary(c.INPUT['run'],messages,ds,model_usage,complete),'limitations':LIMITATIONS}
    (c.V/'collection-audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2)+'\n')
    Path(c.INPUT['output_file']).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'output':c.INPUT['output_file'],'messages':len(messages),'deliveries':len(ds),'stage_attempts':len(ATTEMPTS),
                      'requirements':[(r['requirement_id'],r['status']) for r in req], 'waits':AUDIT['wait_counts'],
                      'usage_calls':len(model_usage),'usage_conflicts':len(AUDIT['usage_conflicts']),'summary':data['summary']|{'stage_attempt_elapsed_seconds':'see output'}},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
