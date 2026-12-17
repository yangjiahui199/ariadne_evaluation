"""Repair candidate build references, source identities, and collected traces."""
import collections,copy,fcntl,hashlib,json,re,shutil,sys
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import followup as F
P=F.P;M=F.M;VERSION='data-correctness-associations.v3'
AUDIT=P.AUDIT/'associations-v3';PROOF=Path('collection/verification/data-correctness-associations')
BUILD_CALLS={
 'pflag-cidr-slice-interface/ariadne_summary_only_context/repeat-1':'call_6474mcw7sqf1gr60xhe0lknt',
 'pygments-kotlin-companion-multi/ariadne_summary_only_context/repeat-1':'call_r73v9fun62l7ozw93tgumajm',
 'more-itertools-strict-venv-file-collision/ariadne_skill_only/repeat-1':'call_eduj6nvr20p9z46rhtwzl9w1',
}

def source_identities(src,changes,proof):
    result=[];ds={d['delivery_id']:d for d in src.report['deliveries']};records={r['call_id']:r for r in src.records}
    before=P.AUDIT/'followup-v2/runs'/'/'.join(src.root.parts[-3:])/'before/collected.json'
    old={a['attempt_id']:a for a in P.C.obj(before)['stage_attempts']} if before.exists() else {}
    for a in src.report['stage_attempts']:
        prior=old.get(a['attempt_id']);d=ds.get(a['delivery_id']);b=src.bindings.get(a['delivery_id']);rec=records.get((a['parameters'].get('tool_event_ref') or {}).get('call_id'))
        if not prior or not prior['source_snapshot'] or a['source_snapshot'] is not None or not d or not b or not b.get('manifest') or not rec:continue
        possible={d['source_snapshot'],*b.get('alternative_scope_ids',[]),*b.get('equivalent_runtime_ids',[])}
        if prior['source_snapshot'] not in possible:continue
        bound,refs=M.stable_source(src,d,rec,include_tests=False)
        if not bound:continue
        a['source_snapshot']=d['source_snapshot'];a['parameters'].pop('unverified_previous_source_snapshot',None)
        a['parameters']['source_identity_scope']=b['scope'];a['parameters']['test_candidate_binding']='not_used_to_accept_final_tests'
        a['reason']='原源码scope、归档内容及完整执行轨迹证实源码身份；scope之外的测试修改单独处理，保留本次真实命令结果，不用旧测试验收最终测试候选。'
        P.add_evidence(a,refs+[P.evidence('collection/verification/data-correctness-repair/candidate-bindings.json','$.bindings','原源码范围及业务源码内容；不将范围外测试修改视为源码身份缺失','collector')])
        result.append(dict(attempt_id=a['attempt_id'],source_snapshot=a['source_snapshot'],scope=b['scope'],command_call_id=rec['call_id'],evidence=src.refs(rec)))
    changes['source_identities_restored']=len(result);return result

def builds(src,label,changes):
    if label not in BUILD_CALLS:return []
    rec=next(r for r in src.records if r['call_id']==BUILD_CALLS[label]);a=next(a for a in src.report['stage_attempts'] if a['stage']=='ci.compile' and a['status']=='passed');d=next(d for d in src.report['deliveries'] if d['delivery_id']==a['delivery_id'])
    assert P.is_build_command(rec) and P.workspace_command(src,rec) and src.exit(rec)==0 and rec['status']=='completed'
    bound,refs=M.stable_source(src,d,rec,include_tests=False);assert bound and a['source_snapshot']==d['source_snapshot']
    assert P.C.instant(rec['result_observed_at'])<=P.C.instant(a['result_observed_at'])
    local=next((x for x in src.report['stage_attempts'] if (x['parameters'].get('tool_event_ref') or {}).get('call_id')==rec['call_id']),None)
    evidence=src.refs(rec)+refs
    if local is None:
        local=dict(delivery_id=d['delivery_id'],message_order=src.order(rec['submitted_at']),stage='ci.local_compile',attempt_id='tool-build-'+rec['call_id'],source_snapshot=a['source_snapshot'],artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,submitted_at=rec['submitted_at'],started_at=None,finished_at=None,result_observed_at=rec['result_observed_at'],parameters=dict(command=rec['command'],tool_event_ref={k:rec[k] for k in ['session_id','turn_id','call_id']}),reason='原运行在真实候选工作区执行构建成功；补录已有调用，不启动构建。',evidence=evidence)
        local['parameters']['tool_event_ref']['scope']=rec['scope_hint']
        if rec['scope_hint']=='stage_command' and not rec['conflicts']:local['started_at']=rec['started_at'];local['finished_at']=rec['finished_at']
        src.report['stage_attempts'].append(local);changes['existing_build_call_recovered']+=1
    else:
        local['source_snapshot']=a['source_snapshot'];P.add_evidence(local,evidence)
    previous=a['parameters'].get('local_business_component_attempt_ids',[]);a['parameters']['local_business_component_attempt_ids']=[local['attempt_id']];P.add_evidence(a,evidence)
    details=[dict(attempt_id=a['attempt_id'],old_component_ids=previous,candidate_build_attempt_id=local['attempt_id'],observed_at=rec['result_observed_at'],evidence=evidence)];changes['candidate_build_references_corrected']+=1
    byid={x['attempt_id']:x for x in src.report['stage_attempts']}
    for aid in previous:
        old=byid.get(aid)
        if not old or aid==local['attempt_id']:continue
        raw=next((r for r in src.records if r['call_id']==(old['parameters'].get('tool_event_ref') or {}).get('call_id')),None)
        if not raw or P.workspace_command(src,raw):continue
        baselines=[x for x in src.report['stage_attempts'] if x['stage']=='ab.baseline_compile' and x['source_snapshot']];assert len(baselines)==1
        sid=baselines[0]['source_snapshot'];snaps=[]
        for snapshot in src.records:
            if 'dev_sim' not in (snapshot.get('command') or '') or 'snapshot' not in snapshot['command']:continue
            for text,t,path,line in src.outputs.get(snapshot['call_id'],[]):
                if t and P.C.instant(t)<=P.C.instant(raw['submitted_at']) and any(obj.get('snapshot_id')==sid for obj in P.objects(text)):snaps.append((t,path,line,snapshot['call_id']))
        assert snaps
        t,path,line,cid=max(snaps,key=lambda x:P.C.instant(x[0]));previous_source=old['source_snapshot'];old['stage']='ab.baseline_local_compile';old['source_snapshot']=sid
        old['reason']='原命令在独立基线目录构建成功；实际基线源码快照已在构建前取得，不作为候选构建证据。'
        P.add_evidence(old,[P.evidence(path,f'L{line}; call_id={cid}','构建前实际基线源码快照及其原始返回')]);changes['baseline_local_builds_reclassified']+=1
        details.append(dict(attempt_id=aid,previous_source_snapshot=previous_source,baseline_source_snapshot=sid,evidence=old['evidence']))
    return details

def parameter_tests(src,changes,backups):
    if src.report['run']['case_id']!='packaging-arbitrary-version-list':return []
    path=src.root/'collection/verification/data-correctness-repair/requirement-adjudication.json'
    if not path.exists():return []
    data=P.C.obj(path);result=[]
    for check in data['checks']:
        log=src.root/'collection/verification/data-correctness-repair/test-copies'/check['delivery_id']/'tests.stdout'
        if not log.exists():continue
        parsed=[]
        for line,text in enumerate(log.read_text().splitlines(),1):
            m=re.match(r'^(.+?::.+?)\s+(PASSED|FAILED|SKIPPED|ERROR)(?:\s+\[\s*\d+%\])?\s*$',text)
            if m:parsed.append((m[1],m[2],line))
        for fn in check['new_test_functions']:
            if fn.get('execution_status') is not None or not fn.get('has_assertions'):continue
            values=[x for x in parsed if x[0].split('[')[0]==fn['nodeid']]
            if not values:continue
            assert all(x[1]=='PASSED' for x in values) and check['independent_test_exit_code']==0
            fn['execution_status']='PASSED';fn['parameter_results']=[dict(nodeid=node,status=state,evidence=P.evidence(str(log.relative_to(src.root)),f'L{line}','实际参数化测试结果','collector')) for node,state,line in values]
            result.append(dict(delivery_id=check['delivery_id'],requirement_id=check['requirement_id'],nodeid=fn['nodeid'],parameter_results=fn['parameter_results']))
    if result:
        backups[path]=path.read_bytes();P.write_json(path,data);changes['test_function_statuses_recovered']=len(result);changes['parameter_results_recovered']=sum(len(x['parameter_results']) for x in result)
    return result

def waits(src,changes):
    aa={a['attempt_id']:a for a in src.report['stage_attempts']};records={r['call_id']:r for r in src.records};excluded=[]
    for trace in src.report['ab_cd_wait_traces']:
        a=aa[trace['attempt_id']]
        if not a['result_observed_at']:continue
        keep=[]
        for wait in trace['waits']:
            found=re.search(r'call_[A-Za-z0-9_]+',wait['wait_id']);rec=records.get(found[0].split('_sleep')[0]) if found else None
            if rec is None:
                for e in wait['evidence']:
                    match=re.search(r'call_id=(call_[A-Za-z0-9_]+)',e['locator'])
                    if match and match[1] in records:rec=records[match[1]];break
            if rec and rec['submitted_at'] and P.C.instant(rec['submitted_at'])>P.C.instant(a['result_observed_at']):
                excluded.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],terminal_observed_at=a['result_observed_at'],wait_submitted_at=rec['submitted_at'],wait=wait,reason='等待调用发起于首次终态观察之后，原始调用保留于工具索引及此证据文件，移出该任务等待验收窗口。'))
            else:keep.append(wait)
        if len(keep)!=len(trace['waits']):
            trace['waits']=keep;trace['reason']+=' 已按首次终态观察限定等待窗口，窗口之外调用另存修复证据。'
            if not keep:trace['coverage']='unknown'
    changes['out_of_window_waits_reassociated']=len(excluded);return excluded

def one(job):
    root=job.root;c=root/'collection';audit=AUDIT/'runs'/job.label;lock=P.BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX);original=P.C.obj(c/'collected.json');marker=P.C.obj(c/'success.json')
        if (marker.get('manual_association_repair') or {}).get('version')==VERSION:return P.C.obj(audit/'result.json')
        audit.mkdir(parents=True,exist_ok=True);saved={p:p.read_bytes() for p in [c/'collected.json',c/'success.json',c/'verification/candidate.json']};backups={};proof=root/PROOF;proof.mkdir(exist_ok=False)
        for p,content in saved.items():dest=audit/'before'/p.relative_to(c);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(content)
        try:
            r=copy.deepcopy(original);src=P.Sources(root,r);binding=root/'collection/verification/data-correctness-repair/candidate-bindings.json';src.bindings={x['delivery_id']:x for x in P.C.obj(binding).get('bindings',[])} if binding.exists() else {};changes=collections.Counter()
            facts=dict(source_identities=source_identities(src,changes,proof),candidate_builds=builds(src,job.label,changes),parameter_tests=parameter_tests(src,changes,backups),excluded_waits=waits(src,changes))
            for p,content in backups.items():dest=audit/'before'/p.relative_to(c);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(content)
            if r==original and not backups:shutil.rmtree(proof);return dict(label=job.label,status='unchanged',changes={})
            F.deliveries(src,changes);r['summary'].update(P.calculated_summary(r));P.write_json(proof/'facts.json',dict(version=VERSION,checked_at=P.utc(),changes=dict(changes),**facts));candidate=proof/'candidate.json';P.write_json(candidate,r)
            P.C.read_candidate(candidate,c/'verification',P.C.make_validator(P.C.obj(root/'case_snapshot/evaluation/collected.schema.json')),P.C.execution_manifest(job)['run'],P.C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),P.C.obj(root/'case_snapshot/evaluation/scoring.json'),root,event_index=src.index)
            P.write_json(c/'collected.json',r);P.write_json(c/'verification/candidate.json',r);marker.update(sha256=P.file_signature(c/'collected.json'),verification_signature=P.tree_signature(c/'verification'));marker['manual_association_repair']=dict(version=VERSION,checked_at=P.utc(),audit_dir=str(audit),changes=dict(changes));P.write_json(c/'success.json',marker)
            P.read_inputs(job,c/'success.json');row=dict(label=job.label,status='repaired',changes={k:v for k,v in changes.items() if v},sha256=marker['sha256'],verification_signature=marker['verification_signature'],source_unchanged=True);P.write_json(audit/'result.json',row);return row
        except Exception as error:
            for p,content in saved.items():p.write_bytes(content)
            for p,content in backups.items():p.write_bytes(content)
            shutil.rmtree(proof);row=dict(label=job.label,status='failed',error=str(error));P.write_json(audit/'result.json',row);return row

def relevant(job):
    r=P.C.obj(job.root/'collection/collected.json')
    marker=P.C.obj(job.root/'collection/success.json')
    return (marker.get('manual_association_repair') or {}).get('version')==VERSION or job.label in BUILD_CALLS or job.case_id=='packaging-arbitrary-version-list' or any(a['source_snapshot'] is None and a['stage']=='ci.unit_test.component' and a['parameters'].get('unverified_previous_source_snapshot') for a in r['stage_attempts']) or job.label in ['gjson-result-iterators-cache-collision/ariadne_no_objective_completion/repeat-2','gofrs-uuid-urn-casefold/ariadne_no_objective_completion/repeat-1','humanize-distant-time/ariadne_no_objective_completion/repeat-2']

if __name__=='__main__':
    jobs=[j for j in P.C.discover(P.BATCH)[0] if relevant(j)]
    if '--pilot' in sys.argv:jobs=[j for j in jobs if j.label in ['pflag-cidr-slice-interface/ariadne_summary_only_context/repeat-1','pygments-kotlin-companion-multi/ariadne_no_objective_completion/repeat-1','packaging-arbitrary-version-list/ariadne_no_objective_completion/repeat-2','gjson-result-iterators-cache-collision/ariadne_no_objective_completion/repeat-2']]
    AUDIT.mkdir(exist_ok=True);rows=[]
    with P.batch_lock(P.BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=3) as pool:
            for job in jobs:P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.started',occurred_at=P.utc(),label=job.label,repair_version=VERSION))
            for future in as_completed([pool.submit(one,j) for j in jobs]):
                row=future.result();rows.append(row);P.append_json(P.BATCH/'postprocess-events.jsonl',dict(event='collect.repair.ended',occurred_at=P.utc(),repair_version=VERSION,**row));P.write_json(AUDIT/('pilot.json' if '--pilot' in sys.argv else 'validation.json'),rows);print(len(rows),json.dumps(row,ensure_ascii=False),flush=True)
    summary=dict(total=len(rows),statuses=dict(collections.Counter(x['status'] for x in rows)),changes=dict(sum((collections.Counter(x.get('changes',{})) for x in rows),collections.Counter())))
    P.write_json(AUDIT/('pilot-summary.json' if '--pilot' in sys.argv else 'summary.json'),summary);print('SUMMARY',json.dumps(summary,ensure_ascii=False))
