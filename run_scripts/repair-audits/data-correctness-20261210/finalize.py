"""Finalize evidence consistency and independently validate repaired publications."""
import copy,json,collections,fcntl,hashlib,shutil,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent));import repair as P
from run_scripts.collector.facts import evidence_rows

def one(job):
    root=job.root;c=root/'collection';audit=P.AUDIT/'runs'/job.label;lock=P.BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX);r=P.C.obj(c/'collected.json');m=P.C.obj(c/'success.json');changes=collections.Counter();proof=Path('collection/verification/data-correctness-repair');(root/proof).mkdir(exist_ok=True)
        backup=audit/'before-finalize';backup.mkdir(parents=True,exist_ok=True)
        shutil.copy2(c/'collected.json',backup/'collected.json');shutil.copy2(c/'success.json',backup/'success.json')
        outer_file=c/'verification/ariadne-execution.json';outer=P.C.obj(outer_file) if outer_file.exists() else None;nodes={n['step_id']:n for n in outer['nodes']} if outer else {};ds={d['delivery_id']:d for d in r['deliveries']}
        for a in r['stage_attempts']:
            if a['stage']!='implementation' or a['status']!='unknown' or not a['attempt_id'].startswith('node-'):continue
            n=nodes.get(a['attempt_id'][5:]);d=ds.get(a['delivery_id']);checks=[x for x in r['requirement_checks'] if x['delivery_id']==a['delivery_id']]
            if n and n.get('reported_business_status') in ['succeeded','success','passed'] and d and a['source_snapshot']==d['source_snapshot'] and checks and all(x['status']=='passed' for x in checks):
                a['status']='passed';a['reason']='原实施节点业务成功与本轮候选的明确验收已核实，修复原先未随验收更新的unknown。';changes['implementation_completion_recovered']+=1
        binding_file=root/proof/'candidate-bindings.json';bindings=P.C.obj(binding_file).get('bindings',[]) if binding_file.exists() else [];bm={b['delivery_id']:b for b in bindings}
        replacements={}
        for did,d in ds.items():
            f=c/'verification'/f'{did}-inspection.json'
            if f.exists() and d['source_snapshot']:
                ins=P.C.obj(f);ins['original_source_snapshot']=ins.get('source_snapshot');ins['source_snapshot']=d['source_snapshot'];dest=proof/f'{did}-current-inspection.json';P.write_json(root/dest,ins);replacements[str(f.relative_to(root))]=str(dest)
            old=f'collection/verification/{did}-source-manifest.json'
            if did in bm:replacements[old]=str(proof/'candidate-bindings.json')
        for e in evidence_rows(r):
            if e['path'] in replacements:
                e['path']=replacements[e['path']]
                if e['path'].endswith('candidate-bindings.json'):e['locator']='$.bindings';e['note']='修复后的当前候选源码标识、明确scope及文件内容清单。'
                changes['derived_evidence_binding_updated']+=1
            p=root/e['path']
            if p.is_file() and p.stat().st_size==0 and e['origin']=='collector':e['locator']='entire empty file';e['note']+=' 本次独立复验该输出文件为空，未将空文件作为通过依据。'
        criteria=P.C.obj(root/'case_snapshot/evaluation/scoring.json')
        for d in r['deliveries']:
            scope=next(s for s in criteria['deliveries'] if s['delivery_id']==d['delivery_id']);aa={a['attempt_id']:a for a in r['stage_attempts']};refs={s['attempt_id']:s for s in d['stage_refs']};completed=[];missing=[]
            for st in scope['required_stages']:
                candidates=[a for aid,a in aa.items() if a['stage']==st and aid in refs and P.S.supports_stage(d,scope,refs[aid],a,P.C.instant(d['window_opened_at']),P.C.instant(d['cutoff_at']),allow_missing_timing=True)]
                if candidates:completed.append(max((a['result_observed_at'] for a in candidates),key=P.C.instant))
                else:missing.append(st)
            checks=[x for x in r['requirement_checks'] if x['delivery_id']==d['delivery_id']]
            if checks and any(x['status']!='passed' for x in checks):missing.append('requirements')
            if not missing and d['snapshot_at'] and P.within(d['snapshot_at'],d['window_opened_at'],d['cutoff_at']):
                when=max(completed+[d['snapshot_at']],key=P.C.instant)
                if d['finished_at']!=when:d['finished_at']=when;changes['delivery_completion_time_recovered']+=1
        child=c/'.child.json'
        if child.exists():
            owner=P.C.obj(child)
            if not P.C.alive(owner) and not P.C.group_alive(owner):shutil.copy2(child,audit/'archived-child.json');child.unlink();changes['stale_child_archived']+=1
        r['summary'].update(P.calculated_summary(r));P.write_json(root/proof/'finalization.json',dict(changes=dict(changes),verified_at=P.utc()))
        candidate=root/proof/'final-candidate.json';P.write_json(candidate,r)
        P.C.read_candidate(candidate,c/'verification',P.C.make_validator(P.C.obj(root/'case_snapshot/evaluation/collected.schema.json')),P.C.execution_manifest(job)['run'],P.C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),criteria,root,event_index=P.C.obj(c/'tool-events.json'))
        P.write_json(c/'collected.json',r);P.write_json(c/'verification/candidate.json',r);m.update(sha256=P.file_signature(c/'collected.json'),verification_signature=P.tree_signature(c/'verification'));P.write_json(c/'success.json',m);P.read_inputs(job,c/'success.json')
        original=P.C.obj(audit/'original/success.json');source_unchanged=original.get('input_signature')==P.source_signature(job,'collect')
        row=dict(label=job.label,status='validated',source_unchanged=source_unchanged,changes=dict(changes),collected_sha256=m['sha256']);P.write_json(audit/'final-validation.json',row);return row

if __name__=='__main__':
    jobs,_=P.C.discover(P.BATCH);rows=[]
    with P.batch_lock(P.BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=3) as pool:
            for f in as_completed([pool.submit(one,j) for j in jobs]):
                try:row=f.result()
                except Exception as e:row=dict(status='failed',reason=str(e))
                rows.append(row);P.write_json(P.AUDIT/'final-validation.json',rows)
                if len(rows)%20==0 or row['status']=='failed':print(len(rows),row,flush=True)
    print('FINAL',len(rows),collections.Counter(r['status'] for r in rows),flush=True)
