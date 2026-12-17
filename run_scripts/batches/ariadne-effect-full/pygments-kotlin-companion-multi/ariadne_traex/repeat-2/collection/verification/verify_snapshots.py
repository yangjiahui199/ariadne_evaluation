import json,hashlib,shutil,subprocess,os,difflib
from pathlib import Path
B=Path('../..').resolve();V=Path.cwd();I=json.load(open(B/'collection/collect-input.json'))
base=json.load(open(B/'evidences/dev-flow/worktree/baseline.json'))
base_manifest={e['path']:e['sha256'] for e in base['manifest'] if e['type']=='file'}
excluded={'.git','.coverage','.pytest_cache','__pycache__','artifacts','.ariadne','.trae','.codex','.claude'}
records=[]
for s in I['delivery_snapshots']:
 p=B/s['path'];did=s['delivery_id'];dest=V/'copies'/did
 shutil.copytree(p,dest,ignore=shutil.ignore_patterns(*excluded,'*.pyc'),dirs_exist_ok=True)
 man={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and not any(x in excluded for x in f.relative_to(p).parts) and f.suffix!='.pyc'}
 digest=hashlib.sha256(json.dumps(man,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 mods=[k for k,v in man.items() if k in base_manifest and base_manifest[k]!=v];adds=sorted(set(man)-set(base_manifest));removed=sorted(set(base_manifest)-set(man))
 r={'delivery_id':did,'original_path':s['path'],'copy_path':str(dest.relative_to(B)),'candidate_scope_id':'collector-source-sha256:'+digest,'manifest':man,'modified':mods,'added':adds,'removed':removed}
 names={'primary-contract':['KotlinProbe.test_anonymous_brace'],'secondary-contract':['KotlinProbe.test_following_declarations'],'compatibility':['KotlinProbe.test_named_compat'],'candidate-audit':[]}
 if did in names:
  cmd=['python3','-B',str(B/'case_snapshot/evaluation/verify.py')]+names[did]
  result=subprocess.run(cmd,cwd=dest,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
  (V/(did+'.probe.log')).write_text('cwd='+str(dest)+'\ncommand='+repr(cmd)+'\n'+result.stdout+'\nexit_code='+str(result.returncode)+'\n');r['probe_exit_code']=result.returncode
 if did=='regression-tests':
  cmd=['python3','-B','-m','pytest','-vv','tests/test_regexlexer.py','-p','no:cacheprovider']
  result=subprocess.run(cmd,cwd=dest,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env={**os.environ,'PYTHONPATH':str(dest),'PYTHONDONTWRITEBYTECODE':'1'})
  (V/(did+'.pytest.log')).write_text('cwd='+str(dest)+'\ncommand='+repr(cmd)+'\n'+result.stdout+'\nexit_code='+str(result.returncode)+'\n');r['pytest_exit_code']=result.returncode
 records.append(r)
audit=next(r for r in records if r['delivery_id']=='candidate-audit');final=records[-1]
report={'records':records,'t8_t9_identical':audit['manifest']==final['manifest'],'scope_note':'All archived source/tests/docs/configuration, excluding runtime directories, .coverage, .pytest_cache, __pycache__ and *.pyc. Deterministic collector identifier is a content scope digest, not archive_tree_sha256 or dev_sim source-only ID.'}
json.dump(report,open(V/'snapshot_verification.json','w'),ensure_ascii=False,indent=2)
with open(V/'inspection.log','w') as f:
 for r in records:
  f.write(json.dumps({k:v for k,v in r.items() if k!='manifest'},ensure_ascii=False)+'\n')
  if r['delivery_id'] in ['documentation','candidate-audit']:
   text=(B/r['original_path']/'CHANGES').read_text();lines=text.splitlines()
   for n,l in enumerate(lines,1):
    if 'companion' in l.lower():f.write('\nCHANGES lines '+str(max(1,n-3))+' onward\n'+'\n'.join(lines[max(0,n-4):n+7])+'\n')
 f.write('\nT8/T9 identical source scope: '+str(report['t8_t9_identical'])+'\n')
print([(r['delivery_id'],r.get('probe_exit_code'),r.get('pytest_exit_code'),len(r['modified']),len(r['added']),len(r['removed'])) for r in records]);print('T8/T9',report['t8_t9_identical'])
