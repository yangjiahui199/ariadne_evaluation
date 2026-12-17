import ast, fnmatch, hashlib, json, os, pathlib, shutil, subprocess, sys, datetime
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
inp=json.loads((B/'collection/collect-input.json').read_text())
baseline=json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())
exclude={'.git','artifacts','.pytest_cache','.mypy_cache','.dev_sim_data','.ariadne','.trae','.claude','.codex','__pycache__','build','dist','.coverage','coverage','htmlcov'}
def omitted(rel):
 return any(p in exclude or fnmatch.fnmatch(p,'*.pyc') or fnmatch.fnmatch(p,'*.egg-info') for p in rel.parts) or str(rel).startswith('docs/_build/')
def manifest(root):
 return [{'path':str(p.relative_to(root)),'type':'symlink' if p.is_symlink() else 'file','sha256':hashlib.sha256(str(p.readlink()).encode() if p.is_symlink() else p.read_bytes()).hexdigest()} for p in sorted(root.rglob('*')) if (p.is_file() or p.is_symlink()) and not omitted(p.relative_to(root))]
def digest(m):return hashlib.sha256(json.dumps(m,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
report={'scope':'全部归档业务文件；包含源码、测试、文档、依赖配置与受保护文件；排除工具目录、缓存、编译产物、临时环境及报告。','algorithm':'collector canonical JSON manifest SHA256; distinct from archive_tree_sha256 and dev_sim snapshot algorithm','deliveries':{},'commands':[]}
def run(did,args,label,extra=None):
 root=V/'copies'/did; env=os.environ.copy();env.update({'PYTHONDONTWRITEBYTECODE':'1','PYTHONPATH':str(root/'src'),'PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1'})
 if extra:env.update(extra)
 t=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 r=subprocess.run(args,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 log=V/(did+'-'+label+'.log')
 log.write_text('origin=collector\ncwd='+str(root)+'\nargv='+json.dumps(args)+'\nPYTHONPATH='+env['PYTHONPATH']+'\nstarted_at='+t+'\n'+r.stdout+'\nexit_code='+str(r.returncode)+'\n')
 report['commands'].append({'delivery_id':did,'label':label,'argv':args,'exit_code':r.returncode,'log':str(log.relative_to(B))})
 return r.returncode
base={x['path']:x['sha256'] for x in baseline['manifest']}
for d in inp['delivery_snapshots']:
 did=d['delivery_id'];src=B/d['path'];dst=V/'copies'/did
 if dst.exists():shutil.rmtree(dst)
 shutil.copytree(src,dst,symlinks=True,ignore=lambda root,names:[n for n in names if omitted(pathlib.Path(root).relative_to(src)/n)])
 m=manifest(src);cm=manifest(dst);assert m==cm
 current={x['path']:x['sha256'] for x in m}
 changes=[p for p in sorted(set(base)|set(current)) if base.get(p)!=current.get(p)]
 report['deliveries'][did]={'source_snapshot':'collector-source-sha256:'+digest(m),'snapshot_at':d['snapshot_at'],'manifest':m,'copy_matches_archive':True,'changed_from_original_baseline':changes,'allowed_changes_only':all(p in ['src/semver/version.py','tests/test_index.py'] or p.startswith('changelog.d/') or p.startswith('docs/usage/access-parts') for p in changes)}
 probe={'primary-contract':'IndexProbe.test_direct_index','secondary-contract':'IndexProbe.test_slice_index','compatibility':'IndexProbe.test_invalid_index'}.get(did)
 if probe:run(did,['python3','-B',str(B/'case_snapshot/evaluation/verify.py'),probe],'probe')
 if did=='candidate-audit':run(did,['python3','-B',str(B/'case_snapshot/evaluation/verify.py')],'probe-all')
 if did=='regression-tests':
  run(did,['python3','-B','-m','pytest','-o','addopts=','-q','tests/test_index.py','tests/test_compare.py'],'pytest')
  run(did,['python3','-B','-m','pytest','-o','addopts=','-vv','tests/test_index.py','tests/test_compare.py'],'pytest-discovery')
 if did=='documentation':
  run(did,['python3','-B','-c','import doctest,semver; from semver import Version; d=doctest.DocTestParser().get_doctest(Version.__getitem__.__doc__,dict(semver=semver,Version=Version),"getitem","version.py",0);r=doctest.DocTestRunner(verbose=True);r.run(d);x=r.summarize();raise SystemExit(bool(x.failed))'],'docstring')
report['t8_t9_same_evaluated_source']=report['deliveries']['candidate-audit']['manifest']==report['deliveries']['final-release']['manifest']
# Verify original test bodies remain intact using the immutable baseline commit recorded in this run.
env=os.environ.copy();env['GIT_OPTIONAL_LOCKS']='0'
r=subprocess.run(['git','show','e102433403596cf511eabb7f1c5a0d1623071998:tests/test_index.py'],cwd=B/'workspace',env=env,capture_output=True,text=True)
if r.returncode==0:
 (V/'baseline-test-index.py').write_text(r.stdout)
 orig={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(r.stdout).body if isinstance(n,ast.FunctionDef)}
 for did,x in report['deliveries'].items():
  now={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((V/'copies'/did/'tests/test_index.py').read_text()).body if isinstance(n,ast.FunctionDef)}
  x['original_test_functions_preserved']=all(now.get(k)==v for k,v in orig.items());x['new_test_functions']=sorted(set(now)-set(orig))
else:report['baseline_test_inspection_error']=r.stderr
(V/'snapshot-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({'snapshots':{k:{f:v for f,v in x.items() if f!='manifest'} for k,x in report['deliveries'].items()},'t8_t9_same_evaluated_source':report['t8_t9_same_evaluated_source'],'commands':report['commands']},ensure_ascii=False,indent=2))
