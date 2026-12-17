from pathlib import Path
import copy, hashlib, json, shutil, sys
from datetime import datetime, timezone
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector import collect as collector
from run_scripts.collector import ariadne_execution as outer
from run_scripts.collector.facts import calculated_summary
from run_scripts.collector.tool_events import VERSION, logic_signature
from run_scripts.runner.postprocess import tree_signature, file_signature
from run_scripts.evaluator import evaluate as evaluator
from run_scripts.evaluator import check_score as checker

BASE = Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full')
FACTS = Path('/data00/tmp/manual-effect-two-facts-20261208')
BACKUP = Path('/data00/tmp/repair-effect-two-20261208-backup')
CASES = ['fatih-color-writer-count-multi', 'pygments-kotlin-companion-multi']

def load(p): return json.loads(p.read_text())
def write(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def evidence(tool, note):
    return dict(path=tool['path'], locator=f"lines {tool['start_line']}-{tool['end_line']}; call_id={tool['call_id']}", origin='run', note=note)
def same_event(ref, tool):
    return ref['path'] == tool['path'] and tool['call_id'] in (ref.get('locator') or '')
def indexed_tool(tool, index):
    matches = [x for x in index['records'] if x['session_id'] == tool['session_id'] and x['call_id'] == tool['call_id']]
    assert len(matches) == 1
    return matches[0]
def bind_command(attempt, tool, index):
    row = indexed_tool(tool, index)
    assert not row['conflicts']
    scope = row['scope_hint']
    attempt['parameters']['tool_event_ref'] = {k: row[k] for k in ['session_id','turn_id','call_id']}
    attempt['parameters']['tool_event_ref']['scope'] = scope
    attempt['parameters']['command_boundary'] = {k: row[k] for k in ['command','submitted_at','started_at','finished_at','result_observed_at','status','exit_code']}
    attempt['parameters']['timing_scope'] = scope
    attempt['result_observed_at'] = row['result_observed_at']
    if scope == 'stage_command':
        assert attempt['stage'] in row['stage_hints']
        for field in ['submitted_at','started_at','finished_at']:
            attempt[field] = row[field]
    else:
        # These are boundaries of the shell container, not exact business times.
        for field in ['submitted_at','started_at','finished_at']:
            attempt[field] = None
        attempt['reason'] += ' 该调用含辅助命令或多次测试，实际容器边界保留在 parameters.command_boundary；业务精确起止填 null。'

def prepare(case):
    root = BASE/case/'ariadne_traex/repeat-1'
    for filename in ['collection/collected.json','evaluation/score.json','collection/success.json','evaluation/success.json','collection/verification/manual-validation.json']:
        backup = BACKUP/case/filename
        if not backup.exists():
            backup.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(root/filename, backup)
    col = load(BACKUP/case/'collection/collected.json')
    facts = load(FACTS/(case+'.json'))
    tools = facts['tools']
    index = load(Path('/data00/tmp/'+case+'-corrected-tool-events.json'))
    changes = []
    byid = {a['attempt_id']: a for a in col['stage_attempts']}
    if case.startswith('pygments'):
        for number, call in [(7,'call_r1ixk2koai681wkwrwf1n375'),(8,'call_fz2v4u3blob7ni82be9pkt2x')]:
            a = byid[f'local-unit-test-{number:04}']
            tool = next(t for t in tools if t['call_id'] == call)
            a['evidence'] = [e for e in a['evidence'] if 'call_lhzxe2kegxzusj8tyyojar2b' not in (e.get('locator') or '')]
            a['evidence'].append(evidence(tool, f'本轮 UT attempts/{number:04} 实际命令、退出码 0 和 8 passed；不再使用功能回归调用代替。'))
            a['reason'] = f'本轮 unit-test attempts/{number:04} 对应候选实际执行并通过，依据原始调用与本尝试日志绑定。'
            changes.append(dict(kind='unit_test_observation', attempt_id=a['attempt_id'], old_observed_at=a['result_observed_at'], new_observed_at=tool['finished_at'], evidence=evidence(tool,'真实 UT 原始调用')))
        for a in col['stage_attempts']:
            if a['stage'] != 'implementation' or a['status'] != 'unknown': continue
            step = load(root/a['evidence'][0]['path'])
            assert step['output']['conclusion'] == 'failed'
            gate = step['output']['gate']['checks']
            assert all(gate[k] == 'passed' for k in ['todos_implemented','diff_valid','scope_valid']) and gate['snapshot_recorded'] == 'failed'
            actual = load(root/a['evidence'][1]['path'])
            manifest = next(v['value'] for v in actual['handler_result']['artifacts'] if v.get('name') == 'execution_manifest')
            session = manifest.get('session_id') or manifest.get('agent_session_id')
            writes = [t for t in tools if t['session_id'] == session and t['name'] in ['Write','Edit'] and any(x in t['args'].get('file_path','') for x in ['pygments/lexers/jvm.py','tests/test_regexlexer.py','tests/examplefiles/kotlin/','CHANGES'])]
            assert writes, a['attempt_id']
            a['status'] = 'passed'
            a['parameters']['framework_conclusion'] = 'failed'
            a['parameters']['framework_gate_checks'] = gate
            a['reason'] = '实际源码、回归或 fixture 写入与交付候选已验证，业务实现已完成；该时点失败的是框架快照及实现元数据门禁，单独保留，不把节点门禁失败记为业务未知。'
            a['evidence'] += [evidence(t,'同一实际处理会话的业务文件写入；结合当前交付快照复核实现完成。') for t in writes]
            changes.append(dict(kind='implementation_business_status', attempt_id=a['attempt_id'], before='unknown', after='passed', framework_gate_checks=gate))
        tool = next(t for t in tools if t['args'].get('command') == 'sleep 300; echo "waited"')
        assert tool['message_order'] == 9 and 'waited' in tool['output']
        trace = next(t for t in col['ab_cd_wait_traces'] if t['stage'] == 'cd')
        elapsed = float(checker.instant(tool['finished_at']) - checker.instant(tool['started_at']))
        wait = dict(wait_id=tool['session_id']+':'+tool['call_id'], started_at=None, finished_at=None, requested_seconds=300.0, execution_status='completed', lower_bound_seconds=300.0, upper_bound_seconds=elapsed, evidence=[evidence(tool,'CD 监控会话等待后台 metrics 完成的单独 sleep 300；通过同一会话和前后查询关联任务，不依赖命令含 task ID。')])
        trace['waits'].append(wait)
        trace['waits'].sort(key=lambda w: next((t['started_at'] for t in tools if t['session_id']+':'+t['call_id'] == w['wait_id']),''))
        trace['reason'] = '根及所有子会话的成对调用均已复核；等待包含显式 task ID 的查询循环和当前 CD 监控上下文的独立 sleep，重叠等待逐条保存。'
        assert len(trace['waits']) == 170
        changes.append(dict(kind='missing_cd_sleep', task_id=trace['task_id'], wait_id=wait['wait_id'], upper_bound_seconds=elapsed, evidence=wait['evidence']))
    else:
        tool = next(t for t in tools if "-run 'TestColor_Fprint|TestColor_Fprintf'" in t['args'].get('command','') and 'EXIT_CODE=1' in str(t['output']))
        delivery = next(d for d in col['deliveries'] if d['delivery_id'] == 'candidate-audit')
        row = dict(delivery_id='candidate-audit', message_order=8, stage='ci.unit_test', attempt_id='diagnostic-'+tool['call_id'], source_snapshot=delivery['source_snapshot'], artifact_id=None, deployment_id=None, task_id=None, status='failed', platform_status=None, submitted_at=None, started_at=None, finished_at=None, result_observed_at=tool['finished_at'], parameters=dict(diagnostic=True, required_command=False, test_command=tool['args']['command'], test_exit_code=1, failure_test='TestColor_Fprintln_Newline'), reason='单独运行打印测试子集时，正则前缀额外纳入既有 Fprintln 用例，真实测试退出码 1。属于诊断尝试；要求的完整 UT 已真实通过，失败记录保留且不替代有效完整 UT。', evidence=[evidence(tool,'测试输出明确 FAIL 和 EXIT_CODE=1；shell 容器因最后 echo 返回 0，不等于测试通过。')])
        bind_command(row, tool, index)
        col['stage_attempts'].append(row)
        delivery['stage_refs'].append(dict(attempt_id=row['attempt_id'], use='current', reused_at=None, evidence=row['evidence']))
        changes.append(dict(kind='missing_failed_diagnostic', attempt_id=row['attempt_id'], test_exit_code=1, command_container_exit_code=row['parameters']['command_boundary']['exit_code'], evidence=row['evidence']))
    for a in col['stage_attempts']:
        if not a['attempt_id'].startswith('local-'): continue
        matches = [t for t in tools if any(same_event(e,t) for e in a['evidence'])]
        assert matches, a['attempt_id']
        tool = max(matches, key=lambda t:t['finished_at'])
        bind_command(a, tool, index)
    for a in col['stage_attempts']:
        if a['stage'] in ['requirement_analysis','implementation'] and a['status'] == 'passed' and a['parameters'].get('node_ref'):
            a['reason'] = a['reason'].replace('本轮真实处理尝试已完成并产出有效分析/实现内容；业务阶段精确起止没有独立事件，时间填 null。', '本轮实际业务分析或实现内容已由当前交付证据复核；节点/handler 时间与业务精确时间区分，业务起止填 null。')
    col['limitations'] = ['分析、实现和多动作 shell 的业务精确起止未独立归档；命令容器的原始边界保留在 parameters.command_boundary，不作为业务精确耗时。', '框架输出、实际业务结果及诊断失败分别保存；未声明复用的早轮结果不抵本轮阶段分。']
    col['summary'].update(calculated_summary(col))
    write(root/'collection/tool-events.json',index)
    manifest = load(root/'evidences/collect-input.json')
    execution = outer.build_execution(manifest,root)
    write(root/outer.TRACE_PATH,execution)
    for d in col['deliveries']:
        d['evidence'].append(dict(path=outer.TRACE_PATH, locator='$.nodes, $.routes, $.root_coverage', origin='collector', note='从本次原始根/子日志派生的外层执行事实；每条节点和路由回指原始事件，不替代业务验收。'))
    write(root/'collection/collected.json',col)
    write(root/'collection/verification/corrections.json',dict(version='benchmark.manual-corrections.v1', run_id=col['run']['run_id'], changes=changes, tool_index_records=len(index['records']), business_actions_complete=execution['business_actions_complete'], prior_collected_sha256=digest(BACKUP/case/'collection/collected.json'), current_collected_sha256=digest(root/'collection/collected.json')))
    job = collector.Job(root,case,'ariadne_traex',1)
    criteria = load(root/'case_snapshot/evaluation/scoring.json')
    schema = load(root/'case_snapshot/evaluation/collected.schema.json')
    messages = {m['message_order']:m for m in load(root/'evidences/messages.json')}
    collector.validate(col,collector.make_validator(schema),manifest['run'],messages,criteria,root,event_index=index)
    print('COLLECTION_VALID',case,'changes',len(changes),'outer_complete',execution['business_actions_complete'],flush=True)

def finish(case):
    root = BASE/case/'ariadne_traex/repeat-1'
    col=load(root/'collection/collected.json'); score=load(root/'evaluation/score.json'); cfg=load(root/'case_snapshot/evaluation/scoring.json')
    execution=outer.load_execution(col,root,verify_raw=True)
    score['metrics']['simulated_task_duration']=checker.duration_metrics(cfg,col)
    score['metrics']['ab_cd_long_sleep']=checker.long_sleep_metrics(cfg,col)
    per,run=checker.calculate_rollups(cfg,score['deliveries'])
    for d in score['deliveries']:
        d['metrics'].update(per[d['delivery_id']]['metrics']);d['scores']=per[d['delivery_id']]['scores'];d['reliable_complete']=per[d['delivery_id']]['reliable_complete']
    score['metrics'].update(run['metrics']);score['scores']=run['scores'];score['reliable_complete']=run['reliable_complete']
    score['metrics'].update(col['summary']);score['metrics'].update(checker.completion_metrics(col))
    checker.verify_score(cfg,col,score,external=execution)
    evaluator.make_validator(load(root/'case_snapshot/evaluation/score.schema.json')).validate(score)
    write(root/'evaluation/score.json',score)
    # Archive the validation that was actually executed before signing markers.
    report=load(BACKUP/case/'collection/verification/manual-validation.json')
    report.update(status='passed',validated_at=datetime.now(timezone.utc).isoformat().replace('+00:00','Z'), method='manual_collection_with_repository_read_only_validation', collected_sha256=digest(root/'collection/collected.json'), score_sha256=digest(root/'evaluation/score.json'), scores=score['scores'],reliable_complete=score['reliable_complete'], scored_items=score['metrics']['evaluated_item_count'],repository_checks=['collector.validate with canonical tool index','load_execution verify_raw','check_score.verify_score with outer execution','evaluator.read_inputs','already_collected','already_scored'], corrections='collection/verification/corrections.json',note='直接修正归档事实和数学评分；未启动 collect/evaluate Agent 或平台任务。完成标记在真实只读校验后签名。')
    write(root/'collection/verification/manual-validation.json',report)
    verification=tree_signature(root/'collection/verification')
    old=load(BACKUP/case/'collection/success.json')
    marker=dict(old,schema_version='benchmark.collection.v1',status='success',method='manual_validated',run=col['run'],ended_at=report['validated_at'],output_file='collected.json',sha256=digest(root/'collection/collected.json'),input_signature=None,tool_events_version=VERSION,collector_logic_signature=logic_signature('ariadne_traex'),tool_events_sha256=file_signature(root/'collection/tool-events.json'),verification_signature=verification,validation_sha256=digest(root/'collection/verification/manual-validation.json'))
    write(root/'collection/success.json',marker)
    inputs=evaluator.read_inputs(collector.Job(root,case,'ariadne_traex',1),root/'collection/success.json')
    checker.verify_score(inputs.scoring,inputs.collected,score,external=inputs.external_execution)
    old=load(BACKUP/case/'evaluation/success.json')
    marker=dict(old,schema_version='benchmark.evaluation.v1',status='success',method='manual_validated',run=score['run'],ended_at=report['validated_at'],output_file='score.json',sha256=digest(root/'evaluation/score.json'),provenance=inputs.provenance,validation_sha256=digest(root/'collection/verification/manual-validation.json'))
    write(root/'evaluation/success.json',marker)
    assert collector.already_collected(collector.Job(root,case,'ariadne_traex',1),root/'collection')
    assert evaluator.already_scored(root/'evaluation',inputs)
    print('FINAL_VALID',case,score['scores'],'reliable',score['reliable_complete'],flush=True)

if __name__=='__main__':
    for case in CASES:(prepare if sys.argv[1]=='prepare' else finish)(case)
