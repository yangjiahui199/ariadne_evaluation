import pathlib,json,hashlib,shutil,subprocess,sys,difflib,os
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
I=json.load(open(B/'collection/collect-input.json'))
baseline=B/'case_snapshot/setups/pygments'
excluded={'.git','.trae','.codex','.claude','.code_flow','.dev_sim_data','artifacts','__pycache__','.pytest_cache'}
def manifest(root):
    result={}
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root)
        if any(s in excluded for s in rel.parts) or p.suffix in ['.pyc','.pyo'] or not p.is_file():continue
        result[rel.as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    return result
base=manifest(baseline); out=[]
probes={'primary-contract':['KotlinProbe.test_anonymous_brace'],'secondary-contract':['KotlinProbe.test_following_declarations'],'compatibility':['KotlinProbe.test_named_compat'],'candidate-audit':[]}
for snap in I['delivery_snapshots']:
    did=snap['delivery_id']; root=B/snap['path']; m=manifest(root)
    snapshot='collector-sha256:'+hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    changed=[n for n in sorted(base.keys()|m.keys()) if base.get(n)!=m.get(n)]
    rec=dict(delivery_id=did,path=snap['path'],source_snapshot=snapshot,manifest=m,changed_files=changed,commands=[])
    chunks=[]
    for n in changed:
        chunks.extend(difflib.unified_diff((baseline/n).read_text().splitlines(True) if (baseline/n).exists() else [],(root/n).read_text().splitlines(True) if (root/n).exists() else [],fromfile='baseline/'+n,tofile=did+'/'+n))
    (V/(did+'.diff')).write_text(''.join(chunks))
    if did in probes or did=='regression-tests':
        dest=V/'snapshots'/did
        shutil.copytree(root,dest,ignore=shutil.ignore_patterns(*excluded,'*.pyc','*.pyo'),dirs_exist_ok=True)
        cmds=[]
        if did in probes:cmds.append([sys.executable,'-B',str(B/'case_snapshot/evaluation/verify.py'),*probes[did]])
        if did=='regression-tests':
            cmds.append([sys.executable,'-B','-m','pytest','--collect-only','-q','tests/test_regexlexer.py'])
            cmds.append([sys.executable,'-B','-m','pytest','-v','tests/test_regexlexer.py'])
        for j,cmd in enumerate(cmds):
            env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONPATH']=str(dest)
            p=subprocess.run(cmd,cwd=dest,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            log=V/f'{did}-{j}.log';log.write_text('cwd='+str(dest)+'\ncommand='+json.dumps(cmd)+'\nexit_code='+str(p.returncode)+'\n'+p.stdout)
            rec['commands'].append(dict(command=cmd,exit_code=p.returncode,log=str(log.relative_to(B))))
    out.append(rec)
(V/'snapshot-inspection.json').write_text(json.dumps(dict(scope='All archived business files, excluding orchestration directories, reports and caches',baseline_manifest=base,snapshots=out),indent=2))
for r in out:print(r['delivery_id'],r['source_snapshot'],r['changed_files'],r['commands'])
