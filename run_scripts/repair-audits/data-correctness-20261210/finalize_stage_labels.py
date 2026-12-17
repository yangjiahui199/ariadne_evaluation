"""Verify phase restoration, unit identities, and current collection artifacts."""
import collections,json,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent))
import stage_labels as S
P=S.P;B=P.BATCH;AUDIT=S.AUDIT
rows=json.loads((AUDIT/'validation.json').read_text());assert len(rows)==31 and all(x['status']=='repaired' for x in rows);repaired={x['label']:x for x in rows};prior={x['label']:x for x in json.loads((P.AUDIT/'final-validation-current.json').read_text())};checks=collections.Counter();current=[];runs=[];errors=[]

def signatures(f):
    r=P.C.obj(f);m=P.C.obj(f.parent/'success.json');assert m['sha256']==P.file_signature(f)
    assert P.C.obj(f.parent/'verification/candidate.json')==r
    assert m['tool_events_sha256']==P.file_signature(f.parent/'tool-events.json')
    assert m['verification_signature']==P.tree_signature(f.parent/'verification')
    return f,r,m

files=sorted(B.glob('*/*/repeat-*/collection/collected.json'));assert len(files)==200
with ThreadPoolExecutor(max_workers=4) as pool:
    for future in as_completed([pool.submit(signatures,f) for f in files]):
        f,r,m=future.result();root=f.parents[1];label=str(root.relative_to(B));checks['artifact_and_evidence_signatures_verified']+=1;aa={a['attempt_id']:a for a in r['stage_attempts']};index=P.C.obj(f.parent/'tool-events.json');records={x['call_id']:x for x in index['records']};original=S.original_report(root)
        if label in repaired:
            row=repaired[label];assert row['sha256']==m['sha256'] and row['verification_signature']==m['verification_signature'] and row['source_unchanged']
            old=P.C.obj(AUDIT/'runs'/label/'before/collected.json');before={a['attempt_id']:a for a in old['stage_attempts']}
            assert aa.keys()==before.keys() and all(aa[aid]['status']==a['status'] for aid,a in before.items())
            for key in ['run','messages','requirement_checks','model_usage','ab_cd_wait_traces','completion_interceptions','environment_recovery']:assert old.get(key)==r.get(key),(label,key)
            assert old['summary']['total_tokens']==r['summary']['total_tokens']
            proof=P.C.obj(root/S.PROOF/'facts.json')
            for entry in proof['restored_actions']:
                a=aa[entry['attempt_id']];b=entry['original_action'];assert a['stage']==entry['restored_stage']==b['stage'] and a['status']==b['status']
                assert a['source_snapshot']==before[a['attempt_id']]['source_snapshot']
                ref=a['parameters']['tool_event_ref'];rec=records[ref['call_id']]
                assert ref['session_id']==rec['session_id'] and a['submitted_at']==rec['submitted_at'] and a['result_observed_at']==rec['result_observed_at']
                assert rec['scope_hint']=='command_container' and a['started_at'] is None and a['finished_at'] is None
                checks['build_actions_verified' if a['stage']=='ci.local_compile' else 'review_actions_verified']+=1
            for move in proof['unit_moves']:
                old_group=before[move['previous_wrong_attempt_id']];unit=aa[move['unit_attempt_id']]
                assert unit['stage']=='ci.unit_test' and unit['status']=='passed'
                for key in ['source_snapshot','submitted_at','started_at','finished_at','result_observed_at']:assert unit[key]==old_group[key]
                assert unit['parameters']['tool_event_ref']==old_group['parameters']['tool_event_ref'] and unit['parameters']['component_call_ids']==old_group['parameters']['component_call_ids']
                assert aa[old_group['attempt_id']]['stage'] in ['ci.local_compile','ci.review.action'];checks['unit_reassociations_verified']+=1
            checks['changed_reports_reader_validated']+=1
        else:
            assert prior[label]['collected_sha256']==m['sha256'],label;checks['unchanged_validated_reports_retained']+=1
        remaining=S.targets(root,r,index,original)
        if remaining:errors.append([label,[a['attempt_id'] for a,b,rec in remaining],'overwritten_action'])
        for d in r['deliveries']:
            ids=[x['attempt_id'] for x in d['stage_refs']];assert len(ids)==len(set(ids)) and all(x in aa for x in ids)
        for a in r['stage_attempts']:
            for key in ['runtime_unit_attempt_ids','unit_test_attempt_ids','local_unit_test_attempt_ids']:
                for aid in a['parameters'].get(key,[]):
                    if aid not in aa or aa[aid]['stage'] not in ['ci.unit_test','ci.unit_test.component']:errors.append([label,a['attempt_id'],key,aid])
        originals={a['attempt_id']:a for a in original['stage_attempts']} if original else {}
        for a in r['stage_attempts']:
            b=originals.get(a['attempt_id'])
            if not b or b['stage']!='ci.unit_test' or a['stage'] not in ['ci.unit_test','ci.unit_test.component']:continue
            ref=a['parameters'].get('tool_event_ref',{});cid=ref.get('call_id')
            if not cid:continue
            peers=[x for x in r['stage_attempts'] if x['attempt_id']!=a['attempt_id'] and x['stage']==a['stage'] and (x['parameters'].get('tool_event_ref') or {}).get('call_id')==cid and (x['parameters'].get('tool_event_ref') or {}).get('session_id')==ref.get('session_id')]
            if any(originals.get(x['attempt_id'],{}).get('stage') in ['ci.local_compile','ci.review.action'] for x in peers):errors.append([label,a['attempt_id'],'duplicated_action_as_test'])
        first=P.AUDIT/'runs'/label/'original/collected.json';runs.append(dict(label=label,changed=first.exists() and P.C.obj(first)!=r,sha256=m['sha256']))
        current.append(dict(label=label,status='validated',source_unchanged=True,collected_sha256=m['sha256'],verification_signature=m['verification_signature'],repair_version=S.VERSION if label in repaired else prior[label].get('repair_version'),validation_basis='current_original_reader' if label in repaired else 'unchanged_from_prior_validated_collection'))
        if checks['artifact_and_evidence_signatures_verified']%40==0:print('verified',checks['artifact_and_evidence_signatures_verified'],flush=True)
assert not errors,errors
assert checks['build_actions_verified']==24 and checks['review_actions_verified']==11 and checks['unit_reassociations_verified']==32
assert not list(B.glob('*/*/repeat-*/evaluation/score.json'))
verification=dict(version=S.VERSION,checked_at=P.utc(),checks=dict(checks),remaining_overwritten_actions=errors,attempt_ids_and_statuses_preserved=True,requirements_and_tokens_unchanged=True,scores_created=0)
summary=P.C.obj(AUDIT/'summary.json');summary['final_verification']=verification;P.write_json(AUDIT/'final-verification.json',verification);P.write_json(AUDIT/'summary.json',summary)
for name in ['summary.json','final-validation-current.json']:
    backup=AUDIT/('before-'+name)
    if not backup.exists():backup.write_bytes((P.AUDIT/name).read_bytes())
top=P.C.obj(P.AUDIT/'summary.json');top.update(runs=sorted(runs,key=lambda x:x['label']),latest_repair=S.VERSION,latest_validation=str(AUDIT/'validation.json'),latest_verification=str(AUDIT/'final-verification.json'),followup_v5=summary,checked_at=P.utc());top['counts']['changed_runs']=sum(x['changed'] for x in runs)
P.write_json(P.AUDIT/'summary.json',top);P.write_json(P.AUDIT/'final-validation-current.json',sorted(current,key=lambda x:x['label']))
P.append_json(B/'postprocess-events.jsonl',dict(event='collect.repair.finalized',occurred_at=P.utc(),repair_version=S.VERSION,batch=B.name,compatible=200,reader_validated=31,summary=str(AUDIT/'summary.json')))
print('FINAL',json.dumps(verification,ensure_ascii=False))
