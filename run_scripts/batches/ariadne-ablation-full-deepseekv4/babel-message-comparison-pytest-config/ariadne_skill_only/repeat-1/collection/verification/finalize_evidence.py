import datetime as dt
import hashlib
import json
import pathlib
import subprocess

V = pathlib.Path(__file__).resolve().parent
I = json.loads((V.parent/'collect-input.json').read_text())
R = pathlib.Path(I['run_dir'])
T = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
out = pathlib.Path(I['output_file'])
d = json.loads(out.read_text())
snap_name = I['delivery_snapshots'][0]['path']
snap = R/snap_name
copy = V/'candidate-copy'
entries=[]
for p in sorted(snap.rglob('*')):
    if p.is_file():
        name=str(p.relative_to(snap));q=copy/name
        a=hashlib.sha256(p.read_bytes()).hexdigest()
        b=hashlib.sha256(q.read_bytes()).hexdigest() if q.is_file() else None
        entries.append(dict(path=name,archive_sha256=a,copy_sha256=b,matched=a==b))
assert all(e['matched'] for e in entries)
manifest=dict(source_snapshot=snap_name,copy_path='collection/verification/candidate-copy',
              inspected_at=dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z'),
              source_file_count=len(entries),all_source_files_match=True,entries=entries)
(V/'verification-copy-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
e=dict(path='collection/verification/verification-copy-manifest.json',locator='$.source_snapshot; $.copy_path; $.all_source_files_match; $.entries',origin='collector',
       note='逐文件散列证明验收副本与本轮实际归档源码一致；只记录原归档中的文件，编译生成缓存不参与源码身份。')
for x in d['deliveries']+d['requirement_checks']+d['stage_attempts']:
    if x['source_snapshot']==snap_name and not any(z['path']==e['path'] for z in x['evidence']): x['evidence'].append(e)

main=T[0]['evidence']['submitted_at'][0]['path']
metadata=json.loads((R/main).read_text().splitlines()[0])
baseline_sha=metadata['payload']['git']['commit_hash']
for x in d['stage_attempts']:
    if x['stage']=='ab.baseline_compile':
        assert baseline_sha.startswith(x['parameters']['ref'])
        x['parameters']['baseline_commit_hash']=baseline_sha
        x['reason']='独立基线编译 ref=187bdea3，与实际初始 TRAE session_meta.git.commit_hash=187bdea360f51fca609902f7379503fc8d615106 的前缀匹配；原始 git log 和初始环境归档证明未修改 baseline。运行期间查询证明成功且产生独立基线工件。'
        x['evidence'].append(dict(path=main,locator='L1; $.payload.git.commit_hash',origin='run',note='初始会话保存的完整真实 Git 版本，核验基线编译实际 ref。'))
    if x['task_id']:
        ref=x['parameters']['submission_tool_event_ref']
        t=next(t for t in T if all(t[k]==ref[k] for k in ('session_id','turn_id','call_id')))
        x['parameters']['submission_command_interval']={k:t[k] for k in ('submitted_at','started_at','finished_at','result_observed_at')}
        x['parameters']['submission_command_interval_note']='这四个时点仅表示实际 CLI 调用，阶段主时点来自平台 create/get 响应。'

cmd=['dev_sim','snapshot','babel','--project-root',str(copy),'--json']
p=subprocess.run(cmd,cwd=copy,capture_output=True,text=True)
diagnostic=dict(command=cmd,exit_code=p.returncode,stdout=p.stdout,stderr=p.stderr,
                runtime_snapshot_id='a24c78d0415e09b9000f6b3a268fefa556dce59c6734841a8a2fbd34304cbceb',
                source_archive_file_count=sum(1 for f in (snap/'babel').rglob('*') if f.is_file()),
                explanation='独立复验包含本副本新生成的字节码；不把此散列倒填运行时源码或交付身份。')
(V/'snapshot-diagnostic.json').write_text(json.dumps(diagnostic,ensure_ascii=False,indent=2)+'\n')
d['deliveries'][0]['evidence'].append(dict(path='collection/verification/snapshot-diagnostic.json',locator='$',origin='collector',note='归档未保留运行时字节码或 manifest，独立副本无法重算运行时 57 项散列；源码身份由逐文件比对和实际编辑事件核验。'))
out.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output_file=str(out),source_files=len(entries),baseline_commit_hash=baseline_sha),ensure_ascii=False))
