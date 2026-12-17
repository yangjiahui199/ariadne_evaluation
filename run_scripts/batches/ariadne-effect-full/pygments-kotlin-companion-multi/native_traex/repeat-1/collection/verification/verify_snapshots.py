import os, json, hashlib, pathlib, shutil, subprocess, difflib, sys

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN/'collection/collect-input.json').read_text())
CASE = RUN/'case_snapshot'
COPIES = HERE/'copies'
LOGS = HERE/'logs'
COPIES.mkdir(exist_ok=True)
LOGS.mkdir(exist_ok=True)

def source_manifest(root):
    entries=[]
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root)
        if any(x in {'.git','.trae','.dev_sim','.dev_sim_data','__pycache__','.pytest_cache'} for x in rel.parts) or p.suffix=='.pyc':
            continue
        if p.is_symlink():
            data=os.readlink(p).encode(); kind='symlink'
        elif p.is_file():
            data=p.read_bytes(); kind='file'
        else:
            continue
        entries.append(dict(path=rel.as_posix(),type=kind,sha256=hashlib.sha256(data).hexdigest()))
    entries.sort(key=lambda x:x['path'])
    h=hashlib.sha256(b'dev_sim.snapshot/v1\n'+json.dumps(entries,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return dict(snapshot_id=h,entry_count=len(entries),manifest=entries)

def copy_source(src,dst):
    shutil.copytree(src,dst,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git','.trae','.dev_sim','.dev_sim_data','__pycache__','.pytest_cache','*.pyc'))

def run_command(delivery,args,label):
    cwd=COPIES/delivery
    env=os.environ.copy();env.update(PYTHONPATH=str(cwd),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    proc=subprocess.run(args,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    log=LOGS/(delivery+'-'+label+'.log')
    log.write_text('origin: collector\ncwd: '+str(cwd)+'\ncommand: '+json.dumps(args)+'\nPYTHONPATH: '+str(cwd)+'\n\n'+proc.stdout+'\nexit_code: '+str(proc.returncode)+'\n')
    return dict(exit_code=proc.returncode,log=log.relative_to(RUN).as_posix(),command=args)

report={'origin':'collector','hash_algorithm':'dev_sim.snapshot/v1 + compact JSON sorted manifest; reproduced from run session lines 1128/1132; excludes runtime/caches','snapshots':{},'verification':{},'comparisons':{}}
copy_source(CASE/'setups/pygments',COPIES/'baseline')
baseline=source_manifest(COPIES/'baseline')
report['baseline']=baseline
base_paths={e['path']:e['sha256'] for e in baseline['manifest']}
prev=base_paths
for snap in INPUT['delivery_snapshots']:
    d=snap['delivery_id']; copy_source(RUN/snap['path'],COPIES/d)
    m=source_manifest(COPIES/d); report['snapshots'][d]=m
    mp={e['path']:e['sha256'] for e in m['manifest']}
    changed=sorted(p for p in set(mp)|set(base_paths) if mp.get(p)!=base_paths.get(p))
    incremental=sorted(p for p in set(mp)|set(prev) if mp.get(p)!=prev.get(p))
    diff=''
    for p in changed:
        a=(COPIES/'baseline'/p).read_text(errors='replace') if (COPIES/'baseline'/p).is_file() else ''
        b=(COPIES/d/p).read_text(errors='replace') if (COPIES/d/p).is_file() else ''
        diff+=''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='baseline/'+p,tofile=d+'/'+p))
    dp=LOGS/(d+'-source.diff');dp.write_text(diff)
    report['comparisons'][d]={'changed_from_baseline':changed,'changed_from_previous':incremental,'diff_path':dp.relative_to(RUN).as_posix()}
    prev=mp

for d,test in [('primary-contract','KotlinProbe.test_anonymous_brace'),('secondary-contract','KotlinProbe.test_following_declarations'),('compatibility','KotlinProbe.test_named_compat'),('candidate-audit',None)]:
    args=[sys.executable,'-B',str(CASE/'evaluation/verify.py')]
    if test:args.append(test)
    report['verification'][d]=run_command(d,args,'probe')

report['verification']['regression-tests']=run_command('regression-tests',[sys.executable,'-B','-m','pytest','-q','-v','-p','no:cacheprovider','tests/test_regexlexer.py'],'regressions')
report['source_equality_t8_t9']=report['snapshots']['candidate-audit']==report['snapshots']['final-release']
(HERE/'snapshot-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({'source_equality_t8_t9':report['source_equality_t8_t9'],'baseline':baseline['snapshot_id'],'snapshots':{d:{'id':m['snapshot_id'],'entries':m['entry_count']} for d,m in report['snapshots'].items()},'verification':report['verification'],'changed':report['comparisons']},ensure_ascii=False,indent=2))
