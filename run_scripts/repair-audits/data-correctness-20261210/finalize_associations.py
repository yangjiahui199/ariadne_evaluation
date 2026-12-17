"""Verify association repairs and refresh the current collection audit."""
import collections,json,re,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent))
import associations as A
P=A.P;B=P.BATCH;AUDIT=A.AUDIT
rows=json.loads((AUDIT/'validation.json').read_text());assert not any(x['status']=='failed' for x in rows)
repaired={x['label']:x for x in rows if x['status']=='repaired'}
previous=json.loads((P.AUDIT/'final-validation-current.json').read_text());prior={x['label']:x for x in previous};checks=collections.Counter();runs=[];current=[];failures=[];source_cache={};excluded=[]

def signatures(f):
    root=f.parents[1];r=P.C.obj(f);m=P.C.obj(f.parent/'success.json')
    assert m['sha256']==P.file_signature(f) and P.C.obj(f.parent/'verification/candidate.json')==r
    assert m['tool_events_sha256']==P.file_signature(f.parent/'tool-events.json')
    assert m['verification_signature']==P.tree_signature(f.parent/'verification')
    return f,r,m

files=sorted(B.glob('*/*/repeat-*/collection/collected.json'));assert len(files)==200
with ThreadPoolExecutor(max_workers=4) as pool:
    for future in as_completed([pool.submit(signatures,f) for f in files]):
        f,r,m=future.result();root=f.parents[1];label=str(root.relative_to(B));checks['artifact_and_evidence_signatures_verified']+=1
        if label in repaired:
            row=repaired[label];assert row['source_unchanged'] and m['sha256']==row['sha256'] and m['verification_signature']==row['verification_signature']
            old=P.C.obj(AUDIT/'runs'/label/'before/collected.json')
            for key in ['run','messages','requirement_checks','model_usage','completion_interceptions']:assert old.get(key)==r.get(key),(label,key)
            assert old['summary']['total_tokens']==r['summary']['total_tokens']
            before={x['attempt_id']:x for x in old['stage_attempts']};after={x['attempt_id']:x for x in r['stage_attempts']}
            assert before.keys()<=after.keys()
            assert all(after[aid]['status']==a['status'] for aid,a in before.items())
            checks['changed_reports_reader_validated']+=1
        else:
            assert prior[label]['collected_sha256']==m['sha256']
            checks['unchanged_validated_reports_retained']+=1
        records={x['call_id']:x for x in P.C.obj(f.parent/'tool-events.json')['records']};aa={a['attempt_id']:a for a in r['stage_attempts']}
        for a in aa.values():
            if a['stage']=='ci.compile' and a['status']=='passed':
                for aid in a['parameters'].get('local_business_component_attempt_ids',[])+([a['parameters']['local_build_attempt_id']] if a['parameters'].get('local_build_attempt_id') else []):
                    local=aa[aid];rec=records.get((local['parameters'].get('tool_event_ref') or {}).get('call_id'))
                    if rec and not P.workspace_command(type('S',(),{'root':root})(),rec):failures.append([label,a['attempt_id'],'baseline_cwd'])
        for trace in r['ab_cd_wait_traces']:
            a=aa[trace['attempt_id']]
            if not a['result_observed_at']:continue
            for wait in trace['waits']:
                match=re.search(r'call_[A-Za-z0-9_]+',wait['wait_id']);rec=records.get(match[0].split('_sleep')[0]) if match else None
                if rec and rec['submitted_at'] and P.C.instant(rec['submitted_at'])>P.C.instant(a['result_observed_at']):failures.append([label,a['attempt_id'],'wait_after_terminal'])
        proof=root/A.PROOF/'facts.json'
        if proof.exists():
            facts=P.C.obj(proof)
            for x in facts['source_identities']:
                assert aa[x['attempt_id']]['source_snapshot']==x['source_snapshot']
                d=next(d for d in r['deliveries'] if d['delivery_id']==aa[x['attempt_id']]['delivery_id']);key=(label,d['delivery_id'])
                if key not in source_cache:source_cache[key]=P.D.snapshot_id(root/'evidences/delivery-snapshots'/d['delivery_id'],x['scope'])[0]
                assert source_cache[key]==x['source_snapshot'];checks['restored_source_identities_verified']+=1
            for x in facts['candidate_builds']:
                if 'candidate_build_attempt_id' not in x:continue
                a=aa[x['attempt_id']];local=aa[x['candidate_build_attempt_id']];assert a['parameters']['local_business_component_attempt_ids']==[local['attempt_id']]
                assert local['source_snapshot']==a['source_snapshot'] and P.C.instant(local['result_observed_at'])<=P.C.instant(a['result_observed_at'])
                checks['candidate_build_references_verified']+=1
            for x in facts['parameter_tests']:
                for value in x['parameter_results']:
                    ref=value['evidence'];line=int(ref['locator'][1:]);text=(root/ref['path']).read_text().splitlines()[line-1]
                    assert value['nodeid'] in text and ' PASSED' in text and value['status']=='PASSED';checks['parameter_test_results_verified']+=1
            excluded+=facts['excluded_waits']
        if r['run']['case_id']=='packaging-arbitrary-version-list':
            meta=f.parent/'verification/data-correctness-repair/requirement-adjudication.json'
            if meta.exists():
                for x in P.C.obj(meta)['checks']:
                    for fn in x['new_test_functions']:
                        if x['status']=='passed' and fn.get('has_assertions') and fn.get('execution_status') is None:failures.append([label,fn['nodeid'],'missing_parameter_status'])
        original=P.AUDIT/'runs'/label/'original/collected.json'
        runs.append(dict(label=label,changed=original.exists() and P.C.obj(original)!=r,sha256=m['sha256']))
        current.append(dict(label=label,status='validated',source_unchanged=True,collected_sha256=m['sha256'],verification_signature=m['verification_signature'],repair_version=A.VERSION if label in repaired else prior[label].get('repair_version'),validation_basis='current_original_reader' if label in repaired else 'unchanged_from_prior_validated_collection'))
        if checks['artifact_and_evidence_signatures_verified']%40==0:print('verified',checks['artifact_and_evidence_signatures_verified'],flush=True)
assert not failures,failures
assert checks['candidate_build_references_verified']==3 and checks['parameter_test_results_verified']==32 and len(excluded)==3
assert not list(B.glob('*/*/repeat-*/evaluation/score.json'))
summary=P.C.obj(AUDIT/'summary.json');verification=dict(version=A.VERSION,checked_at=P.utc(),checks=dict(checks),remaining_association_errors=failures,excluded_waits_preserved=len(excluded),scores_created=0)
summary['final_verification']=verification;P.write_json(AUDIT/'final-verification.json',verification);P.write_json(AUDIT/'summary.json',summary)
for name in ['summary.json','final-validation-current.json']:
    backup=AUDIT/('before-'+name)
    if not backup.exists():backup.write_bytes((P.AUDIT/name).read_bytes())
top=P.C.obj(P.AUDIT/'summary.json');top.update(runs=sorted(runs,key=lambda x:x['label']),checked_at=P.utc(),latest_repair=A.VERSION,latest_validation=str(AUDIT/'validation.json'),latest_verification=str(AUDIT/'final-verification.json'),followup_v3=summary)
top['counts']['changed_runs']=sum(x['changed'] for x in runs);P.write_json(P.AUDIT/'summary.json',top);P.write_json(P.AUDIT/'final-validation-current.json',sorted(current,key=lambda x:x['label']))
P.append_json(B/'postprocess-events.jsonl',dict(event='collect.repair.finalized',occurred_at=P.utc(),repair_version=A.VERSION,batch=B.name,compatible=200,reader_validated=len(repaired),summary=str(AUDIT/'summary.json')))
print('FINAL',json.dumps(verification,ensure_ascii=False))
