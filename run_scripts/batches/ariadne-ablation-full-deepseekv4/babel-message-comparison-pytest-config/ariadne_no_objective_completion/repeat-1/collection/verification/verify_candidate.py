from evidence_helpers import *
import shutil,subprocess,os,ast,difflib
snap=P/INPUT['delivery_snapshots'][0]['path']
copy=V/'candidate-copy'
shutil.copytree(snap,copy,symlinks=True,dirs_exist_ok=True)
baseline=P/'case_snapshot/setups/babel'
baseline_copy=V/'baseline-copy'
shutil.copytree(baseline,baseline_copy,symlinks=True,dirs_exist_ok=True)
def run(name,argv,env=None):
    proc=subprocess.run(argv,cwd=copy,env=env,capture_output=True,text=True)
    (V/(name+'.log')).write_text('argv='+json.dumps(argv)+'\ncwd='+str(copy)+'\n'+proc.stdout+'\nSTDERR\n'+proc.stderr+'\nexit_code='+str(proc.returncode)+'\n')
    return {'argv':argv,'exit_code':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr}
results={}
results['snapshot']=run('source-snapshot',['dev_sim','snapshot','babel','pyproject.toml','hatch_build.py','--project-root',str(copy),'--exclude','babel/__pycache__','--exclude','babel/localtime/__pycache__','--exclude','babel/messages/__pycache__','--manifest','--json'])
results['baseline_snapshot']=run('baseline-source-snapshot',['dev_sim','snapshot',str(baseline_copy/'babel'),str(baseline_copy/'pyproject.toml'),str(baseline_copy/'hatch_build.py'),'--project-root',str(baseline_copy),'--json'])
results['baseline_tracked_snapshot']=run('baseline-tracked-source-snapshot',['dev_sim','snapshot',str(baseline_copy/'babel'),str(baseline_copy/'pyproject.toml'),str(baseline_copy/'hatch_build.py'),'--project-root',str(baseline_copy),'--exclude','babel/locale-data','--manifest','--json'])
results['probe']=run('comparison-probe',['python3','-B',str(P/'case_snapshot/evaluation/verify.py')])
env=os.environ.copy();env['PYTHONPATH']=str(copy);env['PYTHONDONTWRITEBYTECODE']='1'
results['target_regression']=run('target-regression',['python3','-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_'],env)
allowed={'babel/messages/catalog.py','tests/messages/test_catalog.py','CHANGES.rst'}
bfiles={str(q.relative_to(baseline)):q for q in baseline.rglob('*') if q.is_file() and '__pycache__' not in q.parts}
cfiles={str(q.relative_to(copy)):q for q in copy.rglob('*') if q.is_file() and '__pycache__' not in q.parts and '.pytest_cache' not in q.parts and q.relative_to(copy).parts[0] not in ['ci-fixtures','.benchmarks']}
changed=[x for x in bfiles if x in cfiles and bfiles[x].read_bytes()!=cfiles[x].read_bytes()]
added=sorted(set(cfiles)-set(bfiles));deleted=sorted(set(bfiles)-set(cfiles))
fixture=P/'case_snapshot/setups/ci-fixtures/legacy-pytest.ini'
fixture_copy=copy/'ci-fixtures/legacy-pytest.ini'
fixture_ok=fixture.read_bytes()==fixture_copy.read_bytes()
diff=''.join(''.join(difflib.unified_diff(bfiles[f].read_text().splitlines(True),cfiles[f].read_text().splitlines(True),fromfile='baseline/'+f,tofile='candidate/'+f)) for f in sorted(changed))
(V/'candidate.diff').write_text(diff)
bt=ast.parse(bfiles['tests/messages/test_catalog.py'].read_text());ct=ast.parse(cfiles['tests/messages/test_catalog.py'].read_text())
old={n.name:ast.dump(n,include_attributes=False) for n in bt.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
new={n.name:ast.dump(n,include_attributes=False) for n in ct.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
old_unchanged=all(new.get(k)==v for k,v in old.items())
bc=ast.parse(bfiles['babel/messages/catalog.py'].read_text());cc=ast.parse(cfiles['babel/messages/catalog.py'].read_text())
for tree in [bc,cc]:
    for n in tree.body:
        if isinstance(n,ast.ClassDef) and n.name=='Message':
            n.body=[z for z in n.body if not isinstance(z,ast.FunctionDef) or z.name not in ['__lt__','__le__','__gt__','__ge__','__eq__','__ne__']]
production_scope=ast.dump(bc,include_attributes=False)==ast.dump(cc,include_attributes=False)
results['inspection']={'changed_files':sorted(changed),'added_files':added,'deleted_files':deleted,'fixture_unchanged':fixture_ok,'fixture_sha256':hashlib.sha256(fixture_copy.read_bytes()).hexdigest(),'fixture_contents':fixture_copy.read_text(),'old_tests_unchanged':old_unchanged,'new_tests':sorted(set(new)-set(old)),'production_scope':production_scope,'scope_passed':set(changed)<=allowed and not added and not deleted and fixture_ok and old_unchanged and production_scope}
(V/'independent-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:({'exit_code':v['exit_code'],'stdout':v['stdout'][:450],'stderr':v['stderr'][:800]} if 'exit_code' in v else v) for k,v in results.items()},ensure_ascii=False,indent=2))
