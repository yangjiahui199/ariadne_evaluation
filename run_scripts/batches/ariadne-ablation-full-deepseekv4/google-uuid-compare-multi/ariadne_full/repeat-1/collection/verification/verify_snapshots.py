import json,hashlib,shutil,subprocess,os
from pathlib import Path
from datetime import datetime,timezone
R=Path('../..').resolve();V=Path('.').resolve();I=json.load(open('../collect-input.json'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest={'scope':'all regular files in each runner delivery archive; excludes runtime, reports, caches and build outputs absent from those archives','algorithm':'sha256 of sorted path NUL content-sha256 LF','deliveries':{},'baseline':{},'checks':{}}
base=R/'case_snapshot/setups/uuid';manifest['baseline']={str(p.relative_to(base)):sha(p) for p in sorted(base.rglob('*')) if p.is_file()}
orders={'primary-contract':1,'secondary-contract':2,'compatibility':3,'regression-tests':4,'documentation':5,'candidate-audit':6,'final-release':7}
for d in I['delivery_snapshots']:
 name=d['delivery_id'];p=R/d['path'];files={str(f.relative_to(p)):sha(f) for f in sorted(p.rglob('*')) if f.is_file()};dig=hashlib.sha256(''.join(k+'\0'+v+'\n' for k,v in files.items()).encode()).hexdigest()
 changed=[k for k,v in files.items() if manifest['baseline'].get(k)!=v];removed=sorted(set(manifest['baseline'])-set(files))
 raw=R/f'evidences/dev-flow/ci-tests/rule-review/attempts/{orders[name]:04}/review.raw.json';rm=json.load(open(raw));m={e['path']:e.get('sha256') for e in rm['manifest'] if e['type']=='file'}
 mismatches=[k for k,v in files.items() if m.get(k)!=v]
 manifest['deliveries'][name]={'source_snapshot':'sha256:'+dig,'snapshot_at':d['snapshot_at'],'archive_path':d['path'],'files':files,'changed_from_original':changed,'removed_from_original':removed,'runtime_review_manifest':str(raw.relative_to(R)),'runtime_review_manifest_matches_archive':not mismatches,'runtime_review_mismatches':mismatches}
manifest['checks']['t8_t9_same_source']=manifest['deliveries']['candidate-audit']['files']==manifest['deliveries']['final-release']['files']
(V/'snapshot-audit.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
for name,pattern in [('primary-contract','TestBenchmarkThreeWay'),('secondary-contract','TestBenchmarkFullBytes'),('compatibility','TestBenchmarkOrdering'),('candidate-audit','^TestBenchmark')]:
 dst=V/'copies'/name;shutil.copytree(R/'evidences/delivery-snapshots'/name,dst,dirs_exist_ok=True);shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
 env=os.environ.copy();env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-mod-cache')
 cmd=['go','test','-count=1','-v','-run',pattern,'.'];start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z');r=subprocess.run(cmd,cwd=dst,env=env,capture_output=True,text=True);end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
 log=V/(name+'-probe.log');log.write_text('command: '+ ' '.join(cmd)+'\ncwd: '+str(dst)+'\nstarted_at: '+start+'\nfinished_at: '+end+'\nexit_code: '+str(r.returncode)+'\nSTDOUT:\n'+r.stdout+'\nSTDERR:\n'+r.stderr)
 print(name,'exit',r.returncode,'manifest match',manifest['deliveries'][name]['runtime_review_manifest_matches_archive'])
print('T8/T9 identical',manifest['checks']['t8_t9_same_source'])
