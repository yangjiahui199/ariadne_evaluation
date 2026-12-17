"""Repair test command classification from archived execution only."""
import collections,copy,fcntl,hashlib,json,shutil,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent))
import followup as F
P=F.P;M=F.M;VERSION='data-correctness-unit-commands.v4'
AUDIT=P.AUDIT/'unit-commands-v4';PROOF=Path('collection/verification/unit-commands-v4')
SEMVER_REPORT='semver-index-protocol-multi/ariadne_full/repeat-2'
FATIH='fatih-color-writer-count-multi/ariadne_no_objective_completion/repeat-2'
SCOPES={
 'semver-index-protocol-multi/ariadne_full/repeat-1':['command-30','command-52'],
 'semver-index-protocol-multi/ariadne_no_objective_completion/repeat-2':['command-29'],
}
LABELS={SEMVER_REPORT,FATIH,*SCOPES}

def tool_ref(rec):
    return {**{k:rec[k] for k in ['session_id','turn_id','call_id']},'scope':rec['scope_hint']}

def repair(src,label):
    report=src.report;byid={a['attempt_id']:a for a in report['stage_attempts']};records={r['call_id']:r for r in src.records};details=[];changes=collections.Counter()
    for aid in SCOPES.get(label,[]):
        a=byid[aid];ids=a['parameters']['component_call_ids'];covered=set()
        for cid in ids:
            tags,commands=M.required_unit(records[cid],report['run']['case_id']);assert commands and M.actual_exit(src,records[cid],'python')==0;covered|=tags
        assert {'pytest','tests/test_index.py','tests/test_compare.py'}<=covered and 'pytest_all' not in covered
        old=a['parameters']['covered_test_commands'];a['parameters']['covered_test_commands']=sorted(covered)
        details.append(dict(attempt_id=aid,previous_scope=old,scope=sorted(covered),component_call_ids=ids,evidence=[e for cid in ids for e in src.refs(records[cid])]))
        changes['test_scope_labels_corrected']+=1
    if label==SEMVER_REPORT:
        a=byid['command-70'];old=copy.deepcopy(a);rec=records[a['parameters']['tool_event_ref']['call_id']]
        assert not P.is_test_command(rec) and not M.required_unit(rec,report['run']['case_id'])[1]
        a['stage']='ci.test_report';a['parameters'].pop('component_call_ids',None);a['parameters'].pop('covered_test_commands',None);a['parameters']['actual_scope']='report_processing';a['parameters']['original_stage_label']='ci.unit_test'
        a['reason']='本次只查询pytest版本并读取既有测试、覆盖率报告，保留辅助动作成功事实，不作为本轮实际单测执行或完成时间。'
        details.append(dict(attempt_id=a['attempt_id'],previous_stage=old['stage'],stage=a['stage'],evidence=src.refs(rec)));changes['report_calls_reclassified']+=1
        rec=records['call_iqxh64ldpdfsz4bzgpy7kvec'];d=next(d for d in report['deliveries'] if d['delivery_id']=='candidate-audit')
        binding=src.root/'collection/verification/data-correctness-repair/candidate-bindings.json';src.bindings={x['delivery_id']:x for x in P.C.obj(binding)['bindings']}
        tags,commands=M.required_unit(rec,report['run']['case_id']);bound,refs=M.stable_source(src,d,rec)
        assert bound and {'pytest','tests/test_index.py','tests/test_compare.py'}<=tags and M.actual_exit(src,rec,'python')==0
        actual=next(a for a in report['stage_attempts'] if (a['parameters'].get('tool_event_ref') or {}).get('call_id')==rec['call_id']);actual.update(stage='ci.unit_test',status='passed',source_snapshot=d['source_snapshot'],submitted_at=rec['submitted_at'],result_observed_at=rec['result_observed_at'],started_at=None,finished_at=None)
        actual['parameters'].update(tool_event_ref=tool_ref(rec),component_call_ids=[rec['call_id']],covered_test_commands=sorted(tags),actual_scope='same_delivery_and_source',actual_execution_layer='actual_tool_invocation')
        if rec['scope_hint']=='stage_command' and not rec['conflicts']:actual['started_at']=rec['started_at'];actual['finished_at']=rec['finished_at']
        actual['reason']='本轮原始调用实际执行规定的test_index与test_compare测试并通过，源快照与本轮候选匹配；采用真实调用及观察时间，不用后续报告读取代替。'
        P.add_evidence(actual,src.refs(rec)+refs);changes['real_unit_execution_reassociated']+=1
        details.append(dict(attempt_id=actual['attempt_id'],stage=actual['stage'],scope=sorted(tags),component_call_ids=[rec['call_id']],result_observed_at=rec['result_observed_at'],evidence=src.refs(rec)+refs))
    if label==FATIH:
        for aid in ['local-07-ci-unit_test-033','local-08-ci-unit_test-036']:
            a=byid[aid];rec=records[a['parameters']['tool_event_ref']['call_id']]
            assert not P.is_test_command(rec) and '-list' in rec['command']
            a['stage']='ci.test_discovery';a['parameters']['original_stage_label']='ci.unit_test';a['parameters']['test_scope']='discovery_only';a['parameters']['execution_kind']='test_listing'
            if 'test_self_result_excerpt' in a['parameters']:a['parameters']['listing_result_excerpt']=a['parameters'].pop('test_self_result_excerpt')
            a['parameters'].pop('actual_test_result',None)
            a['reason']='本次go test -list仅列举测试/示例名称，未执行单测；保留实际发现动作及其结果，不作为ci.unit_test完成证据。'
            details.append(dict(attempt_id=aid,stage=a['stage'],evidence=src.refs(rec)));changes['list_calls_reclassified']+=1
        a=byid['local-07-ci-unit_test-032'];rec=records[a['parameters']['tool_event_ref']['call_id']];text=src.output_text(rec)
        assert rec['exit_code']==0 and 'PASS lines: 0' in text and 'FAIL lines: 0' in text and '=== RUN' in text
        before=a['status'];a['status']='unknown';a['parameters']['actual_test_result']='unknown';a['parameters']['native_test_terminal_known']=False;a['parameters']['native_tool_exit_code']=0;a['parameters']['test_scope']='full_suite_filtered_output';a['parameters'].pop('prescribed_plain_command',None)
        a['reason']='本次确实执行go test，但过滤表达式遗漏PASS/FAIL终态行，原输出只有RUN统计且未保留测试自身退出码；工具容器退出0和PASS计数0均不能证明本次测试通过或失败，记unknown，不用其他尝试回填。'
        details.append(dict(attempt_id=a['attempt_id'],previous_status=before,status='unknown',evidence=src.refs(rec)));changes['unsupported_failure_changed_to_unknown']+=1
    return changes,details

def one(job):
    root=job.root;c=root/'collection';audit=AUDIT/'runs'/job.label;lock=P.BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX);marker=P.C.obj(c/'success.json')
        if (marker.get('manual_unit_command_repair') or {}).get('version')==VERSION:return P.C.obj(audit/'result.json')
        audit.mkdir(parents=True,exist_ok=True);saved={p:p.read_bytes() for p in [c/'collected.json',c/'success.json',c/'verification/candidate.json']};proof=root/PROOF;proof.mkdir(exist_ok=False)
        for p,content in saved.items():dest=audit/'before'/p.relative_to(c);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(content)
        try:
            r=copy.deepcopy(P.C.obj(c/'collected.json'));src=P.Sources(root,r);changes,details=repair(src,job.label);F.deliveries(src,changes);r['summary'].update(P.calculated_summary(r));P.write_json(proof/'facts.json',dict(version=VERSION,changes=dict(changes),records=details,checked_at=P.utc()));candidate=proof/'candidate.json';P.write_json(candidate,r)
            P.C.read_candidate(candidate,c/'verification',P.C.make_validator(P.C.obj(root/'case_snapshot/evaluation/collected.schema.json')),P.C.execution_manifest(job)['run'],P.C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),P.C.obj(root/'case_snapshot/evaluation/scoring.json'),root,event_index=src.index)
            P.write_json(c/'collected.json',r);P.write_json(c/'verification/candidate.json',r);marker.update(sha256=P.file_signature(c/'collected.json'),verification_signature=P.tree_signature(c/'verification'));marker['manual_unit_command_repair']=dict(version=VERSION,checked_at=P.utc(),audit_dir=str(audit),changes=dict(changes));P.write_json(c/'success.json',marker);P.read_inputs(job,c/'success.json')
            row=dict(label=job.label,status='repaired',changes=dict(changes),sha256=marker['sha256'],verification_signature=marker['verification_signature'],source_unchanged=True);P.write_json(audit/'result.json',row);return row
        except Exception as error:
            for p,content in saved.items():p.write_bytes(content)
            shutil.rmtree(proof);row=dict(label=job.label,status='failed',error=str(error));P.write_json(audit/'result.json',row);return row

if __name__=='__main__':
    jobs=[j for j in P.C.discover(P.BATCH)[0] if j.label in LABELS];AUDIT.mkdir(exist_ok=True);rows=[]
    with P.batch_lock(P.BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=2) as pool:
            for job in jobs:P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.started',occurred_at=P.utc(),label=job.label,repair_version=VERSION))
            for future in as_completed([pool.submit(one,j) for j in jobs]):
                row=future.result();rows.append(row);P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.ended',occurred_at=P.utc(),repair_version=VERSION,**row));P.write_json(AUDIT/'validation.json',rows);print(json.dumps(row,ensure_ascii=False),flush=True)
    summary=dict(total=len(rows),statuses=dict(collections.Counter(x['status'] for x in rows)),changes=dict(sum((collections.Counter(x.get('changes',{})) for x in rows),collections.Counter())))
    P.write_json(AUDIT/'summary.json',summary);print('SUMMARY',json.dumps(summary,ensure_ascii=False))
