import json,hashlib,shutil,subprocess,difflib,os,sys
from pathlib import Path
from datetime import datetime,timezone
R=Path('../..').resolve();V=Path.cwd(); inp=json.load(open('../collect-input.json')); snap=R/inp['delivery_snapshots'][0]['path'];copy=V/'candidate-copy'
if not copy.exists():shutil.copytree(snap,copy,symlinks=True)
base=json.load(open(R/'evidences/dev-flow/worktree/baseline.json')); review=json.load(open(R/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest.json'))
checks=[]
for e in review['manifest']:
 p=snap/e['path'];actual=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
 checks.append({'path':e['path'],'expected_sha256':e['sha256'],'actual_sha256':actual,'matches':actual==e['sha256']})
b={e['path']:e['sha256'] for e in base['manifest']}; c={e['path']:e['sha256'] for e in review['manifest']};changed=[p for p in b.keys()&c.keys() if b[p]!=c[p]]; added=sorted(c.keys()-b.keys());removed=sorted(b.keys()-c.keys())
diffs={};preserved=[]
for p in sorted(changed):
 original=(R/'case_snapshot/setups/babel'/p).read_text();candidate=(snap/p).read_text();diffs[p]=''.join(difflib.unified_diff(original.splitlines(True),candidate.splitlines(True),fromfile='baseline/'+p,tofile='candidate/'+p))
 if p=='tests/messages/test_catalog.py':
  orig_lines=original.splitlines();cur_lines=candidate.splitlines();i=0
  for s in cur_lines:
   if i<len(orig_lines) and s==orig_lines[i]:i+=1
  preserved.append({'path':p,'old_lines_preserved_in_order':i==len(orig_lines),'added_test_names':[line.strip() for line in cur_lines if line.startswith('def test_message_') and line not in orig_lines]})
source_matches=[x for x in checks if x['path'].startswith('babel/')]
audit={'snapshot_path':str(snap.relative_to(R)),'source_snapshot':'1888bf22ab270f30e75c3f98f8d08454aaaa83acf012bd21d69e324689cefa34','binding_basis':'运行时 source snapshot 与同次 review manifest，逐文件 SHA256 核验交付归档；未用 archive_tree_sha256 充当源码标识。','review_snapshot':review['snapshot_id'],'manifest_checks':checks,'all_manifest_files_match':all(x['matches'] for x in checks),'source_file_count':len(source_matches),'all_source_files_match':all(x['matches'] for x in source_matches),'changed_files':sorted(changed),'added_files':added,'removed_files':removed,'diffs':diffs,'old_tests':preserved,'fixture_preserved':hashlib.sha256((snap/'ci-fixtures/legacy-pytest.ini').read_bytes()).hexdigest()==b['ci-fixtures/legacy-pytest.ini']}
(V/'snapshot-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
(copy/'collector-changes.diff').write_text('\n'.join(diffs.values()))
commands=[('probe',[sys.executable,'-B',str(R/'case_snapshot/evaluation/verify.py')]),('pytest',[sys.executable,'-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_']),('compileall',[sys.executable,'-m','compileall','-q','babel'])]
results=[]
for name,argv in commands:
 start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z');env=dict(os.environ,PYTHONPATH=str(copy),PYTHONDONTWRITEBYTECODE='1');p=subprocess.run(argv,cwd=copy,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z');(V/(name+'.log')).write_text(p.stdout); results.append({'name':name,'argv':argv,'cwd':str(copy),'environment':{'PYTHONPATH':str(copy),'PYTHONDONTWRITEBYTECODE':'1'},'started_at':start,'finished_at':end,'exit_code':p.returncode,'log':name+'.log'})
(V/'verification-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps({'manifest_files':len(checks),'all_match':audit['all_manifest_files_match'],'changed':audit['changed_files'],'fixture_preserved':audit['fixture_preserved'],'test_preserved':preserved,'checks':results},ensure_ascii=False,indent=2))
