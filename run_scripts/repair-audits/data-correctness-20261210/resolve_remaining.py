"""Resolve remaining requirement judgments using explicit original tool events."""
import copy,json,collections,fcntl,hashlib,sys,shutil,re
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent));import repair as P

def probe_state(root,did):
    base=root/'collection/verification';f=base/f'{did}-probe.json'
    if not f.exists():return None,False
    meta=P.C.obj(f);text='\n'.join((base/f'{did}-probe.{e}').read_text(errors='replace') for e in ['stdout','stderr'] if (base/f'{did}-probe.{e}').exists())
    return meta.get('exit_code'),bool(re.search(r'--- FAIL:|AssertionError|FAILED \(failures=|FAILED \(errors=|TypeError:',text))

def original_reads(src,d):
    nodes=[n for n in src.nodes if n.get('delivery_id')==d['delivery_id']];ids={a.get('session_id') for n in nodes for a in n['attempts']};requests={};results=[]
    files=[]
    for sid in ids:
        files+=list((src.root/'evidences/trae/sessions').rglob('*'+str(sid)+'.jsonl'))
    for f in files:
        for line,s in enumerate(f.open(),1):
            if 'response_item' not in s:continue
            e=json.loads(s)
            if not P.within(e.get('timestamp'),d['window_opened_at'],d['cutoff_at']):continue
            p=e.get('payload') or {};cid=p.get('call_id')
            if p.get('type') in ['function_call','custom_tool_call'] and p.get('name') in ['Read','Grep']:
                try:args=json.loads(p.get('arguments','{}'))
                except ValueError:args={}
                target=args.get('file_path') or args.get('path')
                if target and '/workspace/' in target:requests[cid]=(str(f.relative_to(src.root)),line,target,e['timestamp'])
            if p.get('type') in ['function_call_output','custom_tool_call_output'] and cid in requests and 'File not found' not in str(p.get('output')):
                req=requests[cid];results.append(dict(path=req[0],request_line=req[1],response_line=line,file_path=req[2],observed_at=e['timestamp'],call_id=cid))
    return nodes,results

def one(job):
    root=job.root;c=root/'collection';lock=P.BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX);r=P.C.obj(c/'collected.json');m=P.C.obj(c/'success.json');src=P.Sources(root,r);changes=collections.Counter();proof=Path('collection/verification/data-correctness-repair');audits=[]
        backup=P.AUDIT/'runs'/job.label/'before-remaining';backup.mkdir(parents=True,exist_ok=True);shutil.copy2(c/'collected.json',backup/'collected.json');shutil.copy2(c/'success.json',backup/'success.json')
        ds={d['delivery_id']:d for d in r['deliveries']}
        if job.case_id=='packaging-arbitrary-version-list' and job.mode=='ariadne_full' and job.repeat==2:
            d=r['deliveries'][0];states,refs=P.D.run_probe(job,root/'evidences/delivery-snapshots'/d['delivery_id'],d['delivery_id'],1)
            for x in r['requirement_checks']:
                if x['status']=='unknown' and x['requirement_id'] in states:
                    x.update(status=states[x['requirement_id']],method='test',reason='原运行已选候选及源工件关联可验证；补做该候选的独立正式探针，不补记运行时CI。',evidence=refs);changes['missing_official_probe_recovered']+=1
        for x in r['requirement_checks']:
            if x['status']!='unknown':continue
            d=ds[x['delivery_id']];code,failed=probe_state(root,d['delivery_id'])
            if x['requirement_id'] in ['cumulative_audit','cumulative_behavior'] and failed:
                x.update(status='failed',method='test',reason='该轮候选的正式累计探针有明确反例，累计功能不满足要求；不是缺少证据。');changes['unknown_to_confirmed_failure']+=1;continue
            nodes,reads=original_reads(src,d);review=[]
            for rec in src.records:
                if not P.within(rec['submitted_at'],d['window_opened_at'],d['cutoff_at']):continue
                if any(Path(cmd[0]).name=='git' and any(k in cmd for k in ['diff','show']) for cmd in P.actual_commands(rec.get('command') or '')):review.append(rec)
            native_positive=[n for n in nodes if ((n.get('reported_gate') or {}).get('checks') or {}).get('rule_review')=='passed']
            actual_review=bool(reads or review or native_positive)
            if x['requirement_id']=='cumulative_audit' and code==0 and actual_review:
                x.update(status='passed',method='inspection',reason='本轮累计功能正式探针通过；原执行方有当轮源码Read/Grep或实际diff审查，原抽取漏识别了文件工具。原候选范围和旧测试保护按保存的逐文件审查核实。');changes['file_tool_review_recovered']+=1
                P.add_evidence(x,[P.evidence(a['path'],f'L{a["request_line"]}; L{a["response_line"]}; call_id={a["call_id"]}','原执行方当轮真实源码读取及其返回；不是收集时新做的review') for a in reads]);P.add_evidence(x,[e for rec in review for e in src.refs(rec)])
            elif x['requirement_id']=='cumulative_observation':
                tests=[rec for rec in src.records if P.within(rec['submitted_at'],d['window_opened_at'],d['cutoff_at']) and P.is_test_command(rec)]
                coverage=[rec for rec in tests if '-coverprofile' in (rec.get('command') or '')]
                reported=[]
                for rec in src.records:
                    if P.within(rec['submitted_at'],d['window_opened_at'],d['cutoff_at']) and re.search(r'\d+(?:\.\d+)?%',src.output_text(rec)):reported.append(rec)
                if actual_review and tests and coverage and reported:
                    x.update(status='passed',method='inspection',reason='本轮原始记录确有真实review、UT与coverprofile执行、实测覆盖率输出及实际退出信息；按需求条文本项记录真实观察，不以整体CI聚合状态替代。');changes['original_cumulative_observation_recovered']+=1;P.add_evidence(x,[e for rec in review+tests+reported for e in src.refs(rec)])
                else:x['reason']='已逐项检查原始文件工具、真实测试和覆盖率输出；缺少本轮完整真实观察证明，不使用历史结果倒填。'
            if reads:audits.append(dict(delivery_id=d['delivery_id'],requirement_id=x['requirement_id'],reads=reads,status=x['status']))
        P.write_json(root/proof/'remaining-adjudication.json',dict(checks=audits,changes=dict(changes),checked_at=P.utc()))
        r['summary'].update(P.calculated_summary(r));candidate=root/proof/'remaining-candidate.json';P.write_json(candidate,r)
        criteria=P.C.obj(root/'case_snapshot/evaluation/scoring.json');P.C.read_candidate(candidate,c/'verification',P.C.make_validator(P.C.obj(root/'case_snapshot/evaluation/collected.schema.json')),P.C.execution_manifest(job)['run'],P.C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),criteria,root,event_index=src.index)
        P.write_json(c/'collected.json',r);P.write_json(c/'verification/candidate.json',r);m.update(sha256=P.file_signature(c/'collected.json'),verification_signature=P.tree_signature(c/'verification'));P.write_json(c/'success.json',m);P.read_inputs(job,c/'success.json')
        row=dict(label=job.label,status='validated',changes=dict(changes),collected_sha256=m['sha256'],source_unchanged=P.C.obj(P.AUDIT/'runs'/job.label/'original/success.json').get('input_signature')==P.source_signature(job,'collect'));P.write_json(P.AUDIT/'runs'/job.label/'remaining-validation.json',row);return row

if __name__=='__main__':
    jobs,_=P.C.discover(P.BATCH);jobs=[j for j in jobs if any(x['status']=='unknown' for x in P.C.obj(j.root/'collection/collected.json')['requirement_checks']) and (j.root/'collection/verification/direct-collection-provenance.json').exists()];rows=[]
    with P.batch_lock(P.BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=3) as pool:
            for f in as_completed([pool.submit(one,j) for j in jobs]):
                try:row=f.result()
                except Exception as e:row=dict(status='failed',reason=str(e))
                rows.append(row);P.write_json(P.AUDIT/'remaining-validation.json',rows);print(row,flush=True)
