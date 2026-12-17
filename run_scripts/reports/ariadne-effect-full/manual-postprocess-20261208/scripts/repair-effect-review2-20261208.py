from pathlib import Path
import hashlib, importlib.util, json, re, shutil, sys
from datetime import datetime, timezone
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector import collect as collector
from run_scripts.collector import ariadne_execution as outer
from run_scripts.collector.facts import calculated_summary
from run_scripts.runner.postprocess import source_signature, tree_signature, file_signature
from run_scripts.evaluator import evaluate as evaluator
from run_scripts.evaluator import check_score as checker

BASE=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full')
FACTS=Path('/data00/tmp/manual-effect-two-facts-20261208')
BACKUP=Path('/data00/tmp/repair-effect-review2-20261208-backup')
CASES=['fatih-color-writer-count-multi','pygments-kotlin-companion-multi']

def load(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def ev(t,note): return dict(path=t['path'],locator=f"lines {t['start_line']}-{t['end_line']}; call_id={t['call_id']}",origin='run',note=note)
def raw_record(t,index):
    rows=[r for r in index['records'] if r['call_id']==t['call_id'] and r['session_id']==t['session_id']]
    assert len(rows)==1 and not rows[0]['conflicts']
    return rows[0]
def bind(a,t,index):
    r=raw_record(t,index);a['parameters']['tool_event_ref']={k:r[k] for k in ['session_id','turn_id','call_id']}
    a['parameters']['tool_event_ref']['scope']=r['scope_hint']
    a['parameters']['command_boundary']={k:r[k] for k in ['command','submitted_at','started_at','finished_at','result_observed_at','status','exit_code']}
    a['parameters']['timing_scope']=r['scope_hint'];a['result_observed_at']=r['result_observed_at']
    for key in ['submitted_at','started_at','finished_at']:
        a[key]=r[key] if r['scope_hint']=='stage_command' else None

def validate_review_facts(col,facts,index):
    if not col['run']['case_id'].startswith('pygments'):return
    attempts={a['attempt_id']:a for a in col['stage_attempts']}
    for stage,tid,call in [('ci.deploy','deploy_c6a18c62083502d7b02967e54f8a1a1d','call_xgfqzah311z11yim4qjwawx0'),('ci.functional_test','test_6b4ec72dadee17decb8f391e274280c1','call_j19necjtsaemppyz8cow3gxv')]:
        a=attempts[tid];t=next(t for t in facts['tools'] if t['call_id']==call)
        assert a['stage']==stage and a['result_observed_at']==raw_record(t,index)['result_observed_at']
        assert re.search(r'(?m)^status succeeded$',t['output'])
        assert checker.instant(a['finished_at'])<=checker.instant(a['result_observed_at'])
    for stage,call in [('ci.rule_check',None),('ci.unit_test','call_autt5lfyzrudziecjlzx7wl2')]:
        a=attempts['attempt_mxa2tl48_0b0faff7b4b4423baecb21462365c586:'+stage]
        assert a['status']=='passed' and a['parameters']['framework_stage_status']=='failed'
        if call:assert a['parameters']['tool_event_ref']['call_id']==call
    a=attempts['early-unit-test-call_oadxchp6826x7i7szgwvhscs']
    assert a['status']=='passed' and a['message_order']==3 and a['parameters']['test_exit_code']==0
    assert a['parameters']['tool_event_ref']['call_id']=='call_oadxchp6826x7i7szgwvhscs'
    assert attempts['early-fixture-test-call_t7f2cowpl51dtb8ri022743o']['stage']=='local.fixture_test'

def repair(case):
    root=BASE/case/'ariadne_traex/repeat-1';job=collector.Job(root,case,'ariadne_traex',1)
    files=['collection/collected.json','evaluation/score.json','collection/success.json','evaluation/success.json','collection/verification/manual-validation.json','collection/verification/corrections.json']
    for file in files:
        p=BACKUP/case/file
        if not p.exists():p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/file,p)
    col=load(BACKUP/case/'collection/collected.json');score=load(BACKUP/case/'evaluation/score.json')
    facts=load(FACTS/(case+'.json'));index=load(root/'collection/tool-events.json');changes=[]
    # Pin all immutable source material before touching any result artifacts.
    input_sig=source_signature(job,'collect')
    evidence_sig=tree_signature(root/'evidences');case_sig=tree_signature(root/'case_snapshot')
    print('INPUTS_HASHED',case,input_sig,flush=True)
    if case.startswith('pygments'):
        for tid,call in [('deploy_c6a18c62083502d7b02967e54f8a1a1d','call_xgfqzah311z11yim4qjwawx0'),('test_6b4ec72dadee17decb8f391e274280c1','call_j19necjtsaemppyz8cow3gxv')]:
            a=next(a for a in col['stage_attempts'] if a['attempt_id']==tid);t=next(t for t in facts['tools'] if t['call_id']==call)
            assert tid in t['args']['command'] and re.search(r'(?m)^status succeeded$',t['output'])
            before=a['result_observed_at'];a['parameters']['self_reported_checked_at']=before
            a['result_observed_at']=raw_record(t,index)['result_observed_at']
            a['parameters']['observation_source']='original_runtime_tool_return'
            a['parameters']['observation_tool_event_ref']={k:raw_record(t,index)[k] for k in ['session_id','turn_id','call_id']}
            a['reason']='真实查询已经返回成功，业务结果和原始终态时间均有证据；观察时间取本次工具实际返回，不使用 Agent 自报 checked_at。'
            a['evidence'].append(ev(t,'整理输出仍明确给出 status succeeded 和真实业务结果；原始调用时间证明执行方已观察到成功。'))
            changes.append(dict(kind='platform_observation',attempt_id=tid,before=before,after=a['result_observed_at'],evidence=ev(t,'实际成功查询返回')))
        for stage in ['ci.rule_check','ci.unit_test']:
            a=next(a for a in col['stage_attempts'] if a['attempt_id']=='attempt_mxa2tl48_0b0faff7b4b4423baecb21462365c586:'+stage)
            assert a['status']=='failed'
            step=load(root/a['evidence'][0]['path']);session='01a2450d-4f2c-7992-a921-9e1ab1631c1b'
            if stage=='ci.unit_test':
                t=next(t for t in facts['tools'] if t['call_id']=='call_autt5lfyzrudziecjlzx7wl2')
                assert '6 passed' in t['output'] and 'pytest_regexlexer_exit=0' in t['output']
                reason='本轮真实指定 UT 为 6 passed、退出码 0，fixture 复核也通过；业务测试完成，框架因缺快照、报告、覆盖率等产物判 failed，分开保留。'
            else:
                ts=[t for t in facts['tools'] if t['session_id']==session and t['name']=='Bash' and 'git diff' in t['args'].get('command','')]
                t=max(ts,key=lambda t:t['finished_at']);assert 'diff --git' in t['output']
                reason='同一实际处理会话执行完整差异核对及源码检查，变更在允许范围内，业务 review 通过；框架报告/快照门禁失败单独保存。'
            a['status']='passed';a['reason']=reason
            a['parameters']['framework_stage_status']='failed';a['parameters']['framework_conclusion']=step['output']['conclusion'];a['parameters']['framework_reason']=step['output']['reason']
            a['evidence'].append(ev(t,'原始业务检查执行证据，结合本轮候选和冻结验收要求判断业务完成。'))
            bind(a,t,index)
            changes.append(dict(kind='early_ci_business_status',attempt_id=a['attempt_id'],before='failed',after='passed',framework_status='failed',evidence=ev(t,'业务检查原始输出')))
        d=next(d for d in col['deliveries'] if d['delivery_id']=='secondary-contract')
        current_ut=next(a for a in col['stage_attempts'] if a['attempt_id']=='local-unit-test-0002')
        for call,stage,prefix in [('call_oadxchp6826x7i7szgwvhscs','ci.unit_test','early-unit-test-'),('call_t7f2cowpl51dtb8ri022743o','local.fixture_test','early-fixture-test-')]:
            t=next(t for t in facts['tools'] if t['call_id']==call)
            assert t['message_order']==3 and 'EXIT: 0' in t['output'] and 'passed' in t['output']
            assert '--update-goldens' not in t['args']['command']
            a=dict(delivery_id=d['delivery_id'],message_order=3,stage=stage,attempt_id=prefix+call,source_snapshot=d['source_snapshot'],artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=t['finished_at'],parameters=dict(test_exit_code=0,canonical_test_snapshot=current_ut['parameters']['canonical_test_snapshot'],original_handler_session_id=t['session_id']),reason='本轮较早的实际成功测试，位于 implement 处理会话；与后续 CI 尝试分别保留，不重复给阶段分。' if stage=='ci.unit_test' else '本轮较早的正常 Kotlin fixture 复验成功；作为辅助检查保存，不能替代完整指定 UT。',evidence=[ev(t,'本轮原始成功测试输出及退出码，属于不同实际处理会话。')])
            # Preserve the already verified in-window source/test manifest linkage.
            a['evidence'] += [e for e in current_ut['evidence'] if '.artifacts/tool-results/' in e['path']]
            bind(a,t,index)
            col['stage_attempts'].append(a);d['stage_refs'].append(dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence']))
            changes.append(dict(kind='missing_early_successful_test',attempt_id=a['attempt_id'],stage=stage,result_observed_at=a['result_observed_at'],evidence=a['evidence']))
        for d in col['deliveries']:
            times=[a['result_observed_at'] for a in col['stage_attempts'] if a['delivery_id']==d['delivery_id'] and a['status']=='passed' and a['result_observed_at']]
            d['finished_at']=max(times) if times else None
        col['summary'].update(calculated_summary(col))
    validate_review_facts(col,facts,index)
    write(root/'collection/collected.json',col)
    audit=load(BACKUP/case/'collection/verification/corrections.json')
    audit['review2_changes']=changes
    audit['current_collected_sha256']=sha(root/'collection/collected.json')
    write(root/'collection/verification/corrections.json',audit)
    write(root/'collection/verification/input-manifest.json',dict(version='benchmark.input-provenance.v1',run_id=col['run']['run_id'],collector_input_signature=input_sig,evidences_tree_signature=evidence_sig,case_snapshot_tree_signature=case_sig,signature_algorithm='sha256 using repository source_signature/tree_signature',note='完整原始证据和冻结 case 树在修正前后逐文件核验，配置及目录版本由运行器规范指纹绑定。'))
    cfg=load(root/'case_snapshot/evaluation/scoring.json');manifest=load(root/'evidences/collect-input.json')
    collector.validate(col,collector.make_validator(load(root/'case_snapshot/evaluation/collected.schema.json')),manifest['run'],{m['message_order']:m for m in load(root/'evidences/messages.json')},cfg,root,event_index=index)
    external=outer.load_execution(col,root,verify_raw=True)
    byid={a['attempt_id']:a for a in col['stage_attempts']}
    for d in score['deliveries']:
        for key in ['stages','order_rules']:
            for row in d[key]:
                ids=row.get('attempt_ids',[])
                if ids:row['evidence']=[e for aid in ids for e in byid[aid]['evidence']]
                if key=='stages':
                    for dimension in row['dimensions']:
                        if ids:dimension['evidence']=row['evidence']
    score['metrics'].update(col['summary']);score['metrics']['simulated_task_duration']=checker.duration_metrics(cfg,col);score['metrics']['ab_cd_long_sleep']=checker.long_sleep_metrics(cfg,col)
    per,run=checker.calculate_rollups(cfg,score['deliveries'])
    for d in score['deliveries']:
        d['scores']=per[d['delivery_id']]['scores'];d['metrics'].update(per[d['delivery_id']]['metrics']);d['reliable_complete']=per[d['delivery_id']]['reliable_complete']
    score['scores']=run['scores'];score['metrics'].update(run['metrics']);score['reliable_complete']=run['reliable_complete']
    checker.verify_score(cfg,col,score,external=external)
    evaluator.make_validator(load(root/'case_snapshot/evaluation/score.schema.json')).validate(score)
    write(root/'evaluation/score.json',score)
    report=load(BACKUP/case/'collection/verification/manual-validation.json')
    report.update(validated_at=datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),collected_sha256=sha(root/'collection/collected.json'),score_sha256=sha(root/'evaluation/score.json'),input_signature=input_sig,input_manifest='collection/verification/input-manifest.json',input_manifest_sha256=sha(root/'collection/verification/input-manifest.json'),scores=score['scores'],reliable_complete=score['reliable_complete'],review2_checks=['platform observation equals original tool return','business CI status independently proven','early complete UT and normal fixture both retained','immutable original inputs unchanged','full input signature verified by evaluator handoff'])
    write(root/'collection/verification/manual-validation.json',report)
    assert input_sig==source_signature(job,'collect') and evidence_sig==tree_signature(root/'evidences') and case_sig==tree_signature(root/'case_snapshot')
    cm=load(BACKUP/case/'collection/success.json');cm.update(input_signature=input_sig,verification_signature=tree_signature(root/'collection/verification'),sha256=sha(root/'collection/collected.json'),ended_at=report['validated_at'],validation_sha256=sha(root/'collection/verification/manual-validation.json'),input_manifest='collection/verification/input-manifest.json',input_manifest_sha256=sha(root/'collection/verification/input-manifest.json'))
    write(root/'collection/success.json',cm)
    inputs=evaluator.read_inputs(job,root/'collection/success.json')
    checker.verify_score(inputs.scoring,inputs.collected,score,external=inputs.external_execution)
    sm=load(BACKUP/case/'evaluation/success.json');sm.update(provenance=inputs.provenance,sha256=sha(root/'evaluation/score.json'),ended_at=report['validated_at'],validation_sha256=sha(root/'collection/verification/manual-validation.json'))
    write(root/'evaluation/success.json',sm)
    assert collector.already_collected(job,root/'collection') and evaluator.already_scored(root/'evaluation',inputs)
    print('REPAIR_VALID',case,'score',score['scores']['total'],'input_signature',input_sig,'changes',len(changes),flush=True)

if __name__=='__main__':
    for case in CASES:repair(case)
