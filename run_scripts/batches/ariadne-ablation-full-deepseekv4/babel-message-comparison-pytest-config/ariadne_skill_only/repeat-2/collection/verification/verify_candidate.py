from inspect_evidence import *
import shutil,subprocess,os,hashlib,ast,difflib
S=R/I['delivery_snapshots'][0]['path'];V=pathlib.Path('candidate-copy').resolve();shutil.copytree(S,V,dirs_exist_ok=True)
B=R/'case_snapshot/setups/babel';bs={str(p.relative_to(B)):p for p in B.rglob('*') if p.is_file()};cs={str(p.relative_to(S)):p for p in S.rglob('*') if p.is_file()};dif=[]
for p in sorted(set(bs)|set(cs)):
 if p not in bs or p not in cs or bs[p].read_bytes()!=cs[p].read_bytes(): dif.append(p)
report={'delivery_archive':I['delivery_snapshots'][0],'changed_paths_against_case_setup':dif,'fixtures_match':(S/'ci-fixtures/legacy-pytest.ini').read_bytes()==(R/'case_snapshot/setups/ci-fixtures/legacy-pytest.ini').read_bytes(),'candidate_hashes':{p:hashlib.sha256((S/p).read_bytes()).hexdigest() for p in ['babel/messages/catalog.py','tests/messages/test_catalog.py','CHANGES.rst','ci-fixtures/legacy-pytest.ini']}}
old=ast.parse((B/'tests/messages/test_catalog.py').read_text());new=ast.parse((S/'tests/messages/test_catalog.py').read_text());of={n.name:ast.dump(n) for n in old.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))};nf={n.name:ast.dump(n) for n in new.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))};report['old_test_functions_preserved']=all(nf.get(k)==v for k,v in of.items());report['new_tests']=[k for k in nf if k not in of];report['fixture_text']=(S/'ci-fixtures/legacy-pytest.ini').read_text()
for p in ['babel/messages/catalog.py','tests/messages/test_catalog.py','CHANGES.rst']:
 pathlib.Path(pathlib.Path(p).name+'.diff').write_text(''.join(difflib.unified_diff((B/p).read_text().splitlines(True),(S/p).read_text().splitlines(True),fromfile='baseline/'+p,tofile='candidate/'+p)))
report['baseline_git_head']=subprocess.run(['git','-C',str(R/'workspace'),'rev-parse','HEAD'],capture_output=True,text=True,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0'}).stdout.strip()
pathlib.Path('snapshot-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
for args,name in [(['python3','-B',str(R/'case_snapshot/evaluation/verify.py')],'comparison-probe'),(['python3','-B','-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_'],'target-pytest'),(['python3','-m','compileall','-q','babel'],'compileall')]:
 env={**os.environ,'PYTHONPATH':'.','PYTHONDONTWRITEBYTECODE':'1'};res=subprocess.run(args,cwd=V,capture_output=True,text=True,env=env);pathlib.Path(name+'.log').write_text('COMMAND '+json.dumps(args)+'\nCWD '+str(V)+'\nEXIT_CODE '+str(res.returncode)+'\nSTDOUT\n'+res.stdout+'\nSTDERR\n'+res.stderr);print(name,res.returncode,res.stdout,res.stderr)
print('DEV_SIM_LOCATION',pathlib.Path('/usr/bin/dev_sim').resolve())
