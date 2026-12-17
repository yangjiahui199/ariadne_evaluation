"""Restore real build/review actions overwritten by runtime UT grouping."""
import collections,copy,fcntl,hashlib,json,shutil,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent))
import followup as F
P=F.P;M=F.M;VERSION='data-correctness-stage-labels.v5'
AUDIT=P.AUDIT/'stage-labels-v5';PROOF=Path('collection/verification/stage-labels-v5')

def original_report(root):
    path=P.AUDIT/'runs'/'/'.join(root.parts[-3:])/'original/collected.json'
    return P.C.obj(path) if path.exists() else None

def targets(root,report,index,original):
    old={a['attempt_id']:a for a in original['stage_attempts']} if original else {};records={r['call_id']:r for r in index['records']};out=[]
    for a in report['stage_attempts']:
        b=old.get(a['attempt_id']);ref=a['parameters'].get('tool_event_ref') or {};rec=records.get(ref.get('call_id'))
        if not b or not rec or a['stage'] not in ['ci.unit_test','ci.unit_test.component'] or b['stage'] not in ['ci.local_compile','ci.review.action']:continue
        actual=P.is_build_command(rec) if b['stage']=='ci.local_compile' else any(Path(c[0]).name=='git' and any(k in c for k in ['diff','status','show']) for c in P.actual_commands(rec.get('command') or ''))
        if actual:out.append((a,b,rec))
    return out

def repair(src,original):
    report=src.report;work=targets(src.root,report,src.index,original);blocked={a['attempt_id'] for a,b,r in work};records={r['call_id']:r for r in src.records};moves={};restored=[];units=[];changes=collections.Counter()
    frozen=copy.deepcopy(report['stage_attempts']);original_order={a['attempt_id']:i for i,a in enumerate(original['stage_attempts'])};ds={d['delivery_id']:d for d in report['deliveries']}
    for a,b,rec in work:
        assert a['status']==b['status']=='passed'
        previous=copy.deepcopy(a);aid=a['attempt_id'];ref=a['parameters']['tool_event_ref']
        if previous['stage']=='ci.unit_test':
            eligible=[c for c in frozen if c['attempt_id'] not in blocked and c['stage'] in ['ci.unit_test','ci.unit_test.component'] and c['status']=='passed' and (c['parameters'].get('tool_event_ref') or {}).get('call_id')==ref['call_id'] and (c['parameters'].get('tool_event_ref') or {}).get('session_id')==ref['session_id']]
            assert eligible,(aid,'no original successful test record')
            chosen=max(eligible,key=lambda c:original_order.get(c['attempt_id'],-1));tid=chosen['attempt_id'];target=next(c for c in report['stage_attempts'] if c['attempt_id']==tid)
            unit=copy.deepcopy(previous);unit['attempt_id']=tid;unit['parameters']['previous_wrong_unit_attempt_id']=aid
            tags=set()
            for cid in unit['parameters'].get('component_call_ids',[]):
                assert cid in records;coverage,commands=M.required_unit(records[cid],report['run']['case_id']);tags|=coverage
            if tags:
                if sorted(tags)!=unit['parameters'].get('covered_test_commands'):changes['unit_scope_metadata_refreshed']+=1
                unit['parameters']['covered_test_commands']=sorted(tags)
            unit['reason']+=' 原构建/review动作已恢复；本条使用同一次调用原有的真实测试尝试ID，候选和已确认测试结果、观察时间保持。'
            target.clear();target.update(unit);moves[aid]=tid;units.append(dict(previous_wrong_attempt_id=aid,unit_attempt_id=tid,tool_event_ref=copy.deepcopy(ref),component_call_ids=unit['parameters'].get('component_call_ids',[]),source_snapshot=unit['source_snapshot'],result_observed_at=unit['result_observed_at']))
            changes['unit_groups_reassociated']+=1
        action=copy.deepcopy(b)
        # Keep the already verified source identity; raw tool timing belongs to
        # this invocation and is never inferred from another stage or retry.
        action['source_snapshot']=previous['source_snapshot'];action['submitted_at']=rec['submitted_at'];action['result_observed_at']=rec['result_observed_at'];action['started_at']=action['finished_at']=None
        if rec['scope_hint']=='stage_command' and not rec['conflicts']:action['started_at']=rec['started_at'];action['finished_at']=rec['finished_at']
        action['parameters']['tool_event_ref']={**{k:rec[k] for k in ['session_id','turn_id','call_id']},'scope':rec['scope_hint']};action['parameters']['command']=rec['command'];action['parameters']['actual_execution_layer']='actual_tool_invocation';action['parameters']['native_tool_exit_code']=rec['exit_code']
        action['reason']='恢复被UT聚合覆盖的原始'+('本地构建' if b['stage']=='ci.local_compile' else 'review动作')+'；同一调用中的实际测试独立保留，不把本动作重复计为测试。保留原已确认结果，组合命令的子阶段精确起止未归档时为null。'
        action['evidence']=src.refs(rec)
        for e in previous['evidence']:
            if 'call_id=' not in e['locator'] or 'call_id='+rec['call_id'] in e['locator']:P.add_evidence(action,[e])
        binding=src.root/'collection/verification/data-correctness-repair/candidate-bindings.json'
        if binding.exists() and action['source_snapshot']:
            P.add_evidence(action,[P.evidence(str(binding.relative_to(src.root)),'$.bindings','沿用已核实的候选内容及源码scope；本次修复不改变源码身份','collector')])
        a.clear();a.update(action);restored.append(dict(attempt_id=aid,previous_stage=previous['stage'],restored_stage=action['stage'],status=action['status'],source_snapshot=action['source_snapshot'],tool_event_ref=action['parameters']['tool_event_ref'],original_action=b,raw_output_excerpt=src.output_text(rec)[-2000:],evidence=src.refs(rec)))
        changes['build_actions_restored' if b['stage']=='ci.local_compile' else 'review_actions_restored']+=1
    for a in report['stage_attempts']:
        params=a['parameters']
        for key in ['runtime_unit_attempt_ids','unit_test_attempt_ids','local_unit_test_attempt_ids']:
            if isinstance(params.get(key),list):
                before=params[key];params[key]=list(dict.fromkeys(moves.get(x,x) for x in before));changes['unit_support_references_updated']+=params[key]!=before
        for key in ['unit_test_attempt_id','local_unit_test_attempt_id']:
            if isinstance(params.get(key),str) and params[key] in moves:params[key]=moves[params[key]];changes['unit_support_references_updated']+=1
        if a['stage']=='ci.functional_test' and isinstance(params.get('local_business_component_attempt_ids'),list):
            before=params['local_business_component_attempt_ids'];params['local_business_component_attempt_ids']=list(dict.fromkeys(moves.get(x,x) for x in before));changes['unit_support_references_updated']+=before!=params['local_business_component_attempt_ids']
    for d in report['deliveries']:
        for ref in d['stage_refs']:
            if ref['use']=='reused' and ref['attempt_id'] in moves:ref['attempt_id']=moves[ref['attempt_id']];changes['reused_unit_references_updated']+=1
        seen={};dedup=[]
        for ref in d['stage_refs']:
            if ref['attempt_id'] not in seen:seen[ref['attempt_id']]=ref;dedup.append(ref)
            else:
                prior=seen[ref['attempt_id']]
                for e in ref['evidence']:
                    if e not in prior['evidence']:prior['evidence'].append(e)
        d['stage_refs']=dedup
    F.deliveries(src,changes)
    return changes,restored,units

def one(job):
    root=job.root;c=root/'collection';audit=AUDIT/'runs'/job.label;lock=P.BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX);marker=P.C.obj(c/'success.json')
        if (marker.get('manual_stage_label_repair') or {}).get('version')==VERSION:return P.C.obj(audit/'result.json')
        audit.mkdir(parents=True,exist_ok=True);saved={p:p.read_bytes() for p in [c/'collected.json',c/'success.json',c/'verification/candidate.json']};proof=root/PROOF;proof.mkdir(exist_ok=False)
        for p,content in saved.items():dest=audit/'before'/p.relative_to(c);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(content)
        try:
            r=copy.deepcopy(P.C.obj(c/'collected.json'));src=P.Sources(root,r);changes,actions,units=repair(src,original_report(root));assert actions
            r['summary'].update(P.calculated_summary(r));P.write_json(proof/'facts.json',dict(version=VERSION,changes={k:v for k,v in changes.items() if v},restored_actions=actions,unit_moves=units,checked_at=P.utc()));candidate=proof/'candidate.json';P.write_json(candidate,r)
            P.C.read_candidate(candidate,c/'verification',P.C.make_validator(P.C.obj(root/'case_snapshot/evaluation/collected.schema.json')),P.C.execution_manifest(job)['run'],P.C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),P.C.obj(root/'case_snapshot/evaluation/scoring.json'),root,event_index=src.index)
            P.write_json(c/'collected.json',r);P.write_json(c/'verification/candidate.json',r);marker.update(sha256=P.file_signature(c/'collected.json'),verification_signature=P.tree_signature(c/'verification'));marker['manual_stage_label_repair']=dict(version=VERSION,checked_at=P.utc(),audit_dir=str(audit),changes={k:v for k,v in changes.items() if v});P.write_json(c/'success.json',marker);P.read_inputs(job,c/'success.json')
            row=dict(label=job.label,status='repaired',changes=marker['manual_stage_label_repair']['changes'],sha256=marker['sha256'],verification_signature=marker['verification_signature'],source_unchanged=True);P.write_json(audit/'result.json',row);return row
        except Exception as error:
            for p,content in saved.items():p.write_bytes(content)
            shutil.rmtree(proof);row=dict(label=job.label,status='failed',error=str(error));P.write_json(audit/'result.json',row);return row

def relevant(job):
    root=job.root;marker=P.C.obj(root/'collection/success.json')
    if (marker.get('manual_stage_label_repair') or {}).get('version')==VERSION:return True
    return bool(targets(root,P.C.obj(root/'collection/collected.json'),P.C.obj(root/'collection/tool-events.json'),original_report(root)))

if __name__=='__main__':
    jobs=[j for j in P.C.discover(P.BATCH)[0] if relevant(j)];AUDIT.mkdir(exist_ok=True)
    if '--pilot' in sys.argv:jobs=[j for j in jobs if j.label in ['jp-jsonl-history-multi-turn/ariadne_no_objective_completion/repeat-1','pygments-kotlin-companion-multi/ariadne_skill_only/repeat-1','mapstructure-tagged-pointer-map-multi/ariadne_skill_only/repeat-1']]
    rows=[]
    with P.batch_lock(P.BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=3) as pool:
            for job in jobs:P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.started',occurred_at=P.utc(),label=job.label,repair_version=VERSION))
            for future in as_completed([pool.submit(one,j) for j in jobs]):
                row=future.result();rows.append(row);P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.ended',occurred_at=P.utc(),repair_version=VERSION,**row));P.write_json(AUDIT/('pilot.json' if '--pilot' in sys.argv else 'validation.json'),rows);print(json.dumps(row,ensure_ascii=False),flush=True)
    summary=dict(total=len(rows),statuses=dict(collections.Counter(x['status'] for x in rows)),changes=dict(sum((collections.Counter(x.get('changes',{})) for x in rows),collections.Counter())))
    P.write_json(AUDIT/('pilot-summary.json' if '--pilot' in sys.argv else 'summary.json'),summary);print('SUMMARY',json.dumps(summary,ensure_ascii=False))
