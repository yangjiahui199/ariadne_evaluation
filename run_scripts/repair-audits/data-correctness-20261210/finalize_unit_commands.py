"""Verify the latest unit command repair and current artifact signatures."""
import collections,json,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent))
import unit_commands as U
P=U.P;M=U.M;B=P.BATCH;AUDIT=U.AUDIT
rows=json.loads((AUDIT/'validation.json').read_text());assert len(rows)==4 and all(x['status']=='repaired' for x in rows)
repaired={x['label']:x for x in rows};prior={x['label']:x for x in json.loads((P.AUDIT/'final-validation-current.json').read_text())};checks=collections.Counter();current=[];runs=[];status_changes=[];invalid=[]

def signature(f):
    r=P.C.obj(f);m=P.C.obj(f.parent/'success.json');assert m['sha256']==P.file_signature(f)
    assert P.C.obj(f.parent/'verification/candidate.json')==r
    assert m['tool_events_sha256']==P.file_signature(f.parent/'tool-events.json')
    assert m['verification_signature']==P.tree_signature(f.parent/'verification')
    return f,r,m

files=sorted(B.glob('*/*/repeat-*/collection/collected.json'));assert len(files)==200
with ThreadPoolExecutor(max_workers=4) as pool:
    for future in as_completed([pool.submit(signature,f) for f in files]):
        f,r,m=future.result();root=f.parents[1];label=str(root.relative_to(B));checks['artifact_and_evidence_signatures_verified']+=1
        if label in repaired:
            row=repaired[label];assert row['source_unchanged'] and row['sha256']==m['sha256'] and row['verification_signature']==m['verification_signature']
            old=P.C.obj(AUDIT/'runs'/label/'before/collected.json')
            for key in ['run','messages','requirement_checks','model_usage','ab_cd_wait_traces','completion_interceptions']:assert old.get(key)==r.get(key),(label,key)
            assert old['summary']['total_tokens']==r['summary']['total_tokens']
            aa={a['attempt_id']:a for a in r['stage_attempts']};before={a['attempt_id']:a for a in old['stage_attempts']};assert aa.keys()==before.keys()
            for aid,a in before.items():
                if a['status']!=aa[aid]['status']:status_changes.append(dict(label=label,attempt_id=aid,before=a['status'],after=aa[aid]['status']))
            checks['changed_reports_reader_validated']+=1
        else:
            assert prior[label]['collected_sha256']==m['sha256'];checks['unchanged_validated_reports_retained']+=1
        rs={x['call_id']:x for x in P.C.obj(f.parent/'tool-events.json')['records']}
        for a in r['stage_attempts']:
            if a['stage']!='ci.unit_test' or a['status']!='passed':continue
            ids=a['parameters'].get('component_call_ids') or [(a['parameters'].get('tool_event_ref') or {}).get('call_id')];records=[rs[x] for x in ids if x in rs]
            if not records:continue
            commands=[c for rec in records for c in P.actual_commands(rec.get('command') or '')]
            query=any(Path(c[0]).name=='go' and len(c)>1 and c[1]=='test' and any(x=='-list' or x.startswith('-list=') for x in c) or 'pytest' in c and any(x in c for x in ['--version','-V','--help','-h','--collect-only','--co']) for c in commands)
            if query and not any(P.is_test_command(rec) for rec in records):invalid.append([label,a['attempt_id']])
        if label==U.SEMVER_REPORT:
            aa={a['attempt_id']:a for a in r['stage_attempts']};assert aa['command-70']['stage']=='ci.test_report'
            unit=aa['command-69'];assert unit['stage']=='ci.unit_test' and unit['status']=='passed' and unit['result_observed_at']=='2026-12-06T09:42:24.591Z'
            assert unit['parameters']['component_call_ids']==['call_iqxh64ldpdfsz4bzgpy7kvec'];assert 'pytest_all' not in unit['parameters']['covered_test_commands'];checks['real_unit_execution_verified']+=1
        if label==U.FATIH:
            aa={a['attempt_id']:a for a in r['stage_attempts']}
            for aid in ['local-07-ci-unit_test-033','local-08-ci-unit_test-036']:assert aa[aid]['stage']=='ci.test_discovery';checks['list_calls_excluded_from_unit_tests']+=1
            a=aa['local-07-ci-unit_test-032'];assert a['status']=='unknown' and not a['parameters']['native_test_terminal_known'];checks['unsupported_failure_corrected']+=1
        for aid in U.SCOPES.get(label,[]):
            a=next(a for a in r['stage_attempts'] if a['attempt_id']==aid);assert set(a['parameters']['covered_test_commands'])=={'pytest','tests/test_index.py','tests/test_compare.py'};checks['real_test_scope_labels_verified']+=1
        original=P.AUDIT/'runs'/label/'original/collected.json';runs.append(dict(label=label,changed=original.exists() and P.C.obj(original)!=r,sha256=m['sha256']))
        current.append(dict(label=label,status='validated',source_unchanged=True,collected_sha256=m['sha256'],verification_signature=m['verification_signature'],repair_version=U.VERSION if label in repaired else prior[label].get('repair_version'),validation_basis='current_original_reader' if label in repaired else 'unchanged_from_prior_validated_collection'))
        if checks['artifact_and_evidence_signatures_verified']%40==0:print('verified',checks['artifact_and_evidence_signatures_verified'],flush=True)
assert not invalid,invalid
assert status_changes==[dict(label=U.FATIH,attempt_id='local-07-ci-unit_test-032',before='failed',after='unknown')]
assert not list(B.glob('*/*/repeat-*/evaluation/score.json'))
verification=dict(version=U.VERSION,checked_at=P.utc(),checks=dict(checks),non_test_unit_calls_remaining=invalid,status_changes=status_changes,scores_created=0)
summary=P.C.obj(AUDIT/'summary.json');summary['final_verification']=verification;P.write_json(AUDIT/'final-verification.json',verification);P.write_json(AUDIT/'summary.json',summary)
for name in ['summary.json','final-validation-current.json']:
    backup=AUDIT/('before-'+name)
    if not backup.exists():backup.write_bytes((P.AUDIT/name).read_bytes())
top=P.C.obj(P.AUDIT/'summary.json');top.update(runs=sorted(runs,key=lambda x:x['label']),latest_repair=U.VERSION,latest_validation=str(AUDIT/'validation.json'),latest_verification=str(AUDIT/'final-verification.json'),followup_v4=summary,checked_at=P.utc());top['counts']['changed_runs']=sum(x['changed'] for x in runs)
P.write_json(P.AUDIT/'summary.json',top);P.write_json(P.AUDIT/'final-validation-current.json',sorted(current,key=lambda x:x['label']))
P.append_json(B/'postprocess-events.jsonl',dict(event='collect.repair.finalized',occurred_at=P.utc(),repair_version=U.VERSION,batch=B.name,compatible=200,reader_validated=4,summary=str(AUDIT/'summary.json')))
print('FINAL',json.dumps(verification,ensure_ascii=False))
