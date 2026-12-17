"""Check repaired artifacts and refresh the current audit manifests."""
import collections,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import followup as F
P=F.P;A=F.AUDIT;B=P.BATCH
rows=P.C.obj(A/'summary.json')
assert rows['total']==200 and rows['source_unchanged']==200 and not rows['statuses'].get('failed')
validation=json.loads((A/'validation.json').read_text());assert len(validation)==200
checks=collections.Counter();native=collections.defaultdict(dict);current=[];runs=[];status_changes=[];unit_errors=[]
direct_before=direct_after=0
for f in sorted(B.glob('*/*/repeat-*/collection/collected.json')):
    root=f.parents[1];label=str(root.relative_to(B));r=P.C.obj(f);m=P.C.obj(f.parent/'success.json');sha=hashlib.sha256(f.read_bytes()).hexdigest()
    assert m['sha256']==sha and P.C.obj(f.parent/'verification/candidate.json')==r
    assert m['tool_events_sha256']==P.file_signature(f.parent/'tool-events.json')
    checks['artifacts_verified']+=1
    aa={a['attempt_id']:a for a in r['stage_attempts']};checks['requirements']+=len(r['requirement_checks'])
    for a in aa.values():assert not a['attempt_id'].startswith('runtime-unit-')
    before=A/'runs'/label/'before/collected.json'
    if before.exists():
        old=P.C.obj(before)
        for key in ['run','messages','requirement_checks','model_usage','ab_cd_wait_traces','completion_interceptions']:assert old.get(key)==r.get(key),(label,key)
        assert old['summary']['total_tokens']==r['summary']['total_tokens']
        for old_a in old['stage_attempts']:
            assert old_a['attempt_id'] in aa
            new=aa[old_a['attempt_id']]
            if old_a['status']=='failed':assert new['status']=='failed'
            if old_a['status']!=new['status']:status_changes.append(dict(label=label,attempt_id=new['attempt_id'],stage=new['stage'],before=old_a['status'],after=new['status']))
    if (f.parent/'verification/direct-collection-provenance.json').exists():
        direct_after+=sum(d['finished_at'] is not None for d in r['deliveries'])
        if before.exists():direct_before+=sum(d['finished_at'] is not None for d in old['deliveries'])
    proof=root/F.PROOF/'facts.json'
    if proof.exists():
        for x in P.C.obj(proof)['observations']:
            assert P.C.instant(aa[x['attempt_id']]['result_observed_at'])==P.C.instant(x['first_observed_at'])
            ref=x['evidence'];line=int(ref['locator'].split(';')[0][1:]);native[root/ref['path']][line]=x['first_observed_at'];checks['observation_records_verified']+=1
    if r['run']['case_id']=='pygments-kotlin-companion-multi':
        records={x['call_id']:x for x in P.C.obj(f.parent/'tool-events.json')['records']}
        for a in aa.values():
            if a['stage']!='ci.unit_test' or a['status']!='passed' or 'component_call_ids' not in a['parameters']:continue
            checks['pygments_unit_groups_verified']+=1
            for cid in a['parameters']['component_call_ids']:
                command=records[cid]['command'];covered,_=F.M.required_unit(dict(command=command),r['run']['case_id'])
                if 'tests/test_regexlexer.py' not in covered and 'pytest_all' not in covered:unit_errors.append([label,a['attempt_id'],cid])
    original=P.AUDIT/'runs'/label/'original/collected.json'
    runs.append(dict(label=label,changed=original.exists() and P.C.obj(original)!=r,sha256=sha))
    current.append(dict(label=label,status='validated',source_unchanged=True,collected_sha256=sha,repair_version=F.VERSION))
    row=next(x for x in validation if x['label']==label);row['sha256']=sha
assert checks['artifacts_verified']==200 and not unit_errors
for path,lines in native.items():
    found=set()
    for no,line in enumerate(path.open(),1):
        if no in lines:
            event=json.loads(line);assert P.C.instant(event['timestamp'])==P.C.instant(lines[no]);found.add(no)
    assert found==set(lines)
checks['raw_observation_events_verified']=sum(len(x) for x in native.values())
root=B/'jp-jsonl-history-multi-turn/ariadne_no_objective_completion/repeat-1';r=P.C.obj(root/'collection/collected.json')
assert any(a['stage']=='ci.unit_test' and a['delivery_id']=='record-error-policy' and a['result_observed_at']=='2026-12-05T12:41:17.806Z' for a in r['stage_attempts'])
assert next(a for a in r['stage_attempts'] if a['task_id']=='compile_ff6e9a901d0fc9657f4d26afb7e3b858')['result_observed_at']=='2026-12-05T16:18:53.966Z'
root=B/'platformdirs-user-directory-line-end/ariadne_no_objective_completion/repeat-2';r=P.C.obj(root/'collection/collected.json')
assert next(a for a in r['stage_attempts'] if a['task_id']=='deploy_18ccdeaf219ba9736ae77ca846be9754')['result_observed_at']=='2026-12-06T05:43:01.573Z'
assert not list(B.glob('*/*/repeat-*/evaluation/score.json'))
result=dict(version=F.VERSION,checked_at=P.utc(),checks=dict(checks),wrong_pygments_test_scope=unit_errors,actual_status_changes=status_changes,original_inputs_verified=200,formal_reader_validated=200,direct_delivery_finished_before=direct_before,direct_delivery_finished_after=direct_after,scores_created=0)
P.write_json(A/'final-verification.json',result);P.write_json(A/'validation.json',validation)
for name in ['summary.json','final-validation-current.json']:
    original=P.AUDIT/name;backup=A/('before-'+name)
    if not backup.exists():backup.write_bytes(original.read_bytes())
summary=P.C.obj(P.AUDIT/'summary.json');summary.update(runs=runs,checked_at=P.utc(),final_inputs_validated=200,raw_inputs_unchanged=200,latest_repair=F.VERSION,latest_validation=str(A/'validation.json'),latest_verification=str(A/'final-verification.json'))
summary['counts']['changed_runs']=sum(x['changed'] for x in runs)
summary['counts']['direct_delivery_finished_after']=direct_after
rows['final_verification']=result
summary['followup_v2']=rows
P.write_json(P.AUDIT/'summary.json',summary);P.write_json(P.AUDIT/'final-validation-current.json',current)
rows['final_verification']=result;P.write_json(A/'summary.json',rows)
P.append_json(B/'postprocess-events.jsonl',dict(event='collect.repair.finalized',occurred_at=P.utc(),repair_version=F.VERSION,batch=B.name,validated=200,summary=str(A/'summary.json'),verification=str(A/'final-verification.json')))
print(json.dumps(result,ensure_ascii=False));print('updated current audit manifests; changed runs from original',sum(x['changed'] for x in runs))
