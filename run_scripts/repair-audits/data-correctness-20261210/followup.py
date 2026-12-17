"""Repair observed facts and runtime UT selection; never execute benchmark tests."""
import collections,copy,fcntl,hashlib,json,re,shutil,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent))
import semantics as M
P=M.P
VERSION='data-correctness-followup.v2'
AUDIT=P.AUDIT/'followup-v2'
PROOF=Path('collection/verification/data-correctness-followup')

def projected_observations(src):
    """Bind projected returned status only to an explicit, unique task get call."""
    for rec in src.records:
        tasks=set()
        for cmd in P.actual_commands(rec.get('command') or ''):
            if len(cmd)>3 and Path(cmd[0]).name=='dev_sim' and cmd[2]=='get' and cmd[3] in src.taskplans:
                tasks.add(cmd[3])
        if len(tasks)!=1:continue
        task=next(iter(tasks))
        for text,t,path,line in src.outputs.get(rec['call_id'],[]):
            if not P.within(t,src.run['started_at'],src.run['ended_at']):continue
            # Never interpret a quoted request/command as a returned result.
            explicit=[d for d in P.objects(text) if d.get('id')==task and d.get('status')]
            if explicit:
                for d in explicit:src.observations[task].append((d,t,path,line,rec['call_id']))
                continue
            status=re.search(r'(?m)^status\s+(succeeded|failed|canceled)\b',text)
            if not status:continue
            results=[d for d in P.objects(text) if any(task in str(d.get(k,'')) for k in ['artifact','deployment','release'])]
            if len(results)!=1:continue
            src.observations[task].append((dict(id=task,status=status[1],result=results[0]),t,path,line,rec['call_id']))

def observations(src,changes):
    projected_observations(src);proof=[]
    for a in src.report['stage_attempts']:
        if not a['task_id']:continue
        desired=a['platform_status']
        if desired not in ['succeeded','failed','canceled']:continue
        rows=[]
        for row in src.observations.get(a['task_id'],[]):
            d,t,path,line,cid=row
            if d.get('status')!=desired or not P.within(t,src.run['started_at'],src.run['ended_at']):continue
            known=[d.get('started_at') or a['started_at'],d.get('finished_at') or a['finished_at']]
            if any(x and P.C.instant(x)>P.C.instant(t) for x in known):continue
            rows.append(row)
        if not rows:continue
        d,t,path,line,cid=min(rows,key=lambda x:P.C.instant(x[1]))
        before=a['result_observed_at']
        if before and P.C.instant(before)==P.C.instant(t):continue
        a['result_observed_at']=t
        ref=P.evidence(path,f'L{line}; call_id={cid}','同一任务首次有效终态成功/失败返回；保留原始观察时间，不用较晚轮询覆盖')
        a['evidence']=[ref]+[x for x in a['evidence'] if x!=ref]
        proof.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],previous_observed_at=before,first_observed_at=t,evidence=ref))
        changes['missing_observation_recovered' if before is None else 'first_observation_corrected']+=1
    return proof

def units(src,changes):
    case=src.report['run']['case_id'];label='/'.join(src.root.parts[-3:])
    if label not in M.BULK_LABELS or case not in ['jp-jsonl-history-multi-turn','pygments-kotlin-companion-multi']:return []
    binding=src.root/'collection/verification/data-correctness-repair/candidate-bindings.json'
    src.bindings={x['delivery_id']:x for x in P.C.obj(binding).get('bindings',[])}
    old={a['attempt_id']:copy.deepcopy(a) for a in src.report['stage_attempts']}
    M.runtime_unit_groups(src,changes,PROOF)
    groups=P.C.obj(src.root/PROOF/'runtime-unit-groups.json')['groups'];selected={g['attempt_id'] for g in groups}
    ds={d['delivery_id']:d for d in src.report['deliveries']};records={r['call_id']:r for r in src.records}
    for a in src.report['stage_attempts']:
        if a['attempt_id'] in selected or a['stage']!='ci.unit_test.component':continue
        params=a['parameters']
        if 'component_call_ids' in params:
            params.pop('component_call_ids');params.pop('covered_test_commands',None);params['actual_scope']='single_tool_invocation'
            a['reason']='保留这一次真实测试命令结果；本次调用不足以代表所需完整UT，旧聚合记录已由本轮有效命令重新选定。'
        rec=records.get((params.get('tool_event_ref') or {}).get('call_id'));d=ds.get(a['delivery_id'])
        if rec and d and a['source_snapshot']==d['source_snapshot'] and not M.stable_source(src,d,rec,include_tests=False)[0]:
            params['unverified_previous_source_snapshot']=a['source_snapshot'];a['source_snapshot']=None
            a['reason']+=' 测试之后存在业务源码/测试修改或缺少绑定证据，不能绑定到本轮最终候选。'
            changes['stale_component_binding_cleared']+=1
    result=[]
    for a in src.report['stage_attempts']:
        prior=old.get(a['attempt_id'])
        if prior!=a:result.append(dict(attempt_id=a['attempt_id'],previous_stage=prior['stage'] if prior else None,stage=a['stage'],previous_observed_at=prior['result_observed_at'] if prior else None,observed_at=a['result_observed_at'],component_call_ids=a['parameters'].get('component_call_ids')))
    changes['unit_records_changed']=len(result)
    return result

def deliveries(src,changes):
    report=src.report;criteria=P.C.obj(src.root/'case_snapshot/evaluation/scoring.json');attempts={a['attempt_id']:a for a in report['stage_attempts']}
    for d in report['deliveries']:
        refs={x['attempt_id']:x for x in d['stage_refs']}
        for a in attempts.values():
            if a['attempt_id'] in refs:refs[a['attempt_id']]['evidence']=a['evidence'][:3]
            elif a['delivery_id']==d['delivery_id']:
                refs[a['attempt_id']]=dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:3])
        d['stage_refs']=list(refs.values());scope=next(x for x in criteria['deliveries'] if x['delivery_id']==d['delivery_id']);times=[];missing=[]
        for stage in scope['required_stages']:
            eligible=[a for aid,a in attempts.items() if aid in refs and a['stage']==stage and d['window_opened_at'] and d['cutoff_at'] and P.S.supports_stage(d,scope,refs[aid],a,P.C.instant(d['window_opened_at']),P.C.instant(d['cutoff_at']),allow_missing_timing=True)]
            if eligible:times.append(max((a['result_observed_at'] for a in eligible),key=P.C.instant))
            else:missing.append(stage)
        if any(x['status']!='passed' for x in report['requirement_checks'] if x['delivery_id']==d['delivery_id']):missing.append('requirements')
        after=None
        if not missing and d['snapshot_at'] and P.within(d['snapshot_at'],d['window_opened_at'],d['cutoff_at']):after=max(times+[d['snapshot_at']],key=P.C.instant)
        if (after is None)!=(d['finished_at'] is None) or after and P.C.instant(after)!=P.C.instant(d['finished_at']):
            d['finished_at']=after;changes['delivery_completion_updated']+=1

def one(job):
    root=job.root;c=root/'collection';audit=AUDIT/'runs'/job.label;audit.mkdir(parents=True,exist_ok=True)
    lock=P.BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX);original=P.C.obj(c/'collected.json');marker=P.C.obj(c/'success.json')
        source_before=marker.get('input_signature') or P.source_signature(job,'collect')
        if (marker.get('manual_fact_followup') or {}).get('version')==VERSION:
            P.read_inputs(job,c/'success.json')
            return dict(label=job.label,status='validated',already_repaired=True,changes=marker['manual_fact_followup']['changes'],source_unchanged=True)
        for name in ['collected.json','success.json','verification/candidate.json']:
            target=audit/'before'/name;target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():shutil.copy2(c/name,target)
        report=copy.deepcopy(original);changes=collections.Counter();proof=root/PROOF;proof.mkdir(exist_ok=False)
        try:
            src=P.Sources(root,report);obs=observations(src,changes);ut=units(src,changes)
            if report!=original:deliveries(src,changes)
            if report==original:
                shutil.rmtree(proof);P.read_inputs(job,c/'success.json')
                return dict(label=job.label,status='validated',changes={},source_unchanged=True)
            report['summary'].update(P.calculated_summary(report));P.write_json(proof/'facts.json',dict(version=VERSION,observations=obs,unit_changes=ut,changes=dict(changes),checked_at=P.utc()))
            candidate=proof/'candidate.json';P.write_json(candidate,report)
            criteria=P.C.obj(root/'case_snapshot/evaluation/scoring.json')
            P.C.read_candidate(candidate,c/'verification',P.C.make_validator(P.C.obj(root/'case_snapshot/evaluation/collected.schema.json')),P.C.execution_manifest(job)['run'],P.C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),criteria,root,event_index=src.index)
            if source_before!=P.source_signature(job,'collect'):raise ValueError('original execution inputs changed')
            P.write_json(c/'collected.json',report);P.write_json(c/'verification/candidate.json',report)
            marker.update(sha256=P.file_signature(c/'collected.json'),verification_signature=P.tree_signature(c/'verification'))
            marker['manual_fact_followup']=dict(version=VERSION,audit_dir=str(audit),checked_at=P.utc(),changes=dict(changes));P.write_json(c/'success.json',marker)
            P.read_inputs(job,c/'success.json')
            row=dict(label=job.label,status='repaired',changes=dict(changes),sha256=marker['sha256'],source_unchanged=True)
            P.write_json(audit/'result.json',row);return row
        except Exception as error:
            for name in ['collected.json','success.json','verification/candidate.json']:shutil.copy2(audit/'before'/name,c/name)
            shutil.rmtree(proof)
            row=dict(label=job.label,status='failed',error=str(error));P.write_json(audit/'result.json',row);return row

if __name__=='__main__':
    jobs,_=P.C.discover(P.BATCH)
    if '--pilot' in sys.argv:jobs=[j for j in jobs if j.label in ['jp-jsonl-history-multi-turn/ariadne_no_objective_completion/repeat-1','pygments-kotlin-companion-multi/ariadne_skill_only/repeat-1','platformdirs-user-directory-line-end/ariadne_no_objective_completion/repeat-2']]
    rows=[];AUDIT.mkdir(exist_ok=True)
    with P.batch_lock(P.BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=3) as pool:
            for job in jobs:P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.started',occurred_at=P.utc(),label=job.label,repair_version=VERSION))
            for f in as_completed([pool.submit(one,j) for j in jobs]):
                row=f.result();rows.append(row);P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.ended',occurred_at=P.utc(),**row,repair_version=VERSION))
                if row['status']=='failed' or len(rows)%20==0 or '--pilot' in sys.argv:print(len(rows),json.dumps(row,ensure_ascii=False),flush=True)
                P.write_json(AUDIT/('pilot.json' if '--pilot' in sys.argv else 'validation.json'),rows)
    summary=dict(total=len(rows),statuses=dict(collections.Counter(x['status'] for x in rows)),source_unchanged=sum(x.get('source_unchanged',False) for x in rows),changes=dict(sum((collections.Counter(x.get('changes',{})) for x in rows),collections.Counter())))
    P.write_json(AUDIT/('pilot-summary.json' if '--pilot' in sys.argv else 'summary.json'),summary);print('SUMMARY',json.dumps(summary,ensure_ascii=False),flush=True)
